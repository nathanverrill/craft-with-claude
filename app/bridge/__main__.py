"""Craft with Claude bridge CLI. Claude Code runs it from the repo root (its
settings put app/ on PYTHONPATH); from a terminal, run it inside app/.
Wherever it is started, it works inside app/: server/, builds/, out/ and .env
are there. A spec or command file is found from where you ran the command.

    python3 -m bridge cmd "tp @me 100 80 -40"              # any server command; @me is who asks
    python3 -m bridge pose [player]                        # position, facing, block looked at
    python3 -m bridge go castle                            # teleport to a build from the list

    python3 -m bridge builds                               # the parametric builds
    python3 -m bridge build eiffel --distance 20 height=120 [--preview]
    python3 -m bridge spec - --look <<< "cyl 0 0 0 4 12 stone hollow"  # boxes and shapes, see parse_spec
    python3 -m bridge spec car.json --at X Y Z --facing north
    python3 -m bridge run out/build.txt [--dry-run] [--pace 60]        # a generated command file

    python3 -m bridge list                                 # what has been built, newest last
    python3 -m bridge undo [name]                          # put back what a build replaced
    python3 -m bridge again [name] --look                  # build it once more somewhere else

    python3 -m bridge status start "<what was asked>" --look --doing "designing it" --eta 2
    python3 -m bridge status agent scar "shaping the land" # a bar for what one agent is doing
    python3 -m bridge status done "<the answer in a sentence>"

    python3 -m bridge survey --distance 10 --width 48 --depth 48 [--name site]
    python3 -m bridge export name X1 Y1 Z1 X2 Y2 Z2        # save a box to builds/name.nbt
    python3 -m bridge place name X Y Z                     # place builds/name.nbt there

    python3 -m bridge mural art/water-lilies.jpg --width 128 --distance 20   # an artwork, block for pixel

    python3 -m bridge world                                # which world is active, and the others
    python3 -m bridge world new v3                         # switch to a fresh world-v3
    python3 -m bridge world load v2                        # switch back to world-v2
    python3 -m bridge world save [--as world-v2]           # archive the active world to backups/
"""

import sys

if sys.version_info < (3, 11):  # as declared in app/pyproject.toml
    sys.exit("Craft with Claude needs Python 3.11 or newer; this is " + sys.version.split()[0] + ".")

import argparse
import inspect
import json
import math
import os
import re
import secrets
import shutil
import socket
import time
from datetime import datetime
from pathlib import Path

from . import ledger, live, stats, worlds
from .builds import BUILDS
from .geometry import (
    FACINGS,
    MAX_Y,
    MIN_Y,
    Box,
    by_layer,
    cell_commands,
    check_command,
    facing_from_yaw,
    fill_edge,
    fill_commands,
    footprint,
    local_to_world,
    origin_in_front,
    shape_boxes,
    world_command,
)
from .rcon import Rcon, RconError
from .region import World
from .settings import number
from .status import (
    THINKING,
    Status,
    in_background,
    lift,
    locked,
    marker_over,
    run_ticker,
    site_of,
    standing_markers,
)
from .structure import export_box
from .survey import front_view, png, summary, survey, top_view

APP = Path(__file__).resolve().parent.parent  # the app folder
START = Path.cwd()  # where the command was run, for the paths it is given and shown
BUILDS_DIR = Path("builds")  # saved builds, gitignored
OK_REPLIES = ("Successfully filled", "No blocks were filled", "Changed the block",
              "Could not set the block")

NUM = r"(-?\d+(?:\.\d+)?(?:[eE]-?\d+)?)"
# Only these shapes are ever placed into a server command.
PLAYER_NAME = re.compile(r"\.?[A-Za-z0-9_]{1,32}")
BLOCK_ID = re.compile(r"[a-z0-9_:]+(\[[a-z0-9_=,]+\])?")


def load_env(path: Path = Path(".env")) -> None:
    """Read KEY=VALUE lines from .env without overriding real env vars."""
    if not path.exists():
        return
    for line in path.read_text().splitlines():
        key, sep, value = line.partition("=")
        if sep and not key.strip().startswith("#"):
            os.environ.setdefault(key.strip(), value.strip())


def shown(path) -> str:
    """A path inside app/ as the caller should type it."""
    return os.path.relpath(APP / path, START)


DIRTY = Path("out/.world-changed")  # touched when the bridge changes the world


def mark_changed() -> None:
    DIRTY.parent.mkdir(exist_ok=True)
    DIRTY.touch()


def flush_if_changed(rcon: Rcon, force: bool = False) -> None:
    """`save-all flush` so the region files are current, but only if the bridge
    changed the world since the last flush: every flush prints a message to
    operators in chat. Edits made by hand in the game are not seen: pass --flush."""
    if force or DIRTY.exists() or not any(DIRTY.parent.glob("*.json")):
        rcon.command("save-all flush")
        DIRTY.unlink(missing_ok=True)


def connect() -> Rcon:
    return Rcon(
        os.environ.get("RCON_HOST", "127.0.0.1"),
        int(os.environ.get("RCON_PORT", "25575")),
        os.environ.get("RCON_PASSWORD", ""),
    )


ENV = Path(".env")


def set_env(key: str, value: str, path: Path = ENV) -> None:
    """Set KEY=value in .env, replacing an empty or existing line for KEY."""
    lines = path.read_text().splitlines() if path.exists() else []
    for i, line in enumerate(lines):
        if line.partition("=")[0].strip() == key:
            lines[i] = f"{key}={value}"
            break
    else:
        lines.append(f"{key}={value}")
    path.write_text("\n".join(lines) + "\n")
    path.chmod(0o600)


def lan_ip() -> str | None:
    """This computer's address on the local network, or None if it has none.
    Choosing a route for a UDP socket sends nothing. BRIDGE_LAN_IP overrides
    it (the offline proof sets it, since its sandbox refuses even that)."""
    if os.environ.get("BRIDGE_LAN_IP"):
        return os.environ["BRIDGE_LAN_IP"]
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.connect(("192.0.2.1", 9))  # a reserved test address
            return sock.getsockname()[0]
    except OSError:
        return None


IPV4 = re.compile(r"\d+\.\d+\.\d+\.\d+")


JOIN = Path("JOIN.txt")  # how to join, for the person to open: kept out of command output


def cmd_setup(path: Path = ENV, example: Path = Path(".env.example"), ip=lan_ip,
              join: Path = JOIN) -> None:
    """Make or refresh .env: a generated RCON password the first time, and
    this computer's LAN address for Bedrock players (kept current, unless a
    host name was put there by hand). The password and the address are never
    printed: how to join is written to JOIN.txt for the person to open."""
    if not path.exists():
        path.write_text(example.read_text())
    text = path.read_text()
    if not re.search(r"^RCON_PASSWORD=(?!change-me$).+", text, re.MULTILINE):
        set_env("RCON_PASSWORD", secrets.token_hex(24), path)
        print("Made app/.env with a new RCON password.")
    found = re.search(r"^BEDROCK_ADDRESS=(.*)$", text, re.MULTILINE)
    now, here = (found.group(1).strip() if found else ""), ip()
    if here and here != now and (not now or IPV4.fullmatch(now)):
        set_env("BEDROCK_ADDRESS", here, path)
        print("This computer's network address is set." if not now else
              "This computer's network address changed: restart the server.")
        now = here
    join.write_text(
        "How to join your world\n\n"
        "Java Edition, on this computer: add the server dev.craftwithclaude.com\n"
        + (f"Bedrock (phone, tablet, Windows): add a server with address {now}, port 19132\n"
           if now else "Bedrock: this computer has no network address yet.\n"))
    print("How to join is in app/JOIN.txt (open it yourself; it is not shown here).")


def online_players(rcon: Rcon) -> list[str]:
    """Names from the server's `list` reply: "There are 2 of a max of 20 players online: a, b"."""
    return [p.strip() for p in rcon.command("list").partition(":")[2].split(",") if p.strip()]


def resolve_player(rcon: Rcon, name: str | None, remember: Path | None = None) -> str:
    """Explicit name, else the first MC_PLAYER name that is online,
    else the only player online. With `remember` (the .env file) and no
    MC_PLAYER set yet, that only player becomes MC_PLAYER from now on."""
    if name:
        return name
    online = online_players(rcon)
    for preferred in os.environ.get("MC_PLAYER", "").split(","):
        if preferred.strip() in online:
            return preferred.strip()
    if len(online) == 1:
        if remember and not os.environ.get("MC_PLAYER", "").strip() \
                and PLAYER_NAME.fullmatch(online[0]):
            set_env("MC_PLAYER", online[0], remember)
        return online[0]
    raise RconError(
        f"Can't tell who 'me' is ({len(online)} players online). "
        "Set MC_PLAYER in app/.env or pass a player name."
    )


def player_view(rcon: Rcon, player: str):
    """Return ((x, y, z), yaw, pitch) for an online player."""
    if not PLAYER_NAME.fullmatch(player):
        raise RconError(f"'{player}' is not a valid player name")
    pos = re.findall(NUM + "d", rcon.command(f"data get entity {player} Pos"))
    rot = re.findall(NUM + "f", rcon.command(f"data get entity {player} Rotation"))
    if len(pos) != 3 or len(rot) != 2:
        raise RconError(f"Player '{player}' is not online")
    return tuple(float(v) for v in pos), float(rot[0]), float(rot[1])


def player_pose(rcon: Rcon, player: str):
    """Return ((x, y, z), yaw) for an online player."""
    pos, yaw, _ = player_view(rcon, player)
    return pos, yaw


EYE = 1.62  # eye height of a standing player
REACH = 320  # BRIDGE_LOOK_REACH: blocks a look is followed


def look_reach() -> int:
    return number("BRIDGE_LOOK_REACH", REACH, 1)


def look_target(rcon: Rcon, pos, yaw: float, pitch: float, reach: int | None = None):
    """Follow the player's line of sight to the first block that is not air,
    water or a plant. Returns (the block hit, the empty cell just before it),
    or None if nothing loaded is in the way."""
    yr, pr = math.radians(yaw), math.radians(pitch)
    step = (-math.sin(yr) * math.cos(pr), -math.sin(pr), math.cos(yr) * math.cos(pr))
    eye = (pos[0], pos[1] + EYE, pos[2])
    before = tuple(math.floor(v) for v in eye)
    for i in range(1, (reach or look_reach()) * 4):
        cell = tuple(math.floor(e + d * i / 4) for e, d in zip(eye, step))
        if cell == before:
            continue
        if cell[1] < MIN_Y or (cell[1] > MAX_Y and step[1] >= 0):
            return None
        if cell[1] <= MAX_Y:
            reply = rcon.command("execute unless block {} {} {} #minecraft:replaceable"
                                 .format(*cell))
            if reply.startswith("Test passed"):
                return cell, before
            if not reply.startswith("Test failed"):
                return None  # not loaded: too far to see
        before = cell
    return None


def placement(rcon: Rcon, args):
    """Where a build goes and which way it faces, from --on, --at, --look or
    --distance. Returns (player, pos, origin, facing, forward, words for it)."""
    player = resolve_player(rcon, args.player)
    pos, yaw, pitch = player_view(rcon, player)
    facing, forward = facing_from_yaw(yaw)
    if args.on:  # in the frame of something built before
        entry = ledger.find(args.on)
        if not entry or not entry.get("origin"):
            raise SystemExit(f"No build called '{args.on}' with a known origin. Try: bridge list")
        origin, facing = tuple(entry["origin"]), entry["facing"]
        return player, pos, origin, facing, dict(FACINGS)[facing], f"on {entry['name']}"
    if args.facing:
        facing, forward = args.facing, dict(FACINGS)[args.facing]
    if args.at:
        origin = tuple(args.at)
        return player, pos, origin, facing, forward, "at {} {} {}".format(*origin)
    if args.look:
        target = look_target(rcon, pos, yaw, pitch)
        if not target:
            raise SystemExit(f"{player} is not looking at anything within {look_reach()} blocks")
        origin = target[1]
        return player, pos, origin, facing, forward, f"where {player} is looking"
    origin = origin_in_front(pos, forward, args.distance)
    return player, pos, origin, facing, forward, f"{args.distance} blocks {facing} of {player}"


def parse_params(pairs: list[str]) -> dict:
    params = {}
    for pair in pairs:
        key, sep, value = pair.partition("=")
        if not sep:
            raise SystemExit(f"Expected key=value, got '{pair}'")
        if re.fullmatch(r"-?\d+", value):
            params[key] = int(value)
        elif BLOCK_ID.fullmatch(value):
            params[key] = value
        else:
            raise SystemExit(f"'{value}' is not a number or a block id")
    return params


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
                    say: str | None = None, record: dict | None = None) -> tuple[int, set[str]]:
    """Send `cmds` with a beacon over the middle of the build's own site and
    boss bars naming what was asked. With `record` (origin, facing, spec), the
    build is entered in the ledger with what it replaced, so it can be undone."""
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
            open_request.save()
    if open_request:
        sent, problems = send(rcon, cmds, pace, open_request, label=title, say=say,
                              request=key, entry=open_request.entries.get(key), site=site)
        with locked():  # read again: others may have changed it while this placed
            now = Status.attach(rcon)
            if now:
                now.failed = now.failed or bool(problems)
                if site:  # the beacon over what now stands there
                    now.cover(site, key, live.ground())
                now.save()  # keeps a failure and the beacon's cells for `status done`
        return sent, problems
    entry = remember(say)
    origin = marker_over(site) if site else tuple(math.floor(v) for v in pos)
    with Status(rcon, say or title, origin) as status:
        status.located = True
        sent, problems = send(rcon, cmds, pace, status, label=title, say=say, site=site, entry=entry)
        if site:
            status.cover(site, ground=live.ground())
        if problems:
            status.note = min(problems)
        return sent, problems


def box_lines(boxes: list[Box]) -> str:
    return "\n".join(" ".join(map(str, box)) for box in boxes)


def cmd_build(rcon: Rcon, args) -> None:
    if args.name not in BUILDS:
        raise SystemExit(f"Unknown build '{args.name}'. Available: {', '.join(BUILDS)}")
    try:
        boxes = BUILDS[args.name](**parse_params(args.params))
    except TypeError as e:
        raise SystemExit(f"Bad parameters for {args.name}: {e}") from e
    spec = box_lines(boxes)
    if args.preview:
        boxes = footprint(boxes)
        spec = box_lines(boxes)
    what = "Previewed footprint of" if args.preview else "Built"
    place_boxes(rcon, args, args.name, boxes, spec, what)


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
        record={"origin": origin, "facing": facing, "spec": spec})
    frame = "" if args.at else f", origin {origin[0]} {origin[1]} {origin[2]}"
    print(f"{what} {name} {where}{frame}, facing {facing} ({sent} fills)")
    if problems:
        print(f"{len(problems)} distinct errors, e.g.: {min(problems)}")
        sys.exit(1)


def cmd_survey(rcon: Rcon, args) -> None:
    """Write out/<name>.json plus top and front views of the area ahead."""
    if args.at:  # an exact spot, e.g. the --at that `status start` printed
        player = f"{args.at[0]} {args.at[1]} {args.at[2]}"
        facing = args.facing or "south"
        forward = dict(FACINGS)[facing]
        origin = tuple(args.at)
    else:
        player = resolve_player(rcon, args.player)
        pos, yaw = player_pose(rcon, player)
        facing, forward = facing_from_yaw(yaw)
        origin = origin_in_front(pos, forward, args.distance)
    flush_if_changed(rcon, args.flush)  # the survey reads the save on disk
    world = World(os.environ.get("WORLD_REGION_DIR") or worlds.region_dir())
    site = survey(world, origin, forward, args.width, args.depth)
    site.update(player=player, facing=facing, distance=args.distance)
    out = Path("out")
    out.mkdir(exist_ok=True)
    (out / f"{args.name}.json").write_text(json.dumps(site, separators=(",", ":")))
    (out / f"{args.name}.top.png").write_bytes(png(top_view(world, site)))
    (out / f"{args.name}.front.png").write_bytes(png(front_view(world, site)))
    stats.log_event("survey", name=args.name, width=args.width, depth=args.depth,
                    distance=args.distance, origin=origin, facing=facing, summary=summary(site))
    print(f"Surveyed {args.width}x{args.depth} starting {args.distance} blocks {facing} of "
          f"{player}, origin {origin[0]} {origin[1]} {origin[2]}: {summary(site)}")
    print("Wrote " + ", ".join(shown(out / f"{args.name}{ext}")
                               for ext in (".json", ".top.png", ".front.png")))


def cmd_export(rcon: Rcon, args) -> None:
    """Save a box of the world to builds/<name>.nbt."""
    flush_if_changed(rcon, args.flush)  # export reads the save on disk
    world = World(os.environ.get("WORLD_REGION_DIR") or worlds.region_dir())
    lo = tuple(map(min, args.corner1, args.corner2))
    hi = tuple(map(max, args.corner1, args.corner2))
    BUILDS_DIR.mkdir(exist_ok=True)
    path = BUILDS_DIR / f"{args.name}.nbt"
    path.write_bytes(export_box(world, lo, hi))
    stats.log_event("export", name=args.name, lo=lo, hi=hi, bytes=path.stat().st_size)
    print(f"Saved {lo} to {hi} as {shown(path)}")


def cmd_place(rcon: Rcon, args) -> None:
    """Place builds/<name>.nbt with its low corner at the given position.

    /place template only reads structures from a datapack, so one is made for
    the moment of placing and removed straight after. Nothing is left in the
    world: the result is ordinary blocks.
    """
    source = BUILDS_DIR / f"{args.name}.nbt"
    if not source.exists():
        raise SystemExit(f"No saved build at {shown(source)}")
    pack = Path(os.environ.get("PACK_DIR") or worlds.pack_dir())
    structures = pack / "data" / "minecraft" / "structure"
    structures.mkdir(parents=True, exist_ok=True)
    (pack / "pack.mcmeta").write_text(
        '{"pack":{"pack_format":99,"description":"temporary build placement"}}')
    (structures / source.name).write_bytes(source.read_bytes())
    x, y, z = args.position
    mark_changed()
    try:
        rcon.command("reload")
        for _ in range(20):  # the reload finishes in the background: try until the template is there
            reply = rcon.command(f"place template minecraft:{args.name} {x} {y} {z}")
            if "not found" not in reply.lower() and "unknown" not in reply.lower():
                break
            time.sleep(0.5)
        stats.log_event("place", name=args.name, at=(x, y, z), reply=reply)
        stats.log_blocks([f"place template minecraft:{args.name} {x} {y} {z}"], args.name, "rcon",
                         {0: reply} if "not found" in reply.lower() or "unknown" in reply.lower() else {})
        print(reply)
    finally:
        shutil.rmtree(pack)
        rcon.command("reload")




def on_the_ground(cell, ground=None) -> tuple[int, int, int]:
    """The cell just over the highest block below `cell` (a spot ahead of a
    flying player is in the air); `cell` itself without a live connection."""
    ground = ground if ground is not None else live.ground()
    x, y, z = cell
    try:
        top = ground(x, z) if ground else None
    except Exception:  # noqa: BLE001
        top = None
    return (x, top + 1, z) if top is not None and top + 1 < y else tuple(cell)


def marker_spot(rcon: Rcon, cell) -> tuple[int, int, int]:
    """Where the beacon goes for `cell`, the empty cell over the ground: on
    the surface there (BRIDGE_BEACON_LIFT higher), lower under a cave roof or
    ceiling so it still fits in the air there."""
    x, y, z = cell
    up = lift()
    for k in range(1, up + 3):
        if not rcon.command(f"execute if block {x} {y + k} {z} #minecraft:replaceable").startswith("Test passed"):
            return x, y + max(0, k - 3), z  # room for the base, the beacon and its glass
    return x, min(y + up, MAX_Y - 2), z


TICKER = Path("out/ticker.pid")


def start_ticker() -> None:
    """Start the background process that keeps the claude bar moving, unless
    one is already running. It ends by itself when the request closes."""
    try:
        os.kill(int(TICKER.read_text()), 0)
        return  # still alive
    except (OSError, ValueError):
        pass
    sys.stdout.flush()
    if not in_background():
        return
    try:
        TICKER.write_text(str(os.getpid()))
        with connect() as rcon:
            run_ticker(rcon)
    finally:
        TICKER.unlink(missing_ok=True)
        os._exit(0)


# Prompts about the project, not the game: these are not shown in the game.
DEV_WORDS = re.compile(
    r"\b(commit|commits|push|merge|branch|pull request|pr|git|tests?|pytest|lint|code|refactor|"
    r"readme|docs?|documentation|claude\.md|memory|artifact|report|reports|stats|tokens?|"
    r"benchmark|logs?|python|script|plugin|install|docker|config|settings|hooks?|feature|"
    r"function|bug|error|agents?|effort|model|deploy|release|repo|repository)\b", re.IGNORECASE)
# ...unless they also say where in the game something should happen
GAME_PLACES = re.compile(
    r"in front of me|where i'?m looking|next to me|behind me|around me|on top of|take me|"
    r"teleport|\btp\b|give me|my left|my right|over there", re.IGNORECASE)


def is_game_request(prompt: str) -> bool:
    """Whether a prompt is for the game (shown on the status bar at once) or
    about the project (commits, docs, reports: not shown)."""
    return bool(GAME_PLACES.search(prompt)) or not DEV_WORDS.search(prompt)


def cmd_heard() -> None:
    """Called by the prompt hook the moment a request arrives: show it in the
    game at once, before any thinking. Reads the hook's JSON from stdin, says
    nothing, and never fails (no server or nobody online is fine)."""
    from . import cadence
    arrived = time.time()  # the clock every result of this request is shown on
    try:
        prompt = " ".join(str(json.load(sys.stdin).get("prompt", "")).split())
    except ValueError:
        return
    if not prompt or prompt.startswith(("/", "<", "[")):
        return  # a command, or a note from an agent or the system: not a request
    cadence.mark_arrival(arrived)
    from . import fast
    only = os.environ.get("CRAFT_LANGUAGE", "").lower()
    if only and is_game_request(prompt):  # learning a language: the model judges each game request
        name = only.capitalize()
        print(f"{name}-only mode, for learning {name}. Do a request only if it is in {name}. If it is not, "
              f"do nothing in the game: reply with how to say it in {name}. After doing a {name} request, "
              f"reply in {name} with the English in brackets, and if the {name} had a mistake, give the "
              "right way to say it, kindly.")
    elif not only and fast.match(prompt):  # a known phrase: do it now, before the model has read it
        began = time.time()
        try:
            with connect() as rcon:
                done = fast.run(rcon, resolve_player(rcon, None, ENV), prompt, look_target, player_view,
                                t0=arrived)
        except (RconError, OSError) as e:
            done = None
            stats.log_event("fast", prompt=prompt[:500], error=str(e)[:200])
        if done:
            stats.log_event("fast", prompt=prompt[:500], done=done, seconds=round(time.time() - began, 2))
            if fast.blocks_model():  # done: no model needed, so none is asked
                fast.remember_untold(prompt, done)  # told to the model with its next prompt
                print(json.dumps({"decision": "block", "reason": "Done in the game: " + "; ".join(done) + "."}))
                return
            print("Already done in the game by the fast path (do not do it again): " + "; ".join(done)
                  + ". Reply in one short sentence that it is done.")
            return
    if untold := fast.take_untold():  # what the fast path did while the model was not asked
        print("Since your last turn, the fast path did these in the game, without you (they are "
              "in `bridge list` and can be undone): " + " | ".join(untold))
    if not is_game_request(prompt):
        stats.log_event("heard", prompt=prompt[:500], shown=False, game=False)
        return  # about the project, not the game: nothing to show in it
    shown_in_game = False
    try:
        with connect() as rcon:
            player = resolve_player(rcon, None, ENV)  # only if someone is there to see it
            with locked():
                status = Status.attach(rcon)
                if status and status.helpers:
                    return  # a build is under way: its bars stay as they are
                if status:
                    status.rename(prompt)
                else:
                    from .status import clear_alerts
                    clear_alerts(rcon)  # an earlier failure's "!" goes when a new request comes
                    status = Status(rcon, prompt, (0, 0, 0))
                    status.start(place_marker=False)
                    # Up at once over the crosshair (or ahead, at the sky) so the player sees
                    # something is happening; it moves to the build's site once that is known.
                    pos, yaw, pitch = player_view(rcon, player)
                    target = look_target(rcon, pos, yaw, pitch)
                    if target:
                        status.move(marker_spot(rcon, target[1]))
                    else:
                        _, forward = facing_from_yaw(yaw)
                        x, y, z = origin_in_front(pos, forward, 4)
                        status.move((x, y + 2, z))
                status.agent("claude", THINKING)
                status.save()
                shown_in_game = True
        start_ticker()
    except (RconError, OSError):
        pass
    finally:
        stats.log_event("heard", prompt=prompt[:500], shown=shown_in_game)


LOOKING = ("list", "tps", "data get", "bossbar", "title", "tellraw", "execute as", "forceload query")


def changed_in_game_since(t0: float | None) -> bool:
    """Whether anything reached the game after t0: a command that changes it, placed blocks,
    or a fast phrase done (looking, the status bar and messages do not count)."""
    if t0 is None:
        return True  # no clock to judge by: do not call it a failure
    try:
        lines = stats.EVENTS.read_text().splitlines()[-400:]
    except OSError:
        return True
    for line in reversed(lines):
        try:
            e = json.loads(line)
            t = datetime.fromisoformat(e["ts"].replace("Z", "+00:00")).timestamp()
        except (ValueError, KeyError):
            continue
        if t < t0:
            break
        if e.get("kind") == "blocks" or (e.get("kind") == "fast" and e.get("done")):
            return True
        if e.get("kind") == "cmd" and not str(e.get("command", "")).startswith(LOOKING):
            return True
    return False


def last_reply() -> str:
    """The model's last words this turn, from the Stop hook's input (its transcript)."""
    try:
        if sys.stdin.isatty():
            return ""
        hook = json.load(sys.stdin)
        text = hook.get("last_assistant_message") or ""
        if not text and hook.get("transcript_path"):
            for line in reversed(Path(hook["transcript_path"]).read_text().splitlines()[-50:]):
                row = json.loads(line)
                if row.get("type") == "assistant":
                    parts = [c.get("text", "") for c in row["message"].get("content", []) if c.get("type") == "text"]
                    if any(p.strip() for p in parts):
                        text = " ".join(parts)
                        break
        return " ".join(str(text).split())[:160]
    except (ValueError, OSError, KeyError, AttributeError):
        return ""


def cmd_status(rcon: Rcon, args) -> None:
    """Open, update and close the on-screen status of a request with many steps."""
    stats.log_event("status", step=args.step, text=" ".join(args.text) or None,
                    doing=args.doing, eta=args.eta)
    if args.step == "start":
        text = " ".join(args.text)
        with locked():
            status = Status.attach(rcon)  # the prompt hook may have opened it already
            busy = status and status.helpers
            if busy and text:  # earlier work still under way: its bars stay, the title moves on
                print(f"Still under way: {status.request} ({', '.join(sorted(status.helpers))}); "
                      "the bar now names this request.")
                status.take_over(text)
            elif status and text:
                status.rename(text)
            elif not status:
                if not text:
                    raise SystemExit('status start needs what was asked: '
                                     'status start "<the request>"')
                status = Status(rcon, text, (0, 0, 0))
                status.start(place_marker=False)
            if args.doing:
                status.agent("claude", args.doing, args.eta)
            if args.on or args.at or args.look or args.distance is not None:
                _, _, origin, facing, _, where = placement(rcon, args)
                if args.distance is not None and not (args.on or args.at or args.look):
                    origin = on_the_ground(origin)  # a player flying: the build starts on the ground below
                # Over the spot, before anything is built: this is where it will be.
                status.move(marker_spot(rcon, origin))
                print("Beacon is up {}. Build there with: --at {} {} {} --facing {}"
                      .format(where, *origin, facing))
            status.save()
        if "claude" in status.agents:
            start_ticker()
        return
    if args.step == "end":  # the turn is over: close whatever is still open
        from . import cadence
        with locked():
            status = Status.attach(rcon)
            if status and status.helpers:
                return  # agents are still at work in the background: not over yet
            Status.forget()
        if status and (status.site or status.failed):
            status.finish()
        elif status and not changed_in_game_since(cadence.arrival()):
            # A request for the game ended with nothing done in it: that is a failure the
            # model did not report. Say so, with the model's own last words as the reason.
            status.finish(failed=True, note=last_reply() or "nothing was done in the game")
        elif status:
            status.dismiss()
        return
    with locked():
        status = Status.attach(rcon)
        if not status:
            if args.step == "fail":  # nothing open, but a failure is still shown
                from .status import alert
                note = " ".join(args.text)
                alert(rcon, note)
                rcon.command("tellraw @a " + json.dumps({"text": "! Claude: " + (note or "it failed"),
                                                         "color": "red"}))
                return
            raise SystemExit("No status is showing. Open one with: status start \"<the request>\"")
        if args.step == "at":
            status.move(tuple(int(v) for v in args.text[:3]))
            status.save()
        elif args.step == "agent":
            name, *doing = args.text
            if not doing:
                status.agent_done(name)
            else:
                status.agent(name, " ".join(doing), args.eta)
            status.save()
            start_ticker()
        elif status.helpers and not args.force:
            # Agents are still at work (perhaps another session's): only say it.
            note = " ".join(args.text)
            if note:
                rcon.command("tellraw @a " + json.dumps({"text": "Claude: " + note,
                             "color": "red" if args.step == "fail" else "green"}))
            if not any(status.owners.get(a) == status.request for a in status.helpers):
                if "claude" in status.agents:
                    status.agent_done("claude")
                status.settle(closing=True)  # this request is over: name one still going
                status.save()
            print("Not closed: still working: " + ", ".join(sorted(status.agents))
                  + ". Remove each with `status agent <name>` first, or use --force.")
            return
        else:
            Status.forget()
    if args.step in ("done", "fail"):  # the text, if any, is the line for chat
        status.finish(failed=args.step == "fail", note=" ".join(args.text))


FILL_MODE = re.compile(r"hollow|outline|keep|destroy|replace [a-z0-9_:]+(\[[a-z0-9_=,]+\])?")


def spec_box(lo, hi, block: str, mode: str = "") -> Box:
    block = block.removeprefix("minecraft:")
    if len(lo) != 3 or len(hi) != 3 or not all(type(v) is int for v in [*lo, *hi]):
        raise ValueError("from/to must be three whole numbers")
    if not BLOCK_ID.fullmatch(block):
        raise ValueError(f"'{block}' is not a block id")
    if mode:
        if not FILL_MODE.fullmatch(mode):
            raise ValueError(f"'{mode}' is not hollow, outline, keep, destroy or replace <block>")
        if max(abs(a - b) for a, b in zip(lo, hi)) >= (edge := fill_edge()):
            raise ValueError(f"a box with '{mode}' must be at most {edge} blocks a side")
        block = f"{block} {mode}"
    return Box(*lo, *hi, block)


SHAPES = ("cyl", "sphere", "dome", "pyramid", "line")


def parse_spec(text: str, name: str = "build") -> tuple[str, list[Box]]:
    """Boxes from a spec. Positions are whole numbers in the player's frame
    (right, up, forward from the build origin). Two forms:

    Lines, the short one, one box or shape per line. A first line starting
    with # is the name.
        r1 u1 f1 r2 u2 f2 block [mode]   mode: hollow, outline, keep, destroy, replace <block>
        cyl r u f radius height block [hollow]
        sphere r u f radius block [hollow]      dome ... is its upper half
        pyramid r1 u f1 r2 f2 block [hollow]    a stepped roof over that rectangle
        line r1 u1 f1 r2 u2 f2 block

    JSON: {"name": "...", "boxes": [{"from": [r, u, f], "to": [r, u, f],
    "m": "stone", "mode": "hollow"}]}.
    """
    boxes = []
    if text.lstrip().startswith("{"):
        spec = json.loads(text)
        name = str(spec.get("name", name))
        for b in spec["boxes"]:
            boxes.append(spec_box(b["from"], b["to"], b["m"], b.get("mode", "")))
    else:
        for n, line in enumerate(text.splitlines(), 1):
            line = line.strip()
            if line.startswith("#"):
                if not boxes and n == 1:
                    name = line.lstrip("# ") or name
                continue
            if not line:
                continue
            try:
                parts = line.split()
                if parts[0] in SHAPES:
                    kind, *rest = parts
                    hollow = rest[-1] == "hollow"
                    *nums, block = rest[:-1] if hollow else rest
                    block = block.removeprefix("minecraft:")
                    if not BLOCK_ID.fullmatch(block):
                        raise ValueError(f"'{block}' is not a block id")
                    boxes += shape_boxes(kind, [int(v) for v in nums], block, hollow)
                    continue
                if len(parts) < 7:
                    raise ValueError("expected: r1 u1 f1 r2 u2 f2 block [mode]")
                nums = [int(v) for v in parts[:6]]
                boxes.append(spec_box(nums[:3], nums[3:], parts[6], " ".join(parts[7:])))
            except ValueError as e:
                raise ValueError(f"line {n}: {e}") from e
    if not boxes:
        raise ValueError("no boxes")
    return name, boxes


def spec_boxes(path: str) -> tuple[str, str, list[Box]]:
    """Read a box spec from a file, or from stdin when `path` is "-".
    Returns (name, the spec's text, boxes)."""
    try:
        text = sys.stdin.read() if path == "-" else Path(path).read_text()
        name, boxes = parse_spec(text, "build" if path == "-" else Path(path).stem)
    except (OSError, ValueError, KeyError, TypeError) as e:
        raise SystemExit(f"{path}: {e}") from e
    return name, text, boxes


def cmd_spec(rcon: Rcon, args) -> None:
    """Build a box spec in front of the player, or wherever the arguments say."""
    name, text, boxes = spec_boxes(args.file)
    place_boxes(rcon, args, name, boxes, text)


def cmd_again(rcon: Rcon, args) -> None:
    """Build something from the ledger once more, somewhere else."""
    entry = ledger.find(args.name)
    if not entry or not entry.get("spec"):
        raise SystemExit("Nothing to repeat: only builds made with `build` or `spec` can be. "
                         "Try: bridge list")
    _, boxes = parse_spec(entry["spec"], entry["name"])
    place_boxes(rcon, args, entry["name"], boxes, entry["spec"])


YAWS = {"south": 0, "west": 90, "north": 180, "east": -90}


def cmd_go(rcon: Rcon, args) -> None:
    """Teleport the player to a build from the ledger: a few blocks in front of
    it, facing it (or on top of it, if it has no known front)."""
    entry = ledger.find(args.name)
    if not entry:
        raise SystemExit("No such build. Try: bridge list")
    player = resolve_player(rcon, args.player)
    if not PLAYER_NAME.fullmatch(player):
        raise RconError(f"'{player}' is not a valid player name")
    if entry.get("origin"):
        fx, fz = dict(FACINGS)[entry["facing"]]
        x, y, z = entry["origin"]
        spot = f"{x - 4 * fx + 0.5} {y} {z - 4 * fz + 0.5} {YAWS[entry['facing']]} 0"
    else:
        (x1, _, z1), (x2, y2, z2) = entry["lo"], entry["hi"]
        spot = f"{(x1 + x2) // 2 + 0.5} {y2 + 1} {(z1 + z2) // 2 + 0.5}"
    print(rcon.command(f"tp {player} {spot}"))


def cmd_undo(rcon: Rcon, args) -> None:
    """Put back what a build replaced (the newest build, or the one named)."""
    entry = ledger.find(args.name)
    if not entry:
        raise SystemExit("Nothing to undo. Try: bridge list")
    if not entry.get("undo"):
        raise SystemExit(f"{entry['name']} was too big to keep an undo for. "
                         "Restore a backup from backups/ instead.")
    cmds = []
    for path in reversed(entry["undo"]):  # the last step first
        cmds += cell_commands(ledger.load_cells(ledger.undo_path(path)))
    try:
        pos, _ = player_pose(rcon, resolve_player(rcon, args.player))
    except RconError:
        sent, problems = send(rcon, cmds, 0, label=f"Undo {entry['name']}")
    else:
        sent, problems = run_with_status(rcon, f"Undo {entry['name']}", cmds, 0, pos)
    stats.log_event("undo", name=entry["name"], entry=entry["id"], ok=not problems,
                    errors=len(problems))
    if problems:  # keep the entry and its snapshot so the undo can be run again
        print(f"Undo of {entry['name']} (#{entry['id']}) did not finish: "
              f"{len(problems)} distinct errors, e.g.: {min(problems)}. "
              "It is still in the list; run the undo again once that is fixed "
              "(\"not loaded\" means no player is near it).")
        sys.exit(1)
    ledger.remove(entry["id"])
    print(f"Undid {entry['name']} (#{entry['id']}): put back {sent} boxes of blocks")


def read_commands(path: str) -> list[str]:
    """Commands from a generated file, refusing anything but fill/setblock."""
    cmds = []
    for n, line in enumerate(Path(path).read_text().splitlines(), 1):
        line = line.strip().removeprefix("/")
        if not line or line.startswith("#"):
            continue
        problem = check_command(line)
        try:
            line = world_command(line) if not problem else line
        except ValueError as e:
            problem = str(e)
        if problem:
            raise SystemExit(f"{path}:{n}: {problem}: {line[:80]}")
        cmds.append(line)
    return cmds


def cmd_run(args) -> None:
    cmds = read_commands(args.file)
    if args.dry_run:
        print(f"{len(cmds)} commands checked, nothing sent")
        return
    with connect() as rcon:
        try:
            pos, _ = player_pose(rcon, resolve_player(rcon, args.player))
        except RconError:
            sent, problems = send(rcon, cmds, args.pace,  # nobody to show the beacon to
                                  label=Path(args.file).stem, file=shown(args.file))
        else:
            sent, problems = run_with_status(rcon, Path(args.file).stem, cmds, args.pace,
                                             pos, args.say, record={})
    print(f"Ran {sent} commands from {args.file}")
    if problems:
        print(f"{len(problems)} distinct errors, e.g.: {min(problems)}")
        sys.exit(1)


def cmd_cube(rcon: Rcon, args) -> None:
    """Write what a cube holds now as a grid a builder can edit and `put` back."""
    from . import cube
    forward = dict(FACINGS)[args.facing]
    flush_if_changed(rcon, args.flush)  # reads the save on disk
    world = World(os.environ.get("WORLD_REGION_DIR") or worlds.region_dir())
    at = list(args.at)
    cells = cube.from_world(world, at, forward, args.size)
    grid = cube.to_grid(args.size, cells, name=args.name, origin=at, facing=args.facing)
    out = Path("out") / f"{ledger.slug(args.name)}.grid.json"
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps(grid, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"Wrote {shown(out)}: {args.size[0]}x{args.size[1]}x{args.size[2]} from {at[0]} {at[1]} {at[2]} "
          f"facing {args.facing}, {len(grid['palette'])} kinds of block")


def put_where(args, header: dict) -> tuple[list[int], str]:
    """Where a cube was put, for checking it: --at (and --facing), the
    frame of a build named by --on, the grid's own origin, or for a saved
    .nbt the build list's entry that saved it."""
    if args.at:
        return list(args.at), args.facing or header.get("facing", "south")
    if args.on:
        entry = ledger.find(args.on)
    elif header.get("origin"):
        return list(header["origin"]), args.facing or header.get("facing", "south")
    else:
        entry = next((e for e in reversed(ledger.entries()) if e.get("saved") == Path(args.file).name), None)
    if not entry or not entry.get("origin"):
        raise SystemExit("Where was it put? Give --at X Y Z --facing F, or --on <name> from `bridge list`.")
    return list(entry["origin"]), entry.get("facing", "south")


def cmd_compare(rcon: Rcon, args) -> None:
    """Check a grid or .nbt against the world cell by cell; write every
    difference and a grid of just those cells to put them right."""
    from . import cube
    try:
        header, size, cells = cube.load(args.file)
    except (OSError, ValueError, KeyError) as e:
        raise SystemExit(f"{args.file}: {e}") from e
    name = args.name or header.get("name") or Path(args.file).stem
    at, facing = put_where(args, header)
    flush_if_changed(rcon, args.flush)  # reads the save on disk
    world = World(os.environ.get("WORLD_REGION_DIR") or worlds.region_dir())
    diffs = cube.compare(cells, world, at, dict(FACINGS)[facing])
    kinds: dict[str, int] = {}
    for d in diffs:
        kind = d["kind"].split()[0] if d["kind"].startswith("state") else d["kind"]
        kinds[kind] = kinds.get(kind, 0) + 1
    stem = ledger.slug(name)
    report = Path("out") / f"{stem}.compare.json"
    report.parent.mkdir(exist_ok=True)
    report.write_text(json.dumps({"name": name, "file": shown(Path(args.file)), "origin": at, "facing": facing,
                                  "size": list(size), "cells": len(cells), "differ": len(diffs),
                                  "kinds": kinds, "differences": diffs}, indent=1), encoding="utf-8")
    stats.log_event("compare", name=name, cells=len(cells), differ=len(diffs), kinds=kinds)
    print(f"Compared {name} ({size[0]}x{size[1]}x{size[2]}) at {at[0]} {at[1]} {at[2]} facing {facing}: "
          f"{len(cells) - len(diffs)} of {len(cells)} cells as wanted")
    if not diffs:
        return
    print(f"{len(diffs)} differ: " + ", ".join(f"{n} {k}" for k, n in sorted(kinds.items(), key=lambda kv: -kv[1])))
    groups: dict[tuple, list] = {}
    for d in diffs:
        groups.setdefault((d["want"], d["found"], d["kind"]), []).append(d["at"])
    ranked = sorted(groups.items(), key=lambda g: (-len(g[1]), g[0]))
    for (want, found, kind), spots in ranked[:args.show]:
        print(f"  {len(spots)} x {want} -> {found} ({kind}), first at {spots[0][0]} {spots[0][1]} {spots[0][2]}")
    if len(ranked) > args.show:
        print(f"  ... {len(ranked) - args.show} more kinds of difference")
    fix = Path("out") / f"{stem}.fix.grid.json"
    grid = cube.to_grid(size, {tuple(d["cell"]): d["want"] for d in diffs}, name=name, origin=at, facing=facing)
    fix.write_text(json.dumps(grid, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"Every difference: {shown(report)}. Just those cells, to put again: "
          f"python3 -m bridge put {shown(fix)} --say \"<the build's request words>\"")
    sys.exit(1)


def save_build(name: str, cells: dict, at, facing: str, say: str | None) -> Path:
    """Save a put as builds/<name>.nbt. A later pass of the same build (the
    same ledger entry, in the same frame) is added to what the file holds, so
    the file is the whole build, not its last pass."""
    from . import cube
    from .structure import structure_bytes
    saved = BUILDS_DIR / f"{ledger.slug(name)}.nbt"
    entry = ledger.recent(say or name)
    if (entry and entry.get("saved") == saved.name and saved.exists()
            and entry.get("origin") == list(at) and entry.get("facing") == facing):
        _, earlier = cube.read_nbt(saved.read_bytes())
        cells = {**earlier, **cells}
    if not cells:
        return saved
    half = max(max(-r, r + 1) for r, _, _ in cells)
    size = (2 * half, max(u for _, u, _ in cells) + 1, max(f for _, _, f in cells) + 1)
    palette: dict[str, int] = {}
    blocks = [(r + half, u, f, palette.setdefault(b, len(palette))) for (r, u, f), b in cells.items()]
    BUILDS_DIR.mkdir(exist_ok=True)
    saved.write_bytes(structure_bytes(size, list(palette), blocks))
    if entry:
        ledger.update(entry["id"], saved=saved.name)
    return saved


def cmd_put(rcon: Rcon, args) -> tuple:
    """Place a cube of blocks (a builder's .grid.json, or a structure .nbt)
    at --at/--facing, or at the origin and facing the grid names."""
    from . import cube
    files = args.files
    if len(files) > 1:  # a build saved in passes: every file at the first one's spot, in order
        first = argparse.Namespace(**{**vars(args), "files": files[:1]})
        at, facing = cmd_put(rcon, first)
        for f in files[1:]:
            cmd_put(rcon, argparse.Namespace(**{**vars(args), "files": [f], "at": list(at), "facing": facing,
                                                "look": False, "on": None, "distance": None}))
        return at, facing
    args.file = files[0]
    try:
        header, size, cells = cube.load(args.file)
    except (OSError, ValueError, KeyError) as e:
        raise SystemExit(f"{args.file}: {e}") from e
    if args.at or args.look or args.on or args.distance is not None or not header.get("origin"):
        if args.distance is None:
            args.distance = 10
        _, _, at, facing, forward, _ = placement(rcon, args)  # --look: where the crosshair is
        if args.at and not args.facing and header.get("facing"):
            facing = header["facing"]
            forward = dict(FACINGS)[facing]
    else:  # the grid's own spot
        at, facing = header["origin"], header.get("facing", "south")
        forward = dict(FACINGS)[facing]
    name = args.name or header.get("name") or Path(args.file).stem
    world = {local_to_world(at, forward, r, u, f): b for (r, u, f), b in cells.items()}
    cmds = cell_commands(world)
    for i, cmd in enumerate(cmds):  # a palette entry must be a block id, never NBT or more command
        if problem := check_command(cmd):
            raise SystemExit(f"{args.file}: {problem}: {cmd[:80]}")
        try:
            cmds[i] = world_command(cmd)
        except ValueError as e:
            raise SystemExit(f"{args.file}: {e}") from e
    try:
        pos, _ = player_pose(rcon, resolve_player(rcon, args.player))
    except RconError:
        pos = at
    sent, problems = run_with_status(rcon, name, cmds, args.pace, pos, args.say,
                                     record={"origin": list(at), "facing": facing})
    print(f"Put {name} ({size[0]}x{size[1]}x{size[2]}, {len(cells)} blocks) at "
          f"{at[0]} {at[1]} {at[2]} facing {facing}: {sent} commands")
    if Path(args.file).suffix != ".nbt":  # keep it as a standard structure file, to put again anywhere
        saved = save_build(name, cells, at, facing, args.say)
        print(f"Saved as {shown(saved)}: `bridge put {shown(saved)} --look` puts another one where you look")
    if problems:
        print(f"{len(problems)} distinct errors, e.g.: {min(problems)}")
        sys.exit(1)
    return at, facing


def cmd_saved(args) -> None:
    """The saved build a request names, as one put command; with no words, every saved build."""
    from . import saved
    found = saved.groups(saved.scan(BUILDS_DIR))
    if not args.request:
        for g in found:
            print(f"{g['name']}: {len(g['files'])} file{'s' if len(g['files']) > 1 else ''}")
        return
    g = saved.find(" ".join(args.request), found)
    if not g:
        raise SystemExit("No saved build matches that. `python3 -m bridge saved` lists them all.")
    paths = " ".join(f"app/builds/{n}.nbt" for n in g["files"])
    parts = f" ({len(g['files'])} passes, in the order they were made)" if len(g["files"]) > 1 else ""
    print(f"{g['name']}{parts}. Put it where the player looks with:\n"
          f"python3 -m bridge put {paths} --look --say \"{g['name']}\"")


def cmd_world(args) -> None:
    """Show, switch or archive world versions (see worlds.py)."""
    if args.step == "list":
        print(worlds.describe())
    elif args.step == "save":
        def flush():
            with connect() as rcon:
                rcon.command("save-all flush")
                DIRTY.unlink(missing_ok=True)
        try:
            out = worlds.save(args.as_name and worlds.world_name(args.as_name), flush)
        except RconError as e:
            sys.exit(f"Error: {e} (the server must be running to save the world first)")
        stats.log_event("world", step="save", name=worlds.level(), file=shown(out),
                        bytes=out.stat().st_size)
        stats.snapshot_worlds()
        print(f"Archived {worlds.level()} and its build list as {shown(out)}")
    else:
        if not args.name:
            raise SystemExit(f"Which world? e.g. bridge world {args.step} v3")
        before = worlds.level()
        print(worlds.switch(worlds.world_name(args.name), set_env, new=args.step == "new"))
        stats.log_event("world", step=args.step, name=worlds.level(), previous=before)
        stats.snapshot_worlds()


def mural_boxes(blocks, up: int = 1, back: str | None = None) -> list[Box]:
    """A picture standing upright at forward 0, facing the player: its left
    edge to the player's left, its bottom row `up` above the ground, runs of
    one block merged into one box, and an optional backing at forward 1."""
    h, w = len(blocks), len(blocks[0])
    left = -(w // 2)
    boxes = []
    for y, row in enumerate(blocks):
        u = up + h - 1 - y
        x = 0
        while x < w:
            j = x
            while j + 1 < w and row[j + 1] == row[x]:
                j += 1
            boxes.append(Box(left + x, u, 0, left + j, u, 0, row[x]))
            x = j + 1
    if back:
        boxes.insert(0, Box(left, up, 1, left + w - 1, up + h - 1, 1, back))
    return boxes


def cmd_mural(rcon: Rcon, args) -> None:
    """Reproduce a picture in blocks, one block a pixel, standing in front of
    the player (or wherever the placement arguments say)."""
    from . import image
    rows = image.load(args.image, args.width, args.height)
    blocks = image.to_blocks(rows, dither=not args.no_dither)
    name = args.name or Path(args.image).stem.replace("-", " ").replace("_", " ")
    out = Path("out") / f"{ledger.slug(name)}.mural.png"
    out.parent.mkdir(exist_ok=True)
    out.write_bytes(image.preview_png(blocks))
    print(f"Matched {len(blocks[0])}x{len(blocks)} pixels to blocks; preview in {shown(out)}")
    if args.preview_only:
        return
    boxes = mural_boxes(blocks, args.up, args.back)
    place_boxes(rcon, args, name, boxes, box_lines(boxes))


def cmd_report(args) -> None:
    """Collect the latest session statistics, then write logs/report-<date>.md."""
    stats.collect()
    since = (time.mktime(time.strptime(args.since, "%Y-%m-%d")) if args.since
             else time.time() - args.days * 86400)
    text, data = stats.report(since)
    out = stats.LOGS / f"report-{time.strftime('%Y%m%d-%H%M')}.md"
    out.write_text(text)
    print(f"Wrote {shown(out)}")
    if args.json:
        out.with_suffix(".json").write_text(json.dumps(data, indent=1, default=str))
        print(f"Wrote {shown(out.with_suffix('.json'))}")


def name_arg(value: str) -> str:
    """A build name that is safe in a file name and a server command."""
    if not re.fullmatch(r"[a-z0-9_]{1,40}", value):
        raise argparse.ArgumentTypeError("use lowercase letters, digits and _ only")
    return value


def cmd_builds(args) -> None:
    for name, fn in BUILDS.items():
        print(f"{name}{inspect.signature(fn)} - {fn.__doc__}")


def cmd_play(args) -> int:
    from bridge import play

    def alive() -> bool:
        load_env()
        try:
            connect().command("list")
            return True
        except Exception:
            return False
    return play.play(cmd_setup, alive)


def cmd_setup_action(args) -> None:
    cmd_setup()
    if args.live:  # downloads the mcpq client from PyPI: only when asked
        import subprocess
        subprocess.run([sys.executable, "-m", "pip", "install", "-q", "--target", ".deps",
                        "mcpq==2.0.2"], check=True)
        print("Installed the live-connection client into app/.deps.")
    config = APP / "library" / "library.env"  # the library's own settings, made once
    if not config.exists():
        shutil.copy(config.with_suffix(".env.example"), config)
        print("Made app/library/library.env: edit it to change the embedding models or server.")
    if args.language:
        only = "" if args.language.lower() == "off" else args.language.lower()
        set_env("CRAFT_LANGUAGE", only)
        print(f"Only requests in {only.capitalize()} are done now." if only else "Requests in any language are done.")


def cmd_web(args) -> None:
    """The phone page, with whisper.cpp's server beside it for speech to text."""
    import subprocess
    from . import fast, web
    token = web.pairing(lambda: os.environ.get("WEB_TOKEN", ""),
                        lambda t: set_env("WEB_TOKEN", t), lan_ip(), args.port)

    def online(name: str):
        """The player as the game knows them (a Bedrock name may be typed without its "."), or None."""
        try:
            with connect() as rcon:
                players = online_players(rcon)
        except (RconError, OSError):
            return None
        for candidate in (name, "." + name):
            for p in players:
                if p.lower() == candidate.lower():
                    return p
        return None

    def run_fast(text: str, player: str):
        with connect() as rcon:
            done = fast.run(rcon, player, text, look_target, player_view)
        stats.log_event("fast", prompt=text[:500], done=done, via="web", player=player)
        return done

    def claude(text: str, player: str) -> str:
        stats.log_event("web", prompt=text[:500], player=player)
        return web.ask_claude(text, player, APP.parent)

    def tell(player: str, line: str) -> None:
        with connect() as rcon:
            rcon.command("tellraw " + player + " " + json.dumps({"text": line, "color": "gray"}))

    model = Path(os.environ.get("WHISPER_MODEL", "~/models/craft/ggml-small.bin")).expanduser()
    whisper = None
    if shutil.which("whisper-server") and model.exists():
        whisper = subprocess.Popen(["whisper-server", "-m", str(model), "--host", "127.0.0.1", "--port", "8178"],
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    else:
        print("Hold-to-talk needs whisper.cpp (brew install whisper-cpp) and its model at "
              f"{model}; typing works without it.")
    ip = lan_ip()
    certs = web.ensure_certs(ip) if ip else None
    replies = web.Replies()
    only = os.environ.get("CRAFT_LANGUAGE", "").lower()
    try:
        web.serve(token, lambda text, player, spoken: web.handle(
            text, player, fast.match, run_fast, claude, replies, online=online, spoken=spoken, tell=tell,
            only=only),
            replies, args.port, certs=certs)
    finally:
        if whisper:
            whisper.terminate()


def cmd_list(args) -> None:
    for entry in ledger.entries():
        print(ledger.describe(entry))


def cmd_log(args) -> None:
    stats.log_event(args.kind, **dict(f.partition("=")[::2] for f in args.fields))


def cmd_logs(args) -> None:
    from . import serverlog
    finished, added = serverlog.copy()
    print(f"Server log copied to {shown(serverlog.DEST)} (addresses removed): "
          f"{finished} finished log{'s' if finished != 1 else ''}, {added:,} new bytes of latest.log")


def cmd_stats(args) -> None:
    if args.step == "collect":
        print(f"{stats.collect()} turns stored in {shown(stats.TURNS)}")
        cmd_logs(args)  # each turn's end, before the container's copy of the log rotates away
    else:
        for snap in stats.snapshot_worlds():
            print(json.dumps(snap))


def cmd_chain(args) -> None:  # the fast path's chains, run in the background
    from . import fast
    with connect() as rcon:
        done = fast.run_chain(rcon, args.player, args.name, args.spot)
    stats.log_event("fast", chain=args.name, done=done)


def cmd_cmd(rcon: Rcon, args) -> None:
    mark_changed()  # it may be a command that changes blocks
    command = args.command.removeprefix("/")
    if "@me" in command:  # the player who is asking
        command = command.replace("@me", resolve_player(rcon, None))
    reply = rcon.command(command)
    stats.log_event("cmd", command=command[:500], reply=reply[:300])
    if command.split(maxsplit=1)[0] in ("fill", "setblock", "clone", "place"):  # blocks by hand
        stats.log_blocks([command], "cmd", "rcon", {} if reply.startswith(OK_REPLIES) else {0: reply})
    print(reply)


def cmd_pose(rcon: Rcon, args) -> None:
    player = resolve_player(rcon, args.player)
    (x, y, z), yaw, pitch = player_view(rcon, player)
    print(f"{player} at {x:.1f} {y:.1f} {z:.1f} facing {facing_from_yaw(yaw)[0]}")
    target = look_target(rcon, (x, y, z), yaw, pitch)
    if target:
        print("looking at {} {} {} (--look builds from {} {} {})"
              .format(*target[0], *target[1]))


# Commands that need no server connection, run before the settings are loaded
# (setup, play) or without a lock on the world (the rest).
OFFLINE = {"builds": cmd_builds, "setup": cmd_setup_action}
NO_RCON = {"web": cmd_web, "list": cmd_list, "world": cmd_world, "saved": cmd_saved,
           "log": cmd_log, "logs": cmd_logs, "stats": cmd_stats, "report": cmd_report,
           "chain": cmd_chain, "heard": lambda args: cmd_heard()}
# Commands that talk to the server over one RCON connection.
WITH_RCON = {"cmd": cmd_cmd, "pose": cmd_pose, "go": cmd_go, "survey": cmd_survey,
             "status": cmd_status, "spec": cmd_spec, "again": cmd_again, "undo": cmd_undo,
             "export": cmd_export, "place": cmd_place, "mural": cmd_mural,
             "put": cmd_put, "cube": cmd_cube, "compare": cmd_compare, "build": cmd_build}


def dispatch(args) -> None:
    action = args.action
    if action in OFFLINE:
        return OFFLINE[action](args)
    if action == "play":
        sys.exit(cmd_play(args))
    load_env()
    if action in NO_RCON:
        return NO_RCON[action](args)
    Status.detach = True  # don't hold the command while the result is shown
    try:
        if action == "run":
            return cmd_run(args)
        with connect() as rcon:
            WITH_RCON[action](rcon, args)
    except RconError as e:
        sys.exit(f"Error: {e}")


def main() -> None:
    parser = argparse.ArgumentParser(prog="bridge", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="action", required=True)
    p = sub.add_parser("cmd", help="run any server command")
    p.add_argument("command")
    p = sub.add_parser("pose", help="show a player's position and facing")
    p.add_argument("player", nargs="?")
    sub.add_parser("builds", help="list available builds and their parameters")

    def where(p, distance: int = 5) -> None:
        """The arguments that say where a build goes (see `placement`)."""
        p.add_argument("--distance", type=int, default=distance, help="blocks ahead of the player")
        p.add_argument("--look", action="store_true",
                       help="build where the player is looking (the empty cell in front of "
                            "the block under the crosshair) instead of --distance ahead")
        p.add_argument("--at", nargs=3, type=int, metavar=("X", "Y", "Z"),
                       help="build at this exact spot (the build's 0 0 0)")
        p.add_argument("--facing", choices=[name for name, _ in FACINGS],
                       help="which way the build's forward points (default: where you face)")
        p.add_argument("--on", metavar="NAME",
                       help="build in the frame of an earlier build (same 0 0 0 and facing), "
                            "to add to it: see `bridge list`")
        p.add_argument("--player")
        p.add_argument("--say", help="what was asked, shown on the status bar")
        p.add_argument("--pace", type=float, default=0, metavar="SECONDS",
                       help="build up layer by layer over this many seconds (for recording)")

    p = sub.add_parser("build", help="build a structure in front of a player")
    p.add_argument("name")
    p.add_argument("params", nargs="*", help="key=value overrides")
    p.add_argument("--preview", action="store_true", help="only outline the footprint")
    where(p)
    sub.add_parser("list", help="what has been built, newest last")
    p = sub.add_parser("undo", help="put back what a build replaced (default: the newest)")
    p.add_argument("name", nargs="?", help="a name or #id from `bridge list`")
    p.add_argument("--player")
    p = sub.add_parser("go", help="teleport to a build from `bridge list`")
    p.add_argument("name", nargs="?", help="a name or #id (default: the newest)")
    p.add_argument("--player")
    p = sub.add_parser("again", help="build something from `bridge list` once more")
    p.add_argument("name", nargs="?", help="a name or #id (default: the newest)")
    where(p)
    p = sub.add_parser("survey", help="read the terrain in front of a player into out/")
    p.add_argument("--distance", type=int, default=10, help="blocks ahead of the player")
    p.add_argument("--width", type=int, default=48)
    p.add_argument("--depth", type=int, default=48)
    p.add_argument("--player")
    p.add_argument("--name", default="site", help="file name stem in out/")
    p.add_argument("--at", nargs=3, type=int, metavar=("X", "Y", "Z"),
                   help="survey from this exact spot instead of in front of the player")
    p.add_argument("--facing", choices=[name for name, _ in FACINGS], help="with --at (default south)")
    p.add_argument("--flush", action="store_true",
                   help="save the world first even if the bridge changed nothing")
    p = sub.add_parser("status", help="show what a request is doing (beacon and boss bars)")
    p.add_argument("step", choices=["start", "agent", "at", "done", "fail", "end"],
                   help='start "<request>" | agent <name> "<doing>" (no text removes it) '
                        '| at X Y Z (move the beacon) | done ["<the answer, for chat>"] '
                        '| fail ["<why>"]')
    p.add_argument("text", nargs="*")
    p.add_argument("--player")
    p.add_argument("--force", action="store_true",
                   help="done/fail: close even though agents are still listed")
    p.add_argument("--doing", help="start: what Claude itself is doing, on a bar of its own")
    p.add_argument("--eta", type=float, metavar="MINUTES",
                   help="start/agent: a guess at how long this step takes; the bar counts down")
    p.add_argument("--distance", type=int, help="start: put the beacon this far ahead")
    p.add_argument("--look", action="store_true", help="start: ... where the player looks")
    p.add_argument("--on", metavar="NAME", help="start: ... at an earlier build")
    p.add_argument("--at", nargs=3, type=int, metavar=("X", "Y", "Z"), help="start: ... here")
    p.add_argument("--facing", choices=[name for name, _ in FACINGS])
    sub.add_parser("heard", help="(prompt hook) show the request in the game at once")
    p = sub.add_parser("chain", help="(fast path) run a chain of steps with a chime after each")
    p.add_argument("name")
    p.add_argument("spot", nargs=3, type=int)
    p.add_argument("player")
    sub.add_parser("play", help="start everything that isn't running and say how to join (\"let's rock\")")
    p = sub.add_parser("web", help="a page on the home Wi-Fi for speaking requests from a phone")
    p.add_argument("--port", type=int, default=8765)
    p = sub.add_parser("setup", help="first run: make .env with a generated RCON password")
    p.add_argument("--live", action="store_true",
                   help="also install the live-connection client (mcpq) into app/.deps")
    p.add_argument("--language", metavar="LANGUAGE",
                   help="only requests in this language are done, for learning it (spanish, french...), or off")
    p = sub.add_parser("spec", help="build a box spec (lines or JSON) in front of a player")
    p.add_argument("file", help="a spec file, or - to read it from stdin")
    where(p)
    p = sub.add_parser("export", help="save a box of the world to builds/<name>.nbt")
    p.add_argument("name", type=name_arg)
    p.add_argument("corner1", nargs=3, type=int, metavar=("X1", "Y1", "Z1"))
    p.add_argument("corner2", nargs=3, type=int, metavar=("X2", "Y2", "Z2"))
    p.add_argument("--flush", action="store_true",
                   help="save the world first even if the bridge changed nothing")
    p = sub.add_parser("place", help="place builds/<name>.nbt with its low corner at X Y Z")
    p.add_argument("name", type=name_arg)
    p.add_argument("position", nargs=3, type=int, metavar=("X", "Y", "Z"))
    p = sub.add_parser("world", help="world versions: list, new <name>, load <name>, save")
    p.add_argument("step", nargs="?", default="list", choices=["list", "new", "load", "save"])
    p.add_argument("name", nargs="?", help="new/load: v3 or world-v3")
    p.add_argument("--as", dest="as_name", metavar="NAME",
                   help="save: the archive's name (default: the active world's)")
    p = sub.add_parser("mural", help="reproduce a picture in blocks, one block a pixel")
    p.add_argument("image", help="a picture file (jpg, png, ...)")
    p.add_argument("--width", type=int, default=96, help="blocks wide (default 96)")
    p.add_argument("--height", type=int, help="blocks high (default: keep the picture's shape)")
    p.add_argument("--up", type=int, default=1, help="bottom row this far above the ground")
    p.add_argument("--back", help="a backing block behind the picture, e.g. smooth_quartz")
    p.add_argument("--no-dither", action="store_true", help="flat colour areas, fewer commands")
    p.add_argument("--name", help="the build's name (default: the file's name)")
    p.add_argument("--preview-only", action="store_true", help="write the preview, build nothing")
    where(p, distance=20)
    p = sub.add_parser("cube", help="write what a cube holds now as a grid, to edit and put back")
    p.add_argument("--at", nargs=3, type=int, required=True, metavar=("X", "Y", "Z"),
                   help="the cube's near edge, middle, bottom")
    p.add_argument("--facing", choices=[name for name, _ in FACINGS], default="south")
    p.add_argument("--size", nargs=3, type=int, required=True, metavar=("W", "H", "D"))
    p.add_argument("--name", default="site", help="file name: app/out/<name>.grid.json")
    p.add_argument("--flush", action="store_true",
                   help="save the world first even if the bridge changed nothing")
    p = sub.add_parser("put", help="place a cube of blocks: a builder's .grid.json or a .nbt")
    p.add_argument("files", nargs="+", metavar="file",
                   help="app/builds/<name>/<name>.grid.json, or a structure .nbt; several (a build's passes) "
                        "all go at the first one's spot, in order")
    p.add_argument("--name", help="the build's name (default: the file's)")
    where(p, distance=None)  # default: the grid's own origin; --look, --at, --distance or --on to move it
    p = sub.add_parser("compare", help="check a grid or .nbt against the world, cell by cell")
    p.add_argument("file", help="the .grid.json or .nbt that was put")
    p.add_argument("--at", nargs=3, type=int, metavar=("X", "Y", "Z"),
                   help="where it was put (default: the grid's own origin, or the build list's entry for a saved .nbt)")
    p.add_argument("--facing", choices=[name for name, _ in FACINGS])
    p.add_argument("--on", metavar="NAME", help="in the frame of this build from `bridge list`")
    p.add_argument("--name", help="the build's name (default: the file's)")
    p.add_argument("--show", type=int, default=12, help="kinds of difference listed (default 12)")
    p.add_argument("--flush", action="store_true",
                   help="save the world first even if the bridge changed nothing (edits made in the game)")
    p = sub.add_parser("saved", help="find a saved build by what was asked for, as one put command")
    p.add_argument("request", nargs="*", help='e.g. "Bob the Drag Queen"; none lists every saved build')
    p = sub.add_parser("stats", help="collect Claude Code's session statistics into logs/")
    p.add_argument("step", choices=["collect", "worlds"])
    p = sub.add_parser("report", help="write a report from logs/ (requests, time, tokens, builds)")
    p.add_argument("--days", type=float, default=7, help="how far back (default 7)")
    p.add_argument("--since", help="from this date (YYYY-MM-DD) instead of --days")
    p.add_argument("--json", action="store_true", help="also write the data as JSON")
    sub.add_parser("logs", help="copy the server's log into app/logs/minecraft/, addresses removed")
    p = sub.add_parser("log", help="(scripts) add an event to logs/events.jsonl")
    p.add_argument("kind")
    p.add_argument("fields", nargs="*", help="key=value")
    p = sub.add_parser("run", help="run a generated file of fill/setblock commands")
    p.add_argument("file")
    p.add_argument("--dry-run", action="store_true", help="check the file, send nothing")
    p.add_argument("--player", help="who the status beacon appears next to")
    p.add_argument("--say", help="what was asked, shown on the status bar")
    p.add_argument("--pace", type=float, default=0, metavar="SECONDS",
                   help="build up layer by layer over this many seconds (for recording)")
    args = parser.parse_args()
    if getattr(args, "image", None):
        args.image = str(Path(args.image).resolve())
    if getattr(args, "file", "-") != "-":
        args.file = str(Path(args.file).resolve())  # before leaving START
    if getattr(args, "files", None):
        args.files = [str(Path(f).resolve()) for f in args.files]
    os.chdir(APP)

    dispatch(args)


if __name__ == "__main__":
    main()
