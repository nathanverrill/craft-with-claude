"""Jeddah's lap as a centre line in world blocks, with its height and racing line.

Run from app/. Everything is in world coordinates (x east, z south, floats).
"""
import json
import math
from pathlib import Path

from bridge import geo

HERE = Path(__file__).resolve().parent
APP = HERE.parents[2]
F = json.load(open(APP / "builds/jeddah/frame.json"))
FRAME = geo.Frame(F["lat0"], F["lon0"], F["scale"], F["x0"], F["z0"], F["y0"], F["base"])
OSM = json.load(open(APP / "out/geo/jeddah.osm.json"))["features"]
TERRAIN = json.load(open(APP / "out/geo/jeddah.terrain.json"))
LAP = json.load(open(APP / "out/geo/jeddah.lap.json"))
LAP_PTS = json.load(open(APP / "out/geo/jeddah.lap_points.json"))  # starts on the main straight
BY_ID = {f["id"]: f for f in OSM}
STEP = 0.5  # metres between samples


def xz(lat, lon):
    """Exact (float) world position of a point; block (x, z) holds x..x+1."""
    return (FRAME.x0 + (lon - FRAME.lon0) * FRAME.east / FRAME.scale,
            FRAME.z0 - (lat - FRAME.lat0) * geo.M_PER_DEG / FRAME.scale)


def latlon(x, z):
    return (FRAME.lat0 - (z - FRAME.z0) * FRAME.scale / geo.M_PER_DEG,
            FRAME.lon0 + (x - FRAME.x0) * FRAME.scale / FRAME.east)


def ground_m(x, z):
    return geo.ground_at(TERRAIN, *latlon(x, z))


def resample(pts, closed):
    """Even samples every STEP metres along a polyline of (x, z)."""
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
    curvature k (1/m, + turns left as driven: left is (dz, -dx))."""

    def __init__(self, pts, closed, h_half=60, h_override=None):
        self.closed = closed
        self.pts = resample(pts, closed)
        n = len(self.pts)
        self.s = [i * STEP for i in range(n)]
        self.length = n * STEP if closed else (n - 1) * STEP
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
            k.append(-d / STEP)  # z is south, so a clockwise angle change on screen is a left turn
        self.k = smooth(k, 16, closed)
        # Jeddah: the terrain dips to 7 m under sea level near the lagoon inlets (the 4 m samples
        # catch water); a street circuit stays dry, so the lap is held at least 1 m over the sea
        raw = [max(FRAME.y0 + 1, FRAME.y0 + (ground_m(x, z) - FRAME.base) / FRAME.vscale) for x, z in self.pts]
        self.raw = raw
        self.h = smooth(raw, h_half, closed) if h_override is None else h_override(raw)

    def left(self, i):
        dx, dz = self.heading[i]
        return (dz, -dx)


def chain(ids):
    pts = []
    for w in ids:
        for lat, lon in BY_ID[w]["points"]:
            p = xz(lat, lon)
            if not pts or math.hypot(p[0] - pts[-1][0], p[1] - pts[-1][1]) > 1e-6:
                pts.append(p)
    return pts


def lap_chain():
    """The lap as (x, z), from the start of the pit straight (out of the final hairpin)."""
    pts = [xz(*p) for p in LAP_PTS]
    if pts[0] == pts[-1]:
        pts = pts[:-1]
    return pts


def lap():
    return Line(lap_chain(), closed=True)


def corner_marks(line):
    """Index ranges where a corner runs (|curvature| over a threshold)."""
    out = []
    n = len(line.pts)
    inside = False
    for i in range(n):
        c = abs(line.k[i]) > 1 / 300
        if c and not inside:
            start = i
            inside = True
        elif not c and inside:
            out.append((start, i))
            inside = False
    return out


if __name__ == "__main__":
    L = lap()
    print("lap length m", round(L.length, 1))
    for a, b in corner_marks(L):
        m = (a + b) // 2
        ks = L.k[a:b]
        turn = "L" if sum(ks) > 0 else "R"
        print(f"s {L.s[a]:6.0f}..{L.s[b]:6.0f} {turn} at {L.pts[m][0]:.0f} {L.pts[m][1]:.0f} y {L.h[m]:.1f} raw {L.raw[m]:.1f} min r {1/max(abs(v) for v in ks):.0f}")
    for s_ in range(0, int(L.length), 100):
        i = int(s_ / STEP)
        print(s_, f"{L.pts[i][0]:.0f} {L.pts[i][1]:.0f} y {L.h[i]:.1f} raw {L.raw[i]:.1f}")
