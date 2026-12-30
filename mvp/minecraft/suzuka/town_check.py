"""Checks on `roads` and `buildings`: nothing floats, every door can be walked to from a street, roads step one block at most and keep five clear blocks."""
import os
from town import *

AIR = ("air", "cave_air"); THIN = ("short_grass", "short_dry_grass", "tall_dry_grass", "bush", "fern", "carpet", "leaf_litter", "flower", "poppy", "dandelion")
G = np.load(os.path.join(DATA, "town_ground2.npy")).astype(int); UN = np.load(os.path.join(DATA, "town_under.npy")); ST = np.load(os.path.join(DATA, "town_streets.npy")); DOORS = np.load(os.path.join(DATA, "town_doors.npy")).astype(int)


def layer(n):
    f = os.path.join(DATA, "layers", n + ".npz")
    if not os.path.exists(f): return None
    d = np.load(f); p = [str(b).split("[")[0] for b in d["palette"]]; i, j, y, b = d["z"].astype(int) - Z0, d["x"].astype(int) - X0, d["y"].astype(int), d["b"]
    k = (i >= 0) & (i < D) & (j >= 0) & (j < W) & (y >= 0) & (y < 200); return i[k], j[k], y[k], b[k], np.array([q not in AIR and not any(t in q for t in THIN) for q in p]), p


LAY = [q for q in map(layer, ("land", "track", "tunnels", "roads", "buildings", "stands", "pits", "landmarks")) if q is not None]
ROW = [np.argsort(q[0], kind="stable") for q in LAY]; KEY = [q[0][o] for q, o in zip(LAY, ROW)]
T = 640; loose, low, bad = [], [], []; SURF = np.zeros((D, W), "int16")
walk_seed = []
for a in range(0, D, T):
    pre = []
    for q, o, k in zip(LAY, ROW, KEY):
        s = o[np.searchsorted(k, max(a - 40, 0)):np.searchsorted(k, min(a + T + 40, D))]; pre.append((q[0][s], q[1][s], q[2][s], q[4][q[3][s]]))
    for b in range(0, W, T):
        i0, i1, j0, j1 = max(a - 40, 0), min(a + T + 40, D), max(b - 40, 0), min(b + T + 40, W); V = np.zeros((i1 - i0, j1 - j0, 200), bool); mine = np.zeros_like(V); who = np.zeros(V.shape, 'uint8')
        base = np.arange(200)[None, None] <= TOP[i0:i1, j0:j1, None]; V |= base
        for n, (i, j, y, solid) in enumerate(pre):
            k = (j >= j0) & (j < j1); V[i[k] - i0, j[k] - j0, y[k]] = solid[k]; mine[i[k] - i0, j[k] - j0, y[k]] = (n in (3, 4)) & solid[k]; who[i[k] - i0, j[k] - j0, y[k]] = n + 1
        if not mine.any(): continue
        lab, n = nd.label(V); ground = np.unique(lab[:, :, :3]); side = np.unique(np.r_[lab[0].ravel(), lab[-1].ravel(), lab[:, 0].ravel(), lab[:, -1].ravel()]); ok = np.zeros(n + 1, bool); ok[ground] = True; ok[side] = True; ok[0] = True
        f = np.argwhere(~ok[lab] & mine)
        if len(f):
            ids = lab[tuple(f.T)]
            for u in np.unique(ids): q = f[ids == u]; c = q[0]; loose.append((int(c[1] + j0 + X0), int(c[2]), int(c[0] + i0 + Z0), len(q)))
        st = (ST[i0:i1, j0:j1] == 2) & ~UN[i0:i1, j0:j1]; g = G[i0:i1, j0:j1]
        for h in range(1, 6):
            hit = st & np.take_along_axis(V, np.clip(g + h, 0, 199)[..., None], 2)[..., 0]
            for i, j in np.argwhere(hit): low.append((int(j + j0 + X0), int(g[i, j] + h), int(i + i0 + Z0), int(who[i, j, min(g[i, j] + h, 199)])))
        # where a person can stand near the ground: a solid block with two free above, within three of the ground
        for h in range(-3, 4):
            y = np.clip(g + h, 0, 196)[..., None]; s = np.take_along_axis(V, y, 2) & ~np.take_along_axis(V, y + 1, 2) & ~np.take_along_axis(V, y + 2, 2); w = SURF[i0:i1, j0:j1]; w[(s[..., 0]) & (w == 0)] = (y[..., 0])[(s[..., 0]) & (w == 0)]
loose = list(dict.fromkeys(loose)); print("loose pieces:", len(loose), "blocks", sum(q[3] for q in loose), loose[:25])
low = np.array(sorted(set(low))).reshape(-1, 4); print("cells under five clear blocks over a street:", len(low))
if len(low):
    low0 = low; print('by layer (0 plan, 1 land, 2 track, 3 tunnels, 4 roads, 5 buildings, 6 stands, 7 pits, 8 landmarks):', np.bincount(low[:, 3]).tolist()); low = low[np.isin(low[:, 3], (4, 5))] if np.isin(low[:, 3], (4, 5)).any() else low
    full = low0; 
    for n in (3, 4, 5, 8):
        q = full[full[:, 3] == n]; i, j, yy, b, _, p = LAY[n - 1]; key = set(map(tuple, q[:, :3].tolist())); k = np.isin((i + Z0) * 10000 + j + X0, q[:, 2] * 10000 + q[:, 0]); print(n, __import__('collections').Counter(p[c] for a1, b1, c1, c in zip((j[k] + X0).tolist(), yy[k].tolist(), (i[k] + Z0).tolist(), b[k].tolist()) if (a1, b1, c1) in key).most_common(8), q[::max(len(q) // 6, 1), :3].tolist())
    c = np.unique(low[:, [0, 2]] // 40 * 40, axis=0, return_counts=True); k = np.argsort(-c[1])[:15]; print([(tuple(c[0][q].tolist()), int(c[1][q])) for q in k])
ok = SURF > 0; seed = ST > 0; reach = seed & ok
for _ in range(4000):
    n = reach.copy()
    for s, ax in ((1, 0), (-1, 0), (1, 1), (-1, 1)): n |= np.roll(reach, s, ax) & ok & (np.abs(SURF - np.roll(SURF, s, ax)) <= 1)
    if (n == reach).all(): break
    reach = n
miss = []
for i, x, y, z in [(d[0], d[1], d[3], d[2]) for d in DOORS.tolist()]:
    w = reach[z - Z0 - 3:z - Z0 + 4, x - X0 - 3:x - X0 + 4]
    if not w.any(): miss.append((i, x, y, z))
print("doors", len(DOORS), "not reached from a street or path:", len(miss), miss[:30])
from collections import Counter
D_ = {}
def name(x, y, z):
    for q in reversed(range(3, 5)):
        i, j, yy, b, _, p = LAY[q]; k = np.nonzero((i == z - Z0) & (j == x - X0) & (yy == y))[0]
        if len(k): return ("roads", "buildings")[q - 3], p[b[k[-1]]]
print(Counter(name(*q[:3]) for q in loose)); print([q for q in loose if q[3] > 1][:40])
