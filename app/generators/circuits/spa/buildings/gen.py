"""Spa buildings: blocks for every building, from the plan (keralis).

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
F_LA_SOURCE = (P.F['la_source_start'][0], P.F['la_source_start'][2])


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

HOUSE_WALLS = ["white_concrete", "white_concrete", "polished_andesite", "tuff_bricks", "stone_bricks",
               "andesite", "polished_tuff", "white_terracotta", "light_gray_concrete", "bricks"]
HOUSE_TRIM = {"white_concrete": "polished_andesite", "polished_andesite": "polished_deepslate",
              "tuff_bricks": "polished_tuff", "stone_bricks": "polished_deepslate",
              "andesite": "stone_bricks", "polished_tuff": "tuff_bricks",
              "white_terracotta": "stone_bricks", "light_gray_concrete": "stone_bricks",
              "bricks": "polished_andesite"}
SLATE = ("deepslate_tile_stairs", "deepslate_tiles", "deepslate_tile_slab")
DARK_SLATE = ("polished_blackstone_brick_stairs", "polished_blackstone_bricks", "polished_blackstone_brick_slab")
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


def house(b, rng, storeys=2, storey=3, walls=None, roofs=SLATE, gentle=None, chimney=True):
    """An Ardennes house: stone or render walls on a plinth, windows in a 3 rhythm,
    a door toward the road, a slate roof (hipped when square, else gabled)."""
    out = Out()
    cells = b.cells
    bnd = boundary(cells)
    cor = corners(cells, bnd)
    floors = segment_floors(b, 22) if len(cells) > 400 else {c: median([P.ground_y(*c) for c in cells]) for c in cells}
    wall = walls or rng.choice(HOUSE_WALLS)
    trim = HOUSE_TRIM.get(wall, "stone_bricks")
    plinth = "cobblestone" if wall in ("white_concrete", "white_terracotta", "light_gray_concrete") else trim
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

SEATS = {174882363: "dark_prismarine_stairs",    # Tribune F1, opposite the pits
         1353159437: "polished_andesite_stairs",  # Silver 1
         1353159436: "prismarine_stairs",         # Endurance
         868882525: "stone_stairs",              # RX terraces
         1134053908: "red_nether_brick_stairs",   # Raidillon
         1366085152: "cut_copper_stairs",         # La Source
         1366085153: "cut_copper_stairs",
         1366085154: "cut_copper_stairs"}


def stand(b, rng, covered, target=None, seat=None, rake=0.5):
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
    """building=roof: a flat roof on posts."""
    out = Out()
    bnd = boundary(b.cells)
    cor = corners(b.cells, bnd)
    y0 = median([P.ground_y(*c) for c in b.cells])
    for (x, z) in b.cells:
        out.col(x, z, y0, "stone")
        out.set(x, y0, z, "smooth_stone")
        post = (x, z) in cor or ((x, z) in bnd and (x + z) % 6 == 0)
        for y in range(y0 + 1, y0 + 4):
            out.set(x, y, z, "dark_oak_log" if post else "air")
        out.set(x, y0 + 4, z, "dark_oak_slab[type=bottom]" if (x, z) in bnd else "dark_oak_planks")
    return out


def site(b, rng):
    """building=construction: keralis's building site set piece - a concrete frame,
    two floors up, scaffold on one side."""
    out = Out()
    bnd = boundary(b.cells)
    y0 = median([P.ground_y(*c) for c in b.cells])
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


def build(b):
    """The blocks of one building."""
    rng = random.Random(b.id)
    k = b.kind
    if k == "pit":
        lane = [cs for f, cs in P.RACEWAYS if f["tags"].get("name") == "Pit Lane" and f["tags"].get("sport") == "motor"]
        return pit(b, rng, lane, levels=3, podium=True, floors=getattr(b, "pit_floors", None))
    if k == "endurance":
        lane = [cs for f, cs in P.RACEWAYS if f["tags"].get("name") == "Support Pit Lane"]
        return pit(b, rng, lane, levels=2, podium=False, floors=getattr(b, "pit_floors", None))
    if k == "team":
        wall, pier, glass = b.colours
        return modern(b, rng, storeys=2, wall=wall, pier=pier, accent=glass, glass="glass")
    if k == "stand" and b.id < 0:
        return stand(b, rng, covered=False, seat=b.seat)
    if k == "stand":
        if b.id == P.RX_STAND:
            x0, z0, x1, z1 = b.bbox
            return stand(b, rng, covered=False, target=((x0 + x1) / 2, (z0 + z1) / 2 + 20))
        return stand(b, rng, covered=b.id in P.COVERED)
    if k == "modern":
        if "Salons" in b.name:
            return modern(b, rng, storeys=3)
        if "Fan Shop" in b.name or "Virtex" in b.name or "Conteneur" in b.name:
            return modern(b, rng, storeys=1, accent="red_stained_glass")
        return modern(b, rng)
    if k == "hotel":
        return house(b, rng, storeys=3, walls="white_concrete")
    if k == "farm":
        return house(b, rng, storeys=2, walls="stone_bricks", gentle=False)
    if k == "barn":
        return house(b, rng, storeys=1, storey=5, walls=rng.choice(["stone_bricks", "andesite", "spruce_planks"]))
    if k == "shed":
        return house(b, rng, storeys=1, storey=3, walls=rng.choice(["spruce_planks", "stone", "dark_oak_planks",
                                                                    "andesite"]), chimney=False)
    if k == "canopy":
        return canopy(b, rng)
    if k == "site":
        return site(b, rng)
    if k == "house":
        return house(b, rng, storeys=2 if len(b.cells) > 50 else 1)
    return None
