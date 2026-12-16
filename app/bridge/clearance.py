"""Room to ride under: find low places over ways in the saved world (`bridge clearance`).

    python3 -m bridge clearance X1 Z1 X2 Z2 [--min 5] [--json FILE] [--region DIR] [--bottom 50] [--trees]

WORLD_CONFIG.md asks for at least 5 blocks of air over the surface under
anything a rider on a horse passes under. This reads the region files only
(nothing is loaded or written; online it asks the server to flush first)
and lists the places with less. The heuristics, kept simple:

- Every block is air (with what a rider passes through: grass, flowers,
  torches, rails, signs, buttons, carpets, snow layers, vines), fluid,
  natural ground (stone, dirt, grass, sand, ores and the like), leaves, a way
  block, or built. Leaves, glass, slabs and fences are solid: a ceiling.
- A *low cell* is a surface (a solid block with at least 2 air above it)
  under a ceiling with fewer than `--min` air between. A ceiling of natural
  ground is ignored (overhangs, caves); so is anything under y `--bottom`
  (mines, deep caves, ancient cities).
- A *way* is a surface a rider uses: race and road blocks (black, gray and
  light gray concrete, smooth stone, stone bricks, polished andesite,
  deepslate tiles, their slabs and stairs) and path blocks (dirt path,
  gravel, coarse dirt, packed mud, mud bricks; gravel and coarse dirt are
  natural ground when overhead).
- Low cells side by side, surfaces within 1 block in height, form a *spot*.
  A spot counts if at least 3 of its cells are over a way, so grass under
  the same deck, continuing the run, is part of it; and if it is at least
  3 blocks long or wide (it spans the way: not a lamp arm or a sign).
- *A passage, not a room*: an edge of the spot is open where the next
  column has a surface within 1 block in height with room to ride (`--min`
  air, open sky, or a natural ceiling, as at a tunnel mouth in a cutting).
  A spot counts if, along x or z, at least 3 rows (all, if fewer) run
  straight from an open end to an open end; or its open edges make 2 or
  more mouths at least 3 wide (or the spot's width, if less), as in a bend;
  or it is a corridor (4 times as long as wide) with one such mouth. A room
  with a door in each end wall has only door-wide mouths and is left out.
- *Trees*: a spot whose ceiling is mostly leaves (with logs and fences,
  80% or more) is a tree over the way and left out unless `--trees`.

Then what is a passage yet nothing a rider passes under is left out, in
this order (a spot mostly under tree limbs skips these: it is judged as a
tree). A *wall* beside a low cell is a column solid all the way from its
surface to its ceiling.

- *Upper storey*: half or more of the cells stand on a built floor (up to 3
  thick) over a low built room (2 to `--min`-1 air on a built floor): a
  storey inside a building, not the ground.
- *Over a street*: an eave run (below) over way blocks with open way going
  on 3 blocks or more straight out beyond it, at 3 or more cells: an awning
  or eave over a road or a street. Reported, and none of the rest applies.
- *Ledge*: a spot 1 block wide whose cells (80%) have, on both sides across
  it, a wall or no surface level with it or a step up: a balcony slab under
  the next, a slot between walls. Nobody rides a 1-block ledge, and a horse
  (1.4 blocks wide) does not fit a 1-block slot.
- *Eave or verandah*: a run of 1 or 2 cells straight out from a wall (one
  that goes on along the next cell, or turns a corner there; not a lone
  post with an arm), not closed by a wall at its far end, unless it is 1
  cell between two walls. When such runs and the cells next to them make
  80% of the spot, it is an overhang ring beside a building's wall: a rider
  passes beside it, under open sky.
- *Room*: walls along 85% of the spot's edge, or 70% with a low storey
  above half its ceiling (a storey over a storey); not a corridor (under 4
  wide on average) and with fewer than 2 mouths onto a way (3 wide, or the
  spot's width): a road through a tunnel, a passage through a building or
  a lane under a canopy has 2.

The kind is a guess. A spot 3 blocks or less along its passage is an
*opening* (gateway, arch, garage door) when closed at the sides under 3 or
more blocks, otherwise a *gantry*. Longer, it is a *tunnel* under 4 or more
solid blocks or natural ground, or when walls close its sides, and else a
*bridge*.

Fast because a chunk section is unpacked only if its palette holds a way
block, or it lies up to 2 sections above one in that chunk or the next;
all-air sections are skipped from the palette alone. Each region file is
read once, several at a time in separate processes, with a ring of chunks
from the regions around it so spots on a border see their neighbours.
"""

import gzip
import json
import os
import re
import struct
import time
import zlib
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

# Block classes, one byte each so a column is a byte string a regex can read.
AIR, FLUID, NATURAL, TREE, WAY, PATH, BUILT = b".", b"~", b"n", b"t", b"w", b"p", b"s"
GROUND_PATH = b"g"  # gravel, coarse dirt: a path underfoot, natural ground overhead
WAYS = (WAY, PATH, GROUND_PATH)

WAY_BASE = ("black_concrete", "gray_concrete", "light_gray_concrete", "smooth_stone", "stone_bricks",
            "polished_andesite", "deepslate_tiles")
WAY_BLOCKS = set(WAY_BASE) | {"smooth_stone_slab", "stone_brick_slab", "stone_brick_stairs",
                              "polished_andesite_slab", "polished_andesite_stairs", "deepslate_tile_slab",
                              "deepslate_tile_stairs"}
PATH_BLOCKS = {"dirt_path", "gravel", "coarse_dirt", "packed_mud", "mud_bricks", "mud_brick_slab",
               "mud_brick_stairs"}
NATURAL_BLOCKS = {
    "stone", "dirt", "grass_block", "rooted_dirt", "podzol", "mycelium", "sand", "red_sand", "sandstone",
    "red_sandstone", "deepslate", "granite", "diorite", "andesite", "tuff", "calcite", "clay", "mud",
    "moss_block", "snow_block", "ice", "packed_ice", "blue_ice", "dripstone_block", "bedrock", "terracotta",
    "netherrack", "suspicious_sand", "suspicious_gravel", "smooth_basalt", "amethyst_block", "pale_moss_block",
    "pointed_dripstone", "sculk", "cobbled_deepslate", "magma_block", "obsidian", "budding_amethyst",
}
TREE_PARTS = ("_leaves", "_log", "_wood", "_stem", "_hyphae", "mushroom_block", "shelf_mushroom")
FLUIDS = {"water", "lava", "bubble_column", "kelp", "kelp_plant", "seagrass", "tall_seagrass"}
PASSABLE = {
    "air", "cave_air", "void_air", "short_grass", "grass", "tall_grass", "fern", "large_fern", "dead_bush",
    "dandelion", "poppy", "blue_orchid", "allium", "azure_bluet", "oxeye_daisy", "cornflower",
    "lily_of_the_valley", "sunflower", "lilac", "rose_bush", "peony", "torchflower", "pink_petals",
    "wildflowers", "leaf_litter", "bush", "firefly_bush", "short_dry_grass", "tall_dry_grass", "torch",
    "redstone_wire", "tripwire", "vine", "glow_lichen", "light", "snow", "sweet_berry_bush", "sugar_cane",
    "cobweb", "lever", "ladder", "rail", "string", "structure_void", "closed_eyeblossom", "open_eyeblossom",
    "sculk_vein", "moss_carpet", "pale_moss_carpet", "hanging_roots", "spore_blossom", "cave_vines",
    "cave_vines_plant", "brown_mushroom", "red_mushroom",
}
PASSABLE_ENDINGS = ("_torch", "_sign", "_banner", "_button", "_pressure_plate", "_carpet", "_rail",
                    "_sapling", "_tulip", "_vines", "_vines_plant", "_roots", "_fungus", "_coral_fan")


def classify(name: str) -> bytes:
    """One block name ('oak_slab[type=top]', with or without minecraft:) -> its class byte."""
    base = name.removeprefix("minecraft:").partition("[")[0]
    if base in PASSABLE or base.endswith(PASSABLE_ENDINGS):
        return AIR
    if base in FLUIDS:
        return FLUID
    if base in WAY_BLOCKS:
        return WAY
    if base in ("gravel", "coarse_dirt"):
        return GROUND_PATH
    if base in PATH_BLOCKS:
        return PATH
    if base in NATURAL_BLOCKS or base.endswith("_ore") or base.endswith("_terracotta") and "glazed" not in base:
        return NATURAL
    if base.endswith("_leaves"):
        return TREE
    return BUILT


SOLID = rb"[^.~]"
RUNS = re.compile(rb"(?<=[^.~])\.+")  # each air run with a solid block under it


def column_cells(codes: bytes, y0: int, minimum: int, names=None, top_open: bool = True):
    """Surfaces in one column, given its class bytes from y0 up.

    Returns (low, open): low is a list of dicts for low cells (a surface with
    2 .. minimum-1 air under a non-natural ceiling); open is the list of
    every surface height with 2 air or more above it, where a spot's edge
    can lead out. names(y) gives the block name at y, for
    the report."""
    low, opened = [], []
    end = len(codes)
    for m in RUNS.finditer(codes):
        s, e = m.start() - 1, m.end()
        gap = e - m.start()
        if e == end:
            if top_open or gap >= 2:
                opened.append(y0 + s)
            continue
        if gap < 2:
            continue
        ceil = codes[e:e + 1]
        if gap >= minimum or ceil in (NATURAL, GROUND_PATH):
            opened.append(y0 + s)
            continue
        if ceil == FLUID:
            continue
        thick, natural = 0, False
        for k in range(e, end):
            c = codes[k:k + 1]
            if c in (AIR, FLUID):
                break
            thick += 1
            natural |= c in (NATURAL, GROUND_PATH)
        else:
            thick = max(thick, 99)  # solid to the top of what was read
        low.append({"y": y0 + s, "air": gap, "surface": codes[s:s + 1].decode(), "ceiling": ceil.decode(),
                    "thick": thick, "natural_above": natural,
                    "below": names(y0 + s) if names else "", "above": names(y0 + e) if names else ""})
    return low, opened


# ---------------------------------------------------------------- reading regions

SCALARS = {1: "b", 2: "h", 3: "i", 4: "q", 5: "f", 6: "d"}


def parse_nbt(data: bytes):
    """Uncompressed NBT -> Python values, like region.parse_nbt, but long arrays
    stay raw bytes (unpacked only for the sections that are read)."""
    pos = 0
    mv = memoryview(data)

    def num(fmt: str):
        nonlocal pos
        size = struct.calcsize(fmt)
        v = struct.unpack_from(">" + fmt, data, pos)[0]
        pos += size
        return v

    def string() -> str:
        nonlocal pos
        n = num("H")
        s = bytes(mv[pos:pos + n]).decode("utf-8", "replace")
        pos += n
        return s

    def payload(tag: int):
        nonlocal pos
        if tag in SCALARS:
            return num(SCALARS[tag])
        if tag == 7:
            n = num("i")
            pos += n
            return None  # byte arrays (light) are not needed
        if tag == 8:
            return string()
        if tag == 9:
            kind = data[pos]
            pos += 1
            count = num("i")
            return [payload(kind) for _ in range(count)]
        if tag == 10:
            out = {}
            while (kind := data[pos]) != 0:
                pos += 1
                key = string()
                out[key] = payload(kind)
            pos += 1
            return out
        if tag == 11:
            n = num("i")
            pos += 4 * n
            return None
        if tag == 12:
            n = num("i")
            raw = bytes(mv[pos:pos + 8 * n])
            pos += 8 * n
            return raw
        raise ValueError(f"Unknown NBT tag {tag}")

    root = data[pos]
    pos += 1
    string()
    return payload(root)


def block_name(entry) -> str:
    from .region import block_name as name
    return name(entry)


def unpack(raw: bytes | None, size: int) -> bytes | list[int]:
    """A section's 4096 palette indices (bytes when the palette fits in a byte)."""
    if not raw:
        return bytes(4096)
    bits = max(4, (size - 1).bit_length())
    per, mask = 64 // bits, (1 << bits) - 1
    shifts = range(0, per * bits, bits)
    longs = struct.unpack(f">{len(raw) // 8}Q", raw)
    out = [(v >> s) & mask for v in longs for s in shifts][:4096]
    return bytes(out) if size <= 256 else out


class Section:
    __slots__ = ("names", "table", "raw", "uniform", "_idx", "_codes")

    def __init__(self, names: list[str], raw: bytes | None):
        self.names = names
        self.table = b"".join(classify(n) for n in names)
        self.raw = raw
        self.uniform = len(names) == 1 or not raw
        self._idx = self._codes = None

    def indices(self):
        if self._idx is None:
            self._idx = unpack(self.raw, len(self.names))
        return self._idx

    def codes(self) -> bytes:
        """4096 class bytes, indexed y*256 + z*16 + x."""
        if self._codes is None:
            if self.uniform:
                self._codes = self.table[:1] * 4096
            else:
                idx = self.indices()
                if isinstance(idx, bytes):
                    self._codes = idx.translate(self.table + bytes(256 - len(self.table)))
                else:
                    self._codes = bytes(self.table[i] for i in idx)
        return self._codes

    def name(self, i: int) -> str:
        return self.names[0] if self.uniform else self.names[self.indices()[i]]


EMPTY = Section(["air"], None)


def read_chunk(raw: bytes | None, cx: int, cz: int) -> dict[int, Section] | None:
    if not raw:
        return None
    i = 4 * ((cx & 31) + (cz & 31) * 32)
    offset = int.from_bytes(raw[i:i + 3], "big") * 4096
    if not offset:
        return None
    (length,) = struct.unpack(">i", raw[offset:offset + 4])
    kind, body = raw[offset + 4], raw[offset + 5:offset + 4 + length]
    if kind == 1:
        body = gzip.decompress(body)
    elif kind == 2:
        body = zlib.decompress(body)
    elif kind != 3:
        return None  # external or unknown compression: not read
    root = parse_nbt(body)
    out = {}
    for sec in root.get("sections", []):
        st = sec.get("block_states")
        if st and st.get("palette"):
            names = [block_name(e) for e in st["palette"]]
            if len(names) == 1 and classify(names[0]) == AIR:
                continue
            out[sec["Y"]] = Section(names, st.get("data"))
    return out


def scan_region(region_dir: str, rx: int, rz: int, box, minimum: int, bottom: int = -64) -> dict:
    """Low cells in one region file's part of the box, and the open surfaces of
    the columns next to them (some of which lie in the next region)."""
    began = time.time()
    x1, z1, x2, z2 = box
    files: dict[tuple[int, int], bytes | None] = {}

    def region_bytes(fx, fz):
        if (fx, fz) not in files:
            p = Path(region_dir) / f"r.{fx}.{fz}.mca"
            files[fx, fz] = p.read_bytes() if p.exists() else None
        return files[fx, fz]

    cx_lo, cx_hi = max(rx * 32, (x1 >> 4)) - 1, min(rx * 32 + 31, (x2 >> 4)) + 1
    cz_lo, cz_hi = max(rz * 32, (z1 >> 4)) - 1, min(rz * 32 + 31, (z2 >> 4)) + 1
    chunks: dict[tuple[int, int], dict[int, Section]] = {}
    ways: dict[tuple[int, int], set[int]] = {}
    for cx in range(cx_lo, cx_hi + 1):
        for cz in range(cz_lo, cz_hi + 1):
            secs = read_chunk(region_bytes(cx >> 5, cz >> 5), cx, cz)
            if secs is None:
                continue
            chunks[cx, cz] = secs
            w = {sy for sy, s in secs.items() if sy >= bottom >> 4 and any(k in s.table for k in WAYS)}
            if w:
                ways[cx, cz] = w
    surfaces: dict[tuple[int, int], list[int]] = {}
    low: list[dict] = []
    for (cx, cz), secs in chunks.items():
        window = set()
        for dx in (-1, 0, 1):
            for dz in (-1, 0, 1):
                for sy in ways.get((cx + dx, cz + dz), ()):
                    window.update((sy, sy + 1, sy + 2))
        if not window:
            continue
        own = (cx >> 5, cz >> 5) == (rx, rz)
        for lo, hi in _runs(sorted(window)):
            stack = [secs.get(sy, EMPTY) for sy in range(lo, hi + 1)]
            codes = [s.codes() for s in stack]
            above = secs.get(hi + 1)
            top_open = above is None or set(above.table) == {AIR[0]}
            for c in range(256):
                x, z = cx * 16 + (c & 15), cz * 16 + (c >> 4)
                col = b"".join(cd[c::256] for cd in codes)
                if col.count(46) == len(col):
                    continue

                def names(y, c=c, lo=lo, stack=stack):
                    return stack[(y >> 4) - lo].name(((y & 15) << 8) | c)

                cells, opened = column_cells(col, lo * 16, minimum, names, top_open)
                if opened:
                    surfaces.setdefault((x, z), []).extend(opened)
                cells = [cell for cell in cells if cell["y"] >= bottom]
                if cells and own and x1 <= x <= x2 and z1 <= z <= z2:
                    for cell in cells:
                        cell["x"], cell["z"] = x, z
                    low.extend(cells)
    def code_at(x, y, z):
        sec = chunks.get((x >> 4, z >> 4), {}).get(y >> 4)
        i = ((y & 15) << 8) | ((z & 15) << 4) | (x & 15)
        return AIR if sec is None else sec.codes()[i:i + 1]

    want = set()
    for cell in low:
        x, z = cell["x"], cell["z"]
        annotate(cell, code_at, minimum)
        for k in range(1, REACH + 1):
            want.update(((x - k, z), (x + k, z), (x, z - k), (x, z + k)))
    near = {f"{x},{z}": surfaces[x, z] for x, z in want if (x, z) in surfaces}
    near_ways = {f"{x},{z}": [y for y in surfaces[x, z] if code_at(x, y, z) in WAYS]
                 for x, z in want if (x, z) in surfaces}
    return {"low": low, "open": near, "open_ways": {k: v for k, v in near_ways.items() if v},
            "chunks": len(chunks), "seconds": round(time.time() - began, 2)}


def _runs(values: list[int]):
    start = prev = None
    for v in values:
        if start is None:
            start = prev = v
        elif v == prev + 1:
            prev = v
        else:
            yield start, prev
            start = prev = v
    if start is not None:
        yield start, prev


# ---------------------------------------------------------------- what stands beside and below a low cell

SIDES = ((-1, 0), (1, 0), (0, -1), (0, 1))  # bit 1, 2, 4, 8 of a cell's "walls"
REACH = 5  # how far out from a low cell open surfaces are noted: an eave (2), then the street beyond it (3)


def annotate(cell: dict, code_at, minimum: int = 5) -> None:
    """Add to a low cell what its neighbours are, from code_at(x, y, z) -> class byte.

    walls: a bit for each side (SIDES order) where the next column is solid
    all the way from the surface to the ceiling, a wall beside the cell.
    storey: the surface is a built floor (3 blocks thick at most) over a low
    built room (2 to `minimum`-1 air over a built floor): a storey above a
    storey, not ground."""
    x, y, z, air = cell["x"], cell["y"], cell["z"], cell["air"]
    bits = 0
    for n, (dx, dz) in enumerate(SIDES):
        if all(code_at(x + dx, y + k, z + dz) not in (AIR, FLUID) for k in range(1, air + 1)):
            bits |= 1 << n
    cell["walls"] = bits
    storey = False
    if cell["surface"] not in "ng":
        k = y  # down through the floor to its underside
        while k > y - 3 and code_at(x, k - 1, z) not in (AIR, FLUID, NATURAL, GROUND_PATH):
            k -= 1
        if code_at(x, k - 1, z) == AIR:
            gap = 0
            while gap < minimum and code_at(x, k - 1 - gap, z) == AIR:
                gap += 1
            storey = 2 <= gap < minimum and code_at(x, k - 1 - gap, z) not in (AIR, FLUID, NATURAL, GROUND_PATH)
    cell["storey"] = storey
    k = y + air + 1  # up through the ceiling to its top
    while k < y + air + 4 and code_at(x, k, z) not in (AIR, FLUID, NATURAL, GROUND_PATH):
        k += 1
    gap = 0
    while gap < minimum and code_at(x, k + gap, z) == AIR:
        gap += 1
    cell["storey_above"] = (k > y + air + 1 and 2 <= gap < minimum
                            and code_at(x, k + gap, z) not in (AIR, FLUID, NATURAL, GROUND_PATH))


# ---------------------------------------------------------------- spots

MIN_WAY_CELLS = 3  # a spot is over a way if at least this many of its cells are
MIN_SPAN = 3       # and spans a way if it is at least this long or wide


def find_spots(low: list[dict], opened: dict[tuple[int, int], list[int]], minimum: int = 5,
               trees: bool = False, open_ways: dict | None = None) -> tuple[list[dict], Counter]:
    """Group low cells into spots and keep the passages over ways.
    `opened` is {(x, z): [surface heights with room to ride]} for columns
    around them. Returns (spots, counts of what was left out)."""
    by_col: dict[tuple[int, int], list[int]] = defaultdict(list)
    for i, c in enumerate(low):
        by_col[c["x"], c["z"]].append(i)
    seen, dropped, spots = set(), Counter(), []
    for start in range(len(low)):
        if start in seen:
            continue
        seen.add(start)
        group, todo = [], [start]
        while todo:
            i = todo.pop()
            group.append(i)
            c = low[i]
            for nx, nz in ((c["x"] - 1, c["z"]), (c["x"] + 1, c["z"]), (c["x"], c["z"] - 1), (c["x"], c["z"] + 1)):
                for j in by_col.get((nx, nz), ()):
                    if j not in seen and abs(low[j]["y"] - c["y"]) <= 1:
                        seen.add(j)
                        todo.append(j)
        cells = [low[i] for i in group]
        if sum(c["surface"] in "wpg" for c in cells) < MIN_WAY_CELLS:
            dropped["not over a way"] += 1
            continue
        if _span({(c["x"], c["z"]) for c in cells}) < MIN_SPAN:
            dropped["too small to span a way"] += 1
            continue
        spot = _judge(cells, opened, minimum)
        if spot is None:
            dropped["enclosed (a room)"] += 1
            continue
        if spot["kind"] == "foliage" and not trees:
            dropped["under trees"] += 1
            continue
        why = _not_a_way_under(cells, opened, open_ways or {})
        if why:
            dropped[why] += 1
            continue
        spots.append(spot)
    spots.sort(key=lambda s: (s["least_air"], -s["cells"]))
    return spots, dropped


def _judge(cells: list[dict], opened, minimum: int) -> dict | None:
    cols = {}
    for c in cells:
        cols[c["x"], c["z"]] = c
    xs = [x for x, _ in cols]
    zs = [z for _, z in cols]
    w, d = max(xs) - min(xs) + 1, max(zs) - min(zs) + 1

    def is_open(x, z, y):
        return (x, z) not in cols and any(abs(h - y) <= 1 for h in opened.get((x, z), ()))

    def through(axis: int) -> tuple[int, int, list[int]]:
        """Rows along an axis (0: x, 1: z): how many, how many run open to open, their lengths."""
        rows = defaultdict(list)
        for x, z in cols:
            rows[z if axis == 0 else x].append(x if axis == 0 else z)
        n, lengths = 0, []
        for k, vals in rows.items():
            vals.sort()
            run = [vals[0]]
            hit = False
            for v in vals[1:] + [None]:
                if v is not None and v == run[-1] + 1:
                    run.append(v)
                    continue
                a, b = run[0] - 1, run[-1] + 1
                ca = cols[(run[0], k) if axis == 0 else (k, run[0])]
                cb = cols[(run[-1], k) if axis == 0 else (k, run[-1])]
                pa = (a, k) if axis == 0 else (k, a)
                pb = (b, k) if axis == 0 else (k, b)
                if is_open(*pa, ca["y"]) and is_open(*pb, cb["y"]):
                    hit = True
                    lengths.append(len(run))
                if v is not None:
                    run = [v]
            n += hit
        return len(rows), n, lengths

    passage_axis, depth = None, None
    best = 0
    for axis in (0, 1):
        rows, n, lengths = through(axis)
        if n >= min(3, rows) and n > best:
            best, passage_axis = n, axis
            depth = sorted(lengths)[len(lengths) // 2]
    edges = set()
    for (x, z), c in cols.items():
        for p in ((x - 1, z), (x + 1, z), (x, z - 1), (x, z + 1)):
            if is_open(*p, c["y"]):
                edges.add(p)
    mouths = _clusters(edges)
    wide = min(3, min(w, d))
    big = [m for m in mouths if _span(m) >= wide]
    length = max(w, d)
    narrow = length >= 4 * len(cols) / length  # a corridor: at least 4 times as long as it is wide
    if passage_axis is None and len(big) < 2 and not (big and narrow):
        return None
    if passage_axis is None:
        depth = max(w, d)
    ceilings = Counter(c["above"].partition("[")[0] for c in cells)
    surfaces = Counter(c["below"].partition("[")[0] for c in cells)
    thick = sorted(c["thick"] for c in cells)[len(cells) // 2]
    natural_above = sum(c["natural_above"] for c in cells) * 2 > len(cells)
    leaves = sum(c["ceiling"] == "t" for c in cells)
    tree = sum(c["ceiling"] == "t" or c["above"].partition("[")[0].endswith(TREE_PARTS + ("_fence",))
               for c in cells)
    side = 1 - passage_axis if passage_axis is not None else (0 if w < d else 1)
    sides_open = through(side)[1] > 0
    if leaves * 3 >= len(cells) and tree * 5 >= 4 * len(cells):
        kind = "foliage"
    elif depth <= 3:
        kind = "opening" if not sides_open and (thick >= 3 or natural_above) else "gantry"
    elif thick >= 4 or natural_above:
        kind = "tunnel"
    else:
        kind = "bridge" if sides_open else "tunnel"
    ys = [c["y"] for c in cells]
    return {
        "kind": kind,
        "box": [min(xs), min(ys), min(zs), max(xs), max(ys), max(zs)],
        "least_air": min(c["air"] for c in cells),
        "cells": len(cols),
        "ways": sum(c["surface"] in "wpg" for c in cells),
        "along": None if passage_axis is None else "xz"[passage_axis],
        "above": dict(ceilings.most_common(4)),
        "below": dict(surfaces.most_common(4)),
        "low_cells": sorted([c["x"], c["y"], c["z"], c["air"]] for c in cells
                            if c["air"] == min(cc["air"] for cc in cells))[:200],
    }


STREET = 3      # an overhang is over a street if open way runs on this far beyond it
EAVE_DEPTH = 2  # an eave or verandah reaches at most this far out from its wall
UPPER, ROOM_WALLS, SHUT = 0.5, 0.7, 0.85  # shares for a storey, a room's walls, a shut room


def _not_a_way_under(cells: list[dict], opened, open_ways) -> str | None:
    """Why a passage the rules above kept is still nothing a rider passes
    under (a reason for `left_out`), or None to report it. See the docstring."""
    cols = {(c["x"], c["z"]): c for c in cells}
    n = len(cols)
    limbs = sum(c["above"].partition("[")[0].endswith(TREE_PARTS + ("_fence",)) for c in cols.values())
    if limbs * 2 >= n:
        return None  # a tree's limbs: judged as trees above
    if sum(c.get("storey", False) for c in cols.values()) >= UPPER * n:
        return "room (an upper storey)"
    # Runs out from a wall: an eave or verandah, or an awning over a street.
    eave, street = set(), 0
    for (x, z), c in cols.items():
        for side, (dx, dz) in enumerate(SIDES):
            if not c.get("walls", 0) >> side & 1:
                continue
            if not any(c["walls"] >> SIDES.index((lx, lz)) & 1  # the wall turns a corner here, or
                       # runs on beside the next cell along it
                       or (x + lx, z + lz) in cols and cols[x + lx, z + lz].get("walls", 0) >> side & 1
                       for lx, lz in ((dz, dx), (-dz, -dx))):
                continue  # a post, not a wall: it carries an arm or a beam, not an eave
            run = [(x, z)]
            while len(run) <= EAVE_DEPTH and (run[-1][0] - dx, run[-1][1] - dz) in cols:
                run.append((run[-1][0] - dx, run[-1][1] - dz))
            if len(run) > EAVE_DEPTH or len(run) > 1 and cols[run[-1]].get("walls", 0) >> (side ^ 1) & 1:
                continue  # deeper than an eave, or 2 wide between walls (a gateway, a beam on posts)
            eave.update(run)
            if any(cols[q]["surface"] not in "wpg" for q in run):
                continue  # not over the way itself
            ex, ez, y = run[-1][0] - dx, run[-1][1] - dz, cols[run[-1]]["y"]
            for _ in range(STREET):
                ys = [h for h in open_ways.get((ex, ez), ()) if abs(h - y) <= 1]
                if not ys or (ex, ez) in cols:
                    break
                ex, ez, y = ex - dx, ez - dz, ys[0]
            else:
                street += 1
    if street >= MIN_WAY_CELLS:
        return None  # an awning or eave over a street: reported
    xs, zs = {x for x, _ in cols}, {z for _, z in cols}
    if len(xs) == 1 or len(zs) == 1:
        across = ((0, -1), (0, 1)) if len(zs) == 1 else ((-1, 0), (1, 0))
        shut = sum(all(c.get("walls", 0) >> SIDES.index(d) & 1
                       or not any(0 <= h - c["y"] <= 1 for h in opened.get((x + d[0], z + d[1]), ()))
                       for d in across) for (x, z), c in cols.items())
        if shut * 5 >= 4 * n:
            return "ledge (1 block wide)"
    near = set(eave)
    for x, z in eave:
        near.update(q for q in ((x - 1, z), (x + 1, z), (x, z - 1), (x, z + 1)) if q in cols)
    if eave and len(near) * 5 >= 4 * n:
        return "eave or verandah along a wall"
    walls = edges = 0
    for (x, z), c in cols.items():
        for side, (dx, dz) in enumerate(SIDES):
            if (x + dx, z + dz) not in cols:
                edges += 1
                walls += c.get("walls", 0) >> side & 1
    walled = walls / edges
    upstairs = sum(c.get("storey_above", False) for c in cols.values()) >= UPPER * n
    length = _span(set(cols))
    corridor = n < 4 * length  # under 4 wide on average: a passage, not a room
    if (walled >= SHUT or walled >= ROOM_WALLS and upstairs) and not corridor and _way_mouths(cols, open_ways) < 2:
        return "room (inside a building)"
    return None


def _way_mouths(cols: dict, open_ways) -> int:
    """How many mouths at least 3 wide (or the spot's width, if less) open
    onto a way: a road through a tunnel has two, a room's doors none."""
    edges = set()
    for (x, z), c in cols.items():
        for q in ((x - 1, z), (x + 1, z), (x, z - 1), (x, z + 1)):
            if q not in cols and any(abs(h - c["y"]) <= 1 for h in open_ways.get(q, ())):
                edges.add(q)
    xs, zs = [x for x, _ in cols], [z for _, z in cols]
    wide = min(3, max(xs) - min(xs) + 1, max(zs) - min(zs) + 1)
    return sum(_span(m) >= wide for m in _clusters(edges))


def _clusters(points: set) -> list[set]:
    left, out = set(points), []
    while left:
        p = left.pop()
        group, todo = {p}, [p]
        while todo:
            x, z = todo.pop()
            for dx in (-1, 0, 1):
                for dz in (-1, 0, 1):
                    q = (x + dx, z + dz)
                    if q in left:
                        left.discard(q)
                        group.add(q)
                        todo.append(q)
        out.append(group)
    return out


def _span(points: set) -> int:
    xs = [x for x, _ in points]
    zs = [z for _, z in points]
    return max(max(xs) - min(xs), max(zs) - min(zs)) + 1


# ---------------------------------------------------------------- whole box

def scan(region_dir, box, minimum: int = 5, bottom: int = 50, workers: int | None = None, progress=None) -> dict:
    """Read the box's region files: its low cells and the open surfaces around them."""
    x1, z1, x2, z2 = box
    todo = [(rx, rz) for rx in range(x1 >> 9, (x2 >> 9) + 1) for rz in range(z1 >> 9, (z2 >> 9) + 1)
            if (Path(region_dir) / f"r.{rx}.{rz}.mca").exists()]
    low, opened, open_ways, chunks = [], defaultdict(list), defaultdict(list), 0

    def add(res):
        nonlocal chunks
        low.extend(res["low"])
        for src, dst in ((res["open"], opened), (res.get("open_ways", {}), open_ways)):
            for k, v in src.items():
                x, z = map(int, k.split(","))
                dst[x, z].extend(v)
        chunks += res["chunks"]

    workers = max(1, min(workers or os.cpu_count() or 1, len(todo) or 1))
    if workers == 1:
        for rx, rz in todo:
            add(scan_region(str(region_dir), rx, rz, box, minimum, bottom))
    else:
        with ProcessPoolExecutor(workers) as pool:
            futures = [pool.submit(scan_region, str(region_dir), rx, rz, box, minimum, bottom) for rx, rz in todo]
            for n, fut in enumerate(as_completed(futures), 1):
                add(fut.result())
                if progress:
                    progress(f"  {n}/{len(todo)} region files read")
    for d in (opened, open_ways):
        for k in d:
            d[k] = sorted(set(d[k]))
    return {"low": low, "opened": opened, "open_ways": open_ways, "regions": len(todo), "chunks": chunks}


def clearance(region_dir, box, minimum: int = 5, bottom: int = 50, trees: bool = False,
              workers: int | None = None, progress=None) -> dict:
    x1, z1, x2, z2 = box
    box = (min(x1, x2), min(z1, z2), max(x1, x2), max(z1, z2))
    began = time.time()
    got = scan(region_dir, box, minimum, bottom, workers, progress)
    spots, dropped = find_spots(got["low"], got["opened"], minimum, trees, got["open_ways"])
    return {"box": list(box), "min": minimum, "regions": got["regions"], "chunks": got["chunks"],
            "low_cells": len(got["low"]), "spots": spots, "left_out": dict(dropped),
            "seconds": round(time.time() - began, 1)}


def scan_blocks(block, box, y_lo: int, y_hi: int, minimum: int = 5, trees: bool = False):
    """The same search over a block getter block(x, y, z) -> name instead of
    region files (for tests and small checks): (spots, what was left out)."""
    x1, z1, x2, z2 = box
    low, opened, open_ways = [], defaultdict(list), defaultdict(list)
    codes_at = {}

    def code_at(x, y, z):
        if (x, y, z) not in codes_at:
            codes_at[x, y, z] = classify(block(x, y, z))
        return codes_at[x, y, z]

    for x in range(x1 - REACH, x2 + REACH + 1):
        for z in range(z1 - REACH, z2 + REACH + 1):
            names = [block(x, y, z) for y in range(y_lo, y_hi + 1)]
            codes = b"".join(classify(n) for n in names)
            cells, op = column_cells(codes, y_lo, minimum, lambda y, names=names: names[y - y_lo])
            opened[x, z].extend(op)
            open_ways[x, z].extend(y for y in op if codes[y - y_lo:y - y_lo + 1] in WAYS)
            if x1 <= x <= x2 and z1 <= z <= z2:
                for c in cells:
                    c["x"], c["z"] = x, z
                    annotate(c, code_at, minimum)
                low.extend(cells)
    return find_spots(low, opened, minimum, trees, open_ways)


def table(result: dict) -> str:
    lines = [f"{len(result['spots'])} spots with less than {result['min']} air over a way in "
             f"x {result['box'][0]}..{result['box'][2]}, z {result['box'][1]}..{result['box'][3]} "
             f"({result['regions']} region files, {result['chunks']:,} chunks, {result['seconds']}s)."]
    if result["spots"]:
        lines.append(f"{'#':>3}  {'kind':8} {'air':>3} {'cells':>5}  {'x':>13} {'y':>9} {'z':>13}  below / above")
        for n, s in enumerate(result["spots"], 1):
            x1, y1, z1, x2, y2, z2 = s["box"]
            below = ", ".join(s["below"])
            above = ", ".join(s["above"])
            lines.append(f"{n:>3}  {s['kind']:8} {s['least_air']:>3} {s['cells']:>5}  {x1:>6}..{x2:<6} "
                         f"{y1:>4}..{y2:<4} {z1:>6}..{z2:<6}  {below} / {above}")
    left = result.get("left_out") or {}
    if left:
        lines.append("Left out: " + ", ".join(f"{n} {why}" for why, n in left.items()) + ".")
    return "\n".join(lines)


def cmd_clearance(args) -> None:
    rdir = args.region or os.environ.get("WORLD_REGION_DIR")
    if not rdir:
        from . import worlds
        rdir = worlds.region_dir()
        try:  # online: have the server write what it holds; offline the files are as they are
            from .common import connect
            with connect() as rcon:
                rcon.command("save-all flush")
        except Exception:
            print("(server not reachable: reading the region files as saved)")
    if not Path(rdir).is_dir():
        raise SystemExit(f"No region folder at {rdir}")
    result = clearance(rdir, (args.x1, args.z1, args.x2, args.z2), args.min, args.bottom, args.trees, args.workers)
    print(table(result))
    if args.json:
        Path(args.json).parent.mkdir(parents=True, exist_ok=True)
        Path(args.json).write_text(json.dumps(result, indent=1))
        print(f"Wrote {args.json}")
