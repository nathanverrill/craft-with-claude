"""Pure geometry: player-relative boxes -> world-space /fill commands.

Builds are described in local coordinates (right, up, forward) as seen by
the player: +right is the player's right, +forward is away from them.
"""

import math
from typing import NamedTuple

FILL_LIMIT = 32  # 32^3 = 32768, the vanilla /fill volume limit
MIN_Y, MAX_Y = -64, 319

# name, forward (dx, dz). Minecraft yaw: 0 = south, 90 = west.
FACINGS = [("south", (0, 1)), ("west", (-1, 0)), ("north", (0, -1)), ("east", (1, 0))]


class Box(NamedTuple):
    """An inclusive cuboid of one block type, in local (right, up, forward)."""

    r1: int
    u1: int
    f1: int
    r2: int
    u2: int
    f2: int
    block: str


def facing_from_yaw(yaw: float) -> tuple[str, tuple[int, int]]:
    """Snap a yaw angle to the nearest cardinal direction."""
    return FACINGS[round(yaw / 90) % 4]


def origin_in_front(pos, forward, distance: int) -> tuple[int, int, int]:
    """Block position `distance` blocks ahead of a player standing at `pos`."""
    x, y, z = (math.floor(v) for v in pos)
    return x + forward[0] * distance, y, z + forward[1] * distance


def to_world(box: Box, origin, forward):
    """Rotate/translate a local box into sorted world corners."""
    fx, fz = forward
    rx, rz = -fz, fx  # the player's right-hand direction
    ox, oy, oz = origin
    xs = sorted(ox + r * rx + f * fx for r, f in ((box.r1, box.f1), (box.r2, box.f2)))
    zs = sorted(oz + r * rz + f * fz for r, f in ((box.r1, box.f1), (box.r2, box.f2)))
    ys = sorted((oy + box.u1, oy + box.u2))
    return (xs[0], ys[0], zs[0]), (xs[1], ys[1], zs[1])


def _spans(lo: int, hi: int):
    for start in range(lo, hi + 1, FILL_LIMIT):
        yield start, min(start + FILL_LIMIT - 1, hi)


def fill_commands(boxes, origin, forward) -> list[str]:
    """World-space /fill commands, split to stay under the volume limit
    and clipped to the world's build height."""
    cmds = []
    for box in boxes:
        (x1, y1, z1), (x2, y2, z2) = to_world(box, origin, forward)
        y1, y2 = max(y1, MIN_Y), min(y2, MAX_Y)
        for xa, xb in _spans(x1, x2):
            for ya, yb in _spans(y1, y2):
                for za, zb in _spans(z1, z2):
                    cmds.append(f"fill {xa} {ya} {za} {xb} {yb} {zb} {box.block}")
    return cmds


def footprint(boxes, block: str = "red_wool") -> list[Box]:
    """Ground-level outline of a build's bounding box, for previews."""
    r1 = min(min(b.r1, b.r2) for b in boxes)
    r2 = max(max(b.r1, b.r2) for b in boxes)
    f1 = min(min(b.f1, b.f2) for b in boxes)
    f2 = max(max(b.f1, b.f2) for b in boxes)
    return [
        Box(r1, 0, f1, r2, 0, f1, block),
        Box(r1, 0, f2, r2, 0, f2, block),
        Box(r1, 0, f1, r1, 0, f2, block),
        Box(r2, 0, f1, r2, 0, f2, block),
    ]
