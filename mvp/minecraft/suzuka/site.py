"""The plan of the ground at Suzuka, on the half-metre block grid. Reads maps and heights; writes data/minecraft/suzuka/site_*.npy."""
import json, os, sys
import numpy as np
import rasterio
from affine import Affine
from rasterio.features import rasterize
from scipy import ndimage as nd
from scipy.spatial import cKDTree
from shapely.geometry import LineString
from shapely.ops import unary_union
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from kit import CLS, DATA, ORIGIN, OWN, ROOT, SURROUND, blocks, features, metres
from pyproj import Transformer

RAS = os.path.join(ROOT, "data/geopackage/suzuka/derived/")
MARGIN, SKIRT = 2 * 200, 300              # blocks of real land round the circuit's own things; then a slope down to the flat world
circ, sur = features(), features(SURROUND)
own = [g for p, g in circ if p["layer"] in ("track_surface", "runoff", "stand", "building", "landmark", "barrier", "other_track", "pit_lane_area")]
land = unary_union([g.buffer(MARGIN, 16) for g in own])
# only where the pictures and heights reach
b = rasterio.open(RAS + "gsi_dem5a.tif").bounds
c = [blocks(e, n) for e, n in ((b.left + 15, b.bottom + 15), (b.left + 15, b.top - 15), (b.right - 15, b.top - 15), (b.right - 15, b.bottom + 15))]
from shapely.geometry import Polygon
land = land.intersection(Polygon(c)).buffer(-60).buffer(60).simplify(1)
x0, z0, x1, z1 = land.bounds
snap = lambda v, up: int((np.ceil if up else np.floor)(v / 16)) * 16
x0, z0, x1, z1 = snap(x0 - SKIRT, 0), snap(z0 - SKIRT, 0), snap(x1 + SKIRT, 1), snap(z1 + SKIRT, 1)
W, D = x1 - x0, z1 - z0
print("grid", x0, z0, W, D, f"{W * D / 1e6:.1f} M columns")
A = Affine(1, 0, x0, 0, 1, z0)
ras = lambda shapes, val=1, touch=False: rasterize([(s, val) for s in shapes if not s.is_empty], out_shape=(D, W), transform=A, all_touched=touch, dtype="uint8") if shapes else np.zeros((D, W), "uint8")
inside = ras([land]) > 0
save = lambda n, v: np.save(os.path.join(DATA, f"site_{n}.npy"), v)

def sample(path, order=1, mode="nearest", bands=None):
    d = rasterio.open(path); T = None
    if d.crs.to_epsg() != 6674:
        T = Transformer.from_crs(6674, d.crs, always_xy=True)
    out = []
    img = [d.read(i + 1).astype("float32") for i in range(d.count)]
    if order == 1 and abs(d.res[0]) < 0.5:                  # finer than a block: average first
        img = [nd.uniform_filter(i, 2) for i in img]
    for r in range(0, D, 500):
        zz, xx = np.mgrid[r:min(r + 500, D), 0:W]
        e, n = metres(xx + x0 + 0.5, zz + z0 + 0.5)
        if T: e, n = T.transform(e, n)
        inv = ~d.transform
        cc, rr = inv.a * e + inv.b * n + inv.c - 0.5, inv.d * e + inv.e * n + inv.f - 0.5
        out.append(np.stack([nd.map_coordinates(i, [rr, cc], order=order, mode=mode) for i in img]))
    return np.concatenate(out, 1)

H = sample(RAS + "gsi_dem5a.tif")[0]
hole = nd.binary_dilation(~(H > 1.5), iterations=14)              # the survey has no heights over ponds: take the bank's
if hole.any():
    q = nd.distance_transform_edt(hole, return_distances=False, return_indices=True)
    H = H[q[0], q[1]]
H = nd.gaussian_filter(H, 2)
rgb = np.clip(sample(RAS + "esri.tif"), 0, 255).astype("uint8")
save("rgb", np.moveaxis(rgb, 0, -1))
save("canopy", np.clip(sample(os.path.join(ROOT, "data/heights/suzuka/tree_heights_meta.tif"), 1)[0], 0, 40).astype("float32"))

# ---- the lap
st = sorted(((p["lap_m"], p["height_m"], p["level"], p["width_m"]) for p, g in circ if p["layer"] == "station"))
cl = next(g for p, g in circ if p["layer"] == "centreline")
xy = np.array(cl.coords)
if np.hypot(*(xy[0] - xy[-1])) > 0.1: xy = np.vstack([xy, xy[:1]])
s = np.r_[0, np.cumsum(np.hypot(*np.diff(xy, axis=0).T))]
s *= 5807 / s[-1]
lap = np.arange(0, 5807, 0.25)
lx, lz = np.interp(lap, s, xy[:, 0]), np.interp(lap, s, xy[:, 1])
print("line starts at", lx[0].round(1), lz[0].round(1), "and at 100 m is", lx[400].round(1), lz[400].round(1))
S = np.array(st)
hz = np.interp(lap, np.r_[S[:, 0] - 5807, S[:, 0], S[:, 0] + 5807], np.tile(S[:, 1], 3))
hz = nd.gaussian_filter1d(hz, 24, mode="wrap")
wd = np.interp(lap, np.r_[S[:, 0] - 5807, S[:, 0], S[:, 0] + 5807], np.tile(S[:, 3], 3))
lev = np.interp(lap, S[:, 0], S[:, 2]) > 0.5
tx, tz = np.gradient(nd.gaussian_filter1d(lx, 4, mode="wrap")), np.gradient(nd.gaussian_filter1d(lz, 4, mode="wrap"))
t = np.hypot(tx, tz); nx, nz = tz / t, -tx / t                 # left of travel, with z to the right
np.savez(os.path.join(DATA, "line.npz"), lap=lap, x=lx, z=lz, y=np.rint(2 * hz).astype(int) - 1, h=hz, level=lev, width_m=wd, nx=nx, nz=nz)
near = ras([cl.buffer(160)]) > 0
i, j = np.nonzero(near)
tree = cKDTree(np.c_[lx, lz])
_, k = tree.query(np.c_[j + x0 + 0.5, i + z0 + 0.5], workers=-1)
LAP, LAT = np.full((D, W), np.nan, "float32"), np.full((D, W), np.nan, "float32")
LAP[i, j] = lap[k]
LAT[i, j] = ((j + x0 + 0.5 - lx[k]) * nx[k] + (i + z0 + 0.5 - lz[k]) * nz[k]) / 2
save("lap", LAP); save("lat", LAT)

# ---- heights: the road's own smooth profile near the road, the survey elsewhere
tr0 = ras([g for p, g in circ if p["layer"] == "track_surface" and p["level"] == 0], touch=True) > 0
pit = ras([g for p, g in circ if p["layer"] == "pit_lane_area"]) > 0
low = np.nonzero(~lev)[0]
_, k0 = cKDTree(np.c_[lx[low], lz[low]]).query(np.c_[j + x0 + 0.5, i + z0 + 0.5], workers=-1)
road = np.zeros((D, W), "float32"); road[i, j] = hz[low][k0]
dist = nd.distance_transform_edt(~tr0)
w = np.clip(1 - (dist - 3) / 24, 0, 1) * near; w = w * w * (3 - 2 * w)
flat = nd.gaussian_filter(H, 6)
soft = ras([g for p, g in sur if p["layer"] == "parking"] + [g for p, g in circ if p["layer"] in ("pit_lane_area", "building")]) > 0
soft = nd.gaussian_filter(soft.astype("float32"), 4)
H = H * (1 - soft) + flat * soft
H = H * (1 - w) + road * w

# ---- what the ground is
r, g, bl = (rgb[q].astype("float32") for q in range(3))
r, g, bl = (nd.uniform_filter(v, 3) for v in (r, g, bl))
mx, mn = np.maximum(np.maximum(r, g), bl), np.minimum(np.minimum(r, g), bl)
grey = (mx - mn) < 0.13 * mx + 4
exg = (2 * g - r - bl) / (r + g + bl + 1)
C = np.full((D, W), CLS["grass"], "uint8")
C[(exg < 0.03)] = CLS["bare"]
C[grey & (mx > 165)] = CLS["paved"]
C[grey & (mx <= 165) & (mx > 60)] = CLS["parking"]
votes = np.stack([nd.uniform_filter((C == CLS[n]).astype("float32"), 9) for n in ("grass", "bare", "paved", "parking")])
C = np.array([CLS[n] for n in ("grass", "bare", "paved", "parking")], "uint8")[votes.argmax(0)]
can = np.load(os.path.join(DATA, "site_canopy.npy"))
C[(can > 3) & np.isin(C, (CLS["parking"], CLS["bare"]))] = CLS["grass"]
def lay(name, shapes, touch=False):
    if shapes: C[ras(shapes, touch=touch) > 0] = CLS[name]
of = lambda feats, l, f=lambda p: True: [g for p, g in feats if p["layer"] == l and f(p)]
WIDTH = dict(trunk=14, trunk_link=7, primary=10, secondary=9, tertiary=7, unclassified=5.5, residential=5.5, service=5, track=3, footway=2.5, path=2, steps=2.5, raceway=9)
kind = lambda p: next((t.split("=")[1] for t in (p.get("tags") or "").split(", ") if t.startswith("highway=")), "service")
ground_level = lambda p: "tunnel=yes" not in (p.get("tags") or "") and "bridge=yes" not in (p.get("tags") or "")
lay("grass", of(sur, "grass", ground_level)); lay("field", of(sur, "field")); lay("scrub", of(sur, "scrub")); lay("wood", of(sur, "wood"))
lay("parking", of(sur, "parking"))
water = of(sur, "water") + of(circ, "water"); lay("water", water)
small = ("footway", "path", "steps", "track")
rd = [(p, g) for p, g in sur if p["layer"] == "road" and ground_level(p)]
lay("path", [g.buffer(WIDTH[kind(p)]) for p, g in rd if kind(p) in small])
lay("kart", [g.buffer(2 * 4.5) for p, g in circ if p["layer"] == "other_track"] + [g.buffer(9) for p, g in rd if kind(p) == "raceway"])
lay("road", [g.buffer(WIDTH.get(kind(p), 5)) for p, g in rd if kind(p) not in small + ("raceway",)])
stands, blds = of(circ, "stand"), of(sur, "building") + of(circ, "building")
lay("building", blds); lay("stand", stands)
lay("runoff_asphalt", of(circ, "runoff", lambda p: p["surface"] == "asphalt" or (p["surface"] == "painted asphalt" and p.get("colour") != "green")))
lay("gravel", of(circ, "runoff", lambda p: p["surface"] == "gravel"))
lay("runoff_green", of(circ, "runoff", lambda p: p.get("colour") == "green"))
lay("pit", of(circ, "pit_lane_area")); lay("kerb", of(circ, "kerb"))
lay("track", of(circ, "track_surface", lambda p: p["level"] == 0))
# water lies level
lab, n = nd.label(C == CLS["water"])
for q, sl in enumerate(nd.find_objects(lab), 1):
    m = lab[sl] == q
    H[sl][m] = np.percentile(H[sl][m], 10) - 0.5

# ---- who may build where: the reservation is everything between the barriers
O = np.zeros((D, W), "uint8")
O[C == CLS["water"]] = OWN["water"]; O[C == CLS["road"]] = OWN["road"]
O[ras([g.buffer(2) for g in blds]) > 0] = OWN["building"]
O[ras([g.buffer(4) for g in stands]) > 0] = OWN["stand"]
O[ras([g.buffer(3) for p, g in circ if p["layer"] == "building"]) > 0] = OWN["pit"]
O[ras([g.buffer(2 * (28 if g.geom_type != "Point" else 4)) for p, g in circ if p["layer"] == "landmark"]) > 0] = OWN["landmark"]
keep = [g.buffer(3) for p, g in circ if p["layer"] in ("track_surface", "runoff", "kerb") and not (p.get("level") == 1)] + [g.buffer(3) for p, g in circ if p["layer"] == "barrier"]
O[ras(keep) > 0] = OWN["track"]; O[pit] = OWN["track"]

# ---- the slope down to the flat world outside
top = np.rint(2 * H).astype("int32") - 1
d, (ii, jj) = nd.distance_transform_edt(~inside, return_indices=True)
edge = nd.gaussian_filter(np.where(inside, 0, top[ii, jj]).astype("float32"), 12) / np.maximum(nd.gaussian_filter((~inside).astype("float32"), 12), 1e-3)
rng = np.random.default_rng(7)
bump = nd.gaussian_filter(rng.normal(size=(D // 16 + 1, W // 16 + 1)), 2); bump = nd.zoom(bump / bump.std(), 16, order=1)[:D, :W]
u = np.clip(d / (SKIRT * 0.85) + 0.05 * bump * np.minimum(d / 40, 1), 0, 1)
fall = 1 - u * u * (3 - 2 * u)
out = np.rint(np.where(d < 12, top[ii, jj] * (1 - d / 12) + edge * d / 12, edge) * fall).astype("int32")
top = np.where(inside, top, np.maximum(out, 0))
C[~inside] = CLS["grass"]; C[~inside & (top <= 0)] = CLS["outside"]; O[~inside] = 0
save("top", top.astype("int16")); save("cls", C); save("own", O); save("inside", inside)
save("dist", np.minimum(dist, 60000).astype("float32"))
north = blocks(ORIGIN[0], ORIGIN[1] + 1000)
north = [float(v) / np.hypot(*north) for v in north]
json.dump(dict(x0=x0, z0=z0, w=W, d=D, north=north, blocks_per_metre=2, y="2 x metres above sea level", crs="EPSG:6674", origin=list(ORIGIN)), open(os.path.join(DATA, "site.json"), "w"), indent=1)
print("land", f"{inside.mean() * W * D / 1e6:.1f} M columns; ground y {top[inside].min()}..{top[inside].max()}; north is", np.round(north, 3))
print({n: int((C == v).sum()) for n, v in CLS.items()})
