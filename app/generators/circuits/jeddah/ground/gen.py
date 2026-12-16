#!/usr/bin/env python3
"""Jeddah Corniche Circuit, the ground: any 128 x 128 tile of the SAU plot, in synn0's way.

Run from app/ (in the offline window with BRIDGE_OFFLINE=1 and PYTHONPATH set to app/):
    python3 builds/jeddah/ground/gen.py order            # the tiles, lap first
    python3 builds/jeddah/ground/gen.py tile I J [--dry]  # one tile: grids, put, compare, done
    python3 builds/jeddah/ground/gen.py loop [N]          # the next N tiles not done yet
    python3 builds/jeddah/ground/gen.py plan I J [I2 J2]  # a top-down picture of the planned ground

Purpose: the Jeddah Corniche, the city's seaside park on the Red Sea, where families come
out after dark to the lawns, the promenade and the lagoon; the street circuit of 2021 is
threaded through it. Who uses it: walkers on the promenade, picnics on the lawns, anglers
on the sea wall, spectators along the walls of the lap; riders along the shore.

Composition. Approach: the main straight, from its south end, looking north and west over
the infield lagoon to the open sea. The focal point (the weenie) of the plot is that
lagoon: the tallest date palms ring it, the brightest lawns and the only warm (granite and
terracotta) plazas sit at its edge, and the value climbs toward it. The squeeze is the
paved pit straight between the paddock buildings; the release is the lagoon opening west.
Everything else supports: the sea is the open backdrop (dark, quiet, one palm row along its
wall as a rhythm), the city side east of the lap is quiet pale sand and paving.

Three depths, from the main straight looking west:
  foreground: the lawns and palms round the lagoon, bright, warm plazas at its quay;
  midground: the Corniche's landscaped strip, lawns broken by pale plazas, shade trees
      dark against the pale paving, bougainvillea in same-colour clumps;
  background: the promenade's white sea wall and row of palms, the riprap with the sea
      breaking on it, the Red Sea darkening over its reef.

Passes per tile (each put as soon as written):
  0. the deep ground: stone, deepslate and bedrock under the land never generated;
  1. ground: real terrain, the sea and its bed, riprap, sea wall and promenade, the lagoon
     and pools, lawns, plazas, roads, car parks, sand plots, level pads under buildings;
  2. trunks (palms, shade trees);
  3. crowns, shrubs, ground plants and the sea's seagrass and coral.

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

SLUG = "jeddah"
NAME = "Jeddah"
HERE = Path(f"builds/{SLUG}/ground")
CIR = Path(f"builds/{SLUG}")
TILES = HERE / "tiles"
F = json.load(open(CIR / "frame.json"))
FRAME = geo.Frame(F["lat0"], F["lon0"], F["scale"], F["x0"], F["z0"], F["y0"], F["base"])
BX1, BZ1, BX2, BZ2 = F["world_box"]
TILE = F["tile"]
BLEND = F["blend"]
SEA = F["sea_y"]                     # the top water block of the Red Sea and the lagoon: y 62
NI = (BX2 - BX1) // TILE + 1
NJ = (BZ2 - BZ1) // TILE + 1
S = F["scale"]                       # metres a block
M = 24                               # margin planned round a tile, so tiles agree at their seams
CORRIDOR = 25 / S                    # 25 m either side of any raceway: no trees, no plants
LAKE_CLEAR = 12 / S                  # the lagoon keeps this far from the lap's centre line
VERGE = 40 / S                       # quiet verge round the lap where the map says nothing
SHELL = 6                            # least thickness of the ground shell
TREE_GRID = max(3, round(5 / S))     # candidate tree and shrub sites every 5 m, jittered
PROM = 9 / S                         # the promenade: this wide from the sea wall
WALL_H = 16 / S                      # land this near the sea is at least y 64 (the sea wall)
RIPRAP = 4 / S                       # rock armour this far out from the sea wall
CORNICHE = 120 / S                   # the landscaped strip: this near the sea or the lagoon
PROM_PALMS = 9 / S                   # the promenade's palm row: one each 9 m
LAGOON_PALMS = 7 / S                 # the lagoon's ring of palms: one each 7 m
LIGHT_STEP = 8                       # a hidden light under the sea wall's cap each 8 m
BENCH_COAST = 110 / S                # a bench on the promenade each 110 m
BENCH_LAGOON = 63 / S                # and round the lagoon each 63 m
SCALE_NEAR_BUILDING = 0.8            # a tree within 30 m of a building is at most this x its height
SUN = (0.45, 0.75, 0.48)             # light from the south-east and above (x east, y up, z south)
DEEP_FLOOR = -64                     # the bottom of the world: bedrock
Y_LOW, Y_HIGH = 63, 85               # the area's lowest and highest ground, for the value pass
ROOT = Path(os.getcwd()).parent      # repo root: bridge commands run from there
BY = "synn0-jeddah"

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
#   p car park (asphalt)   m lawn (parks, gardens, grass)   T a pitch or court
#   r yards by buildings and the city's plots: paving, sand and garden
#   n a sand lot (construction, brownfield, sand)
#   c the Corniche's landscaped strip where the map says nothing: lawn broken by plazas
#   d the city side where the map says nothing: plots of pale sand and paving
#   v the quiet verge by the lap where the map says nothing
COVER = [  # (test, class); smaller polygons paint over larger ones
    (lambda t: t.get("amenity") == "parking", "p"),
    (lambda t: t.get("leisure") in ("pitch", "playground"), "T"),
    (lambda t: t.get("landuse") in ("meadow", "grass", "village_green", "flowerbed") or t.get("leisure") in
     ("grass", "park", "garden") or t.get("natural") == "grassland", "m"),
    (lambda t: t.get("landuse") in ("residential", "industrial", "commercial", "retail")
     or t.get("amenity") in ("school", "university", "fuel"), "r"),
    (lambda t: t.get("landuse") in ("construction", "brownfield") or t.get("natural") in ("sand", "beach"), "n"),
]
GREEN = {"m"}
PAVED = {"motorway": 12, "trunk": 12, "primary": 10, "secondary": 8, "tertiary": 7, "unclassified": 6,
         "residential": 6, "living_street": 5, "service": 5, "primary_link": 6, "secondary_link": 6,
         "tertiary_link": 5, "trunk_link": 6, "motorway_link": 6}
TRACKS = {"track": 3, "path": 2, "footway": 3, "cycleway": 3, "bridleway": 2, "steps": 3, "pedestrian": 4}
UNPAVED = ("gravel", "fine_gravel", "dirt", "ground", "unpaved", "compacted", "grass", "sand", "earth")


def ring_edges(pts):
    if pts and pts[0] != pts[-1]:
        pts = pts + [pts[0]]
    return [(a[0], a[1], b[0], b[1]) for a, b in zip(pts, pts[1:])]


def load_map() -> dict:
    cache = HERE / "map.pkl"
    if cache.exists():
        return pickle.loads(cache.read_bytes())
    osm = json.load(open(f"out/geo/{SLUG}.osm.json"))["features"]
    polys, buildings, race, roads, pools, piers = [], [], [], [], [], []
    coast, islets, lagoons = [], [], []
    for f in osm:
        t, pts = f["tags"], f.get("points") or []
        if t.get("natural") == "peninsula":
            continue
        if "building" in t or "building:part" in t:
            if len(pts) > 3:
                e = edges_of(pts)
                bottom, top = geo.height(t)
                buildings.append({"id": f["id"], "edges": e, "bbox": bbox_of(e), "h": top / S})
            continue
        if t.get("natural") == "coastline" and len(pts) > 1:
            p = [W(*q) for q in pts]
            if p[0] == p[-1]:
                islets.append({"edges": ring_edges(p), "bbox": bbox_of(ring_edges(p))})
            else:
                coast.append(p)
            continue
        if t.get("natural") == "water" and f.get("rings"):
            e = []
            for ring in f["rings"]:
                if len(ring) > 3:
                    e += edges_of(ring)
            lagoons.append({"edges": e, "bbox": bbox_of(e), "id": f["id"],
                            "outer": [W(*q) for q in max(f["rings"], key=len)]})
            continue
        if t.get("man_made") == "pier" and len(pts) > 3:
            e = edges_of(pts)
            piers.append({"edges": e, "bbox": bbox_of(e)})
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
                    width = min(14.0, max(4.0, width or PAVED[hw]))
                    if hw == "service" and t.get("service") in ("parking_aisle", "driveway"):
                        width = 4.0
                    kind = "t" if t.get("surface") in UNPAVED else "R"
                else:
                    width = TRACKS[hw]
                    kind = "q"                 # the Corniche's walks are paved
                    if t.get("surface") in UNPAVED:
                        kind = "t"
                roads.append({"kind": kind, "w": width / S, "pts": [W(*q) for q in pts]})
            continue
        if (t.get("leisure") == "swimming_pool" or t.get("amenity") == "fountain") and len(pts) > 3:
            e = edges_of(pts)
            pools.append({"edges": e, "bbox": bbox_of(e), "id": f["id"]})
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
                polys.append({"cls": cls, "edges": e, "bbox": bbox_of(e), "area": area, "id": f["id"],
                              "tennis": t.get("sport") == "tennis"})
                break
    polys.sort(key=lambda p: -p["area"])
    # the open sea: right of the coastline (land is on its left), closed far out to sea
    seas = []
    for p in coast:
        def right(a, b):
            dx, dz = b[0] - a[0], b[1] - a[1]
            n = math.hypot(dx, dz) or 1
            return (-dz / n * 6000, dx / n * 6000)
        ra, rb = right(p[0], p[1]), right(p[-2], p[-1])
        ring = p + [(p[-1][0] + rb[0], p[-1][1] + rb[1]), (p[0][0] + ra[0], p[0][1] + ra[1]), p[0]]
        e = ring_edges(ring)
        seas.append({"edges": e, "bbox": bbox_of(e)})
    coast_segs = []
    for p in coast:
        coast_segs += [(a[0], a[1], b[0], b[1]) for a, b in zip(p, p[1:])]
    for isl in islets:
        coast_segs += isl["edges"]
    data = {"polys": polys, "buildings": buildings, "race": race, "roads": roads, "pools": pools,
            "piers": piers, "seas": seas, "islets": islets, "lagoons": lagoons, "coast": coast,
            "coast_segs": coast_segs}
    cache.write_bytes(pickle.dumps(data))
    return data


MAP = load_map()
TERRAIN = json.load(open(f"out/geo/{SLUG}.terrain.json"))
LAGOON_SEGS = [e for lk in MAP["lagoons"] for e in lk["edges"]]
FOCAL = (0.0, 0.0)
if MAP["lagoons"]:
    _o = max(MAP["lagoons"], key=lambda lk: len(lk["edges"]))["outer"]
    FOCAL = (sum(q[0] for q in _o) / len(_o), sum(q[1] for q in _o) / len(_o))

# distance to the shore (the coastline and the islet), looked up through 64-block buckets
_CB = 64
_CBUCK: dict = {}
_CD: dict = {}


def _near_segs(segs, key, reach, store):
    if key not in store:
        x1, z1 = key[0] * _CB - reach, key[1] * _CB - reach
        x2, z2 = x1 + _CB + 2 * reach, z1 + _CB + 2 * reach
        store[key] = [s for s in segs if not (max(s[0], s[2]) < x1 or min(s[0], s[2]) > x2
                                              or max(s[1], s[3]) < z1 or min(s[1], s[3]) > z2)]
    return store[key]


def coast_d(x: int, z: int) -> float:
    """Metres (in blocks) from the cell's centre to the shoreline, capped at 200."""
    if (x, z) in _CD:
        return _CD[x, z]
    segs = _near_segs(MAP["coast_segs"], (x // _CB, z // _CB), 200, _CBUCK)
    d = min((seg_dist(x + 0.5, z + 0.5, *s) for s in segs), default=200.0)
    d = min(d, 200.0)
    _CD[x, z] = d
    return d


_LBUCK: dict = {}


def lagoon_d(x: int, z: int) -> float:
    segs = _near_segs(LAGOON_SEGS, (x // _CB, z // _CB), 120, _LBUCK)
    return min(min((seg_dist(x + 0.5, z + 0.5, *s) for s in segs), default=120.0), 120.0)


def real_y(x: float, z: float) -> float:
    lon = FRAME.lon0 + (x + 0.5 - FRAME.x0) * FRAME.scale / FRAME.east
    lat = FRAME.lat0 + (FRAME.z0 - (z + 0.5)) * FRAME.scale / geo.M_PER_DEG
    # samples below sea level on land are noise (the scan dips over the parks): sea level
    return FRAME.y0 + (max(0.0, geo.ground_at(TERRAIN, lat, lon)) - FRAME.base) / FRAME.vscale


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
    d = coast_d(x, z)        # the sea wall: the promenade stands two blocks over the water
    if d < WALL_H + 8 / S:
        r = max(r, SEA + 2 - max(0.0, d - WALL_H) / (8 / S))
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

N4 = ((1, 0), (-1, 0), (0, 1), (0, -1))


def pip(edges, x, z):
    """Is the point inside the polygon (even-odd)?"""
    inside = False
    for ax, az, bx, bz in edges:
        if (az > z) != (bz > z) and x < ax + (z - az) * (bx - ax) / (bz - az):
            inside = not inside
    return inside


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

        def hits(bb, pad=0):
            return not (bb[2] < x1 - pad or bb[0] > x2 + 1 + pad or bb[3] < z1 - pad or bb[1] > z2 + 1 + pad)
        cells = list(self.cells())
        cover, self.tennis = {}, set()
        for p in MAP["polys"]:
            if not hits(p["bbox"]):
                continue
            for c in scan_fill(p["edges"], x1, z1, x2, z2):
                cover[c] = p["cls"]
                if p["tennis"]:
                    self.tennis.add(c)
                else:
                    self.tennis.discard(c)
        # buildings: their pads
        self.bld, self.bh = {}, {}
        for b in MAP["buildings"]:
            if not hits(b["bbox"], 2):
                continue
            bx1, bz1, bx2, bz2 = b["bbox"]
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
        # the sea: right of the coastline, less the islet, the piers and any building's pad
        sea = set()
        for s in MAP["seas"]:
            if hits(s["bbox"]):
                sea.update(scan_fill(s["edges"], x1, z1, x2, z2))
        for isl in MAP["islets"]:
            if hits(isl["bbox"]):
                sea.difference_update(scan_fill(isl["edges"], x1, z1, x2, z2))
        self.pier = set()
        for pr in MAP["piers"]:
            if hits(pr["bbox"]):
                self.pier.update(c for c in scan_fill(pr["edges"], x1, z1, x2, z2) if c not in self.bld)
        sea = {c for c in sea if in_box(*c) and c not in self.pier and c not in self.bld}
        # where the sea meets the area's edge a sandbar holds it in (the world beyond is unknown)
        self.bar = {c for c in sea if min(c[0] - BX1, BX2 - c[0], c[1] - BZ1, BZ2 - c[1]) < 1}
        sea -= self.bar
        self.sea = sea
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
        # the lagoon (the focal point), held off the lap's centre line
        lag = set()
        for lk in MAP["lagoons"]:
            if hits(lk["bbox"], 2):
                lag.update(scan_fill(lk["edges"], x1, z1, x2, z2))
        self.lag = {c for c in lag if c not in self.bld and c not in sea and c not in self.bar
                    and self.race.get(c, 999) >= LAKE_CLEAR and in_box(*c)
                    and min(c[0] - BX1, BX2 - c[0], c[1] - BZ1, BZ2 - c[1]) >= 2}
        self.cd = {c: coast_d(*c) for c in cells}
        self.ld = {c: (lagoon_d(*c) if c not in self.lag else 0.0) for c in cells}
        # where the map says nothing: yards by buildings, the Corniche strip by the water,
        # the quiet verge by the lap, else the city's plots
        for c in cells:
            if c in cover:
                continue
            if c in sea or c in self.lag or c in self.bar or c in self.pier:
                cover[c] = "w"
            elif self.bdist.get(c, 99) < 8:
                cover[c] = "r"
            elif self.cd[c] < CORNICHE or self.ld[c] < 60 / S:
                cover[c] = "c"
            elif self.race.get(c, 999) < VERGE:
                cover[c] = "v"
            else:
                cover[c] = "d"
        self.cover = cover
        # ground height: real terrain, eased at the edge; pads and roads level
        h = {c: target(*c) for c in cells}
        fixed = dict(self.bld)
        self.road = {}
        for r in MAP["roads"]:
            pts = r["pts"]
            xs = [q[0] for q in pts]
            zs = [q[1] for q in pts]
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
                        if c in self.bld or self.race.get(c, 999) < CORRIDOR or c in sea or c in self.bar:
                            continue
                        if c not in best or d < best[c][0]:
                            best[c] = (d, cy, r["kind"])
            for c, (d, cy, kind) in best.items():
                old = self.road.get(c)
                if old is None or "Rqt".index(kind) < "Rqt".index(old[1]):
                    self.road[c] = (cy, kind)
        for c in list(self.road):
            if c in self.lag and self.road[c][1] != "R":
                del self.road[c]             # walks round the lagoon stay on its bank
            elif c in self.lag:
                self.lag.discard(c)          # a causeway road crosses it
        for c, (cy, kind) in self.road.items():
            if kind == "R" and c not in fixed:
                fixed[c] = cy
        for c in self.pier:
            fixed[c] = SEA + 1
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
            surf[c] = max(y, SEA + 1)
        for c in self.bar:
            surf[c] = SEA
        self.surf = surf
        # water: the sea over its bed, the lagoon, the pools and fountains
        self.water = {}
        self.pool, self.rim = set(), set()
        for c in sea:
            x, z = c
            d = self.cd[c]
            bed = math.floor(SEA - 2 - min(13.0, d * S / 3.2) + 1.2 * fbm(x, z, 23 / S, 21) + 0.5)
            self.water[c] = (SEA, min(bed, SEA - 1))
        lfs = self.lag
        lring = [c for c in lfs if any((c[0] + a, c[1] + b) not in lfs for a, b in N4)]
        idist = bfs_dist(self.reg, lring, 8)
        for c in lfs:
            k = idist.get(c, 8)
            self.water[c] = (SEA, SEA - 1 - min(3, k // 2) - (1 if k >= 6 else 0))
        for pl in MAP["pools"]:
            if not hits(pl["bbox"], 2):
                continue
            bx1, bz1, bx2, bz2 = pl["bbox"]
            full = scan_fill(pl["edges"], math.floor(bx1) - 1, math.floor(bz1) - 1, math.ceil(bx2) + 1,
                             math.ceil(bz2) + 1)
            if not full:
                continue
            fs = set(full)
            ring = {(x + dx, z + dz) for x, z in full for dx in (-1, 0, 1) for dz in (-1, 0, 1)} - fs
            level = math.floor(sum(surf.get(c, target(*c)) for c in full) / len(full) + 0.5)
            for c in full:
                if c in surf and c not in self.bld and c not in self.road and \
                        self.race.get(c, 999) >= CORRIDOR and c not in self.water:
                    self.water[c] = (level - 1, level - 3)
                    self.pool.add(c)
            for c in ring:
                if c in surf and c not in self.bld and c not in self.road and c not in self.water:
                    surf[c] = level
                    self.rim.add(c)
        # water must sit below every dry neighbour
        changed = True
        while changed:
            changed = False
            for c in list(self.water):
                lvl = self.water[c][0]
                for n in ((c[0] + a, c[1] + b) for a, b in N4):
                    if n in self.water or n not in surf:
                        continue
                    if surf[n] < lvl:
                        del self.water[c]
                        surf[c] = max(surf.get(c, lvl), lvl)
                        self.sea.discard(c)
                        self.lag.discard(c)
                        changed = True
                        break
        # the riprap: rock armour along the sea wall, the sea breaking on it
        self.piered = bfs_dist(self.reg, list(self.pier), 8)
        self.rip = {}
        for c in self.sea:
            d = self.cd[c]
            if d >= RIPRAP or self.piered.get(c, 99) < 6 or c not in self.water:
                continue
            x, z = c
            top = math.floor(SEA + 1.4 - d * S * 0.9 + 1.3 * vnoise(x, z, 3, 71) + 0.8 * (rnd(x, z, 72) - 0.5))
            top = min(top, SEA + 1)
            if top > self.water[c][1]:
                self.rip[c] = top
        # the sea wall and the lagoon's quay: land touching the water
        self.wall, self.quay = set(), set()
        for c in cells:
            if c in self.water or c in self.bar or c not in surf:
                continue
            for n in ((c[0] + a, c[1] + b) for a, b in N4):
                if n in self.sea:
                    self.wall.add(c)
                elif n in self.lag:
                    self.quay.add(c)
        land = [c for c in cells if c not in self.water and c not in self.bar]
        self.prom = {c for c in land if self.cd[c] <= PROM and c not in self.bld and c not in self.road
                     and c not in self.pier and c not in self.rim}
        self.lagwalk = {c for c in land if 0 < self.ld[c] <= 4 / S and c not in self.bld and c not in self.road
                        and c not in self.rim and self.race.get(c, 999) >= LAKE_CLEAR}
        self.wdist = bfs_dist(self.reg, [c for c in self.water if c not in self.pool], 5)
        # hidden light for the night race: a froglight tucked under the white cap of the sea
        # wall and the lagoon's quay, one each 8 m, washing the riprap and the water and
        # spilling over the promenade; the lamp itself is never seen from the walk
        step = max(4, round(LIGHT_STEP / S))
        best = {}
        for c in self.wall | self.quay:
            if c in self.bld or c in self.road or c in self.pier or c in self.rim:
                continue
            x, z = c
            y = surf[c] - 1
            open_ = any(n in self.water and self.rip.get(n, -99) < y and self.water[n][1] < y
                        for n in ((x + a, z + b) for a, b in N4))
            if not open_:
                continue
            k = (x // step, z // step)
            hv = h32(x, z, 90)
            if k not in best or hv < best[k][0]:
                best[k] = (hv, c, y)
        self.lights = {c: (y, "ochre_froglight" if c in self.wall else "pearlescent_froglight")
                       for hv, c, y in best.values()}
        self.gedge = bfs_dist(self.reg, [c for c in cells if self.cover.get(c) not in GREEN], 3)
        self.pdist = bfs_dist(self.reg, [c for c in self.road] + [c for c in cells if self.cover.get(c) == "p"]
                              + list(self.prom) + list(self.lagwalk), 2)
        return self

    def top(self, c):
        """The column's top solid y (the bed for water)."""
        if c in self.water:
            return self.water[c][1]
        return self.surf[c]

    def low_nb(self, c):
        x, z = c
        nb = [self.top(n) for n in ((x + 1, z), (x - 1, z), (x, z + 1), (x, z - 1)) if n in self.surf]
        return min(nb) if nb else self.top(c)

    # -- value: quiet and pale on the city side, brighter and warmer toward the lagoon ----------

    def value(self, x, z):
        y = self.surf[x, z]
        hf = min(1.0, max(0.0, (y - Y_LOW) / (Y_HIGH - Y_LOW)))
        focal = max(0.0, 1 - math.dist((x, z), FOCAL) * S / 450)
        return 0.4 * hf + 0.35 * focal + 0.3 * fbm(x, z, 31 / S, 3)

    def focal(self, x, z):
        return max(0.0, 1 - math.dist((x, z), FOCAL) * S / 380)

    # -- what the surface is made of ----------------------------------------------------

    def plaza(self, x, z):
        """Plazas break the Corniche's lawns: broad pale paving, a quarter of the strip."""
        return fbm(x, z, 48 / S, 11) + 0.25 * self.focal(x, z) > 0.3

    def lawn(self, x, z):
        n = rnd(x, z, 33)
        sh = fbm(x, z, 11 / S, 4) - 0.6 * self.focal(x, z)     # darker away from the lagoon
        if sh > 0.45 and n < 0.6:
            return "moss_block"
        return "grass_block"

    def paving(self, x, z, warm=False):
        """Quiet pale paving; warm granite and terracotta only round the lagoon."""
        n = rnd(x, z, 34)
        if warm:
            v = vnoise(x, z, 7 / S, 35)
            if v > 0.25:
                return "terracotta" if n < 0.7 else "polished_granite"
            if v > -0.2:
                return "polished_granite" if n < 0.8 else "granite"
            return "smooth_sandstone"
        return "smooth_sandstone" if n < 0.92 else "sandstone"

    def plot(self, x, z):
        """The city side: plots of sand lot, paved yard or gravel, each one kind."""
        px = math.floor((x + 12 * vnoise(x, z, 40, 91)) / (52 / S))
        pz = math.floor((z + 12 * vnoise(x, z, 40, 92)) / (44 / S))
        return rnd(px, pz, 93)

    def surface_block(self, x, z):
        c = (x, z)
        n = rnd(x, z, 31)
        if c in self.bar:
            return "sand" if n < 0.8 else "smooth_sandstone"
        if c in self.pier:
            edge = any((x + a, z + b) not in self.pier for a, b in N4)
            return "polished_andesite" if edge else "smooth_stone"
        if c in self.wall or c in self.quay or c in self.rim:
            return "calcite"                     # the white cap of the sea wall and the quays
        if c in self.road:
            kind = self.road[c][1]
            if kind == "R":
                return "gray_concrete"
            if kind == "q":
                return self.paving(x, z, warm=c in self.lagwalk or self.ld.get(c, 99) < 25 / S)
            return "packed_mud" if n < 0.4 else "sand"
        if c in self.bld:
            return "smooth_stone"
        if c in self.lagwalk:
            return self.paving(x, z, warm=True)
        if c in self.prom:                     # the promenade, a kerb on its land side
            if self.cd[c] > PROM - 1 and self.cover.get(c) in ("m", "c"):
                return "cut_sandstone"
            return self.paving(x, z)
        cov = self.cover.get(c, "d")
        if cov == "p":
            return "gray_concrete"
        if cov == "T":
            if c in self.tennis:
                inner = all(n_ in self.tennis for n_ in ((x + a, z + b) for a, b in N4))
                return "blue_terracotta" if inner else "green_terracotta"
            return "grass_block"
        if cov == "m":
            return self.lawn(x, z)
        if cov == "c":
            if self.plaza(x, z):
                return self.paving(x, z, warm=self.ld[c] < 40 / S)
            return self.lawn(x, z)
        n2 = fbm(x, z, 9 / S, 4)
        if cov == "r":                         # villa yards and forecourts: paving, sand, a lawn
            return "smooth_sandstone" if n2 < 0.1 else ("sand" if n2 < 0.45 else "grass_block")
        if cov == "n":                         # a sand lot, rippled, tyre ruts
            if vnoise(x * 0.3 + z, z * 0.3 - x * 0.1, 3, 55) > 0.55:
                return "smooth_sandstone"
            return "packed_mud" if vnoise(x, z, 6, 56) > 0.6 else "sand"
        if cov == "v":                         # the quiet verge by the lap
            return "sand" if n2 < 0.35 else "smooth_sandstone"
        k = self.plot(x, z)                    # the city's plots, each one kind
        if k < 0.5:
            pal = ["sandstone", "sand", "sand", "sand", "smooth_sandstone"]
            i = int((self.value(x, z) + 0.3) * 3.5 + 0.9 * n2)
            return pal[max(0, min(len(pal) - 1, i))]
        if k < 0.75:
            v = fbm(x, z, 14 / S, 57)
            return "light_gray_concrete" if v > 0.2 else ("smooth_stone" if v > -0.35 else "andesite")
        if k < 0.88:
            return "gravel" if vnoise(x, z, 8, 58) > 0.1 else "sand"
        return "coarse_dirt" if n2 > 0.3 else "sand"

    def face_block(self, x, y, z, c, low):
        """An exposed side. The sea wall and quays: pale concrete above the water, darker at
        the wet line, dark at the foot (light top, dark base); inland, sandstone."""
        if c in self.wall or c in self.quay or c in self.pier:
            if y >= SEA + 1:
                return "smooth_stone"
            if y >= SEA - 1:
                return "andesite" if rnd(x, y, z, 81) < 0.7 else "tuff"
            return "tuff" if rnd(x, y, z, 82) < 0.7 else "cobbled_deepslate"
        top = self.surf[c]
        if top - y <= 1:
            return "smooth_sandstone"
        return "sandstone" if rnd(x, y, z, 66) < 0.7 else "cut_sandstone"

    def plant(self, x, z, surface):
        c = (x, z)
        if c in self.bld or c in self.road or c in self.water or c in self.bar or c in self.pier or \
                c in self.wall or c in self.quay or c in self.rim or c in self.prom or c in self.lagwalk or \
                self.race.get(c, 999) < CORRIDOR + 1:
            return None
        if self.pdist.get(c, 9) <= 1 or self.bdist.get(c, 99) <= 1:
            return None
        cov = self.cover.get(c, "d")
        r = rnd(x, z, 21)
        if surface in ("grass_block", "moss_block") and cov in ("m", "c", "r"):
            # flowers in same-colour clumps by the walks, never confetti
            if vnoise(x, z, 13 / S, 23) > 0.55 and r < 0.4 and self.pdist.get(c, 9) <= 2:
                pick = h32(math.floor(x / 9), math.floor(z / 9), 24) % 5
                facing = 'north east south west'.split()[h32(x, z, 3) % 4]
                return [f"pink_petals[facing={facing},flower_amount={1 + h32(x, z, 6) % 4}]",
                        "allium", "red_tulip", "pink_tulip", "oxeye_daisy"][pick]
            if surface == "grass_block" and r < 0.04:
                return "short_grass"
            return None
        if surface not in ("sand", "coarse_dirt", "packed_mud"):
            return None
        if cov in ("v", "r"):
            return "dead_bush" if r < 0.003 else None
        g = vnoise(x, z, 19 / S, 25)                # dry grass in drifts on the sand lots
        dens = 0.006 + max(0.0, g) * 0.07
        if r < dens:
            return "short_dry_grass" if r < dens * 0.6 else ("tall_dry_grass" if r < dens * 0.85 else "dead_bush")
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


def airy(leaves, R, keep=0.4):
    """synn0's leaf rule, loosened for a crown seen from far: a leaf that would touch two
    others face to face is mostly dropped, so light gets through the canopy."""
    out = {}
    for k in sorted(leaves):
        x, y, z = k
        touching = sum((x + a, y + b, z + c) in out for a, b, c in
                       ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)))
        if touching >= 2 and R.random() > keep:
            continue
        out[k] = leaves[k]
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


def palm(seed, H, fan=False, lit=False):
    """A date palm (Phoenix): a rough trunk leaning a little, a boot of old frond bases,
    long arching grey-green fronds, lit on the sun side. fan=True is a Washingtonia: tall,
    straight and pale, a dark skirt of dead fronds under a small round crown."""
    R = random.Random(seed)
    wood, leaves = {}, {}
    a = R.uniform(0, 2 * math.pi)
    amt = R.uniform(0.0, 0.04 if fan else 0.14)
    lx, lz = math.cos(a) * amt, math.sin(a) * amt
    for y in range(0, H):
        if fan:
            wood[round(lx * y), y, round(lz * y)] = "stripped_jungle_log" if y < H - 3 else "jungle_log"
        else:
            wood[round(lx * y), y, round(lz * y)] = "jungle_log" if y < H - 2 else "jungle_wood"
    tx, ty, tz = round(lx * (H - 1)), H - 1, round(lz * (H - 1))
    if lit:                              # a palm lit from inside its crown
        wood[tx, ty, tz] = "shroomlight"
    for dx, dz in N4:                    # the boot or the skirt
        if fan or R.random() < 0.6:
            wood.setdefault((tx + dx, ty - 1, tz + dz), "stripped_jungle_wood" if not fan else "spruce_wood")
            if fan and R.random() < 0.5:
                wood.setdefault((tx + dx, ty - 2, tz + dz), "spruce_wood")
    nf = R.randrange(9, 13) if fan else R.randrange(7, 11)
    L = R.uniform(2.2, 3.0) if fan else max(3.0, min(5.5, H * R.uniform(0.38, 0.5)))
    off = R.uniform(0, 2 * math.pi)
    sx, sy, sz = SUN
    for k in range(nf):
        b = off + 2 * math.pi * k / nf + R.uniform(-0.25, 0.25)
        up = R.uniform(0.25, 0.9) if k % 3 else R.uniform(0.0, 0.35)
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
            if not fan and t > 0.85 and R.random() < 0.5:
                leaves.setdefault((p[0], p[1] - 1, p[2]), "spruce_leaves[persistent=true]")
    leaves[tx, ty + 1, tz] = "jungle_leaves[persistent=true]"
    return wood, leaves


def shade_tree(seed, H):
    """The Corniche's shade trees (ficus, neem, conocarpus): a pale grey trunk forking into
    limbs that taper from logs to fences, a broad rounded crown, dark inside and lit on the
    sun side, airy so light comes through; the trunk's value set against the dark crown."""
    R = random.Random(seed)
    wood = {}
    fork = max(2, int(H * R.uniform(0.3, 0.42)))
    for y in range(0, fork + 1):
        wood[0, y, 0] = "pale_oak_log"
    rx = min(4.5, max(2.5, H * R.uniform(0.45, 0.6)))
    ry = rx * R.uniform(0.6, 0.75)
    cy = fork + ry * 0.95
    blobs = [(0, cy, 0, rx * 0.8, ry)]
    for k in range(R.randrange(2, 5)):
        b = R.uniform(0, 2 * math.pi)
        d = rx * R.uniform(0.35, 0.65)
        bx, bz = math.cos(b) * d, math.sin(b) * d
        by = cy + R.uniform(-ry * 0.3, ry * 0.3)
        end = (round(bx * 0.8), round(by - ry * 0.4), round(bz * 0.8))
        limb(wood, (0, fork, 0), end, "pale_oak_log")
        tip = (round(bx * 1.15), end[1] + 1, round(bz * 1.15))
        if tip not in wood:
            wood[tip] = "pale_oak_fence"         # the thin end of the limb
        blobs.append((bx, by, bz, rx * R.uniform(0.45, 0.6), ry * R.uniform(0.7, 0.95)))
    leaves = shade_leaves(blob_cloud(blobs, R, 0.35), 0, cy, 0, "oak_leaves", "dark_oak_leaves", R,
                          core=0.3, hi="azalea_leaves")
    leaves = airy(leaves, R)
    for k in list(leaves):
        if k in wood:
            del leaves[k]
    if R.random() < 0.25:      # a dead branch
        y = R.randrange(1, fork + 1)
        dx, dz = R.choice(N4)
        wood[dx, y, dz] = "pale_oak_fence"
    return wood, leaves


def ghaf(seed, H):
    """Prosopis on the sand lots: a short trunk forking low into a wide, low crown, dark
    inside and olive on the sun side, leaning downwind (the north wind off the sea)."""
    R = random.Random(seed)
    wood = {}
    a = R.uniform(-0.6, 0.6) + math.pi * 0.5
    amt = R.uniform(0.1, 0.3)
    lx, lz = math.cos(a) * amt, math.sin(a) * amt
    fork = max(1, int(H * R.uniform(0.2, 0.35)))
    for y in range(0, fork + 1):
        wood[round(lx * y), y, round(lz * y)] = "acacia_log"
    tx, tz = round(lx * fork), round(lz * fork)
    rx = min(4.0, max(2.0, H * R.uniform(0.55, 0.75)))
    ry = rx * R.uniform(0.45, 0.6)
    cy = fork + ry * 1.05
    blobs = [(tx, cy, tz, rx * 0.75, ry)]
    for k in range(R.randrange(2, 4)):
        b = R.uniform(0, 2 * math.pi)
        d = rx * R.uniform(0.35, 0.65)
        bx, bz = tx + math.cos(b) * d, tz + math.sin(b) * d
        by = cy + R.uniform(-ry * 0.35, ry * 0.3)
        limb(wood, (tx, fork, tz), (round(bx), round(by - ry * 0.4), round(bz)), "acacia_log")
        blobs.append((bx, by, bz, rx * R.uniform(0.45, 0.6), ry * R.uniform(0.7, 0.95)))
    leaves = shade_leaves(blob_cloud(blobs, R, 0.35), tx, cy, tz, "acacia_leaves", "dark_oak_leaves", R,
                          core=0.25, hi="oak_leaves")
    leaves = airy(leaves, R, 0.5)
    for k in list(leaves):
        if k in wood:
            del leaves[k]
    return wood, leaves


def shrub(seed, size, garden=False):
    """Bougainvillea and oleander in the gardens (a few in flower), saltbush on the sand."""
    R = random.Random(seed)
    if garden:
        dark, light = ("azalea_leaves", "flowering_azalea_leaves") if R.random() < 0.55 else \
            ("jungle_leaves", "oak_leaves")
    else:
        dark, light = ("acacia_leaves", "pale_oak_leaves")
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
    return {}, leaves


HEIGHTS = {"palm": (7, 12), "bigpalm": (11, 15), "wash": (12, 18), "shade": (6, 10), "ghaf": (4, 7)}
RADIUS = {"palm": 5, "bigpalm": 5, "wash": 3, "shade": 5, "ghaf": 4, "shrub": 2, "hedge": 2}


def tree_for(x, z, kind, cap):
    seed = h32(x, z, 99)
    R = random.Random(seed)
    if kind in ("shrub", "hedge"):
        return shrub(seed, R.uniform(0.2, 1.0), garden=(kind == "hedge"))
    lo, hi = HEIGHTS[kind]
    H = max(2, round(R.randrange(lo, hi + 1) / S))
    if cap:
        H = max(4, min(H, cap))
    if kind in ("palm", "bigpalm"):
        return palm(seed, H, lit=h32(x, z, 96) % (3 if kind == "bigpalm" else 5) == 0)
    if kind == "wash":
        return palm(seed, H, fan=True, lit=h32(x, z, 96) % 5 == 0)
    if kind == "shade":
        return shade_tree(seed, H)
    return ghaf(seed, H)


def _rows():
    """The two set rows: palms along the promenade (one each 9 m, the land side of the
    walk) and the ring of tall date palms round the lagoon (one each 7 m, 4.5 m back)."""
    out = []
    for p in MAP["coast"]:
        acc = 0.0
        for (ax, az), (bx, bz) in zip(p, p[1:]):
            L = math.dist((ax, az), (bx, bz))
            if L == 0:
                continue
            nx, nz = (bz - az) / L, -(bx - ax) / L          # the left normal: toward the land
            t = PROM_PALMS - acc
            while t <= L:
                x = ax + (bx - ax) * t / L + nx * (PROM + 2.5)
                z = az + (bz - az) * t / L + nz * (PROM + 2.5)
                k = rnd(math.floor(x), math.floor(z), 61)
                if k > 0.12:                              # a few gaps, never a fence of palms
                    out.append((math.floor(x), math.floor(z), "wash" if k > 0.4 else "palm", "row"))
                t += PROM_PALMS
            acc = (acc + L) % PROM_PALMS
    for lk in MAP["lagoons"]:
        ring = lk["outer"]
        acc = 0.0
        for (ax, az), (bx, bz) in zip(ring, ring[1:]):
            L = math.dist((ax, az), (bx, bz))
            if L == 0:
                continue
            nx, nz = (bz - az) / L, -(bx - ax) / L
            t = LAGOON_PALMS - acc
            while t <= L:
                px, pz = ax + (bx - ax) * t / L, az + (bz - az) * t / L
                for sgn in (1, -1):
                    x, z = px + sgn * nx * 4.5 / S, pz + sgn * nz * 4.5 / S
                    if not pip(lk["edges"], x, z):
                        out.append((math.floor(x), math.floor(z), "bigpalm", "row"))
                        break
                t += LAGOON_PALMS
            acc = (acc + L) % LAGOON_PALMS
    return out


ROWS = _rows()


def _cardinal(nx, nz):
    if abs(nx) > abs(nz):
        return "east" if nx > 0 else "west"
    return "south" if nz > 0 else "north"


def _benches():
    """A bench at each viewpoint, facing the water: on the promenade one each 110 m, 3 m in
    from the sea wall, and round the lagoon one each 63 m, set midway between its palms.
    (x, z, stair facing): the stair's back is to the land, so the sitter looks out."""
    out = []

    def seat(x, z, nx, nz):
        f = _cardinal(nx, nz)
        x, z = math.floor(x), math.floor(z)
        out.append((x, z, f))
        out.append((x, z + 1, f) if f in ("east", "west") else (x + 1, z, f))
    for p in MAP["coast"]:
        acc = 0.0
        for (ax, az), (bx, bz) in zip(p, p[1:]):
            L = math.dist((ax, az), (bx, bz))
            if L == 0:
                continue
            nx, nz = (bz - az) / L, -(bx - ax) / L
            t = BENCH_COAST - acc
            while t <= L:
                seat(ax + (bx - ax) * t / L + nx * 3 / S, az + (bz - az) * t / L + nz * 3 / S, nx, nz)
                t += BENCH_COAST
            acc = (acc + L) % BENCH_COAST
    for lk in MAP["lagoons"]:
        ring = lk["outer"]
        acc = -LAGOON_PALMS / 2
        for (ax, az), (bx, bz) in zip(ring, ring[1:]):
            L = math.dist((ax, az), (bx, bz))
            if L == 0:
                continue
            nx, nz = (bz - az) / L, -(bx - ax) / L
            t = BENCH_LAGOON - acc
            while t <= L:
                px, pz = ax + (bx - ax) * t / L, az + (bz - az) * t / L
                for sgn in (1, -1):
                    x, z = px + sgn * nx * 2 / S, pz + sgn * nz * 2 / S
                    if not pip(lk["edges"], x, z):
                        seat(x, z, sgn * nx, sgn * nz)
                        break
                t += BENCH_LAGOON
            acc = (acc + L) % BENCH_LAGOON
    return out


BENCHES = _benches()


def tree_sites(p: Plan):
    """Global, seeded tree and shrub positions near this tile: (x, z, kind, cap)."""
    out = []
    reach = 8
    cands = []
    for x, z, kind, src in ROWS:
        cands.append((x, z, 0.0, kind, src))
    for gx in range((p.tx1 - reach) // TREE_GRID, (p.tx2 + reach) // TREE_GRID + 1):
        for gz in range((p.tz1 - reach) // TREE_GRID, (p.tz2 + reach) // TREE_GRID + 1):
            x = gx * TREE_GRID + h32(gx, gz, 1) % TREE_GRID
            z = gz * TREE_GRID + h32(gx, gz, 2) % TREE_GRID
            cands.append((x, z, rnd(gx, gz, 3), rnd(gx, gz, 4), "grid"))
    taken = set()
    for x, z, keep, pick, src in cands:
        if not (p.tx1 - reach <= x <= p.tx2 + reach and p.tz1 - reach <= z <= p.tz2 + reach):
            continue
        c = (x, z)
        if not in_box(x, z) or c not in p.surf or c in taken:
            continue
        sp = 2 if src == "row" else 3
        if any((x + dx, z + dz) in taken for dx in range(-sp, sp + 1) for dz in range(-sp, sp + 1)):
            continue
        cov = p.cover.get(c)
        surface_ok = c not in p.prom and c not in p.lagwalk
        kind = None
        if src == "row":
            kind = pick
            surface_ok = True
        elif cov in ("m", "c"):
            if cov == "c" and p.plaza(x, z):
                if keep < 0.012:                       # a shade tree standing in a plaza
                    kind = "shade"
            elif keep < 0.035:
                kind = "palm" if pick < 0.55 else "shade"
            elif keep < 0.06 and p.gedge.get(c, 9) >= 2:
                kind = "hedge"
        elif cov == "r":
            if keep < 0.03:
                kind = "palm" if pick < 0.5 else "shade"
            elif keep < 0.05:
                kind = "hedge"
        elif cov in ("d", "n"):
            if keep < 0.003:
                kind = "ghaf"
            elif keep < 0.012:
                kind = "shrub"
        if kind is None or not surface_ok:
            continue
        rad = RADIUS[kind] if src != "row" else 2
        if p.race.get(c, 999) < CORRIDOR + rad + 1:
            continue
        if c in p.bld or p.bdist.get(c, 99) < rad // 2 + 2:
            continue
        if c in p.road or c in p.water or c in p.bar or c in p.pier or c in p.wall or c in p.quay \
                or c in p.rim or p.wdist.get(c, 9) <= 1 or (src != "row" and p.pdist.get(c, 9) <= 1):
            continue
        if cov in ("p", "T") and src != "row":
            continue
        cap = None
        if p.bdist.get(c, 99) < 30 and kind not in ("shrub", "hedge"):
            near = [p.bh[b] for b in p.bh if abs(b[0] - x) <= 30 and abs(b[1] - z) <= 30]
            if near:
                cap = max(5, int(max(near) * SCALE_NEAR_BUILDING))
        taken.add(c)
        out.append((x, z, kind, cap))
    return out


RIP_PAL = ["cobbled_deepslate", "tuff", "andesite", "stone"]   # dark and wet at the foot, lit on top


def rip_block(x, y, z, top):
    if y == top and y >= SEA:
        return "stone" if rnd(x, y, z, 73) < 0.6 else "andesite"
    i = 0 if y < SEA - 2 else (1 if y < SEA else 2)
    if rnd(x, y, z, 74) < 0.3:
        i = max(0, i - 1)
    return RIP_PAL[i]


CORALS = ("tube", "brain", "bubble", "fire", "horn")


# -- writing the tile's cube ---------------------------------------------------------------

def to_local(p: Plan, x, y, z, ybase):
    # facing north: right is +x, forward is -z; origin at the tile's south edge, middle
    return (x - (p.tx1 + TILE // 2), y - ybase, p.tz2 - z)


REDO_CLEAR = 30   # on a redo, air this high over the ground clears the old trees


def protected(p, c):
    """Columns other builders own once a tile is done: the corridor and the pads."""
    return p.race.get(c, 999) < CORRIDOR or c in p.bld or p.bdist.get(c, 99) <= 1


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
    p.extra = {}          # the night-race light and the benches: re-put alone on done tiles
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
                v = fbm(x, z, 11 / S, 41)
                if c in p.pool:
                    bb = "calcite"
                elif c in p.lag:              # the lagoon: soft dark mud, clay at the edges
                    bb = "mud" if bed < lvl - 1 else "clay"
                else:                         # the Red Sea: pale sand, gravel by the wall, reef patches
                    d = p.cd.get(c, 99)
                    bb = "gravel" if d < RIPRAP + 2 else ("sand" if v < 0.25 else
                                                         ("gravel" if v < 0.45 else "clay"))
                    if 12 / S < d < 55 / S and lvl - bed >= 3 and vnoise(x, z, 14 / S, 62) > 0.5:
                        col = CORALS[h32(math.floor(x / 14), math.floor(z / 14), 63) % len(CORALS)]
                        if rnd(x, z, 64) < 0.75:
                            bb = f"{col}_coral_block"
                            if rnd(x, z, 65) < 0.3 and bed + 1 < lvl - 1:
                                plants[x, bed + 1, z] = f"{col}_coral[waterlogged=true]"
                    elif 5 / S < d and lvl - bed >= 2 and vnoise(x, z, 9 / S, 61) > 0.3 and rnd(x, z, 66) < 0.55:
                        plants[x, bed + 1, z] = "seagrass"
                ground[x, bed, z] = bb
                under = "sand" if bb in ("sand", "gravel", "calcite") or bb.endswith("coral_block") else "dirt"
                for y in range(bed - 1, bed - thick, -1):
                    ground[x, y, z] = under if y > bed - 3 else "stone"
                rtop = p.rip.get(c)
                if rtop is not None:
                    for y in range(bed + 1, rtop + 1):
                        ground[x, y, z] = rip_block(x, y, z, rtop)
                    plants.pop((x, bed + 1, z), None)
                    if rtop >= SEA and rnd(x, z, 75) < 0.06:      # a rock speck poking up
                        plants[x, rtop + 1, z] = "andesite_wall"
                for y in range(max(bed, rtop or bed) + 1, lvl + 1):
                    if dammed:
                        ground[x, y, z] = "mud"
                        dams.append([x, y, z])
                    else:
                        ground[x, y, z] = "water"
                clear_from = max(lvl, rtop or lvl) + 1
            else:
                blk = p.surface_block(x, z)
                ground[x, s, z] = blk
                hidden = "stone" if blk in ("gray_concrete", "smooth_stone", "andesite", "light_gray_concrete",
                                            "polished_andesite", "calcite", "polished_granite", "granite",
                                            "terracotta", "blue_terracotta", "green_terracotta") else \
                    ("dirt" if blk in ("grass_block", "moss_block", "rooted_dirt", "coarse_dirt", "mud", "packed_mud")
                     else "sandstone")
                for k in range(1, thick):
                    y = s - k
                    if y > low and c not in p.road and c not in p.bld and p.race.get(c, 999) >= CORRIDOR:
                        ground[x, y, z] = p.face_block(x, y, z, c, low)
                    elif c in p.wall or c in p.quay or c in p.pier:
                        ground[x, y, z] = p.face_block(x, y, z, c, low) if y > low else "stone"
                    else:
                        ground[x, y, z] = hidden if k <= 3 else "stone"
                clear_from = s + 1
                if c in p.lights:
                    ly, lb = p.lights[c]
                    ground[x, ly, z] = lb
                    p.extra[x, ly, z] = lb
                pl = p.plant(x, z, blk)
                if pl:
                    plants[x, s + 1, z] = pl
            ntop = nat[1] if nat else clear_from - 1
            if redo:
                ntop = max(ntop, s + REDO_CLEAR)
            for y in range(clear_from, max(ntop, s) + 1):
                ground.setdefault((x, y, z), "air")
    # trees: global sites, cells kept inside this tile, above the ground, off pads
    for tx, tz, kind, cap in tree_sites(p):
        wood, leaves = tree_for(tx, tz, kind, cap)
        if kind == "hedge" and h32(tx, tz, 97) % 2 == 0 and p.own(tx, tz):
            ground[tx, p.surf[tx, tz], tz] = "shroomlight"     # glowing up through the leaves
            p.extra[tx, p.surf[tx, tz], tz] = "shroomlight"
        base = p.surf[tx, tz] + 1
        for part, out in ((wood, trunks), (leaves, crowns)):
            for (dx, dy, dz), b in part.items():
                x, y, z = tx + dx, base + dy, tz + dz
                c = (x, z)
                if not p.own(x, z) or c in p.bld or p.race.get(c, 999) < CORRIDOR or c not in p.surf:
                    continue
                if redo and protected(p, c):
                    continue
                if y <= p.top(c) or (c in p.water and y <= p.water[c][0]) or (c in p.rip and y <= p.rip[c] + 1):
                    continue
                if ground.get((x, y, z), "air") != "air":
                    continue
                if out is crowns and (x, y, z) in trunks:
                    continue
                out[x, y, z] = b
    for k, b in trunks.items():
        if b == "shroomlight":
            p.extra[k] = b
    for x, z, f in BENCHES:
        c = (x, z)
        if not p.own(x, z) or c not in p.surf or (c not in p.prom and c not in p.lagwalk):
            continue
        if c in p.road or c in p.water or c in p.bld or p.race.get(c, 999) < CORRIDOR:
            continue
        k = (x, p.surf[c] + 1, z)
        if k in trunks or k in crowns or (x, k[1] + 1, z) in trunks:
            continue
        plants[k] = f"dark_oak_stairs[facing={f}]"
        p.extra[k] = plants[k]
    for k in list(plants):
        if k in trunks or k in crowns:
            del plants[k]
        elif ground.get(k, "air") not in ("air", "water"):
            del plants[k]
    for (x, y, z), b in list(plants.items()):     # a tall plant keeps both halves or neither
        if b == "tall_dry_grass":
            continue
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


def lights_tile(i, j):
    """Put only the night-race light and the benches on a tile built before they existed."""
    path = HERE / "lights_done.json"
    done = json.loads(path.read_text()) if path.exists() else []
    if [i, j] in done:
        return
    status(f"Lights tile {i},{j}")
    p = build(i, j)[0]
    if p.extra:
        g = TILES / f"lights_{i}_{j}.grid.json"
        o = write_grid(p, dict(p.extra), f"{NAME} lights {i} {j}", g)
        print(f"lights {i},{j}: {len(p.extra)} cells; " + put_and_check(g, o, f"{NAME}: lights tile {i},{j}"),
              flush=True)
    done.append([i, j])
    path.write_text(json.dumps(done))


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
    lp = HERE / "lights_done.json"
    ld = json.loads(lp.read_text()) if lp.exists() else []
    if [i, j] not in ld:
        lp.write_text(json.dumps(ld + [[i, j]]))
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


PLAN_RGB = {"grass_block": (92, 140, 58), "sandstone": (216, 200, 150), "pink_terracotta": (162, 78, 79),
            "red_terracotta": (143, 61, 47), "tuff": (108, 109, 102), "moss_block": (89, 110, 45),
            "cut_sandstone": (218, 205, 158), "podzol": (90, 64, 38), "rooted_dirt": (130, 94, 66),
            "coarse_dirt": (119, 85, 59), "packed_mud": (142, 106, 79), "terracotta": (152, 94, 67),
            "smooth_sandstone": (216, 203, 155), "mud": (60, 57, 60), "water": (60, 90, 160),
            "gray_concrete": (54, 57, 61), "dirt_path": (148, 122, 65), "sand": (219, 207, 163),
            "gravel": (131, 127, 126), "smooth_stone": (158, 158, 158), "calcite": (223, 224, 220),
            "dirt": (134, 96, 67), "white_terracotta": (209, 178, 161), "brown_terracotta": (77, 51, 35),
            "light_gray_concrete": (125, 125, 115), "andesite": (136, 136, 136), "polished_andesite": (132, 135, 134),
            "polished_granite": (154, 106, 89), "granite": (149, 103, 85), "blue_terracotta": (74, 59, 91),
            "green_terracotta": (76, 83, 42), "stone": (125, 125, 125), "cobbled_deepslate": (77, 77, 80),
            "clay": (160, 166, 179), "tube_coral_block": (49, 87, 207), "brain_coral_block": (207, 91, 159),
            "bubble_coral_block": (165, 26, 162), "fire_coral_block": (163, 35, 46), "horn_coral_block": (216, 199, 66)}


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
    import struct
    import zlib
    raw = b"".join(b"\x00" + bytes(img[r * W_ * 3:(r + 1) * W_ * 3]) for r in range(H_))

    def chunk(t, data):
        return struct.pack(">I", len(data)) + t + data + struct.pack(">I", zlib.crc32(t + data) & 0xffffffff)
    out = Path("out") / f"{SLUG}_ground_plan_{i1}_{j1}_{i2}_{j2}.png"
    out.write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", W_, H_, 8, 2, 0, 0, 0))
                    + chunk(b"IDAT", zlib.compress(raw, 6)) + chunk(b"IEND", b""))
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
        for t in lap + rest:          # tiles built before the lights: light them first
            if t in done_tiles():
                lights_tile(*t)
        since_backup = 0
        for t in lap + rest:
            if n <= 0:
                break
            if t in done_tiles():
                continue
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
