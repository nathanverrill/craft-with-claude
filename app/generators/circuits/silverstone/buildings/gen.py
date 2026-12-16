"""Silverstone buildings: blocks for every building, from the plan (zonex; kit after Suzuka's).

Each generator writes a building into Out: blocks {(x, y, z): block} in world
coordinates, from its floor up (air inside), per column the floor y and its
foundation block, street furniture stacked on the ground, and `extra` - the
columns over the keep-out a building may still use from a given y up (the Wing's
roof overhang, the bridge decks). `tile.py` cuts a tile out of all of them,
moves each building by the difference between its pad and the ground synn0 laid,
adds foundations and cuts away ground above the floor.

The kit, recoloured per plot by roles (mass, edge, accent):
  wing      the Silverstone Wing (the focal point; below)
  stand     grandstand rows rising 1 in 2, seats in the photo's colour, white roof on
            a back wall with a dark edge line, racing-green end walls
  oldpits   the old National pits: a row of garage bays with a box floor of dark
            glass over them and a viewing terrace on the roof
  hangar    the WW2 T2 hangar (Silverstone Museum): ribbed dark cladding, a pale
            low-pitched roof, giant door panels at both ends, a glazed entrance
  clubhouse the BRDC clubhouse: white and glass, a racing-green band
  bridge    the decks of the bridges (rage builds supports and clearance)
  modern    circuit and tech-park buildings: white, piers, dark glass bands, flat roof
  hotel     the Hilton: white blocks, window bands, its parts at their own levels
  factory   sheds: ribbed pale walls, high windows, roller doors, low roof
  house     farmhouses and cottages: limestone, ironstone or brick under slate or tile
  barn      dark timber barns under grey sheet roofs
  shed      one-storey outbuildings
"""
import heapq
import math
import random

from . import plan as P

DIRS = {(0, -1): "north", (0, 1): "south", (1, 0): "east", (-1, 0): "west"}
OPP = {"north": "south", "south": "north", "east": "west", "west": "east"}
N4 = list(DIRS)

EDGE = "polished_deepslate"
DARK_GLASS = "gray_stained_glass"
ACCENT = "green_concrete"
MASS = "white_concrete"


def cardinal(vx, vz):
    if abs(vx) >= abs(vz):
        return "east" if vx > 0 else "west"
    return "south" if vz > 0 else "north"


def boundary(cells):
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
    out = set()
    for (x, z) in bnd:
        outs = [(dx, dz) for dx, dz in N4 if (x + dx, z + dz) not in cells]
        if any(a[0] * b[0] + a[1] * b[1] == 0 for a in outs for b in outs if a != b):
            out.add((x, z))
    return out


def distance_from(cells, sources):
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


def unit(nx, nz):
    ox, oz = (1 if nx > 0 else -1 if nx < 0 else 0), (1 if nz > 0 else -1 if nz < 0 else 0)
    if ox and oz:
        ox, oz = (ox, 0) if abs(nx) >= abs(nz) else (0, oz)
    return ox, oz


def rows(h_m):
    """Blocks for a height in metres."""
    return max(1, round(P.blocks(h_m)))


class Out:
    def __init__(self):
        self.blocks = {}
        self.cols = {}  # (x, z) -> (floor y, foundation block)
        self.on_ground = {}  # (x, z) -> blocks stacked on the real ground
        self.extra = {}  # (x, z) -> lowest y usable over the keep-out
        self.no_delta = False

    def set(self, x, y, z, block):
        if y <= P.TOP_Y:
            self.blocks[x, y, z] = block

    def col(self, x, z, floor, found):
        self.cols[x, z] = (floor, found)


def facing_t(b, x, z, nx, nz):
    """The coordinate along a wall: u on the long sides, v on the ends."""
    u, v = b.uv(x, z)
    along_u = abs(nx * b.axis[1] - nz * b.axis[0]) > abs(nx * b.axis[0] + nz * b.axis[1])
    return round(u) if along_u else round(v)


# -- roofs ------------------------------------------------------------------------------

SLATE = ("deepslate_tile_stairs", "deepslate_tiles", "deepslate_tile_slab")
CLAY = ("granite_stairs", "terracotta", "granite_slab")
BROWN_TILE = ("mud_brick_stairs", "mud_bricks", "mud_brick_slab")
GREY_METAL = ("stone_stairs", "smooth_stone", "smooth_stone_slab")
WHITE_METAL = ("quartz_stairs", "smooth_quartz", "smooth_quartz_slab")
DARK_METAL = ("polished_deepslate_stairs", "polished_deepslate", "polished_deepslate_slab")
ROOF_BY_HUE = {"dark": DARK_METAL, "grey": GREY_METAL, "light": GREY_METAL, "white": WHITE_METAL,
               "blue": ("dark_prismarine_stairs", "dark_prismarine", "dark_prismarine_slab"),
               "green": ("prismarine_brick_stairs", "prismarine_bricks", "prismarine_brick_slab"),
               "brown": BROWN_TILE, "red": CLAY, "orange": CLAY,
               "yellow": ("smooth_sandstone_stairs", "smooth_sandstone", "smooth_sandstone_slab")}


def roof_of(b, default):
    hue = b.colour
    return ROOF_BY_HUE.get(hue, default) if hue else default


def gable_roof(out, b, cells, bnd, wtop, tiles, hipped, gentle):
    """Roof over `cells` from eave height wtop: gabled along the long axis, or hipped.
    gentle: half a block of rise per cell (slabs); else a block per cell (stairs)."""
    if hipped:
        d = distance_from(cells, set(bnd))
        d = {c: math.floor(v + 0.01) for c, v in d.items()}
    else:
        rws = {}
        for c in cells:
            u, v = b.uv(*c)
            rws.setdefault(round(u), []).append(v)
        d = {}
        for c in cells:
            u, v = b.uv(*c)
            vs = rws[round(u)]
            d[c] = max(0, math.floor(min(v - min(vs), max(vs) - v) + 0.01))
    stair, full, slab = tiles
    tops = {}
    for (x, z), k in d.items():
        if gentle:
            hh = k + 1
            y = wtop + (hh - 1) // 2
            out.set(x, y, z, f"{slab}[type=bottom]" if hh % 2 == 1 else full)
            for yy in range(wtop, y):
                out.set(x, yy, z, full if (x, z) in bnd else "air")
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


def roof_clutter(out, cells, bnd, y, rng, n):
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


LAMP = ["stone_brick_wall", "stone_brick_wall", "stone_brick_wall", "lantern[hanging=false]"]


def door_near_road(b, cells, bnd, cor):
    rp, _ = P.nearest(P.ROAD, *b.centre) if P.ROAD else (None, 0)
    cand = [c for c in bnd if c not in cor and sum(1 for dx, dz in N4 if (c[0] + dx, c[1] + dz) not in cells) == 1]
    if not cand:
        return None
    if not rp:
        return cand[0]
    return min(cand, key=lambda c: (c[0] - rp[0]) ** 2 + (c[1] - rp[1]) ** 2)


def door_life(out, cells, bnd, door, rng):
    """zonex scale by contrast: small things at the door of a big plain mass."""
    nx, nz = bnd[door]
    ox, oz = unit(nx, nz)
    sx, sz = -oz, ox
    x, z = door
    for k in (-1, 1):
        c = (x + ox + sx * k * 2, z + oz + sz * k * 2)
        if c not in cells:
            out.on_ground[c] = [rng.choice(["potted_azalea_bush", "potted_flowering_azalea_bush"])]
    c = (x + ox * 4 + sx * 3, z + oz * 4 + sz * 3)
    if c not in cells:
        out.on_ground[c] = LAMP


# -- houses, barns, sheds ------------------------------------------------------------------

# Northamptonshire: pale limestone, orange-brown ironstone, red brick; slate or clay tile.
HOUSE_WALLS = ["smooth_sandstone", "smooth_sandstone", "bricks", "terracotta", "white_concrete", "calcite"]
HOUSE_TRIM = {"smooth_sandstone": "cut_sandstone", "bricks": "stone_bricks", "terracotta": "smooth_sandstone",
              "white_concrete": "polished_andesite", "calcite": "polished_andesite"}


def house(b, rng, storeys=2, storey=3, walls=None, roofs=SLATE, gentle=False, chimney=True):
    out = Out()
    cells = b.cells
    bnd = boundary(cells)
    cor = corners(cells, bnd)
    y0 = b.pad
    wall = walls or rng.choice(HOUSE_WALLS)
    trim = HOUSE_TRIM.get(wall, "stone_bricks")
    plinth = "polished_andesite"
    hipped = b.aspect < 1.5
    h = storeys * storey
    door = door_near_road(b, cells, bnd, cor)
    for (x, z) in cells:
        out.col(x, z, y0, plinth if (x, z) in bnd else "stone")
        out.set(x, y0, z, "spruce_planks" if (x, z) not in bnd else plinth)
        if (x, z) in bnd:
            nx, nz = bnd[x, z]
            t = facing_t(b, x, z, nx, nz)
            for k in range(1, h + 1):
                blk = wall
                if k == 1:
                    blk = plinth
                elif (x, z) in cor:
                    blk = trim
                elif (k - 1) % storey in (1, 2) and t % 3 == 1:
                    blk = "glass_pane"
                out.set(x, y0 + k, z, blk)
            if (x, z) == door:
                facing = cardinal(-nx, -nz)
                out.set(x, y0 + 1, z, f"spruce_door[facing={facing},half=lower,hinge=left,open=false]")
                out.set(x, y0 + 2, z, f"spruce_door[facing={facing},half=upper,hinge=left,open=false]")
                out.set(x, y0 + 3, z, trim)
        else:
            for k in range(1, h + 1):
                out.set(x, y0 + k, z, "spruce_planks" if k % storey == 0 and k < h else "air")
    inner = [c for c in cells if c not in bnd]
    if inner:
        c = inner[len(inner) // 2]
        for s in range(storeys - 1):
            out.set(c[0], y0 + (s + 1) * storey, c[1], "glowstone")
    wtop = y0 + h + 1
    tops, d = gable_roof(out, b, cells, bnd, wtop, roofs, hipped, gentle)
    for (x, z), y in tops.items():
        for yy in range(wtop, y):
            out.set(x, yy, z, wall if (x, z) in bnd else "air")
    if chimney and inner and len(cells) >= 40:
        far = max(inner, key=lambda c: abs(b.uv(*c)[0]))
        cx, cz = far
        top = tops[cx, cz]
        for yy in range(wtop, top + 3):
            out.set(cx, yy, cz, "bricks" if wall != "bricks" else "stone_bricks")
        out.set(cx, top + 3, cz, "stone_brick_slab[type=bottom]")
    return out


def barn(b, rng):
    """A farm barn: dark timber boards in vertical ribs on a brick plinth, wide doors on
    the long side, a grey sheet roof at a low pitch."""
    out = Out()
    cells = b.cells
    bnd = boundary(cells)
    cor = corners(cells, bnd)
    y0 = b.pad
    h = 6 if len(cells) < 600 else 7
    boards = rng.choice([("spruce_planks", "dark_oak_planks"), ("dark_oak_planks", "spruce_planks")])
    for (x, z) in cells:
        out.col(x, z, y0, "stone")
        out.set(x, y0, z, "coarse_dirt" if (x, z) not in bnd else "bricks")
        if (x, z) in bnd:
            nx, nz = bnd[x, z]
            t = facing_t(b, x, z, nx, nz)
            for k in range(1, h + 1):
                if k == 1:
                    blk = "bricks"
                elif (x, z) in cor:
                    blk = "stripped_dark_oak_log"
                elif k <= 4 and t % 16 in range(5, 10):
                    blk = "air" if k <= 3 else "dark_oak_planks"  # the open cart door
                else:
                    blk = boards[t % 2]
                out.set(x, y0 + k, z, blk)
        else:
            for k in range(1, h + 1):
                out.set(x, y0 + k, z, "air")
            if (x * 5 + z * 3) % 41 == 0:
                out.set(x, y0 + 1, z, "hay_block")
    gable_roof(out, b, cells, bnd, y0 + h + 1, GREY_METAL, hipped=False, gentle=True)
    return out


# -- modern circuit and tech-park buildings ---------------------------------------------------

def modern(b, rng, storeys=None, storey=4, wall=MASS, pier="light_gray_concrete", glass=DARK_GLASS,
           band=MASS, roofdeck="light_gray_concrete", accent_ends=False):
    """White box, piers every six, dark glass bands, a glazed ground floor, a flat roof with
    a dark parapet line (zonex: the edge) and roof clutter."""
    out = Out()
    cells = b.cells
    bnd = boundary(cells)
    cor = corners(cells, bnd)
    n = len(cells)
    if storeys is None:
        lv = P.geo.metres(b.tags.get("building:levels"))
        hm = P.geo.metres(b.tags.get("height"))
        storeys = round(hm / storey) if hm else int(lv) if lv else 1 if n < 60 else 2
        storeys = max(1, storeys)
    y0 = b.pad
    h = storeys * storey
    door = door_near_road(b, cells, bnd, cor)
    us = [b.uv(*c)[0] for c in cells]
    umin, umax = min(us), max(us)
    for (x, z) in cells:
        edge = (x, z) in bnd
        out.col(x, z, y0, "smooth_stone" if edge else "stone")
        out.set(x, y0, z, "smooth_stone" if edge else "polished_andesite")
        if edge:
            nx, nz = bnd[x, z]
            t = facing_t(b, x, z, nx, nz)
            u, v = b.uv(x, z)
            end = accent_ends and (u < umin + 1.5 or u > umax - 1.5) and abs(v) < 2.5
            for k in range(1, h + 1):
                s_k = (k - 1) % storey
                if (x, z) in cor:
                    blk = EDGE if storeys > 1 else pier
                elif end:
                    blk = ACCENT
                elif t % 6 == 0:
                    blk = pier
                elif s_k == storey - 1:
                    blk = band
                elif k <= storey:
                    blk = "glass" if s_k < storey - 1 else wall
                else:
                    blk = glass if s_k < 3 else wall
                out.set(x, y0 + k, z, blk)
            out.set(x, y0 + h + 1, z, EDGE if storeys > 1 or n > 200 else wall)
            if (x, z) == door:
                out.set(x, y0 + 1, z, "air")
                out.set(x, y0 + 2, z, "air")
        else:
            for k in range(1, h + 1):
                out.set(x, y0 + k, z, "smooth_stone" if k % storey == 0 and k < h else "air")
            out.set(x, y0 + h, z, roofdeck)
            if (x * 7 + z * 13) % 31 == 0:
                for s in range(storeys):
                    out.set(x, y0 + (s + 1) * storey, z, "sea_lantern")
            out.set(x, y0 + h + 1, z, "air")
    for (x, z) in bnd:
        out.set(x, y0 + h, z, wall)
    roof_clutter(out, cells, bnd, y0 + h + 1, rng, max(1, n // 120))
    if door and n < 2500:
        door_life(out, cells, bnd, door, rng)
    return out


def factory(b, rng, walls=None, h=None):
    out = Out()
    cells = b.cells
    bnd = boundary(cells)
    cor = corners(cells, bnd)
    n = len(cells)
    y0 = b.pad
    h = h or (8 if n < 2000 else 11)
    wall = walls or rng.choice(["white_concrete", "light_gray_concrete", "smooth_sandstone", "white_terracotta"])
    rib = "light_gray_concrete" if wall != "light_gray_concrete" else "white_concrete"
    roofs = roof_of(b, rng.choice([GREY_METAL, WHITE_METAL, GREY_METAL]))
    for (x, z) in cells:
        out.col(x, z, y0, "stone")
        out.set(x, y0, z, "smooth_stone")
        if (x, z) in bnd:
            nx, nz = bnd[x, z]
            t = facing_t(b, x, z, nx, nz)
            straight = sum(1 for dx, dz in N4 if (x + dx, z + dz) not in cells) == 1
            for k in range(1, h + 1):
                if k <= 1:
                    blk = "gray_concrete"
                elif (x, z) in cor:
                    blk = EDGE
                elif k in (h - 2, h - 1) and t % 4 in (1, 2):
                    blk = DARK_GLASS
                elif k <= 4 and t % 24 in range(3, 8) and straight:
                    blk = "iron_block" if k < 4 else "gray_concrete"
                else:
                    blk = wall if t % 2 else rib
                out.set(x, y0 + k, z, blk)
        else:
            for k in range(1, h + 1):
                out.set(x, y0 + k, z, "air")
            if (x * 7 + z * 13) % 47 == 0:
                out.set(x, y0 + h, z, "sea_lantern")
    gable_roof(out, b, cells, bnd, y0 + h + 1, roofs, hipped=False, gentle=True)
    return out


# -- grandstands -------------------------------------------------------------------------------

SEAT_BY_HUE = {"blue": "dark_prismarine_stairs", "green": "prismarine_stairs", "red": "red_nether_brick_stairs",
               "orange": "cut_copper_stairs", "yellow": "smooth_sandstone_stairs", "brown": "mud_brick_stairs",
               "white": "quartz_stairs", "light": "polished_andesite_stairs", "grey": "stone_stairs",
               "dark": "polished_deepslate_stairs"}


def stand(b, rng, covered, rake=0.5):
    """Rows rising one in two away from the track, seats and walkways, aisles every 14,
    a front parapet, side and back walls; covered stands get a white roof on the back wall
    and a row of columns, its edge drawn in the dark line, and racing-green end walls."""
    out = Out()
    cells = b.cells
    bnd = boundary(cells)
    seat = SEAT_BY_HUE.get(b.colour or "", "dark_prismarine_stairs")
    (tx, tz), _ = P.nearest(P.LAP_CELLS, *b.centre)
    fx, fz = tx - b.centre[0], tz - b.centre[1]
    L = math.hypot(fx, fz) or 1
    fx, fz = fx / L, fz / L
    if b.aspect > 1.6:
        ax, az = b.axis
        nx, nz = -az, ax
        if nx * fx + nz * fz < 0:
            nx, nz = -nx, -nz
        fx, fz = nx, nz
    b.front = (fx, fz)
    front = set()
    for c, (nx, nz) in bnd.items():
        if (nx * fx + nz * fz) / (math.hypot(nx, nz) or 1) > 0.35:
            front.add(c)
    if not front:
        front = set(bnd)
    depth = distance_from(cells, front)
    y0 = b.pad
    surf = {c: y0 + 1 + int(depth.get(c, 0.0) // 2 * (rake * 2)) for c in cells}
    maxd = max(depth.values()) if depth else 0
    roof_top = max(surf.values()) + 5 if covered else None
    us = [b.uv(*c)[0] for c in cells]
    umin, umax = min(us), max(us)
    for (x, z) in cells:
        s = surf[x, z]
        d = depth.get((x, z), 0.0)
        edge = (x, z) in bnd
        u, _ = b.uv(x, z)
        end = u < umin + 1.5 or u > umax - 1.5
        out.col(x, z, y0, "light_gray_concrete" if edge else "stone")
        for y in range(y0, s):
            out.set(x, y, z, (ACCENT if end and covered else EDGE if round(u) % 12 == 0 else "light_gray_concrete")
                    if edge else "stone")
        aisle = round(u) % 14 in (0, 1)
        in_row = d - 2 * int(d // 2)
        gx = depth.get((x + 1, z), d) - depth.get((x - 1, z), d)
        gz = depth.get((x, z + 1), d) - depth.get((x, z - 1), d)
        up = cardinal(gx, gz) if (gx or gz) else cardinal(-fx, -fz)
        if (x, z) in front:
            out.set(x, s, z, "light_gray_concrete")
            out.set(x, s + 1, z, MASS)
            top = s + 1
        elif edge and d > maxd - 1.5:  # back wall
            top = roof_top if covered else s + 2
            for y in range(s, top):
                out.set(x, y, z, "light_gray_concrete" if not (end and covered) else ACCENT)
        elif edge:
            out.set(x, s, z, ACCENT if end and covered else "light_gray_concrete")
            out.set(x, s + 1, z, ACCENT if end and covered else "light_gray_concrete")
            top = s + 1
        elif in_row < 1.0:
            out.set(x, s, z, f"{'stone_brick_stairs' if aisle else seat}[facing={up},half=bottom]")
            top = s
        else:
            out.set(x, s, z, "polished_andesite" if aisle else "light_gray_concrete")
            top = s
        if covered:
            for y in range(top + 1, roof_top):
                out.set(x, y, z, "air")
            out.set(x, roof_top, z, EDGE if edge else MASS)
            if 0.55 * maxd <= d < 0.55 * maxd + 1.0 and round(u) % 12 == 6 and maxd > 12:
                for y in range(s + 1, roof_top):
                    out.set(x, y, z, MASS)
            if (x * 5 + z * 11) % 37 == 0 and not edge:
                out.set(x, roof_top, z, "sea_lantern")
        else:
            for y in range(top + 1, top + 4):
                out.set(x, y, z, "air")
    return out


# -- the old National pits ------------------------------------------------------------------

def oldpits(b, rng):
    """A long row of garage bays facing the National Pit Straight: white piers every 6
    with grey shutters (every third bay open), a dark lintel line, a box floor of dark
    glass over them, a flat roof with a viewing terrace behind a glass rail and a dark
    parapet; racing-green piers at both ends."""
    out = Out()
    cells = b.cells
    bnd = boundary(cells)
    cor = corners(cells, bnd)
    y0 = b.pad
    (tx, tz), _ = P.nearest(P.LAP_CELLS, *b.centre)
    fx, fz = tx - b.centre[0], tz - b.centre[1]
    us = [b.uv(*c)[0] for c in cells]
    umin, umax = min(us), max(us)
    h = 9  # garages 1-4, lintel 5, box 6-8, roof 9
    for (x, z) in cells:
        out.col(x, z, y0, "stone")
        out.set(x, y0, z, "smooth_stone")
        u, v = b.uv(x, z)
        end = u < umin + 2 or u > umax - 2
        if (x, z) in bnd:
            nx, nz = bnd[x, z]
            t = facing_t(b, x, z, nx, nz)
            front = nx * fx + nz * fz > 0
            for k in range(1, h + 1):
                if (x, z) in cor:
                    blk = EDGE
                elif end and k < h:
                    blk = ACCENT if t % 6 == 0 or not front else MASS
                elif k <= 4:
                    if t % 6 == 0:
                        blk = MASS
                    elif front:
                        bay = (t // 6) % 3
                        blk = "air" if bay == 1 else "light_gray_concrete" if k % 2 else "gray_concrete"
                    else:
                        blk = "light_gray_concrete" if t % 12 not in (3, 4) else ("air" if k <= 2 else MASS)
                elif k == 5:
                    blk = EDGE
                elif k < h:
                    blk = MASS if t % 6 == 0 else DARK_GLASS if front else (MASS if t % 3 else "glass")
                else:
                    blk = MASS
                out.set(x, y0 + k, z, blk)
            out.set(x, y0 + h + 1, z, EDGE)
            if front:
                out.set(x, y0 + h + 2, z, "glass_pane")
        else:
            for k in range(1, h):
                out.set(x, y0 + k, z, "smooth_stone" if k == 5 else "air")
            out.set(x, y0 + h, z, "light_gray_concrete")
            out.set(x, y0 + h + 1, z, "air")
            out.set(x, y0 + h + 2, z, "air")
            if (x * 7 + z * 13) % 29 == 0:
                out.set(x, y0 + 5, z, "sea_lantern")
                out.set(x, y0 + h, z, "sea_lantern")
    return out


# -- the hangar (Silverstone Museum) -------------------------------------------------------

def hangar(b, rng):
    """The WW2 T2 hangar: ribbed dark cladding (zonex: the dark mass) under a pale low
    roof (half a block per two cells), white corner and eave lines, a giant door of pale
    panels framed in the dark line on each end (the same at both), a glazed museum
    entrance with a racing-green canopy on the long side facing the road."""
    out = Out()
    cells = b.cells
    bnd = boundary(cells)
    cor = corners(cells, bnd)
    y0 = b.pad
    h = 10
    us = [b.uv(*c)[0] for c in cells]
    umin, umax = min(us), max(us)
    vs = [b.uv(*c)[1] for c in cells]
    vmax = max(abs(v) for v in vs)
    rp, _ = P.nearest(P.ROAD, *b.centre)
    side = 1 if rp and b.uv(*rp)[1] > 0 else -1
    for (x, z) in cells:
        out.col(x, z, y0, "stone")
        out.set(x, y0, z, "polished_andesite")
        u, v = b.uv(x, z)
        if (x, z) in bnd:
            nx, nz = bnd[x, z]
            t = facing_t(b, x, z, nx, nz)
            gable_end = u < umin + 1.5 or u > umax - 1.5
            for k in range(1, h + 1):
                if (x, z) in cor:
                    blk = "smooth_quartz"
                elif k == 1:
                    blk = "gray_concrete"
                elif gable_end:
                    if abs(v) < vmax - 3 and k <= 8:
                        blk = EDGE if abs(v) > vmax - 4 or k == 8 or round(v) % 8 == 0 else \
                            ("light_gray_concrete" if round(v) % 2 else "smooth_stone")
                    else:
                        blk = "gray_concrete" if t % 2 else "polished_andesite"
                elif side * v > 0 and abs(u - (umin + umax) / 2) < 9 and k <= 5:
                    blk = "glass" if k <= 4 else ACCENT
                elif k in (7, 8) and t % 5 in (1, 2, 3):
                    blk = DARK_GLASS
                else:
                    blk = "gray_concrete" if t % 2 else "polished_andesite"
                out.set(x, y0 + k, z, blk)
            out.set(x, y0 + h + 1, z, "smooth_quartz")
            # a canopy over the entrance
            if not gable_end and side * v > 0 and abs(u - (umin + umax) / 2) < 10:
                ox, oz = unit(nx, nz)
                for dd in (1, 2, 3):
                    c = (x + ox * dd, z + oz * dd)
                    if c not in cells:
                        out.set(c[0], y0 + 6, c[1], ACCENT if dd == 3 else "smooth_quartz_slab[type=top]")
        else:
            for k in range(1, h + 1):
                out.set(x, y0 + k, z, "air")
            if (x * 7 + z * 13) % 23 == 0:
                out.set(x, y0 + h + 1, z, "sea_lantern")
            if (x * 11 + z * 5) % 61 == 0:  # exhibits: a car on a plinth, roughly
                out.set(x, y0 + 1, z, "polished_andesite_slab[type=bottom]")
    # the roof: half a block per two cells from the eave line to the ridge, ribbed across
    wtop = y0 + h + 2
    for (x, z) in cells:
        u, v = b.uv(x, z)
        k = max(0.0, vmax - abs(v))
        hh = int(k // 2) + 1
        y = wtop + (hh - 1) // 2
        rib = round(u) % 4 == 0
        full = "smooth_stone" if not rib else "light_gray_concrete"
        slab = "smooth_stone_slab" if not rib else "andesite_slab"
        out.set(x, y, z, f"{slab}[type=bottom]" if hh % 2 == 1 else full)
        for yy in range(wtop - 1, y):
            out.set(x, yy, z, ("gray_concrete" if (x, z) in bnd else "air"))
    return out


# -- the clubhouse --------------------------------------------------------------------------

def clubhouse(b, rng):
    return modern(b, rng, storeys=2, storey=4, wall=MASS, pier="smooth_quartz", glass=DARK_GLASS,
                  band=ACCENT, accent_ends=True)


def hotel(b, rng):
    lv = P.geo.metres(b.tags.get("building:levels"))
    storeys = int(lv) if lv else 4
    return modern(b, rng, storeys=storeys, storey=3, wall=MASS, pier="smooth_quartz", glass=DARK_GLASS,
                  band=MASS, accent_ends=False)


def shed(b, rng):
    return house(b, rng, storeys=1, storey=3, walls=rng.choice(["white_concrete", "light_gray_concrete",
                                                                "smooth_sandstone", "spruce_planks"]),
                 roofs=roof_of(b, GREY_METAL), gentle=True, chimney=False)


# -- bridges: the decks --------------------------------------------------------------------

def bridge(b, rng):
    """A covered footbridge deck at its real height (min_height, or 6 m above the ground):
    a white deck one block thick with a dark edge line, glass sides, a white roof.
    rage builds the supports and checks clearance."""
    out = Out()
    cells = b.cells
    bnd = boundary(cells)
    lo, hi = P.geo.height(b.tags)
    if not P.geo.metres(b.tags.get("min_height")):
        lo, hi = 6.0, 9.5
    # clearance: at least 4 blocks of air over the race surface under it (rage's planned
    # surface where it exists, else the ground), or the real height if more
    lap = P.lap_band(3.0)
    surf = P.rage_surface()
    under = [(surf[c][0] if c in surf else P.ground_y(*c)) for c in cells if c in lap]
    yd = b.pad + rows(lo)
    if under:
        yd = max(yd, max(under) + 5)
    yr = yd + max(3, rows(hi - lo))
    glass = "light_gray_stained_glass" if b.tags.get("building:material") == "glass" else "glass"
    for (x, z) in cells:
        out.extra[x, z] = yd
        out.set(x, yd, z, EDGE if (x, z) in bnd else MASS)
        for y in range(yd + 1, yr):
            out.set(x, y, z, glass if (x, z) in bnd else "air")
        out.set(x, yr, z, EDGE if (x, z) in bnd else MASS)
        if (x * 3 + z * 7) % 17 == 0 and (x, z) not in bnd:
            out.set(x, yr, z, "sea_lantern")
    out.no_delta = True
    return out


# -- the Silverstone Wing (the focal point) -------------------------------------------------
#
# The map gives the Wing as 21 parts: an 11.5 m podium along the whole 390 m (the
# garages and the hospitality floor) and over it parts whose skillion roofs rise from
# 16 m at the paddock (north) end through 23 and 27 m to the 30 m wing tip over the
# start line. Here the parts' heights become one roof height per column, smoothed
# along the building so the steps between parts become a wave.
#   rows 1-5   garages: white piers on a 10 m bay, open onto the pit lane
#   row 6      the dark line (zonex: the edge), a slab inside
#   rows 7-11  hospitality: dark glass curtain, white fins every 4
#   row 12     the white podium line; the podium roof where nothing stands above
#   above      the upper floors: dark glass, white fins every 4, a dark floor line every 4
#   roof       a silver wave: dark grey panels lighter toward the middle of each panel,
#              in a white frame on an 18 m grid (as the photos show), a dark leading
#              edge one block proud over the pit lane side
# The two ends of the building carry the racing-green accent core (the same at both).

# Room to ride under (WORLD_CONFIG): the garage doors run up to the dark line at k 6, 5 of air
# over the garage floor (they had a header at k 5, 4 of air; rage-silverstone, finishing pass).
GARAGE_AIR = 5
PANEL = ["andesite", "polished_andesite", "stone"]  # dark to light, toward a panel's middle
PANEL_STAIRS = {"andesite": "andesite_stairs", "polished_andesite": "polished_andesite_stairs",
                "stone": "stone_stairs", "smooth_quartz": "smooth_quartz_stairs", EDGE: "polished_deepslate_stairs"}


def _skillion(part):
    """{cell: top metres} for a part, its skillion roof falling toward roof:direction."""
    t = part.tags
    lo, hi = P.geo.height(t)
    rh = P.geo.metres(t.get("roof:height")) or 0.0
    out = {}
    if t.get("roof:shape") == "skillion" and rh > 0 and t.get("roof:direction"):
        a = math.radians(float(t["roof:direction"]))
        dx, dz = math.sin(a), -math.cos(a)
        ps = {c: c[0] * dx + c[1] * dz for c in part.cells}
        p0, p1 = min(ps.values()), max(ps.values())
        for c, p in ps.items():
            f = (p - p0) / (p1 - p0) if p1 > p0 else 0
            out[c] = hi - rh * f
    else:
        for c in part.cells:
            out[c] = hi
    return out, lo


def wing(b, rng):
    out = Out()
    cells = b.cells
    y0 = b.pad
    POD = 11.5
    top_m = {c: POD for c in cells}
    canopy = []
    black = set()
    for p in b.parts:
        if p.tags.get("building:part") == "roof":
            canopy.append(p)
            continue
        if p.tags.get("building:colour") == "black":
            black |= p.cells
        sk, lo = _skillion(p)
        for c, h in sk.items():
            if c in top_m and h > top_m[c]:
                top_m[c] = h
    # the wave: smooth the upper roof along the building (a box of radius 6 over upper cells)
    upper = {c for c, h in top_m.items() if h > POD + 0.5}
    R = 6
    sm = {}
    for (x, z) in upper:
        acc, n = 0.0, 0
        for dx in range(-R, R + 1, 2):
            for dz in range(-R, R + 1, 2):
                c = (x + dx, z + dz)
                if c in upper:
                    acc += top_m[c]
                    n += 1
        sm[x, z] = acc / n
    T = {c: y0 + (rows(sm[c]) if c in sm else rows(POD)) for c in cells}
    pod_top = y0 + rows(POD)
    # front: the pit lane side
    pit = P.PIT_LINE[::4] or P.LAP_LINE[::8]
    (px, pz), _ = P.nearest([(math.floor(a), math.floor(c)) for a, c in pit], *b.centre)
    fx, fz = px - b.centre[0], pz - b.centre[1]
    L = math.hypot(fx, fz) or 1
    ax, az = b.axis
    nx0, nz0 = -az, ax
    if nx0 * fx + nz0 * fz < 0:
        nx0, nz0 = -nx0, -nz0
    b.front = (nx0, nz0)
    bnd = boundary(cells)
    cor = corners(cells, bnd)
    us = [b.uv(*c)[0] for c in cells]
    umin, umax = min(us), max(us)
    # the roof's frame grid: every 18 m along, and the middle line
    vs = {c: b.uv(*c)[1] for c in cells}
    for (x, z) in cells:
        u, v = b.uv(x, z)
        top = T[x, z]
        out.col(x, z, y0, "smooth_stone")
        out.set(x, y0, z, "smooth_stone")
        end = u < umin + 2.5 or u > umax - 2.5
        # walls: each row of this column is outside if a neighbour column is lower (or outside)
        low_n = min([T.get((x + dx, z + dz), y0) for dx, dz in N4])
        on_bnd = (x, z) in bnd
        if on_bnd:
            nx, nz = bnd[x, z]
        else:
            lows = [(dx, dz) for dx, dz in N4 if T.get((x + dx, z + dz), y0) < top]
            nx, nz = (lows[0] if lows else (0, 0))
        t = facing_t(b, x, z, nx, nz) if (nx or nz) else 0
        is_front = (nx * nx0 + nz * nz0) > 0.3
        dark = (x, z) in black
        for y in range(y0 + 1, top):
            k = y - y0
            outside = on_bnd or y > low_n
            if not outside:
                # inside: floors at the podium line and every 4 above, garage partitions
                if k == 6 or k == rows(POD) or (k > rows(POD) and (k - rows(POD)) % 4 == 0):
                    blk = "smooth_stone"
                elif k <= 5 and round(u) % 10 == 0 and not on_bnd:
                    blk = MASS
                else:
                    blk = "air"
                out.set(x, y, z, blk)
                continue
            if (x, z) in cor and on_bnd:
                blk = EDGE
            elif end and abs(b.uv(x, z)[1]) < 4.5 and on_bnd:
                blk = ACCENT if abs(b.uv(x, z)[1]) < 2.5 else EDGE
            elif k <= 5:
                if t % 10 == 0:
                    blk = MASS
                elif is_front and on_bnd:
                    blk = "air" if k <= GARAGE_AIR else MASS  # the garage doors stand open onto the pit lane
                else:
                    blk = "glass" if k in (2, 3) and t % 5 in (2, 3) else "light_gray_concrete"
            elif k == 6:
                blk = EDGE
            elif k < rows(POD):
                blk = MASS if t % 4 == 0 else DARK_GLASS
            elif k == rows(POD):
                blk = MASS
            else:
                if (k - rows(POD)) % 4 == 0:
                    blk = EDGE
                elif t % 4 == 0:
                    blk = "polished_blackstone" if dark else MASS
                else:
                    blk = "black_stained_glass" if dark else DARK_GLASS
            out.set(x, y, z, blk)
        # garage floor lights and the open bays' floor
        if on_bnd and is_front:
            out.set(x, y0, z, "polished_andesite")
        # the roof
        if top == pod_top:
            blk = "light_gray_concrete"
            if on_bnd:
                blk = EDGE
        else:
            v = vs[x, z]
            fu = (u - umin) % 18
            frame = fu < 1 or abs(v) < 0.6
            if on_bnd or any(T.get((x + dx, z + dz), y0) <= pod_top for dx, dz in N4):
                blk = EDGE  # the outline of the upper mass; steps inside the wave stay panel
            elif frame:
                blk = "smooth_quartz"
            else:
                dist = min(fu, 18 - fu, abs(abs(v) - 0.6) * 2)
                n = P_noise(x, z)
                lvl = 0 if dist + n * 2 < 3 else 1 if dist + n * 2 < 6 else 2
                blk = PANEL[lvl]
            # a step up to a higher neighbour becomes a stair
            hi = [(dx, dz) for dx, dz in N4 if T.get((x + dx, z + dz), -1) == top + 1]
            if hi and blk in PANEL_STAIRS:
                blk = f"{PANEL_STAIRS[blk]}[facing={DIRS[hi[0]]},half=bottom]"
        out.set(x, top, z, blk)
        # lights in the ceilings
        if not on_bnd and (x * 7 + z * 13) % 29 == 0:
            out.set(x, y0 + 6, z, "sea_lantern")
            if top > pod_top:
                out.set(x, pod_top, z, "sea_lantern")
    # the leading edge: one block proud over the pit lane side, all along the upper roof
    for (x, z), (nx, nz) in bnd.items():
        if nx * nx0 + nz * nz0 > 0.3 and T[x, z] > pod_top:
            ox, oz = unit(nx, nz)
            c = (x + ox, z + oz)
            if c not in cells:
                out.set(c[0], T[x, z], c[1], "polished_deepslate_slab[type=top]")
                out.extra[c] = T[x, z] - 1
    # the wing tip: the roof plate over the start-line end, its skillion from 18 to 30 m,
    # white over a dark underside, on white columns down to the podium roof
    for p in canopy:
        sk, lo = _skillion(p)
        pb = boundary(p.cells)
        pc = corners(p.cells, pb)
        for (x, z), hm in sk.items():
            y = y0 + rows(hm)
            out.set(x, y, z, EDGE if (x, z) in pb else ("smooth_quartz" if P_noise(x, z) > 0.4 else MASS))
            out.set(x, y - 1, z, "gray_concrete" if (x, z) not in pb else EDGE)
            if (x, z) not in cells:
                out.extra[x, z] = y - 2
            if (x, z) in pc:
                for yy in range(T.get((x, z), y0) + 1, y - 1):
                    out.set(x, yy, z, MASS)
    return out


def P_noise(x, z):
    return _noise(x, 0, z, 6.0)


# -- texture: no large surface is one block ---------------------------------------------------

def _noise(x, y, z, scale=5.0):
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


FAMILY = {"white_concrete": [("smooth_quartz", 0.16), ("white_concrete", 0.78), ("calcite", 1.0)],
          "light_gray_concrete": [("light_gray_concrete", 0.8), ("polished_andesite", 1.0)],
          "smooth_sandstone": [("smooth_sandstone", 0.7), ("sandstone", 0.85), ("cut_sandstone", 1.0)],
          "bricks": [("bricks", 0.85), ("granite", 1.0)],
          "gray_concrete": [("gray_concrete", 0.75), ("polished_andesite", 0.82), ("gray_concrete", 1.0)]}


def texture(out, ground_rows=None):
    """Repaint each mass block from its family by smooth noise (bands, not speckle); the
    lowest course of a white wall darkens a step (grime at the foot)."""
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


def build(b):
    rng = random.Random(b.id)
    k = b.kind
    if k == "wing":
        out = wing(b, rng)
    elif k == "stand":
        out = stand(b, rng, covered=b.covered)
    elif k == "oldpits":
        out = oldpits(b, rng)
    elif k == "hangar":
        out = hangar(b, rng)
    elif k == "clubhouse":
        out = clubhouse(b, rng)
    elif k == "bridge":
        out = bridge(b, rng)
    elif k == "hotel":
        out = hotel(b, rng)
    elif k == "modern":
        out = modern(b, rng)
    elif k == "factory":
        out = factory(b, rng)
    elif k == "barn":
        out = barn(b, rng)
    elif k == "shed":
        out = shed(b, rng)
    elif k == "house":
        out = house(b, rng, storeys=2 if len(b.cells) > 60 else 1,
                    roofs=roof_of(b, rng.choice([SLATE, SLATE, CLAY])), gentle=False)
    else:
        return None
    texture(out, {c: fy for c, (fy, _) in out.cols.items()})
    return out
