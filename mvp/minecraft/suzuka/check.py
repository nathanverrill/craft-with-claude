"""Checks of the landmarks and tunnels in a composed volume (VOL=...): each way can be walked end to end without a jump, is as high inside as
it should be and closed all round; the wheel and the other landmarks hang together down to the ground; clear heights over the roads."""
import json, os, sys
from collections import deque
import numpy as np
from scipy import ndimage as nd
from rage import S, near_line
from kit import VOLUME
import tunnels

m = json.load(open(os.path.join(VOLUME, "volume.json"))); idx = np.load(os.path.join(VOLUME, "index.npy"))
sec = np.memmap(os.path.join(VOLUME, "sections.bin"), "uint16", "r").reshape(-1, 4096); names = [n.split("[")[0] for n in m["palette"]]
SOFT = ("air", "carpet", "short_", "tall_", "fern", "petals", "litter", "bush", "flower", "torch", "tulip", "poppy", "daisy", "dandelion", "cornflower", "azure", "allium", "sapling", "wildflowers", "button", "sign", "banner", "rail")
low = np.array([0 if any(w in n for w in SOFT) and not n.endswith(("_block", "_leaves")) else 1 if n.endswith("_slab") and "type=bottom" in f else 2 for n, f in zip(names, m["palette"])], "int8")


def get(x, y, z):
    x, y, z = (np.asarray(v) for v in np.broadcast_arrays(x - m["x0"], np.asarray(y) + 64, z - m["z0"]))
    i = idx[y >> 4, z >> 4, x >> 4]; r = np.where(i < 0, -i - 1, 0).astype(int); k = i > 0
    r[k] = sec[i[k] - 1, ((y[k] & 15) << 8) | ((z[k] & 15) << 4) | (x[k] & 15)]
    return r


def walk(w):
    inn = np.abs(w.off) <= w.hw; x, z, y, d = w.x[inn], w.z[inn], w.y[inn], w.d[inn]
    ys = y[:, None] + np.arange(0, 14); b = low[get(x[:, None], ys, z[:, None])]
    # height of the floor in half blocks over y (2 = the top of block y), and the clear blocks above it
    f = 2 + (b[:, 1] == 1) + 2 * (b[:, 1] == 2) * (b[:, 2] < 2); f = np.where((b[:, 1] == 2) & (b[:, 2] == 2), 99, f)
    start = np.where(f == 3, 2, np.where(f == 4, 2, 1)); clear = np.array([next((k for k in range(s, 14) if r[k]), 14) - s for r, s in zip(b, start)]); clear[f == 99] = 0
    h = 2 * y + f; at = {(a, c): i for i, (a, c) in enumerate(zip(x.tolist(), z.tolist()))}
    ok = clear >= 2; q = deque(i for i in range(len(x)) if d[i] < 2 and ok[i]); seen = set(q)
    while q:
        i = q.popleft()
        for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            j = at.get((x[i] + dx, z[i] + dz))
            if j is not None and j not in seen and ok[j] and abs(h[i] - h[j]) <= 1: seen.add(j); q.append(j)
    r = w.roofed[inn] & (np.abs(w.off[inn]) <= w.hw - 0.5)
    far = max((d[i] for i in seen), default=0)
    # closed: floor, both walls and roof hold no air
    e = (np.abs(w.off) > w.hw) & (np.abs(w.off) <= w.hw + 1.45) & w.roofed
    body = w.roofed & (np.abs(w.off) <= w.hw)
    # no wall is wanted where another way opens beside it
    holes = int((low[get(w.x[body], w.y[body], w.z[body])] == 0).sum()) + int((low[get(w.x[body], w.y[body] + w.h + 1 + w.half[body], w.z[body])] == 0).sum())
    wl = sum(int((low[get(w.x[e], w.y[e] + k, w.z[e])] == 0).sum()) for k in range(1, w.h + 1))
    print(f"{w.name:24s} walked to {far:.0f} of {w.cum[-1]:.0f} {'OK' if far > w.cum[-1] - 3 else 'STOPS at ' + str([(int(x[i]), int(z[i]), int(h[i] // 2)) for i in seen if d[i] > far - 1][:2])}; least clear inside {clear[r].min() if r.any() else '-'}; gaps in floor or roof {holes}, in walls {wl}")


def joined(name, x0, y0, z0, x1, y1, z1):
    """Groups of blocks in the box that do not reach its floor through faces."""
    g = np.mgrid[x0:x1 + 1, y0:y1 + 1, z0:z1 + 1]
    v = get(g[0], g[1], g[2]); full = v > 0
    for n, k in enumerate(names):
        if k == "water": full &= v != n
    lab, n = nd.label(full); base = set(np.unique(lab[:, 0])) - {0}; base |= {int(np.bincount(lab.ravel())[1:].argmax()) + 1}      # the ground itself is the biggest
    loose = [i for i in range(1, n + 1) if i not in base]
    size = np.bincount(lab.ravel())
    print(f"{name}: {n} groups, {len(loose)} not joined to the ground, {sum(int(size[i]) for i in loose)} blocks", [(tuple(int(a + b) for a, b in zip(np.argwhere(lab == i)[0], (x0, y0, z0))), int(size[i]), names[v[lab == i][0]]) for i in loose[:6]])


if __name__ == "__main__":
    tunnels.routes()
    for w in tunnels.WAYS: walk(w)
    for w in tunnels.WAYS:                               # what crosses over the open stretches
        k = ~w.roofed & (np.abs(w.off) <= w.hw - 1); c = low[get(w.x[k][:, None], w.y[k][:, None] + w.half[k][:, None] + np.arange(1, 26), w.z[k][:, None])] > 0
        n = np.where(c.any(1), c.argmax(1), 25); i = n.argmin()
        if n.min() < 25: print(f"{w.name}: open stretch, lowest thing overhead {n.min()} blocks up at {int(w.x[k][i]), int(w.z[k][i])}, {names[get(w.x[k][i], w.y[k][i] + w.half[k][i] + 1 + n.min(), w.z[k][i])]}")
    joined("wheel", -200, 90, -205, -88, 200, -130)
    joined("tower", 730, 50, 10, 748, 115, 26)
    for n, c, z, y in (("screen final corner", 170, 59, 90), ("screen centre", 350, 59, 84), ("screen turn 1", 526, 59, 80), ("screen paddock", 362, 99, 80)): joined(n, c - 14, y, z - 5, c + 14, y + 40, z + 5)
    for n, x, z, y in (("screen H", -1080, 964, 125), ("screen P", -704, 764, 120), ("screen esses", 301, 358, 64), ("screen T1", 1386, 80, 26)): joined(n, x - 12, y, z - 12, x + 12, y + 30, z + 12)
    for n, x, z, y in (("Q2 north", -612, 280, 105), ("Q2 middle", -576, 201, 105), ("Q2 south", -534, 127, 105), ("chicane bridge", -652, 437, 92)): joined(n, x - 38, y, z - 38, x + 38, y + 30, z + 38)
    joined("crossover", -830, 82, 1230, -700, 112, 1335)
    # clear height under the crossover, over everything between the lower road's barriers
    x, z = (v.ravel() for v in np.meshgrid(np.arange(-830, -700), np.arange(1230, 1335)))
    _, up, uy = near_line(4840, 5010, x, z); _, lo, ly = near_line(2480, 2650, x, z)
    for half in (10, 21, 26):
        k = (np.abs(up) <= 21) & (np.abs(lo) <= half); c = low[get(x[k][:, None], ly[k][:, None] + np.arange(1, 13), z[k][:, None])] > 0
        print(f"crossover, {half} blocks either side of the lower road's middle: least clear {int(np.where(c.any(1), c.argmax(1), 12).min())}")
