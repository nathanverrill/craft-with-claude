"""A top-down picture of a box: the aerial photo, with the lap corridor in red tint,
OSM footprints outlined in yellow, and grid lines every 10 blocks (labels in the file
name only). python3 -m builds.monaco.buildings.view X1 Z1 X2 Z2 out.png [scale]"""
import sys

from bridge.survey import png

from . import plan as P


def main():
    x1, z1, x2, z2 = map(int, sys.argv[1:5])
    out = sys.argv[5]
    k = int(sys.argv[6]) if len(sys.argv) > 6 and sys.argv[6].isdigit() else 2
    keep = P.keepout()
    pit = P._band(P.PIT_LINE, P.PIT_RADIUS)
    lapb = P._band(P.LAP_LINE, P.LAP_RADIUS)
    foot = set()
    for b in P.load():
        foot |= b.cells
    marks = {}
    if "--marks" in sys.argv:
        from . import landmarks as L
        col = {"pits": (255, 0, 255), "stand": (0, 0, 255), "pool": (0, 255, 0), "yacht": (255, 255, 255), "unit": (0, 255, 255)}
        for b in L.load():
            for c in b.cells:
                marks[c] = col[b.kind]
    rows = []
    for z in range(z1, z2):
        row = []
        for x in range(x1, x2):
            c = P.photo_rgb(x, z) or (0, 0, 0)
            if (x, z) in pit:
                c = (c[0] // 2, min(255, c[1] + 90), c[2] // 2)
            elif (x, z) in lapb:
                c = (min(255, c[0] + 90), c[1] // 2, c[2] // 2)
            elif (x, z) in keep:
                c = (min(255, c[0] + 90), min(255, c[1] + 50), c[2] // 3)
            inb = (x, z) in foot
            edge = inb and any((x + dx, z + dz) not in foot for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)))
            if edge:
                c = (255, 230, 0)
            if (x, z) in marks:
                m = marks[(x, z)]
                c = ((c[0] + m[0] * 2) // 3, (c[1] + m[1] * 2) // 3, (c[2] + m[2] * 2) // 3)
            if x % 10 == 0 or z % 10 == 0:
                c = (c[0] // 2 + 60, c[1] // 2 + 60, c[2] // 2 + 120) if (x % 50 and z % 50) else (0, 255, 255)
            row.append(tuple(int(v) for v in c))
        rows.append(row)
    open(out, "wb").write(png(rows, k))


if __name__ == "__main__":
    main()
