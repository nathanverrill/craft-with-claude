"""What every builder of a circuit shares: the site plan, coordinates, and layers of blocks.

Nothing here reads or writes a Minecraft world. A builder reads the site plan, puts blocks in a Layer and saves it;
`compose.py` joins the layers and `world.py` writes the world.

Blocks are half a metre. x runs along the main straight in race direction, z to its right, y up:
    x = 2 * metres past the finish line,  z = -2 * metres left of the straight's centre line,  y = 2 * metres above sea level
so the main straight, the pit building and the main stand lie square to the blocks. (North is not -z: see Site.north.)
"""
import json
import os
from functools import cached_property

import numpy as np
from pyproj import Transformer
from rasterio.features import rasterize
from shapely import contains_xy
from shapely.geometry import shape
from shapely.ops import transform

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data", "minecraft", "suzuka")
CIRCUIT = os.path.join(ROOT, "data", "circuits", "suzuka", "circuit.geojson")
SURROUND = os.path.join(ROOT, "data", "circuits", "suzuka", "surroundings.geojson")

ORIGIN = np.array([49256.88011751, -127998.6641543])          # the finish line on the centre line, EPSG:6674
ALONG = np.array([0.64187389, -0.76681022])                    # the main straight's direction
LEFT = np.array([0.76681022, 0.64187389])
_T = Transformer.from_crs(4326, 6674, always_xy=True)

CLS = dict(outside=0, grass=1, wood=2, scrub=3, field=4, water=5, bare=6, parking=7, road=8, path=9, paved=10, kart=11,
           runoff_asphalt=12, runoff_green=13, gravel=14, pit=15, track=16, kerb=17, building=18, stand=19)
OWN = dict(free=0, track=1, pit=2, stand=3, building=4, landmark=5, road=6, water=7)


def blocks(e, n):
    """EPSG:6674 metres to (x, z) blocks, not rounded."""
    d0, d1 = np.asarray(e) - ORIGIN[0], np.asarray(n) - ORIGIN[1]
    return 2 * (d0 * ALONG[0] + d1 * ALONG[1]), -2 * (d0 * LEFT[0] + d1 * LEFT[1])


def metres(x, z):
    """(x, z) blocks to EPSG:6674 metres."""
    a, b = np.asarray(x) / 2, -np.asarray(z) / 2
    return ORIGIN[0] + a * ALONG[0] + b * LEFT[0], ORIGIN[1] + a * ALONG[1] + b * LEFT[1]


def geom(g):
    """GeoJSON geometry (longitude, latitude) to a shapely shape in block coordinates (x, z)."""
    return transform(lambda x, y, z=None: blocks(*_T.transform(x, y)), shape(g))


def features(path=CIRCUIT):
    return [(f["properties"], geom(f["geometry"])) for f in json.load(open(path))["features"]]


class Site:
    """The plan of the ground. Arrays are indexed [z - z0, x - x0]; `at(name, x, z)` looks one up in world coordinates.

    top    y of the top solid ground block        cls   what the ground is (CLS)      own   who may build there (OWN)
    lap    metres round the lap of the nearest track centre (NaN when over 80 m away)  lat   metres left (+) or right (-) of it
    canopy tree height in metres                  rgb   the aerial photograph
    """

    def __init__(self):
        self.info = json.load(open(os.path.join(DATA, "site.json")))
        self.x0, self.z0, self.w, self.d = (self.info[k] for k in ("x0", "z0", "w", "d"))
        self.north = self.info["north"]            # the world direction (dx, dz) of true north

    def __getattr__(self, name):
        p = os.path.join(DATA, f"site_{name}.npy")
        if name.startswith("_") or not os.path.exists(p):
            raise AttributeError(name)
        v = np.load(p, mmap_mode="r")
        self.__dict__[name] = v
        return v

    def at(self, name, x, z):
        x, z = np.asarray(x), np.asarray(z)
        i, j = np.clip(z - self.z0, 0, self.d - 1), np.clip(x - self.x0, 0, self.w - 1)
        return getattr(self, name)[i, j]

    def cells(self, shp, touch=False):
        """World (x, z) arrays of the columns whose middle lies in a shapely shape given in block coordinates."""
        if shp.is_empty:
            return np.empty(0, int), np.empty(0, int)
        x0, z0, x1, z1 = shp.bounds
        x0, z0 = max(int(np.floor(x0)) - 1, self.x0), max(int(np.floor(z0)) - 1, self.z0)
        x1, z1 = min(int(np.ceil(x1)) + 1, self.x0 + self.w), min(int(np.ceil(z1)) + 1, self.z0 + self.d)
        if x1 <= x0 or z1 <= z0:
            return np.empty(0, int), np.empty(0, int)
        from affine import Affine
        m = rasterize([shp], out_shape=(z1 - z0, x1 - x0), transform=Affine(1, 0, x0, 0, 1, z0), all_touched=touch, dtype="uint8")
        i, j = np.nonzero(m)
        return j + x0, i + z0

    @cached_property
    def line(self):
        """The lap: arrays lap (m), x, z (blocks), y (road surface top block), level, width_m, left (unit normal dx, dz)."""
        d = np.load(os.path.join(DATA, "line.npz"))
        return {k: d[k] for k in d}

    def on_lap(self, lap, left=0.0):
        """World x, z (not rounded) at `lap` metres round the lap and `left` metres left of the centre (minus = right)."""
        L, lap = self.line, np.asarray(lap, float) % 5807
        i = np.rint(lap * 4).astype(int) % len(L["lap"])       # the line holds a point every 0.25 m
        return L["x"][i] + 2 * left * L["nx"][i], L["z"][i] + 2 * left * L["nz"][i]


class Layer:
    """Blocks of one builder. Later puts replace earlier ones. 'air' is a real entry: it carves."""

    def __init__(self, name, owner):
        self.name, self.owner = name, owner
        self.palette, self.parts = {}, []

    def put(self, x, y, z, block):
        """x, y, z: numbers or arrays that broadcast together. block: a name, or an array of names of that shape."""
        x, y, z = np.broadcast_arrays(np.asarray(x), np.asarray(y), np.asarray(z))
        x, y, z = (np.rint(v).astype(np.int32).ravel() for v in (x, y, z))
        if x.size == 0:
            return
        if isinstance(block, str):
            b = np.full(x.size, self.palette.setdefault(block, len(self.palette)), np.uint16)
        else:
            names, inv = np.unique(np.broadcast_to(np.asarray(block), np.shape(block)).ravel(), return_inverse=True)
            ids = np.array([self.palette.setdefault(str(n), len(self.palette)) for n in names], np.uint16)
            b = ids[inv]
            if b.size != x.size:
                raise ValueError(f"{b.size} blocks for {x.size} places")
        self.parts.append((x, y, z, b))

    def box(self, x0, y0, z0, x1, y1, z1, block):
        """Both corners included."""
        x0, x1 = sorted((int(x0), int(x1)))
        y0, y1 = sorted((int(y0), int(y1)))
        z0, z1 = sorted((int(z0), int(z1)))
        g = np.mgrid[x0:x1 + 1, y0:y1 + 1, z0:z1 + 1]
        self.put(g[0], g[1], g[2], block)

    def columns(self, x, z, y0, y1, block):
        """Fill each column (x[i], z[i]) from y0[i] to y1[i], both included (numbers or arrays)."""
        x, z, y0, y1 = (v.ravel() for v in np.broadcast_arrays(*(np.asarray(v) for v in (x, z, y0, y1))))
        n = np.maximum(np.rint(y1).astype(int) - np.rint(y0).astype(int) + 1, 0)
        k = np.repeat(np.arange(len(x)), n)
        step = np.arange(n.sum()) - np.repeat(np.cumsum(n) - n, n)
        self.put(x[k], np.rint(y0).astype(int)[k] + step, z[k], block if isinstance(block, str) else np.asarray(block).ravel()[k])

    def cells(self):
        """x, y, z, id arrays with one entry a place (the last put wins), and the palette's names."""
        if not self.parts:
            e = np.empty(0, np.int32)
            return e, e, e, np.empty(0, np.uint16), []
        x, y, z, b = (np.concatenate([p[i] for p in self.parts]) for i in range(4))
        key = ((x.astype(np.int64) + 32768) << 32) | ((z.astype(np.int64) + 32768) << 16) | (y.astype(np.int64) + 1024)
        _, last = np.unique(key[::-1], return_index=True)
        i = len(key) - 1 - last
        return x[i], y[i], z[i], b[i], list(self.palette)

    def save(self):
        x, y, z, b, names = self.cells()
        os.makedirs(os.path.join(DATA, "layers"), exist_ok=True)
        p = os.path.join(DATA, "layers", f"{self.name}.npz")
        t = p[:-4] + f".{os.getpid()}.tmp.npz"             # others may be reading the old one
        np.savez(t, x=x, y=y, z=z, b=b, palette=np.array(names), owner=self.owner)
        os.replace(t, p)
        print(f"{self.name}: {len(x):,} blocks, {len(names)} kinds" + (f", x {x.min()}..{x.max()} y {y.min()}..{y.max()} z {z.min()}..{z.max()}" if len(x) else ""))
        return p


VOLUME = os.path.join(DATA, "volume" + ("_" + os.environ["VOL"] if os.environ.get("VOL") else ""))


def inside(shp, x, z):
    return contains_xy(shp, np.asarray(x, float), np.asarray(z, float))


def heights():
    """The height list (data/heights/suzuka/heights.json) by OpenStreetMap way id."""
    d = json.load(open(os.path.join(ROOT, "data/heights/suzuka/heights.json")))["items"]
    out = {}
    for i in d:
        if i.get("osm_way"):
            out.setdefault(i["osm_way"], []).append(i)
    return out


def text(s, height=7, font="/System/Library/Fonts/Helvetica.ttc", index=1):
    """Lettering as a boolean array [row from the top, column], `height` blocks tall, for signs and boards."""
    from PIL import Image, ImageDraw, ImageFont
    f = ImageFont.truetype(font, height * 8, index=index)
    l, t, r, b = f.getbbox(s)
    im = Image.new("L", (r - l + 8, b - t + 8))
    ImageDraw.Draw(im).text((4 - l, 4 - t), s, font=f, fill=255)
    im = im.crop(im.getbbox())
    im = im.resize((max(1, round(im.width * height / im.height)), height), Image.BOX)
    return np.asarray(im) > 110
