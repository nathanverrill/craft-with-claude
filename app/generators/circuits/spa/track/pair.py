"""Photo (left) beside the plan (right), 2 px a block: python3 pair.py x1 z1 x2 z2 out.png"""
import sys
import photo
import plan as P
from bridge.survey import png
from render import COL
x1, z1, x2, z2 = map(int, sys.argv[1:5])
p = P.load()
tops = {}
for (x, y, z), b in p.above.items():
    if (x, z) not in tops or y > tops[(x, z)][0]:
        tops[(x, z)] = (y, b)
AB = {"iron_bars": (150, 150, 160), "andesite_wall": (120, 120, 120), "black_wool": (10, 10, 10),
      "light_gray_concrete": (180, 180, 180), "red_wool": (220, 40, 40), "white_wool": (255, 255, 255),
      "blue_wool": (40, 60, 200), "orange_concrete": (240, 120, 20), "smooth_stone_slab": (230, 230, 230),
      "black_concrete": (0, 0, 0), "verdant_froglight": (100, 255, 100), "white_concrete": (250, 250, 250)}
rows = []
for zz in range(z1 * 2, z2 * 2):
    row = []
    for xx in range(x1 * 2, x2 * 2):
        q = photo.pixel(xx / 2 + .25, zz / 2 + .25)
        row.append(photo._load(q[0])[min(255, int(q[2]))][min(255, int(q[1]))] if q else (0, 0, 0))
    row.append((255, 255, 255))
    for xx in range(x1 * 2, x2 * 2):
        x, z = xx // 2, zz // 2
        c = (40, 60, 40)
        if (x, z) in p.surf:
            y, kind = p.surf[(x, z)]
            b = P.SURF.get(kind) or "gray_concrete"
            if kind == P.DITHER:
                b = "black_concrete" if (x + z) % 2 else "gray_concrete"
            c = COL.get(b, (255, 0, 255))
            if (x, z) in p.slope:
                c = (60, 120, 50)
        if (x, z) in tops:
            c = AB.get(tops[(x, z)][1], (255, 0, 255))
        row.append(c)
    rows.append(row)
open(sys.argv[5], "wb").write(png(rows))
