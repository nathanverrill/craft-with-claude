"""The plan's surface as colours over a world box, 2 px a block: python3 planview.py x1 z1 x2 z2 out.png"""
import sys

import plan as PL
from bridge.survey import png

C = {PL.ASPHALT: (90, 90, 90), PL.LINE: (255, 255, 255), PL.RACING: (30, 30, 30), PL.DITHER: (60, 60, 60),
     PL.KERB_R: (220, 0, 0), PL.KERB_W: (250, 200, 200), PL.RUNOFF_A: (140, 140, 160), PL.PITLANE: (90, 90, 140),
     PL.CHECK_B: (0, 0, 0), PL.CHECK_W: (255, 255, 255), PL.GRID: (255, 255, 0), "apron": (200, 200, 170), PL.GRAVEL: (230, 200, 120)}
x1, z1, x2, z2 = map(int, sys.argv[1:5])
p = PL.load()
wall = {(x, z): b for (x, y, z), b in p.above.items() if y == p.surf.get((x, z), (y - 1,))[0] + 1}
hi = {}
for (x, y, z), b in p.above.items():
    if b in ("red_concrete", "lime_concrete", "polished_andesite", "verdant_froglight"):
        hi[(x, z)] = {"red_concrete": (255, 0, 255), "lime_concrete": (0, 255, 0), "verdant_froglight": (0, 255, 0)}.get(b, (0, 200, 255))
rows = []
for z in range(z1, z2):
    row = []
    for x in range(x1, x2):
        c = (20, 60, 20) if (x, z) in p.buildings else (150, 120, 80)
        if (x, z) in p.surf:
            c = C.get(p.surf[(x, z)][1], (0, 0, 255))
        if (x, z) in wall:
            c = {"light_gray_concrete": (255, 140, 0), "white_concrete": (0, 255, 255)}.get(wall[(x, z)], (255, 0, 0))
        c = hi.get((x, z), c)
        row += [c, c]
    rows += [row, list(row)]
open(sys.argv[5], "wb").write(png(rows))
