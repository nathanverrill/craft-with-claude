#!/usr/bin/env python3
"""Hungaroring, the ground: any 128 x 128 tile of the HUN plot, in PearlescentMoon's way.

Run from app/:
    python3 builds/hungaroring/ground/gen.py order            # the tiles, lap first
    python3 builds/hungaroring/ground/gen.py tile I J [--dry]  # one tile: chunks, read, grids, put, compare, done
    python3 builds/hungaroring/ground/gen.py loop [N]          # the next N tiles not done yet
    python3 builds/hungaroring/ground/gen.py plan I J [I2 J2]  # a top-down picture of the planned ground

Purpose: the land the Hungaroring sits in: a bowl in the rolling hills north-east of
Budapest, by Mogyoród, in high summer. References: the aerial photos (olive grass banks,
dense oak and black-locust woods, tan dry patches) and the farmland of the Gödöllő hills
(wheat and stubble, sunflowers, maize, vineyards on the south slopes, poplar rows).

Exaggerated feature: the bowl. The banks inside about 150 m of the lap are kept open,
smooth grass, lighter toward the track and dry-tan in patches, so the lap reads as a stage
seen from every hillside; everything farther out (fields, vines, woods) is darker and busier.
Focal point: the main straight dropping to turn 1, seen from the hillside opposite the pits.
Personal touch: rolled hay bales on the stubble and a sunflower field or two.

Passes per tile (each put as soon as written):
  1. ground: the real terrain as a shell at least 6 thick, cleared above, land cover,
     fields parcel by parcel, ponds and streams (ditches dry in summer), roads, car parks,
     plain level pads under the buildings;
  2. trunks and limbs;
  3. crowns (leaf gradient by height: dark below, bright on top), hedges, vines, crops
     and ground plants.

Map data (c) OpenStreetMap contributors (ODbL); terrain from the Tilezen joerd sources;
aerial reference Imagery (c) Esri, Maxar, Earthstar Geographics (looked at, never placed).
"""

import json
import math
import os
import pickle
import random
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, os.getcwd())
from bridge import geo  # noqa: E402
from bridge.cube import to_grid  # noqa: E402

SLUG = "hungaroring"
NAME = "Hungaroring"
HERE = Path(f"builds/{SLUG}/ground")
CIR = Path(f"builds/{SLUG}")
TILES = HERE / "tiles"
F = json.load(open(CIR / "frame.json"))
FRAME = geo.Frame(F["lat0"], F["lon0"], F["scale"], F["x0"], F["z0"], F["y0"], F["base"])
BX1, BZ1, BX2, BZ2 = F["world_box"]
TILE = F["tile"]
BLEND = F["blend"]
NI = (BX2 - BX1) // TILE + 1
NJ = (BZ2 - BZ1) // TILE + 1
S = F["scale"]                       # metres a block
M = 22                               # margin planned round a tile, so tiles agree at their seams
CORRIDOR = 25 / S                    # 25 m either side of any raceway: no trees, no plants
BANK = 150 / S                       # the bowl: open grass banks within this of the lap
SHELL = 6                            # least thickness of the ground shell
TREE_GRID = max(3, round(7 / S))     # one forest tree per 7 x 7 m, jittered
PARCEL_W, PARCEL_D = round(55 / S), round(160 / S)   # field strips, long north-south
SCALE_NEAR_BUILDING = 0.8            # a tree within 30 m of a building is at most this x its height
SUN = (0.45, 0.75, 0.48)             # light from the south-east and above (x east, y up, z south)
ROOT = Path(os.getcwd()).parent      # repo root: bridge commands run from there
BY = "pearl-hungaroring"

# -- small helpers -------------------------------------------------------------


def h32(*vals) -> int:
    v = 0x9E3779B1
    for a in vals:
        v ^= (int(a) * 0x85EBCA6B + 0xC2B2AE35 + (v << 6) + (v >> 2)) & 0xFFFFFFFF
        v = (v * 0x27D4EB2F) & 0xFFFFFFFF
    return v


def rnd(*vals) -> float:
    return h32(*vals) / 4294967296.0


def vnoise(x: float, z: float, s: float, seed: int = 0) -> float:
    """Smooth value noise in [-1, 1], feature size s blocks."""
    fx, fz = x / s, z / s
    ix, iz = math.floor(fx), math.floor(fz)
    tx, tz = fx - ix, fz - iz
    tx, tz = tx * tx * (3 - 2 * tx), tz * tz * (3 - 2 * tz)

    def g(a, b):
        return rnd(a, b, seed, 77) * 2 - 1
    top = g(ix, iz) * (1 - tx) + g(ix + 1, iz) * tx
    bot = g(ix, iz + 1) * (1 - tx) + g(ix + 1, iz + 1) * tx
    return top * (1 - tz) + bot * tz


def fbm(x, z, s, seed=0):
    return 0.6 * vnoise(x, z, s, seed) + 0.3 * vnoise(x, z, s / 2.3, seed + 1) + 0.1 * vnoise(x, z, s / 5, seed + 2)


def smoothstep(t: float) -> float:
    t = min(1.0, max(0.0, t))
    return t * t * (3 - 2 * t)


def bridge(*args, check=False) -> subprocess.CompletedProcess:
    r = subprocess.run([sys.executable, "-m", "bridge", *args], cwd=ROOT, capture_output=True, text=True)
    if check and r.returncode:
        raise SystemExit(f"bridge {' '.join(args[:2])} failed: {r.stdout[-800:]} {r.stderr[-800:]}")
    return r


def status(text: str = "") -> None:
    bridge("status", "agent", BY, *([text] if text else []))


# -- the map, once, in world coordinates ------------------------------------------

def W(lat, lon):
    return ((lon - FRAME.lon0) * FRAME.east / FRAME.scale + FRAME.x0,
            FRAME.z0 - (lat - FRAME.lat0) * geo.M_PER_DEG / FRAME.scale)


def edges_of(points):
    pts = [W(*p) for p in points]
    if pts and pts[0] != pts[-1]:
        pts.append(pts[0])
    return [(a[0], a[1], b[0], b[1]) for a, b in zip(pts, pts[1:])]


def bbox_of(edges):
    xs = [e[0] for e in edges] + [e[2] for e in edges]
    zs = [e[1] for e in edges] + [e[3] for e in edges]
    return min(xs), min(zs), max(xs), max(zs)


def area_of(points):
    pts = [W(*p) for p in points]
    return abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(pts, pts[1:] + pts[:1]))) / 2


# cover classes: P parking, F wood, s scrub, m dry meadow, a arable fields, v vineyard,
# o orchard, r gardens and yards, n sand pit, g gravel pit, b the bowl's banks (default only)
COVER = [  # (test, class); smaller polygons paint over larger ones
    (lambda t: t.get("amenity") == "parking", "P"),
    (lambda t: t.get("landuse") == "forest" or t.get("natural") in ("wood", "tree_group"), "F"),
    (lambda t: t.get("natural") in ("scrub", "heath"), "s"),
    (lambda t: t.get("landuse") == "vineyard" or t.get("crop") == "grape", "v"),
    (lambda t: t.get("landuse") == "orchard", "o"),
    (lambda t: t.get("landuse") == "farmland", "a"),
    (lambda t: t.get("landuse") == "quarry" and (t.get("natural") == "sand" or "homok" in t.get("name", "").lower()), "n"),
    (lambda t: t.get("landuse") == "quarry", "g"),
    (lambda t: t.get("natural") in ("sand",), "n"),
    (lambda t: t.get("natural") in ("shingle", "scree"), "g"),
    (lambda t: t.get("landuse") in ("meadow", "grass", "flowerbed") or t.get("natural") == "grassland", "m"),
    (lambda t: t.get("landuse") in ("residential", "farmyard", "industrial", "retail", "cemetery", "allotments")
     or t.get("leisure") in ("sports_centre", "park", "garden", "playground", "water_park"), "r"),
]
PAVED = {"trunk": 9, "trunk_link": 6, "primary": 8, "secondary": 7, "tertiary": 6, "tertiary_link": 5,
         "unclassified": 5, "residential": 5, "living_street": 5, "service": 5, "primary_link": 6,
         "secondary_link": 6, "motorway": 11, "motorway_link": 6}
TRACKS = {"track": 3, "path": 2, "footway": 2, "cycleway": 2, "bridleway": 2, "steps": 2, "pedestrian": 3}


def load_map() -> dict:
    cache = HERE / "map.pkl"
    if cache.exists():
        return pickle.loads(cache.read_bytes())
    osm = json.load(open(f"out/geo/{SLUG}.osm.json"))["features"]
    polys, buildings, race, roads, streams, lakes, trees, rows, hedges = [], [], [], [], [], [], [], [], []
    for f in osm:
        t, pts = f["tags"], f.get("points") or []
        if "building" in t or "building:part" in t:
            if len(pts) > 3:
                e = edges_of(pts)
                bottom, top = geo.height(t)
                buildings.append({"id": f["id"], "edges": e, "bbox": bbox_of(e), "h": top})
            continue
        if t.get("highway") == "raceway" and len(pts) > 1:
            p = [W(*q) for q in pts]
            race += [(a[0], a[1], b[0], b[1]) for a, b in zip(p, p[1:])]
            continue
        if t.get("highway") in PAVED or t.get("highway") in TRACKS:
            if t.get("bridge") in (None, "no") and t.get("tunnel") in (None, "no") and t.get("area") != "yes" \
                    and len(pts) > 1:
                hw = t["highway"]
                width = geo.metres(t.get("width"))
                if hw in PAVED:
                    if hw.startswith("motorway"):
                        lanes = int(t.get("lanes", "2") or 2) if str(t.get("lanes", "2")).isdigit() else 2
                        width = width or (lanes * 3.75 + 3.5 if hw == "motorway" else 6)
                        width = min(16.0, width)
                    else:
                        width = min(9.0, max(4.0, width or PAVED[hw]))
                    if hw == "service" and t.get("service") in ("parking_aisle", "driveway"):
                        width = 4.0
                    kind = "R" if t.get("surface") not in ("gravel", "fine_gravel", "dirt", "ground", "unpaved",
                                                         "compacted", "grass", "sand") else "t"
                else:
                    width = TRACKS[hw]
                    kind = "t" if hw in ("track", "pedestrian") else "p"
                    if t.get("surface") in ("asphalt", "concrete", "paving_stones", "paved"):
                        kind = "q"   # paved footway: a quiet stone path
                roads.append({"kind": kind, "w": width, "pts": [W(*q) for q in pts]})
            continue
        if t.get("waterway") in ("stream", "river", "ditch", "drain", "canal") and t.get("tunnel") in (None, "no", "") \
                and t.get("tunnel") != "culvert" and len(pts) > 1:
            ww = t["waterway"]
            width = geo.metres(t.get("width")) or {"river": 6.0, "canal": 4.0, "stream": 2.5}.get(ww, 1.5)
            streams.append({"w": width, "pts": [W(*q) for q in pts], "dry": ww in ("ditch", "drain")})
            continue
        if t.get("natural") == "water" and len(pts) > 3:
            e = edges_of(pts)
            lakes.append({"edges": e, "bbox": bbox_of(e), "id": f["id"]})
            continue
        if t.get("natural") == "tree" and f["kind"] == "node":
            trees.append(W(*pts[0]))
            continue
        if t.get("natural") == "tree_row" and len(pts) > 1:
            p = [W(*q) for q in pts]
            for a, b in zip(p, p[1:]):
                n = max(1, int(math.dist(a, b) / (7 / S)))
                rows += [(a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n) for k in range(n)]
            continue
        if t.get("barrier") == "hedge" and len(pts) > 1:
            hedges.append([W(*q) for q in pts])
            continue
        if f["kind"] == "relation" and f.get("rings"):
            e = []
            for ring in f["rings"]:
                q = [W(*a) for a in ring]
                e += [(a[0], a[1], b[0], b[1]) for a, b in zip(q, q[1:])]
            for test, cls in COVER:
                if test(t) and e:
                    bx = bbox_of(e)
                    polys.append({"cls": cls, "edges": e, "bbox": bx, "surface": t.get("surface"),
                                  "area": (bx[2] - bx[0]) * (bx[3] - bx[1]), "rel": f["id"]})
                    break
            continue
        for test, cls in COVER:
            if test(t) and len(pts) > 3:
                e = edges_of(pts)
                polys.append({"cls": cls, "edges": e, "bbox": bbox_of(e), "area": area_of(pts),
                              "surface": t.get("surface")})
                break
    polys.sort(key=lambda p: -p["area"])
    data = {"polys": polys, "buildings": buildings, "race": race, "roads": roads, "streams": streams,
            "lakes": lakes, "trees": trees, "rows": rows, "hedges": hedges}
    cache.write_bytes(pickle.dumps(data))
    return data


MAP = load_map()
TERRAIN = json.load(open(f"out/geo/{SLUG}.terrain.json"))


def real_y(x: float, z: float) -> float:
    lon = FRAME.lon0 + (x + 0.5 - FRAME.x0) * FRAME.scale / FRAME.east
    lat = FRAME.lat0 + (FRAME.z0 - (z + 0.5)) * FRAME.scale / geo.M_PER_DEG
    return FRAME.y0 + (geo.ground_at(TERRAIN, lat, lon) - FRAME.base) / FRAME.vscale


def edge_weight(x: int, z: int) -> float:
    d = min(x - BX1, BX2 - x, z - BZ1, BZ2 - z)
    return smoothstep(d / BLEND)


def in_box(x, z):
    return BX1 <= x <= BX2 and BZ1 <= z <= BZ2


def tile_of(x, z):
    return (x - BX1) // TILE, (z - BZ1) // TILE


def tile_box(i, j):
    x0, z0 = BX1 + TILE * i, BZ1 + TILE * j
    return x0, z0, x0 + TILE - 1, z0 + TILE - 1


# -- the world's own ground (natural), read from the saved world before a tile is changed --

VEG = ("leaves", "log", "wood", "short_grass", "tall_grass", "fern", "vine", "bush", "sapling", "mushroom",
       "bamboo", "cane", "kelp", "seagrass", "dandelion", "poppy", "tulip", "orchid", "allium", "bluet",
       "daisy", "cornflower", "lily", "berry", "pumpkin", "melon", "cocoa", "lichen", "carpet", "dripleaf",
       "petals", "litter", "cactus", "wildflowers", "rose", "peony", "lilac", "sunflower", "torchflower",
       "pitcher", "hanging_roots", "spore", "azalea", "propagule", "eyeblossom", "creaking", "pale_moss",
       "dry_grass", "snow")
AIRS = ("air", "cave_air", "void_air")
_world = None


def world():
    global _world
    if _world is None:
        from bridge.common import load_env
        from bridge import worlds
        from bridge.region import World
        load_env()
        _world = World(os.environ.get("WORLD_REGION_DIR") or worlds.region_dir())
    return _world


def is_ground(b: str) -> bool:
    if b in AIRS:
        return False
    if b == "grass_block" or b.startswith("grass_block["):
        return True
    if b == "snow_block":
        return True
    return not any(v in b for v in VEG)


NATURAL: dict = {}
_SOLID: dict = {}


def read_column(x: int, z: int):
    """(natural ground y, highest non-air y within 40 above it) of a pristine column."""
    key = (x >> 4, z >> 4)
    secs = world()._chunk(*key)
    if not secs:
        return None
    if key not in _SOLID:
        _SOLID[key] = sorted((sy for sy, sec in secs.items()
                              if not (sec[0] in AIRS and sec.count(sec[0]) == 4096)), reverse=True)
    top, ground = None, None
    for sy in _SOLID[key]:
        sec = secs[sy]
        for ly in range(15, -1, -1):
            b = sec[(ly << 8) | ((z & 15) << 4) | (x & 15)]
            if b in AIRS:
                continue
            y = sy * 16 + ly
            if top is None:
                top = y
            if is_ground(b):
                ground = y
                break
        if ground is not None:
            break
    if ground is None:
        return None
    return ground, min(top, ground + 40)


def natural_tile_cache(i, j):
    path = HERE / "natural" / f"{i}_{j}.json"
    if path.exists():
        raw = json.loads(path.read_text())
        return {tuple(map(int, k.split(","))): (tuple(v) if v else None) for k, v in raw.items()}
    return None


def natural(x: int, z: int):
    """(ground, top) of the world's own column, from the tile's saved record if it was
    already built over, else from the saved world as it is."""
    if (x, z) in NATURAL:
        return NATURAL[x, z]
    i, j = tile_of(x, z)
    if 0 <= i < NI and 0 <= j < NJ:
        cache = natural_tile_cache(i, j)
        if cache is not None:
            NATURAL.update(cache)
            if (x, z) in NATURAL:
                return NATURAL[x, z]
    v = read_column(x, z)
    NATURAL[x, z] = v
    return v


_T = {}


def target(x: int, z: int) -> float:
    """The ground's height before roads and pads: real, eased to the world's own ground
    within BLEND of the area's edge."""
    if (x, z) in _T:
        return _T[x, z]
    r = real_y(x, z)
    w = edge_weight(x, z)
    if w < 1:
        nat = natural(x, z)
        n = nat[0] if nat else 64
        r = n + (r - n) * w
    r = min(r, 318)
    _T[x, z] = r
    return r


def done_tiles() -> set:
    p = CIR / "ground_done.json"
    if not p.exists():
        return set()
    try:
        return {tuple(v) for v in json.loads(p.read_text())}
    except json.JSONDecodeError:
        return set()


def mark_done(i, j):
    p = CIR / "ground_done.json"
    done = json.loads(p.read_text()) if p.exists() else []
    if [i, j] not in done:
        done.append([i, j])
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(done))
    tmp.replace(p)


# -- rasterising --------------------------------------------------------------------

def scan_fill(edges, x1, z1, x2, z2):
    """Cells (x, z) in the box whose centres are inside the polygon (even-odd)."""
    out = []
    near = [e for e in edges if not (max(e[1], e[3]) < z1 or min(e[1], e[3]) > z2 + 1)]
    for z in range(z1, z2 + 1):
        zc = z + 0.5
        xs = sorted(ax + (zc - az) * (bx - ax) / (bz - az)
                    for ax, az, bx, bz in near if (az > zc) != (bz > zc))
        for a, b in zip(xs[0::2], xs[1::2]):
            lo = max(x1, math.ceil(a - 0.5))
            hi = min(x2, math.ceil(b - 0.5) - 1)
            for x in range(lo, hi + 1):
                out.append((x, z))
    return out


def seg_dist(px, pz, ax, az, bx, bz):
    dx, dz = bx - ax, bz - az
    L = dx * dx + dz * dz
    t = 0 if L == 0 else max(0, min(1, ((px - ax) * dx + (pz - az) * dz) / L))
    return math.hypot(px - (ax + t * dx), pz - (az + t * dz))


def polyline_cells(pts):
    out = []
    for (ax, az), (bx, bz) in zip(pts, pts[1:]):
        n = max(1, int(math.ceil(max(abs(bx - ax), abs(bz - az)) * 2)))
        for k in range(n + 1):
            c = (math.floor(ax + (bx - ax) * k / n), math.floor(az + (bz - az) * k / n))
            if not out or out[-1] != c:
                out.append(c)
    return out


def bfs_dist(region, sources, limit):
    """Chebyshev distance from source cells, up to limit; cells in `region` (x1,z1,x2,z2)."""
    x1, z1, x2, z2 = region
    dist = {c: 0 for c in sources}
    front = list(sources)
    for d in range(1, limit + 1):
        nxt = []
        for x, z in front:
            for dx in (-1, 0, 1):
                for dz in (-1, 0, 1):
                    c = (x + dx, z + dz)
                    if c not in dist and x1 <= c[0] <= x2 and z1 <= c[1] <= z2:
                        dist[c] = d
                        nxt.append(c)
        front = nxt
    return dist


# -- fields: long strips, rows staggered, one crop each ---------------------------------

CROPS = [("wheat", 0.20), ("stubble", 0.26), ("sunflower", 0.18), ("maize", 0.16), ("ploughed", 0.10),
         ("lucerne", 0.10)]


def parcel_of(x, z):
    col = math.floor((x - BX1) / PARCEL_W)
    off = (h32(col, 5) % PARCEL_D)
    row = math.floor((z - BZ1 + off) / PARCEL_D)
    lx = (x - BX1) - col * PARCEL_W
    lz = (z - BZ1 + off) - row * PARCEL_D
    return col, row, lx, lz


def crop_of(col, row):
    r = rnd(col, row, 61)
    for name, w in CROPS:
        if r < w:
            return name
        r -= w
    return CROPS[-1][0]


# -- one tile: the plan ------------------------------------------------------------------

class Plan:
    def __init__(self, i, j):
        self.i, self.j = i, j
        self.tx1, self.tz1, self.tx2, self.tz2 = tile_box(i, j)
        self.rx1, self.rz1, self.rx2, self.rz2 = self.tx1 - M, self.tz1 - M, self.tx2 + M, self.tz2 + M
        self.reg = (self.rx1, self.rz1, self.rx2, self.rz2)

    def own(self, x, z):
        return self.tx1 <= x <= self.tx2 and self.tz1 <= z <= self.tz2 and in_box(x, z)

    def cells(self):
        for z in range(self.rz1, self.rz2 + 1):
            for x in range(self.rx1, self.rx2 + 1):
                yield x, z

    def make(self):
        x1, z1, x2, z2 = self.reg
        # land cover from the map
        cover, csurf = {}, {}
        for p in MAP["polys"]:
            bx1, bz1, bx2, bz2 = p["bbox"]
            if bx2 < x1 or bx1 > x2 + 1 or bz2 < z1 or bz1 > z2 + 1:
                continue
            for c in scan_fill(p["edges"], x1, z1, x2, z2):
                cover[c] = p["cls"]
                csurf[c] = p.get("surface")
        self.csurf = csurf
        # buildings: their pads
        self.bld = {}
        self.bh = {}
        for b in MAP["buildings"]:
            bx1, bz1, bx2, bz2 = b["bbox"]
            if bx2 < x1 - 2 or bx1 > x2 + 2 or bz2 < z1 - 2 or bz1 > z2 + 2:
                continue
            full = scan_fill(b["edges"], math.floor(bx1) - 1, math.floor(bz1) - 1, math.ceil(bx2) + 1,
                             math.ceil(bz2) + 1)
            if not full:
                continue
            pad = math.floor(min(target(x, z) for x, z in full) + 0.5)
            for c in full:
                if x1 <= c[0] <= x2 and z1 <= c[1] <= z2:
                    if c not in self.bld or pad < self.bld[c]:
                        self.bld[c] = pad
                    self.bh[c] = max(self.bh.get(c, 0), b["h"])
        # the track corridor: exact distance to the nearest raceway near it, and a coarse
        # distance (every 8 blocks, blended) out to the bowl's edge
        self.race = {}
        reach = 60
        far = int(BANK) + 60
        near_segs = [s for s in MAP["race"] if not (max(s[0], s[2]) < x1 - far or min(s[0], s[2]) > x2 + far
                                                    or max(s[1], s[3]) < z1 - far or min(s[1], s[3]) > z2 + far)]
        for ax, az, bx, bz in near_segs:
            if max(ax, bx) < x1 - reach or min(ax, bx) > x2 + reach or max(az, bz) < z1 - reach \
                    or min(az, bz) > z2 + reach:
                continue
            for x in range(max(x1, math.floor(min(ax, bx)) - reach), min(x2, math.ceil(max(ax, bx)) + reach) + 1):
                zlo = max(z1, math.floor(min(az, bz)) - reach)
                zhi = min(z2, math.ceil(max(az, bz)) + reach)
                for z in range(zlo, zhi + 1):
                    d = seg_dist(x + 0.5, z + 0.5, ax, az, bx, bz)
                    if d < self.race.get((x, z), 999):
                        self.race[x, z] = d
        self.coarse = {}
        for gx in range(x1 // 8 - 1, x2 // 8 + 2):
            for gz in range(z1 // 8 - 1, z2 // 8 + 2):
                self.coarse[gx, gz] = min([seg_dist(gx * 8, gz * 8, *sg) for sg in near_segs] or [999])
        bd = bfs_dist(self.reg, list(self.bld), 30)
        self.bdist = bd
        # where the map says nothing: the bowl's open banks near the lap, yards round
        # buildings, else dry hill meadow (with scrub and tree clumps by noise)
        for x, z in self.cells():
            cv = cover.get((x, z))
            if cv is None and bd.get((x, z), 99) < 12:
                cover[x, z] = "r"
            elif cv in (None, "m") and self.rdist(x, z) < BANK + 25 * vnoise(x, z, 60, 8):
                cover[x, z] = "b"
            elif cv is None:
                cover[x, z] = "m"
        self.cover = cover
        # ground height: real terrain, eased at the area's edge, pads level, roads level across
        h = {c: target(*c) for c in self.cells()}
        fixed = {}
        for c, pad in self.bld.items():
            fixed[c] = pad
        self.road = {}
        for r in MAP["roads"]:
            pts = r["pts"]
            xs = [p[0] for p in pts]
            zs = [p[1] for p in pts]
            if max(xs) < x1 - 10 or min(xs) > x2 + 10 or max(zs) < z1 - 10 or min(zs) > z2 + 10:
                continue
            rad = r["w"] / 2 / S
            ir = math.ceil(rad)
            best = {}
            for cx, cz in polyline_cells(pts):
                if not (x1 - ir <= cx <= x2 + ir and z1 - ir <= cz <= z2 + ir):
                    continue
                cy = math.floor(target(cx, cz) + 0.5)
                for dx in range(-ir, ir + 1):
                    for dz in range(-ir, ir + 1):
                        d = math.hypot(dx, dz)
                        if d > rad - 0.25 and not (dx == 0 and dz == 0):
                            continue
                        c = (cx + dx, cz + dz)
                        if not (x1 <= c[0] <= x2 and z1 <= c[1] <= z2):
                            continue
                        if c in self.bld or self.race.get(c, 999) < CORRIDOR:
                            continue
                        if c not in best or d < best[c][0]:
                            best[c] = (d, cy, r["kind"])
            for c, (d, cy, kind) in best.items():
                old = self.road.get(c)
                if old is None or "Rqtp".index(kind) < "Rqtp".index(old[1]):
                    self.road[c] = (cy, kind)
        for c, (cy, kind) in self.road.items():
            if kind == "R" and c not in fixed:
                fixed[c] = cy
        # the ground meets pads and paved roads at one up for one across
        lo, hi = {}, {}
        R = 6
        for (fx, fz), fy in fixed.items():
            for dx in range(-R, R + 1):
                for dz in range(-R, R + 1):
                    c = (fx + dx, fz + dz)
                    if c in fixed or c not in h:
                        continue
                    d = max(abs(dx), abs(dz))
                    lo[c] = max(lo.get(c, -999), fy - d)
                    hi[c] = min(hi.get(c, 999), fy + d)
        surf = {}
        for c, v in h.items():
            if c in fixed:
                surf[c] = fixed[c]
                continue
            y = math.floor(v + 0.5)
            if c in lo:
                y = min(max(y, lo[c]), hi[c]) if lo[c] <= hi[c] else lo[c]
            surf[c] = y
        self.surf = surf
        # water: streams in their beds (ditches and drains dry in summer), lakes at one level
        self.water = {}   # (x, z) -> (water level, bed y)
        self.ditch = set()
        centre_cells, stream_cells = set(), set()
        for s in MAP["streams"]:
            pts = s["pts"]
            xs = [p[0] for p in pts]
            zs = [p[1] for p in pts]
            if max(xs) < x1 - 5 or min(xs) > x2 + 5 or max(zs) < z1 - 5 or min(zs) > z2 + 5:
                continue
            rad = max(0.6, (s["w"] / S - 1) / 2)
            ir = math.ceil(rad)
            for cx, cz in polyline_cells(pts):
                if not s["dry"]:
                    centre_cells.add((cx, cz))
                for dx in range(-ir, ir + 1):
                    for dz in range(-ir, ir + 1):
                        if math.hypot(dx, dz) <= rad:
                            (self.ditch if s["dry"] else stream_cells).add((cx + dx, cz + dz))
        for lk in MAP["lakes"]:
            bx1, bz1, bx2, bz2 = lk["bbox"]
            if bx2 < x1 - 2 or bx1 > x2 + 2 or bz2 < z1 - 2 or bz1 > z2 + 2:
                continue
            full = scan_fill(lk["edges"], math.floor(bx1) - 1, math.floor(bz1) - 1, math.ceil(bx2) + 1,
                             math.ceil(bz2) + 1)
            if not full:
                continue
            fs = set(full)
            ring = {(x + dx, z + dz) for x, z in full for dx in (-1, 0, 1) for dz in (-1, 0, 1)} - fs
            level = math.floor(min(target(*c) for c in ring) + 0.5) - 1
            # depth grows from the shore: 1 at the edge to 3 in the middle
            inner = bfs_dist((x1 - 300, z1 - 300, x2 + 300, z2 + 300),
                             [c for c in full if any((c[0] + a, c[1] + b) not in fs
                                                     for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1)))], 4)
            for c in full:
                if c in surf and self.allowed_water(c):
                    depth = 1 + min(2, inner.get(c, 4) // 2)
                    self.water[c] = (level, min(surf[c], level) - depth)
        for c in stream_cells:
            if c not in surf or not self.allowed_water(c):
                continue
            x, z = c
            nb = [surf.get((x + dx, z + dz)) for dx in (-1, 0, 1) for dz in (-1, 0, 1)]
            nb = [v for v in nb if v is not None]
            lvl = min(nb) - 1
            self.water[c] = (lvl, lvl - (2 if c in centre_cells else 1))
        self.ditch = {c for c in self.ditch if c in surf and c not in self.water and self.allowed_water(c)}
        for c in self.ditch:
            surf[c] -= 1
        # no water within 2 of the area's edge: the world's own ground lies past it
        for c in list(self.water):
            if min(c[0] - BX1, BX2 - c[0], c[1] - BZ1, BZ2 - c[1]) < 2:
                del self.water[c]
        self.wdist = bfs_dist(self.reg, list(self.water), 4)
        # wood edge distance (oak and locust at the edges, dense inside)
        nonf = [c for c in self.cells() if self.cover.get(c) != "F" or c in self.road or c in self.water
                or c in self.bld]
        self.fdist = bfs_dist(self.reg, nonf, 14)
        # distance to paved things (breathing room for plants)
        self.pdist = bfs_dist(self.reg, [c for c, v in self.road.items()] +
                              [c for c in self.cells() if self.cover.get(c) == "P"], 2)
        return self

    def rdist(self, x, z):
        """Distance to the lap (any raceway): exact near it, blended from a coarse grid farther."""
        d = self.race.get((x, z))
        if d is not None:
            return d
        gx, gz = x // 8, z // 8
        tx, tz = (x - gx * 8) / 8, (z - gz * 8) / 8
        c = self.coarse
        a = c[gx, gz] * (1 - tx) + c[gx + 1, gz] * tx
        b = c[gx, gz + 1] * (1 - tx) + c[gx + 1, gz + 1] * tx
        return max(60.0, a * (1 - tz) + b * tz)

    def allowed_water(self, c):
        return c not in self.bld and c not in self.road and self.race.get(c, 999) >= CORRIDOR \
            and self.cover.get(c) != "P"

    def top(self, c):
        """The column's top solid y (the bed for water)."""
        if c in self.water:
            return self.water[c][1]
        return self.surf[c]

    def slope(self, x, z):
        s = self.surf[x, z]
        return max(abs(s - self.surf.get(n, s)) for n in ((x + 1, z), (x - 1, z), (x, z + 1), (x, z - 1)))

    # -- what the surface is made of ----------------------------------------------------

    def surface_block(self, x, z):
        c = (x, z)
        if c in self.bld:
            return "grass_block"
        if self.race.get(c, 999) < CORRIDOR:
            return "grass_block"
        if c in self.road:
            kind = self.road[c][1]
            n = rnd(x, z, 31)
            if kind == "R":
                return "gray_concrete"
            if kind == "q":
                return "andesite" if n < 0.8 else "stone"
            if kind == "t":  # farm track: pale dust in the ruts, coarse dirt between
                return "coarse_dirt" if n < 0.55 else ("gravel" if n < 0.8 else "dirt")
            return "dirt_path" if n < 0.7 else "coarse_dirt"
        cov = self.cover.get(c, "m")
        if cov == "P":
            s = self.csurf.get(c)
            if s in ("grass", "grass_paver"):
                return "grass_block"
            if s in ("gravel", "fine_gravel", "unpaved", "compacted", "ground", "dirt"):
                return "gravel" if rnd(x, z, 32) < 0.7 else "coarse_dirt"
            return "gray_concrete"
        if c in self.ditch:
            return "packed_mud" if rnd(x, z, 33) < 0.6 else "coarse_dirt"
        wd = self.wdist.get(c, 9)
        if wd == 1:
            return "mud" if rnd(x, z, 5) < 0.6 else "moss_block"
        if wd == 2:
            return "packed_mud" if rnd(x, z, 6) < 0.4 else "grass_block"
        if cov == "g":
            return "gravel" if rnd(x, z, 34) < 0.7 else "coarse_dirt"
        if cov == "n":
            return "sand" if vnoise(x, z, 9, 35) > -0.4 else "coarse_dirt"
        sl = self.slope(x, z)
        if sl >= 3 and cov not in ("F",):  # loess faces: earthy, darker low
            v = vnoise(x, z, 5, 36)
            return "packed_mud" if v < -0.2 else ("coarse_dirt" if v < 0.35 else "terracotta")
        n = fbm(x, z, 20, 3)
        n2 = fbm(x, z, 7, 4)
        if cov == "a":
            col, row, lx, lz = parcel_of(x, z)
            if lx == 0 or lz == 0:
                return "grass_block"      # the field margin
            crop = crop_of(col, row)
            along = lx if h32(col, row, 7) % 2 else lz
            if crop == "wheat":
                return "dirt" if along % 14 == 7 else "farmland[moisture=0]"
            if crop == "stubble":
                return "coarse_dirt" if n2 > 0.25 else ("dirt" if n2 < -0.45 else "grass_block")
            if crop in ("sunflower", "maize"):
                return "coarse_dirt" if along % 2 else "dirt"
            if crop == "ploughed":
                return "coarse_dirt" if along % 2 else ("rooted_dirt" if rnd(x, z, 37) < 0.15 else "dirt")
            return "grass_block"          # lucerne
        if cov == "v":
            return "grass_block" if (x % 3 == 1 and n2 > -0.3) else "coarse_dirt"
        if cov == "F":
            if self.fdist.get(c, 99) <= 2 and n2 > -0.2:
                return "grass_block"
            if n < -0.55:
                return "podzol"
            if n2 > 0.5:
                return "coarse_dirt"
            if rnd(x, z, 11) < 0.04:
                return "rooted_dirt"
            return "grass_block"
        if cov == "s":
            return "coarse_dirt" if n2 > 0.4 else "grass_block"
        if cov == "b":
            # the bowl: clean grass, a worn tan patch only far from the track
            far = (self.rdist(x, z) - CORRIDOR) / BANK
            if n2 > 0.62 - 0.25 * far and sl <= 1:
                return "coarse_dirt"
            return "grass_block"
        # meadow, yards
        if n2 > 0.5 and cov == "m":
            return "coarse_dirt"
        return "grass_block"

    def plant(self, x, z, surface):
        """Ground plants as [(dy, block)], dy 1 = the cell above the surface."""
        c = (x, z)
        if c in self.bld or c in self.road or c in self.water or self.race.get(c, 999) < CORRIDOR + 1:
            return None
        if self.pdist.get(c, 9) <= 1 or self.bdist.get(c, 99) <= 1 or self.wdist.get(c, 9) <= 1:
            return None
        cov = self.cover.get(c, "m")
        r = rnd(x, z, 21)
        if cov == "a" and surface != "grass_block":
            col, row, lx, lz = parcel_of(x, z)
            crop = crop_of(col, row)
            along = lx if h32(col, row, 7) % 2 else lz
            if crop == "wheat" and surface.startswith("farmland"):
                return [(1, "wheat[age=7]")]
            if crop == "sunflower" and along % 2 == 0 and r < 0.92:
                return [(1, "sunflower[half=lower]"), (2, "sunflower[half=upper]")]
            if crop == "maize" and along % 2 == 0 and r < 0.95:
                return [(1, "tall_grass[half=lower]"), (2, "tall_grass[half=upper]")]
            if crop == "stubble":
                if h32(x // 9, z // 9, col, row) % 4 == 0 and x % 9 == 4 and z % 9 == 4:
                    ax = "x" if h32(col, row, 7) % 2 else "z"
                    return [(1, f"hay_block[axis={ax}]")]   # a rolled bale
                if r < 0.55:
                    return [(1, "short_dry_grass")]
            return None
        if surface not in ("grass_block", "podzol", "coarse_dirt", "rooted_dirt", "moss_block"):
            return None
        if cov == "a":  # margins and lucerne
            col, row, lx, lz = parcel_of(x, z)
            if lx == 0 or lz == 0:
                if r < 0.06:
                    return [(1, "poppy" if r < 0.03 else "cornflower")]
                return [(1, "short_grass")] if r < 0.5 else None
            return [(1, "short_grass")] if r < 0.45 else None
        if cov == "v":
            return None   # the vine rows are written with the crowns
        if cov == "F":
            if r < 0.30 and surface != "moss_block":
                return [(1, f"leaf_litter[facing={'north east south west'.split()[h32(x, z, 3) % 4]},"
                            f"segment_amount={1 + h32(x, z, 4) % 4}]")]
            if vnoise(x, z, 9, 22) > 0.45 and r < 0.38:
                return [(1, "fern")]
            if surface == "grass_block" and r < 0.42:
                return [(1, "short_grass")]
            return None
        if cov == "s":
            if r < 0.07:
                return [(1, "bush")]
            if r < 0.30:
                return [(1, "short_dry_grass")]
            if r < 0.45 and surface == "grass_block":
                return [(1, "short_grass")]
            return None
        if surface != "grass_block" and surface != "coarse_dirt":
            return None
        dry = vnoise(x, z, 14, 25)
        if cov == "b":
            d = self.rdist(x, z)
            if d < CORRIDOR + 6:
                return None   # a clean verge by the track
            if dry > 0.35 and r < 0.30:
                return [(1, "short_dry_grass")]
            if r < 0.15:
                return [(1, "short_grass")]
            return None
        if cov == "r":
            if 2 <= self.bdist.get(c, 99) <= 4 and r < 0.18:  # a bed of flowers at the door
                return [(1, ("poppy", "cornflower", "oxeye_daisy", "allium")[h32(x // 3, z // 3, 9) % 4])]
            return [(1, "short_grass")] if r < 0.3 else None
        # dry hill meadow: grass and dry grass in drifts, flowers in small patches
        nf = vnoise(x, z, 11, 23)
        if nf > 0.6 and r < 0.30:
            return [(1, ("cornflower", "poppy", "oxeye_daisy")[h32(x // 7, z // 7, 2) % 3])]
        if dry > 0.0:
            if r < 0.06:
                return [(1, "tall_dry_grass")]
            if r < 0.45:
                return [(1, "short_dry_grass")]
        if r < 0.35:
            return [(1, "short_grass")]
        if r > 0.995:
            return [(1, "tall_grass[half=lower]"), (2, "tall_grass[half=upper]")]
        return None


# -- trees: trunks first, crowns last, leaf gradient by height --------------------------

def P(b):
    return f"{b}_leaves[persistent=true]"


def graded(t, lit, bands):
    """A leaf block from height t in the crown (0 bottom, 1 top); shade drops one band."""
    k = min(len(bands) - 1, int(t * len(bands)))
    if not lit:
        k = max(0, k - 1)
    return P(bands[k])


def broadleaf(seed, height, kind):
    """An oak (leaning, wide), a hornbeam (smaller, rounder), a walnut or fruit tree
    (short trunk, broad), a black locust (thin leaning trunk, airy flat crown)."""
    R = random.Random(seed)
    wood, leaves = {}, {}
    log = {"locust": "acacia_log", "walnut": "dark_oak_log", "fruit": "oak_log",
           "hornbeam": "birch_log" if R.random() < 0.0 else "oak_log"}.get(kind, "oak_log")
    bands = {"oak": ("dark_oak", "oak", "oak", "jungle"),
             "hornbeam": ("dark_oak", "oak", "jungle"),
             "walnut": ("dark_oak", "oak", "azalea"),
             "fruit": ("oak", "azalea", "azalea"),
             "locust": ("oak", "jungle", "acacia")}[kind]
    H = height
    lean = R.uniform(0, 2 * math.pi)
    lean_amt = {"locust": R.uniform(0.1, 0.3), "oak": R.uniform(0.05, 0.22)}.get(kind, R.uniform(0.0, 0.12))
    lx, lz = math.cos(lean) * lean_amt, math.sin(lean) * lean_amt
    crown_y = int(H * {"locust": R.uniform(0.55, 0.7), "fruit": R.uniform(0.3, 0.4),
                       "walnut": R.uniform(0.35, 0.45)}.get(kind, R.uniform(0.45, 0.58)))
    for y in range(0, crown_y + 1):
        wood[round(lx * y), y, round(lz * y)] = log
    tx, tz = round(lx * crown_y), round(lz * crown_y)
    if kind == "locust":
        rx = max(2.2, min(R.uniform(3.0, 4.2) * H / 15, 5.0))
        ry = rx * R.uniform(0.45, 0.6)
    elif kind in ("fruit",):
        rx = max(2.0, min(R.uniform(2.4, 3.2) * H / 7, 3.6))
        ry = rx * R.uniform(0.7, 0.85)
    else:
        rx = max(2.5, min(R.uniform(4.2, 5.6) * H / 15, 6.5))
        ry = rx * R.uniform(0.6, 0.8)
    cy = crown_y + ry * 0.55
    blobs = [(tx, cy, tz, rx, ry)]
    for k in range(R.randrange(3, 6)):
        a = R.uniform(0, 2 * math.pi)
        d = rx * R.uniform(0.45, 0.8)
        bx, bz = tx + math.cos(a) * d, tz + math.sin(a) * d
        by = cy + R.uniform(-ry * 0.35, ry * 0.35)
        br = rx * R.uniform(0.4, 0.62)
        blobs.append((bx, by, bz, br, br * (0.6 if kind == "locust" else 0.8)))
        n = int(max(abs(bx - tx), abs(by - crown_y), abs(bz - tz))) + 1
        for s in range(1, n):
            p = (round(tx + (bx - tx) * s / n), round(crown_y + (by - crown_y) * s / n),
                 round(tz + (bz - tz) * s / n))
            ax = "x" if abs(bx - tx) >= abs(bz - tz) else "z"
            wood[p] = f"{log}[axis={ax}]" if abs(by - crown_y) < max(abs(bx - tx), abs(bz - tz)) else log
    sx, sy, sz = SUN
    cells = {}
    for bx, by, bz, br, bry in blobs:
        for dx in range(math.floor(bx - br), math.ceil(bx + br) + 1):
            for dy in range(math.floor(by - bry), math.ceil(by + bry) + 1):
                for dz in range(math.floor(bz - br), math.ceil(bz + br) + 1):
                    e = ((dx - bx) / br) ** 2 + ((dy - by) / bry) ** 2 + ((dz - bz) / br) ** 2
                    e += 0.3 * (R.random() - 0.5)
                    if e <= 1:
                        cells[dx, dy, dz] = min(cells.get((dx, dy, dz), 9), e)
    if not cells:
        return wood, leaves
    ylo = min(k[1] for k in cells)
    yhi = max(k[1] for k in cells)
    for (dx, dy, dz), e in cells.items():
        if e < 0.4 and kind != "locust":  # the hidden core is left out
            continue
        if kind == "locust" and R.random() < 0.18:  # airy: holes in the crown
            continue
        ox, oy, oz = dx - tx, dy - cy, dz - tz
        n = math.sqrt(ox * ox + oy * oy + oz * oz) or 1
        lit = (ox * sx + oy * sy + oz * sz) / n > -0.2
        t = (dy - ylo) / max(1, yhi - ylo) + 0.12 * (R.random() - 0.5)
        leaves[dx, dy, dz] = graded(max(0, min(0.999, t)), lit, bands)
    if kind == "oak":
        for _ in range(R.randrange(0, 2)):  # a dead branch
            y = R.randrange(2, max(3, crown_y))
            dx, dz = R.choice([(1, 0), (-1, 0), (0, 1), (0, -1)])
            wood[round(lx * y) + dx, y, round(lz * y) + dz] = "oak_fence"
    for dx, dz in R.sample([(1, 0), (-1, 0), (0, 1), (0, -1)], R.randrange(0, 3)):  # root flare
        wood[dx, 0, dz] = f"{log}[axis={'x' if dx else 'z'}]"
    return wood, leaves


def pine(seed, height):
    """A black pine from the plantations on the sandy hills: bare straight trunk, a flat
    dark umbrella crown in two or three tiers."""
    R = random.Random(seed)
    wood, leaves = {}, {}
    H = height
    for y in range(H):
        wood[0, y, 0] = "spruce_log"
    base = int(H * R.uniform(0.55, 0.68))
    tiers = [(base + k * R.randrange(2, 4)) for k in range(R.randrange(2, 4))]
    for k, ty in enumerate(tiers):
        r = R.uniform(2.0, 3.2) * (1 - 0.22 * k)
        a0 = R.uniform(0, 6.3)
        for dy in (0, 1):
            rr = r - 0.8 * dy
            ir = math.ceil(rr)
            for dx in range(-ir, ir + 1):
                for dz in range(-ir, ir + 1):
                    d = math.hypot(dx, dz) * (1 + 0.15 * math.cos(2 * math.atan2(dz, dx) + a0))
                    if d <= rr:
                        leaves[dx, ty + dy, dz] = P("spruce") if dy == 0 or d > rr - 1 else P("dark_oak")
        if ty > H - 1:
            for y in range(H, ty + 1):
                wood[0, y, 0] = "spruce_log"
    top = max(tiers) + 2
    leaves[0, top, 0] = P("dark_oak")
    for y in range(H, top):
        wood[0, y, 0] = "spruce_log"
    return wood, leaves


def poplar(seed, height):
    """A Lombardy poplar for the tree rows: a tall narrow column, pale on top."""
    R = random.Random(seed)
    wood, leaves = {}, {}
    H = height
    for y in range(H - 2):
        wood[0, y, 0] = "birch_log" if R.random() < 0.0 else "oak_log"
    lo = int(H * 0.18)
    for y in range(lo, H + 1):
        f = (y - lo) / max(1, H - lo)
        r = 1.0 + 1.3 * math.sin(math.pi * min(1, f * 1.15)) ** 0.8
        ir = math.ceil(r)
        for dx in range(-ir, ir + 1):
            for dz in range(-ir, ir + 1):
                if math.hypot(dx, dz) <= r + 0.2 * (R.random() - 0.5):
                    if (dx, y, dz) in wood:
                        continue
                    t = f + 0.1 * (R.random() - 0.5)
                    lit = dx * SUN[0] + dz * SUN[2] > -0.5
                    leaves[dx, y, dz] = graded(max(0, min(0.999, t)), lit, ("dark_oak", "oak", "birch"))
    return wood, leaves


def bush(seed, size):
    """A hawthorn or blackthorn bush: a low lumpy mound of leaves, darker below."""
    R = random.Random(seed)
    leaves = {}
    r = size
    for k in range(R.randrange(1, 4)):
        bx, bz = R.uniform(-1, 1), R.uniform(-1, 1)
        rr = r * R.uniform(0.7, 1.0)
        for dx in range(-math.ceil(rr) - 1, math.ceil(rr) + 2):
            for dz in range(-math.ceil(rr) - 1, math.ceil(rr) + 2):
                for dy in range(1, 4):
                    e = ((dx - bx) / rr) ** 2 + ((dz - bz) / rr) ** 2 + ((dy - 0.5) / (rr * 0.8)) ** 2
                    if e <= 1 + 0.2 * (R.random() - 0.5):
                        leaves[dx, dy, dz] = P("dark_oak") if dy == 1 else P(R.choice(("oak", "oak", "azalea")))
    return {}, leaves


def snag(seed, height):
    R = random.Random(seed)
    wood = {}
    H = max(5, int(height * R.uniform(0.4, 0.7)))
    for y in range(H):
        wood[0, y, 0] = "stripped_oak_log" if y > H * 0.5 else "oak_log"
    for _ in range(R.randrange(1, 4)):
        y = R.randrange(H // 2, H)
        dx, dz = R.choice([(1, 0), (-1, 0), (0, 1), (0, -1)])
        wood[dx, y, dz] = "oak_fence"
    return wood, {}


HEIGHTS = {"oak": (13, 22), "hornbeam": (9, 15), "locust": (10, 18), "pine": (10, 17), "walnut": (8, 13),
           "fruit": (5, 8), "poplar": (18, 26), "bush": (1, 2), "dead": (8, 16)}


def tree_for(x, z, kind, cap):
    seed = h32(x, z, 99)
    R = random.Random(seed)
    lo, hi = HEIGHTS[kind]
    H = round(R.randrange(lo, hi + 1) / S)
    if cap:
        H = max(4, min(H, cap))
    if kind == "pine":
        return pine(seed, H)
    if kind == "poplar":
        return poplar(seed, H)
    if kind == "bush":
        return bush(seed, R.uniform(1.2, 2.2))
    if kind == "dead":
        return snag(seed, H)
    return broadleaf(seed, H, kind)


def radius_of(kind):
    return {"oak": 7, "hornbeam": 5, "locust": 5, "pine": 4, "walnut": 6, "fruit": 4, "poplar": 3,
            "bush": 3, "dead": 2}[kind]


def tree_sites(p: Plan):
    """Global, seeded tree positions near this tile: (x, z, kind, cap)."""
    out = []
    reach = 8
    cands = []
    for gx in range((p.tx1 - reach) // TREE_GRID, (p.tx2 + reach) // TREE_GRID + 1):
        for gz in range((p.tz1 - reach) // TREE_GRID, (p.tz2 + reach) // TREE_GRID + 1):
            x = gx * TREE_GRID + h32(gx, gz, 1) % TREE_GRID
            z = gz * TREE_GRID + h32(gx, gz, 2) % TREE_GRID
            cands.append((x, z, rnd(gx, gz, 3), rnd(gx, gz, 4), "grid"))
    for x, z in MAP["trees"]:
        cands.append((math.floor(x), math.floor(z), 0.0, rnd(math.floor(x), math.floor(z), 5), "map"))
    for x, z in MAP["rows"]:
        cands.append((math.floor(x), math.floor(z), 0.0, rnd(math.floor(x), math.floor(z), 6), "row"))
    # orchards: trees in rows 6 m apart
    og = max(3, round(6 / S))
    for x in range(p.tx1 - reach - (p.tx1 - reach) % og, p.tx2 + reach + 1, og):
        for z in range(p.tz1 - reach - (p.tz1 - reach) % og, p.tz2 + reach + 1, og):
            cands.append((x + 3, z + 3, 0.0, rnd(x, z, 7), "orchard"))
    for x, z, keep, pick, src in cands:
        if not (p.tx1 - reach <= x <= p.tx2 + reach and p.tz1 - reach <= z <= p.tz2 + reach):
            continue
        c = (x, z)
        if not in_box(x, z) or c not in p.surf:
            continue
        cov = p.cover.get(c)
        if src == "orchard":
            if cov != "o":
                continue
            kind = "fruit"
        elif src == "grid":
            clump = vnoise(x, z, 70, 41)
            if cov == "F":
                if keep > 0.9:
                    continue
                pines = vnoise(x, z, 90, 31) > 0.4
                if p.fdist.get(c, 99) <= 8:
                    kind = "oak" if pick < 0.4 else ("locust" if pick < 0.72 else ("hornbeam" if pick < 0.9 else "bush"))
                elif pines:
                    kind = "pine" if pick < 0.85 else "oak"
                else:
                    kind = "oak" if pick < 0.5 else ("hornbeam" if pick < 0.75 else
                                                     ("locust" if pick < 0.96 else "dead"))
            elif cov == "s":
                if keep > 0.5:
                    continue
                kind = "bush" if pick < 0.6 else ("locust" if pick < 0.85 else "hornbeam")
            elif cov == "m":
                if clump > 0.45 and keep < 0.45:
                    kind = "bush" if pick < 0.45 else ("locust" if pick < 0.8 else "oak")
                elif keep < 0.012:
                    kind = "oak" if pick < 0.6 else "walnut"   # a solitary tree in the meadow
                else:
                    continue
            elif cov == "b":
                if clump > 0.62 and keep < 0.15 and p.rdist(x, z) > CORRIDOR + 40:
                    kind = "bush"
                else:
                    continue
            elif cov == "r":
                if keep > 0.07:
                    continue
                kind = "fruit" if pick < 0.5 else ("walnut" if pick < 0.8 else "hornbeam")
            else:
                continue
        elif src == "row":
            kind = "poplar" if vnoise(x, z, 200, 51) > -0.1 else ("walnut" if pick < 0.5 else "oak")
        else:
            kind = "oak" if pick < 0.4 else ("walnut" if pick < 0.7 else "locust")
        rad = radius_of(kind)
        if p.race.get(c, 999) < CORRIDOR + rad + 1:
            continue
        if c in p.bld or p.bdist.get(c, 99) < rad // 2 + 2:
            continue
        if c in p.road or c in p.water or c in p.ditch or p.wdist.get(c, 9) <= 1 or p.pdist.get(c, 9) <= 1:
            continue
        if cov in ("P", "a", "v", "n", "g") and src == "grid":
            continue
        cap = None
        if p.bdist.get(c, 99) < 30:
            near = [p.bh[b] for b in p.bh if abs(b[0] - x) <= 30 and abs(b[1] - z) <= 30]
            if near:
                cap = max(5, int(max(near) * SCALE_NEAR_BUILDING))
        out.append((x, z, kind, cap))
    return out


def hedge_cells(p: Plan):
    """Map hedges: a two-high wall of leaves, dark at the foot."""
    out = {}
    for line in MAP["hedges"]:
        xs = [q[0] for q in line]
        zs = [q[1] for q in line]
        if max(xs) < p.tx1 - 2 or min(xs) > p.tx2 + 2 or max(zs) < p.tz1 - 2 or min(zs) > p.tz2 + 2:
            continue
        for x, z in polyline_cells(line):
            c = (x, z)
            if not p.own(x, z) or c not in p.surf or c in p.bld or c in p.road or c in p.water:
                continue
            if p.race.get(c, 999) < CORRIDOR or p.bdist.get(c, 99) < 1:
                continue
            s = p.surf[c]
            out[x, s + 1, z] = P("dark_oak")
            out[x, s + 2, z] = P("oak" if rnd(x, z, 71) < 0.75 else "azalea")
    return out


def vine_cells(p: Plan):
    """Vineyard rows 3 m apart: a row of vines one high, a post every six."""
    out = {}
    for z in range(p.tz1, p.tz2 + 1):
        for x in range(p.tx1, p.tx2 + 1):
            c = (x, z)
            if p.cover.get(c) != "v" or not p.own(x, z) or x % 3 != 0:
                continue
            if c in p.road or c in p.water or c in p.bld or p.race.get(c, 999) < CORRIDOR + 1 or c in p.ditch:
                continue
            s = p.surf[c]
            if z % 6 == 0:
                out[x, s + 1, z] = "spruce_fence"
            else:
                out[x, s + 1, z] = P("jungle" if rnd(x, z, 72) < 0.7 else "oak")
    return out


# -- writing the tile's cube ---------------------------------------------------------------

def build(i, j):
    p = Plan(i, j).make()
    ground, plants, trunks, crowns = {}, {}, {}, {}
    dams = []
    done = done_tiles()
    natural_rec = {}
    for z in range(p.tz1, p.tz2 + 1):
        for x in range(p.tx1, p.tx2 + 1):
            if not in_box(x, z):
                continue
            c = (x, z)
            nat = natural(x, z)
            natural_rec[f"{x},{z}"] = nat
            s = p.surf[c]
            top = p.top(c)
            nb = [p.top(n) for n in ((x + 1, z), (x - 1, z), (x, z + 1), (x, z - 1)) if n in p.surf]
            thick = max(SHELL, top - min(nb) + 2) if nb else SHELL
            if c in p.water:
                lvl, bed = p.water[c]
                dammed = any(not p.own(*n) and in_box(*n) and tile_of(*n) not in done and n in p.water
                             for n in ((x + 1, z), (x - 1, z), (x, z + 1), (x, z - 1)))
                deep = bed < lvl - 1
                ground[x, bed, z] = "mud" if deep else ("gravel" if rnd(x, z, 41) < 0.5 else "clay")
                for y in range(bed - 1, bed - thick, -1):
                    ground[x, y, z] = "dirt" if y > bed - 3 else "stone"
                for y in range(bed + 1, lvl + 1):
                    if dammed:
                        ground[x, y, z] = "mud"
                        dams.append([x, y, z])
                    else:
                        ground[x, y, z] = "water"
                clear_from = lvl + 1
            else:
                blk = p.surface_block(x, z)
                ground[x, s, z] = blk
                under = "stone" if blk in ("gray_concrete", "andesite", "stone") else \
                    ("sandstone" if blk == "sand" else "dirt")
                for k in range(1, thick):
                    ground[x, s - k, z] = under if k <= 3 else "stone"
                clear_from = s + 1
                pl = p.plant(x, z, blk)
                if pl:
                    for dy, b in pl:
                        plants[x, s + dy, z] = b
            ntop = nat[1] if nat else clear_from - 1
            for y in range(clear_from, max(ntop, s) + 1):
                ground.setdefault((x, y, z), "air")
    # trees: global sites, cells kept inside this tile, above the ground, off pads
    for tx, tz, kind, cap in tree_sites(p):
        wood, leaves = tree_for(tx, tz, kind, cap)
        base = p.surf[tx, tz] + 1
        for part, out in ((wood, trunks), (leaves, crowns)):
            for (dx, dy, dz), b in part.items():
                x, y, z = tx + dx, base + dy, tz + dz
                c = (x, z)
                if not p.own(x, z) or c in p.bld or p.race.get(c, 999) < CORRIDOR or c not in p.surf:
                    continue
                if p.cover.get(c) == "P" or c in p.road and y <= p.surf[c] + 4:
                    continue   # room to pass under on roads and paths
                if y <= p.top(c) or (c in p.water and y <= p.water[c][0]):
                    continue
                if out is crowns and (x, y, z) in trunks:
                    continue
                out[x, y, z] = b
    for k, b in {**hedge_cells(p), **vine_cells(p)}.items():
        if k not in trunks:
            crowns.setdefault(k, b)
    for k in list(plants):
        if k in trunks or k in crowns:
            del plants[k]
    # a two-high plant cut in half by a crown or trunk goes whole
    for (x, y, z), b in list(plants.items()):
        if "half=lower" in b and (x, y + 1, z) not in plants:
            del plants[x, y, z]
        if "half=upper" in b and (x, y - 1, z) not in plants:
            del plants[x, y, z]
    for k in list(ground):
        if ground[k] == "air" and (k in trunks or k in crowns or k in plants):
            del ground[k]
    return p, ground, plants, trunks, crowns, dams, natural_rec


def write_grid(p: Plan, cells: dict, name: str, path: Path):
    ys = [k[1] for k in cells]
    ybase = min(ys)
    height = max(ys) - ybase + 1
    cx = p.tx1 + TILE // 2
    # facing north: right is +x, forward is -z; origin at the tile's south edge, middle
    local = {(x - cx, y - ybase, p.tz2 - z): b for (x, y, z), b in cells.items()}
    origin = [cx, ybase, p.tz2]
    grid = to_grid((TILE, height, TILE), local, name=name, origin=origin, facing="north")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(grid, ensure_ascii=False), encoding="utf-8")
    return origin


# -- the protocol for one tile ------------------------------------------------------------

def generate_chunks(i, j):
    x1, z1, x2, z2 = tile_box(i, j)
    x1, z1 = max(BX1, x1 - 32), max(BZ1, z1 - 32)
    x2, z2 = min(BX2, x2 + 32), min(BZ2, z2 + 32)
    bridge("cmd", f"forceload add {x1} {z1} {x2} {z2}", check=True)
    pts = [(x1, z1), (x2, z1), (x1, z2), (x2, z2), ((x1 + x2) // 2, (z1 + z2) // 2)]
    for _ in range(150):
        if all("passed" in bridge("cmd", f"execute if loaded {x} 0 {z}").stdout for x, z in pts):
            break
        time.sleep(2)
    time.sleep(1)
    bridge("cmd", f"forceload remove {x1} {z1} {x2} {z2}")
    bridge("cmd", "save-all flush")
    time.sleep(2)
    global _world
    _world = None  # read the fresh save
    _SOLID.clear()


def put_and_check(path: Path, origin, say):
    """Put a grid and compare it, with the tile's chunks held loaded throughout."""
    x1, z1 = origin[0] - TILE // 2, origin[2] - TILE + 1
    box = f"{x1} {z1} {x1 + TILE - 1} {origin[2]}"
    bridge("cmd", f"forceload add {box}")
    for _ in range(60):
        if all("passed" in bridge("cmd", f"execute if loaded {x} 0 {z}").stdout
               for x, z in ((x1, z1), (x1 + TILE - 1, origin[2]))):
            break
        time.sleep(2)
    try:
        return _put_and_check(path, origin, say)
    finally:
        bridge("cmd", f"forceload remove {box}")


def _put_and_check(path: Path, origin, say):
    at = [str(v) for v in origin]
    rel = str(Path("app") / path)
    r = bridge("put", rel, "--at", *at, "--facing", "north", "--say", say, "--by", BY)
    if r.returncode:
        print(r.stdout[-1500:], r.stderr[-1500:], flush=True)
    c = bridge("compare", rel, "--at", *at, "--facing", "north")
    line = (c.stdout.strip().splitlines() or [""])[0]
    if c.returncode or "differ" in c.stdout:
        stem = json.loads(path.read_text())["name"]
        from bridge import ledger
        fix = Path("out") / f"{ledger.slug(stem)}.fix.grid.json"
        if fix.exists():
            bridge("put", str(Path("app") / fix), "--at", *at, "--facing", "north", "--say", say, "--by", BY)
            c = bridge("compare", rel, "--at", *at, "--facing", "north")
            line += " | after fix: " + (c.stdout.strip().splitlines() or [""])[0]
    return line


def open_dams():
    path = HERE / "dams.json"
    if not path.exists():
        return 0
    dams = json.loads(path.read_text())
    done = done_tiles()
    keep, opened = [], 0
    for d in dams:
        x, y, z = d
        nbr = [(x + 1, z), (x - 1, z), (x, z + 1), (x, z - 1)]
        if all(not in_box(*n) or tile_of(*n) in done for n in nbr):
            bridge("cmd", f"setblock {x} {y} {z} water")
            opened += 1
        else:
            keep.append(d)
    path.write_text(json.dumps(keep))
    return opened


def do_tile(i, j, dry=False):
    t0 = time.time()
    if not dry:
        status(f"Ground tile {i},{j}")
        generate_chunks(i, j)
    p, ground, plants, trunks, crowns, dams, natural_rec = build(i, j)
    if not ground:
        print(f"tile {i},{j}: outside the area")
        if not dry:
            mark_done(i, j)
        return
    (HERE / "natural").mkdir(parents=True, exist_ok=True)
    if not dry and not (HERE / "natural" / f"{i}_{j}.json").exists():
        (HERE / "natural" / f"{i}_{j}.json").write_text(json.dumps(natural_rec))
    g1 = TILES / f"ground_{i}_{j}.grid.json"
    g2 = TILES / f"trunks_{i}_{j}.grid.json"
    g3 = TILES / f"crowns_{i}_{j}.grid.json"
    o1 = write_grid(p, ground, f"{NAME} ground {i} {j}", g1)
    o2 = write_grid(p, trunks, f"{NAME} trunks {i} {j}", g2) if trunks else None
    o3 = write_grid(p, {**crowns, **plants}, f"{NAME} crowns {i} {j}", g3) if crowns or plants else None
    surf = [p.surf[c] for c in p.surf if p.own(*c)]
    info = (f"tile {i},{j}: y {min(surf)}..{max(surf)}, {len(ground)} ground, {len(trunks)} wood, "
            f"{len(crowns)} leaves, {len(plants)} plants, {len(dams)} dams; plan {time.time() - t0:.0f}s")
    print(info, flush=True)
    if dry:
        return p, ground, plants, trunks, crowns
    say_g = f"{NAME}: ground tile {i},{j}"
    res = [put_and_check(g1, o1, say_g)]
    if o2:
        res.append(put_and_check(g2, o2, f"{NAME}: trunks tile {i},{j}"))
    if o3:
        res.append(put_and_check(g3, o3, f"{NAME}: planting tile {i},{j}"))
    if dams:
        path = HERE / "dams.json"
        old = json.loads(path.read_text()) if path.exists() else []
        path.write_text(json.dumps(old + dams))
    mark_done(i, j)
    n = open_dams()
    print(f"  done in {time.time() - t0:.0f}s; dams opened {n}; " + " / ".join(res), flush=True)


# -- the order: along the lap from the main straight, then the rest ---------------------------

def lap_chain():
    osm = {f["id"]: f for f in json.load(open(f"out/geo/{SLUG}.osm.json"))["features"]}
    ids = json.load(open(f"out/geo/{SLUG}.lap.json"))
    chain = []
    for k, wid in enumerate(ids):
        pts = [W(*q) for q in osm[wid]["points"]]
        if chain:
            if math.dist(chain[-1], pts[-1]) < math.dist(chain[-1], pts[0]):
                pts = pts[::-1]
        elif k + 1 < len(ids):
            nxt = [W(*q) for q in osm[ids[1]]["points"]]
            if min(math.dist(pts[0], nxt[0]), math.dist(pts[0], nxt[-1])) < \
                    min(math.dist(pts[-1], nxt[0]), math.dist(pts[-1], nxt[-1])):
                pts = pts[::-1]
        chain += pts
    return chain


def lap_order():
    chain = lap_chain()
    order = []
    for (ax, az), (bx, bz) in zip(chain, chain[1:]):
        n = max(1, int(math.dist((ax, az), (bx, bz)) / 4))
        for k in range(n + 1):
            x, z = ax + (bx - ax) * k / n, az + (bz - az) * k / n
            for dx in (-CORRIDOR - 5, 0, CORRIDOR + 5):
                for dz in (-CORRIDOR - 5, 0, CORRIDOR + 5):
                    t = tile_of(math.floor(x + dx), math.floor(z + dz))
                    if 0 <= t[0] < NI and 0 <= t[1] < NJ and t not in order:
                        order.append(t)
    rest = [(i, j) for i in range(NI) for j in range(NJ) if (i, j) not in order]

    def dist(t):
        cx, cz = BX1 + TILE * t[0] + 64, BZ1 + TILE * t[1] + 64
        return min(math.dist((cx, cz), q) for q in chain[::5])
    rest.sort(key=dist)
    return order, rest


def plan_picture(i1, j1, i2, j2):
    """A top-down picture of the planned ground (no world needed beyond the edge band)."""
    from bridge.survey import color, png
    rows = []
    pics = {}
    for j in range(j1, j2 + 1):
        for i in range(i1, i2 + 1):
            _, ground, plants, trunks, crowns, _, _ = build(i, j)
            top = {}
            for d in (ground, plants, trunks, crowns):
                for (x, y, z), b in d.items():
                    if b == "air":
                        continue
                    if (x, z) not in top or y > top[x, z][0]:
                        top[x, z] = (y, b)
            pics.update(top)
    x1, z1 = BX1 + TILE * i1, BZ1 + TILE * j1
    x2, z2 = min(BX2, BX1 + TILE * (i2 + 1) - 1), min(BZ2, BZ1 + TILE * (j2 + 1) - 1)
    step = int(os.environ.get("STEP", "1"))
    for z in range(z1, z2 + 1, step):
        row = []
        for x in range(x1, x2 + 1, step):
            if (x, z) not in pics:
                row.append((0, 0, 0))
                continue
            y, b = pics[x, z]
            r, g, bl = color(b)
            sl = (y - pics.get((x - step, z - step), (y,))[0]) / step
            k = max(0.55, min(1.4, 1 + 0.1 * sl))
            row.append(tuple(max(0, min(255, int(v * k))) for v in (r, g, bl)))
        rows.append(row)
    out = Path("out") / f"{SLUG}-ground-plan-{i1}-{j1}-{i2}-{j2}.png"
    out.write_bytes(png(rows, scale=1))
    print(out)


def main():
    os.chdir(Path(__file__).resolve().parents[3])
    cmd = sys.argv[1] if len(sys.argv) > 1 else "order"
    if cmd == "order":
        lap, rest = lap_order()
        print(f"{len(lap)} lap tiles: {lap}")
        print(f"{len(rest)} others: {rest}")
    elif cmd == "tile":
        do_tile(int(sys.argv[2]), int(sys.argv[3]), dry="--dry" in sys.argv)
    elif cmd == "reput":   # put a tile's planting grid again: reput I J [I J ...]
        a = [int(v) for v in sys.argv[2:]]
        for i, j in zip(a[0::2], a[1::2]):
            g = TILES / f"crowns_{i}_{j}.grid.json"
            origin = json.loads(g.read_text())["origin"]
            print(f"reput {i},{j}: " + put_and_check(g, origin, f"{NAME}: planting tile {i},{j}"), flush=True)
    elif cmd == "plan":
        a = [int(v) for v in sys.argv[2:6]]
        if len(a) == 2:
            a += a
        plan_picture(*a)
    elif cmd == "loop":
        n = int(sys.argv[2]) if len(sys.argv) > 2 else 999
        lap, rest = lap_order()
        since_backup = 0
        for t in lap + rest:
            if n <= 0:
                break
            if t in done_tiles():
                continue
            if since_backup >= 30:
                status("Backing up")
                r = subprocess.run(["bash", "scripts/backup.sh"], capture_output=True, text=True)
                print("  " + (r.stdout.strip().splitlines() or ["backup?"])[-1], flush=True)
                since_backup = 0
            try:
                do_tile(*t)
            except Exception as e:  # one bad tile does not stop the rest
                print(f"tile {t[0]},{t[1]} FAILED: {e!r}", flush=True)
            since_backup += 1
            n -= 1
        status()


if __name__ == "__main__":
    main()
