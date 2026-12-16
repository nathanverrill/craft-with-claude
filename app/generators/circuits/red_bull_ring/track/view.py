"""Photo mosaic of a world box, 2 px a block, with the plan's centre line and kerbs marked:
python3 view.py x1 z1 x2 z2 out.png [plan]"""
import sys

import photo
from bridge.survey import png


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
    if len(sys.argv) > 6:
        import plan as P
        p = P.load()
        for (s, (x, z), h) in p.lap_pts:
            mark[(int(x), int(z))] = (255, 255, 0)
        for (x, z), (y, kind) in p.surf.items():
            if kind in (P.KERB_R, P.KERB_W) and (x + z) % 3 == 0:
                mark[(x, z)] = (0, 255, 255)
    rows = []
    for zz in range(z1 * 2, z2 * 2):
        row = []
        for xx in range(x1 * 2, x2 * 2):
            x, z = xx / 2, zz / 2
            c = mark.get((int(x), int(z))) if (xx % 2 == 0 and zz % 2 == 0) else None
            row.append(c or sample(x + 0.25, z + 0.25))
        rows.append(row)
    open(out, "wb").write(png(rows))


main()
