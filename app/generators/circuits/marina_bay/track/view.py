"""Plan over the photos: python3 view.py x1 z1 x2 z2 out.png [k]"""
import sys
import photo
import plan as PL
from bridge.survey import png
x1, z1, x2, z2 = map(int, sys.argv[1:5]); k = int(sys.argv[6]) if len(sys.argv) > 6 else 2
p = PL.load()
col = {PL.ASPHALT: (90, 90, 90), PL.RACING: (20, 20, 20), PL.DITHER: (50, 50, 50), PL.LINE: (255, 255, 255),
       PL.KERB_R: (220, 0, 0), PL.KERB_W: (255, 200, 200), PL.RUNOFF_A: (120, 120, 160), PL.PIT: (60, 60, 120),
       PL.VERGE_K: (170, 170, 170)}
tops = {}
for (x, y, z), b in p.above.items():
    tops[(x, z)] = (0, 200, 255) if b in ("light_gray_concrete", "iron_bars", "andesite_wall", "white_concrete") else (255, 140, 0)
for (x, y, z), b in p.lights.items():
    tops[(x, z)] = (255, 255, 0)
rows = []
for zz in range(z1 * k, z2 * k):
    row = []
    for xx in range(x1 * k, x2 * k):
        c = (xx // k, zz // k)
        if c in tops:
            row.append(tops[c]); continue
        if c in p.surf:
            v = col.get(p.surf[c][1], (255, 0, 255))
            ph = photo.rgb(*c) or (0, 0, 0)
            row.append(tuple(int(0.6 * a + 0.4 * b) for a, b in zip(v, ph))); continue
        q = photo.pixel(xx / k, zz / k)
        row.append(photo._load(q[0])[min(255, int(q[2]))][min(255, int(q[1]))] if q else (0, 0, 0))
    rows.append(row)
open(sys.argv[5], "wb").write(png(rows))
