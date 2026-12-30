"""Join the ground and every saved layer into one volume (data/minecraft/suzuka/volume/), and check them against each other.
Set VOL=<your name> to keep your own volume, so that several builders can look at their work at once.

  compose.py [layer ...]      only these layers (default: all); a name that is missing is skipped with a note
The volume is what `render.py` looks at and `world.py` writes. Order below: later layers win where two meet.
"""
import json, os, sys, time
import numpy as np
from kit import CLS, DATA, OWN, VOLUME, Site

ORDER = ["land", "track", "tunnels", "roads", "buildings", "stands", "pits", "landmarks", "trees", "dressing"]
YMIN, YMAX = -64, 319
BASE = {-64: "bedrock"}

def ground_blocks():
    p = os.path.join(os.path.dirname(os.path.abspath(__file__)), "suzuka", "ground_palette.json")          # scar's choice of ground blocks, when there is one
    d = dict(outside="grass_block", grass="grass_block", wood="podzol", scrub="grass_block", field="farmland", water="water", bare="coarse_dirt",
             parking="gray_concrete_powder", road="gray_concrete", path="gravel", paved="light_gray_concrete", kart="cyan_terracotta",
             runoff_asphalt="gray_concrete", runoff_green="green_concrete", gravel="sand", pit="light_gray_concrete", track="smooth_basalt",
             kerb="red_concrete", building="smooth_stone", stand="smooth_stone")
    if os.path.exists(p): d.update(json.load(open(p)))
    return d

PANE = lambda n: n == "iron_bars" or n.endswith(("_pane", "_bars")) or n == "glass_pane"
FENCE = lambda n: n.endswith("_fence")
WALL = lambda n: n.endswith("_wall")
THIN = ("slab", "stairs", "carpet", "torch", "lantern", "rod", "chain", "leaves", "sign", "button", "plate", "door", "ladder", "petals", "grass", "fern", "bush", "bamboo", "rail", "vine", "banner", "candle", "pot", "water", "sapling", "head", "skull", "tulip", "poppy", "daisy", "dandelion", "bluet", "allium", "cornflower", "lever", "anvil", "campfire", "litter", "dripstone", "path", "farmland", "lightning")

def join(pal, idx):
    """Fences, bars, panes and walls written without a state are joined to their neighbours, as the game would."""
    names = list(pal); f = os.path.join(VOLUME, "sections.bin")
    kind = np.array([1 if PANE(n) else 2 if FENCE(n) else 3 if WALL(n) else 0 for n in names], "uint8")
    full = np.array([n != "air" and not kind[i] and (n.split("[")[0] in ("grass_block", "moss_block", "podzol") or not any(t in n for t in THIN)) for i, n in enumerate(names)])
    if not kind.any() or not os.path.getsize(f): return
    sec = np.memmap(f, "uint16", "r+").reshape(-1, 4096); where = np.zeros((len(sec) + 1, 3), "int32")
    q = np.argwhere(idx > 0); where[idx[q[:, 0], q[:, 1], q[:, 2]]] = q
    H, D, W = idx.shape[0] * 16, idx.shape[1] * 16, idx.shape[2] * 16
    def get(y, z, x):
        ok = (y >= 0) & (y < H) & (z >= 0) & (z < D) & (x >= 0) & (x < W); r = np.zeros(len(y), "int64")
        y, z, x = y[ok], z[ok], x[ok]; i = idx[y >> 4, z >> 4, x >> 4]; v = np.where(i < 0, -i - 1, 0).astype("int64"); m = i > 0
        v[m] = sec[i[m] - 1, ((y[m] & 15) << 8) | ((z[m] & 15) << 4) | (x[m] & 15)]; r[ok] = v; return r
    cells = []
    for a in range(0, len(sec), 4096):
        s, c = np.nonzero(kind[np.asarray(sec[a:a + 4096])]); cells.append(np.c_[s + a, c])
    cells = np.concatenate(cells); base = where[cells[:, 0] + 1] * 16; c = cells[:, 1]
    y, z, x = base[:, 0] + (c >> 8), base[:, 1] + ((c >> 4) & 15), base[:, 2] + (c & 15)
    me = sec[cells[:, 0], c].astype("int64"); k = kind[me]; code = np.zeros(len(me), "int64")
    for b, (dz, dx) in enumerate(((-1, 0), (0, 1), (1, 0), (0, -1))):          # north, east, south, west
        o = get(y, z + dz, x + dx); ko = kind[o]
        code |= (full[o] | ((k == ko) | ((k == 1) & (ko == 3)) | ((k == 3) & (ko == 1))) & (ko > 0)).astype("int64") << b
    above = get(y + 1, z, x); tall = (above > 0) & (full[above] | (kind[above] == 3)); code |= (tall & (k == 3)).astype("int64") << 4
    out = np.empty(len(me), "uint16")
    for m, cd in {(int(a), int(b)) for a, b in zip(*np.unique(np.c_[me, code], axis=0).T)}:
        n = names[m]; w = [(cd >> b) & 1 for b in range(4)]
        if "[" in n: new = n
        elif kind[m] == 3:
            side = "tall" if cd >> 4 else "low"; straight = w in ([1, 0, 1, 0], [0, 1, 0, 1])
            new = n + "[" + ",".join(f"{d}={side if v else 'none'}" for d, v in zip(("north", "east", "south", "west"), w)) + f",up={'false' if straight else 'true'}]"
        else: new = n + "[" + ",".join(f"{d}={'true' if v else 'false'}" for d, v in zip(("north", "east", "south", "west"), w)) + "]"
        out[(me == m) & (code == cd)] = pal.setdefault(new, len(pal))
    sec[cells[:, 0], c] = out; sec.flush()

def main(only):
    t0 = time.time(); S = Site(); os.makedirs(VOLUME, exist_ok=True)
    top, cls, own, inside = (np.asarray(getattr(S, n)) for n in ("top", "cls", "own", "inside"))
    pal = {"air": 0}
    pid = lambda n: pal.setdefault(n + "[persistent=true]" if n.endswith("_leaves") else n, len(pal))
    gb = ground_blocks()
    cap = np.array([pid(gb[n]) for n, _ in sorted(CLS.items(), key=lambda q: q[1])], "uint16")
    dirt, stone, grass, bed, clay = pid("dirt"), pid("stone"), pid("grass_block"), pid("bedrock"), pid("clay")
    W, D = S.w, S.d
    names = [n for n in ORDER] + sorted(f[:-4] for f in os.listdir(os.path.join(DATA, "layers")) if f.endswith(".npz") and f[:-4] not in ORDER)
    names = [n for n in names if (not only or n in only)]
    parts, claims, report = [], np.zeros((D, W), "uint8"), {}
    for q, n in enumerate(names, 1):
        p = os.path.join(DATA, "layers", n + ".npz")
        if not os.path.exists(p):
            print("  no layer yet:", n); continue
        f = np.load(p); ids = np.array([pid(str(b)) for b in f["palette"]] or [0], "uint16")
        x, y, z, b = f["x"], f["y"], f["z"], ids[f["b"]]
        ok = (x >= S.x0) & (x < S.x0 + W) & (z >= S.z0) & (z < S.z0 + D) & (y > YMIN) & (y <= YMAX)
        if not ok.all(): report[n + ": outside the site"] = int((~ok).sum())
        x, y, z, b = x[ok] - S.x0, y[ok], z[ok] - S.z0, b[ok]
        if n == "track":                                                   # the race road is nobody else's to change
            r = np.isin(b, [pid(v) for v in ("smooth_basalt", "polished_basalt", "white_concrete", "nether_wart_block")]); race = np.full((D, W), -999, "int16")
            np.maximum.at(race, (z[r], x[r]), y[r].astype("int16"))
        elif n in ("roads", "buildings", "trees", "stands", "pits") and "track" in names:
            t = race[z, x]; hurt = (t > -999) & (y >= t - 1) & (y <= t + 12)
            if hurt.any(): report[n + ": kept off the race road"] = int(hurt.sum()); x, y, z, b = x[~hurt], y[~hurt], z[~hurt], b[~hurt]
        elif n in ("landmarks", "tunnels") and "track" in names:            # what carries the road may not cut a hole in it
            hurt = (race[z, x] == y) & (b == 0)
            if hurt.any(): report[n + ": holes in the race road closed"] = int(hurt.sum()); x, y, z, b = x[~hurt], y[~hurt], z[~hurt], b[~hurt]
        parts.append((n, x, y, z, b))
    # the ground shell: its top block, then filler to its lowest neighbour's top and three more
    lo = np.minimum.reduce([np.roll(top, s, a) for s in (1, -1) for a in (0, 1)])
    foot = np.maximum(np.minimum(lo, top) - 3, 0)
    wet = cls == CLS["water"]
    foot[wet] = np.maximum(top[wet] - 6, -3)
    # sort every layer's cells by 16 x 16 column of chunks
    cx = np.concatenate([p[1] >> 4 for p in parts]) if parts else np.empty(0, int)
    cz = np.concatenate([p[3] >> 4 for p in parts]) if parts else np.empty(0, int)
    key = cz.astype(np.int64) * (W >> 4) + cx
    order = np.argsort(key, kind="stable"); X, Y, Z, B, L = (np.concatenate([p[i] if i else np.full(len(p[1]), k, "uint8") for k, p in enumerate(parts)])[order] if parts else np.empty(0, int) for i in (1, 2, 3, 4, 0))
    key = key[order]; starts = np.searchsorted(key, np.arange((W >> 4) * (D >> 4) + 1))
    idx = np.zeros(((YMAX - YMIN + 1) // 16, D >> 4, W >> 4), "int32")      # 0 air; -n-1 all one block n; else n: the section at n-1
    secs = open(os.path.join(VOLUME, "sections.bin"), "wb"); nsec = 0
    hit = {}
    for j in range(D >> 4):
        for i in range(W >> 4):
            sl = np.s_[j * 16:j * 16 + 16, i * 16:i * 16 + 16]
            c = cls[sl]
            k = j * (W >> 4) + i; a, e = starts[k], starts[k + 1]
            if a == e and (c == 0).all():
                idx[:, j, i] = 0; continue                             # left for the server: plain flat world
            v = np.zeros((384, 16, 16), "uint16"); t = top[sl]; fo = foot[sl]
            v[0] = bed; v[1:61] = stone; v[61:64] = dirt; v[64] = grass
            yy = np.arange(-64, 320)[:, None, None]
            v[64][t > 0] = dirt
            m = (yy >= fo) & (yy < t); v[m] = dirt; v[(yy >= fo) & (yy < t - 3)] = stone
            zi, xi = np.mgrid[0:16, 0:16]
            v[t + 64, zi, xi] = cap[c]
            ww = c == CLS["water"]
            if ww.any():
                q = (yy <= t) & (yy > t - 4) & ww; v[q] = cap[CLS["water"]]
                v[(yy == t - 4) & ww] = clay
                # hold the water in: solid round it up to its own level
            if e > a:
                xx, yv, zz, bb, ll = X[a:e] & 15, Y[a:e] + 64, Z[a:e] & 15, B[a:e], L[a:e]
                lay = np.full((384, 16, 16), 255, "uint8")
                for n in np.unique(ll):
                    s = ll == n; o = lay[yv[s], zz[s], xx[s]]; solid = bb[s] > 0
                    for u, cnt in zip(*np.unique(o[(o < 255) & solid], return_counts=True)):
                        hit[(parts[u][0], parts[n][0])] = hit.get((parts[u][0], parts[n][0]), 0) + int(cnt)
                    v[yv[s], zz[s], xx[s]] = bb[s]; lay[yv[s][solid], zz[s][solid], xx[s][solid]] = n
            for q in range(24):
                w = v[q * 16:q * 16 + 16]; f = w.flat[0]
                if (w == f).all(): idx[q, j, i] = 0 if f == 0 else -int(f) - 1
                else:
                    secs.write(w.tobytes()); nsec += 1; idx[q, j, i] = nsec
    secs.close(); join(pal, idx)
    np.save(os.path.join(VOLUME, "index.npy"), idx)
    json.dump(dict(palette=list(pal), x0=S.x0, z0=S.z0, w=W, d=D, sections=nsec, layers=[p[0] for p in parts], overlaps={f"{a} under {b}": n for (a, b), n in hit.items()}, notes=report),
              open(os.path.join(VOLUME, "volume.json"), "w"), indent=1)
    print(f"composed {len(parts)} layers, {nsec:,} sections, {len(pal)} kinds of block in {time.time() - t0:.0f} s")
    for (a, b), n in sorted(hit.items(), key=lambda q: -q[1]): print(f"  {b} replaces {n:,} blocks of {a}")
    for a, n in report.items(): print("  ", a, n)

if __name__ == "__main__":
    main(sys.argv[1:])
