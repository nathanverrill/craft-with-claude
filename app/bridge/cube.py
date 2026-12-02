"""A build is a cube of blocks: what goes where, nothing else.

The builder gets a brief, its cube and what the cube holds now (`bridge
cube`), decides what blocks the cube should hold, and writes them to a file.
`bridge put` places the file. Two formats:

- **Grid** (`.grid.json`), plain text a builder can read and write, using the
  central block codes in `bridge/blocks.json` (two characters per block, the
  same everywhere: `St` stone, `Sa` sand, `Op` oak planks, `..` air, `~~`
  water; `bridge blocks <word>` finds codes):

      {"name": "Stone hut", "origin": [6, 70, 13], "facing": "south", "size": [5, 4, 5],
       "layers": [["CoCoCoCoCo", "CoOpOpOpCo", "CoOpOpOpCo", "CoOpOpOpCo", "CoCoCoCoCo"],
                  ["CoCoCoCoCo", "Co......Co", "Co......Co", "Co......Co", "CoCo..CoCo"]]}

  `size` is [width, height, depth]. `layers` go from the bottom up; each
  layer is `depth` rows from the near edge (the side the player builds from)
  away from them; each row is `width` codes from the player's left to their
  right. The middle code of each row is straight ahead of `origin`, and the
  bottom layer is at `origin`'s y. Two spaces mean "leave this cell as it
  is"; a row or layer that is short leaves the rest as it is. `origin` and
  `facing` are optional: `bridge put --at X Y Z --facing F` (the spot `bridge
  status start` printed) says where the cube goes. A block that has no code
  can be given one in the grid's own "extra": {"!a": "<block id>"}. Older
  grids with a one-character "palette" are still read.

- **Structure** (`.nbt`), the vanilla structure file (from `bridge export`,
  Minecraft's structure blocks, or any tool that writes them): x is the
  player's right, y up, z away from the player; every cell is set.
"""

import gzip
import json
from functools import cache
from pathlib import Path

from .geometry import local_to_world
from .region import block_name, parse_nbt

KEEP = "  "
BLOCKS = Path(__file__).resolve().parent / "blocks.json"
SHAPE = ("facing", "half", "type", "axis")  # the settings a code can carry; the game works out the rest


@cache
def codes() -> dict[str, str]:
    """code -> block, from the central list."""
    return json.loads(BLOCKS.read_text())["codes"]


@cache
def by_block() -> dict[str, str]:
    return {b: c for c, b in codes().items()}


def code_for(block: str) -> str | None:
    """The central code for a block as the world reports it, keeping only the
    settings that change its shape (leaf distance, stair shape and the like
    are left to the game)."""
    block = block.removeprefix("minecraft:")
    table = by_block()
    if block in table:
        return table[block]
    name, _, rest = block.partition("[")
    props = dict(p.split("=", 1) for p in rest.rstrip("]").split(",") if "=" in p)
    if name.endswith("_leaves"):
        return table.get(f"{name}[persistent=true]")
    kept = {k: v for k, v in props.items() if k in SHAPE}
    if kept:
        exact = f"{name}[{','.join(f'{k}={v}' for k, v in sorted(kept.items()))}]"
        if exact in table:
            return table[exact]
    return table.get(name) if not kept or _is_default(name, kept) else None


def _is_default(name: str, kept: dict) -> bool:
    defaults = {"facing": "north", "half": "bottom", "type": "bottom", "axis": "y"}
    return all(defaults.get(k) == v for k, v in kept.items())


class CubeError(ValueError):
    pass


def read_grid(data: dict) -> tuple[tuple[int, int, int], dict]:
    """(size, {(right, up, forward): block}) from a grid; right is centred
    on the origin (column `width // 2` is right 0)."""
    try:
        w, h, d = (int(v) for v in data["size"])
        layers = data["layers"]
    except (KeyError, TypeError, ValueError) as e:
        raise CubeError(f"a grid needs size [w, h, d] and layers ({e})") from e
    if "palette" in data:  # an older grid: one character a block, its own key
        table, step, keep = {str(k): v for k, v in data["palette"].items()}, 1, " "
    else:
        table, step, keep = {**codes(), **data.get("extra", {})}, 2, KEEP
    if len(layers) > h:
        raise CubeError(f"{len(layers)} layers but the cube is {h} high")
    cells = {}
    for u, layer in enumerate(layers):
        if len(layer) > d:
            raise CubeError(f"layer {u} has {len(layer)} rows but the cube is {d} deep")
        for f, row in enumerate(layer):
            if len(row) > w * step:
                raise CubeError(f"layer {u}, row {f} has {len(row) // step} cells but the cube is {w} wide")
            if len(row) % step:
                raise CubeError(f"layer {u}, row {f} is {len(row)} characters: codes are {step} each")
            for i in range(0, len(row), step):
                code = row[i:i + step]
                if code == keep:
                    continue
                if code not in table:
                    raise CubeError(f"layer {u}, row {f}: {code!r} is not a block code "
                                    "(see bridge/blocks.json or `bridge blocks <word>`)")
                if table[code]:
                    cells[i // step - w // 2, u, f] = table[code].removeprefix("minecraft:")
    return (w, h, d), cells


def to_grid(size, cells: dict, **extra) -> dict:
    """A grid of central codes for local cells (right centred, as read_grid
    gives them). Blocks with no code go in the grid's own "extra"."""
    w, h, d = size
    own: dict[str, str] = {}
    mine: dict[str, str] = {}

    def code(block):
        c = code_for(block)
        if c:
            return c
        if block not in mine:
            c = "!" + "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"[len(mine) % 62]
            if len(mine) >= 62:
                raise CubeError("more than 62 blocks with no code: run scripts/make_blocks.py")
            mine[block], own[c] = c, block
        return mine[block]
    layers = []
    for u in range(h):
        rows = ["".join(code(cells[(i - w // 2, u, f)]) if (i - w // 2, u, f) in cells else KEEP
                        for i in range(w)).rstrip() for f in range(d)]
        rows = [r + " " if len(r) % 2 else r for r in rows]  # rstrip may cut half a "  "
        while rows and not rows[-1]:
            rows.pop()
        layers.append(rows)
    while layers and not layers[-1]:
        layers.pop()
    grid = {**extra, "size": [w, h, d], "layers": layers}
    if own:
        grid["extra"] = own
    return grid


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
    data = json.loads(path.read_text())
    size, cells = read_grid(data)
    return {k: data[k] for k in ("name", "origin", "facing") if k in data}, size, cells
