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
"""

import gzip
import json
from pathlib import Path

from .geometry import local_to_world
from .region import block_name, parse_nbt

KEEP = " "
FIXED = {"air": ".", "cave_air": ".", "water": "~", "lava": "!", "grass_block": "g", "dirt": "d",
         "stone": "#", "sand": "s", "gravel": ":"}
CHARS = [c for c in "abcefhijklmnopqrtuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789*+=-_/|<>^%&@$?;,'`()[]{}"
         if c not in FIXED.values()]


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
                raise CubeError("more than 90 different blocks: use a smaller cube") from e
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
    data = json.loads(path.read_text())
    size, cells = read_grid(data)
    return {k: data[k] for k in ("name", "origin", "facing") if k in data}, size, cells
