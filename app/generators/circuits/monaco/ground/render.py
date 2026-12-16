"""Top-down picture of ground tiles as they stand in the world, shaded from the south-east.
Run from app/: python3 builds/monaco/ground/render.py I J [I2 J2] -> out/monaco-ground-I-J.png"""
import os, sys
sys.path.insert(0, os.getcwd())
from bridge.common import load_env
from bridge import worlds
from bridge.region import World
from bridge.survey import color, png
from bridge.rcon import Rcon
load_env()
BX1, BZ1, T = 1264, 10578, 128
i1, j1 = int(sys.argv[1]), int(sys.argv[2])
i2, j2 = (int(sys.argv[3]), int(sys.argv[4])) if len(sys.argv) > 4 else (i1, j1)
S = int(os.environ.get("SCALE", "3"))
w = World(os.environ.get("WORLD_REGION_DIR") or worlds.region_dir())
x1, z1 = BX1 + T * i1, BZ1 + T * j1
x2, z2 = BX1 + T * (i2 + 1) - 1, BZ1 + T * (j2 + 1) - 1
H, C = {}, {}
for z in range(z1, z2 + 1):
    for x in range(x1, x2 + 1):
        secs = w._chunk(x >> 4, z >> 4)
        for sy in sorted(secs, reverse=True):
            if sy > 19: continue
            sec = secs[sy]; hit = None
            for ly in range(15, -1, -1):
                b = sec[(ly << 8) | ((z & 15) << 4) | (x & 15)]
                if b not in ("air", "cave_air"):
                    hit = (sy * 16 + ly, b); break
            if hit:
                H[x, z], C[x, z] = hit; break
rows = []
for z in range(z1, z2 + 1):
    row = []
    for x in range(x1, x2 + 1):
        if (x, z) not in H:
            row.append((0, 0, 0)); continue
        r, g, b = color(C[x, z])
        sl = H[x, z] - H.get((x - 1, z - 1), H[x, z])
        k = max(0.55, min(1.4, 1 + 0.12 * sl))
        row.append(tuple(max(0, min(255, int(v * k))) for v in (r, g, b)))
    for _ in range(S):
        rows.append([p for p in row for _ in range(S)])
out = f"out/monaco-ground-{i1}-{j1}" + (f"-{i2}-{j2}" if (i2, j2) != (i1, j1) else "") + ".png"
open(out, "wb").write(png(rows))
print(out)
