"""Photo 59 (12 April 2009, crowd on the main straight): the same roofs, from the ground, by another photographer."""
import os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(__file__))
from camera import Straight, Photo
from scipy.optimize import least_squares
S = Straight("data/circuits/suzuka/circuit.geojson"); P = Photo((4000, 2248)); g = S.ground
ab = lambda *p: S.ab(np.array(p))[0]
v2, vn, vf = ab(49409.7, -128124.1), ab(49418.9, -128132.0), ab(49457.1, -128177.0)
g2L, g2R, tow = ab(49474.3, -128236.6), ab(49454.4, -128253.3), ab(49486.9, -128286.0)
obs = np.array([[1965, 1571], [2371, 1571], [np.nan, 1275], [1094, 854], [1138, 814], [1454, 1018]], float)

def model(x, d=0.0, tower=27.5):
    z = x[7:]
    M = np.array([[*g2L, g(322) + z[0]], [*g2R, g(322) + z[0]], [*tow, g(tow[0]) + tower], [*v2, z[1]], [*vn, z[2]], [*vf, z[3]]]) + d
    return P.project(x, M)[0]

# the straight front edge of the V2 roof (level: photo 21 shows it so), at three places along it
ROOF = np.array([[2, 206], [500, 512], [850, 717]], float)
SEA = [(1850, 1532), (2230, 1532)]          # the line of the sea, seen past the trees

def level(x):
    """Rows where a level line of sight, lowered by the curve of the Earth, meets the columns of SEA."""
    out = []
    for u, v in SEA:
        yaw = x[3] + (u - 2000) / x[6]
        far = x[:3] + 1e4 * np.array([np.cos(yaw), -np.sin(yaw), -np.sqrt(2 * x[2] / 7.4e6)])
        out.append(P.project(x, far)[0][0][1] - v)
    return np.array(out)

def solve(eye, click, d, x0):
    def res(x):
        r = (model(x, d) - obs - click).ravel()
        return np.r_[r[~np.isnan(r)] / 2, (x[2] - g(x[0]) - eye) / 0.05, (x[1]) / 6, level(x) / 4,
                     [(P.on_plane(x, q + click[3], v2[1] + d[3][1])[1] - x[8]) / 0.15 for q in ROOF]]
    return least_squares(res, x0, x_scale=np.r_[10, 5, 1, .05, .05, .02, 500, 2, 5, 5, 5], max_nfev=3000)
best = min((solve(2.2, np.zeros(obs.shape), np.zeros((6, 3)), np.r_[a, 0, g(a) + 2.2, 0.1, 0.1, 0, f, 5, 60, 63, 63]) for a in (20, 60, 100, 130) for f in (3000, 4500)), key=lambda r: r.cost)
x = best.x
print("cost", round(best.cost, 2), "camera", x[:3].round(1), "angles", np.degrees(x[3:6]).round(2), "focal", round(x[6]), "gantry 2 underside", x[7].round(2))
print("misses", (model(x) - obs).round(1).tolist())
rng = np.random.default_rng(2); many = []
for _ in range(150):
    r = solve(rng.uniform(1.6, 3.0), rng.normal(0, 4, obs.shape), rng.normal(0, 1, (6, 3)) * [1, 1, .3], x)
    many.append(r.x)
many = np.array(many)
for k, (n, p) in enumerate((("V2 roof front tip", v2), ("VIP roof front near", vn), ("VIP roof front far", vf))):
    v = many[:, 8 + k]; print(f"{n}: {x[8+k]:.1f} asl, {x[8+k]-g(p[0]):.1f} above the track beside it; 95% {np.percentile(v,2.5)-g(p[0]):.1f} to {np.percentile(v,97.5)-g(p[0]):.1f}")
for n, q, bs in (("VIP glass bottom near", (988, 1100), (41.7, 45.7)), ("VIP glass top near", (995, 868), (41.7, 45.7)), ("V2 boxes: glass top at T1 end", (582, 990), (45, 50))):
    for b in bs:
        a, z = P.on_plane(x, q, b); print(f"{n} b={b}: lap {a:.0f} z {z:.1f} above {z-g(a):.1f}")
