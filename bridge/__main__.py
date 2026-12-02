"""Craft with Claude bridge CLI. Run from the repo root:

    python3 -m bridge cmd "time set day"
    python3 -m bridge pose [player]
    python3 -m bridge builds
    python3 -m bridge build eiffel --distance 20 height=120 [--preview]
    python3 -m bridge survey --distance 10 --width 48 --depth 48 [--name site]
    python3 -m bridge run out/build.txt [--dry-run] [--pace 60]
    python3 -m bridge spec out/house.json --distance 10    # a list of boxes, see spec_boxes
    python3 -m bridge spec - --distance 10 <<< "0 0 0 4 3 4 stone hollow"  # ... from stdin
    python3 -m bridge spec car.json --at X Y Z --facing north  # ... at an exact spot
    python3 -m bridge demo [--distance 8] [--pace 12]      # watch the status beacon work
    python3 -m bridge status start "<what was asked>" [--at X Y Z]  # beacon + bar, multi-step
    python3 -m bridge status agent scar "shaping the land" # a bar for what one agent is doing
    python3 -m bridge status done
    python3 -m bridge export name X1 Y1 Z1 X2 Y2 Z2    # save a box to builds/name.nbt
    python3 -m bridge place name X Y Z                  # place builds/name.nbt there
"""

import argparse
import inspect
import json
import math
import os
import re
import shutil
import sys
import time
from pathlib import Path

from .builds import BUILDS
from .geometry import (
    FACINGS, FILL_LIMIT, Box, by_layer, check_command, facing_from_yaw, fill_commands, footprint,
    origin_in_front,
)
from .rcon import Rcon, RconError
from .region import World
from .status import Status, marker_over, site_of
from .structure import export_box
from .survey import front_view, png, summary, survey, top_view

REGION_DIR = "server/world/dimensions/minecraft/overworld/region"
PACK_DIR = "server/world/datapacks/tmp_builds"  # holds the file only while it is placed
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


def resolve_player(rcon: Rcon, name: str | None) -> str:
    """Explicit name, else the first MC_PLAYER name that is online,
    else the only player online."""
    if name:
        return name
    online = rcon.command("list").partition(":")[2].split(",")
    online = [p.strip() for p in online if p.strip()]
    for preferred in os.environ.get("MC_PLAYER", "").split(","):
        if preferred.strip() in online:
            return preferred.strip()
    if len(online) == 1:
        return online[0]
    raise RconError(
        f"Can't tell who 'me' is ({len(online)} players online). "
        "Set MC_PLAYER in .env or pass a player name."
    )


def player_pose(rcon: Rcon, player: str):
    """Return ((x, y, z), yaw) for an online player."""
    if not PLAYER_NAME.fullmatch(player):
        raise RconError(f"'{player}' is not a valid player name")
    pos = re.findall(NUM + "d", rcon.command(f"data get entity {player} Pos"))
    rot = re.findall(NUM + "f", rcon.command(f"data get entity {player} Rotation"))
    if len(pos) != 3 or len(rot) != 2:
        raise RconError(f"Player '{player}' is not online")
    return tuple(float(v) for v in pos), float(rot[0])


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


def send(rcon: Rcon, cmds: list[str], pace: float,
         status: Status | None = None) -> tuple[int, set[str]]:
    """Run commands and return (how many were sent, distinct error replies).
    With `pace`, the build goes up layer by layer over that many seconds.
    With `status`, the beacon's boss bar follows along."""
    if pace > 0:
        cmds = by_layer(cmds)
    if status:
        status.begin(len(cmds))
    problems = set()
    mark_changed()
    for n, cmd in enumerate(cmds, 1):
        reply = rcon.command(cmd)
        if not reply.startswith(OK_REPLIES):
            problems.add(reply)
            if status:
                status.failed = True
        if status:
            status.progress(n)
        if pace > 0:
            time.sleep(pace / len(cmds))
    return len(cmds), problems


def run_with_status(rcon: Rcon, title: str, cmds: list[str], pace: float, pos,
                    say: str | None = None) -> tuple[int, set[str]]:
    """Send `cmds` with a beacon over the middle of the build's own site and
    boss bars naming what was asked."""
    site = site_of(cmds)
    open_request = Status.attach(rcon)  # `bridge status start` already showed the ask
    if open_request:
        if site:
            open_request.cover(site)
        result = send(rcon, cmds, pace, open_request)
        open_request.save()  # keeps a failure and the beacon's cells for `status done`
        return result
    origin = marker_over(site) if site else tuple(math.floor(v) for v in pos)
    with Status(rcon, say or title, origin) as status:
        status.located = True
        return send(rcon, cmds, pace, status)


def cmd_build(rcon: Rcon, args) -> None:
    if args.name not in BUILDS:
        raise SystemExit(f"Unknown build '{args.name}'. Available: {', '.join(BUILDS)}")
    try:
        boxes = BUILDS[args.name](**parse_params(args.params))
    except TypeError as e:
        raise SystemExit(f"Bad parameters for {args.name}: {e}") from e
    player = resolve_player(rcon, args.player)
    pos, yaw = player_pose(rcon, player)
    facing, forward = facing_from_yaw(yaw)
    origin = origin_in_front(pos, forward, args.distance)
    if args.preview:
        boxes = footprint(boxes)

    sent, problems = run_with_status(rcon, args.name, fill_commands(boxes, origin, forward),
                                     args.pace, pos, args.say)
    what = "Previewed footprint of" if args.preview else "Built"
    print(f"{what} {args.name} {args.distance} blocks {facing} of {player}, "
          f"origin {origin[0]} {origin[1]} {origin[2]} ({sent} fills)")
    if problems:
        print(f"{len(problems)} distinct errors, e.g.: {sorted(problems)[0]}")
        sys.exit(1)


def cmd_survey(rcon: Rcon, args) -> None:
    """Write out/<name>.json plus top and front views of the area ahead."""
    player = resolve_player(rcon, args.player)
    pos, yaw = player_pose(rcon, player)
    facing, forward = facing_from_yaw(yaw)
    origin = origin_in_front(pos, forward, args.distance)
    flush_if_changed(rcon, args.flush)  # the survey reads the save on disk
    world = World(os.environ.get("WORLD_REGION_DIR", REGION_DIR))
    site = survey(world, origin, forward, args.width, args.depth)
    site.update(player=player, facing=facing, distance=args.distance)
    out = Path("out")
    out.mkdir(exist_ok=True)
    (out / f"{args.name}.json").write_text(json.dumps(site, separators=(",", ":")))
    (out / f"{args.name}.top.png").write_bytes(png(top_view(world, site)))
    (out / f"{args.name}.front.png").write_bytes(png(front_view(world, site)))
    print(f"Surveyed {args.width}x{args.depth} starting {args.distance} blocks {facing} of "
          f"{player}, origin {origin[0]} {origin[1]} {origin[2]}: {summary(site)}")
    print(f"Wrote out/{args.name}.json, out/{args.name}.top.png, out/{args.name}.front.png")


def cmd_export(rcon: Rcon, args) -> None:
    """Save a box of the world to builds/<name>.nbt."""
    flush_if_changed(rcon, args.flush)  # export reads the save on disk
    world = World(os.environ.get("WORLD_REGION_DIR", REGION_DIR))
    lo = tuple(map(min, args.corner1, args.corner2))
    hi = tuple(map(max, args.corner1, args.corner2))
    BUILDS_DIR.mkdir(exist_ok=True)
    path = BUILDS_DIR / f"{args.name}.nbt"
    path.write_bytes(export_box(world, lo, hi))
    print(f"Saved {lo} to {hi} as {path}")


def cmd_place(rcon: Rcon, args) -> None:
    """Place builds/<name>.nbt with its low corner at the given position.

    /place template only reads structures from a datapack, so one is made for
    the moment of placing and removed straight after. Nothing is left in the
    world: the result is ordinary blocks.
    """
    source = BUILDS_DIR / f"{args.name}.nbt"
    if not source.exists():
        raise SystemExit(f"No saved build at {source}")
    pack = Path(os.environ.get("PACK_DIR", PACK_DIR))
    structures = pack / "data" / "minecraft" / "structure"
    structures.mkdir(parents=True, exist_ok=True)
    (pack / "pack.mcmeta").write_text(
        '{"pack":{"pack_format":99,"description":"temporary build placement"}}')
    (structures / source.name).write_bytes(source.read_bytes())
    x, y, z = args.position
    mark_changed()
    try:
        rcon.command("reload")
        time.sleep(3)  # the reload runs in the background
        print(rcon.command(f"place template minecraft:{args.name} {x} {y} {z}"))
    finally:
        shutil.rmtree(pack)
        rcon.command("reload")


def cmd_status(rcon: Rcon, args) -> None:
    """Open, update and close the on-screen status of a request with many steps."""
    if args.step == "start":
        if not args.text:
            raise SystemExit('status start needs what was asked: status start "<the request>"')
        player = resolve_player(rcon, args.player)
        pos, _ = player_pose(rcon, player)
        status = Status(rcon, " ".join(args.text), args.at or tuple(math.floor(v) for v in pos))
        status.located = bool(args.at)  # else the first command moves it to its site
        status.start(place_marker=bool(args.at))
        status.save()
        return
    status = Status.attach(rcon)
    if not status:
        raise SystemExit("No status is showing. Open one with: status start \"<the request>\"")
    if args.step == "at":
        status.move(tuple(int(v) for v in args.text[:3]))
        status.save()
    elif args.step == "agent":
        name, *doing = args.text
        if not doing:
            status.agent_done(name)
        else:
            status.agent(name, " ".join(doing))
        status.save()
    else:  # done or fail
        status.finish(failed=args.step == "fail")
        Status.forget()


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
        if max(abs(a - b) for a, b in zip(lo, hi)) >= FILL_LIMIT:
            raise ValueError(f"a box with '{mode}' must be at most {FILL_LIMIT} blocks a side")
        block = f"{block} {mode}"
    return Box(*lo, *hi, block)


def spec_boxes(path: str) -> tuple[str, list[Box]]:
    """Read a box spec from a file, or from stdin when `path` is "-".

    Positions are whole numbers in the player's frame (right, up, forward from
    the build origin). Two forms:

    Lines, the short one: `r1 u1 f1 r2 u2 f2 block [mode]`, one box per line,
    where mode is hollow, outline, keep, destroy or `replace <block>`. A first
    line starting with # is the name.

    JSON: {"name": "...", "boxes": [{"from": [r, u, f], "to": [r, u, f],
    "m": "stone", "mode": "hollow"}]}.
    """
    try:
        text = sys.stdin.read() if path == "-" else Path(path).read_text()
        name = "build" if path == "-" else Path(path).stem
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
                parts = line.split(None, 7)
                try:
                    if len(parts) < 7:
                        raise ValueError("expected: r1 u1 f1 r2 u2 f2 block [mode]")
                    nums = [int(v) for v in parts[:6]]
                    boxes.append(spec_box(nums[:3], nums[3:], parts[6],
                                          " ".join(parts[7:]).strip()))
                except ValueError as e:
                    raise ValueError(f"line {n}: {e}") from e
        if not boxes:
            raise ValueError("no boxes")
    except (OSError, ValueError, KeyError, TypeError) as e:
        raise SystemExit(f"{path}: {e}") from e
    return name, boxes


def cmd_spec(rcon: Rcon, args) -> None:
    """Build a box spec in front of the player."""
    name, boxes = spec_boxes(args.file)
    player = resolve_player(rcon, args.player)
    pos, yaw = player_pose(rcon, player)
    facing, forward = facing_from_yaw(yaw)
    if args.at:  # an exact spot, with the spec's forward pointing the way given
        facing = args.facing or facing
        forward = dict(FACINGS)[facing]
        origin = tuple(args.at)
    else:
        origin = origin_in_front(pos, forward, args.distance)
    sent, problems = run_with_status(rcon, name, fill_commands(boxes, origin, forward),
                                     args.pace, pos, args.say)
    where = f"at {origin[0]} {origin[1]} {origin[2]}" if args.at else \
        f"{args.distance} blocks {facing} of {player}"
    print(f"Built {name} {where} ({sent} fills)")
    if problems:
        print(f"{len(problems)} distinct errors, e.g.: {sorted(problems)[0]}")
        sys.exit(1)


def cmd_demo(rcon: Rcon, args) -> None:
    """A throwaway tower, one layer per command, to watch the status beacon."""
    player = resolve_player(rcon, args.player)
    pos, yaw = player_pose(rcon, player)
    _, forward = facing_from_yaw(yaw)
    origin = origin_in_front(pos, forward, args.distance)
    layers = [Box(-2, up, 0, 2, up, 4, "white_concrete" if up % 2 else "light_blue_concrete")
              for up in range(12)]
    run_with_status(rcon, "Demo tower", fill_commands(layers, origin, forward),
                    args.pace, pos, args.say)
    print("Demo done. The tower is real: remove it with /fill if you don't want it.")


def read_commands(path: str) -> list[str]:
    """Commands from a generated file, refusing anything but fill/setblock."""
    cmds = []
    for n, line in enumerate(Path(path).read_text().splitlines(), 1):
        line = line.strip().removeprefix("/")
        if not line or line.startswith("#"):
            continue
        problem = check_command(line)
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
            pos, yaw = player_pose(rcon, resolve_player(rcon, args.player))
        except RconError:
            sent, problems = send(rcon, cmds, args.pace)  # nobody to show the beacon to
        else:
            sent, problems = run_with_status(rcon, Path(args.file).stem, cmds, args.pace,
                                             pos, args.say)
    print(f"Ran {sent} commands from {args.file}")
    if problems:
        print(f"{len(problems)} distinct errors, e.g.: {sorted(problems)[0]}")
        sys.exit(1)


def name_arg(value: str) -> str:
    """A build name that is safe in a file name and a server command."""
    if not re.fullmatch(r"[a-z0-9_]{1,40}", value):
        raise argparse.ArgumentTypeError("use lowercase letters, digits and _ only")
    return value


def main() -> None:
    parser = argparse.ArgumentParser(prog="bridge", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="action", required=True)
    p = sub.add_parser("cmd", help="run any server command")
    p.add_argument("command")
    p = sub.add_parser("pose", help="show a player's position and facing")
    p.add_argument("player", nargs="?")
    sub.add_parser("builds", help="list available builds and their parameters")
    p = sub.add_parser("build", help="build a structure in front of a player")
    p.add_argument("name")
    p.add_argument("params", nargs="*", help="key=value overrides")
    p.add_argument("--distance", type=int, default=5, help="blocks ahead of the player")
    p.add_argument("--player")
    p.add_argument("--say", help="what was asked, shown on the status bar")
    p.add_argument("--preview", action="store_true", help="only outline the footprint")
    p.add_argument("--pace", type=float, default=0, metavar="SECONDS",
                   help="build up layer by layer over this many seconds (for recording)")
    p = sub.add_parser("survey", help="read the terrain in front of a player into out/")
    p.add_argument("--distance", type=int, default=10, help="blocks ahead of the player")
    p.add_argument("--width", type=int, default=48)
    p.add_argument("--depth", type=int, default=48)
    p.add_argument("--player")
    p.add_argument("--name", default="site", help="file name stem in out/")
    p.add_argument("--flush", action="store_true",
                   help="save the world first even if the bridge changed nothing")
    p = sub.add_parser("status", help="show what a request is doing (beacon and boss bars)")
    p.add_argument("step", choices=["start", "agent", "at", "done", "fail"],
                   help='start "<request>" | agent <name> "<doing>" (no text removes it) '
                        "| at X Y Z (move the beacon) | done | fail")
    p.add_argument("text", nargs="*")
    p.add_argument("--player")
    p.add_argument("--at", nargs=3, type=int, metavar=("X", "Y", "Z"),
                   help="start: where the beacon stands (default: where the build turns out to be)")
    p = sub.add_parser("spec", help="build a box spec (lines or JSON) in front of a player")
    p.add_argument("file", help="a spec file, or - to read it from stdin")
    p.add_argument("--distance", type=int, default=5, help="blocks ahead of the player")
    p.add_argument("--player")
    p.add_argument("--pace", type=float, default=0, metavar="SECONDS",
                   help="build up layer by layer over this many seconds")
    p.add_argument("--say", help="what was asked, shown on the status bar")
    p.add_argument("--at", nargs=3, type=int, metavar=("X", "Y", "Z"),
                   help="build at this exact spot (the spec's 0 0 0) instead of in front of you")
    p.add_argument("--facing", choices=[name for name, _ in FACINGS],
                   help="with --at: which way the spec's forward points (default: where you face)")
    p = sub.add_parser("demo", help="build a small tower to watch the status beacon")
    p.add_argument("--say", help="what was asked, shown on the status bar")
    p.add_argument("--distance", type=int, default=8, help="blocks ahead of the player")
    p.add_argument("--player")
    p.add_argument("--pace", type=float, default=12, metavar="SECONDS")
    p = sub.add_parser("export", help="save a box of the world to builds/<name>.nbt")
    p.add_argument("name", type=name_arg)
    p.add_argument("corner1", nargs=3, type=int, metavar=("X1", "Y1", "Z1"))
    p.add_argument("corner2", nargs=3, type=int, metavar=("X2", "Y2", "Z2"))
    p.add_argument("--flush", action="store_true",
                   help="save the world first even if the bridge changed nothing")
    p = sub.add_parser("place", help="place builds/<name>.nbt with its low corner at X Y Z")
    p.add_argument("name", type=name_arg)
    p.add_argument("position", nargs=3, type=int, metavar=("X", "Y", "Z"))
    p = sub.add_parser("run", help="run a generated file of fill/setblock commands")
    p.add_argument("file")
    p.add_argument("--dry-run", action="store_true", help="check the file, send nothing")
    p.add_argument("--player", help="who the status beacon appears next to")
    p.add_argument("--say", help="what was asked, shown on the status bar")
    p.add_argument("--pace", type=float, default=0, metavar="SECONDS",
                   help="build up layer by layer over this many seconds (for recording)")
    args = parser.parse_args()

    if args.action == "builds":
        for name, fn in BUILDS.items():
            print(f"{name}{inspect.signature(fn)} - {fn.__doc__}")
        return

    load_env()
    Status.detach = True  # don't hold the command while the result is shown
    if args.action == "run":
        try:
            return cmd_run(args)
        except RconError as e:
            sys.exit(f"Error: {e}")
    try:
        with connect() as rcon:
            if args.action == "cmd":
                mark_changed()  # it may be a command that changes blocks
                print(rcon.command(args.command))
            elif args.action == "survey":
                cmd_survey(rcon, args)
            elif args.action == "status":
                cmd_status(rcon, args)
            elif args.action == "spec":
                cmd_spec(rcon, args)
            elif args.action == "demo":
                cmd_demo(rcon, args)
            elif args.action == "export":
                cmd_export(rcon, args)
            elif args.action == "place":
                cmd_place(rcon, args)
            elif args.action == "pose":
                player = resolve_player(rcon, args.player)
                (x, y, z), yaw = player_pose(rcon, player)
                print(f"{player} at {x:.1f} {y:.1f} {z:.1f} facing {facing_from_yaw(yaw)[0]}")
            else:
                cmd_build(rcon, args)
    except RconError as e:
        sys.exit(f"Error: {e}")


if __name__ == "__main__":
    main()
