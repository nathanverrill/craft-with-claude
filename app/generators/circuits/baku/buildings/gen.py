"""Baku buildings: blocks for every building from the plan (keralis).

Each building is a shell, after Monaco's: facades on its footprint's boundary from
its own ground up to its roof, a roof over the inside, the street life outside
(balconies, enclosed wooden balconies, shopfronts, roof clutter). There is no laser
scan here: heights come from the map (height, else levels times the storey of the
building's style, else the district's usual), and on a slope the roof steps down a
storey at a time with the ground, so a long building on the Old City hill terraces.

The kit (keralis-modular), recoloured per plot by palette roles:
  belle   the oil-boom city (1880-1914): honey sandstone, carved courses at every
          floor, tall windows with keystones, balconies with iron rails, a deep
          cornice; corner buildings carry a domed turret; some have a low hipped
          metal roof.
  old     the Old City: rough sandstone weathered darker low down, small windows,
          one wooden enclosed balcony (shushabend) on the street, flat roofs.
  soviet  five to sixteen storeys of white or sandstone panels, window bands,
          glazed-in loggias stacked up the facade, machine rooms on the roof.
  tower   glass curtain walls with fins, floor slabs, a crown.
  house   low stucco buildings outside the centre.
  canopy  roofs on posts (building=roof, carports).
"""
import math
import random
from collections import Counter, deque

from . import plan as P

N4 = [(0, -1), (0, 1), (1, 0), (-1, 0)]
DIRS = {(0, -1): "north", (0, 1): "south", (1, 0): "east", (-1, 0): "west"}

PLINTH = "polished_andesite"
GLASS = "glass_pane"
SHOP_GLASS = "glass"
LIGHT = "glowstone"
INSIDE_DARK = "gray_concrete"

BELLE_WALLS = ["smooth_sandstone", "smooth_sandstone", "sandstone", "smooth_sandstone", "cut_sandstone"]
OLD_WALLS = ["sandstone", "sandstone", "smooth_sandstone"]
SOVIET_WALLS = ["white_concrete", "calcite", "smooth_sandstone", "white_terracotta", "smooth_stone",
                "light_gray_concrete", "white_concrete", "smooth_sandstone"]
HOUSE_WALLS = ["white_terracotta", "smooth_sandstone", "calcite", "sandstone", "white_concrete"]
TOWER_GLASS = ["light_blue_stained_glass", "glass", "light_gray_stained_glass", "cyan_stained_glass", "glass"]
TOWER_FIN = ["white_concrete", "light_gray_concrete", "smooth_quartz", "iron_block"]
TRIM = {"smooth_sandstone": "cut_sandstone", "sandstone": "cut_sandstone", "cut_sandstone": "smooth_sandstone",
        "white_concrete": "light_gray_concrete", "calcite": "smooth_stone", "white_terracotta": "smooth_sandstone",
        "smooth_stone": "light_gray_concrete", "light_gray_concrete": "smooth_stone"}
STAIR = {"cut_sandstone": "smooth_sandstone_stairs", "smooth_sandstone": "smooth_sandstone_stairs",
         "sandstone": "sandstone_stairs", "light_gray_concrete": "stone_stairs", "smooth_stone": "stone_stairs",
         "smooth_quartz": "smooth_quartz_stairs"}
SLAB = {"cut_sandstone": "cut_sandstone_slab", "smooth_sandstone": "smooth_sandstone_slab",
        "sandstone": "sandstone_slab", "light_gray_concrete": "smooth_stone_slab", "smooth_stone": "smooth_stone_slab",
        "smooth_quartz": "smooth_quartz_slab"}
# low hipped metal roofs of the oil-boom city: grey zinc, painted red or green
HIP_ROOFS = [("deepslate_tile_stairs", "deepslate_tiles"), ("stone_brick_stairs", "stone_bricks"),
             ("waxed_weathered_cut_copper_stairs", "waxed_weathered_cut_copper"),
             ("granite_stairs", "terracotta"), ("deepslate_tile_stairs", "deepslate_tiles")]
DOMES = ["waxed_weathered_cut_copper", "deepslate_tiles", "waxed_oxidized_cut_copper", "deepslate_tiles"]
SHUSHABEND = ["spruce", "dark_oak", "spruce", "mangrove"]  # the Old City's enclosed wooden balconies
# Room to ride under (WORLD_CONFIG: 5 blocks of air over any way). Anything that sticks out of a
# facade starts RIDE + 1 above the ground outside it. rage-baku, finishing pass: raised from 4 air.
RIDE = 5
STRICT = True  # a balcony railing or loggia only over its own floor slab (False: as before, for clearance_fix)
AWNINGS = ["red_wool", "green_wool", "white_wool", "brown_wool", "blue_wool"]

STOREY_M = {"belle": 4.2, "old": 3.4, "soviet": 3.0, "tower": 3.6, "house": 3.2, "canopy": 4.0}
GROUND_FLOOR = {"belle": 5, "old": 4, "soviet": 4, "tower": 5, "house": 4, "canopy": 4}


class Out:
    def __init__(self):
        self.blocks = {}
        self.cols = {}  # (x, z) -> (base y, foundation block): foundations go down to the real ground
        self.outside = set()
        self.over = set()
        self.hy = {}
        self.H = 0
        self.style = ""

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
        edge = False
        for dx, dz in N4:
            if (x + dx, z + dz) not in cells:
                nx += dx
                nz += dz
                edge = True
        if edge:
            out[x, z] = (nx, nz)
    return out


def corners(cells, bnd):
    """Real corners only: outside on two perpendicular sides, both walls straight for 4."""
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
                    if run(x, z, a[0], a[1], -b[0], -b[1]) >= 4 and run(x, z, b[0], b[1], -a[0], -a[1]) >= 4:
                        out.add((x, z))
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


ALL_FOOT = set()


def near_road(x, z, r=6):
    rd = P.road_cells()
    for dx in range(-r, r + 1, 2):
        for dz in range(-r, r + 1, 2):
            if (x + dx, z + dz) in rd:
                return True
    return False


def outside_ok(x, z):
    return (x, z) not in ALL_FOOT and (x, z) not in P.keepout() and P.in_box(x, z)


def style_of(b, rng):
    """(style, height in metres)."""
    if b.kind == "canopy":
        return "canopy", 5.0
    if b.kind == "glasstower":
        h = b.height_m or (b.levels or 20) * STOREY_M["tower"]
        return "tower", h
    h, lv = b.height_m, b.levels
    n = len(b.cells)
    if b.kind == "govhouse":  # 10 storeys on the map; storey height guessed (f1_issues.md)
        return "belle", 41.0
    if b.kind == "philharmonic":
        return "belle", 14.0
    if b.old or b.kind in ("divankhana", "mosque", "tomb"):
        if lv is None:
            lv = 1 if n < 40 else 2 if n < 400 else 3
        return "old", h or lv * STOREY_M["old"] + 0.6
    tall = (h or 0) >= 50 or (lv or 0) >= 17 or b.tags.get("building:material", "").startswith("glass")
    if tall:
        return "tower", h or lv * STOREY_M["tower"] + 2
    centre = P.in_centre(*b.centre)
    if lv is None and h is None:
        if n < 60:
            lv = 1
        elif n < 160:
            lv = 2
        elif centre:
            lv = rng.choice([3, 4, 4, 5])
        else:
            lv = rng.choice([2, 5, 5, 9])
    if lv is None:
        lv = max(1, round(h / 3.3))
    if centre and lv <= 6:
        return "belle", h or GROUND_FLOOR["belle"] + (lv - 1) * STOREY_M["belle"] + 1
    if lv >= 5:
        return "soviet", h or lv * STOREY_M["soviet"] + 1
    return "house", h or lv * STOREY_M["house"] + 0.8


def terraces(cells, Hb, storey):
    """Per cell (ground block y, roof block y): the roof follows the ground in whole storeys."""
    g = {c: P.ground_y(*c) for c in cells}
    gmin = min(g.values())
    relief = max(g.values()) - gmin
    out = {}
    for c, gy in g.items():
        step = (gy - gmin) // storey if relief > storey else 0
        base = gmin + step * storey
        top = min(P.TOP_Y - 1, max(base + Hb, gy + 3))
        out[c] = (gy, top)
    return out, gmin


def build(b):
    rng = random.Random(b.id * 7919 + 17)
    keep = P.keepout()
    cells = {c for c in b.cells if c not in keep}
    if len(cells) < 4:
        return None
    style, H_m = style_of(b, rng)
    storey = max(3, round(P.blocks(STOREY_M[style])))
    ground_h = round(P.blocks(GROUND_FLOOR[style]))
    Hb = max(3, round(P.blocks(H_m)))
    hy, gmin = terraces(cells, Hb, storey)
    out = Out()
    out.style = style
    out.H = H_m
    out.hy = hy
    bnd = boundary(cells)
    cor = corners(cells, bnd)
    dep = depth(cells)
    n = len(cells)

    # palette roles
    if style == "belle":
        wall = rng.choice(BELLE_WALLS)
        trim = "cut_sandstone" if wall != "cut_sandstone" else "smooth_sandstone"
        accent = "chiseled_sandstone"
        if rng.random() < 0.25:
            trim, accent = "smooth_quartz", "chiseled_quartz_block"
    elif style == "old":
        wall = rng.choice(OLD_WALLS)
        trim, accent = "cut_sandstone", "chiseled_sandstone"
    elif style == "soviet":
        wall = rng.choice(SOVIET_WALLS)
        trim = TRIM[wall]
        accent = trim
    elif style == "tower":
        wall = rng.choice(TOWER_FIN)
        trim = "smooth_quartz" if wall != "smooth_quartz" else "light_gray_concrete"
        accent = trim
    else:
        wall = rng.choice(HOUSE_WALLS)
        trim = TRIM.get(wall, "smooth_sandstone")
        accent = trim
    if b.kind == "philharmonic":
        wall, trim, accent = "smooth_sandstone", "smooth_quartz", "chiseled_quartz_block"
    stair = STAIR.get(trim, "smooth_sandstone_stairs")
    slab = SLAB.get(trim, "smooth_sandstone_slab")
    tglass = rng.choice(TOWER_GLASS)
    out.wall = wall
    period = {"belle": rng.choice([3, 4]), "old": 4, "soviet": 3, "tower": 4, "house": rng.choice([3, 4]),
              "canopy": 4}[style]
    loggia_mod = rng.choice([5, 6, 7])  # soviet: which vertical stacks carry glazed loggias
    loggia_glass = rng.choice(["glass_pane", "white_stained_glass_pane", "light_blue_stained_glass_pane"])
    shop_any = style in ("belle", "soviet", "house", "tower") and n > 60
    awning = rng.choice(AWNINGS)
    balcony_storeys = {1} | ({rng.choice([2, 3])} if rng.random() < 0.5 else set())
    # roof
    hip = None
    if style == "belle" and rng.random() < 0.35 and n < 2500:
        hip = rng.choice(HIP_ROOFS)
    elif style == "house" and rng.random() < 0.3 and n < 900:
        hip = rng.choice(HIP_ROOFS[3:])
    roof_floor = {"old": rng.choice(["smooth_sandstone", "smooth_sandstone", "light_gray_terracotta"]),
                  "soviet": "smooth_stone", "tower": "smooth_stone", "belle": "smooth_stone",
                  "house": "smooth_stone", "canopy": "smooth_stone_slab"}[style]

    def window_t(x, z, nx, nz):
        return z if abs(nx) >= abs(nz) else x

    if style == "canopy":
        return _canopy(b, cells, hy, bnd, out)

    # the door: on a straight wall nearest a road
    door = None
    rd = [c for c in bnd if c not in cor and abs(bnd[c][0]) + abs(bnd[c][1]) == 1]
    for c in sorted(rd, key=lambda c: (c[0] * 31 + c[1] * 17) % 97):
        if near_road(*c, r=5):
            door = c
            break

    # shushabend (Old City): one run of three straight wall cells facing a lane
    shush = set()
    if style == "old" and Hb >= storey + ground_h:
        runs = [c for c in rd if near_road(*c, r=6)]
        rng.shuffle(runs)
        for (x, z) in runs:
            nx, nz = bnd[x, z]
            ax, az = (0, 1) if nx else (1, 0)
            trio = [(x - ax, z - az), (x, z), (x + ax, z + az)]
            if all(t in bnd and bnd[t] == (nx, nz) and t not in cor for t in trio):
                shush = set(trio)
                wood = rng.choice(SHUSHABEND)
                break

    for (x, z) in cells:
        g, top = hy[x, z]
        base = top - Hb if top - Hb >= g - storey else g
        if (x, z) in bnd:
            nx, nz = bnd[x, z]
            ox, oz = (1 if nx > 0 else -1 if nx < 0 else 0), (1 if nz > 0 else -1 if nz < 0 else 0)
            if ox and oz:
                ox, oz = (ox, 0) if (x * 3 + z) % 2 else (0, oz)
            if not ox and not oz:  # a cell one wide: outside on opposite sides
                ox, oz = next((dx, dz) for dx, dz in N4 if (x + dx, z + dz) not in cells)
            fx, fz = x + ox, z + oz
            t = window_t(x, z, nx, nz)
            corner = (x, z) in cor
            front_free = outside_ok(fx, fz)
            street = shop_any and front_free and near_road(fx, fz, r=4)
            gy_out = P.ground_y(fx, fz)
            face = DIRS[(ox, oz)]
            inward = DIRS[(-ox, -oz)]
            out.cols[x, z] = (g, PLINTH)
            eave = top
            for y in range(g - 1, eave + 1):
                k = y - base
                blk = wall
                if y <= g:
                    blk = PLINTH if style not in ("old",) else "cut_sandstone"
                elif corner and style in ("belle", "old", "house"):
                    blk = trim if style != "old" else ("sandstone" if k < 4 else wall)
                elif k < ground_h:
                    if street and 1 <= k < ground_h - 1 and t % period != 0:
                        blk = SHOP_GLASS
                    elif street and k == ground_h - 1:
                        blk = trim
                    elif not street and k in (2, 3) and t % period == period // 2:
                        blk = GLASS
                    elif style == "belle" and k == ground_h - 1:
                        blk = trim
                else:
                    r_ = (k - ground_h) % storey
                    si = (k - ground_h) // storey + 1  # storey number above the ground floor
                    if style == "tower":
                        blk = trim if t % period == 0 else (wall if r_ == 0 else tglass)
                    elif style == "belle":
                        win = t % period in ((1,) if period == 3 else (1, 2))
                        if r_ == 0:
                            blk = trim
                        elif win and r_ < storey - 1:
                            blk = GLASS
                        elif win and r_ == storey - 1:
                            blk = accent if (period == 3 or t % period == 1) else trim
                        elif t % period == 0:
                            blk = trim if r_ % 2 else wall  # rusticated pilaster
                    elif style == "old":
                        if t % period == period // 2 and r_ in (1, 2):
                            blk = GLASS
                        elif k > storey * 2 and (x * 7 + y * 3 + z * 5) % 5 == 0:
                            blk = "smooth_sandstone"  # smoother towards the top
                        elif k < 3 and (x * 5 + y * 11 + z * 3) % 4 == 0:
                            blk = "sandstone"  # rougher low
                    elif style == "soviet":
                        if r_ == 0:
                            blk = trim
                        elif t % period in (1, 2):
                            blk = GLASS
                    else:  # house
                        if r_ == 0:
                            blk = wall
                        elif t % period == 1 and r_ in (1, 2):
                            blk = GLASS
                    # outside the facade
                    if front_free and y >= gy_out + RIDE + 1 and y < eave:
                        if style == "belle" and si in balcony_storeys and t % period != 0 and not corner:
                            if r_ == 0:
                                out.set(fx, y, fz, f"{slab}[type=top]", True)
                            elif r_ == 1 and (not STRICT or y - 1 >= gy_out + RIDE + 1):  # railing only on its slab
                                out.set(fx, y, fz, "iron_bars", True)
                        elif style == "belle" and r_ == 0 and si not in balcony_storeys:
                            out.set(fx, y, fz, f"{stair}[facing={inward},half=top]", True)
                        elif style == "soviet" and (t // 2) % loggia_mod == 0 and si >= 1:
                            if STRICT and y - r_ < gy_out + RIDE + 1:
                                pass  # its floor slab would be too low to ride under: no loggia this storey
                            elif r_ == 0:
                                out.set(fx, y, fz, "smooth_stone_slab[type=top]", True)
                            elif r_ == 1:
                                out.set(fx, y, fz, trim, True)
                            else:
                                out.set(fx, y, fz, loggia_glass, True)
                        elif style == "tower" and r_ == 0 and t % period != 0:
                            out.set(fx, y, fz, "smooth_quartz_slab[type=top]", True)
                        elif style == "old" and (x, z) in shush and k >= ground_h:
                            top_st = (Hb - ground_h) // storey  # the top storey
                            if si == max(1, top_st):
                                if r_ == 0:
                                    out.set(fx, y, fz, f"{wood}_slab[type=top]", True)
                                    out.set(fx, y - 1, fz, f"{wood}_stairs[facing={inward},half=top]", True)
                                elif r_ in (1, 2):
                                    mid = (x, z) == sorted(shush)[1]
                                    out.set(fx, y, fz, GLASS if (mid or r_ == 1) else f"{wood}_planks", True)
                                    blk = GLASS
                                if r_ == storey - 1 or y == eave - 1:
                                    out.set(fx, y + 1, fz, f"{wood}_slab[type=bottom]", True)
                    # a lit room behind one window in six, dark behind the rest
                    if blk in (GLASS, tglass):
                        ix, iz = x - ox, z - oz
                        if (ix, iz) in cells and (ix, iz) not in bnd:
                            out.set(ix, y, iz, LIGHT if (x * 13 + y * 7 + z * 5) % 6 == 0 else INSIDE_DARK)
                out.set(x, y, z, blk)
            # awning over a shopfront, high enough to ride under
            if street and not corner and t % period != 0 and style in ("belle", "house") and rng.random() < 0.6:
                ay = max(base + ground_h - 1, gy_out + RIDE + 1)
                if ay < eave - 1:
                    out.set(fx, ay, fz, awning, True)
            # cornice and parapet
            if hip is None:
                if style == "old":
                    out.set(x, top + 1, z, "sandstone_slab[type=bottom]" if (x + z) % 2 else "cut_sandstone")
                elif style == "tower":
                    out.set(x, top + 1, z, trim)
                    out.set(x, top + 2, z, "glass_pane")
                else:
                    out.set(x, top + 1, z, trim)
                    if style == "belle" and (x + z) % 2 == 0:
                        out.set(x, top + 2, z, f"{slab}[type=bottom]")
                if style in ("belle", "house") and front_free and top >= gy_out + RIDE + 1:
                    out.set(fx, top, fz, f"{stair}[facing={inward},half=top]", True)
            else:
                if front_free and top >= gy_out + RIDE + 1:
                    out.set(fx, top, fz, f"{stair}[facing={inward},half=top]", True)
        # the roof over every cell
        if hip is None:
            if (x, z) not in bnd:
                out.set(x, top, z, roof_floor)
                low = min(hy[c][1] for c in ((x + dx, z + dz) for dx, dz in N4) if c in hy)
                for y in range(low + 1, top):  # the step up between two terraces
                    out.set(x, y, z, wall)
        else:
            st, full = hip
            rise = min(dep[x, z] - 1, 5)
            ry = top + 1 + rise
            higher = [(dx, dz) for dx, dz in N4 if (x + dx, z + dz) in dep and
                      min(dep[x + dx, z + dz] - 1, 5) > rise and hy[x + dx, z + dz][1] == top]
            if higher:
                dx, dz = higher[0]
                out.set(x, ry, z, f"{st}[facing={DIRS[(dx, dz)]},half=bottom]")
            else:
                out.set(x, ry, z, full)
            for y in range(top + 1, ry):
                out.set(x, y, z, full)
            if (x, z) not in bnd:
                low = min(hy[c][1] for c in ((x + dx, z + dz) for dx, dz in N4) if c in hy)
                for y in range(low + 1, top + 1):
                    out.set(x, y, z, wall)

    # the door
    if door:
        g, top = hy[door]
        nx, nz = bnd[door]
        facing = DIRS[(1 if nx > 0 else -1 if nx < 0 else 0, 1 if nz > 0 else -1 if nz < 0 else 0)] \
            if (nx == 0) != (nz == 0) else None
        if facing and top > g + 4:
            wood = "dark_oak" if style != "old" else "spruce"
            out.set(door[0], g + 1, door[1], f"{wood}_door[facing={facing},half=lower,hinge=left,open=false]")
            out.set(door[0], g + 2, door[1], f"{wood}_door[facing={facing},half=upper,hinge=left,open=false]")
            out.set(door[0], g + 3, door[1], accent if style in ("belle", "old") else trim)

    # a domed corner turret (the oil-boom city's mark), on a corner by the street
    if style == "belle" and hip is None and Hb >= 14 and cor and rng.random() < 0.55:
        for c in sorted(cor, key=lambda c: (c[0] * 7 + c[1] * 3) % 31):
            outs = [(dx, dz) for dx, dz in N4 if (c[0] + dx, c[1] + dz) not in cells]
            if len(outs) < 2 or not all(near_road(c[0] + 3 * dx, c[1] + 3 * dz, r=5) for dx, dz in outs[:2]):
                continue
            ix = -sum(d[0] for d in outs[:2])
            iz = -sum(d[1] for d in outs[:2])
            cx, cz = c[0] + 2 * ix, c[1] + 2 * iz
            disc = [(cx + dx, cz + dz) for dx in range(-2, 3) for dz in range(-2, 3) if dx * dx + dz * dz <= 5]
            if not all(d in cells and hy[d][1] == hy[c][1] for d in disc):
                continue
            _turret(out, cx, cz, hy[c][1], trim, rng.choice(DOMES))
            break

    # roof clutter (keralis-streetscape): machine rooms, vents, water tanks, a few planters
    if hip is None and style in ("soviet", "tower", "belle", "house"):
        inner = sorted(c for c in cells if dep.get(c, 0) >= 3)
        rng.shuffle(inner)
        used = set()
        k = max(1, n // 110)
        for (x, z) in inner:
            if k <= 0:
                break
            if any((x + dx, z + dz) in used for dx in range(-3, 4) for dz in range(-3, 4)):
                continue
            top = hy[x, z][1]
            if any(hy.get((x + dx, z + dz), (0, -1))[1] != top for dx in (-1, 0, 1) for dz in (-1, 0, 1)):
                continue
            used.add((x, z))
            k -= 1
            r = rng.random()
            if style in ("soviet", "tower") and r < 0.3 and dep[x, z] >= 4:
                for dx in (-1, 0, 1):  # a lift machine room
                    for dz in (-1, 0, 1):
                        for dy in (1, 2, 3):
                            out.set(x + dx, top + dy, z + dz, trim if dy < 3 else "smooth_stone_slab[type=bottom]")
            elif r < 0.55:
                out.set(x, top + 1, z, "light_gray_concrete")
                out.set(x, top + 2, z, "iron_trapdoor[facing=north,half=bottom,open=false]")
            elif r < 0.75:
                out.set(x, top + 1, z, "cauldron")
            elif r < 0.9:
                out.set(x, top + 1, z, "barrel[facing=up]")  # a water tank, as on every Baku roof
            else:
                out.set(x, top + 1, z, "potted_azalea_bush")
    if style == "old":  # Old City roofs: a water tank or a skylight now and then
        inner = sorted(c for c in cells if dep.get(c, 0) >= 2)
        rng.shuffle(inner)
        for (x, z) in inner[: max(1, n // 150)]:
            out.set(x, hy[x, z][1] + 1, z, rng.choice(["barrel[facing=up]", "glass", "cauldron"]))
    # building passages: RIDE blocks of air to ride under, or more (rage-baku: was 4)
    for line in P.PASSAGES:
        for lx, lz in line:
            for dx in (-1, 0, 1):
                for dz in (-1, 0, 1):
                    c = (math.floor(lx) + dx, math.floor(lz) + dz)
                    if c in cells:
                        g, top = hy[c]
                        clear = min(top - 2, g + RIDE + 1)
                        for y in range(g + 1, clear):
                            out.set(c[0], y, c[1], "air")
                        if c in bnd:
                            out.set(c[0], clear, c[1], trim)
    return out


def _turret(out, cx, cz, top, trim, dome):
    """A round corner turret: two storeys of drum above the roof, a dome, a finial."""
    for dx in range(-2, 3):
        for dz in range(-2, 3):
            r2 = dx * dx + dz * dz
            if r2 > 5:
                continue
            ring = r2 >= 4
            for dy in range(1, 6):
                if ring:
                    win = (dx == 0 or dz == 0) and dy in (2, 3)
                    out.set(cx + dx, top + dy, cz + dz, GLASS if win else trim)
                elif dy == 5:
                    out.set(cx + dx, top + dy, cz + dz, trim)
            out.set(cx + dx, top + 6, cz + dz, dome)
            if r2 <= 2:
                out.set(cx + dx, top + 7, cz + dz, dome)
    out.set(cx, top + 8, cz, dome)
    out.set(cx, top + 9, cz, "lightning_rod")


def _canopy(b, cells, hy, bnd, out):
    """A roof on posts: posts every five on the edge, a slab roof 5 above the ground."""
    g0 = max(g for g, _ in hy.values())
    ry = g0 + RIDE + 1  # rage-baku: 5 of air under the roof (was 4)
    for (x, z) in cells:
        g, _ = hy[x, z]
        out.set(x, ry, z, "smooth_stone_slab[type=bottom]")
        if (x, z) in bnd and (x + z) % 5 == 0 and not near_road(x, z, r=0):
            for y in range(g + 1, ry):
                out.set(x, y, z, "light_gray_concrete")
            out.cols[x, z] = (g, PLINTH)
        if (x, z) in bnd:
            out.set(x, ry + 1, z, "smooth_stone_slab[type=bottom]")
    out.hy = {c: (hy[c][0], ry) for c in cells}
    out.style = "canopy"
    out.H = 5
    return out
