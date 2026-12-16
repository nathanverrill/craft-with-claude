"""The Circuit Gilles Villeneuve lap as a centre line in world blocks, with its height (rage-montreal; from rage-albert_park).

Run from app/ with PYTHONPATH=.:builds/montreal/track. World coordinates (x east, z south, floats).
Distances along a line are metres; they become blocks through the frame (m(), F["scale"]).
"""
import json
import math
from pathlib import Path

from bridge import geo

HERE = Path(__file__).resolve().parent
APP = HERE.parents[2]
F = json.load(open(APP / "builds/montreal/frame.json"))
FRAME = geo.Frame(F["lat0"], F["lon0"], F["scale"], F["x0"], F["z0"], F["y0"], F["base"])
SCALE = F["scale"]
OSM = json.load(open(APP / "out/geo/montreal.osm.json"))["features"]
TERRAIN = json.load(open(APP / "out/geo/montreal.terrain.json"))
LAP = json.load(open(APP / "out/geo/montreal.lap.json"))
LAP_PTS = json.load(open(APP / "out/geo/montreal.lap_points.json"))
BY_ID = {f["id"]: f for f in OSM}
STEP = 0.5 / SCALE          # blocks between samples (half a metre)

# spikes in the source (one at -305 m; tree tops): clamped to the park's own range (README: 7 to 43 m)
for row in TERRAIN["heights"]:
    for k, v in enumerate(row):
        if v < F["base"]:
            row[k] = F["base"]
        elif v > 45:
            row[k] = 45.0


def m(metres):
    return metres / SCALE


def xz(lat, lon):
    return (FRAME.x0 + (lon - FRAME.lon0) * FRAME.east / FRAME.scale,
            FRAME.z0 - (lat - FRAME.lat0) * geo.M_PER_DEG / FRAME.scale)


def latlon(x, z):
    return (FRAME.lat0 - (z - FRAME.z0) * FRAME.scale / geo.M_PER_DEG,
            FRAME.lon0 + (x - FRAME.x0) * FRAME.scale / FRAME.east)


def ground_m(x, z):
    return geo.ground_at(TERRAIN, *latlon(x, z))


def y_of(metres):
    return FRAME.y0 + (metres - FRAME.base) / FRAME.vscale


def resample(pts, closed):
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
    """pts, s (metres along), heading, h (y float), k (curvature, + = left as driven)."""

    def __init__(self, pts, closed, h_half_m=20):
        self.closed = closed
        self.pts = resample(pts, closed)
        n = len(self.pts)
        self.s = [i * STEP * SCALE for i in range(n)]
        self.length = (n if closed else n - 1) * STEP * SCALE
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
            d = (ang[j] - ang[i] + math.pi) % (2 * math.pi) - math.pi
            k.append(-d / STEP)
        self.k = smooth(k, 8, closed)
        self.raw = [y_of(ground_m(x, z)) for x, z in self.pts]
        self.h = smooth(self.raw, int(m(h_half_m) / STEP), closed)

    def left(self, i):
        dx, dz = self.heading[i]
        return (dz, -dx)

    def at_s(self, s):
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
    for s in range(0, int(L.length), 100):
        i = L.at_s(s)
        x, z = L.pts[i]
        print(f"{s:5d} x {x:7.1f} z {z:7.1f} raw {L.raw[i]:6.1f} y {L.h[i]:6.1f} k {L.k[i]*100:6.2f}")
    x, y, z = F["main_straight_start"]
    print("main straight start", nearest_s(L, x, z))
