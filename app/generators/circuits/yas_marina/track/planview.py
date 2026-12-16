"""The plan as a coloured map (side by side with the photo): python3 planview.py x1 z1 x2 z2 out.png [px]"""
import sys
import photo
import plan as PL
from bridge.survey import png

x1, z1, x2, z2 = map(int, sys.argv[1:5])
px = int(sys.argv[6]) if len(sys.argv) > 6 else 2
p = PL.load()
COL = {PL.ASPHALT: (90, 90, 90), PL.LINE: (255, 255, 255), PL.RACING: (30, 30, 30), PL.DITHER: (60, 60, 60),
       PL.KERB_R: (220, 30, 30), PL.KERB_W: (240, 240, 240), PL.RUNOFF_A: (110, 110, 120), PL.GRAVEL: (200, 180, 120),
       PL.GRASS: (220, 200, 140), PL.LAWN: (60, 140, 50), PL.LAMP: (255, 255, 150), PL.BAND_R: (220, 30, 30), PL.BAND_Y: (240, 220, 0), PL.BAND_G: (30, 120, 30), PL.BAND_B: (40, 80, 220),
       PL.YELLOW: (255, 230, 0), "post_floor": (255, 120, 0)}
tops = {}
for (x, y, z), b in p.above.items():
    if x1 <= x < x2 and z1 <= z < z2 and y >= tops.get((x, z), (0, ""))[0]:
        tops[(x, z)] = (y, b)
rows = []
for z in range(z1, z2):
    for _ in range(px):
        row = []
        for x in range(x1, x2):
            c = None
            if (x, z) in tops:
                b = tops[(x, z)][1]
                c = (255, 0, 255) if "white_concrete" in b or "glass" in b or "smooth_stone" in b else (0, 0, 200) if "wool" in b else (120, 60, 0)
            elif (x, z) in p.surf:
                c = COL.get(p.surf[(x, z)][1], (255, 0, 0))
            if c is None:
                q = photo.pixel(x + 0.5, z + 0.5)
                c = tuple(v // 3 for v in photo._load(q[0])[int(q[2])][int(q[1])]) if q else (0, 0, 0)
            row += [c] * px
        rows.append(row)
open(sys.argv[5], "wb").write(png(rows))
