"""Numbers on the composed volume, before it becomes a world. Each line says pass or FAIL; places are world x y z.

  check.py          (VOL=<name> for your own volume)
"""
import json, os, subprocess, sys
import numpy as np
from kit import CLS, DATA, OWN, VOLUME, Site
S = Site(); M = json.load(open(os.path.join(VOLUME, "volume.json"))); names = M["palette"]; IDX = np.load(os.path.join(VOLUME, "index.npy"))
SEC = np.memmap(os.path.join(VOLUME, "sections.bin"), "uint16", "r").reshape(-1, 4096); bad = 0
def say(ok, what, more=""):
    global bad; bad += not ok; print("pass" if ok else "FAIL", "|", what, "|", more)
def get(x, y, z):
    x, y, z = (np.asarray(v).astype(int) for v in np.broadcast_arrays(x, y, z)); x, y, z = x - S.x0, y + 64, z - S.z0
    i = IDX[y >> 4, z >> 4, x >> 4]; v = np.where(i < 0, -i - 1, 0); m = i > 0
    v[m] = SEC[i[m] - 1, ((y[m] & 15) << 8) | ((z[m] & 15) << 4) | (x[m] & 15)]; return v
short = [n.split("[")[0] for n in names]
OPEN = np.array([n in ("air", "water", "pink_petals", "short_grass", "tall_grass", "fern", "light", "leaf_litter", "wildflowers") or n.endswith(("carpet",)) for n in short])
RES = ("smooth_basalt", "polished_basalt", "nether_wart_block", "lodestone", "chiseled_tuff", "white_concrete")
# the lap: a reserved surface under every step, five clear blocks over it, no step over one block
L = S.line; n = len(L["lap"]); road = np.array([s in RES or s in ("yellow_concrete", "red_concrete", "green_concrete", "light_gray_concrete", "gray_concrete", "blue_concrete", "black_concrete") for s in short])
ys = {}; miss, low = [], []
for side in (-4, -2, 0, 2, 4):
    x, z = S.on_lap(L["lap"], side); x, z = np.floor(x).astype(int), np.floor(z).astype(int); y = L["y"].astype(int); found = np.full(n, -999)
    for d in (0, 1, -1, 2, -2):
        m = found == -999; hit = road[get(x, y + d, z)] & OPEN[get(x, y + d + 1, z)]; found[m & hit] = (y + d)[m & hit]
    ys[side] = found; miss += [(int(L["lap"][i]), side) for i in np.nonzero(found == -999)[0][::8]]
    ok = found > -999; c = np.zeros(n, int); run = ok.copy()
    for d in range(1, 11): run &= OPEN[get(x, np.where(ok, found, 0) + d, z)]; c += run
    low += [(int(L["lap"][i]), side, int(c[i])) for i in np.nonzero(ok & (c < 10))[0][::8]]
say(not miss, "road surface under the whole lap", f"{len(miss)} {miss[:6]}")
say(not [q for q in low if q[2] < 5], "5 blocks of air over the road", str(sorted(set((a // 10 * 10, c) for a, _, c in low))[:12]))
st = np.abs(np.diff(ys[0][ys[0] > -999])); say((st <= 1).all(), "no step over one block along the centre", f"largest {st.max()}, {int((st > 0).sum())} steps")
length = 0.5 * np.hypot(np.diff(np.r_[L['x'], L['x'][0]]), np.diff(np.r_[L['z'], L['z'][0]])).sum(); say(abs(length / 5807 - 1) < 0.005, "lap length", f"{length:.0f} m of 5,807")
# reserved blocks away from the track
layers = [f for f in os.listdir(os.path.join(DATA, "layers")) if f.endswith(".npz") and "tmp" not in f]
for f in layers:
    if f == "track.npz": continue
    d = np.load(os.path.join(DATA, "layers", f)); p = [str(b).split("[")[0] for b in d["palette"]]; r = [i for i, b in enumerate(p) if b in RES]
    k = int(np.isin(d["b"], r).sum()); say(k == 0, f"track blocks in {f[:-4]}", str({p[i]: int((d['b'] == i).sum()) for i in r}) if k else "")
# what floats
exe = os.path.join(VOLUME, "check"); src = os.path.join(os.path.dirname(os.path.abspath(__file__)), "check.c"); subprocess.run(["clang", "-O3", "-o", exe, src], check=True)
IDX.tofile(os.path.join(VOLUME, "index.raw")); (~np.isin(short, ("air", "light", "water", "cave_air", "lily_pad"))).astype("uint8").tofile(os.path.join(VOLUME, "solid.bin")); np.asarray(S.top).tofile(os.path.join(VOLUME, "top.raw"))
subprocess.run([exe] + [os.path.join(VOLUME, k) for k in ("index.raw", "sections.bin", "solid.bin", "top.raw")] + [str(S.w), str(S.d), os.path.join(VOLUME, "loose.bin")], check=True, stdout=subprocess.DEVNULL)
q = np.fromfile(os.path.join(VOLUME, "loose.bin"), "int32").reshape(-1, 4); q[:, 0] += S.x0; q[:, 2] += S.z0
import collections
own = lambda a: S.at("own", a[:, 0], a[:, 2])
say(len(q) == 0, "nothing floats", f"{len(q):,} loose blocks {collections.Counter(short[b] for b in q[:, 3]).most_common(6)}")
if len(q):
    from scipy.spatial import cKDTree
    from scipy.sparse.csgraph import connected_components
    from scipy.sparse import coo_matrix
    pr = cKDTree(q[:, :3]).query_pairs(1.01, output_type="ndarray"); k, lab = connected_components(coo_matrix((np.ones(len(pr)), (pr[:, 0], pr[:, 1])), (len(q), len(q))))
    o = np.argsort(lab, kind="stable"); first = np.unique(lab[o], return_index=True)[1]; size = np.bincount(lab)
    print(f"      {k:,} groups; the largest:", [(int(size[g]), *map(int, q[o[first[g]], :3]), short[q[o[first[g]], 3]]) for g in np.argsort(-size)[:12]])
# water that could run
w = [i for i, s in enumerate(short) if s == "water"]
print("notes from joining:", M["overlaps"], M["notes"]); print("all pass" if not bad else f"{bad} to fix")
