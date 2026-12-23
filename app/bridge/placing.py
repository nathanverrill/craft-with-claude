"""Sending blocks to the world: lifting players out of the way, the undo snapshot, the live
connection or RCON, and the beacon and bars around a build.
"""

import contextlib
import math
import os
import re
import sys
import time
from pathlib import Path

from . import ledger, live, stats, worlds
from .common import DIRTY, OK_REPLIES, PLAYER_NAME, mark_changed
from .geometry import Box, by_layer, fill_commands, world_command
from .rcon import Rcon, RconError
from .region import World
from .status import Status, agent_id, locked, marker_over, site_of, standing_markers
from .where import online_players, placement, player_pose

SOFT_BLOCKS = ("air", "cave_air", "water", "short_grass", "tall_grass", "fern", "seagrass", "sugar_cane",
               "lily_pad", "vine", "vines", "snow", "carpet", "sunflower", "tulip", "orchid", "allium", "daisy",
               "bluet", "poppy", "dandelion", "cornflower", "petals", "torch", "rail", "button", "pressure_plate")


def stands_in(block: str) -> bool:
    """Whether a player can stand inside this block without being stuck."""
    name = block.split("[")[0].removeprefix("minecraft:")
    return any(name == s or name.endswith("_" + s) for s in SOFT_BLOCKS)


def push_up(rcon: Rcon, cmds: list[str], cells: dict | None = None) -> list[str]:
    """Lift any player who would end up inside the new blocks to stand on top
    of them, keeping where they look. Returns the names of those moved."""
    site = site_of(cmds)
    if not site:
        return []
    (x1, y1, z1), (x2, y2, z2) = site
    online = online_players(rcon)
    moved = []
    for name in online:
        if not PLAYER_NAME.fullmatch(name):
            continue
        try:
            (px, py, pz), _ = player_pose(rcon, name)
        except RconError:
            continue
        bx, by, bz = math.floor(px), math.floor(py), math.floor(pz)
        if not (x1 <= bx <= x2 and z1 <= bz <= z2 and y1 - 1 <= by <= y2):
            continue
        if cells is not None:  # the top of what will be solid in their column, from their feet up
            solid = [y for (x, y, z), b in cells.items() if x == bx and z == bz and y >= by
                     and not stands_in(b)]
            hit = any(y in (by, by + 1) for y in solid)
            if not hit:
                continue
            top = max(solid)
        else:  # commands with modes: be safe and lift them over the whole build
            top = y2
        rcon.command(f"tp {name} {px:.3f} {top + 1} {pz:.3f}")
        moved.append(name)
    return moved


def send(rcon: Rcon, cmds: list[str], pace: float,
         status: Status | None = None, label: str | None = None,
         **log) -> tuple[int, set[str]]:
    """Run commands and return (how many were sent, distinct error replies).
    With `pace`, the build goes up layer by layer over that many seconds.
    With `status`, the beacon's boss bar follows along."""
    from . import reserved
    reserved.check_commands(cmds, what=label or "this build")  # the circuit reservation: refused whole
    head = live.plain_prefix(cmds)
    if 0 < head < len(cmds) and live.Live.connect():  # plain part live, the rest by RCON
        sent1, problems1 = send(rcon, cmds[:head], pace, status, label, **log)
        sent2, problems2 = send(rcon, cmds[head:], 0, status, label, **log)
        return sent1 + sent2, problems1 | problems2
    began = time.time()
    mark_changed()
    cells = live.cells_of(cmds) if cmds else None
    try:  # nobody gets built into: they are lifted on top first
        moved = push_up(rcon, cmds, cells)
    except RconError:
        moved = []
    if moved:
        log = {**log, "pushed_up": moved}
    conn = live.Live.connect() if cells else None
    if conn:  # every position of one block type in one call, instead of a command each
        grow = pace if pace > 0 else live.grow_seconds(cells)  # rises layer by layer
        later = live.fragile_commands(cells)  # two-part and hanging blocks: exact states by RCON
        sturdy = {pos: b for pos, b in cells.items() if not live.fragile(b)}
        if status:
            status.begin(len(live.steps(sturdy)))
        calls, problems = conn.place(sturdy, (lambda i, n: status.progress(i)) if status else None,
                                     grow=grow, stages=0 if pace > 0 else None)  # --pace: every layer
        for cmd in later:
            reply = rcon.command(cmd)
            if not reply.startswith(OK_REPLIES):
                problems.add(reply)
        calls += len(later)
        stats.log_blocks(cmds, label or (status.request if status else None), "mcpq")
        if status:
            status.failed = status.failed or bool(problems)
        stats.log_event("blocks", label=label or (status.request if status else None),
                        transport="mcpq", commands=len(cmds), calls=calls, errors=len(problems),
                        error_examples=sorted(problems)[:3], seconds=round(time.time() - began, 2),
                        pace=pace, grow=grow, cells=stats.block_cells(cmds), **log)
        return len(cmds), problems
    if pace > 0:
        cmds = by_layer(cmds)
    if status:
        status.begin(len(cmds))
    problems = set()
    errors = 0
    refused: dict[int, str] = {}
    for n, cmd in enumerate(cmds, 1):
        reply = rcon.command(cmd)
        if not reply.startswith(OK_REPLIES):
            problems.add(reply)
            errors += 1
            refused[n - 1] = reply
            if status:
                status.failed = True
        if status:
            status.progress(n)
        if pace > 0:
            time.sleep(pace / len(cmds))
    stats.log_blocks(cmds, label or (status.request if status else None), "rcon", refused)
    stats.log_event("blocks", label=label or (status.request if status else None),
                    transport="rcon", commands=len(cmds), errors=errors,
                    error_examples=sorted(problems)[:3],
                    seconds=round(time.time() - began, 2), pace=pace,
                    cells=stats.block_cells(cmds), **log)
    return len(cmds), problems


def take_snapshot(rcon: Rcon, cmds: list[str]):
    """What the cells `cmds` will change hold now, read from the saved world.
    None if there are too many, or the world's files are not on this machine."""
    region = Path(os.environ.get("WORLD_REGION_DIR") or worlds.region_dir())
    if not region.is_dir():
        return None
    rcon.command("save-all flush")  # always: hand-made changes must be in it too
    DIRTY.unlink(missing_ok=True)
    cells = ledger.snapshot(World(region), cmds)
    for cell in standing_markers() & set(cells or ()):
        cells[cell] = "air"  # our own beacon is not part of the world
    return cells


def run_with_status(rcon: Rcon, title: str, cmds: list[str], pace: float, pos,
                    say: str | None = None, record: dict | None = None,
                    by: str | None = None) -> tuple[int, set[str]]:
    """Send `cmds` with a beacon over the middle of the build's own site and
    boss bars naming what was asked. With `record` (origin, facing, spec), the
    build is entered in the ledger with what it replaced, so it can be undone,
    and with who built it: `by`, else the one agent at work, for its credit book."""
    site = site_of(cmds)

    def remember(key=None):
        """Every step of one build is one entry, named after what was asked for it.
        The build list itself says which build a step joins, so builders working
        side by side never split or swap each other's entries."""
        if record is None or not site:
            return None
        joined = ledger.recent(key)
        return ledger.record(site, take_snapshot(rcon, cmds), name=key or title, say=say,
                             into=joined and joined["id"], **record)["id"]

    # The shared request is locked only while it is read and saved, not while the
    # blocks go in, so builders working side by side place at the same time.
    with locked():
        open_request = Status.attach(rcon)  # `bridge status start` already showed the ask
        if open_request:
            key = say or open_request.request  # several builds may be under way at once
            if record is not None and site:
                open_request.entries[key] = remember(key)
                credit(open_request.entries[key], by, open_request.agents)
            open_request.save()
    if open_request:
        open_request.batch = site  # particles over what goes in now
        sent, problems = send(rcon, cmds, pace, open_request, label=title, say=say,
                              request=key, entry=open_request.entries.get(key), site=site)
        with locked():  # read again: others may have changed it while this placed
            now = Status.attach(rcon)
            if now:
                now.failed = now.failed or bool(problems)
                now.blocks += sum(n for b, n in stats.block_cells(cmds).items() if b not in ("air", "cave_air"))
                if site:  # the beacon over what now stands there: its own request's beacon
                    now.cover(site, key, live.ground(),
                              request=now.owners.get(agent_id(by)) if by else None)
                now.save()  # keeps a failure and the beacon's cells for `status done`
        return sent, problems
    entry = remember(say)
    credit(entry, by, {})
    origin = marker_over(site) if site else tuple(math.floor(v) for v in pos)
    with Status(rcon, say or title, origin) as status:
        status.located, status.batch = True, site
        sent, problems = send(rcon, cmds, pace, status, label=title, say=say, site=site, entry=entry)
        if site:
            status.cover(site, ground=live.ground())
        if problems:
            status.note = min(problems)
        return sent, problems


def credit(entry_id: int | None, by: str | None, agents: dict, index: Path | None = None) -> None:
    """Add who built this step to its entry's crew: `by`, else the one agent
    at work now (with several at once, only `--by` can say which)."""
    helpers = [a for a in agents if a != "claude"]
    who = by or (helpers[0] if len(helpers) == 1 else None)
    if not entry_id or not who:
        return
    # The build list keeps only the newest entries; this record of who placed what is kept for good.
    stats.log_event("credit", entry=entry_id, by=who, signed=bool(by))
    entry = next((e for e in ledger.entries(index) if e["id"] == entry_id), None)
    if entry is not None and who not in entry.get("crew", []):
        ledger.update(entry_id, index, crew=entry.get("crew", []) + [who])


def box_lines(boxes: list[Box]) -> str:
    return "\n".join(" ".join(map(str, box)) for box in boxes)


def place_boxes(rcon: Rcon, args, name: str, boxes: list[Box], spec: str,
                what: str = "Built") -> None:
    """Build local boxes where the placement arguments say, and report."""
    _, pos, origin, facing, forward, where = placement(rcon, args)
    try:
        cmds = [world_command(c) for c in fill_commands(boxes, origin, forward)]
    except ValueError as e:
        raise SystemExit(f"{name}: {e}") from e
    sent, problems = run_with_status(
        rcon, name, cmds, args.pace, pos, args.say,
        record={"origin": origin, "facing": facing, "spec": spec}, by=getattr(args, "by", None))
    frame = "" if args.at else f", origin {origin[0]} {origin[1]} {origin[2]}"
    print(f"{what} {name} {where}{frame}, facing {facing} ({sent} fills)")
    if problems:
        print(f"{len(problems)} distinct errors, e.g.: {min(problems)}")
        sys.exit(1)


FORCED = re.compile(r"\[(-?\d+), (-?\d+)\]")


def forced_chunks(rcon) -> set[tuple[int, int]]:
    """The chunks force-loaded right now (anyone's: a builder's loop may hold some)."""
    return {(int(a), int(b)) for a, b in FORCED.findall(rcon.command("forceload query"))}


@contextlib.contextmanager
def held_loaded(rcon, xz_cells, tries: int = 100):
    """Keep every chunk under `xz_cells` loaded while blocks go in, so none is
    refused with "That position is not loaded" when it unloads part way. Only
    the chunks this added are released after; ones already forced stay."""
    chunks = {(x >> 4, z >> 4) for x, z in xz_cells}
    if not chunks:
        yield
        return
    before = forced_chunks(rcon)
    added = sorted(chunks - before)
    for cx, cz in added:
        rcon.command(f"forceload add {cx * 16} {cz * 16}")
    for _ in range(tries):
        if all(rcon.command(f"execute if loaded {cx * 16} 64 {cz * 16}").startswith("Test passed")
               for cx, cz in sorted(chunks)[:: max(1, len(chunks) // 8)]):
            break
        time.sleep(0.1)
    try:
        yield
    finally:
        for cx, cz in added:
            rcon.command(f"forceload remove {cx * 16} {cz * 16}")
