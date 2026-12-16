"""Las Vegas buildings: blocks for every building from the plan (keralis-las_vegas).

Each building is a shell on its footprint: walls on the boundary from its own
ground to a flat roof at the map's height (cut at y 316 for the seven), a
roof surface over the inside, and the light pass from light.py. World
coordinates; heights through the frame.

The kit (keralis-modular / keralis-modern), recoloured per resort:
  tower    hotel slab: storeys of 3 m, piers every 6, glass between with a
           spandrel line per floor, lit rooms in clusters, a crown band.
  podium   casino or mall: glossy polished walls; on the faces to the Strip
           and the boulevards, colour fields 8-30 m wide, edge-lit, and a
           marquee pylon at the street.
  garage   car park: open decks every 3 m with a parapet, columns every 6,
           a lantern every 10 m on the outer edge.
  low      the city behind: desert stucco, windows every 4, shopfronts and
           awnings on the street, parapet, rooftop units, mostly dark.
  canopy   a porte-cochère or roof on posts (map: building=roof), open below.
  bridge   a skybridge (map: building=bridge), a glazed tube from 6 m up.
"""
import math
import random

from . import light as LT
from . import plan as P

N4 = [(0, -1), (0, 1), (1, 0), (-1, 0)]
DIRS = {(0, -1): "north", (0, 1): "south", (1, 0): "east", (-1, 0): "west"}
STOREY = 3  # metres; hotel floors
# Riding clearance (finishing pass, rage-las_vegas 2026-12-13; WORLD_CONFIG.md "Room to ride under"):
# what overhangs a street or pavement leaves 5 blocks of air over it. None/0 rebuilds the old values.
GROUND_SLACK = 1  # a pavement or kerb stands up to 1 over the terrain
AWNING_AIR = 5    # shop awnings: 5 of air over the pavement (was 2 m up, 4 over the plinth)
CANOPY_AIR = 5    # porte-cocheres (building=roof): 5 of air under the lights hung beneath the roof
CANOPY_LIFT = {135029777: 2}  # measured in the world: placed 11 under the map's ground, its corner
                              # stands over a road higher than the rest (3 of air under the light)
TOWER_CORE_AIR = 5  # a tower's dark core behind the glass starts 5 of air over its own floor (it
                    # started at 6 m over the median ground: 4 of air in the lobby on a slope)

LOW_WALLS = ["smooth_sandstone", "white_terracotta", "cut_sandstone", "light_gray_concrete", "calcite",
             "white_terracotta", "smooth_sandstone", "terracotta", "mushroom_stem", "birch_planks"]
LOW_TRIM = {"smooth_sandstone": "sandstone", "white_terracotta": "smooth_quartz", "cut_sandstone": "smooth_sandstone",
            "light_gray_concrete": "white_concrete", "calcite": "smooth_quartz", "terracotta": "smooth_sandstone",
            "mushroom_stem": "smooth_quartz", "birch_planks": "stripped_birch_log"}
AWNINGS = ["red_wool", "green_wool", "blue_wool", "white_wool", "orange_wool", "cyan_wool", "yellow_wool"]
GLOSSY = {"white_concrete": "polished_diorite", "smooth_sandstone": "smooth_sandstone", "light_gray_concrete": "polished_andesite",
          "white_terracotta": "smooth_quartz", "black_concrete": "polished_blackstone", "gray_concrete": "polished_andesite",
          "brown_terracotta": "polished_granite", "orange_terracotta": "polished_granite", "light_blue_terracotta": "polished_diorite"}
DEFAULT_TOWER = dict(wall="white_concrete", glass="light_gray_stained_glass", trim="light_gray_concrete", neon=None)
ROOF = "smooth_stone"
PLINTH = "polished_andesite"


class Out:
    def __init__(self):
        self.blocks = {}
        self.cols = {}  # (x, z) -> (base y, foundation block)
        self.hy = {}  # (x, z) -> (ground y, roof y)
        self.elevated = False
        self.style = ""
        self.H = 0

    def set(self, x, y, z, block):
        if y > P.CUT_Y:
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


def outward(nx, nz, x, z):
    ox, oz = (1 if nx > 0 else -1 if nx < 0 else 0), (1 if nz > 0 else -1 if nz < 0 else 0)
    if ox and oz:
        ox, oz = (ox, 0) if (x * 3 + z) % 2 else (0, oz)
    if not ox and not oz:
        ox = 1
    return ox, oz


def along(x, z, ox, oz):
    return z if ox else x


# -- where the show is: distance (coarse, 8 blocks) to the Strip and the boulevards ----------

C = 8
_SHOW = None


def show_dist():
    """Coarse distance in metres from the lap and the main boulevards, up to 120."""
    global _SHOW
    if _SHOW is None:
        seeds = {(math.floor(x) // C, math.floor(z) // C) for x, z in P.LAP_LINE[::4]}
        seeds |= {(x // C, z // C) for x, z in P.main_road_cells()}
        dist = {s: 0 for s in seeds}
        front = list(seeds)
        d = 0
        while front and d < 120 // C:
            d += 1
            nxt = []
            for cx, cz in front:
                for dx, dz in N4:
                    n = (cx + dx, cz + dz)
                    if n not in dist:
                        dist[n] = d * C
                        nxt.append(n)
            front = nxt
        _SHOW = dist
    return _SHOW


def dist_show(x, z):
    return show_dist().get((x // C, z // C), 999)


def faces_show(x, z, ox, oz, reach=90):
    """A wall faces the show if looking out from it the Strip or a boulevard comes nearer."""
    d0 = dist_show(x, z)
    d1 = dist_show(x + ox * 24, z + oz * 24)
    return d1 < d0 and d1 <= reach


# -- the kit ----------------------------------------------------------------------------------

def kind_of(b, H, n):
    t = b.tags
    bt = t.get("building") or t.get("building:part") or ""
    name = b.name.lower()
    if bt == "bridge":
        return "bridge"
    if bt == "roof":
        return "canopy"
    if bt in ("parking", "garage", "garages") or "parking" in name or "garage" in name or "parking lot" in name:
        return "garage"
    if H >= 40 / P.SCALE:
        return "tower"
    if n > 2500 or (b.ident and n > 600) or (n > 600 and dist_show(*map(int, b.centre)) <= 60):
        return "podium"
    return "low"


def build(b):
    rng = random.Random(b.id * 7919 + 17)
    keep = P.keepout()
    elevated = b.bottom_m >= 4
    cells = {c for c in b.cells if elevated or c not in keep}
    if len(cells) < 4:
        return None
    out = Out()
    out.elevated = elevated
    gys = sorted(P.ground_y(x, z) for x, z in list(cells)[:: max(1, len(cells) // 200)])
    gmed = gys[len(gys) // 2]
    H = P.up(b.top_m)
    roof_y = min(P.CUT_Y, gmed + H)
    cut = gmed + H > P.CUT_Y
    out.cut = cut
    bot_y = gmed + P.up(b.bottom_m) if elevated else None
    style = kind_of(b, roof_y - gmed, len(cells))
    out.style = style
    out.H = roof_y - gmed
    bnd = boundary(cells)
    ident = b.ident or {}
    seed = b.id
    hue = (ident.get("neon") if ident else None)
    if style == "tower":
        idt = ident or DEFAULT_TOWER
        wall, glass, trim = idt["wall"], idt["glass"], idt["trim"]
    elif style == "podium":
        wall = GLOSSY.get(ident.get("wall"), ident.get("wall")) if ident else rng.choice(["polished_andesite", "polished_diorite", "smooth_quartz", "smooth_sandstone"])
        glass = ident.get("glass", "glass") if ident else "glass"
        trim = ident.get("trim", "smooth_quartz") if ident else "smooth_quartz"
    elif style == "garage":
        wall, glass, trim = "light_gray_concrete", None, "smooth_stone"
    else:
        wall = rng.choice(LOW_WALLS)
        trim = LOW_TRIM[wall]
        glass = "glass_pane" if rng.random() < 0.5 else "gray_stained_glass_pane"
    neon = LT.neon_set(hue, seed) if (style == "podium" and (hue or dist_show(*map(int, b.centre)) <= 90)) else None
    awning = rng.choice(AWNINGS)
    for c in cells:
        out.hy[c] = (P.ground_y(*c) if not elevated else bot_y, roof_y)

    if style in ("canopy", "bridge"):
        if bot_y is None:
            bot_y = roof_y - 1 if style == "canopy" else gmed + P.up(6)
        _elevated(out, b, cells, bnd, bot_y, roof_y, style, trim if style == "bridge" else "smooth_quartz")
        return out

    period = {"tower": 6, "podium": 7, "garage": 6, "low": 4}[style]
    for (x, z), (nx, nz) in bnd.items():
        g = P.ground_y(x, z)
        out.cols[x, z] = (g, PLINTH)
        ox, oz = outward(nx, nz, x, z)
        t = along(x, z, ox, oz)
        side = (ox, oz)
        ix, iz = x - ox, z - oz
        inner = (ix, iz) in cells and (ix, iz) not in bnd
        show = style == "podium" and neon and faces_show(x, z, ox, oz)
        top = roof_y if cut else roof_y  # walls up to the roof row
        for y in range(g, top + 1):
            k = y - g  # rows above this column's ground
            u = y - gmed
            blk = wall
            src = None
            if style == "tower":
                fl = u // STOREY
                r = u % STOREY
                crown = not cut and y > roof_y - 6 or cut and P.CUT_Y - 6 <= y <= P.CUT_Y - 1
                if k == 0:
                    blk = PLINTH
                elif u < 6:  # the lobby
                    blk = trim if t % period == 0 else ("glass" if k < 5 else trim)
                    if blk == "glass" and inner:
                        src = LT.WARM
                elif crown and t % period != 0:
                    blk, src = LT.crown(hue, seed)
                    if not inner:
                        blk = src
                        src = None
                elif t % period == 0:
                    blk = trim
                elif r == 0:
                    blk = wall
                else:
                    blk = glass
                    if inner:
                        src = LT.window_light(seed, fl, t // 2, side[0] * 3 + side[1])
            elif style == "podium":
                if k == 0:
                    blk = PLINTH
                elif k < 5 and t % period not in (0,):  # glazed ground floor, open to the street
                    blk = glass if k < 4 else trim
                    if inner and k < 4 and show:
                        src = LT.WARM
                elif show:
                    blk, src = _field(t, k, roof_y - g, neon, hue, seed, wall, trim, side)
                    if src and not inner:
                        blk, src = src, None
                elif k % 5 == 0:
                    blk = trim
            elif style == "garage":
                r = k % STOREY
                if k == 0 or r == 0:
                    blk = trim  # deck edge
                elif r == 1:
                    blk = wall  # parapet
                elif t % period == 0:
                    blk = "stone"  # column
                else:
                    blk = "air"
            else:  # low
                fl = max(0, (k - 1)) // 4
                r = (k - 1) % 4
                street = dist_show(x, z) <= 16 or (ox * 0 == 0 and _near_road(x + ox * 4, z + oz * 4))
                if k == 0:
                    blk = PLINTH
                elif k <= 3 and street and t % period != 0 and len(cells) > 60:
                    blk = "glass" if k < 3 else trim
                elif r in (1, 2) and t % period == 2:
                    blk = glass
                    if inner:
                        src = LT.low_window_light(seed, fl, t)
                elif r == 0 and k > 1:
                    blk = wall
            out.set(x, y, z, blk)
            if src and inner:
                out.set(ix, y, iz, src)
        # parapet and the outer edge things
        if not cut:
            out.set(x, roof_y + 1, z, trim if style != "garage" else wall)
        fx, fz = x + ox, z + oz
        free = _outside_ok(fx, fz)
        if style == "garage" and free and t % LT.PARK_SPACING == 0:
            for y in range(g + 2, roof_y, STOREY):
                out.set(x, y, z, LT.PARK_LANTERN)  # on the deck edge, in the parapet's line
        if style == "low" and free and len(cells) > 60 and t % period != 0 and _near_road(x + ox * 4, z + oz * 4):
            if AWNING_AIR:
                ay = max(g, P.ground_y(fx, fz)) + GROUND_SLACK + AWNING_AIR + 1
                ok = ay <= roof_y + 1  # at most level with the parapet
            else:
                ay = g + 4
                ok = ay < roof_y
            if ok:
                out.set(fx, ay, fz, awning)
    # the roof, and garage decks round the edge
    inside = [c for c in cells if c not in bnd]
    for (x, z) in inside:
        out.set(x, roof_y, z, ROOF)
        if style == "garage":
            near = any((x + dx, z + dz) not in cells for dx in (-6, 0, 6) for dz in (-6, 0, 6))
            if near:
                g = P.ground_y(x, z)
                for y in range(g + STOREY, roof_y, STOREY):
                    out.set(x, y, z, "smooth_stone")
    if style == "tower":
        # inside the glass, a dark core one in from the façade so the rooms do not show the void
        for (x, z), (nx, nz) in bnd.items():
            ox, oz = outward(nx, nz, x, z)
            ix, iz = x - 2 * ox, z - 2 * oz
            if (ix, iz) in cells and (ix, iz) not in bnd and (x - ox, z - oz) not in bnd:
                y0 = gmed + 6
                if TOWER_CORE_AIR:
                    y0 = max(y0, P.ground_y(ix, iz) + GROUND_SLACK + TOWER_CORE_AIR + 1)
                for y in range(y0, roof_y, 2):
                    if (ix, y, iz) not in out.blocks:
                        out.set(ix, y, iz, "black_concrete")
    _roof_things(out, b, cells, bnd, roof_y, style, cut, rng)
    _door(out, cells, bnd, trim)
    if style == "podium" and neon:
        _marquee(out, b, cells, bnd, neon, gmed, seed)
    return out


def _field(t, k, h, neon, hue, seed, wall, trim, side):
    """A podium's show face: colour fields 8-30 m wide, from 5 m up to the top less 2,
    in turn from the casino's set, edge-lit top and bottom; plain wall between."""
    span, gap = 22, 6
    q = t // (span + gap)
    w = t % (span + gap)
    top = min(h - 2, 25)
    if w >= span or k < 5 or k > top:
        return (trim if k % 5 == 0 else wall), None
    if hue == "led":  # the Cosmopolitan's LED wall: a checker of magenta and cyan, the brightest face
        g, s = neon[(t + k) % 2]
        return g, s
    g, s = neon[(q + seed) % len(neon)]
    if k == 5 or k == top or w == 0 or w == span - 1:
        if hue == "caesars" and w in (0, span - 1):
            return "quartz_pillar", None
        return s, None  # the lit edge
    return g, s


def _outside_ok(x, z):
    return (x, z) not in P.keepout() and P.in_box(x, z) and (x, z) not in FOOT


FOOT = set()
_RD = None


def _near_road(x, z, r=3):
    global _RD
    if _RD is None:
        _RD = P.road_cells()
    return any((x + dx, z + dz) in _RD for dx in (-r, 0, r) for dz in (-r, 0, r))


def _elevated(out, b, cells, bnd, bot, roof, style, trim):
    """Canopies: a lit roof slab on posts. Skybridges: deck, glass sides, roof."""
    roof = max(roof, bot + 3)
    if style == "canopy" and CANOPY_AIR:  # the light under the roof (roof - 1) clears the highest ground
        roof = max(roof, max(P.ground_y(*c) for c in cells) + GROUND_SLACK + CANOPY_AIR + 2)
        roof += CANOPY_LIFT.get(b.id, 0)
    for (x, z) in cells:
        edge = (x, z) in bnd
        if style == "canopy":
            out.set(x, roof, z, "smooth_quartz_slab[type=bottom]" if edge else "smooth_quartz")
            if not edge and (x + z) % 6 == 0:
                out.set(x, roof - 1, z, LT.WHITE)
            if edge and (x % 8 == 0 and z % 8 == 0) and (x, z) not in P.keepout():
                g = P.ground_y(x, z)
                for y in range(g + 1, roof):
                    out.set(x, y, z, "quartz_pillar")
                out.cols[x, z] = (g + 1, "quartz_pillar")
        else:
            out.set(x, bot, z, trim)
            out.set(x, roof, z, "smooth_stone_slab[type=bottom]")
            if edge:
                for y in range(bot + 1, roof):
                    out.set(x, y, z, "light_blue_stained_glass")
                out.set(x, bot, z, LT.WHITE if (x + z) % 2 == 0 else trim)


def _roof_things(out, b, cells, bnd, roof_y, style, cut, rng):
    """keralis-streetscape: AC units, vent drums, a helipad or a roof pool on a tower."""
    if cut or style == "garage":
        return
    inner = sorted(c for c in cells if c not in bnd and all((c[0] + dx, c[1] + dz) in cells
                   for dx in (-2, 0, 2) for dz in (-2, 0, 2)))
    rng.shuffle(inner)
    used = set()
    n = max(1, len(cells) // 120)
    for (x, z) in inner:
        if n <= 0:
            break
        if any((x + dx, z + dz) in used for dx in range(-3, 4) for dz in range(-3, 4)):
            continue
        used.add((x, z))
        n -= 1
        r = rng.random()
        if r < 0.55:
            out.set(x, roof_y + 1, z, "light_gray_concrete")
            out.set(x, roof_y + 2, z, "iron_trapdoor[facing=north,half=bottom,open=false]")
        elif r < 0.8:
            out.set(x, roof_y + 1, z, "cauldron")
        else:
            out.set(x, roof_y + 1, z, "smooth_stone_slab[type=bottom]")
    if style == "tower" and len(inner) > 200:  # a helipad: a pale square, lit corners
        cx, cz = inner[0]
        sq = [(cx + dx, cz + dz) for dx in range(-3, 4) for dz in range(-3, 4)]
        if all(c in cells and c not in bnd for c in sq):
            for (x, z) in sq:
                edge = abs(x - cx) == 3 or abs(z - cz) == 3
                out.set(x, roof_y, z, "yellow_concrete" if edge else "gray_concrete")
                out.set(x, roof_y + 1, z, "air")
            for dx, dz in ((-3, -3), (3, -3), (-3, 3), (3, 3)):
                out.set(cx + dx, roof_y, cz + dz, LT.WHITE)


def _door(out, cells, bnd, trim):
    rd = [c for c in bnd if abs(bnd[c][0]) + abs(bnd[c][1]) == 1]
    for c in sorted(rd, key=lambda c: (c[0] * 31 + c[1] * 17) % 97):
        nx, nz = bnd[c]
        if _near_road(c[0] + nx * 3, c[1] + nz * 3):
            g = P.ground_y(*c)
            if out.hy[c][1] > g + 4:
                f = DIRS[(nx, nz)]
                out.set(c[0], g + 1, c[1], f"dark_oak_door[facing={f},half=lower,hinge=left,open=false]")
                out.set(c[0], g + 2, c[1], f"dark_oak_door[facing={f},half=upper,hinge=left,open=false]")
            return


def _marquee(out, b, cells, bnd, neon, gmed, seed):
    """One marquee pylon at the street, 6 x 25 m: a black frame, a colour field inside,
    chaser dots of end rods every 1 m round it. Only for a big casino on the show."""
    if len(cells) < 3000:
        return
    best = None
    for (x, z), (nx, nz) in bnd.items():
        ox, oz = outward(nx, nz, x, z)
        if not faces_show(x, z, ox, oz, 60):
            continue
        for d in range(6, 30):
            px, pz = x + ox * d, z + oz * d
            if not _outside_ok(px, pz):
                break
            if dist_show(px, pz) <= 8:
                # the pylon stands here, its face across the outward line
                ax, az = (0, 1) if ox else (1, 0)
                cells6 = [(px + ax * i, pz + az * i) for i in range(-3, 3)]
                if all(_outside_ok(*c) and not _near_road(*c, r=2) for c in cells6):
                    cand = (dist_show(px, pz), (x * 7 + z) % 13, cells6, (ox, oz))
                    if best is None or cand[:2] < best[:2]:
                        best = cand
                break
    if not best:
        return
    _, _, row, (ox, oz) = best
    g = min(P.ground_y(*c) for c in row)
    hgt = P.blocks(25)
    hgt = int(round(hgt))
    for i, (x, z) in enumerate(row):
        out.cols[x, z] = (g, PLINTH)
        out.hy[x, z] = (g, g + hgt)
        for k in range(0, hgt + 1):
            y = g + k
            edge = i in (0, 5) or k in (0, 1, hgt)
            if edge:
                blk = "black_concrete"
                if k >= 2 and i in (0, 5) and k % 1 == 0:
                    blk = "black_concrete"
            else:
                gl, s = neon[(k // 6 + seed) % len(neon)]
                blk = s if k % 6 == 0 else gl
            out.set(x, y, z, blk)
        # chaser dots on both faces
        for k in range(2, hgt):
            for s_ in (1, -1):
                fx, fz = x + ox * s_, z + oz * s_
                if (i in (0, 5) or k in (2, hgt - 1)) and _outside_ok(fx, fz):
                    out.set(fx, g + k, fz, f"end_rod[facing={DIRS[(ox * s_, oz * s_)]}]")
    # behind the glass of the field, the source: the pylon is two deep, the back row lit
    for i, (x, z) in enumerate(row):
        bx, bz = x - ox, z - oz
        if not _outside_ok(bx, bz) or i in (0, 5):
            continue
        out.cols[bx, bz] = (g, PLINTH)
        out.hy[bx, bz] = (g, g + hgt)
        for k in range(0, hgt + 1):
            out.set(bx, g + k, bz, "black_concrete" if k in (0, 1, hgt) else LT.WHITE)
