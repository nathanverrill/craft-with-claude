"""Istanbul Park buildings: blocks for every building, from the plan (zonex).

The kit (houses, service blocks, halls, open stands, gates, masts) is Hungaroring's;
the pit building with its towers and sky-bridge, the membrane-roofed stands and the
seat pattern are Istanbul's own (see the section headed "Istanbul Park"). Each
generator writes a building into an Out: blocks in world coordinates, per column the
floor and the foundation block; tile.py cuts tiles, adds foundations down to the
ground and cuts away ground above the roof line.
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

SEATS = P.STAND_SEATS


def stand(b, rng, covered, target=None, seat=None, rake=0.5, headroom=5):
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
        for y in range(y0 + 1, y0 + 4):
            out.set(x, y, z, "dark_oak_log" if post else "air")
        out.set(x, y0 + 4, z, "dark_oak_slab[type=bottom]" if (x, z) in bnd else "dark_oak_planks")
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

HALL_WALLS = [("light_gray_concrete", "blue_concrete"), ("white_concrete", "gray_concrete"),
              ("smooth_stone", "light_blue_concrete"), ("light_gray_concrete", "red_concrete"),
              ("white_concrete", "cyan_terracotta"), ("polished_andesite", "white_concrete"),
              ("light_gray_concrete", "green_terracotta")]
HALL_ROOFS = [("light_gray_concrete", "smooth_stone_slab"), ("gray_concrete", "andesite_slab"),
              ("polished_andesite", "polished_andesite_slab")]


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


# -- Istanbul Park: the pit building, its towers and the sky-bridge (zonex) ---------------
#
# One sentence: a long white pit building with a dark glass band, two 37 m towers
# at its ends crowned with white six-pointed canopies and joined high up by a glazed
# sky-bridge over the pit lane. Mass white concrete / dark glass, edge smooth quartz,
# accent a single red line per level. Symmetric about the middle of the straight.

QUARTZ, CALCITE, WHITE, LGREY = "smooth_quartz", "calcite", "white_concrete", "light_gray_concrete"
GLASS_RAMP = ["light_blue_stained_glass", "light_gray_stained_glass", "gray_stained_glass", "black_stained_glass"]
RED = "red_concrete"


def _pit_frame():
    """The straight's frame from the pit lane: unit vector along it (east), the
    normal into the paddock, and a point on the lane's centre line."""
    pts = [c for c in P.PIT_CELLS if 16300 <= c[0] <= 16720]
    n = len(pts)
    mx, mz = sum(p[0] for p in pts) / n, sum(p[1] for p in pts) / n
    sxx = sum((p[0] - mx) ** 2 for p in pts)
    sxz = sum((p[0] - mx) * (p[1] - mz) for p in pts)
    ux, uz = sxx, sxz
    L = math.hypot(ux, uz)
    ux, uz = ux / L, uz / L
    nx, nz = uz, -ux  # north of the lane (into the paddock)
    return (ux, uz), (nx, nz), (mx + 0.5, mz + 0.5)


def _uv(frame, x, z):
    (ux, uz), (nx, nz), (ox, oz) = frame
    dx, dz = x + 0.5 - ox, z + 0.5 - oz
    return dx * ux + dz * uz, dx * nx + dz * nz


def _xz(frame, u, v):
    (ux, uz), (nx, nz), (ox, oz) = frame
    return ox + u * ux + v * nx, oz + u * uz + v * nz


def _floors_along(cells, frame, step, front_v):
    """One floor per `step` metres along the straight: rage's pit lane surface in front
    of the section when his plan exists, else the commonest ground under its front."""
    rage = P.rage_surface()
    secs = {}
    for c in cells:
        u, v = _uv(frame, *c)
        secs.setdefault(math.floor(u / step), []).append((c, v))
    floors = {}
    for _, cs in secs.items():
        ys = []
        for (x, z), v in cs:
            if v < front_v + P.blocks(4):
                for k in range(1, 8):
                    q = (round(x - frame[1][0] * k), round(z - frame[1][1] * k))
                    if q in rage and q not in cells:
                        ys.append(rage[q][0])
                        break
        if not ys:
            ys = [ground(*c) for c, v in cs if v < front_v + P.blocks(8)] or [ground(*c) for c, _ in cs]
            y = mode(ys)
        else:
            y = median(ys)
        for c, _ in cs:
            floors[c] = y
    return floors


def _star(dx, dz, R, phase):
    """Inside a six-pointed star of outer radius R: (inside, d / r(theta), ridge closeness)."""
    d = math.hypot(dx, dz)
    th = math.atan2(dz, dx) - phase
    c6 = math.cos(6 * th)
    r = R * (0.58 + 0.42 * c6)
    return d <= r, (d / r if r else 1), c6


def tower_blocks(out, cells, frame, y0, H, bridge_h):
    """A 37 m tower: a body that flares as it rises (inset 2 at the foot, 1 to a third
    of the height, full above: an open colonnade at its foot), smooth quartz pilasters
    two thick on the corners, a calcite step, dark glass panels shading toward the
    corners with a glowing core up the middle of each face, a floor line every 4 m,
    a red line under the bridge, and a white six-pointed canopy from the roof to the
    full height."""
    us = [_uv(frame, *c)[0] for c in cells]
    vs = [_uv(frame, *c)[1] for c in cells]
    cu, cv = (min(us) + max(us)) / 2, (min(vs) + max(vs)) / 2
    half = min(max(us) - min(us), max(vs) - min(vs)) / 2
    body_top = y0 + H - round(P.blocks(7))  # roof deck; the canopy rises the last 7 m
    storey = max(3, round(P.blocks(4)))
    din = distance_from(set(cells), set(boundary(set(cells))))
    for (x, z) in cells:
        u, v = _uv(frame, x, z)
        tu, tv = u - cu, v - cv
        m = max(abs(tu), abs(tv))
        s = abs(tv) if abs(tu) >= abs(tv) else abs(tu)  # along the face, from its middle
        d = din.get((x, z), 0.0)
        out.col(x, z, y0, "smooth_stone")
        out.set(x, y0, z, QUARTZ if d < 1 else "polished_andesite")
        for y in range(y0 + 1, body_top + 1):
            h = y - y0
            inset = 2 if h <= H / 4 else 1 if h <= H / 2.2 else 0
            if d < inset:  # outside the body here: the colonnade under the flare
                pier = s > m - 2.5
                out.set(x, y, z, QUARTZ if pier and h <= H / 4 and d >= inset - 1 else "air")
                continue
            if d < inset + 1.5:  # the face
                if y == body_top:
                    blk = QUARTZ
                elif s > m - 1.5 - inset:
                    blk = QUARTZ  # pilaster, two thick with the corner
                elif s > m - 2.5 - inset:
                    blk = CALCITE
                elif h == bridge_h - 1:
                    blk = RED
                elif h % storey == 0:
                    blk = LGREY if s >= 1.5 else "sea_lantern"
                elif s < 1.5:
                    blk = "light_blue_stained_glass"  # the core, lit from within
                else:
                    t = (s - 1.5) / max(1.0, m - inset - 4.0)
                    blk = GLASS_RAMP[min(3, 1 + int(t * 3))]
                out.set(x, y, z, blk)
            elif d < inset + 2.5 and s < 1.5 and h % storey != 0:
                out.set(x, y, z, "sea_lantern")  # the glow behind the core
            elif h % storey == 0:
                out.set(x, y, z, "smooth_stone")
            else:
                out.set(x, y, z, "air")
    # the canopy: six points on the tower's diagonals and axes, white over calcite,
    # quartz ribs to the points and a quartz rim; a lantern ring under it
    R = half + P.blocks(1)
    phase = math.atan2(frame[0][1], frame[0][0])
    peak = y0 + H
    rise = peak - body_top - 1
    tops = {}
    ri = math.ceil(R) + 2
    cx, cz = _xz(frame, cu, cv)
    for dx in range(-ri, ri + 1):
        for dz in range(-ri, ri + 1):
            x, z = math.floor(cx + dx), math.floor(cz + dz)
            inside, q, c6 = _star(x + 0.5 - cx, z + 0.5 - cz, R, phase)
            if not inside:
                continue
            hh = body_top + 1 + round(rise * (1 - q) ** 0.8)
            tops[x, z] = (hh, q, c6)
    for (x, z), (hh, q, c6) in tops.items():
        low = min([tops[n][0] for n in ((x + 1, z), (x - 1, z), (x, z + 1), (x, z - 1)) if n in tops] + [hh])
        if q > 0.86:
            blk = QUARTZ
        elif c6 > 0.93:
            blk = QUARTZ  # a rib to a point
        elif c6 < -0.3:
            blk = CALCITE  # the shaded valley between two points
        else:
            blk = WHITE
        for y in range(min(low + 1, hh), hh + 1):
            out.set(x, y, z, blk)
        for y in range(body_top + 1, min(low + 1, hh)):
            out.set(x, y, z, "air")
    # the mast at the middle, and a lit ring on the roof deck under the canopy
    mx, mz = math.floor(cx), math.floor(cz)
    for y in range(body_top + 1, peak):
        out.set(mx, y, mz, "quartz_pillar[axis=y]")
    out.set(mx, peak, mz, "lightning_rod[facing=up]")
    for k in range(12):
        a = k * math.pi / 6
        x, z = math.floor(cx + math.cos(a) * half * 0.5), math.floor(cz + math.sin(a) * half * 0.5)
        if (x, z) in tops:
            out.set(x, body_top + 1, z, "lantern[hanging=false]")


GARAGE_OPEN = True  # garage doors to the pit lane open to the slab (5 of air); False: the old 4 under a lintel


def pit_istanbul(b, rng):
    """The pit building, its two towers and the sky-bridge between them, as one design.
    Strip (garage side, from the pit lane face back), heights from the garage floor:
      h 1-5   garages, 10 m bays: quartz piers, doors 5 high open to the pit lane,
              tool walls at the back, a door to the paddock every bay
      h 6     slab; a red line along its pit-lane edge
      h 7-10  Paddock Club: glass to the pit lane, the dark glass band to the paddock
      h 11    roof terrace, quartz parapet; white pyramid pavilions mirrored about the
              middle of the straight (the photos' tents)
    Wings (the blocks reaching into the paddock at both ends): three storeys under a
    pale roof with plant on it. Towers: tower_blocks. Bridge: from tower to tower at
    the towers' fifth storey, over the pit lane's garage side, a slight arch, a glazed
    gallery under a white roof, a red line under the deck, pillars on the terrace."""
    out = Out()
    frame = _pit_frame()
    tower_cells = [{c for c in P._cells(P.BY_ID[t]) if P.in_box(*c)} for t in P.TOWERS]
    tower_all = set().union(*tower_cells)
    cells = set(b.cells)
    uv = {c: _uv(frame, *c) for c in cells}
    front_v = min(v for _, v in uv.values())
    STRIP = front_v + P.blocks(36)
    floors = _floors_along(cells, frame, P.blocks(20), front_v)
    # the front and back of the strip at each u (metre rows)
    rows = {}
    for c, (u, v) in uv.items():
        if v <= STRIP:
            r = rows.setdefault(round(u), [v, v])
            r[0], r[1] = min(r[0], v), max(r[1], v)
    us = [u for u, _ in uv.values()]
    umin, umax = min(us), max(us)
    umid = (umin + umax) / 2
    bnd = boundary(cells)
    bay = max(4, round(P.blocks(10)))
    st = [s for s in [cells - tower_all]][0]
    wing = {c for c in st if uv[c][1] > STRIP}
    strip = st - wing
    wing_b = boundary(wing)
    strip_b = boundary(strip)
    for (x, z) in strip:
        y0 = floors[x, z]
        u, v = uv[x, z]
        r = rows.get(round(u), [front_v, STRIP])
        front = (x, z) in strip_b and v < r[0] + 1.5
        back = (x, z) in strip_b and v > r[1] - 1.5
        end = (x, z) in strip_b and not front and not back
        k = round(abs(u - umid))  # symmetric about the middle
        pier = k % bay in (0, 1)
        out.col(x, z, y0, "smooth_stone" if (x, z) in strip_b else "stone")

        def put(h, blk):
            out.set(x, y0 + h, z, blk)
        put(0, LGREY)
        for h in range(1, 6):
            if end:
                blk = QUARTZ if h == 5 or pier else WHITE
            elif front:
                # doors open full height to the slab: 5 of air for a rider (rage-istanbul_park, finishing
                # pass; the quartz lintel at h 5 left 4), the red line at h 6 is the head
                blk = QUARTZ if pier or (h == 5 and not GARAGE_OPEN) else "air"
            elif back:
                blk = QUARTZ if pier or h == 5 else ("air" if k % bay == bay // 2 and h <= 3 else WHITE)
            elif pier and v < r[0] + 3:
                blk = LGREY  # the bay partition, its first metres
            elif v > r[1] - 4 and k % bay in (3, 4, 6, 7) and h <= 2:
                blk = "gray_concrete" if h == 1 else "polished_andesite"  # benches and tool walls
            else:
                blk = "air"
            put(h, blk)
        lamp = not front and not back and k % 5 == 2 and int(v) % 6 == 3
        put(6, RED if front else QUARTZ if (back or end) else ("sea_lantern" if lamp else "smooth_stone"))
        for h in range(7, 11):
            if end:
                blk = QUARTZ if h == 10 else CALCITE if pier else "gray_stained_glass"
            elif front:
                blk = QUARTZ if h == 10 or (pier and k % (bay * 2) in (0, 1)) else "glass"
            elif back:
                # the dark band: quartz outline, a calcite step, the glass darkening downward
                blk = QUARTZ if h == 10 else CALCITE if pier else GLASS_RAMP[min(3, 11 - h)]
            else:
                blk = "air"
            put(h, blk)
        put(11, QUARTZ if (x, z) in strip_b else ("sea_lantern" if lamp else "smooth_stone"))
        put(12, "smooth_quartz_slab[type=bottom]" if (x, z) in strip_b else "air")
        for h in range(13, 15):
            put(h, "air")
    # roof-terrace pavilions, mirrored: white pyramids on quartz posts
    tent = P.blocks(9)
    for side in (-1, 1):
        for off in (P.blocks(27), P.blocks(82), P.blocks(137)):
            uc = umid + side * off
            if any(abs(uc - _uv(frame, *next(iter(tc)))[0]) < 30 for tc in tower_cells):
                continue
            r = rows.get(round(uc))
            if not r:
                continue
            vc = (r[0] + r[1]) / 2
            for (x, z) in strip:
                u, v = uv[x, z]
                du, dv = abs(u - uc), abs(v - vc)
                if du > tent / 2 or dv > tent / 2:
                    continue
                y0 = floors[x, z] + 11
                m = max(du, dv)
                corner = du > tent / 2 - 1 and dv > tent / 2 - 1
                for h in (1, 2):
                    out.set(x, y0 + h, z, QUARTZ if corner else "air")
                hh = 3 + int((tent / 2 - m) / 1.2)
                out.set(x, y0 + hh, z, QUARTZ if m > tent / 2 - 1 else WHITE if (du > dv) == (u > uc) else CALCITE)
                for h in range(3, hh):
                    out.set(x, y0 + h, z, "air")
                if m < 1:
                    out.set(x, y0 + 1, z, "white_carpet")
    # wings: three storeys, pale roof, ribbon windows
    if wing:
        wfl = {}
        for c in wing:
            wfl[c] = floors[c]
        for (x, z) in wing:
            y0 = wfl[x, z]
            u, v = uv[x, z]
            edge = (x, z) in wing_b
            out.col(x, z, y0, "smooth_stone" if edge else "stone")
            out.set(x, y0, z, LGREY)
            t = round(u) if abs(wing_b.get((x, z), (0, 1))[1]) >= abs(wing_b.get((x, z), (1, 0))[0]) else round(v)
            for h in range(1, 15):
                if edge:
                    s = h % 5
                    if h == 14 or t % 8 == 0:
                        blk = QUARTZ
                    elif h % 5 == 0:
                        blk = RED if h == 5 else LGREY
                    elif s in (2, 3):
                        blk = "gray_stained_glass" if s == 2 else "black_stained_glass"
                    else:
                        blk = WHITE
                else:
                    blk = "smooth_stone" if h % 5 == 0 else "air"
                out.set(x, y0 + h, z, blk)
            out.set(x, y0 + 15, z, QUARTZ if edge else "smooth_sandstone")
            out.set(x, y0 + 16, z, "smooth_quartz_slab[type=bottom]" if edge else "air")
        roof_clutter(out, wing, wing_b, max(wfl.values()) + 16, rng, max(1, len(wing) // 300))
    # the towers
    H = round(P.blocks(P.TOWER_M))
    bridge_h = round(P.blocks(22))
    tfl = []
    for tc in tower_cells:
        y0 = mode([floors.get(c, ground(*c)) for c in tc if c in floors] or [ground(*c) for c in tc])
        tfl.append(y0)
        tower_blocks(out, tc & cells, frame, y0, H, bridge_h)
    # the sky-bridge: deck level from the higher tower, a slight arch
    deck0 = max(tfl) + bridge_h
    tus = [sorted(_uv(frame, *c)[0] for c in tc) for tc in tower_cells]
    tvs = [min(_uv(frame, *c)[1] for c in tc) for tc in tower_cells]
    (wa, wb), (ea, eb) = sorted([(t[0], t[-1]) for t in tus])
    ua, ub = wb - P.blocks(8), ea + P.blocks(8)  # into each tower's front corner by 8 m
    vfront = min(tvs)
    fronts = {}
    for c in strip:
        u, v = uv[c]
        fronts[round(u)] = min(fronts.get(round(u), 1e9), v)
    V0, V1 = vfront - P.blocks(9), max(fronts.values()) + P.blocks(1.5)
    span = ub - ua
    keep = P.keepout()
    lap_band = P._band(P.LAP_CELLS, P.LAP_HALF + P.CLEAR)
    lo = int(math.floor(min(_xz(frame, ua, V0)[0], _xz(frame, ub, V1)[0], _xz(frame, ua, V1)[0]))) - 2
    hi = int(math.ceil(max(_xz(frame, ub, V0)[0], _xz(frame, ub, V1)[0], _xz(frame, ua, V0)[0]))) + 2
    zlo = int(math.floor(min(_xz(frame, u, v)[1] for u in (ua, ub) for v in (V0, V1)))) - 2
    zhi = int(math.ceil(max(_xz(frame, u, v)[1] for u in (ua, ub) for v in (V0, V1)))) + 2
    extra = {}
    pillar_step = P.blocks(40)
    for x in range(lo, hi + 1):
        for z in range(zlo, zhi + 1):
            u, v = _uv(frame, x, z)
            if not (ua <= u <= ub and V0 <= v <= V1) or (x, z) in lap_band:
                continue
            t = (u - ua) / span
            arch = round(P.blocks(2.5) * (1 - (2 * t - 1) ** 2))
            yd = deck0 + arch
            edge = v < V0 + 1 or v > V1 - 1
            endz = min(u - ua, ub - u) < P.blocks(30)
            k = round(abs(u - umid))
            mull = k % 6 == 0
            if (x, z) in keep:
                extra[x, z] = yd - 2
            out.set(x, yd - 1, z, RED if edge else LGREY)
            if endz:  # deeper at the ends, thinner at mid-span
                out.set(x, yd - 2, z, QUARTZ if edge else LGREY)
            out.set(x, yd, z, QUARTZ if edge else "polished_andesite")
            for h in (1, 2, 3):
                if edge:
                    blk = QUARTZ if mull else ("glass" if h < 3 else "light_blue_stained_glass")
                else:
                    blk = "air"
                out.set(x, yd + h, z, blk)
            out.set(x, yd + 4, z, QUARTZ if edge else ("sea_lantern" if k % 12 == 6 and abs(v - (V0 + V1) / 2) < 1 else WHITE))
            # pillars on the terrace, mirrored about the middle, between the pavilions
            pk = abs(u - umid) % pillar_step
            if (min(pk, pillar_step - pk) < 1.0 and (x, z) in strip and v < fronts.get(round(u), -9) + 2.0
                    and not endz):
                for y in range(floors[x, z] + 12, yd - 1):
                    out.set(x, y, z, QUARTZ if y > yd - 4 else CALCITE if y > yd - 7 else WHITE)
    # where the bridge meets each tower: open the face at the gallery levels
    for tc in tower_cells:
        for (x, z) in tc:
            u, v = _uv(frame, x, z)
            if V0 + 1 <= v <= V1 - 1 and ua <= u <= ub:
                t = (u - ua) / span
                yd = deck0 + round(P.blocks(2.5) * (1 - (2 * t - 1) ** 2))
                for h in (1, 2, 3):
                    if out.blocks.get((x, yd + h, z), "air") != "air":
                        out.set(x, yd + h, z, "air")
                out.set(x, yd, z, "polished_andesite")
    out.extra = extra
    return out


# -- covered stands under white membrane bays (the main grandstand) ---------------------------

def stand_pattern(b, out, base_seat="light_blue_terracotta"):
    """The photos' seat scheme on every stand: blue seat rows with a row of tulip-like
    motifs in orange with a dark heart, one every 16 m along the stand."""
    us = [b.uv(*c)[0] for c in b.cells]
    vs = [b.uv(*c)[1] for c in b.cells]
    umin, umax, vmin, vmax = min(us), max(us), min(vs), max(vs)
    n = max(1, int((umax - umin) // P.blocks(16)))
    step = (umax - umin) / n
    vc, vr = (vmin + vmax) / 2, (vmax - vmin) * 0.36
    for (x, y, z), blk in list(out.blocks.items()):
        if "_stairs[" not in blk or blk.startswith("stone_brick_stairs"):
            continue
        u, v = b.uv(x, z)
        k = (u - umin) / step
        du = (k - math.floor(k) - 0.5) * step
        q = (du / P.blocks(5.5)) ** 2 + ((v - vc) / max(1.0, vr)) ** 2
        facing = blk[blk.index("["):]
        if q < 0.12:
            out.set(x, y, z, "polished_blackstone_stairs" + facing)
        elif q < 1.0 and not (abs(du) < 0.8 and q > 0.5):  # the petals, split at the top
            out.set(x, y, z, ("smooth_red_sandstone_stairs" if q < 0.6 else "red_sandstone_stairs") + facing)
        else:
            out.set(x, y, z, base_seat)


def membrane_stand(b, rng, headroom=7):
    """A covered stand whose flat roof becomes white membrane bays, 9 m each: quartz
    ribs at the bay lines, each bay rising to a ridge, the west-facing slope in calcite
    (baked shading, the sun from the south-east), a quartz fascia with one red line."""
    out = stand(b, rng, covered=True, headroom=headroom)
    stand_pattern(b, out)
    fx, fz = b.front
    bnd = boundary(b.cells)
    roof = {}
    for (x, y, z), blk in out.blocks.items():
        if blk in ("white_concrete", "light_gray_concrete", "sea_lantern") and y > roof.get((x, z), -999):
            roof[x, z] = y
    BAY = P.blocks(9)
    RISE = 2
    front = {c for c, (nx, nz) in bnd.items() if nx * fx + nz * fz > 0.35}
    for (x, z), ry in roof.items():
        u = b.uv(x, z)[0]
        t = (u / BAY) % 1.0
        bump = round(RISE * (1 - abs(2 * t - 1)))
        if (x, z) in bnd:
            out.set(x, ry, z, QUARTZ)
            if (x, z) in front:
                out.set(x, ry - 1, z, RED if (x + z) % 2 == 0 else QUARTZ)
            continue
        if bump == 0:
            out.set(x, ry, z, QUARTZ)  # the rib
            continue
        out.set(x, ry, z, "air" if (x * 5 + z * 11) % 37 else "sea_lantern")
        slope_west = (t < 0.5) == (b.axis[0] > 0)
        out.set(x, ry + bump, z, CALCITE if slope_west and bump < RISE else WHITE)
        if bump > 1:
            out.set(x, ry + bump - 1, z, "air")
    return out


def build(b):
    """The blocks of one building."""
    rng = random.Random(b.id)
    k = b.kind
    if k == "pit":
        return pit_istanbul(b, rng)
    if k == "mainstand":
        return membrane_stand(b, rng, headroom=7)
    if k == "roofstand":
        return membrane_stand(b, rng, headroom=6)
    if k == "stand":
        out = stand(b, rng, covered=False)
        stand_pattern(b, out)
        return out
    if k == "modern":
        return modern(b, rng, storeys=1 if len(b.cells) < 250 else 2)
    if k == "hall":
        return hall(b, rng, height=5 if b.dist > 300 else None)
    if k == "shed":
        return house(b, rng, storeys=1, storey=3, walls=rng.choice(["white_concrete", "white_terracotta",
                                                                    "light_gray_concrete", "smooth_sandstone"]),
                     chimney=False)
    if k == "canopy":
        return canopy(b, rng)
    if k == "gate":
        return gate(b, rng)
    if k == "lightmast":
        return light_mast(b, rng)
    if k == "phonemast":
        return phone_mast(b, rng)
    if k == "tower":
        return tower(b, rng)
    return None
