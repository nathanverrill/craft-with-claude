"""Pass 3, pit straight: grid, chequered line, start gantry, pit wall, pit lane, pit building."""
from zx_common import write, noise
from zx_plan import PIT_LANE, PIT_BLDG

Y = 68           # top block of the straight and the pit lane
LINE_R = 4       # start / finish line (chequered band r 4..5)
GANTRY_R = 6
POLE_FRONT = 2
COL_A = (16, 17, 19, 20)   # side line, interior from..to, side line (lake side, pole)
COL_B = (11, 12, 14, 15)   # stands side
BAYS = [-22, -16, -10, -4, 2, 8, 14, 20]  # dividers; 7 bays of 6


def white_tex(r, y, f):
    n = noise(r, y, f, 31)
    return "smooth_quartz" if n > 0.22 else ("calcite" if n > 0.08 else "quartz_bricks")


def build():
    c = {}
    # --- grid: six staggered boxes, 8 between successive cars ----------------
    for i in range(6):
        front = POLE_FRONT - 8 * i
        sl1, a, b, sl2 = COL_A if i % 2 == 0 else COL_B
        for f in range(a, b + 1):
            c[(front, Y, f)] = "yellow_concrete"
        for r in range(front - 4, front + 1):
            c[(r, Y, sl1)] = "white_concrete"
            c[(r, Y, sl2)] = "white_concrete"
    # chequered band at the line
    for r in (LINE_R, LINE_R + 1):
        for f in range(11, 21):
            c[(r, Y, f)] = "white_concrete" if (r + f) % 2 else "black_concrete"
    # --- start gantry: posts at f 10 and 21, blue-green beam 6 above -------------
    for y in range(Y + 1, Y + 7):
        c[(GANTRY_R, y, 10)] = "waxed_oxidized_copper"
        c[(GANTRY_R, y, 21)] = "waxed_oxidized_copper"
    for f in range(10, 22):
        c[(GANTRY_R, Y + 6, f)] = "waxed_oxidized_cut_copper"
    c[(GANTRY_R, Y + 7, 10)] = "waxed_oxidized_cut_copper_slab[type=bottom]"
    c[(GANTRY_R, Y + 7, 21)] = "waxed_oxidized_cut_copper_slab[type=bottom]"
    # five light columns facing the grid, repeaters behind; black surround
    for f in range(11, 21):
        for y in (Y + 4, Y + 5):
            for r in (GANTRY_R - 1, GANTRY_R + 1):
                c[(r, y, f)] = "redstone_lamp[lit=false]" if f in (11, 13, 15, 17, 19) else "black_concrete"
    # --- pit wall f 21 with debris fence ------------------------------------------
    for r in range(-36, 31):
        c[(r, Y + 1, 21)] = white_tex(r, Y + 1, 21)
        c[(r, Y + 2, 21)] = "iron_bars"
        c[(r, Y + 3, 21)] = "iron_bars"
    for y in range(Y + 1, Y + 4):  # wall ends rounded off by posts
        c[(-36, y, 21)] = "smooth_quartz"
        c[(30, y, 21)] = "smooth_quartz"
    # --- pit lane f 22..27: fast lane, line, inner lane; tapered ends ---------------
    r1, r2, f1, f2 = PIT_LANE
    for r in range(r1, r2 + 1):
        taper = r < -36 or r > 30
        for f in range(f1 - 1, f2 + 1):
            if f == 21 and not taper:
                continue
            if taper and f > 23:
                c[(r, Y, f)] = "grass_block"
                continue
            n = noise(r, f, 41)
            if f == 25 and not taper:
                b = "white_concrete" if r % 3 else "gray_concrete"      # dashed lane line
            elif f >= 26 and not taper:
                b = "light_gray_concrete" if n > 0.15 else "gray_concrete"
            else:
                b = "gray_concrete" if n > 0.08 else "deepslate_tiles"
            c[(r, Y, f)] = b
    for f in range(21, 28):   # speed limit lines across the lane
        c[(-36, Y, f)] = "white_concrete"
        c[(30, Y, f)] = "white_concrete"
    # pit boxes: yellow stop marks in the inner lane in front of each bay
    for k in range(7):
        mid = BAYS[k] + 3
        c[(mid - 2, Y, 26)] = "yellow_concrete"
        c[(mid + 2, Y, 26)] = "yellow_concrete"
        c[(mid - 2, Y, 27)] = "yellow_concrete"
        c[(mid + 2, Y, 27)] = "yellow_concrete"
    # exit lights: green over red post, blue beyond
    for y in range(Y + 1, Y + 4):
        c[(31, y, 22)] = "smooth_quartz"
    c[(31, Y + 4, 22)] = "black_concrete"
    c[(31, Y + 5, 22)] = "lime_concrete"
    c[(31, Y + 4, 23)] = "red_concrete"
    c[(33, Y + 1, 21)] = "light_blue_concrete"
    # --- pit building -------------------------------------------------------------
    br1, br2, bf1, bf2 = PIT_BLDG
    for r in range(br1, br2 + 1):
        for f in range(bf1, bf2 + 1):
            edge_r = r in (br1, br1 + 1, br2 - 1, br2)
            divider = r in BAYS
            back = f == bf2
            # floor
            c[(r, Y, f)] = "white_concrete" if not (edge_r or back) else "smooth_quartz"
            # garage level y69..72
            for y in range(Y + 1, Y + 5):
                if edge_r or back or (divider and f > bf1):
                    b = white_tex(r, y, f)
                    if back and not edge_r and not divider and y <= Y + 2 and (r - BAYS[0]) % 6 == 3:
                        b = "air"   # back door of each bay to the paddock
                elif divider and f == bf1:
                    b = "smooth_quartz"
                else:
                    b = "air"
                c[(r, y, f)] = b
            # floor slab y73, with a sea lantern over each bay centre
            lamp = (not edge_r and not divider and (r - BAYS[0]) % 6 == 3 and f in (31, 34))
            c[(r, Y + 5, f)] = "sea_lantern" if lamp else ("smooth_quartz" if f in (bf1, bf2) or edge_r else "white_concrete")
            # glazed upper floor y74..75: glass recessed one behind the frame
            for y in (Y + 6, Y + 7):
                if edge_r or back:
                    b = white_tex(r, y, f)
                    if back and not edge_r and (r % 6 in (1, 2)):
                        b = "light_gray_stained_glass"
                elif f == bf1:
                    b = "smooth_quartz" if divider else "air"
                elif f == bf1 + 1:
                    b = "white_concrete" if divider else "light_gray_stained_glass"
                else:
                    b = "air"
                c[(r, y, f)] = b
            # roof y76
            lamp = (not edge_r and (r - BAYS[0]) % 6 == 3 and f == 33)
            c[(r, Y + 8, f)] = "sea_lantern" if lamp else (
                "smooth_quartz" if f in (bf1, bf2) or edge_r else
                ("white_concrete" if noise(r, f, 51) > 0.2 else "calcite"))
    # the floor slab and roof project over the inner lane as thin white ledges
    for r in range(br1, br2 + 1):
        c[(r, Y + 5, bf1 - 1)] = "smooth_quartz_slab[type=top]"
        c[(r, Y + 8, bf1 - 1)] = "smooth_quartz_slab[type=top]"
        c[(r, Y + 8, bf1 - 2)] = "smooth_quartz_slab[type=top]"
    # roof edge line one block proud
    for r in range(br1, br2 + 1):
        c[(r, Y + 9, bf1)] = "smooth_quartz_slab[type=bottom]"
        c[(r, Y + 9, bf2)] = "smooth_quartz_slab[type=bottom]"
    for f in range(bf1, bf2 + 1):
        c[(br1, Y + 9, f)] = "smooth_quartz_slab[type=bottom]"
        c[(br2, Y + 9, f)] = "smooth_quartz_slab[type=bottom]"
    return c


if __name__ == "__main__":
    write(build(), "p3_pits", "Rwanda F1 track: pit straight")
