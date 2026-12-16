#!/usr/bin/env python3
"""Miami International Autodrome, the ground: any 128 x 128 tile of the MIA plot, in Pearl's way.

Run from app/ (in the offline window with BRIDGE_OFFLINE=1 and PYTHONPATH set to app/):
    python3 builds/miami/ground/gen.py order            # the tiles, lap first
    python3 builds/miami/ground/gen.py tile I J [--dry]  # one tile: grids, put, compare, done
    python3 builds/miami/ground/gen.py loop [N]          # the next N tiles not done yet
    python3 builds/miami/ground/gen.py plan I J [I2 J2]  # a top-down picture of the planned ground

Purpose: Miami Gardens, flat South Florida land a metre or two over the sea. People cross the
wide car parks and the palm-lined walks to Hard Rock Stadium and to the MIA Marina, tailgate in
the lots, and the Snake Creek Canal closes the north side with the houses beyond it.

References: the aerial photos along the lap (grey lots striped with planted islands, lawns
with palms on the stadium's south side, the dark canal with mown banks, ficus hedges along
the lots' edges) and South Florida landscaping (royal palms in avenues, sabal and coconut
palms, sea grape, ficus, magenta bougainvillea).

The one feature exaggerated: the palms. Every road and walk through the grounds is a royal
palm avenue (one each 10 m, both sides) and every planted island in the car parks holds a
palm. Personal touch: tailgate grills smoking in the lots (a campfire, a barrel as the
cooler), Pearl's lectern railing round the marina's quay; magenta bougainvillea (flowering
azalea, alliums, pink petals) is the one saturated accent, in every garden and the islands.

Focal point: the MIA Marina, the famous fake marina: a deck with water painted on it, on
the lawn between the stadium's south side and the lap's two legs at Turns 6-8 (placed from
the photos: in them, out of race week, it is that lawn). Its painted turquoise is the
brightest value on the site; the lawns brighten toward it. It is painted ground, never
water; the deck, pontoons and yachts are the buildings builder's (marina.json says where).

The real heights: the ground is 1 to 2 m over the sea (y 64 to 65), the canals held at
about 0.5 m (y 63). The scan's stadium hump, the turnpike's ramps, buildings and trees are
noise: the ground is the scan's broad average clamped to 0.8 .. 2.4 m, and flat under the
stadiums.

Passes per tile (each put as soon as written):
  0. the deep ground: stone, deepslate and bedrock under the land never generated;
  1. ground: the smoothed real terrain, the canal and lakes at y 63 with their beds, mown
     banks, lawns, flowerbeds, roads, car parks with their bays and islands, the courts,
     the marina's painted water and quay;
  2. trunks (royal, sabal and coconut palms, ficus, sea grape);
  3. crowns, shrubs, flowers, the grills and the marina's railing.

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

SLUG = "miami"
NAME = "Miami International Autodrome"
HERE = Path(f"builds/{SLUG}/ground")
CIR = Path(f"builds/{SLUG}")
TILES = HERE / "tiles"
F = json.load(open(CIR / "frame.json"))
FRAME = geo.Frame(F["lat0"], F["lon0"], F["scale"], F["x0"], F["z0"], F["y0"], F["base"])
BX1, BZ1, BX2, BZ2 = F["world_box"]
TILE = F["tile"]
BLEND = F["blend"]
SEA = F["sea_y"]                     # y 62
S = F["scale"]                       # metres a block
WATER_Y = round(FRAME.y0 + 0.4 / S)  # the canals' and lakes' water: about half a metre over the sea, y 63
LAND_MIN_M = 0.8                     # the land is at least this many metres up (y 64)
NI = (BX2 - BX1) // TILE + 1
NJ = (BZ2 - BZ1) // TILE + 1
M = 24                               # margin planned round a tile, so tiles agree at their seams
CORRIDOR = 25 / S                    # 25 m either side of any raceway: no trees, no plants
LAKE_CLEAR = 15 / S                  # water keeps this far from the lap's centre line
VERGE = 40 / S                       # mown verge round the lap where the map says nothing
WATERSIDE = 45 / S                   # the lawns this near a canal or lake are its bank
SHELL = 6                            # least thickness of the ground shell
TREE_GRID = max(3, round(5 / S))     # candidate tree and shrub sites every 5 m, jittered
PALMS = 10 / S                       # royal palms along every road and walk in the grounds (the exaggerated feature)
ROW_TREES = 8 / S                    # palms along a mapped tree row: one each 8 m
SCALE_NEAR_BUILDING = 1.0            # a tree within 30 m of a building is at most this x its height
SUN = (0.45, 0.75, 0.48)             # light from the south-east and above (x east, y up, z south)
DEEP_FLOOR = -64                     # the bottom of the world: bedrock
Y_LOW, Y_HIGH = 64, 66               # the area's lowest and highest ground, for the value pass
BAY = 3.0 / S                        # a parking bay's width: a pale line each 3 m along a bay row
MODULE = 18.0 / S                    # a double row of bays (2 x 5.5 m) and its aisle (7 m)
ISLAND_EVERY = 40.0 / S              # a planted island in the median each 40 m along a double row
ISLAND_LEN = 6.0 / S                 # an island's length along the row
MARINA_CLEAR = 15 / S                # the marina's paint keeps this far from the lap's centre line
ROOT = Path(os.getcwd()).parent      # repo root: bridge commands run from there
BY = "pearl-miami"
GROUNDS_ID = 1017340360              # the autodrome's own grounds (sports_centre)
STADIUMS = (171419981, 1368495807, 1368495808)   # Hard Rock, the tennis Grandstand, Butch Buchholz: flat pads
CANAL_SKIP = (160891732, 2149362)    # Snake Creek's centre line: its water polygon is used instead
# the MIA Marina's painted water, [lat, lon] (the lawn on the stadium's south side, from the photos)
MARINA = [(25.956764, -80.240511), (25.956764, -80.238763), (25.956027, -80.238763), (25.956027, -80.240511)]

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
#   p car park   T a pitch (striped lawn)   N a tennis court (blue)   m lawn (grass, parks)
#   F a flowerbed   h a house's yard (residential)   r yards by shops, schools, fuel
#   k the hammock woods (forest)
# where the map says nothing (decided per tile):
#   c the canal's mown banks   v the mown verge by the lap   e the grounds' lawns
#   u the suburbs' lawns and trees outside the grounds   M the marina's painted water
COVER = [  # (test, class); smaller polygons paint over larger ones
    (lambda t: t.get("amenity") == "parking", "p"),
    (lambda t: t.get("leisure") == "pitch" and t.get("sport") == "tennis", "N"),
    (lambda t: t.get("leisure") in ("pitch", "playground", "track"), "T"),
    (lambda t: t.get("landuse") == "flowerbed", "F"),
    (lambda t: t.get("landuse") in ("meadow", "grass", "village_green", "greenery", "recreation_ground")
     or t.get("leisure") in ("grass", "park", "garden", "common") or t.get("natural") in ("grassland",),
     "m"),
    (lambda t: t.get("landuse") == "forest" or t.get("natural") == "wood", "k"),
    (lambda t: t.get("landuse") == "residential", "h"),
    (lambda t: t.get("landuse") in ("industrial", "commercial", "retail")
     or t.get("amenity") in ("school", "university", "fuel", "kindergarten"), "r"),
]
GREEN = {"m", "F", "c", "v", "e", "k", "h", "u", "T"}
PAVED = {"motorway": 14, "trunk": 12, "primary": 12, "secondary": 10, "tertiary": 8, "unclassified": 6,
         "residential": 6, "living_street": 5, "service": 5, "primary_link": 7, "secondary_link": 6,
         "tertiary_link": 6, "trunk_link": 7, "motorway_link": 7, "construction": 6}
AVENUES = ("primary", "secondary", "tertiary", "unclassified")
TRACKS = {"track": 3, "path": 2, "footway": 3, "cycleway": 3, "bridleway": 2, "steps": 3, "pedestrian": 4}
UNPAVED = ("gravel", "fine_gravel", "dirt", "ground", "unpaved", "compacted", "grass", "sand", "earth")


def lot_angle(points):
    """A car park's bay rows run along its longest edge."""
    pts = [W(*q) for q in points]
    best, ang = 0, 0.0
    for a, b in zip(pts, pts[1:] + pts[:1]):
        L = math.dist(a, b)
        if L > best:
            best, ang = L, math.atan2(b[1] - a[1], b[0] - a[0])
    return ang


def load_map() -> dict:
    cache = HERE / "map.pkl"
    if cache.exists():
        return pickle.loads(cache.read_bytes())
    osm = json.load(open(f"out/geo/{SLUG}.osm.json"))["features"]
    polys, buildings, race, roads, lakes, canals, trees, rows, banks = [], [], [], [], [], [], [], [], []
    grounds = None
    for f in osm:
        t, pts = f["tags"], f.get("points") or []
        if f["id"] == GROUNDS_ID and len(pts) > 3:
            e = edges_of(pts)
            grounds = {"edges": e, "bbox": bbox_of(e)}
            continue
        if f["id"] in STADIUMS and len(pts) > 3:     # a stadium's footprint: a flat pad, no planting
            e = edges_of(pts)
            buildings.append({"id": f["id"], "edges": e, "bbox": bbox_of(e), "h": 40 / S})
            continue
        if "building" in t or "building:part" in t:
            if len(pts) > 3 and t.get("building") not in ("roof",):
                e = edges_of(pts)
                bottom, top = geo.height(t)
                buildings.append({"id": f["id"], "edges": e, "bbox": bbox_of(e), "h": top / S})
            continue
        if t.get("natural") == "tree" and f["kind"] == "node" and pts:
            trees.append(W(*pts[0]))
            continue
        if t.get("natural") == "tree_row" and len(pts) > 1:
            rows.append([W(*q) for q in pts])
            continue
        if t.get("natural") == "water" and (f.get("rings") or len(pts) > 3) and t.get("tunnel") in (None, "no"):
            rings = f.get("rings") or [pts]
            e = []
            for ring in rings:
                if len(ring) > 3:
                    e += edges_of(ring)
            lakes.append({"edges": e, "bbox": bbox_of(e), "id": f["id"],
                          "outer": [W(*q) for q in max(rings, key=len)]})
            continue
        if t.get("waterway") in ("canal", "stream", "ditch", "drain", "river") and len(pts) > 1 \
                and f["id"] not in CANAL_SKIP:
            if t.get("tunnel") not in (None, "no") or t.get("layer", "0").startswith("-"):
                continue            # culverts under the track and the roads: the track's builder's
            p = [W(*q) for q in pts]
            L = sum(math.dist(a, b) for a, b in zip(p, p[1:]))
            w = geo.metres(t.get("width")) or \
                (3.0 if t["waterway"] in ("stream", "ditch", "drain") else (12.0 if L > 400 else 6.0))
            canals.append({"pts": p, "w": w / S, "id": f["id"]})
            continue
        if t.get("highway") == "raceway" and len(pts) > 1:
            p = [W(*q) for q in pts]
            race += [(a[0], a[1], b[0], b[1]) for a, b in zip(p, p[1:])]
            continue
        if t.get("highway") in PAVED or t.get("highway") in TRACKS:
            if t.get("bridge") in (None, "no") and t.get("tunnel") in (None, "no") and t.get("area") != "yes" \
                    and t.get("covered") in (None, "no") and len(pts) > 1 and t.get("layer", "0") in ("0", ""):
                hw = t["highway"]
                width = geo.metres(t.get("width"))
                if hw in PAVED:
                    width = min(16.0, max(4.0, width or PAVED[hw]))
                    if hw == "service" and t.get("service") in ("parking_aisle", "driveway"):
                        width = 4.0
                    kind = "t" if t.get("surface") in UNPAVED else "R"
                else:
                    width = TRACKS[hw]
                    kind = "t" if t.get("surface") in UNPAVED or hw in ("track", "path") else "q"
                roads.append({"kind": kind, "w": width / S, "pts": [W(*q) for q in pts],
                              "avenue": hw in AVENUES})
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
                              "ang": lot_angle(rings[0]) if cls == "p" else 0.0})
                break
    polys.sort(key=lambda p: -p["area"])
    me = edges_of(MARINA)
    data = {"polys": polys, "buildings": buildings, "race": race, "roads": roads, "lakes": lakes,
            "canals": canals, "trees": trees, "rows": rows, "banks": banks, "grounds": grounds,
            "marina": {"edges": me, "bbox": bbox_of(me)}}
    cache.write_bytes(pickle.dumps(data))
    return data


MAP = load_map()
TERRAIN = json.load(open(f"out/geo/{SLUG}.terrain.json"))
_mb = MAP["marina"]["bbox"]
FOCAL = ((_mb[0] + _mb[2]) / 2, (_mb[1] + _mb[3]) / 2)
_CB = 64


def _near_segs(segs, key, reach, store):
    if key not in store:
        x1, z1 = key[0] * _CB - reach, key[1] * _CB - reach
        x2, z2 = x1 + _CB + 2 * reach, z1 + _CB + 2 * reach
        store[key] = [s for s in segs if not (max(s[0], s[2]) < x1 or min(s[0], s[2]) > x2
                                              or max(s[1], s[3]) < z1 or min(s[1], s[3]) > z2)]
    return store[key]


_GB: dict = {}
_GD: dict = {}


def in_grounds(x: int, z: int) -> bool:
    """Inside the circuit's own fence (the sports centre's outline)."""
    g = MAP["grounds"]
    if not g:
        return True
    key = (x // _CB, z // _CB)
    if key not in _GD:
        _GD[key] = {}
    d = _GD[key]
    if (x, z) not in d:
        d[x, z] = pip(g["edges"], x + 0.5, z + 0.5)
    return d[x, z]


def raw_m(x: float, z: float) -> float:
    lon = FRAME.lon0 + (x + 0.5 - FRAME.x0) * FRAME.scale / FRAME.east
    lat = FRAME.lat0 + (FRAME.z0 - (z + 0.5)) * FRAME.scale / geo.M_PER_DEG
    return geo.ground_at(TERRAIN, lat, lon)


_SM: dict = {}


def smooth_m(x: float, z: float) -> float:
    """The scan over flat Miami Gardens is metres of noise (the stadium, ramps, buildings,
    trees, canal beds): the ground is its broad average, sampled on a 24 m lattice, each
    lattice value the mean of a 96 m window of the scan clamped to 0.8..2.4 m, blended
    bilinearly between lattice points."""
    G = 24 / S
    gx, gz = math.floor(x / G), math.floor(z / G)
    tx, tz = x / G - gx, z / G - gz

    def node(a, b):
        if (a, b) not in _SM:
            vals = [min(2.4, max(0.8, raw_m(a * G + dx * 12 / S, b * G + dz * 12 / S)))
                    for dx in range(-4, 5) for dz in range(-4, 5)]
            _SM[a, b] = sum(vals) / len(vals)
        return _SM[a, b]
    top = node(gx, gz) * (1 - tx) + node(gx + 1, gz) * tx
    bot = node(gx, gz + 1) * (1 - tx) + node(gx + 1, gz + 1) * tx
    return top * (1 - tz) + bot * tz


def real_y(x: float, z: float) -> float:
    return FRAME.y0 + (max(LAND_MIN_M, smooth_m(x, z)) - FRAME.base) / FRAME.vscale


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

N4 = ((1, 0), (-1, 0), (0, 1), (0, -1))


def pip(edges, x, z):
    """Is the point inside the polygon (even-odd)?"""
    inside = False
    for ax, az, bx, bz in edges:
        if (az > z) != (bz > z) and x < ax + (z - az) * (bx - ax) / (bz - az):
            inside = not inside
    return inside


def stamp_line(pts, rad, x1, z1, x2, z2):
    """{cell: distance to the line} for cells within rad of a polyline, in the box."""
    out = {}
    ir = math.ceil(rad)
    for cx, cz in polyline_cells(pts):
        if not (x1 - ir <= cx <= x2 + ir and z1 - ir <= cz <= z2 + ir):
            continue
        for dx in range(-ir, ir + 1):
            for dz in range(-ir, ir + 1):
                d = math.hypot(dx, dz)
                if d > rad - 0.25 and not (dx == 0 and dz == 0):
                    continue
                c = (cx + dx, cz + dz)
                if x1 <= c[0] <= x2 and z1 <= c[1] <= z2 and d < out.get(c, 999):
                    out[c] = d
    return out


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
        cover, self.lot = {}, {}
        for p in MAP["polys"]:
            if hits(p["bbox"]):
                for c in scan_fill(p["edges"], x1, z1, x2, z2):
                    cover[c] = p["cls"]
                    if p["cls"] == "p":
                        self.lot[c] = p["ang"]
                    else:
                        self.lot.pop(c, None)
        self.grounds = {c for c in cells if in_grounds(*c)}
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
            pad = max(WATER_Y + 1, math.floor(min(target(x, z) for x, z in full) + 0.5))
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
        # the canals, streams and lakes: water at y 65
        wat, self.lake = set(), set()
        for lk in MAP["lakes"]:
            if hits(lk["bbox"], 2):
                for c in scan_fill(lk["edges"], x1, z1, x2, z2):
                    wat.add(c)
                    self.lake.add(c)
        for cn in MAP["canals"]:
            xs = [q[0] for q in cn["pts"]]
            zs = [q[1] for q in cn["pts"]]
            if max(xs) < x1 - 20 or min(xs) > x2 + 20 or max(zs) < z1 - 20 or min(zs) > z2 + 20:
                continue
            wat.update(stamp_line(cn["pts"], cn["w"] / 2, x1, z1, x2, z2))
        wat = {c for c in wat if c not in self.bld and self.race.get(c, 999) >= LAKE_CLEAR and in_box(*c)
               and min(c[0] - BX1, BX2 - c[0], c[1] - BZ1, BZ2 - c[1]) >= 2}
        self.lake &= wat
        self.bdist = bfs_dist(self.reg, list(self.bld), 30)
        self.wd = bfs_dist(self.reg, list(wat), int(WATERSIDE) + 1)   # 0 in the water
        # where the map says nothing
        for c in cells:
            if c in cover:
                continue
            if c in self.grounds:
                if self.bdist.get(c, 99) < 8:
                    cover[c] = "r"
                elif self.race.get(c, 999) < VERGE:
                    cover[c] = "v"
                elif self.wd.get(c, 99) <= WATERSIDE:
                    cover[c] = "c"
                else:
                    cover[c] = "e"
            elif self.wd.get(c, 99) <= WATERSIDE * 0.6:
                cover[c] = "c"
            elif self.bdist.get(c, 99) < 4:
                cover[c] = "r"
            else:
                cover[c] = "u"
        # the MIA Marina: painted water on the lawn (worked out once for the whole site)
        self.marina = {c for c in MARINA_CELLS if x1 <= c[0] <= x2 and z1 <= c[1] <= z2}
        for c in self.marina:
            cover[c] = "M"
            self.lot.pop(c, None)
        self.mdepth = MARINA_DEPTH
        self.cover = cover
        # ground height: the smoothed terrain, eased at the edge; pads and roads level
        h = {c: target(*c) for c in cells}
        fixed = dict(self.bld)
        self.road = {}
        for r in MAP["roads"]:
            pts = r["pts"]
            xs = [q[0] for q in pts]
            zs = [q[1] for q in pts]
            if max(xs) < x1 - 10 or min(xs) > x2 + 10 or max(zs) < z1 - 10 or min(zs) > z2 + 10:
                continue
            best = {}
            for c, d in stamp_line(pts, r["w"] / 2, x1, z1, x2, z2).items():
                if c in self.bld or self.race.get(c, 999) < CORRIDOR:
                    continue
                best[c] = (d, math.floor(target(*c) + 0.5), r["kind"])
            for c, (d, cy, kind) in best.items():
                old = self.road.get(c)
                if old is None or "Rqt".index(kind) < "Rqt".index(old[1]):
                    self.road[c] = (max(WATER_Y + 1, cy), kind)
        for c in list(self.road):
            if c in wat and self.road[c][1] != "R":
                del self.road[c]             # walks along a canal stay on its bank
            elif c in wat:
                wat.discard(c)               # a road crosses on a causeway (the culvert is under it)
                self.lake.discard(c)
        for c, (cy, kind) in self.road.items():
            if c not in fixed:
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
        self.rdist = bfs_dist(self.reg, list(self.road), 6)
        # the kind of each bank: riprap by the roads, the lots, the shops and the grounds'
        # buildings; elsewhere the mown bank runs down to a muddy water line
        self.shore = {}
        for c in cells:
            wd = self.wd.get(c, 99)
            if wd == 0 or wd > 6:
                continue
            cov = cover.get(c)
            if cov in ("r", "p") or self.rdist.get(c, 99) <= 3 or self.bdist.get(c, 99) < 12:
                self.shore[c] = "stone"
            else:
                self.shore[c] = "reed"
        surf = {}
        self.fk = {}
        self.marina_y = MARINA_Y
        for c, v in h.items():
            if c in fixed:
                surf[c] = fixed[c]
                continue
            if c in self.marina:          # the marina is one flat floor
                y = self.marina_y
            else:
                y = math.floor(v + 0.5)
            if c in lo:
                y = min(max(y, lo[c]), hi[c]) if lo[c] <= hi[c] else lo[c]
            elif self.shore.get(c) == "reed":           # the reed shelf, then the bank rising
                sw = 1 + (vnoise(c[0], c[1], 13 / S, 31) > -0.1) + (vnoise(c[0], c[1], 13 / S, 31) > 0.4)
                wd = self.wd[c]
                if wd <= sw:
                    y = WATER_Y
                elif wd <= sw + 2:
                    y = min(y, WATER_Y + wd - sw)
            surf[c] = y
        self.surf = surf
        # water: the canal and the lakes
        self.water, self.wkind = {}, {}
        idist = bfs_dist(self.reg, [c for c in wat if any((c[0] + a, c[1] + b) not in wat for a, b in N4)], 10)
        for c in wat:
            q = idist.get(c, 10)
            if c in self.lake:
                bed = WATER_Y - 1 - min(4, q // 3)
            else:
                bed = WATER_Y - 1 - min(2, q // 2)
            bed = min(bed, math.floor(WATER_Y - 1 + 0.6 * vnoise(c[0], c[1], 5, 41)))
            self.water[c] = (WATER_Y, bed)
            self.wkind[c] = "lake" if c in self.lake else "canal"
        for c in self.water:
            surf.setdefault(c, self.water[c][0])
        # water must sit below every dry neighbour, and never above a neighbouring water
        changed = True
        while changed:
            changed = False
            for c in list(self.water):
                lvl = self.water[c][0]
                for n in ((c[0] + a, c[1] + b) for a, b in N4):
                    if n not in surf:
                        continue
                    if (n in self.water and self.water[n][0] < lvl) or (n not in self.water and surf[n] < lvl):
                        del self.water[c]
                        self.wkind.pop(c, None)
                        surf[c] = max(surf.get(c, lvl), lvl)
                        changed = True
                        break
        self.lake &= set(self.water)
        # the stone embankments: land touching the canals and lakes on a stone shore
        self.quay = set()
        for c in cells:
            if c in self.water or c not in surf:
                continue
            if any(self.wkind.get((c[0] + a, c[1] + b)) in ("canal", "lake") for a, b in N4):
                if self.shore.get(c) == "stone" or c in lo or c in fixed:
                    self.quay.add(c)
        self.gedge = bfs_dist(self.reg, [c for c in cells if self.cover.get(c) not in GREEN], 3)
        self.pdist = bfs_dist(self.reg, [c for c in self.road] + [c for c in cells if self.cover.get(c) == "p"]
                              + list(self.quay), 2)
        self.wd2 = bfs_dist(self.reg, [c for c in self.water if self.wkind.get(c) in ("canal", "lake", "fish")], 3)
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

    # -- value: quiet on the suburbs, brighter and lusher toward the marina ----------------

    def focal(self, x, z):
        return max(0.0, 1 - math.dist((x, z), FOCAL) * S / 520)

    # -- what the surface is made of ----------------------------------------------------

    def lawn(self, x, z, stripes=False):
        """St Augustine lawn: grass with a second, deeper shade in soft drifts (Pearl's mix),
        the drifts thinning toward the marina so the lawns brighten there; mown stripes on
        the verges and pitches."""
        n = rnd(x, z, 33)
        sh = fbm(x, z, 11 / S, 4) - 0.5 * self.focal(x, z)
        if stripes:                              # clean mown bands, broken only now and then
            band = math.floor((x - z * 0.35) / (5 / S)) % 2 == 0
            return "moss_block" if band and sh > -0.45 else "grass_block"
        if sh > 0.42 and n < 0.65:
            return "moss_block"
        return "grass_block"

    def paving(self, x, z):
        """Pale concrete walks, graded by soft patches (Florida's paving is light)."""
        n = rnd(x, z, 34)
        v = vnoise(x, z, 7 / S, 35)
        if v > 0.45:
            return "smooth_stone" if n < 0.8 else "light_gray_concrete"
        return "white_concrete" if n < 0.15 else "smooth_stone"

    def lot_uv(self, x, z):
        a = self.lot[x, z]
        ca, sa = math.cos(a), math.sin(a)
        xc, zc = x + 0.5, z + 0.5
        return xc * ca + zc * sa, -xc * sa + zc * ca

    def lot_cell(self, x, z):
        """('bay', 'line', 'aisle', 'island', 'kerb') of a car park cell: double rows of bays
        back to back along the lot's longest edge, a 7 m aisle between, a planted island
        in the median each 40 m."""
        u, v = self.lot_uv(x, z)
        m = v % MODULE
        if m >= 11 / S:
            return "aisle"
        du = (u % ISLAND_EVERY)
        if abs(m - 5.5 / S) <= 1.5 / S and du < ISLAND_LEN:
            if abs(m - 5.5 / S) <= 0.8 / S and 1 <= du < ISLAND_LEN - 1:
                return "island"
            return "kerb"
        if (u % BAY) < 1.0 and abs(m - 5.5 / S) > 0.6 / S:
            return "line"
        return "bay"

    def asphalt(self, x, z):
        """Grey asphalt, a little patched: darker where fresh, lighter where worn."""
        v = vnoise(x, z, 23 / S, 37)
        n = rnd(x, z, 38)
        if v > 0.5 and n < 0.6:
            return "gray_concrete_powder"
        return "gray_concrete" if n < 0.985 else "cyan_terracotta"

    def marina_paint(self, x, z):
        """The painted water: pale turquoise at the edges, deeper toward the middle, with a
        few painted ripples; a pale quay round it."""
        d = self.mdepth.get((x, z), 12)
        if d == 0:
            return "smooth_quartz"
        if d == 1:
            return "white_concrete"
        w = math.sin((x * 0.55 + z * 0.9) / 2.2 + 2.5 * vnoise(x, z, 9, 71))
        if w > 0.965 and d >= 3:
            return "white_concrete"          # a painted highlight
        k = d + 2.2 * vnoise(x, z, 8, 72)
        if k < 3.5:
            return "light_blue_concrete"
        if k < 6.5:
            return "cyan_concrete" if rnd(x, z, 73) < 0.25 else "light_blue_concrete"
        return "cyan_concrete"

    def surface_block(self, x, z):
        c = (x, z)
        n = rnd(x, z, 31)
        if c in self.marina:
            return self.marina_paint(x, z)
        if c in self.quay:
            return "andesite" if n < 0.7 else "polished_andesite"     # riprap's cap
        if c in self.road:
            kind = self.road[c][1]
            if kind == "R":
                return self.asphalt(x, z)
            if kind == "q":
                return self.paving(x, z)
            return "dirt_path" if n < 0.7 else "coarse_dirt"
        if c in self.bld:
            return "smooth_stone"
        cov = self.cover.get(c, "e")
        sh = self.shore.get(c)
        if sh == "reed" and self.surf[c] <= WATER_Y + 1 and cov not in ("p", "r"):
            v = vnoise(x, z, 4, 59) + 0.4 * (self.surf[c] - WATER_Y)
            return "mud" if v < -0.25 else ("grass_block" if v > 0.15 else "packed_mud" if n < 0.3 else "mud")
        n2 = fbm(x, z, 9 / S, 4)
        if cov == "p":
            if c not in self.lot:
                return self.asphalt(x, z)
            k = self.lot_cell(x, z)
            if k == "line":
                return "light_gray_concrete"
            if k == "kerb":
                return "smooth_stone"
            if k == "island":
                return "grass_block" if n2 < 0.35 else "moss_block"
            return self.asphalt(x, z)
        if cov == "N":                               # the Miami Open's blue hard courts
            edge = any(self.cover.get((x + a, z + b)) != "N" for a, b in N4)
            return "cyan_terracotta" if edge else "blue_terracotta"
        if cov in ("v", "T"):
            return self.lawn(x, z, stripes=True)
        if cov == "F":                               # a flowerbed: mulch under the flowers
            return "grass_block" if n2 < 0.2 else ("rooted_dirt" if n < 0.6 else "coarse_dirt")
        if cov == "k":                               # the hammock: leaf litter under the woods
            return "podzol" if vnoise(x, z, 30 / S, 301) > 0.1 and n2 > -0.1 else self.lawn(x, z)
        if cov == "r":                               # forecourts and yards: paving, lawn
            k = vnoise(x + 14 * vnoise(x, z, 33, 91), z, 45 / S, 93)
            return self.paving(x, z) if k < 0.05 else self.lawn(x, z)
        if cov == "h":                               # a house's yard: lawn, a driveway now and then
            k = vnoise(x, z, 19 / S, 95)
            return self.paving(x, z) if k > 0.62 else self.lawn(x, z)
        return self.lawn(x, z)                       # c, e, m, u

    def face_block(self, x, y, z, c, low):
        """An exposed side. The riprap: grey stone, mossy at the water line; the lawns on
        rooted earth; else dirt."""
        if c in self.quay:
            if y > WATER_Y:
                return "andesite" if rnd(x, y, z, 81) < 0.6 else "cobblestone"
            if y >= WATER_Y - 1:
                return "mossy_cobblestone" if rnd(x, y, z, 82) < 0.7 else "tuff"
            return "tuff" if rnd(x, y, z, 83) < 0.5 else "mossy_cobblestone"
        top = self.surf[c]
        if self.cover.get(c) in GREEN or self.shore.get(c) == "reed":
            return "rooted_dirt" if top - y <= 1 else ("dirt" if rnd(x, y, z, 67) < 0.7 else "mud")
        return "dirt" if rnd(x, y, z, 66) < 0.7 else "coarse_dirt"

    def plant(self, x, z, surface):
        """What stands on a dry cell: grass, ferns, flowers. A list of blocks from the
        surface up (tall plants have two)."""
        c = (x, z)
        if c in self.bld or c in self.road or c in self.water or c in self.quay or c in self.marina or \
                self.race.get(c, 999) < CORRIDOR + 1 or self.bdist.get(c, 99) <= 1:
            return None
        cov = self.cover.get(c, "e")
        r = rnd(x, z, 21)
        if self.shore.get(c) == "reed" and surface in ("grass_block", "mud", "packed_mud"):
            wet = any(self.wkind.get((x + a, z + b)) in ("canal", "lake") for a, b in N4)
            if wet and surface == "grass_block" and vnoise(x, z, 17 / S, 71) > 0.3 and r < 0.5:
                return ["sugar_cane"] * (2 + h32(x, z, 72) % 2)
            if self.wd.get(c, 99) <= 3 and r < 0.25 and surface == "grass_block":
                return ["tall_grass[half=lower]", "tall_grass[half=upper]"] if r < 0.12 else ["fern"]
            return None
        if surface not in ("grass_block", "moss_block", "rooted_dirt", "podzol", "coarse_dirt"):
            return None
        if cov == "p":                               # an island: a few flowers under its palm
            if r < 0.25:
                return [("allium", "pink_tulip", "fern")[h32(x, z, 27) % 3]]
            return None
        if cov == "F":                               # flowerbeds: drifts of one flower each, magenta led
            if r < 0.55:
                pick = h32(math.floor(x / 5), math.floor(z / 5), 24) % 6
                if pick == 0:
                    return ["lilac[half=lower]", "lilac[half=upper]"]
                if pick == 1:
                    f = "north east south west".split()[h32(x, z, 3) % 4]
                    return [f"pink_petals[facing={f},flower_amount={1 + h32(x, z, 6) % 4}]"]
                return [("allium", "pink_tulip", "orange_tulip", "fern")[pick - 2]]
            return None
        if surface in ("rooted_dirt", "podzol", "coarse_dirt"):
            return ["fern"] if r < 0.1 else None
        if cov in ("c", "m", "e", "r", "h") and self.pdist.get(c, 9) <= 2 and vnoise(x, z, 13 / S, 23) > 0.5 \
                and r < 0.35:
            f = "north east south west".split()[h32(x, z, 3) % 4]      # magenta by the walks
            return [f"pink_petals[facing={f},flower_amount={1 + h32(x, z, 6) % 4}]"] \
                if h32(math.floor(x / 7), math.floor(z / 7), 25) % 3 else ["allium"]
        if cov == "k" and r < 0.1:
            return ["fern"] if r < 0.07 else ["large_fern[half=lower]", "large_fern[half=upper]"]
        if cov in ("v", "T"):
            return None                              # mown: nothing standing
        if surface == "grass_block" and r < (0.03 if cov in ("e", "u", "c") else 0.015):
            return ["short_grass"]
        return None


# -- trees: trunks sculpted first, crowns last ------------------------------------------

def pearl_leaves(cells, cx, cy, cz, bands, R, core=0.45):
    """Leaves from an {offset: e} cloud, Pearl's leaf gradient: the band by height within the
    crown (dark low, bright high, the band edges moved a block by noise), one band darker on
    the side away from the sun; the hidden core left out."""
    if not cells:
        return {}
    sx, sy, sz = SUN
    ys = [k[1] for k, e in cells.items() if e >= core] or [cy]
    y0, y1 = min(ys), max(ys)
    out = {}
    for (dx, dy, dz), e in cells.items():
        if e < core:
            continue
        ox, oy, oz = dx - cx, dy - cy, dz - cz
        n = math.sqrt(ox * ox + oy * oy + oz * oz) or 1
        k = (ox * sx + oy * sy + oz * sz) / n
        f = (dy - y0) / max(1, y1 - y0) + 0.18 * (R.random() - 0.5)
        i = 0 if f < 0.34 else (1 if f < 0.7 else 2)
        if k < -0.3:
            i = max(0, i - 1)
        out[dx, dy, dz] = f"{bands[i]}[persistent=true]"
    return out


def airy(leaves, R, keep=0.4):
    """A leaf that would touch two others face to face is mostly dropped, so light gets
    through the canopy and it reads as leaves, not a blob."""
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



def palm(seed, H, kind="royal"):
    """A palm, Pearl's leaf gradient on its fronds (spruce where they droop, jungle at the
    crown, bright azalea on top).
    royal: a tall, straight, pale grey trunk swelling a little at the foot, a green
           crownshaft under a crown of long arching fronds;
    sabal: Florida's cabbage palm, a rough brown trunk with old frond boots, a round fan crown;
    coconut: a slender trunk curving out, drooping fronds, a cluster of coconuts."""
    R = random.Random(seed)
    wood, leaves = {}, {}
    a = R.uniform(0, 2 * math.pi)
    amt = {"royal": R.uniform(0.0, 0.03), "sabal": R.uniform(0.0, 0.08), "coconut": R.uniform(0.18, 0.3)}[kind]
    lx, lz = math.cos(a) * amt, math.sin(a) * amt
    shaft = 2 if kind == "royal" else 0
    for y in range(0, H):
        bend = (y / max(1, H)) ** 1.6 * H      # the lean grows toward the top: a curve
        p = (round(lx * bend), y, round(lz * bend))
        if kind == "royal":
            wood[p] = "moss_block" if y >= H - shaft else ("pale_oak_log" if y > 0 else "pale_oak_wood")
        elif kind == "sabal":
            wood[p] = "jungle_log" if (y + seed) % 3 else "stripped_jungle_log"
        else:
            wood[p] = "stripped_jungle_log" if y < H - 1 else "jungle_wood"
    tx, ty, tz = round(lx * H), H - 1, round(lz * H)
    if kind == "royal":                      # the swollen foot
        for dx, dz in N4:
            if R.random() < 0.5:
                wood.setdefault((dx, 0, dz), "pale_oak_wood")
    if kind == "sabal":                      # the boots of old fronds
        for y in range(1, H - 1, 2):
            dx, dz = N4[(y + seed) % 4]
            bx, bz = round(lx * (y / H) ** 1.6 * H), round(lz * (y / H) ** 1.6 * H)
            if R.random() < 0.5:
                wood.setdefault((bx + dx, y, bz + dz), f"jungle_trapdoor[facing={_cardinal(-dx, -dz)},half=top,open=true]")
    if kind == "coconut" and wood.get((tx, ty - 1, tz)) == "stripped_jungle_log":   # the nuts
        for dx, dz in N4:
            if R.random() < 0.45:
                wood.setdefault((tx + dx, ty - 1, tz + dz), "cocoa[age=2,facing=" + _cardinal(-dx, -dz) + "]")
    nf = {"royal": R.randrange(9, 12), "sabal": R.randrange(10, 14), "coconut": R.randrange(8, 11)}[kind]
    L = {"royal": max(3.5, min(5.5, H * 0.33)), "sabal": R.uniform(2.2, 3.0),
         "coconut": max(3.0, min(5.0, H * 0.42))}[kind]
    off = R.uniform(0, 2 * math.pi)
    sx, sy, sz = SUN
    for k in range(nf):
        b = off + 2 * math.pi * k / nf + R.uniform(-0.25, 0.25)
        if kind == "sabal":
            up = R.uniform(0.3, 0.9)
        elif kind == "coconut":
            up = R.uniform(0.0, 0.4)
        else:
            up = R.uniform(0.35, 1.0) if k % 3 else R.uniform(0.1, 0.4)
        length = L * R.uniform(0.8, 1.15)
        steps = int(length * 2) + 1
        for s_ in range(1, steps + 1):
            t = s_ / steps
            d = length * t
            droop = 1.25 if kind != "coconut" else 0.9
            yy = ty + 0.6 + up * d * 1.2 - (d * d) / (length * droop)
            p = (round(tx + math.cos(b) * d), round(yy), round(tz + math.sin(b) * d))
            if p in wood:
                continue
            sunlit = (math.cos(b) * sx + math.sin(b) * sz) > -0.1
            if p[1] < ty:
                blk = "spruce_leaves"
            elif p[1] > ty + 1:
                blk = "azalea_leaves" if sunlit else "jungle_leaves"
            else:
                blk = "jungle_leaves" if sunlit else "spruce_leaves"
            leaves[p] = blk + "[persistent=true]"
            if kind == "sabal" and t > 0.5:      # the fan: a frond is broad
                q = (p[0] + (1 if abs(math.sin(b)) > 0.7 else 0), p[1], p[2] + (1 if abs(math.cos(b)) > 0.7 else 0))
                if q not in wood:
                    leaves.setdefault(q, blk + "[persistent=true]")
    leaves[tx, ty + 1, tz] = "azalea_leaves[persistent=true]"
    return wood, leaves


def ficus(seed, H):
    """A ficus (banyan-like): a thick pale trunk with a few aerial roots, low heavy limbs, a
    broad dense dome, dark below and bright on top."""
    R = random.Random(seed)
    wood = {}
    fork = max(2, int(H * R.uniform(0.3, 0.4)))
    for y in range(0, fork + 1):
        wood[0, y, 0] = "pale_oak_wood" if y < 2 else "pale_oak_log"
    for dx, dz in N4:
        if R.random() < 0.6:
            wood[dx, 0, dz] = "pale_oak_wood"
    rx = min(6.0, max(3.0, H * R.uniform(0.6, 0.75)))
    ry = rx * R.uniform(0.5, 0.62)
    cy = fork + ry * 0.95
    blobs = [(0, cy, 0, rx * 0.85, ry)]
    for k in range(R.randrange(3, 6)):
        b = R.uniform(0, 2 * math.pi)
        d = rx * R.uniform(0.4, 0.7)
        bx, bz = math.cos(b) * d, math.sin(b) * d
        by = cy + R.uniform(-ry * 0.3, ry * 0.25)
        end = (round(bx * 0.8), round(by - ry * 0.4), round(bz * 0.8))
        limb(wood, (0, fork, 0), end, "pale_oak_log")
        if R.random() < 0.5:                     # an aerial root dropping from the limb
            for y in range(end[1] - 1, 0, -1):
                wood.setdefault((end[0], y, end[2]), "pale_oak_fence")
        blobs.append((bx, by, bz, rx * R.uniform(0.45, 0.6), ry * R.uniform(0.75, 0.95)))
    leaves = pearl_leaves(blob_cloud(blobs, R, 0.3), 0, cy, 0,
                          ("dark_oak_leaves", "jungle_leaves", "oak_leaves"), R, core=0.3)
    leaves = airy(leaves, R, 0.6)
    for k in list(leaves):
        if k in wood:
            del leaves[k]
    return wood, leaves


def seagrape(seed, H):
    """Sea grape: several crooked stems from the ground and a low, wide, round-leaved crown,
    glossy dark below, bright above."""
    R = random.Random(seed)
    wood = {}
    tops = []
    for _ in range(R.randrange(2, 4)):
        a = R.uniform(0, 2 * math.pi)
        dx, dz = math.cos(a), math.sin(a)
        h = max(2, H - R.randrange(0, 2))
        for y in range(h):
            wood[round(dx * y * 0.35), y, round(dz * y * 0.35)] = "mangrove_log"
        tops.append((dx * h * 0.35, h, dz * h * 0.35))
    blobs = [(x, y + 0.5, z, R.uniform(1.8, 2.6), R.uniform(1.2, 1.6)) for x, y, z in tops]
    leaves = pearl_leaves(blob_cloud(blobs, R, 0.35), 0, H, 0,
                          ("jungle_leaves", "oak_leaves", "azalea_leaves"), R, core=0.2)
    leaves = airy(leaves, R, 0.65)
    for k in list(leaves):
        if k in wood or k[1] < 1:
            del leaves[k]
    return wood, leaves


def shrub(seed, size, garden=False):
    """Magenta bougainvillea (the accent) in the gardens and the islands; clipped ficus and
    sea grape elsewhere."""
    R = random.Random(seed)
    if garden:
        dark, light = ("azalea_leaves", "flowering_azalea_leaves") if R.random() < 0.7 else \
            ("jungle_leaves", "oak_leaves")
    else:
        dark, light = ("dark_oak_leaves", "jungle_leaves")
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


HEIGHTS = {"royal": (14, 19), "sabal": (7, 11), "coconut": (8, 12), "ficus": (8, 12), "seagrape": (3, 5)}
RADIUS = {"royal": 4, "sabal": 3, "coconut": 4, "ficus": 6, "seagrape": 3, "shrub": 2, "hedge": 2}


def tree_for(x, z, kind, cap, lean=(0, 0)):
    seed = h32(x, z, 99)
    R = random.Random(seed)
    if kind in ("shrub", "hedge"):
        return shrub(seed, R.uniform(0.2, 1.0), garden=(kind == "hedge"))
    lo, hi = HEIGHTS[kind]
    H = max(2, round(R.randrange(lo, hi + 1) / S))
    if cap:
        H = max(4, min(H, cap))
    if kind in ("royal", "sabal", "coconut"):
        return palm(seed, H, kind)
    if kind == "ficus":
        return ficus(seed, H)
    return seagrape(seed, H)


def _walk(line, step, fn, start=None):
    """Call fn(x, z, nx, nz) every `step` along a polyline (n: the left normal)."""
    acc = -step / 2 if start is None else start
    for (ax, az), (bx, bz) in zip(line, line[1:]):
        L = math.dist((ax, az), (bx, bz))
        if L == 0:
            continue
        nx, nz = (bz - az) / L, -(bx - ax) / L
        t = step - acc
        while t <= L:
            fn(ax + (bx - ax) * t / L, az + (bz - az) * t / L, nx, nz)
            t += step
        acc = (acc + L) % step


def _cardinal(nx, nz):
    if abs(nx) > abs(nz):
        return "east" if nx > 0 else "west"
    return "south" if nz > 0 else "north"


def _islands():
    """The car parks' planted islands: (x, z) of each island's middle, on the same lattice
    lot_cell uses, inside its lot."""
    out = []
    for p in MAP["polys"]:
        if p["cls"] != "p":
            continue
        a = p["ang"]
        ca, sa = math.cos(a), math.sin(a)
        bx1, bz1, bx2, bz2 = p["bbox"]
        cs = [(bx1, bz1), (bx2, bz1), (bx1, bz2), (bx2, bz2)]
        us = [x * ca + z * sa for x, z in cs]
        vs = [-x * sa + z * ca for x, z in cs]
        for ku in range(math.floor(min(us) / ISLAND_EVERY), math.ceil(max(us) / ISLAND_EVERY) + 1):
            for kv in range(math.floor(min(vs) / MODULE), math.ceil(max(vs) / MODULE) + 1):
                u, v = ku * ISLAND_EVERY + ISLAND_LEN / 2, kv * MODULE + 5.5 / S
                x, z = u * ca - v * sa, u * sa + v * ca
                if pip(p["edges"], x, z):
                    out.append((math.floor(x), math.floor(z), a))
    return out


def _rows():
    """The set rows: royal palm avenues along the roads and walks in the grounds and the
    main roads, both sides, one each 10 m (the exaggerated feature); the mapped trees and
    tree rows; a palm on each car park island. (x, z, kind, 'row', lean)."""
    out = []
    for x, z in MAP["trees"]:
        k = ("royal", "sabal", "coconut", "sabal", "ficus")[h32(math.floor(x), math.floor(z), 5) % 5]
        out.append((math.floor(x), math.floor(z), k, "row", (0, 0)))
    for line in MAP["rows"]:
        _walk(line, ROW_TREES, lambda x, z, nx, nz: out.append((math.floor(x), math.floor(z), "royal", "row", (0, 0))))
    for r in MAP["roads"]:
        mid = r["pts"][len(r["pts"]) // 2]
        inside = in_grounds(math.floor(mid[0]), math.floor(mid[1]))
        if not (r.get("avenue") or (inside and r["kind"] in ("q", "R") and r["w"] >= 3 / S)):
            continue
        off = r["w"] / 2 + 2.0 / S

        def kerb(x, z, nx, nz):
            for sgn in (1, -1):
                out.append((math.floor(x + sgn * nx * off), math.floor(z + sgn * nz * off), "royal", "row", (0, 0)))
        _walk(r["pts"], PALMS, kerb)
    for x, z, a in ISLANDS:
        k = ("royal", "sabal", "royal", "coconut")[h32(x, z, 7) % 4]
        out.append((x, z, k, "isle", (0, 0)))
    return out


ISLANDS = _islands()


def _marina():
    """The MIA Marina's cells, once for the whole site so tiles agree: the lawn inside the
    marked box, 15 m clear of every raceway and 3 m clear of the buildings, its largest
    piece, smoothed (eroded then grown back by 3) and set 2 m in from the lawn's edge.
    Returns (cells, depth from the edge, floor y)."""
    mk = MAP["marina"]
    bx1, bz1, bx2, bz2 = [math.floor(v) for v in mk["bbox"]]
    cells = set(scan_fill(mk["edges"], bx1 - 1, bz1 - 1, bx2 + 1, bz2 + 1))
    segs = [s_ for s_ in MAP["race"] if min(s_[0], s_[2]) < bx2 + 40 and max(s_[0], s_[2]) > bx1 - 40
            and min(s_[1], s_[3]) < bz2 + 40 and max(s_[1], s_[3]) > bz1 - 40]
    blds = [b for b in MAP["buildings"] if not (b["bbox"][2] < bx1 - 5 or b["bbox"][0] > bx2 + 5
                                                or b["bbox"][3] < bz1 - 5 or b["bbox"][1] > bz2 + 5)]
    near_b = set()
    for b in blds:
        for c in scan_fill(b["edges"], bx1 - 5, bz1 - 5, bx2 + 5, bz2 + 5):
            for dx in range(-3, 4):
                for dz in range(-3, 4):
                    near_b.add((c[0] + dx, c[1] + dz))
    ok = {c for c in cells if c not in near_b
          and min((seg_dist(c[0] + 0.5, c[1] + 0.5, *s_) for s_ in segs), default=999) >= MARINA_CLEAR}
    # inset 2 m from the allowed lawn's edge, then open by 3 to round the corners
    def erode(cs, n):
        for _ in range(n):
            cs = {c for c in cs if all((c[0] + a, c[1] + b) in cs for a, b in N4)}
        return cs

    def grow(cs, n, within):
        for _ in range(n):
            cs = cs | {(c[0] + a, c[1] + b) for c in cs for a, b in N4 if (c[0] + a, c[1] + b) in within}
        return cs
    inner = erode(ok, 2)
    shaped = grow(erode(inner, 3), 3, inner)
    # the largest piece
    best, seen = set(), set()
    for c0 in shaped:
        if c0 in seen:
            continue
        comp, front = {c0}, [c0]
        seen.add(c0)
        while front:
            c = front.pop()
            for a, b in N4:
                n = (c[0] + a, c[1] + b)
                if n in shaped and n not in seen:
                    seen.add(n)
                    comp.add(n)
                    front.append(n)
        if len(comp) > len(best):
            best = comp
    edge = [c for c in best if any((c[0] + a, c[1] + b) not in best for a, b in N4)]
    depth = {c: 0 for c in edge}
    front = list(edge)
    for d in range(1, 13):
        nxt = []
        for x, z in front:
            for dx in (-1, 0, 1):
                for dz in (-1, 0, 1):
                    c = (x + dx, z + dz)
                    if c in best and c not in depth:
                        depth[c] = d
                        nxt.append(c)
        front = nxt
    for c in best:
        depth.setdefault(c, 12)
    y = max(WATER_Y + 1, math.floor(min((real_y(*c) for c in best), default=64) + 0.5))
    return best, depth, y


MARINA_CELLS, MARINA_DEPTH, MARINA_Y = _marina()


def write_marina_note():
    """Where the marina is, for the buildings builder (deck, pontoons, yachts)."""
    if not MARINA_CELLS:
        return
    xs = [c[0] for c in MARINA_CELLS]
    zs = [c[1] for c in MARINA_CELLS]
    note = {"what": "MIA Marina: the painted-water floor (painted ground, not water) laid by pearl-miami",
            "floor_y": MARINA_Y, "stand_on_y": MARINA_Y + 1, "cells": len(MARINA_CELLS),
            "box": [min(xs), min(zs), max(xs), max(zs)],
            "centre": [round(sum(xs) / len(xs)), round(sum(zs) / len(zs))],
            "quay": "the outermost ring (smooth quartz, then white concrete) is the quay; a lectern railing on it "
                    "every third cell; the rest is painted water (light blue to cyan concrete)",
            "placed_from": "aerial photos out of race week: the lawn on Hard Rock Stadium's south side between "
                           "the lap's legs at Turns 6-8; the exact race-week outline is a guess",
            "rows": {str(z): "".join("#" if (x, z) in MARINA_CELLS else "." for x in range(min(xs), max(xs) + 1))
                     for z in range(min(zs), max(zs) + 1)}}
    (CIR / "marina.json").write_text(json.dumps(note, indent=1))
ROWS = _rows()


def tree_sites(p: Plan):
    """Global, seeded tree and shrub positions near this tile: (x, z, kind, cap, lean)."""
    out = []
    reach = 8
    cands = []
    for x, z, kind, src, lean in ROWS:
        if p.tx1 - reach <= x <= p.tx2 + reach and p.tz1 - reach <= z <= p.tz2 + reach:
            cands.append((x, z, 0.0, kind, src, lean))
    for gx in range((p.tx1 - reach) // TREE_GRID, (p.tx2 + reach) // TREE_GRID + 1):
        for gz in range((p.tz1 - reach) // TREE_GRID, (p.tz2 + reach) // TREE_GRID + 1):
            x = gx * TREE_GRID + h32(gx, gz, 1) % TREE_GRID
            z = gz * TREE_GRID + h32(gx, gz, 2) % TREE_GRID
            cands.append((x, z, rnd(gx, gz, 3), rnd(gx, gz, 4), "grid", (0, 0)))
    taken = set()
    for x, z, keep, pick, src, lean in cands:
        if not (p.tx1 - reach <= x <= p.tx2 + reach and p.tz1 - reach <= z <= p.tz2 + reach):
            continue
        c = (x, z)
        if not in_box(x, z) or c not in p.surf or c in taken:
            continue
        sp = 2 if src != "grid" else 3
        if any((x + dx, z + dz) in taken for dx in range(-sp, sp + 1) for dz in range(-sp, sp + 1)):
            continue
        cov = p.cover.get(c)
        kind = None
        if src in ("row", "isle"):
            kind = pick
        elif cov == "e":                         # the grounds' lawns: palm clumps, gaps for the views
            g = vnoise(x, z, 60 / S, 301)
            if g > 0.35 and keep < 0.25:
                kind = ("sabal", "royal", "coconut", "sabal")[int(pick * 4)]
            elif keep < 0.012:
                kind = "ficus"
            elif keep < 0.04:
                kind = "hedge"
        elif cov == "c":                         # the canal banks: sabal, sea grape now and then
            if keep < 0.02:
                kind = "sabal"
            elif keep < 0.04:
                kind = "seagrape"
        elif cov == "m":
            if keep < 0.04:
                kind = ("royal", "sabal", "ficus", "coconut")[int(pick * 4)]
            elif keep < 0.1 and p.gedge.get(c, 9) >= 2:
                kind = "hedge"                   # bougainvillea: greenery and the magenta accent
        elif cov == "F":
            if keep < 0.12:
                kind = "hedge"
        elif cov == "k":                         # the hammock woods
            if keep < 0.45:
                kind = "ficus" if pick < 0.35 else ("sabal" if pick < 0.8 else "seagrape")
        elif cov == "r":
            if keep < 0.03:
                kind = "royal" if pick < 0.5 else "sabal"
            elif keep < 0.09:
                kind = "hedge"                   # greenery at every door
        elif cov in ("h", "u"):                  # the suburbs: a palm or a ficus in each yard
            if keep < 0.05:
                kind = ("coconut", "sabal", "royal", "ficus", "coconut")[int(pick * 5)]
            elif keep < 0.09:
                kind = "hedge" if pick < 0.6 else "seagrape"
        if kind is None:
            continue
        rad = RADIUS[kind] if src == "grid" else 2
        if p.race.get(c, 999) < CORRIDOR + rad + 1:
            continue
        if c in p.bld or p.bdist.get(c, 99) < rad // 2 + 2:
            continue
        if c in p.marina or p.mdepth.get(c, 99) <= 1 and c in p.marina:
            continue
        if c in p.road or c in p.water or c in p.quay or (src == "grid" and p.pdist.get(c, 9) <= 1):
            continue
        if p.wd2.get(c, 9) <= 1:
            continue
        if cov in ("p", "T", "N") and src == "grid":
            continue
        if src == "isle" and (c not in p.lot or p.lot_cell(*c) != "island"):
            continue
        cap = None
        if p.bdist.get(c, 99) < 30 and kind not in ("shrub", "hedge", "seagrape"):
            near = [p.bh[b] for b in p.bh if abs(b[0] - x) <= 30 and abs(b[1] - z) <= 30]
            if near:
                cap = max(6, int(max(near) * SCALE_NEAR_BUILDING))
        taken.add(c)
        out.append((x, z, kind, cap, lean))
    return out


def props(p: Plan):
    """The lived-in touches: tailgate grills smoking beside a few car park islands (a
    campfire, a barrel for the cooler), and Pearl's lectern railing round the marina's
    quay, unconnected and evenly gapped, facing in."""
    out = {}
    for x, z, a in ISLANDS:
        if h32(x, z, 151) % 6:
            continue
        ux, uz = math.cos(a), math.sin(a)
        vx, vz = -uz, ux
        gx, gz = math.floor(x + vx * 3.5 / S), math.floor(z + vz * 3.5 / S)
        for (dx, dz), b in (((0, 0), "campfire[lit=true,signal_fire=false]"),
                            ((round(ux * 2), round(uz * 2)), "barrel[facing=up]")):
            c = (gx + dx, gz + dz)
            if p.own(*c) and p.cover.get(c) == "p" and c not in p.road and c not in p.bld \
                    and p.race.get(c, 999) >= CORRIDOR + 2 and c in p.lot and p.lot_cell(*c) == "bay":
                out[c] = b
    for c in p.marina:
        if p.mdepth.get(c) == 0 and p.own(*c) and (c[0] + 2 * c[1]) % 3 == 0:
            for a, b in N4:
                if (c[0] + a, c[1] + b) in p.marina and p.mdepth.get((c[0] + a, c[1] + b), 0) > 0:
                    out[c] = f"lectern[facing={_cardinal(-a, -b)}]"
                    break
    return out


# -- writing the tile's cube ---------------------------------------------------------------

def to_local(p: Plan, x, y, z, ybase):
    # facing north: right is +x, forward is -z; origin at the tile's south edge, middle
    return (x - (p.tx1 + TILE // 2), y - ybase, p.tz2 - z)


def protected(p, c):
    """Columns other builders own once a tile is done: the corridor and the pads."""
    return p.race.get(c, 999) < CORRIDOR or c in p.bld or p.bdist.get(c, 99) <= 1


REDO_CLEAR = 30   # on a redo, air this high over the ground clears the old trees
HARD = ("gray_concrete", "smooth_stone", "andesite", "light_gray_concrete", "polished_andesite", "stone_bricks",
        "gravel", "gray_concrete_powder", "cyan_terracotta", "blue_terracotta", "white_concrete",
        "light_blue_concrete", "cyan_concrete", "smooth_quartz")


def build(i, j, redo=False):
    p = Plan(i, j).make()
    ground, plants, trunks, crowns = {}, {}, {}, {}
    dams = []
    done = done_tiles()
    natural_rec = {}
    owned = [(x, z) for z in range(p.tz1, p.tz2 + 1) for x in range(p.tx1, p.tx2 + 1) if in_box(x, z)]
    deep_top = min((p.top(c) for c in owned), default=0) - SHELL - 1
    p.deep_top, p.deep_cols = deep_top, set()
    pr = props(p)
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
                k = p.wkind.get(c)
                dammed = any(not p.own(*n) and in_box(*n) and tile_of(*n) not in done and n in p.water
                             for n in ((x + 1, z), (x - 1, z), (x, z + 1), (x, z - 1)))
                v = fbm(x, z, 11 / S, 41)
                bb = "mud" if v < 0.2 else "clay"
                ground[x, bed, z] = bb
                for y in range(bed - 1, bed - thick, -1):
                    ground[x, y, z] = "dirt" if y > bed - 3 else "stone"
                for y in range(bed + 1, lvl + 1):
                    ground[x, y, z] = "mud" if dammed else "water"
                    if dammed:
                        dams.append([x, y, z])
                if not dammed:
                    if k in ("canal", "lake") and lvl - bed >= 2 and p.wd2.get(c, 9) <= 2 and \
                            vnoise(x, z, 9 / S, 61) > 0.1 and rnd(x, z, 66) < 0.5:
                        ground[x, bed + 1, z] = "seagrass"
                clear_from = lvl + 1
            else:
                blk = p.surface_block(x, z)
                ground[x, s, z] = blk
                hidden = "stone" if blk in HARD else "dirt"
                for k_ in range(1, thick):
                    y = s - k_
                    if y > low and c not in p.road and c not in p.bld and p.race.get(c, 999) >= CORRIDOR:
                        ground[x, y, z] = p.face_block(x, y, z, c, low)
                    elif c in p.quay:
                        ground[x, y, z] = p.face_block(x, y, z, c, low) if y > low else "stone"
                    else:
                        ground[x, y, z] = hidden if k_ <= 3 else "stone"
                clear_from = s + 1
                if c in pr:
                    plants[x, s + 1, z] = pr[c]
                else:
                    pl = p.plant(x, z, blk)
                    if pl:
                        for dy, b in enumerate(pl):
                            plants[x, s + 1 + dy, z] = b
            ntop = nat[1] if nat else clear_from - 1
            if redo:
                ntop = max(ntop, s + REDO_CLEAR)
            for y in range(clear_from, max(ntop, s) + 1):
                ground.setdefault((x, y, z), "air")
    # trees: global sites, cells kept inside this tile, above the ground, off pads
    for tx, tz, kind, cap, lean in tree_sites(p):
        wood, leaves = tree_for(tx, tz, kind, cap, lean)
        tc = (tx, tz)
        base = p.surf[tc] + 1
        for part, out in ((wood, trunks), (leaves, crowns)):
            for (dx, dy, dz), b in part.items():
                x, y, z = tx + dx, base + dy, tz + dz
                c = (x, z)
                if not p.own(x, z) or c in p.bld or p.race.get(c, 999) < CORRIDOR or c not in p.surf:
                    continue
                if redo and protected(p, c):
                    continue
                if (c in p.road or c in p.quay or p.cover.get(c) in ("p", "M")) and y - p.surf[c] <= 5 \
                        and not (p.cover.get(c) == "p" and c in p.lot and p.lot_cell(*c) == "island"):
                    continue          # room to ride under: 5 blocks of air over every way
                if y <= p.top(c) or (c in p.water and y <= p.water[c][0] + 1):
                    continue
                if ground.get((x, y, z), "air") != "air":
                    continue
                if out is crowns and (x, y, z) in trunks:
                    continue
                out[x, y, z] = b
    for k in list(plants):
        if k in trunks or k in crowns:
            del plants[k]
        elif ground.get(k, "air") not in ("air",):
            del plants[k]
    # tall plants keep every part or none
    for _ in range(2):
        for (x, y, z), b in list(plants.items()):
            if (x, y, z) not in plants:
                continue
            if "[half=lower]" in b and (x, y + 1, z) not in plants:
                del plants[x, y, z]
            elif "[half=upper]" in b and (x, y - 1, z) not in plants:
                del plants[x, y, z]
    for (x, y, z), b in sorted(plants.items(), key=lambda kv: kv[0][1]):
        if b == "sugar_cane" and plants.get((x, y - 1, z)) != "sugar_cane" and \
                not ground.get((x, y - 1, z), "").startswith(("grass", "mud", "dirt")):
            del plants[x, y, z]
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
            "white_concrete": (207, 213, 214), "ochre_froglight": (250, 210, 120), "birch_slab": (196, 178, 123),
            "smooth_stone_slab": (160, 160, 160), "mangrove_roots": (74, 59, 38), "mangrove_log": (84, 66, 37),
            "mangrove_leaves": (60, 100, 30), "moss_carpet": (89, 110, 45), "lectern": (170, 130, 80),
            "pearlescent_froglight": (240, 220, 230), "shroomlight": (240, 145, 70), "jungle_log": (85, 67, 25),
            "stripped_jungle_log": (171, 132, 84), "spruce_wood": (58, 37, 16),
            "farmland": (110, 75, 45), "mud_bricks": (137, 104, 79), "stone_bricks": (122, 121, 122),
            "seagrass": (40, 110, 60), "lily_pad": (32, 128, 48), "sugar_cane": (140, 190, 90),
            "wheat": (150, 170, 60), "carrots": (70, 140, 40), "potatoes": (70, 140, 40), "beetroots": (70, 130, 40),
            "bamboo": (90, 150, 40), "lectern": (170, 130, 80), "campfire": (255, 120, 0),
            "muddy_mangrove_roots": (70, 58, 45), "flowering_azalea_leaves": (200, 110, 170),
            "pink_tulip": (230, 150, 200), "peony": (230, 150, 200), "pink_petals": (240, 170, 210),
            "light_blue_concrete": (36, 137, 199), "cyan_concrete": (21, 119, 136), "smooth_quartz": (235, 229, 222),
            "gray_concrete_powder": (76, 81, 84), "cyan_terracotta": (86, 91, 91), "allium": (180, 90, 220),
            "lilac": (200, 120, 200), "pale_oak_log": (200, 190, 180), "pale_oak_wood": (90, 80, 75),
            "barrel": (130, 95, 55), "orange_tulip": (240, 130, 40)}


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
    for ax, az, bx, bz in MAP["race"]:            # the raceways' centre lines, red, for review
        n = int(max(abs(bx - ax), abs(bz - az))) + 1
        for k in range(n + 1):
            px = math.floor(ax + (bx - ax) * k / n) - (BX1 + TILE * i1)
            pz = math.floor(az + (bz - az) * k / n) - (BZ1 + TILE * j1)
            if 0 <= px < W_ and 0 <= pz < H_:
                o = (pz * W_ + px) * 3
                img[o:o + 3] = bytes((220, 30, 30))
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
    elif cmd == "marina":
        write_marina_note()
        print(len(MARINA_CELLS), MARINA_Y)
    elif cmd == "plan":
        a = [int(v) for v in sys.argv[2:]]
        i1, j1 = a[0], a[1]
        i2, j2 = (a[2], a[3]) if len(a) >= 4 else (i1, j1)
        print(plan_picture(i1, j1, i2, j2))
    elif cmd == "loop":
        write_marina_note()
        n = int(sys.argv[2]) if len(sys.argv) > 2 else 999
        lap, rest = lap_order()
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
