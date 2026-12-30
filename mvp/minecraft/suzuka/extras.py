"""What is not one mapped outline: the gates, the squares, the rides, the stalls on GP Square, and buildings the aerial picture shows but the map lacks."""
import __main__ as B
from shapely import affinity
from shapely.geometry import Point, box
from masonry import *

free = lambda x, z: (at(OWNER, x, z) == 0) & (at(FOOT, x, z) == 0) & (at(INSIDE | EXT, x, z)) & (at(STREETS, x, z) != 2)
gy = lambda x, z: int(at(G, int(x), int(z)))


def grid(cx, cz, r):
    z, x = np.mgrid[int(cz - r):int(cz + r) + 1, int(cx - r):int(cx + r) + 1]; return x.ravel(), z.ravel()


def pave(x, z, block):
    ok = free(x, z); y = at(G, x, z); L.put(x[ok], y[ok] + 1, z[ok], "air"); L.put(x[ok], y[ok], z[ok], block if isinstance(block, str) else block[ok])


def beam(a, b, block, wide=0):
    a, b = np.array(a, float), np.array(b, float); n = int(np.abs(b - a).max() * 3) + 2; p = np.rint(a + (b - a) * np.linspace(0, 1, n)[:, None]).astype(int); out = [tuple(p[0])]
    for q in p[1:]:
        c = list(out[-1])
        while tuple(c) != tuple(q): k = max(range(3), key=lambda i: abs(q[i] - c[i])); c[k] += 1 if q[k] > c[k] else -1; out.append(tuple(c))
    L.put(*np.array(out).T, block)


# ---- squares
x, z = grid(-371, -526, 34); d = np.hypot(x + 371, z + 526); f = np.degrees(np.arctan2(z + 526, x + 371)) % 45; f = np.minimum(f, 45 - f) / 22.5
b = np.full(len(x), "smooth_sandstone", "<U24"); b[(d > 30) | ((d > 24.5) & (d < 26.5))] = "white_terracotta"; b[d < 24 - 15 * f] = "terracotta"; b[(d < 24 - 15 * f) & (np.degrees(np.arctan2(z + 526, x + 371)) % 90 > 45)] = "brown_terracotta"; b[d < 6] = "smooth_quartz"
m = d <= 33; pave(x[m], z[m], b[m])
x, z = grid(-74, -562, 34); d = np.hypot(x + 74, z + 562); b = np.where(d > 26, "terracotta", "gray_concrete"); m = d <= 32; pave(x[m], z[m], b[m])


def tent(cx, cz, w, d, cloth, second=None, eave=6, bay=10, sides=False, stock=None):
    """Party tents in a row: a peak over each bay, posts at its corners, the cloth in one colour or two in turn."""
    nx, nz = max(1, round(w / bay)), max(1, round(d / bay)); wx, wz = max(6, w // nx), max(6, d // nz); x0, z0 = cx - nx * wx // 2, cz - nz * wz // 2; made = 0
    X, Z = np.meshgrid(np.arange(x0, x0 + nx * wx + 1), np.arange(z0, z0 + nz * wz + 1)); X, Z = X.ravel(), Z.ravel()
    if not free(X, Z).mean() > .97 or (at(STREETS, X, Z) == 2).any() or np.ptp(at(G, X, Z)) > 4: return 0
    y0 = int(at(G, X, Z).max()) + eave
    for i in range(nx):
        for j in range(nz):
            a, b = x0 + i * wx, z0 + j * wz; x, z = (v.ravel() for v in np.meshgrid(np.arange(a, a + wx + 1), np.arange(b, b + wz + 1))); q = np.minimum(np.minimum(x - a, a + wx - x), np.minimum(z - b, b + wz - z))
            c = cloth if second is None or (i + j) % 2 == 0 else second; L.columns(x, z, y0 + np.maximum(q - 1, 0), y0 + q, c)
            for u, v in ((a, b), (a + wx, b), (a, b + wz), (a + wx, b + wz)): L.columns(np.array([u]), np.array([v]), at(G, np.array([u]), np.array([v])) + 1, np.array([y0 - 1]), "smooth_quartz")
    if stock:
        x, z = X[(Z == z0 + 2) & (X > x0 + 1) & (X < x0 + nx * wx - 1)], None
        for zc in range(z0 + 3, z0 + nz * wz - 1, 7): xs = x[(x - x0) % wx > 2]; zs = np.full(len(xs), zc); L.put(xs, at(G, xs, zs) + 1, zs, "birch_planks"); L.put(xs[::2], at(G, xs[::2], zs[::2]) + 2, zs[::2], np.array(stock)[(xs[::2] // 4) % len(stock)])
    FOOT[Z - Z0, X - X0] = 2; return 1


STOCK = ("red_wool", "blue_wool", "black_wool", "orange_wool", "light_blue_wool", "green_wool")
STALLS = [(296, -372, 22, 20, "white_wool", None), (322, -385, 24, 22, "white_wool", None), (350, -398, 24, 22, "white_wool", None), (394, -362, 20, 30, "white_wool", None), (414, -318, 22, 22, "white_wool", None), (440, -264, 24, 22, "white_wool", None), (272, -333, 16, 16, "white_wool", None),
          (307, -301, 30, 14, "white_wool", None), (342, -301, 30, 14, "white_wool", None), (302, -276, 12, 28, "white_wool", "red_wool"), (343, -274, 20, 20, "white_wool", None), (374, -283, 10, 44, "red_wool", None), (388, -282, 10, 30, "light_gray_wool", None), (315, -229, 22, 24, "white_wool", None),
          (327, -207, 46, 12, "yellow_wool", None), (353, -233, 16, 20, "red_wool", None), (374, -232, 14, 14, "blue_wool", "white_wool"), (369, -206, 28, 12, "white_wool", None), (430, -201, 26, 20, "red_wool", None), (451, -211, 12, 20, "white_wool", None), (411, -212, 8, 14, "white_wool", None),
          (322, -163, 24, 24, "red_wool", "white_wool"), (376, -163, 40, 24, "white_wool", None), (408, -152, 14, 14, "white_wool", None), (191, -172, 18, 14, "red_wool", "white_wool"), (-74, -562, 24, 24, "red_wool", "white_wool"), (712, -297, 58, 44, "white_wool", None)]
n = sum(tent(*s, bay=12 if s[2] > 20 else 10, stock=STOCK) for s in STALLS); print("tents", n, "of", len(STALLS))


# ---- the main gate: a swept roof on bent piers, six poles through it, ticket gates below
def main_gate():
    g = next(g for p, g in SUR if osm(p) == 466005760); h = House(g, 466005760, 12, square=False); h.claim(); R = int(h.gr[h.M].max()) + 13; o = nd.binary_dilation(h.M, ALL8, 4) & ~h.no
    lift = np.clip(np.abs(h.V) - h.hv + 3, 0, 6) // 3; e = (np.abs(h.V) / 1).astype(int); y = R + np.clip((np.abs(h.V) - 5) // 3, 0, 4).astype(int)
    h.up(o, y, y + 1, "polished_diorite"); rim = o & ~nd.binary_erosion(o, CARD); h.at(rim, y + 1, "light_gray_concrete")
    u = np.floor(h.U + h.hu).astype(int); p = max(6, int(2 * h.hu // 5)); pier = h.M & (u % p == p // 2) & ((np.abs(np.abs(h.V) - (h.hv - 3)) < 1.1)); h.up(pier, h.gr + 1, R, "light_gray_concrete")
    pole = h.M & (u % p == p // 2) & (np.abs(h.V - 1) < .8); lab, k = nd.label(pole, ALL8)
    for i in range(1, k + 1): a, b = np.nonzero(lab == i); xx, zz = h.xx[a[0], b[0]], h.zz[a[0], b[0]]; L.box(xx, R, zz, xx, R + 12, zz, "smooth_stone"); L.put(xx, R + 13, zz, "polished_andesite_slab[type=bottom]")
    gate = h.M & (np.abs(h.V) < 2.6) & (u % 5 == 0); h.up(gate, h.gr + 1, h.gr + 2, "polished_andesite"); h.at(gate & (np.abs(h.V) < .8), h.gr + 3, "green_concrete"); h.at(h.M, h.gr, "terracotta")
    h.k0 = int(np.argmax(h.len)); outside = max(range(len(h.len)), key=lambda k: h.len[k] - .6 * h.pt(k, h.len[k] / 2, 10)[0][0])       # the long side towards the road and car park
    rim = rim & (h.k == outside); s = lettering("SUZUKA", 7); _, nn, tt = h.pt(outside, h.len[outside] / 2); q = np.floor(h.along(outside, h.len[outside] / 2) + s.shape[1] / 2).astype(int)
    if np.array([nn[1], -nn[0]]) @ tt < 0: q = s.shape[1] - 1 - q
    fr = rim & (q >= -1) & (q <= s.shape[1]); yb = int(y[fr].max()) + 3; h.up(fr, y + 1, yb + 7, "calcite")
    for r in range(7): h.at(fr & (q >= 0) & (q < s.shape[1]) & s[r][np.clip(q, 0, s.shape[1] - 1)], yb + 6 - r, "gray_concrete")


main_gate()
for key in (466435888, 1339015274):                                              # the two buildings beside it: a window strip, a dark band and a name on the sides people arrive from
    h = B.HOUSES.get(key)
    if not h: continue
    h.bays(h.F + 3, h.F + 6, 5, 2, B.GLASS, "smooth_stone_slab[type=bottom]", None, 2, minlen=9); h.at(h.wall & ~h._door_zone(4), h.F + 8, "gray_concrete"); h.opening(h.fk, h.fs, 5, 5, "gray_concrete", canopy="smooth_stone")
    out = sorted(range(len(h.len)), key=lambda k: h.pt(k, h.len[k] / 2)[1] @ np.array([-.8, -.6]) * h.cap(k), reverse=True)
    for k in out[:2]:
        if k == h.fk: continue
        for y in range(h.F + 9, h.F + 16): h.at(h.ring & (h.k == k) & (h.dist < 1.6), y, "gray_concrete")
        h.sign("SHOP" if key == 466435888 else "TICKETS", 5, h.F + 10, k, bg="gray_concrete", fg="smooth_quartz", margin=0)


# ---- the GP entrance: flags over the canopy, a big question mark on the information building
def gp_entrance():
    h = B.HOUSES.get(466560669)
    if h:
        R = int(h.gr[h.M].max()) + 14; k = int(np.argmax(h.len))
        for s in np.linspace(5, h.len[k] - 5, 6):
            p = h.pt(k, s, -4)[0]; x, z = int(p[0]), int(p[1])
            if at(FOOT, x, z) != 466560669: continue
            L.box(x, R - 1, z, x, R + 10, z, "smooth_quartz"); L.box(x + 1, R + 8, z, x + 4, R + 10, z, "white_wool"); L.box(x + 2, R + 9, z, x + 3, R + 9, z, "red_wool")
        u = np.floor(h.s).astype(int); m = h.M & (np.abs(h.V) < 2.4) & (u % 5 == 0); h.up(m, h.gr + 1, h.gr + 2, "smooth_stone")
    h = B.HOUSES.get(466560667)
    if h:
        for k in range(len(h.len)):
            if h.len[k] > 40: h.sign("?", 14, h.F + 1, k, h.len[k] - 9 if k % 2 else 9, "smooth_quartz", "black_concrete", 2)


gp_entrance()


# ---- the reservoir's white pyramid, the petrol station, the clock tower
def pyramid(cx, cz, half, high):
    y0 = gy(cx, cz)
    for q in range(high):
        w = int(round(half * (1 - q / high))); x, z = (v.ravel() for v in np.meshgrid(np.arange(cx - w, cx + w + 1), np.arange(cz - w, cz + w + 1))); m = (np.abs(x - cx) >= w - 1) | (np.abs(z - cz) >= w - 1)
        L.columns(x[m], z[m], np.minimum(at(G, x[m], z[m]) - 1 if q == 0 else y0 + q, y0 + q), y0 + q + 0 * x[m], "smooth_quartz")
        if q in (6, 7, 12, 13): c = (np.abs(np.where(np.abs(x - cx) == w, z - cz, x - cx)) == 1) & ((np.abs(x - cx) == w) | (np.abs(z - cz) == w)); L.put(x[c], np.full(c.sum(), y0 + q), z[c], "gray_stained_glass")
    L.box(cx - half, y0 + 1, cz - 1, cx - half + 2, y0 + 4, cz, "air"); L.box(cx, y0 + high, cz, cx, y0 + high + 3, cz, "andesite_wall")


pyramid(-638, -246, 6, 20)
if 902160271 in B.HOUSES:
    h = B.HOUSES[902160271]; m = nd.binary_erosion(h.M, ALL8, 6) & (np.floor(h.V).astype(int) % 14 < 2) & (np.floor(h.U).astype(int) % 16 < 9); h.at(m, h.gr + 1, "smooth_stone"); p = m & (np.floor(h.U).astype(int) % 16 % 6 < 2) & (np.floor(h.U).astype(int) % 16 > 0); h.up(p, h.gr + 2, h.gr + 4, "yellow_concrete"); h.at(p, h.gr + 5, "red_concrete")
x, z = -627, -396; y = gy(x, z)
if free(np.array([x]), np.array([z]))[0]:
    L.box(x, y + 1, z, x + 1, y + 11, z, "smooth_quartz"); L.box(x - 4, y + 12, z, x + 5, y + 21, z, "yellow_concrete"); t = lettering("SHELL", 5)
    q = np.hypot((np.arange(10)[None] - 4.5), (np.arange(10)[:, None] - 6)); i, j = np.nonzero((q < 4.6) & (np.arange(10)[:, None] < 8)); L.put(x - 4 + j, y + 21 - i, np.full(len(i), z), "red_concrete")


def clock_tower(x, z):
    a, b = grid(x, z, 5); 
    if not (at(OWNER, a, b) == 0).all() or (at(FOOT, a, b) > 0).any(): print("no room for the clock tower at", x, z); return
    y = int(at(G, a, b).max()); w = np.maximum(np.abs(a - x), np.abs(b - z)); s = w >= 3
    m = w <= 4; L.columns(a[m & s], b[m & s], at(G, a[m & s], b[m & s]), np.full((m & s).sum(), y + 30), "smooth_sandstone"); c = m & (np.abs(a - x) == 4) & (np.abs(b - z) == 4); L.columns(a[c], b[c], y + 1, y + 30, "mud_bricks")
    L.put(a, y + 31, b, "smooth_quartz"); L.box(x - 1, y + 1, z + 3, x, y + 4, z + 4, "air")
    for q in range(6): m = w <= 5 - q; L.columns(a[m], b[m], y + 32 + 2 * q, y + 33 + 2 * q, "dark_prismarine")
    for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        for u in range(-2, 3):
            for v in range(-2, 3):
                if abs(u) + abs(v) < 4: L.put(x + dx * 4 + dz * u, y + 24 + v, z + dz * 4 + dx * u, "smooth_quartz" if (u, v) not in ((0, 0), (0, 1), (0, 2), (1, 0)) else "black_concrete")
        for v in (8, 15): L.box(x + dx * 4 - abs(dz), y + v, z + dz * 4 - abs(dx), x + dx * 4 + abs(dz), y + v + 3, z + dz * 4 + abs(dx), "light_blue_stained_glass")


clock_tower(-62, -601)


# ---- rides
def track(pts, high, deck, rail, post, every=14, wide=1, closed=False, abs_y=None):
    """A ride's beam along a line of points, level or at each point's own height, on posts wherever the ground below is free."""
    P = np.array(pts, float); P = np.vstack([P, P[:1]]) if closed else P; s = np.r_[0, np.cumsum(np.hypot(*np.diff(P[:, :2], axis=0).T))]; q = np.arange(0, s[-1], .5)
    x, z = np.interp(q, s, P[:, 0]), np.interp(q, s, P[:, 1]); x, z = (nd.gaussian_filter1d(v, 14, mode="wrap" if closed else "nearest") for v in (x, z)); 
    y = np.full(len(q), abs_y, float) if abs_y else nd.gaussian_filter1d(np.interp(q, s, P[:, 2]) if P.shape[1] > 2 else at(G, x.astype(int), z.astype(int)).astype(float) + high, 14, mode="nearest"); y = np.rint(y).astype(int)
    tx, tz = np.gradient(x), np.gradient(z); t = np.hypot(tx, tz); nx, nz = -tz / t, tx / t
    for w in np.arange(-wide, wide + .1, .5): a, b = np.floor(x + nx * w).astype(int), np.floor(z + nz * w).astype(int); L.put(a, y, b, deck); L.put(a, y - 1, b, deck)
    for w in (-wide - .5, wide + .5): a, b = np.floor(x + nx * w).astype(int), np.floor(z + nz * w).astype(int); L.put(a, y, b, rail)
    done = 0
    for i in range(0, len(q), every * 2):
        a, b = int(np.floor(x[i])), int(np.floor(z[i])); g = gy(a, b)
        if at(OWNER, a, b) not in (0, 7) or at(FOOT, a, b) or at(STREETS, a, b) == 2 or g >= y[i] - 1: continue
        L.box(a, g + 1, b, a, y[i] - 2, b, post); L.put(a, g + 1, b, "smooth_stone"); done += 1
    print("ride of", int(s[-1]), "blocks on", done, "posts"); return x, y, z


LOOP = [(-510, -761), (-503, -778), (-483, -789), (-456, -803), (-425, -806), (-390, -818), (-340, -818), (-306, -800), (-294, -760), (-288, -716), (-292, -680), (-310, -664), (-326, -646), (-360, -628), (-393, -622), (-427, -623), (-453, -635), (-469, -656), (-492, -700), (-506, -733)]
yy = max(gy(*p) for p in LOOP) + 14
x, y, z = track(LOOP, 0, "warped_planks", "light_blue_concrete", "smooth_sandstone", closed=True, abs_y=yy)
for c, i0 in (("red_concrete", 300), ("yellow_concrete", 312), ("blue_concrete", 324)):                       # a little train on it
    for i in range(i0, i0 + 10): a, b = int(x[i]), int(z[i]); L.box(a - 1, yy + 1, b - 1, a + 1, yy + 2, b + 1, c); L.box(a - 1, yy + 5, b - 1, a + 1, yy + 5, b + 1, c); L.box(a, yy + 3, b, a, yy + 4, b, "white_stained_glass")


def coaster():
    """Rocky Coaster, from the four pieces the map gives with their level."""
    import land                                                           # reads the outline tables only
    P = []
    for tags, c in land.outlines("SUR_SITES"):
        if "coaster'" in tags and "raceway" in tags:
            lev = 2 if "layer: '2'" in tags else 1 if "layer: '1'" in tags else 0; P.append((lev, c))
    return P


def parasail(cx, cz):
    a, b = grid(cx, cz, 15); y = int(at(G, a, b).max()); d = np.hypot(a - cx, b - cz); ok = (d <= 15) & (at(OWNER, a, b) == 0); L.columns(a[ok], b[ok], np.minimum(at(G, a[ok], b[ok]), y), np.full(ok.sum(), y), "light_gray_concrete"); L.columns(a[ok], b[ok], y + 1, y + 2, "air")
    L.box(cx - 1, y + 1, cz - 1, cx + 1, y + 44, cz + 1, "yellow_concrete"); L.box(cx - 2, y + 45, cz - 2, cx + 2, y + 46, cz + 2, "red_concrete")
    m = ok & (d > 14); L.put(a[m], np.full(m.sum(), y + 1), b[m], "iron_bars")
    for q, c in enumerate(("red_wool", "white_wool", "light_blue_wool", "yellow_wool", "lime_wool", "orange_wool")):
        t = np.radians(60 * q + 20); x, z = int(round(cx + 11 * np.cos(t))), int(round(cz + 11 * np.sin(t))); beam((cx, y + 46, cz), (x, y + 46, z), "polished_andesite"); drop = y + 30 - 3 * (q % 2)
        L.box(x, drop + 4, z, x, y + 45, z, "iron_chain[axis=y]")
        e, f = grid(x, z, 4); r = np.hypot(e - x, f - z); k = r < 4.4; L.put(e[k], drop + 3 - (r[k] > 3), f[k], c); k = (r <= 3) & (r > 2); L.put(e[k], np.full(k.sum(), drop + 2), f[k], c)
        for dx, dz in ((3, 0), (-3, 0)): L.box(x + dx, drop - 4, z + dz, x + dx, drop + 1, z + dz, "iron_chain[axis=y]")
        L.box(x - 3, drop - 5, z, x + 3, drop - 5, z, "spruce_planks"); L.box(x - 3, drop - 4, z - 1, x + 3, drop - 4, z - 1, "spruce_planks"); L.box(x - 3, drop - 5, z - 1, x + 3, drop - 5, z - 1, "spruce_planks")


parasail(142, -723)
try:
    for lev, c in coaster():
        if np.hypot(*(c.mean(0) - [240, -800])) > 170: continue
        track([(px, pz, 60 + 9 * lev + 8 + 5 * np.sin(k * 1.3)) for k, (px, pz) in enumerate(c)], 0, "spruce_planks", "red_concrete", "spruce_log[axis=y]", every=9)
except Exception as e: print("coaster left out:", type(e).__name__, e)

# ---- footbridges on the map that nobody else builds, and one the photograph shows: level deck, stairs at both ends, five clear blocks and more over the road
def footbridge(pts, name, colour, half=2):
    P = np.array(pts, float); s = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]; q = np.arange(0, s[-1] + .01, .5); cx, cz = np.interp(q, s, P[:, 0]), np.interp(q, s, P[:, 1])
    a, b = np.floor(cx).astype(int), np.floor(cz).astype(int); g = at(G, a, b).astype(int); st = np.zeros(len(q), bool)
    for u in range(-half, half + 1): st |= (at(STREETS, a + u, b) == 2) | (at(STREETS, a, b + u) == 2)
    top = int(g[st].max() if st.any() else g.max()) + 9; h0, h1 = int(g[0]), int(g[-1]); y = np.minimum(top, np.minimum(h0 + 1 + q, h1 + 1 + s[-1] - q)).astype(int)
    if y[st].size and (y[st] - g[st]).min() < 7:                                # the stairs need more room than the way itself has: carry on past its ends
        for i, sg in ((0, -1), (-1, 1)):
            t = P[1] - P[0] if i == 0 else P[-1] - P[-2]; t = t / np.hypot(*t); e = P[i] + sg * t * 4
            if at(STREETS, int(e[0]), int(e[1])) != 2 and at(OWNER, int(e[0]), int(e[1])) in (0, 6) and not at(FOOT, int(e[0]), int(e[1])): P = np.vstack([e, P]) if i == 0 else np.vstack([P, e])
        if len(P) < 40 and len(P) > len(pts): return footbridge(P, name, colour, half)
        print("footbridge left out, no room for its stairs:", name); return
    g2 = _shp.LineString(P); x, z = cells(g2.buffer(half + .9)); d = np.array(_shp.distance(_shp.points(x + .5, z + .5), g2)); u = np.array(_shp.line_locate_point(g2, _shp.points(x + .5, z + .5))); yy = y[np.clip(np.rint(u * 2).astype(int), 0, len(y) - 1)]
    ok = (at(OWNER, x, z) == 0) | (at(OWNER, x, z) == 6); x, z, d, u, yy = x[ok], z[ok], d[ok], u[ok], yy[ok]
    ground = at(G, x, z); low = (yy - ground < 5) & (at(STREETS, x, z) != 2); L.columns(x[low], z[low], ground[low] + 1, yy[low] - 1, "smooth_stone"); L.put(x, yy, z, "smooth_stone"); L.put(x, yy - 1, z, colour)
    for r in range(1, 4): k = d < half; L.put(x[k], yy[k] + r, z[k], "air")
    rim = d >= half; L.put(x[rim], yy[rim] + 1, z[rim], colour); L.put(x[rim], yy[rim] + 2, z[rim], "iron_bars" if half > 9 else colour if colour != "smooth_quartz" else "light_gray_stained_glass")
    n = 0
    for v in range(8, len(q) - 8, 16):
        i, j = a[v], b[v]
        if y[v] - g[v] >= 5 and not (at(STREETS, np.arange(i - 1, i + 3), np.full(4, j)) == 2).any() and not (at(STREETS, np.full(4, i), np.arange(j - 1, j + 3)) == 2).any(): L.box(i, g[v] + 1, j, i + 1, y[v] - 2, j + 1, "polished_andesite"); n += 1
    print("footbridge", name, "level", top, "piers", n)


import shapely as _shp
def way(*ids):
    from shapely.ops import linemerge
    from shapely.geometry import MultiLineString
    m = linemerge(MultiLineString([g for p, g in SUR if osm(p) in ids and g.geom_type == "LineString"])); return list((m if m.geom_type == "LineString" else max(m.geoms, key=lambda q: q.length)).coords)


footbridge(way(183393114, 1374948775), "over the main road", "smooth_quartz"); footbridge(way(184103631), "at the crossroads", "warped_planks"); footbridge(way(922778154), "west side", "warped_planks"); footbridge([(13, -392), (26, -314)], "to the racing theatre", "smooth_quartz")

# ---- the helipad in the Dunlop loop
x, z = grid(-208, -0, 1); cx, cz = -208, 824; x, z = grid(cx, cz, 30); d = np.hypot(x - cx, z - cz); u, v = (x - cx) * .87 + (z - cz) * .5, -(x - cx) * .5 + (z - cz) * .87; e = np.maximum(np.abs(u), np.abs(v))
b = np.full(len(x), "", "<U24"); b[e <= 21] = "gray_concrete"; b[(e <= 21) & (e > 19)] = "terracotta"; b[(d < 10) & (d > 8.4)] = "smooth_quartz"; H_ = (np.abs(np.abs(x - cx) - 3) < 1.1) & (np.abs(z - cz) <= 5) | ((np.abs(x - cx) <= 3) & (np.abs(z - cz) < 1.1)); b[H_] = "smooth_quartz"; m = b != ""; pave(x[m], z[m], b[m])

# ---- seen in the aerial picture, absent from the map: middle, width, depth, angle, rule, roof, height
SEEN = [(-1362, 602, 36, 14, 1, "office", "smooth_quartz", 13), (-1325, 602, 34, 14, 1, "office", "smooth_quartz", 13), (-1290, 602, 34, 14, 1, "office", "smooth_quartz", 13), (-1429, 620, 38, 24, 2, "factory", "cyan_concrete", 11), (-1414, 502, 26, 22, 4, "house", "green_terracotta", 9), (-1360, 498, 40, 20, 2, "house", "deepslate_tiles", 13),
        (-1364, 532, 30, 22, 2, "house", "polished_andesite", 13), (-1362, 554, 26, 22, 2, "house", "polished_diorite", 13), (-1420, 557, 30, 14, 2, "house", "deepslate_tiles", 9), (-1460, 450, 70, 30, 4, "factory", "polished_andesite", 14), (-1008, 675, 18, 26, 15, "hut", "cyan_concrete", 7), (-1057, 687, 38, 18, 25, "hut", "smooth_quartz", 7),
        (-952, 637, 34, 13, -28, "hut", "cyan_concrete", 7), (-983, 743, 14, 36, -28, "hut", "smooth_quartz", 7), (688, -414, 50, 26, -28, "office", "gray_concrete", 9), (737, -221, 26, 8, -30, "hut", "smooth_quartz", 6), (864, -727, 32, 22, -30, "house", "deepslate_tiles", 13), (212, -468, 1, 1, 0, "hut", "x", 0),
        (-575, -1030, 28, 40, -20, "hut", "polished_diorite", 8), (-487, -1095, 26, 36, -20, "hut", "polished_diorite", 8), (-224, 748, 10, 26, -4, "hut", "red_terracotta", 6), (-256, 787, 36, 11, -8, "hut", "polished_diorite", 6)]
n = 0
SEEN += [(-82, -316, 50, 26, 0, "canopy", "light_gray_terracotta", 10)]
for q, (cx, cz, w, d, a, rule, roof, high) in enumerate(SEEN):
    if not high: continue
    g = affinity.rotate(box(cx - w / 2, cz - d / 2, cx + w / 2, cz + d / 2), a); x, z = cells(g)
    if not len(x) or at(INSIDE | EXT, x, z).mean() < .95 or (at(OWNER, x, z) != 0).mean() > .1 or (at(FOOT, x, z) > 0).any(): print("no room for the seen building", q, cx, cz); continue
    h = House(g, 10 + q, high)
    if h.M.sum() < 30: continue
    h.claim(); getattr(B, rule)(h, None, roof=roof); n += 1; B.HOUSES[10 + q] = h
print("built from the picture alone:", n)
