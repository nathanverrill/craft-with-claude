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

from .geometry import local_to_world, world_block
from .region import AIR, block_name, parse_nbt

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
