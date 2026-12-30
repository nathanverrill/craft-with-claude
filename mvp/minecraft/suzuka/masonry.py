"""One mapped outline to one building: walls with doors and windows laid out along each straight run, floors, stairs, a roof."""
import os
import numpy as np
from scipy import ndimage as nd
from shapely import affinity
from shapely.geometry import Polygon
from town import *

G = np.load(os.path.join(DATA, "town_ground.npy")).astype("int32")      # the ground as roads.py leaves it: run that first
TAKEN = np.load(os.path.join(DATA, "town_taken.npy")); STREETS = np.load(os.path.join(DATA, "town_streets.npy"))
L = TownLayer("buildings", "erbkamm")
FOOT = np.zeros((D, W), "int32")                                         # which building stands on a column
NOBUILD = np.isin(OWNER, (OWN["track"], OWN["pit"], OWN["stand"], OWN["water"])) | np.load(os.path.join(DATA, "town_under.npy"))
to_street = nd.distance_transform_edt(STREETS == 0); to_road = nd.distance_transform_edt(STREETS != 2)
DOORS, LEFT_OUT, BUILT, GUESS = [], [], [], []
HIRA = "/System/Library/Fonts/ヒラギノ角ゴシック W6.ttc"
CARD = np.array([[0, 1, 0], [1, 1, 1], [0, 1, 0]], bool); ALL8 = np.ones((3, 3), bool)
TRIM_OF = dict(smooth_quartz="smooth_quartz_slab")


F7 = {c: bytes.fromhex(h) for c, h in dict(A="7E1111117E", B="7F49494936", C="3E41414122", D="7F4141221C", E="7F49494941", F="7F09090901", G="3E4149497A", H="7F0808087F", I="417F41", J="2040413F01", K="7F08142241", L="7F40404040", M="7F020C027F", N="7F0408107F", O="3E4141413E",
      P="7F09090906", Q="3E4151215E", R="7F09192946", S="4649494931", T="01017F0101", U="3F4040403F", V="1F2040201F", W="3F4038403F", X="6314081463", Y="0708700807", Z="6151494543").items()}
F7 |= {c: bytes.fromhex(h) for c, h in {"0": "3E5149453E", "1": "427F40", "2": "4261514946", "3": "2141454B31", "4": "1814127F10", "5": "2745454539", "6": "3C4A494930", "7": "0171090503", "8": "3649494936", "9": "064949291E", "&": "3649552250", "'": "0503", "-": "080808", "?": "0201510906", " ": "000000", ".": "6060"}.items()}
F5 = dict(A="25755", B="65656", C="34443", D="65556", E="74647", F="74644", G="34553", H="55755", I="72227", J="11152", K="55655", L="44447", M="57755", N="65555", O="75557", P="65644", Q="25563", R="65655", S="34216", T="72222", U="55557", V="55552", W="55775", X="55255", Y="55222", Z="71247")
F5 |= {" ": "00000", "&": "25253", "'": "22000", "-": "00700", "1": "26227", "2": "61247"}


def lettering(s, h):
    """Words as a pattern of blocks: a 5 x 7 letter (3 x 5 when small, doubled when large); Japanese from the system's own face."""
    if any(ord(c) > 0x2000 for c in s): return text(s, max(h, 12), HIRA, 0)
    s = s.upper(); cols = []
    if h < 7:
        for c in s: cols += [[int(F5[c][r]) >> (2 - q) & 1 for r in range(5)] for q in range(3)] + [[0] * 5]
    else:
        for c in s: cols += [[v >> r & 1 for r in range(7)] for v in F7[c]] + [[0] * 7]
    t = np.array(cols[:-1], bool).T; return np.kron(t, np.ones((h // 7, h // 7), bool)) if h >= 14 else t


class House:
    """An outline standing on its ground, with every wall cell knowing which straight run it is in and how far along."""

    def __init__(self, g, key, height, square=True, floor=None, front=None, keep=()):
        self.key, self.r = key, rng(key, "look")
        g = g.simplify(1.3)
        if g.geom_type != "Polygon": g = max(g.geoms, key=lambda q: q.area)
        c = np.array(g.exterior.coords); e = np.diff(c, axis=0); ln = np.hypot(*e.T); a = np.degrees(np.arctan2(e[:, 1], e[:, 0]))
        w = (np.exp(1j * np.radians(a * 4)) * ln).sum(); th = np.degrees(np.angle(w)) / 4                 # the outline's own right angle
        if square and abs(th) < 4: g = affinity.rotate(g, -th, origin="centroid"); g = Polygon(np.rint(np.array(g.exterior.coords)))if len(g.exterior.coords) < 14 else g; th = 0
        self.g, self.th = g, th
        if g.exterior.is_ccw is False: self.g = g = Polygon(list(g.exterior.coords)[::-1])
        b = g.bounds; P = 7; self.x0, self.z0 = int(np.floor(b[0])) - P, int(np.floor(b[1])) - P; w, d = int(np.ceil(b[2])) + P - self.x0, int(np.ceil(b[3])) + P - self.z0
        M = np.zeros((d, w), bool); x, z = cells(g); M[z - self.z0, x - self.x0] = True
        sl = self.sl = np.s_[self.z0 - Z0:self.z0 - Z0 + d, self.x0 - X0:self.x0 - X0 + w]
        no = NOBUILD[sl] | (FOOT[sl] > 0)
        full = M.sum(); M &= ~no; M = nd.binary_opening(M, CARD) & M
        lab, n = nd.label(M)
        if n > 1: M = lab == 1 + np.argmax(np.bincount(lab.ravel())[1:])
        self.M, self.share = M, M.sum() / max(full, 1); self.zz, self.xx = np.mgrid[self.z0:self.z0 + d, self.x0:self.x0 + w]
        self.gr = G[sl]
        if M.sum() < 9: return
        c = np.array(g.exterior.coords); self.a, self.b = c[:-1], c[1:]; e = self.b - self.a; self.len = np.hypot(*e.T); self.t = e / self.len[:, None]
        self.n = np.c_[self.t[:, 1], -self.t[:, 0]]                                                        # outwards, for this winding
        mid = (self.a + self.b) / 2
        if not np.mean([not g.contains(__import__("shapely").Point(*(m + 1.0 * q))) for m, q, l in zip(mid, self.n, self.len) if l > 4] or [1]) > .5: self.n = -self.n
        px, pz = self.xx + .5, self.zz + .5
        dist = np.full((d, w), 1e9); self.k = np.zeros((d, w), int); self.s = np.zeros((d, w))
        for i in range(len(self.a)):
            u = (px - self.a[i, 0]) * self.t[i, 0] + (pz - self.a[i, 1]) * self.t[i, 1]; v = np.abs((px - self.a[i, 0]) * self.n[i, 0] + (pz - self.a[i, 1]) * self.n[i, 1])
            q = np.hypot(v, np.maximum(np.maximum(-u, u - self.len[i]), 0)); m = q < dist - 1e-6; dist[m], self.k[m], self.s[m] = q[m], i, u[m]
        self.dist = dist
        # a curved front is many short edges: those that hardly turn are counted as one run
        N = len(self.a); turn = [np.degrees(np.arccos(np.clip(self.t[i] @ self.t[i - 1], -1, 1))) for i in range(N)]; st = [i for i in range(N) if turn[i] > 24] or [0]
        run, off = np.zeros(N, int), np.zeros(N); lens = []
        for q, i in enumerate(st):
            o, j = 0.0, i
            while True:
                run[j], off[j] = q, o; o += self.len[j]; j = (j + 1) % N
                if j in st: break
            lens.append(o)
        self.edge, self.run, self.off, self.elen = self.k, run, off, self.len
        self.s = self.s + off[self.k]; self.k = run[self.k]; self.len = np.array(lens)
        # own axes: u along the longer side, v across it
        r = np.radians(th); U = (px - g.centroid.x) * np.cos(r) + (pz - g.centroid.y) * np.sin(r); V = -(px - g.centroid.x) * np.sin(r) + (pz - g.centroid.y) * np.cos(r)
        if np.ptp(U[M]) < np.ptp(V[M]): U, V = V, U
        self.U, self.V = U - (U[M].min() + U[M].max()) / 2, V - (V[M].min() + V[M].max()) / 2; self.hu, self.hv = np.ptp(U[M]) / 2 + .5, np.ptp(V[M]) / 2 + .5
        self.wall = M & ~nd.binary_erosion(M, ALL8); self.inner = M & ~nd.binary_erosion(M, ALL8, 2) & ~self.wall
        self.thick = M.sum() > 260; self.shell = self.wall | (self.inner if self.thick else False)
        self.ring = nd.binary_dilation(M, CARD) & ~M & ~no
        self.no = no; self.H = height
        self._door(floor, front)

    def pt(self, k, s, out=0.0):
        """The point `s` along run k, `out` blocks in front of the wall, and the way the wall faces there."""
        e = [i for i in range(len(self.run)) if self.run[i] == k and self.off[i] <= s + 1e-6]; i = max(e, key=lambda i: self.off[i]) if e else int(np.nonzero(self.run == k)[0][0])
        return self.a[i] + self.t[i] * (s - self.off[i]) + self.n[i] * out, self.n[i], self.t[i]

    def _door(self, floor, front):
        gr, M = self.gr, self.M; med = np.median(gr[M]); best = None
        order = np.argsort(-self.len)
        for i in order:
            if self.len[i] < min(7, self.len.max()): continue
            for s in np.arange(min(4, self.len[i] / 2), self.len[i] - min(3, self.len[i] / 2 - .1), 2):
                p = self.pt(i, s, 3.5)[0]; x, z = int(np.floor(p[0])), int(np.floor(p[1])); a, b = z - Z0, x - X0
                j, q = z - self.z0, x - self.x0
                if not (0 <= j < M.shape[0] and 0 <= q < M.shape[1]) or self.no[j, q] or FOOT[a, b] or NOBUILD[a - 2:a + 3, b - 2:b + 3].any() or M[j, q]: continue
                y = G[a, b]; e = abs(s - self.len[i] / 2) / self.len[i]
                c = abs(y - med) * 1.6 + min(to_street[a, b], 80) * .10 + min(to_road[a, b], 160) * .03 + e * 3 - 3 * self.len[i] / self.len.max() + (0 if front is None or i == front else 50)
                if best is None or c < best[0]: best = (c, i, s, int(y))
        if best is None: best = (0, int(order[0]), self.len[order[0]] / 2, int(med)); self.blocked = True
        else: self.blocked = False
        _, self.fk, self.fs, y = best; self.F = y if floor is None else floor

    def at(self, m, y, block):
        """A block (or an array of names on this building's own map) at every cell of a mask, at one height or a map of heights."""
        i, j = np.nonzero(m)
        if not len(i): return
        yy = y[i, j] if isinstance(y, np.ndarray) else y; L.put(self.xx[i, j], yy, self.zz[i, j], block if isinstance(block, str) else block[i, j])

    def up(self, m, y0, y1, block):
        i, j = np.nonzero(m)
        if not len(i): return
        g = lambda y: y[i, j] if isinstance(y, np.ndarray) else np.full(len(i), y); L.columns(self.xx[i, j], self.zz[i, j], g(y0), g(y1), block if isinstance(block, str) else block[i, j])

    def claim(self):
        FOOT[self.sl][self.M] = self.key if isinstance(self.key, int) else 1

    def base(self, wall, plinth, floor):
        """The plinth down into the ground, the ground floor, and the room cleared of any earth."""
        F, gr = self.F, self.gr; low = nd.minimum_filter(gr, 3)
        self.up(self.shell, np.minimum(low, F) - 2, F, plinth); self.at(self.M & ~self.shell, F, floor)
        self.up(self.M, F + 1, np.maximum(gr, F) + 1, "air")
        self.up(self.M & (gr < F) & ~self.shell, np.maximum(gr + 1, F - 1), F - 1, "dirt")

    def bays(self, y0, y1, width, gap, glass, sill=None, frame=None, edge=3, only=None, head=None, minlen=7):
        """Windows from y0 to y1, the same distance apart on each straight run and centred on it; set back where the wall is thick."""
        p = width + gap; L_ = self.len[self.k]; n = np.floor((L_ - 2 * edge + gap) / p); s0 = (L_ - (n * p - gap)) / 2
        u = self.s - s0; m = self.shell & (n >= 1) & (u >= 0) & (u < n * p - gap) & (u % p < width) & (L_ >= minlen) & (self.dist < (2.9 if self.thick else 1.9))
        if only is not None: m &= only(self.k)
        if y1 < y0: return m
        fr = m & ((u % p < 1) | (u % p >= width - 1)) if frame and width >= 4 else None
        for y in range(y0, y1 + 1):
            if self.thick: self.at(m & self.wall, y, "air"); self.at(m & self.inner, y, glass); self.at(m & self.wall & self._two, y, glass)
            else: self.at(m, y, glass)
            if fr is not None: self.at(fr & (self.inner if self.thick else self.wall), y, frame)
        if sill and self.thick: self.at(m & self.wall & ~self._two, y0, sill)
        return m

    @property
    def _two(self):
        """Wall cells with no second skin behind them: glass goes here itself."""
        if not hasattr(self, "_t"): self._t = self.wall & ~nd.binary_dilation(self.inner, ALL8)
        return self._t

    def opening(self, k, s, width, height, frame=None, leaf=None, canopy=None, deep=3):
        """A doorway through the wall at floor level, its frame, the way up to it, and a small canopy."""
        F = self.F; near = (self.k == k) & (self.dist < 5.5); u = np.abs(self.s - s)
        hole = self.M & near & (u <= width / 2) & (nd.binary_dilation(self.shell, ALL8) | self.shell) & (self.dist < 4.2)
        if frame:
            fr = self.shell & near & (u <= width / 2 + 1.2); self.up(fr, F + 1, F + height + 1, frame)
        self.up(hole, F + 1, F + height, "air"); self.at(hole, F, "polished_andesite")
        if leaf: self.up(hole & self.wall, F + 1, F + height, leaf)
        out = ~self.M & ~self.no & near & (u <= width / 2 + .7)
        for d in range(1, 6):                                                     # steps down or a cutting up to the door
            m = out & (self.dist >= d - 1) & (self.dist < d) & (FOOT[self.sl] == 0) & (OWNER[self.sl] != 1) & (OWNER[self.sl] != 3)
            want = np.where(self.gr < F, np.maximum(self.gr, F - d + 1), np.minimum(self.gr, F + max(d - 3, 0)))
            self.up(m & (want > self.gr), self.gr + 1, want, "smooth_stone"); self.up(m & (want < self.gr), want + 1, self.gr + 1, "air"); self.at(m & (want < self.gr), want, "smooth_stone")
            self.gr = np.where(m, want, self.gr); G[self.sl][m] = want[m]
        if canopy:
            m = out & (self.dist < 3) | (~self.M & ~self.no & near & (u <= width / 2 + 1.6) & (self.dist < 3)); m &= FOOT[self.sl] == 0
            m = self._joined(m); self.at(m, F + height + 1, canopy)
        p = self.pt(k, s, 3.5)[0]; DOORS.append((self.key, p[0], p[1], F, k, s, self))

    def _joined(self, m):
        """Only the cells of a mask that reach the building face to face."""
        lab, n = nd.label(m | self.M, CARD); return m & np.isin(lab, np.unique(lab[self.M]))

    def cap(self, k):
        """Whole block columns seen along run k: a slanting wall shows fewer than it is long, and letters are drawn one column a block."""
        d = np.abs(self.pt(k, self.len[k] - .01)[0] - self.pt(k, 0)[0]); return float(d.max())

    def along(self, k, c):
        a, b = self.pt(k, 0)[0], self.pt(k, self.len[k] - .01)[0]; ax = int(np.argmax(np.abs(b - a))); g = 1 if b[ax] > a[ax] else -1
        return ((self.xx if ax == 0 else self.zz) + .5 - self.pt(k, c)[0][ax]) * g

    def sign(self, s, height, y, k=None, at_=None, fg="black_concrete", bg=None, margin=1, on_roof=False):
        """Words on the wall, one block proud of it, reading the right way round from outside."""
        k = self.fk if k is None else k; t = lettering(s, height); h, n = t.shape
        if n + 2 * margin > self.cap(k) + 1:                                       # smaller on this wall, else on the longest, else none
            j = max(range(len(self.len)), key=self.cap); small = [q for q in (7, 5) if q < height] if h in (5, 7, 14, 21) else []
            for kk, q in [(k, q) for q in small] + ([(j, q) for q in [height] + small] if j != k else []):
                if lettering(s, q).shape[1] + 2 * margin <= self.cap(kk) + 1: return self.sign(s, q, y, kk, at_ if kk == k else None, fg, bg, margin, on_roof)
            return 0
        _, nn, tt = self.pt(k, self.len[k] / 2); flip = np.array([nn[1], -nn[0]]) @ tt < 0
        c = self.len[k] / 2 if at_ is None else at_; u = np.floor(self.along(k, c) + n / 2).astype(int); u = n - 1 - u if flip else u
        m = (self.wall if on_roof else self.ring) & (self.k == k) & (u >= -margin) & (u < n + margin) & (self.dist < 1.6)
        for r in range(-margin, h + margin):
            yy = y + h - 1 - r
            ink = m & (u >= 0) & (u < n) & (t[r][np.clip(u, 0, n - 1)] if 0 <= r < h else False)
            if bg: self.at(m, yy, bg)
            self.at(ink, yy, fg)
        return n

    def lights(self, y, step=11):
        y = getattr(self, "under", y); r = nd.binary_erosion(self.M, ALL8, 3); self.at(r & (self.xx % step == 0) & (self.zz % step == 0), y, "sea_lantern")

    def floors(self, ys, block):
        """The upper floors and a straight stair up to each, along one inside wall."""
        room = self.M & ~self.shell
        for y in ys: self.at(room, y, block); self.lights(y - 1)
        lo = self.F
        for q, hi in enumerate(ys):
            n = hi - lo; best = None
            free = nd.binary_erosion(self.M, ALL8, 3 if self.thick else 2)
            for ax in (1, 0):                                                    # a run of n + 3 by 2 cells, near a wall
                sh = (2, n + 4) if ax == 1 else (n + 4, 2)
                ok = nd.minimum_filter(free.astype("uint8"), sh) > 0
                i, j = np.nonzero(ok)
                if len(i): p = np.argmin(self.dist[i, j] + 1.0 * q * (((i + j) % 7) == 0)); best = (ax, i[p], j[p], sh); break
            if best is None: return False
            ax, i, j, sh = best; i0, j0 = i - sh[0] // 2, j - sh[1] // 2
            for a in range(n):
                for b in range(2):
                    x, z = (self.x0 + j0 + 2 + a, self.z0 + i0 + b) if ax == 1 else (self.x0 + j0 + b, self.z0 + i0 + 2 + a)
                    L.put(x, lo + 1 + a, z, "smooth_quartz_stairs[facing=%s]" % ("east" if ax == 1 else "south"))
                    if a: L.put(x, lo + a, z, "smooth_stone")
                    if a >= n - 6 and hi - 1 > lo + 1 + a: L.columns(np.array([x]), np.array([z]), np.array([max(lo + a + 2, hi - 1)]), np.array([hi]), "air")
                    elif a >= n - 6: L.columns(np.array([x]), np.array([z]), np.array([lo + a + 2]), np.array([hi]), "air")
            lo = hi
        return True

    # ---- roofs: each gives, in half blocks above the eaves, how high every cell stands
    def rise(self, form, pitch, over):
        if form == "gable": return (self.hv + over - np.abs(self.V)) * pitch * 2
        if form == "hip": return (np.where(self.M, 1, -1) * self.dist + over) * pitch * 2
        if form == "mono": return (self.V + self.hv + over) * pitch * 2
        if form == "vault": return 2 * pitch * np.sqrt(np.clip(1 - (self.V / (self.hv + over + .5)) ** 2, 0, 1))
        if form == "saw": q = (self.U + self.hu) % 18; return 2 * np.where(q < 15, q * .4, 6 * (18 - q) / 3)
        return np.zeros_like(self.V)

    def roof(self, form, R, block, pitch=.5, over=1, wall=None, edge=None, ridge=None, cap=99, under=None):
        """A pitched roof two half-blocks thick on eaves at R, its overhang, the gable walls below it."""
        o = nd.binary_dilation(self.M, ALL8, over) & ~self.no if over else self.M.copy()
        o = o & ((FOOT[self.sl] == 0) | self.M); o = self._joined(o)
        h = np.clip(np.floor(self.rise(form, pitch, over)), 0, cap).astype(int); y = R + h // 2; half = h % 2 == 1
        if wall is not None: self.up(self.shell, R, y - 1, wall)
        e = np.where(o, y, 9999); lo = np.minimum.reduce([np.roll(e, q, a) for q in (1, -1) for a in (0, 1)]); lo = np.minimum(y - 1, lo + 1); self.under = lo - 1    # no gap where it is steep
        self.up(o, lo, y, block); s = SLAB.get(block)
        self.up(o & (h < 2), R, R, block)
        if s: self.at(o & half, y + 1, s + "[type=bottom]")
        if edge: rim = o & ~nd.binary_erosion(o, CARD); self.up(rim, y - 1, y, edge)
        if ridge and form == "gable": self.at(o & (np.abs(self.V) <= .75), y + 1, ridge)
        self.top = y + half; return y

    def flat(self, R, block, parapet=None, coping=None, high=1, over=0):
        o = self.M if not over else self._joined(nd.binary_dilation(self.M, ALL8, over) & ~self.no & ((FOOT[self.sl] == 0) | self.M))
        self.at(o, R, block)
        if parapet:
            rim = o & ~nd.binary_erosion(o, ALL8); self.up(rim, R + 1, R + high, parapet)
            if coping: self.at(rim, R + high + 1, coping)
        self.top = np.full(self.M.shape, R)

    def plant(self, R, n=None, stair=False):
        """What stands on a flat roof: ventilation, tanks, a stair head; never two alike side by side."""
        free = nd.binary_erosion(self.M, ALL8, 5); A = self.M.sum(); n = int(min(A / 420, 14)) + 1 if n is None else n; r = self.r
        def spot(w, d):
            ok = nd.minimum_filter(free.astype("uint8"), (d + 2, w + 2)) > 0; i, j = np.nonzero(ok)
            if not len(i): return None
            p = r.integers(len(i)); i0, j0 = i[p] - d // 2, j[p] - w // 2; free[max(i0 - 2, 0):i0 + d + 2, max(j0 - 2, 0):j0 + w + 2] = False; return self.x0 + j0, self.z0 + i0
        if stair and (q := spot(8, 7)):
            x, z = q; L.box(x, R + 1, z, x + 7, R + 6, z + 6, "light_gray_concrete"); L.box(x + 1, R + 1, z + 1, x + 6, R + 5, z + 5, "air"); L.box(x - 0, R + 6, z, x + 7, R + 6, z + 6, "smooth_stone"); L.box(x + 3, R + 1, z + 6, x + 4, R + 4, z + 6, "air")
        for a in range(n):
            kind_ = r.choice(["ac", "ac2", "fan", "tank", "duct"], p=[.34, .24, .2, .08, .14])
            w, d = dict(ac=(4, 3), ac2=(9, 3), fan=(3, 3), tank=(5, 5), duct=(12, 2))[kind_]
            if r.random() < .5: w, d = d, w
            q = spot(w, d)
            if not q: continue
            x, z = q
            if kind_ in ("ac", "ac2"): L.box(x, R + 1, z, x + w - 1, R + 3, z + d - 1, "smooth_stone"); L.box(x, R + 4, z, x + w - 1, R + 4, z + d - 1, "smooth_stone_slab[type=bottom]"); L.box(x + (w > 3), R + 2, z + (d > 3), x + w - 1 - (w > 3), R + 2, z + d - 1 - (d > 3), "gray_concrete")
            elif kind_ == "fan": L.box(x, R + 1, z, x + 2, R + 1, z + 2, "polished_andesite"); L.put(x + 1, R + 2, z + 1, "smooth_stone"); L.put(x + 1, R + 3, z + 1, "polished_andesite_slab[type=bottom]")
            elif kind_ == "tank": L.box(x + 1, R + 1, z + 1, x + 3, R + 2, z + 3, "gray_concrete"); L.box(x, R + 3, z, x + 4, R + 6, z + 4, "smooth_quartz"); L.box(x + 1, R + 7, z + 1, x + 3, R + 7, z + 3, "smooth_quartz_slab[type=bottom]")
            else: L.box(x, R + 1, z, x + w - 1, R + 2, z + d - 1, "polished_andesite")

    def shutter(self, k, s, w, h, colour, open_=False, frame="gray_concrete"):
        near = (self.k == k) & (self.dist < 4) & self.shell; u = np.abs(self.s - s); F = self.F
        self.up(near & (u <= w / 2 + 1), F + 1, F + h + 1, frame)
        m = near & (u <= w / 2)
        if open_:
            self.up(m, F + 1, F + h - 1, "air"); self.at(m, F + h, colour); self.at(m, F, "smooth_stone")
        else:
            self.up(m & self.wall, F + 1, F + h, "air" if self.thick else colour)
            if self.thick:
                q = m & (self.inner | self._two)
                for y in range(F + 1, F + h + 1): self.at(q, y, colour if (y - F) % 3 else "light_gray_concrete" if colour != "light_gray_concrete" else "smooth_stone")

    def pilasters(self, y0, y1, step, block, minlen=16):
        n = np.maximum(np.floor(self.len[self.k] / step), 1); p = self.len[self.k] / n; q = self.s % p
        m = self.ring & ((q < .5) | (q >= p - .5)) & (self.len[self.k] >= minlen) & (self.dist < 1.6) & (self.s > 1) & (self.s < self.len[self.k] - 1) & ~self._door_zone(5) & (FOOT[self.sl] == 0)
        self.up(m, np.minimum(self.gr, y0) - 0, y1, block); return m

    def _door_zone(self, w):
        return (self.k == self.fk) & (np.abs(self.s - self.fs) <= w)
