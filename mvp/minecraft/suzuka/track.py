"""Suzuka's `track` layer: everything between the barriers, the barriers, and the kart track's surface.

Reads the site plan and the maps, writes data/minecraft/suzuka/layers/track.npz. Half-metre blocks; see BRIEF.md and kit.py.
Ideas on the order of the strip (surface, lines, kerbs, grid) follow app/generators/circuit/strip.py.
"""
import os, re, sys
import numpy as np
from affine import Affine
from rasterio.features import rasterize
from scipy import ndimage as nd
from scipy.sparse import diags
from scipy.optimize import lsq_linear
from scipy.spatial import cKDTree
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "heights"))
from kit import CLS, OWN, ROOT, Layer, Site, features
import ts_literals

# ---------------------------------------------------------------- blocks
ASPHALT, RUBBER, WHITE, RED = "smooth_basalt", "polished_basalt", "white_concrete", "nether_wart_block"      # race track only
TARMAC, SIDE_ROAD, FRESH = "cyan_terracotta", "polished_deepslate", "gray_concrete"     # run-off; motorcycle, kart and pit roads; new asphalt in Spoon
GREEN, DRY, TURF = "waxed_oxidized_copper", "stripped_birch_wood", "grass_block"            # DRY is land.py's dormant turf
GRAVEL = ("mushroom_stem", "light_gray_concrete_powder", "gravel"), (0.45, 0.45, 0.10)       # grain by grain, close in tone: a warm light grey-tan, near the real beds in sunlight
OFFWHITE, APRON = "smooth_quartz", "polished_andesite"
LAP = 5807

S = Site(); L = Layer("track", "adamsapple"); ln = S.line
X0, Z0, W, D = S.x0, S.z0, S.w, S.d
F = features(); by = {p["id"]: (p, g) for p, g in F}
of = lambda l, f=lambda p: True: [g for p, g in F if p["layer"] == l and f(p)]
A = Affine(1, 0, X0, 0, 1, Z0)
ras = lambda gs, touch=False: rasterize([(g, 1) for g in gs], out_shape=(D, W), transform=A, all_touched=touch, dtype="uint8") > 0
rng = np.random.default_rng(5)

def noise(cell, seed):
    n = np.random.default_rng(seed).normal(size=(D // cell + 3, W // cell + 3)); n = nd.gaussian_filter(n, 1)
    return nd.zoom(n / n.std(), cell, order=1)[:D, :W]

# ---------------------------------------------------------------- the ground's plan
top, cls, own = (np.asarray(getattr(S, n)) for n in ("top", "cls", "own")); top = top.astype("int32")
# Spoon's paved infield runs on to its wall; the map's shape cuts it off with a straight line through the painted name (photograph)
from shapely.geometry import Polygon
SPOON = Polygon([(-2352, 1904), (-2340, 1916), (-2300, 1929), (-2250, 1934), (-2200, 1927), (-2180, 1915), (-2115, 1892), (-2060, 1875), (-2020, 1860), (-1985, 1845), (-1988, 1822), (-2000, 1798)])
own, cls = own.copy(), cls.copy(); m = ras([SPOON]) & (own == 0); own[m] = 1; cls[m] = CLS["runoff_asphalt"]; print("Spoon's infield: free ground taken,", int(m.sum()), "columns")
# the plan gives the track only a rim round each thing; the ground between road and barrier belongs to the strip as well
wallmask = ras([g.buffer(1.5) for p, g in F if p["layer"] == "barrier"], True); road_ = ras([g for p, g in F if p["layer"] == "track_surface"]); quads = []
j = np.arange(0, len(ln["lap"]) + 4, 4) % len(ln["lap"])
for side in (1, -1):
    out = np.full(len(j), np.nan); past = np.zeros(len(j), bool); live = np.ones(len(j), bool)
    for r in np.arange(2, 60, 0.4):
        x, z = ln["x"][j] + 2 * side * r * ln["nx"][j], ln["z"][j] + 2 * side * r * ln["nz"][j]; zi, xi = np.floor(z).astype(int) - Z0, np.floor(x).astype(int) - X0
        on = road_[zi, xi]; live &= ~(on & past & ~ln["level"][j]); past |= ~on; hit = live & wallmask[zi, xi] & past; out[hit] = r; live &= ~hit
    e = np.c_[ln["x"][j] + 2 * side * out * ln["nx"][j], ln["z"][j] + 2 * side * out * ln["nz"][j]]; c = np.c_[ln["x"][j], ln["z"][j]]
    for a in range(len(j) - 1):
        if np.isfinite(out[a:a + 2]).all() and not ln["level"][j[a]] and abs(out[a] - out[a + 1]) < 6: quads.append(Polygon([c[a], e[a], e[a + 1], c[a + 1]]).buffer(0.3))
m = ras([q for q in quads if q.is_valid]) & (own == 0); own[m] = 1; print("between road and barriers: free ground laid,", int(m.sum()), "columns")
mine = own == OWN["track"]
low = np.flatnonzero(~ln["level"]); lowtree = cKDTree(np.c_[ln["x"][low], ln["z"][low]])
yline = ln["y"].copy(); i = np.flatnonzero((ln["lap"] > 1666.9) & (ln["lap"] <= 1671.9)); yline[i] = yline[i[-1] + 2]    # one short step back up, taken out

def near(x, z, tree=lowtree, ids=low):
    """Index on the lap and metres left of it for places on the ground level."""
    d, k = tree.query(np.c_[np.asarray(x, float).ravel() + 0.5, np.asarray(z, float).ravel() + 0.5], workers=-1); k = ids[k]
    return k, ((np.asarray(x).ravel() + 0.5 - ln["x"][k]) * ln["nx"][k] + (np.asarray(z).ravel() + 0.5 - ln["z"][k]) * ln["nz"][k]) / 2

pit_lane = by["pit_lane_area-1"][1]
tr0 = ras([g for p, g in F if p["layer"] == "track_surface" and p["level"] == 0]); tr1 = ras([g for p, g in F if p["layer"] == "track_surface" and p["level"] == 1])
xs, zs = np.arange(W) + X0, np.arange(D) + Z0
apron = np.zeros((D, W), bool)                                            # the crew's apron up to the garages: nobody's ground, laid here so that the lane has one surface
zz, xx = np.nonzero((own == OWN["pit"])[:, :]); 
for x in range(-60, 692):
    c = own[36 - Z0:62 - Z0, x - X0]; k = np.flatnonzero(c != 0); k = k[k > 0]
    c = np.where(c == OWN["road"], 0, c); free = np.flatnonzero(c == 0)
    if len(free) and len(np.flatnonzero(c == OWN["pit"])): apron[36 - Z0 + free[free < np.flatnonzero(c == OWN["pit"])[0]], x - X0] = True
work = mine | apron
zi, xi = np.nonzero(work); kk, lat = near(xi + X0, zi + Z0)
LAPK = np.zeros((D, W), "int32"); LAPK[zi, xi] = kk
LATM = np.full((D, W), np.nan, "float32"); LATM[zi, xi] = lat
YL = np.zeros((D, W), "int32"); YL[zi, xi] = yline[kk]
HL = np.zeros((D, W), "float32"); HL[zi, xi] = ln["h"][kk]
lapm = ln["lap"][LAPK]

kerbs = [(p, g) for p, g in F if p["layer"] == "kerb"]
KERB = np.zeros((D, W), "uint8")
for n, (p, g) in enumerate(kerbs, 1): KERB[ras([g]) & mine & ~tr0] = n
pit = (cls == CLS["pit"]) & mine
# the strip between the track and the pit lane (wall and its walkway) is paved too
wallstrip = mine & ~tr0 & ~pit & (np.abs(xs - 225)[None, :] < 535) & (zs[:, None] > 0) & (zs[:, None] < 30) & (LATM < 0)
gravel = cls == CLS["gravel"]; gravel &= mine
tar = (cls == CLS["runoff_asphalt"]) & mine
green = (cls == CLS["runoff_green"]) & mine
kart = cls == CLS["kart"]; kart_in = kart & mine
verge = mine & ~(tr0 | (KERB > 0) | pit | wallstrip | gravel | tar | green | kart_in)
# real aprons and service roads between the barriers: grey in the photograph and at least 3 m wide
grey = verge & np.isin(cls, [CLS[n] for n in ("parking", "paved", "road", "path", "building", "stand")])
core = nd.distance_transform_edt(grey) > 3.2
grey = grey & (nd.distance_transform_edt(~core) < 3.8)
Y = top.copy(); Y[tr0 | (KERB > 0) | pit | wallstrip | apron] = YL[tr0 | (KERB > 0) | pit | wallstrip | apron]
m = pit & (xs[None, :] < -200); Y[m] = np.where(np.abs(top - YL) <= 1, top, np.clip(top, YL - 2, YL))[m]

# the kart track and the motorcycle roads: an even height along each road instead of the hill's contour edges
karts = [(p, g) for p, g in F if p["layer"] == "other_track"]
g = by["other_track-1"][1]; KS = np.arange(0, g.length, 1.0); KQ = np.array([g.interpolate(v).coords[0] for v in KS])
prof = nd.gaussian_filter1d(nd.uniform_filter(top.astype("float32"), 5)[(KQ[:, 1] - Z0).astype(int), (KQ[:, 0] - X0).astype(int)], 9, mode="nearest")
south = kart & ~mine & (own == 0); zk, xk = np.nonzero(south); dk, KK = cKDTree(KQ).query(np.c_[xk + X0 + .5, zk + Z0 + .5])
KOK = dk < 11; ky = np.rint(prof[KK]).astype(int); tk = top[zk, xk]; ok2 = KOK & (np.abs(ky - tk) <= 2); Y[zk[ok2], xk[ok2]] = ky[ok2]
# ---------------------------------------------------------------- surfaces
surf = np.full((D, W), "", dtype="U40")
rgb = np.stack([nd.gaussian_filter(np.asarray(S.rgb[..., c]).astype("float32"), 3) for c in range(3)])
exg = (2 * rgb[1] - rgb[0] - rgb[2]) / (rgb.sum(0) + 1)
edge0 = nd.distance_transform_edt(~tr0)
# cut very short and dry in early April (photos 14, 33, 34, 41, 44): straw, most of all beside the road, with clear green patches
z_ = lambda v: (v - v[verge].mean()) / v[verge].std()
wet_ = 0.8 * z_(nd.gaussian_filter(exg, 4)) + 0.6 * noise(24, 11) + 0.35 * noise(8, 13) - 1.6 * np.exp(-edge0 / 7) + 0.10 * noise(3, 14)
cut = np.percentile(wet_[verge], 69); dry = wet_ < cut; worn = wet_ < np.percentile(wet_[verge], 0.8)
surf[verge] = TURF; surf[verge & dry] = DRY; surf[verge & worn] = "coarse_dirt"; surf[grey] = TARMAC
gd = nd.distance_transform_edt(gravel); soft = gravel & (gd + 0.7 * noise(4, 12) < 1.1) & nd.binary_dilation(verge & ~grey, iterations=3)
surf[gravel] = np.random.default_rng(8).choice(GRAVEL[0], size=int(gravel.sum()), p=GRAVEL[1]); surf[soft] = "coarse_dirt"
over = ras([g.buffer(10) for p, g in F if p["layer"] == "structure" and p["kind"] in ("tunnel", "bridge")]); surf[over & (surf == "gravel")] = "andesite"      # nothing that falls over the ways under the track
surf[tar | wallstrip] = TARMAC; surf[green] = GREEN; surf[kart_in] = SIDE_ROAD; surf[south] = FRESH
surf[pit] = SIDE_ROAD
surf[tr0] = ASPHALT
spoon = ras([by["runoff-12"][1], SPOON]) & mine & ~tr0; surf[spoon] = FRESH

def paint(mask, block): surf[mask] = block

def ground_text(cx, cz, d, height, text, block, on, stretch=1.0):
    """Lettering on the ground: reads along d, `height` blocks tall, centred at (cx, cz)."""
    from PIL import Image, ImageDraw, ImageFont
    f = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", 200, index=1); l, t, r, b = f.getbbox(text)
    im = Image.new("L", (r - l, b - t)); ImageDraw.Draw(im).text((-l, -t), text, font=f, fill=255); a = np.asarray(im) > 127
    d = np.asarray(d, float) / np.hypot(*d); up = np.array([d[1], -d[0]]); k = height / a.shape[0]; w = a.shape[1] * k * stretch
    r = int(max(w, height)) + 2; Z, X = np.mgrid[int(cz) - r:int(cz) + r, int(cx) - r:int(cx) + r]
    u, v = (X + .5 - cx) * d[0] + (Z + .5 - cz) * d[1] + w / 2, height / 2 - ((X + .5 - cx) * up[0] + (Z + .5 - cz) * up[1])
    ok = (u >= 0) & (u < w) & (v >= 0) & (v < height); hit = np.zeros_like(ok)
    hit[ok] = a[np.minimum((v[ok] / k).astype(int), a.shape[0] - 1), np.minimum((u[ok] / k / stretch).astype(int), a.shape[1] - 1)]
    zi, xi = Z[hit] - Z0, X[hit] - X0; m = on[zi, xi]; surf[zi[m], xi[m]] = block

# Spoon's paved infield carries the circuit's emblem and name, white on black: taken straight from the photograph
bright = np.asarray(S.rgb).min(2).astype("float32"); inner = nd.distance_transform_edt(spoon) > 14
em = spoon & inner & (nd.gaussian_filter(bright, 0.6) > 150) & (xs[None, :] > -2350) & (xs[None, :] < -2135) & (zs[:, None] > 1740) & (zs[:, None] < 1897)
lab, n = nd.label(em, np.ones((3, 3))); size = np.bincount(lab.ravel()); em &= size[lab] > 60
surf[em] = OFFWHITE
# the painted run-off inside the chicane: green, with the two red Astemo boards of the photograph
chic = ras([by["runoff-8"][1]]) & mine & ~tr0 & ~(KERB > 0); 
grow = (verge | chic) & (xs[None, :] > -580) & (xs[None, :] < -478) & (zs[:, None] > 290) & (zs[:, None] < 385); lab, n = nd.label(grow)      # up to the white lines all round
chic = lab == np.bincount(lab[chic]).argmax(); surf[chic] = GREEN
for a, b in (((-487, 326), (-532, 310)), ((-529, 316), (-550, 362))):
    a, b = np.array(a, float), np.array(b, float); d = (b - a) / np.hypot(*(b - a)); m = (a + b) / 2
    u = (xs[None, :] + .5 - m[0]) * d[0] + (zs[:, None] + .5 - m[1]) * d[1]; v = (xs[None, :] + .5 - m[0]) * d[1] - (zs[:, None] + .5 - m[1]) * d[0]
    band = chic & (np.abs(u) < np.hypot(*(b - a)) / 2) & (np.abs(v) < 5); surf[band] = "red_concrete"
    ground_text(m[0], m[1], d, 7, "Astemo", OFFWHITE, band)

# ---- the rubbered line: the smoothest path the road allows
def reach(i, side):
    lo = np.zeros(len(i)); alive = np.ones(len(i), bool)
    for r in np.arange(0.5, 12, 0.25):
        x, z = ln["x"][i] + 2 * side * r * ln["nx"][i], ln["z"][i] + 2 * side * r * ln["nz"][i]
        alive &= (tr0 | tr1)[np.floor(z).astype(int) - Z0, np.floor(x).astype(int) - X0]; lo[alive] = r
    return lo
st = np.arange(0, len(ln["lap"]), 16); n = len(st); lapst = ln["lap"][st]
left, right = reach(st, 1) - 1.4, reach(st, -1) - 1.4
right[(lapst > 405) & (lapst < 625)] = np.minimum(right[(lapst > 405) & (lapst < 625)], 5.0)          # keep off the pit exit lane
left, right = np.maximum(left, 0.4), np.maximum(right, 0.4)
P = np.c_[ln["x"][st], ln["z"][st]] / 2; N = np.c_[ln["nx"][st], ln["nz"][st]]
D2 = diags([1, -2, 1, 1, 1], [-1, 0, 1, n - 1, -(n - 1)], shape=(n, n)).tocsr()
M = __import__("scipy.sparse", fromlist=["vstack"]).vstack([D2 @ diags(N[:, 0]), D2 @ diags(N[:, 1]), 0.004 * diags(np.ones(n))]).tocsr()
sol = lsq_linear(M, -np.r_[D2 @ P[:, 0], D2 @ P[:, 1], np.zeros(n)], bounds=(-right, left), tol=1e-9, max_iter=200).x
line_lat = np.interp(ln["lap"], np.r_[lapst, LAP], np.r_[sol, sol[0]])
nz0 = np.nonzero(tr0)
surf[tr0 & (np.abs(LATM - line_lat[LAPK]) < 1.25) & (nd.distance_transform_edt(tr0) > 1.8)] = RUBBER

# ---- white edge lines, with their gaps where lanes leave and join
cross = nd.binary_erosion(np.pad(tr0 | (tr1 & (np.abs(top - 98) < 1)), 1), nd.generate_binary_structure(2, 1))[1:-1, 1:-1]
inside_low = nd.binary_erosion(tr0, nd.generate_binary_structure(2, 1))
ends = ((lapm > 4880) & (lapm < 4970)); edge = tr0 & np.where(ends, ~cross, ~inside_low)
gaps = [(-1, 3171, 3187), (-1, 3273, 3289), (1, 5390, 5405), (1, 5490, 5502), (-1, 5376, 5390), (-1, 4393, 4408), (-1, 4595, 4612), (-1, 1876, 1892), (1, 4185, 4215)]
for side, a, b in gaps: edge &= ~((np.sign(LATM) == side) & (lapm > a) & (lapm < b))
surf[edge] = WHITE

def across(lap, tol=0.5, on=tr0, upper=False):
    """The cells of a line square across the road at `lap`."""
    i = int(round(lap * 4)) % len(ln["lap"]); x, z = ln["x"][i], ln["z"][i]; tx, tz = -ln["nz"][i], ln["nx"][i]
    u = (xs[None, :] + .5 - x) * tx + (zs[:, None] + .5 - z) * tz; v = (xs[None, :] + .5 - x) * ln["nx"][i] + (zs[:, None] + .5 - z) * ln["nz"][i]
    return on & (np.abs(u) <= tol) & (np.abs(v) < 40), u, v
def stripe(lap, block=WHITE, dash=0, tol=0.5):
    m, u, v = across(lap, tol)
    if dash: m = m & (np.floor(v / dash).astype(int) % 2 == 0)
    surf[m] = block

for p, g in F:
    if p["layer"] == "timing_line" and p["kind"] not in ("finish", "start"):
        m, u, v = across(p["lap_m"])
        if p["kind"] == "straight_mode": m &= edge0 < 1; m &= nd.distance_transform_edt(tr0) < 5      # two short marks at the road's edges
        elif p["kind"] in ("sector", "speed_trap", "overtake_activation"): m &= np.floor(v / 2).astype(int) % 2 == 0
        surf[m] = "yellow_concrete" if p["kind"] == "overtake_detection" else WHITE
for n in (2, 3): surf[ras([by[f"marking-{n}"][1].buffer(0.55)], True) & (tr0 | kart_in) & ~edge] = WHITE
ex = ras([by["marking-1"][1].buffer(0.55)]) & tr0; surf[ex] = WHITE
# finish: a chequered band (photo 30); start: SUZUKA CIRCUIT, a white line, then a red one 2 m back (photos 8 and 28)
for r in range(3): 
    m = tr0 & (xs[None, :] == r - 1); surf[m & ((zs[:, None] + r) % 2 == 0)] = WHITE; surf[m & ((zs[:, None] + r) % 2 == 1)] = "black_concrete"
surf[tr0 & (xs[None, :] == 602)] = WHITE; surf[tr0 & (xs[None, :] == 598) & ~edge] = "red_concrete"
ROADTEXT = [(606, 0, (0, -1), "SUZUKA"), (613, 0, (0, -1), "CIRCUIT")]            # letters need three blocks each, so the name takes two lines
# 22 grid boxes, 8 m apart: pole on the left (photos 8 and 28); yellow front, white sides
GRID = [(594 - 16 * k, -7 if k % 2 == 0 else 6) for k in range(22)]
for x, z in GRID:
    surf[z - 3 - Z0:z + 4 - Z0, x - X0] = "yellow_concrete"
    for q in (z - 3, z + 3): surf[q - Z0, x - 8 - X0:x - X0] = WHITE

# ---- kerbs: each its own blocks
# id: (blocks of one colour along the lap, colours inside, colours outside or None, raised)
K = {n: (1.0, (RED, WHITE), None, 0) for n in range(1, 33)}
K.update({1: (1.5, (WHITE, RED), (GREEN, GREEN), 0), 2: (1.5, (WHITE, RED), (GREEN, WHITE), 0),              # wide exit kerbs with green behind (T1, T2)
          3: (1.5, (RED, WHITE), None, 0), 5: (1.0, (RED, WHITE), None, 0), 6: (1.5, (RED, WHITE), None, 0),
          7: (1.0, (GREEN, WHITE), None, 0), 10: (1.0, (GREEN, WHITE), None, 0),                               # green and white tails of the S curve exits (photo 32)
          8: (1.5, (RED, WHITE), None, 0), 9: (2.0, (RED, WHITE), None, 0), 11: (1.5, (RED, WHITE), None, 0), 12: (1.0, (RED, WHITE, GREEN), None, 0),
          13: (1.0, (RED, WHITE), None, 0), 14: (1.5, (RED, WHITE), (GREEN, GREEN), 0),
          15: (1.0, (RED, WHITE), None, 1), 16: (1.5, (WHITE, RED), (GREEN, WHITE), 1),                        # the second Degner's higher, double kerb (kerbs-1, kerbs-2)
          17: (1.5, (RED, WHITE), None, 0), 18: (1.0, (RED, WHITE), None, 0), 19: (1.0, (RED, WHITE), (GREEN, GREEN), 0),   # hairpin: red and white; the exit with green (photo 45)
          20: (2.0, (RED, WHITE), None, 0), 21: (1.5, (RED, WHITE), None, 0), 22: (1.0, (WHITE, RED), (GREEN, GREEN), 0), 23: (1.5, (RED, WHITE), None, 0),
          24: (1.0, (WHITE, RED), (GREEN, GREEN), 0), 25: (2.0, (RED, WHITE), None, 0), 26: (1.5, (WHITE, RED), (GREEN, GREEN), 0),
          27: (1.0, (RED, WHITE), None, 1), 28: (1.0, (RED, WHITE), None, 1), 29: (1.0, (RED, WHITE), (GREEN, WHITE), 0)})
RAISE = np.full((D, W), "", dtype="U40")
SLAB = {RED: "red_nether_brick_slab", WHITE: "quartz_slab", GREEN: "waxed_oxidized_cut_copper_slab"}
for n, (step, ins, outs, up) in K.items():
    zi, xi = np.nonzero(KERB == n)
    if not len(zi): print("kerb", n, "has no ground"); continue
    lap, d = lapm[zi, xi], edge0[zi, xi]
    if n >= 30:                                                           # the motorcycle chicane's: along their own length
        c = np.c_[xi, zi] - np.mean(np.c_[xi, zi], 0); lap = c @ np.linalg.svd(c, full_matrices=False)[2][0] / 2 + 100
    t = np.floor(lap / step).astype(int); b = np.array(ins)[t % len(ins)]
    if outs:
        far = d > 2.1; b = np.where(far, np.array(outs)[t % len(outs)], b)
    surf[zi, xi] = b
    if up:                                                                # half a block up along its outer side
        o = d > (2.1 if outs else 1.1); RAISE[zi[o], xi[o]] = [SLAB[v] for v in b[o]]

# ---- pit lane: fast lane, working lane, apron; half slabs where the road steps, so there is no full step
surf[apron] = APRON
zg = np.broadcast_to(zs[:, None], (D, W)); xg = np.broadcast_to(xs[None, :], (D, W))
straight = (pit | apron) & (xg > -160) & (xg < 716)
surf[straight & (zg >= 39)] = APRON
def pl(m, b): surf[(pit | apron) & m] = b
pedge = pit & ~nd.binary_erosion(pit | apron | tr0 | (wallstrip & (xg > 760)), nd.generate_binary_structure(2, 1)); surf[pedge] = OFFWHITE
pl(straight & (zg == 31) & ((xg // 6) % 2 == 0), OFFWHITE)                 # fast lane | working lane, dashed 3 m
pl(straight & (zg == 38), OFFWHITE)
for c in (78.5, 52.5, 33.5, 7.5, 5795.5, 5769.5, 5750.5, 5724.5, 5705.5, 5679.5, 5660.5, 5634.5):       # 12 blocks of 4 pits, 4.75 m each (the 2009 plan)
    m = c + 240 - (LAP if c > 3000 else 0)
    for q in range(5): pl((xg == int(round(2 * (m - 9.5 + 4.75 * q)))) & (zg > 38) & (zg < 46), OFFWHITE)
    x = int(round(2 * m)); pl((xg == x + 5) & (zg >= 40) & (zg <= 44), "yellow_concrete")                # where the car stops
for x in (-59, 840): surf[(pit | (tr0 & (LATM < -8) & (xg > 800))) & (xg == x)] = OFFWHITE               # the speed limit starts and ends
surf[pit & (xg >= 748) & (xg <= 749)] = OFFWHITE                             # pit exit line
nose = (wallstrip | tr0 | pit) & (xg > 750) & (xg < 806) & (zg > 14) & (zg < 21) & (zg - 14 < (806 - xg) / 8); surf[nose & ((xg + zg) % 8 < 4)] = "yellow_concrete"
for q in range(3): m = pit & (xg == q - 1) & (zg > 16) & (zg < 39); surf[m] = np.where((zg + q) % 2 == 0, OFFWHITE, "black_concrete")[m]      # the finish line runs on across the pit lane
v = np.where(pit | apron, Y, -999); f = nd.maximum_filter(v, 13)
half = (pit | apron) & (f > Y)                                             # a half slab for 3 m before every step

# ---- the kart track's edges and kerbs
ke = south & ~nd.binary_erosion(kart, nd.generate_binary_structure(2, 1)); surf[ke] = OFFWHITE
t = np.gradient(nd.gaussian_filter1d(KQ, 3, axis=0), axis=0); a = np.unwrap(np.arctan2(t[:, 1], t[:, 0])); curve = np.abs(nd.gaussian_filter1d(np.gradient(a), 4)) > 0.02
kd = nd.distance_transform_edt(kart); m = KOK & curve[KK] & (kd[zk, xk] <= 2.3)
surf[zk[m], xk[m]] = np.where((KS[KK[m]] // 3).astype(int) % 2 == 0, "red_concrete", "white_wool")

# ---------------------------------------------------------------- lay the ground
place = (mine | south) & (surf != "")
place |= apron
for_dirt = place & (surf == DRY)
zi, xi = np.nonzero(place); x, z, y, t, b = xi + X0, zi + Z0, Y[zi, xi], top[zi, xi], surf[zi, xi]
L.columns(x[y > t], z[y > t], t[y > t], y[y > t] - 1, np.where((pit | wallstrip | apron)[zi, xi][y > t], "smooth_stone", "dirt"))
L.columns(x[y < t], z[y < t], y[y < t] + 1, t[y < t], "air")
L.put(x, y, z, b)
m = half & (surf != ""); zi, xi = np.nonzero(m)
HALF = {SIDE_ROAD: "polished_deepslate_slab", APRON: "polished_andesite_slab", OFFWHITE: "smooth_quartz_slab", "yellow_concrete": "bamboo_slab", TARMAC: "polished_deepslate_slab"}
L.put(xi + X0, Y[zi, xi] + 1, zi + Z0, np.array([HALF.get(v, "polished_deepslate_slab") for v in surf[zi, xi]]))
zi, xi = np.nonzero(RAISE != ""); L.put(xi + X0, Y[zi, xi] + 1, zi + Z0, RAISE[zi, xi])

# ---- the upper road over the crossover: one block thick, with its lines; rage builds what carries it
YU = 98
hi = np.flatnonzero((ln["lap"] > 4870) & (ln["lap"] < 4980)); hitree = cKDTree(np.c_[ln["x"][hi], ln["z"][hi]])
deck = ras([by["structure-7"][1].buffer(12)], True); zi, xi = np.nonzero(deck); kd_, ld = near(xi + X0, zi + Z0, hitree, hi)
road = tr1[zi, xi]; keep = (np.abs(ld) < 11.4) & (ln["lap"][kd_] > 4893) & (ln["lap"][kd_] < 4957) & (top[zi, xi] <= YU)
join1 = nd.binary_erosion(tr1 | (tr0 & (top == YU) & (YL == YU)), nd.generate_binary_structure(2, 1))[zi, xi]
b = np.where(road, ASPHALT, TARMAC).astype("U40"); b[road & (np.abs(ld - line_lat[kd_]) < 1.25)] = RUBBER; b[road & ~join1] = WHITE
skip = tr0[zi, xi] & (YL[zi, xi] == YU); keep &= ~skip
L.put(xi[keep] + X0, YU, zi[keep] + Z0, b[keep]); DECK = np.zeros((D, W), bool); DECK[zi[keep], xi[keep]] = True

# ---------------------------------------------------------------- barriers
T = ts_literals.Reader(re.sub(r"\bP\((\[\[.*?\]\])\)", r"\1", open(os.path.join(ROOT, "data/heights/suzuka/noribento-suzuka-3d/data/suzuka-barriers-spec.ts")).read()))
RUNS = T.const("BARRIERS"); POSTS = T.const("MARSHAL_POSTS")
def run_at(lap, side):
    s = (lap - 240) % LAP; best = None
    for r in RUNS:
        a, b = r["sRange"]
        if (1 if r["side"] > 0 else -1) == side and ((a <= s <= b) if a <= b else (s >= a or s <= b)): best = r if best is None or r["kind"] != "fence" else best
    return best, s

def dense(g, step=0.25):
    n = max(int(g.length / step), 2); return np.array([g.interpolate(v).coords[0] for v in np.linspace(0, g.length, n)])

def cells4(P):
    """The columns under a line, joined side to side, in order, with how far along each is (blocks)."""
    c = np.floor(P).astype(int); u = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]; out = [(c[0][0], c[0][1], 0.0)]
    for (x, z), v in zip(c[1:], u[1:]):
        px, pz, _ = out[-1]
        if (x, z) == (px, pz): continue
        if x != px and z != pz: out.append((x, pz, v))
        out.append((x, z, v))
    a = np.array(out); return a[:, 0].astype(int), a[:, 1].astype(int), a[:, 2]

dist = np.asarray(S.dist)
def ground(x, z, up=False):
    y = Y[z - Z0, x - X0]; return np.where(DECK[z - Z0, x - X0], YU, y) if up else y

BAR = {}                                                                 # for boards and panels: the row a fence stands on
BARMASK = np.zeros((D, W), bool)

def barrier(pid, g, kind, side, up=False, plain=False):
    P = dense(g); t = np.gradient(nd.gaussian_filter1d(P, 6, axis=0, mode="nearest"), axis=0); t /= np.hypot(*t.T)[:, None] + 1e-9; N = np.c_[t[:, 1], -t[:, 0]]
    if up: _, l0 = near(P[:, 0], P[:, 1], hitree, hi); _, l1 = near(P[:, 0] + 2 * N[:, 0], P[:, 1] + 2 * N[:, 1], hitree, hi); s = np.sign(np.median(np.abs(l0) - np.abs(l1)))
    else:
        look = lambda v: dist[np.clip((P[:, 1] + v * N[:, 1] - Z0).astype(int), 0, D - 1), np.clip((P[:, 0] + v * N[:, 0] - X0).astype(int), 0, W - 1)]
        s = np.sign(np.sum(look(-4) - look(4)))
    N *= s if s else 1                                                    # towards the road
    if not up:                                                            # never on the road: moved out where the traced line touches it
        q = np.maximum(0, 2.4 - edge0[np.clip((P[:, 1] - Z0).astype(int), 0, D - 1), np.clip((P[:, 0] - X0).astype(int), 0, W - 1)]); q = nd.gaussian_filter1d(nd.maximum_filter1d(q, 25), 8); P = P - N * q[:, None]
    k, la = near(P[:, 0], P[:, 1], *((hitree, hi) if up else (lowtree, low))); laps = ln["lap"][k]
    rows = {o: cells4(P + o * N) for o in ((0.9, 0, -0.9, -1.8) if kind == "tyre wall" else (0.9, 0, -0.9))}
    along = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]
    def info(u):
        i = np.minimum(np.searchsorted(along, u), len(P) - 1); return laps[i], np.sign(la[i])
    length = along[-1]; BAR[pid] = dict(P=P, N=N, laps=laps, along=along, side=side)
    def spec(u):
        out = []
        for lap, sg in zip(*info(u)):
            r, sv = run_at(lap, 1 if side == "left" else -1) if (sg > 0) == (side == "left") else (None, 0)
            a, b = (r or {}).get("fenceRange", (0, 0)); f = bool(r and r.get("fence")) and (a == b or a <= sv <= b)
            col = "black" if r and "BLACK" in str(r.get("fenceColour", "")) or r and r.get("fenceColour") == "#101214" else "green"
            paint = any(a <= sv <= b for a, b in (r or {}).get("painted", []))
            hole = any(a - .4 <= sv <= b + .4 for a, b in (r or {}).get("gates", [])) * 2 or any(abs(sv - w) < 0.8 for w in (r or {}).get("windows", [])) * 1
            out.append(((r or {}).get("kind", "guardrail"), f, col, paint, hole, bool((r or {}).get("adBand")), sv))
        return out
    def put(x, z, u, o, wall):
        """One row: wall = function(kind) → list of blocks up from the ground."""
        y = ground(x, z, up); BARMASK[z - Z0, x - X0] = True
        for h in range(max(map(len, wall)) if wall else 0):
            m = np.array([len(w) > h and w[h] != "" for w in wall])
            if m.any(): L.put(x[m], y[m] + 1 + h, z[m], np.array([w[h] for w, q in zip(wall, m) if q]))
    def fence(u, sp, base, i):
        """What stands on a wall `base` blocks high: 5 blocks of mesh between posts 4 m apart."""
        if not sp[1] or sp[4] == 2: return []
        post = int(u) % 8 == 0; p = "polished_blackstone_wall" if sp[2] == "black" else "deepslate_tile_wall"
        return ["" if sp[4] == 1 and h in (1, 2) else p if post else "iron_bars" for h in range(5)]
    RWG = ("red_concrete", OFFWHITE, "green_concrete")
    if kind == "tyre wall":
        x, z, u = rows[0.9]; sp = spec(u); wall = []
        for v, q in zip(u, sp):
            joint = int(v) % 5 == 4; tip = v < 2.5 or v > length - 2.5; c = "orange_wool" if tip else RWG[int(v // 4) % 3] if q[3] else "light_gray_wool" if joint else "white_wool"
            wall.append([c, c, "smooth_stone_slab" if joint else "quartz_slab"])
        put(x, z, u, .9, wall)
        x, z, u = rows[0]; put(x, z, u, 0, [["black_wool", "black_wool" if int(v) % 3 else "gray_wool", "quartz_slab"] for v in u])
        x, z, u = rows[-0.9]; put(x, z, u, -.9, [["black_wool", "gray_wool" if int(v) % 3 else "black_wool"] for v in u])
        x, z, u = rows[-1.8]; sp = spec(u); put(x, z, u, -1.8, [["smooth_stone", OFFWHITE] + fence(v, q, 2, i) for i, (v, q) in enumerate(zip(u, sp))]); frow = -1.8
    else:
        x, z, u = rows[0]; sp = spec(u); wall = []; posts = []; frow = 0
        for i, (v, q) in enumerate(zip(u, sp)):
            tip = v < 2.5 or v > length - 2.5; kd = q[0] if not plain else plain
            if kd in ("guardrail", "armco"): w = ["iron_bars", "orange_concrete" if tip else "quartz_slab"]
            elif kd == "guardrail3": w = ["iron_bars", "orange_concrete" if tip else OFFWHITE]
            else:
                w = ["smooth_stone", "light_gray_concrete" if int(v) % 12 == 11 else OFFWHITE]
                if q[3]: w = [RWG[int(v // 4) % 3]] * 2
            if kd in ("concrete", "tyre") or up:
                f = fence(v, q, 2, i)
                w = w + f
            wall.append(w)
        put(x, z, u, 0, wall)
        if not up and any(q[1] and q[0] in ("guardrail", "guardrail3", "armco") for q in sp):           # a rail carries no fence: it stands just behind
            x, z, u = rows[-0.9]; sp = spec(u); frow = -0.9
            put(x, z, u, -.9, [(["iron_bars", "iron_bars"] if int(v) % 8 else ["deepslate_tile_wall"] * 2) + fence(v, q, 2, i) if q[1] and q[0] in ("guardrail", "guardrail3", "armco") else [] for i, (v, q) in enumerate(zip(u, sp))])
    BAR[pid]["frow"] = frow
    # the fence posts lean over the track at the top
    x, z, u = rows[frow]; sp = spec(u)
    for a, b, v, q in zip(x, z, u, sp):
        if q[1] and not plain and not q[4] and int(v) % 8 == 0:
            i = min(np.searchsorted(along, v), len(P) - 1); n = N[i]; dx, dz = (int(np.sign(n[0])), 0) if abs(n[0]) > abs(n[1]) else (0, int(np.sign(n[1])))
            y = int(ground(np.array([a]), np.array([b]), up)[0]); p = "polished_blackstone_wall" if q[2] == "black" else "deepslate_tile_wall"
            L.put(a + dx, y + 7, b + dz, p)

for p, g in F:
    if p["layer"] == "barrier" and p["kind"] != "pit wall":
        barrier(p["id"], g, p["kind"], p["side"], up=p["level"] == 1, plain="concrete" if "West Course" in p["kind"] else False)
# the rail on the outer side of the pit entry and the pit exit lanes (photos 14, 29 and 56; not in the map's list)
from shapely.geometry import LineString
def rail(points, pid, kind="guardrail"):
    g = LineString(points); P = dense(g); ok = np.array([own[int(z) - Z0, int(x) - X0] in (0, 1) for x, z in P])
    if ok.mean() < 0.9: print("  rail", pid, f"only {ok.mean():.0%} on ground that is free")
    barrier(pid, g, "wall or guardrail", "right", plain=kind)
o = pit_lane.exterior; ring = dense(o, 0.5); k, l = near(ring[:, 0] - .5, ring[:, 1] - .5)
outer = [tuple(v) for v in ring if -400 < v[0] < -70 and v[1] > 33.5]; inner_line = by["pit_lane-1"][1]
outer = [v for v in outer if inner_line.distance(__import__("shapely").Point(v)) > 0]
s = np.array([inner_line.project(__import__("shapely").Point(v)) for v in outer]); 
pl_pts = np.array([inner_line.interpolate(v).coords[0] for v in np.arange(0, inner_line.length, 2)]); tt = np.gradient(pl_pts, axis=0); tt /= np.hypot(*tt.T)[:, None]; nn = np.c_[-tt[:, 1], tt[:, 0]]     # to the right of travel
def edge_of(i, off=0.6):
    for r in np.arange(1, 24, .5):
        x, z = pl_pts[i] + r * nn[i]
        if not pit[int(np.floor(z)) - Z0, int(np.floor(x)) - X0]: return pl_pts[i] + (r + off) * nn[i]
    return None
E = [(pl_pts[i], edge_of(i)) for i in range(len(pl_pts))]
rail([e for c, e in E if e is not None and -345 < c[0] < -110], "pit-entry-rail"); E = [(pl_pts[i], edge_of(i, -0.6)) for i in range(len(pl_pts)) if 692 < pl_pts[i][0] < 900]
rail([e for c, e in E if e is not None], "pit-exit-rail", "guardrail")

# ---------------------------------------------------------------- boards, lights, posts, gantries
FONT = {"A": "010 101 111 101 101", "B": "110 101 110 101 110", "C": "111 100 100 100 111", "D": "110 101 101 101 110", "E": "111 100 110 100 111", "F": "111 100 110 100 100", "G": "111 100 101 101 111", "H": "101 101 111 101 101", "I": "1 1 1 1 1",
        "J": "001 001 001 101 111", "K": "101 101 110 101 101", "L": "100 100 100 100 111", "M": "10001 11011 10101 10001 10001", "N": "1001 1101 1011 1001 1001", "O": "111 101 101 101 111", "P": "111 101 111 100 100", "R": "111 101 110 101 101", "S": "111 100 111 001 111",
        "T": "111 010 010 010 010", "U": "101 101 101 101 111", "V": "101 101 101 101 010", "X": "101 101 010 101 101", "Y": "101 101 010 010 010", "Z": "111 001 010 100 111", " ": "00 00 00 00 00",
        "0": "111 101 101 101 111", "1": "01 11 01 01 01", "2": "111 001 111 100 111", "3": "111 001 111 001 111", "4": "101 101 111 001 001", "5": "111 100 111 001 111", "6": "111 100 111 101 111", "7": "111 001 001 010 010", "8": "111 101 111 101 111", "9": "111 101 111 001 111"}
def letters(t):
    """5 rows by n columns, from the top."""
    return np.concatenate([np.pad(np.array([[c == "1" for c in r] for r in FONT[ch].split()]), ((0, 0), (0, 1))) for ch in t], 1)[:, :-1]

def panel(P, y0, face, width, rows, colour, edge_col=None):
    """A flat board along the points P (blocks): `face` = the way its front looks (dx, dz). colour(column from the reader's left, row from the top) → block."""
    x, z, _ = cells4(P); d = P[-1] - P[0]; ax = 0 if abs(d[0]) >= abs(d[1]) else 1; c = (x if ax == 0 else z); lo, hi_ = c.min(), c.max(); n = hi_ - lo + 1
    right = np.array([face[1], -face[0]])                               # the reader's right as he looks at the front
    col = (c - lo) if right[ax] > 0 else (hi_ - c)
    for r in range(rows):
        L.put(x, y0 + rows - 1 - r, z, np.array([colour(int(v) - (n - width) // 2, r) for v in col]))
    return x, z

def sign(text, bg, fg, border=None):
    a = letters(text); w = a.shape[1]
    def c(i, r):
        i -= 0
        if 1 <= r <= 5 and 0 <= i < w and a[r - 1, i]: return fg
        return border if border and r in (0, 6) else bg
    return c, w

# where each board stands: centre x, z, the way its front looks, its lowest row. Found by a search for a straight line behind the
# barrier, on free ground, turned to the oncoming cars and in a driver's sight; then fixed here
PLACES = {'JAPANESE GRAND PRIX 650': (1345, 64, 0, -1, 45), 'HONDA 800': (1593, 116, -1, 0, 42), 'MOBILITY 1130': (954, 254, 1, 0, 53), 'SUZUKA CIRCUIT 1480': (512, 434, 0, -1, 83), 'NIPPO 1850': (-167, 319, 0, -1, 100),
          'HONDA 2150': (-498, 863, 0, -1, 115), 'SUZUKA 2480': (-669, 1412, 1, 0, 93), 'NISSIN BRAKE 2900': (-1212, 776, 0, 1, 141), 'NISSIN 3080': (-1237, 1096, 0, -1, 119), 'SUZUKA CIRCUIT 3880': (-2487, 1702, 1, 0, 127),
          'HONDA 4010': (-2447, 2032, 0, -1, 130), '130R 5010': (-700, 1153, 0, 1, 112), '130R 5130': (-495, 898, 0, 1, 109), 'ASTEMO 5270': (-549, 595, 0, 1, 113), 'SUZUKA CIRCUIT 5600': (-359, 154, -1, 0, 102),
          'overtake': (-372, 318, -1, 0, 114), 'corner 1': (1424, -28, -1, 0, 44), 'corner 2': (1584, 331, 0, -1, 44), 'corner 3': (1022, 265, 1, 0, 52), 'corner 4': (909, 473, 0, -1, 61),
          'corner 5': (593, 320, 1, 0, 72), 'corner 6': (83, 523, 1, 0, 82), 'corner 7': (-246, 242, 1, 0, 102), 'corner 8': (-369, 1117, 0, -1, 101), 'corner 9': (-594, 1399, 1, 0, 93),
          'corner 10': (-1118, 1101, 1, 0, 102), 'corner 11': (-1233, 836, 0, 1, 121), 'corner 12': (-1206, 1299, 0, -1, 120), 'corner 13': (-2355, 1578, 1, 0, 121), 'corner 14': (-2535, 1803, 0, -1, 128),
          'corner 15': (-675, 1265, -1, 0, 109), 'corner 16': (-623, 428, 0, 1, 120), 'corner 17': (-520, 417, -1, 0, 115), 'corner 18': (-412, 62, 0, 1, 101), 'Light panel 2': (1329, 55, -1, 0, 45),
          'Light panel 3': (1425, 387, 1, 0, 48), 'Light panel 4': (1039, 335, 1, 0, 51), 'Light panel 5': (569, 412, 1, 0, 73), 'Light panel 6': (237, 486, 1, 0, 83), 'Light panel 7': (-27, 231, 1, 0, 91),
          'Light panel 8': (-368, 469, 0, -1, 108), 'Light panel 9': (-471, 1120, 1, 0, 99), 'Light panel 10': (-616, 1401, 1, 0, 94), 'Light panel 11': (-1062, 1006, 0, 1, 128), 'Light panel 12': (-1319, 867, 0, -1, 116),
          'Light panel 13': (-1274, 1284, 0, -1, 119), 'Light panel 14': (-1691, 1695, 1, 0, 115), 'Light panel 15': (-2334, 1708, 0, -1, 120), 'Light panel 16': (-2386, 1937, -1, 0, 119), 'Light panel 17': (-2022, 1923, -1, 0, 97),
          'Light panel 18': (-1561, 1732, 0, 1, 101), 'Light panel 19': (-1072, 1442, 0, 1, 105), 'Light panel 20': (-649, 1034, 0, 1, 105), 'Light panel 21': (-556, 422, 0, 1, 115), 'Light panel 22': (-351, 119, -1, 0, 98),
          'Light panel 1': (69, -33, -1, 0, 80)}
def board(key, make, width, rows=7, margin=2):
    """A flat board along x or z on its own legs, its back grey boards on a dark frame."""
    if key not in PLACES: print("  no place for board", key); return
    x, z, fx, fz, y0 = PLACES[key]; n = width + 2 * margin; o = np.arange(n) - n // 2; right = (fz, -fx); xx, zz = x + o * right[0], z + o * right[1]
    for r in range(rows):
        L.put(xx, y0 + rows - 1 - r, zz, np.array([make(int(i) - margin, r) for i in range(n)])); L.put(xx - fx, y0 + rows - 1 - r, zz - fz, np.where((np.arange(n) % 6 == 0) | (r in (0, rows - 1)), "deepslate_tiles", "light_gray_concrete") if rows > 4 else "deepslate_tiles")
    k = sorted({0, n - 1} | set(range(0, n, 8))) if n > 8 else [n // 2]
    for i in k: a, c = int(xx[i] - fx), int(zz[i] - fz); L.columns([a], [c], [int(min(Y[c - Z0, a - X0], top[c - Z0, a - X0]))], [y0 - 1], "deepslate_tiles" if rows > 4 else "deepslate_tile_wall")
    BARMASK[zz - Z0, xx - X0] = True; BARMASK[zz - fz - Z0, xx - fx - X0] = True

def ads(pid, a, b, seq, first=0):
    """Lettered panels end to end along a barrier from lap a to lap b: (text, ground, letters, accent) by turns, letters the full height, a cap on top."""
    q = BAR[pid]; tyres = q["frow"] == -1.8; k = np.flatnonzero((q["laps"] >= a) & (q["laps"] <= b)); Q = (q["P"] + (-0.9 if tyres else 0.9) * q["N"])[k]; N = q["N"][k]; i, n = 0, first
    while True:
        t, bg, fg, mark = seq[n % len(seq)]; w = letters(t).shape[1] + 4; c = np.floor(Q[i:]).astype(int); d = np.abs(c - c[0]).max(1); e = np.flatnonzero(d >= w - 1)
        if not len(e): return
        j = i + int(e[0]) + 1; wall_panel(Q[i:j], N[i:j].mean(0), t, bg, fg, mark, 2 if tyres else 0); i = j; n += 1
        if i >= len(Q) - 4: return

CAP = {OFFWHITE: "smooth_quartz_slab", "black_concrete": "polished_blackstone_slab"}
def steps(P, face, a):
    """The columns under a wall panel. On a slanting wall it steps only between two letters, so that no letter is cut."""
    x, z, _ = cells4(P); ax = 0 if np.ptp(x) >= np.ptp(z) else 1; c, m = ((x, z), (z, x))[ax]; lo, n = c.min(), np.ptp(c) + 1; w = a.shape[1]; s = 1 if face[1 - ax] > 0 else -1
    row = np.array([(m[c == lo + i] * s).max() * s for i in range(n)]); off = (n - w) // 2; blank = [i for i in range(n) if not (0 <= i - off < w and a[:, i - off].any())]      # blanks counted from the reader's left
    if (face[1], -face[0])[ax] < 0: blank = [n - 1 - i for i in blank]
    out = row.copy(); cuts = [-1] + sorted(blank) + [n]
    for u, v in zip(cuts, cuts[1:]):
        if v - u > 1: out[u + 1:v] = (row[u + 1:v] * s).max() * s
    for i in blank: out[i] = (max(out[max(i - 1, 0)] * s, row[i] * s)) * s if i else row[i]
    cc, mm = [], []
    for i in range(n):
        q = {int(out[i])}
        if i in blank or i == 0:                                          # the blank column closes the step on both sides
            v = [out[j] for j in (i - 1, i, i + 1) if 0 <= j < n]; q = set(range(int(min(v)), int(max(v)) + 1))
        cc += [lo + i] * len(q); mm += sorted(q)
    X_, Z_ = (np.array(cc), np.array(mm)) if ax == 0 else (np.array(mm), np.array(cc))
    return (x, z) if (edge0[Z_ - Z0, X_ - X0] < 1.5).any() else (X_, Z_)

def wall_panel(P, face, t, bg, fg, mark=None, lift=0):
    x, z = steps(P, face, letters(t)); g = ground(x, z).astype(int); y = int(np.percentile(g, 80)) + 1 + lift; a = letters(t); w = a.shape[1]
    L.columns(x, z, g + 1 + lift, np.full(len(x), y - 1), bg)
    def make(i, r): return fg if 0 <= i < w and a[r, i] else mark if mark and i in (-2,) and r in (0, 1, 2, 3, 4) else bg
    ax = 0 if np.ptp(x) >= np.ptp(z) else 1; c = (x, z)[ax]; right = (face[1], -face[0])[ax]; col = (c - c.min() if right > 0 else c.max() - c) - (np.ptp(c) + 1 - w) // 2
    for r in range(5): L.put(x, y + 4 - r, z, np.array([make(int(v), r) for v in col]))
    L.put(x, y + 5, z, CAP.get(bg, "smooth_stone_slab"))

def road_text(cx, cz, d, t, block, lx=1):
    """Letters of the board alphabet on the road, one block a dot across and lx along: the top of the letters lies towards `up`."""
    a = letters(t); h, w = a.shape; up = (d[1], -d[0])
    for r in range(h):
        for i in np.flatnonzero(a[r]):
            for e in range(lx):
                u, v = i - w // 2, (h - 1 - r) * lx + e - h * lx // 2; x, z = cx + u * d[0] + v * up[0], cz + u * d[1] + v * up[1]
                if tr0[z - Z0, x - X0]: L.put(x, Y[z - Z0, x - X0], z, block)

def nearest_barrier(lap, side):
    best = None
    for pid, b in BAR.items():
        if b["side"] != side or "frow" not in b or pid.startswith("pit-"): continue
        q = np.abs((b["laps"] - lap + LAP / 2) % LAP - LAP / 2); i = int(q.argmin()); x, z = S.on_lap(lap, 0)
        d = np.hypot(b["P"][i][0] - x, b["P"][i][1] - z) + 6 * q[i]
        if best is None or d < best[0]: best = (d, pid)
    return best[1]

for v in ROADTEXT: road_text(*v[:3], v[3], WHITE)
for n, (x, z) in enumerate(GRID, 1): road_text(x - 5, 1 if z < 0 else -2, (0, 1), str(n), WHITE, 2)                  # beside its box, read from the car
# lettered walls: the pit wall and the stand side by turns as in photos 8 and 13; the hairpin's way out; the red walls of 200R (photo 31)
BS = [("BRIDGESTONE", OFFWHITE, "black_concrete", "red_concrete"), ("POTENZA", "black_concrete", OFFWHITE, None), ("BRIDGESTONE", OFFWHITE, "black_concrete", "red_concrete"), ("BATTLAX", "black_concrete", OFFWHITE, None)]
HON = [("HONDA", "red_concrete", OFFWHITE, None), ("DENSO", OFFWHITE, "red_concrete", None), ("NGK", "red_concrete", OFFWHITE, None), ("NIPPO", OFFWHITE, "green_concrete", None)]
NIS = [("NISSIN", OFFWHITE, "blue_concrete", None), ("NISSIN", "blue_concrete", OFFWHITE, None)]; MUS = [("MUSASHI", "red_concrete", OFFWHITE, None)] * 3 + [("MUSASHI", OFFWHITE, "red_concrete", None)]
AST = [("ASTEMO", "red_concrete", OFFWHITE, None), ("HITACHI", "black_concrete", OFFWHITE, None)]
wz = np.interp(np.arange(-22, 671), [-22, 114, 282, 526, 662, 670], [18, 18, 19, 18, 19, 20]); PW = np.c_[np.arange(-22, 671) + .5, np.rint(wz) - .5]     # one block in front of the pit wall, which pits.py builds
BAR["pit-wall-front"] = dict(P=PW + [0, 0.9], N=np.tile([0., -1.], (len(PW), 1)), laps=PW[:, 0] / 2 + 20, frow=0, side="x")
ads("pit-wall-front", 0, 400, BS); ads("barrier-2", 3, 339, BS, 1); ads("barrier-2", 374, 594, BS)                 # with a gap where the service way dips under
ads("barrier-24", 600, 740, HON); ads("barrier-25", 744, 940, HON); ads("barrier-26", 950, 1103, HON, 1)
ads("barrier-40", 2946, 3126, NIS); ads("barrier-57", 3188, 3281, MUS); ads("barrier-60", 5238, 5312, AST)

BOARDS = [(650, "left", "JAPANESE GRAND PRIX", OFFWHITE, "red_concrete"), (800, "left", "HONDA", "red_concrete", OFFWHITE), (1130, "right", "MOBILITY", OFFWHITE, "blue_concrete"),
          (1480, "right", "SUZUKA CIRCUIT", "black_concrete", OFFWHITE), (1850, "right", "NIPPO", OFFWHITE, "green_concrete"), (2150, "right", "HONDA", OFFWHITE, "red_concrete"), (2480, "left", "SUZUKA", "black_concrete", OFFWHITE),
          (2900, "right", "NISSIN BRAKE", "blue_concrete", OFFWHITE), (3080, "right", "NISSIN", OFFWHITE, "blue_concrete"), (3880, "right", "SUZUKA CIRCUIT", "black_concrete", OFFWHITE),
          (4010, "right", "HONDA", "red_concrete", OFFWHITE), (5010, "left", "130R", OFFWHITE, "red_concrete"), (5130, "right", "130R", OFFWHITE, "red_concrete"), (5270, "right", "ASTEMO", "red_concrete", OFFWHITE), (5600, "left", "SUZUKA CIRCUIT", "black_concrete", OFFWHITE)]
WANT = []                                                                # key, lap, side, width with margins, rows
for lap, side, t, bg, fg in BOARDS: make, w = sign(t, bg, fg); WANT.append((f"{t} {lap:.0f}", lap, side, w + 4, 7, (make, w, 7, 2)))
two = [sign(t, "yellow_concrete", "black_concrete")[0] for t in ("OVER", "TAKE")]; WANT.append(("overtake", 5483.7, "right", 19, 13, (lambda i, r: two[r // 6 if r < 12 else 1](i, r % 6 if r < 12 else 6), 15, 13, 2)))        # at the detection line
# corner numbers, just before each corner on its outside
for p, g in F:
    if p["layer"] == "corner":
        n = p["id"].split("-")[1]; i = int(p["lap_m"] * 4); j = lambda v: (i + v) % len(ln["lap"]); turn = (ln["nx"][j(-60)] * ln["nz"][j(60)] - ln["nz"][j(-60)] * ln["nx"][j(60)])
        make, w = sign(n, OFFWHITE, "black_concrete"); WANT.append((f"corner {n}", p["lap_m"] - 25, "left" if turn > 0 else "right", w + 4, 7, (make, w, 7, 2)))
# light panels: small, dark, unlit, nearest to the map's point; and small ones along the grid
unlit = lambda i, r: "black_concrete" if 1 <= i <= 2 and 1 <= r <= 2 else "gray_concrete"
for p, g in F:
    if p["layer"] == "marshal_light":
        k, la = near(g.x - .5, g.y - .5); WANT.append((p["name"], float(ln["lap"][k[0]]), "left" if la[0] > 0 else "right", 4, 4, (unlit, 4, 4, 0)))
for v in WANT: board(v[0], *v[5])
for x in range(290, 600, 64): 
    z = int(np.flatnonzero(BARMASK[-34 - Z0:-20 - Z0, x - X0]).min()) - 34; y = int(Y[z - Z0, x - X0])
    for a in (0, 1): L.columns([x + a], [z - 1], [y + 1], [y + 10], "deepslate_tile_wall"); L.box(x + a, y + 9, z, x + a, y + 10, z, "black_concrete"); L.box(x + a, y + 9, z - 1, x + a, y + 10, z - 1, "gray_concrete")
# pit exit: a post by the line, behind the lane's right-hand rail (the Leader Tower stands on the left), red over green, both out; the blue lamp beyond it
for x, lamps in ((749, ("red_concrete", "green_concrete")), (764, ("blue_concrete",))):
    e = int(np.flatnonzero(pit[:, x - X0] & (zs > 0) & (zs < 60)).max()) + Z0; z = 38; y = int(Y[e - Z0, x - X0]); L.columns([x], [z], [int(min(Y[z - Z0, x - X0], top[z - Z0, x - X0]))], [y + 4], "polished_blackstone_wall")
    h = 2 * len(lamps) + 1; L.box(x, y + 5, z - 1, x, y + 4 + h, z + 1, "black_concrete"); L.box(x - 1, y + 5, z - 1, x - 1, y + 4 + h, z + 1, "gray_concrete")
    for n, c in enumerate(lamps): L.put(x - 1, y + 3 + h - 2 * n, z, c)

# braking boards on the left verge: a bar for every 50 m
for lap, bars in ((466, 4), (564, 2), (5244, 3), (5296, 2), (2790, 3), (2840, 2), (2340, 2), (3700, 2)):          # 200/100 before T1 and 150/100 before the chicane from the photograph
    i = int(lap * 4); e = reach(np.array([i]), 1)[0]; n = np.array([ln["nx"][i], ln["nz"][i]]); c = np.array([ln["x"][i], ln["z"][i]]) + 2 * (e + 1.6) * n
    P = np.linspace(c, c + 2.2 * n / np.max(np.abs(n)), 12); x, z, _ = cells4(P); y = int(Y[z - Z0, x - X0].max()); rows = 2 * bars + 1; face = np.array([ln["nz"][i], -ln["nx"][i]])
    if BARMASK[z - Z0, x - X0].any(): print("  braking board meets a barrier at", lap)
    L.columns(x, z, Y[z - Z0, x - X0] + 1, y + 2, "polished_blackstone_wall"); panel(P, y + 3, face, 3, rows, lambda i, r: "black_concrete" if r % 2 else OFFWHITE)

# the gantries: 8 blocks clear (4.0 m, measured), a board 7 high on two legs; start lights on the one after the start line
def gantry(p, g, text, bg, fg, lights=False):
    i = int(p["lap_m"] * 4); n = np.array([ln["nx"][i], ln["nz"][i]]); c = np.array([ln["x"][i], ln["z"][i]]); t = np.array([-n[1], n[0]])
    v = [(np.array(q) - c) @ n for q in (g.coords[0], g.coords[-1])]; a, b = max(v), min(v)
    if p["lap_m"] < 400: b = -19.4                                       # its right leg stands on the pit wall's line
    P = np.array([c + k * n for k in np.linspace(a, b, int((a - b) * 4))]); legs = P[0], P[-1]; P = np.array([c + k * n for k in np.linspace(a + 2.5, b - 2.5, int((a - b + 5) * 4))]); x, z, _ = cells4(P); k = tr0[z - Z0, x - X0]
    y0 = int(max(Y[z - Z0, x - X0][k].max(), 0)) + (12 if lights else 9); w = len(text)
    make, w = sign(text, bg, fg); panel(P, y0, -t, w, 7, make); q = P + (1.0 / np.max(np.abs(t))) * t; panel(q, y0, t, w, 7, make)
    for e in legs:                                              # black lattice legs, two by two
        for o in (0, 1):
            for r in (0, 1):
                s = 1 if e is legs[0] else -1; f = e - r * s * n * 1.2 + o * t * 1.2; xx_, zz_ = int(np.floor(f[0])), int(np.floor(f[1])); y = int(Y[zz_ - Z0, xx_ - X0])
                h = np.arange(y + 1, y0); L.put(xx_, h, zz_, np.where((h + o + r) % 3 == 0, "polished_blackstone", "polished_blackstone_wall"))
    if lights:                                                           # one black panel hung in front of the board, facing the grid: five columns of two lamps, all out
        x, z = int(np.floor((c - t)[0])), int(np.floor(c[1])); 
        L.box(x, y0 - 3, z - 6, x, y0, z + 6, "black_concrete")
        for m in range(-2, 3): L.box(x, y0 - 2, z + 2 * m, x, y0 - 1, z + 2 * m, "redstone_lamp")
G = {1: ("SUZUKA CIRCUIT", "black_concrete", OFFWHITE), 2: ("SUZUKA CIRCUIT", OFFWHITE, "black_concrete"), 3: ("SUZUKA", "black_concrete", OFFWHITE), 4: ("HONDA", OFFWHITE, "red_concrete"), 5: ("ASTEMO", OFFWHITE, "red_concrete"), 6: ("SUZUKA", OFFWHITE, "black_concrete")}
for n, a in G.items(): gantry(*by[f"structure-{n}"], *a, lights=n == 2)

# marshal posts: a hut on a stand behind the barrier, with a ladder, seen over the fence
TAKEN = []; count = 0
for p in sorted(POSTS, key=lambda p: p["s"]):                             # the numbering of the described posts: along the lap, second huts and buildings left out
    if p.get("type") != "building" and not p.get("secondary"): count = p.get("number", count + 1); p["n"] = count
POSTS.append(dict(s=200 - 240, lateral=19.5, n=count + 1))                # one behind the left barrier on the start straight
bd = nd.distance_transform_edt(~BARMASK); wet = cls == CLS["water"]
for p in POSTS:
    lap = (p["s"] + 240) % LAP; x, z = S.on_lap(lap, p["lateral"]); best = None
    for r in range(0, 24):
        for a in range(-r, r + 1):
            for b in range(-r, r + 1):
                if max(abs(a), abs(b)) != r or best: continue
                i, j = int(z) + b - Z0, int(x) + a - X0; sl = np.s_[i - 3:i + 4, j - 3:j + 4]
                if np.isin(own[sl], (0, 1)).all() and bd[sl].min() > 1 and not (tr0 | tar | gravel | pit | kart | wet | DECK | apron)[sl].any() and np.ptp(Y[sl]) <= 3 and edge0[sl].min() > 6: best = (int(x) + a, int(z) + b)
    if not best: print("  no place for the marshal post at", lap); continue
    x, z = best; sl = np.s_[z - 2 - Z0:z + 3 - Z0, x - 2 - X0:x + 3 - X0]; y = int(Y[sl].max()); lowp = p.get("type") == "low"; h = 0 if lowp else 4
    if (own[sl] == 0).any(): TAKEN.append((x, z))
    for a in (-2, 2):
        for b in (-2, 2): yy = int(Y[z + b - Z0, x + a - X0]); L.columns([x + a], [z + b], [yy + 1], [y + h + 6], "deepslate_tile_wall")
    if not lowp: L.box(x - 2, y + 4, z - 2, x + 2, y + 4, z + 2, "smooth_stone")
    else: L.columns(*[v.ravel() for v in np.meshgrid(np.arange(x - 2, x + 3), np.arange(z - 2, z + 3))], Y[sl].ravel(), y, "smooth_stone")
    n = np.array(S.on_lap(lap, 0)) - np.array([x, z]); fx, fz = (int(np.sign(n[0])), 0) if abs(n[0]) > abs(n[1]) else (0, int(np.sign(n[1])))
    for a in range(-2, 3):
        for b in range(-2, 3):
            if max(abs(a), abs(b)) < 2 or (abs(a) == 2 and abs(b) == 2): continue
            front, back = a * fx + b * fz == 2, a * fx + b * fz == -2; door = back and a * fz + b * fx == 0
            if door: continue
            L.put(x + a, y + h + 1, z + b, "light_gray_concrete"); L.put(x + a, y + h + 2, z + b, "light_gray_concrete" if back else "gray_stained_glass_pane"); L.put(x + a, y + h + 3, z + b, "gray_stained_glass_pane" if not back else "light_gray_concrete"); L.put(x + a, y + h + 4, z + b, "light_gray_concrete"); L.put(x + a, y + h + 5, z + b, "light_gray_concrete")
    L.put(x - 2 * fx, y + h + 5, z - 2 * fz, "light_gray_concrete")
    L.box(x - 3, y + h + 6, z - 3, x + 3, y + h + 6, z + 3, "smooth_stone_slab[type=bottom]")
    if "n" in p:                                                          # its number, on the roof's front edge
        a = letters(str(p["n"])); w = a.shape[1] + 2; o = np.arange(w) - w // 2; rx, rz = fz, -fx; xx_, zz_ = x + 2 * fx + o * rx, z + 2 * fz + o * rz
        L.box(min(x + 2 * fx - 2 * abs(rx), x + 2 * fx + 2 * abs(rx)), y + h + 6, min(z + 2 * fz - 2 * abs(rz), z + 2 * fz + 2 * abs(rz)), max(x + 2 * fx - 2 * abs(rx), x + 2 * fx + 2 * abs(rx)), y + h + 6, max(z + 2 * fz - 2 * abs(rz), z + 2 * fz + 2 * abs(rz)), "smooth_stone")
        for r in range(7): L.put(xx_, y + h + 13 - r, zz_, np.array([("black_concrete" if 1 <= r <= 5 and 1 <= i < w - 1 and a[r - 1, i - 1] else OFFWHITE) for i in range(w)]))
    if not lowp:                                                          # a ladder up its back to the door
        lx, lz = x - 3 * fx, z - 3 * fz; face = {(1, 0): "west", (-1, 0): "east", (0, 1): "north", (0, -1): "south"}[(fx, fz)]; yl = int(Y[lz - Z0, lx - X0])
        L.columns([x - 2 * fx], [z - 2 * fz], [int(Y[z - 2 * fz - Z0, x - 2 * fx - X0]) + 1], [y + 4], "light_gray_concrete"); L.columns([lx], [lz], [yl + 1], [y + 4], f"ladder[facing={face}]")
# the tall board on the hairpin's infield, white since 2023 (photo 44)
x, z = (int(v) for v in S.on_lap(2920, 15)); y = int(Y[z - 1 - Z0:z + 2 - Z0, x - 3 - X0:x + 4 - X0].max())
for a in (-2, 2): L.columns([x + a], [z], [int(Y[z - Z0, x + a - X0]) + 1], [y + 6], "smooth_stone")
L.box(x - 3, y + 7, z, x + 3, y + 26, z, OFFWHITE)

# buried marks of the lap, 2 blocks under the road every 10 m
j = np.arange(0, len(ln["lap"]), 40); j = j[~ln["level"][j]]; L.put(np.floor(ln["x"][j]), yline[j] - 2, np.floor(ln["z"][j]), "lodestone")
if __name__ == "__main__":
    print("marshal posts on nobody's ground:", TAKEN); print("apron taken:", int(apron.sum()), "columns"); L.save()
