"""Survey the terrain in front of a player and render it.

The survey is a player-relative grid: `right` runs across the player's
view (negative is their left), `forward` runs away from them. Row 0 is
the edge nearest the player. Grids are indexed [forward][right + half].
"""

import struct
import zlib

from .geometry import local_to_world
from .region import AIR, World

PLANTS = {
    "short_grass", "tall_grass", "fern", "large_fern", "dead_bush", "bush", "vine",
    "leaf_litter", "wildflowers", "dandelion", "poppy", "blue_orchid", "allium",
    "azure_bluet", "oxeye_daisy", "cornflower", "lily_of_the_valley", "sunflower",
    "lilac", "rose_bush", "peony", "pink_petals", "sweet_berry_bush", "sugar_cane",
    "bamboo", "cactus", "pumpkin", "melon", "moss_carpet", "snow", "lily_pad",
    "seagrass", "tall_seagrass", "kelp", "kelp_plant", "bee_nest", "firefly_bush",
    "cactus_flower", "short_dry_grass", "tall_dry_grass", "fire",
}
PLANT_ENDINGS = ("_leaves", "_log", "_wood", "_sapling", "_tulip", "_mushroom",
                 "_mushroom_block", "mushroom_stem", "_roots", "_propagule")
FLUIDS = {"water", "lava", "bubble_column"}

# First keyword found in the block name wins. RGB.
COLORS = [
    ("water", (58, 110, 200)), ("lava", (230, 110, 20)), ("fire", (250, 150, 30)),
    ("leaves", (56, 118, 42)), ("grass_block", (104, 160, 70)), ("moss", (90, 130, 50)),
    ("log", (102, 78, 48)), ("wood", (102, 78, 48)), ("planks", (176, 140, 88)),
    ("sandstone", (216, 202, 150)), ("sand", (222, 208, 160)), ("gravel", (134, 128, 124)),
    ("snow", (240, 244, 248)), ("ice", (160, 196, 250)), ("glass", (196, 226, 236)),
    ("dirt", (132, 94, 64)), ("podzol", (120, 84, 50)), ("mud", (86, 72, 66)),
    ("clay", (160, 166, 178)), ("terracotta", (158, 98, 72)), ("brick", (150, 92, 78)),
    ("deepslate", (78, 78, 82)), ("cobble", (122, 122, 122)), ("stone", (128, 128, 128)),
    ("andesite", (136, 138, 136)), ("diorite", (190, 190, 192)), ("granite", (154, 108, 90)),
    ("quartz", (236, 230, 222)), ("calcite", (224, 226, 222)), ("concrete", (208, 212, 214)),
    ("copper", (192, 110, 80)), ("iron", (216, 216, 216)), ("gold", (246, 208, 62)),
    ("glowstone", (250, 216, 120)), ("lantern", (250, 216, 120)), ("wool", (232, 232, 232)),
]
SKY = (176, 208, 240)


def base(name: str) -> str:
    return name.partition("[")[0]


def is_plant(name: str) -> bool:
    b = base(name)
    return b in PLANTS or b.endswith(PLANT_ENDINGS)


def color(name: str) -> tuple[int, int, int]:
    b = base(name)
    for key, rgb in COLORS:
        if key in b:
            return rgb
    return (150, 140, 150)


def survey(world: World, origin, forward, width: int, depth: int,
           below: int = 32, above: int = 64) -> dict:
    """Heights and blocks of the `width` x `depth` area whose near edge is
    centred on `origin`. Heights are world y."""
    half = width // 2
    y_hi, y_lo = origin[1] + above, origin[1] - below
    ground, ground_block, water, top = [], [], [], []
    for f in range(depth):
        rows = ([], [], [], [])
        for r in range(-half, width - half):
            x, _, z = local_to_world(origin, forward, r, 0, f)
            top_y, gy, gb, wet = None, y_lo, "air", 0
            for y in range(y_hi, y_lo - 1, -1):  # from the sky down, stopping at the ground
                b = world.block(x, y, z)
                name = base(b)
                if name in AIR:
                    continue
                if top_y is None:
                    top_y = y
                if name == "water":
                    wet += 1
                if not is_plant(b) and name not in FLUIDS:
                    gy, gb = y, b
                    break
            rows[0].append(gy)
            rows[1].append(gb)
            rows[2].append(wet)
            rows[3].append(top_y if top_y is not None else y_lo)
        for grid, row in zip((ground, ground_block, water, top), rows, strict=True):
            grid.append(row)
    return {
        "origin": list(origin), "forward": list(forward), "width": width, "depth": depth,
        "half": half,
        "about": "Grids are [forward][right + half]. ground = y of the highest terrain "
                 "block (not air, plants, trees or fluid); water = blocks of water above "
                 "it; top = y of the highest block of any kind. World position of local "
                 "(right, up, forward): bridge.geometry.local_to_world(origin, forward, "
                 "right, up, forward).",
        "ground": ground, "ground_block": ground_block, "water": water, "top": top,
    }


def summary(site: dict) -> str:
    heights = [y for row in site["ground"] for y in row]
    counts: dict[str, int] = {}
    for row in site["ground_block"]:
        for b in row:
            counts[base(b)] = counts.get(base(b), 0) + 1
    common = ", ".join(f"{b} {n}" for b, n in sorted(counts.items(), key=lambda kv: -kv[1])[:6])
    trees = sum(t - g > 3 for tr, gr in zip(site["top"], site["ground"], strict=True)
                for t, g in zip(tr, gr, strict=True))
    wet = sum(w > 0 for row in site["water"] for w in row)
    return (f"ground y {min(heights)}..{max(heights)}; {wet} columns under water; "
            f"{trees} columns under trees or builds; ground: {common}")


def top_view(world: World, site: dict) -> list[list[tuple[int, int, int]]]:
    """Map seen from above, far edge at the top, shaded by height."""
    origin, forward, half = site["origin"], site["forward"], site["half"]
    lo = min(min(row) for row in site["top"])
    hi = max(max(row) for row in site["top"])
    rows = []
    for f in range(site["depth"] - 1, -1, -1):
        row = []
        for i in range(site["width"]):
            y = site["top"][f][i]
            x, _, z = local_to_world(origin, forward, i - half, 0, f)
            shade = 0.6 + 0.4 * (y - lo) / max(1, hi - lo)
            row.append(tuple(int(c * shade) for c in color(world.block(x, y, z))))
        rows.append(row)
    return rows


def front_view(world: World, site: dict) -> list[list[tuple[int, int, int]]]:
    """Elevation as the player sees it: the nearest block in each line of
    sight, darker with distance."""
    origin, forward, half, depth = site["origin"], site["forward"], site["half"], site["depth"]
    y_lo = min(min(row) for row in site["ground"]) - 2
    y_hi = max(max(row) for row in site["top"]) + 2
    rows = []
    for y in range(y_hi, y_lo - 1, -1):
        row = []
        for i in range(site["width"]):
            pixel = SKY
            for f in range(depth):
                x, _, z = local_to_world(origin, forward, i - half, 0, f)
                b = world.block(x, y, z)
                if base(b) not in AIR:
                    shade = 1 - 0.5 * f / depth
                    pixel = tuple(int(c * shade) for c in color(b))
                    break
            row.append(pixel)
        rows.append(row)
    return rows


def png(rows, scale: int = 6) -> bytes:
    """Encode rows of RGB tuples as a PNG, each cell `scale` pixels square."""
    width, height = len(rows[0]) * scale, len(rows) * scale
    raw = bytearray()
    for row in rows:
        line = b"\x00" + b"".join(bytes(rgb) * scale for rgb in row)
        raw += line * scale

    def chunk(kind: bytes, body: bytes) -> bytes:
        return (struct.pack(">I", len(body)) + kind + body
                + struct.pack(">I", zlib.crc32(kind + body)))

    return (b"\x89PNG\r\n\x1a\n"
            + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
            + chunk(b"IEND", b""))
