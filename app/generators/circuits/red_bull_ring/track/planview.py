"""The plan's surface kinds as a picture, 2 px a block: python3 planview.py x1 z1 x2 z2 out.png"""
import sys
import plan as P
from bridge.survey import png
C = {P.ASPHALT: (90, 90, 95), P.LINE: (255, 255, 255), P.RACING: (40, 40, 40), P.KERB_R: (220, 30, 30),
     P.KERB_W: (240, 240, 240), P.RUNOFF_A: (130, 130, 135), P.GRAVEL: (220, 200, 150), P.GRASS: (100, 190, 60),
     P.BAND_R: (180, 40, 40), P.BAND_Y: (240, 220, 0), P.BAND_G: (0, 160, 90), P.BAND_B: (40, 60, 230),
     P.BAND_W: (255, 200, 255), P.OLD: (60, 120, 120), 100: (255, 255, 0), "post_floor": (255, 140, 0)}
p = P.load()
x1, z1, x2, z2 = map(int, sys.argv[1:5])
ab = {(x, z) for (x, y, z) in p.above}
rows = []
for z in range(z1, z2):
    row = []
    for x in range(x1, x2):
        v = p.surf.get((x, z))
        c = C.get(v[1], (0, 0, 0)) if v else (0, 0, 0)
        if (x, z) in ab and v and v[1] in (P.GRASS,):
            c = (120, 60, 20)
        row += [c] * 2
    rows += [row] * 2
open(sys.argv[5], "wb").write(png(rows))
