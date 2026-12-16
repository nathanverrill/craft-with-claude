"""Top-down picture of the world over a box, shaded by height (reads it with bridge cube).
    python3 view.py x1 z1 x2 z2 ylo yhi out.png [scale]"""
import json
import os
import subprocess
import sys
from pathlib import Path

from bridge.cube import read_grid
from bridge.survey import color, png

APP = Path(__file__).resolve().parents[3]


def main():
    x1, z1, x2, z2, lo, hi = map(int, sys.argv[1:7])
    out = sys.argv[7]
    k = int(sys.argv[8]) if len(sys.argv) > 8 else 3
    W, D = x2 - x1 + 1, z2 - z1 + 1
    origin = [x1 + W // 2, lo, z2]
    subprocess.run([sys.executable, "-m", "bridge", "cube", "--at", *map(str, origin), "--facing", "north",
                    "--size", str(W), str(hi - lo + 1), str(D), "--name", "monza_view_now"], cwd=APP.parent,
                   check=True, capture_output=True, env={**os.environ, "PYTHONPATH": str(APP)})
    _, now = read_grid(json.loads((APP / "out/monza_view_now.grid.json").read_text()))
    top = {}
    for (r, u, f), b in now.items():
        if b in ("air", "cave_air"):
            continue
        if (r, f) not in top or u > top[(r, f)][0]:
            top[(r, f)] = (u, b)
    rows = []
    for z in range(z1, z2 + 1):
        row = []
        for x in range(x1, x2 + 1):
            key = (x - origin[0], z2 - z)
            if key not in top:
                row.append((0, 0, 0))
                continue
            u, b = top[key]
            c = color(b)
            west = top.get((key[0] - 1, key[1]), (u, b))[0]
            north = top.get((key[0], key[1] + 1), (u, b))[0]
            s = 1.0 + 0.12 * ((u - west) + (u - north))
            row.append(tuple(max(0, min(255, int(v * s))) for v in c))
        rows.append(row)
    Path(out).write_bytes(png(rows, k))


if __name__ == "__main__":
    main()
