"""Circuit Gilles Villeneuve buildings: blocks for every building, from the plan (grian; machinery
after Jeddah's, roofs after the Red Bull Ring's).

Each generator writes a building into an Out: `blocks` {(x, y, z): block} in world
coordinates from its floor up (air inside), `soft` for what reaches past the footprint
(roof overhang rings, verandahs: never over another building or the keep-out), per
column the floor and its foundation block, and `on_ground` stacks of street furniture.
`tile.py` cuts a tile out of all of them, adds foundations down to the ground scar
built and cuts away any ground or tree crown above the roof line.

Kit (grian-massing, -detail, -palette):
  - Victorian house: bluestone plinth, red or cream brick or render walls with quoins
    in a second tone, tall sash windows one in three, a door to the street with a
    verandah of iron lace on posts, a hipped (square) or gabled roof of corrugated
    iron, slate or terracotta with an overhang ring in its own block, a chimney;
  - shop: two storeys of brick or render with a parapet, shop glass below, a verandah
    over the footpath;
  - block (under 24 m) and tower (24 m and over): one structural colour per building,
    piers and spandrels on the face, glass one block back behind them, a double-height
    lobby, floor slabs lit here and there, a plant-room crown set back with louvres;
  - park buildings: boathouses in cream weatherboard under red iron roofs with boat bays
    to the lake and a deck, sports pavilions in brick under an iron roof with a deep
    eave, the golf clubhouse, The Point's glass restaurant, MSAC's long hall under
    barrel vaults with an indoor pool;
  - race week: the pit building (garages, hospitality terrace, race control at the turn 1
    end, MELBOURNE on the roof), paddock units in team colours, scaffold grandstands.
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
# Riding clearance (finishing pass, rage-montreal): the garage doors open the full height of
# the garage, h 1-5 under the slab at h 6 (5 blocks of air for a rider from the pit lane); the
# old lintel at h 5 left 4.
GARAGE_LINTEL = False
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
        self.soft = {}  # past the footprint: overhangs, verandahs (never over another building)

    def set(self, x, y, z, block):
        self.blocks[x, y, z] = block

    def soft_set(self, x, y, z, block):
        if (x, y, z) not in self.blocks:
            self.soft[x, y, z] = block

    def col(self, x, z, floor, found):
        self.cols[x, z] = (floor, found)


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

SEATS = P.SEATS


def stand(b, rng, covered, target=None, seat=None, rake=0.5, headroom=5, per_cell=None, scaffold=False):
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
        u, _ = b.uv(x, z)
        for y in range(y0, s):
            if edge:
                blk = "smooth_stone" if (round(u) % 6 == 0) else "light_gray_concrete"
            elif scaffold:  # a race-week stand: steel posts on a grid under a deck
                post = round(u) % 4 == 0 and int(d) % 4 == 0
                blk = "smooth_stone_slab[type=top]" if y == s - 1 else ("andesite_wall" if post else "air")
            else:
                blk = "stone"
            out.set(x, y, z, blk)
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
                blk = "white_concrete" if pier or (h == 5 and GARAGE_LINTEL) else "air"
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



# == Melbourne ====================================================================================

def dilate(cells, n):
    out = set(cells)
    for _ in range(n):
        out |= {(x + dx, z + dz) for x, z in out for dx in (-1, 0, 1) for dz in (-1, 0, 1)}
    return out


def unit_out(nx, nz):
    """An outward normal as one axis step (None on a diagonal)."""
    if nx and nz:
        return None
    return (1 if nx > 0 else -1 if nx < 0 else 0), (1 if nz > 0 else -1 if nz < 0 else 0)


def free(x, z):
    """A column outside every footprint, off the keep-out and off the car roads."""
    return (x, z) not in P.FOOT and (x, z) not in P.keepout() and (x, z) not in P.CAR_ROADS


# roofs (grian-massing): a heightfield over the footprint grown by the overhang, the ring in its
# own block. (stair, full, slab) for the body, then for the ring.
ROOF_MATS = {
    "iron": (("stone_stairs", "stone", "stone_slab"),
             ("polished_andesite_stairs", "polished_andesite", "polished_andesite_slab")),
    "slate": (("deepslate_tile_stairs", "deepslate_tiles", "deepslate_tile_slab"),
              ("polished_deepslate_stairs", "polished_deepslate", "polished_deepslate_slab")),
    "terracotta": (("brick_stairs", "bricks", "brick_slab"),
                   ("mud_brick_stairs", "mud_bricks", "mud_brick_slab")),
    "red_iron": (("red_nether_brick_stairs", "red_nether_bricks", "red_nether_brick_slab"),
                 ("smooth_quartz_stairs", "smooth_quartz", "smooth_quartz_slab")),
    "green_iron": (("dark_prismarine_stairs", "dark_prismarine", "dark_prismarine_slab"),
                   ("smooth_quartz_stairs", "smooth_quartz", "smooth_quartz_slab")),
}


def roof(out, b, cells, wtop, key, ov=1, hipped=False, gentle=True):
    """Gable (ridge along the long axis) or hip roof over `cells` grown by `ov`, eave at
    wtop; gentle is half a block a step, else a stair a step. Returns {cell: roof y}."""
    mat, ring = ROOF_MATS[key]
    grown = dilate(cells, ov)
    if hipped:
        gb = boundary(grown)
        d = {c: math.floor(v + 0.01) for c, v in distance_from(grown, set(gb)).items()}
    else:
        rows = {}
        for c in grown:
            u, v = b.uv(*c)
            rows.setdefault(round(u), []).append(v)
        d = {}
        for c in grown:
            u, v = b.uv(*c)
            vs = rows[round(u)]
            d[c] = max(0, math.floor(min(v - min(vs), max(vs) - v) + 0.01))
    tops = {}
    for (x, z), k in d.items():
        inside = (x, z) in cells
        stair, full, slab = mat if inside else ring
        put = out.set if inside else out.soft_set
        if gentle:
            hh = k + 1
            y = wtop + (hh - 1) // 2
            put(x, y, z, f"{slab}[type=bottom]" if hh % 2 == 1 else full)
            tops[x, z] = y
            continue
        y = wtop + k
        higher = [(dx, dz) for dx, dz in N4 if d.get((x + dx, z + dz), -1) > k]
        if higher:
            fx, fz = max(higher, key=lambda v: d[(x + v[0], z + v[1])])
            put(x, y, z, f"{stair}[facing={DIRS[(fx, fz)]},half=bottom]")
        else:
            put(x, y, z, full)
        tops[x, z] = y
        if not inside:  # the underside of the overhang: an upside-down stair
            pass
    return tops


WALLS = [("bricks", "smooth_sandstone"), ("bricks", "smooth_sandstone"), ("bricks", "white_terracotta"),
         ("smooth_sandstone", "bricks"), ("smooth_sandstone", "bricks"), ("white_terracotta", "smooth_stone"),
         ("white_terracotta", "bricks"), ("mud_bricks", "smooth_sandstone"), ("calcite", "polished_andesite")]
PLINTH = "deepslate_bricks"  # bluestone
HOUSE_ROOFS = ["iron", "iron", "iron", "iron", "slate", "slate", "terracotta", "terracotta"]


def _door(b, cells, bnd, cor):
    rp, _ = P.nearest(ROAD, *b.centre) if ROAD else (None, 0)
    cand = [c for c in bnd if c not in cor and unit_out(*bnd[c]) and
            sum(1 for dx, dz in N4 if (c[0] + dx, c[1] + dz) not in cells) == 1]
    if not cand:
        return None
    if rp:
        return min(cand, key=lambda c: (c[0] - rp[0]) ** 2 + (c[1] - rp[1]) ** 2)
    return cand[0]


def verandah(out, cells, bnd, floors, door, depth=2, k_roof=4, post="dark_oak_fence", lace="iron_bars",
             roof_blk="stone_slab[type=bottom]", floor_blk=None):
    """A front verandah along the door's wall: posts on the outer row every three, iron
    lace under the roof between them, a bullnose roof of iron over the lot."""
    if not door:
        return
    o = unit_out(*bnd[door])
    if not o:
        return
    ox, oz = o
    line = [c for c in bnd if unit_out(*bnd[c]) == o and (c[0] * ox + c[1] * oz) == (door[0] * ox + door[1] * oz)]
    sx, sz = -oz, ox
    line.sort(key=lambda c: c[0] * sx + c[1] * sz)
    if len(line) < 3:
        return
    y0 = floors[door]
    n = len(line)
    for i, (x, z) in enumerate(line):
        cols = [(x + ox * j, z + oz * j) for j in range(1, depth + 1)]
        if not all(free(*c) for c in cols):
            continue
        for j, (cx, cz) in enumerate(cols, 1):
            out.col(cx, cz, y0, "stone")
            out.soft_set(cx, y0, cz, floor_blk or "polished_andesite")
            outer = j == depth
            post_here = outer and (i % 3 == 0 or i == n - 1)
            for k in range(1, k_roof):
                if post_here:
                    blk = post
                elif outer and k == k_roof - 1:
                    blk = lace
                else:
                    blk = "air"
                out.soft_set(cx, y0 + k, cz, blk)
            out.soft_set(cx, y0 + k_roof, cz, roof_blk)


def house(b, rng, storeys=None, storey=4, walls=None, roof_key=None, ov=1, hipped=None, chimney=True,
          porch=True, porch_depth=2, gentle=None):
    """A Melbourne house: bluestone plinth, brick or render walls with quoins in the second
    tone (a string course of it between storeys), tall sash windows one in three, a
    street door with a fanlight and a verandah, a hipped or gabled roof with an overhang."""
    out = Out()
    cells = b.cells
    n = len(cells)
    bnd = boundary(cells)
    cor = corners(cells, bnd)
    floors = segment_floors(b, 20, pick=mode) if n > 400 else level_floor(cells)
    lv = P.num(b.tags.get("building:levels"))
    if storeys is None:
        storeys = int(lv) if lv and lv <= 3 else (1 if n < 90 or rng.random() < 0.6 else 2)
    wall, trim = walls or rng.choice(WALLS)
    roof_key = roof_key or rng.choice(HOUSE_ROOFS)
    if hipped is None:
        hipped = b.aspect < 1.4 or n < 50
    halfw = max(1.0, n / max(1.0, math.sqrt(n * b.aspect)) / 2)
    if gentle is None:
        gentle = halfw > 5
    h = storeys * storey
    door = _door(b, cells, bnd, cor)
    for (x, z) in cells:
        y0 = floors[x, z]
        edge = (x, z) in bnd
        out.col(x, z, y0, PLINTH if edge else "stone")
        out.set(x, y0, z, PLINTH if edge else "spruce_planks")
        if not edge:
            for k in range(1, h + 1):
                out.set(x, y0 + k, z, "spruce_planks" if (k % storey == 0 and k < h) else "air")
            continue
        nx, nz = bnd[x, z]
        u, v = b.uv(x, z)
        along_u = abs(nx * b.axis[1] - nz * b.axis[0]) > abs(nx * b.axis[0] + nz * b.axis[1])
        t = round(u) if along_u else round(v)
        for k in range(1, h + 1):
            s_k = (k - 1) % storey
            if k == 1:
                blk = PLINTH
            elif (x, z) in cor:
                blk = trim
            elif storeys > 1 and k == storey + 1:
                blk = trim  # the string course
            elif t % 3 == 1 and s_k in (1, 2) and unit_out(nx, nz):
                blk = "glass_pane"
            else:
                blk = wall
            out.set(x, y0 + k, z, blk)
        if (x, z) == door:
            facing = cardinal(-nx, -nz)
            out.set(x, y0 + 1, z, f"spruce_door[facing={facing},half=lower,hinge=left,open=false]")
            out.set(x, y0 + 2, z, f"spruce_door[facing={facing},half=upper,hinge=left,open=false]")
            out.set(x, y0 + 3, z, "glass_pane" if storey >= 4 else trim)  # the fanlight
    inner = [c for c in cells if c not in bnd]
    if inner:
        c = inner[len(inner) // 2]
        for s in range(storeys):
            out.set(c[0], floors[c] + (s + 1) * storey - (1 if s == storeys - 1 else 0), c[1], "glowstone")
    wtop = max(floors.values()) + h + 1
    for (x, z) in cells:
        for y in range(floors[x, z] + h + 1, wtop):
            out.set(x, y, z, wall if (x, z) in bnd else "air")
    tops = roof(out, b, cells, wtop, roof_key, ov=ov, hipped=hipped, gentle=gentle)
    for (x, z) in cells:
        for yy in range(wtop, tops[x, z]):
            out.set(x, yy, z, wall if (x, z) in bnd else "air")
    if porch:
        verandah(out, cells, bnd, floors, door, depth=porch_depth)
    if chimney and inner and n >= 40:
        cx, cz = max(inner, key=lambda c: abs(b.uv(*c)[0]) - abs(b.uv(*c)[1]) * 0.5)
        top = tops[cx, cz]
        for yy in range(wtop, top + 3):
            out.set(cx, yy, cz, "bricks")
        out.set(cx, top + 3, cz, "brick_wall")
    return out


def level_floor(cells):
    y = mode([ground(*c) for c in cells])
    return {c: y for c in cells}


def shop(b, rng):
    """A Victorian shop: two storeys of brick or render to a parapet, shop glass below,
    a verandah over the footpath on posts."""
    wall, trim = rng.choice(WALLS)
    lv = P.num(b.tags.get("building:levels"))
    out = modern(b, rng, storeys=int(lv) if lv and lv <= 3 else 2, storey=4, wall=wall, pier=trim,
                 glass="glass", accent="glass", roofdeck="smooth_stone")
    bnd = boundary(b.cells)
    door = _door(b, b.cells, bnd, corners(b.cells, bnd))
    floors = level_floor(b.cells)
    verandah(out, b.cells, bnd, floors, door, depth=3, k_roof=4, post="spruce_fence",
             roof_blk="smooth_stone_slab[type=bottom]", floor_blk="smooth_stone")
    return out


BLOCK_WALLS = [("bricks", "smooth_sandstone", "glass"), ("white_concrete", "light_gray_concrete", "glass"),
               ("light_gray_concrete", "white_concrete", "light_blue_stained_glass"),
               ("smooth_sandstone", "cut_sandstone", "glass"), ("mud_bricks", "smooth_sandstone", "glass"),
               ("white_terracotta", "bricks", "glass"), ("white_concrete", "smooth_stone", "light_blue_stained_glass")]


def block(b, rng, H):
    """A mid-rise block under 24 m: the circuit kit's piers, glass bands and parapet."""
    wall, pier, accent = rng.choice(BLOCK_WALLS)
    storey = 3 if b.tags.get("building") in ("apartments", "residential", "house", "terrace") else 4
    storeys = max(1, round(P.blocks(H) / storey))
    return modern(b, rng, storeys=storeys, storey=storey, wall=wall, pier=pier, accent=accent)


TOWER_PAL = [  # (frame, glass, spandrel, base): one structural colour per tower
    ("white_concrete", "light_blue_stained_glass", "light_gray_concrete", "polished_andesite"),
    ("light_gray_concrete", "gray_stained_glass", "gray_concrete", "polished_andesite"),
    ("smooth_quartz", "light_blue_stained_glass", "white_concrete", "smooth_stone"),
    ("smooth_sandstone", "brown_stained_glass", "cut_sandstone", "sandstone"),
    ("black_concrete", "gray_stained_glass", "gray_concrete", "polished_blackstone"),
    ("white_concrete", "cyan_stained_glass", "white_concrete", "polished_diorite"),
    ("bricks", "glass", "smooth_sandstone", "deepslate_bricks"),
]


def tower(b, rng, H):
    """A St Kilda Road tower: piers and spandrels on the face in one structural colour, the
    glass one block back behind them, a double-height glazed lobby on a darker base, lit
    floor slabs, a plant-room crown set back with louvres, a parapet. Cut to a flat roof
    at y 316 if the world is too short (none here is)."""
    out = Out()
    cells = b.cells
    n = len(cells)
    bnd = boundary(cells)
    cor = corners(cells, bnd)
    t = b.tags
    if t.get("building:colour") in ("black", "dark"):
        pal = TOWER_PAL[4]
    elif t.get("building:material") == "glass":
        pal = TOWER_PAL[rng.choice([0, 5, 2])]
    elif t.get("building:material") == "concrete":
        pal = TOWER_PAL[1]
    elif t.get("building:colour") == "white":
        pal = TOWER_PAL[2]
    else:
        pal = TOWER_PAL[rng.choice([0, 1, 1, 2, 3, 3, 5, 6])]
    frame, glass, spandrel, base = pal
    storey = 3 if t.get("building") in ("apartments", "residential") else 4
    y0 = mode([ground(*c) for c in cells])
    nst = max(3, round(P.blocks(H) / storey))
    hb = nst * storey
    if y0 + hb + 6 > P.TOP_Y:
        hb = P.TOP_Y - 6 - y0
        print(f"   {b.id} {b.name}: cut to a flat roof at y {y0 + hb} (real {H:.0f} m)", flush=True)
    lobby = 2 * storey if nst > 6 else storey
    pitch = 4 if storey == 4 else 3
    inset = {}
    for c in bnd:
        o = unit_out(*bnd[c])
        if o:
            q = (c[0] - o[0], c[1] - o[1])
            if q in cells and q not in bnd:
                inset[c] = q
    dist = distance_from(cells, set(bnd))
    rp, _ = P.nearest(ROAD, *b.centre) if ROAD else (None, 0)
    door = min((c for c in bnd if c not in cor), key=lambda c: (c[0] - rp[0]) ** 2 + (c[1] - rp[1]) ** 2,
               default=None) if rp else None
    for (x, z) in cells:
        out.col(x, z, y0, base if (x, z) in bnd else "stone")
        out.set(x, y0, z, base if (x, z) in bnd else "polished_andesite")
        if (x, z) in bnd:
            nx, nz = bnd[x, z]
            u, v = b.uv(x, z)
            along_u = abs(nx * b.axis[1] - nz * b.axis[0]) > abs(nx * b.axis[0] + nz * b.axis[1])
            tt = round(u) if along_u else round(v)
            pier = (x, z) in cor or tt % pitch == 0
            for k in range(1, hb + 1):
                s_k = (k - 1) % storey
                if k <= lobby:
                    blk = base if pier else ("glass" if k < lobby else frame)
                elif pier:
                    blk = frame
                elif s_k == storey - 1:
                    blk = spandrel
                else:
                    blk = None  # glass, one back where it can be
                if blk is None:
                    q = inset.get((x, z))
                    if q:
                        out.set(x, y0 + k, z, "air")
                        out.set(q[0], y0 + k, q[1], glass)
                    else:
                        out.set(x, y0 + k, z, glass)
                else:
                    out.set(x, y0 + k, z, blk)
            out.set(x, y0 + hb + 1, z, frame)  # parapet
            if (x, z) == door:
                for k in (1, 2, 3):
                    out.set(x, y0 + k, z, "air")
        else:
            for k in range(1, hb + 1):
                if (x, y0 + k, z) in out.blocks:  # glass set back here
                    continue
                if k % storey == 0 and k > lobby - 1:
                    lit = (x * 7 + z * 13) % 23 == 0
                    out.set(x, y0 + k, z, "sea_lantern" if lit else "smooth_stone")
                else:
                    out.set(x, y0 + k, z, "air")
            out.set(x, y0 + hb, z, spandrel)  # roof deck
            out.set(x, y0 + hb + 1, z, "air")
    # the crown: a plant room set back three, louvres in its walls
    room = [c for c in cells if dist.get(c, 0) >= 3]
    if len(room) >= 20:
        rb = boundary(set(room))
        for (x, z) in room:
            for k in range(1, 5):
                y = y0 + hb + k
                if (x, z) in rb:
                    blk = "iron_bars" if k in (2, 3) and (x + z) % 2 == 0 else spandrel
                else:
                    blk = "air"
                out.set(x, y, z, blk)
            out.set(x, y0 + hb + 5, z, frame)
        if H >= 50:
            cx, cz = min(room, key=lambda c: (c[0] - b.centre[0]) ** 2 + (c[1] - b.centre[1]) ** 2)
            for k in range(6, 10):
                out.set(cx, y0 + hb + k, cz, "andesite_wall")
            out.set(cx, y0 + hb + 10, cz, "lightning_rod[facing=up]")
    return out


def overhang_ring(out, cells, y, block, n=1):
    """A flat roof's overhang: a ring n out at height y (grian-massing: every roof has one)."""
    ring = dilate(cells, n) - set(cells)
    for (x, z) in ring:
        if (x, z) not in P.FOOT and (x, z) not in P.keepout():
            out.soft_set(x, y, z, block)


def near_water(x, z, ox, oz, reach=14):
    wet = P.water()
    return any((x + ox * k, z + oz * k) in wet for k in range(1, reach))


def boathouse(b, rng):
    """A lake boathouse: cream weatherboard on a bluestone plinth, a red iron roof with a white
    overhang ring, open boat bays toward the lake and a deck over the water's edge."""
    big = len(b.cells) > 1500
    out = house(b, rng, storeys=2, storey=4, walls=("birch_planks", "spruce_planks") if not big else
                ("bricks", "smooth_sandstone"), roof_key="red_iron", ov=1, chimney=False, porch=False)
    cells = b.cells
    bnd = boundary(cells)
    floors = level_floor(cells)
    for (x, z), (nx, nz) in bnd.items():
        o = unit_out(nx, nz)
        if not o or not near_water(x, z, *o):
            continue
        y0 = floors[x, z]
        u, v = b.uv(x, z)
        if round(u + v) % 5 != 0:  # boat bays between posts
            for k in (1, 2, 3):
                out.set(x, y0 + k, z, "air")
        for j in (1, 2, 3):
            cx, cz = x + o[0] * j, z + o[1] * j
            if (cx, cz) in P.FOOT or (cx, cz) in P.keepout():
                break
            out.soft_set(cx, y0, cz, "spruce_planks")
            if j == 3:
                out.soft_set(cx, y0 + 1, cz, "spruce_fence")
    return out


def point(b, rng):
    """The Point: a two-storey glass restaurant on the lake shore under a white flat roof
    with a two-block overhang, a timber deck toward the water."""
    out = modern(b, rng, storeys=2, storey=4, wall="white_concrete", pier="smooth_quartz", glass="glass",
                 accent="glass", roofdeck="smooth_quartz")
    floors = level_floor(b.cells)
    y = max(floors.values()) + 8
    overhang_ring(out, b.cells, y, "smooth_quartz_slab[type=top]", n=2)
    bnd = boundary(b.cells)
    for (x, z), (nx, nz) in bnd.items():
        o = unit_out(nx, nz)
        if o and near_water(x, z, *o, reach=25):
            for j in (1, 2, 3, 4):
                cx, cz = x + o[0] * j, z + o[1] * j
                if not free(cx, cz):
                    break
                out.soft_set(cx, floors[x, z], cz, "spruce_planks")
    return out


def pavilion(b, rng, roof_key="iron", walls=("bricks", "smooth_sandstone")):
    """A park pavilion or club: brick on bluestone under an iron roof with a deep eave and a
    verandah toward the ground it serves."""
    lv = P.num(b.tags.get("building:levels"))
    return house(b, rng, storeys=int(lv) if lv and lv <= 3 else 1, storey=4, walls=walls, roof_key=roof_key,
                 ov=2, chimney=False, porch=True, porch_depth=3, gentle=True)


def church(b, rng, H):
    """A bluestone church: tall nave walls under a steep slate roof, a square tower with a
    pyramid spire at the end nearest the street."""
    out = house(b, rng, storeys=2, storey=5, walls=("deepslate_bricks", "smooth_sandstone"), roof_key="slate",
                ov=1, hipped=False, gentle=False, chimney=False, porch=False)
    cells = b.cells
    if "temple" in b.name.lower() or len(cells) < 120:
        return out
    rp, _ = P.nearest(ROAD, *b.centre) if ROAD else (None, 0)
    us = {c: b.uv(*c)[0] for c in cells}
    end = max(cells, key=lambda c: us[c]) if not rp or b.uv(*rp)[0] > 0 else min(cells, key=lambda c: us[c])
    tw = {c for c in cells if abs(c[0] - end[0]) <= 2 and abs(c[1] - end[1]) <= 2}
    if len(tw) < 9:
        return out
    y0 = mode([ground(*c) for c in tw])
    th = max(18, round(P.blocks(H))) if H else 22
    tb = boundary(tw)
    for (x, z) in tw:
        for y in range(y0 + 1, y0 + th):
            out.set(x, y, z, ("deepslate_bricks" if (y - y0) % 6 else "smooth_sandstone") if (x, z) in tb else "air")
        if (x, z) in tb and (x + z) % 2 == 0:
            out.set(x, y0 + th - 3, z, "iron_bars")  # the belfry
    cx = (min(c[0] for c in tw) + max(c[0] for c in tw)) / 2
    cz = (min(c[1] for c in tw) + max(c[1] for c in tw)) / 2
    for (x, z) in tw:
        r = max(abs(x - cx), abs(z - cz))
        for y in range(y0 + th, y0 + th + round(2.2 * (3 - r))):
            out.set(x, y, z, "deepslate_tiles")
    out.set(round(cx), y0 + th + 7, round(cz), "lightning_rod[facing=up]")
    return out


def msac(b, rng, H):
    """The Melbourne Sports and Aquatic Centre: a long hall under a run of white barrel
    vaults across its width, glass to the lake side with white mullions, a blue band under
    the eave, white panels elsewhere, a lit roof underside, and the 50 m pool inside."""
    out = Out()
    cells = b.cells
    bnd = boundary(cells)
    floors = segment_floors(b, 60, pick=mode)
    yf = mode(list(floors.values()))
    eave = round(P.blocks(8))
    crown = round(P.blocks(H or 13))
    bay = P.blocks(30)
    lake = (P.LAKESIDE_CENTRE[0] + 400 - b.centre[0], 0.0)  # the lake lies east
    tops = {}
    for c in cells:
        u, _ = b.uv(*c)
        f = ((u / bay) % 1.0) * 2 - 1
        tops[c] = yf + eave + round((crown - eave) * math.sqrt(max(0.0, 1 - f * f)))
    dist = distance_from(cells, set(bnd))
    us = [b.uv(*c)[0] for c in cells]
    uc = (min(us) + max(us)) / 2
    pool = {c for c in cells if abs(b.uv(*c)[0] - uc) <= P.blocks(25) and abs(b.uv(*c)[1]) <= P.blocks(12.5)
            and dist.get(c, 0) > 6}
    deck = dilate(pool, 2) - pool
    for (x, z) in cells:
        y0 = floors[x, z]
        edge = (x, z) in bnd
        if (x, z) in pool:
            out.col(x, z, y0 - 3, "stone")
            out.set(x, y0 - 3, z, "light_blue_concrete" if round(b.uv(x, z)[1]) % 3 else "blue_concrete")
            out.set(x, y0 - 2, z, "water")
            out.set(x, y0 - 1, z, "water")
            out.set(x, y0, z, "water")
        else:
            out.col(x, z, y0, "smooth_stone" if edge else "stone")
            out.set(x, y0, z, "smooth_stone" if edge else ("smooth_quartz" if (x, z) in deck
                                                             else "polished_andesite"))
        top = tops[x, z]
        if edge:
            nx, nz = bnd[x, z]
            to_lake = nx * lake[0] > 0
            u, v = b.uv(x, z)
            t = round(u) + round(v)
            for y in range(y0 + 1, top + 1):
                k = y - y0
                if k == eave - 1:
                    blk = "light_blue_concrete"
                elif k >= eave:
                    blk = "white_concrete"
                elif to_lake:
                    blk = "white_concrete" if t % 5 == 0 or k == 1 else "glass"
                else:
                    blk = "glass" if k in (2, 3) and t % 5 else "white_concrete"
                out.set(x, y, z, blk)
        else:
            for y in range(y0 + 1, top):
                out.set(x, y, z, "air")
            out.set(x, top, z, "white_concrete" if (x * 5 + z * 3) % 29 else "glass")
            if (x * 7 + z * 11) % 41 == 0:
                out.set(x, top - 1, z, "sea_lantern")
    # the vaults' ridge lines and the eave overhang
    for c, y in tops.items():
        u, _ = b.uv(*c)
        if abs(((u / bay) % 1.0) - 0.5) < 0.5 / bay:
            out.set(c[0], y, c[1], "smooth_quartz")
    overhang_ring(out, cells, yf + eave, "light_gray_concrete", n=1)
    return out


def flat_canopy(b, rng, H):
    """building=roof: a white flat roof on slim posts at its mapped height."""
    out = Out()
    bnd = boundary(b.cells)
    cor = corners(b.cells, bnd)
    y0 = mode([ground(*c) for c in b.cells])
    h = max(5, round(P.blocks(H or 5)))
    for (x, z) in b.cells:
        post = (x, z) in cor or ((x, z) in bnd and (x + z) % 8 == 0)
        if post:
            out.col(x, z, y0, "stone")
            out.set(x, y0, z, "smooth_stone")
            for y in range(y0 + 1, y0 + h):
                out.set(x, y, z, "andesite_wall")
        out.set(x, y0 + h, z, "light_gray_concrete" if (x, z) in bnd else "white_concrete")
    return out


def temp_stand(b, rng):
    """A race-week stand: scaffold rows facing the lap, clad in white at the sides and back;
    the long stands by the straight and turn 1 under a flat white roof."""
    covered = b.name.startswith(("Fangio", "Brabham"))
    out = stand(b, rng, covered=covered, target=b.target, seat=b.seat, per_cell=False, headroom=6, scaffold=True)
    bnd = boundary(b.cells)
    for (x, y, z), blk in list(out.blocks.items()):
        if (x, z) in bnd and blk == "light_gray_concrete":
            out.blocks[x, y, z] = "white_concrete"
    return out


def pit_roof_letters(out, b):
    """MELBOURNE in blue on the pit roof (the photos), reading from the straight."""
    top = {}
    for (x, y, z), blk in out.blocks.items():
        if (x, z) in b.cells and blk != "air":
            top[x, z] = max(top.get((x, z), -999), y)
    if not top:
        return
    yr = mode(list(top.values()))
    bnd = boundary(b.cells)
    roof_cells = {c for c, y in top.items() if abs(y - yr) <= 1 and c not in bnd}
    fx, fz = b.front
    up = (-fx, -fz)
    rd = (-up[1], up[0])  # right of someone facing the letters' tops: the reading direction
    hit, k = landmarks.lettering("MELBOURNE", roof_cells, rd, up)
    for (x, z) in roof_cells:
        out.set(x, top[x, z], z, "blue_concrete" if (x, z) in hit else "light_gray_concrete")
    print(f"   MELBOURNE on the pit roof at y {yr}, {k} blocks a pixel, {len(hit)} cells", flush=True)


from . import landmarks  # noqa: E402


FEST = {}


def fest_centre():
    """The festival ground's middle: its covered stage."""
    if not FEST:
        st = P.BY_ID[P.FEST_STAGE]
        cs = P._cells(st)
        FEST["c"] = (sum(c[0] for c in cs) / len(cs), sum(c[1] for c in cs) / len(cs))
    return FEST["c"]


def build(b):
    """The blocks of one building."""
    from . import expo as E
    rng = random.Random(b.id)
    k = b.kind
    if k == "pit":
        return pit(b, rng, [P.PIT_CELLS], levels=3, podium=True)
    if k == "biosphere":
        return E.biosphere(b, rng)
    if k == "france":
        return E.france(b, rng)
    if k == "quebec":
        return E.quebec(b, rng)
    if k == "casino_link":
        fr = [o for o in P.load() if o.kind in ("france", "quebec")]
        ys = [mode([ground(*c) for c in o.cells]) for o in fr]
        return E.casino_link(b, rng, max(ys) + round(P.blocks(8)) if ys else ground(*next(iter(b.cells))) + 8)
    if k == "casino_annex":
        return E.expo_block(b, rng, 3, wall="white_concrete", pier="smooth_quartz", accent="light_blue_stained_glass")
    if k == "canada":
        return E.canada(b, rng)
    if k == "tunisia":
        return E.tunisia(b, rng)
    if k == "korea":
        return E.korea(b, rng)
    if k == "jamaica":
        return house(b, rng, storeys=1, storey=round(P.blocks(5)), walls=("white_terracotta", "stripped_birch_log"),
                     roof_key="green_iron", ov=2, hipped=True, chimney=False, porch=False, gentle=False)
    if k == "rotonde":
        return house(b, rng, storeys=1, storey=round(P.blocks(5)), walls=("white_concrete", "light_gray_concrete"),
                     roof_key="iron", ov=1, hipped=True, chimney=False, porch=False, gentle=False)
    if k == "levis":
        return E.levis(b, rng)
    if k == "champlain":
        return E.champlain(b, rng)
    if k == "lighthouse":
        return E.lighthouse(b, rng)
    if k == "pirelli":
        return E.pirelli(b, rng)
    if k == "finish":
        return E.finish_tower(b, rng)
    if k == "boathall":
        if b.name.startswith("Pavillon"):
            return E.expo_block(b, rng, 2, wall="white_concrete", pier="light_gray_concrete", ov=2)
        return E.boathall(b, rng)
    if k == "aquatic":
        return E.expo_block(b, rng, 2, wall="white_concrete", pier="light_gray_concrete",
                            accent="light_blue_stained_glass", ov=2)
    if k == "metro":
        return E.expo_block(b, rng, 1, wall="light_gray_concrete", pier="white_concrete", ov=2)
    if k == "stage":
        return flat_canopy(b, rng, 12)
    if k == "team":
        return team_building(b, rng)
    if k == "tempstand":
        out = stand(b, rng, covered=getattr(b, "covered", False), target=b.target, seat=b.seat, per_cell=False,
                    headroom=6, scaffold=True)
        bnd = boundary(b.cells)
        for (x, y, z), blk in list(out.blocks.items()):
            if (x, z) in bnd and blk == "light_gray_concrete":
                out.blocks[x, y, z] = "white_concrete"
        return out
    if k == "feststand":
        return stand(b, rng, covered=False, target=fest_centre(), per_cell=False, headroom=6,
                     seat="dark_prismarine_stairs")
    if k == "stand":
        return stand(b, rng, covered=True, per_cell=False, headroom=6, seat="stone_brick_stairs")
    y0 = mode([ground(*c) for c in b.cells])
    H = P.height_m(b, y0)
    if k == "pavilion":
        return pavilion(b, rng, roof_key="slate" if b.tags.get("historic") else "iron",
                        walls=("smooth_sandstone", "spruce_planks"))
    if k == "kiosk":
        return E.kiosk(b, rng)
    if k == "church":
        return church(b, rng, H)
    if k == "canopy":
        return flat_canopy(b, rng, H)
    if k == "site":
        return site(b, rng)
    if k == "shed":
        return house(b, rng, storeys=1, storey=3, chimney=False, porch=False, roof_key="iron")
    if k == "house":
        if H and H > 12:
            return block(b, rng, H)
        return house(b, rng)
    if k == "modern":
        if H is None:
            n = len(b.cells)
            H = 7.5 if n < 300 else 11 if n < 1200 else 14
        if H >= P.TOWER_M:
            return tower(b, rng, H)
        return E.expo_block(b, rng, max(1, round(P.blocks(H) / 4)))
    return None
