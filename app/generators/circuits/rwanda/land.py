"""Rwanda circuit landscape (synn0): the island, hills, lake and planting.

python3 app/builds/rwanda/land.py <pass>   (pass = 1 landform, 2 water, 3 surface, 4 planting)
writes app/builds/rwanda/land-<pass>.grid.json for the site cube
--at -648 50 426 --facing west (140 x 60 x 110; r = right (+north), f = forward (+west)).
"""
import json, math, random, sys, os

HERE = os.path.dirname(os.path.abspath(__file__))
APP = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, APP)
from bridge.cube import read_grid, to_grid  # noqa: E402

W, H, D = 140, 60, 110
Y0 = 50
R0, R1 = -70, 69
SEA = 62
LAKE = 64
INF = 1e9


def cols():
    for f in range(D):
        for r in range(R0, R1 + 1):
            yield r, f


# ---------------------------------------------------------------- noise
def _hash(ix, iz, seed):
    h = (ix * 374761393 + iz * 668265263 + seed * 2147483647) & 0xFFFFFFFF
    h = (h ^ (h >> 13)) * 1274126177 & 0xFFFFFFFF
    return ((h ^ (h >> 16)) & 0xFFFF) / 65535.0


def noise(x, z, scale, seed):
    x, z = x / scale, z / scale
    ix, iz = math.floor(x), math.floor(z)
    fx, fz = x - ix, z - iz
    fx, fz = fx * fx * (3 - 2 * fx), fz * fz * (3 - 2 * fz)
    a, b = _hash(ix, iz, seed), _hash(ix + 1, iz, seed)
    c, d = _hash(ix, iz + 1, seed), _hash(ix + 1, iz + 1, seed)
    return (a + (b - a) * fx) * (1 - fz) + (c + (d - c) * fx) * fz


# ---------------------------------------------------------------- track
WAY = [(-44, 16, 68), (4, 16, 68), (38, 16, 68), (48, 24, 69), (50, 34, 71), (42, 58, 67),
       (32, 70, 70), (22, 78, 72), (10, 80, 73), (6, 92, 74), (4, 100, 75), (-22, 100, 69),
       (-48, 100, 72)]
# hairpin: centre (-48, 92) R8 from (-48,100) round through (-56,92) to (-48,84)
for a in range(100, 271, 10):
    t = math.radians(a)
    WAY.append((-48 + 8 * math.cos(t), 92 + 8 * math.sin(t), 72))
WAY += [(-30, 84, 72), (-22, 80, 73), (-28, 70, 70), (-32, 64, 68)]
# esses L-R-L-R between (-32,64) and (-40,44), apexes alternating r -30 / -38
for i in range(1, 8):
    fpos = 64 - 20 * i / 8
    base = -32 + (-40 + 32) * i / 8
    WAY.append((base + 3.5 * math.sin(i * math.pi / 2), fpos, 68 - 0.125 * i))
WAY += [(-40, 44, 67), (-50, 36, 68), (-56, 30, 68)]
for a in range(160, 293, 12):
    t = math.radians(a)
    WAY.append((-48 + 10 * math.cos(t), 26 + 10 * math.sin(t), 68))
WAY.append((-44, 16, 68))


def dense(points, step=0.5):
    out = []
    for (r1, f1, y1), (r2, f2, y2) in zip(points, points[1:]):
        n = max(1, int(math.hypot(r2 - r1, f2 - f1) / step))
        for k in range(n):
            t = k / n
            out.append((r1 + (r2 - r1) * t, f1 + (f2 - f1) * t, y1 + (y2 - y1) * t))
    return out


TRACK = dense(WAY)
HALF = 7  # zonex's corridor (6) plus one cell of slack

# footprints: (r1, r2, f1, f2, ground y)
FOOT = [
    (-34, 28, 3, 11, 68),    # grandstands + fence
    (-40, 34, 21, 37, 68),   # pit wall, pit lane, pit building
    (-24, 22, 38, 42, 67),   # paddock terraces
    (-24, 22, 43, 46, 66),
    (-24, 22, 47, 50, 65),
]


def build_model():
    # reserve: zonex's cells, with target y
    res = {}
    near = {}
    for r, f in cols():
        best, by = INF, None
        for (tr, tf, ty) in TRACK:
            dd = (r - tr) ** 2 + (f - tf) ** 2
            if dd < best:
                best, by = dd, ty
        best = math.sqrt(best)
        near[(r, f)] = (best, by)
        if best <= HALF:
            res[(r, f)] = round(by)
    for r1, r2, f1, f2, y in FOOT:
        for r in range(r1, r2 + 1):
            for f in range(f1, f2 + 1):
                if (r, f) not in res or f >= 21:
                    res[(r, f)] = y

    # sea
    sea = set()
    for r, f in cols():
        if (r, f) in res:
            continue
        m_near = 2 + int(noise(r, 0, 9, 3) * 2.2)          # 2-4 blocks at the near edge
        m_left = 2 + int(noise(f, 0, 11, 5) * 4.5)          # 2-6 blocks on the left
        cove = ((r + 67) / 11) ** 2 + ((f - 1) / 12.5) ** 2 < 1
        if f < m_near or r < R0 + m_left or cove:
            sea.add((r, f))

    # lake
    lake = set()
    for r, f in cols():
        if (r, f) in res or (r, f) in sea:
            continue
        nz = (noise(r, f, 7, 11) - 0.5) * 0.5
        body = ((r + 5) / 21.5) ** 2 + ((f - 62) / 12.5) ** 2 < 1 + nz
        # arm towards the esses
        arm = -27 <= r <= -14 and 58 + (noise(r, 1, 4, 12) * 2) <= f <= 65 - noise(r, 2, 4, 13) * 2
        if (body or arm) and near[(r, f)][0] > HALF + 2 and f >= 52:
            lake.add((r, f))
    # drop isolated bits
    lake = {c for c in lake if sum((c[0] + a, c[1] + b) in lake for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1))) >= 2}

    # natural terrain: base (IDW from track, footprints, lake, sea) + hill ridge
    ctrl = [(r, f, y) for (r, f, y) in TRACK[::4]]
    for r1, r2, f1, f2, y in FOOT:
        for r in range(r1, r2 + 1, 6):
            for f in (f1, f2):
                ctrl.append((r, f, y))
    ctrl += [(r, f, 64.5) for (r, f) in list(lake)[::9]]
    ctrl += [(r, 0, 63) for r in range(R0, R1, 6)] + [(R0, f, 63) for f in range(0, D, 6)]
    ctrl += [(60, 6, 65), (66, 20, 65), (60, 104, 72), (30, 106, 74), (64, 80, 70)]

    P1, P2 = (62, 50), (44, 96)

    def ridge(r, f):
        dx, dz = P2[0] - P1[0], P2[1] - P1[1]
        t = max(0.0, min(1.0, ((r - P1[0]) * dx + (f - P1[1]) * dz) / (dx * dx + dz * dz)))
        cr, cf = P1[0] + dx * t, P1[1] + dz * t
        d = math.hypot(r - cr, f - cf)
        top = 87 + 3 * t - 12 * math.sin(math.pi * t)
        R = 30 + 8 * t
        x = d / R
        return top, (max(0.0, 1 - x * x)) ** 1.4

    nat = {}
    for r, f in cols():
        num = den = 0.0
        for cr, cf, cy in ctrl:
            dd = (r - cr) ** 2 + (f - cf) ** 2 + 4.0
            w = 1 / (dd * dd)
            num += w * cy
            den += w
        base = num / den
        top, k = ridge(r, f)
        h = base + max(0.0, top - base) * k
        h += (noise(r, f, 9, 21) - 0.5) * 2.0 * min(1.0, k * 3 + 0.3)
        nat[(r, f)] = h

    # slope limits from reserve, lake and sea (chamfer sweeps), 1 up per 2 across
    lo = {c: -INF for c in nat}
    hi = {c: INF for c in nat}
    for c, y in res.items():
        lo[c] = hi[c] = y - 1          # land top under zonex's surface
    for c in lake:
        hi[c] = LAKE
    for c in sea:
        hi[c] = SEA
    SL, SH = 0.5, 0.78   # embankments 1 in 2; hill faces above the track a little steeper (spectator banks)
    order = list(cols())
    for _ in range(3):
        for seq in (order, order[::-1]):
            for r, f in seq:
                c = (r, f)
                for a, b in ((-1, 0), (0, -1), (-1, -1), (1, -1), (1, 0), (0, 1), (1, 1), (-1, 1)):
                    n = (r + a, f + b)
                    if n in lo:
                        s = math.hypot(a, b)
                        if lo[n] - s * SL > lo[c]:
                            lo[c] = lo[n] - s * SL
                        if hi[n] + s * SH < hi[c]:
                            hi[c] = hi[n] + s * SH
    # cube edges right and far: hills come down towards the edge (after the sweeps)
    for r, f in cols():
        e = min(R1 - r, D - 1 - f)
        hi[(r, f)] = min(hi[(r, f)], 72 + 2.5 * e)
    top = {}
    for c in nat:
        if c in res:
            top[c] = res[c] - 1
            continue
        h = nat[c]
        h = min(h, hi[c])
        h = max(h, lo[c])          # reserve wins over sea/lake limits
        top[c] = int(round(h))
    # contain the lake: every land cell beside the lake stands at 64 or more
    for (r, f) in lake:
        for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1)):
            n = (r + a, f + b)
            if n in top and n not in lake and n not in res:
                top[n] = max(top[n], LAKE + 1 if n not in sea else top[n])
    for c in sea:
        top[c] = min(top[c], SEA)

    # lake floor: shelf 63 at edge, deeper inside
    def ring(cells, c):
        r, f = c
        for k in range(1, 5):
            for a in range(-k, k + 1):
                for b in range(-k, k + 1):
                    if max(abs(a), abs(b)) == k and (r + a, f + b) not in cells:
                        return k
        return 5
    lfloor = {}
    for c in lake:
        k = ring(lake, c)
        lfloor[c] = {1: 63, 2: 62, 3: 61}.get(k, 60)
    # sea floor: shelf 61-62 at the land edge, falling to the old floor
    sfloor = {}
    for c in sea:
        k = ring(sea, c)
        sfloor[c] = {1: 61, 2: 60, 3: 59}.get(k, 57)
    print('hi at H2', hi[(44, 96)], 'H1', hi[(62, 50)])
    return dict(res=res, sea=sea, lake=lake, top=top, nat=nat, lfloor=lfloor, sfloor=sfloor, near=near)


def load_current(name="rwanda_site"):
    raw = os.path.join(APP, "out", name + ".cells.json")
    if os.path.exists(raw):
        return {(r, u, f): v for r, u, f, v in json.load(open(raw))["cells"]}
    g = json.load(open(os.path.join(APP, "out", name + ".grid.json")))
    _, cells = read_grid(g)
    return cells


KEEP_BLOCKS = ("beacon", "iron_block", "stained_glass")


def write(name, size, cells):
    g = to_grid(size, cells, name=f"rwanda-land-{name}")
    path = os.path.join(HERE, f"land-{name}.grid.json")
    json.dump(g, open(path, "w"))
    print(path, len(cells), "cells")


def model():
    cache = os.path.join(HERE, "land-model.json")
    if os.path.exists(cache):
        m = json.load(open(cache))
        out = {}
        for k, v in m.items():
            if isinstance(v, list):
                out[k] = {tuple(x[:2]): x[2] for x in v} if v and len(v[0]) == 3 else {tuple(x) for x in v}
        return out
    m = build_model()
    ser = {}
    for k, v in m.items():
        if isinstance(v, dict):
            ser[k] = [[a, b, (val if not isinstance(val, tuple) else val[0])] for (a, b), val in v.items()]
        else:
            ser[k] = [list(c) for c in v]
    json.dump(ser, open(cache, "w"))
    return model()


def pass1():
    m = model()
    cur = load_current()
    res, sea, lake, top = m["res"], m["sea"], m["lake"], m["top"]
    colmax = {}
    for (r, u, f), b in cur.items():
        if b != "air":
            colmax[(r, f)] = max(colmax.get((r, f), -1), u)
    out = {}

    def put(r, y, f, b):
        u = y - Y0
        old = cur.get((r, u, f))
        if old is None or any(k in old for k in KEEP_BLOCKS):
            return
        if old != b:
            out[(r, u, f)] = b

    for r, f in cols():
        c = (r, f)
        cm = colmax.get(c, 0) + Y0
        if c in res:
            ty = res[c]
            for y in range(Y0, ty):
                put(r, y, f, "stone" if y < ty - 3 else "dirt")
            continue
        if c in sea:
            fl = min(m["sfloor"][c], top[c])
            for y in range(Y0, max(cm, SEA) + 1):
                if y <= fl:
                    put(r, y, f, "stone" if y < fl - 2 else ("gravel" if (r * 7 + f * 3) % 5 == 0 else "sand"))
                elif y <= SEA:
                    put(r, y, f, "water")
                else:
                    put(r, y, f, "air")
            continue
        if c in lake:
            fl = m["lfloor"][c]
            for y in range(Y0, max(cm, LAKE + 1) + 1):
                if y <= fl:
                    put(r, y, f, "stone" if y < fl - 2 else "dirt")
                else:
                    put(r, y, f, "air")
            continue
        t = max(top[c], 63)
        for y in range(Y0, max(cm, t) + 1):
            if y <= t:
                if y < t - 3:
                    b = "stone"
                elif y < t:
                    b = "dirt"
                else:
                    b = "sand" if t <= 63 else "grass_block"
                put(r, y, f, b)
            else:
                put(r, y, f, "air")
    write("1", (W, H, D), out)


N4 = ((1, 0), (-1, 0), (0, 1), (0, -1))
TERR = [  # centre (r, f), first radius, tiers, depth, base y, sector test
    ((-66, 3), 10, 4, 3, 63, lambda dr, df: True),
    ((-11, 61), 10, 3, 3, 65, lambda dr, df: dr < 2 and df < 2),
    ((4, 64), 10, 3, 3, 65, lambda dr, df: dr > 3),
]
JETTY = [((-60, 8), (-1, -1), SEA), ((-19, 54), (1, 1), LAKE), ((13, 64), (-1, 0), LAKE)]


class World:
    def __init__(self, name):
        self.cur = load_current(name)
        self.out = {}

    def get(self, r, y, f):
        u = y - Y0
        return self.out.get((r, u, f), self.cur.get((r, u, f), "air"))

    def set(self, r, y, f, b):
        u = y - Y0
        if not (0 <= u < H and R0 <= r <= R1 and 0 <= f < D):
            return
        old = self.cur.get((r, u, f))
        if old is not None and any(k in old for k in KEEP_BLOCKS):
            return
        if old == b:
            self.out.pop((r, u, f), None)
        else:
            self.out[(r, u, f)] = b

    def top(self, r, f):
        for y in range(Y0 + H - 1, Y0 - 1, -1):
            b = self.get(r, y, f)
            if b != "air" and "water" not in b and "leaves" not in b and "log" not in b and not plant(b):
                return y
        return Y0


def plant(b):
    return any(k in b for k in ("grass[", "short_grass", "tall_grass", "dry_grass", "fern", "bush", "flower", "litter",
                                "lily", "sugar", "seagrass", "kelp", "dandelion", "poppy", "vine", "petals"))


def terrace_cells(m):
    """(r, f) -> (y, terrace index, tier, lip) for the stone shore terraces."""
    res, lake, sea = m["res"], m["lake"], m["sea"]
    out = {}
    for i, ((cr, cf), r0, n, dep, y0, sector) in enumerate(TERR):
        for r, f in cols():
            c = (r, f)
            if c in res or c in lake or c in sea:
                continue
            dr, df = r - cr, f - cf
            d = math.hypot(dr, df) + (noise(r, f, 5, 40 + i) - 0.5) * 1.2
            if not sector(dr, df) or d < r0 - 4 or d >= r0 + n * dep:
                continue
            k = max(0, int((d - r0) // dep))
            lip = (d - r0) - k * dep > dep - 1.0
            out[c] = (y0 + k, i, k, lip)
    return out


def pass2():
    m = model()
    w = World("rwanda_land_now")
    lake, sea, res = m["lake"], m["sea"], m["res"]
    rnd = random.Random(2)
    # lake: floor materials and water
    for c in lake:
        r, f = c
        fl = m["lfloor"][c]
        k = {63: 1, 62: 2, 61: 3}.get(fl, 4)
        if k == 1:
            b = "moss_block" if noise(r, f, 3, 50) > 0.45 else "dark_prismarine"
        elif k == 2:
            b = "mud" if noise(r, f, 4, 51) > 0.5 else "clay"
        else:
            b = "clay" if noise(r, f, 5, 52) > 0.6 else "gravel"
        w.set(r, fl, f, b)
        w.set(r, fl - 1, f, "dirt")
        for y in range(fl + 1, LAKE + 1):
            w.set(r, y, f, "water")
    # low bank of pale rough stone across the mouth of the arm
    for f in range(55, 69):
        for r in (-19, -18):
            if (r, f) in lake and (f + r) % 5 != 0:
                hgt = LAKE if noise(r, f, 2, 60) < 0.6 else LAKE + 1
                for y in range(m["lfloor"][(r, f)] + 1, hgt + 1):
                    w.set(r, y, f, rnd.choice(["diorite", "calcite", "diorite", "andesite"]) if y >= LAKE else "andesite")
    # shore terraces
    T = terrace_cells(m)
    for (r, f), (y, i, k, lip) in T.items():
        t0 = w.top(r, f)
        for yy in range(Y0, y):
            if yy >= y - 2 or yy > t0:
                w.set(r, yy, f, "sandstone")
        w.set(r, y, f, ("cut_sandstone" if (r + f) % 7 else "stripped_birch_wood") if lip else "smooth_sandstone")
        for yy in range(y + 1, max(t0, y) + 4):
            w.set(r, yy, f, "air")
    # jetties: a deck of birch slabs on dark oak pilings
    for (jr, jf), (dr, df), wl in JETTY:
        for s in range(7):
            for side in (0, 1):
                r = jr + dr * s + (side if df else 0) * (1 if dr >= 0 else -1)
                f = jf + df * s + (side if not df else 0)
                if dr and df:
                    r, f = jr + dr * s + side, jf + df * s
                c = (r, f)
                if c not in lake and c not in sea:
                    continue
                w.set(r, wl + 1, f, "birch_slab[type=bottom]")
                if s % 3 == 2 and side == 0:
                    fl = (m["lfloor"] if c in lake else m["sfloor"])[c]
                    for yy in range(fl + 1, wl + 1):
                        w.set(r, yy, f, "dark_oak_fence[waterlogged=true]")
    # containment check: every water cell's sides are water or solid
    leaks = 0
    for (r, u, f), b in list(w.out.items()):
        if b != "water":
            continue
        y = u + Y0
        for a, bb in N4:
            n = w.get(r + a, y, f + bb)
            if n == "air":
                leaks += 1
                w.set(r + a, y, f + bb, "moss_block" if y >= LAKE else "dirt")
    print("plugged", leaks)
    write("2", (W, H, D), w.out)


MINE = ("grass_block", "dirt", "sand", "stone", "gravel", "coarse_dirt", "hay_block", "packed_mud", "terracotta",
        "rooted_dirt", "yellow_terracotta", "red_terracotta", "red_sand", "dirt_path", "moss_block", "mud")
PATHS = [
    [(60, 8), (63, 16), (59, 24), (62, 32), (67, 40), (63, 48), (64, 54)],          # up Hill East
    [(18, 88), (26, 92), (22, 99), (30, 104), (38, 99), (44, 101)],                  # up Hill West
    [(15, 58), (19, 54), (22, 51)],                                                   # terrace C to paddock
    [(-55, 6), (-47, 5), (-40, 6), (-36, 6)],                                         # terrace A to stands
]
PLOT_MATS = ["hay_block", "packed_mud", "hay_block", "grass_block", "rooted_dirt", "grass_block",
             "hay_block", "packed_mud", "grass_block", "yellow_terracotta", "terracotta", "hay_block"]


def seg_dist(r, f, line):
    best = INF
    for (a1, b1), (a2, b2) in zip(line, line[1:]):
        dx, dz = a2 - a1, b2 - b1
        t = max(0.0, min(1.0, ((r - a1) * dx + (f - b1) * dz) / (dx * dx + dz * dz)))
        best = min(best, math.hypot(r - a1 - dx * t, f - b1 - dz * t))
    return best


def plot_of(r, f, t, m):
    """Farm plot id and material for a column, or None."""
    nearc = m["near"][(r, f)]
    if 44 <= r and f <= 22 and t <= 68 and nearc > 8:
        i, j = (r - 46 + (f // 6) % 2 * 3) // 6, f // 5
        key = (i, j, 0)
    elif nearc > 13 and t >= 69 and ((r >= 52 and f >= 62) or (f >= 101 and r >= 12) or r >= 64):
        key = (t // 2, (r + f) // 7, 1)
    else:
        return None
    h = _hash(key[0] * 31 + key[2], key[1], 77)
    if h < 0.22:
        return None
    return key, PLOT_MATS[int(h * 997) % len(PLOT_MATS)]


def dist_to(cells, c, k=4):
    r, f = c
    for d in range(1, k + 1):
        for a in range(-d, d + 1):
            for b in range(-d, d + 1):
                if max(abs(a), abs(b)) == d and (r + a, f + b) in cells:
                    return d
    return k + 1


def rock(rel, r, y, f):
    n = noise(r + y * 3, f - y * 2, 3, 90)
    if rel < 0.25:
        return "cobbled_deepslate" if n < 0.5 else "tuff"
    if rel < 0.5:
        return "tuff" if n < 0.4 else "andesite"
    if rel < 0.8:
        return "andesite" if n < 0.5 else "stone"
    return "diorite" if n > 0.7 else "stone"


def pass3():
    m = model()
    w = World("rwanda_land_now")
    res, lake, sea, nat = m["res"], m["lake"], m["sea"], m["nat"]
    T = terrace_cells(m)
    tops = {c: w.top(*c) for c in cols()}
    for c in cols():
        r, f = c
        t = tops[c]
        if c in res:
            ty = res[c]
            if w.get(r, ty - 1, f) == "dirt" and w.get(r, ty, f) == "air":
                w.set(r, ty - 1, f, "grass_block" if noise(r, f, 4, 81) < 0.6 else "coarse_dirt")
            continue
        if c in lake or c in sea or c in T:
            continue
        if w.get(r, t, f) not in MINE:
            continue
        nearc = m["near"][c]
        # exposed sides: rock at the sea and cube edges, red earth in cuttings by the track
        nmin = min(tops.get((r + a, f + b), SEA) for a, b in N4)
        edge = r == R1 or f == D - 1 or any((r + a, f + b) in sea for a, b in N4)
        if edge:
            nmin = min(nmin, SEA)
        for y in range(max(nmin + 1, Y0), t):
            if w.get(r, y, f) not in MINE:
                continue
            if edge or t - nmin >= 4:
                w.set(r, y, f, rock((y - nmin) / max(1, t - nmin), r, y, f))
            elif nearc < 16:
                w.set(r, y, f, "red_terracotta" if noise(r, y * 5 + f, 3, 82) < 0.5 else "terracotta")
            else:
                w.set(r, y, f, "coarse_dirt" if (r + y + f) % 3 else "rooted_dirt")
        # top block
        b = None
        pth = min(seg_dist(r, f, p) for p in PATHS)
        po = plot_of(r, f, t, m)
        dl = dist_to(lake, c, 3)
        ds = dist_to(sea, c, 3)
        cut = nat[c] - t
        n1, n2 = noise(r, f, 6, 83), noise(r, f, 3, 84)
        if pth < 1.3:
            b = "dirt_path"
        elif pth < 1.9:
            b = "coarse_dirt" if n2 > 0.45 else None
        elif ds <= 3 and t <= 65:
            b = ["sand", "sand", "packed_mud" if n2 > 0.5 else "sand", "coarse_dirt" if n2 > 0.4 else "packed_mud"][ds]
        elif dl <= 2:
            b = "moss_block" if n1 > 0.55 else ("mud" if dl == 1 and n2 > 0.7 else "grass_block")
        elif po:
            b = po[1]
        elif cut >= 3 and nearc < 14 and n1 > 0.55:
            b = ["red_terracotta", "terracotta", "coarse_dirt", "red_sand"][int(n2 * 3.99)]
        elif t >= 71 and n1 > 0.8:
            b = "rooted_dirt" if n2 > 0.5 else "coarse_dirt"
        elif t - nat[c] >= 2 and nearc < 14 and n1 > 0.75:
            b = "coarse_dirt"
        if b is None and w.get(r, t, f) in ("red_terracotta", "terracotta", "red_sand", "rooted_dirt", "coarse_dirt"):
            b = "grass_block"
        if b == "red_sand":
            w.set(r, t - 1, f, "red_terracotta")
        if b:
            w.set(r, t, f, b)
    write("3", (W, H, D), w.out)


def belt(r, f, m):
    """Tree density for a column: 0 none .. 1 dense."""
    if -62 <= r <= -42 and 36 <= f <= 62:
        return 1.0                                   # between shore run and esses
    if -60 <= r <= 4 and 84 <= f <= 98:
        return 1.0                                   # forest loop / hairpin / back straight
    if 12 <= r <= 28 and 48 <= f <= 78:
        return 0.9                                   # lake north shore
    if r < -12 and 52 <= f <= 74:
        return 0.9                                   # round the lake arm
    if f >= 103 and r <= 8:
        return 0.6
    if f < 52 and -40 <= r <= 40:
        return 0.12                                  # single trees round stands and pits
    if m["top"][(r, f)] >= 69:
        return 0.07                                  # odd trees on the hill farms
    return 0.15


def tree(w, m, r0, f0, y0, rnd, allowed):
    kind = "round" if rnd.random() < 0.8 else "flat"
    rc = rnd.uniform(2.4, 3.8) if kind == "round" else rnd.uniform(3.0, 4.0)
    trunk_h = rnd.randint(3, 5)
    log = "oak_log" if kind == "round" else "acacia_log"
    cy = y0 + trunk_h + (1 if kind == "round" else 0)
    cells = {}
    for y in range(y0 + 1, cy + 1):
        cells[(r0, y, f0)] = log
    if trunk_h >= 4 and rnd.random() < 0.6:       # one limb as a log stub
        a, b = rnd.choice(N4)
        cells[(r0 + a, cy - 1, f0 + b)] = log + ("[axis=x]" if a else "[axis=z]")
    hy = 0.75 if kind == "round" else 0.4
    R = int(rc) + 1
    for dy in range(-R, R + 1):
        for a in range(-R, R + 1):
            for b in range(-R, R + 1):
                d = math.sqrt(a * a + b * b + (dy / hy) ** 2)
                if d > rc:
                    continue
                if kind == "flat" and dy < 0:
                    continue
                c = (r0 + a, cy + dy + (1 if kind == "flat" else 0), f0 + b)
                if c in cells:
                    continue
                shell = d > rc - 1.1
                if shell and rnd.random() < 0.28:
                    continue                          # ragged, airy edge
                if kind == "flat":
                    lf = "acacia_leaves" if shell else "dark_oak_leaves"
                elif shell:
                    lf = rnd.choice(["oak_leaves", "dark_oak_leaves", "azalea_leaves", "oak_leaves"])
                else:
                    lf = "dark_oak_leaves"
                cells[c] = lf + "[persistent=true]"
    for (r, y, f), b in cells.items():
        if (r, f) not in allowed or w.get(r, y, f) != "air":
            if "log" in b:
                return False
            continue
    for (r, y, f), b in cells.items():
        if (r, f) in allowed and w.get(r, y, f) == "air":
            w.set(r, y, f, b)
    return True


def pass4():
    m = model()
    w = World("rwanda_land_now")
    res, lake, sea = m["res"], m["lake"], m["sea"]
    T = terrace_cells(m)
    rnd = random.Random(44)
    tops = {c: w.top(*c) for c in cols()}
    allowed = {c for c in cols() if c not in res and c not in lake and c not in sea}
    # trees, Poisson-ish
    trunks = []
    order = list(cols())
    rnd.shuffle(order)
    for c in order:
        r, f = c
        if c not in allowed or c in T or m["near"][c] < HALF + 4.5:
            continue
        if min(seg_dist(r, f, p) for p in PATHS) < 3:
            continue
        t = tops[c]
        if w.get(r, t, f) not in ("grass_block", "coarse_dirt", "rooted_dirt", "moss_block", "dirt", "packed_mud"):
            continue
        dens = belt(r, f, m)
        if rnd.random() > dens * 0.6:
            continue
        sp = 5.0 if dens > 0.5 else 11
        if any((r - a) ** 2 + (f - b) ** 2 < sp * sp for a, b in trunks):
            continue
        if tree(w, m, r, f, t, rnd, allowed):
            trunks.append((r, f))
    print("trees", len(trunks))
    # ground plants
    for c in cols():
        r, f = c
        if c not in allowed or c in T:
            continue
        t = tops[c]
        g = w.get(r, t, f)
        if w.get(r, t + 1, f) != "air":
            continue
        n = noise(r, f, 4, 120)
        x = rnd.random()
        dl = dist_to(lake, c, 6)
        p = None
        if g == "grass_block":
            if t >= 68 and dl > 5:
                p = "short_dry_grass" if x < 0.16 else ("tall_dry_grass" if x < 0.21 else ("bush" if x < 0.215 else None))
            else:
                if x < 0.14:
                    p = "short_grass"
                elif x < 0.17:
                    p = "fern"
                elif n > 0.78 and x < 0.4:
                    p = "wildflowers[facing=north,flower_amount=3]"
        if p == "tall_dry_grass":
            w.set(r, t + 1, f, p)
        elif p:
            w.set(r, t + 1, f, p)
    # reeds: marsh islets on the lake shelf with sugar cane, between the terraces
    for c in lake:
        r, f = c
        if m["lfloor"][c] != 63 or any(abs(r - tr) < 8 and abs(f - tf) < 8 for (tr, tf), *_ in TERR):
            continue
        if noise(r, f, 3, 130) > 0.62 and any((r + a, f + b) in lake for a, b in N4):
            w.set(r, 64, f, "mud" if noise(r, f, 2, 131) > 0.5 else "grass_block")
            if rnd.random() < 0.8:
                for y in range(65, 65 + rnd.randint(2, 3)):
                    w.set(r, y, f, "sugar_cane")
    # floating mats near the shore, the middle left open
    for c in lake:
        r, f = c
        if w.get(r, 64, f) != "water" or w.get(r, 65, f) != "air":
            continue
        if m["lfloor"][c] >= 62 and noise(r, f, 4, 140) > 0.5 and rnd.random() < 0.75:
            w.set(r, 65, f, "lily_pad")
        elif m["lfloor"][c] <= 61 and rnd.random() < 0.12:
            w.set(r, m["lfloor"][c] + 1, f, "seagrass")
    # hedges between farm plots in the near-right corner
    for c in cols():
        r, f = c
        if c not in allowed:
            continue
        po = plot_of(r, f, tops[c], m)
        if not po or po[0][2] != 0:
            continue
        nb = plot_of(r + 1, f, tops.get((r + 1, f), 0), m) if (r + 1, f) in tops else None
        nb2 = plot_of(r, f + 1, tops.get((r, f + 1), 0), m) if (r, f + 1) in tops else None
        if (nb and nb[0] != po[0]) or (nb2 and nb2[0] != po[0]):
            if _hash(r, f, 150) < 0.7 and w.get(r, tops[c] + 1, f) == "air":
                w.set(r, tops[c] + 1, f, "oak_leaves[persistent=true]" if _hash(r, f, 151) < 0.6 else "azalea_leaves[persistent=true]")
    write("4", (W, H, D), w.out)


if __name__ == "__main__":
    {"1": pass1, "2": lambda: pass2(), "3": lambda: pass3(), "4": lambda: pass4()}[sys.argv[1]]()
