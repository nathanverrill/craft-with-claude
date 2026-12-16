"""Rwanda's lap as a centre line in world blocks: positions every 1 m, height, curvature.

Taken from lap_gen.py's own spline and height rule (the same numbers as lap_plan.json, in
floats), so the track builder and lap_plan.json agree. Run from app/.
"""
import json
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
APP = HERE.parents[2]
sys.path.insert(0, str(APP))
sys.path.insert(0, str(APP / "builds/rwanda"))

from bridge import geo  # noqa: E402

F = json.load(open(APP / "builds/rwanda/frame.json"))
FRAME = geo.Frame(F["lat0"], F["lon0"], F["scale"], F["x0"], F["z0"], F["y0"], F["base"])
TERRAIN = json.load(open(APP / "out/geo/rwanda.terrain.json"))
STEP = 1.0


def latlon(x, z):
    return (FRAME.lat0 - (z - FRAME.z0) * FRAME.scale / geo.M_PER_DEG,
            FRAME.lon0 + (x - FRAME.x0) * FRAME.scale / FRAME.east)


def ground_m(x, z):
    return geo.ground_at(TERRAIN, *latlon(x, z))


def smooth(values, half, closed=True):
    n = len(values)
    for _ in range(2):
        ext = values[-half:] + values + values[:half] if closed else [values[0]] * half + values + [values[-1]] * half
        acc = [0.0]
        for v in ext:
            acc.append(acc[-1] + v)
        values = [(acc[i + 2 * half + 1] - acc[i]) / (2 * half + 1) for i in range(n)]
    return values


class Line:
    """pts (world x, z floats, 1 m apart), s, heading, left(i), k (1/m, + = left turn), h (track y, float)."""

    def __init__(self):
        import os
        cwd = os.getcwd()
        os.chdir(APP)
        try:
            import lap_gen as G
            S, own = G.centre_line(1.0)
            n = len(S)
            ground = [geo.ground_at(G.TERRAIN, *G.latlon(x, z)) for x, z in S]
            pre = [0.0]
            for g in ground * 3:
                pre.append(pre[-1] + g)
            track = [(pre[n + i + G.SMOOTH + 1] - pre[n + i - G.SMOOTH]) / (2 * G.SMOOTH + 1) for i in range(n)]
            ms = [i for i in range(n) if G.CP[own[i]][2].startswith("main straight") or own[i] == 1]
            start = (track[ms[0]] + track[-1]) / 2
            slope = max(-0.02, min(0.02, (track[ms[-1]] - track[ms[0]]) / max(1, ms[-1] - ms[0])))
            for i in ms:
                track[i] = start + slope * (i - ms[0])
            for _ in range(50):
                for i in range(n):
                    a = track[i - 1]
                    track[i] = min(max(track[i], a - G.MAX_GRADE), a + G.MAX_GRADE)
            track = [max(t, G.LAKE + 6) for t in track]
        finally:
            os.chdir(cwd)
        self.closed = True
        self.pts = [(FRAME.x0 + x, FRAME.z0 + z) for x, z in S]
        self.s = [float(i) for i in range(n)]
        self.length = float(n)
        self.h = [FRAME.y0 + (t - FRAME.base) / FRAME.vscale for t in track]
        self.ground = [FRAME.y0 + (g - FRAME.base) / FRAME.vscale for g in ground]
        hd = []
        for i in range(n):
            a, b = self.pts[i - 2], self.pts[(i + 2) % n]
            L = math.hypot(b[0] - a[0], b[1] - a[1]) or 1
            hd.append(((b[0] - a[0]) / L, (b[1] - a[1]) / L))
        self.heading = hd
        ang = [math.atan2(dz, dx) for dx, dz in hd]
        k = []
        for i in range(n):
            d = ang[(i + 1) % n] - ang[i]
            d = (d + math.pi) % (2 * math.pi) - math.pi
            k.append(-d / STEP)   # z is south: an anticlockwise turn on the map is a left turn
        self.k = smooth(k, 8)

    def left(self, i):
        dx, dz = self.heading[i % len(self.pts)]
        return (dz, -dx)


if __name__ == "__main__":
    L = Line()
    print("lap", L.length, "start", L.pts[0], round(L.h[0], 1))
    ks = smooth(L.k, 10)
    inside, start = False, 0
    for i in range(len(ks) + 1):
        c = abs(ks[i % len(ks)]) > 1 / 350
        if c and not inside:
            start, inside = i, True
        elif not c and inside:
            inside = False
            seg = ks[start:i]
            peak = max(seg, key=abs)
            turn = sum(seg)
            if abs(turn) > 0.15:
                print(f"corner s {start}-{i}  {'L' if peak > 0 else 'R'}  min radius {1 / abs(peak):.0f} m  "
                      f"turn {math.degrees(turn):.0f} deg  y {L.h[start]:.0f}")
