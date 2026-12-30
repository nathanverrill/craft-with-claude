"""Suzuka's ground outside the asphalt, in early April: turf half dormant and greening, rough banks, bare earth, allotments,
solar fields, paddies, ponds and the low hills round the edge. Saves the layer `land` and `land_plan.npz`, which trees.py reads.

The plan's kinds of ground were guessed from a July photograph. Here each patch is decided again (ZONES); what the map gives as
asphalt, building, stand or water stays. Only the top block is changed on ground that belongs to somebody else.
"""
import base64, os, re, sys
import numpy as np
from affine import Affine
from rasterio.features import rasterize
from scipy import ndimage as nd
from shapely.geometry import LineString, Polygon
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import kit
from kit import CLS, DATA, OWN, ROOT, SURROUND, Layer, Site, blocks, features

ZONES = dict(none=0, mown=1, rough=2, woodland=3, scrub=4, bare=5, allotment=6, paddy=7, solar=8, stones=9, outer=10, basin=11)
Z_ = ZONES
SUR = os.path.join(ROOT, "data/heights/suzuka/noribento-suzuka-3d/data/suzuka-surroundings.ts")      # OpenStreetMap outlines, read as data
SOLAR_ROW = 7                                    # blocks from one row of solar panels to the next
POND_130R = (-962, 1295, 34, 42)                 # the pond in the hairpin wood, read off the aerial photograph: x, z and half widths
BASIN = (1366, 142, 62, 58)                      # the dry reed basin inside turns 1 and 2
# what the photograph shows and no map says; x, z, half widths. The guess from colours alone called these car parks or brown blotches
PLOTS = dict(allotment=[(-1500, 660, 135, 80), (-2010, 1240, 170, 150), (-1930, 1330, 120, 110), (-1560, 1070, 60, 40), (-3000, 2110, 80, 110)],
             solar=[(-2330, 1310, 130, 90), (-2660, 1420, 120, 70)])


EARTH = [(-850, 720, 75, 75)]                     # open earth beside the lap that the photograph clearly shows: the baseball diamond. All other brown there is dry grass
PADDIES = [[(1500, -250), (1790, -290), (1880, -260), (2040, 130), (1890, 200), (1740, 130), (1600, 0), (1480, -110)],
           [(-470, 1690), (-330, 1720), (-200, 2010), (-225, 2150), (-330, 2150), (-480, 1840)], [(-1260, 2200), (-1040, 2220), (-900, 2300), (-960, 2390), (-1150, 2380), (-1290, 2290)]]


def outlines(name):
    """One table of the outlines in SUR: (tags as text, x-z vertices in blocks)."""
    t = open(SUR).read(); t = t[t.index(f"export const {name}:"):]; t = t[:t.index("\n])")]
    for m in re.finditer(r"^  \[(\d+),(.*)'([A-Za-z0-9+/=]+)'\],?$", t, re.M):
        q = [float(v) for v in re.findall(r"(?<![\w'])-?\d+(?:\.\d+)?(?![\w'])", re.sub(r"\{.*\}", "", re.sub(r"'[^']*'", "", m[2])))]
        d = np.frombuffer(base64.b64decode(m[3]), "<i2").reshape(-1, 2).cumsum(0) / 10
        lat = 34.844581633720921 + np.degrees((d[:, 1] + q[-3]) / 6378137)
        lon = 136.53282038953489 + np.degrees((d[:, 0] + q[-4]) / 6378137 / np.cos(np.radians(34.844581633720921)))
        yield m[2], np.c_[blocks(*kit._T.transform(lon, lat))]


def noise(S, scale, seed):
    """Smooth noise over the whole plan, mean 0, spread 1: patches about `scale` blocks across."""
    r = np.random.default_rng(seed); s = max(scale / 2, 1)
    a = nd.gaussian_filter(r.normal(size=(int(S.d / s) + 6, int(S.w / s) + 6)).astype("float32"), 1)
    a = nd.affine_transform(a / a.std(), [1 / s, 1 / s], offset=1.5, output_shape=(S.d, S.w), order=1)
    return a.astype("float32")


SOIL = ("air", "cave_air", "grass_block", "dirt", "coarse_dirt", "stone", "moss_block", "podzol", "rooted_dirt", "short_grass", "short_dry_grass", "tall_dry_grass", "bush", "fern")


def others(S, top):
    """What the other builders have put so far: columns where something other than soil stands at the ground or above it, and columns whose top block they changed."""
    stands, touched = np.zeros((S.d, S.w), bool), np.zeros((S.d, S.w), bool)
    for f in sorted(os.listdir(os.path.join(DATA, "layers"))):
        if not f.endswith(".npz") or ".tmp" in f or f[:-4] in ("land", "trees"): continue
        d = np.load(os.path.join(DATA, "layers", f)); pal = [str(b).split("[")[0] for b in d["palette"]]; x, y, z, b = d["x"] - S.x0, d["y"], d["z"] - S.z0, d["b"]
        ok = (x >= 0) & (x < S.w) & (z >= 0) & (z < S.d); x, y, z, b = (v[ok] for v in (x, y, z, b)); t = top[z, x]
        q = ~np.isin(pal, SOIL)[b] & (y >= t); stands[z[q], x[q]] = True; q = (y == t) | (y == t + 1); touched[z[q], x[q]] = True
    return stands, touched


def grow(m, r):
    return nd.distance_transform_edt(~m) <= r


def big(m, n):
    """Only the pieces of a mask with at least n cells."""
    l, k = nd.label(m)
    return (np.bincount(l.ravel(), minlength=k + 1) >= n)[l] & m


def plan(S):
    A = Affine(1, 0, S.x0, 0, 1, S.z0)
    ras = lambda shapes: rasterize([(s, 1) for s in shapes], out_shape=(S.d, S.w), transform=A, dtype="uint8") > 0 if shapes else np.zeros((S.d, S.w), bool)
    zz, xx = np.ogrid[S.z0:S.z0 + S.d, S.x0:S.x0 + S.w]
    cls, own, ins = (np.asarray(getattr(S, n)) for n in ("cls", "own", "inside")); top = np.asarray(S.top).astype("int32")
    # the park hotel, bowling hall and east rides stand on real ground carried on by the roads layer: not ours to shape
    ext = np.load(os.path.join(DATA, "park_ext.npy")) > 0; top[ext] = np.load(os.path.join(DATA, "park_top.npy"))[ext]
    can = np.asarray(S.canopy); dist = np.asarray(S.dist)
    n4, n8, n20, n60, n160 = (noise(S, s, s) for s in (4, 8, 20, 60, 160))
    oval = lambda p, wob=0.12: (((xx - p[0]) / p[2]) ** 2 + ((zz - p[1]) / p[3]) ** 2) < (1 + wob * n20 + wob * n60) ** 2
    circ, sur = features(), features(SURROUND)
    parking = ras([g for p, g in sur if p["layer"] == "parking"])
    woodmap = ras([g for p, g in sur if p["layer"] == "wood"] + [Polygon(p).buffer(0) for _, p in outlines("SUR_FOREST")])
    solar = ras([Polygon(p).buffer(0) for _, p in outlines("SUR_SOLAR")]); farm = ras([Polygon(p).buffer(0) for _, p in outlines("SUR_FARMLAND")])
    # the photograph: smooth it, then tell crowns (dark and mottled) from paddies and lawns (bright, even)
    rgb = np.asarray(S.rgb).astype("float32"); r, g, b = (nd.uniform_filter(rgb[..., q], 7) for q in range(3)); del rgb
    Y = (r + g + b) / 3; green = (2 * g - r - b) / (r + g + b + 1)
    raw = np.asarray(S.rgb).astype("float32").mean(2); mean = nd.uniform_filter(raw, 17); rough = np.sqrt(np.maximum(nd.uniform_filter(raw * raw, 17) - mean ** 2, 0)) / (mean + 1); del raw
    dark = (nd.uniform_filter(green, 9) > 0.05) & (mean < 88) & (rough > 0.10)
    tall = grow(can > 3, 14)
    free = (own == 0) | (own == OWN["landmark"])
    side = own == OWN["track"]; side = nd.distance_transform_edt(grow(side, 14)) > 14                   # between the barriers
    hard0 = np.isin(cls, (CLS["parking"], CLS["paved"]))
    soft = np.isin(cls, [CLS[n] for n in ("grass", "wood", "scrub", "field", "bare")]) | hard0
    built = ras([gg for p, gg in sur if p["layer"] in ("building", "parking")]) | (cls == CLS["road"]) | (own == OWN["pit"]) | (cls == CLS["stand"])
    west = (xx < -1400) & (zz > 560) & (zz < 1500)                    # fields and solar farms west of the hairpin: no car parks here
    for p in PLOTS["solar"]: solar |= oval(p) & hard0 & (b > r - 4)
    solar = big(solar & free & ins & ~woodmap, 200)
    allot = np.zeros_like(ins)
    for p in PLOTS["allotment"]: allot |= oval(p)
    allot = big(nd.binary_opening(allot & (r - b > 30) & (Y > 105) & free & ins, iterations=3), 500) & ~solar
    # asphalt nobody mapped is kept only where it is a real yard: a good size, and joined to a building, a road or a car park
    h = big(nd.binary_opening(hard0 & ~parking & ~solar & ~allot & ~west, iterations=2), 350)
    l, k = nd.label(h); ok = np.zeros(k + 1, bool); ok[np.unique(l[grow(built, 6)])] = True; ok[0] = False
    hard = ok[l] | (parking & ~solar)
    hard |= side & hard0 & nd.binary_opening(hard0, iterations=2)
    trees = (dark & (woodmap | tall | (rough > 0.24)) | (can > 3.5)) & soft & ~hard & ~solar & ~allot & (own != OWN["track"]) & ~side
    tri = ras([Polygon([(-1290, 940), (-1200, 1010), (-1000, 1090), (-760, 1190), (-1080, 1390), (-1230, 1330)])])      # the rough inside the hairpin: kudzu, no wood
    trees &= ~(tri & (can < 5)); lawns = ras([Polygon(p).buffer(0) for _, p in outlines("SUR_GRASS")]); fields = ras([Polygon(p) for p in PADDIES])
    trees &= ~(fields & (can < 5)) & ~(lawns & (can < 5))
    trees = big(nd.binary_closing(nd.binary_opening(trees, iterations=2), iterations=3), 60) & soft & ~hard & free & ins
    Z = np.zeros((S.d, S.w), "uint8"); mine = soft & ~hard & ins
    Z[mine] = Z_["rough"]
    Z[mine & (side | (dist < 44) | lawns | grow((own == OWN["stand"]) | (own == OWN["pit"]) | (own == OWN["building"]), 7))] = Z_["mown"]
    earth = (r - b > 44) & (Y > 122) & (green < 0.03) & (dist > 300) & ~((xx > -900) & (zz < -60))          # ploughland and building plots, away from the lap and the park
    for p in EARTH: earth |= oval(p, .03) & (r - b > 30) & (green < 0.03)
    Z[mine & big(earth, 150) & ~trees & ~side] = Z_["bare"]
    Z[mine & dark & ~side & free] = Z_["scrub"]; Z[mine & tri & (Z != Z_["bare"]) & ~side] = Z_["scrub"]
    paddy = ins & free & soft & ~trees & ~hard & (farm | ((green > 0.09) & (Y > 70) & (rough < 0.13) & (dist > 280) & ((xx > 1350) | (zz > 1500) | (xx < -1450))))
    paddy = big(nd.binary_opening((paddy & ~lawns | fields & ins & free & soft & ~hard) & ~solar & ~allot & ~trees, iterations=3), 900)
    big_lots = big(nd.binary_opening((cls == CLS["paved"]) & ~parking & (xx > 900) & (zz < 0), iterations=2), 1500)
    big_lots = big(nd.binary_closing(big_lots, iterations=6) & free & ins & soft & ~parking & (Z != Z_["scrub"]) & ~trees, 1500); hard &= ~big_lots
    for n, m in (("paddy", paddy), ("allotment", allot), ("solar", solar & ~trees), ("stones", big_lots), ("woodland", trees)): Z[m] = Z_[n]
    basin = oval(BASIN) & free & soft & ~hard; Z[basin] = Z_["basin"]
    d = nd.distance_transform_edt(~ins); shy = nd.distance_transform_edt(~ext); land = ~ins & ~ext & (top > 0); Z[land] = Z_["outer"]
    # groves on the slope: thick where the real land ends, scattered at the foot, thin beside the park
    Z[land & (0.62 * n60 + 0.30 * n20 + 0.45 * n160 > -0.55 + 2.1 * (d / 285) ** 1.3 + 0.8 * np.clip(1 - shy / 60, 0, 1))] = Z_["woodland"]
    Z[(Z == 0) & soft & ~hard & (top > 0)] = Z_["rough"]
    # what the July picture says of how dry each patch is
    dry = np.clip((green - 0.005) / 0.09, 0, 1); far = np.clip(d / 70, 0, 1); dry = nd.gaussian_filter(dry * (1 - far) + 0.66 * far, 3)
    return dict(zone=Z, ext=ext, shy=shy, hard=hard & ins & (own != OWN["track"]), side=side, green=dry.astype("float32"), n4=n4, n8=n8, n20=n20, n60=n60, n160=n160), top


def main():
    S = Site(); P, top0 = plan(S); Z = P["zone"]; top = top0.copy(); L = Layer("land", "scar")
    cls, own, ins = (np.asarray(getattr(S, n)) for n in ("cls", "own", "inside"))
    n4, n8, n20, n60, n160 = (P[k] for k in ("n4", "n8", "n20", "n60", "n160")); rng = np.random.default_rng(2026)
    zz, xx = np.ogrid[S.z0:S.z0 + S.d, S.x0:S.x0 + S.w]
    chance = rng.random((S.d, S.w), dtype="float32")
    ext = P["ext"]; free = (own == 0) & (cls != CLS["water"]) & ~ext

    # 1 ---- the land outside: low hills with valleys between them, from nothing at the real edge to nothing at the flat world
    d = nd.distance_transform_edt(~ins); e = np.clip((d - 14) / 60, 0, 1) * np.clip((285 - d) / 110, 0, 1) * np.clip((P["shy"] - 6) / 60, 0, 1)
    hill = np.clip(0.9 * n160 + 0.45 * n60 + 0.1, 0, 2.2) * 6.5 * e
    out = ~ins & ~ext & (top0 > 0); top[out] += np.rint(hill[out]).astype("int32")

    # 2 ---- ponds
    water = cls == CLS["water"]; level = np.where(water, top, -999)
    x, z, a, b = POND_130R; w = (1 + 0.10 * n20 + 0.12 * n60)
    f = np.sqrt(((xx - x) / a) ** 2 + ((zz - z) / b) ** 2) / w; new = (f < 1) & free
    lv = int(np.percentile(top[new], 15)) - 1; water = water | new; level[new] = lv; top[new] = lv
    rim = (f >= 1) & (f < 1.55) & free; top[rim] = np.rint(np.clip(top[rim], lv, lv + 1 + (f[rim] - 1) * 26)).astype(int)
    away, (ii, jj) = nd.distance_transform_edt(~water, return_indices=True)
    near = (away > 0) & (away < 2.9); wl = level[ii, jj]; low = near & (top < wl)
    # banks: earth falls to the water at a walkable slope, as far as the neighbours' ground allows
    clear = nd.distance_transform_edt(free | water); bank = free & (away > 0) & (away < 26) & big(water, 1500)[ii, jj]
    top[bank] = np.rint(np.maximum(np.minimum(top[bank], wl[bank] + np.maximum(away[bank] - 1.5, 0) * (.85 + .15 * n20[bank])), top[bank] - 1.1 * np.maximum(clear[bank] - 1, 0))).astype(int)
    low = near & (top < wl); top[low] = wl[low]; q = low & ~free
    if q.any(): print("water edge raised on ground of others:", int(q.sum()))
    into = nd.distance_transform_edt(water); deep = np.where(into < 1.5, 0, np.where(into < 3.2 + n8, 1, np.where(into < 7 + 2 * n20, 2, 3)))
    natural = big(water, 3500)                                          # the park's small pools keep their plain edge
    i, j = np.nonzero(natural)
    bed = np.where(n20[i, j] > 0.5, "gravel", np.where(n20[i, j] > -0.7, "mud", "sand"))
    X, Zw = j + S.x0, i + S.z0
    L.columns(X, Zw, level[i, j] - 4, level[i, j] - deep[i, j] - 1, bed)
    L.columns(X, Zw, level[i, j] - deep[i, j], level[i, j], "water")
    i, j = np.nonzero(new); L.columns(j + S.x0, i + S.z0, lv + 1, np.maximum(top0[i, j], lv + 1), "air"); L.put(j + S.x0, lv - 5, i + S.z0, "clay")

    # 3 ---- paddies: each cell level, with a low bank round it; early April, ploughed, some already under water
    pad = (Z == Z_["paddy"]) & ~water; lab = np.zeros_like(top); bund = np.zeros_like(pad); flood = np.zeros_like(pad)
    if pad.any():
        c = np.cos(0.62), np.sin(0.62); u, v = xx * c[0] + zz * c[1] + 4 * n60, -xx * c[1] + zz * c[0] + 4 * n60       # the fields' own direction, read off the picture
        cu, cv = np.floor(u / 118).astype(int), np.floor(v / 58).astype(int); pid = (cu * 4096 + cv); pid = np.where(pad, pid - pid.min() + 1, 0)
        inner = nd.distance_transform_edt(pad & (nd.maximum_filter(pid, 3) == nd.minimum_filter(np.where(pid == 0, -1, pid), 3)))
        ids, inv = np.unique(pid[pad], return_inverse=True); t = top[pad]; lo = np.array([np.percentile(t[inv == q], 25) for q in range(len(ids))]); wet = np.random.default_rng(5).random(len(ids)) < 0.3
        steep = np.array([np.ptp(np.percentile(t[inv == q], [5, 95])) for q in range(len(ids))]); lev = np.rint(lo).astype(int)
        flat = np.zeros_like(top); flat[pad] = lev[inv]; can = np.zeros_like(pad); can[pad] = steep[inv] <= 7; wt = np.zeros_like(pad); wt[pad] = (wet & (steep <= 4))[inv]
        bund = pad & (inner <= 2); core = pad & ~bund & can; top[core] = flat[core]; bb = bund & can; top[bb] = np.clip(top[bb], flat[bb] + 1, flat[bb] + 2)
        flood = core & wt & (inner > 2)
        ring = nd.minimum_filter(np.where(flood | (top > flat) & pad, 9999, top), footprint=nd.generate_binary_structure(2, 1)); leak = flood & (ring < flat); leak = grow(leak, 1) & flood      # an edge with lower ground beside it gets a bank
        flood &= ~leak; bund |= leak; top[leak] = flat[leak] + 1

    # 4 ---- the top of every column, zone by zone
    Gn = np.clip(0.62 * P["green"] + 0.16 + 0.13 * n60 + 0.09 * n20, 0, 1)
    # within about 100 m of the lap the short turf is still straw: only a quarter of it has begun to green, in patches
    lapside = np.clip((280 - S.dist) / 80, 0, 1) * ins; q = (S.dist < 200) & ins & np.isin(Z, (Z_["mown"], Z_["rough"])); Gn = np.clip(Gn - (np.percentile(Gn[q], 76) - 0.36) * lapside, 0, 1)
    Gt = Gn + 0.05 * n8 + 0.055 * n4      # frayed at the edges: tufts of two to four blocks, not a drawn line
    name = np.full((S.d, S.w), "", "U28")
    TAN, GRASS = "stripped_birch_wood", "grass_block"
    lo4 = np.minimum.reduce([np.roll(top, s, a) for s in (1, -1) for a in (0, 1)]); hi4 = np.maximum.reduce([np.roll(top, s, a) for s in (1, -1) for a in (0, 1)])
    drop = top - lo4; slope = nd.gaussian_filter(np.hypot(*np.gradient(top.astype("float32"))), 2)
    def bands(m, field, steps):
        for upto, block in steps: q = m & (name == "") & (field < upto); name[q] = block
    m = Z == Z_["mown"]; bands(m, Gt + .2 * lapside * (Gt < .1), ((0.05, "coarse_dirt"), (0.36, TAN), (9, GRASS)))
    m = Z == Z_["rough"]; bands(m & (slope > 0.75) & ((lapside == 0) & ~((xx > -900) & (zz < -60) & ins) | (n20 < -1.9)), n20 + 0.4 * n8, ((-1.0, "coarse_dirt"), (-0.6, "rooted_dirt"))); bands(m, Gt + .2 * lapside * (Gt < .14), ((0.10, "coarse_dirt"), (0.41, TAN), (0.82, GRASS), (9, "moss_block")))
    m = Z == Z_["scrub"]; bands(m, Gt, ((0.24, "coarse_dirt"), (0.46, TAN), (0.72, GRASS), (9, "moss_block")))
    m = Z == Z_["bare"]; bands(m, n20 + 0.4 * n60, ((-0.9, "coarse_dirt"), (0.5, "packed_mud"), (1.1, "dirt_path"), (1.5, "coarse_dirt"), (9, TAN)))
    m = Z == Z_["woodland"]; bands(m, n20 + 0.5 * n60, ((-0.8, "rooted_dirt"), (0.6, "podzol"), (1.2, "coarse_dirt"), (9, "moss_block")))
    m = Z == Z_["stones"]; bands(m, n20 + 0.6 * n60, ((-1.0, "coarse_dirt"), (0.4, "gravel"), (1.3, "andesite"), (9, GRASS)))
    m = Z == Z_["basin"]; bands(m, n20 + 0.4 * n60, ((-0.4, "mud"), (0.4, "packed_mud"), (9, GRASS)))
    m = Z == Z_["solar"]; bands(m, n20, ((-0.5, "coarse_dirt"), (0.3, TAN), (9, GRASS)))
    m = Z == Z_["outer"]; bands(m, Gt, ((0.12, "coarse_dirt"), (0.40, TAN), (0.80, GRASS), (9, "moss_block")))
    # allotments: ploughed strips along each field, some rows already green
    m = Z == Z_["allotment"]; u = (xx * 0.93 + zz * 0.36); v = (-xx * 0.36 + zz * 0.93); bed_ = np.floor(v / 34).astype(int) * 31 + np.floor(u / 70).astype(int) * 17
    ridge = np.mod(np.floor(v), 4) < 2; kind_ = np.mod(bed_, 5); name[m] = np.where(ridge, "packed_mud", "coarse_dirt")[m]
    name[m & (kind_ == 3)] = "dirt_path"; crop = m & ridge & (kind_ == 1) & (drop < 2); alley = m & ((np.mod(v, 34) < 2) | (np.mod(u, 70) < 2)); name[alley] = GRASS; crop &= ~alley
    name[pad] = np.where(np.mod(np.floor(xx * 0.81 + zz * 0.58), 5) < 3, "mud", "packed_mud")[pad]; stub = pad & ~bund & ~flood & (n60 > 0.5); name[stub] = "coarse_dirt"; name[bund] = np.where(n20 > -0.3, GRASS, TAN)[bund]
    # banks of the ponds: wet to dry, and the ponds' woods come down to them
    shore = near & free & (natural[ii, jj]); name[shore & (away < 1.5)] = "mud"; name[shore & (away >= 1.5)] = np.where(n8 > 0, "packed_mud", "coarse_dirt")[shore & (away >= 1.5)]
    name[low & (name == "")] = GRASS
    todo = (name != "") & ~water & ~ext
    # what the plan guessed as a yard and is not, inside other people's margins, still gets its turf
    edges = {OWN["pit"], OWN["stand"], OWN["building"]}
    if edges: todo &= ~(np.isin(own, list(edges)) & ~np.isin(cls, [CLS[n] for n in ("grass", "wood", "scrub", "bare", "parking", "paved")]))
    # 5 ---- write: raised ground first, then cuts, then faces, then the top block
    up = todo & (top > top0); i, j = np.nonzero(up); L.columns(j + S.x0, i + S.z0, top0[i, j], top[i, j] - 1, "dirt")
    dn = todo & (top < top0); i, j = np.nonzero(dn); L.columns(j + S.x0, i + S.z0, top[i, j] + 1, top0[i, j], "air")
    # the plan's ground is a thin shell: where the surface moved, or holds water in, give it four blocks of earth below
    under = (todo & (top != top0)) | (todo & (away < 3)) | (todo & grow(flood, 1.5)); i, j = np.nonzero(under); L.columns(j + S.x0, i + S.z0, np.minimum(top[i, j], lo4[i, j]) - 4, top[i, j] - 1, "dirt")
    i, j = np.nonzero(new); L.columns(j + S.x0, i + S.z0, lv - 7, lv - 6, "dirt")
    i, j = np.nonzero(todo & (drop >= 2)); steepb = np.where(n20[i, j] + 0.5 * n8[i, j] < -0.5, "rooted_dirt", np.where(n20[i, j] < 0.9, "coarse_dirt", "packed_mud")); L.columns(j + S.x0, i + S.z0, np.maximum(lo4[i, j], 0) + 1, top[i, j] - 1, steepb)
    i, j = np.nonzero(todo & ~flood); L.put(j + S.x0, top[i, j], i + S.z0, name[i, j])
    i, j = np.nonzero(flood); L.put(j + S.x0, top[i, j] - 1, i + S.z0, "mud"); L.put(j + S.x0, top[i, j], i + S.z0, "water")

    # 6 ---- what grows on it, in clumps
    root = np.isin(name, ("grass_block", "moss_block", "podzol", "coarse_dirt", "rooted_dirt", "mud", "packed_mud")); root &= name != "packed_mud"
    built, touched = others(S, top); root &= ~built & ~touched; dress = np.zeros_like(Z, bool); ok = todo & root & free & ~P["side"] & ~flood
    def grow_(m, block): i, j = np.nonzero(m & ~dress & ok); L.put(j + S.x0, top[i, j] + 1, i + S.z0, block); dress[i, j] = True
    zone = lambda *n: np.isin(Z, [Z_[q] for q in n])
    # thick on ground between dry and green, so the change is a gradient and not a line
    mid = np.clip(1 - np.abs(Gn - 0.50) / 0.14, 0, 1)
    ok2 = ok; ok = todo & root & ((own == 0) | (own == OWN["track"])) & (cls == CLS["grass"]) & ~flood            # low tufts also between the barriers, on turf only
    grow_(zone("mown") & (chance < (0.42 - 0.30 * lapside) * mid) & (S.dist > 8), "short_dry_grass"); ok = ok2
    grow_(zone("rough", "scrub") & (n8 + 0.7 * n20 > 1.35) & (chance < 0.5), "tall_dry_grass")
    grow_(zone("rough", "scrub", "basin", "solar", "outer") & (chance < 0.50 * mid + 0.05), "short_dry_grass")
    grow_(zone("rough", "scrub") & (n20 - 0.5 * n60 > 1.3) & (chance < 0.3), "bush")
    grow_(zone("rough", "scrub", "outer") & (n8 - n20 > 1.2) & (chance < 0.22), "short_grass")
    fern = zone("woodland") & (n20 - n8 > 1.4) & (chance < 0.25); grow_(fern, "fern")
    lit = zone("woodland") & (n20 + n8 < -0.8) & (chance < 0.35); face = np.array([f"leaf_litter[facing={f},segment_amount={k}]" for f in ("north", "east", "south", "west") for k in (2, 3, 4)])
    i, j = np.nonzero(lit & ~dress & ok); L.put(j + S.x0, top[i, j] + 1, i + S.z0, face[rng.integers(0, len(face), len(i))]); dress[i, j] = True
    grow_(crop & (chance < 0.7), "fern")
    # reeds stand where the bank is level with the water
    reed = shore & (away < 1.1) & (top == wl) & (n20 + 0.3 * n8 > 0.25) & ~dress & todo & ~built & ~touched; i, j = np.nonzero(reed); h = rng.integers(2, 5, len(i))
    L.columns(j + S.x0, i + S.z0, top[i, j] + 1, top[i, j] + h, "sugar_cane"); dress[i, j] = True
    i, j = np.nonzero(natural & (into > 2) & (into < 12) & (n20 > 1.2) & (chance < 0.16)); L.put(j + S.x0, level[i, j] + 1, i + S.z0, "lily_pad")
    # low bushes in clumps on rough ground: a few blocks of leaves, never between the barriers
    c = ok & zone("rough", "scrub") & ~dress & (S.dist > 36); s = 0.9 * n8 + 0.5 * n20 + np.where(Z == Z_["scrub"], 0.7, 0); hump = c & (s > 1.75); i, j = np.nonzero(hump)
    h = np.clip(1 + (s[i, j] - 1.75) * 2.2, 1, 4).astype(int); L.columns(j + S.x0, i + S.z0, top[i, j] + 1, top[i, j] + h, np.where(n60[i, j] > 0.3, "azalea_leaves", np.where(n60[i, j] > -0.8, "oak_leaves", "mangrove_leaves"))); dress[i, j] = True

    # 7 ---- solar farms: rows of dark panels on posts, low side to the south
    m = (Z == Z_["solar"]) & free & todo; v = zz + 0 * xx; u = xx + 0 * zz             # square to the blocks, the high side to the north
    k = np.mod(np.floor(v), SOLAR_ROW); lane = np.mod(np.floor(u), 44) < 4; row = m & ~lane & (k < 4) & nd.binary_erosion(m, iterations=2)
    row = row & big(row, 40) & ~built; base = nd.maximum_filter(np.where(row, top, -99), 5); i, j = np.nonzero(row); kk = k[i, j]; y = base[i, j] + 1
    slab = np.where(kk < 2, 2, 1); half = np.where((kk == 0) | (kk == 2), "top", "bottom")
    L.put(j + S.x0, y + slab, i + S.z0, np.char.add(np.char.add("deepslate_tile_slab[type=", half), "]")); L.columns(j + S.x0, i + S.z0, top[i, j] + 1, y + slab - 1, np.where(np.mod(np.floor(u[i, j]), 6) < 1, "air", "air"))
    post = (np.mod(np.floor(u[i, j]), 6) < 1.5) & (kk >= 1) & (kk < 3); L.columns(j[post] + S.x0, i[post] + S.z0, top[i, j][post] + 1, (y + slab - 1)[post], "andesite_wall")
    lone = np.zeros(row.shape, "int32"); lone[i, j] = y + slab; held = np.zeros(row.shape, bool); held[i[post], j[post]] = True
    for h_ in np.unique(lone[i, j]):                                      # a panel cut off by a step in the ground gets a post of its own
        lab, n_ = nd.label(lone == h_); ok_ = np.zeros(n_ + 1, bool); ok_[lab[held]] = True; q, f = np.unique(lab.ravel(), return_index=True)
        for g in f[(q > 0) & ~ok_[q]]: a, c = divmod(g, row.shape[1]); L.columns([c + S.x0], [a + S.z0], [top[a, c] + 1], [h_ - 1], "andesite_wall")
    dress |= row
    L.save(); q = os.path.join(DATA, "land_plan.npz")
    np.savez(q, ext=ext, dress=dress, zone=Z, top=top.astype("int16"), water=water | flood, hard=P["hard"], side=P["side"], ground=np.isin(name, ("grass_block", "moss_block", "podzol", "coarse_dirt", "rooted_dirt", "mud")), solar=row, n20=n20, n60=n60, n160=n160, green=Gn)
    print({k: int((Z == v).sum()) for k, v in Z_.items() if v})


if __name__ == "__main__":
    main()
