"""Pure geometry: player-relative boxes -> world-space /fill commands.

Builds are described in local coordinates (right, up, forward) as seen by
the player: +right is the player's right, +forward is away from them.
"""

import math
import re
from typing import NamedTuple

from .settings import number

FILL_LIMIT = 32  # 32^3 = 32768, the vanilla /fill volume limit (BRIDGE_FILL_MAX, in blocks, if the server allows more)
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


def fill_edge() -> int:
    """The side of the largest cube one /fill may change: the cube root of
    BRIDGE_FILL_MAX (blocks; only if the server's own limit was raised) or 32."""
    return max(1, int(number("BRIDGE_FILL_MAX", FILL_LIMIT ** 3, 1) ** (1 / 3) + 1e-6))


def _spans(lo: int, hi: int):
    edge = fill_edge()
    for start in range(lo, hi + 1, edge):
        yield start, min(start + edge - 1, hi)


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


def merged(cells: dict) -> list[list]:
    """A {(x, y, z): block} dict as [x1, y1, z1, x2, y2, z2, block] boxes: as
    few as a simple pass finds, bottom layer first."""
    boxes = [[x, y, z, x, y, z, block] for (x, y, z), block in cells.items()]
    for axis in (0, 2, 1):
        boxes = _merge(boxes, axis)
    boxes.sort(key=lambda b: (b[1], b[0], b[2]))
    return boxes


def _round(radius: int):
    """Offsets (a, b) of a filled circle of this radius round a centre cell."""
    reach = (radius + 0.5) ** 2
    return {(a, b) for a in range(-radius, radius + 1) for b in range(-radius, radius + 1)
            if a * a + b * b <= reach}


def shape_boxes(kind: str, nums: list[int], block: str, hollow: bool = False) -> list[Box]:
    """Boxes for a round or sloped shape, in local (right, up, forward):

    cyl R U F radius height      an upright cylinder standing on R U F
    sphere R U F radius          a ball centred on R U F
    dome R U F radius            its upper half, standing on R U F
    pyramid R1 U F1 R2 F2        a stepped pyramid (a hip roof) over that rectangle
    line R1 U1 F1 R2 U2 F2       a one-block line between two cells

    `hollow` keeps only the shell: a tube with no caps, a dome or pyramid with
    no floor."""
    need = {"cyl": 5, "sphere": 4, "dome": 4, "pyramid": 5, "line": 6}
    if kind not in need:
        raise ValueError(f"'{kind}' is not a shape")
    if len(nums) != need[kind]:
        raise ValueError(f"{kind} takes {need[kind]} numbers")
    if kind != "line" and not 0 <= nums[3] <= 64 and kind != "pyramid":
        raise ValueError(f"{kind} radius must be 0 to 64")
    if max(abs(v) for v in nums) > 400:
        raise ValueError(f"{kind} is too big or too far from the build's origin")
    cells = set()
    if kind == "cyl":
        r0, u0, f0, radius, height = nums
        disc = _round(radius)
        if hollow:
            disc = {(a, b) for a, b in disc
                    if not {(a + 1, b), (a - 1, b), (a, b + 1), (a, b - 1)} <= disc}
        cells = {(r0 + a, u0 + h, f0 + b) for a, b in disc for h in range(height)}
    elif kind in ("sphere", "dome"):
        r0, u0, f0, radius = nums
        reach = (radius + 0.5) ** 2
        span = range(-radius, radius + 1)
        ball = {(a, h, b) for a in span for h in span for b in span
                if a * a + h * h + b * b <= reach}
        if hollow:
            ball = {(a, h, b) for a, h, b in ball if not {
                (a + 1, h, b), (a - 1, h, b), (a, h + 1, b), (a, h - 1, b),
                (a, h, b + 1), (a, h, b - 1)} <= ball}
        cells = {(r0 + a, u0 + h, f0 + b) for a, h, b in ball if kind == "sphere" or h >= 0}
    elif kind == "pyramid":
        r1, u0, f1, r2, f2 = nums
        (r1, r2), (f1, f2) = sorted((r1, r2)), sorted((f1, f2))
        level = 0
        while r1 <= r2 and f1 <= f2:
            for r in range(r1, r2 + 1):
                for f in range(f1, f2 + 1):
                    if not hollow or r in (r1, r2) or f in (f1, f2):
                        cells.add((r, u0 + level, f))
            r1, r2, f1, f2, level = r1 + 1, r2 - 1, f1 + 1, f2 - 1, level + 1
    else:
        a, b = nums[:3], nums[3:]
        steps = max(abs(q - p) for p, q in zip(a, b))
        cells = {tuple(round(p + (q - p) * i / max(1, steps)) for p, q in zip(a, b))
                 for i in range(steps + 1)}
    return [Box(*box) for box in merged({cell: block for cell in cells})]


def cell_commands(cells: dict) -> list[str]:
    """Commands for a {(x, y, z): block} dict in world coordinates, merged
    into as few /fill boxes as a simple pass finds, bottom layer first."""
    cmds = []
    for x1, y1, z1, x2, y2, z2, block in merged(cells):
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


# Book and sign text (WORLD_CONFIG.md: no written text except the credit book,
# which bridge/credits.py places itself and never sends through these checks).
TEXT = re.compile(r"written_book|writable_book|front_text|back_text|\bpages\b|\bText[1-4]\b|\bmessages\b",
                  re.IGNORECASE)


def carries_text(cmd: str) -> str | None:
    """Why a command may not run because it writes book or sign text, or None."""
    if TEXT.search(cmd):
        return "no written text in this world, except the bridge's credit book (WORLD_CONFIG.md)"
    return None


def check_command(cmd: str) -> str | None:
    """Why a generated command may not run, or None if it may. Only plain
    /fill and /setblock with whole-number positions are allowed, and no text."""
    if problem := carries_text(cmd):
        return problem
    if not ALLOWED.fullmatch(cmd):
        return "not a plain fill or setblock command"
    if cmd.startswith("fill"):
        x1, y1, z1, x2, y2, z2 = map(int, cmd.split()[1:7])
        most = fill_edge() ** 3
        if (abs(x2 - x1) + 1) * (abs(y2 - y1) + 1) * (abs(z2 - z1) + 1) > most:
            return f"fill is larger than {most} blocks"
    return None


# WORLD_CONFIG.md's rules that code can hold a build to. Not applied to undo,
# which puts back exactly what was there.
NOT_IN_THIS_WORLD = {
    "light": "light blocks do not show on Bedrock",
    "structure_void": "structure voids do not show on Bedrock",
    "command_block": "nothing may depend on command blocks",
    "chain_command_block": "nothing may depend on command blocks",
    "repeating_command_block": "nothing may depend on command blocks",
}


RENAMED = {"chain": "iron_chain"}  # old names the game no longer knows


def world_block(block: str) -> str:
    """The block as this world allows it: old names updated, leaves made
    persistent so they never decay; ValueError for a block the world does not allow."""
    name, _, states = block.removeprefix("minecraft:").partition("[")
    if name in NOT_IN_THIS_WORLD:
        raise ValueError(f"{name}: {NOT_IN_THIS_WORLD[name]} (WORLD_CONFIG.md)")
    if name in RENAMED:
        name = RENAMED[name]
        block = name + (f"[{states}" if states else "")
    if not name.endswith("_leaves"):
        return block
    kept = [s for s in states.rstrip("]").split(",") if s and not s.startswith("persistent=")]
    return f"{name}[{','.join(kept + ['persistent=true'])}]"


def world_command(cmd: str) -> str:
    """A plain fill or setblock with its placed block held to world_block (a
    `replace` filter is left alone, so it still matches what is there)."""
    parts = cmd.split()
    at = {"fill": 7, "setblock": 4}.get(parts[0]) if parts else None
    if at is None or len(parts) <= at:
        return cmd
    parts[at] = world_block(parts[at])
    return " ".join(parts)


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
