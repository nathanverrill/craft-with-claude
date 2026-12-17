"""A build is a cube of blocks: what goes where, nothing else.

The builder gets a brief and its cube (and, when it builds on the land, the
cube's current blocks from `bridge cube`), decides what blocks the cube
should hold, and writes them to a file. `bridge put` places
the file. Two formats:

- **Grid** (`.grid.json`), plain text a builder can read and write:

      {"name": "Stone hut", "origin": [6, 70, 13], "facing": "south", "size": [5, 4, 5],
       "palette": {".": "air", "#": "cobblestone", "o": "oak_planks", "~": "water"},
       "layers": [["#####", "#ooo#", "#ooo#", "#ooo#", "#####"],
                  ["#####", "#...#", "#...#", "#...#", "##.##"]]}

  `size` is [width, height, depth]. `layers` go from the bottom up; each
  layer is `depth` rows from the near edge (the side the player builds from)
  away from them; each row is `width` characters from the player's left to
  their right. The middle character of each row is straight ahead of
  `origin`, and the bottom layer is at `origin`'s y. A space means "leave
  this cell as it is"; a row or layer that is short leaves the rest as it is.
  `origin` and `facing` are optional: `bridge put --at X Y Z --facing F`
  (the spot `bridge status start` printed) says where the cube goes.

- **Structure** (`.nbt`), the vanilla structure file (from `bridge export`,
  Minecraft's structure blocks, or any tool that writes them): x is the
  player's right, y up, z away from the player; every cell is set.

The format comes first; below it are the commands that use it: `cube`,
`put` (and saving a build as `.nbt`) and `compare`.
"""

import argparse
import gzip
import json
import os
import sys
from pathlib import Path

from . import ledger, stats, worlds
from .common import BUILDS_DIR, flush_if_changed, shown
from .geometry import FACINGS, cell_commands, check_command, local_to_world, world_block, world_command
from .placing import held_loaded, run_with_status
from .rcon import Rcon, RconError
from .region import AIR, World, block_name, parse_nbt
from .where import placement, player_pose, resolve_player

KEEP = " "
FIXED = {"air": ".", "cave_air": ".", "water": "~", "lava": "!", "grass_block": "g", "dirt": "d",
         "stone": "#", "sand": "s", "gravel": ":"}
ASCII = "abcefhijklmnopqrtuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789*+=-_/|<>^%&@$?;,'`()[]{}"
# Past the ASCII characters, letters from other alphabets (one character
# each, a column wide in most fonts), then CJK ideographs: over 20,000 kinds.
MORE = [*range(0xC0, 0x250), *range(0x391, 0x3CA), *range(0x410, 0x450), *range(0x4E00, 0x9FFF)]
CHARS = [c for c in ASCII if c not in FIXED.values()] + [
    chr(n) for n in MORE if chr(n).isalpha() and chr(n) not in "\u00d7\u00f7"]


class CubeError(ValueError):
    pass


def read_grid(data: dict) -> tuple[tuple[int, int, int], dict]:
    """(size, {(right, up, forward): block}) from a grid; right is centred
    on the origin (column `width // 2` is right 0)."""
    try:
        w, h, d = (int(v) for v in data["size"])
        palette = {str(k): v for k, v in data["palette"].items()}
        layers = data["layers"]
    except (KeyError, TypeError, ValueError) as e:
        raise CubeError(f"a grid needs size [w, h, d], palette and layers ({e})") from e
    if len(layers) > h:
        raise CubeError(f"{len(layers)} layers but the cube is {h} high")
    cells = {}
    for u, layer in enumerate(layers):
        if len(layer) > d:
            raise CubeError(f"layer {u} has {len(layer)} rows but the cube is {d} deep")
        for f, row in enumerate(layer):
            if len(row) > w:
                raise CubeError(f"layer {u}, row {f} has {len(row)} cells but the cube is {w} wide")
            for i, ch in enumerate(row):
                if ch == KEEP:
                    continue
                if ch not in palette:
                    raise CubeError(f"layer {u}, row {f}: {ch!r} is not in the palette")
                if palette[ch]:
                    cells[i - w // 2, u, f] = palette[ch].removeprefix("minecraft:")
    return (w, h, d), cells


def to_grid(size, cells: dict, **extra) -> dict:
    """A grid for local cells (right centred, as read_grid gives them)."""
    w, h, d = size
    palette: dict[str, str] = {}
    chars: dict[str, str] = {}
    spare = iter(CHARS)
    for block in sorted(set(cells.values())):
        ch = FIXED.get(block)
        if ch is None or ch in palette:
            try:
                ch = next(spare)
            except StopIteration as e:
                raise CubeError(f"more than {len(CHARS)} different blocks: use a smaller cube") from e
        palette[ch], chars[block] = block, ch
    layers = []
    for u in range(h):
        rows = ["".join(chars.get(cells.get((i - w // 2, u, f)), KEEP) for i in range(w)).rstrip()
                for f in range(d)]
        while rows and not rows[-1]:
            rows.pop()
        layers.append(rows)
    while layers and not layers[-1]:
        layers.pop()
    return {**extra, "size": [w, h, d], "palette": palette, "layers": layers}


def from_world(world, origin, forward, size) -> dict:
    """The cells of a cube in the world now (origin: near edge, middle, bottom)."""
    w, h, d = size
    return {(r, u, f): world.block(*local_to_world(origin, forward, r, u, f))
            for r in range(-(w // 2), w - w // 2) for u in range(h) for f in range(d)}


def read_nbt(data: bytes) -> tuple[tuple[int, int, int], dict]:
    """(size, cells) from a structure file; x becomes right (centred), z forward."""
    root = parse_nbt(gzip.decompress(data) if data[:2] == b"\x1f\x8b" else data)
    root = root.get("", root) if isinstance(root, dict) else root
    w, h, d = root["size"]
    palette = [block_name(p) for p in (root.get("palette") or root["palettes"][0])]
    cells = {(x - w // 2, y, z): palette[b["state"]] for b in root["blocks"]
             for x, y, z in [b["pos"]]}
    return (w, h, d), cells


def load(path) -> tuple[dict, tuple[int, int, int], dict]:
    """(header, size, cells) from a .grid.json or .nbt file. The header holds
    the grid's own name, origin and facing, if it has them."""
    path = Path(path)
    if path.suffix == ".nbt":
        size, cells = read_nbt(path.read_bytes())
        return {"name": path.stem}, size, cells
    data = json.loads(path.read_text(encoding="utf-8"))
    size, cells = read_grid(data)
    return {k: data[k] for k in ("name", "origin", "facing") if k in data}, size, cells


# The game's default states. The save stores a block whose states are all
# the default with no states at all (`dark_oak_log`, never
# `dark_oak_log[axis=y]`), so a wanted state is checked against these.
DEFAULTS = {"axis": "y", "facing": "north", "half": "bottom", "shape": "straight", "type": "bottom",
            "waterlogged": "false", "open": "false", "powered": "false", "lit": "false", "hinge": "left",
            "north": "false", "east": "false", "south": "false", "west": "false", "up": "false",
            "down": "false", "hanging": "false", "persistent": "false", "distance": "7", "level": "0",
            "rotation": "0", "age": "0", "snowy": "false", "part": "foot", "occupied": "false",
            "attached": "false", "face": "wall", "layers": "1", "candles": "1", "pickles": "1", "eggs": "1",
            "bites": "0", "moisture": "0", "stage": "0", "power": "0", "delay": "1", "note": "0",
            "has_book": "false", "berries": "false", "tilt": "none", "thickness": "tip",
            "vertical_direction": "up", "triggered": "false", "extended": "false", "inverted": "false",
            "enabled": "true", "drag": "true", "bottom": "false", "flower_amount": "1", "attachment": "floor",
            "in_wall": "false", "conditional": "false", "unstable": "false", "short": "false",
            "signal_fire": "false", "mode": "compare", "instrument": "harp", "segment_amount": "1"}


def default_state(name: str, key: str) -> str | None:
    """The default of a block's state, or None if not known."""
    if key == "half" and (name.endswith("_door") or name in ("tall_grass", "large_fern", "sunflower", "lilac",
                                                            "rose_bush", "peony", "pitcher_plant",
                                                            "tall_seagrass", "small_dripleaf")):
        return "lower"
    if key == "facing":
        if name == "observer":
            return "south"
        if name == "hopper":
            return "down"
        if name in ("end_rod", "lightning_rod", "amethyst_cluster", "large_amethyst_bud", "medium_amethyst_bud",
                    "small_amethyst_bud") or name.endswith("shulker_box"):
            return "up"
    if key in ("north", "east", "south", "west") and name.endswith("_wall"):
        return "none"
    if key == "up" and name.endswith("_wall"):
        return "true"
    if key == "lit" and name in ("redstone_torch", "redstone_wall_torch", "campfire", "soul_campfire"):
        return "true"
    if key == "type" and name in ("chest", "trapped_chest"):
        return "single"
    if key == "shape" and name.endswith("rail"):
        return "north_south"
    if key == "level" and name == "water_cauldron":
        return "1"
    if key == "distance" and name == "scaffolding":
        return "7"
    return DEFAULTS.get(key)


def _parts(block: str) -> tuple[str, dict]:
    name, _, states = block.removeprefix("minecraft:").partition("[")
    pairs = (kv.partition("=") for kv in states.rstrip("]").split(",") if kv)
    return ("air" if name in AIR else name), {k: v for k, _, v in pairs}


def difference(want: str, found: str) -> str | None:
    """How the block found in the world differs from the one wanted, or None
    if it is the same: the same block (any air is air) with every state the
    wanted one names. States it leaves out (a fence's connections, a stair's
    shape, water's level) are the world's to choose. A block the save holds
    with no states has every state at its default (DEFAULTS). The wanted block is
    first held to the world's rules, as `put` does (old names updated,
    leaves persistent)."""
    try:
        want = world_block(want)
    except ValueError:
        pass
    (wname, wstates), (fname, fstates) = _parts(want), _parts(found)
    if wname == fname:
        if not fstates:  # stored with no states: every one is the default
            fstates = {k: d for k in wstates if (d := default_state(fname, k)) is not None}
            wstates = {k: v for k, v in wstates.items() if k in fstates}  # a default not known is not counted
        wrong = {k: v for k, v in wstates.items() if fstates.get(k) != v}
        return f"state {','.join(sorted(wrong))}" if wrong else None
    if fname == "air":
        return "missing"
    return "in the way" if wname == "air" else "wrong block"


def compare(cells: dict, world, origin, forward) -> list[dict]:
    """Every cell of a cube that the world does not hold as wanted, in a
    fixed order (bottom up, near to far, left to right): its world position,
    its cell, the block wanted, the block found and how they differ."""
    out = []
    for r, u, f in sorted(cells, key=lambda c: (c[1], c[2], c[0])):
        at = local_to_world(origin, forward, r, u, f)
        found = world.block(*at)
        if kind := difference(cells[r, u, f], found):
            out.append({"at": list(at), "cell": [r, u, f], "want": cells[r, u, f], "found": found,
                        "kind": kind})
    return out


# -- the commands: cube, put, compare -----------------------------------

def cmd_cube(rcon: Rcon, args) -> None:
    """Write what a cube holds now as a grid a builder can edit and `put` back."""
    forward = dict(FACINGS)[args.facing]
    if not getattr(args, "offline", False):  # offline: the files are the world, nothing to flush
        flush_if_changed(rcon, args.flush)  # reads the save on disk
    world = World(os.environ.get("WORLD_REGION_DIR") or worlds.region_dir())
    at = list(args.at)
    cells = from_world(world, at, forward, args.size)
    grid = to_grid(args.size, cells, name=args.name, origin=at, facing=args.facing)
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
    try:
        header, size, cells = load(args.file)
    except (OSError, ValueError, KeyError) as e:
        raise SystemExit(f"{args.file}: {e}") from e
    name = args.name or header.get("name") or Path(args.file).stem
    at, facing = put_where(args, header)
    if not getattr(args, "offline", False):  # offline: the files are the world, nothing to flush
        flush_if_changed(rcon, args.flush)  # reads the save on disk
    world = World(os.environ.get("WORLD_REGION_DIR") or worlds.region_dir())
    diffs = compare(cells, world, at, dict(FACINGS)[facing])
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
    grid = to_grid(size, {tuple(d["cell"]): d["want"] for d in diffs}, name=name, origin=at, facing=facing)
    fix.write_text(json.dumps(grid, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"Every difference: {shown(report)}. Just those cells, to put again: "
          f"python3 -m bridge put {shown(fix)} --say \"<the build's request words>\"")
    sys.exit(1)


def save_build(name: str, cells: dict, at, facing: str, say: str | None, by: str | None = None,
               skills=(), sources=()) -> Path:
    """Save a put as builds/<name>.nbt. A later pass of the same build (the
    same ledger entry, in the same frame) is added to what the file holds, so
    the file is the whole build, not its last pass. The file carries its
    credit tag (bridge/credit_tag.py): director, who placed it, the words, entry, time, world,
    and the skills and sources behind it (those of each agent in the crew, those named, and
    those an earlier pass of the same file recorded)."""
    from . import credit_tag
    from .structure import structure_bytes
    saved = BUILDS_DIR / f"{ledger.slug(name)}.nbt"
    entry = ledger.recent(say or name)
    if (entry and entry.get("saved") == saved.name and saved.exists()
            and entry.get("origin") == list(at) and entry.get("facing") == facing):
        _, earlier = read_nbt(saved.read_bytes())
        cells = {**earlier, **cells}
        before = credit_tag.read(saved) or {}
        skills = [*(s for s in str(before.get("skills") or "").split(", ") if s), *skills]
        sources = [*(s for s in str(before.get("sources") or "").split(", ") if s), *sources]
    if not cells:
        return saved
    half = max(max(-r, r + 1) for r, _, _ in cells)
    size = (2 * half, max(u for _, u, _ in cells) + 1, max(f for _, _, f in cells) + 1)
    palette: dict[str, int] = {}
    blocks = [(r + half, u, f, palette.setdefault(b, len(palette))) for (r, u, f), b in cells.items()]
    BUILDS_DIR.mkdir(exist_ok=True)
    crew = [c for c in (entry or {}).get("crew", []) if c != by] + ([by] if by else [])
    try:
        world = worlds.level()
    except SystemExit:
        world = None
    skills, sources = credit_tag.provenance(crew, skills, sources)
    tag = credit_tag.fields(by=", ".join(crew) or None, say=say or name, entry=entry and entry["id"],
                            time=stats.now_iso(), world=world, skills=skills, sources=sources)
    saved.write_bytes(credit_tag.with_tag(structure_bytes(size, list(palette), blocks), tag, 9))
    if entry:
        ledger.update(entry["id"], saved=saved.name)
    return saved


def cmd_put(rcon: Rcon, args) -> tuple:
    """Place a cube of blocks (a builder's .grid.json, or a structure .nbt)
    at --at/--facing, or at the origin and facing the grid names."""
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
        header, size, cells = load(args.file)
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
    with held_loaded(rcon, {(x, z) for x, _, z in world}):
        sent, problems = run_with_status(rcon, name, cmds, args.pace, pos, args.say,
                                         record={"origin": list(at), "facing": facing}, by=args.by)
    print(f"Put {name} ({size[0]}x{size[1]}x{size[2]}, {len(cells)} blocks) at "
          f"{at[0]} {at[1]} {at[2]} facing {facing}: {sent} commands")
    if Path(args.file).suffix != ".nbt":  # keep it as a standard structure file, to put again anywhere
        saved = save_build(name, cells, at, facing, args.say, getattr(args, "by", None),
                           getattr(args, "skills", None) or (), getattr(args, "sources", None) or ())
        print(f"Saved as {shown(saved)}: `bridge put {shown(saved)} --look` puts another one where you look")
    if problems:
        print(f"{len(problems)} distinct errors, e.g.: {min(problems)}")
        sys.exit(1)
    return at, facing
