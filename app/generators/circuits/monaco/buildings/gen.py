"""Monaco buildings: blocks for every building from the plan (keralis).

Each building is a shell: facades on its footprint's boundary from its own
ground up to the laser scan's roof, cell by cell (so roofs keep their real
shape: pitches become stairs, steps become walls), a roof surface over the
inside, and the street life on the outside (balconies, shutters, awnings,
roof clutter). World coordinates; heights through the frame (y = 63 + metres).

The kit (keralis-modular), recoloured per plot by palette roles:
  classic  Riviera stucco block: cream, ochre, pink or white walls, quoins,
           sills, shutters or balconies, shopfronts on the street, terracotta
           or a roof terrace.
  belle    Belle Epoque (around Casino Square): pale stone, quartz cornices
           at every floor, tall windows, a grey zinc mansard.
  tower    Monaco's towers: white floor slabs running out as continuous
           balconies, glass between, piers every six, a terrace on top.
  kiosk    small one-storey pieces.
"""
import math
import random

from . import plan as P

N4 = [(0, -1), (0, 1), (1, 0), (-1, 0)]
DIRS = {(0, -1): "north", (0, 1): "south", (1, 0): "east", (-1, 0): "west"}

WALLS = ["white_terracotta", "smooth_sandstone", "pink_terracotta", "yellow_terracotta", "white_concrete",
         "calcite", "white_terracotta", "smooth_sandstone", "orange_terracotta", "mushroom_stem"]
TRIM = {"white_terracotta": "smooth_quartz", "smooth_sandstone": "cut_sandstone", "pink_terracotta": "smooth_quartz",
        "yellow_terracotta": "smooth_sandstone", "white_concrete": "light_gray_concrete", "calcite": "smooth_quartz",
        "orange_terracotta": "smooth_sandstone", "mushroom_stem": "smooth_quartz"}
LEDGE = {"smooth_quartz": "smooth_quartz_slab", "cut_sandstone": "smooth_sandstone_slab",
         "smooth_sandstone": "smooth_sandstone_slab", "light_gray_concrete": "smooth_stone_slab"}
SHUTTERS = ["warped_trapdoor", "spruce_trapdoor", "birch_trapdoor", "dark_oak_trapdoor", "jungle_trapdoor"]
AWNINGS = ["red_wool", "green_wool", "blue_wool", "white_wool", "orange_wool", "cyan_wool", "yellow_wool"]
TERRACOTTA = ("granite_stairs", "terracotta", "granite_slab")
ZINC = ("deepslate_tile_stairs", "deepslate_tiles", "deepslate_tile_slab")
SLATE_GREY = ("stone_brick_stairs", "stone_bricks", "stone_brick_slab")
COPPER = ("waxed_weathered_cut_copper_stairs", "waxed_weathered_cut_copper", "waxed_weathered_cut_copper_slab")
RIDE = 6  # WORLD_CONFIG: 5 blocks of air over a way, so the lowest thing over the street sits 6 up
TERRACE = "smooth_stone"
PLINTH = "polished_andesite"
GLASS = "glass_pane"
TOWER_GLASS = ["light_blue_stained_glass", "glass", "light_gray_stained_glass", "glass"]
LIGHT = "glowstone"
SHOP_GLASS = "glass"


class Out:
    def __init__(self):
        self.blocks = {}
        self.cols = {}  # (x, z) -> (base y, foundation block): foundations are added down to the real ground
        self.outside = set()  # blocks outside the footprint (balconies, shutters, awnings)

    def set(self, x, y, z, block, outside=False):
        if y > P.TOP_Y:
            return
        self.blocks[x, y, z] = block
        if outside:
            self.outside.add((x, y, z))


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
    """Real corners only: a cell with outside on two perpendicular sides, where both
    walls run straight for at least 4 cells (a stepped diagonal outline has none)."""
    def run(x, z, ox, oz, dx, dz):
        n = 0
        while n < 4 and (x, z) in cells and (x + ox, z + oz) not in cells:
            n += 1
            x, z = x + dx, z + dz
        return n
    out = set()
    for (x, z) in bnd:
        outs = [(dx, dz) for dx, dz in N4 if (x + dx, z + dz) not in cells]
        for a in outs:
            for b in outs:
                if a[0] * b[0] + a[1] * b[1] == 0 and a != b:
                    # the wall facing a runs along -b; the wall facing b runs along -a
                    if run(x, z, a[0], a[1], -b[0], -b[1]) >= 4 and run(x, z, b[0], b[1], -a[0], -a[1]) >= 4:
                        out.add((x, z))
    return out


def _median(v):
    s = sorted(v)
    return s[len(s) // 2]


def roof_heights(cells, over=None):
    """Per cell: (ground block y, roof block y) from the scan, the roof median-filtered
    over 3x3 within the footprint (balcony rails, a tree's crown at the edge, a crane's
    arm are noise), and at least one storey."""
    surf = {c: P.surface_m(*c) for c in cells}
    known = [v for v in surf.values() if v is not None]
    fallback = _median(known) if known else None
    out = {}
    for (x, z) in cells:
        g = P.ground_m(x, z)
        vals = [surf.get((x + dx, z + dz)) for dx in (-1, 0, 1) for dz in (-1, 0, 1)]
        vals = [v for v in vals if v is not None]
        s = _median(vals) if vals else fallback
        if s is None:
            s = g + 6
        s = max(s, g + 3.0)
        if over and (x, z) in over:  # over rage's tunnel roof: the building starts above it
            gy = over[x, z]
            ry = min(P.TOP_Y - 1, P.FRAME.y(s))
            if ry >= gy + 3:
                out[x, z] = (gy, ry)
            continue
        out[x, z] = (P.FRAME.y(g), min(P.TOP_Y - 1, P.FRAME.y(s)))
    return out


def snap_flat(cells, hy, tol=1):
    """A flat roof read by a scan wobbles a block: snap cells near the building's
    commonest roof height onto it."""
    from collections import Counter
    cnt = Counter(r for _, r in hy.values())
    mode = cnt.most_common(1)[0][0]
    for c, (g, r) in hy.items():
        if abs(r - mode) <= tol:
            hy[c] = (g, mode)
    return mode


ALL_FOOT = set()
ROADS = None


def _roads():
    global ROADS
    if ROADS is None:
        ROADS = P.road_cells()
    return ROADS


def near_road(x, z, r=6):
    rd = _roads()
    for dx in range(-r, r + 1, 2):
        for dz in range(-r, r + 1, 2):
            if (x + dx, z + dz) in rd:
                return True
    return False


def outside_ok(x, z):
    return (x, z) not in ALL_FOOT and (x, z) not in P.keepout() and P.in_box(x, z)


def style_of(b, H, n):
    if b.kind in ("casino", "museum", "palace", "hermitage", "hoteldeparis", "cafedeparis"):
        return "belle"
    if b.kind in ("yachtclub", "fairmont"):
        return "tower"
    if n < 45 and H <= 6:
        return "kiosk"
    if H > 32:
        return "tower"
    d = math.hypot(b.centre[0] - P.CASINO_SQ[0], b.centre[1] - P.CASINO_SQ[1])
    if d < 170 and H <= 40:
        return "belle"
    return "classic"


def build(b, cells=None):
    rng = random.Random(b.id * 7919 + 17)
    keep = P.keepout()
    over = {}
    if cells is None:
        cells = set()
        for c in b.cells:
            if c not in keep:
                cells.add(c)
            else:
                o = P.over_track(*c)
                if o is not None:
                    over[c] = o + 1  # the "ground" block sits one above rage's roof: walls start on it
    if len(cells) + len(over) < 4:
        return None
    out = Out()
    hy = roof_heights(cells | set(over), over)
    cells = set(hy)
    if len(cells) < 4:
        return None
    out.over = set(over) & cells
    Hs = sorted(r - g for g, r in hy.values())
    H = Hs[int(len(Hs) * 0.8)]
    style = style_of(b, H, len(cells))
    out.style = style
    bnd = boundary(cells)
    cor = corners(cells, bnd)
    hue = b.colour
    # roof type: flat terraces are the rule for towers and anything the photo shows pale or grey
    rvar = len({r for _, r in hy.values()})
    if style == "tower":
        roof = "flat"
    elif style == "belle":
        roof = "mansard" if hue in (None, "grey", "dark", "blue", "light") or b.kind == "casino" else "pitched"
    elif hue in ("red", "orange", "brown"):
        roof = "pitched"
    elif hue in ("white", "light", "grey", "dark", "blue", "green"):
        roof = "flat"
    else:
        roof = "pitched" if rng.random() < 0.55 and rvar > 2 else "flat"
    if roof == "flat":
        snap_flat(cells, hy)
    tiles = COPPER if b.kind == "casino" else ZINC if roof == "mansard" else (SLATE_GREY if hue in ("grey", "dark") else TERRACOTTA)
    if style == "belle":
        wall = rng.choice(["smooth_sandstone", "white_terracotta", "calcite", "smooth_sandstone"])
        trim = "smooth_quartz"
    elif style == "tower":
        wall = rng.choice(["white_concrete", "smooth_quartz", "calcite", "white_terracotta"])
        trim = "light_gray_concrete" if wall != "white_terracotta" else "smooth_quartz"
    else:
        wall = rng.choice(WALLS)
        trim = TRIM[wall]
    if b.kind == "palace":
        wall, trim = "yellow_terracotta", "smooth_sandstone"
    if b.kind == "casino":
        wall, trim = "smooth_sandstone", "smooth_quartz"
    ledge = LEDGE.get(trim, "smooth_quartz_slab")
    variant = rng.choice("ABC") if style == "classic" else "T" if style == "tower" else "B" if style == "belle" else "K"
    period = {"A": 3, "B": 5, "C": 4, "T": 6, "K": 3}[variant]
    if style == "belle":
        period = 4
    shutter = rng.choice(SHUTTERS)
    tglass = rng.choice(TOWER_GLASS)
    d0 = min(g for g, _ in hy.values()) + 1  # first floor level: storey lines run from here
    storey = 3
    ground_h = 4
    shop_any = style != "kiosk" and len(cells) > 60
    awning = rng.choice(AWNINGS)
    out.wall = wall

    def window_t(x, z, nx, nz):
        return z if abs(nx) >= abs(nz) else x

    # door: on the wall nearest a road, at ground level
    door = None
    rd = [c for c in bnd if c not in cor and abs(bnd[c][0]) + abs(bnd[c][1]) == 1]
    for c in sorted(rd, key=lambda c: (c[0] * 31 + c[1] * 17) % 97):
        if near_road(*c, r=4):
            door = c
            break

    for (x, z) in cells:
        g, top = hy[x, z]
        if (x, z) in bnd:
            nx, nz = bnd[x, z]
            ox, oz = (1 if nx > 0 else -1 if nx < 0 else 0), (1 if nz > 0 else -1 if nz < 0 else 0)
            if ox and oz:
                ox, oz = (ox, 0) if (x * 3 + z) % 2 else (0, oz)
            fx, fz = x + ox, z + oz  # the cell in front
            t = window_t(x, z, nx, nz)
            corner = (x, z) in cor
            street = shop_any and near_road(fx, fz, r=4) and outside_ok(fx, fz)
            front_free = outside_ok(fx, fz)
            gy_out = P.ground_y(fx, fz)
            out.cols[x, z] = (g, PLINTH)
            eave = top if roof in ("flat",) else top - 1
            for y in range(g - 1, eave + 1):
                k = y - g - 1  # rows above the column's own ground
                u = y - d0  # rows above the building's first floor
                blk = wall
                if k < 0:
                    blk = PLINTH
                elif corner:
                    blk = trim
                elif k < ground_h:  # the ground floor, following the street
                    if k == 0:
                        blk = PLINTH
                    elif street and k < 3 and t % period != 0:
                        blk = SHOP_GLASS
                    elif street and k == 3:
                        blk = trim
                    elif not street and k in (1, 2) and t % period == period // 2:
                        blk = GLASS
                    elif not street and k == 3:
                        blk = wall
                else:
                    r_ = (u - ground_h) % storey if u >= ground_h else (k - ground_h) % storey
                    if style == "tower":
                        if t % period == 0:
                            blk = trim
                        elif r_ == 0:
                            blk = wall
                        else:
                            blk = tglass
                    elif style == "belle":
                        if r_ == 0:
                            blk = trim
                        elif t % period in (1, 2):
                            blk = GLASS
                    elif style == "kiosk":
                        blk = wall if r_ == 0 or t % 3 == 0 else GLASS
                    else:
                        if r_ == 0:
                            blk = wall
                        elif variant == "A" and t % 3 == 1:
                            blk = GLASS
                        elif variant == "B" and t % 5 == 2:
                            blk = GLASS
                        elif variant == "C" and t % 4 in (1, 2):
                            blk = GLASS
                    # outside the facade: balconies, shutters, ledges
                    if front_free and y >= max(g, gy_out) + RIDE and y < eave:
                        if style == "tower" and r_ == 0 and t % period != 0:
                            out.set(fx, y, fz, "smooth_quartz_slab[type=top]", True)
                        elif style == "belle" and r_ == 0:
                            out.set(fx, y, fz, f"{ledge}[type=top]", True)
                        elif variant == "B" and r_ in (1, 2) and t % 5 in (1, 3):
                            out.set(fx, y, fz, f"{shutter}[facing={DIRS[(ox, oz)]},half=bottom,open=true]", True)
                        elif variant == "C" and r_ == 0 and t % 4 in (1, 2):
                            out.set(fx, y, fz, f"{ledge}[type=top]", True)
                        elif variant == "A" and r_ == 0 and t % 3 == 1:
                            out.set(fx, y, fz, f"{ledge}[type=top]", True)
                    # a lit room behind one window in six
                    if blk in (GLASS, tglass) and (x * 13 + y * 7 + z * 5) % 6 == 0:
                        ix, iz = x - ox, z - oz
                        if (ix, iz) in cells and (ix, iz) not in bnd:
                            out.set(ix, y, iz, LIGHT)
                out.set(x, y, z, blk)
            # awning over the shopfront, high enough to ride under (5 blocks of air)
            if street and front_free and not corner and t % period != 0:
                ay = max(g + ground_h, max(g, gy_out) + RIDE)
                if ay < eave - 1:
                    out.set(fx, ay, fz, awning, True)
            # cornice and roof edge
            if roof == "flat":
                out.set(x, top + 1, z, trim if style != "tower" else wall)
                if style in ("classic", "belle") and front_free and top >= max(g, gy_out) + RIDE:
                    out.set(fx, top, fz, f"{ledge}[type=top]", True)
            else:
                st, full, slab = tiles
                out.set(x, top, z, f"{slab}[type=bottom]")
                if front_free and top - 1 >= max(g, gy_out) + RIDE:
                    out.set(fx, top - 1, fz, f"{st}[facing={DIRS[(-ox, -oz)]},half=top]", True)
        else:
            # inside: the roof surface, and the step down to a lower neighbour
            low = min(hy[n][1] for n in ((x + dx, z + dz) for dx, dz in N4) if n in hy)
            st, full, slab = tiles
            higher = [(dx, dz) for dx, dz in N4 if (x + dx, z + dz) in hy and hy[x + dx, z + dz][1] == top + 1]
            if roof == "flat":
                out.set(x, top, z, TERRACE if style != "belle" else "smooth_stone")
            elif higher:
                dx, dz = higher[0]
                out.set(x, top, z, f"{st}[facing={DIRS[(dx, dz)]},half=bottom]")
            else:
                out.set(x, top, z, full)
            for y in range(low + 1, top):
                out.set(x, y, z, full if roof != "flat" else wall)
    # the door
    if door:
        g, top = hy[door]
        nx, nz = bnd[door]
        facing = DIRS[(1 if nx > 0 else -1 if nx < 0 else 0, 1 if nz > 0 else -1 if nz < 0 else 0)] \
            if (nx == 0) != (nz == 0) else None
        if facing and top > g + 3:
            out.set(door[0], g + 1, door[1], f"dark_oak_door[facing={facing},half=lower,hinge=left,open=false]")
            out.set(door[0], g + 2, door[1], f"dark_oak_door[facing={facing},half=upper,hinge=left,open=false]")
            out.set(door[0], g + 3, door[1], trim)
    # roof clutter (keralis-streetscape): AC units, vent drums, a few planters, a pool on a big tower roof
    if roof == "flat":
        inner = sorted(c for c in cells if c not in bnd and all((c[0] + dx, c[1] + dz) in cells
                       for dx in (-2, 0, 2) for dz in (-2, 0, 2)))
        rng.shuffle(inner)
        used = set()
        n = max(1, len(cells) // 90)
        for (x, z) in inner:
            if n <= 0:
                break
            if any((x + dx, z + dz) in used for dx in range(-3, 4) for dz in range(-3, 4)):
                continue
            used.add((x, z))
            n -= 1
            top = hy[x, z][1]
            r = rng.random()
            if r < 0.45:
                out.set(x, top + 1, z, "light_gray_concrete")
                out.set(x, top + 2, z, "iron_trapdoor[facing=north,half=bottom,open=false]")
            elif r < 0.65:
                out.set(x, top + 1, z, "cauldron")
            elif r < 0.9:
                out.set(x, top + 1, z, "potted_azalea_bush")
            else:
                out.set(x, top + 1, z, "azalea_leaves[persistent=true]")
        if style == "tower" and len(inner) > 60:
            c = inner[-1]
            top = hy[c][1]
            pool = [(c[0] + dx, c[1] + dz) for dx in range(-2, 2) for dz in range(-1, 1)]
            if all(p in cells and p not in bnd and hy[p][1] == top for p in pool) and \
                    all((p[0] + dx, p[1] + dz) in cells and hy[(p[0] + dx, p[1] + dz)][1] == top
                        for p in pool for dx in (-1, 0, 1) for dz in (-1, 0, 1)):
                for (px, pz) in pool:  # a shallow roof pool: water sunk one into the roof, walled by the roof itself
                    out.set(px, top, pz, "water")
                    out.set(px, top - 1, pz, "light_blue_concrete")
    # building passages (OSM tunnel=building_passage): 5 blocks of air to ride under (WORLD_CONFIG)
    for line in P.PASSAGES:
        for lx, lz in line:
            for dx in (-1, 0, 1):
                for dz in (-1, 0, 1):
                    c = (math.floor(lx) + dx, math.floor(lz) + dz)
                    if c in cells:
                        g, top = hy[c]
                        clear = g + RIDE  # the lintel: air from g + 1 to g + 5
                        for y in range(g + 1, min(clear, top + 1)):
                            out.set(c[0], y, c[1], "air")
                        if c in bnd and clear < top:
                            out.set(c[0], clear, c[1], trim)
    out.hy = hy
    out.H = H
    return out
