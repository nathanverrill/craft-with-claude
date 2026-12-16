"""Photo overview of a world box at P px a block, a grid line every 50 blocks:
python3 overview.py x1 z1 x2 z2 out.png [px_per_block]"""
import sys
import photo
from bridge.survey import png

x1, z1, x2, z2 = map(int, sys.argv[1:5])
step = 1 / float(sys.argv[6]) if len(sys.argv) > 6 else 1.0
rows = []
z = z1
while z < z2:
    row = []
    x = x1
    while x < x2:
        if int(x) % 50 == 0 and abs(x - int(x)) < step or int(z) % 50 == 0 and abs(z - int(z)) < step:
            row.append((255, 0, 255) if (int(x) % 100 == 0 or int(z) % 100 == 0) else (255, 255, 0))
        else:
            p = photo.pixel(x, z)
            row.append(photo._load(p[0])[min(255, int(p[2]))][min(255, int(p[1]))] if p else (0, 0, 0))
        x += step
    rows.append(row)
    z += step
open(sys.argv[5], "wb").write(png(rows))
