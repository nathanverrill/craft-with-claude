#!/usr/bin/env python3
"""Lusail International Circuit, Qatar, the ground: any 128 x 128 tile of the QAT plot,
in zOnex's way (one designed custom biome).

Run from app/ (in the offline window with BRIDGE_OFFLINE=1):
    python3 builds/lusail/ground/gen.py order            # the tiles, lap first
    python3 builds/lusail/ground/gen.py tile I J [--dry]  # one tile: read, grids, put, compare, done
    python3 builds/lusail/ground/gen.py loop [N]          # the next N tiles not done yet
    python3 builds/lusail/ground/gen.py plan I J [I2 J2]  # a top-down picture of the planned ground

The look in one sentence: a pale, flat Qatari desert of buff sand and grey gravel, cut by
sharp-edged irrigated green verges and palm avenues that lead the eye to the floodlit main
straight, lit at night from lights hidden in the ground and in the palm crowns.

Three blocks with fixed roles:
  mass   sand (with sandstone and smooth sandstone as its own family, banded by value);
  edge   smooth stone: the pale concrete kerb round every lawn, bed and road, one block wide;
  accent the irrigated green (grass, moss) and the warm hidden light (ochre froglight in the
         path edges, shroomlight in palm crowns and shrub beds), well under a tenth of the land.
Focal point: the main straight and the pit building in front of it; the desert's value climbs
toward it (darker gravel and coarse sand far out, the palest smooth sandstone by the paddock).
Symmetry: a real place, so the plan is the map's; the repeated units are designed once (one
palm, one ghaf, one shrub, one path light) and placed on every matching spot.
Scale by contrast: small ghaf, saltbush and rocks on the open sand make the paddock, the stands
and the floodlight masts read huge. The land is flat (y 63 to about 84, real heights kept), so
the sand drift lines are painted into the surface, crest lit on the south-east side, not raised.

Passes per tile (each put as soon as written):
  0. the deep ground: stone, deepslate and bedrock under the land never generated;
  1. ground: the real terrain, cleared above, land cover, kerbs, dry wadi beds, roads, car parks,
     level pads under the buildings, low limestone rocks, lights flush in the ground;
  2. trunks (date palms, ghaf, the odd dead tree);
  3. crowns, shrubs, the lights hidden in them, and ground plants.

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

SLUG = "lusail"
NAME = "Lusail"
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
VERGE = 45 / S                       # open bright sand verge round the lap where the map says nothing
SHELL = 6                            # least thickness of the ground shell
TREE_GRID = max(3, round(5 / S))     # candidate tree and shrub sites every 5 m, jittered
PALM_ROW = max(3, round(8 / S))      # palms where a tree row is mapped, one each 8 m
ROCK_GRID = max(6, round(19 / S))    # limestone outcrop candidates
POND_PALMS = 70 / S                  # palms, not ghaf, within this of an infield pond
SCALE_NEAR_BUILDING = 0.8            # a tree within 30 m of a building is at most this x its height
SUN = (0.45, 0.75, 0.48)             # light from the south-east and above (x east, y up, z south)
DEEP_FLOOR = -64                     # the bottom of the world: bedrock
Y_LOW, Y_HIGH = 63, 84               # the area's lowest and highest ground, for the value pass
FOCAL = (22880, 19660)               # the pit building on the main straight: the value climbs toward it
ROOT = Path(os.getcwd()).parent      # repo root: bridge commands run from there
BY = "zonex-lusail"
PATH_LIGHT = max(6, round(11 / S))  # a light flush in the ground beside a path, one each 11 m
PARK_LIGHT = max(8, round(18 / S))  # lights flush in a car park, on an 18 m grid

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


# Land cover classes:
#   P car park (compacted sand, or asphalt where the map says so)   p asphalt car park
#   m irrigated lawn (gardens, grass: the paddock, the entrance, the stands' surrounds)
#   o palm grove (the map's wood and orchard)   r yards by buildings: paving and sand
#   g gravel plain (shingle)   k bare limestone   n loose sand   d the open desert
#   v the bright sand verge by the lap   B the stands' plots (the buildings builder's)
#   h a planted shrub bed (the map's shrubbery: oleander and bougainvillea, watered)
# The circuit's own outline and the karting centre are no cover: they hold everything.
BIG_FOREST = set()
COVER = [  # (test, class); smaller polygons paint over larger ones
    (lambda t: t.get("amenity") == "parking" and t.get("surface") in ("asphalt", "concrete", "paved"), "p"),
    (lambda t: t.get("amenity") == "parking", "P"),
    (lambda t: t.get("leisure") == "bleachers", "B"),
    (lambda t: t.get("natural") == "wood" or t.get("landuse") in ("forest", "orchard"), "o"),
    (lambda t: t.get("natural") == "shrubbery", "h"),
    (lambda t: t.get("landuse") in ("meadow", "grass", "village_green", "flowerbed", "greenery") or t.get("leisure") in
     ("grass", "park", "garden", "pitch") or t.get("natural") == "grassland", "m"),
    (lambda t: t.get("landuse") in ("residential", "industrial", "commercial", "retail", "construction")
     or t.get("amenity") in ("school", "university", "fuel"), "r"),
    (lambda t: t.get("natural") in ("shingle", "scree"), "g"),
    (lambda t: t.get("natural") in ("bare_rock", "cliff"), "k"),
    (lambda t: t.get("natural") in ("sand", "beach"), "n"),
]
FOREST = {"o"}
GREEN = {"m", "o", "h"}
PAVED = {"motorway": 9, "trunk": 9, "primary": 8, "secondary": 7, "tertiary": 6, "unclassified": 5,
         "residential": 5, "living_street": 5, "service": 5, "primary_link": 6, "secondary_link": 6,
         "tertiary_link": 5, "trunk_link": 6, "motorway_link": 6}
TRACKS = {"track": 3, "path": 2, "footway": 2, "cycleway": 2, "bridleway": 2, "steps": 2, "pedestrian": 3}
UNPAVED = ("gravel", "fine_gravel", "dirt", "ground", "unpaved", "compacted", "grass", "sand", "earth")


def load_map() -> dict:
    cache = HERE / "map.pkl"
    if cache.exists():
        return pickle.loads(cache.read_bytes())
    osm = json.load(open(f"out/geo/{SLUG}.osm.json"))["features"]
    polys, buildings, race, roads, streams, lakes, trees, glyphs = [], [], [], [], [], [], [], []
    for f in osm:
        t, pts = f["tags"], f.get("points") or []
        if "building" in t or "building:part" in t:
            if len(pts) > 3:
                e = edges_of(pts)
                bottom, top = geo.height(t)
                buildings.append({"id": f["id"], "edges": e, "bbox": bbox_of(e), "h": top / S})
            continue
        if t.get("highway") == "raceway" and len(pts) > 1:
            p = [W(*q) for q in pts]
            race += [(a[0], a[1], b[0], b[1]) for a, b in zip(p, p[1:])]
            continue
        if t.get("highway") == "construction":     # roads and car-park aisles being built: graded earth
            t = dict(t, highway=t.get("construction") or "service", surface="compacted")
        if t.get("highway") in PAVED or t.get("highway") in TRACKS:
            if t.get("bridge") in (None, "no") and t.get("tunnel") in (None, "no") and t.get("area") != "yes" \
                    and len(pts) > 1:
                hw = t["highway"]
                width = geo.metres(t.get("width"))
                if hw in PAVED:
                    lanes = geo.metres(t.get("lanes"))
                    if hw == "motorway" and lanes:     # the Al Khor coastal road: 3.6 m a lane
                        width = width or lanes * 3.6
                    width = min(20.0 if hw == "motorway" else 9.0, max(4.0, width or PAVED[hw]))
                    if hw == "service" and t.get("service") in ("parking_aisle", "driveway"):
                        width = 4.0
                    kind = "t" if t.get("surface") in UNPAVED else "R"
                else:
                    width = TRACKS[hw]
                    kind = "t" if hw == "track" else "q"     # the circuit's footways are paved
                    if t.get("surface") in UNPAVED:
                        kind = "p"
                roads.append({"kind": kind, "w": width / S, "pts": [W(*q) for q in pts]})
            continue
        if t.get("waterway") in ("stream", "river", "ditch", "drain", "canal") and \
                t.get("tunnel") in (None, "no") and len(pts) > 1:
            ww = t["waterway"]
            width = geo.metres(t.get("width")) or {"river": 6.0, "canal": 4.0, "stream": 2.5}.get(ww, 1.5)
            streams.append({"w": width / S, "pts": [W(*q) for q in pts], "name": t.get("name", ""),
                            "dry": ww in ("ditch", "drain") or t.get("intermittent") == "yes",
                            "bed": t.get("intermittent") == "yes"})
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
                n = max(1, int(math.dist(a, b) / (8 / S)))
                trees += [(a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n) for k in range(n)]
            continue
        if t.get("man_made") == "geoglyph" and f.get("rings"):
            e = []
            for ring in f["rings"]:
                if len(ring) > 3:
                    e += edges_of(ring)
            glyphs.append({"edges": e, "bbox": bbox_of(e), "id": f["id"]})
            continue
        if f["id"] in BIG_FOREST:
            continue
        if t.get("leisure") == "swimming_pool" and len(pts) > 3:
            e = edges_of(pts)
            lakes.append({"edges": e, "bbox": bbox_of(e), "id": f["id"], "pool": True})
            continue
        rings = []
        if f["kind"] == "relation" and f.get("rings"):
            rings = [r for r in f["rings"] if len(r) > 3]
        elif len(pts) > 3:
            rings = [pts]
        if not rings:
            continue
        for test, cls in COVER:
            if test(t):
                e = []
                for ring in rings:
                    e += edges_of(ring)
                area = area_of(rings[0]) if len(rings) == 1 else \
                    (lambda b: (b[2] - b[0]) * (b[3] - b[1]))(bbox_of(e))
                polys.append({"cls": cls, "edges": e, "bbox": bbox_of(e), "area": area, "id": f["id"]})
                break
    polys.sort(key=lambda p: -p["area"])
    data = {"polys": polys, "buildings": buildings, "race": race, "roads": roads, "streams": streams,
            "lakes": lakes, "trees": trees, "glyphs": glyphs}
    cache.write_bytes(pickle.dumps(data))
    return data


MAP = load_map()
TERRAIN = json.load(open(f"out/geo/{SLUG}.terrain.json"))


def real_y(x: float, z: float) -> float:
    lon = FRAME.lon0 + (x + 0.5 - FRAME.x0) * FRAME.scale / FRAME.east
    lat = FRAME.lat0 + (FRAME.z0 - (z + 0.5)) * FRAME.scale / geo.M_PER_DEG
    # samples below the area's lowest ground (3 m) are noise: dry ground at that level
    return FRAME.y0 + (max(FRAME.base, geo.ground_at(TERRAIN, lat, lon)) - FRAME.base) / FRAME.vscale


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


# -- the world's own ground (natural), read before a tile is changed ------------------

VEG = ("leaves", "log", "wood", "short_grass", "tall_grass", "fern", "vine", "bush", "sapling", "mushroom",
       "bamboo", "cane", "kelp", "seagrass", "dandelion", "poppy", "tulip", "orchid", "allium", "bluet",
       "daisy", "cornflower", "lily", "berry", "pumpkin", "melon", "cocoa", "lichen", "carpet", "dripleaf",
       "petals", "litter", "cactus", "wildflowers", "rose", "peony", "lilac", "sunflower", "torchflower",
       "pitcher", "hanging_roots", "spore", "azalea", "propagule", "eyeblossom", "creaking", "pale_moss",
       "dry_grass", "dead_bush")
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
    if b == "snow" or b.startswith("snow["):
        return False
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
    already built over, else from the world as it is."""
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
        cover = {}
        for p in MAP["polys"]:
            bx1, bz1, bx2, bz2 = p["bbox"]
            if bx2 < x1 or bx1 > x2 + 1 or bz2 < z1 or bz1 > z2 + 1:
                continue
            for c in scan_fill(p["edges"], x1, z1, x2, z2):
                cover[c] = p["cls"]
        # buildings: their pads
        self.bld, self.bh = {}, {}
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
        # the track corridor: distance to the nearest raceway
        self.race = {}
        reach = int(VERGE + 20)
        segs = [s for s in MAP["race"] if not (max(s[0], s[2]) < x1 - reach or min(s[0], s[2]) > x2 + reach
                                               or max(s[1], s[3]) < z1 - reach or min(s[1], s[3]) > z2 + reach)]
        for ax, az, bx, bz in segs:
            for x in range(max(x1, math.floor(min(ax, bx)) - reach), min(x2, math.ceil(max(ax, bx)) + reach) + 1):
                for z in range(max(z1, math.floor(min(az, bz)) - reach), min(z2, math.ceil(max(az, bz)) + reach) + 1):
                    d = seg_dist(x + 0.5, z + 0.5, ax, az, bx, bz)
                    if d < self.race.get((x, z), 999):
                        self.race[x, z] = d
        self.bdist = bfs_dist(self.reg, list(self.bld), 30)
        # where the map says nothing: yards by buildings, the bright verge by the lap, else desert
        for x, z in self.cells():
            if (x, z) not in cover:
                if self.bdist.get((x, z), 99) < 8:
                    cover[x, z] = "r"
                elif self.race.get((x, z), 999) < VERGE:
                    cover[x, z] = "v"
                else:
                    cover[x, z] = "d"
        self.cover = cover
        # the painted Arabic name in the run-off and sand (red and pink on the photos)
        self.glyph = set()
        for g in MAP["glyphs"]:
            bx1, bz1, bx2, bz2 = g["bbox"]
            if bx2 < x1 or bx1 > x2 + 1 or bz2 < z1 or bz1 > z2 + 1:
                continue
            self.glyph.update(scan_fill(g["edges"], x1, z1, x2, z2))
        # ground height: real terrain, eased at the edge; terraces stepped; pads and roads level
        h = {}
        self.terr = set()
        for c in self.cells():
            h[c] = target(*c)
        fixed = dict(self.bld)
        self.road = {}
        for r in MAP["roads"]:
            pts = r["pts"]
            xs = [p[0] for p in pts]
            zs = [p[1] for p in pts]
            if max(xs) < x1 - 10 or min(xs) > x2 + 10 or max(zs) < z1 - 10 or min(zs) > z2 + 10:
                continue
            rad = r["w"] / 2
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
        # hidden lights, flush in the ground: a pair either side of every path, one each
        # PATH_LIGHT, just past its edge (one unit, repeated at every matching place)
        self.lights = {}
        for r in MAP["roads"]:
            if r["kind"] not in ("q", "p"):
                continue
            pts = r["pts"]
            xs = [q[0] for q in pts]
            zs = [q[1] for q in pts]
            if max(xs) < x1 - 10 or min(xs) > x2 + 10 or max(zs) < z1 - 10 or min(zs) > z2 + 10:
                continue
            off = r["w"] / 2 + 1.0
            run = 0.0
            for (ax, az), (bx, bz) in zip(pts, pts[1:]):
                L = math.dist((ax, az), (bx, bz))
                if L < 0.01:
                    continue
                ux, uz = (bx - ax) / L, (bz - az) / L
                t = (PATH_LIGHT - run) % PATH_LIGHT
                while t <= L:
                    px, pz = ax + ux * t, az + uz * t
                    for side in (1, -1):
                        c = (math.floor(px - uz * off * side), math.floor(pz + ux * off * side))
                        if x1 <= c[0] <= x2 and z1 <= c[1] <= z2:
                            self.lights.setdefault(c, "ochre_froglight")
                    t += PATH_LIGHT
                run = (run + L) % PATH_LIGHT
        for c, (cy, kind) in self.road.items():
            self.terr.discard(c)
            if kind == "R" and c not in fixed:
                fixed[c] = cy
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
        # water: streams in their beds, ponds at one level
        self.water = {}
        self.pool, self.rim = set(), set()
        centre_cells, stream_cells, dry_cells = set(), set(), set()
        self.drybed = set()
        for s in MAP["streams"]:
            pts = s["pts"]
            xs = [p[0] for p in pts]
            zs = [p[1] for p in pts]
            if max(xs) < x1 - 5 or min(xs) > x2 + 5 or max(zs) < z1 - 5 or min(zs) > z2 + 5:
                continue
            rad = max(0.6, (s["w"] - 1) / 2)
            ir = math.ceil(rad)
            for cx, cz in polyline_cells(pts):
                if not s["dry"]:
                    centre_cells.add((cx, cz))
                for dx in range(-ir, ir + 1):
                    for dz in range(-ir, ir + 1):
                        if math.hypot(dx, dz) <= rad:
                            (dry_cells if s["dry"] else stream_cells).add((cx + dx, cz + dz))
                            if s["bed"]:
                                self.drybed.add((cx + dx, cz + dz))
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
            if lk.get("pool"):     # a villa's pool: a level basin, 2 deep, in a pale stone rim
                level = math.floor(sum(surf.get(c, target(*c)) for c in full) / len(full) + 0.5)
                for c in full:
                    if c in surf and self.allowed_water(c):
                        self.water[c] = (level - 1, level - 3)
                        self.pool.add(c)
                for c in ring:
                    if c in surf and c not in self.bld and c not in self.road:
                        surf[c] = level
                        self.rim.add(c)
                continue
            level = math.floor(min(target(*c) for c in ring) + 0.5) - 1
            # a farm pond is deepest in its middle
            cx = sum(c[0] for c in full) / len(full)
            cz = sum(c[1] for c in full) / len(full)
            rmax = max(math.hypot(c[0] - cx, c[1] - cz) for c in full) or 1
            for c in full:
                if c in surf and self.allowed_water(c):
                    depth = 1 + round(3 * (1 - math.hypot(c[0] - cx, c[1] - cz) / rmax))
                    self.water[c] = (level, min(surf[c], level) - depth)
        for c in stream_cells:
            if c not in surf or not self.allowed_water(c) or c in self.water:
                continue
            x, z = c
            nb = [surf.get((x + dx, z + dz)) for dx in (-1, 0, 1) for dz in (-1, 0, 1)]
            nb = [v for v in nb if v is not None]
            lvl = min(nb) - 1
            self.water[c] = (lvl, lvl - (2 if c in centre_cells else 1))
        # drains and intermittent streams: dry beds a block deep (they run only in winter)
        self.drain = {}
        for c in dry_cells:
            if c in surf and self.allowed_water(c) and c not in self.water:
                self.drain[c] = surf[c] - 1
        for c in list(self.water):
            if min(c[0] - BX1, BX2 - c[0], c[1] - BZ1, BZ2 - c[1]) < 2:
                del self.water[c]
        self.wdist = bfs_dist(self.reg, [c for c in self.water if c not in self.pool] + list(self.drain), 5)
        nonf = [c for c in self.cells() if self.cover.get(c) not in FOREST or c in self.road or c in self.water
                or c in self.bld]
        self.fdist = bfs_dist(self.reg, nonf, 14)
        self.gedge = bfs_dist(self.reg, [c for c in self.cells() if self.cover.get(c) not in GREEN], 3)
        self.pdist = bfs_dist(self.reg, [c for c in self.road] +
                              [c for c in self.cells() if self.cover.get(c) == "P"], 2)
        # car parks: lights flush in the paving on a grid, off the aisles
        for c in self.cells():
            if self.cover.get(c) in ("P", "p") and c[0] % PARK_LIGHT == 0 and c[1] % PARK_LIGHT == 0:
                self.lights[c] = "sea_lantern"
        for c in list(self.lights):
            if c in self.road or c in self.bld or c in self.water or c in self.drain or \
                    self.race.get(c, 999) < CORRIDOR or self.bdist.get(c, 99) <= 1 or self.cover.get(c) == "B":
                del self.lights[c]
        return self

    def allowed_water(self, c):
        return c not in self.bld and c not in self.road and self.race.get(c, 999) >= CORRIDOR \
            and self.cover.get(c) != "P"

    def top(self, c):
        """The column's top solid y (the bed for water, the floor of a drain)."""
        if c in self.water:
            return self.water[c][1]
        if c in self.drain:
            return self.drain[c]
        return self.surf[c]

    def low_nb(self, c):
        x, z = c
        nb = [self.top(n) for n in ((x + 1, z), (x - 1, z), (x, z + 1), (x, z - 1)) if n in self.surf]
        return min(nb) if nb else self.top(c)

    # -- value: dark in the hollows, light up the rises and toward the tower and the lap ----------

    def value(self, x, z):
        y = self.surf[x, z]
        hf = min(1.0, max(0.0, (y - Y_LOW) / (Y_HIGH - Y_LOW)))
        near = max(0.0, 1 - self.race.get((x, z), 999) * S / 160)
        focal = max(0.0, 1 - math.dist((x, z), FOCAL) * S / 450)
        wet = max(0.0, 1 - self.wdist.get((x, z), 9) / 6)
        return 0.4 * hf + 0.3 * near + 0.35 * focal - 0.3 * wet + 0.3 * fbm(x, z, 31 / S, 3)

    # -- what the surface is made of ----------------------------------------------------

    def green_edge(self, c) -> bool:
        x, z = c
        return any(self.cover.get(n) not in GREEN for n in ((x + 1, z), (x - 1, z), (x, z + 1), (x, z - 1))
                   if n in self.surf)

    def surface_block(self, x, z):
        c = (x, z)
        y = self.surf[c]
        n = rnd(x, z, 31)
        if c in self.lights:
            return self.lights[c]
        if c in self.road:
            kind = self.road[c][1]
            if kind == "R":     # asphalt in a clean pale kerb (the edge block), one wide
                x_, z_ = c
                if any(nb in self.surf and nb not in self.road and nb not in self.bld
                       and self.race.get(nb, 999) >= CORRIDOR
                       for nb in ((x_ + 1, z_), (x_ - 1, z_), (x_, z_ + 1), (x_, z_ - 1))):
                    return "smooth_stone"
                return "gray_concrete" if n < 0.92 else "cyan_terracotta"
            if kind == "q":     # interlocking pavers, pale
                return "smooth_stone" if n < 0.75 else ("andesite" if n < 0.9 else "smooth_sandstone")
            if kind == "t":     # a desert track: compacted sand with darker ruts
                return "smooth_sandstone" if n < 0.45 else ("sandstone" if n < 0.8 else "packed_mud")
            return "sandstone" if n < 0.6 else "smooth_sandstone"
        if c in self.glyph:     # the painted name: faded pink fill, red at the strokes' edges
            x_, z_ = c
            edge = any((a, b) not in self.glyph for a, b in ((x_ + 1, z_), (x_ - 1, z_), (x_, z_ + 1), (x_, z_ - 1)))
            return "red_terracotta" if edge or n < 0.15 else "pink_terracotta"
        if c in self.bld:
            return "smooth_sandstone"
        if c in self.rim:
            return "smooth_stone"
        cov = self.cover.get(c, "d")
        if self.race.get(c, 999) < CORRIDOR:     # the verge in the corridor: bright, quiet sand
            if cov in GREEN:
                return "grass_block"
            return "sand" if n < 0.7 else "smooth_sandstone"
        if cov == "p":
            return "gray_concrete"
        if cov == "P":          # compacted sand, darker where the cars turn
            dark = vnoise(x, z, 9 / S, 51) > 0.35
            if dark:
                return "packed_mud" if n < 0.5 else "sandstone"
            return "sandstone" if n < 0.55 else ("smooth_sandstone" if n < 0.9 else "packed_mud")
        wd = self.wdist.get(c, 9)
        if wd == 1:             # wet to dry: mud at the water
            return "mud" if rnd(x, z, 5) < 0.6 else "packed_mud"
        if wd == 2:
            r = rnd(x, z, 6)
            return "packed_mud" if r < 0.3 else ("grass_block" if r < 0.75 else "rooted_dirt")
        if wd == 3:
            r = rnd(x, z, 7)
            return "grass_block" if r < 0.3 else ("coarse_dirt" if r < 0.5 else "sand")
        n2 = fbm(x, z, 9 / S, 4)
        if cov in GREEN and self.green_edge(c):     # every bed and verge in a pale kerb
            return "smooth_stone"
        if cov == "m":          # irrigated lawn: brightest in its middle, deeper green by the kerb
            if self.gedge.get(c, 9) == 1:
                return "moss_block" if n < 0.35 else "grass_block"
            return "moss_block" if n2 > 0.55 and n < 0.5 else "grass_block"
        if cov == "h":          # a watered shrub bed: dark mulch under the bushes
            return "rooted_dirt" if n < 0.4 else ("grass_block" if n < 0.75 else "podzol")
        if cov == "o":          # palm grove: sandy ground, watered patches, fallen fronds
            return "grass_block" if n2 < -0.05 else ("rooted_dirt" if n2 < 0.2 else
                                                      ("coarse_dirt" if n2 < 0.4 else "sand"))
        drop = y - self.low_nb(c)
        if drop >= 3:           # the lip of a rise: crumbling caprock, never loose sand
            return "sandstone" if n < 0.5 else ("smooth_sandstone" if n < 0.8 else "terracotta")
        if cov == "g":          # gravel plain
            return "gravel" if n < 0.45 else ("sandstone" if n < 0.7 else ("tuff" if n < 0.85 else "coarse_dirt"))
        if cov == "k":
            return "smooth_sandstone" if n < 0.4 else ("sandstone" if n < 0.8 else "white_terracotta")
        if cov == "n":          # loose sand, rippled
            rip = vnoise(x * 0.3 + z, z * 0.3 - x * 0.1, 3, 55) > 0.55
            return "smooth_sandstone" if rip else "sand"
        if cov == "r":
            return "smooth_sandstone" if n2 < 0.1 else ("sandstone" if n2 < 0.45 else "sand")
        if cov in ("v", "B"):   # the verge and the stands' plots: bright and quiet
            return "sand" if n2 < 0.35 else "smooth_sandstone"
        # the open desert, one banded gradient dark to light by value (grey gravel far out and in
        # the hollows, buff sand on the plain, the palest smooth sandstone toward the paddock),
        # with gravel plains (hamada) in wobbled patches and wind drift lines painted on it
        v = self.value(x, z)
        hamada = vnoise(x, z, 70 / S, 57) + 0.4 * vnoise(x, z, 17 / S, 58)
        if hamada > 0.55:
            return "gravel" if n < 0.45 else ("dripstone_block" if n < 0.75 else
                                                ("andesite" if n < 0.88 else "sandstone"))
        if hamada > 0.42:       # a block between gravel and sand, so the edge is not a hard jump
            return "dripstone_block" if n < 0.5 else ("sandstone" if n < 0.8 else "gravel")
        if cov == "d" and vnoise(x, z, 110 / S, 91) > 0.05:
            # drift lines: crests run north-east to south-west across the shamal (from the
            # north-west); the crest lit pale, the line just downwind in shade
            ph = ((x + z) * 0.7071 / (9 / S) + 1.6 * fbm(x, z, 23 / S, 92)) % 1.0
            if ph < 0.1:
                return "smooth_sandstone"
            if ph < 0.18:
                return "sandstone" if n < 0.8 else "dripstone_block"
        pal = ["gravel", "dripstone_block", "sandstone", "sand", "sand", "smooth_sandstone"]
        k = int((v + 0.35) * 4.5 + 0.9 * n2)
        return pal[max(0, min(len(pal) - 1, k))]

    def face_block(self, x, y, z, c, low):
        """The exposed side of a rise: dark terracotta at the foot, sandstone up the face with
        a pale caprock band, smooth sandstone lit at the top (dark base, light top)."""
        top = self.surf[c]
        frac = (y - low) / max(1, top - low)
        if top - y <= 1 and vnoise(x * 0.3 + z * 0.3, y, 5, 64) > -0.2:
            return "smooth_sandstone" if rnd(x, y, z, 67) < 0.6 else "white_terracotta"   # caprock
        if vnoise(x * 0.2 + z * 0.2, y * 1.7, 3, 65) > 0.5:
            return "cut_sandstone" if rnd(x, y, z, 66) < 0.6 else "sandstone"      # a bedding band
        band = vnoise(x + z * 0.3, y * 3.1, 7, 63) * 0.8
        idx = frac * 3.4 + band
        pal = ["brown_terracotta", "terracotta", "sandstone", "smooth_sandstone"]
        return pal[max(0, min(3, int(idx)))]

    def plant(self, x, z, surface):
        c = (x, z)
        if c in self.bld or c in self.road or c in self.water or c in self.drain or c in self.rim or \
                c in self.glyph or self.race.get(c, 999) < CORRIDOR + 1:
            return None
        if self.pdist.get(c, 9) <= 1 or self.bdist.get(c, 99) <= 1:
            return None
        cov = self.cover.get(c, "d")
        if cov in ("P", "p", "B", "h") or c in self.lights:
            return None
        r = rnd(x, z, 21)
        wd = self.wdist.get(c, 9)
        if wd == 1:             # reeds where a pond's side touches the water
            x_, z_ = c
            if surface == "mud" and r < 0.35 and any(
                    n in self.water and n not in self.pool for n in ((x_ + 1, z_), (x_ - 1, z_), (x_, z_ + 1), (x_, z_ - 1))):
                return "sugar_cane"
            return None
        if wd <= 3 and surface in ("grass_block", "rooted_dirt"):
            return ("short_grass" if r < 0.3 else "tall_grass[half=lower]") if r < 0.45 else None
        if cov == "m":          # the lawns stay clipped; a few flowers in a clump by the paths
            if surface == "grass_block" and vnoise(x, z, 13 / S, 23) > 0.6 and r < 0.25 and self.pdist.get(c, 9) <= 2:
                facing = 'north east south west'.split()[h32(x, z, 3) % 4]
                return f"pink_petals[facing={facing},flower_amount={1 + h32(x, z, 6) % 4}]"
            return None
        if cov == "o":
            if surface == "grass_block" and r < 0.2:
                return "short_grass"
            if r < 0.08:
                facing = 'north east south west'.split()[h32(x, z, 3) % 4]
                return f"leaf_litter[facing={facing},segment_amount={1 + h32(x, z, 4) % 4}]"
            return None
        if surface not in ("sand", "coarse_dirt", "white_terracotta", "rooted_dirt", "grass_block"):
            return None
        if cov in ("v", "r", "k"):
            return "dead_bush" if r < 0.004 else None
        # the desert: saltbush tufts and dry grass in drifts after the winter rain, never even
        g = vnoise(x, z, 19 / S, 25)
        dens = 0.015 + max(0.0, g) * 0.12
        if r < dens:
            return "short_dry_grass" if r < dens * 0.55 else ("tall_dry_grass" if r < dens * 0.8 else "dead_bush")
        return None


# -- trees: trunks sculpted first, crowns last ------------------------------------------

def shade_leaves(cells, cx, cy, cz, lit, dark, R, core=0.45, hi=None):
    """Leaves from an {offset: e} cloud: the hidden core left out, the sun side lit."""
    sx, sy, sz = SUN
    out = {}
    for (dx, dy, dz), e in cells.items():
        if e < core:
            continue
        ox, oy, oz = dx - cx, dy - cy, dz - cz
        n = math.sqrt(ox * ox + oy * oy + oz * oz) or 1
        k = (ox * sx + oy * sy + oz * sz) / n
        if hi and k > 0.55 and R.random() < 0.35:
            out[dx, dy, dz] = f"{hi}[persistent=true]"
        else:
            out[dx, dy, dz] = f"{lit if k > -0.15 else dark}[persistent=true]"
    return out


def blob_cloud(blobs, R, rough=0.25):
    cells = {}
    for bx, by, bz, br, bry in blobs:
        for dx in range(math.floor(bx - br), math.ceil(bx + br) + 1):
            for dy in range(math.floor(by - bry), math.ceil(by + bry) + 1):
                for dz in range(math.floor(bz - br), math.ceil(bz + br) + 1):
                    e = ((dx - bx) / br) ** 2 + ((dy - by) / bry) ** 2 + ((dz - bz) / br) ** 2
                    e += rough * (R.random() - 0.5)
                    if e <= 1:
                        cells[dx, dy, dz] = min(cells.get((dx, dy, dz), 9), e)
    return cells


def limb(wood, a, b, log):
    ax, ay, az = a
    bx, by, bz = b
    n = int(max(abs(bx - ax), abs(by - ay), abs(bz - az))) + 1
    for s in range(1, n + 1):
        p = (round(ax + (bx - ax) * s / n), round(ay + (by - ay) * s / n), round(az + (bz - az) * s / n))
        flat = abs(by - ay) < max(abs(bx - ax), abs(bz - az))
        axis = "x" if abs(bx - ax) >= abs(bz - az) else "z"
        wood.setdefault(p, f"{log}[axis={axis}]" if flat else log)


def date_palm(seed, H, dead=False):
    """Phoenix dactylifera: a rough trunk leaning a little, a dark boot of old frond bases
    under the crown, then fronds arching out and drooping, grey-green, lit on the sun side.
    No two alike: lean, frond count, length and droop are seeded."""
    R = random.Random(seed)
    wood, leaves = {}, {}
    a = R.uniform(0, 2 * math.pi)
    amt = R.uniform(0.0, 0.14)
    lx, lz = math.cos(a) * amt, math.sin(a) * amt
    for y in range(0, H):
        wood[round(lx * y), y, round(lz * y)] = "jungle_log" if y < H - 2 else "jungle_wood"
    tx, ty, tz = round(lx * (H - 1)), H - 1, round(lz * (H - 1))
    if dead:   # a dead palm: a bare grey pole, a broken top
        for k in list(wood):
            wood[k] = "stripped_jungle_log" if k[1] > 1 else "jungle_log"
        return wood, {}
    # the boot: old frond bases round the top of the trunk
    for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        if R.random() < 0.6:
            wood.setdefault((tx + dx, ty - 1, tz + dz), "stripped_jungle_wood")
    nf = R.randrange(7, 11)
    L = max(3.0, min(5.5, H * R.uniform(0.38, 0.5)))
    off = R.uniform(0, 2 * math.pi)
    sx, sy, sz = SUN
    for k in range(nf):
        b = off + 2 * math.pi * k / nf + R.uniform(-0.25, 0.25)
        up = R.uniform(0.25, 0.9) if k % 3 else R.uniform(0.0, 0.35)   # some rise, some droop early
        length = L * R.uniform(0.8, 1.15)
        steps = int(length * 2) + 1
        for s in range(1, steps + 1):
            t = s / steps
            d = length * t
            yy = ty + 0.6 + up * d * 1.2 - (d * d) / (length * 1.25)
            p = (round(tx + math.cos(b) * d), round(yy), round(tz + math.sin(b) * d))
            if p in wood:
                continue
            lit = (math.cos(b) * sx + math.sin(b) * sz) > -0.1
            leaves[p] = ("jungle_leaves" if lit else "spruce_leaves") + "[persistent=true]"
            if t > 0.85 and R.random() < 0.5:   # the frond tip hangs a block lower
                leaves.setdefault((p[0], p[1] - 1, p[2]), "spruce_leaves[persistent=true]")
    leaves[tx, ty + 1, tz] = "jungle_leaves[persistent=true]"
    wood[tx, ty, tz] = "shroomlight"    # the light hidden in the crown: the palm glows from within
    if R.random() < 0.35:     # a dead frond hanging down the trunk
        dx, dz = R.choice([(1, 0), (-1, 0), (0, 1), (0, -1)])
        for y in range(ty - 3, ty - 1):
            wood.setdefault((tx + dx, y, tz + dz), "dark_oak_fence")
    return wood, leaves


def ghaf(seed, H):
    """Prosopis (ghaf and mesquite) of the infield: a short grey trunk forking low into a
    wide, low, rounded crown, dark inside and olive on the sun side; it leans downwind."""
    R = random.Random(seed)
    wood = {}
    a = R.uniform(-0.6, 0.6) + math.pi * 0.25   # the shamal blows from the north-west: lean south-east
    amt = R.uniform(0.1, 0.35)
    lx, lz = math.cos(a) * amt, math.sin(a) * amt
    fork = max(1, int(H * R.uniform(0.2, 0.35)))
    for y in range(0, fork + 1):
        wood[round(lx * y), y, round(lz * y)] = "acacia_log"
    tx, tz = round(lx * fork), round(lz * fork)
    rx = min(4.5, max(2.0, H * R.uniform(0.55, 0.75)))
    ry = rx * R.uniform(0.45, 0.6)
    cy = fork + ry * 1.05
    blobs = [(tx, cy, tz, rx * 0.75, ry)]
    for k in range(R.randrange(2, 5)):
        b = R.uniform(0, 2 * math.pi)
        d = rx * R.uniform(0.35, 0.65)
        bx, bz = tx + math.cos(b) * d, tz + math.sin(b) * d
        by = cy + R.uniform(-ry * 0.35, ry * 0.3)
        limb(wood, (tx, fork, tz), (round(bx), round(by - ry * 0.4), round(bz)), "acacia_log")
        blobs.append((bx, by, bz, rx * R.uniform(0.45, 0.6), ry * R.uniform(0.7, 0.95)))
    leaves = shade_leaves(blob_cloud(blobs, R, 0.35), tx, cy, tz, "acacia_leaves", "dark_oak_leaves", R,
                          core=0.25, hi="oak_leaves")
    for k in list(leaves):
        if k in wood:
            del leaves[k]
    # hanging pieces under the canopy
    under = [k for k in leaves if (k[0], k[1] - 1, k[2]) not in leaves and k[1] > fork + 1]
    R.shuffle(under)
    for k in under[:R.randrange(1, 4)]:
        for d in range(1, R.randrange(2, 3)):
            if (k[0], k[1] - d, k[2]) not in wood:
                leaves[k[0], k[1] - d, k[2]] = "dark_oak_leaves[persistent=true]"
    if R.random() < 0.3:      # a dead branch
        y = R.randrange(1, fork + 2)
        dx, dz = R.choice([(1, 0), (-1, 0), (0, 1), (0, -1)])
        wood[round(lx * y) + dx, y, round(lz * y) + dz] = "acacia_fence"
    return wood, leaves


SHRUB_KINDS = [  # (dark, light): saltbush, Zygophyllum, Haloxylon, oleander (gardens only)
    ("pale_oak_leaves", "pale_oak_leaves"),
    ("acacia_leaves", "pale_oak_leaves"),
    ("dark_oak_leaves", "acacia_leaves"),
]


def shrub(seed, size, wet=False, garden=False):
    R = random.Random(seed)
    if wet:     # tamarisk by the water
        dark, light = "spruce_leaves", "pale_oak_leaves"
    elif garden:   # oleander and bougainvillea hedging, a few in flower
        dark, light = ("azalea_leaves", "flowering_azalea_leaves") if R.random() < 0.4 else \
            ("jungle_leaves", "oak_leaves")
    else:
        dark, light = SHRUB_KINDS[min(len(SHRUB_KINDS) - 1, int(R.random() ** 1.4 * len(SHRUB_KINDS)))]
    r = R.uniform(0.8, 1.0 + size)
    ry = R.uniform(0.6, 1.1)
    blobs = [(0, ry * 0.4, 0, r, ry)]
    if R.random() < 0.5:
        blobs.append((R.uniform(-1, 1), ry * 0.3, R.uniform(-1, 1), r * 0.7, ry * 0.8))
    cloud = blob_cloud(blobs, R, 0.45)
    leaves = {}
    for (dx, dy, dz), e in cloud.items():
        if dy < 0:
            continue
        top = (dx, dy + 1, dz) not in cloud
        b = light if (top and R.random() < 0.6) else dark
        leaves[dx, dy, dz] = f"{b}[persistent=true]"
    if garden and (0, 0, 0) in leaves and (0, 1, 0) in leaves and R.random() < 0.3:
        leaves[0, 0, 0] = "shroomlight"     # a light hidden in the bed
    return {}, leaves


def snag(seed, height):
    """A dead ghaf, grey and broken."""
    R = random.Random(seed)
    wood = {}
    H = max(3, int(height * R.uniform(0.5, 0.8)))
    for y in range(H):
        wood[0, y, 0] = "stripped_acacia_log" if y > H * 0.4 else "acacia_log"
    for _ in range(R.randrange(1, 4)):
        y = R.randrange(H // 2, H)
        dx, dz = R.choice([(1, 0), (-1, 0), (0, 1), (0, -1)])
        wood[dx, y, dz] = "acacia_fence"
        if R.random() < 0.5:
            wood[2 * dx, y + 1, 2 * dz] = "acacia_fence"
    return wood, {}


HEIGHTS = {"palm": (7, 13), "ghaf": (4, 7), "dead": (4, 7), "deadpalm": (5, 9)}
RADIUS = {"palm": 5, "ghaf": 4, "dead": 2, "deadpalm": 1, "shrub": 2, "willow": 2, "hedge": 2}


def tree_for(x, z, kind, cap):
    seed = h32(x, z, 99)
    R = random.Random(seed)
    if kind in ("shrub", "willow", "hedge"):
        return shrub(seed, R.uniform(0.2, 1.0), wet=(kind == "willow"), garden=(kind == "hedge"))
    lo, hi = HEIGHTS[kind]
    H = max(2, round(R.randrange(lo, hi + 1) / S))
    if cap:
        H = max(4, min(H, cap))
    if kind == "palm":
        return date_palm(seed, H)
    if kind == "deadpalm":
        return date_palm(seed, H, dead=True)
    return {"ghaf": ghaf, "dead": snag}[kind](seed, H)


def grove(x, z) -> bool:
    """Loose clusters where the ghaf gather in the infield hollows (dark dots in the photos)."""
    return vnoise(x, z, 90 / S, 81) + 0.4 * vnoise(x, z, 30 / S, 82) > 0.25


POND_CENTRES = []
for _lk in MAP["lakes"]:
    if not _lk.get("pool"):
        _b = _lk["bbox"]
        POND_CENTRES.append(((_b[0] + _b[2]) / 2, (_b[1] + _b[3]) / 2))


def by_pond(x, z) -> bool:
    return any(math.dist((x, z), q) < POND_PALMS for q in POND_CENTRES)


def tree_sites(p: Plan):
    """Global, seeded tree and shrub positions near this tile: (x, z, kind, cap)."""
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
    taken = set()
    for x, z, keep, pick, src in cands:
        if not (p.tx1 - reach <= x <= p.tx2 + reach and p.tz1 - reach <= z <= p.tz2 + reach):
            continue
        c = (x, z)
        if not in_box(x, z) or c not in p.surf or c in taken:
            continue
        if any((x + dx, z + dz) in taken for dx in (-2, -1, 0, 1, 2) for dz in (-2, -1, 0, 1, 2)):
            continue
        cov = p.cover.get(c)
        wd = p.wdist.get(c, 9)
        kind = None
        if src == "map":
            if cov == "h":
                kind = "hedge" if pick < 0.6 else "palm"
            elif cov in GREEN or cov in ("r", "P", "p") or by_pond(x, z) or p.bdist.get(c, 99) < 30 \
                    or p.pdist.get(c, 9) <= 2:
                kind = "palm" if pick < 0.97 else "deadpalm"
            else:
                kind = "ghaf" if pick < 0.75 else ("palm" if pick < 0.95 else "dead")
        else:
            if 2 <= wd <= 4 and cov not in ("P", "p", "r"):
                if keep < 0.06:
                    kind = "palm"
                elif keep < 0.3:
                    kind = "willow"
            elif cov == "o":
                if keep < 0.25:
                    kind = "palm" if pick < 0.95 else "deadpalm"
            elif cov == "m":
                if keep < 0.02 and p.gedge.get(c, 9) >= 2:
                    kind = "hedge"
            elif cov == "h":
                if keep < 0.45 and p.gedge.get(c, 9) >= 2:
                    kind = "hedge"
            elif cov == "d":
                if grove(x, z):
                    if keep < 0.03:
                        kind = "ghaf" if pick < 0.93 else "dead"
                    elif keep < 0.08:
                        kind = "shrub"
                elif keep < 0.004:
                    kind = "ghaf" if pick < 0.8 else "dead"
                elif keep < 0.03:
                    kind = "shrub"
            elif cov in ("n", "g"):
                if keep < 0.01:
                    kind = "shrub"
        if kind is None:
            continue
        rad = RADIUS[kind]
        if p.race.get(c, 999) < CORRIDOR + rad + 1:
            continue
        if c in p.bld or p.bdist.get(c, 99) < rad // 2 + 2:
            continue
        if c in p.road or c in p.water or c in p.drain or c in p.rim or c in p.glyph or wd <= 1 \
                or p.pdist.get(c, 9) <= 1 or c in p.lights:
            continue
        if cov == "B" or (cov in ("P", "p") and src != "map"):
            continue
        cap = None
        if p.bdist.get(c, 99) < 30 and kind not in ("shrub", "willow", "hedge"):
            near = [p.bh[b] for b in p.bh if abs(b[0] - x) <= 30 and abs(b[1] - z) <= 30]
            if near:
                cap = max(5, int(max(near) * SCALE_NEAR_BUILDING))
        taken.add(c)
        out.append((x, z, kind, cap))
    return out


def rock_sites(p: Plan):
    """Limestone outcrops on the open desert, more on the rises: (x, z, seed)."""
    out = []
    for gx in range((p.tx1 - 5) // ROCK_GRID, (p.tx2 + 5) // ROCK_GRID + 1):
        for gz in range((p.tz1 - 5) // ROCK_GRID, (p.tz2 + 5) // ROCK_GRID + 1):
            x = gx * ROCK_GRID + h32(gx, gz, 31) % ROCK_GRID
            z = gz * ROCK_GRID + h32(gx, gz, 32) % ROCK_GRID
            c = (x, z)
            if c not in p.surf or not in_box(x, z):
                continue
            cov = p.cover.get(c)
            hf = (p.surf[c] - Y_LOW) / (Y_HIGH - Y_LOW)
            if cov not in ("d", "g", "k") or rnd(gx, gz, 33) > 0.05 + 0.45 * hf + (0.3 if cov == "k" else 0):
                continue
            if p.race.get(c, 999) < CORRIDOR + 5 or c in p.road or p.bdist.get(c, 99) < 5 \
                    or p.wdist.get(c, 9) <= 2 or p.pdist.get(c, 9) <= 2:
                continue
            out.append((x, z, h32(gx, gz, 34)))
    return out


def rock(seed):
    """A limestone outcrop three quarters buried: pale caprock lit on top, sandstone and
    terracotta in its shadowed flanks, a few loose blocks at its foot."""
    R = random.Random(seed)
    big = R.random() < 0.3
    rx, rz = R.uniform(1.2, 4.0 if big else 2.5), R.uniform(1.0, 3.5 if big else 2.2)
    ry = R.uniform(1.4, 2.8 if big else 2.0)
    cy = -ry * 0.5
    cells = {}
    for dx in range(-5, 6):
        for dz in range(-5, 6):
            for dy in range(1, 4):
                e = (dx / rx) ** 2 + ((dy - cy) / ry) ** 2 + (dz / rz) ** 2 + 0.35 * (R.random() - 0.5)
                if e <= 1:
                    cells[dx, dy, dz] = None
    sx, _, sz = SUN
    for (dx, dy, dz) in cells:
        top = (dx, dy + 1, dz) not in cells
        lit = dx * sx + dz * sz > 0
        r = R.random()
        if top:
            cells[dx, dy, dz] = "smooth_sandstone" if r < 0.55 else ("white_terracotta" if r < 0.85 else "sandstone")
        elif lit:
            cells[dx, dy, dz] = "sandstone" if r < 0.7 else "cut_sandstone"
        else:
            cells[dx, dy, dz] = "terracotta" if r < 0.6 else ("sandstone" if r < 0.85 else "brown_terracotta")
    for _ in range(R.randrange(0, 3)):     # loose blocks at the foot
        a = R.uniform(0, 2 * math.pi)
        d = max(rx, rz) + R.uniform(0.8, 1.8)
        cells.setdefault((round(math.cos(a) * d), 1, round(math.sin(a) * d)),
                         "sandstone_slab[type=bottom]" if R.random() < 0.6 else "sandstone_stairs[facing=east]")
    return cells


# -- writing the tile's cube ---------------------------------------------------------------

def to_local(p: Plan, x, y, z, ybase):
    # facing north: right is +x, forward is -z; origin at the tile's south edge, middle
    return (x - (p.tx1 + TILE // 2), y - ybase, p.tz2 - z)


REDO_CLEAR = 30   # on a redo, air this high over the ground clears the old trees


def protected(p, c):
    """Columns other builders own once a tile is done: the corridor, the pads, the stands' plots."""
    return p.race.get(c, 999) < CORRIDOR or c in p.bld or p.bdist.get(c, 99) <= 1 or p.cover.get(c) == "B"


def build(i, j, redo=False):
    p = Plan(i, j).make()
    ground, plants, trunks, crowns = {}, {}, {}, {}
    dams = []
    done = done_tiles()
    natural_rec = {}
    owned = [(x, z) for z in range(p.tz1, p.tz2 + 1) for x in range(p.tx1, p.tx2 + 1) if in_box(x, z)]
    # the deep floor: under land never generated the ground is solid to the bottom of the
    # world; the ground grid reaches down to just above this, the deep grid holds the rest
    deep_top = min((p.top(c) for c in owned), default=0) - SHELL - 1
    p.deep_top, p.deep_cols = deep_top, set()
    for z in range(p.tz1, p.tz2 + 1):
        for x in range(p.tx1, p.tx2 + 1):
            if not in_box(x, z):
                continue
            c = (x, z)
            nat = natural(x, z)
            natural_rec[f"{x},{z}"] = nat
            if redo and protected(p, c):
                continue
            s = p.surf[c]
            top = p.top(c)
            low = p.low_nb(c)
            if nat is None:
                thick = top - deep_top
                p.deep_cols.add(c)
            else:   # the world's own ground is there: solid down to it, at most 40 deep
                thick = max(SHELL, top - low + 2, min(40, top - nat[0]))
            if c in p.water:
                lvl, bed = p.water[c]
                dammed = any(not p.own(*n) and in_box(*n) and tile_of(*n) not in done and n in p.water
                             for n in ((x + 1, z), (x - 1, z), (x, z + 1), (x, z - 1)))
                deep = bed < lvl - 1
                if c in p.pool:
                    ground[x, bed, z] = "calcite"
                else:
                    ground[x, bed, z] = "mud" if deep else ("clay" if rnd(x, z, 41) < 0.4 else "mud")
                for y in range(bed - 1, bed - thick, -1):
                    ground[x, y, z] = "dirt" if y > bed - 3 else "stone"
                for y in range(bed + 1, lvl + 1):
                    if dammed:
                        ground[x, y, z] = "mud"
                        dams.append([x, y, z])
                    else:
                        ground[x, y, z] = "water"
                clear_from = lvl + 1
            elif c in p.drain:
                d = p.drain[c]
                r = rnd(x, z, 42)
                if c in p.drybed:     # a dry stream bed: gravel and cobbles, darker in the middle
                    ground[x, d, z] = "gravel" if r < 0.5 else ("cobblestone" if r < 0.7 else
                                                               ("mossy_cobblestone" if r < 0.8 else "coarse_dirt"))
                else:
                    ground[x, d, z] = "smooth_stone" if r < 0.8 else "gravel"
                for k in range(1, thick):
                    ground[x, d - k, z] = "stone" if k > 3 else "dirt"
                clear_from = d + 1
            else:
                blk = p.surface_block(x, z)
                ground[x, s, z] = blk
                hidden = "stone" if blk in ("gray_concrete", "smooth_stone", "andesite") else \
                    ("dirt" if blk in ("grass_block", "moss_block", "rooted_dirt", "coarse_dirt", "mud", "packed_mud")
                     else "sandstone")
                for k in range(1, thick):
                    y = s - k
                    if y > low and c not in p.road and c not in p.bld and p.race.get(c, 999) >= CORRIDOR:
                        ground[x, y, z] = p.face_block(x, y, z, c, low)
                    else:
                        ground[x, y, z] = hidden if k <= 3 else "stone"
                clear_from = s + 1
                pl = p.plant(x, z, blk)
                if pl:
                    plants[x, s + 1, z] = pl
                    if pl.startswith("tall_grass"):
                        plants[x, s + 2, z] = "tall_grass[half=upper]"
            ntop = nat[1] if nat else clear_from - 1
            if redo:
                ntop = max(ntop, s + REDO_CLEAR)
            for y in range(clear_from, max(ntop, s) + 1):
                ground.setdefault((x, y, z), "air")
    # rocks: part of the ground pass
    for rx, rz, seed in rock_sites(p):
        base = p.surf[rx, rz]
        for (dx, dy, dz), b in rock(seed).items():
            x, z = rx + dx, rz + dz
            c = (x, z)
            if not p.own(x, z) or c not in p.surf or c in p.water or c in p.road or c in p.drain:
                continue
            if abs(p.surf[c] - base) > 1 or protected(p, c):
                continue
            y = p.surf[c] + dy
            ground[x, y, z] = b
            plants.pop((x, p.surf[c] + 1, z), None)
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
                if redo and protected(p, c):
                    continue
                if y <= p.top(c) or (c in p.water and y <= p.water[c][0]):
                    continue
                if ground.get((x, y, z), "air") != "air":
                    continue
                if out is crowns and (x, y, z) in trunks:
                    continue
                out[x, y, z] = b
    for k in list(plants):
        if k in trunks or k in crowns or ground.get(k, "air") != "air":
            del plants[k]
    for (x, y, z), b in list(plants.items()):     # a tall plant keeps both halves or neither
        if b == "tall_grass[half=upper]" and (x, y - 1, z) not in plants:
            del plants[x, y, z]
        elif b == "tall_grass[half=lower]" and (x, y + 1, z) not in plants:
            plants[x, y, z] = "short_grass"
    for k in list(ground):
        if ground[k] == "air" and (k in trunks or k in crowns or k in plants):
            del ground[k]
    return p, ground, plants, trunks, crowns, dams, natural_rec


def write_grid(p: Plan, cells: dict, name: str, path: Path):
    ys = [k[1] for k in cells]
    ybase = min(ys)
    height = max(ys) - ybase + 1
    local = {to_local(p, x, y, z, ybase): b for (x, y, z), b in cells.items()}
    origin = [p.tx1 + TILE // 2, ybase, p.tz2]
    grid = to_grid((TILE, height, TILE), local, name=name, origin=origin, facing="north")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(grid, ensure_ascii=False), encoding="utf-8")
    return origin


ORE_ROWS = {}


def deep_row(kind: str, n: int) -> str:
    """One of a few dozen precomputed 128-cell rows of stone or deepslate, with sparse ore."""
    key = (kind, n % 61)
    if key not in ORE_ROWS:
        R = random.Random(h32(n % 61, 7 if kind == "s" else 8))
        ores = "cig" if kind == "s" else "rdIG"   # coal, iron, copper / redstone, diamond, iron, gold
        row = [kind] * TILE
        for _ in range(R.randrange(0, 3)):
            k = R.randrange(TILE)
            o = R.choice(ores)
            for d in range(R.randrange(1, 4)):
                if 0 <= k + d < TILE:
                    row[k + d] = o
        ORE_ROWS[key] = "".join(row)
    return ORE_ROWS[key]


DEEP_PALETTE = {"b": "bedrock", "D": "deepslate", "s": "stone", "c": "coal_ore", "i": "iron_ore",
                "g": "copper_ore", "r": "deepslate_redstone_ore", "d": "deepslate_diamond_ore",
                "I": "deepslate_iron_ore", "G": "deepslate_gold_ore"}


def write_deep_grid(p: Plan, path: Path):
    """Stone, deepslate and bedrock from the bottom of the world to the deep floor, in the
    columns of land never generated (the rest kept: a space)."""
    if not p.deep_cols:
        return None
    top = p.deep_top
    height = top - DEEP_FLOOR + 1
    mask = []
    for f in range(TILE):
        z = p.tz2 - f
        mask.append([(p.tx1 + i, z) in p.deep_cols for i in range(TILE)])
    full = all(all(r) for r in mask)
    layers = []
    for u in range(height):
        y = DEEP_FLOOR + u
        kind = "b" if y == DEEP_FLOOR else ("D" if y < 0 else "s")
        rows = []
        for f in range(TILE):
            row = kind * TILE if kind == "b" else deep_row(kind, h32(p.i, p.j, y, f))
            if not full:
                row = "".join(ch if m else " " for ch, m in zip(row, mask[f]))
            rows.append(row.rstrip())
        layers.append(rows)
    used = {ch for lay in layers for r in lay for ch in r} - {" "}
    grid = {"name": f"{NAME} deep ground {p.i} {p.j}", "origin": [p.tx1 + TILE // 2, DEEP_FLOOR, p.tz2],
            "facing": "north", "size": [TILE, height, TILE],
            "palette": {k: v for k, v in DEEP_PALETTE.items() if k in used}, "layers": layers}
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(grid))
    return grid["origin"]


# -- the protocol for one tile ------------------------------------------------------------

def generate_chunks(i, j):
    x1, z1, x2, z2 = tile_box(i, j)
    x1, z1 = max(BX1, x1 - 32), max(BZ1, z1 - 32)
    x2, z2 = min(BX2, x2 + 32), min(BZ2, z2 + 32)
    bridge("cmd", f"forceload add {x1} {z1} {x2} {z2}", check=True)
    pts = [(x1, z1), (x2, z1), (x1, z2), (x2, z2), ((x1 + x2) // 2, (z1 + z2) // 2)]
    for _ in range(200):
        if all("passed" in bridge("cmd", f"execute if loaded {x} 0 {z}").stdout for x, z in pts):
            break
        time.sleep(3)
    time.sleep(1)
    bridge("cmd", f"forceload remove {x1} {z1} {x2} {z2}")
    bridge("cmd", "save-all flush")
    time.sleep(3)
    global _world
    _world = None  # read the fresh save
    _SOLID.clear()


def put_and_check(path: Path, origin, say):
    at = [str(v) for v in origin]
    rel = str(Path("app") / path)
    r = bridge("put", rel, "--at", *at, "--facing", "north", "--say", say, "--by", BY, "--no-nbt")
    if r.returncode:
        print(r.stdout[-1500:], r.stderr[-1500:], flush=True)
    c = bridge("compare", rel, "--at", *at, "--facing", "north")
    line = (c.stdout.strip().splitlines() or [""])[0]
    if c.returncode or "differ" in c.stdout:
        stem = json.loads(path.read_text())["name"]
        from bridge import ledger
        fix = Path("out") / f"{ledger.slug(stem)}.fix.grid.json"
        if fix.exists():
            bridge("put", str(Path("app") / fix), "--at", *at, "--facing", "north", "--say", say, "--by", BY,
                   "--no-nbt")
            c = bridge("compare", rel, "--at", *at, "--facing", "north")
            line += " | after fix: " + (c.stdout.strip().splitlines() or [""])[0]
    return line


def open_dams():
    """Water held back by mud where a pond or stream ran into a tile not yet built: once
    every neighbour is done, the mud becomes water (a small grid put; offline there is no
    setblock)."""
    path = HERE / "dams.json"
    if not path.exists():
        return 0
    dams = json.loads(path.read_text())
    done = done_tiles()
    keep, ready = [], []
    for d in dams:
        x, y, z = d
        nbr = [(x + 1, z), (x - 1, z), (x, z + 1), (x, z - 1)]
        if all(not in_box(*n) or tile_of(*n) in done for n in nbr):
            ready.append(d)
        else:
            keep.append(d)
    groups = {}
    for x, y, z in ready:
        groups.setdefault(tile_of(x, z), []).append((x, y, z))
    for (i, j), cells in groups.items():
        x1, z2 = min(c[0] for c in cells), max(c[2] for c in cells)
        x2, z1 = max(c[0] for c in cells), min(c[2] for c in cells)
        y1, y2 = min(c[1] for c in cells), max(c[1] for c in cells)
        w = x2 - x1 + 1
        cx = x1 + w // 2
        local = {(x - cx, y - y1, z2 - z): "water" for x, y, z in cells}
        grid = to_grid((w, y2 - y1 + 1, z2 - z1 + 1), local, name=f"{NAME} dams {i} {j}", origin=[cx, y1, z2],
                       facing="north")
        g = TILES / f"dams_{i}_{j}.grid.json"
        g.write_text(json.dumps(grid))
        put_and_check(g, [cx, y1, z2], f"{NAME}: ground tile {i},{j}")
    path.write_text(json.dumps(keep))
    return len(ready)


def do_tile(i, j, dry=False, redo=False):
    t0 = time.time()
    if not dry:
        status(f"{'Redo' if redo else 'Ground'} tile {i},{j}")
        if not redo:
            generate_chunks(i, j)
    p, ground, plants, trunks, crowns, dams, natural_rec = build(i, j, redo)
    if not ground:
        print(f"tile {i},{j}: outside the area")
        if not dry:
            mark_done(i, j)
        return
    (HERE / "natural").mkdir(parents=True, exist_ok=True)
    if not dry and not (HERE / "natural" / f"{i}_{j}.json").exists():
        (HERE / "natural" / f"{i}_{j}.json").write_text(json.dumps(natural_rec))
    g0 = TILES / f"deep_{i}_{j}.grid.json"
    o0 = write_deep_grid(p, g0)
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
    res = []
    if o0:
        res.append(put_and_check(g0, o0, f"{NAME}: deep ground tile {i},{j}"))
    res.append(put_and_check(g1, o1, f"{NAME}: ground tile {i},{j}"))
    if o2:
        res.append(put_and_check(g2, o2, f"{NAME}: trunks tile {i},{j}"))
    if o3:
        res.append(put_and_check(g3, o3, f"{NAME}: planting tile {i},{j}"))
    import re
    short = [r for r in res for a, b in re.findall(r"(\d+) of (\d+) cells", r.split("after fix:")[-1])
             if int(b) - int(a) > 50] + [r for r in res if "cells as wanted" not in r.split("after fix:")[-1]]
    if short:     # a put cut off (a restart): not done; the next loop puts it again
        raise RuntimeError(f"tile {i},{j} compared short: {short[0][-160:]}")
    if dams:
        path = HERE / "dams.json"
        old = json.loads(path.read_text()) if path.exists() else []
        path.write_text(json.dumps(old + dams))
    mark_done(i, j)
    n = open_dams()
    print(f"  done in {time.time() - t0:.0f}s; dams opened {n}; " + " / ".join(res), flush=True)


# -- the order: along the lap from the main straight, then the rest ---------------------------

def lap_chain():
    """The lap as world points, from the start of the main straight (lap_points.json is
    already turned to start there)."""
    return [W(*q) for q in json.load(open(f"out/geo/{SLUG}.lap_points.json"))]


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


PLAN_RGB = {"dripstone_block": (134, 107, 92), "ochre_froglight": (250, 210, 120), "sea_lantern": (190, 220, 215),
            "andesite": (136, 136, 137), "cyan_terracotta": (87, 91, 91), "shroomlight": (240, 145, 70),
            "grass_block": (92, 140, 58), "sandstone": (216, 200, 150), "pink_terracotta": (162, 78, 79),
            "red_terracotta": (143, 61, 47), "tuff": (108, 109, 102), "moss_block": (89, 110, 45),
            "cut_sandstone": (218, 205, 158), "podzol": (90, 64, 38), "rooted_dirt": (130, 94, 66),
            "coarse_dirt": (119, 85, 59), "packed_mud": (142, 106, 79), "terracotta": (152, 94, 67),
            "smooth_sandstone": (216, 203, 155), "mud": (60, 57, 60), "water": (60, 90, 160),
            "gray_concrete": (54, 57, 61), "dirt_path": (148, 122, 65), "sand": (219, 207, 163),
            "gravel": (131, 127, 126), "smooth_stone": (158, 158, 158), "calcite": (223, 224, 220),
            "dirt": (134, 96, 67), "white_terracotta": (209, 178, 161), "brown_terracotta": (77, 51, 35)}


def plan_picture(i1, j1, i2, j2):
    """A top-down picture of the planned ground (PPM), trees as dark dots, for review."""
    W_, H_ = (i2 - i1 + 1) * TILE, (j2 - j1 + 1) * TILE
    img = bytearray(W_ * H_ * 3)
    for i in range(i1, i2 + 1):
        for j in range(j1, j2 + 1):
            p, ground, plants, trunks, crowns, _, _ = build(i, j)
            top = {}
            for (x, y, z), b in list(ground.items()) + list(crowns.items()):
                if b == "air":
                    continue
                if (x, z) not in top or y > top[x, z][0]:
                    top[x, z] = (y, b)
            for (x, z), (y, b) in top.items():
                name = b.split("[")[0]
                rgb = PLAN_RGB.get(name)
                if rgb is None:
                    rgb = {"spruce_leaves": (40, 70, 45), "azalea_leaves": (90, 125, 45), "acacia_leaves": (80, 110, 40),
                           "dark_oak_leaves": (40, 70, 30), "jungle_leaves": (60, 120, 40),
                           "pale_oak_leaves": (140, 150, 130), "birch_leaves": (128, 167, 85)}.get(name, (150, 120, 90))
                shade = 1 + 0.04 * (y - p.surf.get((x, z), y))
                rgb = tuple(max(0, min(255, int(v * shade))) for v in rgb)
                px, pz = x - (BX1 + TILE * i1), z - (BZ1 + TILE * j1)
                if 0 <= px < W_ and 0 <= pz < H_:
                    o = (pz * W_ + px) * 3
                    img[o:o + 3] = bytes(rgb)
    out = Path("out") / f"{SLUG}_ground_plan_{i1}_{j1}_{i2}_{j2}.ppm"
    out.write_bytes(f"P6 {W_} {H_} 255\n".encode() + bytes(img))
    return out


def main():
    os.chdir(Path(__file__).resolve().parents[3])
    cmd = sys.argv[1] if len(sys.argv) > 1 else "order"
    if cmd == "order":
        lap, rest = lap_order()
        print(f"{len(lap)} lap tiles: {lap}")
        print(f"{len(rest)} others: {rest}")
    elif cmd == "tile":
        do_tile(int(sys.argv[2]), int(sys.argv[3]), dry="--dry" in sys.argv)
    elif cmd == "redo":
        for a in sys.argv[2:]:
            i, j = map(int, a.split(","))
            do_tile(i, j, redo=True)
        status()
    elif cmd == "plan":
        a = [int(v) for v in sys.argv[2:]]
        i1, j1 = a[0], a[1]
        i2, j2 = (a[2], a[3]) if len(a) >= 4 else (i1, j1)
        print(plan_picture(i1, j1, i2, j2))
    elif cmd == "loop":
        n = int(sys.argv[2]) if len(sys.argv) > 2 else 999
        lap, rest = lap_order()
        since_backup = 0
        for t in lap + rest:
            if n <= 0:
                break
            if t in done_tiles():
                continue
            if since_backup >= 60:
                status("Backing up")
                r = subprocess.run(["bash", "scripts/backup.sh"], capture_output=True, text=True)
                print("  " + (r.stdout.strip().splitlines() or ["backup?"])[-1], flush=True)
                since_backup = 0
            try:
                do_tile(*t)
            except (Exception, SystemExit) as e:  # one bad tile does not stop the rest
                import traceback
                traceback.print_exc()
                print(f"tile {t[0]},{t[1]} FAILED: {e!r}", flush=True)
                time.sleep(90)      # the server may be restarting: let it come back
            since_backup += 1
            n -= 1
        status()


if __name__ == "__main__":
    main()
