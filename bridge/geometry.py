"""Pure geometry: player-relative boxes -> world-space /fill commands.

Builds are described in local coordinates (right, up, forward) as seen by
the player: +right is the player's right, +forward is away from them.
"""

import math
import re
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


def local_to_world(origin, forward, right: int, up: int, fwd: int) -> tuple[int, int, int]:
    """World position of one local (right, up, forward) cell."""
    fx, fz = forward
    return (origin[0] - right * fz + fwd * fx, origin[1] + up, origin[2] + right * fx + fwd * fz)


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


def _merge(boxes: list[list], axis: int) -> list[list]:
    """Join boxes that touch along `axis` and match on everything else.
    A box is [x1, y1, z1, x2, y2, z2, block]."""
    groups: dict[tuple, list[list]] = {}
    for box in boxes:
        key = tuple(v for i, v in enumerate(box) if i not in (axis, axis + 3))
        groups.setdefault(key, []).append(box)
    out = []
    for group in groups.values():
        group.sort(key=lambda b: b[axis])
        current = group[0]
        for box in group[1:]:
            if box[axis] == current[axis + 3] + 1:
                current[axis + 3] = box[axis + 3]
            else:
                out.append(current)
                current = box
        out.append(current)
    return out


def cell_commands(cells: dict) -> list[str]:
    """Commands for a {(x, y, z): block} dict in world coordinates, merged
    into as few /fill boxes as a simple pass finds, bottom layer first."""
    boxes = [[x, y, z, x, y, z, block] for (x, y, z), block in cells.items()]
    for axis in (0, 2, 1):
        boxes = _merge(boxes, axis)
    boxes.sort(key=lambda b: (b[1], b[0], b[2]))
    cmds = []
    for x1, y1, z1, x2, y2, z2, block in boxes:
        if not MIN_Y <= y1 <= y2 <= MAX_Y:
            continue
        if (x1, y1, z1) == (x2, y2, z2):
            cmds.append(f"setblock {x1} {y1} {z1} {block}")
            continue
        for xa, xb in _spans(x1, x2):
            for ya, yb in _spans(y1, y2):
                for za, zb in _spans(z1, z2):
                    cmds.append(f"fill {xa} {ya} {za} {xb} {yb} {zb} {block}")
    return cmds


INT = r"-?\d+"
BLOCK = r"#?[a-z0-9_:]+(\[[a-z0-9_=,]+\])?"
ALLOWED = re.compile(
    rf"fill( {INT}){{6}} {BLOCK}( (destroy|hollow|keep|outline|replace( {BLOCK})?))?"
    rf"|setblock( {INT}){{3}} {BLOCK}( (destroy|keep|replace))?"
)


def check_command(cmd: str) -> str | None:
    """Why a generated command may not run, or None if it may. Only plain
    /fill and /setblock with whole-number positions are allowed."""
    if not ALLOWED.fullmatch(cmd):
        return "not a plain fill or setblock command"
    if cmd.startswith("fill"):
        x1, y1, z1, x2, y2, z2 = map(int, cmd.split()[1:7])
        if (abs(x2 - x1) + 1) * (abs(y2 - y1) + 1) * (abs(z2 - z1) + 1) > FILL_LIMIT ** 3:
            return "fill is larger than 32768 blocks"
    return None


def by_layer(cmds: list[str]) -> list[str]:
    """Split each plain /fill into one fill per layer, bottom first, so a
    paced build rises instead of landing in slabs. Order is otherwise kept."""
    out = []
    for cmd in cmds:
        parts = cmd.split()
        if parts[0] != "fill" or (len(parts) > 8 and parts[8] in ("hollow", "outline")):
            out.append(cmd)
            continue
        y1, y2 = sorted((int(parts[2]), int(parts[5])))
        for y in range(y1, y2 + 1):
            out.append(" ".join(parts[:2] + [str(y)] + parts[3:5] + [str(y)] + parts[6:]))
    return out
