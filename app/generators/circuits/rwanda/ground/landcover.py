"""Land cover over the whole Rwanda box, read from the aerial photos (a guide, never
put in the world as a picture), at 2 m a cell, cached in cover.bin.

Classes: W water, T tree canopy, G green (grass, crops, scrub), E red-brown earth and
dry plots, P pale bare ground (earth roads, yards), B roofs.
Run from app/:  python3 builds/rwanda/ground/landcover.py   -> out/rwanda-cover.png
"""
import json
import math
import os
import sys
from collections import deque
from pathlib import Path

sys.path.insert(0, os.getcwd())
sys.path.insert(0, str(Path(__file__).parent))
import photo  # noqa: E402
from bridge import geo  # noqa: E402

HERE = Path("builds/rwanda/ground")
X1, Z1, X2, Z2 = photo.BOX
C = 2
NX, NZ = (X2 - X1) // C + 1, (Z2 - Z1) // C + 1
F = json.load(open("builds/rwanda/frame.json"))
FRAME = geo.Frame(F["lat0"], F["lon0"], F["scale"], F["x0"], F["z0"], F["y0"], F["base"])
TERRAIN = json.load(open("out/geo/rwanda.terrain.json"))


def dem_y(x, z):
    lon = FRAME.lon0 + (x + 0.5 - FRAME.x0) * FRAME.scale / FRAME.east
    lat = FRAME.lat0 + (FRAME.z0 - (z + 0.5)) * FRAME.scale / geo.M_PER_DEG
    return FRAME.y0 + (geo.ground_at(TERRAIN, lat, lon) - FRAME.base)


def classify():
    m = photo.mosaic()
    W = X2 - X1 + 1
    lum = [0.0] * (NX * NZ)
    red = [0.0] * (NX * NZ)
    blu = [0.0] * (NX * NZ)
    for j in range(NZ):
        for i in range(NX):
            r = g = b = n = 0
            for dz in range(C):
                for dx in range(C):
                    x, z = X1 + i * C + dx, Z1 + j * C + dz
                    if x > X2 or z > Z2:
                        continue
                    k = ((z - Z1) * W + (x - X1)) * 3
                    r += m[k]; g += m[k + 1]; b += m[k + 2]; n += 1
            r, g, b = r / n, g / n, b / n
            lum[j * NX + i] = 0.3 * r + 0.59 * g + 0.11 * b
            red[j * NX + i] = r - g
            blu[j * NX + i] = b - r
    # texture: spread of brightness over 3 x 3 cells (6 m)
    var = [0.0] * (NX * NZ)
    for j in range(1, NZ - 1):
        for i in range(1, NX - 1):
            vs = [lum[(j + b) * NX + i + a] for a in (-1, 0, 1) for b in (-1, 0, 1)]
            mu = sum(vs) / 9
            var[j * NX + i] = math.sqrt(sum((v - mu) ** 2 for v in vs) / 9)
    cls = bytearray(b"G" * (NX * NZ))
    for k in range(NX * NZ):
        L, R, B = lum[k], red[k], blu[k]
        if L > 175 or (B > 8 and L > 120):
            c = "B"
        elif L > 130 and R > -4:
            c = "P"
        elif L < 78 and R < -6:
            c = "T"
        elif R > 6:
            c = "E"
        else:
            c = "G"
        cls[k] = ord(c)
    # water: dark, smooth, low ground, joined to the open lake
    cand = bytearray(NX * NZ)
    for j in range(NZ):
        for i in range(NX):
            k = j * NX + i
            if lum[k] < 80 and red[k] < 0 and var[k] < 6 and dem_y(X1 + i * C, Z1 + j * C) < 172:
                cand[k] = 1
    seed = ((14659 - X1) // C, (26529 - Z1) // C)
    water = bytearray(NX * NZ)
    q = deque([seed])
    water[seed[1] * NX + seed[0]] = 1
    while q:
        i, j = q.popleft()
        for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            ii, jj = i + a, j + b
            if 0 <= ii < NX and 0 <= jj < NZ:
                k = jj * NX + ii
                if cand[k] and not water[k]:
                    water[k] = 1
                    q.append((ii, jj))
    # close the lake: fill holes (islands of texture inside the water) by majority, 3 rounds
    for _ in range(3):
        nw = bytearray(water)
        for j in range(1, NZ - 1):
            for i in range(1, NX - 1):
                k = j * NX + i
                s = sum(water[(j + b) * NX + i + a] for a in (-2, -1, 0, 1, 2) for b in (-2, -1, 0, 1, 2)
                        if 0 <= i + a < NX and 0 <= j + b < NZ)
                if s >= 15:
                    nw[k] = 1
                elif s <= 8:
                    nw[k] = 0
        water = nw
    for k in range(NX * NZ):
        if water[k]:
            cls[k] = ord("W")
        elif cls[k] == ord("W"):
            cls[k] = ord("T")
    (HERE / "cover.bin").write_bytes(bytes(cls))
    (HERE / "lum.bin").write_bytes(bytes(max(0, min(255, int(v))) for v in lum))
    (HERE / "red.bin").write_bytes(bytes(max(0, min(255, int(v + 128))) for v in red))
    return cls


_COV = None
_LUM = None
_RED = None


def cover():
    global _COV
    if _COV is None:
        p = HERE / "cover.bin"
        _COV = p.read_bytes() if p.exists() else bytes(classify())
    return _COV


def cls_at(x, z):
    i, j = (x - X1) // C, (z - Z1) // C
    if not (0 <= i < NX and 0 <= j < NZ):
        return "G"
    return chr(cover()[j * NX + i])


def lum_at(x, z):
    global _LUM
    if _LUM is None:
        _LUM = (HERE / "lum.bin").read_bytes()
    i, j = min(NX - 1, max(0, (x - X1) // C)), min(NZ - 1, max(0, (z - Z1) // C))
    return _LUM[j * NX + i]


def red_at(x, z):
    global _RED
    if _RED is None:
        _RED = (HERE / "red.bin").read_bytes()
    i, j = min(NX - 1, max(0, (x - X1) // C)), min(NZ - 1, max(0, (z - Z1) // C))
    return _RED[j * NX + i] - 128


if __name__ == "__main__":
    from bridge.survey import png
    cls = classify()
    col = {"W": (40, 70, 180), "T": (20, 70, 30), "G": (110, 150, 70), "E": (160, 100, 60),
           "P": (220, 200, 160), "B": (255, 255, 255)}
    rows = [[col[chr(cls[j * NX + i])] for i in range(0, NX, 2)] for j in range(0, NZ, 2)]
    Path("out/rwanda-cover.png").write_bytes(png(rows, scale=1))
    from collections import Counter
    print(Counter(chr(c) for c in cls))
