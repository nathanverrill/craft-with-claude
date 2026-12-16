"""Pass 4: stands with wave roofs, paddock village, cone tower, canopies, pavilions, bridge."""
import math
from zx_common import write, noise, smooth_noise
from zx_plan import (STANDS, STAND_F, PADDOCK, TOWER, PAVILIONS, BRIDGE_AT, S, NEAR,
                     fill_column, existing)
from zx_common import left_normal

Y = 68
SEATS = ["red_terracotta", "orange_terracotta", "brown_terracotta", "terracotta"]


def white(r, y, f, seed=1):
    n = noise(r, y, f, seed)
    return "smooth_quartz" if n > 0.25 else ("calcite" if n > 0.1 else "quartz_bricks")


def earth(r, y, f, y0, y1):
    """Red-earth panel gradient, dark at the foot."""
    t = (y - y0) / max(1, y1 - y0) + (smooth_noise(r, f + y, 3, 4) - 0.5) * 0.35
    order = ["mud_bricks", "brown_terracotta", "terracotta", "red_terracotta"]
    return order[max(0, min(3, int(t * 4)))]


def plate(c, r, f, h, block="smooth_quartz"):
    """A thin roof plate whose top surface is at height h (half-block steps)."""
    q = round(h * 2) / 2
    if q == int(q):
        c[(r, int(q) - 1, f)] = f"{block}_slab[type=top]" if block == "smooth_quartz" else block
    else:
        c[(r, int(math.floor(q)), f)] = f"{block}_slab[type=bottom]" if block == "smooth_quartz" else block


# --- grandstands ---------------------------------------------------------------
def stands(c):
    f0, f1 = STAND_F        # 3 .. 10
    for r1, r2 in STANDS:
        L = r2 - r1
        for r in range(r1, r2 + 1):
            end = r in (r1, r2)
            post = end or (r - r1) % 4 == 0
            aisle = (r - r1) % 6 == 3
            # front wall and 3-high debris fence on the track edge
            c[(r, Y + 1, f1)] = white(r, Y + 1, f1)
            if r != 6:  # gantry post
                for y in range(Y + 2, Y + 5):
                    c[(r, y, f1)] = "iron_bars"
            # seating rows f9 (y69) up to f4 (y74)
            for f in range(f0 + 1, f1):
                ys = Y + 1 + (f1 - 1 - f)
                for y in range(Y + 1, ys):
                    c[(r, y, f)] = earth(r, y, f, Y + 1, Y + 7) if end else "packed_mud"
                band = int(smooth_noise(r, f * 3, 5, 12) * 4 + (f1 - f) * 0.4) % 4
                seat = SEATS[band] if noise(r, f, 2) > 0.12 else SEATS[(band + 1) % 4]
                if end:
                    seat = white(r, ys, f)
                elif aisle:
                    seat = "smooth_stone"
                c[(r, ys, f)] = seat
                for y in range(ys + 1, Y + 9):
                    c[(r, y, f)] = "air"
            # back wall f3, y69..76: white posts and bands, red-earth panels, glowing slits
            for y in range(Y + 1, Y + 9):
                if post or y in (Y + 1, Y + 7, Y + 8):
                    b = white(r, y, f0)
                elif (r - r1) % 4 == 2 and Y + 3 <= y <= Y + 5:
                    b = "orange_stained_glass"
                    c[(r, y, f0 + 1)] = "shroomlight"
                else:
                    b = earth(r, y, f0, Y + 2, Y + 6)
                c[(r, y, f0)] = b
        # wave roof: two crests, front edge curved in plan, lifted toward the track
        for r in range(r1 - 1, r2 + 2):
            t = (r - r1) / L
            base = 77 + 4 * (1 - math.cos(4 * math.pi * min(1, max(0, t)))) / 2
            front = 10 + round(2.2 * math.sin(math.pi * min(1, max(0, t))))
            for f in range(f0, front + 1):
                h = base + 0.8 * (f - f0) / 7 + 0.5
                light = f == f0 + 3 and (r - r1) % 4 == 2
                plate(c, r, f, h, "pearlescent_froglight" if light else "smooth_quartz")
            # front lip: one block deeper, the edge line
            hf = base + 0.8 * (front - f0) / 7 + 0.5
            c[(r, int(math.floor(hf - 0.5)) - 1, front)] = "smooth_quartz_slab[type=top]"
        # thin white posts at the back and two under the crests
        for r in range(r1, r2 + 1, 4):
            t = (r - r1) / L
            base = 77 + 4 * (1 - math.cos(4 * math.pi * t)) / 2
            for y in range(Y + 9, int(base + 0.5)):
                c[(r, y, f0)] = "end_rod[facing=up]"
        for t in (0.25, 0.75):
            r = round(r1 + t * L)
            for y in range(Y + 5, 80):
                c[(r, y, 6)] = "end_rod[facing=up]"


def roof_gaps(c):
    """Where neighbouring roof cells differ by a block or more, close the step."""
    roof = {}
    for (r, y, f), b in c.items():
        if y >= 76 and ("smooth_quartz_slab" in b or "froglight" in b):
            top = y + (0.5 if "type=bottom" in b else 1.0)
            if (r, f) not in roof or top > roof[(r, f)]:
                roof[(r, f)] = top
    for (r, f), top in roof.items():
        for dr, df in ((1, 0), (-1, 0)):
            nt = roof.get((r + dr, f + df))
            if nt is not None and nt < top - 0.75:
                y = int(math.floor(top - 0.5))
                if c.get((r, y - 1, f)) is None or c.get((r, y - 1, f)) == "air":
                    c[(r, y - 1, f)] = "smooth_quartz_slab[type=top]" if top - nt < 1.6 else "smooth_quartz"


# --- paddock -------------------------------------------------------------------
CANOPIES = [(-12, 43, 7, 5), (-13, 49, 5, 7), (4, 43, 7, 6), (5, 49, 5, 8), (-4, 39, 5, 4), (12, 47, 6, 5)]
HOUSES = [(-19, 44, 5, "red"), (-19, 49, 4, "white"), (19, 43, 5, "white"), (19, 48, 5, "red")]


def terrace_y(f):
    for r1, r2, f1, f2, y in PADDOCK:
        if f1 <= f <= f2:
            return y
    return 65


def paddock(c):
    # terrace lips in white, stairs between terraces
    for r1, r2, f1, f2, y in PADDOCK:
        for r in range(r1, r2 + 1):
            c[(r, y, f2)] = "smooth_quartz"
            c[(r, y, f1)] = "smooth_sandstone"
    for rs in (-16, -15, 9, 10):
        c[(rs, 67, 41)] = "smooth_sandstone_stairs[facing=east]"
        c[(rs, 66, 45)] = "smooth_sandstone_stairs[facing=east]"
    for (cr, cf, d, kind) in HOUSES:
        R = d / 2
        g = terrace_y(cf)
        for r in range(int(cr - R - 1), int(cr + R + 2)):
            for f in range(int(cf - R - 1), int(cf + R + 2)):
                dist = math.hypot(r - cr, f - cf)
                if dist > R + 0.3:
                    continue
                gy = terrace_y(f)
                for y in range(min(g, gy) - 2, g + 1):  # level pad
                    c[(r, y, f)] = "smooth_sandstone" if y == g else "packed_mud"
                wall = dist > R - 0.8
                for y in range(g + 1, g + 4):
                    if wall:
                        door = f < cf and abs(r - cr) < 0.6 and y <= g + 2
                        if door:
                            c[(r, y, f)] = "air"
                        elif kind == "red":
                            c[(r, y, f)] = earth(r, y, f, g + 1, g + 3)
                        else:
                            c[(r, y, f)] = white(r, y, f, 3)
                    else:
                        c[(r, y, f)] = "air"
                top = g + 4 + round(math.sqrt(max(0, (R + 0.4) ** 2 - dist ** 2)) * 0.6)
                for y in range(g + 4, top + 1):
                    if kind == "red":
                        c[(r, y, f)] = white(r, y, f, 5)
                    else:
                        c[(r, y, f)] = "terracotta" if noise(r, y, f, 6) > 0.3 else "red_terracotta"
    for (cr, cf, d, h) in CANOPIES:
        g = terrace_y(cf)
        R = d / 2
        for r in range(int(cr - R - 1), int(cr + R + 2)):
            for f in range(int(cf - R - 1), int(cf + R + 2)):
                dist = math.hypot(r - cr, f - cf)
                th = math.atan2(f - cf, r - cr)
                edge = R * (0.82 + 0.18 * math.cos(6 * th))   # petal outline
                if dist <= edge + 0.3:
                    centre = dist < 0.8
                    c[(r, g + h, f)] = "pearlescent_froglight" if centre else "smooth_quartz_slab[type=top]"
                    if dist > edge - 0.9 and not centre:
                        c[(r, g + h, f)] = "smooth_quartz_slab[type=bottom]"
                        c[(r, g + h - 1, f)] = "air"
        # post: one thin white stem
        for y in range(g + 1, g + h):
            c[(cr, y, cf)] = "end_rod[facing=up]"


def tower(c):
    cr, cf, g = TOWER
    top = g + 22                     # y87
    for y in range(g + 1, top + 1):
        k = (y - g - 1) / (top - g - 1)
        R = 4.5 - 3.0 * k
        for r in range(cr - 6, cr + 7):
            for f in range(cf - 6, cf + 7):
                dist = math.hypot(r - cr, f - cf)
                if dist > R + 0.35:
                    continue
                th = math.atan2(f - cf, r - cr)
                shell = dist > R - 0.9 or y == top
                if not shell:
                    c[(r, y, f)] = "sea_lantern" if dist < 0.75 else "air"
                    continue
                # four glowing slits on the axes, broken into bands every 4
                on_axis = min(abs(math.sin(th)), abs(math.cos(th))) < 0.2
                if on_axis and 70 <= y <= 84 and (y - 70) % 4 != 3 and y != top:
                    b = "white_stained_glass"
                else:
                    b = white(r, y, f, 9) if y < g + 8 else ("white_concrete" if noise(r, y, f, 4) > 0.3 else "smooth_quartz")
                # door on the pit side
                if f < cf and abs(r - cr) <= 1 and y <= g + 3 and dist > R - 1.5:
                    b = "air"
                c[(r, y, f)] = b
    # base ring one block proud, and the flat top's edge
    for r in range(cr - 7, cr + 8):
        for f in range(cf - 7, cf + 8):
            dist = math.hypot(r - cr, f - cf)
            if 4.6 <= dist <= 5.6 and not (f < cf and abs(r - cr) <= 1):
                c[(r, g + 1, f)] = "smooth_quartz"
            if dist <= 1.6:
                c[(r, top + 1, f)] = "smooth_quartz_slab[type=bottom]" if dist > 0.5 else "sea_lantern"
    # Imigongo wall: zigzags of black, white and red on two wing walls by the door
    for side in (-1, 1):
        for i in range(4):
            r = cr + side * (3 + i)
            f = cf - 6
            for y in range(g + 1, g + 4):
                z = (i + (y - g)) % 4
                c[(r, y, f)] = ["black_concrete", "white_concrete", "red_terracotta", "white_concrete"][z]
            c[(r, g + 4, f)] = "smooth_quartz_slab[type=bottom]"


# --- pavilions -----------------------------------------------------------------
def thatch(r, y, f, k):
    n = noise(r, y, f, 77)
    if k > 0.72:
        return "dried_kelp_block" if n < 0.45 else ("light_gray_terracotta" if n < 0.7 else "hay_block")
    if k > 0.4:
        return "hay_block" if n < 0.55 else ("dried_kelp_block" if n < 0.75 else "stripped_bamboo_block")
    return "hay_block" if n < 0.7 else ("stripped_bamboo_block" if n < 0.9 else "packed_mud")


def pavilions(c):
    for (grp, cr, cf, d, g) in PAVILIONS:
        R = d / 2
        Ht = d                       # as tall as it is wide
        Ro = R + 1.0                 # thatch reaches past the wall
        for r in range(int(cr - Ro - 2), int(cr + Ro + 3)):
            for f in range(int(cf - Ro - 2), int(cf + Ro + 3)):
                dist = math.hypot(r - cr, f - cf)
                if dist > Ro + 1.0:
                    continue
                # platform: pale stone disk with its own foundation
                fill_column(c, r, f, g, "smooth_sandstone" if dist > Ro + 0.2 else "cut_sandstone",
                            clear_above=True)
                if dist > Ro + 0.3:
                    continue
                # pale-earth wall, 2 high
                if R - 0.7 < dist <= R + 0.3:
                    for y in (g + 1, g + 2):
                        door = f < cf and abs(r - cr) < 0.6
                        c[(r, y, f)] = "air" if door else (
                            "white_terracotta" if noise(r, y, f, 8) > 0.3 else "smooth_sandstone")
                # thatch: blunt dome, down to 1 above the ground, no eave, no point
                rho = dist / Ro
                ztop = g + 1 + (Ht - 1) * max(0.0, 1 - rho ** 2.2) ** 0.55
                zbot = g + 2 if dist > R + 0.3 else g + 3
                ztop = min(ztop, g + Ht - 0.3) if rho < 0.25 else ztop
                for y in range(zbot, int(round(ztop)) + 1):
                    shell = y >= round(ztop) - 1 or dist > Ro - 1.4
                    if shell:
                        c[(r, y, f)] = thatch(r, y, f, (y - g) / Ht)
                    elif dist <= R - 0.7:
                        c[(r, y, f)] = "air"
                if dist <= R - 0.7:
                    c[(r, g + 1, f)] = "air"
                    c[(r, g + 2, f)] = "air"
                    c[(r, g, f)] = "packed_mud" if (r + f) % 2 else "mud_bricks"
        # a warm glow inside
        c[(cr, g + 3, cf)] = "ochre_froglight"
        # doorway kept open through the thatch skirt
        for y in (g + 1, g + 2):
            for f in range(int(cf - Ro - 1), int(cf - R + 0.5)):
                if (cr, y, f) in c and f < cf:
                    c[(cr, y, f)] = "air"


# --- road bridge over the track ------------------------------------------------
def bridge(c):
    br, bf = BRIDGE_AT
    k = NEAR[(br, bf)][0]
    p = S[k]
    tr, tf = p["tr"], p["tf"]
    nr, nf = left_normal(p)
    pr, pf = p["r"], p["f"]
    deck = round(p["y"]) + 6          # y74
    for r in range(br - 18, br + 19):
        for f in range(bf - 18, bf + 19):
            a = (r - pr) * tr + (f - pf) * tf
            l = (r - pr) * nr + (f - pf) * nf
            if abs(a) > 2.5 or abs(l) > 14:
                continue
            L = abs(l)
            edge = abs(a) > 1.6
            if L <= 9:
                c[(r, deck, f)] = "smooth_quartz" if edge else ("smooth_stone" if noise(r, f, 3) > 0.25 else "polished_diorite")
                if edge:
                    c[(r, deck + 1, f)] = "diorite_wall"
                # deeper toward the ends: a slight arch
                if L > 5:
                    c[(r, deck - 1, f)] = "polished_diorite" if not edge else "smooth_quartz"
                if L > 7:
                    fill_column(c, r, f, deck - 1, None, clear_above=False)
                    c[(r, deck - 1, f)] = "smooth_quartz" if edge else "diorite"
            else:
                # steps down outward to the ground level of the track
                y = max(Y, deck - int(L - 9) - 1)
                fill_column(c, r, f, y, "smooth_sandstone", clear_above=False)
                for yy in range(y + 1, deck + 2):
                    if c.get((r, yy, f)) is None:
                        c[(r, yy, f)] = "air"
                if edge and y > Y:
                    c[(r, y + 1, f)] = "diorite_wall"


def build():
    c = {}
    stands(c)
    roof_gaps(c)
    paddock(c)
    tower(c)
    pavilions(c)
    bridge(c)
    return c


if __name__ == "__main__":
    write(build(), "p4_buildings", "Rwanda F1 track: stands, paddock, tower, pavilions")
