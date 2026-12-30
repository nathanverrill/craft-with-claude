"""Where a photograph of the main straight was taken from, and heights read off it.

Works in metres along the straight (a, = lap metres), left of the centre line (b) and above sea level (z).
The straight runs from lap 5760 (= -47) to about 480, and is straight enough to treat as one line.
"""
import json
import numpy as np
from pyproj import Transformer
from scipy.optimize import least_squares

LAP = 5807
T = Transformer.from_crs(4326, 6674, always_xy=True)


class Straight:
    def __init__(self, path):
        feats = json.load(open(path))["features"]
        st = [f for f in feats if f["properties"]["layer"] == "station"]
        lap = np.array([f["properties"]["lap_m"] for f in st], float)
        lap[lap > LAP / 2] -= LAP
        xy = np.array([T.transform(*np.ravel(f["geometry"]["coordinates"])[:2]) for f in st])
        z = np.array([f["properties"]["height_m"] for f in st])
        o = np.argsort(lap)
        self.lap, xy, self.z = lap[o], xy[o], z[o]
        i, j = np.searchsorted(self.lap, [0, 300])
        self.o = xy[i]
        self.u = (xy[j] - xy[i]) / np.linalg.norm(xy[j] - xy[i])
        self.n = np.array([-self.u[1], self.u[0]])
        self.edges = {}
        for f in feats:
            if f["properties"]["layer"] == "track_edge":
                c = f["geometry"]["coordinates"]
                c = c if isinstance(c[0][0], (int, float)) else [q for p in c for q in p]
                p = self.ab(np.array([T.transform(*q[:2]) for q in c]))
                a = p[:, 0]
                self.edges[f["properties"]["side"]] = p[(a > -170) & (a < 420) & (abs(p[:, 1]) < 40)]

    def ab(self, xy):
        d = np.atleast_2d(xy) - self.o
        return np.stack([d @ self.u, d @ self.n], 1)

    def ground(self, a):
        return np.interp(a, self.lap, self.z)

    def edge(self, side):
        p = self.edges[side]
        p = p[np.argsort(p[:, 0])]
        a = np.arange(-60, 400, 0.5)
        b = np.interp(a, p[:, 0], p[:, 1])
        return np.stack([a, b, self.ground(a)], 1)


def turn(yaw, pitch, roll):
    """Rows: right, down, forward, for a camera looking along +a when yaw is 0 (yaw positive to the right)."""
    cy, sy, cp, sp, cr, sr = np.cos(yaw), np.sin(yaw), np.cos(pitch), np.sin(pitch), np.cos(roll), np.sin(roll)
    fwd = np.array([cy * cp, -sy * cp, sp])
    right = np.array([-sy, -cy, 0.0])
    down = np.cross(fwd, right)
    return np.array([cr * right + sr * down, -sr * right + cr * down, fwd])


class Photo:
    def __init__(self, size):
        self.mid = np.array(size) / 2

    def project(self, cam, P):
        q = (np.atleast_2d(P) - cam[:3]) @ turn(*cam[3:6]).T
        return q[:, :2] / np.where(abs(q[:, 2:]) < 1e-6, 1e-6, q[:, 2:]) * cam[6] + self.mid, q[:, 2]

    def fit(self, start, points, lines=(), unknown=0, runs=0, click=1.5, map_err=0.7, z_err=0.3, seed=1):
        """points: (pixel, function(extra) -> [a, b, z]); lines: (pixel, n x 3 curve the pixel lies on)."""
        x0 = np.r_[start, np.full(unknown, 6.0)]
        scale = np.r_[10, 10, 10, .1, .1, .1, 500, np.ones(unknown)]

        def solve(jit, x0):
            px, mp, lx = jit

            def res(x):
                out = []
                for k, (p, fn) in enumerate(points):
                    d = self.project(x, np.array(fn(x[7:])) + mp[k])[0][0] - np.array([np.nan if v is None else v for v in p]) - px[k]
                    out += [0.0 if np.isnan(v) else v for v in d]          # None: that direction is not used
                for k, (p, curve) in enumerate(lines):
                    q, d = self.project(x, curve)
                    q = q[d > 1] - np.array(p) - lx[k]
                    if len(q) < 2:
                        out.append(500.0)
                        continue
                    i = int(np.clip(np.argmin((q ** 2).sum(1)), 0, len(q) - 2))
                    s = q[i + 1] - q[i]
                    out.append((q[i][0] * s[1] - q[i][1] * s[0]) / (np.linalg.norm(s) + 1e-9))
                return np.array(out)
            return least_squares(res, x0, x_scale=scale, loss="soft_l1", f_scale=4.0, max_nfev=400)

        zero = np.zeros((len(points), 2)), np.zeros((len(points), 3)), np.zeros((len(lines), 2))
        best = solve(zero, x0)
        rng = np.random.default_rng(seed)
        many = []
        for _ in range(runs):
            j = (rng.normal(0, click, (len(points), 2)),
                 rng.normal(0, 1, (len(points), 3)) * [map_err, map_err, z_err],
                 rng.normal(0, click, (len(lines), 2)))
            many.append(solve(j, best.x).x)
        return best, np.array(many)

    def on_plane(self, cam, pixel, b):
        """Where the ray through a pixel meets the upright wall `b` metres left of the centre line: lap, height."""
        d = np.r_[(np.array(pixel) - self.mid) / cam[6], 1] @ turn(*cam[3:6])
        t = (b - cam[1]) / d[1]
        return cam[0] + t * d[0], cam[2] + t * d[2]

    def above(self, cam, pixel, a, b):
        """Height of the pixel's row where it stands over a known map point."""
        lo = self.project(cam, [a, b, 0])[0][0]
        hi = self.project(cam, [a, b, 100])[0][0]
        s = hi - lo
        zs = np.linspace(0, 130, 1301)
        q = self.project(cam, np.stack([np.full_like(zs, a), np.full_like(zs, b), zs], 1))[0]
        return zs[np.argmin(abs(q[:, 1] - pixel[1]))], self.project(cam, [a, b, zs[np.argmin(abs(q[:, 1] - pixel[1]))]])[0][0][0] - pixel[0]
