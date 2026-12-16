"""Pass 5, ornament and weathering: rubber, retaining walls, crumbling feet, palms, clean-up."""
import json
import math
import sys
from zx_common import write, noise, smooth_noise, Y0, read_grid, HERE
from zx_plan import TRACK, S, STANDS, PAVILIONS, TOWER
from zx_now import CELLS
from zx_pass4 import HOUSES, CANOPIES, terrace_y, white

P4 = read_grid(json.loads((HERE / "p4_buildings.grid.json").read_text()))[1]


def now(r, y, f):
    return CELLS.get((r, y - Y0, f))


def p4(r, y, f):
    return P4.get((r, y - Y0, f))


def build():
    c = {}
    # 1. asphalt: drop the brownish blocks, keep greys and the black racing line
    for (r, f), t in TRACK.items():
        if not t["track"]:
            continue
        for y in (t["ytop"], t["ytop"] + 1):
            b = now(r, y, f)
            if b == "cyan_terracotta":
                c[(r, y, f)] = "deepslate_tiles"
            elif b == "blackstone":
                c[(r, y, f)] = "black_concrete"
            elif b and b.startswith("cobbled_deepslate_slab"):
                c[(r, y, f)] = "deepslate_tile_slab[type=bottom]"
    # 2. rubber in the three heavy braking zones: two dark wheel tracks with gaps
    for (r, f), t in TRACK.items():
        if not t["track"] or t["slab"]:
            continue
        p = S[t["k"]]
        lat = t["lat"]
        zone = ((18 <= r <= 33 and 11 <= f <= 20) or              # into T1
                (-48 <= r <= -34 and 96 <= f <= 108) or            # into the hairpin
                (14 <= r <= 22 and 74 <= f <= 82))                 # into T4
        if not zone:
            continue
        for wheel in (-1.5, 1.5):
            if abs(lat - wheel) < 0.5 and noise(r, f, 61) > 0.35:
                c[(r, t["ytop"], f)] = "black_concrete"
    # 3. retaining wall under the backs of the stands, posts running down to the sea
    for r1, r2 in STANDS:
        for r in range(r1, r2 + 1):
            post = r in (r1, r2) or (r - r1) % 4 == 0
            foot = 61
            for y in range(foot, 69):
                if y == 68:
                    b = white(r, y, 3)
                elif post:
                    # posts crumble into the water: gaps in the last blocks
                    b = white(r, y, 3) if (y > 63 or noise(r, y, 5) > 0.45) else "cobblestone"
                else:
                    t = (y - foot) / 7
                    b = ["mud_bricks", "mud_bricks", "brown_terracotta", "terracotta", "terracotta",
                         "red_terracotta", "red_terracotta"][min(6, int(t * 7))]
                    if y <= 63 and noise(r, y, 17) > 0.6:
                        b = "mossy_cobblestone"
                c[(r, y, 3)] = b
            if post:
                c[(r, 68, 2)] = "smooth_quartz_slab[type=top]"   # a capping lip one block proud
    # 4. weather the exposed sub-base: moss and mud at the waterline, crumbs at the foot
    for (r, f), t in TRACK.items():
        if not t["corridor"]:
            continue
        for y in range(Y0 + 1, min(t["ytop"], 66)):
            b = now(r, y, f)
            if b is None or b in ("air", "water"):
                continue
            exposed = any((now(r + dr, y, f + df) in ("air", "water"))
                          for dr, df in ((1, 0), (-1, 0), (0, 1), (0, -1)))
            if not exposed:
                continue
            n = noise(r, y, f, 71)
            if 61 <= y <= 63 and n > 0.55:
                c[(r, y, f)] = "mossy_cobblestone" if n > 0.8 else "mud"
            elif y < 61 and n > 0.75:
                c[(r, y, f)] = "mossy_stone_bricks" if n > 0.9 else "cracked_stone_bricks"
    # 5. clean synn0's ground out of my pavilions, houses and the tower
    def clear_disc(cr, cf, R, y0, y1):
        for r in range(int(cr - R - 1), int(cr + R + 2)):
            for f in range(int(cf - R - 1), int(cf + R + 2)):
                if math.hypot(r - cr, f - cf) > R:
                    continue
                for y in range(y0, y1):
                    b = now(r, y, f)
                    if p4(r, y, f) is None and b not in (None, "air"):
                        c[(r, y, f)] = "air"
    for _, cr, cf, d, g in PAVILIONS:
        clear_disc(cr, cf, d / 2 + 2, g + 1, g + d + 3)
    for cr, cf, d, _ in HOUSES:
        clear_disc(cr, cf, d / 2 + 1, terrace_y(cf) + 1, terrace_y(cf) + 9)
    for cr, cf, d, h in CANOPIES:
        clear_disc(cr, cf, d / 2 + 1, terrace_y(cf) + 1, terrace_y(cf) + h + 2)
    clear_disc(TOWER[0], TOWER[1], 5, TOWER[2] + 1, TOWER[2] + 24)
    # 6. palms in the paddock (persistent leaves)
    for k, (pr, pf) in enumerate([(9, 39), (16, 40), (-21, 40), (-10, 46)]):
        g = terrace_y(pf)
        hgt = 8 + k % 2
        lean = (1, 0) if k % 2 else (0, 1)
        top = None
        for i in range(1, hgt + 1):
            dr = lean[0] if i > hgt * 0.6 else 0
            df = lean[1] if i > hgt * 0.6 else 0
            log = "jungle_log" if i % 3 else "stripped_jungle_log"
            c[(pr + dr, g + i, pf + df)] = log
            top = (pr + dr, g + i, pf + df)
        tr, ty, tf = top
        c[(tr, ty + 1, tf)] = "jungle_leaves[persistent=true]"
        for dr, df in ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (-1, -1), (1, -1), (-1, 1)):
            reach = 3 if dr == 0 or df == 0 else 2
            for j in range(1, reach + 1):
                y = ty + (1 if j == 1 else 0) - (1 if j == reach else 0)
                c[(tr + dr * j, y, tf + df * j)] = "jungle_leaves[persistent=true]"
    # 7. tyre marks run into the T1 and final-curve sand
    for (r, f), t in TRACK.items():
        if t["track"]:
            continue
        b = now(r, t["ytop"], f)
        if b in ("sand", "smooth_sandstone") and noise(r, f, 91) > 0.93:
            c[(r, t["ytop"], f)] = "coarse_dirt"
    return c


if __name__ == "__main__":
    write(build(), "p5_weathering", "Rwanda F1 track: ornament and weathering")
