"""Photo of a world box, the lap's centre line yellow (a red dot every 50 m, a big one every 500 m),
the plan's walls magenta once a plan exists: python3 view.py x1 z1 x2 z2 out.png [px_per_block] [plan]
Imagery (c) Esri, Maxar, Earthstar Geographics and the GIS user community: a guide only."""
import sys

import photo
from bridge.survey import png
from line import Line, lap_xz


def sample(x, z):
    p = photo.pixel(x, z)
    if not p:
        return (0, 0, 0)
    t, px, py = p
    return photo._load(t)[min(255, int(py))][min(255, int(px))]


def main():
    x1, z1, x2, z2 = map(int, sys.argv[1:5])
    out = sys.argv[5]
    k = float(sys.argv[6]) if len(sys.argv) > 6 else 2.0
    mark = {}
    L = Line(lap_xz(), True)
    for i, (x, z) in enumerate(L.pts):
        mark[(int(x * k), int(z * k))] = (255, 255, 0)
        if i % 100 == 0:
            r = 3 if i % 1000 == 0 else 1
            for a in range(-r, r + 1):
                for b in range(-r, r + 1):
                    mark[(int(x * k) + a, int(z * k) + b)] = (255, 0, 0)
    if len(sys.argv) > 7:
        import plan as PL
        p = PL.load()
        for (x, y, z), b in p.above.items():
            if b in ("light_gray_concrete", "white_concrete"):
                mark[(int(k * x), int(k * z))] = (255, 0, 255)
        for c in p.pit_cols:
            mark.setdefault((int(k * c[0]), int(k * c[1])), (0, 255, 255))
        for c, (y, kind) in p.surf.items():
            if kind == PL.GRAVEL:
                mark.setdefault((int(k * c[0]), int(k * c[1])), (255, 160, 0))
    rows = []
    for zz in range(int(z1 * k), int(z2 * k)):
        rows.append([mark.get((xx, zz)) or sample(xx / k + 0.25, zz / k + 0.25) for xx in range(int(x1 * k), int(x2 * k))])
    open(out, "wb").write(png(rows))


main()
