"""Interlagos's lap as a centre line in world blocks, with its height and racing line.

Run from app/. Everything is in world coordinates (x east, z south, floats).
"""
import json
import math
from pathlib import Path

from bridge import geo

HERE = Path(__file__).resolve().parent
APP = HERE.parents[2]
F = json.load(open(APP / "builds/interlagos/frame.json"))
FRAME = geo.Frame(F["lat0"], F["lon0"], F["scale"], F["x0"], F["z0"], F["y0"], F["base"])
OSM = json.load(open(APP / "out/geo/interlagos.osm.json"))["features"]
TERRAIN = json.load(open(APP / "out/geo/interlagos.terrain.json"))
LAP = json.load(open(APP / "out/geo/interlagos.lap.json"))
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

    def __init__(self, pts, closed, h_half=24, h_override=None):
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
        raw = [FRAME.y0 + (ground_m(x, z) - FRAME.base) / FRAME.vscale for x, z in self.pts]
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


def lap():
    return Line(chain(LAP), closed=True)


def photo_offsets(L, every=10.0):
    """Signed offset (+ left of travel) of the photographed asphalt's middle from the map's line,
    measured every `every` metres where a clear dark band 8 to 20 m wide crosses the line."""
    import photo
    out = []
    step = int(every / STEP)
    for i in range(0, len(L.pts), step):
        x, z = L.pts[i]
        lx, lz = L.left(i)
        seq = []
        for d2 in range(-40, 41):
            k = photo.classify(photo.rgb(x + lx * d2 / 2, z + lz * d2 / 2))
            seq.append(k in ("asphalt", "dark"))
        runs, s0 = [], None
        for j, v in enumerate(seq + [False]):
            if v and s0 is None:
                s0 = j
            if not v and s0 is not None:
                runs.append((s0, j - 1))
                s0 = None
        runs = [r for r in runs if 16 <= r[1] - r[0] <= 40]
        if not runs:
            continue
        r = min(runs, key=lambda r: abs((r[0] + r[1]) / 2 - 40))
        c = ((r[0] + r[1]) / 2 - 40) / 2
        if abs(c) <= 8:
            out.append((L.s[i], c))
    return out


MAX_SHIFT = 5.0   # metres the lap may be moved onto the photographed asphalt


def corrected_lap():
    """The map's lap moved sideways onto the photographed asphalt: the median offset within
    40 m, smoothed, at most MAX_SHIFT (the map draws the main straight about 4 m west of it)."""
    L = lap()
    meas = photo_offsets(L)
    n = len(L.pts)
    raw = []
    for i in range(n):
        s = L.s[i]
        near = sorted(c for sm, c in meas if min(abs(sm - s), L.length - abs(sm - s)) <= 40)
        raw.append(near[len(near) // 2] if len(near) >= 3 else 0.0)
    off = smooth(raw, 60, True)
    off = [max(-MAX_SHIFT, min(MAX_SHIFT, v)) for v in off]
    pts = []
    for i in range(0, n, 4):
        lx, lz = L.left(i)
        pts.append((L.pts[i][0] + lx * off[i], L.pts[i][1] + lz * off[i]))
    M = Line(pts, closed=True)
    M.offsets = off[::4]
    return M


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
    # where each named way starts along the lap
    s = 0.0
    for w in LAP:
        pts = chain([w])
        seg = sum(math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(pts, pts[1:]))
        i = int(s / STEP)
        print(f"{s:7.0f} {BY_ID[w]['tags'].get('name', ''):18s} y {L.h[i]:6.1f} raw {L.raw[i]:6.1f} at {L.pts[i][0]:.0f} {L.pts[i][1]:.0f}")
        s += seg
