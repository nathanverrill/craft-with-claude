"""Elevation or plan of a grid: the nearest block to the viewer per pixel, darker with depth.

    python3 -m builds.montreal.buildings.elev grid.json out.png [px] [--from s|n|e|w|top]
"""
import json
import sys

from bridge.survey import png
from .look import colour


def main():
    g = json.load(open(sys.argv[1]))
    out = sys.argv[2]
    k = int(sys.argv[3]) if len(sys.argv) > 3 and not sys.argv[3].startswith("--") else 3
    view = sys.argv[sys.argv.index("--from") + 1] if "--from" in sys.argv else "s"
    pal = g["palette"]
    w, h, d = g["size"]
    best = {}
    for u, layer in enumerate(g["layers"]):
        for f, row in enumerate(layer):  # f 0 = south (near) edge
            for i, ch in enumerate(row):
                if ch == " " or pal[ch] == "air" or "air" == pal[ch]:
                    continue
                b = pal[ch]
                if view == "s":
                    key, dep, W, H = (i, h - 1 - u), f, w, h
                elif view == "n":
                    key, dep, W, H = (w - 1 - i, h - 1 - u), d - 1 - f, w, h
                elif view == "e":
                    key, dep, W, H = (f, h - 1 - u), w - 1 - i, d, h
                elif view == "w":
                    key, dep, W, H = (d - 1 - f, h - 1 - u), i, d, h
                else:
                    key, dep, W, H = (i, f), h - 1 - u, w, d
                    key = (i, d - 1 - f)
                if key not in best or dep < best[key][0]:
                    best[key] = (dep, b)
    D = max(d, w, h)
    img = [[(225, 232, 240)] * W for _ in range(H)]
    for (x, y), (dep, b) in best.items():
        r, gg, bb = colour(b)
        s = 1.0 - 0.45 * dep / D
        img[y][x] = (int(r * s), int(gg * s), int(bb * s))
    open(out, "wb").write(png(img, k))


if __name__ == "__main__":
    main()
