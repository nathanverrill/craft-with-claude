"""Photo of a box with the lap centre line (yellow, every 50 m a red tick): python3 lapview.py x1 z1 x2 z2 out.png [px]"""
import sys
import photo
from line import Line, lap_xz
from bridge.survey import png
x1, z1, x2, z2 = map(int, sys.argv[1:5]); k = int(sys.argv[6]) if len(sys.argv) > 6 else 2
L = Line(lap_xz(), True)
mark = {}
for i, (x, z) in enumerate(L.pts):
    mark[(int(x * k), int(z * k))] = (255, 0, 0) if int(L.s[i]) % 50 == 0 else (255, 255, 0)
rows = []
for zz in range(z1 * k, z2 * k):
    row = []
    for xx in range(x1 * k, x2 * k):
        c = mark.get((xx, zz))
        if not c:
            p = photo.pixel(xx / k, zz / k)
            c = photo._load(p[0])[min(255, int(p[2]))][min(255, int(p[1]))] if p else (0, 0, 0)
        row.append(c)
    rows.append(row)
open(sys.argv[5], "wb").write(png(rows))
