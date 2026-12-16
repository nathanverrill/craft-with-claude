"""Top-down preview of a planned tile (no world read beyond the natural ground).
Run from app/: python3 builds/red_bull_ring/ground/preview.py I J -> out/red_bull_ring-preview-I-J.png"""
import os, sys
sys.path.insert(0, os.getcwd()); sys.path.insert(0, "builds/red_bull_ring/ground")
import gen
from bridge.survey import color, png
i, j = int(sys.argv[1]), int(sys.argv[2])
p, ground, plants, trunks, crowns, dams, _ = gen.build(i, j)
top = {}
for d in (ground, trunks, crowns, plants):
    for (x, y, z), b in d.items():
        if b == "air":
            continue
        if (x, z) not in top or y >= top[x, z][0]:
            top[x, z] = (y, b)
rows = []
for z in range(p.tz1, p.tz2 + 1):
    row = []
    for x in range(p.tx1, p.tx2 + 1):
        if (x, z) not in top:
            row.append((0, 0, 0)); continue
        y, b = top[x, z]
        r, g, bl = color(b)
        sl = y - top.get((x - 1, z - 1), (y,))[0]
        k = max(0.55, min(1.4, 1 + 0.08 * sl))
        row.append(tuple(max(0, min(255, int(v * k))) for v in (r, g, bl)))
    rows.append(row)
out = f"out/red_bull_ring-preview-{i}-{j}.png"
open(out, "wb").write(png(rows, scale=4))
print(out)
