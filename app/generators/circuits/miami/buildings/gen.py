"""Miami International Autodrome buildings: blocks for every building, from the plan (zonex; the
kit is Bahrain's, Lusail's, Shanghai's and COTA's, with Miami's own landmarks at the end).

Each generator writes a building into a dict {(x, y, z): block} in world coordinates,
from its floor up to its roof (air inside), plus, per column, the floor and the block its
foundation is made of. `tile.py` cuts a tile out of all of them, adds foundations down to
the real ground and cuts away any ground above the roof line. Floors stand on the ground
as pearl built it (read from the region files).
"""
import heapq
import math
import random

from . import plan as P

DIRS = {(0, -1): "north", (0, 1): "south", (1, 0): "east", (-1, 0): "west"}
OPP = {"north": "south", "south": "north", "east": "west", "west": "east"}
N4 = list(DIRS)
ROAD = P.ROAD_CELLS
F_LA_SOURCE = P.T1  # race control goes at the turn 1 end
_G = {}
DESERT_WALLS = ["smooth_sandstone", "white_concrete", "smooth_sandstone", "white_terracotta", "calcite",
                "sandstone", "smooth_sandstone", "white_concrete"]
DESERT_PIER = {"smooth_sandstone": "cut_sandstone", "white_concrete": "smooth_sandstone", "white_terracotta":
               "smooth_sandstone", "calcite": "cut_sandstone", "sandstone": "cut_sandstone"}


def ground(x, z):
    """The top ground block y pearl left at a column (water counts as its surface)."""
    if (x, z) not in _G:
        y, wet = P.column_top(x, z)
        _G[x, z] = y if y is not None else P.FRAME.y(P.F["base"])
    return _G[x, z]


def mode(vals):
    from collections import Counter
    return Counter(vals).most_common(1)[0][0]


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
        y = pick([ground(*c) for c in cs])
        for c in cs:
            floors[c] = y
    return floors


class Out:
    def __init__(self):
        self.blocks = {}
        self.cols = {}  # (x, z) -> (floor y, foundation block)
        self.on_ground = {}  # (x, z) -> blocks stacked on the ground there (street furniture)
        self.extra = {}  # (x, z) -> lowest y allowed over the keep-out (the podium over the pit lane)

    def set(self, x, y, z, block):
        self.blocks[x, y, z] = block

    def col(self, x, z, floor, found):
        self.cols[x, z] = (floor, found)


# -- palettes (keralis-modular: roles, recoloured per plot) -------------------------

HOUSE_WALLS = ["white_concrete", "white_terracotta", "smooth_sandstone", "calcite", "white_concrete",
               "yellow_terracotta", "pink_terracotta", "light_gray_concrete", "mushroom_stem", "smooth_sandstone"]
HOUSE_TRIM = {"white_concrete": "polished_andesite", "white_terracotta": "smooth_stone",
              "smooth_sandstone": "cut_sandstone", "calcite": "polished_andesite",
              "yellow_terracotta": "smooth_sandstone", "pink_terracotta": "smooth_quartz",
              "light_gray_concrete": "stone_bricks", "mushroom_stem": "polished_andesite"}
TILE_RED = ("granite_stairs", "terracotta", "granite_slab")
TILE_BRICK = ("brick_stairs", "bricks", "brick_slab")
TILE_BROWN = ("mud_brick_stairs", "packed_mud", "mud_brick_slab")
TILE_GREY = ("deepslate_tile_stairs", "deepslate_tiles", "deepslate_tile_slab")
ROOFS = [TILE_RED, TILE_RED, TILE_BRICK, TILE_BRICK, TILE_BROWN, TILE_GREY]
SLATE = TILE_RED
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


def level_floor(cells):
    """One floor for a building on one of pearl's pads: the commonest ground level."""
    y = mode([ground(*c) for c in cells])
    return {c: y for c in cells}


def house(b, rng, storeys=2, storey=3, walls=None, roofs=None, gentle=None, chimney=True):
    """A village house: render walls on a plinth, windows in a 3 rhythm with shutters,
    a door toward the road, a red tile roof (hipped when square, else gabled)."""
    roofs = roofs or rng.choice(ROOFS)
    out = Out()
    cells = b.cells
    bnd = boundary(cells)
    cor = corners(cells, bnd)
    floors = segment_floors(b, 22, pick=mode) if len(cells) > 400 else level_floor(cells)
    wall = walls or rng.choice(HOUSE_WALLS)
    trim = HOUSE_TRIM.get(wall, "stone_bricks")
    plinth = "stone_bricks" if wall in ("white_concrete", "white_terracotta", "calcite") else trim
    shutter = rng.choice(["spruce_trapdoor", "dark_oak_trapdoor", "jungle_trapdoor", "birch_trapdoor", None])
    hipped = b.aspect < 1.35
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
                    elif shutter and s_k in (1, 2) and t % 3 in (0, 2) and (x, z) not in cor:
                        # shutters folded back beside the window, outside the wall
                        ox, oz = (1 if nx > 0 else -1 if nx < 0 else 0), (1 if nz > 0 else -1 if nz < 0 else 0)
                        if bool(ox) != bool(oz) and (x + ox, z + oz) not in cells:
                            out.set(x + ox, y0 + k, z + oz,
                                    f"{shutter}[facing={cardinal(ox, oz)},half=bottom,open=true]")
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


def modern(b, rng, storeys=None, storey=4, wall="white_concrete", pier="smooth_sandstone",
           glass="glass", accent="light_blue_stained_glass", roofdeck="smooth_sandstone"):
    """A circuit building: white box, piers stepped every few columns, glass bands,
    a glazed ground floor toward the track or road, flat roof with parapet and clutter."""
    out = Out()
    cells = b.cells
    bnd = boundary(cells)
    cor = corners(cells, bnd)
    n = len(cells)
    if storeys is None:
        storeys = 1 if n < 60 else 2 if n < 900 else 3
    floors = segment_floors(b, 24, pick=mode) if n > 600 else level_floor(cells)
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
            out.set(x, y0 + h + 1, z, wall)  # parapet
            if (x, z) == door:
                out.set(x, y0 + 1, z, "air")
                out.set(x, y0 + 2, z, "air")
        else:
            if n * h < 250000:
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


LAMP = ["sandstone_wall", "sandstone_wall", "sandstone_wall", "lantern[hanging=false]"]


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

SEATS = P.STAND_SEATS


def stand(b, rng, covered, target=None, seat=None, rake=0.5, headroom=5, per_cell=None):
    """Rows rising one block in two away from the track: a seat (a stair, back to the
    next row) and a walkway in each row; stone aisles every 14; a parapet at the front;
    concrete walls round the sides and back; on covered stands a flat roof carried on
    the back wall and a row of columns, cantilevered over the front."""
    out = Out()
    cells = b.cells
    bnd = boundary(cells)
    seat = seat or SEATS.get(b.id, "stone_stairs")
    if target is None:
        lap = P.LAP_CELLS
        (tx, tz), _ = P.nearest(lap, *b.centre)
    else:
        tx, tz = target
    fx, fz = tx - b.centre[0], tz - b.centre[1]
    L = math.hypot(fx, fz) or 1
    fx, fz = fx / L, fz / L
    if per_cell is None:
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
    for c in cells:
        d = depth.get(c, 0.0)
        r = int(d // 2)
        surf[c] = base[c] + 1 + int(math.ceil(r * rake * 2) if rake > 0.5 else r)
    roof_y = {}
    if covered:
        segs = {}
        for c in cells:
            segs.setdefault(base[c], []).append(c)
        for y, cs in segs.items():
            top = max(surf[c] for c in cs) + headroom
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
        floors = segment_floors(b, 20, pick=mode, cells=cells)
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
                    if q in rage and q not in cells and len(rage[q]) > 1 and rage[q][1] in (0, 1, 2, 3):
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
                for h in range(17, 20):
                    if edge:
                        blk = "white_concrete" if (x, z) in cor or h == 19 else "glass"
                    else:
                        blk = "white_concrete" if h == 19 else "air"
                    put(h, blk)
                if edge:
                    put(20, "smooth_quartz_slab[type=bottom]")
                top = 20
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
    """building=roof: a flat roof on posts."""
    out = Out()
    bnd = boundary(b.cells)
    cor = corners(b.cells, bnd)
    y0 = mode([ground(*c) for c in b.cells])
    for (x, z) in b.cells:
        out.col(x, z, y0, "stone")
        out.set(x, y0, z, "smooth_stone")
        post = (x, z) in cor or ((x, z) in bnd and (x + z) % 6 == 0)
        for y in range(y0 + 1, y0 + 5):  # 4 clear under it
            out.set(x, y, z, "dark_oak_log" if post else "air")
        out.set(x, y0 + 5, z, "dark_oak_slab[type=bottom]" if (x, z) in bnd else "dark_oak_planks")
    return out


def site(b, rng):
    """building=construction: keralis's building site set piece - a concrete frame,
    two floors up, scaffold on one side."""
    out = Out()
    bnd = boundary(b.cells)
    y0 = mode([ground(*c) for c in b.cells])
    for (x, z) in b.cells:
        out.col(x, z, y0, "stone")
        out.set(x, y0, z, "gray_concrete")
        col = (x % 4 == 0 and z % 4 == 0)
        for y in range(y0 + 1, y0 + 9):
            lvl = (y - y0) % 4 == 0
            if col:
                out.set(x, y, z, "light_gray_concrete")
            elif lvl and y < y0 + 8:
                out.set(x, y, z, "light_gray_concrete")
            elif (x, z) in bnd and y < y0 + 4:
                out.set(x, y, z, "bricks" if (x + z) % 3 else "air")
            else:
                out.set(x, y, z, "air")
        if (x, z) in bnd and bnd[x, z][0] > 0:
            for y in range(y0 + 1, y0 + 10):
                out.set(x, y, z, "scaffolding")
    return out


# -- the Super Gold stand --------------------------------------------------------------

def main_stand(b, rng):
    """The covered stand across from the pits: the open-stand rows under a white roof
    carried on the back wall and a row of columns; from the photos, a band of dark
    panels along the roof and raked struts over the back."""
    out = stand(b, rng, covered=True, seat=P.STAND_SEATS[b.id], headroom=7)
    fx, fz = b.front
    cells = b.cells
    bnd = boundary(cells)
    front = [c for c, (nx, nz) in bnd.items() if nx * fx + nz * fz > 0.35]
    depth = distance_from(cells, set(front) or set(bnd))
    maxd = max(depth.values())
    roof = {}
    for (x, y, z), blk in out.blocks.items():
        if blk in ("white_concrete", "light_gray_concrete", "sea_lantern") and y > roof.get((x, z), -999):
            roof[x, z] = y
    for (x, z), ry in roof.items():
        d = depth.get((x, z), 0)
        u = round(b.uv(x, z)[0])
        if (x, z) in bnd:
            continue
        if 0.25 * maxd <= d <= 0.6 * maxd and u % 8 not in (0, 7):
            out.set(x, ry, z, "blue_terracotta")  # the panels
        elif d > maxd - 3 and u % 8 == 0:
            out.set(x, ry + 1, z, "white_concrete")  # a strut rising over the back
            out.set(x, ry + 2, z, "smooth_quartz_slab[type=bottom]")
    # the roof's front edge: a fascia one down, lights under it
    for c in front:
        x, z = c
        if c in roof:
            out.set(x, roof[c] - 1, z, "white_concrete" if (x + z) % 4 else "sea_lantern")
    return out


# -- industrial halls -------------------------------------------------------------------

HALL_WALLS = [("smooth_sandstone", "red_concrete"), ("white_concrete", "light_gray_concrete"),
              ("smooth_sandstone", "light_blue_concrete"), ("white_terracotta", "red_terracotta"),
              ("white_concrete", "cyan_terracotta"), ("light_gray_concrete", "white_concrete"),
              ("smooth_sandstone", "brown_terracotta")]
HALL_ROOFS = [("light_gray_concrete", "smooth_stone_slab"), ("white_concrete", "smooth_quartz_slab"),
              ("smooth_sandstone", "smooth_sandstone_slab")]


def hall(b, rng, height=None):
    """A shed of the industrial park: pale cladding with a coloured band under the eave,
    roller doors on the side nearest the road, a strip of high windows, a near-flat
    roof (a slab's rise to a low ridge) with roof lights and a vent or two."""
    out = Out()
    cells = b.cells
    n = len(cells)
    bnd = boundary(cells)
    cor = corners(cells, bnd)
    wall, band = rng.choice(HALL_WALLS)
    rfull, rslab = rng.choice(HALL_ROOFS)
    h = height or (7 if n < 1200 else 9)
    floors = segment_floors(b, 40, pick=mode) if n > 1500 else level_floor(cells)
    rp, _ = P.nearest(ROAD, *b.centre)
    door_side = None
    if rp:
        door_side = (rp[0] - b.centre[0], rp[1] - b.centre[1])
    ridge = {}
    rows = {}
    for c in cells:
        u, v = b.uv(*c)
        rows.setdefault(round(u), []).append(v)
    for c in cells:
        u, v = b.uv(*c)
        vs = rows[round(u)]
        ridge[c] = min(v - min(vs), max(vs) - v)
    for (x, z) in cells:
        y0 = floors[x, z]
        edge = (x, z) in bnd
        out.col(x, z, y0, "smooth_stone" if edge else "stone")
        out.set(x, y0, z, "smooth_stone" if edge else "polished_andesite")
        top = y0 + h + (1 if ridge[x, z] > 6 else 0)
        if edge:
            nx, nz = bnd[x, z]
            u, v = b.uv(x, z)
            along = abs(nx * b.axis[1] - nz * b.axis[0]) > abs(nx * b.axis[0] + nz * b.axis[1])
            t = round(u) if along else round(v)
            facing_road = door_side and (nx * door_side[0] + nz * door_side[1]) > 0
            for k in range(1, h + 1):
                if (x, z) in cor or t % 8 == 0:
                    blk = "gray_concrete" if k == 1 else wall
                elif k == h - 1:
                    blk = band
                elif k == h - 3 and t % 8 in (2, 3, 5, 6):
                    blk = "glass"
                elif facing_road and t % 16 in (3, 4, 5, 6) and k <= 4:
                    blk = "iron_block" if k == 4 else "smooth_stone"  # a roller door: slats and its box
                elif k == 1:
                    blk = "gray_concrete"
                else:
                    blk = wall
                out.set(x, y0 + k, z, blk)
            out.set(x, y0 + h + 1, z, f"{rslab}[type=bottom]")  # a low lip round the roof
        else:
            for k in range(1, h):
                out.set(x, y0 + k, z, "air")
            out.set(x, y0 + h, z, rfull)
            if top > y0 + h:  # the slab's rise to a low ridge
                out.set(x, top, z, f"{rslab}[type=bottom]")
            lit = ridge[x, z] > 3 and round(b.uv(x, z)[0]) % 10 == 5
            if lit:
                out.set(x, y0 + h, z, "glass")
            if (x * 7 + z * 13) % 41 == 0:
                out.set(x, y0 + h - 1, z, "lantern[hanging=true]")
    roof_clutter(out, {c for c in cells if ridge[c] <= 6}, bnd, max(floors.values()) + h + 1, rng, max(1, n // 400))
    return out


# -- small circuit pieces ---------------------------------------------------------------

def container(b, rng):
    """The kart centre: a metal-clad hall (OSM: metal walls and roof), one storey, a glazed
    front to the kart track, a striped fascia in kart-track red and white."""
    out = hall(b, rng, height=5)
    bnd = boundary(b.cells)
    fl = level_floor(b.cells)
    for (x, z) in bnd:
        y0 = fl[x, z]
        for k in range(1, 5):
            blk = out.blocks.get((x, y0 + k, z))
            if blk in (None, "air"):
                continue
            out.set(x, y0 + k, z, "gray_concrete" if k < 4 else ("red_concrete" if (x + z) % 4 < 2 else "white_concrete"))
        if (x + z) % 3:
            out.set(x, y0 + 2, z, "glass")
    return out


def _tent(b):
    out = Out()
    cells = b.cells
    bnd = boundary(cells)
    fl = level_floor(cells)
    d = distance_from(cells, set(bnd))
    for (x, z) in cells:
        y0 = fl[x, z]
        out.col(x, z, y0, "stone")
        out.set(x, y0, z, "smooth_stone")
        k = int(d.get((x, z), 0))
        if (x, z) in bnd:
            for y in range(y0 + 1, y0 + 4):
                out.set(x, y, z, "white_wool" if (x + z) % 5 else "white_concrete")
        else:
            for y in range(y0 + 1, y0 + 4 + k // 2):
                out.set(x, y, z, "air")
        out.set(x, y0 + 4 + k // 2, z, "white_wool" if k % 2 == 0 else "white_carpet")
    return out


def gate(b, rng):
    """A numbered gate: a ticket booth either side of the road and a beam across it six
    over the road (room to ride under); the main entrance gets a canopy over the booths."""
    out = Out()
    x0, z0 = b.node
    rx, rz = b.road
    px, pz = -rz, rx  # across the road
    half = P.blocks(4.5 if b.main else 3.5)
    gy = ground(x0, z0)
    beam_y = gy + 6
    booth = 2 if b.main else 1
    for s in (-1, 1):
        cx, cz = x0 + px * s * (half + booth + 0.5), z0 + pz * s * (half + booth + 0.5)
        for dx in range(-booth, booth + 1):
            for dz in range(-booth, booth + 1):
                x, z = round(cx + dx), round(cz + dz)
                if (x, z) in P.keepout():
                    continue
                g = ground(x, z)
                out.col(x, z, g + 1, "stone")
                edge = abs(dx) == booth or abs(dz) == booth
                for y in range(g + 1, beam_y):
                    if not edge:
                        blk = "air" if y > g + 1 else "smooth_stone"
                    elif y - g in (2, 3) and (dx == 0 or dz == 0):
                        blk = "glass"
                    else:
                        blk = "white_concrete"
                    out.set(x, y, z, blk)
                out.set(x, beam_y, z, "red_concrete" if edge else "white_concrete")
                out.set(x, beam_y + 1, z, "smooth_quartz_slab[type=bottom]")
    # the beam: across the road from booth to booth
    span = half + booth + 0.5
    steps = int(span * 2 * 2) + 1
    for k in range(steps):
        t = -span + k * (2 * span) / (steps - 1)
        x, z = round(x0 + px * t), round(z0 + pz * t)
        out.set(x, beam_y, z, "red_concrete" if (k // 2) % 2 else "white_concrete")
        if b.main:
            for a in (-2, -1, 1, 2):  # a canopy over the gate, 5 wide along the road
                xx, zz = round(x0 + px * t + rx * a), round(z0 + pz * t + rz * a)
                out.set(xx, beam_y, zz, "white_concrete")
    return out


def light_mast(b, rng):
    """A car park floodlight: a slim steel pole on a footing, a lamp bank on top (~18 m)."""
    out = Out()
    x, z = b.node
    g = ground(x, z)
    h = round(P.blocks(18))
    out.col(x, z, g + 1, "stone")
    out.set(x, g + 1, z, "polished_andesite")
    for y in range(g + 2, g + h):
        out.set(x, y, z, "andesite_wall")
    out.set(x, g + h, z, "smooth_stone")
    for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        out.set(x + dx, g + h, z + dz, "sea_lantern")
        out.set(x + dx, g + h + 1, z + dz, "smooth_stone_slab[type=bottom]")
    return out


def phone_mast(b, rng, h=None):
    """A phone mast: a pole with antenna panels near the top and a red and white tip."""
    out = Out()
    x, z = b.node
    g = ground(x, z)
    h = h or round(P.blocks(30))
    out.col(x, z, g + 1, "stone")
    for y in range(g + 1, g + h):
        out.set(x, y, z, "andesite_wall")
    for y in range(g + h - 6, g + h - 3):
        for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            out.set(x + dx, y, z + dz, "white_concrete" if y % 2 else "light_gray_concrete")
    for y in range(g + h, g + h + 3):
        out.set(x, y, z, "red_concrete" if y % 2 else "white_concrete")
    out.set(x, g + h + 3, z, "lightning_rod[facing=up]")
    return out


def tower(b, rng):
    """A lattice phone tower, 3 x 3 (~36 m): corner legs, bracing rings every four,
    antenna panels near the top, red and white bands at the top for aircraft."""
    out = Out()
    x0, z0 = b.node
    g = min(ground(x0 + dx, z0 + dz) for dx in (-1, 0, 1) for dz in (-1, 0, 1))
    h = round(P.blocks(36))
    for dx in (-1, 0, 1):
        for dz in (-1, 0, 1):
            x, z = x0 + dx, z0 + dz
            out.col(x, z, g + 1, "stone")
            out.set(x, g + 1, z, "smooth_stone")
            leg = dx != 0 and dz != 0
            for y in range(g + 2, g + h):
                k = y - g
                if leg:
                    blk = ("red_concrete" if (k // 2) % 2 else "white_concrete") if k > h - 7 else "andesite_wall"
                elif k % 4 == 0:
                    blk = "iron_bars"
                elif k > h - 9 and k < h - 5 and (dx == 0) != (dz == 0):
                    blk = "light_gray_concrete"
                else:
                    blk = "air"
                out.set(x, y, z, blk)
            out.set(x, g + h, z, "smooth_stone_slab[type=bottom]")
    out.set(x0, g + h, z0, "andesite_wall")
    out.set(x0, g + h + 1, z0, "lightning_rod[facing=up]")
    out.set(x0, g + h + 2, z0, "lightning_rod[facing=up]")
    return out


# -- Sakhir: tents, the tower, shades ----------------------------------------------------

FABRIC = "white_wool"
FABRIC_EDGE = "white_concrete"


def membrane(out, tops, fabric=FABRIC, edge=FABRIC_EDGE, keep_below=None):
    """A sail: for each column its top y; blocks from just above the lowest neighbour's
    top up to its own, so steep parts close and the cloth reads as one skin."""
    for (x, z), y in tops.items():
        nb = [tops.get((x + dx, z + dz)) for dx, dz in N4]
        lo = min([v for v in nb if v is not None] + [y])
        rim = any(v is None for v in nb)
        for yy in range(min(lo + 1, y), y + 1):
            out.set(x, yy, z, edge if rim and yy == y else fabric)


def tent_tops(b, cells, base, bay, rise, vband=None):
    """Tent bays along the building: each bay a sail rising to a peak at its middle,
    concave (tensile) between peaks; base is {cell: y} of the sail's foot.
    Returns ({cell: top y}, [peak cells])."""
    vs = {}
    for c in cells:
        u, v = b.uv(*c)
        vs.setdefault(round(u), []).append(v)
    tops, peaks = {}, []
    best = {}
    for c in cells:
        u, v = b.uv(*c)
        row = vs[round(u)]
        v0, v1 = (min(row), max(row)) if vband is None else vband
        if not (v0 - 0.5 <= v <= v1 + 0.5):
            continue
        vc, hv = (v0 + v1) / 2, max(1.0, (v1 - v0) / 2)
        k = math.floor(u / bay)
        uc = (k + 0.5) * bay
        r = math.hypot((u - uc) / (bay / 2), (v - vc) / hv)
        t = rise * max(0.0, 1 - r) ** 1.6
        tops[c] = base[c] + round(t)
        if k not in best or r < best[k][0]:
            best[k] = (r, c)
    peaks = [c for r, c in best.values() if r < 0.15]
    return tops, peaks


def tent_stand(b, rng, seat=None, target=None, per_cell=None):
    """A Sakhir stand: the open-stand rows under a flat deck carried on the back wall
    and a row of columns, the deck dressed as a row of white tent bays with a mast
    through each peak; a fascia with lights along the front."""
    depth_m = (b.bbox[2] - b.bbox[0] + b.bbox[3] - b.bbox[1]) / (1 + b.aspect)
    out = stand(b, rng, covered=True, seat=seat or P.STAND_SEATS.get(b.id, "sandstone_stairs"), target=target,
                headroom=6, per_cell=per_cell)
    roof = {}
    for (x, y, z), blk in out.blocks.items():
        if (x, z) in b.cells and blk in ("white_concrete", "light_gray_concrete", "sea_lantern") and \
                y > roof.get((x, z), -999):
            roof[x, z] = y
    bay = max(P.blocks(14), min(P.blocks(26), 1.2 * depth_m))
    rise = max(3, min(P.blocks(9), round(0.35 * bay)))
    tops, peaks = tent_tops(b, set(roof), roof, bay, rise)
    membrane(out, tops)
    for (x, z) in peaks:
        top = tops[x, z]
        for y in range(top + 1, top + 4):
            out.set(x, y, z, "iron_bars")
        out.set(x, top + 4, z, "lightning_rod[facing=up]")
    fx, fz = b.front
    bnd = boundary(b.cells)
    for c, (nx, nz) in bnd.items():
        if nx * fx + nz * fz > 0.35 and c in roof:
            out.set(c[0], roof[c] - 1, c[1], "smooth_sandstone" if (c[0] + c[1]) % 5 else "sea_lantern")
    return out


def pit_tents(out, b, rise=None):
    """White tent bays over the pit building's roof slab (photos), race control left clear."""
    floor, roof = {}, {}
    for (x, y, z), blk in out.blocks.items():
        if (x, z) in b.cells and blk != "air":
            floor[x, z] = min(floor.get((x, z), 10 ** 6), y)
            roof[x, z] = max(roof.get((x, z), -999), y)
    rc = {c for c in roof if roof[c] - floor[c] >= 19}
    rc |= {(x + dx, z + dz) for x, z in rc for dx in (-1, 0, 1) for dz in (-1, 0, 1)}
    cells = {c for c in roof if c not in rc}
    base = {c: floor[c] + 16 for c in cells}
    tops, peaks = tent_tops(b, cells, base, P.blocks(24), rise or round(P.blocks(6)))
    tops = {c: y for c, y in tops.items() if y > base[c]}
    membrane(out, tops)
    for (x, z) in peaks:
        if (x, z) in tops:
            for y in range(tops[x, z] + 1, tops[x, z] + 3):
                out.set(x, y, z, "iron_bars")
            out.set(x, tops[x, z] + 3, z, "lightning_rod[facing=up]")


def sakhir_tower(b, rng):
    """The Sakhir Tower: a round shaft of eight 4 m storeys (sandstone piers, glass,
    floor bands), a two-storey base drawn out wider for the entrance, a viewing deck
    cantilevered round the top, and a crown of twelve white sails rising outward to
    points, round a glazed roof pavilion. About 41 m to the sail tips."""
    out = Out()
    cells = b.cells
    bnd = boundary(cells)
    d = distance_from(cells, set(bnd))
    cx, cz = b.centre
    y0 = mode([ground(*c) for c in cells])
    ST = round(P.blocks(4))
    N = 8
    shaft_top = y0 + N * ST  # roof slab of the last storey
    R_SHAFT, R_BASE, R_CORE = P.blocks(7), P.blocks(3.5), P.blocks(14)
    deck = shaft_top + 1
    for (x, z) in cells:
        dd = d.get((x, z), 0.0)
        out.col(x, z, y0, "cut_sandstone" if (x, z) in bnd else "sandstone")
        out.set(x, y0, z, "smooth_sandstone" if dd < R_BASE else "smooth_quartz")
        ang = math.atan2(z - cz, x - cx)
        pier = round(ang / (2 * math.pi) * 36) % 3 == 0
        for h in range(1, N * ST + 1):
            y = y0 + h
            storey, s_k = divmod(h - 1, ST)
            r_out = R_BASE if storey < 2 else R_SHAFT
            if dd < r_out - 0.01:
                blk = "air"
            elif dd < r_out + 1:  # the facade ring
                if s_k == ST - 1:
                    blk = "smooth_sandstone"  # floor band
                elif pier:
                    blk = "cut_sandstone"
                elif storey < 2:
                    blk = "glass"
                else:
                    blk = "light_blue_stained_glass" if s_k == 0 else "glass"
            elif dd >= R_CORE:  # the core: lifts and stairs
                blk = "sandstone" if dd < R_CORE + 1 or s_k == ST - 1 else "air"
            else:
                blk = "smooth_stone" if s_k == ST - 1 else "air"
                if s_k == ST - 1 and (x * 5 + z * 3) % 23 == 0:
                    blk = "sea_lantern"
            out.set(x, y, z, blk)
        # the base's roof: a terrace ring between base and shaft
        if R_BASE <= dd < R_SHAFT:
            out.set(x, y0 + 2 * ST, z, "smooth_sandstone")
            if dd < R_BASE + 1:
                out.set(x, y0 + 2 * ST + 1, z, "smooth_sandstone_slab[type=bottom]")
            for h in range(2 * ST + 1 + (1 if dd < R_BASE + 1 else 0), N * ST + 1):
                out.set(x, y0 + h, z, "air")
        # the viewing deck over everything from R_BASE in
        if dd >= R_BASE:
            out.set(x, deck, z, "smooth_quartz")
            if dd < R_BASE + 1:
                out.set(x, deck + 1, z, "glass_pane")
        if dd >= R_BASE and dd < R_SHAFT:  # deck soffit: underside lit
            out.set(x, deck - 1, z, "sea_lantern" if (x + z) % 7 == 0 else "smooth_sandstone")
    # the crown: twelve sails between R_BASE+1 and R_CORE, rising outward to points
    tops = {}
    for (x, z) in cells:
        dd = d.get((x, z), 0.0)
        if not (R_BASE + 1 <= dd < R_CORE):
            continue
        ang = math.atan2(z - cz, x - cx)
        f = (ang / (2 * math.pi) * 12) % 1.0
        tri = 1 - abs(f - 0.5) * 2  # 0 at the masts between sails, 1 at a sail's middle
        radial = (R_CORE - dd) / (R_CORE - R_BASE - 1)  # 1 at the outside
        h = P.blocks(11) * (radial ** 1.3) * (0.35 + 0.65 * tri)
        tops[x, z] = deck + 2 + round(h)
    membrane(out, tops)
    # sail masts at the points, and the glazed pavilion in the middle
    for (x, z), y in tops.items():
        dd = d[x, z]
        ang = math.atan2(z - cz, x - cx)
        f = (ang / (2 * math.pi) * 12) % 1.0
        if dd < R_BASE + 2 and abs(f - 0.5) < 0.04:
            out.set(x, y + 1, z, "iron_bars")
            out.set(x, y + 2, z, "lightning_rod[facing=up]")
        for yy in range(deck + 1, min(tops[x, z], deck + 2)):
            pass
    for (x, z) in cells:
        dd = d.get((x, z), 0.0)
        if dd >= R_CORE:
            edge = dd < R_CORE + 1
            for y in range(deck + 1, deck + 5):
                out.set(x, y, z, ("glass" if (x + z) % 4 else "cut_sandstone") if edge else "air")
            out.set(x, deck + 5, z, "smooth_sandstone")
            if edge:
                out.set(x, deck + 6, z, "smooth_sandstone_slab[type=bottom]")
    # posts carrying the sails' inner feet on the deck
    for (x, z), y in tops.items():
        if abs(d[x, z] - (R_CORE - 1)) < 0.5 and (x + 2 * z) % 6 == 0:
            for yy in range(deck + 1, y):
                out.set(x, yy, z, "iron_bars")
    # the entrance: a door gap on the side nearest a road, a palm-shade porch
    rp, _ = P.nearest(ROAD, cx, cz)
    if rp:
        door = min((c for c in cells if abs(d.get(c, 0) - R_BASE) < 0.6),
                   key=lambda c: (c[0] - rp[0]) ** 2 + (c[1] - rp[1]) ** 2, default=None)
        if door:
            for dx in (-1, 0, 1):
                for dz in (-1, 0, 1):
                    q = (door[0] + dx, door[1] + dz)
                    if q in cells and abs(d.get(q, 0) - R_BASE) < 1.2:
                        for h in (1, 2, 3):
                            out.set(q[0], y0 + h, q[1], "air")
    return out


def shade(b, rng):
    """A car-park shade: a row of fabric sails on posts down the middle, the canvas
    5 up (4 clear under it), each 6 m panel peaking a block at its middle; bays painted
    on the asphalt underneath."""
    out = Out()
    cells = b.cells
    floors = segment_floors(b, 30, pick=mode)
    vs = {}
    for c in cells:
        u, v = b.uv(*c)
        vs.setdefault(round(u), []).append(v)
    PANEL = P.blocks(6)
    colours = ["white_wool", "white_terracotta"] if b.id % 2 else ["white_wool", "white_wool"]
    clear = 5
    for (x, z) in cells:
        y0 = floors[x, z]
        u, v = b.uv(x, z)
        row = vs[round(u)]
        vc = (min(row) + max(row)) / 2
        hv = max(1.0, (max(row) - min(row)) / 2)
        p = math.floor(u / PANEL)
        fu = (u / PANEL) % 1.0
        post = abs(v - vc) < 0.5 and fu < 1 / PANEL
        out.col(x, z, y0, "stone")
        out.set(x, y0, z, "white_concrete" if (abs(v - vc) > 1.5 and round(u) % 3 == 0) else "gray_concrete")
        bump = 1 if abs(fu - 0.5) < 0.3 and abs(v - vc) < 0.6 * hv else 0
        top = y0 + clear + bump
        for y in range(y0 + 1, top):
            out.set(x, y, z, "andesite_wall" if post else "air")
        out.set(x, top, z, colours[p % 2])
        if bump:
            out.set(x, top - 1, z, colours[p % 2])
    return out


def barrel_hall(b, rng):
    """The domed hall (roof:shape dome): sand walls, a white barrel roof along its length."""
    out = Out()
    cells = b.cells
    bnd = boundary(cells)
    floors = segment_floors(b, 40, pick=mode)
    y_floor = max(floors.values())
    vs = {}
    for c in cells:
        u, v = b.uv(*c)
        vs.setdefault(round(u), []).append(v)
    h = round(P.blocks(8))
    tops = {}
    for c in cells:
        u, v = b.uv(*c)
        row = vs[round(u)]
        vc, hv = (min(row) + max(row)) / 2, max(1.0, (max(row) - min(row)) / 2)
        q = min(1.0, abs(v - vc) / hv)
        tops[c] = y_floor + h + round(0.45 * hv * math.sqrt(max(0.0, 1 - q * q)))
    for (x, z) in cells:
        y0 = floors[x, z]
        out.col(x, z, y0, "smooth_sandstone" if (x, z) in bnd else "sandstone")
        out.set(x, y0, z, "smooth_sandstone")
        if (x, z) in bnd:
            t = round(b.uv(x, z)[0]) + round(b.uv(x, z)[1])
            for y in range(y0 + 1, tops[x, z]):
                k = y - y0
                out.set(x, y, z, "cut_sandstone" if t % 7 == 0 else "glass" if 2 <= k <= 4 and t % 7 in (2, 3, 4)
                        else "smooth_sandstone")
        else:
            for y in range(y0 + 1, tops[x, z]):
                out.set(x, y, z, "air")
    membrane(out, tops, fabric="white_concrete", edge="smooth_quartz")
    return out


def desert_modern(b, rng, storeys=None, storey=4):
    wall = rng.choice(DESERT_WALLS)
    return modern(b, rng, storeys=storeys, storey=storey, wall=wall, pier=DESERT_PIER.get(wall, "cut_sandstone"),
                  accent=rng.choice(["light_blue_stained_glass", "glass", "light_blue_stained_glass"]))


def team_building(b, rng):
    """A paddock team building: cream render, two storeys; each half carries one
    team's colours in its piers and glass; a hospitality front to the paddock street."""
    (n1, w1, p1, g1), (n2, w2, p2, g2) = b.teams
    halves = []
    for wall, pier, glass in ((w1, p1, g1), (w2, p2, g2)):
        halves.append(modern(b, random.Random(b.id), storeys=2, wall="smooth_sandstone", pier=pier, accent=glass))
    out = halves[0]
    for (x, y, z), blk in halves[1].blocks.items():
        if b.uv(x, z)[0] > 0:
            out.blocks[x, y, z] = blk
    for c, stack in halves[1].on_ground.items():
        if b.uv(*c)[0] > 0:
            out.on_ground[c] = stack
    return out


# -- Lusail (rizzial) ---------------------------------------------------------------------
#
# Each building gets one feature that names it, and the rest stays plain:
#   pit building   the bridge wing over the paddock street, and roof gardens on a dark roof
#   main stand     the swooping ribbed white roof, on six spiral ramp drums
#   team buildings a green roof court per team over white L-shaped units
#   lattice dome   a white diagrid over glass, inside turn 1
#   arena          its curved silver roof (only its west edge is in the box)
# Rizzial's finishing pass on all of them: planting at the foot of the walls, lamps at
# the doors, light under every soffit for the night race.

import copy

FOOT_PLANTS = ["azalea_leaves[persistent=true]", "flowering_azalea_leaves[persistent=true]",
               "oak_leaves[persistent=true]"]


def foot_planting(out, b, rng, every=4, sides=None):
    """Rizzial: leaves at the foot of every wall, in clumps between the piers;
    `sides` (unit vectors) limits it to faces whose outward normal points that way."""
    cells = b.cells
    bnd = boundary(cells)
    for (x, z), (nx, nz) in bnd.items():
        if not (nx or nz):
            continue
        L = math.hypot(nx, nz)
        if sides and not any((nx * sx + nz * sz) / L > 0.6 for sx, sz in sides):
            continue
        u = round(b.uv(x, z)[0]) + round(b.uv(x, z)[1])
        if u % every == 0:
            continue
        ox = 1 if nx > 0 else -1 if nx < 0 else 0
        oz = 1 if nz > 0 else -1 if nz < 0 else 0
        c = (x + ox, z + oz)
        if c in cells or c in out.on_ground:
            continue
        # leave doors clear: the wall block at h 1 must be solid
        y0 = out.cols.get((x, z), (None,))[0]
        if y0 is not None and out.blocks.get((x, y0 + 1, z), "air") == "air":
            continue
        out.on_ground[c] = [FOOT_PLANTS[(u // every) % len(FOOT_PLANTS)]]


def _sub(b, cells):
    """A copy of a building limited to some of its cells (same axis and centre)."""
    s = copy.copy(b)
    s.cells = set(cells)
    return s


def _pit_frame(b):
    """(u, v) of the pit building in its own frame with +v toward the pit lane."""
    lane = P.PIT_CELLS
    (tx, tz), _ = P.nearest(lane, *b.centre)
    ax, az = b.axis
    nx, nz = -az, ax
    if nx * (tx - b.centre[0]) + nz * (tz - b.centre[1]) < 0:
        nx, nz = -nx, -nz

    def uv(x, z):
        dx, dz = x - b.centre[0], z - b.centre[1]
        return dx * ax + dz * az, dx * nx + dz * nz
    return uv, (nx, nz)


GARDEN = ["moss_block", "moss_block", "grass_block"]
GARDEN_TOP = ["azalea_leaves[persistent=true]", "flowering_azalea_leaves[persistent=true]", "short_grass",
              "air", "air", "air"]


def roof_garden(out, cells, top_y, rng, bay=20, margin=3, path_every=None):
    """A planted roof (photos: the pit building's and team buildings' dark roofs carry green
    beds): beds of moss and grass between light paths, bushes on them, the deck dark grey,
    a white edge kept. top_y: {cell: y of the deck}."""
    bnd = boundary(cells)
    d = distance_from(cells, set(bnd))
    for (x, z), y in top_y.items():
        if (x, z) in bnd:
            continue
        dd = d.get((x, z), 0)
        if dd < margin:
            out.set(x, y, z, "gray_concrete")
            continue
        path = (x + 2 * z) % (path_every or 9) == 0 if path_every else False
        if path:
            out.set(x, y, z, "light_gray_concrete")
            continue
        out.set(x, y, z, GARDEN[(x * 3 + z * 5) % 3])
        t = GARDEN_TOP[(x * 7 + z * 11 + int(dd)) % len(GARDEN_TOP)]
        if t != "air":
            out.set(x, y + 1, z, t)


def pit_lusail(b, rng):
    """The pit building: Bahrain's section (garages, hospitality on a terrace, media,
    race control at the turn 1 end, the podium over the pit lane), then Lusail's own:
    a dark roof with planted beds and a white edge lit along the pit lane, and the wing
    that bridges east over the paddock street at the middle (the building's feature)."""
    uv, (nx, nz) = _pit_frame(b)
    vs = sorted(uv(*c)[1] for c in b.cells)
    vmin_main = -P.blocks(12)  # the main body's back face (rows away from the wing span v -11..17)
    main = {c for c in b.cells if uv(*c)[1] >= vmin_main}
    wing = b.cells - main
    mb = _sub(b, main)
    out = pit(mb, rng, [P.PIT_CELLS], levels=3, podium=True)
    b.front = mb.front
    # the roof: h 16 is the deck; edges stay white, the inside becomes a garden in bays
    floor, top = {}, {}
    for (x, y, z), blk in out.blocks.items():
        if (x, z) in main and blk != "air":
            floor[x, z] = min(floor.get((x, z), 10 ** 6), y)
    deck = {c: floor[c] + 16 for c in floor}
    rc = {c for c in main if out.blocks.get((c[0], floor[c] + 19, c[1])) not in (None, "air")}
    rc |= {(x + dx, z + dz) for x, z in rc for dx in range(-2, 3) for dz in range(-2, 3)}
    beds = {c for c in main if c not in rc}
    # beds in 20 m bays with a 4 m paved gap; a glazed skylight strip down the middle of each gap
    gb = {}
    for c in beds:
        u, v = uv(*c)
        k = (u + 1000) % P.blocks(24)
        if k < P.blocks(6):  # a paved gap with a skylight
            out.set(c[0], deck[c], c[1], "glass" if abs(v - 3) < 1.5 and P.blocks(1) < k < P.blocks(5)
                    else "gray_concrete")
        else:
            gb[c] = deck[c]
    roof_garden(out, set(gb), gb, rng, margin=round(P.blocks(6)))
    # the white fascia over the pit lane: lights in it every 4 for the night race
    for (x, z) in main:
        u, v = uv(x, z)
        if v > max(vs) - 1.5 and (x, z) in floor and round(u) % 4 == 0:
            out.set(x, floor[x, z] + 15, z, "sea_lantern")
    # the terrace soffit (h 11 over the terrace) lit
    for (x, z) in main:
        u, v = uv(x, z)
        if max(vs) - 3.5 < v < max(vs) - 0.5 and round(u) % 5 == 0 and (x, z) in floor:
            out.set(x, floor[x, z] + 11, z, "sea_lantern")
    if wing:
        bridge_wing(out, b, wing, main, floor, uv, rng)
    foot_planting(out, mb, rng, every=5, sides=[(-nx, -nz)])
    return out


def bridge_wing(out, b, wing, main, floor, uv, rng):
    """The wing east over the paddock street: an open undercroft (6 clear, more than a
    rider needs) on white piers, hospitality and media floors level with the pit
    building's (h 7-16), a white roof (photos), and a stair core closing its far end."""
    y0 = mode([floor[c] for c in main])
    us = [uv(*c)[0] for c in wing]
    vs = [uv(*c)[1] for c in wing]
    umin, umax, vend = min(us), max(us), min(vs)
    wb = boundary(wing | main)
    for (x, z) in wing:
        u, v = uv(x, z)
        g = ground(x, z)
        side = u < umin + 1 or u > umax - 1
        far = v < vend + P.blocks(7)     # the stair core
        pier = side and round(v) % 8 == 0
        edge = (x, z) in wb
        lo = max(y0 + 6, g + 6)  # 5 clear over the street (a rider), more where the ground dips
        if far:
            out.col(x, z, g, "smooth_stone" if edge else "stone")
            for y in range(g, lo):
                if edge:
                    blk = "white_concrete" if (y - g) % 4 else "smooth_quartz"
                    if v > vend + 3 and v < vend + 5 and y - g in (1, 2) and not side:
                        blk = "air"
                else:
                    blk = "air" if y > g else "smooth_stone"
                out.set(x, y, z, blk)
        elif pier:
            out.col(x, z, g, "smooth_stone")
            for y in range(g + 1, lo):
                out.set(x, y, z, "white_concrete")
        else:
            for y in range(g + 1, lo):
                out.set(x, y, z, "air")  # clear under the bridge
        # the soffit: white with lights
        out.set(x, lo, z, "sea_lantern" if (round(u) % 5 == 2 and round(v) % 5 == 2) else "white_concrete")
        for h in range(7, 16):
            y = y0 + h
            if edge and (x, z) not in main:
                if h in (11, 15):
                    blk = "white_concrete"
                elif round(v) % 6 == 0:
                    blk = "smooth_quartz"
                else:
                    blk = "glass" if h not in (7, 12) else "light_blue_stained_glass"
            else:
                blk = "smooth_stone" if h == 11 else "air"
            out.set(x, y, z, blk)
        out.set(x, y0 + 16, z, "white_concrete")
        if edge and (x, z) not in main:
            out.set(x, y0 + 17, z, "smooth_quartz_slab[type=bottom]")
    # open the pit building's back wall into the wing on both floors
    for (x, z) in main:
        if any((x + dx, z + dz) in wing for dx, dz in N4):
            for h in list(range(7, 11)) + list(range(12, 16)):
                out.set(x, y0 + h, z, "air")
    out.extra.update({})


def _depth_front(b, cells, front_dir):
    bnd = boundary(cells)
    fx, fz = front_dir
    front = {c for c, (nx, nz) in bnd.items() if (nx * fx + nz * fz) / (math.hypot(nx, nz) or 1) > 0.35}
    return distance_from(cells, front or set(bnd)), front, bnd


def main_stand_lusail(b, rng):
    """The main grandstand: open rows rising 1 in 2 from the track (Bahrain's stand),
    and its feature, the long white roof: carried on the back wall and raked struts,
    cantilevered to the front with no columns, rising in a curve toward the track and
    swooping up and down along the straight in long waves between the ramp drums;
    ribbed across (photos), the front edge a lit fascia for the night race."""
    out = stand(b, rng, covered=False, seat=P.STAND_SEATS[b.id], rake=0.5)
    depth, front, bnd = _depth_front(b, b.cells, b.front)
    maxd = max(depth.values())
    surf = {}
    for (x, y, z), blk in out.blocks.items():
        if (x, z) in b.cells and blk != "air":
            surf[x, z] = max(surf.get((x, z), -999), y)
    base = {}
    for (x, y, z), blk in out.blocks.items():
        if (x, z) in b.cells:
            base[x, z] = min(base.get((x, z), 10 ** 6), y)
    back_top = max(surf.values())
    us = [b.uv(*c)[0] for c in b.cells]
    umin, umax = min(us), max(us)
    L = umax - umin
    waves = max(1, round(L / P.blocks(70)))
    tops = {}
    for c in b.cells:
        d = depth.get(c, 0.0)
        u = b.uv(*c)[0]
        q = 1 - d / maxd  # 1 at the front
        swoop = P.blocks(4) * (0.5 - 0.5 * math.cos(2 * math.pi * waves * (u - umin) / L))
        tops[c] = round(back_top + P.blocks(4) + P.blocks(3) * q ** 1.6 + swoop * (0.4 + 0.6 * q))
    # clear under the roof down to the seats, then the skin
    for (x, z), t in tops.items():
        for y in range(surf[x, z] + 1, t):
            out.set(x, y, z, "air")
    membrane(out, tops, fabric="white_concrete", edge="smooth_quartz")
    for (x, z), t in tops.items():
        u = round(b.uv(x, z)[0])
        if u % 4 == 0 and (x, z) not in bnd:  # ribs across the roof
            out.set(x, t, z, "smooth_quartz")
            out.set(x, t + 1, z, "smooth_quartz_slab[type=bottom]")
        if (x, z) in front:  # the fascia one down, lit
            out.set(x, t - 1, z, "sea_lantern" if u % 3 == 0 else "smooth_quartz")
        elif depth.get((x, z), 0) < maxd * 0.6 and u % 6 == 3 and int(depth.get((x, z), 0)) % 5 == 2:
            out.set(x, t - 1, z, "sea_lantern")  # lights under the roof
    # the back closed up to the roof: white struts every 12, glass between
    for (x, z) in bnd:
        d = depth.get((x, z), 0)
        if d > maxd - 1.5:
            strut = round(b.uv(x, z)[0]) % 12 == 0
            for y in range(surf[x, z] + 1, tops[x, z]):
                out.set(x, y, z, "white_concrete" if strut or y == surf[x, z] + 1 else "glass")
    b.tops = tops
    b.surf = surf
    b.depth = depth
    return out


def open_stand(b, rng):
    """An open steel bleacher (photos: dark seats, a grey frame)."""
    out = stand(b, rng, covered=False, seat=P.OPEN_SEATS, rake=0.5)
    for k, blk in list(out.blocks.items()):
        if blk == "light_gray_concrete":
            out.blocks[k] = "gray_concrete"
        elif blk == "white_concrete":
            out.blocks[k] = "light_gray_concrete"
        elif blk == "polished_andesite":
            out.blocks[k] = "andesite"
    foot_planting(out, b, rng, every=3)
    return out


def ramp(b, rng):
    """A spiral ramp drum behind the main grandstand (OSM spiral footways; photos: white
    rings ~20 m across): a helix of half-steps climbing 6 a turn round an open planted
    well, a white drum wall with lit slots, and a bridge from the top onto the stand's
    concourse (the back row), opening its back wall."""
    out = Out()
    cx, cz = b.circle
    R = P.blocks(P.RAMP_R)
    R_IN = P.blocks(4.5)
    g0 = mode([ground(*c) for c in b.cells])
    stand = next((s for s in P.load() if s.id == P.MAIN_STAND), None)
    # the concourse height: the stand's back row near this drum
    if stand is not None and getattr(stand, "surf", None) is None:
        build(stand)
    tx, tz = P.nearest(list(stand.cells), cx, cz)[0]
    target_y = max(v for (x, z), v in stand.surf.items() if abs(x - tx) <= 2 and abs(z - tz) <= 2)
    climb = max(6, target_y - g0)
    PER = 6
    a0 = math.atan2(tz - cz, tx - cx)  # the helix ends facing the stand
    for (x, z) in b.cells:
        r = math.hypot(x - cx, z - cz)
        out.col(x, z, g0, "smooth_stone")
        out.set(x, g0, z, "smooth_stone")
        if r >= R - 1:  # the drum wall, with a lit slot at each turn's eye level
            for y in range(g0 + 1, g0 + climb + 2):
                h = y - g0
                slot = h % PER == 3 and int(math.degrees(math.atan2(z - cz, x - cx)) // 15) % 2 == 0
                out.set(x, y, z, "sea_lantern" if slot and h % (2 * PER) == 3 else "glass" if slot else "white_concrete")
            out.set(x, g0 + climb + 2, z, "smooth_quartz_slab[type=bottom]")
            continue
        if r < R_IN:  # the well: planted, open to the sky
            out.set(x, g0, z, "moss_block" if r > 1.5 else "sea_lantern")
            if 1.5 < r < R_IN - 0.5 and (x + z) % 3 == 0:
                out.set(x, g0 + 1, z, "flowering_azalea_leaves[persistent=true]")
            for y in range(g0 + 2, g0 + climb + 2):
                out.set(x, y, z, "air")
            continue
        ang = math.atan2(z - cz, x - cx)
        f = ((ang - a0) / (2 * math.pi)) % 1.0  # 0 at the stand side
        for y in range(g0 + 1, g0 + climb + 2):
            out.set(x, y, z, "air")
        k = 0
        while True:
            h2 = round(2 * PER * (k + f)) - 2 * PER * 0  # half-steps up from the ground
            hh = h2 // 2
            if hh > climb:
                break
            if hh >= 1:
                y = g0 + hh
                inner = r < R_IN + 0.8
                out.set(x, y, z, "smooth_stone")
                if h2 % 2:
                    out.set(x, y + 1, z, "smooth_stone_slab[type=bottom]")
                if inner:
                    out.set(x, y + 1 + (h2 % 2), z, "smooth_quartz_slab[type=bottom]")
                if (x * 3 + z * 7) % 17 == 0 and not inner:
                    out.set(x, y - 1, z, "sea_lantern")
            k += 1
    # the bridge onto the concourse: 3 wide, from the drum edge to the stand
    top = g0 + climb
    dx, dz = tx - cx, tz - cz
    Ld = math.hypot(dx, dz) or 1
    dx, dz = dx / Ld, dz / Ld
    px, pz = -dz, dx
    t = R - 2
    while t < Ld + 2:
        for s in (-1.5, -0.5, 0.5, 1.5):
            x, z = round(cx + dx * t + px * s), round(cz + dz * t + pz * s)
            rail = abs(s) > 1
            if (x, z) in stand.cells:
                if not rail:
                    for y in range(top + 1, top + 4):
                        out.set(x, y, z, "air")  # through the stand's back wall
                continue
            if math.hypot(x - cx, z - cz) < R - 1 and t < R:
                continue
            out.set(x, top, z, "smooth_quartz")
            out.set(x, top - 1, z, "white_concrete")
            out.set(x, top + 1, z, "glass" if rail else "air")
            out.set(x, top + 2, z, "air" if not rail else "air")
        t += 0.5
    return out


def team_lusail(b, rng):
    """A paddock team building (photos: white L-shaped units round planted roof courts):
    white render, two 4 m storeys; along it one part per team, each with its colours in
    the piers and the glass band and its own green roof court; planting at the foot of
    every wall, a lamp at the doors."""
    teams = b.teams
    n = len(teams)
    us = [b.uv(*c)[0] for c in b.cells]
    umin, umax = min(us), max(us)
    parts = []
    for name, wall, pier, glass in teams:
        parts.append(modern(b, random.Random(b.id), storeys=2, wall="white_concrete", pier=pier, accent=glass))
    out = parts[0]
    for k in range(1, n):
        lo = umin + (umax - umin) * k / n
        hi = umin + (umax - umin) * (k + 1) / n
        for (x, y, z), blk in parts[k].blocks.items():
            if lo <= b.uv(x, z)[0] <= hi + 0.5:
                out.blocks[x, y, z] = blk
    # green courts on the roof, one per team, a white party wall between
    deck = {}
    for (x, z), (y0, _) in out.cols.items():
        deck[x, z] = y0 + 8
    bnd = boundary(b.cells)
    for k in range(n):
        lo = umin + (umax - umin) * k / n
        hi = umin + (umax - umin) * (k + 1) / n
        cells = {c for c in b.cells if lo + 1.5 <= b.uv(*c)[0] <= hi - 1.5}
        if cells:
            roof_garden(out, cells, {c: deck[c] for c in cells}, rng, margin=2)
        for c in b.cells:
            if abs(b.uv(*c)[0] - lo) < 0.5 and k:
                out.set(c[0], deck[c] + 1, c[1], "smooth_quartz_slab[type=bottom]")
    foot_planting(out, b, rng, every=4)
    return out


def dome_lusail(b, rng):
    """The lattice dome inside turn 1 (photos: a white diagrid over glass, ~55 m across):
    a glass drum 5 high on white piers, then a low dome rising ~14, its skin glass
    crossed by a white diagonal lattice 6 apart, lit from inside."""
    out = Out()
    cells = b.cells
    bnd = boundary(cells)
    d = distance_from(cells, set(bnd))
    R = max(d.values()) or 1
    y0 = mode([ground(*c) for c in cells])
    H = round(P.blocks(5))
    rise = P.blocks(14)
    tops = {}
    for (x, z) in cells:
        dd = d.get((x, z), 0.0)
        q = 1 - dd / R  # 1 at the rim
        tops[x, z] = y0 + H + round(rise * math.sqrt(max(0.0, 1 - q * q)))
        out.col(x, z, y0, "smooth_stone")
        out.set(x, y0, z, "smooth_quartz" if (x + z) % 2 else "smooth_stone")
        edge = (x, z) in bnd
        for y in range(y0 + 1, tops[x, z]):
            if edge and y <= y0 + H:
                blk = "white_concrete" if (x + 2 * z) % 6 == 0 or y == y0 + H else "glass"
            else:
                blk = "air"
            out.set(x, y, z, blk)
    membrane(out, tops, fabric="glass", edge="white_concrete")
    for (x, z), t in tops.items():
        if (x + z) % 6 == 0 or (x - z) % 6 == 0:
            lo = min([tops.get((x + a, z + c), t) for a, c in N4] + [t])
            for y in range(min(lo + 1, t), t + 1):
                out.set(x, y, z, "white_concrete")
        if (x * 5 + z * 3) % 41 == 0 and d.get((x, z), 0) > 3:
            out.set(x, y0 + 1, z, "sea_lantern")
    # a door on the side nearest a road
    rp, _ = P.nearest(ROAD, *b.centre)
    if rp:
        door = min(bnd, key=lambda c: (c[0] - rp[0]) ** 2 + (c[1] - rp[1]) ** 2)
        for dx in (-1, 0, 1):
            for dz in (-1, 0, 1):
                q = (door[0] + dx, door[1] + dz)
                if q in bnd:
                    for y in (y0 + 1, y0 + 2, y0 + 3):
                        out.set(q[0], y, q[1], "air")
    foot_planting(out, b, rng, every=3)
    return out


def rotunda(b, rng):
    """The white ring beside the dome (photos: a white disc ~32 m across with a dark
    oculus ~10 m; not on the map, purpose guessed): a ring canopy 6 up on two rings of
    white columns, lit underneath, over a pale plaza; open to the sky in the middle."""
    out = Out()
    cx, cz = b.circle
    R_OUT, R_IN = P.blocks(P.ROTUNDA_R[0]), P.blocks(P.ROTUNDA_R[1])
    y0 = mode([ground(*c) for c in b.cells])
    H = round(P.blocks(6))
    for (x, z) in b.cells:
        r = math.hypot(x - cx, z - cz)
        ang = math.degrees(math.atan2(z - cz, x - cx)) % 360
        out.col(x, z, y0, "stone")
        out.set(x, y0, z, "smooth_stone" if r < R_IN else "smooth_quartz" if int(r) % 3 else "smooth_sandstone")
        col = (abs(r - (R_OUT - 2)) < 0.5 and int(ang) % 30 < 4) or (abs(r - (R_IN + 1)) < 0.5 and int(ang) % 45 < 6)
        for y in range(y0 + 1, y0 + H):
            out.set(x, y, z, "white_concrete" if col and r >= R_IN else "air")
        if r >= R_IN:
            out.set(x, y0 + H, z, "sea_lantern" if (int(r) == int(R_IN + 3) and int(ang) % 20 < 3) else "white_concrete")
            if r >= R_OUT - 1 or r < R_IN + 1:
                out.set(x, y0 + H + 1, z, "smooth_quartz_slab[type=bottom]")
        else:
            out.set(x, y0, z, "moss_block" if r > 2 else "sea_lantern")
            if 2 < r < R_IN - 1 and (x + z) % 2 == 0:
                out.set(x, y0 + 1, z, "azalea_leaves[persistent=true]")
    return out


def arena(b, rng):
    """Lusail Sports Arena (15,300 seats): its west edge, all that is in the box. A white
    drum of tall fins with glass between, 14 high, under a curved silver roof rising to
    ~30 over the full footprint (photos); the cut at the box edge closed by a plain wall."""
    out = Out()
    full = b.full
    fb = boundary(full)
    fd = distance_from(full, set(fb))
    R = max(fd.values()) or 1
    cells = b.cells
    bnd = boundary(cells)
    y0 = mode([ground(*c) for c in cells])
    H = round(P.blocks(14))
    rise = P.blocks(16)
    tops = {}
    for (x, z) in cells:
        dd = fd.get((x, z), 0.0)
        q = min(1.0, dd / (0.6 * R))
        tops[x, z] = y0 + H + round(rise * math.sin(q * math.pi / 2))
    for (x, z) in cells:
        out.col(x, z, y0, "smooth_stone")
        out.set(x, y0, z, "polished_andesite")
        real_edge = (x, z) in fb
        cut = (x, z) in bnd and not real_edge
        for y in range(y0 + 1, tops[x, z]):
            h = y - y0
            if real_edge and h <= H:
                blk = "white_concrete" if (x + z) % 4 == 0 or h in (1, H) else "light_blue_stained_glass" \
                    if h % 5 == 0 else "glass"
            elif cut:
                blk = "light_gray_concrete"
            else:
                blk = "air"
            out.set(x, y, z, blk)
    membrane(out, tops, fabric="light_gray_concrete", edge="white_concrete")
    for (x, z), t in tops.items():
        if (x - z) % 5 == 0:
            out.set(x, t, z, "iron_block")  # silver seams
        if (x, z) in fb and (x + z) % 4 == 2:
            out.set(x, y0 + H, z, "sea_lantern")
    foot_planting(out, b, rng, every=3, sides=None)
    return out


def media_lusail(b, rng):
    """The big pale block south of the paddock: three storeys, rows of plant on the roof."""
    out = modern(b, rng, storeys=3, wall="white_concrete", pier="smooth_quartz", accent="light_blue_stained_glass")
    bnd = boundary(b.cells)
    for (x, z), (y0, _) in out.cols.items():
        if (x, z) not in bnd and z % 4 == 0 and x % 6 not in (0, 1):
            out.set(x, y0 + 13, z, "light_gray_concrete")
            out.set(x, y0 + 14, z, "iron_trapdoor[facing=north,half=bottom,open=false]")
    foot_planting(out, b, rng)
    return out


def green_roof(b, rng, storeys=2):
    out = modern(b, rng, storeys=storeys, wall="white_concrete", pier="smooth_quartz", accent="glass")
    deck = {c: y0 + storeys * 4 for c, (y0, _) in out.cols.items()}
    roof_garden(out, set(b.cells), deck, rng, margin=2)
    foot_planting(out, b, rng)
    return out



# -- Yas Marina (zonex) ----------------------------------------------------------------------
#
# The look: a white-and-glass race resort under one great red roof; pale masses, crisp
# white edges, light from within. Mass white concrete and quartz; edge smooth quartz one
# block proud; two accents only: the W's lit grid shell, and Ferrari World's red.
# Focal point: the W Hotel over the lap. Everything else is low and white round it, and
# the yachts in the marina give it scale.

def lift(metres):
    return round(P.blocks(metres))


def noise(x, z, s=23.0):
    """Smooth 0..1 noise for wobbling band edges (zonex-surfaces), never per-block random."""
    return (math.sin(x / s * 1.7 + z / s * 0.6) + math.sin(z / s * 1.3 - x / s * 0.9 + 1.1)
            + 0.5 * math.sin((x + z) / s * 3.1 + 0.4)) / 5 + 0.5


def dilate(cells, r):
    out = set(cells)
    ri = math.ceil(r)
    for (x, z) in cells:
        for dx in range(-ri, ri + 1):
            for dz in range(-ri, ri + 1):
                if dx * dx + dz * dz <= r * r:
                    out.add((x + dx, z + dz))
    return out


def sheet(out, tops, block_at, floor=None):
    """A one-block surface at tops[c], filled down to one above the lowest neighbour so a
    slope never shows a hole; floor(c) stops it (edges hang down to it)."""
    for (x, z), y in tops.items():
        lo = y
        for dx, dz in N4:
            t = tops.get((x + dx, z + dz))
            if t is None:
                lo = min(lo, y - 1)
            elif t + 1 < lo:
                lo = t + 1
        if floor is not None:
            lo = max(lo, floor((x, z)))
        for yy in range(lo, y + 1):
            out.set(x, yy, z, block_at(x, yy, z, yy == y))




# == Shanghai (zonex) ===========================================================================
#
# The look: a white lotus temple for racing - long pale masses with crisp smooth-quartz
# edges and lit glass, two great curved white wings lifted over the straight on a glass
# drum and a red drum, red the only accent.
#   mass    white concrete, calcite (smooth stone, polished diorite as texture)
#   edge    smooth quartz, one block proud (slabs on top edges)
#   accent  red: the drums under the wings and a red line along each wing's floor edge
# Focal point: the two wings, mirror images about stand A's middle, the stand roof hung
# between them. Everything else is low and pale; the paddock's glass pavilions on the
# lake and the little hill stands give the wings their scale.

WHITE_BANDS = ["smooth_quartz", "calcite", "white_concrete", "polished_diorite"]  # light to dark (working order)
GLASS = "glass"
TINT = "light_gray_stained_glass"
LIGHT = "sea_lantern"


def band(t, x, z, s=17.0, blocks=WHITE_BANDS):
    """A light-to-dark gradient by t (0 light .. 1 dark), band edges wobbled by smooth noise."""
    t = t + (noise(x, z, s) - 0.5) * 0.35
    return blocks[max(0, min(len(blocks) - 1, int(t * len(blocks))))]


def red_at(k, top, x, z):
    """The red drums: dark at the foot, bright above (zonex: accent darkest at the foot)."""
    t = k / max(1, top) + (noise(x, z + k, 7.0) - 0.5) * 0.15
    if t < 0.06:
        return "nether_bricks"
    if t < 0.16:
        return "red_nether_bricks"
    if t < 0.42:
        return "red_terracotta"
    return "red_concrete"


def frame_of(cells):
    """(centre, long axis, across axis) of a set of cells, by their spread."""
    xs = [c[0] for c in cells]
    zs = [c[1] for c in cells]
    n = len(cells)
    mx, mz = sum(xs) / n, sum(zs) / n
    sxx = sum((x - mx) ** 2 for x in xs) / n
    szz = sum((z - mz) ** 2 for z in zs) / n
    sxz = sum((x - mx) * (z - mz) for x, z in cells) / n
    ang = 0.5 * math.atan2(2 * sxz, sxx - szz)
    ax, az = math.cos(ang), math.sin(ang)
    return (mx, mz), (ax, az), (-az, ax)


def drum(out, cells, y0, top, kind, rng, open_dir=None):
    """A round tower: the glass drum (glass curtain, white floor bands every 4 m, a dark foot)
    or the red drum (red rising from a dark foot, slot windows lit warm from inside)."""
    if not cells:
        return
    bnd = boundary(cells)
    cx = sum(c[0] for c in cells) / len(cells)
    cz = sum(c[1] for c in cells) / len(cells)
    storey = lift(4.25)
    h = top - y0
    for (x, z) in cells:
        out.col(x, z, y0, "polished_andesite" if (x, z) in bnd else "stone")
        out.set(x, y0, z, "polished_andesite" if (x, z) in bnd else "polished_diorite")
        a = math.atan2(z - cz, x - cx)
        slot = int(round((a + math.pi) / (2 * math.pi) * 36)) % 3 == 0
        for k in range(1, h):
            y = y0 + k
            if (x, z) in bnd:
                if kind == "glass":
                    if k == 1:
                        blk = "polished_andesite"
                    elif k == 2:
                        blk = "light_gray_concrete"
                    elif k % storey == 0:
                        blk = "white_concrete"
                    elif slot:
                        blk = "smooth_quartz"
                    else:
                        blk = GLASS
                    if open_dir and k <= 3 and k >= 1:
                        nx, nz = bnd[x, z]
                        if nx * open_dir[0] + nz * open_dir[1] > 0.6 and not slot:
                            blk = "air"  # the doors on the paddock side
                else:
                    blk = red_at(k, h, x, z)
                    if slot and 3 <= k < h - 2 and k % storey in (1, 2):
                        blk = "red_stained_glass"
                out.set(x, y, z, blk)
            else:
                if k % storey == 0 and kind == "glass":
                    lamp = (x * 5 + z * 3) % 13 == 0
                    out.set(x, y, z, LIGHT if lamp else "smooth_stone")
                elif kind == "red":
                    near = any((x + dx, z + dz) in bnd for dx, dz in N4)
                    out.set(x, y, z, "ochre_froglight" if near and k % storey in (1, 2) and k >= 3 else "air")
                else:
                    out.set(x, y, z, "air")
        out.set(x, top, z, "smooth_quartz" if (x, z) in bnd else "white_concrete")
        if (x, z) in bnd:
            out.set(x, top + 1, z, "smooth_quartz_slab[type=bottom]")


def wing(b, rng):
    """One of the two wing bridges: a glass hall lifted 24.5 m over the pit building, the pit
    lane and the straight, from the glass drum on the pit side to the red drum behind stand A,
    under a white leaf-shaped roof that curves across (29.75 to 35 m, OSM roof:shape round)
    and overhangs the hall, its tips drawn out to points. The deck is deep over the drums and
    thinner at mid-span (zonex's bridge), a red line along its edge, lights under the eaves."""
    out = Out()
    span = b.span
    (cx, cz), (ax, az), (nx, nz) = frame_of(span)

    def uv(x, z):
        dx, dz = x - cx, z - cz
        return dx * ax + dz * az, dx * nx + dz * nz
    base_cells = b.glass or b.red or span
    y0 = mode([ground(*c) for c in base_cells])
    fb = y0 + lift(24.5)       # the hall's floor
    ct = y0 + lift(29.75)      # its ceiling and the roof's eaves
    crest = y0 + lift(35.0)
    us = [uv(*c)[0] for c in span]
    umin, umax = min(us), max(us)
    U = (umax - umin) / 2
    um = (umax + umin) / 2
    # half-width of the hall at each u (the strip's own width), for the roof's curve
    vr = {}
    for c in span:
        u, v = uv(*c)
        k = round(u)
        lo, hi = vr.get(k, (1e9, -1e9))
        vr[k] = (min(lo, v), max(hi, v))
    bnd = boundary(span)
    # the drums: the glass one opens toward the paddock (away from the track)
    lapc, _ = P.nearest(P.LAP_CELLS, cx, cz)
    gx = sum(c[0] for c in b.glass) / len(b.glass) if b.glass else cx
    gz = sum(c[1] for c in b.glass) / len(b.glass) if b.glass else cz
    od = (gx - lapc[0], gz - lapc[1])
    L = math.hypot(*od) or 1
    drum(out, b.glass, y0, ct, "glass", rng, open_dir=(od[0] / L, od[1] / L))
    drum(out, b.red, y0, ct, "red", rng)
    supports = b.glass | b.red
    # the hall
    lowest = {}
    for (x, z) in span:
        u, v = uv(x, z)
        t = abs(u - um) / max(1, U)              # 0 mid-span .. 1 at the drums
        deep = int(round(2.0 * t * t))           # deep at the ends, thin mid-span
        edge = (x, z) in bnd
        for k in range(deep + 1):
            y = fb - k
            out.set(x, y, z, ("red_terracotta" if k == 0 else "white_concrete") if edge else (
                "polished_diorite" if k == 0 and (round(u) % 6 == 0 or abs(v) < 1) else
                "smooth_stone" if k == 0 else "white_concrete"))
        if edge and deep:
            out.set(x, fb - deep, z, "smooth_quartz")
        lowest[x, z] = fb - deep
        for y in range(fb + 1, ct):
            if edge:
                mull = round(u) % 4 == 0 if abs(nx * bnd[x, z][0] + nz * bnd[x, z][1]) >= 0.5 else round(v) % 4 == 0
                blk = "smooth_quartz" if mull or y == fb + 1 else GLASS
                if y == fb + 1:
                    blk = "white_concrete"
                out.set(x, y, z, blk)
            else:
                out.set(x, y, z, "air")
        out.set(x, ct, z, LIGHT if (not edge and round(u) % 6 == 3 and round(v) % 6 == 3) else "white_concrete")
    # the roof, a wing in plan and in elevation: it overhangs the hall a little at mid-span and
    # flares toward the drums, runs out past each end of the hall to a point, and its eaves
    # curl up toward the tips while the crest sags a little at mid-span (33.5 to 35 m)
    TIP = P.blocks(12.0)
    end_lo, end_hi = vr[round(umin)], vr[round(umax)]

    def shape(u):
        """(mid v, half width, eave y, crest y) of the roof at u, or None past the tips."""
        if u < umin or u > umax:
            e = (umin - u) if u < umin else (u - umax)
            if e > TIP:
                return None
            lo, hi = end_lo if u < umin else end_hi
            half = ((hi - lo) / 2 + 6.0) * (1 - e / TIP) ** 0.9
            t = 1.0 + e / TIP
        else:
            lo, hi = vr.get(round(u), end_lo if u < um else end_hi)
            t = abs(u - um) / max(1, U)
            half = (hi - lo) / 2 + 1.5 + 4.5 * t * t
        tt = min(1.0, t)
        eave = ct + P.blocks(4.0) * tt * tt + (P.blocks(3.0) * (t - 1.0) if t > 1 else 0)
        top = y0 + P.blocks(35.0) - P.blocks(2.5) * (1 - tt * tt)
        eave = min(eave, y0 + P.blocks(34.0))  # the tips stop at the real 35 m
        return (lo + hi) / 2, half, eave, max(top, eave + 1)
    roof, tops, vnorm = set(), {}, {}
    k = umin - TIP
    while k <= umax + TIP:
        sh = shape(k)
        if sh:
            mid, half, eave, top = sh
            vv = mid - half
            while vv <= mid + half:
                x = round(cx + k * ax + vv * nx)
                z = round(cz + k * az + vv * nz)
                vn = min(1.0, abs(vv - mid) / max(0.5, half))
                y = eave + (top - eave) * math.sqrt(max(0.0, 1 - vn * vn))
                if (x, z) not in tops or y > tops[x, z]:
                    tops[x, z] = y
                    vnorm[x, z] = vn
                roof.add((x, z))
                vv += 0.5
        k += 0.5
    rb = boundary(roof)

    def roof_block(x, y, z, top):
        u, v = uv(x, z)
        if (x, z) in rb:
            return "smooth_quartz"
        if round(u) % 8 == 0 and top:
            return "smooth_quartz"                 # the ribs across the leaf
        return band(vnorm[x, z] * 0.9, x, z, 11.0)  # bright crest, darker toward the eaves
    itops = {c: int(math.floor(t)) for c, t in tops.items()}
    sheet(out, itops, roof_block, floor=lambda c: ct + 1 if c in span else -999)
    for (x, z), t in tops.items():
        y = itops[x, z]
        u, v = uv(x, z)
        if (x, z) in rb:
            out.set(x, y + 1, z, "smooth_quartz_slab[type=bottom]")      # the lip, one proud
            if (x + z) % 3 == 0:
                out.set(x, y - 1, z, LIGHT)                              # light under the eaves
        elif t - y >= 0.5 or round(u) % 8 == 0:
            out.set(x, y + 1, z, "smooth_quartz_slab[type=bottom]")      # half steps, ribs proud
    # struts: where the eaves lift off the hall, quartz posts on the hall's edge at every rib
    for (x, z) in bnd:
        u, _ = uv(x, z)
        if round(u) % 8 == 0 and (x, z) in itops:
            for y in range(ct + 1, itops[x, z]):
                out.set(x, y, z, "smooth_quartz")
    for c in roof:
        lowest[c] = min(lowest.get(c, 10 ** 6), itops[c] - 2)
    # the drums meet the hall: the drums' own roofs under the hall are its floor
    for (x, z) in supports:
        if (x, z) in span:
            for y in range(fb, ct + 1):
                if out.blocks.get((x, y, z)) in ("smooth_quartz_slab[type=bottom]",):
                    out.set(x, y, z, "air")
    # over the keep-out only the hall and roof stand, high up
    out.extra = {c: y for c, y in lowest.items() if c not in supports}
    return out


def raked(out, b, cells, front, y0of, h_front, h_back, depth_m, seat, alt_seat, rng, back_top=None):
    """Rows of seats rising away from `front` from h_front to h_back (metres over the floor),
    two blocks a row (a seat stair, a walkway); aisles every 14 in the alt seat; a parapet at
    the front; side walls stepping with the rows; the back wall up to back_top. Hollow under."""
    bnd = boundary(cells)
    depth = distance_from(cells, front)
    D = P.blocks(depth_m)
    rows = max(1, int(D // 2))
    rise = (P.blocks(h_back) - P.blocks(h_front)) / rows
    maxd = max(depth.values()) if depth else 0
    surf = {}
    for c in cells:
        r = min(rows, int(depth.get(c, 0) // 2))
        surf[c] = y0of(c) + lift(h_front) + int(round(r * rise))
    backs = {c for c in bnd if depth.get(c, 0) > maxd - 1.5}
    for (x, z) in cells:
        y0 = y0of((x, z))
        s = surf[x, z]
        d = depth.get((x, z), 0.0)
        edge = (x, z) in bnd
        out.col(x, z, y0, "light_gray_concrete" if edge else "stone")
        out.set(x, y0, z, "smooth_stone" if edge else "polished_andesite")
        u, _ = b.uv(x, z)
        aisle = round(u) % 14 in (0, 1)
        gx = depth.get((x + 1, z), d) - depth.get((x - 1, z), d)
        gz = depth.get((x, z + 1), d) - depth.get((x, z - 1), d)
        up = cardinal(gx, gz) if (gx or gz) else "south"
        if (x, z) in front:
            for y in range(y0 + 1, s + 1):
                out.set(x, y, z, "light_gray_concrete" if y < s else "smooth_quartz")
            out.set(x, s + 1, z, "white_concrete")
            out.set(x, s + 2, z, "smooth_quartz_slab[type=bottom]")
            continue
        if (x, z) in backs:
            continue  # the back wall is written by the caller
        # the seat surface and the block under it (no holes where rows step)
        nb = min([surf.get((x + dx, z + dz), s) for dx, dz in N4])
        for y in range(min(nb, s - 1), s):
            out.set(x, y, z, "light_gray_concrete")
        in_row = d - 2 * int(d // 2)
        if edge:
            for y in range(y0 + 1, s):  # the side wall closes the hollow under the rows
                out.set(x, y, z, "smooth_quartz" if round(u) % 8 == 0 else
                        band(1 - (y - y0) / max(1, s - y0), x, z + y, 9.0,
                             ["calcite", "white_concrete", "polished_diorite", "light_gray_concrete"]))
            out.set(x, s, z, "light_gray_concrete")
            out.set(x, s + 1, z, "smooth_quartz")
            out.set(x, s + 2, z, "smooth_quartz_slab[type=bottom]")
        elif in_row < 1.0:
            out.set(x, s, z, f"{alt_seat if aisle else seat}[facing={up},half=bottom]")
        else:
            out.set(x, s, z, "smooth_quartz" if aisle else "light_gray_concrete")
        for y in range(s + 1, s + 4):
            if out.blocks.get((x, y, z)) is None and not edge:
                out.set(x, y, z, "air")
    return surf, depth, backs


def facade(out, b, cells, y0of, top_of, rng, storey=5):
    """zonex's wall: smooth-quartz piers every 8, white floor bands, lit glass between, the
    panel a gradient from dark at the foot to light at the top, a quartz cap one proud."""
    for (x, z) in cells:
        y0 = y0of((x, z))
        top = top_of((x, z))
        u, _ = b.uv(x, z)
        t = round(u)
        h = top - y0
        for k in range(1, h + 1):
            if t % 8 == 0:
                blk = "smooth_quartz"
            elif k % storey == 0:
                blk = "white_concrete"
            elif k % storey in (2, 3) and k > 2 and k < h - 1:
                blk = TINT
            else:
                blk = band(1 - k / max(1, h), x, z + k, 9.0,
                           ["calcite", "white_concrete", "polished_diorite", "light_gray_concrete"])
            out.set(x, y0 + k, z, blk)
        out.set(x, top + 1, z, "smooth_quartz_slab[type=bottom]")


def main_stand_a(b, rng):
    """Section A: the seat block rising from 3 m at the track to 24.5 m at the back (OSM
    skillion), a long lit facade behind, and the roof hung between the two wings - lifted
    clear of the seats (an open band of sky between them), 29.75 m at the back to 35 m at the
    front, white with round skylights (photos) and a lit quartz edge toward the track."""
    out = Out()
    body = P.cells_of(P.STAND_BODY) - P.keepout()
    bnd = boundary(body)
    (tx, tz), _ = P.nearest(P.LAP_CELLS, *b.centre)
    fx, fz = tx - b.centre[0], tz - b.centre[1]
    L = math.hypot(fx, fz) or 1
    fx, fz = fx / L, fz / L
    b.front = (fx, fz)
    front = {c for c, (nx, nz) in bnd.items() if (nx * fx + nz * fz) / (math.hypot(nx, nz) or 1) > 0.5}
    y0 = mode([ground(*c) for c in body])
    y0of = lambda c: y0  # noqa: E731  the delta is flat: one floor for the stand
    surf, depth, backs = raked(out, b, body, front, y0of, 3.0, 24.5, 36.0,
                               "polished_andesite_stairs", "smooth_quartz_stairs", rng)
    top = y0 + lift(24.5)
    facade(out, b, backs, y0of, lambda c: top, rng)
    # light inside the hollow under the seats, seen through the facade glass
    for (x, z) in backs:
        nx, nz = bnd[x, z]
        ix, iz = x - (1 if nx > 0 else -1 if nx < 0 else 0), z - (1 if nz > 0 else -1 if nz < 0 else 0)
        if (ix, iz) in body and (ix, iz) not in bnd and round(b.uv(x, z)[0]) % 4 == 2:
            for k in range(3, lift(24.5) - 1, 5):
                out.set(ix, y0 + k, iz, LIGHT)
    # the roof
    roof = P.cells_of(P.STAND_ROOF)
    rb = boundary(roof)
    rdepth = distance_from(roof, {c for c, (gx, gz) in rb.items() if gx * fx + gz * fz > 0.5})
    rD = max(rdepth.values()) if rdepth else 1
    holes = set()
    for (x, z) in roof:  # round skylights scattered over it (photos: ~20 dots per 130 m)
        if (x * 92821 + z * 68917) % 97 == 0 and 4 < rdepth.get((x, z), 0) < rD - 4:
            r = 1.0 + ((x * 31 + z * 17) % 3) * 0.6
            for dx in range(-2, 3):
                for dz in range(-2, 3):
                    if dx * dx + dz * dz <= r * r:
                        holes.add((x + dx, z + dz))
    lo = {}
    for (x, z) in roof:
        d = rdepth.get((x, z), 0)
        hm = 35.0 - 5.25 * min(1.0, d / rD)     # high at the front, falling to the back
        yf = y0 + P.blocks(hm)
        y = int(math.floor(yf))
        edge = (x, z) in rb
        if edge:
            blk = "smooth_quartz"
        elif (x, z) in holes:
            blk = "gray_stained_glass"
        else:
            blk = band(d / rD, x, z, 21.0, ["smooth_quartz", "calcite", "white_concrete"])
        out.set(x, y, z, blk)
        out.set(x, y - 1, z, "white_concrete" if edge else "air")
        if yf - y >= 0.5 or edge:
            out.set(x, y + 1, z, "smooth_quartz_slab[type=bottom]")
        if edge and d < 1.5 and (x + z) % 3 == 0:
            out.set(x, y - 1, z, LIGHT)                       # the lit front edge
        elif not edge and (x * 7 + z * 11) % 41 == 0:
            out.set(x, y - 1, z, LIGHT)                       # lights under it
        lo[x, z] = y - 1
    # where the roof overhangs the keep-out it stays high
    out.extra = {c: y for c, y in lo.items() if c not in body}
    foot_planting(out, _sub(b, body), rng, every=4, sides=[(-fx, -fz)])
    return out


def pit_shanghai(b, rng):
    """The pit building: Bahrain's section at two levels (garages, then hospitality behind a
    glazed terrace), 12 m with a light grey roof (OSM #CCCCCC), the podium over the pit lane,
    and the six glass boxes rising to 16 m along it (OSM parts), lit from within."""
    out = pit(b, rng, [P.PIT_CELLS], levels=2, podium=True)
    floor = {}
    for (x, y, z), blk in out.blocks.items():
        if (x, z) in b.cells and blk != "air":
            floor[x, z] = min(floor.get((x, z), 10 ** 6), y)
    bnd = boundary(b.cells)
    for (x, z), y0 in floor.items():  # the roof deck: light grey, a quartz edge
        if (x, z) not in bnd:
            out.set(x, y0 + 11, z, "light_gray_concrete" if (x * 3 + z) % 23 else LIGHT)
    for cells in b.glass:
        if not cells:
            continue
        gb = boundary(cells)
        for (x, z) in cells:
            y0 = floor.get((x, z))
            if y0 is None:
                continue
            for k in range(12, lift(16)):
                if (x, z) in gb:
                    blk = "smooth_quartz" if (x, z) in corners(cells, gb) or k == 12 else GLASS
                else:
                    blk = LIGHT if k == 12 and (x + 2 * z) % 7 == 0 else "air"
                out.set(x, y0 + k, z, blk)
            out.set(x, y0 + lift(16), z, "smooth_quartz" if (x, z) in gb else "white_concrete")
            if (x, z) in gb:
                out.set(x, y0 + lift(16) + 1, z, "smooth_quartz_slab[type=bottom]")
    return out


def hk_stand(b, rng):
    """The H and K stands by the turn 14 hairpin: seats rising from 3.5 m to 13 m (OSM
    skillion), a white back wall with lit glass, the twelve stair blocks behind H (8 m), a row
    of masts with cone tops (29 and 33 m) and the white sails between them at 19 and 23.5 m,
    staggered as in the map, lit underneath."""
    out = Out()
    seats = b.seats or b.cells
    bnd = boundary(seats)
    (tx, tz), _ = P.nearest(P.LAP_CELLS, *b.centre)
    ax, az = b.axis
    nx, nz = -az, ax
    if nx * (tx - b.centre[0]) + nz * (tz - b.centre[1]) < 0:
        nx, nz = -nx, -nz
    b.front = (nx, nz)
    front = {c for c, (gx, gz) in bnd.items() if (gx * nx + gz * nz) / (math.hypot(gx, gz) or 1) > 0.5}
    floors = segment_floors(b, 24, pick=mode, cells=seats)
    y0of = lambda c: floors.get(c, floors[min(floors, key=lambda q: (q[0] - c[0]) ** 2 + (q[1] - c[1]) ** 2)])  # noqa
    vs = [(c[0] - b.centre[0]) * nx + (c[1] - b.centre[1]) * nz for c in seats]
    depth_m = (max(vs) - min(vs)) * P.SCALE
    surf, depth, backs = raked(out, b, seats, front, y0of, 3.5, 13.0, depth_m,
                               "polished_andesite_stairs", "smooth_quartz_stairs", rng)
    facade(out, b, backs, y0of, lambda c: y0of(c) + lift(13.0), rng, storey=4)
    # the concourse round the seats: paved
    for (x, z) in b.cells - seats:
        g = ground(x, z)
        out.col(x, z, g, "stone")
        out.set(x, g, z, "smooth_stone" if (x + z) % 5 else "polished_andesite")
        out.set(x, g + 1, z, "air")
        out.set(x, g + 2, z, "air")
    # stair blocks (H1..H12): white boxes, a quartz edge, a lit glass slot
    for cells in b.blocks8:
        if not cells:
            continue
        gb = boundary(cells)
        cor = corners(cells, gb)
        g = mode([ground(*c) for c in cells])
        for (x, z) in cells:
            out.col(x, z, g, "stone")
            out.set(x, g, z, "smooth_stone")
            for k in range(1, lift(8)):
                if (x, z) in gb:
                    blk = "smooth_quartz" if (x, z) in cor else (
                        TINT if 2 <= k <= lift(8) - 3 and (x + z) % 3 == 0 else "white_concrete")
                else:
                    blk = LIGHT if k == lift(8) - 1 and (x + z) % 5 == 0 else "air"
                out.set(x, g + k, z, blk)
            out.set(x, g + lift(8), z, "smooth_quartz" if (x, z) in gb else "white_concrete")
            if (x, z) in gb:
                out.set(x, g + lift(8) + 1, z, "smooth_quartz_slab[type=bottom]")
            if (x, z) in gb and gb[x, z][0] * nx + gb[x, z][1] * nz < -0.5 and (x, z) not in cor:
                for k in (1, 2):
                    out.set(x, g + k, z, "air")  # the way in from behind
    # masts: 3 m white shafts, a cone at the top
    for cells, hm in b.masts:
        if not cells:
            continue
        mx = round(sum(c[0] for c in cells) / len(cells))
        mz = round(sum(c[1] for c in cells) / len(cells))
        g = ground(mx, mz)
        topy = g + lift(hm)
        for (x, z) in cells:
            out.col(x, z, g, "stone")
            for y in range(g, topy - 4):
                out.set(x, y, z, "polished_diorite" if y - g < 2 else "white_concrete")
            out.set(x, topy - 4, z, "smooth_quartz")
        for y in range(topy - 3, topy):
            out.set(mx, y, mz, "smooth_quartz")
        out.set(mx, topy, mz, "end_rod[facing=up]")
    # the round roofs on the masts (OSM: a disc per mast, 19 and 23.5 m alternately), each a
    # lotus leaf: a shallow white dish, its quartz rim turned up, lit underneath
    for cells, hm in b.sails:
        if not cells:
            continue
        sb = boundary(cells)
        sd = distance_from(cells, set(sb))
        smax = max(sd.values()) or 1
        g = mode([ground(*c) for c in cells])
        top = g + lift(hm)
        for (x, z) in cells:
            r = sd.get((x, z), 0) / smax          # 0 at the rim .. 1 at the mast
            y = top - 1 + (2 if r < 0.12 else 1 if r < 0.45 else 0)
            if (x, z) in sb:
                out.set(x, y, z, "white_concrete")
                out.set(x, y + 1, z, "smooth_quartz_slab[type=bottom]")
                if (x + z) % 4 == 0:
                    out.set(x, y - 1, z, LIGHT)
            else:
                out.set(x, y, z, "white_wool")
        out.extra.update({c: top - 3 for c in cells})
    return out


def pavilion(b, rng):
    """A paddock team pavilion on the lake (photos: square white roofs in the water garden):
    a glass box on a stone plinth, 5.5 m, white mullions, a flat roof in the map's grey-blue
    (#B1B7CB, clay) behind a quartz rim that overhangs one, a lit skylight in the middle.
    Over water the floor stands one above it on piers."""
    out = Out()
    cells = b.cells
    bnd = boundary(cells)
    cor = corners(cells, bnd)
    gs = {c: ground(*c) for c in cells}
    wet = {c for c in cells if P.column_top(*c)[1]}
    y0 = mode(list(gs.values())) + (1 if len(wet) > len(cells) / 2 else 0)
    sd = distance_from(cells, set(bnd))
    top = y0 + lift(5.5) - 1
    for (x, z) in cells:
        edge = (x, z) in bnd
        pier = edge and ((x, z) in cor or (x + z) % 6 == 0)
        if (x, z) not in wet or pier:
            out.col(x, z, y0, "stone_bricks" if edge else "stone")
        out.set(x, y0, z, "smooth_stone" if edge else "polished_diorite")
        for y in range(y0 + 1, top):
            if edge:
                blk = "smooth_quartz" if (x, z) in cor or round(b.uv(x, z)[0] + b.uv(x, z)[1]) % 5 == 0 else GLASS
            else:
                blk = "air"
            out.set(x, y, z, blk)
        d = sd.get((x, z), 0)
        out.set(x, top, z, "smooth_quartz" if edge else ("glass" if d >= 4 and d < 6 else
                                                         LIGHT if d >= 6 else "clay"))
    # the eave: one out all round, a quartz slab
    for (x, z), (gx, gz) in bnd.items():
        ox = 1 if gx > 0 else -1 if gx < 0 else 0
        oz = 1 if gz > 0 else -1 if gz < 0 else 0
        for c in ((x + ox, z), (x, z + oz), (x + ox, z + oz)):
            if c not in cells:
                out.set(c[0], top, c[1], "smooth_quartz_slab[type=top]")
    # doors: two cells open on the longest side facing the nearest footbridge or path
    side = [c for c in bnd if c not in cor]
    if side:
        door = min(side, key=lambda c: (c[0] - b.centre[0]) ** 2 + (c[1] - b.bbox[1]) ** 2)
        for y in (y0 + 1, y0 + 2):
            out.set(door[0], y, door[1], "air")
    return out


def footbridge(b, rng):
    """A paddock footbridge: a 3 m quartz deck with low diorite rails, rising one in the
    middle (zonex: a slight arch), landing level at both ends."""
    out = Out()
    line = b.line
    n = len(line)
    gys = [ground(*c) for c in line]
    base = max(gys[0], gys[-1]) + 1 if n else 64
    base = max(base, max(gys) + 1)
    half = P.blocks(1.5)
    for i, (x, z) in enumerate(line):
        t = i / max(1, n - 1)
        arch = 1 if 0.3 < t < 0.7 else 0
        y = base + arch
        a = line[max(0, i - 2)]
        c = line[min(n - 1, i + 2)]
        dx, dz = c[0] - a[0], c[1] - a[1]
        L = math.hypot(dx, dz) or 1
        px, pz = -dz / L, dx / L
        for s in range(-math.ceil(half), math.ceil(half) + 1):
            if abs(s) > half + 0.01:
                continue
            q = (round(x + px * s), round(z + pz * s))
            if q in out.cols:
                continue
            rail = abs(s) >= half - 0.5
            out.set(q[0], y, q[1], "smooth_quartz" if rail else "smooth_quartz_slab[type=top]")
            if rail and 0 < i < n - 1:
                out.set(q[0], y + 1, q[1], "diorite_wall")
            for k in range(1, 4):
                if (q[0], y + k, q[1]) not in out.blocks:
                    out.set(q[0], y + k, q[1], "air")
    return out


SH_WALLS = ["white_concrete", "white_concrete", "light_gray_concrete", "calcite", "smooth_stone"]
SH_PIER = {"white_concrete": "smooth_quartz", "light_gray_concrete": "white_concrete", "calcite": "smooth_quartz",
           "smooth_stone": "polished_andesite"}


def sh_modern(b, rng, storeys=None, storey=4):
    wall = rng.choice(SH_WALLS)
    return modern(b, rng, storeys=storeys, storey=storey, wall=wall, pier=SH_PIER.get(wall, "smooth_quartz"),
                  accent=rng.choice(["light_blue_stained_glass", "glass", TINT]), roofdeck="light_gray_concrete")


P.OPEN_SEATS = "polished_andesite_stairs"




# == Miami International Autodrome (zonex) =======================================================
#
# The look: a white canopy floating on four tall white masts over a deep bowl of aqua seats,
# its grey concrete mass ringed by clean quartz edges and lit from within, orange the one
# hot accent.
#   mass    grey concrete, darkest at the foot (gray, light grey; andesite and tuff flecks)
#   edge    smooth quartz, one block proud: the level lines, the piers, the canopy's rims, masts
#   accent  aqua seats (prismarine) and a thin orange line under each level line
# Focal point: the stadium, symmetric about its field's two axes (one quarter designed and
# mirrored: the masts, the entrances, the logos, the paddock's rows).

from bridge.f1_atlas import FONT as ATLAS_FONT

STEEL_GREYS = ["tuff", "gray_concrete", "gray_concrete", "light_gray_concrete", "light_gray_concrete",
               "polished_andesite"]   # dark at the foot to light at the top (working order)
CANOPY_WHITES = ["calcite", "white_concrete", "white_concrete", "white_terracotta"]   # light to warm (working)
AQUA_SEAT = "prismarine_brick_stairs"
AQUA_WALK = "prismarine_bricks"
ORANGE = "orange_terracotta"
QUARTZ = "smooth_quartz"
QSLAB = "smooth_quartz_slab[type=bottom]"
# the section (metres above the field), working values from the photos
WALL_M, LOWER_TOP_M, CLUB_TOP_M, UPPER_TOP_M, RIM_M = 2.5, 17.0, 24.0, 44.0, 46.0
CANOPY_OUT_M, CANOPY_IN_M = 48.0, 52.0
MAST_M, CABLE_M = 92.0, 84.0
MAST_UV = (96.0, 83.0)            # the masts, from the photos (parallax taken out)
OCULUS = (78.0, 60.0)             # the canopy's opening, half sizes along and across the field
SE_N = 4.0                        # the rounded rectangle's exponent
LEVEL_M = 9.0                     # the facade's storeys


def text_cells(text, cells, read_dir, up_dir, ku=1, kv=1):
    """{cell} of `cells` inside a letter: the text centred on the cells' extent, reading along
    read_dir with the tops toward up_dir; a font pixel ku blocks along, kv blocks up."""
    rx, rz = read_dir
    ux, uz = up_dir
    us = {c: c[0] * rx + c[1] * rz for c in cells}
    vs = {c: c[0] * ux + c[1] * uz for c in cells}
    u0, u1 = min(us.values()), max(us.values())
    v0, v1 = min(vs.values()), max(vs.values())
    n = len(text)
    width = (n * 6 - 1) * ku
    ustart = (u0 + u1) / 2 - width / 2
    vtop = (v0 + v1) / 2 + 3.5 * kv
    hit = set()
    for c in cells:
        pu = (us[c] - ustart) / ku
        pv = (vtop - vs[c]) / kv
        if pu < 0 or pv < 0:
            continue
        li, col = divmod(int(pu), 6)
        row = int(pv)
        if li >= n or col >= 5 or row >= 7:
            continue
        g = ATLAS_FONT.get(text[li])
        if g and g[row][col] == "#":
            hit.add(c)
    return hit


def se_norm(u, v, a, b, n=SE_N):
    return ((abs(u) / a) ** n + (abs(v) / b) ** n) ** (1 / n)


_SY = [None]


def stadium_y():
    """The stadium's floor: the commonest ground level on a ring just outside its outline."""
    if _SY[0] is None:
        cells = P.cells_of(P.STADIUM)
        ring = dilate(cells, 6) - dilate(cells, 3)
        keep = P.keepout()
        ys = [ground(*c) for k, c in enumerate(sorted(ring)) if k % 3 == 0 and c not in keep]
        _SY[0] = mode(ys) if ys else P.FRAME.y(1.0)
    return _SY[0]


def _with_floor(y0, fn, *a, **kw):
    """Run a kit generator with every floor at y0 (the paddock on the stadium's field)."""
    g = globals()
    saved = g["level_floor"], g["segment_floors"]
    g["level_floor"] = lambda cells: {c: y0 for c in cells}
    g["segment_floors"] = lambda b, length, pick=None, cells=None: {c: y0 for c in (cells or b.cells)}
    try:
        return fn(*a, **kw)
    finally:
        g["level_floor"], g["segment_floors"] = saved


def line3(out, p, q, blk, keep=None):
    """A straight line of blocks from p to q (x, y, z), every cell on it."""
    n = int(max(abs(q[i] - p[i]) for i in range(3))) + 1
    for k in range(n + 1):
        t = k / n
        c = tuple(round(p[i] + (q[i] - p[i]) * t) for i in range(3))
        if keep is None or (c[0], c[2]) in keep:
            out.set(*c, blk)


def stadium(b, rng):
    """Hard Rock Stadium, built as zonex would: the plan first (the outline from the map, the
    field its hole), then a section turned all round it by how far each column lies between
    the field (t 0) and the outer wall (t 1):
      t 0-.04    the field wall, 2.5 m, a quartz cap
      t .04-.40  the lower bowl, aqua seats rising to 17 m
      t .40-.47  the club level: a dark glass fascia lit from behind, an orange line under it
      t .47-.92  the upper bowl, to 44 m
      t .92-1    the top concourse and the outer wall, 46 m
    The outer wall is frame and panel: quartz level lines every 9 m and quartz piers every
    12 m, one block proud; the panels recessed, grey graded dark to light upward, a band of
    glass in each storey with lights behind it. Open gaps for entrances on the four axes.
    Over it floats the canopy (48 m at the rim, 52 at the oculus), white in bands, a fringe
    of translucent panels round the oculus, the Hard Rock logo painted on both long sides;
    four masts at the corners rise through it to 92 m with cables fanning down onto it."""
    out = Out()
    Y0 = stadium_y()
    cells = b.cells
    field = P.field_cells() & cells
    bowl = cells - field
    bnd = boundary(cells)
    keep = P.keepout()
    din = distance_from(bowl, {c for c in bowl if any((c[0] + dx, c[1] + dz) in field for dx, dz in N4)})
    dout = distance_from(bowl, {c for c in bowl if c in bnd})
    t_of = {}
    for c in bowl:
        a, o = din.get(c), dout.get(c)
        if a is None or o is None:
            continue
        t_of[c] = a / max(1e-6, a + o)
    A2, B2 = P.ST_HALF[0], P.ST_HALF[1] - 6.0   # the long sides bulge 6 m at their middles

    def H(t):
        if t < 0.04:
            return WALL_M
        if t < 0.40:
            return WALL_M + (t - 0.04) / 0.36 * (LOWER_TOP_M - WALL_M)
        if t < 0.47:
            return CLUB_TOP_M
        if t < 0.92:
            return CLUB_TOP_M + (t - 0.47) / 0.45 * (UPPER_TOP_M - CLUB_TOP_M)
        return UPPER_TOP_M

    surf = {c: Y0 + lift(H(t)) for c, t in t_of.items()}
    # -- the field: the paddock's deck and street on a striped lawn
    for (x, z) in field:
        u, v = P.st_uv(x, z)
        out.col(x, z, Y0, "stone")
        g = ground(x, z)
        for y in range(Y0 + 1, max(g, Y0) + 1):
            out.set(x, y, z, "air")
        out.set(x, Y0, z, "grass_block" if int((u + 200) // 9) % 2 else "moss_block")
    # -- the bowl
    rim = {c for c, t in t_of.items() if dout.get(c, 9) < 1.0}
    panel = {c for c, t in t_of.items() if 1.0 <= dout.get(c, 9) < 2.0}
    lit = {c for c, t in t_of.items() if 2.0 <= dout.get(c, 9) < 3.0}
    for c, t in t_of.items():
        x, z = c
        y = surf[c]
        out.col(x, z, Y0, "stone")
        out.set(x, Y0, z, "polished_andesite" if (x * 5 + z * 3) % 23 else "sea_lantern")  # the concourse floor
        g = ground(x, z)
        for yy in range(Y0 + 1, min(g, y - 2) + 1):     # the ground's bowl hump, if any, cleared
            out.set(x, yy, z, "air")
        if c in rim or c in panel or c in lit:
            continue
        # the seat surface and the block under it
        gx = din.get((x + 1, z), din[c]) - din.get((x - 1, z), din[c])
        gz = din.get((x, z + 1), din[c]) - din.get((x, z - 1), din[c])
        up = cardinal(gx, gz)
        u, v = P.st_uv(x, z)
        aisle = (round(u) % 16 in (0, 1)) if abs(v) > abs(u) * 0.8 else (round(v) % 16 in (0, 1))
        if t < 0.04:
            for yy in range(y - 2, y):
                out.set(x, yy, z, "gray_concrete")
            out.set(x, y, z, QUARTZ)
            out.set(x, y + 1, z, QSLAB if any((x + dx, z + dz) in field for dx, dz in N4) else "air")
            continue
        if 0.40 <= t < 0.47:
            ylo = Y0 + lift(LOWER_TOP_M)
            if t < 0.425:   # the club fascia: dark glass, lit from behind, quartz above, orange under
                for yy in range(ylo, y + 1):
                    k = yy - ylo
                    blk = ("light_gray_concrete" if k == 0 else ORANGE if k == 1 else QUARTZ if yy == y
                           else "gray_stained_glass")
                    out.set(x, yy, z, blk)
            elif t < 0.44:
                for yy in range(ylo, y):
                    out.set(x, yy, z, "sea_lantern" if (yy - ylo) in (3, 5) and (x + z) % 2 == 0 else "gray_concrete")
                out.set(x, y, z, "polished_andesite")
            else:
                out.set(x, y - 1, z, "gray_concrete")
                out.set(x, y, z, "polished_andesite")
            continue
        out.set(x, y - 1, z, "gray_concrete")
        row = int(din[c]) % 2 == 0
        if t >= 0.92:
            out.set(x, y, z, "polished_andesite")
        elif aisle:
            out.set(x, y, z, f"stone_brick_stairs[facing={up},half=bottom]" if row else "polished_andesite")
        elif row:
            out.set(x, y, z, f"{AQUA_SEAT}[facing={up},half=bottom]")
        else:
            out.set(x, y, z, "light_gray_concrete" if t < 0.40 else AQUA_WALK if (round(u) + round(v)) % 2 else
                    "light_gray_concrete")
        out.set(x, y + 1, z, "air")
        out.set(x, y + 2, z, "air")
    # -- the outer wall: frame (rim ring) and recessed panel (the next ring), lights behind
    top = Y0 + lift(RIM_M)
    storey = lift(LEVEL_M)
    ent = set()
    for c in rim | panel | lit:
        u, v = P.st_uv(*c)
        # entrances on the axes: 8 m wide, 7 m high
        if (abs(v) < 5 and abs(u) > A2 * 0.6) or (abs(u) < 5 and abs(v) > B2 * 0.6):
            ent.add(c)
    for c in rim | panel | lit:
        x, z = c
        u, v = P.st_uv(x, z)
        along = u if abs(v) / B2 > abs(u) / A2 else v      # the coordinate along this face
        pier = round(along) % lift(12.0) in (0, 1)
        for yy in range(Y0 + 1, top + 1):
            k = yy - Y0
            lvl = k % storey
            if c in ent and k <= lift(7.0):
                blk = "air"
                if k == lift(7.0):
                    blk = ORANGE
            elif c in rim:
                if lvl == 0 or yy == top:
                    blk = QUARTZ
                elif lvl == storey - 1:
                    blk = ORANGE                              # the accent line under each level
                elif pier:
                    blk = QUARTZ if round(along) % lift(12.0) == 0 else "calcite"
                elif k <= 2:
                    blk = "tuff" if noise(x, z, 5.0) > 0.62 else "gray_concrete"   # weathered foot
                else:
                    blk = "air"
            elif c in panel:
                if 2 <= lvl <= 5:
                    blk = "gray_stained_glass"
                else:
                    tt = k / max(1, top - Y0)
                    blk = band(tt, x, z + k, 11.0, STEEL_GREYS)
                    if tt > 0.12:
                        blk = band(1.0 - tt, x, z + k, 11.0, ["light_gray_concrete", "light_gray_concrete",
                                                              "gray_concrete", "tuff"])
            else:  # lit: the glow behind the glass, dark between
                blk = "sea_lantern" if 3 <= lvl <= 4 and round(along) % 3 == 0 else (
                    "gray_concrete" if lvl in (0, 1) else "air")
            out.set(x, yy, z, blk)
        if c in rim:
            out.set(x, top + 1, z, QSLAB)
    # -- the canopy
    canopy = {}
    for c in cells:
        u, v = P.st_uv(*c)
        nc = se_norm(u, v, *OCULUS)
        if nc < 1.0:
            continue
        no = se_norm(u, v, A2, B2)
        tc = min(1.0, (nc - 1) / max(1e-6, nc / max(no, 1e-6) - 1))
        canopy[c] = (Y0 + lift(CANOPY_OUT_M + (CANOPY_IN_M - CANOPY_OUT_M) * (1 - tc)), tc)
    cbnd = boundary(set(canopy))
    for (x, z), (y, tc) in canopy.items():
        edge = (x, z) in cbnd
        if edge:
            blk = QUARTZ
        elif tc < 0.07:
            blk = "white_stained_glass"                      # the translucent fringe
        else:
            blk = band(tc, x, z, 19.0, CANOPY_WHITES)
        out.set(x, y, z, blk)
        if edge:
            out.set(x, y + 1, z, QSLAB)
            out.set(x, y - 1, z, "light_gray_concrete")
        elif (x * 7 + z * 11) % 53 == 0:
            out.set(x, y - 1, z, "sea_lantern")              # lights under the canopy
        for yy in range(y + 1 + edge, y + 3):
            out.set(x, yy, z, "air")
    # struts: the canopy carried on quartz posts from the top of the outer wall, every 24 m
    for c in rim:
        u, v = P.st_uv(*c)
        along = u if abs(v) / B2 > abs(u) / A2 else v
        if round(along) % lift(24.0) == 0 and c in canopy:
            for yy in range(top + 1, canopy[c][0]):
                out.set(c[0], yy, c[1], QUARTZ)
    # the logo on both long sides: a gold ring, pale blue inside, HARD ROCK across in red
    ax, az = P.ST_AX
    for side in (1, -1):
        cu, cv = 0.0, side * (OCULUS[1] + B2) / 2
        R = lift(18.0)
        ring_cells = {c for c in canopy if math.hypot(P.st_uv(*c)[0] - cu, P.st_uv(*c)[1] - cv) <= R + 0.5}
        for c in ring_cells:
            u, v = P.st_uv(*c)
            r = math.hypot(u - cu, v - cv)
            out.set(c[0], canopy[c][0], c[1], "yellow_concrete" if r > R - 2 else "light_blue_concrete")
        band_cells = {c for c in canopy if abs(P.st_uv(*c)[1] - cv) <= lift(6.0) and abs(P.st_uv(*c)[0]) < lift(40)}
        # reads along +u seen from outside the long side (tops toward the outer wall)
        read = (ax * side, az * side)
        upd = (-az * side, ax * side)
        letters = text_cells("HARD ROCK", band_cells, read, upd, ku=1.15, kv=1.5)
        outline = dilate(letters, 1) & band_cells
        for c in outline - letters:
            out.set(c[0], canopy[c][0], c[1], "yellow_concrete")
        for c in letters:
            out.set(c[0], canopy[c][0], c[1], "red_concrete")
    # -- the four masts, mirrored about both axes
    mu, mv = MAST_UV
    for su in (1, -1):
        for sv in (1, -1):
            mx, mz = P.st_xz(su * mu, sv * mv)
            mx, mz = round(mx), round(mz)
            ytop = Y0 + lift(MAST_M)
            cy = canopy.get((mx, mz), (Y0 + lift(50.0), 0))[0]
            for yy in range(Y0 + 1, ytop + 1):
                h = yy - Y0
                r = 2 if h <= 4 else 1 if yy <= cy + lift(20) else 0
                for dx in range(-r, r + 1):
                    for dz in range(-r, r + 1):
                        if r == 2:
                            blk = "polished_blackstone" if noise(mx + dx, mz + dz + h, 3.0) > 0.35 else "tuff"
                            if h == 4:
                                blk = QUARTZ
                        elif r == 1:
                            blk = QUARTZ if (dx == 0 or dz == 0) else "calcite"
                        else:
                            blk = QUARTZ
                        out.set(mx + dx, yy, mz + dz, blk)
                        out.col(mx + dx, mz + dz, Y0, "stone")
            out.set(mx, ytop + 1, mz, "end_rod[facing=up]")
            # the collar where the mast passes the canopy: a quartz ring, glass inside
            for c in canopy:
                d = math.hypot(c[0] - mx, c[1] - mz)
                if 1.5 < d <= 6.5:
                    out.set(c[0], canopy[c][0], c[1], QUARTZ if d > 5.5 else "white_stained_glass")
            # cables fanning down onto the canopy
            yc = Y0 + lift(CABLE_M)
            for k in range(8):
                ang = 2 * math.pi * k / 8 + 0.2
                for rr in (lift(34.0), lift(22.0)):
                    px, pz = round(mx + rr * math.cos(ang)), round(mz + rr * math.sin(ang))
                    if (px, pz) in canopy:
                        line3(out, (mx, yc, mz), (px, canopy[(px, pz)][0] + 1, pz), "diorite_wall")
                        break
    out.extra = {}
    return out


TEAM_GLASS = ["orange_stained_glass", "cyan_stained_glass", "blue_stained_glass", "red_stained_glass",
              "light_blue_stained_glass", "white_stained_glass", "green_stained_glass", "gray_stained_glass",
              "black_stained_glass", "pink_stained_glass", "yellow_stained_glass", "light_gray_stained_glass"]
# working: each team's main colour (2026): McLaren papaya, Mercedes teal, Red Bull blue, Ferrari red,
# Williams light blue, Racing Bulls white, Aston Martin green, Haas grey, Audi black, Alpine pink,
# Cadillac yellow-gold (working), Formula 1's own unit grey


def unit(b, rng):
    """A team's hospitality unit on the field: two storeys of glass in the team's colour over a
    white base, quartz piers, a roof terrace edge; the floor at the stadium's field."""
    g = TEAM_GLASS[b.team % len(TEAM_GLASS)]
    out = _with_floor(stadium_y(), modern, b, rng, storeys=2, storey=4, wall="white_concrete",
                      pier="smooth_quartz", glass=g, accent=g, roofdeck="light_gray_concrete")
    # a lamp on the street at each unit's middle, the street paved
    sx, sz = b.street
    out.on_ground[(round(sx), round(sz))] = ["polished_andesite_wall", "polished_andesite_wall",
                                              "polished_andesite_wall", "lantern[hanging=false]"]
    return out


def miami_pit(b, rng):
    """The pit building (Paddock/Garage): garages on the pit lane and the Paddock Club above,
    race control at the turn 1 end, the podium over the pit lane; a pale roof."""
    out = pit(b, rng, [P.PIT_CELLS], levels=2, podium=True)
    return out


def tennis_stand(b, rng, seat="dark_prismarine_stairs"):
    """A tennis stand facing its court: navy-teal seats, grey frame."""
    out = stand(b, rng, covered=False, target=getattr(b, "target", None), seat=seat, rake=0.5,
                per_cell=(b.kind == "tennisring"))
    for k, blk in list(out.blocks.items()):
        if blk == "white_concrete":
            out.blocks[k] = "light_gray_concrete"
    foot_planting(out, b, rng, every=3)
    return out


def court(b, rng):
    """A hard court painted on the ground: blue inside its lines, green round it, white lines,
    a net across the middle."""
    out = Out()
    for (x, z) in b.cells:
        u, v = b.uv(x, z)
        g = ground(x, z)
        au, av = abs(u), abs(v)
        inside = au <= 11.9 and av <= 5.5
        line = inside and (abs(au - 11.9) < 0.5 or abs(av - 5.5) < 0.5 or abs(av - 4.1) < 0.5
                           or (av <= 4.1 and abs(au - 6.4) < 0.5) or (au <= 6.4 and av < 0.5))
        out.col(x, z, g, "stone")
        out.set(x, g, z, "white_concrete" if line else "blue_concrete" if inside else "green_terracotta")
        if abs(u) < 0.5 and av <= 6.4:
            out.set(x, g + 1, z, "iron_bars" if av < 6.0 else "polished_blackstone_wall")
    return out


def lap_stand(b, rng):
    """A temporary steel grandstand facing the lap: grey frame, the main one's seats aqua."""
    seat = AQUA_SEAT if b.name == "Main Grandstand" else P.OPEN_SEATS
    out = stand(b, rng, covered=False, seat=seat, rake=0.5)
    for k, blk in list(out.blocks.items()):
        if blk == "light_gray_concrete":
            out.blocks[k] = "gray_concrete"
        elif blk == "white_concrete":
            out.blocks[k] = "light_gray_concrete"
    return out


# -- the fake marina's yachts --------------------------------------------------------------

def yacht(out, base, at, axis, length, beam, hull, rng):
    """One superyacht standing on the painted water: a white or dark hull with a quartz sheer
    line and a dark boot stripe, a teak deck, two decks of superstructure with dark glass
    bands stepping back, a radar arch and a light on top. `at` is the stern's middle,
    `axis` the unit vector toward the bow."""
    ax, az = axis
    nx, nz = -az, ax
    L, B = length, beam
    deck_h = 3

    def hb(s):
        return B / 2 if s <= 0.6 * L else B / 2 * math.sqrt(max(0.0, (L - s) / (0.4 * L)))

    def cell(s, w):
        return round(at[0] + ax * s + nx * w), round(at[1] + az * s + nz * w)

    hullset, decks = {}, {}
    for s2 in range(0, int(L * 2) + 1):
        s = s2 / 2
        w_max = hb(s)
        for w2 in range(-int(w_max * 2), int(w_max * 2) + 1):
            w = w2 / 2
            c = cell(s, w)
            edge = abs(w) > w_max - 1.0 or s < 0.5
            hullset[c] = hullset.get(c, False) or edge
            decks[c] = (s, w)
    sheer_bow = {c: (1 if decks[c][0] > 0.82 * L else 0) for c in hullset}
    for c, edge in hullset.items():
        x, z = c
        top = base + deck_h + sheer_bow[c]
        out.col(x, z, base + 1, "stone")
        if edge:
            for y in range(base + 1, top + 1):
                k = y - base
                blk = hull if k >= 2 else ("black_concrete" if hull == "white_concrete" else "white_concrete")
                if y == top:
                    blk = QUARTZ
                out.set(x, y, z, blk)
            out.set(x, top + 1, z, "smooth_quartz_slab[type=bottom]" if decks[c][0] > 0.6 * L else "air")
        else:
            out.set(x, top, z, "stripped_birch_wood" if hull == "black_concrete" else "spruce_planks")
            out.set(x, top + 1, z, "air")
    # the swim platform at the stern
    for w2 in range(-int(B), int(B) + 1):
        c = cell(-1.0, w2 / 2)
        out.set(c[0], base + 2, c[1], "spruce_slab[type=top]")
    # superstructure: two decks stepping back, dark glass bands
    y1 = base + deck_h + 1
    for lvl, (s0, s1, inset, h) in enumerate(((0.18, 0.70, 1.5, 3), (0.30, 0.60, 2.5, 3))):
        yb = y1 + lvl * 3
        for s2 in range(int(s0 * L * 2), int(s1 * L * 2) + 1):
            s = s2 / 2
            w_max = hb(s) - inset
            for w2 in range(-int(w_max * 2), int(w_max * 2) + 1):
                w = w2 / 2
                c = cell(s, w)
                edge = abs(w) > w_max - 1.0 or s2 in (int(s0 * L * 2), int(s1 * L * 2))
                for k in range(h):
                    y = yb + k
                    if edge:
                        blk = "black_stained_glass" if k in (0, 1) else "white_concrete"
                    else:
                        blk = "air" if k < h - 1 else "white_concrete"
                    out.set(c[0], y, c[1], blk)
                out.set(c[0], yb + h - 1, c[1], QUARTZ if edge else "white_concrete")
    # the radar arch and its light
    ytop = y1 + 6
    for w in (-1.5, 1.5):
        c = cell(0.45 * L, w)
        for y in range(ytop, ytop + 3):
            out.set(c[0], y, c[1], "white_concrete")
    for w2 in range(-3, 4):
        c = cell(0.45 * L, w2 / 2)
        out.set(c[0], ytop + 3, c[1], QUARTZ)
    c = cell(0.45 * L, 0)
    out.set(c[0], ytop + 4, c[1], "end_rod[facing=up]")


MARINA_FILE = P.APP / f"builds/{P.SLUG}/marina.json"


def marina_cells():
    """pearl's painted-water floor: (cells, floor y), from app/builds/miami/marina.json."""
    import json
    d = json.loads(MARINA_FILE.read_text())
    x0 = d["box"][0]
    cells = set()
    for z, row in d["rows"].items():
        for i, ch in enumerate(row):
            if ch == "#":
                cells.add((x0 + i, int(z)))
    return cells, d["floor_y"]


def marina(b, rng):
    """The MIA Marina: yachts standing on pearl's painted water (her quay ring round it), bows
    east, side by side down the deck from its widest part, a pontoon of teak beside each."""
    out = Out()
    try:
        patch, base = marina_cells()
    except (OSError, ValueError, KeyError) as e:
        print("marina: no marina.json yet:", e, flush=True)
        return out
    inner = {c for c in patch if all((c[0] + dx, c[1] + dz) in patch for dx in range(-3, 4) for dz in range(-3, 4))}
    zs = sorted({c[1] for c in inner})
    hulls = ["white_concrete", "black_concrete", "white_concrete", "white_concrete", "white_concrete"]
    lengths = [34.0, 28.0, 31.0, 24.0, 26.0]
    beam = 8
    k = 0
    zc = max(zs) - beam // 2 - 2
    while zc - beam // 2 >= min(zs) and k < len(lengths):
        xs = sorted(x for x in {c[0] for c in inner}
                    if all((x, z) in inner for z in range(zc - beam // 2 - 2, zc + beam // 2 + 3)))
        best, run = [], []
        for x in xs:
            if run and x != run[-1] + 1:
                run = []
            run.append(x)
            if len(run) > len(best):
                best = list(run)
        length = min(P.blocks(lengths[k]), len(best) - 4)
        if length < 16:
            break
        xs0 = best[0] + 2
        yacht(out, base, (xs0, zc), (1, 0), length, beam, hulls[k], rng)
        # a teak pontoon along the yacht's north side, from the west quay
        pz = zc - beam // 2 - 2
        for x in range(best[0] - 3, xs0 + int(length * 0.8)):
            for z in (pz, pz - 1):
                if (x, z) in patch:
                    out.set(x, base + 1, z, "spruce_slab[type=bottom]" if x % 6 else "stripped_spruce_log[axis=y]")
                    out.col(x, z, base + 1, "stone")
        k += 1
        zc -= beam + 5
    if not k:
        print("marina: no room for a yacht on the deck", flush=True)
    return out


# -- the houses round the circuit ----------------------------------------------------------

FL_WALLS = ["white_concrete", "white_terracotta", "calcite", "light_gray_concrete", "pink_terracotta",
            "yellow_terracotta", "white_concrete", "smooth_sandstone", "light_blue_terracotta", "white_concrete"]
FL_ROOFS = [TILE_RED, TILE_GREY, ("stone_brick_stairs", "stone_bricks", "stone_brick_slab"), TILE_RED,
            ("andesite_stairs", "andesite", "andesite_slab"), ("diorite_stairs", "diorite", "diorite_slab")]


def fl_house(b, rng):
    """A Florida ranch house: one storey (two where the map's height says so) of stucco on a
    plinth, a low hipped roof of barrel tile or grey shingle."""
    h = b.height
    storeys = 2 if h and P.blocks(h) > 7.0 else 1
    b.aspect = 1.0                      # every roof hipped
    return house(b, rng, storeys=storeys, storey=3, walls=rng.choice(FL_WALLS), roofs=rng.choice(FL_ROOFS),
                 chimney=False)


def flats(b, rng):
    h = b.height
    storeys = max(2, round(P.blocks(h) / 3.5)) if h else 3
    return modern(b, rng, storeys=storeys, storey=3, wall=rng.choice(["white_concrete", "white_terracotta",
                                                                      "light_gray_concrete", "calcite"]),
                  pier="smooth_quartz", roofdeck="light_gray_concrete")


def build(b):
    """The blocks of one building."""
    rng = random.Random(b.id)
    k = b.kind
    if k == "stadium":
        return stadium(b, rng)
    if k == "unit":
        return unit(b, rng)
    if k == "pit":
        return miami_pit(b, rng)
    if k == "tennisring":
        return tennis_stand(b, rng)
    if k == "court":
        return court(b, rng)
    if k == "lapstand":
        return lap_stand(b, rng)
    if k == "marina":
        return marina(b, rng)
    if k == "stand":
        if getattr(b, "target", None):
            return tennis_stand(b, rng)
        return open_stand(b, rng)
    if k == "canopy":
        return canopy(b, rng)
    if k == "hall":
        h = b.height if b.height is None else int(round(b.height))
        return hall(b, rng, height=h)
    if k == "flhouse":
        return fl_house(b, rng)
    if k == "flats":
        return flats(b, rng)
    if k == "shed":
        return sh_modern(b, rng, storeys=1, storey=3)
    if k == "modern":
        h = b.height
        storeys = max(1, round(P.blocks(h) / 4)) if h else None
        out = sh_modern(b, rng, storeys=storeys)
        if len(b.cells) < 6000:
            foot_planting(out, b, rng)
        return out
    return None
