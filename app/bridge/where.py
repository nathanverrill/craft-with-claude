"""Who "me" is, where they stand and look, and where a build goes (`--distance`, `--look`,
`--at`, `--on`).
"""

import math
import os
import re
from pathlib import Path

from . import ledger, live
from .common import NUM, PLAYER_NAME, set_env
from .geometry import FACINGS, MAX_Y, MIN_Y, facing_from_yaw, origin_in_front
from .rcon import Rcon, RconError
from .settings import number
from .status import lift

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
    try:
        player = resolve_player(rcon, args.player)
        pos, yaw, pitch = player_view(rcon, player)
    except RconError:
        # --at and --on name the spot themselves: build there with nobody online
        # (long builds keep going when the player leaves or the server restarts).
        if not (args.at or args.on):
            raise
        player, yaw, pitch = "", 0.0, 0.0
        pos = tuple(args.at) if args.at else None
    facing, forward = facing_from_yaw(yaw)
    if args.on:  # in the frame of something built before
        entry = ledger.find(args.on)
        if not entry or not entry.get("origin"):
            raise SystemExit(f"No build called '{args.on}' with a known origin. Try: bridge list")
        origin, facing = tuple(entry["origin"]), entry["facing"]
        return player, pos or origin, origin, facing, dict(FACINGS)[facing], f"on {entry['name']}"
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


YAWS = {"south": 0, "west": 90, "north": 180, "east": -90}
