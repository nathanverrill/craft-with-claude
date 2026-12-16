"""Marina Bay's lap as a centre line in world blocks, with its height.

Run from app/ with PYTHONPATH=.:builds/monaco/track. World coordinates (x east, z south, floats).
Everything goes through geo.Frame and F["scale"]: distances along the line are in metres,
turned into blocks by the frame (1 block = F["scale"] metres).
"""
import json
import math
from pathlib import Path

from bridge import geo

HERE = Path(__file__).resolve().parent
APP = HERE.parents[2]
F = json.load(open(APP / "builds/marina_bay/frame.json"))
FRAME = geo.Frame(F["lat0"], F["lon0"], F["scale"], F["x0"], F["z0"], F["y0"], F["base"])
SCALE = F["scale"]                       # metres a block
OSM = json.load(open(APP / "out/geo/marina_bay.osm.json"))["features"]
LAP = json.load(open(APP / "out/geo/marina_bay.lap.json"))
LAP_PTS = json.load(open(APP / "out/geo/marina_bay.lap_points.json"))
BY_ID = {f["id"]: f for f in OSM}
# The terrain file is not trusted here (towers and noise over the city, README): the ground is
# modelled flat, reclaimed land about 3 m above the sea and the Civic District rising to about 6 m.
GROUND = None
SURFACE = None
STEP = 0.5 / SCALE  # blocks between samples (half a metre)


def m(metres):
    """Metres to blocks (float)."""
    return metres / SCALE


def xz(lat, lon):
    """Exact (float) world position of a point; block (x, z) holds x..x+1."""
    return (FRAME.x0 + (lon - FRAME.lon0) * FRAME.east / FRAME.scale,
            FRAME.z0 - (lat - FRAME.lat0) * geo.M_PER_DEG / FRAME.scale)


def latlon(x, z):
    return (FRAME.lat0 - (z - FRAME.z0) * FRAME.scale / geo.M_PER_DEG,
            FRAME.lon0 + (x - FRAME.x0) * FRAME.scale / FRAME.east)


def _sample(grid, x, z):
    """Nearest laser-scan sample at world point (x, z), metres, or None (sea / no data)."""
    s, w, n, e = grid["bbox"]
    cols, rows = grid["size"]
    lat, lon = latlon(x, z)
    i = int((lon - w) / (e - w) * cols)
    j = int((n - lat) / (n - s) * rows)
    if not (0 <= i < cols and 0 <= j < rows):
        return None
    v = grid["heights"][j][i]
    if v is None or v < -1:
        return None
    return v


def ground_m(x, z):
    """Modelled ground (metres above sea): 3 m on the reclaimed land of Marina Centre and the
    bay shore, rising gently to 6 m over the Civic District (west of x 41000, north of the river)."""
    civic = max(0.0, min(1.0, (41150 - x) / 250.0)) * max(0.0, min(1.0, (21700 - z) / 200.0))
    return 3.0 + 3.0 * civic


def surface_m(x, z):
    return ground_m(x, z)


def resample(pts, closed):
    """Even samples every STEP blocks along a polyline of (x, z)."""
    if closed and pts[0] != pts[-1]:
        pts = pts + [pts[0]]
    out = []
    carry = 0.0
    for (x1, z1), (x2, z2) in zip(pts, pts[1:]):
        seg = math.hypot(x2 - x1, z2 - z1)
        t = carry
        while t < seg:
            out.append((x1 + (x2 - x1) * t / seg, z1 + (z2 - z1) * t / seg))
            t += STEP
        carry = t - seg
    if not closed:
        out.append(pts[-1])
    return out


def smooth(values, half, closed):
    """Moving average over +-half samples (twice, close to a Gaussian)."""
    n = len(values)
    half = max(1, min(half, n // 2 - 1))
    for _ in range(2):
        if closed:
            ext = values[-half:] + values + values[:half]
        else:
            ext = [values[0]] * half + values + [values[-1]] * half
        acc = [0.0]
        for v in ext:
            acc.append(acc[-1] + v)
        values = [(acc[i + 2 * half + 1] - acc[i]) / (2 * half + 1) for i in range(n)]
    return values


class Line:
    """A resampled path: pts, s (metres along), heading (dx, dz), height h (y, float),
    curvature k (1/block, + turns left as driven: left is (dz, -dx))."""

    def __init__(self, pts, closed, h_half=12, h_override=None):
        self.closed = closed
        self.pts = resample(pts, closed)
        n = len(self.pts)
        self.s = [i * STEP * SCALE for i in range(n)]          # metres
        self.length = (n if closed else n - 1) * STEP * SCALE   # metres
        hd = []
        for i in range(n):
            a = self.pts[i - 2] if (closed or i >= 2) else self.pts[0]
            b = self.pts[(i + 2) % n] if (closed or i + 2 < n) else self.pts[-1]
            L = math.hypot(b[0] - a[0], b[1] - a[1]) or 1
            hd.append(((b[0] - a[0]) / L, (b[1] - a[1]) / L))
        self.heading = hd
        ang = [math.atan2(dz, dx) for dx, dz in hd]
        k = []
        for i in range(n):
            j = (i + 1) % n if closed else min(i + 1, n - 1)
            d = ang[j] - ang[i]
            d = (d + math.pi) % (2 * math.pi) - math.pi
            k.append(-d / STEP)
        self.k = smooth(k, 8, closed)
        raw = [FRAME.y0 + (ground_m(x, z) - FRAME.base) / FRAME.vscale for x, z in self.pts]
        self.raw = raw
        self.h = smooth(raw, h_half, closed) if h_override is None else h_override(self, raw)

    def left(self, i):
        dx, dz = self.heading[i]
        return (dz, -dx)

    def at_s(self, s):
        """Sample index at lap distance s (metres)."""
        n = len(self.pts)
        i = int(round(s / (STEP * SCALE)))
        return i % n if self.closed else max(0, min(n - 1, i))


def chain(ids):
    pts = []
    for w in ids:
        for lat, lon in BY_ID[w]["points"]:
            p = xz(lat, lon)
            if not pts or math.hypot(p[0] - pts[-1][0], p[1] - pts[-1][1]) > 1e-6:
                pts.append(p)
    return pts


def lap_xz():
    return [xz(lat, lon) for lat, lon in LAP_PTS]


def nearest_s(L, x, z, every=2):
    bi = min(range(0, len(L.pts), every), key=lambda i: (L.pts[i][0] - x) ** 2 + (L.pts[i][1] - z) ** 2)
    return L.s[bi], math.hypot(L.pts[bi][0] - x, L.pts[bi][1] - z)


if __name__ == "__main__":
    L = Line(lap_xz(), closed=True)
    print("lap length m", round(L.length, 1))
    for s in range(0, int(L.length), 50):
        i = L.at_s(s)
        x, z = L.pts[i]
        print(f"{s:5d} x {x:7.1f} z {z:8.1f} raw {L.raw[i]:6.1f} y {L.h[i]:6.1f} surf {63 + surface_m(x, z):6.1f} k {L.k[i]*100:6.2f}")
