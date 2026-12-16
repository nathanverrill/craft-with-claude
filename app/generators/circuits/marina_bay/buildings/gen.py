"""Marina Bay buildings: blocks for every mass from the plan (keralis).

Each mass is a shell on its footprint: facades on the boundary from its base to
its top (y = ground + metres), a roof over the inside, an underside where it
starts in the air, and the street life outside. Windows are backed inside so no
void shows; the lit ones follow mead's LIGHTING.md (the settings below).

The kit (keralis-modular / keralis-modern), recoloured per plot by roles:
  glass     the towers: curtain wall on a 4 m storey, piers every 4 to 6,
            a spandrel at each floor, a lit crown band, roof plant.
  block     modern low and mid-rise: concrete with ribbon windows.
  colonial  the Civic District: white stone, columns at the foot, tall
            windows, warm floodlight along the base, red tile or flat roof.
  shophouse the old rows: 5 m fronts in pastels, each recoloured, shuttered
            upper windows, a five-foot way at the street, orange clay roofs.
  canopy    `building=roof`: a roof on posts, open beneath.
"""
import random
from collections import deque

from . import plan as P

N4 = [(0, -1), (0, 1), (1, 0), (-1, 0)]
DIRS = {(0, -1): "north", (0, 1): "south", (1, 0): "east", (-1, 0): "west"}

# -- lighting (LIGHTING.md, part for keralis) ------------------------------------------------
LIT_TOWER = 3          # about 1 in 3 windows lit in offices, by floors in bands and a few columns
LIT_WARM = 2           # colonial and shophouse windows: 1 in 2 lit, warm only
COOL_LIGHT = "pearlescent_froglight"
WARM_LIGHT = "ochre_froglight"
CIVIC_LIGHT = "shroomlight"
CROWN_LIGHT = "sea_lantern"
DARK_BACK = "gray_concrete"  # behind an unlit window: no void

# -- room to ride under (WORLD_CONFIG.md: 5 blocks of air; finishing pass, rage-marina_bay) ----
PASSAGE_AIR = 5        # building passages (OSM tunnel=building_passage): air over the floor (was 4)
FLOAT_AIR = 5          # parts in the air (min_height 3 m and more): at least this much air under them
CANOPY_AIR = 5         # building=roof canopies: air under the roof slab
GROUND_SLACK = 2       # synn0's ground under a mass lies up to 2 above its median ground g

GLASS_SETS = [  # (glass, pier, spandrel)
    ("light_blue_stained_glass", "white_concrete", "light_gray_concrete"),
    ("light_gray_stained_glass", "light_gray_concrete", "white_concrete"),
    ("cyan_stained_glass", "white_concrete", "light_gray_concrete"),
    ("glass", "smooth_quartz", "light_gray_concrete"),
    ("blue_stained_glass", "light_gray_concrete", "gray_concrete"),
    ("light_blue_stained_glass", "smooth_quartz", "white_concrete"),
    ("gray_stained_glass", "light_gray_concrete", "polished_andesite"),
]
BLOCK_WALLS = ["white_concrete", "smooth_quartz", "light_gray_concrete", "smooth_sandstone", "calcite",
               "white_terracotta", "polished_diorite", "smooth_stone"]
SHOP_COLOURS = ["pink_terracotta", "light_blue_terracotta", "yellow_terracotta", "lime_terracotta",
                "white_terracotta", "cyan_terracotta", "orange_terracotta", "mushroom_stem",
                "light_gray_terracotta", "smooth_sandstone"]
SHUTTERS = ["jungle_trapdoor", "spruce_trapdoor", "warped_trapdoor", "dark_oak_trapdoor", "birch_trapdoor"]
CLAY = ("granite_stairs", "terracotta", "granite_slab")
RED_TILE = ("red_nether_brick_stairs", "red_nether_bricks", "red_nether_brick_slab")
GREY_TILE = ("stone_brick_stairs", "stone_bricks", "stone_brick_slab")
PLINTH = "polished_andesite"
TERRACE = "smooth_stone"


class Out:
    def __init__(self):
        self.blocks = {}
        self.cols = {}       # (x, z) -> (base y, block): foundations down to the real ground
        self.hy = {}         # (x, z) -> (base y, top y)
        self.style = ""
        self.H = 0
        self.cut = None      # (real top y) when cut at the world's top

    def set(self, x, y, z, block):
        if y > P.TOP_Y:
            return
        self.blocks[x, y, z] = block


def boundary(cells):
    out = {}
    for x, z in cells:
        nx = nz = 0
        edge = False
        for dx, dz in N4:
            if (x + dx, z + dz) not in cells:
                nx += dx
                nz += dz
                edge = True
        if edge:
            out[x, z] = (nx, nz)
    return out


def depth(cells):
    """4-neighbour distance from outside: 1 on the boundary."""
    d = {}
    q = deque()
    for (x, z) in cells:
        if any((x + dx, z + dz) not in cells for dx, dz in N4):
            d[x, z] = 1
            q.append((x, z))
    while q:
        x, z = q.popleft()
        for dx, dz in N4:
            c = (x + dx, z + dz)
            if c in cells and c not in d:
                d[c] = d[x, z] + 1
                q.append(c)
    return d


def hexrgb(h):
    if not h or not h.startswith("#") or len(h) != 7:
        return None
    return tuple(int(h[i:i + 2], 16) for i in (1, 3, 5))


def glass_for(colour):
    """Nearest glass set to an OSM building:colour."""
    c = hexrgb(colour)
    if not c:
        return None
    r, g, b = c
    lum = 0.3 * r + 0.59 * g + 0.11 * b
    if lum < 70:
        return GLASS_SETS[6]
    if b > r + 20 and g > r:
        return GLASS_SETS[2] if g > b - 10 else GLASS_SETS[0]
    if b > r + 15:
        return GLASS_SETS[4]
    if lum > 180:
        return GLASS_SETS[3]
    return GLASS_SETS[1]


def wall_for(colour):
    c = hexrgb(colour)
    if not c:
        return None
    r, g, b = c
    lum = 0.3 * r + 0.59 * g + 0.11 * b
    if lum > 200:
        return "white_concrete"
    if lum > 170:
        return "smooth_sandstone" if r > b + 15 else "calcite"
    if lum > 120:
        return "light_gray_concrete" if abs(r - b) < 20 else "white_terracotta"
    return "gray_concrete" if abs(r - b) < 20 else "brown_terracotta"


def is_red(colour):
    c = hexrgb(colour)
    return bool(c and c[0] > c[1] + 40)


ALL_FOOT = set()
_ROADS = None
_GROUNDED = None


def over_open_ground(cells):
    """True when most of a part in the air stands over no grounded mass of the plan (open
    ground a rider can cross), not on a podium."""
    global _GROUNDED
    if _GROUNDED is None:
        _GROUNDED = set()
        for m in P.load():
            if m.lo < 3:
                _GROUNDED |= m.cells
    return sum(c in _GROUNDED for c in cells) * 2 < len(cells)


def near_road(x, z, r=5):
    global _ROADS
    if _ROADS is None:
        _ROADS = P.road_cells()
    for dx in range(-r, r + 1, 2):
        for dz in range(-r, r + 1, 2):
            if (x + dx, z + dz) in _ROADS:
                return True
    return False


def outside_ok(x, z):
    return (x, z) not in ALL_FOOT and (x, z) not in P.keepout() and P.in_box(x, z)


def style_of(b, H, n):
    if b.btype == "roof":
        return "canopy"
    if b.kind in ("colonial", "fullerton", "cityhall", "supremecourt", "victoria", "artshouse"):
        return "colonial"
    if b.btype in ("church", "religious") and H < 40:
        return "colonial"
    if H >= 40:
        return "glass"
    if b.heritage and H <= 30:
        return "colonial" if n > 600 else "shophouse"
    if n < 700 and H <= 20:
        return "shophouse"
    if H >= 28 and b.btype in ("office", "commercial", "hotel"):
        return "glass"
    return "block"


def build(b, g, cells=None):
    """The blocks of mass b standing on ground block y g."""
    rng = random.Random(b.id * 7919 + 17)
    keep = P.keepout() if b.kind not in ("pits",) else P.tight_keepout()
    if cells is None:
        cells = {c for c in b.cells if c not in keep}
    if len(cells) < 4:
        return None
    out = Out()
    base = g + round(P.blocks(b.lo))  # the block below the first floor
    top = P.top_y(g, b.hi)
    cut = None
    if top > P.TOP_Y - 1:
        cut = top
        top = P.TOP_Y - 1  # roof at y 315, a parapet at 316, air at 317 and 318
    if top <= base + 1:
        return None
    H = top - base
    out.H, out.cut = H, cut
    style = style_of(b, H if b.lo < 3 else P.blocks(b.hi), len(cells))
    out.style = style
    bnd = boundary(cells)
    dep = depth(cells)
    floating = b.lo >= 3
    # room to ride under (rage-marina_bay): a part in the air clears FLOAT_AIR, a canopy CANOPY_AIR
    if floating and FLOAT_AIR and base - g < FLOAT_AIR + GROUND_SLACK and over_open_ground(cells):
        base = g + FLOAT_AIR + GROUND_SLACK
        if top <= base + 1:
            top = base + 2
    if style == "canopy" and CANOPY_AIR and top - base - 1 < CANOPY_AIR + GROUND_SLACK:
        top = base + CANOPY_AIR + GROUND_SLACK + 1
    H = top - base
    out.H = H
    for c in cells:
        out.hy[c] = (base, top)

    # palette by role
    gs = glass_for(b.colour) or rng.choice(GLASS_SETS)
    glass, pier, spandrel = gs
    if b.kind == "mbs":
        glass, pier, spandrel = "light_gray_stained_glass", "white_concrete", "light_gray_concrete"
    wall = wall_for(b.colour) or rng.choice(BLOCK_WALLS)
    if style == "colonial":
        wall = "white_concrete" if b.kind in ("cityhall", "supremecourt") else rng.choice(
            ["white_concrete", "smooth_quartz", "calcite", "white_concrete"])
        if b.kind == "fullerton":
            wall = "smooth_sandstone"  # granite-grey and cream: the Fullerton's colour (#c7c3b7)
    trim = {"glass": pier, "colonial": "smooth_quartz", "shophouse": "smooth_quartz"}.get(style, "light_gray_concrete")
    if style == "block" and wall in ("light_gray_concrete", "smooth_stone"):
        trim = "white_concrete"
    period = rng.choice([4, 5, 6]) if style == "glass" else 5 if style == "shophouse" else rng.choice([4, 6])
    storey = 4
    lit_warm = rng.random() < 0.33  # LIGHTING: cool 2 : warm 1 among the office towers
    lamp = WARM_LIGHT if lit_warm else COOL_LIGHT
    shutter = rng.choice(SHUTTERS)
    roof = "flat"
    if style in ("shophouse",) or (style == "colonial" and (is_red(b.roof_colour) or b.kind in ("artshouse", "victoria"))
                                    and b.kind not in ("fullerton", "cityhall", "supremecourt")):
        roof = "pitched"
    if b.roof_shape in ("gabled", "hipped", "pyramidal") and H < 40:
        roof = "pitched"
    tiles = CLAY if style == "shophouse" else RED_TILE if b.kind in ("artshouse",) else CLAY if is_red(b.roof_colour) \
        else GREY_TILE if style == "colonial" and not is_red(b.roof_colour) else CLAY
    if style == "colonial" and roof == "pitched" and not is_red(b.roof_colour) and b.kind != "artshouse":
        tiles = CLAY
    eave = top
    rcap = 0
    if roof == "pitched":
        rcap = 3 if style == "shophouse" else 5
        eave = top - rcap + 1  # the roof rises over the walls up to the top
        if eave <= base + 3:
            roof, eave = "flat", top
    shop = style in ("shophouse", "block", "colonial") and len(cells) > 40 and not floating
    lobby = style == "glass" and not floating
    floor_lit = {}

    def lit_floor(fl):
        if fl not in floor_lit:
            r = random.Random(b.id * 31 + fl // 2).random()  # floors lit in bands of two
            floor_lit[fl] = r < 1.0 / LIT_TOWER
        return floor_lit[fl]

    for (x, z), (nx, nz) in bnd.items():
        ox, oz = (1 if nx > 0 else -1 if nx < 0 else 0), (1 if nz > 0 else -1 if nz < 0 else 0)
        if ox and oz:
            ox, oz = (ox, 0) if (x * 3 + z) % 2 else (0, oz)
        if not ox and not oz:  # outside on opposite sides (a one-block strip): face the first gap
            ox, oz = next((dx, dz) for dx, dz in N4 if (x + dx, z + dz) not in cells)
        fx, fz = x + ox, z + oz
        ix, iz = x - ox, z - oz
        inner = (ix, iz) in cells and (ix, iz) not in bnd
        t = z if abs(nx) >= abs(nz) else x
        street = shop and near_road(fx, fz, r=4) and outside_ok(fx, fz)
        front_free = outside_ok(fx, fz)
        corner = sum((x + dx, z + dz) not in cells for dx, dz in N4) >= 2
        if not floating:
            out.cols[x, z] = (base, PLINTH)
        seg = (t // 5) if style == "shophouse" else 0
        swall = SHOP_COLOURS[(seg * 7 + b.id) % len(SHOP_COLOURS)] if style == "shophouse" else wall
        for y in range(base + (0 if not floating else 1), eave + 1):
            k = y - base - 1  # rows above the floor
            fl, r_ = divmod(k, storey)
            blk = swall
            light = None
            if style == "glass":
                if k < 0:
                    blk = PLINTH
                elif lobby and k < 6:
                    blk = trim if (t % period == 0 or k == 5) else glass
                    light = COOL_LIGHT if k == 5 and t % 3 == 0 else None
                elif y >= eave - 1 and not cut:
                    blk = CROWN_LIGHT if y == eave - 1 else pier  # one lit band at the crown
                elif t % period == 0 or corner:
                    blk = pier
                elif r_ == 0:
                    blk = spandrel
                else:
                    blk = glass
                    if lit_floor(fl) or (t % 23 == b.id % 23):
                        light = lamp
            elif style == "block":
                if k < 0:
                    blk = PLINTH
                elif k < 4 and street:
                    blk = "glass" if (t % period != 0 and k < 3) else trim
                    light = WARM_LIGHT if k == 1 and t % 4 == 1 else None
                elif corner or r_ == 0:
                    blk = wall if not corner else trim
                elif r_ in (1, 2) and t % period != 0:
                    blk = "glass_pane" if False else glass if glass != "glass" else "glass"
                    if (fl * 5 + t // period + b.id) % LIT_TOWER == 0:
                        light = rng.choice((COOL_LIGHT, COOL_LIGHT, WARM_LIGHT))
            elif style == "colonial":
                if k < 0:
                    blk = PLINTH
                elif k == 0:
                    blk = PLINTH
                    if t % 4 == 0 and front_free:
                        blk = CIVIC_LIGHT  # warm floodlight along the base, hidden under a slab outside
                        out.set(fx, y, fz, "smooth_sandstone_slab[type=bottom]")
                elif corner:
                    blk = trim
                elif k < 7 and t % 3 == 0 and front_free and len(cells) > 200:
                    blk = "quartz_pillar"  # the colonnade's columns, engaged in the wall
                elif r_ == 0 and k > 4:
                    blk = trim
                elif r_ in (1, 2) and t % 3 == 1:
                    blk = "glass"
                    if (fl + t // 3 + b.id) % LIT_WARM == 0:
                        light = CIVIC_LIGHT if (t + fl) % 2 else "lantern"
            elif style == "shophouse":
                if k < 0:
                    blk = PLINTH
                elif t % 5 == 0 or corner:
                    blk = "smooth_quartz"  # the pilaster between fronts
                elif k < 3 and street:
                    blk = "glass" if k < 2 else swall
                    light = WARM_LIGHT if k == 0 and t % 5 == 2 else None
                elif r_ in (1, 2) and t % 5 in (2, 3) and k >= 4:
                    blk = "glass"
                    if (fl + t // 5 + b.id) % LIT_WARM == 0:
                        light = rng.choice((CIVIC_LIGHT, WARM_LIGHT))
                    if front_free and r_ == 1:
                        side = "left" if t % 5 == 2 else "right"
                        out.set(fx, y, fz, f"{shutter}[facing={DIRS[(ox, oz)]},half=bottom,open=true]")
                        out.set(fx, y + 1, fz, f"{shutter}[facing={DIRS[(ox, oz)]},half=top,open=true]")
                elif r_ == 0 and k >= 4:
                    blk = "smooth_quartz" if k == 4 else swall
            elif style == "canopy":
                blk = "air"
                if corner or (t % 6 == 0):
                    blk = "light_gray_concrete"
                if y == eave:
                    blk = "smooth_stone_slab[type=top]"
            out.set(x, y, z, blk)
            # back the window: lit, or dark so no void shows
            if inner and blk in (glass, "glass", "light_blue_stained_glass", "light_gray_stained_glass",
                                 "cyan_stained_glass", "blue_stained_glass", "gray_stained_glass"):
                out.set(ix, y, iz, light if light and light != "lantern" else
                        (CIVIC_LIGHT if light == "lantern" else DARK_BACK))
            elif light and inner:
                out.set(ix, y, iz, light)
        # the five-foot way: an awning-deep ledge over the shop fronts
        if style == "shophouse" and street and front_free and not corner and base + 4 < eave:
            out.set(fx, base + 4, fz, "smooth_quartz_slab[type=bottom]")
        # roof edge
        if roof == "flat":
            if style != "canopy":
                out.set(x, top + 1, z, trim if style != "glass" else pier)
        else:
            st, full, slab = tiles
            out.set(x, eave + 1, z, f"{st}[facing={DIRS[(-ox, -oz)]},half=bottom]")
        if floating:
            out.set(x, base + 1, z, spandrel if style == "glass" else wall)

    # inside: roofs and undersides
    for (x, z) in cells:
        if roof == "flat":
            if style == "canopy":
                out.set(x, top, z, "smooth_stone_slab[type=top]")
            elif (x, z) not in bnd:
                out.set(x, top, z, TERRACE)
        else:
            d = dep.get((x, z), 1)
            lvl = min(d, rcap)
            y = eave + lvl
            st, full, slab = tiles
            if (x, z) in bnd:
                continue
            higher = [(dx, dz) for dx, dz in N4 if min(dep.get((x + dx, z + dz), 0), rcap) > lvl]
            if higher and lvl < rcap:
                dx, dz = higher[0]
                out.set(x, y, z, f"{st}[facing={DIRS[(dx, dz)]},half=bottom]")
            elif lvl >= rcap:
                out.set(x, y, z, full if d > rcap else f"{slab}[type=bottom]")
            else:
                out.set(x, y, z, full)
            out.set(x, eave, z, full)  # the attic floor closes the roof from below
        if floating and (x, z) not in bnd:
            out.set(x, base + 1, z, spandrel if style == "glass" else wall)

    # the door, on a wall near a road
    if not floating and style not in ("canopy",):
        rd = sorted((c for c in bnd if abs(bnd[c][0]) + abs(bnd[c][1]) == 1 and near_road(*c, r=4)),
                    key=lambda c: (c[0] * 31 + c[1] * 17) % 97)
        if rd:
            c = rd[0]
            nx, nz = bnd[c]
            facing = DIRS[(nx, nz)]
            if top > base + 4:
                door = "dark_oak_door" if style in ("colonial", "shophouse") else "iron_door"
                out.set(c[0], base + 1, c[1], f"{door}[facing={facing},half=lower,hinge=left,open=false]")
                out.set(c[0], base + 2, c[1], f"{door}[facing={facing},half=upper,hinge=left,open=false]")
                out.set(c[0], base + 3, c[1], trim)

    # roof clutter (keralis-streetscape): AC units, vent drums, planters; a helipad on the tallest;
    # the cut towers' flat roofs dark but for a ring of lanterns
    if roof == "flat" and style != "canopy":
        inner_c = sorted(c for c in cells if dep.get(c, 1) >= 3)
        if cut:
            for (x, z) in sorted(c for c in cells if dep.get(c, 1) == 2):
                if (x * 7 + z * 3) % 7 == 0:
                    out.set(x, top + 1, z, "lantern")
        else:
            rng.shuffle(inner_c)
            used = set()
            n = max(1, len(cells) // 80)
            for (x, z) in inner_c:
                if n <= 0:
                    break
                if any((x + dx, z + dz) in used for dx in range(-3, 4) for dz in range(-3, 4)):
                    continue
                used.add((x, z))
                n -= 1
                r = rng.random()
                if r < 0.5:
                    out.set(x, top + 1, z, "light_gray_concrete")
                    out.set(x, top + 2, z, "iron_trapdoor[facing=north,half=bottom,open=false]")
                elif r < 0.7:
                    out.set(x, top + 1, z, "cauldron")
                else:
                    out.set(x, top + 1, z, "potted_azalea_bush")
            if style == "glass" and P.blocks(b.hi) > 150 and len(inner_c) > 120:
                cx, cz = round(sum(c[0] for c in cells) / len(cells)), round(sum(c[1] for c in cells) / len(cells))
                pad = [(cx + dx, cz + dz) for dx in range(-4, 5) for dz in range(-4, 5)]
                if all(dep.get(p, 0) >= 2 for p in pad):
                    for (px, pz) in pad:
                        edge = abs(px - cx) == 4 or abs(pz - cz) == 4
                        out.set(px, top + 1, pz, "yellow_concrete" if edge else "gray_concrete")
                        if edge and (px + pz) % 4 == 0:
                            out.set(px, top + 1, pz, CROWN_LIGHT)
                    for d in range(-2, 3):
                        out.set(cx + d, top + 1, cz, "white_concrete")
                        out.set(cx - 2, top + 1, cz + d, "white_concrete")
                        out.set(cx + 2, top + 1, cz + d, "white_concrete")

    # passages through buildings (OSM building_passage): room to ride under
    if not floating:
        for line in P.PASSAGES:
            for lx, lz in line:
                for dx in (-1, 0, 1):
                    for dz in (-1, 0, 1):
                        c = (int(lx) + dx, int(lz) + dz)
                        if c in cells:
                            clear = min(top - 2, base + PASSAGE_AIR + 1)
                            for y in range(base + 1, clear):
                                out.set(c[0], y, c[1], "air")
                            if c in bnd:
                                out.set(c[0], clear, c[1], trim)
    return out
