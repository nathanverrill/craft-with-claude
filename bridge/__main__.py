"""Craft with Claude bridge CLI. Run from the repo root:

    python3 -m bridge cmd "time set day"
    python3 -m bridge pose [player]
    python3 -m bridge builds
    python3 -m bridge build eiffel --distance 20 height=120 [--preview]
    python3 -m bridge survey --distance 10 --width 48 --depth 48 [--name site]
    python3 -m bridge run out/build.txt [--dry-run] [--pace 60]
    python3 -m bridge export name X1 Y1 Z1 X2 Y2 Z2    # save a box to builds/name.nbt
    python3 -m bridge place name X Y Z                  # place builds/name.nbt there
"""

import argparse
import inspect
import json
import os
import re
import shutil
import sys
import time
from pathlib import Path

from .builds import BUILDS
from .geometry import (
    by_layer, check_command, facing_from_yaw, fill_commands, footprint, origin_in_front,
)
from .rcon import Rcon, RconError
from .region import World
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


def send(rcon: Rcon, cmds: list[str], pace: float) -> tuple[int, set[str]]:
    """Run commands and return (how many were sent, distinct error replies).
    With `pace`, the build goes up layer by layer over that many seconds."""
    if pace > 0:
        cmds = by_layer(cmds)
    problems = set()
    for cmd in cmds:
        reply = rcon.command(cmd)
        if not reply.startswith(OK_REPLIES):
            problems.add(reply)
        if pace > 0:
            time.sleep(pace / len(cmds))
    return len(cmds), problems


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

    sent, problems = send(rcon, fill_commands(boxes, origin, forward), args.pace)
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
    rcon.command("save-all flush")  # the survey reads the save on disk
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
    rcon.command("save-all flush")  # export reads the save on disk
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
    try:
        rcon.command("reload")
        time.sleep(3)  # the reload runs in the background
        print(rcon.command(f"place template minecraft:{args.name} {x} {y} {z}"))
    finally:
        shutil.rmtree(pack)
        rcon.command("reload")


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
        sent, problems = send(rcon, cmds, args.pace)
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
    p.add_argument("--preview", action="store_true", help="only outline the footprint")
    p.add_argument("--pace", type=float, default=0, metavar="SECONDS",
                   help="build up layer by layer over this many seconds (for recording)")
    p = sub.add_parser("survey", help="read the terrain in front of a player into out/")
    p.add_argument("--distance", type=int, default=10, help="blocks ahead of the player")
    p.add_argument("--width", type=int, default=48)
    p.add_argument("--depth", type=int, default=48)
    p.add_argument("--player")
    p.add_argument("--name", default="site", help="file name stem in out/")
    p = sub.add_parser("export", help="save a box of the world to builds/<name>.nbt")
    p.add_argument("name", type=name_arg)
    p.add_argument("corner1", nargs=3, type=int, metavar=("X1", "Y1", "Z1"))
    p.add_argument("corner2", nargs=3, type=int, metavar=("X2", "Y2", "Z2"))
    p = sub.add_parser("place", help="place builds/<name>.nbt with its low corner at X Y Z")
    p.add_argument("name", type=name_arg)
    p.add_argument("position", nargs=3, type=int, metavar=("X", "Y", "Z"))
    p = sub.add_parser("run", help="run a generated file of fill/setblock commands")
    p.add_argument("file")
    p.add_argument("--dry-run", action="store_true", help="check the file, send nothing")
    p.add_argument("--pace", type=float, default=0, metavar="SECONDS",
                   help="build up layer by layer over this many seconds (for recording)")
    args = parser.parse_args()

    if args.action == "builds":
        for name, fn in BUILDS.items():
            print(f"{name}{inspect.signature(fn)} - {fn.__doc__}")
        return

    load_env()
    if args.action == "run":
        try:
            return cmd_run(args)
        except RconError as e:
            sys.exit(f"Error: {e}")
    try:
        with connect() as rcon:
            if args.action == "cmd":
                print(rcon.command(args.command))
            elif args.action == "survey":
                cmd_survey(rcon, args)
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
