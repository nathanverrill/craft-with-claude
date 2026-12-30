"""The `stands` layer of Suzuka: all mapped grandstands, the main stand (V1, V2, VIP Suite) and the race weekend's temporary ones.

Everything a player stands on is one grid of levels: `lev` holds the standing height of a column in half blocks (a quarter metre),
`kind` says what it is. A stand is made by laying rows, aisles, gangways and walks into that grid, then exits are led to the ground,
and `Deck.build` turns the grid into blocks: floors, seats, fill or posts below, air above, rails wherever there is a drop.

  stands.py            build and save the layer
"""
import math, os, sys
import numpy as np
import shapely
from scipy import ndimage as nd
from scipy.spatial import cKDTree
from shapely.geometry import LineString, Polygon, box as sbox
from shapely.ops import unary_union
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from kit import Layer, Site, features, text

S = Site(); L = Layer("stands", "keralis (second)")
NONE = -9999
FOOT, SEAT, AISLE, WALK, STEP = 1, 2, 3, 4, 5
TRACK = np.c_[S.line["x"], S.line["z"]]; TREE = cKDTree(TRACK)
CLAIM = np.zeros(S.top.shape, bool)                                               # columns some stand already stands on
stands = {p["id"]: g for p, g in features() if p["layer"] == "stand"}

# What a stand is made of. floor and seat need a full block and a slab, because levels come in halves.
def mat(full, slab): return full, slab + "[type=bottom]"
CONC = mat("smooth_stone", "smooth_stone_slab"); PALE = mat("polished_diorite", "polished_diorite_slab"); ASPH = mat("polished_tuff", "polished_tuff_slab")
GREY = mat("polished_andesite", "polished_andesite_slab"); WOOD = mat("spruce_planks", "spruce_slab"); ALU = mat("polished_diorite", "polished_diorite_slab")
TURF = ("grass_block", "spruce_slab[type=bottom]")
WHITE = mat("smooth_quartz", "smooth_quartz_slab"); CREAM = mat("pale_oak_planks", "pale_oak_slab"); TAN = mat("birch_planks", "birch_slab")
MINT = mat("waxed_oxidized_cut_copper", "waxed_oxidized_cut_copper_slab"); GREEN = mat("dark_prismarine", "dark_prismarine_slab"); SEA = mat("prismarine_bricks", "prismarine_brick_slab")
OAK = mat("oak_planks", "oak_slab"); LOG = mat("stripped_spruce_wood", "spruce_slab")


def line4(a, b):
    """Cells from a to b, each touching the last by a face."""
    p = np.array(a, int); q = np.array(b, int); d = np.abs(q - p); s = np.sign(q - p); out = [tuple(p)]; done = np.zeros(len(p))
    while (p != q).any():
        f = np.where(d > 0, (done + 0.5) / np.maximum(d, 1), 9); k = int(f.argmin()); p[k] += s[k]; done[k] += 1
        if done[k] >= d[k]: d[k] = 0
        out.append(tuple(p))
    return np.array(out)

def beam(a, b, block):
    c = line4(a, b); L.put(c[:, 0], c[:, 1], c[:, 2], block)

def write(s, x, y, z, right, block, back=None, height=7):
    """Lettering with its top left corner (as read) at x, y, z; right = (dx, dz) is the reader's right hand."""
    m = text(s, height); i, j = np.nonzero(m)
    if back:
        b, c = np.mgrid[-1:m.shape[0] + 1, -2:m.shape[1] + 2]; L.put(x + c * right[0], y - b, z + c * right[1], back)
    L.put(x + j * right[0], y - i, z + j * right[1], block); return m.shape[1]


class Deck:
    """Levels in a window of the site, and what they become."""

    def __init__(self, x0, z0, x1, z1):
        self.x0, self.z0 = int(x0), int(z0); n = (int(z1 - z0) + 1, int(x1 - x0) + 1)
        self.lev = np.full(n, NONE); self.kind = np.zeros(n, int); self.face = np.zeros(n, int)
        self.Z, self.X = np.mgrid[self.z0:self.z0 + n[0], self.x0:self.x0 + n[1]]
        self.top = S.at("top", self.X, self.Z).astype(int); self.own = S.at("own", self.X, self.Z).astype(int)
        self.norail = np.zeros(n, bool); self.taken = CLAIM[self.z0 - S.z0:self.z0 - S.z0 + n[0], self.x0 - S.x0:self.x0 - S.x0 + n[1]].copy(); self.solid = np.ones(n, bool)

    def set(self, m, lev, kind):
        self.lev[m] = lev if np.isscalar(lev) else np.asarray(lev)[m]; self.kind[m] = kind

    def area(self, xa, xb, za, zb, lev, kind):
        m = (self.X >= xa) & (self.X <= xb) & (self.Z >= za) & (self.Z <= zb); self.set(m, lev, kind); return m

    def neighbours(self):
        """The standing level next door on each side: the stand's own, or the ground's."""
        g = np.where(self.lev > NONE, self.lev, 2 * (self.top + 1)); p = np.pad(g, 1, mode="edge")
        return [p[1:-1, 2:], p[2:, 1:-1], p[1:-1, :-2], p[:-2, 1:-1]]

    def ray(self, x, z, dx, dz, lev, reach, half=2, dry=False):
        """Steps, half a block a cell, from (x, z) at `lev` out along (dx, dz) to the ground. Returns their length, or None."""
        n = None; up = None
        for t in range(reach):
            px, pz = int(round(x + dx * t)), int(round(z + dz * t)); i, j = pz - self.z0, px - self.x0
            if not (3 <= i < self.lev.shape[0] - 3 and 3 <= j < self.lev.shape[1] - 3): return None
            if self.own[i, j] not in (0, 3, 6) or self.taken[i, j]: return None
            if t > 1 and self.lev[i, j] > NONE: return None
            g = 2 * (int(self.top[i, j]) + 1)
            if up is None: up = 1 if g > lev else -1
            at = lev + up * t
            if (g - at) * up <= 1: n = t; break
            if self.own[i, j] == 6: return None
        if n is None: return None
        u = (self.X - x) * dx + (self.Z - z) * dz; v = np.abs(-(self.X - x) * dz + (self.Z - z) * dx)
        m = (u > -1.5) & (u <= n + 0.5) & (v <= half) & (self.lev == NONE) & np.isin(self.own, (0, 3)) & ~self.taken
        if not dry: self.set(m, lev + up * np.clip(np.rint(u), 0, n).astype(int), STEP)
        return n

    def build(self, floor=CONC, seat=WHITE, under="solid", fill="light_gray_concrete", aisle=None, rail="iron_bars", railh=2, front=None, chairs=None, edge=None, post="iron_bars", grid=(8, 6), depth=2):
        """Blocks from the grid."""
        aisle = aisle or floor; on = self.lev > NONE; odd = on & (self.lev % 2 == 1); y = np.floor_divide(self.lev, 2); X, Z, top = self.X, self.Z, self.top
        nb = self.neighbours(); drop = on & (np.minimum.reduce(nb) <= self.lev - 4) & (self.kind != SEAT) & ~self.norail
        # air over the floor, up to three metres and through any bank above it
        L.columns(X[on], Z[on], y[on], np.maximum(top[on], y[on] + 5), "air")
        # under the floor
        body = on & self.solid if under == "solid" else on & False
        L.columns(X[body], Z[body], np.minimum(top[body] + 1, y[body] - 1), y[body] - 1, fill)
        thin = on & ~body; L.columns(X[thin], Z[thin], y[thin] - depth, y[thin] - 1, fill)
        # floors
        for k, (full, slab) in ((FOOT, floor), (SEAT, floor), (AISLE, aisle), (WALK, aisle), (STEP, aisle)):
            m = on & (self.kind == k); L.put(X[m], y[m] - 1, Z[m], full); h = m & odd & ~drop
            if k == SEAT: continue
            L.put(X[h], y[h] - 1, Z[h], fill if full == "grass_block" else full); L.put(X[h], y[h], Z[h], slab)
        # seats: their tops half a block over the floor
        m = on & (self.kind == SEAT)
        e, o = m & ~odd, m & odd
        if chairs:
            f = np.array(["east", "south", "west", "north"])[self.face]
            for i in range(4):
                q = e & (self.face == i); L.put(X[q], y[q], Z[q], f"{chairs}[facing={['east', 'south', 'west', 'north'][i]},half=bottom]")
        else: L.put(X[e], y[e], Z[e], seat[1])
        L.put(X[o], y[o], Z[o], seat[0])
        # rails
        curb = drop & odd; L.put(X[curb], y[curb], Z[curb], aisle[0] if aisle[0] != "grass_block" else "spruce_planks"); base = y + odd
        L.columns(X[drop], Z[drop], base[drop], base[drop] + (railh - 1 if front is None else np.where(front[drop], 0, railh - 1)), rail)
        if edge is not None:                                                     # yellow noses on the aisle steps
            m = on & (self.kind == AISLE) & ~odd & edge; L.put(X[m], y[m] - 1, Z[m], "yellow_terracotta")
        CLAIM[self.z0 - S.z0:self.z0 - S.z0 + on.shape[0], self.x0 - S.x0:self.x0 - S.x0 + on.shape[1]] |= on; self.drop = drop; return self


def bank(D):
    """Earth heaped against a stand on a bank, falling away from its edges at about one in one, so that it grows out of the hill."""
    on = D.lev > NONE; dist, (i, j) = nd.distance_transform_edt(~on, return_indices=True); h = D.lev[i, j] // 2 - 1 - np.ceil(dist * 0.9).astype(int)
    step = D.kind[i, j] == STEP; m = ~on & (dist < 16) & (h > D.top) & np.isin(D.own, (0, 3)) & ~D.taken & ~step
    L.columns(D.X[m], D.Z[m], D.top[m] + 1, h[m] - 1, "dirt"); L.put(D.X[m], h[m], D.Z[m], "grass_block")


def frontline(poly, a=None, b=None):
    """The edge of a footprint that looks at the track: the longest run of its outline that faces the nearest piece of road."""
    ring = shapely.geometry.polygon.orient(poly, 1.0).exterior; n = max(int(ring.length / 2), 12)
    t = np.arange(n) * ring.length / n; p = shapely.get_coordinates(shapely.line_interpolate_point(ring, t))
    if a is None:
        q = np.roll(p, -2, 0) - np.roll(p, 2, 0); nrm = np.c_[q[:, 1], -q[:, 0]]; nrm /= np.linalg.norm(nrm, axis=1)[:, None] + 1e-9
        _, i = TREE.query(p); w = TRACK[i] - p; w /= np.linalg.norm(w, axis=1)[:, None]
        f = (nrm * w).sum(1) > 0.45
        f = nd.binary_closing(np.tile(f, 3), iterations=6)[n:2 * n]
        if f.all(): f[0] = False
        k = int(np.argmin(f)); g = np.roll(f, -k); lab, c = nd.label(g); best = max(range(1, c + 1), key=lambda v: (lab == v).sum())
        idx = (np.nonzero(lab == best)[0] + k) % n
    else:
        ia, ib = (int(np.argmin(((p - np.array(v)) ** 2).sum(1))) for v in (a, b)); idx = np.arange(ia, ib + (n if ib < ia else 0) + 1) % n
    q = p[idx]; k = min(9, len(q) // 6)
    if k > 1: q = np.c_[nd.uniform_filter1d(q[:, 0], k, mode="nearest"), nd.uniform_filter1d(q[:, 1], k, mode="nearest")]
    return LineString(q).simplify(0.7)


INFO, DECKS = {}, {}
def stand(name, poly, rows, rho=1.5, tread=2, gangs=(), gang=2, d0=2, back=3, pitch=30, lift=0, fit=60, flat=False, over=0, line=None, even=False, exits=6, least=3, roof=None, board=True,
          boards=None, letters=None, colour="dark_prismarine", front_low=True, raise_to=None, step=2, **look):
    """A stand of `rows` rows from the edge that faces the track. rho: half blocks a row. fit: how much of the bank stays below the rows (100: all).
    over: blocks the back may reach past the footprint."""
    ln = line or frontline(poly); c = np.array(ln.coords)
    a, b = c[0] - c[1], c[-1] - c[-2]; ext = 40; c2 = np.vstack([c[0] + a / np.linalg.norm(a) * ext, c, c[-1] + b / np.linalg.norm(b) * ext]); long = LineString(c2)
    x0, z0, x1, z1 = poly.bounds; D = Deck(x0 - 60, z0 - 60, x1 + 60, z1 + 60); X, Z = D.X, D.Z
    pts = shapely.points(X.ravel() + 0.0, Z.ravel() + 0.0); inn = shapely.contains(poly, pts).reshape(X.shape)
    grown = poly.buffer(over + 0.01, join_style=2) if over else poly; near = shapely.contains(grown, pts).reshape(X.shape)
    dd = np.where(shapely.contains(poly.buffer(12), pts), shapely.distance(long, pts), 999).reshape(X.shape); ss = shapely.line_locate_point(long, pts).reshape(X.shape) - ext
    others = unary_union([g for k, g in stands.items() if not g.intersects(poly.buffer(-2))]); D.taken |= shapely.contains(others, pts).reshape(X.shape)
    near &= (ss >= 0) & (ss <= ln.length) & ~D.taken & ~np.isin(D.own, (1, 2, 4, 5, 7)); o = np.floor(dd).astype(int) - d0
    # along the depth: row by row, with gangways
    seq = []; f = 0.0
    for k in range(rows + 1):
        q = int(round(f)) if not even else 2 * int(round(f / 2)); nxt = int(round(f + rho)) if not even else 2 * int(round((f + rho) / 2))
        if k == rows: end = q; break
        for i in range(tread): seq.append((q, q + ((nxt - q) * i) // tread, SEAT if i == tread - 1 else FOOT, k))
        f += rho
        if k + 1 in gangs:
            q = int(round(f)) if not even else 2 * int(round(f / 2))
            seq += [(q, q, WALK, k)] * gang
            f += 1.0 if not even else 0
    seq = np.array(seq); ends = [0] + [int(np.nonzero(seq[:, 3] == k)[0].max()) + 1 for k in range(rows)]
    rise = [0] + [int(seq[e][0]) if e < len(seq) else end for e in ends[1:]]
    # bays between aisles
    nbay = max(1, int(round(ln.length / pitch))); cuts = np.linspace(1, ln.length - 1, nbay + 1); bay = np.clip(np.searchsorted(cuts, ss) - 1, 0, nbay - 1)
    many, base = [], []
    for i in range(nbay):
        m = near & (bay == i); dep = [dd[m & (np.floor(ss) == v)].max(initial=0) for v in np.arange(math.ceil(cuts[i]) + 1, math.floor(cuts[i + 1]))]
        room = np.percentile(dep, 25) if dep else 0; r = rows
        while r and d0 + ends[r] + back > room + 1: r -= 1
        many.append(r if r >= least else 0)
        q = m & (o >= 0) & (o < max(ends[many[-1]], 1)); base.append(np.percentile(2 * (D.top[q] + 1) - seq[np.clip(o[q], 0, len(seq) - 1), 0], fit) if q.any() and many[-1] else np.nan)
    base = np.array(base); many = np.array(many); ok = many > 0
    base = np.interp(np.arange(nbay), np.nonzero(ok)[0], base[ok]); base = np.rint(base + 2 * lift).astype(int)
    if raise_to is not None: base = np.maximum(base, 2 * raise_to)
    if flat: base[:] = int(np.max(base[ok]) if fit >= 90 else np.median(base[ok]))
    if even: base = 2 * np.ceil(base / 2).astype(int)
    for _ in range(nbay):
        for i in range(1, nbay): base[i] = max(base[i], base[i - 1] - step)
        for i in range(nbay - 2, -1, -1): base[i] = max(base[i], base[i + 1] - step)
    # rows and walks
    for i in range(nbay):
        if not many[i]: continue
        n = many[i]; e = ends[n]; m = near & (bay == i)
        q = m & (o >= 0) & (o < e); D.lev[q] = base[i] + seq[o[q], 0]; D.kind[q] = seq[o[q], 2]
        q = m & (o >= -d0) & (o < 0); D.set(q, base[i], WALK)
        q = m & (o >= e) & (o < e + back); D.set(q, base[i] + rise[n], WALK)
    for j in range(nbay + 1):
        l, r = max(j - 1, 0), min(j, nbay - 1); n = max(many[l], many[r])
        if not n: continue
        t = [base[v] for v in {l, r} if many[v]]; bb = int(round(sum(t) / len(t))); e = ends[n]
        m = near & (np.abs(ss - cuts[j]) <= (1.0 if 0 < j < nbay else 1.6)) & (o < e + back) & (o >= -d0)
        lv = bb + np.where(o < 0, 0, np.where(o < e, seq[np.clip(o, 0, len(seq) - 1), 1], rise[n])); D.set(m, lv, np.where(True, AISLE, 0)); D.kind[m & ((o < 0) | (o >= e))] = WALK
    # which way the seats' backs point
    gx, gz = np.gradient(np.where(dd > 900, 0, dd), axis=1), np.gradient(np.where(dd > 900, 0, dd), axis=0)
    D.face = np.where(np.abs(gx) >= np.abs(gz), np.where(gx > 0, 0, 2), np.where(gz > 0, 1, 3))
    # ways out: from the back walk at the aisles, from the front walk, and at the two ends
    def at(s, d):
        p = np.array(ln.interpolate(s).coords[0]); u = np.array(ln.interpolate(min(s + 2, ln.length)).coords[0]) - np.array(ln.interpolate(max(s - 2, 0)).coords[0]); u /= np.linalg.norm(u)
        n = np.array([-u[1], u[0]]); q = p + n * 3
        if not poly.buffer(2).contains(shapely.Point(*(p + n * 4))): n = -n
        return p + n * d, u, n
    tries = []
    for j in range(nbay + 1):
        l, r = max(j - 1, 0), min(j, nbay - 1); n = max(many[l], many[r])
        if not n: continue
        sj = min(max(cuts[j], 3), ln.length - 3); d = d0 + ends[n] + back
        p, u, nn = at(sj, d - 0.5); i0, j0 = int(round(p[1])) - D.z0, int(round(p[0])) - D.x0
        lv = D.lev[max(i0 - 2, 0):i0 + 3, max(j0 - 2, 0):j0 + 3]; lv = lv[lv > NONE]
        if len(lv): tries.append(("back", sj, p + nn * 0.6, nn, int(np.median(lv))))
        for side, k in ((-1, 0), (1, nbay)):
            if j == k:
                for dep in (d - back / 2, 0.5 * d0 + 0.5):
                    q, u2, _ = at(0.5 if side < 0 else ln.length - 0.5, dep); i0, j0 = int(round(q[1])) - D.z0, int(round(q[0])) - D.x0
                    lv = D.lev[max(i0 - 2, 0):i0 + 3, max(j0 - 2, 0):j0 + 3]; lv = lv[lv > NONE]
                    if len(lv): tries.append(("end", -999 * side, q + u2 * side * 1.2, u2 * side, int(np.median(lv))))
    got = []
    for way, s, p, v, lv in sorted(((*t[:2], t[2], t[3], t[4]) for t in tries), key=lambda t: (D.ray(*t[2], *t[3], t[4], 58, dry=True) if D.ray(*t[2], *t[3], t[4], 58, dry=True) is not None else 999)):
        if len(got) >= exits: break
        if way == "back" and any(w == "back" and abs(s - q) < 38 for w, q in got): continue
        if D.ray(*p, *v, lv, 58) is not None: got.append((way, s))
    low = o <= 1
    D.build(front=low if front_low else None, **{k: v for k, v in look.items() if k != "thick"})
    # posts below a hollow stand
    if look.get("under") == "hollow":
        gs, gd = look.get("grid", (8, 6)); post = look.get("post", "iron_bars"); feet = {}
        for a in range(int(ln.length / gs) + 1):
            for k in range(20):
                q, _, _ = at(min(2 + a * gs, ln.length - 2), 1.5 + k * gd); i0, j0 = int(round(q[1])) - D.z0, int(round(q[0])) - D.x0
                if not (0 <= i0 < D.lev.shape[0] - 2 and 0 <= j0 < D.lev.shape[1] - 2) or D.lev[i0, j0] == NONE or D.kind[i0, j0] == STEP: continue
                y1 = D.lev[i0, j0] // 2 - 1 - look.get("depth", 2); y0 = D.top[i0, j0] + 1
                if y1 >= y0:
                    wide = look.get("thick", 1)
                    for ex in range(wide):
                        for ez in range(wide): L.columns([D.X[i0, j0] + ex], [D.Z[i0, j0] + ez], [min(y0, D.top[min(i0 + ez, D.top.shape[0] - 1), j0 + ex] + 1)], [y1], post)
                feet[a, k] = (int(D.X[i0, j0]), int(D.Z[i0, j0]), y0, y1)
        for (a, k), (px, pz, y0, y1) in feet.items():                              # ties between the posts
            for q in ((a + 1, k), (a, k + 1)):
                if q in feet and (a + k) % 2 == 0:
                    ex, ez, f0, f1 = feet[q]
                    for y in range(max(y0, f0) + 4, min(y1, f1), 6): beam((px, y, pz), (ex, y, ez), post if post == "iron_bars" else look["rail"])
        steps = (D.kind == STEP); L.columns(X[steps], Z[steps], np.minimum(D.top[steps] + 1, D.lev[steps] // 2 - 1), D.lev[steps] // 2 - 1, look.get("fill", "light_gray_concrete"))
    if look.get("fill") == "moss_block": bank(D)
    INFO[name] = dict(rows=int(many.max()), bays=int(ok.sum()), exits=got, base=(base.min() / 2, base.max() / 2), n=int((D.lev > NONE).sum()), length=int(ln.length))
    DECKS[name] = D
    env = dict(D=D, ln=ln, at=at, base=base, many=many, ends=ends, rise=rise, cuts=cuts, d0=d0, back=back, dd=dd, ss=ss, near=near, nbay=nbay, o=o, seq=seq, bay=bay)
    if roof: canopy(env, **roof)
    if letters: sign(env, letters, colour)
    return env


# plain capitals, five by seven, for boards too low for a drawn typeface (one number a row, the leftmost cell the highest bit)
CAPS = dict(A="4AHHVHH", B="UHHUHHU", C="EHGGGHE", D="UHHHHHU", E="VGGUGGV", G="EHGNHHE", H="HHHVHHH", I="E44444E", K="HIKOKIH", L="GGGGGGV", M="HRLLHHH", N="HPPLJJH", O="EHHHHHE", R="UHHUKIH",
            S="FGGE11U", T="V444444", U="HHHHHHE", W="HHHLLRH", Y="HHA4444", Z="V1248GV", P="UHHUGGG", F="VGGUGGG", **{"2": "EH1248V", "-": "000V000", " ": "0000000"})
def small(s):
    """A word in those capitals, as rows of cells."""
    out = []
    for c in s: out += [np.array([[int(v, 32) >> (4 - i) & 1 for i in range(5)] for v in CAPS[c]], bool)[:, 1:4] if c == "I" else np.array([[int(v, 32) >> (4 - i) & 1 for i in range(5)] for v in CAPS[c]], bool), np.zeros((7, 1), bool)]
    return np.hstack(out[:-1])


def panel(env, d, y, items, height, toward_track, s0=0, s1=None, frame="dark_prismarine"):
    """Boards along a line `d` blocks behind the front: items = [(text, letters, board)], evenly from the reader's left."""
    ln, D = env["ln"], env["D"]; s1 = s1 or ln.length; mid = (s0 + s1) / 2; _, u, n = env["at"](mid, 0)
    f = n if toward_track else -n; right = np.array([-f[1], f[0]]); flip = float(right @ u) < 0
    ring = (np.floor(env["dd"]) == int(d)) & (env["ss"] >= s0) & (env["ss"] <= s1) & nd.binary_dilation(env["near"], iterations=14)
    if d < 0: ring = ~env["near"] & (env["dd"] < 9) & (env["ss"] >= s0) & (env["ss"] <= s1) & nd.binary_dilation(env["near"], iterations=2)      # on the face of the deck
    for g in (ring, ring[:, ::-1]):                                                # close the corners, so that the board hangs together
        w = g[:-1, :-1] & g[1:, 1:] & ~g[1:, :-1] & ~g[:-1, 1:]; g[1:, :-1] |= w
    x, z = D.X[ring], D.Z[ring]; q = np.array([env["at"](t, d + 0.5)[0] for t in np.linspace(s0, s1, max(int((s1 - s0) / 3), 2))])
    if len(q) > 9: q = np.c_[nd.uniform_filter1d(q[:, 0], 7, mode="nearest"), nd.uniform_filter1d(q[:, 1], 7, mode="nearest")]; q[0], q[-1] = env["at"](s0, d + 0.5)[0], env["at"](s1, d + 0.5)[0]
    q = LineString(q); s = shapely.line_locate_point(q, shapely.points(x, z)); s0, s1 = 0, q.length      # measured along the board itself
    v = (s1 - s if flip else s - s0) / (s1 - s0) * len(items); i = np.clip(v.astype(int), 0, len(items) - 1); c = (v - i) * (s1 - s0) / len(items); w = (s1 - s0) / len(items)
    for k, (t, ink, paper) in enumerate(items):
        q = i == k; m = small(t)                                                   # one letter column to each step along the board's longer side, so none is lost or doubled
        ax = x[q] if np.ptp(x[q]) > np.ptp(z[q]) else z[q]; turn = np.corrcoef(ax, c[q])[0, 1] < 0; run = (ax.max() - ax) if turn else (ax - ax.min()); left = (np.ptp(ax) + 2 - m.shape[1]) // 2
        for h in range(height):
            row = height - 2 - h; col = run - left; b = np.full(q.sum(), paper, dtype=object)
            if 0 <= row < m.shape[0]:
                g = (col >= 0) & (col < m.shape[1]); b[g] = np.where(m[row, col[g]], ink, paper)
            b[(c[q] < 1)] = frame; L.put(x[q], np.full(q.sum(), y + h), z[q], b.astype(str))
    return x, z


def sign(env, s, paper):
    """The stand's letter over its back walk: a straight board on two posts, read from the gate side and from the track."""
    ok = np.nonzero(env["many"])[0]; i = ok[len(ok) // 2]; n = env["many"][i]; d = env["d0"] + env["ends"][n] + env["back"] - 1; D = env["D"]
    p, _, nn = env["at"]((env["cuts"][i] + env["cuts"][i + 1]) / 2, d); y = (env["base"][i] + env["rise"][n]) // 2 + 6
    out = np.array([int(np.sign(nn[0])), 0]) if abs(nn[0]) > abs(nn[1]) else np.array([0, int(np.sign(nn[1]))]); c = np.rint(p).astype(int); w = text(s, 9).shape[1]; h = (w + 4) // 2
    for f, q in ((out, c + out), (-out, c)):                                      # f: where this face looks
        r = np.array([f[1], -f[0]]); o = q - r * (w // 2); write(s, o[0], y + 9, o[1], tuple(int(v) for v in r), "white_wool", paper, 9)
    r = np.array([abs(out[1]), abs(out[0])])
    for e in (-h + 1, h - 2):
        for q in (c + r * e, c + r * e + out):
            i0, j0 = q[1] - D.z0, q[0] - D.x0; lv = D.lev[i0, j0]; L.columns([q[0]], [q[1]], [lv // 2 if lv > NONE else D.top[i0, j0] + 1], [y - 1], "polished_andesite")


def canopy(env, high=16, sheet="cyan_concrete", frame="light_gray_concrete", rail="iron_bars"):
    """A shallow arched steel roof over every row, bay by bay, on posts at the aisles."""
    D, ends = env["D"], env["ends"]
    for i in range(env["nbay"]):
        n = env["many"][i]
        if not n: continue
        e = ends[n] + env["back"]; m = env["near"] & (env["bay"] == i) & (env["o"] >= -env["d0"]) & (env["o"] < e); t = (env["o"][m] + env["d0"]) / (e + env["d0"])
        y = env["base"][i] // 2 + high + np.rint(2.2 * np.sin(np.pi * np.clip(t, 0, 1))).astype(int); x, z = D.X[m], D.Z[m]
        rib = np.abs((env["ss"][m] - env["cuts"][i]) % 9 - 1) < 0.8
        L.put(x, y, z, np.where(rib, frame, sheet)); L.put(x, y - 1, z, np.where(rib | (t < 0.06) | (t > 0.95), frame, sheet))
        for a in np.arange(env["cuts"][i] + 1, env["cuts"][i + 1] - 1, 9):
            for d in (0.5, env["d0"] + e - 0.7):
                p, _, _ = env["at"](a, d); px, pz = int(round(p[0])), int(round(p[1])); i0, j0 = pz - D.z0, px - D.x0
                if D.lev[i0, j0] > NONE: L.columns([px], [pz], [D.lev[i0, j0] // 2], [env["base"][i] // 2 + high], frame)


# ------------------------------------------------------------------------------------------------ the main stand
def switchback(x, z, y, flights, wall="light_gray_concrete", glass="light_gray_stained_glass", doors=(), run=8, step="stone_brick_stairs"):
    """A stair tower: two lanes of three side by side along x, `flights` rises. Its near end is x. Doors: levels open at the near end."""
    h = y + sum(flights) + 5; L.box(x, y - 1, z, x + run + 5, h, z + 8, wall); L.box(x + 1, y, z + 1, x + run + 4, h - 1, z + 7, "air")
    for q in range(x + 3, x + run + 3, 3): L.box(q, y + 3, z, q, h - 2, z, glass); L.box(q, y + 3, z + 8, q, h - 2, z + 8, glass)
    lev = y
    for k, r in enumerate(flights):
        za = z + 1 if k % 2 == 0 else z + 5; go = 1 if k % 2 == 0 else -1; x0 = x + 3 if go > 0 else x + run + 2
        for i in range(run):
            t = lev + min(i, r); xx = x0 + go * i
            if i < r: L.box(xx, t - 1 if t > y else y - 1, za, xx, t - 1, za + 2, wall); L.box(xx, t, za, xx, t, za + 2, f"{step}[facing={'east' if go > 0 else 'west'}]")
            else: L.box(xx, lev + r - 1, za, xx, lev + r - 1, za + 2, wall)
        lev += r; e0, e1 = (x + run + 3, x + run + 4) if go > 0 else (x + 1, x + 2)
        L.box(e0, lev - 1, z + 1, e1, lev - 1, z + 7, wall); L.box(e0, lev + 4, z + 4, e0, lev + 4, z + 4, "sea_lantern")
        L.box(x + 3, lev - r, z + 4, x + run + 2, lev, z + 4, "iron_bars")
    for v in doors: L.box(x, v, z + 1 if v == y else z + 5, x, v + 3, z + 3 if v == y else z + 7, "air")

def stall(x0, x1, z, y, cloth, name, into=1):
    """A food stall whose counter looks to -z at `z`; the room runs back `7 * into`."""
    L.box(x0, y, z, x1, y + 5, z, "white_terracotta"); L.box(x0 + 1, y + 1, z, x1 - 1, y + 3, z, "air"); L.box(x0 + 1, y, z, x1 - 1, y, z, "smooth_quartz")
    for q in range(x0, x1 + 1): L.put(q, y + 4, z - 1, "white_wool" if (q - x0) // 2 % 2 else cloth); L.put(q, y + 4, z - 2, ("smooth_quartz_slab" if (q - x0) // 2 % 2 else "red_nether_brick_slab") + "[type=bottom]")
    L.box(x0 + 1, y, z + 5, x1 - 3, y, z + 5, "smoker[facing=north]"); L.put(x0 + 2, y, z + 5, "barrel[facing=up]"); L.put((x0 + x1) // 2, y + 6, z + 3, "sea_lantern")

def toilets(x0, x1, z, y):
    """Two rooms with doorways to -z, wash basins and cubicles."""
    m = (x0 + x1) // 2; L.box(x0, y, z, x1, y + 5, z, "light_gray_terracotta")
    for a, b, c in ((x0, m, "light_blue_concrete"), (m, x1, "red_terracotta")):
        L.box(a + 2, y, z, a + 4, y + 3, z, "air"); L.box(a + 6, y + 2, z, a + 7, y + 4, z, c); L.box(a, y, z, a, y + 5, z + 9, "white_terracotta")
        for q in range(a + 2, b, 3): L.box(q + 1, y, z + 7, q + 1, y + 3, z + 9, "quartz_block"); L.put(q, y, z + 9, "quartz_stairs[facing=south]")
        L.box(a + 6, y, z + 1, b - 2, y, z + 1, "smooth_quartz"); L.put((a + b) // 2, y + 6, z + 4, "sea_lantern")


def main_stand():
    xs = np.arange(9, 602); poly = stands["stand-20"]
    X, Z = S.cells(poly); zf = np.array([Z[X == x].max(initial=-60) for x in xs])
    # ---- V1: white seats in 22 lettered blocks. The back row is level; the front steps forward as the bank falls.
    D = Deck(-30, -140, 660, -20); nb = 27; cuts = np.linspace(10, 600, nb + 1).round().astype(int); front = np.zeros(D.lev.shape, bool)
    D.area(9, 601, -75, -73, 160, WALK)
    f = lambda j: 159 - int(round(1.5 * j))
    ns = [int(np.clip((np.percentile(zf[(xs >= a) & (xs <= b)], 30) + 73) // 2, 4, 17)) for a, b in zip(cuts[:-1], cuts[1:])]
    for i, (a, b) in enumerate(zip(cuts[:-1], cuts[1:])):
        for j in range(ns[i]): D.area(a, b, -72 + 2 * j, -72 + 2 * j, f(j), SEAT); D.area(a, b, -71 + 2 * j, -71 + 2 * j, f(j), FOOT)
        z = -72 + 2 * ns[i]; D.area(a, b, z, z + 1, f(ns[i] - 1), WALK); front |= (D.X >= a) & (D.X <= b) & (D.Z == z + 1)
    for i, c in enumerate(cuts):
        n = max(ns[max(i - 1, 0)], ns[min(i, nb - 1)]); a = c - (1 if i else 0)
        for j in range(n): D.area(a, a + 1, -71 + 2 * j, -71 + 2 * j, f(j), AISLE); D.area(a, a + 1, -72 + 2 * j, -72 + 2 * j, (f(j) + (f(j - 1) if j else 160)) // 2, AISLE)
        D.area(a, a + 1, -72 + 2 * n, -71 + 2 * n, f(n - 1), WALK)
    D.face[:] = 3
    # rows 18 to 22 behind the walk at the Turn 1 end
    for j in range(5): D.area(543, 580, -78 - 2 * j, -78 - 2 * j, 162 + 2 * j, FOOT); D.area(543, 580, -79 - 2 * j, -79 - 2 * j, 162 + 2 * j, SEAT)
    D.area(543, 580, -76, -76, 160, WALK); D.area(543, 580, -77, -77, 161, WALK); D.area(543, 580, -90, -88, 172, WALK)
    for a in (543, 561, 579):
        for j in range(5): D.area(a, a + 1, -78 - 2 * j, -78 - 2 * j, 162 + 2 * j, AISLE); D.area(a, a + 1, -79 - 2 * j, -79 - 2 * j, 163 + 2 * j, AISLE)
    D.ray(541.5, -89, -1, 0, 172, 30, 1.2); D.ray(602.2, -74, 1, 0, 160, 50, 1.2); D.ray(7.8, -74, -1, 0, 160, 20, 1.2)
    for c in (cuts[nb - 1], cuts[15]): D.ray(c, -36, 0, 1, f(16), 14, 1.5)
    D.build(floor=CONC, seat=WHITE, fill="light_gray_concrete", rail="iron_bars", railh=2, front=front)
    # the painted parapet along the front
    q = front & (D.lev > NONE) & D.drop; L.put(D.X[q], D.lev[q] // 2, D.Z[q], "smooth_quartz"); L.columns(D.X[q], D.Z[q], D.top[q] + 1, D.lev[q] // 2 - 1, "smooth_quartz")
    V1 = DECKS['V1'] = D
    # ---- V2 and the seats under the VIP Suite: dark chairs, four rows, a gangway, then the rest
    D = Deck(0, -150, 545, -60); D.solid[:] = False; slots = []
    for x0, x1, n in ((13, 388, 16), (412, 530, 6)):
        k = round((x1 - x0) / 24); cut = np.linspace(x0, x1 - 1, k + 1).round().astype(int)
        D.area(x0, x1, -76, -76, 170, WALK)
        for j in range(4): D.area(x0, x1, -77 - 2 * j, -77 - 2 * j, 170 + 2 * j, FOOT); D.area(x0, x1, -78 - 2 * j, -78 - 2 * j, 170 + 2 * j, SEAT)
        D.area(x0, x1, -86, -85, 178, WALK)
        for j in range(n): D.area(x0, x1, -87 - 2 * j, -87 - 2 * j, 180 + 2 * j, FOOT); D.area(x0, x1, -88 - 2 * j, -88 - 2 * j, 180 + 2 * j, SEAT)
        for i, c in enumerate(cut):
            for j in range(4): D.area(c, c + 1, -77 - 2 * j, -77 - 2 * j, 170 + 2 * j, AISLE); D.area(c, c + 1, -78 - 2 * j, -78 - 2 * j, 171 + 2 * j, AISLE)
            D.area(c, c + 1, -86, -86, 179, AISLE)
            for j in range(n): D.area(c, c + 1, -87 - 2 * j, -87 - 2 * j, 180 + 2 * j, AISLE); D.area(c, c + 1, -88 - 2 * j, -88 - 2 * j, 181 + 2 * j, AISLE)
            if i % 2 == 1 or x0 > 400: slots.append(c)
        if x0 > 400: D.area(x0, x1, -126, -99, 192, WALK)
    for c in slots:                                                                # steps cut into the front rows, up from the walk to the gangway
        for j in range(9): D.area(c - 1, c + 2, -76 - j, -76 - j, 162 + 2 * j, STEP)
        D.area(c - 2, c - 2, -84, -76, NONE, 0); D.area(c + 3, c + 3, -84, -76, NONE, 0)
    D.face[:] = 3; D.build(floor=CONC, fill="smooth_stone", chairs="polished_blackstone_stairs", rail="iron_bars", railh=2, front=D.Z > -80, depth=2)
    for c in slots:
        for j in range(9): L.box(c - 1, 80 + j, -76 - j, c + 2, 80 + j, -76 - j, "stone_brick_stairs[facing=north]"); L.box(c - 1, 80, -76 - j, c + 2, 79 + j, -76 - j, "smooth_stone") if j else None
        for a in (c - 2, c + 3):
            for j in range(9): t = 85 + max(j - 1, 0) // 2; L.box(a, 80, -76 - j, a, max(t, 81 + j) - 1, -76 - j, "smooth_stone"); L.box(a, max(t, 81 + j), -76 - j, a, max(t, 81 + j) + 1, -76 - j, "iron_bars")
    V2 = DECKS['V2 + VIP'] = D
    # front wall over the walk, gangway wall, ends, and the hall beneath
    for x0, x1, n, zb in ((13, 388, 16, -118), (412, 530, 6, -118)):
        keep = np.array([x for x in range(x0, x1 + 1) if not any(c - 2 <= x <= c + 3 for c in slots)])
        L.columns(keep, np.full(len(keep), -76), 80, 84, "smooth_stone"); pil = keep[keep % 8 == 4]; L.columns(pil, np.full(len(pil), -76), 80, 84, "light_gray_concrete")
        L.box(x0, 80, zb - 1, x1, 80, -77, "polished_andesite"); under = lambda z: 83 if z > -85 else 86 if z > -87 else min(87 + (-87 - z) // 2, 93 if n == 6 else 200)
        for z in range(zb, -76):                                                   # end walls
            for x in (x0, x1): L.box(x, 81, z, x, under(z), z, "light_gray_concrete" if z % 8 else "smooth_stone")
        L.box(x0, 81, -104, x0, 85, -98, "air"); L.box(x1, 81, -104, x1, 85, -98, "air")
        L.box(x0 + 1, 88, zb, x1 - 1, 88, -92, "smooth_stone")                     # ceiling of the hall
        for x in range(x0 + 12, x1 - 6, 12):
            for z in (-92, -104): L.box(x, 81, z, x + 1, 88, z + 1, "light_gray_concrete")
        for x in range(x0 + 6, x1 - 4, 12): L.put([x, x], 88, [-96, -101], "sea_lantern")
        L.box(x0, 81, zb - 1, x1, 105 if n == 16 else 95, zb - 1, "light_gray_concrete")          # back wall
        for x in range(x0, x1 + 1, 6): L.box(x, 88, zb - 2, x, 104 if n == 16 else 94, zb - 2, "smooth_stone"); L.box(x, 81, zb - 1, x, 88, zb - 1, "smooth_stone")
        # rooms along the back, by the bay: a way through, stalls, toilets
        k = max(round((x1 - x0) / 24), 1); cut = np.linspace(x0 + 1, x1 - 1, k + 1).round().astype(int); col = ["orange_wool", "light_blue_wool", "yellow_wool", "lime_wool", "red_wool"]
        L.box(x0 + 1, 81, -108, x1 - 1, 87, -108, "white_terracotta")
        for i, (a, b) in enumerate(zip(cut[:-1], cut[1:])):
            L.box(a, 81, zb, a, 87, -108, "white_terracotta"); L.box(b, 81, zb, b, 87, -108, "white_terracotta")
            if i % 3 == 0:
                c = (a + b) // 2 - 5; L.box(a + 1, 81, -108, b - 1, 87, -108, "white_terracotta"); L.box(c, 81, zb - 1, c + 10, 86, -108, "air"); L.box(c - 1, 81, zb, c - 1, 87, -108, "white_terracotta"); L.box(c + 11, 81, zb, c + 11, 87, -108, "white_terracotta")
                L.box(c, 88, -114, c + 10, 88, -114, "sea_lantern"); L.box(c + 13, 81, -108, c + 14, 83, -108, "smooth_quartz")
            elif i % 3 == 1:
                m = (a + b) // 2
                for q, r in ((a + 1, m), (m + 1, b - 1)): L.box(q, 81, zb - 1, r, 87, zb - 1, "white_terracotta"); stall(q, r, zb - 1, 81, col[(i * 2 + q) % 5], ""); L.box(r, 81, zb, r, 87, -108, "white_terracotta"); L.box(r - 3, 81, -108, r - 2, 84, -108, "air")
            else: toilets(a + 1, b - 1, zb - 1, 81)
        for i in range(0, k, 1):                                                   # openings from the hall to the walk, under the front rows
            c = (cut[i] + cut[i + 1]) // 2
            if any(abs(c + 0.5 - s) < 9 for s in slots): c += 0
            L.box(c - 3, 81, -92, c + 3, 83, -76, "air"); L.box(c - 3, 80, -92, c + 3, 80, -76, "polished_andesite"); [L.box(q, 81, a, q, h, b, "smooth_stone") for q in (c - 4, c + 4) for a, b, h in ((-91, -87, 86), (-86, -77, 83))]
            L.box(c - 3, 84, -76, c + 3, 84, -76, "dark_prismarine")
        # shut the hollow to each side of those openings
        for z in (-92,):
            keep = [x for x in range(x0 + 1, x1) if not any(abs(x - (cut[i] + cut[i + 1]) // 2) <= 3 for i in range(k))]; L.columns(keep, np.full(len(keep), z), 81, 88, "white_terracotta")
    # ---- the band of 35 rooms on top of V2, and the roof
    L.box(13, 105, -119, 388, 108, -119, "smooth_quartz"); L.box(13, 107, -127, 388, 108, -120, "light_gray_concrete"); L.box(14, 108, -126, 387, 108, -120, "gray_wool")
    L.box(13, 109, -119, 388, 112, -119, "light_blue_stained_glass"); L.box(13, 109, -127, 388, 112, -127, "light_gray_stained_glass"); L.box(13, 109, -127, 13, 112, -119, "smooth_quartz"); L.box(388, 109, -127, 388, 112, -119, "light_blue_stained_glass")
    L.box(14, 109, -126, 387, 112, -120, "air"); L.box(12, 113, -128, 389, 113, -118, "smooth_quartz"); L.box(14, 109, -123, 387, 112, -123, "white_terracotta")
    rooms = np.linspace(14, 387, 36).round().astype(int)
    for i, x in enumerate(rooms):
        L.box(x, 109, -122, x, 112, -119, "smooth_quartz"); L.box(x, 109, -127, x, 112, -127, "smooth_quartz")
        if i < 35: L.box(x + 4, 109, -123, x + 5, 112, -123, "air"); L.put(x + 6, 113, -121, "sea_lantern"); L.put([x + 2, x + 8], 109, -120, "polished_blackstone_stairs[facing=north]"); L.put(x + 5, 113, -125, "sea_lantern")
    for x in range(20, 388, 13): L.box(x, S.at("top", x, -126) + 1, -127, x + 1, 107, -126, "light_gray_concrete")
    x0, x1 = 12, 396
    for z in range(-128, -71):
        b = 119 if z >= -75 else 118 if z >= -90 else 117 if z >= -106 else 116
        L.box(x0, b, z, x1, 119, z, "light_gray_concrete"); L.box(x0, b, z, x1, b, z, "polished_diorite"); L.box(x0, b, z, x0, 119, z, "smooth_quartz"); L.box(x1, b, z, x1, 119, z, "smooth_quartz")
        for x in range(20, x1, 26): L.put(x, b, z, "andesite")                      # joints in the ceiling
    L.box(x0, 119, -72, x1, 119, -72, "smooth_quartz")
    for x in range(20, 388, 13):
        L.box(x, 114, -121, x + 1, 116, -120, "smooth_quartz"); L.box(x, 114, -126, x + 1, 116, -125, "smooth_quartz")
        L.box(x, 120, -121, x, 125, -121, "smooth_quartz"); beam((x, 124, -121), (x, 120, -108), "iron_bars"); beam((x, 124, -121), (x, 120, -127), "iron_bars"); L.put(x, 119, -73, "andesite")
    for x in range(26, 388, 13): L.put(x, 116 + 1, -112, "sea_lantern")
    # stair towers behind, from the ground to the rooms
    for x in (46, 176, 306, 374): L.box(x, 109, -127, x + 13, 112, -119, "air"); switchback(x, -128, 81, [8, 8, 8, 4], doors=(81, 109)); L.box(x, 80, -131, x + 13, 80, -129, "polished_andesite"); L.box(x + 14, 109, -126, x + 14, 112, -124, "air"); L.box(x - 1, 109, -123, x - 1, 112, -123, "air")
    for x in (46, 176, 306, 374):                                                       # the corridor passes in front of a tower, behind the glass
        L.box(x, 107, -119, x + 13, 108, -119, "smooth_quartz"); L.box(x, 109, -119, x + 13, 112, -119, "light_blue_stained_glass")
    # names on the back wall and the ends
    write("SUZUKA CIRCUIT", 300, 105, -128, (-1, 0), "white_wool", "dark_prismarine", 11); write("V2", 128, 105, -128, (-1, 0), "white_wool", "dark_prismarine", 9); write("V2", 368, 105, -128, (-1, 0), "white_wool", "dark_prismarine", 9)
    write("V2", 12, 96, -112, (0, 1), "white_wool", "dark_prismarine", 7)
    vip()
    return V1, V2


def vip():
    """The suite on piers over its seats: a hull with a glass front, a slatted roof edge, and stayed masts."""
    x0, x1, zf, zb = 412, 530, -82, -126
    for x in range(x0 + 4, x1, 11):                                                # piers, and a green name strip between them
        for z in (-103, -114, -124): L.box(x, S.at("top", x, z) + 1 if z < -119 else 96, z, x + 1, 103, z + 1, "smooth_stone")
    L.box(x0, 96, -119, x1, 99, -119, "dark_prismarine"); L.box(x0, 100, -119, x1, 100, -119, "smooth_quartz"); L.columns(range(x0, x1 + 1), [-126] * (x1 - x0 + 1), 96, 97, "iron_bars")
    write("VIP SUITE", 500, 99, -120, (-1, 0), "white_wool", None, 4); write("VIP SUITE", 446, 99, -118, (1, 0), "white_wool", None, 4)
    L.box(x0, 94, zb, x1, 95, -119, "smooth_stone")
    for x in range(x0 + 4, x1, 11): L.box(x, 81, -125, x + 1, 95, -124, "smooth_stone")
    bottom = lambda z: 103 - int(round(4 * math.sin(math.pi * min((zf - z) / 30, 1)) ** 0.7)) if z > -112 else 103 - int(z > -114) * 0
    for z in range(zb, zf + 1):
        b = bottom(z); L.box(x0, b, z, x1, 103, z, "smooth_stone"); L.box(x0, 104, z, x1, 122, z, "air"); L.box(x0, 105, z, x1, 105, z, "light_gray_wool"); L.box(x0, 104, z, x1, 104, z, "smooth_stone")
        for x in (x0, x1):                                                         # sides: metal, with the rounded window toward the track
            L.box(x, 104, z, x, 123, z, "smooth_stone")
            for y in range(105, 122):
                if ((zf - z) / 24) ** 2 + ((y - 122) / 18) ** 2 < 1: L.put(x, y, z, "light_blue_stained_glass" if y not in (113, 114) and (zf - z) % 6 else "smooth_quartz")
    L.box(x0, 104, zb, x1, 123, zb, "smooth_stone"); L.box(x0 + 2, 108, zb, x1 - 2, 111, zb, "light_gray_stained_glass"); L.box(x0 + 2, 117, zb, x1 - 2, 120, zb, "light_gray_stained_glass")
    # glass front, three metres to a pane, with a band at the upper floor
    L.box(x0, 104, zf, x1, 122, zf, "light_blue_stained_glass"); L.box(x0, 113, zf, x1, 114, zf, "cyan_stained_glass"); L.box(x0, 103, zf, x1, 104, zf, "smooth_quartz")
    for x in range(x0, x1 + 1, 6): L.box(x, 104, zf, x, 122, zf, "smooth_quartz")
    # inside: the lower lounge steps down to the glass; an upper floor holds back from it
    for i in range(4): L.box(x0 + 1, 106, -96 - 4 * i - 0, x1 - 1, 106 + i, -96 - 4 * i - 3 if i < 3 else zb + 1, "smooth_quartz"); L.box(x0 + 3, 107 + i, -96 - 4 * i - 2, x1 - 3, 107 + i, -96 - 4 * i - 2, "gray_wool") if i < 3 else None
    for i in range(4):
        for x in range(x0 + 14, x1, 26): L.box(x, 106 + i, -95 - 4 * i, x + 2, 106 + i, -95 - 4 * i, "smooth_quartz_stairs[facing=north]") if i else None
    L.box(x0 + 1, 115, zb + 1, x1 - 1, 116, -98, "smooth_quartz"); L.box(x0 + 1, 116, zb + 1, x1 - 1, 116, -99, "light_gray_wool"); L.box(x0 + 1, 117, -98, x1 - 1, 118, -98, "iron_bars")
    for x in range(x0 + 8, x1 - 4, 10): L.put([x, x], [115, 115], [-104, -112], "sea_lantern"); L.put([x, x, x], 123, [-90, -102, -114], "sea_lantern"); L.box(x, 117, -101, x + 2, 117, -101, "gray_wool"); L.box(x, 117, -108, x + 3, 117, -107, "pale_oak_planks")
    # roof: solid over the room, slats over the front
    for z in range(-128, -69):
        y = 126 if z >= -84 else 125 if z >= -104 else 124
        if z < -83: L.box(x0 - 1, y - 1, z, x1 + 1, y, z, "light_gray_concrete"); L.box(x0 - 1, y - 1, z, x1 + 1, y - 1, z, "polished_diorite")
        else:
            for x in range(x0 - 1, x1 + 2, 3): L.put(x, y, z, "smooth_quartz")
            L.put([x0 - 1, x0, x1, x1 + 1], y, z, "smooth_quartz")
    L.box(x0 - 1, 126, -70, x1 + 1, 126, -69, "smooth_quartz"); L.box(x0 - 1, 126, -78, x1 + 1, 126, -78, "smooth_quartz"); L.box(x0, 122, zf, x1, 125, zf, "smooth_quartz"); L.box(x0, 123, -104, x0, 124, zf, "light_gray_concrete"); L.box(x1, 123, -104, x1, 124, zf, "light_gray_concrete")
    L.box(x0, 126, -86, x1, 126, -84, "light_gray_concrete")
    for x in (420, 445, 470, 495, 520):
        for d in (0, 3): L.box(x + d, 125, -114, x + d, 134, -114, "gray_concrete"); L.put(x + d, 135, -114, "smooth_quartz"); beam((x + d, 134, -114), (x + d, 127, -88), "iron_bars"); L.put(x + d, 126, -88, "light_gray_concrete"); beam((x + d, 134, -114), (x + d, 125, -126), "iron_bars")
        L.box(x, 131, -114, x + 3, 131, -114, "gray_concrete")
    # stair tower inside the back, from the ground to every floor
    x = 456; switchback(x, -128, 81, [8, 7, 8, 6, 8], doors=(81,))
    L.box(x, 96, -123, x, 99, -121, "air")                                         # out to the concourse under the hull (level 96)
    L.box(x, 110, -123, x, 113, -121, "air")                                       # the lounge (level 110)
    L.box(x + 13, 118, -127, x + 13, 121, -125, "air"); L.box(x + 14, 117, -127 + 1, x + 15, 117, -124, "smooth_quartz")   # the upper floor (level 118, one step down)


# ------------------------------------------------------------------------------------------------ all the others
RAIL = "warped_fence"                                                               # the circuit's blue-green railings
TERR = dict(floor=GREY, fill="light_gray_concrete", rail=RAIL)
STEEL = dict(under="hollow", floor=ALU, seat=ALU, aisle=GREY, fill="smooth_stone", rail="iron_bars", post="iron_bars", grid=(8, 6), depth=1)
EARTH = dict(floor=TURF, aisle=WOOD, fill="moss_block", rail=RAIL, even=True)

def lane(l0, l1, a, b, n=12):
    """The ground between two distances left of the road."""
    l = np.linspace(l0, l1, n); a, b = (np.interp(l, np.linspace(l0, l1, len(np.atleast_1d(v))), np.atleast_1d(v)) for v in (a, b))
    p, q = np.c_[S.on_lap(l, a)], np.c_[S.on_lap(l, b)]; return Polygon(np.vstack([p, q[::-1]])), LineString(p)

def curve(which):
    """The stands of the S curves."""
    if "D5" in which: stand("D5", stands["stand-29"], 16, 1.35, pitch=30, seat=CREAM, letters="D5", d0=2, **TERR)
    if "D" in which: stand("D", stands["stand-28"], 22, 1.35, pitch=30, gangs=(11,), seat=CREAM, letters="D", d0=2, **TERR)
    if "E" in which: stand("E", stands["stand-27"], 22, 1.5, pitch=30, gangs=(11,), seat=CREAM, letters="E", d0=2, **TERR)

def b_building():
    whole = stands["stand-23"]; b3 = whole.intersection(sbox(1500, 0, 1800, 163)); b12 = whole.intersection(sbox(1500, 163, 1800, 500))
    big = lambda g: max(g.geoms, key=lambda q: q.area) if hasattr(g, "geoms") else g
    frame = dict(under="hollow", floor=GREY, fill="polished_andesite", rail=RAIL, post="dark_prismarine", depth=2, thick=2, grid=(18, 9))
    stand("B1", stands["stand-22"], 9, 1.9, pitch=26, seat=GREEN, letters=None, d0=2, fit=75, **TERR)
    stand("B2-3", big(b3), 16, 1.9, pitch=26, seat=GREEN, letters="B2", fit=100, lift=7, over=2, flat=True, **frame)
    e = stand("B2", big(b12), 20, 1.9, pitch=30, seat=SEA, fit=100, raise_to=58, over=6, flat=True, letters=None, board=False, **frame)
    n = e["many"].max(); d = e["d0"] + e["ends"][n] + e["back"] - 1; y = (e["base"][0] + e["rise"][n]) // 2
    a, b = e["cuts"][np.nonzero(e["many"])[0][0]], e["cuts"][np.nonzero(e["many"])[0][-1] + 1]
    good = [t for t in np.arange(a, b) if e["at"](t, d)[0][1] > 172 and e["near"][int(round(e["at"](t, d - 2)[0][1])) - e["D"].z0, int(round(e["at"](t, d - 2)[0][0])) - e["D"].x0]]; ta, tb = good[0], good[-1]
    W, G = "white_wool", "dark_prismarine"
    # five boards a row, not seven, so that each name is whole at this scale
    top = [("MITSUBA", "blue_wool", W), ("TOENEC", "blue_wool", W), ("KOCHIRA", W, "blue_wool"), ("STANLEY", "red_wool", W), ("SANKEI", "light_blue_wool", W)]
    low = [("YACHIYO", "red_wool", W), ("YAMADA", "red_wool", W), ("H-ONE", "blue_wool", W), ("HONDA", "red_wool", W), ("HONDA", "red_wool", W)]
    panel(e, d, y + 5, top, 9, True, ta, tb); panel(e, -3, e["base"][0] // 2 - 7, low, 8, True, ta, tb)
    for i, s in enumerate(np.linspace(ta + 2, tb - 2, 15)):                          # what carries the boards
        p, _, _ = e["at"](s, d + 0.4); a0, b0 = round(p[0]), round(p[1]); L.box(a0, S.at("top", a0, b0) + 1, b0, a0, y + 5, b0, G); L.box(a0 + 1, S.at("top", a0 + 1, b0) + 1, b0, a0 + 1, y + 5, b0, G)
    sgn = panel(e, d + 1, y + 5, [("B2", W, G), ("SUZUKA", W, G), ("CIRCUIT", W, G), ("B2", W, G)], 9, False, ta, tb)
    for i, (sx, kind) in enumerate(((40, "food"), (75, "wc"), (110, "food"), (145, "food"), (180, "wc"))):
        p, _, nn = e["at"](sx, 15); hut(p, nn, kind, ("orange_wool", "lime_wool", "red_wool", "light_blue_wool", "yellow_wool")[i])
    return e

def hut(p, out, kind, cloth):
    """A small food stall or toilet block, open toward `out` (the nearest straight direction)."""
    f = np.array([np.sign(out[0]), 0]) if abs(out[0]) > abs(out[1]) else np.array([0, np.sign(out[1])]); f = f.astype(int); u = np.array([-f[1], f[0]]); c = np.rint(p).astype(int)
    w = lambda a, b: (c[0] + a * u[0] + b * f[0], c[1] + a * u[1] + b * f[1]); cells = [w(a, b) for a in range(-6, 7) for b in range(-3, 4)]; g = [int(S.at("top", *q)) for q in cells]; y = max(g) + 1
    def bx(a0, y0, b0, a1, y1, b1, block): q, t = w(a0, b0), w(a1, b1); L.box(q[0], y0, q[1], t[0], y1, t[1], block)
    for q, t in zip(cells, g): L.columns([q[0]], [q[1]], [t + 1], [y - 1], "smooth_stone"); L.put(q[0], y - 1, q[1], "smooth_stone")
    way = {(1, 0): "east", (-1, 0): "west", (0, 1): "south", (0, -1): "north"}[tuple(int(v) for v in f)]
    bx(-6, y, -3, 6, y + 5, 3, "white_terracotta" if kind == "food" else "light_gray_concrete"); bx(-5, y, -2, 5, y + 4, 2, "air"); bx(-6, y + 5, -3, 6, y + 5, 3, "smooth_stone"); L.put(*(lambda q: (q[0], y + 4, q[1]))(w(0, 0)), "sea_lantern")
    if kind == "food":
        bx(-5, y + 1, 3, 5, y + 3, 3, "air"); bx(-5, y, 3, 5, y, 3, "smooth_quartz"); bx(-5, y, -2, -1, y, -2, f"smoker[facing={way}]"); bx(1, y, -2, 2, y, -2, "barrel[facing=up]"); bx(-6, y, 0, -6, y + 3, 1, "air")
        for a in range(-6, 7): bx(a, y + 4, 4, a, y + 4, 4, cloth if a % 4 < 2 else "white_wool")
    else:
        bx(0, y, -3, 0, y + 4, 3, "white_terracotta")
        for a, col in ((-4, "light_blue_concrete"), (3, "red_terracotta")): bx(a, y, 3, a + 1, y + 3, 3, "air"); bx(a - 1, y + 1, 3, a - 1, y + 3, 3, col); bx(a, y, -2, a, y, -2, f"quartz_stairs[facing={ {'east': 'west', 'west': 'east', 'north': 'south', 'south': 'north'}[way]}]"); bx(a - 1, y, -2, a - 1, y + 2, -1, "quartz_block")

def others():
    Q = dict(floor=CONC, chairs="polished_diorite_stairs", seat=ALU, fill="light_gray_concrete", rail="iron_bars", even=True)
    for i, k in enumerate(("stand-3", "stand-1", "stand-2")): stand(f"Q2-{i + 1}", stands[k], 12, 2, pitch=26, gangs=(5,), d0=2, fit=100, lift=2, flat=True, letters="Q2", over=4, **Q)
    stand("Q1", stands["stand-5"], 11, 1.5, pitch=26, seat=WHITE, letters="Q1", **{**TERR, "floor": ASPH})
    stand("R", stands["stand-4"], 16, 1.5, pitch=26, gangs=(8,), seat=TAN, aisle=PALE, letters="R", **TERR)
    stand("S", stands["stand-6"], 12, 1.5, pitch=26, seat=CREAM, letters="S", **{**TERR, "floor": CONC, "rail": "iron_bars"})
    stand("A1", stands["stand-21"], 12, 1.35, pitch=38, seat=MINT, letters="A1", **{**TERR, "floor": ASPH, "rail": "iron_bars"})
    stand("C", stands["stand-24"], 30, 1.5, pitch=37, gangs=(8, 16), seat=GREEN, letters="C", **TERR)
    b_building()
    # west side: benches of aluminium on concrete, and the race weekend's steel stands beside them
    for n, k in (("G", "stand-14"), ("G-130R", "stand-16")): stand(n, stands[k], 12, 1.5, pitch=28, seat=ALU, letters="G", back=3, fit=70, **{**TERR, "floor": GREY})
    for n, k in (("G-3", "stand-15"), ("G-2", "stand-17")): stand(n, stands[k], 10, 2, pitch=27, letters="G", fit=100, lift=1, roof=dict(high=16), **STEEL)
    stand("I-2", stands["stand-12"], 10, 2, pitch=27, letters="I", fit=100, lift=1, **STEEL)
    stand("M", stands["stand-10"], 8, 2, pitch=26, letters="M", fit=100, lift=1, **{**STEEL, "seat": OAK})
    o = stands["stand-25"]; a = np.array([-1186, 1612]); r = LineString([a + np.array([-140, -230]), a + np.array([140, 230])]).buffer(5, cap_style=2)
    for i, g in enumerate(sorted(o.difference(r).geoms, key=lambda g: g.centroid.x)):
        if g.area > 500: stand(f"O-{i + 1}", g, 12, 2, pitch=27, letters="O", fit=100, lift=5, **{**STEEL, "seat": OAK})
    # earth banks: benches on grass, and steps held by logs
    stand("I", stands["stand-19"], 8, 2, pitch=34, tread=2, seat=PALE, letters="I", fit=55, **EARTH)
    stand("J", stands["stand-11"], 10, 2, pitch=34, tread=3, seat=OAK, letters="I", fit=50, **EARTH)
    stand("H", stands["stand-13"], 12, 2, pitch=40, tread=3, seat=LOG, letters="H", fit=62, d0=4, **EARTH)
    stand("L", stands["stand-18"], 10, 1.5, pitch=36, tread=3, seat=TAN, letters="L", fit=50, d0=6, **EARTH)
    stand("N", stands["stand-9"], 8, 1.6, pitch=30, tread=3, seat=OAK, letters="N", fit=50, **EARTH)
    stand("P", stands["stand-26"], 12, 1.4, pitch=36, tread=2, seat=PALE, letters="P", fit=55, **EARTH)
    # put up for the Grand Prix where the ground is clear
    g, ln = lane(500, 545, 29.5, 42); stand("A2-roof", g, 12, 2, pitch=27, line=ln, letters="A2", fit=100, lift=5, roof=dict(high=18), **STEEL)
    g, ln = lane(612, 674, [30, 32], [45, 47]); stand("A2", g, 15, 2, pitch=27, line=ln, letters="A2", fit=100, lift=8, **STEEL)
    g, ln = lane(1824, 1856, 57, 74); stand("E-temp", g, 18, 2, pitch=24, line=ln, letters="E", fit=100, lift=4, **STEEL)
    granview()

def granview():
    """GRAN VIEW: a white roofed terrace box behind the south end of stand R."""
    g, _ = lane(5664, 5681, 61, 71); x, z = S.cells(g); gr = S.at("top", x, z); y = int(gr.max()); L.columns(x, z, gr + 1, np.full(len(x), y - 1), "smooth_stone")
    key = set(zip(x.tolist(), z.tolist())); rim = np.array([any((a + dx, b + dz) not in key for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1))) for a, b in zip(x.tolist(), z.tolist())])
    lat = np.abs(S.at("lat", x, z)); L.columns(x, z, y + 1, y + 9, "air"); L.put(x, y, z, "pale_oak_planks"); L.columns(x, z, y + 9, y + 10, "smooth_quartz")
    front = rim & (lat < np.percentile(lat, 35)); L.columns(x[front], z[front], y + 1, y + 1, "light_blue_terracotta"); L.columns(x[front], z[front], y + 2, y + 2, "iron_bars")
    post = rim & ((x + z) % 7 == 0); L.columns(x[post], z[post], y + 1, y + 8, "smooth_quartz")
    for a, b in zip(x[~rim].tolist(), z[~rim].tolist()):                           # sofas and tables in two loose rows
        if a % 6 == 0 and b % 5 == 0: L.put(a, y + 1, b, "gray_wool"); L.put(a + 1, y + 1, b, "pale_oak_slab[type=top]") if (a + 1, b) in key else None


def check():
    """Can a player climb to every row from the ground outside, with a hop and without; does anything float; can the rows see the road?"""
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import breadth_first_order
    bx, by, bz, bb, names = L.cells(); H = []
    for n in names:                                                              # height of what a block lets you stand on; 9: nothing there
        q = n.split("[")[0]; H.append(9 if n == "air" else 0.5 if q.endswith("_slab") else -0.5 if q.endswith("_stairs") else 1.5 if q.endswith(("_fence", "_wall")) or q == "iron_bars" else 1)
    H = np.array(H); line = S.line; bad = []
    for name, D in DECKS.items():
        h0, w0 = D.lev.shape; a = (bx >= D.x0) & (bx < D.x0 + w0) & (bz >= D.z0) & (bz < D.z0 + h0); y0 = int(D.top.min()) - 6; ny = max(int(by[a].max(initial=y0)), int(D.top.max())) - y0 + 8
        V = np.full((h0, w0, ny), 9.0, "f4"); yy = np.arange(ny) + y0; V[yy[None, None] <= D.top[..., None]] = 1; ok = a & (by >= y0); V[bz[ok] - D.z0, bx[ok] - D.x0, by[ok] - y0] = H[bb[ok]]
        lab, k = nd.label(V != 9); base = np.unique(lab[:, :, 0]); size = np.bincount(lab.ravel()); loose = [i for i in range(1, k + 1) if i not in base]
        full = V != 9; clear = ~full; two = np.zeros_like(full); two[..., :-2] = full[..., :-2] & clear[..., 1:-1] & clear[..., 2:]
        i, j, k2 = np.nonzero(two); t = np.abs(V[i, j, k2]); st = V[i, j, k2] == -0.5; lev = k2 + np.where(st, 0.5, t); top = k2 + np.where(st, 1.0, t)
        node = np.full(V.shape, -1); node[i, j, k2] = np.arange(len(i)); res = {}
        for hop in (1.0, 0.5):
            R, C = [], []
            for di, dj in ((0, 1), (1, 0), (0, -1), (-1, 0)):
                for dk in range(-3, 2):
                    q, r, c = i + di, j + dj, k2 + dk; g = (q >= 0) & (q < h0) & (r >= 0) & (r < w0) & (c >= 0) & (c < ny); m = np.full(len(i), -1); m[g] = node[q[g], r[g], c[g]]
                    e = np.nonzero(m >= 0)[0]; e = e[(lev[m[e]] - top[e] <= hop) & (lev[m[e]] - top[e] >= -3)]; R.append(e); C.append(m[e])
            n = len(i); out = np.nonzero((D.lev[i, j] == NONE) & (k2 + y0 == D.top[i, j]))[0]; edge = np.nonzero((i < 3) | (j < 3) | (i > h0 - 4) | (j > w0 - 4))[0]; src = np.intersect1d(out, edge)
            R, C = np.concatenate(R + [np.full(len(src), n)]), np.concatenate(C + [src]); order = breadth_first_order(coo_matrix((np.ones(len(R), "u1"), (R, C)), (n + 1, n + 1)).tocsr(), n, return_predecessors=False)
            hit = np.zeros(n + 1, bool); hit[order] = True; got = np.full((h0, w0, ny), False); got[i, j, k2] = hit[:n]
            on = (D.lev > NONE) & (D.kind != SEAT); f = np.zeros(on.shape, bool)
            for d in (-1, 0, 1): c = np.clip((D.lev - 1) // 2 - y0 + d, 0, ny - 1); f |= np.take_along_axis(got, c[..., None], 2)[..., 0]
            rows = on & ((D.kind == FOOT) | (D.kind == AISLE)); res[hop] = 100 * (f & rows).sum() / max(rows.sum(), 1); rows &= ~D.drop; res[hop] = 100 * (f & rows).sum() / max(rows.sum(), 1); miss = rows & ~f
            if name == "V2 + VIP" and hop == 1.0:                                 # the rooms: can each be walked into?
                for what, (x, y, z) in dict(hall=(100, 81, -99), room=(100, 109, -121), corridor=(100, 109, -125), room_far=(380, 109, -121), concourse=(480, 96, -108), lounge=(440, 110, -115), lounge_front=(440, 105, -86), upper=(440, 117, -110), vip_hall=(480, 81, -99)).items():
                    c = got[z - D.z0 - 1:z - D.z0 + 2, x - D.x0 - 1:x - D.x0 + 2, y - 3 - y0:y + 2 - y0].any(); print("   ", what, "open" if c else "SHUT")
            if hop == 1.0: lost = [(int(D.X[miss][q]), int(D.Z[miss][q])) for q in np.linspace(0, miss.sum() - 1, 3).astype(int)] if miss.any() else ""
        fl = [(int(size[q]), tuple(int(v) for v in (np.argwhere(lab == q)[0] + (D.z0, D.x0, y0))[[1, 2, 0]])) for q in sorted(loose, key=lambda q: -size[q])[:3]]
        # sight: from a seat's eye 1.2 m over the row to the near half of the road, against the ground and the stand's own blocks
        r = np.argwhere(D.kind == SEAT); rs = np.random.default_rng(1).choice(len(r), min(300, len(r)), replace=False); see = 0
        P = np.c_[D.X[tuple(r[rs].T)], D.lev[tuple(r[rs].T)] / 2 + 2.6, D.Z[tuple(r[rs].T)]].astype(float)
        for p in P:
            _, q0 = TREE.query(p[[0, 2]]); clear = False
            for far in (0, 100, -100, 200, -200):                                  # the nearest road, or some 25 or 50 m either way
              q = (q0 + far) % len(line["x"]); to = np.array([line["x"][q], line["y"][q] + 2, line["z"][q]]); u = np.linspace(0, 1, 200)[4:-2, None]; c = np.rint(p + (to - p) * u).astype(int); g = S.at("top", c[:, 0], c[:, 2]) >= c[:, 1]
              ins = (c[:, 0] >= D.x0) & (c[:, 0] < D.x0 + w0) & (c[:, 2] >= D.z0) & (c[:, 2] < D.z0 + h0) & (c[:, 1] >= y0) & (c[:, 1] < y0 + ny); v = np.full(len(c), 9.0); v[ins] = V[c[ins, 2] - D.z0, c[ins, 0] - D.x0, c[ins, 1] - y0]
              clear |= not (g.any() or np.isin(v, (1.0,)).any())
            see += clear
        print(f"{name:9s} reached {res[1.0]:5.1f}% (no hop {res[0.5]:5.1f}%) floating {len(loose)} {fl if loose else ''} sees the road {100 * see // len(P)}% {lost}")


def main(only=None):
    main_stand(); curve("D5 D E".split()); others()
    for n, i in INFO.items(): print(f"{n:9s} rows {i['rows']:2d} bays {i['bays']:2d} length {i['length']:3d} level {i['base'][0]:.1f}..{i['base'][1]:.1f} exits {[(w, int(s)) for w, s in i['exits']]}")
    L.save()

if __name__ == "__main__":
    main()
    if "--check" in sys.argv: check()
