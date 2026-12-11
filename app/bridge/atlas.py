"""The atlas: a hall high in the sky with the whole world as a relief map on its floor,
and a portal to every build.

`bridge atlas` reads the saved world and the build list and makes:

- **The hall** (a put, so it is in the build list and can be undone): a floating
  platform at y ATLAS_Y with the world drawn flat on its floor at 1 block per SCALE,
  in each place's own ground block and water in blues. A quartz walkway rings the
  map, with a glass outer ring and glass walls to look down through, and lanterns in
  the floor.
- **A portal to each build:** at each build's place on the map, a 3x3 pad one block
  high in the build's main colour (the concrete nearest the blocks on its top
  surfaces), with an end gateway in the middle; stepping in lands the player where
  `bridge go` would, outside the build on its front, facing it.
- **A portal back:** an end gateway beside each build's arrival spot, on a dark pad,
  leading to the hall's landing pad.

Gateways are blocks whose destination is saved with them, so the atlas needs nothing
at runtime: it works on Apex and for Bedrock players. The bridge's own block checks
refuse block data in builds, so the gateways' destinations are set with `data merge`
after the hall is put; the portals back are listed in builds/atlas_gateways.json so the
next `bridge atlas` can take the old ones down.
"""

import json
import math
import os
from pathlib import Path

from . import worlds
from .commands import front_of
from .compass import structures
from .region import World

SCALE = 32  # world blocks per map block
RELIEF = 3  # the map's heights are exaggerated this much
ATLAS_Y = 292  # the map's sea level, and the walkway's floor
TOP = 319  # the world's build limit
WALK = 4  # walkway width around the map
HALL = (180, 500)  # the hall's north-west corner (world x, z): clear sky over open land
WORLD = ((-760, -680), (1190, 1784))  # the part of the world drawn: every build fits
SEA = 63
SCAN = 150  # terrain is read from here down (builds above it are drawn as blocks)
GATEWAYS = Path("builds/atlas_gateways.json")
PLACE = Path("builds/atlas.json")  # the hall's landing pad, for the atlas compass
COLOURS_SET = Path("builds/atlas_colours.json")  # {"77": "orange", ...}: a build's colour set by hand

SKIP_TOP = ("air", "cave_air", "void_air", "light", "barrier", "structure_void")
PLANT_WORDS = ("grass", "fern", "flower", "sapling", "bush", "vine", "kelp", "lily", "carpet", "torch",
               "button", "rail", "sign", "banner", "petals", "dandelion", "poppy", "orchid", "allium",
               "tulip", "daisy", "cornflower", "bluet", "rose", "peony", "lilac", "sunflower", "roots",
               "mushroom", "snow", "candle", "pressure_plate", "lantern", "chain", "dripleaf", "pickle",
               "coral", "berry", "wheat", "carrots", "potatoes", "beetroots", "cane", "bamboo", "cactus")
SOLID_ENDS = ("_block", "stone", "_log", "_wood", "planks", "leaves", "terracotta", "concrete", "sand",
              "gravel", "dirt", "ice", "deepslate", "tuff", "granite", "diorite", "andesite", "calcite",
              "mud", "clay", "netherrack", "bricks", "quartz", "podzol", "mycelium", "obsidian", "basalt")


def map_size() -> tuple[int, int]:
    (x0, z0), (x1, z1) = WORLD
    return math.ceil((x1 - x0) / SCALE), math.ceil((z1 - z0) / SCALE)


def hall_box() -> tuple[tuple[int, int, int], tuple[int, int, int]]:
    w, d = map_size()
    return (HALL[0], ATLAS_Y - 1, HALL[1]), (HALL[0] + w + 2 * WALK - 1, TOP, HALL[1] + d + 2 * WALK - 1)


def to_map(x: float, z: float) -> tuple[int, int]:
    """The hall's world cell that draws world (x, z)."""
    (x0, z0), _ = WORLD
    return HALL[0] + WALK + int((x - x0) // SCALE), HALL[1] + WALK + int((z - z0) // SCALE)


def map_block(name: str) -> str:
    """What a top block is drawn with: itself when it is a plain full block, else stone."""
    name = name.split("[")[0].removeprefix("minecraft:")
    if name == "snow":
        return "snow_block"
    if name.endswith(SOLID_ENDS) and "slab" not in name and "stairs" not in name and "wall" not in name:
        return name
    return "stone"


def surface(world, x: int, z: int) -> tuple[int, str, int]:
    """(height, top block, water depth) of a column, read top down from SCAN."""
    water = 0
    for y in range(SCAN, -64, -1):
        name = world.block(x, y, z).split("[")[0].removeprefix("minecraft:")
        if name in SKIP_TOP or (any(w in name for w in PLANT_WORDS) and not name.endswith("_block")):
            continue
        if name in ("water", "bubble_column", "seagrass", "tall_seagrass"):
            water += 1
            continue
        if water:
            return y, "water", water
        return y, map_block(name), 0
    return SEA - 1, "water", 8  # nothing there (not generated): sea


def relief(y: int) -> int:
    return max(0, min(12, round((y - SEA) / SCALE * RELIEF)))


def terrain(world) -> dict:
    """{(x, y, z): block} of the hall's map, flat: one column of the world per map block,
    drawn in its top block (water in two blues by depth)."""
    (x0, z0), _ = WORLD
    w, d = map_size()
    cells = {}
    for i in range(w):
        for j in range(d):
            wx, wz = x0 + i * SCALE + SCALE // 2, z0 + j * SCALE + SCALE // 2
            y, top, depth = surface(world, wx, wz)
            mx, mz = HALL[0] + WALK + i, HALL[1] + WALK + j
            if top == "water":
                cells[mx, ATLAS_Y, mz] = "blue_concrete" if depth > 5 else "light_blue_concrete"
                continue
            cells[mx, ATLAS_Y, mz] = top
    return cells


def ground(cells, mx: int, mz: int) -> int:
    """The highest map cell at a map column."""
    return max((y for (x, y, z), b in cells.items() if x == mx and z == mz and b != "air"), default=ATLAS_Y)


COLOURS = ["light_gray", "light_blue", "white", "orange", "magenta", "yellow", "lime", "pink", "gray",
           "cyan", "purple", "blue", "brown", "green", "red", "black"]
# blocks with no colour in their name, by the concrete they look most like
LOOKS = [("quartz", "white"), ("snow", "white"), ("calcite", "white"), ("diorite", "white"), ("birch", "white"),
         ("bone", "white"), ("gold", "yellow"), ("sandstone", "yellow"), ("hay", "yellow"), ("honey", "yellow"),
         ("glowstone", "yellow"), ("end_stone", "yellow"), ("sand", "yellow"), ("copper", "orange"),
         ("acacia", "orange"), ("pumpkin", "orange"), ("terracotta", "orange"), ("nether_brick", "red"),
         ("netherrack", "red"), ("mangrove", "red"), ("crimson", "red"), ("brick", "red"), ("cherry", "pink"),
         ("prismarine", "cyan"), ("warped", "cyan"), ("diamond", "cyan"), ("ice", "light_blue"),
         ("glass", "light_blue"), ("amethyst", "purple"), ("purpur", "purple"), ("lapis", "blue"),
         ("leaves", "green"), ("moss", "green"), ("emerald", "green"), ("slime", "lime"), ("obsidian", "black"),
         ("blackstone", "black"), ("coal", "black"), ("basalt", "gray"), ("deepslate", "gray"), ("tuff", "gray"),
         ("spruce", "brown"), ("dark_oak", "brown"), ("jungle", "brown"), ("oak", "brown"), ("mud", "brown"),
         ("planks", "brown"), ("log", "brown"), ("wood", "brown"), ("iron", "light_gray"),
         ("stone", "light_gray"), ("andesite", "light_gray"), ("cobble", "light_gray"), ("gravel", "light_gray")]
GROUND = {"grass_block", "dirt", "coarse_dirt", "rooted_dirt", "podzol", "water", "stone", "deepslate",
          "bedrock", "short_grass", "tall_grass"}


def colour(name: str) -> str | None:
    """The concrete a block looks most like, or None for plain ground."""
    name = name.split("[")[0].removeprefix("minecraft:")
    if name in GROUND or name in SKIP_TOP:
        return None
    for c in sorted(COLOURS, key=len, reverse=True):  # light_blue before blue
        if name.startswith(c + "_"):
            return c
    return next((c for word, c in LOOKS if word in name), "light_gray")


def main_colour(world, s) -> str:
    """A build's main colour: the most common colour among the blocks seen from
    above across its box (a sample of columns), as concrete."""
    (lx, ly, lz), (hx, hy, hz) = s["lo"], s["hi"]
    step = max(1, max(hx - lx, hz - lz) // 14)
    counts: dict[str, int] = {}
    for x in range(lx, hx + 1, step):
        for z in range(lz, hz + 1, step):
            for y in range(min(hy, TOP), max(ly, -64) - 1, -1):
                name = world.block(x, y, z).split("[")[0].removeprefix("minecraft:")
                if name in SKIP_TOP or (any(w in name for w in PLANT_WORDS) and not name.endswith("_block")):
                    continue
                c = colour(name)
                if c:
                    counts[c] = counts.get(c, 0) + 1
                break
    return (max(counts, key=counts.get) if counts else "white") + "_concrete"


def set_colours() -> dict:
    try:
        return {str(k): str(v) for k, v in json.loads(COLOURS_SET.read_text()).items()}
    except (OSError, ValueError, AttributeError):
        return {}


def models(cells, items, world=None) -> list[dict]:
    """Each structure as a 3x3 pad one block high in its main colour, at its place on
    the map, with its portal in the middle. Pads never overlap: a pad that would is
    moved to the nearest free place. Returns the portals."""
    portals, taken = [], set()
    for s in items:
        (lx, _, lz), (hx, _, hz) = s["lo"], s["hi"]
        cx, cz = to_map((lx + hx) / 2, (lz + hz) / 2)
        for d in range(12):
            spots = [(cx + dx, cz + dz) for dx in range(-d, d + 1) for dz in range(-d, d + 1)
                     if max(abs(dx), abs(dz)) == d]
            free = next(((x, z) for x, z in spots
                         if not any((x + i, z + k) in taken for i in range(-2, 3) for k in range(-2, 3))), None)
            if free:
                cx, cz = free
                break
        block = (set_colours().get(str(s["id"])) or (main_colour(world, s) if world is not None
                                                     else s.get("colour", "white_concrete")))
        if not block.endswith("_concrete"):
            block += "_concrete"
        for i in (-1, 0, 1):
            for k in (-1, 0, 1):
                cells[cx + i, ATLAS_Y + 1, cz + k] = block
                taken.add((cx + i, cz + k))
        cells[cx, ATLAS_Y + 1, cz] = "end_gateway"
        portals.append({"id": s["id"], "go": s["go"], "at": [cx, ATLAS_Y + 1, cz], "colour": block})
    return portals


def hall(world, items) -> tuple[dict, list[dict], list[int]]:
    """Every cell of the hall (air included, so a new atlas replaces an old one), the
    portals to the builds, and the landing spot for the portals back."""
    (x0, y0, z0), (x1, y1, z1) = hall_box()
    cells = {(x, y, z): "air" for x in range(x0, x1 + 1) for y in range(y0, y1 + 1) for z in range(z0, z1 + 1)}
    for x in range(x0, x1 + 1):
        for z in range(z0, z1 + 1):
            edge = x in (x0, x1) or z in (z0, z1)
            cells[x, y0, z] = "smooth_stone"  # the underside
            cells[x, ATLAS_Y, z] = "glass" if edge else "smooth_quartz"
            if edge:
                for y in range(ATLAS_Y + 1, ATLAS_Y + 4):
                    cells[x, y, z] = "glass"
            elif (x - x0) % 6 == 3 and (z - z0) % 6 == 3:
                cells[x, ATLAS_Y, z] = "sea_lantern"
    land = terrain(world)
    cells.update(land)
    portals = models(cells, items, world)
    landing = [(x0 + x1) // 2, ATLAS_Y + 1, z1 - 2]  # the south walkway, facing the map
    for dx in (-1, 0, 1):
        for dz in (-1, 0, 1):
            cells[landing[0] + dx, ATLAS_Y, landing[2] + dz] = "gold_block"
    return cells, portals, landing


def arrival(world, entry) -> list[int] | None:
    """Where a player stands at a build (as `bridge go`), from the saved world."""
    front = front_of(entry)
    if not front:
        return None
    x, y, z = front
    for h in range(y, min(TOP - 1, y + 64)):
        if all(world.block(x, h + d, z).split("[")[0].removeprefix("minecraft:") in SKIP_TOP for d in (0, 1)):
            return [x, h, z]
    return [x, y, z]


def back_portal(world, spot, facing: str) -> list[int]:
    """Beside the arrival spot, a step to the side, where the portal back stands."""
    x, y, z = spot
    return [x + 3, y, z] if facing in ("north", "south", None) else [x, y, z + 3]


def region_world() -> World:
    return World(os.environ.get("WORLD_REGION_DIR") or worlds.region_dir())


def plan(skip=()) -> dict:
    """Everything `bridge atlas` places, worked out from the saved world."""
    from . import ledger
    world = region_world()
    (hx0, _, hz0), (hx1, _, hz1) = hall_box()
    items = [s for s in structures(ledger.entries(), skip)  # not the atlas itself
             if not (hx0 <= (s["lo"][0] + s["hi"][0]) // 2 <= hx1 and hz0 <= (s["lo"][2] + s["hi"][2]) // 2 <= hz1)]
    cells, portals, landing = hall(world, items)
    by_id = {s["id"]: s for s in items}
    backs = []
    for p in portals:
        spot = arrival(world, by_id[p["id"]])
        p["exit"] = spot
        if spot:
            backs.append({"id": p["id"], "at": back_portal(world, spot, by_id[p["id"]].get("facing"))})
    return {"cells": cells, "portals": [p for p in portals if p["exit"]], "landing": landing, "backs": backs,
            "items": items}


def loaded(rcon, x0: int, z0: int, x1: int | None = None, z1: int | None = None, tries: int = 40) -> bool:
    """Force-load a spot (or an area) and wait until the game has it loaded: a block
    set before then is refused."""
    import time
    x1, z1 = x0 if x1 is None else x1, z0 if z1 is None else z1
    rcon.command(f"forceload add {x0} {z0} {x1} {z1}")
    corners = [(x0, z0), (x1, z1), (x0, z1), (x1, z0)]
    for _ in range(tries):
        if all(rcon.command(f"execute if loaded {x} 64 {z}").startswith("Test passed") for x, z in corners):
            return True
        time.sleep(0.1)
    return False


def gateway(rcon, at, exit_to) -> str:
    x, y, z = at
    return rcon.command(f"data merge block {x} {y} {z} "
                        f"{{exit_portal:[I;{exit_to[0]},{exit_to[1]},{exit_to[2]}],ExactTeleport:1b}}")


def place_backs(rcon, backs, landing, old=()) -> int:
    """Take down the old portals back and stand a new one at each build (loading each
    spot's chunk for a moment, since the player is not there)."""
    done = 0
    for b in old:
        x, y, z = b["at"]
        loaded(rcon, x, z)
        rcon.command(f"fill {x} {y} {z} {x} {y} {z} air replace end_gateway")
        rcon.command(f"fill {x} {y - 1} {z} {x} {y - 1} {z} air replace polished_blackstone")
        rcon.command(f"forceload remove {x} {z}")
    for b in backs:
        x, y, z = b["at"]
        loaded(rcon, x - 6, z - 6, x + 6, z + 6)
        spot = free_spot(rcon, x, y, z)
        if spot:
            sx, sy, sz = spot
            if rcon.command(f"execute if block {sx} {sy - 1} {sz} #minecraft:replaceable").startswith("Test passed"):
                rcon.command(f"setblock {sx} {sy - 1} {sz} polished_blackstone")
            rcon.command(f"setblock {sx} {sy} {sz} end_gateway")
            if gateway(rcon, spot, landing).startswith("Modified"):
                b["at"] = list(spot)
                done += 1
        rcon.command(f"forceload remove {x - 6} {z - 6} {x + 6} {z + 6}")
    return done


def free_spot(rcon, x: int, y: int, z: int, reach: int = 6):
    """The nearest cell to (x, y, z) with room for a portal (it and the cell above
    empty and dry), searching outward a ring at a time; None if there is none."""
    def clear(cx, cy, cz):
        return all(rcon.command(f"execute if block {cx} {cy + k} {cz} #minecraft:replaceable").startswith("Test passed")
                   and not rcon.command(f"execute if block {cx} {cy + k} {cz} minecraft:water").startswith("Test passed")
                   for k in (0, 1))
    for d in range(reach + 1):
        for dx in range(-d, d + 1):
            for dz in range(-d, d + 1):
                if max(abs(dx), abs(dz)) != d:
                    continue
                for dy in (0, 1, -1, 2):
                    if clear(x + dx, y + dy, z + dz):
                        return x + dx, y + dy, z + dz
    return None


def saved_backs() -> list[dict]:
    try:
        return json.loads(GATEWAYS.read_text())
    except (OSError, ValueError):
        return []


def to_local(cells) -> tuple[list[int], tuple[int, int, int], dict]:
    """The hall as a grid facing south: (origin, size, {(right, up, forward): block})."""
    (x0, y0, z0), (x1, y1, z1) = hall_box()
    w, h, d = x1 - x0 + 1, y1 - y0 + 1, z1 - z0 + 1
    ox = x0 + w // 2  # facing south, right is west: x = ox - right
    return [ox, y0, z0], (w, h, d), {(ox - x, y - y0, z - z0): b for (x, y, z), b in cells.items()}


def run(rcon, skip=(), say: str = "the atlas: a sky map with a portal to every build") -> str:
    import subprocess
    import sys
    import time
    from .cube import to_grid
    rcon.command("save-all flush")
    p = plan(skip)
    origin, size, local = to_local(p["cells"])
    out = Path("builds/atlas")
    out.mkdir(parents=True, exist_ok=True)
    grid = out / "atlas.grid.json"
    grid.write_text(json.dumps(to_grid(size, local, name="atlas", origin=origin, facing="south")))
    put = subprocess.run([sys.executable, "-m", "bridge", "put", str(grid), "--at", *map(str, origin),
                          "--facing", "south", "--say", say, "--by", "claude"],
                         capture_output=True, text=True)
    (x0, _, z0), (x1, _, z1) = hall_box()
    loaded(rcon, x0, z0, x1, z1)
    ok = 0
    for q in p["portals"]:
        x, y, z = q["at"]
        for _ in range(100):  # the put's blocks may still be going in
            if rcon.command(f"execute if block {x} {y} {z} end_gateway").startswith("Test passed"):
                break
            time.sleep(0.1)
        if not rcon.command(f"execute if block {x} {y} {z} end_gateway").startswith("Test passed"):
            rcon.command(f"setblock {x} {y} {z} end_gateway")  # the put never got there: stand it now
        ok += gateway(rcon, q["at"], q["exit"]).startswith("Modified")
    rcon.command(f"forceload remove {x0} {z0} {x1} {z1}")
    back = place_backs(rcon, p["backs"], p["landing"], old=saved_backs())
    GATEWAYS.write_text(json.dumps(p["backs"]))
    PLACE.write_text(json.dumps({"landing": p["landing"]}))  # where the atlas compass takes a player
    return (f"{put.stdout.strip() or put.stderr.strip()}\n"
            f"Portals to builds: {ok} of {len(p['portals'])}. Portals back: {back} of {len(p['backs'])}. "
            f"Landing pad: {' '.join(map(str, p['landing']))}.")


def landing() -> list[int] | None:
    """The atlas's landing pad (standing height), or None if there is no atlas yet."""
    try:
        return [int(v) for v in json.loads(PLACE.read_text())["landing"]]
    except (OSError, ValueError, KeyError, TypeError):
        return None
