"""Top-down picture of the plan over a box: python3 render.py x1 z1 x2 z2 out.png [scale]"""
import sys

import plan as P
from bridge.survey import png

COL = {"gray_concrete": (110, 110, 115), "white_concrete": (240, 240, 240), "black_concrete": (25, 25, 30),
       "red_concrete": (200, 30, 30), "gravel": (170, 160, 150), "grass_block": (90, 160, 70),
       "yellow_concrete": (240, 200, 20), "green_concrete": (60, 140, 40), "black_concrete": (25, 25, 30), "smooth_stone": (200, 200, 200), "andesite": (130,130,130), "polished_andesite": (150,150,150), "stone_bricks": (120,120,120), "light_gray_concrete": (170,170,170), "iron_bars": (90,90,90), "andesite_wall": (130,130,130), "iron_block": (220,220,220), "orange_concrete": (240,120,20)}


def main():
    x1, z1, x2, z2 = map(int, sys.argv[1:5])
    out = sys.argv[5]
    k = int(sys.argv[6]) if len(sys.argv) > 6 else 1
    p = P.load()
    tops = {}
    for (x, y, z), b in p.above.items():
        if (x, z) not in tops or y > tops[(x, z)][0]:
            tops[(x, z)] = (y, b)
    rows = []
    for z in range(z1, z2):
        row = []
        for x in range(x1, x2):
            c = (40, 60, 40)
            if (x, z) in p.surf:
                y, kind = p.surf[(x, z)]
                b = P.SURF.get(kind)
                if kind == P.DITHER:
                    b = "black_concrete" if (x + z) % 2 else "gray_concrete"
                c = COL.get(b, (255, 0, 255))
                if (x, z) in p.slope:
                    c = (60, 120, 50)
            if (x, z) in tops:
                b = tops[(x, z)][1]
                c = {"iron_bars": (150, 150, 160), "andesite_wall": (120, 120, 120), "black_wool": (10, 10, 10),
                     "light_gray_concrete": (180, 180, 180), "red_wool": (220, 40, 40), "white_wool": (255, 255, 255),
                     "blue_wool": (40, 60, 200), "orange_concrete": (240, 120, 20), "smooth_stone_slab": (230, 230, 230),
                     "verdant_froglight": (100, 255, 100), "lime_concrete": (100, 220, 40)}.get(b, (255, 0, 255))
            row.extend([c] * k)
        for _ in range(k):
            rows.append(row)
    open(out, "wb").write(png(rows))


if __name__ == '__main__':
    main()
