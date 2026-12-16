"""Suzuka buildings: blocks for every building, from the plan (zonex; kit after keralis's Spa code).

Each generator writes a building into a dict {(x, y, z): block} in world
coordinates, from its floor up to its roof (air inside), plus, per column,
the floor and the block its foundation is made of. `tile.py` cuts a tile out
of all of them, adds foundations down to the real ground and cuts away any
ground above the roof line.

Kit (keralis-modular): Ardennes house (gabled or hipped slate roof over stone
or white render, recoloured per house), modern circuit block (white piers,
glass bands, flat roof with roof clutter), grandstand (rows rising 1 in 2,
coloured seats, stone aisles, cantilevered roof on a back wall), pit
building (garages, hospitality, media and race control, podium).
"""
import heapq
import math
import random

from . import plan as P

DIRS = {(0, -1): "north", (0, 1): "south", (1, 0): "east", (-1, 0): "west"}
OPP = {"north": "south", "south": "north", "east": "west", "west": "east"}
N4 = list(DIRS)
ROAD = [c for _, cs in P.ROADS for c in cs[::2]]
F_LA_SOURCE = P.START  # race control goes at the end of the pit building nearest the straight's start


def cardinal(vx, vz):
    if abs(vx) >= abs(vz):
        return "east" if vx > 0 else "west"
    return "south" if vz > 0 else "north"


def boundary(cells):
    """cell -> outward normal (sum of the directions to outside neighbours)."""
    out = {}
    for x, z in cells:
        nx = nz = 0
        for dx, dz in N4:
            if (x + dx, z + dz) not in cells:
                nx += dx
                nz += dz
        if any((x + dx, z + dz) not in cells for dx, dz in N4):
            out[x, z] = (nx, nz)
    return out


def corners(cells, bnd):
    """Boundary cells where the wall turns (two outside sides at right angles)."""
    out = set()
    for (x, z) in bnd:
        outs = [(dx, dz) for dx, dz in N4 if (x + dx, z + dz) not in cells]
        if any(a[0] * b[0] + a[1] * b[1] == 0 for a in outs for b in outs if a != b):
            out.add((x, z))
    return out


def distance_from(cells, sources):
    """Approximate Euclidean distance inside `cells` from `sources` (8-neighbour Dijkstra)."""
    dist = {c: 0.0 for c in sources}
    heap = [(0.0, c) for c in sources]
    steps = [(dx, dz, math.hypot(dx, dz)) for dx in (-1, 0, 1) for dz in (-1, 0, 1) if dx or dz]
    while heap:
        d, (x, z) = heapq.heappop(heap)
        if d > dist.get((x, z), 1e9):
            continue
        for dx, dz, w in steps:
            c = (x + dx, z + dz)
            if c in cells and d + w < dist.get(c, 1e9):
                dist[c] = d + w
                heapq.heappush(heap, (d + w, c))
    return dist


def median(vals):
    s = sorted(vals)
    return s[len(s) // 2]


def segment_floors(b, length, pick=median, cells=None):
    """Floor y per cell: the building cut into segments of `length` along its axis,
    each on the ground (terrain) at its own level."""
    cells = cells or b.cells
    segs = {}
    for c in cells:
        u, _ = b.uv(*c)
        segs.setdefault(math.floor(u / length), []).append(c)
    floors = {}
    for _, cs in segs.items():
        y = pick([P.ground_y(*c) for c in cs])
        for c in cs:
            floors[c] = y
    return floors


class Out:
    def __init__(self):
        self.blocks = {}
        self.cols = {}  # (x, z) -> (floor y, foundation block)
        self.on_ground = {}  # (x, z) -> blocks stacked on the ground there (street furniture)

    def set(self, x, y, z, block):
        self.blocks[x, y, z] = block

    def col(self, x, z, floor, found):
        self.cols[x, z] = (floor, found)


# -- palettes (keralis-modular: roles, recoloured per plot) -------------------------

# Japanese town houses: render or siding in pale tones over a grey plinth, under
# hipped kawara roofs in dark grey, blue-grey or brown (the colour from the photo where one shows).
HOUSE_WALLS = ["white_concrete", "white_terracotta", "smooth_sandstone", "light_gray_concrete", "birch_planks",
               "white_concrete", "calcite", "mushroom_stem"]
HOUSE_TRIM = {"white_concrete": "polished_andesite", "white_terracotta": "light_gray_terracotta",
              "smooth_sandstone": "stripped_spruce_log", "light_gray_concrete": "gray_concrete",
              "birch_planks": "stripped_dark_oak_log", "calcite": "polished_andesite",
              "mushroom_stem": "stripped_spruce_log"}
SLATE = ("deepslate_tile_stairs", "deepslate_tiles", "deepslate_tile_slab")
DARK_SLATE = ("polished_blackstone_brick_stairs", "polished_blackstone_bricks", "polished_blackstone_brick_slab")
BLUE_TILE = ("dark_prismarine_stairs", "dark_prismarine", "dark_prismarine_slab")
BROWN_TILE = ("mud_brick_stairs", "mud_bricks", "mud_brick_slab")
GREY_METAL = ("stone_stairs", "smooth_stone", "smooth_stone_slab")
WHITE_METAL = ("quartz_stairs", "smooth_quartz", "smooth_quartz_slab")
ROOF_BY_HUE = {"dark": DARK_SLATE, "grey": SLATE, "light": GREY_METAL, "white": WHITE_METAL,
               "blue": BLUE_TILE, "green": ("prismarine_brick_stairs", "prismarine_bricks", "prismarine_brick_slab"),
               "brown": BROWN_TILE, "red": ("red_nether_brick_stairs", "red_nether_bricks", "red_nether_brick_slab"),
               "orange": ("cut_copper_stairs", "cut_copper", "cut_copper_slab"),
               "yellow": ("smooth_sandstone_stairs", "smooth_sandstone", "smooth_sandstone_slab")}
EDGE = "polished_deepslate"  # zonex: the sharp dark line on every pale mass
ACCENT = "red_concrete"
WINDOW = "glass"


def gable_roof(out, b, cells, bnd, wtop, slate, hipped, gentle):
    """Roof over `cells` from eave height wtop: gabled along the long axis, or hipped.
    Returns {cell: roof y} (the roof surface block)."""
    if hipped:
        d = distance_from(cells, set(bnd))
        d = {c: math.floor(v + 0.01) for c, v in d.items()}
    else:
        rows = {}
        for c in cells:
            u, v = b.uv(*c)
            rows.setdefault(round(u), []).append(v)
        d = {}
        for c in cells:
            u, v = b.uv(*c)
            vs = rows[round(u)]
            d[c] = max(0, math.floor(min(v - min(vs), max(vs) - v) + 0.01))
    stair, full, slab = slate
    tops = {}
    for (x, z), k in d.items():
        if gentle:
            hh = k + 1  # half blocks above the eave
            y = wtop + (hh - 1) // 2
            blk = f"{slab}[type=bottom]" if hh % 2 == 1 else full
            out.set(x, y, z, blk)
            tops[x, z] = y
            continue
        y = wtop + k
        higher = [(dx, dz) for dx, dz in N4 if d.get((x + dx, z + dz), -1) > k]
        if higher:
            fx, fz = max(higher, key=lambda v: d[(x + v[0], z + v[1])])
            out.set(x, y, z, f"{stair}[facing={DIRS[(fx, fz)]},half=bottom]")
        else:
            out.set(x, y, z, full)
        tops[x, z] = y
    return tops, d


def house(b, rng, storeys=2, storey=3, walls=None, roofs=SLATE, gentle=None, chimney=False):
    """An Ardennes house: stone or render walls on a plinth, windows in a 3 rhythm,
    a door toward the road, a slate roof (hipped when square, else gabled)."""
    out = Out()
    cells = b.cells
    bnd = boundary(cells)
    cor = corners(cells, bnd)
    floors = segment_floors(b, 22) if len(cells) > 400 else {c: median([P.ground_y(*c) for c in cells]) for c in cells}
    wall = walls or rng.choice(HOUSE_WALLS)
    trim = HOUSE_TRIM.get(wall, "stone_bricks")
    plinth = "polished_andesite"
    hipped = b.aspect < 1.8
    halfw = max(1.0, len(cells) / max(1.0, math.sqrt(len(cells) * b.aspect)) / 2)
    if gentle is None:
        gentle = halfw > 7
    h = storeys * storey  # walls y0+1 .. y0+h
    # a door on the long side nearest a road
    door = None
    rp, _ = P.nearest(ROAD, *b.centre)
    cand = [c for c in bnd if c not in cor and sum(1 for dx, dz in N4 if (c[0] + dx, c[1] + dz) not in cells) == 1]
    if cand and rp:
        door = min(cand, key=lambda c: (c[0] - rp[0]) ** 2 + (c[1] - rp[1]) ** 2)
    for (x, z) in cells:
        y0 = floors[x, z]
        out.col(x, z, y0, plinth if (x, z) in bnd else "stone")
        out.set(x, y0, z, "spruce_planks" if (x, z) not in bnd else plinth)
        if (x, z) in bnd:
            nx, nz = bnd[x, z]
            u, v = b.uv(x, z)
            t = round(u) if abs(nx * b.axis[1] - nz * b.axis[0]) > abs(nx * b.axis[0] + nz * b.axis[1]) else round(v)
            for k in range(1, h + 1):
                blk = wall
                if k == 1:
                    blk = plinth
                elif (x, z) in cor:
                    blk = trim
                else:
                    s_k = (k - 1) % storey  # 0 floor line .. storey-1
                    if s_k in (1, 2) and t % 3 == 1:
                        blk = WINDOW
                out.set(x, y0 + k, z, blk)
            if (x, z) == door:
                fx, fz = -nx, -nz
                facing = cardinal(fx, fz)
                out.set(x, y0 + 1, z, f"spruce_door[facing={facing},half=lower,hinge=left,open=false]")
                out.set(x, y0 + 2, z, f"spruce_door[facing={facing},half=upper,hinge=left,open=false]")
                if storey >= 3:
                    out.set(x, y0 + 3, z, trim)
        else:
            for k in range(1, h + 1):
                floor_line = k % storey == 0 and k < h
                out.set(x, y0 + k, z, "spruce_planks" if floor_line else "air")
    # one ceiling light per storey (a lit window or two at night)
    inner = [c for c in cells if c not in bnd]
    if inner:
        c = inner[len(inner) // 2]
        for s in range(storeys):
            y = floors[c] + (s + 1) * storey
            out.set(c[0], y, c[1], "glowstone" if s < storeys - 1 else "spruce_planks")
    # roof: on top of the walls at y0+h+1 (per segment, take the highest floor so it is one roof)
    wtop = max(floors.values()) + h + 1
    for (x, z) in bnd:  # walls up to the eave where a segment sits lower
        for y in range(floors[x, z] + h + 1, wtop):
            out.set(x, y, z, wall)
    for (x, z) in cells:
        if (x, z) not in bnd:
            for y in range(floors[x, z] + h + 1, wtop):
                out.set(x, y, z, "air")
    tops, d = gable_roof(out, b, cells, bnd, wtop, roofs, hipped, gentle)
    # gable ends: wall up under the roof where the boundary rises
    for (x, z), y in tops.items():
        if (x, z) in bnd:
            for yy in range(wtop, y):
                out.set(x, yy, z, wall if d[x, z] > 0 else wall)
        else:
            for yy in range(wtop, y):
                out.set(x, yy, z, "air")
    if chimney and inner and len(cells) >= 40:
        far = max(inner, key=lambda c: abs(b.uv(*c)[0]))
        cx, cz = far
        top = tops[cx, cz]
        for yy in range(wtop, top + 3):
            out.set(cx, yy, cz, "bricks" if wall != "bricks" else "stone_bricks")
        out.set(cx, top + 3, cz, "stone_brick_slab[type=bottom]")
    return out


def roof_clutter(out, cells, bnd, y, rng, n):
    """keralis-streetscape: air-conditioning units and vent drums on a flat roof."""
    inner = sorted(c for c in cells if c not in bnd and all((c[0] + dx, c[1] + dz) in cells and
                                                           (c[0] + dx, c[1] + dz) not in bnd
                                                           for dx in (-1, 0, 1) for dz in (-1, 0, 1)))
    rng.shuffle(inner)
    used = set()
    for (x, z) in inner[:n * 3]:
        if n <= 0:
            break
        if any((x + dx, z + dz) in used for dx in range(-2, 3) for dz in range(-2, 3)):
            continue
        used.add((x, z))
        n -= 1
        if rng.random() < 0.6:
            out.set(x, y, z, "light_gray_concrete")
            out.set(x, y + 1, z, "iron_trapdoor[facing=north,half=bottom,open=false]")
        else:
            out.set(x, y, z, "cauldron")


def modern(b, rng, storeys=None, storey=4, wall="white_concrete", pier="light_gray_concrete",
           glass="glass", accent="cyan_stained_glass", roofdeck="light_gray_concrete"):
    """A circuit building: white box, piers stepped every few columns, glass bands,
    a glazed ground floor toward the track or road, flat roof with parapet and clutter."""
    out = Out()
    cells = b.cells
    bnd = boundary(cells)
    cor = corners(cells, bnd)
    n = len(cells)
    if storeys is None:
        storeys = 1 if n < 60 else 2 if n < 900 else 3
    floors = segment_floors(b, 24) if n > 600 else {c: median([P.ground_y(*c) for c in cells]) for c in cells}
    h = storeys * storey
    rp, _ = P.nearest(ROAD, *b.centre)
    door = None
    cand = [c for c in bnd if c not in cor]
    if cand and rp:
        door = min(cand, key=lambda c: (c[0] - rp[0]) ** 2 + (c[1] - rp[1]) ** 2)
    for (x, z) in cells:
        y0 = floors[x, z]
        edge = (x, z) in bnd
        out.col(x, z, y0, "smooth_stone" if edge else "stone")
        out.set(x, y0, z, "smooth_stone" if edge else "polished_andesite")
        if edge:
            nx, nz = bnd[x, z]
            u, v = b.uv(x, z)
            along_u = abs(nx * b.axis[1] - nz * b.axis[0]) > abs(nx * b.axis[0] + nz * b.axis[1])
            t = round(u) if along_u else round(v)
            for k in range(1, h + 1):
                s_k = (k - 1) % storey
                if (x, z) in cor or t % 6 == 0:
                    blk = pier
                elif s_k == storey - 1:
                    blk = wall  # floor band
                elif k <= storey:
                    blk = glass if s_k < storey - 1 else wall  # ground floor shop glazing
                else:
                    blk = accent if s_k == 0 else glass if s_k < 3 else wall
                out.set(x, y0 + k, z, blk)
            out.set(x, y0 + h + 1, z, EDGE if storeys > 1 or n > 200 else wall)  # parapet: the edge line
            if (x, z) == door:
                out.set(x, y0 + 1, z, "air")
                out.set(x, y0 + 2, z, "air")
        else:
            for k in range(1, h + 1):
                line = k % storey == 0 and k < h
                out.set(x, y0 + k, z, "smooth_stone" if line else "air")
            out.set(x, y0 + h, z, roofdeck)
            if (x * 7 + z * 13) % 31 == 0:
                for s in range(storeys):
                    out.set(x, y0 + (s + 1) * storey, z, "sea_lantern")
            out.set(x, y0 + h + 1, z, "air")
    for (x, z) in bnd:  # the roof deck reaches the parapet
        out.set(x, floors[x, z] + h, z, wall)
    roof_clutter(out, cells, bnd, max(floors.values()) + h + 1, rng, max(1, n // 120))
    if door and n < 2500:  # keralis-streetscape: a potted bush either side of the door, a lamp out front
        nx, nz = bnd[door]
        ox, oz = (1 if nx > 0 else -1 if nx < 0 else 0), (1 if nz > 0 else -1 if nz < 0 else 0)
        if ox and oz:
            ox, oz = (ox, 0) if abs(nx) >= abs(nz) else (0, oz)
        sx, sz = -oz, ox
        x, z = door
        for k in (-1, 1):
            c = (x + ox + sx * k * 2, z + oz + sz * k * 2)
            if c not in cells:
                out.on_ground[c] = [rng.choice(["potted_azalea_bush", "potted_flowering_azalea_bush"])]
        c = (x + ox * 4 + sx * 3, z + oz * 4 + sz * 3)
        if c not in cells:
            out.on_ground[c] = LAMP
    if getattr(b, "kind", "") == "team":
        street_life_team(b, out, cells, bnd, rng)
    return out


LAMP = ["stone_brick_wall", "stone_brick_wall", "stone_brick_wall", "lantern[hanging=false]"]


def street_life_team(b, out, cells, bnd, rng):
    """A hospitality front onto the paddock street: tables under the glass, potted
    bushes in offset groups, lamps between the units."""
    fx, fz = b.front
    ax, az = b.axis
    front = [c for c, (nx, nz) in bnd.items() if nx * fx + nz * fz > 0.5]
    if not front:
        return
    us = sorted(front, key=lambda c: (c[0] - b.centre[0]) * az - (c[1] - b.centre[1]) * ax)
    for k, (x, z) in enumerate(us):
        out_c = (round(x + fx * 2), round(z + fz * 2))
        if out_c in cells:
            continue
        if k % 5 == 2:
            out.on_ground[out_c] = ["spruce_fence", "white_carpet"]  # a table
        elif k % 5 in (1, 3) and rng.random() < 0.7:
            fd = cardinal(-fx, -fz)
            out.on_ground[out_c] = [f"spruce_stairs[facing={OPP[fd]},half=bottom]"]
    ends = [us[0], us[-1]]
    for (x, z) in ends:
        c = (round(x + fx * 4), round(z + fz * 4))
        if c not in cells:
            out.on_ground[c] = rng.choice([["potted_azalea_bush"], ["azalea_leaves[persistent=true]"],
                                           ["flowering_azalea_leaves[persistent=true]"]])
    x, z = us[0]
    c = (round(x + fx * 5 - ax * 3), round(z + fz * 5 - az * 3))
    if c not in cells:
        out.on_ground[c] = LAMP


# -- grandstands -------------------------------------------------------------------

# seats by the photo's colour over each stand (guessed where no photo covers it)
SEAT_BY_HUE = {"blue": "dark_prismarine_stairs", "green": "prismarine_stairs", "red": "red_nether_brick_stairs",
               "orange": "cut_copper_stairs", "yellow": "smooth_sandstone_stairs", "brown": "mud_brick_stairs",
               "white": "quartz_stairs", "light": "polished_andesite_stairs", "grey": "stone_stairs",
               "dark": "polished_deepslate_stairs"}
SEATS_BY_NAME = {"V1": "dark_prismarine_stairs", "V2": "dark_prismarine_stairs", "VIP": "quartz_stairs"}


def stand(b, rng, covered, target=None, seat=None, rake=0.5):
    """Rows rising one block in two away from the track: a seat (a stair, back to the
    next row) and a walkway in each row; stone aisles every 14; a parapet at the front;
    concrete walls round the sides and back; on covered stands a flat roof carried on
    the back wall and a row of columns, cantilevered over the front."""
    out = Out()
    cells = b.cells
    bnd = boundary(cells)
    seat = seat or SEATS_BY_NAME.get(b.name) or SEAT_BY_HUE.get(b.colour or "", "stone_stairs")
    if target is None:
        lap = P.LAP_CELLS
        (tx, tz), _ = P.nearest(lap, *b.centre)
    else:
        tx, tz = target
    fx, fz = tx - b.centre[0], tz - b.centre[1]
    L = math.hypot(fx, fz) or 1
    fx, fz = fx / L, fz / L
    per_cell = target is not None  # a horseshoe faces its own centre
    if b.aspect > 1.6 and not per_cell:  # face square to the long side
        ax, az = b.axis
        nx, nz = -az, ax
        if nx * fx + nz * fz < 0:
            nx, nz = -nx, -nz
        fx, fz = nx, nz
    b.front = (fx, fz)
    front = set()
    for c, (nx, nz) in bnd.items():
        dx, dz = (tx - c[0], tz - c[1]) if per_cell else (fx, fz)
        L = math.hypot(dx, dz) or 1
        if (nx * dx + nz * dz) / (math.hypot(nx, nz) or 1) / L > 0.35:
            front.add(c)
    if not front:
        front = set(bnd)
    depth = distance_from(cells, front)
    # sections along the stand, each from its own ground at the front
    base = segment_floors(b, 16, pick=lambda ys: sorted(ys)[len(ys) // 5])
    surf = {}
    gy = {c: P.ground_y(*c) for c in cells}
    for c in cells:
        d = depth.get(c, 0.0)
        r = int(d // 2)
        rise = base[c] + 1 + int(math.ceil(r * rake * 2) if rake > 0.5 else r)
        # on the hillside the rows ride the slope: never below the ground
        surf[c] = max(rise, gy[c] + 1)
    roof_y = {}
    if covered:
        segs = {}
        for c in cells:
            segs.setdefault(base[c], []).append(c)
        for y, cs in segs.items():
            top = max(surf[c] for c in cs) + 5
            for c in cs:
                roof_y[c] = top
    maxd = max(depth.values()) if depth else 0
    for (x, z) in cells:
        s = surf[x, z]
        d = depth.get((x, z), 0.0)
        y0 = base[x, z]
        edge = (x, z) in bnd
        out.col(x, z, y0, "light_gray_concrete" if edge else "stone")
        for y in range(y0, s):
            out.set(x, y, z, ("smooth_stone" if (round(b.uv(x, z)[0]) % 6 == 0) else "light_gray_concrete")
                    if edge else "stone")
        u, _ = b.uv(x, z)
        aisle = round(u) % 14 in (0, 1)
        in_row = d - 2 * int(d // 2)
        # slope direction: toward deeper rows
        gx = depth.get((x + 1, z), d) - depth.get((x - 1, z), d)
        gz = depth.get((x, z + 1), d) - depth.get((x, z - 1), d)
        up = cardinal(gx, gz) if (gx or gz) else cardinal(-fx, -fz)
        if (x, z) in front:
            out.set(x, s, z, "light_gray_concrete")
            out.set(x, s + 1, z, "white_concrete")
            top = s + 1
        elif edge and d > maxd - 1.5:  # back wall
            top = roof_y.get((x, z), s + 2)
            for y in range(s, top):
                out.set(x, y, z, "light_gray_concrete")
        elif edge:  # side walls: a parapet following the rows
            out.set(x, s, z, "light_gray_concrete")
            out.set(x, s + 1, z, "light_gray_concrete")
            top = s + 1
        elif in_row < 1.0:
            out.set(x, s, z, f"{'stone_brick_stairs' if aisle else seat}[facing={up},half=bottom]")
            top = s
        else:
            out.set(x, s, z, "polished_andesite" if aisle else "light_gray_concrete")
            top = s
        ry = roof_y.get((x, z))
        if ry is not None:
            for y in range(top + 1, ry):
                out.set(x, y, z, "air")
            out.set(x, ry, z, "white_concrete" if not edge else "light_gray_concrete")
            # columns: a row two-thirds of the way back, every 12 along
            if 0.55 * maxd <= d < 0.55 * maxd + 1.0 and round(u) % 12 == 6 and maxd > 14:
                for y in range(s + 1, ry):
                    out.set(x, y, z, "white_concrete")
        else:
            for y in range(top + 1, top + 4):
                out.set(x, y, z, "air")
    if covered:  # a lamp under the roof every so often
        for (x, z), ry in roof_y.items():
            if (x * 5 + z * 11) % 37 == 0 and (x, z) not in bnd:
                out.set(x, ry, z, "sea_lantern")
    return out


# -- the pit buildings ---------------------------------------------------------------

def pit(b, rng, target_lines, levels=3, podium=True, floors=None):
    """The pit building as one cross-section repeated along its length, in 20 m
    sections that step with the pit lane. Measured from the floor (h) and from the
    pit lane face (d):
      h 1-5   garages, 10-wide bays: white piers, the door open onto the pit lane,
              partitions, tool walls and benches at the back, a door to the paddock
      h 6     slab, lights in it
      h 7-10  hospitality behind a 3-deep terrace with a glass rail; curtain wall
      h 11    slab, carried out over the terrace
      h 12-15 media centre: glass to the pit lane
      h 16    roof, parapet; race control as a glass box at the La Source end
    The podium juts out over the pit lane from the hospitality floor."""
    out = Out()
    cells = b.cells
    bnd = boundary(cells)
    cor = corners(cells, bnd)
    lane = [c for cs in target_lines for c in cs]
    (tx, tz), _ = P.nearest(lane, *b.centre)
    ax, az = b.axis
    nx, nz = -az, ax
    if nx * (tx - b.centre[0]) + nz * (tz - b.centre[1]) < 0:
        nx, nz = -nx, -nz
    b.front = (nx, nz)
    proj = {c: -((c[0] - b.centre[0]) * nx + (c[1] - b.centre[1]) * nz) for c in cells}
    rows = {}
    for c in cells:
        rows.setdefault(round(b.uv(*c)[0]), []).append(proj[c])
    depth = {c: proj[c] - min(rows[round(b.uv(*c)[0])]) for c in cells}
    width = {c: max(rows[round(b.uv(*c)[0])]) - min(rows[round(b.uv(*c)[0])]) for c in cells}
    if floors is None:
        floors = segment_floors(b, 20, cells=cells)
        # garage floors level with rage's pit lane in front of each section
        rage = P.rage_surface()
        segs = {}
        for c in cells:
            segs.setdefault(floors[c], set())  # placeholder keys
        bysec = {}
        for c in cells:
            bysec.setdefault(math.floor(b.uv(*c)[0] / 20), []).append(c)
        for _, cs in bysec.items():
            ys = []
            for (x, z) in cs:
                for k in range(1, 5):
                    q = (round(x + nx * k), round(z + nz * k))
                    if q in rage and q not in cells and rage[q][1] in (0, 1, 2, 3):
                        ys.append(rage[q][0])
                        break
            if ys:
                y = median(ys)
                for c in cs:
                    floors[c] = y
    us = [b.uv(*c)[0] for c in cells]
    umin, umax = min(us), max(us)
    # which end is La Source: race control goes there
    lsx, lsz = F_LA_SOURCE
    sign = 1 if b.uv(lsx, lsz)[0] < 0 else -1  # count k from the La Source end
    bay = 10
    pod_k = 0.45 * (umax - umin)
    TERR = 3
    tops = {}
    for (x, z) in cells:
        y0 = floors[x, z]
        u = b.uv(x, z)[0]
        k = round(u - umin) if sign == 1 else round(umax - u)
        d = depth[x, z]
        w = width[x, z]
        edge = (x, z) in bnd
        front = edge and d < 1.5
        back = edge and d > w - 1.5
        end = edge and not front and not back
        if end and d < 1.5:
            front = True
        pier = k % bay in (0, 1)
        out.col(x, z, y0, "smooth_stone" if edge else "stone")

        def put(h, blk):
            out.set(x, y0 + h, z, blk)
        put(0, "light_gray_concrete")
        # garages
        for h in range(1, 6):
            if end or (x, z) in cor:
                blk = "white_concrete"
            elif front:
                blk = "white_concrete" if pier or h == 5 else "air"
            elif back:
                if pier or h == 5:
                    blk = "white_concrete"
                elif k % bay == 5 and h <= 2:
                    blk = "air"
                else:
                    blk = "gray_concrete"
            elif pier:
                blk = "light_gray_concrete"
            elif d > w - 4 and k % bay in (3, 4, 7, 8) and h <= 2:
                blk = "gray_concrete" if h == 1 else "polished_andesite"
            else:
                blk = "air"
            put(h, blk)
        lamp = not edge and k % 5 == 3 and int(d) % 6 == 3
        put(6, "white_concrete" if edge or d < TERR else ("sea_lantern" if lamp else "smooth_stone"))
        top = 6
        if levels >= 2:
            for h in range(7, 11):
                if end:
                    blk = "white_concrete" if h in (7, 10) else "glass"
                elif d < TERR - 0.5:
                    blk = ("light_gray_stained_glass" if h == 7 and front else "air") if levels >= 3 else (
                        "white_concrete" if h == 10 and front else "glass" if front else "air")
                elif d < TERR + 0.5:
                    blk = "white_concrete" if (pier and k % bay == 0) or h == 10 else (
                        "light_blue_stained_glass" if h == 7 else "glass")
                elif back:
                    blk = "glass" if h in (8, 9) and not pier else "white_concrete"
                else:
                    blk = "air"
                put(h, blk)
            put(11, "white_concrete" if edge or d < TERR + 0.5 else (
                "sea_lantern" if lamp else "smooth_stone"))
            top = 11
            if levels == 2 and edge:
                put(12, "smooth_quartz_slab[type=bottom]")
                top = 12
        if levels >= 3:
            for h in range(12, 16):
                if end:
                    blk = "white_concrete" if h in (12, 15) else "glass"
                elif front:
                    blk = "glass" if h < 15 else "white_concrete"
                elif back:
                    blk = "glass" if h in (13, 14) and not pier else "white_concrete"
                else:
                    blk = "air"
                put(h, blk)
            put(16, "white_concrete")
            top = 16
            if edge:
                put(17, "smooth_quartz_slab[type=bottom]")
                top = 17
            if k < 14:  # race control
                for h in range(17, 21):
                    if edge:
                        blk = "white_concrete" if (x, z) in cor or h == 20 else "glass"
                    else:
                        blk = "white_concrete" if h == 20 else "air"
                    put(h, blk)
                if edge:
                    put(21, "smooth_quartz_slab[type=bottom]")
                top = 21
            elif not edge and d > TERR + 2 and d < w - 2 and (x * 3 + z * 7) % 29 == 0:
                put(17, "light_gray_concrete")
                put(18, "iron_trapdoor[facing=north,half=bottom,open=false]")
                top = 18
        tops[x, z] = top
    extra = {}
    if podium:
        mid = [c for c in cells if depth[c] < 1.5 and abs(
            (round(b.uv(*c)[0] - umin) if sign == 1 else round(umax - b.uv(*c)[0])) - pod_k) < 6]
        # left and right along the building as seen from the pit lane
        lx, lz = nz, -nx  # to the right of someone facing the building from the lane: -(left)
        for (x, z) in mid:
            y0 = floors[x, z]
            kk = (round(b.uv(x, z)[0] - umin) if sign == 1 else round(umax - b.uv(x, z)[0])) - pod_k
            side = (x - b.centre[0]) * lx + (z - b.centre[1]) * lz
            for step in range(1, 5):
                px, pz = round(x + nx * step), round(z + nz * step)
                if (px, pz) in cells or (px, pz) in extra:
                    continue
                yb = y0 + 6
                extra[px, pz] = yb
                out.set(px, yb, pz, "smooth_quartz")
                for y in range(yb + 1, yb + 5):
                    out.set(px, y, pz, "air")
                if step == 4 or abs(kk) > 4.5:
                    out.set(px, yb + 1, pz, "glass")
                elif step in (2, 3) and abs(kk) < 1.5:
                    out.set(px, yb + 1, pz, "smooth_quartz")
                    out.set(px, yb + 2, pz, "red_carpet")
                elif step in (2, 3) and abs(kk) < 4.5:
                    out.set(px, yb + 1, pz, "smooth_quartz_slab[type=bottom]" if kk > 0 else "smooth_quartz")
                    if kk < 0:
                        out.set(px, yb + 2, pz, "red_carpet")
                else:
                    out.set(px, yb + 1, pz, "red_carpet")
            for h in range(7, 10):  # open the terrace rail behind it
                out.set(x, y0 + h, z, "air")
    out.extra = extra
    return out

def canopy(b, rng):
    """building=roof: a flat roof on posts; over the park's rides (layer=1) higher and coloured."""
    out = Out()
    bnd = boundary(b.cells)
    cor = corners(b.cells, bnd)
    y0 = median([P.ground_y(*c) for c in b.cells])
    raised = b.tags.get("layer") == "1"
    h = 6 if raised else 4
    roof = rng.choice(["red_concrete", "yellow_concrete", "light_blue_concrete", "lime_concrete", "white_concrete"]) \
        if P.in_park(*b.centre) else "white_concrete"
    for (x, z) in b.cells:
        out.col(x, z, y0, "stone")
        out.set(x, y0, z, "smooth_stone")
        post = (x, z) in cor or ((x, z) in bnd and (x + z) % 6 == 0)
        for y in range(y0 + 1, y0 + h):
            out.set(x, y, z, "light_gray_concrete" if post else "air")
        out.set(x, y0 + h, z, EDGE if (x, z) in bnd else roof)
    return out


def factory(b, rng):
    """An industrial shed or warehouse: pale metal walls ribbed every 2, a grey plinth, a band
    of high windows, loading doors on the long side, a low-pitched roof in the photo's colour."""
    out = Out()
    cells = b.cells
    bnd = boundary(cells)
    cor = corners(cells, bnd)
    n = len(cells)
    floors = segment_floors(b, 40) if n > 1500 else {c: median([P.ground_y(*c) for c in cells]) for c in cells}
    h = 8 if n < 2000 else 11
    wall = rng.choice(["white_concrete", "light_gray_concrete", "smooth_sandstone", "white_terracotta"])
    roofs = P_ROOF(b, default=rng.choice([GREY_METAL, BLUE_TILE, WHITE_METAL]))
    for (x, z) in cells:
        y0 = floors[x, z]
        out.col(x, z, y0, "stone")
        out.set(x, y0, z, "smooth_stone")
        if (x, z) in bnd:
            u, v = b.uv(x, z)
            t = round(u) + round(v)
            for k in range(1, h + 1):
                if k <= 1:
                    blk = "gray_concrete"
                elif (x, z) in cor:
                    blk = EDGE
                elif k in (h - 2, h - 1) and t % 4 in (1, 2):
                    blk = "glass"
                elif k <= 4 and t % 24 in range(3, 8) and abs(nx_of(bnd[x, z])) + abs(nz_of(bnd[x, z])) == 1:
                    blk = "iron_block" if k < 4 else "gray_concrete"  # a roller door
                else:
                    blk = wall if t % 2 else ("light_gray_concrete" if wall != "light_gray_concrete" else "white_concrete")
                out.set(x, y0 + k, z, blk)
        else:
            for k in range(1, h + 1):
                out.set(x, y0 + k, z, "air")
            if (x * 7 + z * 13) % 47 == 0:
                out.set(x, y0 + h, z, "sea_lantern")
    wtop = max(floors.values()) + h + 1
    for (x, z) in cells:
        for y in range(floors[x, z] + h + 1, wtop):
            out.set(x, y, z, wall if (x, z) in bnd else "air")
    gable_roof(out, b, cells, bnd, wtop, roofs, hipped=False, gentle=True)
    return out


def nx_of(v):
    return v[0]


def nz_of(v):
    return v[1]


def P_ROOF(b, default):
    hue = b.colour
    return ROOF_BY_HUE.get(hue, default) if hue else default


PARK_COLOURS = [("red_concrete", "red_stained_glass"), ("yellow_concrete", "yellow_stained_glass"),
                ("light_blue_concrete", "light_blue_stained_glass"), ("lime_concrete", "lime_stained_glass"),
                ("orange_concrete", "orange_stained_glass"), ("pink_concrete", "pink_stained_glass"),
                ("cyan_concrete", "cyan_stained_glass"), ("purple_concrete", "purple_stained_glass")]


def ride(b, rng):
    """A building of the amusement park: a white pavilion with piers and a glass band in one
    bright colour, flat roof, one or two storeys."""
    col, glass = rng.choice(PARK_COLOURS)
    storeys = 1 if len(b.cells) < 300 else 2
    return modern(b, rng, storeys=storeys, wall="white_concrete", pier=col, accent=glass, glass="glass")


def toilet(b, rng):
    return modern(b, rng, storeys=1, wall="white_concrete", pier="light_gray_concrete",
                  accent="light_gray_stained_glass", glass="white_concrete")


def tank(b, rng):
    """A storage tank: a pale drum with a ring on top."""
    out = Out()
    bnd = boundary(b.cells)
    y0 = min(P.ground_y(*c) for c in b.cells)
    h = 10
    for (x, z) in b.cells:
        out.col(x, z, y0, "stone")
        out.set(x, y0, z, "smooth_stone")
        for k in range(1, h + 1):
            out.set(x, y0 + k, z, ("light_gray_concrete" if k % 4 == 0 else "white_concrete") if (x, z) in bnd else "air")
        out.set(x, y0 + h + 1, z, EDGE if (x, z) in bnd else "smooth_quartz_slab[type=bottom]")
    return out


def chapel(b, rng):
    """The hotel's chapel: white walls under a steep dark roof."""
    return house(b, rng, storeys=2, storey=4, walls="white_concrete", roofs=DARK_SLATE, gentle=False)


def hotel(b, rng):
    """The circuit hotel and its wings: white blocks, window bands, the main block 4 storeys."""
    storeys = 4 if len(b.cells) > 1500 else 3 if len(b.cells) > 300 else 2
    return modern(b, rng, storeys=storeys, storey=3, wall="white_concrete", pier="smooth_quartz",
                  accent="light_gray_stained_glass", glass="glass")


# -- the Ferris wheel (the focal point) ---------------------------------------------------
#
# A true circle in metres in a vertical plane on the x = z diagonal (the photograph shows the
# rim at 52 degrees; the diagonal is the nearest clean raster). Along the plane one cell step
# is sqrt 2 metres, so the rim is solved in metres and snapped to cells. Two white rims 2.8 m
# apart, 16 red spokes to each, a red hub on a white axle, 32 gondolas hanging outside the
# rim in eight colours, four red lattice legs in an A each side, a boarding station under it.
# Symmetric about the hub: every part is made for one angle and turned.

SQ2 = math.sqrt(2)
GONDOLA = ["red", "orange", "yellow", "lime", "light_blue", "blue", "purple", "magenta"]


def wheel(b, rng):
    out = Out()
    hx, hz = P.WHEEL_HUB
    R = P.WHEEL_R
    g = max(P.ground_y(hx + d, hz + d) for d in range(-R, R + 1, 4))
    hub = g + R + 6  # rim bottom 6 m up, so the lowest gondola hangs at the station

    def at(s, t, q):
        """Plane metres s (along the rim's plane), t (up from the hub), cell offset q across."""
        k = round(s / SQ2)
        return (hx + k + q, hub + round(t), hz + k - q)

    def put(s, t, q, blk):
        out.set(*at(s, t, q), blk)

    def seg(s1, t1, s2, t2, q1, q2, blk):
        n = int(max(abs(s2 - s1), abs(t2 - t1), abs(q2 - q1) * 1.5) * 2) + 1
        for i in range(n + 1):
            f = i / n
            put(s1 + (s2 - s1) * f, t1 + (t2 - t1) * f, round(q1 + (q2 - q1) * f), blk)

    # the base pad and the boarding station
    for dk in range(-8, 9):
        for q in range(-9, 10):
            x, z = hx + dk + q, hz + dk - q
            out.col(x, z, g, "stone")
            out.set(x, g, z, "polished_andesite" if abs(q) > 6 or abs(dk) > 6 else "smooth_stone")
    for dk in range(-5, 6):
        for q in range(-4, 5):
            x, z = hx + dk + q, hz + dk - q
            edge = abs(dk) == 5 or abs(q) == 4
            for y in range(g + 1, g + 4):
                out.set(x, y, z, ("white_concrete" if (dk + q) % 3 else ACCENT) if edge and y == g + 1 else "air")
            out.set(x, g + 4, z, EDGE if edge else ("sea_lantern" if (dk % 3 == 0 and q % 3 == 0) else "white_concrete"))
    # legs: an A each side, from the axle ends to the ground, with cross braces
    foot_s = 15.0
    for q_top, q_foot in ((3, 8), (-3, -8)):
        for sgn in (-1, 1):
            seg(0, 0, sgn * foot_s, g + 1 - hub, q_top, q_foot, ACCENT)
            seg(0, -1, sgn * foot_s, g + 1 - hub, q_top, q_foot, ACCENT)  # two thick
        for frac in (0.35, 0.7):  # cross braces between the two legs of an A
            t = (g + 1 - hub) * frac
            s = foot_s * frac
            q = round(q_top + (q_foot - q_top) * frac)
            seg(-s, t, s, t, q, q, "white_concrete")
    for frac in (0.5,):  # ties across the wheel between the two A's, below the rim
        t = (g + 1 - hub) * 0.85
        s = foot_s * 0.85
        seg(s, t, s, t, -7, 7, "white_concrete")
        seg(-s, t, -s, t, -7, 7, "white_concrete")
    # axle and hub
    for q in range(-3, 4):
        put(0, 0, q, "iron_block")
    for q in (-1, 1):
        for ds in (-2, -1, 0, 1, 2):
            for dt in (-2, -1, 0, 1, 2):
                if ds * ds + dt * dt <= 5 and (ds, dt) != (0, 0):
                    put(ds * SQ2, dt, q, ACCENT)
    # rims: solve the circle for every cell row and column, so it is closed
    for q in (-1, 1):
        for t in range(-R, R + 1):
            s = math.sqrt(max(0.0, R * R - t * t))
            for sg in (-1, 1):
                put(sg * s, t, q, "smooth_quartz")
        for k in range(-int(R / SQ2) - 1, int(R / SQ2) + 2):
            s = k * SQ2
            if abs(s) <= R:
                t = math.sqrt(R * R - s * s)
                for sg in (-1, 1):
                    put(s, sg * t, q, "smooth_quartz")
        # an inner ring 4 m in, tied to the rim by the spokes: the wheel's depth
        r2 = R - 4
        for i in range(160):
            a = 2 * math.pi * i / 160
            put(r2 * math.cos(a), r2 * math.sin(a), q, "white_concrete")
        # spokes, and a light where each meets the rim (it glows at night)
        for i in range(16):
            a = 2 * math.pi * i / 16
            seg(2.5 * math.cos(a), 2.5 * math.sin(a), (R - 0.5) * math.cos(a), (R - 0.5) * math.sin(a), q, q, ACCENT)
            put(R * math.cos(a), R * math.sin(a), q, "sea_lantern")
    # ties across between the rims at every spoke
    for i in range(16):
        a = 2 * math.pi * i / 16
        put(R * math.cos(a), R * math.sin(a), 0, "smooth_quartz")
    # gondolas: 32, hanging below a hanger outside the rim
    for i in range(32):
        a = 2 * math.pi * (i + 0.5) / 32
        s, t = (R + 2) * math.cos(a), (R + 2) * math.sin(a)
        put(R * math.cos(a), R * math.sin(a), 0, "smooth_quartz")
        put((R + 1) * math.cos(a), (R + 1) * math.sin(a), 0, "iron_bars")
        x, y, z = at(s, t, 0)
        colour = GONDOLA[i % len(GONDOLA)]
        for q in (-1, 0, 1):
            out.set(x + q, y, z - q, "iron_bars" if q == 0 else "air")
            out.set(x + q, y - 1, z - q, f"{colour}_concrete")
            out.set(x + q, y - 2, z - q, f"{colour}_stained_glass" if q else "glass")
            out.set(x + q, y - 3, z - q, f"{colour}_concrete")
    return out


def leader_tower(b, rng, height=45):
    """Suzuka's Leader Tower: a slender white shaft on the map's footprint, 45 m (judged from its
    shadow in the aerial photo, at least 59 m long toward the north-west, against the wheel's
    55 m). Dark edge lines up its corners; the track side carries the leader board as a column of
    dark panels lit from behind (no text); a red cap band and a dark crown. Plain and stately."""
    out = Out()
    cells = b.cells
    bnd = boundary(cells)
    cor = corners(cells, bnd)
    y0 = max(P.ground_y(*c) for c in cells)
    (tx, tz), _ = P.nearest(P.LAP_CELLS, *b.centre)
    fx, fz = tx - b.centre[0], tz - b.centre[1]
    # a plinth one block round the shaft
    ring = {(x + dx, z + dz) for x, z in cells for dx in (-1, 0, 1) for dz in (-1, 0, 1)} - cells
    for (x, z) in ring:
        out.col(x, z, y0, "stone")
        out.set(x, y0, z, "polished_andesite")
        out.set(x, y0 + 1, z, "polished_andesite_slab[type=bottom]")
    for (x, z) in cells:
        out.col(x, z, y0, "stone")
        out.set(x, y0, z, "polished_andesite")
        nx, nz = bnd.get((x, z), (0, 0))
        face = nx * fx + nz * fz > 0 and (x, z) not in cor
        for k in range(1, height + 1):
            if k >= height - 1:
                blk = EDGE
            elif k >= height - 4:
                blk = ACCENT
            elif (x, z) in cor:
                blk = EDGE if k > 2 else "polished_andesite"
            elif face and 10 <= k <= height - 7:
                blk = "sea_lantern" if k % 2 == 0 else "black_stained_glass"
            elif (x, z) in bnd:
                blk = "white_concrete"
            else:
                blk = "white_concrete"
            out.set(x, y0 + k, z, blk)
    x, z = min(cells)
    out.set(x, y0 + height + 1, z, "lightning_rod")
    return out


def monorail(b, rng):
    """A park monorail: a coloured beam on grey posts every 6 m, 5 m up, riding a smoothed ground."""
    out = Out()
    pts = b.path
    colour = {"でんでんむし": "lime_concrete", "フライングシップ": "light_blue_concrete",
              "ルンルンバルーン": "pink_concrete"}.get(b.name, "yellow_concrete")
    gs = [P.ground_y(*c) for c in pts]
    sm = []
    for i in range(len(gs)):
        w = gs[max(0, i - 8): i + 9]
        sm.append(round(sum(w) / len(w)))
    for i, (x, z) in enumerate(pts):
        y = max(sm[i] + 5, gs[i] + 3)
        out.set(x, y, z, colour)
        out.set(x, y + 1, z, "air")
        out.set(x, y + 2, z, "air")
        if i % 6 == 0:
            for yy in range(gs[i] + 1, y):
                out.set(x, yy, z, "light_gray_concrete")
            out.col(x, z, gs[i], "stone")
    return out


# -- zonex texture: no large surface is one block --------------------------------------

def _noise(x, y, z, scale=5.0):
    """Smooth value noise in 0..1 (bands with wobbly edges, not per-block speckle)."""
    def h(i, j, k):
        n = (i * 73856093) ^ (j * 19349663) ^ (k * 83492791)
        n = (n ^ (n >> 13)) * 1274126177
        return ((n ^ (n >> 16)) & 0xFFFF) / 65535.0
    fx, fy, fz = x / scale, y / scale, z / scale
    ix, iy, iz = math.floor(fx), math.floor(fy), math.floor(fz)
    tx, ty, tz = fx - ix, fy - iy, fz - iz
    tx, ty, tz = tx * tx * (3 - 2 * tx), ty * ty * (3 - 2 * ty), tz * tz * (3 - 2 * tz)
    acc = 0.0
    for dx in (0, 1):
        for dy in (0, 1):
            for dz in (0, 1):
                w = (tx if dx else 1 - tx) * (ty if dy else 1 - ty) * (tz if dz else 1 - tz)
                acc += w * h(ix + dx, iy + dy, iz + dz)
    return acc


# a family per mass block, ordered light to dark; the noise picks the band
FAMILY = {"white_concrete": [("smooth_quartz", 0.16), ("white_concrete", 0.78), ("calcite", 1.0)],
          "light_gray_concrete": [("light_gray_concrete", 0.8), ("polished_andesite", 1.0)],
          "smooth_stone": [("smooth_stone", 0.75), ("light_gray_concrete", 1.0)]}


def texture(out, ground_rows=None):
    """Repaint each mass block from its family by smooth noise; the lowest course of a wall
    darkens a step (grime at the foot), so nothing looks too clean."""
    for (x, y, z), blk in list(out.blocks.items()):
        fam = FAMILY.get(blk)
        if not fam:
            continue
        v = _noise(x, y, z)
        for name, top in fam:
            if v <= top:
                out.blocks[x, y, z] = name
                break
        if blk == "white_concrete" and ground_rows is not None:
            fy = ground_rows.get((x, z))
            if fy is not None and y == fy + 1 and _noise(x, y, z, 3) > 0.55:
                out.blocks[x, y, z] = "light_gray_concrete"


def pit_accents(b, out):
    """zonex on the pit building: a dark edge line under the roof all round, and a red
    accent band up the middle of each end wall (the same at both ends)."""
    bnd = boundary(b.cells)
    us = [b.uv(*c)[0] for c in b.cells]
    umin, umax = min(us), max(us)
    for (x, z) in bnd:
        fy = out.cols[x, z][0]
        if out.blocks.get((x, fy + 16, z), "").startswith("white"):
            out.set(x, fy + 16, z, EDGE)
        u, v = b.uv(x, z)
        if (u < umin + 2.5 or u > umax - 2.5) and abs(v) < 3.5:
            for y in range(fy + 1, fy + 16):
                if out.blocks.get((x, y, z), "") in ("white_concrete", "glass"):
                    out.set(x, y, z, ACCENT)


def build(b):
    """The blocks of one building."""
    rng = random.Random(b.id)
    k = b.kind
    out = None
    if k == "pit":
        out = pit(b, rng, P.PIT_LANE, levels=3, podium=True, floors=getattr(b, "pit_floors", None))
        pit_accents(b, out)
    elif k == "stand":
        out = stand(b, rng, covered=b.name in P.COVERED)
    elif k == "wheel":
        return wheel(b, rng)
    elif k == "monorail":
        return monorail(b, rng)
    elif k == "tower":
        out = leader_tower(b, rng)
    elif k == "modern":
        st = None
        if "チームオフィス" in b.name or "センターハウス" in b.name:
            st = 2
        out = modern(b, rng, storeys=st)
    elif k == "ride":
        out = ride(b, rng)
    elif k == "toilet":
        out = toilet(b, rng)
    elif k == "hotel":
        out = hotel(b, rng)
    elif k == "factory":
        out = factory(b, rng)
    elif k == "tank":
        out = tank(b, rng)
    elif k == "chapel":
        out = chapel(b, rng)
    elif k == "canopy":
        out = canopy(b, rng)
    elif k == "shed":
        out = house(b, rng, storeys=1, storey=3, walls=rng.choice(["white_concrete", "light_gray_concrete",
                                                                   "smooth_sandstone", "birch_planks"]),
                    roofs=P_ROOF(b, GREY_METAL), gentle=True)
    elif k == "house":
        out = house(b, rng, storeys=2 if len(b.cells) > 50 else 1,
                    roofs=P_ROOF(b, rng.choice([SLATE, SLATE, DARK_SLATE, BLUE_TILE, BROWN_TILE])), gentle=False)
    if out is not None:
        texture(out, {c: fy for c, (fy, _) in out.cols.items()})
    return out
