"""Photo of a world box, 2 px a block, the lap's centre line yellow (a red dot every 50 m), the
pit lane cyan, and the plan's barriers magenta once a plan exists:
python3 view.py x1 z1 x2 z2 out.png [plan]"""
import sys

import photo
from bridge.survey import png
from line import LAP, Line, chain, lap_xz


def sample(x, z):
    p = photo.pixel(x, z)
    if not p:
        return (0, 0, 0)
    t, px, py = p
    return photo._load(t)[min(255, int(py))][min(255, int(px))]


def main():
    x1, z1, x2, z2 = map(int, sys.argv[1:5])
    out = sys.argv[5]
    mark = {}
    L = Line(lap_xz(), True)
    for i, (x, z) in enumerate(L.pts):
        mark[(int(x * 2), int(z * 2))] = (255, 255, 0)
        if i % 100 == 0:
            for a in (-1, 0, 1):
                for b in (-1, 0, 1):
                    mark[(int(x * 2) + a, int(z * 2) + b)] = (255, 0, 0)
    P = Line(chain([1513267145]), False)
    for x, z in P.pts:
        mark[(int(x * 2), int(z * 2))] = (0, 255, 255)
    if len(sys.argv) > 6:
        import plan as PL
        p = PL.load()
        for (x, y, z), b in p.above.items():
            if b in ("light_gray_concrete",):
                mark[(2 * x, 2 * z)] = (255, 0, 255)
    rows = []
    for zz in range(z1 * 2, z2 * 2):
        rows.append([mark.get((xx, zz)) or sample(xx / 2 + 0.25, zz / 2 + 0.25) for xx in range(x1 * 2, x2 * 2)])
    open(out, "wb").write(png(rows))


main()
