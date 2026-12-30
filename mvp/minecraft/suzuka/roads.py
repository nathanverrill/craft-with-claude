"""Roads, pavements, car parks with their cars, walls and fences, lamps and poles. Saves the layer `roads` and `town_ground.npy`,
the ground as the roads leave it, which buildings.py puts its doors on."""
import re
import re
import numpy as np
import shapely as _shp
from scipy import ndimage as nd
from scipy.spatial import cKDTree
from shapely.geometry import LineString, MultiLineString, box
from shapely.ops import linemerge, unary_union
from town import *
import kit

# ground the track layer has laid is left as it is, but for the park's little ride tracks, which are drawn here
LAID = np.zeros((D, W), bool); _t = os.path.join(DATA, "layers", "track.npz")
if os.path.exists(_t):
    _d = np.load(_t); _i, _j, _y = _d["z"].astype(int) - Z0, _d["x"].astype(int) - X0, _d["y"].astype(int); _k = (_i >= 0) & (_i < D) & (_j >= 0) & (_j < W); _i, _j, _y = _i[_k], _j[_k], _y[_k]; _k = np.abs(_y - TOP[_i, _j]) <= 2; LAID[_i[_k], _j[_k]] = True
_r, _c = np.mgrid[0:D, 0:W]; LAID &= ~((KIND == CLS["kart"]) & (OWNER == 0) & (_r + Z0 < -120) & (_c + X0 < 420) & (_c + X0 > -700) & ~((_c + X0 < -345) & (_r + Z0 > -335)))


class RoadLayer(TownLayer):
    def put(self, x, y, z, block):
        x, y, z = (np.rint(v).astype(int).ravel() for v in np.broadcast_arrays(np.asarray(x), np.asarray(y), np.asarray(z))); ok = ~LAID[np.clip(z - Z0, 0, D - 1), np.clip(x - X0, 0, W - 1)]
        super().put(x[ok], y[ok], z[ok], block if isinstance(block, str) else np.asarray(block).ravel()[ok])


L = RoadLayer("roads", "erbkamm")
lay_ground(L)
Y = TOP.astype("float32").copy()                            # the ground, as it will be
RANK = dict(steps=0, path=1, footway=2, track=3, service=5, residential=6, unclassified=7, tertiary=8, secondary=9, primary=10, trunk_link=11, trunk=12)
HALF = dict(trunk=14, trunk_link=7, primary=10, secondary=9, tertiary=7, unclassified=5.5, residential=5.5, service=5, track=3, footway=2.5, path=2, steps=2.5)
WALK = ("steps", "path", "footway", "track")
ASPHALT, LOT, PAVE, WHITE, YELLOW = "cyan_terracotta", "gray_concrete", "polished_andesite", "smooth_quartz", "yellow_terracotta"
kind = lambda p: next((t.split("=")[1] for t in (p.get("tags") or "").split(", ") if t.startswith("highway=")), "service")
over = lambda p: "tunnel=yes" in (p.get("tags") or "") or "bridge=yes" in (p.get("tags") or "")
LAND = INSIDE | EXT


def samples(g):
    n = max(int(g.length * 2), 2); q = np.linspace(0, g.length, n)
    c = np.array([g.interpolate(v).coords[0] for v in q]) if n < 40 else np.c_[tuple(np.interp(q, np.r_[0, np.cumsum(np.hypot(*np.diff(np.array(g.coords), axis=0).T))], np.array(g.coords)[:, k]) for k in (0, 1))]
    t = np.gradient(nd.gaussian_filter1d(c, 3, axis=0, mode="nearest"), axis=0); t /= np.maximum(np.hypot(*t.T), 1e-6)[:, None]
    return q, c, t


# ---- the network: ways of one class joined into whole roads; each cell belongs to the highest road it lies in
by = {}
for p, g in SUR:
    if p["layer"] == "road" and not over(p) and kind(p) in HALF:
        by.setdefault(kind(p), []).extend([g] if g.geom_type == "LineString" else list(g.geoms))
ROADS = []
for k in sorted(by, key=RANK.get):
    m = linemerge(MultiLineString(by[k])) if len(by[k]) > 1 else by[k][0]
    ROADS += [(k, g) for g in ([m] if m.geom_type == "LineString" else m.geoms) if g.length > 3]
RID, DD, SS, PY = np.full((D, W), -1, "int32"), np.zeros((D, W), "float32"), np.zeros((D, W), "float32"), np.zeros((D, W), "float32")
CROSSED = np.zeros((D, W), bool)
TREES = {}
for n, (k, g) in enumerate(ROADS):
    x, z = cells(g.buffer(HALF[k]))
    ok = (at(OWNER, x, z) == (0 if k in WALK else OWN["road"])) | ((at(OWNER, x, z) == OWN["road"]) & (k in WALK)); ok &= at(LAND, x, z)
    ok |= at(EXT, x, z) & (at(OWNER, x, z) == 0)
    x, z = x[ok], z[ok]
    if not len(x): continue
    q, c, t = samples(g); tr = cKDTree(c); TREES[n] = (tr, q, c, t)
    prof = nd.gaussian_filter1d(at(TOP, *np.rint(c - .5).astype(int).T).astype(float), 26 if k not in WALK else 8, mode="nearest")
    _, i = tr.query(np.c_[x + .5, z + .5]); d = (x + .5 - c[i, 0]) * -t[i, 1] + (z + .5 - c[i, 1]) * t[i, 0]
    a, b = z - Z0, x - X0
    if k not in WALK: CROSSED[a, b] |= (RID[a, b] >= 0) & (np.array([RANK[ROADS[r][0]] for r in RID[a, b]]) >= 5)
    RID[a, b], DD[a, b], SS[a, b], PY[a, b] = n, d, q[i], prof[i]
KINDS = np.array([k for k, _ in ROADS] + ["none"])[RID]
on = RID >= 0; street = on & ~np.isin(KINDS, WALK)

# ---- one height across a road, in long easy steps; at the edges of other people's ground it keeps the plan's height
w = nd.gaussian_filter(on.astype("float32"), 3)
smooth = nd.gaussian_filter(np.where(on, PY, 0).astype("float32"), 3) / np.maximum(w, 1e-3)
UNDER = np.zeros((D, W), bool)
for _n in ("tunnels", "landmarks"):
    _t = os.path.join(DATA, "layers", _n + ".npz")
    if not os.path.exists(_t): continue
    _d = np.load(_t); _i, _j, _y = _d["z"].astype(int) - Z0, _d["x"].astype(int) - X0, _d["y"]; _ok = (_i >= 0) & (_i < D) & (_j >= 0) & (_j < W); _i, _j, _y = _i[_ok], _j[_ok], _y[_ok]; _q = np.abs(_y - TOP[_i, _j]) <= 2; UNDER[_i[_q], _j[_q]] = True
theirs = np.isin(OWNER, (1, 2, 3, 5, 7)) | UNDER; f = np.clip((nd.distance_transform_edt(~theirs) - 1) / 8, 0, 1)
smooth = smooth * f + TOP * (1 - f)
lim = np.where(street, 2.4, 1.4); Y[on] = np.clip(smooth, TOP - lim, TOP + lim)[on]


def ease(Y, m, rounds=12):
    """No step over one block inside a mask: high cells come down to their lowest neighbour and one more."""
    y = np.rint(Y).astype("int32"); big = 9999
    for _ in range(rounds):
        v = np.where(m, y, big); lo = np.minimum.reduce([np.roll(v, s, a) for s in (1, -1) for a in (0, 1)]) + 1
        n = np.where(m, np.minimum(y, lo), y)
        if (n == y).all(): break
        y = n
    return y


Y0 = Y.copy(); Y = ease(Y, on, 80); print("deepest cut to keep the steps to one block:", int((Y0 - Y)[on].max()), "cells cut over 3:", int(((Y0 - Y)[on] > 3).sum()))

# ---- car parks: level enough to park on
LOTS = []
SKIP_LOTS = {184423997, 469650858, 469896636, 471430734}     # the paddock's own: keralis
lots = np.zeros((D, W), "int32")
for p, g in SUR:
    if p["layer"] != "parking" or osm(p) in SKIP_LOTS: continue
    x, z = cells(g); a, b = z - Z0, x - X0
    ok = LAND[a, b] & (OWNER[a, b] == 0) & ~street[a, b] & ~((KIND[a, b] == CLS["wood"]))
    if ok.sum() < 60: continue
    LOTS.append((p, g)); lots[a[ok], b[ok]] = len(LOTS)
m = lots > 0
v = nd.gaussian_filter(np.where(m, TOP, 0).astype("float32"), 5) / np.maximum(nd.gaussian_filter(m.astype("float32"), 5), 1e-3)
Y[m] = np.rint(np.clip(v, TOP - 1, TOP + 1))[m]
Y = ease(Y, m | on, 80)
TOPG = Y.astype("int32")


def put_ground(mask, block):
    """The top block of a mask at its new height: earth under where it rose, air where it sank."""
    i, j = np.nonzero(mask & ~UNDER); x, z, y, t = j + X0, i + Z0, TOPG[i, j], TOP[i, j]
    up, dn = y > t, y < t
    L.columns(x[up], z[up], t[up], y[up] - 1, "dirt"); L.columns(x[dn], z[dn], y[dn] + 1, t[dn], "air")
    L.columns(x[dn], z[dn], y[dn] - 3, y[dn] - 1, "dirt")
    L.put(x, y + 1, z, "air"); L.put(x, y, z, block if isinstance(block, str) else block[i, j])


# ---- the park's and the gate side's paving, as the photograph shows it, in whole patches
zz, xx = np.mgrid[-960 - Z0:-118 - Z0, -570 - X0:760 - X0]; sl = np.s_[-960 - Z0:-118 - Z0, -570 - X0:760 - X0]
q = nd.uniform_filter(RGB[sl].astype("float32"), (5, 5, 1)); lum, warm, green = q.mean(2), q[..., 0] - q[..., 2], 2 * q[..., 1] - q[..., 0] - q[..., 2]
gb = q[..., 1] - q[..., 2]; canopy = S.canopy[sl] if hasattr(S, "canopy") else np.zeros(lum.shape)
west = xx < 130                                                  # past this the bright colours are race tents, not paint
cl = np.select([west & (warm < -22) & (lum > 95), west & (q[..., 0] - q[..., 1] > 42) & (lum < 205), green > 9, (gb > 8) & (lum < 160), lum < 84, (warm > 20) & (lum >= 150), lum > 160], [4, 5, 0, 0, 0, 1, 2], 3)
cl = np.stack([nd.uniform_filter((cl == k).astype("float32"), 11) for k in range(6)]).argmax(0)
KART = np.isin(KIND, (CLS["kart"],)) & (OWNER == 0) & ~EXT                      # the kart circuit is the track builder's; the park's rides are drawn here one by one
RIDES = KART.copy(); _r, _c = np.mgrid[0:D, 0:W]; RIDES &= (_r + Z0 < -120) & ~((_c + X0 < -345) & (_r + Z0 > -335)) & (_c + X0 < 420) & (_c + X0 > -700); KART &= ~RIDES
mine = (OWNER[sl] == 0) & ~KART[sl] & LAND[sl] & ~on[sl] & (lots[sl] == 0) & (KIND[sl] != CLS["wood"]) & (canopy < 6)
grass = np.where(nd.gaussian_filter(np.random.default_rng(5).normal(size=lum.shape), 5) > .07, "coarse_dirt", "grass_block").astype("<U24")
for k, b in ((0, grass), (1, "smooth_sandstone"), (2, "light_gray_concrete"), (3, ASPHALT), (4, "blue_concrete"), (5, "terracotta")):
    lab, n = nd.label((cl == k) & mine & (np.isin(KIND[sl], (CLS["paved"], CLS["parking"])) | (k > 0)))
    big = np.bincount(lab.ravel(), minlength=n + 1) >= 160; big[0] = False; m = np.zeros((D, W), bool); m[sl] = big[lab]; full = np.full((D, W), "air", "<U24"); full[sl] = b; put_ground(m, full)

# ---- the bank between the racing theatre and the GP entrance, traced from the photograph: grass with clipped hedges, a striped walk, the blue painted walk with its chevrons
spot = lambda p: [(-20 + a / 6, -420 + b / 6) for a, b in p]
def patch(shape, block):
    m = np.zeros((D, W), bool); x, z = cells(shape); ok = (at(OWNER, x, z) == 0) & at(LAND, x, z) & ~at(on, x, z); m[z[ok] - Z0, x[ok] - X0] = True; put_ground(m, block); return m
from shapely.geometry import LineString as _L2, Polygon as _P2
_b = _P2([(-20, -345), (30, -349), (150, -345), (212, -372), (216, -305), (190, -240), (150, -205), (130, -170), (100, -152), (40, -148), (3, -165), (-2, -200), (12, -262), (12, -300), (-20, -300)])
x, z = cells(_b); q3 = np.isin(KIND[z - Z0, x - X0], (CLS["grass"], CLS["bare"], CLS["scrub"], CLS["wood"])) & (at(OWNER, x, z) == 0) & ~at(on, x, z); m = np.zeros((D, W), bool); m[z[q3] - Z0, x[q3] - X0] = True; put_ground(m, "grass_block")
for p in ([(540, 980), (650, 900), (850, 1110), (820, 1400), (620, 1210)], [(510, 1560), (600, 1440), (700, 1430), (830, 1520), (660, 1590)], [(1180, 330), (1390, 330), (1380, 560), (1270, 650), (1215, 560), (1110, 400)], [(400, 790), (560, 700), (600, 850), (330, 1000), (250, 1010)], [(170, 960), (230, 950), (230, 1160), (150, 1400), (120, 1400)]): patch(_P2(spot(p)), "grass_block")
patch(_P2(spot([(120, 1600), (300, 1270), (420, 1160), (520, 1160), (590, 1240), (700, 1430), (600, 1445), (510, 1560), (320, 1610)])), ASPHALT)
arc = _L2(spot([(90, 1600), (190, 1420), (300, 1250), (420, 1130), (520, 1130), (600, 1220), (690, 1390)])); patch(arc.buffer(8), "blue_concrete"); patch(arc.buffer(4.6).difference(arc.buffer(3.6)), "smooth_quartz")
for cx, cz in ((430, 1240), (555, 1315), (610, 1400), (315, 1380), (255, 1490)):
    for q in range(3): patch(_L2(spot([(cx - 34, cz - 18 + 24 * q), (cx, cz - 40 + 24 * q), (cx + 34, cz - 18 + 24 * q)])).buffer(.8), "smooth_quartz")
walk = _L2(spot([(215, 920), (400, 800), (540, 650), (620, 580), (760, 565), (940, 565)])); patch(walk.buffer(5), "terracotta")
for s in np.arange(4, walk.length, 6): a, b = walk.interpolate(s), walk.interpolate(s + 1); nx_, nz_ = b.y - a.y, a.x - b.x; patch(_L2([(a.x - 5 * nx_, a.y - 5 * nz_), (a.x + 5 * nx_, a.y + 5 * nz_)]).buffer(.9), "smooth_sandstone")
_BUILT = nd.binary_dilation(KIND == CLS["building"], iterations=2)
for line in ([(655, 960), (800, 1130)], [(590, 1010), (770, 1260)], [(540, 1010), (640, 1190)], [(1130, 400), (1235, 590)], [(180, 960), (160, 1330)], [(540, 1555), (690, 1455)]):
    g_ = _L2(spot(line)); x, z = cells(g_.buffer(1.1)); ok = (at(OWNER, x, z) == 0) & at(LAND, x, z) & ~at(on, x, z) & ~at(_BUILT, x, z); L.columns(x[ok], z[ok], at(TOPG, x[ok], z[ok]) + 1, at(TOPG, x[ok], z[ok]) + 2, "oak_leaves[persistent=true]")

# ---- the park's little race tracks: the map's own ways, and two loops traced from the photograph
import land as _land
KARTS = []
for tags, c in _land.outlines("SUR_ROADS"):
    if "'raceway'" in tags:
        nm = re.search("name: '([^']*)'", tags); KARTS.append((nm[1] if nm else "", c, False))
pic = lambda p: [(-350 + a / 2.2, -750 + b / 2.2) for a, b in p]
KARTS += [("putti kart", pic([(50, 985), (85, 957), (125, 980), (155, 960), (185, 985), (220, 985), (245, 1015), (240, 1060), (205, 1070), (180, 1055), (165, 1080), (200, 1115), (222, 1150), (200, 1190), (215, 1225), (180, 1230), (168, 1190), (180, 1140), (150, 1080), (110, 1030), (70, 1035)]), True),
          ("advance kart", pic([(350, 1000), (378, 968), (540, 965), (760, 967), (792, 997), (765, 1030), (700, 1028), (650, 1037), (600, 1020), (560, 1035), (500, 1010), (445, 1015), (450, 1050), (495, 1080), (495, 1125), (455, 1155), (420, 1180), (330, 1285), (295, 1300), (290, 1270), (340, 1220), (330, 1150), (370, 1115), (420, 1130), (435, 1090), (400, 1050), (365, 1030)]), True)]
RIMS = {"DREAM R": ("red_concrete", "smooth_quartz"), "ene-1": ("green_concrete", "smooth_quartz"), "アクロエックス エボリューション": ("orange_concrete", "black_concrete"), "putti kart": ("blue_concrete", "smooth_quartz"), "advance kart": ("red_concrete", "smooth_quartz"), "プッチグランプリ": ("yellow_concrete", "blue_concrete")}
from shapely.geometry import LineString as _LS
allk = np.zeros((D, W), bool); PIECES = []
full = np.full((D, W), "air", "<U24"); full[sl] = grass; put_ground(RIDES & ~on & (lots == 0), full); _i, _j = np.nonzero(RIDES & ~on & ~UNDER); L.columns(_j + X0, _i + Z0, TOPG[_i, _j] + 1, TOPG[_i, _j] + 3, "air")
for nm, c, closed in KARTS:
    c = np.array(c, float); q = np.r_[0, np.cumsum(np.hypot(*np.diff(np.vstack([c, c[:1]]) if closed else c, axis=0).T))]; e = np.vstack([c, c[:1]]) if closed else c
    u = np.arange(0, q[-1], 1.0); md = "wrap" if closed else "nearest"; g = _LS(np.c_[nd.gaussian_filter1d(np.interp(u, q, e[:, 0]), 5, mode=md), nd.gaussian_filter1d(np.interp(u, q, e[:, 1]), 5, mode=md)])
    x, z = cells(g.buffer(5.2)); ok = (at(OWNER, x, z) == 0) & at(LAND, x, z) & ~at(on, x, z); x, z = x[ok], z[ok]
    if len(x) < 100: continue
    if closed and at(KART, x, z).mean() > .45: continue                       # already on the plan
    dd = np.array(_shp.distance(_shp.points(x + .5, z + .5), g)); sd = np.array(_shp.line_locate_point(g, _shp.points(x + .5, z + .5))); PIECES.append((nm, x, z, dd, sd)); allk[z[dd < 4] - Z0, x[dd < 4] - X0] = True
for nm, x, z, dd, sd in PIECES:
    m = np.zeros((D, W), bool); m[z - Z0, x - X0] = True; full = np.full((D, W), "polished_andesite" if nm in ("DREAM R", "advance kart", "putti kart") else "light_gray_concrete", "<U24"); put_ground(m & allk & ~KART, full)
    rim = (dd >= 4) & ~at(allk | KART, x, z); a, b = RIMS.get(nm, ("light_gray_concrete", "light_gray_concrete")); x, z, sd = x[rim], z[rim], sd[rim]
    m = np.zeros((D, W), bool); m[z - Z0, x - X0] = True; put_ground(m, "smooth_stone")
    if nm in RIMS: L.put(x, at(TOPG, x, z) + 1, z, np.where(sd // 3 % 2 == 0, a, b).astype("<U24"))
print("kart tracks", len(PIECES), "cells", int(allk.sum()))

# ---- surfaces
surf = np.full((D, W), ASPHALT, dtype="<U24")
surf[np.isin(KINDS, ("footway", "steps"))] = PAVE; surf[KINDS == "path"] = "packed_mud"; surf[KINDS == "track"] = "gravel"
half = np.array([HALF[k] for k, _ in ROADS] + [0])[RID]; ad = np.abs(DD)
park = np.zeros((D, W), bool); park[max(-1100 - Z0, 0):-480 - Z0, -560 - X0:330 - X0] = True     # the amusement park's own walks
surf[(KINDS == "footway") & park] = "andesite"
clean = street & ~CROSSED
for k in ("trunk", "trunk_link", "primary", "secondary", "tertiary"):
    m = clean & (KINDS == k); surf[m & (ad > half - 2.6) & (ad <= half - 1.5)] = WHITE
dash = (SS % 20) < 10; mid = ad <= .62
pair = np.zeros((D, W), bool)
ter = [n for n, (k, g) in enumerate(ROADS) if k == "tertiary"]
for n in ter:
    if n not in TREES: continue
    q, c, t = TREES[n][1:]
    o = [m for m in ter if m != n and m in TREES]
    if not o: continue
    near = np.min([TREES[m][0].query(c)[0] for m in o], 0) < 24
    i, j = np.nonzero(RID == n); pair[i, j] = near[np.clip(np.searchsorted(q, SS[i, j]), 0, len(q) - 1)]
surf[clean & mid & dash & ((KINDS == "trunk") | ((KINDS == "tertiary") & pair))] = WHITE
surf[clean & mid & (np.isin(KINDS, ("primary", "secondary")) | ((KINDS == "tertiary") & ~pair))] = YELLOW
surf[clean & mid & dash & np.isin(KINDS, ("unclassified",))] = WHITE
# kerb stones where a street meets its pavement or verge
out = nd.distance_transform_edt(street) <= 1.0
surf[street & out & np.isin(KINDS, ("trunk", "secondary", "tertiary", "primary", "unclassified", "residential"))] = "smooth_stone"

# zebra crossings read off the aerial photograph: a point on each, stripes along the road, a stop line on the left of each approach
ZEBRAS = [(-582, -398), (-622, -359), (-575, -322), (-544, -345), (732, -668), (712, -690), (268, -416), (392, -386), (548, -120), (-195, -896), (-612, -636), (-243, -1118)]
for zx, zz in ZEBRAS:
    i, j = np.nonzero(street[zz - 14 - Z0:zz + 15 - Z0, zx - 14 - X0:zx + 15 - X0])
    if not len(i): continue
    k = np.argmin((i - 14) ** 2 + (j - 14) ** 2); i0, j0 = i[k] + zz - 14 - Z0, j[k] + zx - 14 - X0; r, s0 = RID[i0, j0], SS[i0, j0]
    q = (RID == r) & (np.abs(SS - s0) < 14) & (ad < half - 1.2)
    ds = SS - s0; surf[q & (np.abs(ds) < 9)] = ASPHALT; surf[q & (np.abs(ds) <= 4) & (np.floor(DD) % 2 == 0)] = WHITE
    surf[q & (((ds <= -7) & (ds > -8.1) & (DD < 0)) | ((ds >= 7) & (ds < 8.1) & (DD > 0)))] = WHITE
put_ground(on, surf)

# pavements half a step up beside the busy roads, where the map draws the footway along them
i, j = np.nonzero((KINDS == "steps")); L.put(j + X0, TOPG[i, j], i + Z0, np.where((np.floor(SS[i, j]) % 2) == 0, "smooth_stone", "polished_andesite"))

# ---- cars, four wide and eight or nine long, in simple solid shapes
PAINT = [("smooth_quartz", "smooth_quartz_slab", .36), ("polished_blackstone", "polished_blackstone_slab", .22), ("polished_diorite", "polished_diorite_slab", .10), ("smooth_stone", "smooth_stone_slab", .11), ("red_nether_bricks", "red_nether_brick_slab", .07),
         ("dark_prismarine", "dark_prismarine_slab", .06), ("polished_deepslate", "polished_deepslate_slab", .05), ("cut_copper", "cut_copper_slab", .03)]
GL = "black_stained_glass"
CARS = []


def car(cx, cz, y, dx, dz, r, form=None):
    """A car whose nose points to (dx, dz), its rear left corner cell at local (0, 0) of a 4 x 9 bay centred on cx, cz."""
    body, slab, _ = PAINT[r.choice(len(PAINT), p=np.array([p[2] for p in PAINT]) / sum(p[2] for p in PAINT))]
    form = form or r.choice(["van", "kei", "hatch", "saloon"], p=[.34, .2, .28, .18]); n = 8 if form in ("kei", "hatch") else 9
    q = [(int(cx) + (a - n // 2) * dx - (b - 2) * dz, int(cz) + (a - n // 2) * dz + (b - 2) * dx) for a in range(n) for b in range(4)]; g = [int(TOPG[v - Z0, u - X0]) for u, v in q]; y = max(g)
    for (u, v), h in zip(q, g):
        if h < y: L.box(u, h + 1, v, u, y, v, LOT)                                  # every car stands level on its bay
    c = {}
    for a in range(n):
        for b in range(4):
            wheel = b in (0, 3) and a in (1, n - 2)
            c[a, 0, b] = "black_concrete" if wheel else body
            if a == 0 and b in (0, 3): c[a, 0, b] = "red_terracotta"
            if a == n - 1 and b in (0, 3): c[a, 0, b] = "white_stained_glass"
            cab = {"van": (0, n - 2), "kei": (0, n - 1), "hatch": (0, n - 3), "saloon": (2, n - 3)}[form]
            if cab[0] <= a < cab[1]:
                c[a, 1, b] = body if (b in (0, 3) and a in (cab[0],) or (form in ("van", "kei") and b in (0, 3) and a == 3)) else GL
                if form in ("van", "kei") or cab[0] < a < cab[1] - 1 or (form == "hatch" and a < cab[1] - 1): c[a, 2, b] = slab + "[type=bottom]"
            else: c[a, 1, b] = slab + "[type=bottom]"
    for (a, h, b), bl in c.items():
        u, v = a - n // 2, b - 2
        L.put(int(cx) + u * dx - v * dz, y + 1 + h, int(cz) + u * dz + v * dx, bl)


FREE = LAND & ~np.isin(OWNER, (1, 2, 3, 4, 5, 7)) & ~UNDER
taken = np.zeros((D, W), bool)
FULL = {"P1": .72, "P２": .75, "F1臨時駐車場": .5, "Cパドック": .45}
for n, (p, g) in enumerate(LOTS, 1):
    x, z = cells(g); a, b = z - Z0, x - X0; ok = lots[a, b] == n; a, b, x, z = a[ok], b[ok], x[ok], z[ok]
    lum = np.median(RGB[a, b].mean(1)); paved = lum < 138
    m = lots == n; s2 = np.array(g.minimum_rotated_rectangle.exterior.coords); e = np.diff(s2, axis=0)[np.argmax(np.hypot(*np.diff(s2, axis=0).T))]
    th = np.degrees(np.arctan2(e[1], e[0])) % 180; alongx = th < 45 or th > 135
    t = np.tan(np.radians(th if th < 90 else th - 180)) if alongx else 1 / np.tan(np.radians(th))
    pr, cr, sh = (x, z, t) if alongx else (z, x, t)            # rows run along pr; each bay stays square to the blocks and the row steps
    bay = np.floor_divide(pr, 5); off = np.rint(sh * (bay * 5 + 2)).astype(int); M = int(round(32 * np.sqrt(1 + sh * sh)))
    q = cr - off; q0 = int(np.percentile(q, 1)); v = (q - q0) % M; row = (q - q0) // M
    s = np.where(((pr % 5 == 0) & ((v < 10) | (v >= M - 10))) | ((v == 0) | (v == M - 1)) & False, WHITE, LOT if paved else "gravel")
    if not paved: s = np.where((v >= 10) & (v < M - 10), "coarse_dirt", "gravel")
    if len(x) < 400: s = np.where(pr % 5 == 0, WHITE, LOT) if paved else s
    full = np.empty((D, W), "<U16"); full[a, b] = s; put_ground(m, full)
    r = rng(osm(p), "cars"); fill = FULL.get(p["name"], .38 if len(x) < 12000 else .3)
    if n and len(x) < 60: continue
    ids = {}
    for bb, rr, side in {(int(i), int(j), int(k)) for i, j, k in zip(bay, row, np.where(v < 10, 0, np.where(v >= M - 10, 1, 2))) if k < 2}:
        ids[bb, rr, side] = 1
    blockf = {}
    for (bb, rr, side) in sorted(ids):
        zone = blockf.setdefault((bb // 9, rr), min(1.0, max(.05, fill + r.normal(0, .25))))
        if r.random() > zone: continue
        o = int(round(sh * (bb * 5 + 2))); c0 = q0 + rr * M + o + (0 if side == 0 else M - 10)
        P, Q = bb * 5 + 3, c0 + 5
        cx, cz = (P, Q) if alongx else (Q, P); i, j = cz - Z0, cx - X0
        hw, hd = (3, 5) if alongx else (5, 3)
        sl = np.s_[i - hd:i + hd, j - hw + 1:j + hw]
        if i < 9 or j < 9 or i > D - 9 or j > W - 9 or not m[sl].all() or taken[sl].any() or np.ptp(TOPG[sl]) > 1: continue
        dq = (1 if side else -1) * (1 if r.random() < .75 else -1)     # most back in, as people do in Japan
        car(cx + (0 if alongx else 0), cz, TOPG[sl].max(), *((0, dq) if alongx else (dq, 0)), r); CARS.append((cx, cz)); taken[sl] = True
# cars outside the mapped car parks, in the rows the photograph shows: from, to, one car every so many blocks
hp = lambda a, b, c, d: ((-1500 + a / 2, 350 + b / 2), (-1500 + c / 2, 350 + d / 2)); gp = lambda *q: tuple(pic([q[:2], q[2:]]))
ROWS = [hp(637, 690, 590, 850), hp(792, 710, 730, 820), hp(700, 880, 655, 980), hp(895, 800, 855, 855), hp(955, 870, 945, 890), hp(352, 345, 352, 450), hp(1000, 890, 1070, 940),
        gp(1278, 1050, 1430, 1300), gp(1335, 1000, 1362, 1140), gp(1675, 1258, 1822, 1258), gp(1752, 1100, 1812, 1150), gp(1400, 1170, 1405, 1215)]
rr = rng("yard cars"); ny = 0
for a, b in ROWS:
    a, b = np.array(a), np.array(b); n = max(int(np.abs(b - a).max() / 5.4), 1); alongz = abs(b[1] - a[1]) > abs(b[0] - a[0])
    for t in (np.arange(n) + .5) / n:
        cx, cz = np.rint(a + (b - a) * t).astype(int)
        if rr.random() < .15: continue
        dx, dz = ((1, 0) if alongz else (0, 1)); f = 1 if rr.random() < .7 else -1; dx, dz = dx * f, dz * f
        ex, ez = (6, 3) if alongz else (3, 6); w = np.s_[cz - ez - Z0:cz + ez - Z0, cx - ex - X0:cx + ex - X0]
        if not FREE[w].all() or on[w].any() or taken[w].any() or allk[w].any() or np.ptp(TOPG[w]) > 1: continue
        y = int(TOPG[w].max()); m = np.zeros((D, W), bool); m[w] = True; i_, j_ = np.nonzero(m & (TOPG < y)); L.put(j_ + X0, np.full(len(i_), y), i_ + Z0, ASPHALT); car(cx, cz, y, dx, dz, rr); taken[w] = True; ny += 1
print("cars in the yards", ny)
print("car parks", len(LOTS), "cars parked", len(CARS))

# a few on the public roads, keeping left
r = rng("traffic"); moving = 0
for n, (k, g) in enumerate(ROADS):
    if k not in ("secondary", "tertiary", "trunk", "primary") or n not in TREES: continue
    tr, q, c, t = TREES[n]
    for s in np.arange(40, g.length - 40, 1):
        if r.random() > .03: continue
        i = min(int(s * 2), len(c) - 1); ang = max(abs(t[i])); one = k == "trunk" or bool(pair[int(c[i, 1]) - Z0, int(c[i, 0]) - X0])
        if ang < .955: continue
        way = 1 if one or r.random() < .5 else -1; lane = HALF[k] / 2 * (-way if not one else r.choice([-1, 1])); nx, nz = -t[i, 1], t[i, 0]
        cx, cz = int(c[i, 0] + nx * lane), int(c[i, 1] + nz * lane); a, b = cz - Z0, cx - X0; sl = np.s_[a - 6:a + 7, b - 6:b + 7]
        in4 = np.s_[a - 3:a + 4, b - 3:b + 4]
        if not (0 < a < D and 0 < b < W) or not street[in4].all() or taken[sl].any() or CROSSED[sl].any() or np.ptp(TOPG[a - 5:a + 6, b - 5:b + 6][street[a - 5:a + 6, b - 5:b + 6]]) > 0: continue
        d = (int(np.sign(t[i, 0])) * way, 0) if abs(t[i, 0]) > .9 else (0, int(np.sign(t[i, 1])) * way)
        car(cx, cz, TOPG[in4].max(), *d, r); taken[sl] = True; moving += 1
print("cars on the road", moving)


# ---- walls and fences from the map
def path4(g):
    """The cells under a line, joined face to face, with the distance along it."""
    q, c, _ = samples(g); p = np.floor(c).astype(int); out = [tuple(p[0])]
    for a in p[1:]:
        u = out[-1]
        if tuple(a) == u: continue
        if a[0] != u[0] and a[1] != u[1]: out.append((int(a[0]), u[1]))
        out.append((int(a[0]), int(a[1])))
    return np.array(out)


nf = nw = 0
for p, g in SUR:
    if p["layer"] not in ("fence", "wall") or re.search("バリア|barrier", p["name"], re.I): continue
    for h in ([g] if g.geom_type == "LineString" else g.geoms):
        c = path4(h); x, z = c.T; ok = at(FREE, x, z) & ~at(on, x, z) & ~at(taken, x, z) & ~at(lots > 0, x, z); y = at(TOPG, x, z)
        near = at(nd.binary_dilation(on[max(z.min() - Z0 - 4, 0):z.max() - Z0 + 5, max(x.min() - X0 - 4, 0):x.max() - X0 + 5], iterations=1), x, z) if False else np.zeros(len(x), bool)
        x, z, y, i = x[ok], z[ok], y[ok], np.nonzero(ok)[0]
        if len(x) < 4: continue
        if p["layer"] == "wall":
            L.columns(x, z, y + 1, y + 2, "light_gray_concrete"); L.put(x, y + 3, z, "smooth_stone_slab[type=bottom]"); nw += len(x)
        else:
            post = i % 6 == 0; hi = np.maximum(y, np.maximum(np.roll(y, 1), np.roll(y, -1))) if len(y) > 2 else y; hi = np.where(hi > y + 3, y, hi)
            L.columns(x[~post], z[~post], y[~post] + 1, hi[~post] + 4, "iron_bars"); L.columns(x[post], z[post], y[post] + 1, hi[post] + 4, "prismarine_wall"); nf += len(x)
print("fence", nf, "wall", nw)

# ---- lamps and poles: by rule along the roads (guessed places), pylons where the map has them
blocked = ~FREE | on | taken | (lots > 0)
blocked |= race_strip()                                              # between the barriers, or close behind one
_o = np.isin(OWNER, (OWN["track"], OWN["pit"]))                       # nor on the track's or the pits' ground, nor any column they build in, the arm included
for _n in ("track", "pits"):
    _t = os.path.join(DATA, "layers", _n + ".npz")
    if os.path.exists(_t): _d = np.load(_t); _i, _j = _d["z"].astype(int) - Z0, _d["x"].astype(int) - X0; _k = (_i >= 0) & (_i < D) & (_j >= 0) & (_j < W); _o[_i[_k], _j[_k]] = True
blocked |= nd.binary_dilation(_o, np.ones((9, 9), bool))
STAND = []


def verge(c, n, h, lo=1, hi=7):
    """The first free cell beside a road, outwards."""
    for k in np.arange(h + lo, h + hi, .5):
        x, z = int(np.floor(c[0] + n[0] * k)), int(np.floor(c[1] + n[1] * k)); i, j = z - Z0, x - X0
        if 3 < i < D - 3 and 3 < j < W - 3 and not blocked[i, j] and KIND[i, j] not in (CLS["building"], CLS["water"]) and all((x - a) ** 2 + (z - b) ** 2 > 200 for a, b in STAND[-400:]): return x, z
    return None


def lamp(x, z, nx, nz, high=14):
    y = int(at(TOPG, x, z)); L.columns(x, z, y + 1, y + high, "andesite_wall"); L.put(x, y + 1, z, "polished_andesite")
    dx, dz = (int(np.sign(-nx)), 0) if abs(nx) > abs(nz) else (0, int(np.sign(-nz)))
    L.put(x, y + high + 1, z, "smooth_stone")
    for a in (1, 2, 3): L.put(x + a * dx, y + high + 1, z + a * dz, "smooth_stone_slab[type=top]" if a < 3 else "sea_lantern")


def pole(x, z, nx, nz, r):
    y = int(at(TOPG, x, z)); L.columns(x, z, y + 1, y + 21, "stone_brick_wall"); L.put(x, y + 1, z, "stone_bricks")
    dx, dz = (1, 0) if abs(nx) > abs(nz) else (0, 1)
    for h, w in ((20, 2), (17, 1)):
        for a in range(-w, w + 1): L.put(x + a * dx, y + h, z + a * dz, "polished_blackstone_wall" if a else "stone_bricks")
    if r.random() < .3: L.box(x + dz, y + 14, z + dx, x + dz, y + 15, z + dx, "smooth_stone")


count = dict(lamp=0, pole=0)
for n, (k, g) in enumerate(ROADS):
    if n not in TREES or k in ("steps", "path", "track", "trunk_link") or (k == "footway" and g.length < 120) or g.length < 60: continue
    q, c, t = TREES[n][1:]; r = rng("furniture", n); step = dict(trunk=80, service=90, footway=70).get(k, 70)
    for m, s in enumerate(np.arange(20, g.length - 10, step / 2)):
        i = min(int(s * 2), len(c) - 1); side = 1 if (m // 2) % 2 else -1; poles = m % 2 and k in ("secondary", "tertiary", "unclassified", "residential")
        if m % 2 and not poles: continue
        if poles: side = 1
        nx, nz = -t[i, 1] * side, t[i, 0] * side; v = verge(c[i], (nx, nz), HALF[k])
        if not v: continue
        a = int(c[i, 1]) - Z0, int(c[i, 0]) - X0
        if not (0 <= a[0] < D and 0 <= a[1] < W) or RID[a] != n: continue
        STAND.append(v); blocked[v[1] - Z0, v[0] - X0] = True
        if poles: pole(*v, nx, nz, r); count["pole"] += 1
        else: lamp(*v, nx, nz, 9 if k == "footway" else 14 if k != "trunk" else 18); count["lamp"] += 1
print(count)


def beam(a, b, block):
    a, b = np.array(a, float), np.array(b, float); n = int(np.abs(b - a).max() * 3) + 2
    p = np.rint(a + (b - a) * np.linspace(0, 1, n)[:, None]).astype(int); out = [tuple(p[0])]
    for q in p[1:]:
        c = list(out[-1])
        while tuple(c) != tuple(q):
            k = max(range(3), key=lambda i: abs(q[i] - c[i])); c[k] += 1 if q[k] > c[k] else -1; out.append(tuple(c))
    o = np.array(out); L.put(*o.T, block)


txt = open(os.path.join(ROOT, "data/heights/suzuka/noribento-suzuka-3d/data/suzuka-power.ts")).read()
nt = 0
for e, n in re.findall(r'"en":\[(-?[\d.]+),(-?[\d.]+)\]\}', txt.split("OSM_POWER_LINES")[0]):
    e, n = float(e), float(n); lat = 34.844581633720921 + np.degrees(n / 6378137); lon = 136.53282038953489 + np.degrees(e / 6378137 / np.cos(np.radians(34.844581633720921)))
    x, z = (int(round(float(v))) for v in blocks(*kit._T.transform(lon, lat)))
    if not (X0 + 12 < x < X0 + W - 12 and Z0 + 12 < z < Z0 + D - 12): continue
    sl = np.s_[z - 9 - Z0:z + 10 - Z0, x - 9 - X0:x + 10 - X0]
    if not LAND[sl].all() or on[sl].any() or np.isin(OWNER[sl], (1, 2, 3, 4, 5, 7)).any(): print("pylon left out at", x, z); continue
    g0 = int(TOPG[sl].min()); hgt = 72; leg = "light_gray_concrete"; half_at = lambda h: 8 - 6.4 * min(h / 56, 1)
    for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
        beam((x + a * 8, g0 - 1, z + b * 8), (x + a * 1.6, g0 + 56, z + b * 1.6), leg); beam((x + a * 1.6, g0 + 56, z + b * 1.6), (x + a * 1.6, g0 + hgt, z + b * 1.6), leg)
    lev = [0, 14, 26, 36, 45, 53, 60, 66, 72]
    for lo, hi in zip(lev, lev[1:]):
        p, q = half_at(lo), half_at(hi)
        for a, b, c, d in ((-1, -1, 1, -1), (1, -1, 1, 1), (1, 1, -1, 1), (-1, 1, -1, -1)):
            beam((x + a * q, g0 + hi, z + b * q), (x + c * q, g0 + hi, z + d * q), leg); beam((x + a * p, g0 + lo, z + b * p), (x + c * q, g0 + hi, z + d * q), leg)
    for h, w in ((54, 13), (62, 11), (70, 9)):
        beam((x - w, g0 + h, z), (x + w, g0 + h, z), leg)
        for s in (-w, w, -w + 5, w - 5): L.columns(x + s, z, g0 + h - 3, g0 + h - 1, "white_stained_glass")
        L.box(x - 2, g0 + h, z - 1, x + 2, g0 + h, z + 1, leg)
    TOPG[sl] = TOPG[sl]; taken[sl] = True; nt += 1
print("pylons", nt)

np.save(os.path.join(DATA, "town_under.npy"), UNDER); np.save(os.path.join(DATA, "town_ground.npy"), TOPG.astype("int16")); np.save(os.path.join(DATA, "town_taken.npy"), on | taken | (lots > 0))
np.save(os.path.join(DATA, "park_top.npy"), TOP.astype("int16")); np.save(os.path.join(DATA, "park_ext.npy"), EXT)          # the park's raised ground, for land.py
np.save(os.path.join(DATA, "town_streets.npy"), np.where(street, 2, np.where(on, 1, 0)).astype("uint8"))
if __name__ == "__main__":
    L.save()
    v = np.where(on, TOPG, -999); worst = max(int(np.abs(np.where((v > -999) & (np.roll(v, 1, a) > -999), v - np.roll(v, 1, a), 0)).max()) for a in (0, 1))
    print("largest step between neighbouring cells of road or path:", worst)
