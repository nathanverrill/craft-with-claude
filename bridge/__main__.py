"""Craft with Claude bridge CLI. Run from the repo root:

    python3 -m bridge cmd "time set day"
    python3 -m bridge pose [player]
    python3 -m bridge builds
    python3 -m bridge build eiffel --distance 20 height=120 [--preview]
"""

import argparse
import inspect
import os
import re
import sys
from pathlib import Path

from .builds import BUILDS
from .geometry import facing_from_yaw, fill_commands, footprint, origin_in_front
from .rcon import Rcon, RconError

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


def cmd_build(rcon: Rcon, args) -> None:
    if args.name not in BUILDS:
        raise SystemExit(f"Unknown build '{args.name}'. Available: {', '.join(BUILDS)}")
    try:
        boxes = BUILDS[args.name](**parse_params(args.params))
    except TypeError as e:
        raise SystemExit(f"Bad parameters for {args.name}: {e}")
    player = resolve_player(rcon, args.player)
    pos, yaw = player_pose(rcon, player)
    facing, forward = facing_from_yaw(yaw)
    origin = origin_in_front(pos, forward, args.distance)
    if args.preview:
        boxes = footprint(boxes)

    cmds = fill_commands(boxes, origin, forward)
    problems = set()
    for cmd in cmds:
        reply = rcon.command(cmd)
        if not reply.startswith(("Successfully filled", "No blocks were filled")):
            problems.add(reply)
    what = "Previewed footprint of" if args.preview else "Built"
    print(f"{what} {args.name} {args.distance} blocks {facing} of {player}, "
          f"origin {origin[0]} {origin[1]} {origin[2]} ({len(cmds)} fills)")
    if problems:
        print(f"{len(problems)} distinct errors, e.g.: {sorted(problems)[0]}")
        sys.exit(1)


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
    args = parser.parse_args()

    if args.action == "builds":
        for name, fn in BUILDS.items():
            print(f"{name}{inspect.signature(fn)} - {fn.__doc__}")
        return

    load_env()
    try:
        with connect() as rcon:
            if args.action == "cmd":
                print(rcon.command(args.command))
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
