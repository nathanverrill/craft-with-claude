"""The ways under the track: portals, lined walls, lights, ramps and stairs that meet the ground outside.

Each way is a route (x, z), half its clear width, heights along it (block y of the floor, at distances along the route) and the
stretch that is roofed. Outside the roofed stretch it is a cutting with walls. Nothing here changes the top block of the ground over a
roof, except where the survey has a pit in the race track's own ground (`mend`).
"""
import json, os
import numpy as np
from scipy.interpolate import griddata
from rage import DATA, S, Layer, concrete, hash01, near_line

T = Layer("tunnels", "rage")
WAYS = []
OPEN = 2                                                 # wall thickness

# floor block, its half-step slab
FLOORS = dict(road=("cyan_terracotta", "cobbled_deepslate_slab"), foot=("light_gray_concrete", "smooth_stone_slab"), service=("cyan_terracotta", "cobbled_deepslate_slab"))


class Way:
    def __init__(self, name, pts, hw, floor, cover, h=5, kind="foot", portal="white", sign=None):
        """floor: [(point index or distance, y)]; a point index is given as 'p3'. cover: (from, to) likewise. y may be a half."""
        self.name, self.hw, self.h, self.kind, self.portal, self.sign = name, hw, h, kind, portal, sign
        self.pts = np.array(pts, float)
        self.cum = np.r_[0, np.cumsum(np.hypot(*np.diff(self.pts, axis=0).T))]
        at = lambda v: self.cum[int(v[1:])] if isinstance(v, str) else float(v)
        self.kd, self.ky = zip(*[(at(a), b) for a, b in floor])
        self.cover = [at(c) for c in cover]
        m = hw + 6
        x0, z0 = np.floor(self.pts.min(0) - m).astype(int); x1, z1 = np.ceil(self.pts.max(0) + m).astype(int)
        x, z = (v.ravel() for v in np.meshgrid(np.arange(x0, x1 + 1), np.arange(z0, z1 + 1)))
        best = np.full(len(x), 1e9); d = np.zeros(len(x)); off = np.zeros(len(x))
        for i in range(len(self.pts) - 1):
            a, b = self.pts[i], self.pts[i + 1]; v = b - a; n = np.hypot(*v); v = v / n
            u = (x + .5 - a[0]) * v[0] + (z + .5 - a[1]) * v[1]
            lat = (x + .5 - a[0]) * v[1] - (z + .5 - a[1]) * v[0]       # + left of travel seen from above with z to the right
            c = np.clip(u, 0 if i else -1e9, n if i < len(self.pts) - 2 else 1e9)
            e = np.hypot(u - c, lat); k = e < best - 1e-6
            best[k] = e[k]; d[k] = self.cum[i] + np.clip(u[k], None if i == 0 else 0, None if i == len(self.pts) - 2 else n); off[k] = np.where(lat[k] < 0, -e[k], e[k])
        k = (best <= hw + 5) & (d >= 0) & (d <= self.cum[-1])
        self.x, self.z, self.d, self.off = x[k], z[k], d[k], off[k]
        f = np.interp(self.d, self.kd, self.ky)
        self.f2 = np.rint(f * 2).astype(int)             # floor surface in half blocks: even = a full block at y, odd = a slab above it
        self.y = self.f2 // 2                            # the full block
        self.half = self.f2 % 2 == 1
        self.top = eff(self.x, self.z)
        self.roofed = (self.d >= self.cover[0]) & (self.d <= self.cover[1])
        WAYS.append(self)


# ------------------------------------------------------------------ the race track's ground where the survey dips into a portal
MEND = {}


def eff(x, z):
    t = S.at("top", x, z).astype(int).copy()
    for i, (a, b) in enumerate(zip(x.tolist(), z.tolist())):
        if (a, b) in MEND: t[i] = MEND[a, b]
    return t


LIFT = {}                                                # how far a column of the track layer has to come up


def laid():
    """The track layer, sorted by column, and the height of the surface it lays in each: its own word where it has one."""
    p = os.path.join(DATA, "layers", "track.npz"); surf = {}
    if not os.path.exists(p): return None, surf
    f = np.load(p); f = {n: f[n] for n in ("x", "y", "z", "b", "palette")}
    solid = np.array([not (n.startswith(("air", "dirt")) and n != "dirt_path") for n in f["palette"]])[f["b"]]
    x, y, z = f["x"][solid], f["y"][solid], f["z"][solid]; o = np.lexsort((y, z, x)); x, y, z = x[o], y[o], z[o]
    k = np.r_[True, (np.diff(x) != 0) | (np.diff(z) != 0)]
    return f, (x[k], z[k], y[k])


TRACK, FIRST = laid()


def mend(x0, z0, x1, z1, route, r):
    """Raise the track's own ground near a route to what it is on both sides of it. Never the road, its kerbs or the pit lane."""
    x, z = (v.ravel() for v in np.meshgrid(np.arange(x0, x1), np.arange(z0, z1)))
    own, top, cls = S.at("own", x, z), S.at("top", x, z).astype(int), S.at("cls", x, z)
    if TRACK is not None:
        fx, fz, fy = FIRST; g = np.full((z1 - z0, x1 - x0), -99); k = (fx >= x0) & (fx < x1) & (fz >= z0) & (fz < z1)
        g[fz[k] - z0, fx[k] - x0] = fy[k]; g = g.ravel(); top = np.where((g > -99) & (np.abs(g - top) < 9), g, top)
    p = np.array(route, float); dist = np.full(len(x), 1e9)
    for a, b in zip(p[:-1], p[1:]):
        v = b - a; u = np.clip(((x - a[0]) * v[0] + (z - a[1]) * v[1]) / (v @ v), 0, 1)
        dist = np.minimum(dist, np.hypot(x - a[0] - u * v[0], z - a[1] - u * v[1]))
    fixed = np.isin(cls, (15, 16, 17))
    good = (own == 1) & ((dist > r) | fixed); bad = (own == 1) & (dist <= r) & ~fixed
    q = np.c_[x, z]
    w = griddata(q[good][::3], top[good][::3], q[bad], "linear"); nn = griddata(q[good][::3], top[good][::3], q[bad], "nearest")
    w = np.rint(np.where(np.isnan(w), nn, w)).astype(int); t = top[bad]
    for a, b, c, h in zip(x[bad].tolist(), z[bad].tolist(), w.tolist(), t.tolist()):
        if c - h >= 2: MEND[a, b] = c; LIFT[a, b] = c - h
        elif h != int(S.at("top", a, b)): MEND[a, b] = h
    k = (own == 1) & fixed & (top != S.at("top", x, z))
    for a, b, h in zip(x[k].tolist(), z[k].tolist(), top[k].tolist()): MEND[a, b] = h


def fill_mended():
    if not LIFT: return
    k = np.array(list(LIFT)); dy = np.array(list(LIFT.values())); y = np.array([MEND[q] for q in LIFT]); t = np.minimum(S.at("top", k[:, 0], k[:, 1]).astype(int), y - dy)
    T.columns(k[:, 0], k[:, 1], t, y - 1, "dirt")
    T.columns(k[:, 0], k[:, 1], y + 1, y + 16, "air")
    T.put(k[:, 0], y, k[:, 1], "coarse_dirt")
    if TRACK is not None:                                # what the track layer laid in the pit is lifted out of it, barriers and all
        f = TRACK; key = lambda a, b: (a.astype(np.int64) << 20) + b
        ks = key(k[:, 0], k[:, 1]); o = np.argsort(ks); q = key(f["x"], f["z"])
        i = np.clip(np.searchsorted(ks[o], q), 0, len(ks) - 1); hit = ks[o][i] == q; j = o[i]
        hit &= (f["y"] >= (y - dy)[j]) & (f["y"] <= y[j] + 14)
        T.put(f["x"][hit], f["y"][hit] + dy[j[hit]], f["z"][hit], f["palette"][f["b"][hit]])
    # where the mended ground ends over lower land, a concrete face
    have = set(MEND)
    for a, e in LIFT:
        yy = MEND[a, e]
        for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            n = (a + dx, e + dz)
            if n not in have and int(S.at("own", *n)) != 1:
                lo = int(S.at("top", *n))
                if yy - lo > 1: T.columns([a], [e], [lo - 2], [yy - 1], "light_gray_concrete")


# ------------------------------------------------------------------ building
def columns():
    """Every column the ways take, as a map like the site's own."""
    k = np.zeros((S.d, S.w), bool)
    for w in WAYS:
        m = np.abs(w.off) <= w.hw + 2.6; k[w.z[m] - S.z0, w.x[m] - S.x0] = True
    return k


def build(quiet=False):
    fill_mended()
    # 1. the solid parts of every way: floor slab, walls, roof, portals
    for w in WAYS:
        a = np.abs(w.off); n = len(a); r = w.roofed
        body = a <= w.hw + OPEN
        inn = a <= w.hw
        T.columns(w.x[body], w.z[body], w.y[body] - 2, w.y[body], "stone")
        # a roofed stretch
        k = body & r
        wall = k & ~inn
        T.columns(w.x[wall], w.z[wall], w.y[wall] - 2, w.y[wall] + w.h + 3, "light_gray_concrete")
        lid = k
        T.columns(w.x[lid], w.z[lid], w.y[lid] + w.h + 1 + w.half[lid], w.y[lid] + w.h + 2 + w.half[lid], "light_gray_concrete")
        # an open cutting: walls up to the ground beside it, with a coping and a rail where the drop is two or more
        o = body & ~inn & ~r
        t = np.where(w.top > w.y + 1, w.top, w.y)
        T.columns(w.x[o], w.z[o], np.minimum(w.y[o], w.top[o]) - 2, t[o], concrete(np.rint(w.d[o]).astype(int), 0, 9))
        yy = [(w.x[i], y, w.z[i], int(w.d[i] + (500 if w.off[i] > 0 else 0)), t[i] + 1) for i in np.nonzero(o)[0] for y in range(min(w.y[i], w.top[i]) - 2, t[i] + 1)]
        if yy:
            q = np.array(yy); T.put(q[:, 0], q[:, 1], q[:, 2], concrete(q[:, 3], q[:, 1], q[:, 4]))
        c = o & (w.top - w.y >= 2)
        T.put(w.x[c], t[c] + 1, w.z[c], "smooth_stone")
        c = c & (a > w.hw + OPEN - 1) & (w.top - w.y >= 4)
        T.columns(w.x[c], w.z[c], t[c] + 2, t[c] + 3, "iron_bars")
        # ramps that stand above the ground
        T.columns(w.x[body], w.z[body], np.minimum(w.top[body], w.y[body]), w.y[body], "stone")
        for end, sgn in ((w.cover[0], 1), (w.cover[1], -1)):
            head(w, end, sgn)
    interiors(T)
    if not quiet: check()


def interiors(lay):
    """The clear insides with their floors. landmarks.py lays them again on top of the road and building layers."""
    for w in WAYS:
        inn = np.abs(w.off) <= w.hw; r = w.roofed & inn; o = inn & ~w.roofed
        lay.columns(w.x[r], w.z[r], w.y[r] + 1, w.y[r] + w.h + w.half[r], "air")
        sky = np.where(S.at("own", w.x[o], w.z[o]) == 1, w.h + 1, 24)
        lay.columns(w.x[o], w.z[o], w.y[o] + 1, w.y[o] + sky, "air")
    for w in WAYS:
        dress(w, lay)
    extras(lay)


def extras(lay):
    """Steps from the paddock down into the open court, one flight on each side, and rails where they arrive."""
    for x0, x1, z0 in ((-92 + 5, -92 + 8, 90), (-66, -63, 90)):
        for i in range(0, 16):
            f2 = 2 * 70 + i + 1; y = f2 // 2; z = z0 + i
            lay.box(x0, 71, z, x1, y, z, "smooth_stone")
            lay.box(x0, y + 1, z, x1, y + 6, z, "air")
            if f2 % 2: lay.box(x0, y + 1, z, x1, y + 1, z, "smooth_stone_slab[type=bottom]")
        out = -1 if x0 < -76 else 1
        xe = x0 if out < 0 else x1
        lay.box(x0, 71, z0 + 16, x1, 77, z0 + 20, "smooth_stone"); lay.box(x0, 78, z0 + 16, x1, 84, z0 + 20, "air")
        inner = x1 if out < 0 else x0
        lay.box(inner, 78, z0 + 10, inner, 79, z0 + 21, "iron_bars"); lay.box(x0, 78, z0 + 21, x1, 79, z0 + 21, "iron_bars")
        lay.box(x0, 71, z0 + 21, x1, 77, z0 + 21, "smooth_stone")
        lay.box(xe + out, 78, z0 + 16, xe + 4 * out, 83, z0 + 20, "air")      # through the coping to the paddock
        lay.box(xe + out, 75, z0 + 16, xe + 3 * out, 77, z0 + 20, "smooth_stone")


def head(w, end, sgn):
    """The portal: a wall across the way, two thick, from the floor to a coping above the ground, with a rail."""
    a = np.abs(w.off); u = (w.d - end) * sgn
    m = (u >= 0) & (u < 2.2) & (a <= w.hw + 5)
    if not m.any(): return
    m &= ~((a > w.hw + 2.6) & (w.top < w.y + 3))
    trk = S.at("own", w.x[m], w.z[m]) == 1
    wide = a[m]
    yf, tp = w.y[m], np.maximum(w.top[m], w.y[m] + w.h + 2)
    y1 = int(np.median(tp[wide <= w.hw + 1])) + 1
    y1 = np.maximum(y1, w.top[m] + 1)
    keep = S.at("own", w.x[m], w.z[m]) != 1              # never stand up on the race track's own ground
    y1 = np.where(keep, y1, w.top[m] - 1)
    if trk.any(): y1 = np.where(keep, np.maximum(w.top[m], int(np.median(w.top[m][trk]))), y1)
    col = "white_terracotta" if w.portal == "white" else None
    for i, x, z, y0, yt, k in zip(range(m.sum()), w.x[m], w.z[m], yf - 2, y1, keep):
        ys = np.arange(y0, yt + 1)
        if len(ys) == 0: continue
        b = concrete(np.full(len(ys), int(w.off[m][i]) + 40), ys, yt)
        if col: b[ys <= y0 + 2 + w.h] = "calcite"
        T.put(x, ys, z, b)
        if k and not trk.any() and u[m][i] > 1 and yt - yf[i] >= 3: T.put(x, [yt + 1, yt + 2], z, "iron_bars")


def dress(w, lay):
    """Floor, half steps, lined walls, lights."""
    a = np.abs(w.off); inn = a <= w.hw
    floor, slab = FLOORS[w.kind]
    b = np.full(len(a), floor, dtype=object)
    if w.kind == "road":
        lane = w.off + 1.5                               # the footway takes three blocks on one side
        b[w.off > w.hw - 3] = "smooth_stone"
        b[np.abs(lane) <= .55] = "orange_terracotta"
        b[(np.abs(w.off + w.hw - 1) <= .55) | (np.abs(w.off - w.hw + 3.6) <= .55)] = "calcite"
    elif w.kind == "service":
        b[(a > w.hw - 1)] = "smooth_stone"
    else:
        b[(np.rint(w.d) % 8 == 0)] = "andesite"
    lay.put(w.x[inn], w.y[inn], w.z[inn], b[inn].astype(str))
    h = inn & w.half
    slabs = {"smooth_stone": "smooth_stone_slab", "calcite": "smooth_quartz_slab", "orange_terracotta": "waxed_cut_copper_slab"}
    lay.put(w.x[h], w.y[h] + 1, w.z[h], np.array([slabs.get(v, slab) + "[type=bottom]" for v in b[h]], dtype=str))
    # walls: a dado and a pale band above it, in panels
    side = (a > w.hw) & (a <= w.hw + 1.45) & w.roofed
    inside_any = np.zeros(len(a), bool)
    for i in range(1, w.h + 1):
        k = side
        joint = np.rint(w.d[k]).astype(int) % 12 == 0
        c = np.where(i <= 1, "polished_andesite", np.where(joint, "light_gray_concrete", "calcite" if w.kind != "road" else "light_gray_concrete"))
        lay.put(w.x[k], w.y[k] + i, w.z[k], c)
    # lights let into the roof
    gap = 9 if w.kind != "road" else 10
    ln = np.rint(w.d).astype(int) % gap == gap // 2
    for o in ((0,) if w.hw < 6 else (-w.hw * .5, w.hw * .5)):
        k = w.roofed & ln & (np.abs(w.off - o) <= .75)
        lay.put(w.x[k], w.y[k] + w.h + 1 + w.half[k], w.z[k], "sea_lantern")


def check():
    for w in WAYS:
        r = w.roofed & (np.abs(w.off) <= w.hw + OPEN) & (S.at("own", w.x, w.z) == 1)
        up = w.y + w.h + w.half                          # the highest clear block
        thick = w.top - 1 - up
        inn = np.abs(w.off) <= w.hw
        slope = np.abs(np.diff(w.ky) / np.maximum(np.diff(w.kd), 1e-6)).max()
        print(f"{w.name:22s} {w.cum[-1]:4.0f} long, {2 * w.hw:.0f} wide, {w.h} clear, roofed {w.cover[1] - w.cover[0]:.0f}, roof under the track's top block {thick[r].min() if r.any() else '-'}..{thick[r].max() if r.any() else '-'}"
              f", steepest 1:{1 / max(slope, 1e-3):.1f}, ends: floor {w.ky[0]}/{w.ky[-1]} ground {int(np.median(w.top[inn & (w.d < 2)]))}/{int(np.median(w.top[inn & (w.d > w.cum[-1] - 2)]))}")
        open_on = ~w.roofed & inn & (S.at("own", w.x, w.z) == 1)
        if open_on.sum(): print("   open cutting on track ground:", int(open_on.sum()), "columns, d", w.d[open_on].min().round(), w.d[open_on].max().round())


def routes():
    road = [(-296, 548), (-331, 544), (-398, 539), (-509, 528), (-528, 524), (-544, 519), (-580, 498), (-605, 480), (-625, 462), (-644, 444), (-664, 421), (-684, 384), (-690, 356), (-689, 332)]
    mend(-520, 440, -390, 640, road, 34)
    mend(-640, 420, -570, 560, road, 26)
    mend(690, -40, 750, 60, [(718, -57), (718, 60)], 22)
    c = np.r_[0, np.cumsum(np.hypot(*np.diff(np.array(road, float), axis=0).T))]
    # the county road: one route, two roofed stretches; written as two ways that meet in the open cutting
    Way("county road, Dunlop", road[:5], 9, [(0, 82), ("p1", 83), (c[2], 86), ("p3", 89), ("p4", 90)], (101, 206), h=10, kind="road", portal="grey")
    Way("county road, chicane", road[4:], 9, [(0, 90), ("p2", 93), ("p4", 94.5), ("p7", 101.5), ("p8", 104.5), ("p9", 106)], (52, 113), h=10, kind="road", portal="grey")
    Way("works road", [(706, -122), (713, -96), (718, -57), (718, 52), (716, 88)], 5, [(0, 49), ("p1", 48), ("p2", 46), ("p3", 46), ("p4", 45)], (90, 178), h=6, kind="service", portal="grey")
    # GP Square to the paddock, the open court, and on under NIPPO corner
    Way("GP Square, service", [(-97, -72), (-102, -50), (-81, 64), (-81, 70)], 5, [(0, 73), ("p1", 70), ("p3", 70)], (24, 139), kind="service")
    Way("GP Square, footway", [(-88, -72), (-90, -50), (-71, 64), (-70, 70)], 3, [(0, 73), ("p1", 70), ("p3", 70)], (24, 138))
    Way("court", [(-76, 67), (-75, 147.5)], 12, [(0, 70), ("p1", 70)], (900, 901), kind="service")
    Way("Gyaku Bank, service", [(-81, 144), (-82, 248), (-59, 297), (-44, 325), (-28, 352), (-5, 385), (12, 409)], 5, [(0, 70), ("p4", 70), ("p6", 73)], (4, 206), kind="service")
    Way("Gyaku Bank, footway", [(-67, 144), (-65, 247), (-26, 333), (-13, 360), (-5, 385)], 3, [(0, 70), ("p3", 70), ("p4", 72)], (4, 204))
    Way("110R footway", [(-1026, 1066), (-1040, 1097), (-1052, 1131), (-1056, 1170)], 2.5, [(0, 95), (6, 92), (13, 91), (29, 83), (72, 83), (84, 89), (109, 86)], (31, 71))
    Way("200R footway", [(-1290, 1257), (-1279, 1266), (-1258, 1268), (-1196, 1247), (-1176, 1250), (-1168, 1253)], 2.5, [(0, 112), (7, 112), (23, 104), (91, 104), ("p4", 103), ("p5", 100)], (23, 92))
    Way("200R to West Straight A", [(-1407, 1446), (-1388, 1480), (-1321, 1541), (-1342, 1578), (-1359, 1594)], 2.5, [(0, 115), (12, 113), (24, 112), (42, 103), (129, 103), (150, 103.5), (171, 100), ("p4", 97)], (43, 125))
    Way("200R to West Straight B", [(-1359, 1594), (-1376, 1611), (-1370, 1637), (-1366, 1660), (-1387, 1713)], 2.5, [(0, 97), (18, 97), (33, 90), (76, 90), (88, 95), ("p4", 91)], (35, 75))
    Way("West Straight footway", [(-1052, 1361), (-1015, 1406), (-1000, 1443), (-973, 1457)], 2.5, [(0, 83), (46, 89), (106, 89), ("p3", 86)], (56, 101))
    Way("Degner service road", [(-1275, 933), (-1273, 960), (-1276, 970), (-1284, 973), (-1291, 988), (-1323, 1058), (-1325, 1064), (-1348, 1074), (-1336, 1105), (-1327, 1144)], 4, [(0, 107), (12, 107), (50, 102), (122, 102), (140, 105), ("p9", 126)], (52, 141), kind="service")
    c200 = lambda lat, along=0.: tuple(float(v) for v in S.on_lap(3425 + along, lat))
    Way("200R service way", [c200(27), c200(13), c200(-12.6), c200(-12.6, 22)], 2, [(0, 95), ("p2", 95), (79 + 6, 95), (79 + 6 + 20, 105)], (22, 82))


def main():
    routes()
    build()
    T.save()
    np.save(os.path.join(DATA, "tunnel_columns.npy"), columns())        # nobody plants or parks here


if __name__ == "__main__":
    main()
