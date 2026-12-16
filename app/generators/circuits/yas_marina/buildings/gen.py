"""Yas Marina buildings: blocks for every building, from the plan (zonex; the kit is
Bahrain's and Lusail's, with Yas Marina's own landmarks at the end).

Each generator writes a building into a dict {(x, y, z): block} in world
coordinates, from its floor up to its roof (air inside), plus, per column,
the floor and the block its foundation is made of. `tile.py` cuts a tile out
of all of them, adds foundations down to the real ground and cuts away any
ground above the roof line.

Floors stand on the ground as zonex built it (read from the region files).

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
                # no lintel: the door opens to the h 6 slab, 5 of air onto the pit lane
                # (rage-yas_marina, riding clearance)
                blk = "white_concrete" if pier else "air"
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
    6 up (5 clear under it, room to ride: rage's finishing pass), each 6 m panel peaking
    a block at its middle; bays painted on the asphalt underneath."""
    out = Out()
    cells = b.cells
    floors = segment_floors(b, 30, pick=mode)
    vs = {}
    for c in cells:
        u, v = b.uv(*c)
        vs.setdefault(round(u), []).append(v)
    PANEL = P.blocks(6)
    colours = ["white_wool", "white_terracotta"] if b.id % 2 else ["white_wool", "white_wool"]
    clear = 6  # 5 of air under the canvas (rage-yas_marina, riding clearance)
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


# -- the W Hotel: two wings, the link over the lap, the lit grid shell ------------------------

SHELL = ["pink_stained_glass", "magenta_stained_glass", "purple_stained_glass", "blue_stained_glass",
         "light_blue_stained_glass", "cyan_stained_glass"]  # the LED show, one colour into the next
SHELL_LIGHT = {"pink_stained_glass": "pearlescent_froglight", "magenta_stained_glass": "pearlescent_froglight",
               "purple_stained_glass": "pearlescent_froglight", "blue_stained_glass": "sea_lantern",
               "light_blue_stained_glass": "sea_lantern", "cyan_stained_glass": "sea_lantern"}
STEEL = "smooth_quartz"
DIAMOND = 8  # blocks between grid lines (the shell's 5,389 panels at our size)


def shell_colour(x, y, z, cx, cz):
    """A cyclic gradient round the shell and up it, band edges wobbled by smooth noise."""
    a = (math.atan2(z - cz, x - cx) / (2 * math.pi)) % 1.0
    t = a * len(SHELL) * 2 + y / 14.0 + (noise(x + y, z, 9.0) - 0.5) * 1.2
    return SHELL[int(math.floor(t)) % len(SHELL)]


def whotel(b, rng):
    out = Out()
    keep = P.keepout()
    A = {c for c in b.parts.get(P.W_MAIN, ()) if P.in_box(*c)} - keep
    B = {c for c in b.parts.get(P.W_MARINA, ()) if P.in_box(*c)} - keep
    site = set()
    for i in P.W_SITE:
        site |= {c for c in b.parts.get(i, ()) if P.in_box(*c)}
    site = site - keep - A - B
    allc = A | B | site
    y0 = mode([ground(*c) for c in list(allc)[::5]])
    pod = lift(10)
    tops_body = {}
    # podium: glass ground floor, white piers every 6, a pale deck (calcite flecked into quartz)
    pb = boundary(site)
    for (x, z) in site:
        out.col(x, z, y0, "stone")
        out.set(x, y0, z, "smooth_stone")
        if (x, z) in pb:
            for k in range(1, pod):
                pier = (x + z) % 6 == 0
                blk = "white_concrete" if pier or k in (1, pod - 1) else ("glass" if k < 5 else "light_gray_stained_glass")
                out.set(x, y0 + k, z, blk)
        else:
            for k in range(1, pod):
                out.set(x, y0 + k, z, "air")
            if (x * 7 + z * 13) % 29 == 0:
                out.set(x, y0 + pod - 1, z, "sea_lantern")
        out.set(x, y0 + pod, z, "calcite" if noise(x, z, 6.0) > 0.62 else "smooth_quartz")
        tops_body[x, z] = y0 + pod
    # the wings: glass curtain with white slab edges every storey, a flat roof
    court = set()
    if B:
        dB = distance_from(B, set(boundary(B)))
        court = {c for c, v in dB.items() if v > P.blocks(8)}
    for cells, hm in ((A, 38), (B, 43)):
        if not cells:
            continue
        bnd = boundary(cells)
        h = lift(hm)
        for (x, z) in cells:
            out.col(x, z, y0, "stone")
            out.set(x, y0, z, "smooth_stone")
            if (x, z) in court:  # the pool court, open to the sky, at the podium deck
                for k in range(1, pod):
                    out.set(x, y0 + k, z, "smooth_stone")
                cb = any((x + dx, z + dz) not in court for dx, dz in N4)
                inner = all((x + dx, z + dz) in court for dx in (-2, -1, 0, 1, 2) for dz in (-2, -1, 0, 1, 2))
                out.set(x, y0 + pod, z, "water" if inner else ("smooth_quartz" if cb else "calcite"))
                for k in range(pod + 1, h + lift(9) + 2):
                    out.set(x, y0 + k, z, "air")
                tops_body[x, z] = y0 + pod
                continue
            edge = (x, z) in bnd or any((x + dx, z + dz) in court for dx, dz in N4)
            for k in range(1, h + 1):
                if edge:
                    blk = "white_concrete" if k % 3 == 0 or k == h else ("glass" if k > 1 else "smooth_quartz")
                else:
                    blk = ("sea_lantern" if (x * 5 + z * 3 + k) % 23 == 0 else "smooth_stone") if k % 3 == 0 else "air"
                out.set(x, y0 + k, z, blk)
            out.set(x, y0 + h, z, "smooth_quartz")
            tops_body[x, z] = y0 + h
    # the link over the lap: two glazed storeys on a deep deck, well clear of the track
    lx0, lz0, lx1, lz1 = P.W_LINK
    rage = P.rage_surface()
    track = [rage[c][0] for c in rage if lx0 <= c[0] <= lx1 and lz0 <= c[1] <= lz1]
    ty = max(track) if track else max(ground(x, z) for x in range(lx0, lx1 + 1, 3) for z in range(lz0, lz1 + 1, 3))
    deck = max(ty + 6, y0 + lift(16))  # underside; at least 5 clear over the track
    link = {(x, z) for x in range(lx0, lx1 + 1) for z in range(lz0, lz1 + 1)} - A - B
    for (x, z) in link:
        if (x, z) in keep:
            out.extra[x, z] = deck
        elif (x, z) not in site:
            out.col(x, z, deck, "white_concrete")  # carried on the wing ends
        side = z in (lz0, lz1)
        endw = x in (lx0, lx1)
        out.set(x, deck, z, "white_concrete")
        out.set(x, deck + 1, z, "smooth_quartz")
        for k in range(2, 10):
            if side:
                blk = "white_concrete" if k in (5, 9) else "glass"
            elif endw and (x, z) not in A and (x, z) not in B and k < 9:
                blk = "glass"
            else:
                blk = "smooth_stone" if k == 5 else ("white_concrete" if k == 9 else "air")
            out.set(x, deck + k, z, blk)
        tops_body[x, z] = deck + 9
    # under the deck: a lit soffit
    for (x, z) in link:
        if (x + z) % 5 == 0:
            out.set(x, deck, z, "sea_lantern")
    # the grid shell: one skin round both wings and the link, 3 out from the walls
    S = dilate(A | B | link, P.blocks(3)) - court
    S = {c for c in S if P.in_box(*c)}
    sb = boundary(S)
    dS = distance_from(S, set(sb))
    cx = sum(c[0] for c in S) / len(S)
    cz = sum(c[1] for c in S) / len(S)
    ax0 = max(c[0] for c in A) if A else lx0
    bx0 = min(c[0] for c in B) if B else lx1
    H = {}
    for (x, z) in S:
        w = min(1.0, max(0.0, (x - ax0) / max(1, bx0 - ax0)))
        base = y0 + lift(38 + 5 * w)
        H[x, z] = base + round(P.blocks(9) * (1 - math.exp(-dS[x, z] / P.blocks(5))))
    for c in S:
        if c in keep:
            out.extra[c] = min(out.extra.get(c, deck), deck)

    def bottom(c):
        if c in keep or c in link:
            return deck
        if c in site:
            return y0 + pod + 1
        return y0 + 1

    def cell(x, y, z, top):
        p, q = x + z, x - z
        col = shell_colour(x, y, z, cx, cz)
        if (x, z) in sb and not top:
            steel = (p + y) % DIAMOND == 0 or (p - y) % DIAMOND == 0
        else:
            steel = p % DIAMOND == 0 or q % DIAMOND == 0
        return STEEL if steel else col
    for (x, z) in S:
        if (x, z) not in A and (x, z) not in B and (x, z) not in site and (x, z) not in link and (x, z) not in keep:
            out.col(x, z, y0 + 1, "stone")
    # skin
    for (x, z) in sb:
        for y in range(bottom((x, z)), H[x, z]):
            out.set(x, y, z, cell(x, y, z, False))
    # top, watertight
    sheet(out, H, cell, floor=lambda c: max(bottom(c), tops_body.get(c, -999) + 1))
    # glow from behind: a light inside every diamond's centre, behind its glass
    for (x, z), (nx, nz) in sb.items():
        ox = 1 if nx > 0 else -1 if nx < 0 else 0
        oz = 1 if nz > 0 else -1 if nz < 0 else 0
        ix, iz = x - ox, z - oz
        if (ix, iz) not in S or (ix, iz) in sb:
            continue
        for y in range(bottom((x, z)) + 2, H[x, z] - 1):
            p = x + z
            if (p + y) % DIAMOND == DIAMOND // 2 and (p - y) % DIAMOND == DIAMOND // 2:
                if out.blocks.get((ix, y, iz), "air") == "air" and y > tops_body.get((ix, iz), -999):
                    out.set(ix, y, iz, SHELL_LIGHT[shell_colour(x, y, z, cx, cz)])
    for (x, z), y in H.items():
        p, q = x + z, x - z
        if p % DIAMOND == DIAMOND // 2 and q % DIAMOND == DIAMOND // 2 and y - 1 > tops_body.get((x, z), -999):
            out.set(x, y - 1, z, SHELL_LIGHT[shell_colour(x, y, z, cx, cz)])
    # air between the roofs and the shell
    for (x, z), y in H.items():
        if (x, z) in sb:
            continue
        for yy in range(tops_body.get((x, z), bottom((x, z)) - 1) + 1, y):
            if (x, yy, z) not in out.blocks:
                out.set(x, yy, z, "air")
    return out


# -- Ferrari World: the great red roof, its funnel and the shield ------------------------------

SHIELD_CENTRE = (27035, 13712)   # photos (z17, 1.09 m a pixel)
SHIELD_SIZE = (48.0, 58.0)       # metres, wide and tall (photos)
RIM = ["smooth_quartz", "white_concrete", "white_terracotta", "pink_terracotta", "red_terracotta"]


def ferrari(b, rng):
    out = Out()
    R = b.cells
    bnd = boundary(R)
    d = distance_from(R, set(bnd))
    g0 = median([ground(*c) for c in list(R)[::37]])
    fun = b.funnel
    fcx = sum(c[0] for c in fun) / len(fun)
    fcz = sum(c[1] for c in fun) / len(fun)
    rf = math.sqrt(len(fun) / math.pi) * 0.8
    Hmax = lift(40)
    # arm tips: farthest boundary cells in three sectors (the three white ribs run to them)
    tips = []
    for c in sorted(bnd, key=lambda c: -math.hypot(c[0] - fcx, c[1] - fcz)):
        a = math.atan2(c[1] - fcz, c[0] - fcx)
        if all(abs((a - t + math.pi) % (2 * math.pi) - math.pi) > 1.2 for t in tips):
            tips.append(a)
        if len(tips) == 3:
            break
    H = {}
    for c in R:
        x, z = c
        h = 2 + (Hmax - 2) * (1 - math.exp(-d[c] / P.blocks(55)))
        r = math.hypot(x - fcx, z - fcz)
        if r < rf:
            h = lift(14) + (h - lift(14)) * (r / rf) ** 1.6  # the glass funnel dips into the roof
        H[c] = g0 + round(h)
    # Room to ride (rage-yas_marina, finishing pass): where a mapped way runs in under the
    # roof (the entrances, and the indoor walks that start at them) the roof lifts to 5 of
    # air over a band 3 either side of it; everywhere else the low wedge where the roof
    # lands (less than 5 of air) is closed down to the floor, as the real roof lands on its wall.
    waycells = set()
    for f in P.OSM:
        if "highway" not in f.get("tags", {}) or not f.get("points"):
            continue
        try:
            cs = P.geo.line(P.FRAME, f["points"])
        except Exception:
            continue
        if any(c in R for c in cs):
            waycells.update(cs)
    rw = max(1, round(P.blocks(3)))
    near = {}
    for (x, z) in waycells:
        for dx in range(-rw, rw + 1):
            for dz in range(-rw, rw + 1):
                q = (x + dx, z + dz)
                if q in R:
                    near[q] = min(near.get(q, 99), dx * dx + dz * dz)
    lift5 = {q for q, d2 in near.items() if d2 <= rw * rw + 1 and H[q] - ground(*q) - 1 < 5}
    for q in lift5:
        H[q] = ground(*q) + 6
    entry = {q for q, d2 in near.items() if d2 <= 5}  # where a way meets the hall's glass wall: a door
    sw, sh = P.blocks(SHIELD_SIZE[0]), P.blocks(SHIELD_SIZE[1])
    scx, scz = SHIELD_CENTRE

    def shield(x, z):
        """None outside, else the block: a black rim, a green-white-red band, a yellow field."""
        t = (z - (scz - sh / 2)) / sh
        if not 0 <= t <= 1:
            return None
        half = sw / 2 if t < 0.55 else sw / 2 * math.sqrt(max(0.0, 1 - ((t - 0.55) / 0.45) ** 2))
        u = x - scx
        if abs(u) > half:
            return None
        rim = min(half - abs(u), t * sh, (1 - t) * sh * 0.6 + 0.3)
        if rim < 1.6 or (t > 0.55 and half - abs(u) < 2.2):
            return "black_concrete"
        if t * sh < 1.6 + P.blocks(6):
            third = (u + half) / (2 * half)
            return "green_concrete" if third < 1 / 3 else "white_concrete" if third < 2 / 3 else "red_concrete"
        if t * sh < 2.6 + P.blocks(6):
            return "black_concrete"
        return "yellow_concrete"

    sun = (-0.6, 0.8)  # the sun from the south-west

    def roof(x, y, z, top):
        c = (x, z)
        r = math.hypot(x - fcx, z - fcz)
        if r < rf:  # the funnel: glass between white steel rings and spokes
            a = math.atan2(z - fcz, x - fcx)
            if round(r) % 6 == 0 or abs(((a * 18 / math.pi) + 0.5) % 1.0 - 0.5) * r * math.pi / 18 < 0.6:
                return STEEL
            return "gray_stained_glass" if r < rf * 0.3 else "glass"
        if r < rf * 1.35:  # the white ring round it
            return "smooth_quartz" if noise(x, z, 5.0) > 0.5 else "calcite"
        if not top:
            return "red_terracotta"
        if c in bnd or d.get(c, 0) < 1:
            return RIM[0]
        k = d[c]
        if k < len(RIM) and noise(x, z, 4.0) * 0.8 + k * 0.9 < len(RIM):
            return RIM[min(len(RIM) - 1, int(k))]
        sb_ = shield(x, z)
        if sb_:
            return sb_
        a = math.atan2(z - fcz, x - fcx)
        for t in tips:  # three white ribs from the ring to the arm tips, one block wide
            if abs((a - t + math.pi) % (2 * math.pi) - math.pi) * r < 0.8:
                return "white_concrete"
        for rr in (rf * 2.4, rf * 3.6):
            if abs(r - rr) < 0.6:
                return "white_concrete"
        gx = H.get((x + 1, z), H[c]) - H.get((x - 1, z), H[c])
        gz = H.get((x, z + 1), H[c]) - H.get((x, z - 1), H[c])
        lit = -gx * sun[0] - gz * sun[1]
        n = noise(x, z, 11.0)
        if lit > 0.3:
            return "red_wool" if n > 0.55 else "red_concrete"
        if lit < -0.3:
            return "red_terracotta" if n > 0.6 else "red_concrete"
        return "red_concrete" if n < 0.75 else "red_wool"
    for c in R:
        out.col(c[0], c[1], ground(*c) + 1, "stone")
    sheet(out, H, roof, floor=lambda c: ground(*c) + 1)
    for (x, z) in R:  # the low wedge closed (rage-yas_marina)
        g = ground(x, z)
        if (x, z) not in lift5 and H[x, z] - g - 1 < 5:
            for y in range(g + 1, H[x, z]):
                out.set(x, y, z, roof(x, y, z, False))
    # the glazed hall under the roof: a glass wall with white mullions where it meets the ground
    hall = {c for c in b.hall if c in R}
    hb = boundary(hall)
    for (x, z) in hb:
        g = ground(x, z)
        if (x, z) in entry and H[x, z] - g - 1 >= 5:  # a door 5 high where a way comes in
            for y in range(g + 1, g + 6):
                out.set(x, y, z, "air")
            for y in range(g + 6, H[x, z] - 1):
                out.set(x, y, z, STEEL if y == g + 6 else "glass")
            continue
        for y in range(g + 1, H[x, z] - 1):
            blk = STEEL if (x + z) % 6 == 0 or y == g + 1 else ("light_blue_stained_glass" if y > g + 5 else "glass")
            out.set(x, y, z, blk)
        if (x * 3 + z) % 9 == 0:
            out.set(x, H[x, z] - 1, z, "sea_lantern")  # the soffit lit at night
    b.roof_h = H
    return out


# -- the marina's yachts ----------------------------------------------------------------------

HULLS = [("white_concrete", "black_concrete"), ("white_concrete", "blue_concrete"),
         ("smooth_quartz", "gray_concrete"), ("white_concrete", "cyan_terracotta"), ("light_gray_concrete", "black_concrete")]


def yacht(b, rng):
    """A motor yacht stern-to the pontoon: white hull with a dark boot stripe, teak aft deck,
    one or two white decks of black glass, a flybridge rail, a lit mast."""
    sea = P.F.get("sea_y", 62)
    for (x, z) in b.cells:
        y, wet = P.column_top(x, z)
        if not wet:
            return None  # only on water
    out = Out()
    hull, stripe = HULLS[abs(b.id) % len(HULLS)]
    hx, hz = b.heading
    sx, sz = b.stern
    L = b.length
    for (x, z) in b.cells:
        a = ((x - sx) * hx + (z - sz) * hz) / max(1.0, L)
        s = abs((x - sx) * -hz + (z - sz) * hx)
        edge = any((x + dx, z + dz) not in b.cells for dx, dz in N4)
        out.set(x, sea - 2, z, hull)
        out.set(x, sea - 1, z, hull)
        out.set(x, sea, z, stripe if edge else hull)
        out.set(x, sea + 1, z, hull if edge else ("stripped_oak_wood" if a < 0.2 else "smooth_quartz"))
        if edge and a > 0.12:
            out.set(x, sea + 2, z, "white_stained_glass" if a < 0.85 else "smooth_quartz_slab[type=bottom]")
        tier1 = 0.22 < a < 0.7 and s < b.beam / 2 - 1.2
        tier2 = L > 18 and 0.32 < a < 0.58 and s < b.beam / 2 - 1.8
        if tier1:
            out.set(x, sea + 2, z, "black_stained_glass" if s > b.beam / 2 - 2.3 else "white_concrete")
            out.set(x, sea + 3, z, "white_concrete")
        if tier2:
            out.set(x, sea + 4, z, "black_stained_glass" if s > b.beam / 2 - 2.9 else "white_concrete")
            out.set(x, sea + 5, z, "smooth_quartz_slab[type=bottom]")
    # mast
    mx, mz = round(sx + hx * L * 0.45), round(sz + hz * L * 0.45)
    if (mx, mz) in b.cells:
        top = sea + (6 if L > 18 else 4)
        out.set(mx, top, mz, "end_rod[facing=up]")
    return out


# -- the control towers and their solar canopies -----------------------------------------------

def ctower(b, rng):
    """A slim white tower: a glazed base, a shaft with a lit slot up it, a glass cab under
    a wide white lid, a mast with a red tip (heights guessed: 32 m to the lid)."""
    out = Out()
    cells = b.cells
    cx, cz = b.centre
    g = mode([ground(*c) for c in cells])
    R = math.sqrt(len(cells) / math.pi)
    h = lift(32)
    cab = min(R, P.blocks(7))
    stem = max(2.0, R * 0.35)
    bnd = boundary(cells)
    for (x, z) in cells:
        r = math.hypot(x - cx, z - cz)
        out.col(x, z, g, "stone")
        out.set(x, g, z, "smooth_stone")
        for k in range(1, 5):  # base
            out.set(x, g + k, z, ("glass" if k < 4 else "white_concrete") if (x, z) in bnd else "air")
        out.set(x, g + 5, z, "smooth_quartz")
        for k in range(6, h):
            if r <= stem:
                slot = abs(x - cx) < 0.6 and r > stem - 1
                out.set(x, g + k, z, "sea_lantern" if slot and k % 2 else "white_concrete")
        if r <= cab:
            out.set(x, g + h, z, "smooth_quartz")
            for k in range(1, 4):
                out.set(x, g + h + k, z, "light_blue_stained_glass" if r > cab - 1 else "air")
        if r <= cab + 1.5:
            out.set(x, g + h + 4, z, "white_concrete" if r <= cab + 0.5 else "smooth_quartz_slab[type=bottom]")
    x, z = round(cx), round(cz)
    for k in range(5, 10):
        out.set(x, g + h + k, z, "iron_bars" if k < 9 else "red_concrete")
    return out


def solar(b, rng):
    """A long solar canopy on white posts: dark panels on a white frame, 6 clear underneath."""
    out = Out()
    cells = b.cells
    bnd = boundary(cells)
    floors = segment_floors(b, 30, pick=mode)
    for (x, z) in cells:
        y0 = floors[x, z]
        u, v = b.uv(x, z)
        post = round(u) % 10 == 0 and abs(v) < 0.6
        out.col(x, z, y0, "stone")
        for y in range(y0 + 1, y0 + 7):
            out.set(x, y, z, "white_concrete" if post else "air")
        out.set(x, y0 + 7, z, "white_concrete" if (x, z) in bnd else "blue_terracotta")
        if (x, z) not in bnd:
            out.set(x, y0 + 8, z, "daylight_detector")
        elif (x + z) % 4 == 0:
            out.set(x, y0 + 6, z, "sea_lantern")
    return out


# -- the grandstands --------------------------------------------------------------------------

def yas_stand(b, rng):
    """A named grandstand: white rows under a flat white roof, with zonex's edge line along
    the roof front (quartz, one block proud, lit beneath) and a row of white sail peaks over
    the back, one every 12 blocks, so the five stands read as one family."""
    out = stand(b, rng, covered=True, seat="smooth_quartz_stairs", headroom=6)
    fx, fz = b.front
    cells = b.cells
    bnd = boundary(cells)
    roof = {}
    for (x, y, z), blk in out.blocks.items():
        if blk in ("white_concrete", "light_gray_concrete", "sea_lantern") and y > roof.get((x, z), -999):
            roof[x, z] = y
    for c, (nx, nz) in bnd.items():
        if c not in roof:
            continue
        x, z = c
        f = nx * fx + nz * fz
        if f > 0.35:
            out.set(x, roof[c] + 1, z, "smooth_quartz_slab[type=bottom]")
            out.set(x, roof[c] - 1, z, "sea_lantern" if (x + z) % 3 == 0 else "white_concrete")
        elif f < -0.35 and round(b.uv(x, z)[0]) % 12 in (0, 1):
            for k in range(1, 5):
                out.set(x, roof[c] + k, z, "white_wool" if k < 4 else "smooth_quartz_slab[type=bottom]")
    return out


P.OPEN_SEATS = "polished_blackstone_stairs"


def build(b):
    """The blocks of one building."""
    rng = random.Random(b.id)
    k = b.kind
    if k == "whotel":
        return whotel(b, rng)
    if k == "ferrari":
        return ferrari(b, rng)
    if k == "yacht":
        return yacht(b, rng)
    if k == "ctower":
        return ctower(b, rng)
    if k == "solar":
        return solar(b, rng)
    if k == "pit":
        return pit(b, rng, [P.PIT_CELLS], levels=3)
    if k == "mainstand":
        return yas_stand(b, rng)
    if k == "stand":
        return open_stand(b, rng)
    if k == "shade":
        return shade(b, rng)
    if k == "canopy":
        return canopy(b, rng)
    if k == "site":
        return site(b, rng)
    if k in ("cabin", "shed"):
        return desert_modern(b, rng, storeys=1, storey=3)
    if k == "hall":
        return hall(b, rng)
    if k == "modern":
        h = b.height
        storeys = max(1, round(P.blocks(h) / 4)) if h else None
        if b.id == P.MEDIA:
            out = modern(b, rng, storeys=3, wall="white_concrete", pier="smooth_quartz", accent="glass")
        else:
            out = desert_modern(b, rng, storeys=storeys)
        if len(b.cells) < 6000:
            foot_planting(out, b, rng)
        return out
    return None
