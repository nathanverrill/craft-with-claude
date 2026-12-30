"""What buildings.py and roads.py share: the plan, the ground carried on under the hotel and the park's east side, and small tools.

The plan's real land ends 200 m from the circuit's own things and slopes down to the flat world from there. The hotel, the
bowling hall, the bath house and some rides stand on that slope, so the real ground is carried on under and round them (PARK).
"""
import os, sys, hashlib
import numpy as np
import rasterio
from affine import Affine
from rasterio.features import rasterize
from scipy import ndimage as nd
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from kit import CLS, DATA, OWN, ROOT, SURROUND, Layer, Site, blocks, features, heights, metres, text

S = Site()
X0, Z0, W, D = S.x0, S.z0, S.w, S.d
A = Affine(1, 0, X0, 0, 1, Z0)
OWNER, KIND, INSIDE, RGB = (np.asarray(getattr(S, n)) for n in ("own", "cls", "inside", "rgb"))
SUR, CIRC = features(SURROUND), features()
PARK = {465595141, 465595144, 465595143, 308691946, 466596481, 308691933, 466435887, 308691934, 466058485, 466058488, 466058460,
        902160271, 466891877, 466012478, 466012479, 466012480, 308691932, 308691950}
osm = lambda p: int(p["osm"].split("/")[1]) if p.get("osm") else 0
ras = lambda shapes, touch=False: rasterize([(s, 1) for s in shapes if not s.is_empty], out_shape=(D, W), transform=A, all_touched=touch, dtype="uint8") > 0 if shapes else np.zeros((D, W), bool)


def rng(*key):
    """The same choice every time for the same thing."""
    return np.random.default_rng(int(hashlib.md5(repr(key).encode()).hexdigest()[:12], 16))


def _ground():
    top = np.asarray(S.top).astype("int32").copy()
    m = ras([g for p, g in SUR if p["layer"] == "building" and osm(p) in PARK])
    far = nd.distance_transform_edt(~m)
    i, j = np.nonzero((far < 170) & ~INSIDE)
    d = rasterio.open(os.path.join(ROOT, "data/geopackage/suzuka/derived/gsi_dem5a.tif")); h = nd.gaussian_filter(d.read(1).astype("float32"), 2)
    e, n = metres(j + X0 + .5, i + Z0 + .5); inv = ~d.transform
    real = 2 * nd.map_coordinates(h, [inv.d * e + inv.e * n + inv.f - .5, inv.a * e + inv.b * n + inv.c - .5], order=1, mode="nearest") - 1
    want = np.rint(real - np.maximum(far[i, j] - 14, 0) * .62).astype(int)
    new = np.maximum(top[i, j], want); ext = np.zeros((D, W), bool); ext[i, j] = new > top[i, j]
    top[i, j] = new
    return top, ext


TOP, EXT = _ground()                                   # the ground as my layers leave it; where I raised it
at = lambda a, x, z: a[np.clip(np.asarray(z) - Z0, 0, D - 1), np.clip(np.asarray(x) - X0, 0, W - 1)]


def cells(g, touch=False):
    return S.cells(g, touch)


def lay_ground(L):
    """The raised ground itself: grass on a shell of earth down to its lowest neighbour."""
    lo = np.minimum.reduce([np.roll(TOP, s, a) for s in (1, -1) for a in (0, 1)])
    i, j = np.nonzero(EXT); x, z = j + X0, i + Z0
    L.columns(x, z, np.minimum(lo[i, j], TOP[i, j]) - 3, TOP[i, j] - 1, "dirt"); L.put(x, TOP[i, j], z, "grass_block")


# aerial colours to one roof block: name, colour as the photograph shows it
ROOFS = [("smooth_quartz", (240, 238, 232)), ("polished_diorite", (200, 200, 198)), ("light_gray_concrete", (165, 163, 158)), ("polished_andesite", (140, 138, 136)), ("light_gray_wool", (150, 150, 145)),
         ("cyan_terracotta", (100, 98, 98)), ("gray_concrete", (72, 72, 76)), ("deepslate_tiles", (58, 60, 64)), ("cyan_concrete", (74, 92, 120)), ("cyan_wool", (110, 130, 160)), ("light_blue_concrete", (85, 150, 200)),
         ("dark_prismarine", (70, 100, 110)), ("waxed_weathered_cut_copper", (140, 175, 145)), ("red_terracotta", (170, 95, 90)), ("terracotta", (165, 125, 115)), ("light_gray_terracotta", (112, 95, 85)), ("mud_bricks", (145, 128, 112)), ("smooth_sandstone", (215, 205, 175)), ("green_terracotta", (80, 95, 65))]


def roof_colour(rgb):
    r = np.asarray(rgb, float); d = [np.sum((r - np.array(c)) ** 2) + 2.5 * np.sum(((r - r.mean()) - (np.array(c) - np.mean(c))) ** 2) for _, c in ROOFS]
    return ROOFS[int(np.argmin(d))][0]


SLAB = {"smooth_quartz": "smooth_quartz_slab", "polished_diorite": "polished_diorite_slab", "polished_andesite": "polished_andesite_slab", "deepslate_tiles": "deepslate_tile_slab", "dark_prismarine": "dark_prismarine_slab",
        "waxed_weathered_cut_copper": "waxed_weathered_cut_copper_slab", "mud_bricks": "mud_brick_slab", "smooth_sandstone": "smooth_sandstone_slab", "light_gray_concrete": "smooth_stone_slab", "light_gray_wool": "andesite_slab"}


# ---- the race road is the track builder's: nothing of ours is written on it or in the twelve blocks over it
RACE = np.full((D, W), -999, "int16"); _t = os.path.join(DATA, "layers", "track.npz")
if os.path.exists(_t):
    _d = np.load(_t); _k = np.isin(_d["b"], [n for n, b in enumerate(_d["palette"]) if str(b).split("[")[0] in ("smooth_basalt", "polished_basalt", "white_concrete", "nether_wart_block")])
    np.maximum.at(RACE, (_d["z"][_k].astype(int) - Z0, _d["x"][_k].astype(int) - X0), _d["y"][_k].astype("int16"))


class TownLayer(Layer):
    def put(self, x, y, z, block):
        x, y, z = (np.rint(v).astype(int).ravel() for v in np.broadcast_arrays(np.asarray(x), np.asarray(y), np.asarray(z)))
        t = RACE[np.clip(z - Z0, 0, D - 1), np.clip(x - X0, 0, W - 1)]; ok = ~((t > -999) & (y >= t - 1) & (y <= t + 12))
        if not ok.all(): x, y, z = x[ok], y[ok], z[ok]; block = block if isinstance(block, str) else np.asarray(block).ravel()[ok]
        super().put(x, y, z, block)


def race_strip():
    """Everything between the barriers of the circuit, and every cell within 11 blocks of a barrier: no lamp or pole may stand here."""
    ln = S.line; walls = [g for p, g in CIRC if p["layer"] == "barrier"]; near = ras([g.buffer(1.5) for g in walls]); road = ras([g for p, g in CIRC if p["layer"] == "track_surface"]); out = ras([g.buffer(11) for g in walls]) | nd.binary_dilation(road, iterations=16)
    n = len(ln["lap"]); jj = np.arange(0, n, 2)
    for side in (1, -1):
        r = np.arange(0, 120, .8); x = ln["x"][jj][:, None] + side * r * ln["nx"][jj][:, None]; z = ln["z"][jj][:, None] + side * r * ln["nz"][jj][:, None]
        a, b = np.clip(np.floor(z).astype(int) - Z0, 0, D - 1), np.clip(np.floor(x).astype(int) - X0, 0, W - 1); hit = near[a, b] & (r > 8); end = np.where(hit.any(1), hit.argmax(1), 0); k = np.arange(len(r)) <= end[:, None]; out[a[k], b[k]] = True
    return nd.binary_closing(out, iterations=2) | out
