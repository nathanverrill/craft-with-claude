"""Bahrain buildings: blocks for every building, from the plan (keralis; kit after
Hungaroring's and Spa's).

Each generator writes a building into a dict {(x, y, z): block} in world
coordinates, from its floor up to its roof (air inside), plus, per column,
the floor and the block its foundation is made of. `tile.py` cuts a tile out
of all of them, adds foundations down to the real ground and cuts away any
ground above the roof line.

Floors stand on the ground as scar built it (read from the region files).

Kit (keralis-modular), recoloured per plot by roles, in the desert palette of
sand, white and palm shade: service block (sand or white render, cut-sandstone
piers, glass bands, flat roof with clutter), hall (pale cladding, a coloured band,
roller doors), open stand rows rising 1 in 2 under a row of white tent bays on
masts (every stand at Sakhir is shaded), the pit building (garages, Paddock Club,
media, race control, podium) under the same tents, the paddock's team buildings
(cream, two teams each, their colours in the glass and piers), car-park shades
(fabric sails on posts, 4 clear underneath), and the Sakhir Tower: a round
eight-storey shaft under a crown of white sails.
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
GARAGE_AIR = 5  # air over the garage floor at the pit-lane doors (was 4: a header at h 5)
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
                # GARAGE_AIR 5: the door runs up to the slab, 5 of air for a rider (rage-jeddah)
                blk = "white_concrete" if pier or (h == 5 and GARAGE_AIR < 5) else "air"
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


def city_mosque(b, rng):
    """A neighbourhood mosque: its footprint as the hall, a dome and a minaret."""
    from . import landmarks as L
    out = Out()
    cells = b.cells
    y0 = mode([ground(*c) for c in cells])
    xs = [c[0] for c in cells]
    zs = [c[1] for c in cells]
    w = min(max(xs) - min(xs), max(zs) - min(zs))
    L.mosque(out, b, cells, cells, y0, 6, max(3, min(8, w // 3)), None, 0, entrance="west", qibla="east",
             riwaq=0, seed=b.id & 0xFF)
    return out


def build(b):
    """The blocks of one building."""
    from . import landmarks as L
    rng = random.Random(b.id)
    k = b.kind
    if k == "pit":
        out = pit(b, rng, [P.PIT_CELLS], levels=3, podium=True)
        return out
    if k == "hospbridge":
        return L.hosp_bridge(b, rng, ground)
    if k == "corniche":
        return L.corniche_mosque(b, rng, ground)
    if k == "rahma":
        return L.rahma(b, rng, ground)
    if k == "edition":
        return L.edition(b, rng, ground)
    if k == "diamond":
        return L.diamond(b, rng, ground)
    if k == "sail":
        return L.sail(b, rng, ground)
    if k == "mosque":
        return city_mosque(b, rng)
    if k == "stand":
        return stand(b, rng, covered=True, seat=P.STAND_SEATS.get(b.id, "smooth_sandstone_stairs"),
                     headroom=6, per_cell=False)
    if k == "team":
        out = team_building(b, rng)
        roof_garden(b, out)
        return out
    if k == "shade":
        return shade(b, rng)
    if k == "modern":
        return desert_modern(b, rng, storeys=1 if len(b.cells) < 250 else 2 if len(b.cells) < 1500 else 3)
    if k == "hall":
        return hall(b, rng)
    if k == "shed":
        return desert_modern(b, rng, storeys=1, storey=3)
    if k == "canopy":
        return canopy(b, rng)
    if k == "site":
        return site(b, rng)
    return None


def roof_garden(b, out):
    """The green roof court the photos show on each paddock unit: moss and grass
    inside the parapet, a few azaleas, a stripped-spruce bench."""
    cells = b.cells
    bnd = boundary(cells)
    d = distance_from(cells, set(bnd))
    top = {}
    for (x, y, z), blk in out.blocks.items():
        if (x, z) in cells and blk != "air":
            top[x, z] = max(top.get((x, z), -999), y)
    for c, v in d.items():
        if 3 <= v and c in top:
            x, z = c
            y = top[x, z]
            if out.blocks.get((x, y, z), "").startswith(("light_gray_concrete", "iron_trapdoor", "cauldron")):
                continue
            out.set(x, y, z, "moss_block" if (x * 3 + z * 5) % 7 else "grass_block")
            if (x * 7 + z * 11) % 13 == 0:
                out.set(x, y + 1, z, "flowering_azalea")
            elif (x * 5 + z * 3) % 17 == 0:
                out.set(x, y + 1, z, "moss_carpet")
