#!/usr/bin/env python3
"""Madring (Madrid), the ground: any 128 x 128 tile of the ESP plot, in BdoubleO100's way.

Run from app/ (in the offline window with BRIDGE_OFFLINE=1):
    python3 builds/madring/ground/gen.py order            # the tiles, lap first
    python3 builds/madring/ground/gen.py tile I J [--dry]  # one tile: read, grids, put, compare, done
    python3 builds/madring/ground/gen.py loop [N]          # the next N tiles not done yet
    python3 builds/madring/ground/gen.py plan I J [I2 J2]  # a top-down picture of the planned ground

Purpose: the land a street circuit was threaded through on the north-east edge of Madrid,
where the city runs out onto the dry plateau. Who uses it: race fans walking from the
metro and the car parks across IFEMA's plazas to the stands, people from the new
Valdebebas flats on its lawns and park paths, lorries on the earthworks, and the M-11
traffic in its cutting. The story, which every texture must have a cause in: a dry ochre
plateau (yellow grass, broom, a holm oak here and there), paved over in part by a trade
fair (concrete plazas, oceans of car park), and planted in part by a new district whose
lawns are watered and whose trees are still young; the circuit's own Valdebebas loop is
freshly graded earth.

Composition. Approach: down the main straight, westward along the south side of the
halls, with the car parks on the left. The eye comes to rest at La Monumental, the
banked northern hairpin: it stands on bare graded earth, so the loop is kept open
(only low dry grass, no tree in the infield) and the young-tree lawns of the Valdebebas
park and the dark stone pines of the Bosque Metropolitano frame it from the sides
(picture frame: the two tree masses make a V seen from the M-11 tunnels). Second frame:
the M-11 cutting, its banks planted, with the decks crossing it.

Three depths, contrast rising with distance (bdubs: scale the contrast to the distance):
  foreground: verges inside 45 m of the lap, irrigated green or quiet dry grass, kerb-tidy;
  midground: plazas and car parks (worn patches where cars stand, oil stains), lawns with
      young planes, the cutting's banks with broom;
  background: ochre scrub broken by bare earth blobs and holm oak, pine plantation.

Passes per tile (each put as soon as written):
  0. the deep ground: stone, deepslate and bedrock under the land never generated, so
     the ground is solid to the bottom of the world, never a shell over void;
  1. ground: terrain, cleared above, land cover, the M-11 cutting and decks over it,
     roads, plazas, car parks, level pads under the buildings, ponds and canals;
  2. trunks and limbs;
  3. crowns, shrubs and ground plants.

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

SLUG = "madring"
NAME = "Madring"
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
VERGE = 45 / S                       # open dry-grass verge round the lap where the map says nothing
SHELL = 6                            # least thickness of the ground shell
TREE_GRID = max(3, round(5 / S))     # candidate tree and shrub sites every 5 m, jittered
PINE_ROW = max(3, round(6 / S))      # plantation pines on a 6 m lattice
OLIVE_ROW = max(3, round(7 / S))     # olives in rows 7 m apart
STREET_ROW = max(4, round(8 / S))    # street trees every 8 m
PITCH_STRIPE = max(2, round(5 / S))  # mowing stripes on a pitch
PAVE = max(2, round(4 / S))          # plaza paving joints every 4 m
CUT = max(5, round(7 / S))           # the M-11 cutting: depth below the land beside it
CUT_BANK = 1.6                       # bank slope: metres out per metre down
TUNNEL_KEEP = 160 / S                # no cutting within this of a lap tunnel under the M-11
LAP_TUNNELS = [(-4401, 10137), (-3994, 10159)]
ROCK_GRID = max(6, round(23 / S))    # limestone outcrop candidates
SCALE_NEAR_BUILDING = 0.8            # a tree within 30 m of a building is at most this x its height
SUN = (0.45, 0.75, 0.48)             # light from the south-east and above (x east, y up, z south)
DEEP_FLOOR = -64                     # the bottom of the world: bedrock
Y_LOW, Y_HIGH = 125, 192             # the area's lowest and highest ground, for the value pass
ROOT = Path(os.getcwd()).parent      # repo root: bridge commands run from there
BY = "bdubs-madring"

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
#   P car park (asphalt)   Z plaza (IFEMA's paved squares and pedestrian areas)
#   I the fair's open ground not otherwise mapped: paving with planted beds
#   E earthworks: graded ochre earth (construction, brownfield, the IFEMA extension where
#     the Valdebebas loop runs)
#   m lawn: watered park, garden and verge grass with young trees
#   f pitch: mown stripes   N pine plantation   Y young plantation (the Bosque Metropolitano)
#   o olive grove   s dry scrub: ochre earth, yellow grass, broom, a holm oak
#   r yards: schools, hospital, the ground between flats
# Big residential and commercial outlines are drawn round whole districts, empty plots
# included: they are no cover (left to the smaller polygons, the buildings, and the scrub
# default), except the fair's own outline, which is its paving.
EARTHWORKS = {35867987}
FAIR = {34050269}
NOT_COVER = {1421918766, 1347281633, 31738439}
COVER = [  # (test, class); smaller polygons paint over larger ones
    (lambda t: t.get("amenity") in ("parking", "parking_space", "car_wash", "fuel")
     or t.get("highway") in ("rest_area", "services"), "P"),
    (lambda t: (t.get("highway") in ("pedestrian", "footway") and t.get("area") == "yes")
     or t.get("place") == "square" or t.get("area:highway") in ("pedestrian", "footway"), "Z"),
    (lambda t: t.get("leisure") in ("pitch", "track") or t.get("leisure") == "golf_course", "f"),
    (lambda t: t.get("landuse") == "forest" or t.get("natural") == "wood", "N"),
    (lambda t: "bosque" in t.get("name", "").lower() and t.get("leisure") == "park", "Y"),
    (lambda t: t.get("landuse") in ("orchard", "vineyard"), "o"),
    (lambda t: t.get("landuse") in ("construction", "brownfield", "landfill", "quarry"), "E"),
    (lambda t: t.get("natural") in ("scrub", "heath", "grassland") or t.get("landuse") in
     ("greenfield", "meadow", "farmland"), "s"),
    (lambda t: t.get("landuse") in ("grass", "village_green", "flowerbed", "recreation_ground", "allotments",
                                    "cemetery")
     or t.get("leisure") in ("park", "garden", "playground", "dog_park", "common", "fitness_station",
                             "picnic_site"), "m"),
    (lambda t: t.get("amenity") in ("school", "university", "college", "kindergarten", "hospital", "clinic",
                                    "social_facility", "place_of_worship", "recycling", "police", "fire_station")
     or t.get("landuse") in ("industrial", "retail", "religious") or t.get("leisure") in
     ("sports_centre", "sports_hall", "swimming_area"), "r"),
    (lambda t: t.get("landuse") == "commercial", "I"),
    (lambda t: t.get("natural") in ("bare_rock", "scree", "shingle", "sand"), "E"),
]
FOREST = {"N"}
PAVED = {"motorway": 11, "trunk": 10, "primary": 9, "secondary": 8, "tertiary": 7, "unclassified": 6,
         "residential": 7, "living_street": 5, "service": 5, "primary_link": 6, "secondary_link": 6,
         "tertiary_link": 5, "trunk_link": 6, "motorway_link": 6, "busway": 7}
TRACKS = {"track": 3, "path": 2, "footway": 2.5, "cycleway": 2.5, "bridleway": 2, "steps": 2, "pedestrian": 4}
UNPAVED = ("gravel", "fine_gravel", "dirt", "ground", "unpaved", "compacted", "grass", "sand", "earth")


def load_map() -> dict:
    cache = HERE / "map.pkl"
    if cache.exists():
        return pickle.loads(cache.read_bytes())
    osm = json.load(open(f"out/geo/{SLUG}.osm.json"))["features"]
    polys, buildings, race, roads, streams, lakes, trees, decks, m11 = [], [], [], [], [], [], [], [], []
    for f in osm:
        t, pts = f["tags"], f.get("points") or []
        if "building" in t or "building:part" in t:
            if t.get("location") == "underground" or str(t.get("layer", "0")).startswith("-") \
                    or t.get("building") in ("roof", "carport") or "building:part" in t and "building" not in t:
                continue
            if len(pts) > 3:
                e = edges_of(pts)
                bottom, top = geo.height(t)
                buildings.append({"id": f["id"], "edges": e, "bbox": bbox_of(e), "h": top / S})
            continue
        if t.get("highway") == "raceway" and len(pts) > 1:
            p = [W(*q) for q in pts]
            race += [(a[0], a[1], b[0], b[1]) for a, b in zip(p, p[1:])]
            continue
        hw = t.get("highway")
        if (hw in PAVED or hw in TRACKS) and t.get("area") != "yes" and len(pts) > 1:
            if t.get("tunnel") not in (None, "no") or t.get("covered") == "yes" and t.get("layer", "0").startswith("-"):
                continue
            width = geo.metres(t.get("width"))
            if hw in PAVED:
                lanes = geo.metres(t.get("lanes"))
                guess = PAVED[hw] if not lanes else min(14.0, 3.5 * lanes + 1)
                width = min(14.0, max(4.0, width or guess))
                if hw == "service" and t.get("service") in ("parking_aisle", "driveway"):
                    width = 5.0
                kind = "t" if t.get("surface") in UNPAVED else "R"
            else:
                width = TRACKS[hw]
                kind = "t" if hw == "track" or t.get("surface") in UNPAVED else "p"
                if t.get("surface") in ("asphalt", "concrete", "paving_stones", "paved", "sett", "concrete:plates") \
                        or hw == "pedestrian":
                    kind = "q"
            way = {"kind": kind, "w": width / S, "pts": [W(*q) for q in pts], "id": f["id"]}
            if t.get("bridge") not in (None, "no"):
                decks.append(way)
            else:
                roads.append(way)
                if hw == "motorway" and "M-11" in t.get("ref", ""):
                    m11.append(way)
            continue
        if t.get("waterway") in ("stream", "river", "ditch", "drain", "canal") and \
                t.get("tunnel") in (None, "no") and len(pts) > 1:
            ww = t["waterway"]
            width = geo.metres(t.get("width")) or {"river": 6.0, "canal": 3.0, "stream": 2.5}.get(ww, 1.5)
            streams.append({"w": width / S, "pts": [W(*q) for q in pts], "name": t.get("name", ""),
                            "dry": ww in ("ditch", "drain")})
            continue
        if (t.get("natural") == "water" or t.get("water") == "pond") and len(pts) > 3:
            e = edges_of(pts)
            lakes.append({"edges": e, "bbox": bbox_of(e), "id": f["id"]})
            continue
        if t.get("natural") == "tree" and f["kind"] == "node":
            trees.append(W(*pts[0]))
            continue
        if t.get("natural") == "tree_row" and len(pts) > 1:
            p = [W(*q) for q in pts]
            for a, b in zip(p, p[1:]):
                n = max(1, int(math.dist(a, b) / STREET_ROW))
                trees += [(a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n) for k in range(n)]
            continue
        if f["id"] in NOT_COVER:
            continue
        if t.get("leisure") == "swimming_pool" and len(pts) > 3 and t.get("indoor") != "yes":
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
        cls = "E" if f["id"] in EARTHWORKS else ("I" if f["id"] in FAIR else None)
        if cls is None:
            for test, c in COVER:
                if test(t):
                    cls = c
                    break
        if cls is None:
            continue
        e = []
        for ring in rings:
            e += edges_of(ring)
        area = area_of(rings[0]) if len(rings) == 1 else \
            (lambda b: (b[2] - b[0]) * (b[3] - b[1]))(bbox_of(e))
        if cls == "I" and f["id"] not in FAIR:
            area = max(area, 2e5)     # other commercial outlines lie under everything smaller
        polys.append({"cls": cls, "edges": e, "bbox": bbox_of(e), "area": area, "id": f["id"]})
    # the lap itself, as drawn (the main straight and the street joins are not raceway on the map)
    lap = [W(*q) for q in json.load(open(f"out/geo/{SLUG}.lap_points.json"))]
    race += [(a[0], a[1], b[0], b[1]) for a, b in zip(lap, lap[1:])]
    polys.sort(key=lambda p: -p["area"])
    data = {"polys": polys, "buildings": buildings, "race": race, "roads": roads, "streams": streams,
            "lakes": lakes, "trees": trees, "decks": decks, "m11": m11}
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
_T0 = {}


def natural_level(x: int, z: int) -> float:
    """The world's own ground to ease into at the edge: land as it is, the sea's shore just
    above the water, 64 where the land was never generated."""
    nat = natural(x, z)
    if not nat:
        return 64
    g, top = nat
    return max(g, 63) if top >= 62 > g else g


def target0(x: int, z: int) -> float:
    """The ground's height before the cutting, roads and pads: real, eased to the world's own
    ground within BLEND of the area's edge."""
    if (x, z) in _T0:
        return _T0[x, z]
    r = real_y(x, z)
    w = edge_weight(x, z)
    if w < 1:
        n = natural_level(x, z)
        r = n + (r - n) * w
    _T0[x, z] = r
    return r


M11_SEGS = []
for _w in MAP["m11"]:
    for (_ax, _az), (_bx, _bz) in zip(_w["pts"], _w["pts"][1:]):
        M11_SEGS.append((_ax, _az, _bx, _bz, _w["w"] / 2))
CUT_REACH = 14 / S + CUT * CUT_BANK + 2


def cut_depth(x: int, z: int) -> float:
    """How far the M-11 cutting takes the ground down here: the full depth under the
    carriageway and a little beyond, then a bank at CUT_BANK; none near the lap's
    tunnels (the motorway stays at grade over them) or in the edge band."""
    best = 0.0
    for ax, az, bx, bz, hw in M11_SEGS:
        if x < min(ax, bx) - CUT_REACH or x > max(ax, bx) + CUT_REACH or \
                z < min(az, bz) - CUT_REACH or z > max(az, bz) + CUT_REACH:
            continue
        d = seg_dist(x + 0.5, z + 0.5, ax, az, bx, bz)
        v = CUT if d <= hw + 2 else CUT - (d - hw - 2) / CUT_BANK
        if v > best:
            best = v
    if best <= 0:
        return 0.0
    t = min(math.dist((x, z), q) for q in LAP_TUNNELS)
    return best * smoothstep((t - TUNNEL_KEEP) / (90 / S)) * edge_weight(x, z) ** 2


def target(x: int, z: int) -> float:
    """The ground's height before roads and pads, with the M-11 cutting."""
    if (x, z) in _T:
        return _T[x, z]
    r = target0(x, z) - cut_depth(x, z)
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
        # where the map says nothing: yards by buildings, else the dry plateau's scrub
        for x, z in self.cells():
            if (x, z) not in cover:
                cover[x, z] = "r" if self.bdist.get((x, z), 99) < 10 else "s"
        self.cover = cover
        self.cut = {}
        for c in self.cells():
            v = cut_depth(*c)
            if v > 0.3:
                self.cut[c] = v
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
                        if c in self.bld:
                            continue
                        if c not in best or d < best[c][0]:
                            best[c] = (d, cy, r["kind"])
            for c, (d, cy, kind) in best.items():
                old = self.road.get(c)
                if old is None or "Rqtp".index(kind) < "Rqtp".index(old[1]):
                    self.road[c] = (cy, kind)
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
        # decks: bridges over the cutting and the canals, level between their two ends on the
        # land as it was before the cutting; too low to ride under, they stand on fill
        self.deck = {}
        for r in MAP["decks"]:
            pts = r["pts"]
            xs = [q[0] for q in pts]
            zs = [q[1] for q in pts]
            if max(xs) < x1 - 10 or min(xs) > x2 + 10 or max(zs) < z1 - 10 or min(zs) > z2 + 10:
                continue
            ya = target0(math.floor(pts[0][0]), math.floor(pts[0][1]))
            yb = target0(math.floor(pts[-1][0]), math.floor(pts[-1][1]))
            L = sum(math.dist(a, b) for a, b in zip(pts, pts[1:])) or 1
            rad = r["w"] / 2
            ir = math.ceil(rad)
            run = 0.0
            for (ax, az), (bx, bz) in zip(pts, pts[1:]):
                seg = math.dist((ax, az), (bx, bz))
                n = max(1, int(math.ceil(seg * 2)))
                for k in range(n + 1):
                    cx, cz = ax + (bx - ax) * k / n, az + (bz - az) * k / n
                    y = math.floor(ya + (yb - ya) * (run + seg * k / n) / L + 0.5)
                    for dx in range(-ir, ir + 1):
                        for dz in range(-ir, ir + 1):
                            c = (math.floor(cx) + dx, math.floor(cz) + dz)
                            if not (x1 <= c[0] <= x2 and z1 <= c[1] <= z2) or c in self.bld:
                                continue
                            if math.hypot(dx, dz) > rad + 0.25 or self.race.get(c, 999) < CORRIDOR:
                                continue
                            if c not in self.deck or y > self.deck[c][0]:
                                self.deck[c] = (y, "R" if r["kind"] == "R" else "q")
                run += seg
        for c, (y, kind) in list(self.deck.items()):
            gap = y - surf[c]
            if gap >= 6:
                continue                 # a true deck, 4 or more blocks of air under its beam
            del self.deck[c]
            if gap > 0 and c not in self.road:
                surf[c] = y              # the approach: on fill
            if c not in self.road:
                self.road[c] = (surf[c], kind)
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
                            if s.get("bed"):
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
        self.pdist = bfs_dist(self.reg, [c for c in self.road] +
                              [c for c in self.cells() if self.cover.get(c) == "P"], 2)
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

    # -- value: dark in hollows and shade, light on the crests (contrast for far views) --

    def value(self, x, z):
        y = self.surf[x, z]
        hf = min(1.0, max(0.0, (y - Y_LOW) / (Y_HIGH - Y_LOW)))
        wet = max(0.0, 1 - self.wdist.get((x, z), 9) / 6)
        hollow = max(-2.0, min(2.0, target0(x, z) - (target0(x - 6, z) + target0(x + 6, z) + target0(x, z - 6)
                                                     + target0(x, z + 6)) / 4))
        return 0.3 * hf + 0.25 * hollow - 0.4 * wet + 0.45 * fbm(x, z, 34 / S, 3)

    def kerb(self, c):
        x, z = c
        return any(n not in self.road and n in self.surf for n in ((x + 1, z), (x - 1, z), (x, z + 1), (x, z - 1)))

    def paving(self, x, z, base="polished_diorite"):
        """Plaza slabs: pale stone in 4 m bays, joints of smooth stone, grime at a wall's foot."""
        if self.bdist.get((x, z), 99) <= 1:
            return "polished_andesite" if rnd(x, z, 51) < 0.7 else "smooth_stone"
        if x % PAVE == 0 or z % PAVE == 0:
            return "smooth_stone"
        return base if vnoise(x, z, 14 / S, 52) < 0.45 else "polished_andesite"

    # -- what the surface is made of ----------------------------------------------------

    def surface_block(self, x, z):
        c = (x, z)
        y = self.surf[c]
        if c in self.bld:
            return "grass_block" if self.cover.get(c) in ("m", "s") else "smooth_stone"
        if c in self.rim:
            return "smooth_stone"
        n2 = fbm(x, z, 9 / S, 4)
        if c in self.road:
            kind = self.road[c][1]
            n = rnd(x, z, 31)
            if kind == "R":
                if self.kerb(c) and self.cover.get(c) not in ("P",):
                    return "smooth_stone"                  # the kerb and gutter
                return "light_gray_concrete" if vnoise(x, z, 11 / S, 33) > 0.62 else "gray_concrete"  # old trench repairs
            if kind == "q":
                return "smooth_stone" if vnoise(x, z, 6 / S, 34) < 0.35 else "polished_andesite"
            if kind == "t":   # a dirt haul track: ruts darker than the crown
                return "coarse_dirt" if n < 0.45 else ("packed_mud" if n < 0.8 else "dirt_path")
            return "dirt_path" if n2 < 0.15 else "sandstone"     # park paths of beige albero
        cov = self.cover.get(c, "s")
        if cov == "P":   # car park: light asphalt, darker where cars stand and drip oil
            return "gray_concrete" if vnoise(x, z, 7 / S, 35) > 0.3 or n2 > 0.55 else "light_gray_concrete"
        if cov == "Z":
            return self.paving(x, z)
        if cov == "I":   # the fair: paving, with lawn beds round the halls
            if vnoise(x, z, 38 / S, 36) > 0.3 and self.bdist.get(c, 99) > 3:
                return "grass_block"
            return self.paving(x, z, "smooth_stone")
        if cov == "f":   # mown stripes, chalk at the edge
            if self.kerb_cover(c, "f"):
                return "white_concrete"
            return "moss_block" if (x // PITCH_STRIPE) % 2 else "grass_block"
        wd = self.wdist.get(c, 9)
        if wd == 1:
            return "mud" if rnd(x, z, 5) < 0.5 else "packed_mud"
        if wd == 2:
            return "grass_block" if rnd(x, z, 6) < 0.6 else "rooted_dirt"
        drop = y - self.low_nb(c)
        if drop >= 3:     # the lip of a bank: crumbling ochre, never grass
            return "coarse_dirt" if rnd(x, z, 12) < 0.5 else "packed_mud"
        v = self.value(x, z)
        near = self.race.get(c, 999) < VERGE
        if c in self.cut:   # the cutting's banks, hydroseeded; a gravel drain at the toe
            if self.cut[c] > CUT - 0.6 and self.pdist.get(c, 9) <= 1:
                return "gravel"
            return "grass_block" if n2 < 0.25 + 0.2 * v else "coarse_dirt"
        if cov == "E":   # graded earth: pale crests, lorry ruts, a compacted haul patch
            if abs(vnoise(x, z, 45 / S, 37)) < 0.03 or abs(vnoise(x + 7, z - 3, 60 / S, 38)) < 0.025:
                return "coarse_dirt"
            if vnoise(x, z, 70 / S, 39) > 0.55:
                return "gravel"
            return "sandstone" if v > 0.18 else ("packed_mud" if v > -0.25 else "coarse_dirt")
        if cov == "m":   # watered lawn; worn to earth where people cut the corner of a path
            if self.pdist.get(c, 9) <= 1 and n2 > 0.35:
                return "coarse_dirt"
            return "grass_block"
        if cov == "r":
            if self.bdist.get(c, 99) <= 2:
                return "smooth_stone" if n2 < 0.3 else "polished_andesite"
            return "grass_block" if n2 < 0.2 else ("coarse_dirt" if n2 < 0.5 else "gravel")
        if cov == "N":   # pine plantation: a needle floor on ochre sand
            return "podzol" if n2 < 0.1 else ("coarse_dirt" if n2 < 0.4 else "packed_mud")
        if cov == "o":   # olive grove: harrowed earth in rows, grass under the trees
            if (x % OLIVE_ROW) in (2, 3, 4) and (z % OLIVE_ROW) in (2, 3, 4):
                return "grass_block" if n2 < 0.2 else "coarse_dirt"
            return "packed_mud" if (x + z) % 3 else "coarse_dirt"
        # dry plateau (s, Y): ochre earth and yellow grass, green only in the hollows where
        # water collects; near the lap, quieter
        if near:
            return "grass_block" if v < -0.05 or n2 < -0.2 else "coarse_dirt"
        if v < -0.2:
            return "grass_block"
        pal = ["rooted_dirt", "coarse_dirt", "packed_mud", "packed_mud", "sandstone"]
        k = int((v + 0.2) * 4.2 + 0.6 * vnoise(x, z, 5, 13))
        return pal[max(0, min(len(pal) - 1, k))]

    def kerb_cover(self, c, cls):
        x, z = c
        return any(self.cover.get(n) != cls for n in ((x + 1, z), (x - 1, z), (x, z + 1), (x, z - 1)))

    def face_block(self, x, y, z, c, low):
        """A bank's exposed face: the plateau's banded arkose and clay, dark at the foot
        where it stays damp, pale toward the lip where the sun bleaches it."""
        top = self.surf[c]
        frac = (y - low) / max(1, top - low)
        band = vnoise(x + z * 0.3, y * 3.1, 7, 63) * 0.8
        if vnoise(x * 0.2 + z * 0.2, y * 1.7, 3, 65) > 0.5:
            return "white_terracotta" if rnd(x, y, z, 66) < 0.6 else "smooth_sandstone"   # a gypsum seam
        idx = frac * 3.4 + band
        pal = ["brown_terracotta", "terracotta", "packed_mud", "sandstone"]
        return pal[max(0, min(3, int(idx)))]

    def plant(self, x, z, surface):
        c = (x, z)
        if c in self.bld or c in self.road or c in self.water or c in self.drain or c in self.rim or \
                c in self.deck or self.race.get(c, 999) < CORRIDOR + 1:
            return None
        if self.pdist.get(c, 9) <= 0 or self.bdist.get(c, 99) <= 1 or self.wdist.get(c, 9) <= 1:
            return None
        if surface not in ("grass_block", "podzol", "coarse_dirt", "rooted_dirt", "packed_mud", "sandstone",
                           "mud", "dirt", "moss_block"):
            return None
        cov = self.cover.get(c, "s")
        if cov in ("P", "Z", "f", "E") and c not in self.cut:
            if cov == "E" and rnd(x, z, 22) < 0.02:
                return "short_dry_grass"     # the first weeds on the graded earth
            return None
        r = rnd(x, z, 21)
        facing = 'north east south west'.split()[h32(x, z, 3) % 4]
        wd = self.wdist.get(c, 9)
        if wd <= 3 and surface == "grass_block":
            if r < 0.35:
                return "short_grass" if r < 0.25 else "tall_grass[half=lower]"
            return None
        if c in self.cut:
            if r < 0.25:
                return "short_dry_grass"
            return "tall_dry_grass" if r < 0.33 else None
        if cov in ("m", "I", "r"):
            if surface != "grass_block":
                return None
            nf = vnoise(x, z, 13 / S, 23)       # beds: drifts of one colour each
            if nf > 0.58 and r < 0.55 and cov != "r":
                pick = vnoise(x, z, 50 / S, 24)
                if pick > 0.3:
                    return "poppy"
                if pick > -0.1:
                    return "allium"
                if pick > -0.4:
                    return "cornflower"
                return f"wildflowers[facing={facing},flower_amount={1 + h32(x, z, 6) % 4}]"
            return "short_grass" if r < 0.12 else None
        if cov == "N":
            if r < 0.12 and surface != "grass_block":
                return f"leaf_litter[facing={facing},segment_amount={1 + h32(x, z, 4) % 4}]"
            return "short_dry_grass" if r < 0.2 else None
        if cov == "o":
            return "short_dry_grass" if surface == "grass_block" and r < 0.4 else None
        near = self.race.get(c, 999) < VERGE
        if near:
            return "short_dry_grass" if r < 0.18 else None
        if surface == "grass_block":     # a damp hollow: green, with the spring's poppies
            if vnoise(x, z, 17 / S, 25) > 0.55 and r < 0.35:
                return "poppy"
            return "short_grass" if r < 0.3 else ("tall_grass[half=lower]" if r < 0.36 else None)
        # the dry plateau: yellow grass in tussocks, thistle-dry stalks, a yellow drift
        g = vnoise(x, z, 6, 26)
        if vnoise(x, z, 40 / S, 27) > 0.6 and r < 0.25:
            return f"wildflowers[facing={facing},flower_amount={1 + h32(x, z, 7) % 4}]"
        if r < 0.012:
            return "dead_bush"
        if r < 0.5 + 0.25 * g:
            return "short_dry_grass" if r < 0.36 else "tall_dry_grass"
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


def airy(leaves):
    """synn0's leaf rule: leaf blocks touch only diagonally, never face to face, so the crown
    stays open and light comes through. A parity lattice does exactly that."""
    return {k: v for k, v in leaves.items() if (k[0] + k[1] + k[2]) % 2 == 0}


def stone_pine(seed, H):
    """Pinus pinea: a tall bare trunk leaning a little, forking high into a few limbs under a
    flat umbrella crown, dark beneath and bright on top."""
    R = random.Random(seed)
    wood, leaves = {}, {}
    a = R.uniform(0, 2 * math.pi)
    amt = R.uniform(0.04, 0.2)
    lx, lz = math.cos(a) * amt, math.sin(a) * amt
    fork = int(H * R.uniform(0.62, 0.74))
    for y in range(0, fork + 1):
        wood[round(lx * y), y, round(lz * y)] = "spruce_log" if y < fork * 0.6 else "stripped_spruce_log"
    tx, tz = round(lx * fork), round(lz * fork)
    rx = min(6.5, max(3.0, R.uniform(0.38, 0.5) * H))
    ry = R.uniform(1.4, 2.1)
    cy = H - ry * 0.6
    blobs = [(tx, cy, tz, rx * 0.75, ry)]
    for k in range(R.randrange(2, 5)):
        b = a + R.uniform(-2.4, 2.4) if k == 0 else R.uniform(0, 2 * math.pi)
        d = rx * R.uniform(0.35, 0.6)
        bx, bz = tx + math.cos(b) * d, tz + math.sin(b) * d
        by = cy + R.uniform(-0.6, 0.5)
        limb(wood, (tx, fork, tz), (round(bx), round(by - ry * 0.7), round(bz)), "stripped_spruce_log")
        blobs.append((bx, by, bz, rx * R.uniform(0.5, 0.65), ry * R.uniform(0.8, 1.1)))
    cloud = blob_cloud(blobs, R, 0.3)
    for (dx, dy, dz), e in cloud.items():
        if (dx, dy, dz) in wood or e < 0.2:
            continue
        under = dy < cy - ry * 0.25
        top = (dx, dy + 1, dz) not in cloud
        if under:
            leaves[dx, dy, dz] = "spruce_leaves[persistent=true]"
        elif top and R.random() < 0.3:
            leaves[dx, dy, dz] = "oak_leaves[persistent=true]"
        else:
            leaves[dx, dy, dz] = "azalea_leaves[persistent=true]"
    if R.random() < 0.4:      # a dead lower stub
        y = R.randrange(3, max(4, fork - 2))
        dx, dz = R.choice([(1, 0), (-1, 0), (0, 1), (0, -1)])
        wood[round(lx * y) + dx, y, round(lz * y) + dz] = "spruce_fence"
    return wood, airy(leaves)


def black_pine(seed, H):
    """Pinus nigra, the state forest's planted pine: a straight dark trunk, grey-brown below
    and paler above, a dense dark crown in tiers, flattening with age."""
    R = random.Random(seed)
    wood = {}
    a = R.uniform(0, 2 * math.pi)
    x = z = 0.0
    for y in range(0, H):
        if y % 5 == 4:
            a += R.uniform(-0.6, 0.6)
        x += math.cos(a) * 0.08
        z += math.sin(a) * 0.08
        wood[round(x), y, round(z)] = "spruce_log" if y < H * 0.55 else "stripped_spruce_log"
    tx, tz = round(x), round(z)
    base = int(H * R.uniform(0.45, 0.6))
    blobs = []
    tiers = R.randrange(3, 6)
    for k in range(tiers):
        y = base + (H - base) * k / max(1, tiers - 1)
        w = R.uniform(2.0, 3.3) * (1 - 0.45 * k / tiers)
        for m in range(R.randrange(2, 4)):
            b = R.uniform(0, 2 * math.pi)
            d = w * R.uniform(0.3, 0.7)
            px, pz = tx + math.cos(b) * d, tz + math.sin(b) * d
            limb(wood, (tx, int(y) - 1, tz), (round(px), int(y), round(pz)), "spruce_log")
            blobs.append((px, y + 0.5, pz, w * 0.7, R.uniform(0.9, 1.3)))
    blobs.append((tx, H, tz, 1.5, 1.2))
    leaves = shade_leaves(blob_cloud(blobs, R, 0.3), tx, (base + H) / 2, tz, "spruce_leaves",
                          "dark_oak_leaves", R, core=0.15)
    for k in list(leaves):
        if k in wood:
            del leaves[k]
    return wood, airy(leaves)


def oak(seed, H):
    """Quercus (sessile and downy oak) of the hills: a short leaning trunk forking low into
    wide limbs under a broad, lumpy crown, dark inside and lit on the sun side."""
    R = random.Random(seed)
    wood = {}
    a = R.uniform(0, 2 * math.pi)
    amt = R.uniform(0.1, 0.3)
    lx, lz = math.cos(a) * amt, math.sin(a) * amt
    fork = max(2, int(H * R.uniform(0.3, 0.42)))
    for y in range(0, fork + 1):
        wood[round(lx * y), y, round(lz * y)] = "oak_log"
    if H >= 9:   # a two-wide foot
        wood[round(lx) + 1, 0, round(lz)] = "oak_log"
    tx, tz = round(lx * fork), round(lz * fork)
    rx = min(6.0, max(2.6, H * R.uniform(0.45, 0.6)))
    ry = rx * R.uniform(0.5, 0.65)
    cy = fork + ry * 1.1
    blobs = [(tx, cy, tz, rx * 0.7, ry)]
    for k in range(R.randrange(3, 6)):
        b = R.uniform(0, 2 * math.pi)
        d = rx * R.uniform(0.45, 0.7)
        bx, bz = tx + math.cos(b) * d, tz + math.sin(b) * d
        by = cy + R.uniform(-ry * 0.3, ry * 0.4)
        limb(wood, (tx, fork, tz), (round(bx), round(by - ry * 0.5), round(bz)), "oak_log")
        blobs.append((bx, by, bz, rx * R.uniform(0.45, 0.6), ry * R.uniform(0.7, 0.95)))
    leaves = shade_leaves(blob_cloud(blobs, R), tx, cy, tz, "oak_leaves", "dark_oak_leaves", R,
                          core=0.2, hi="azalea_leaves")
    for k in list(leaves):
        if k in wood:
            del leaves[k]
    if R.random() < 0.35:     # a dead branch
        y = R.randrange(1, max(2, fork + 1))
        dx, dz = R.choice([(1, 0), (-1, 0), (0, 1), (0, -1)])
        wood[round(lx * y) + dx, y, round(lz * y) + dz] = "oak_fence"
    return wood, airy(leaves)


def fruit(seed, H):
    """A village garden tree (walnut, cherry, plum): a short trunk, a small round crown."""
    R = random.Random(seed)
    wood = {}
    trunk = R.randrange(1, 3)
    for y in range(trunk + 1):
        wood[0, y, 0] = "dark_oak_log" if R.random() < 0.5 else "oak_log"
    tops = []
    for k in range(R.randrange(2, 4)):
        b = R.uniform(0, 2 * math.pi)
        d = R.uniform(0.8, 1.8)
        q = (round(math.cos(b) * d), trunk + R.randrange(1, 3), round(math.sin(b) * d))
        limb(wood, (0, trunk, 0), q, "oak_log")
        tops.append(q)
    rx = max(1.8, min(3.4, H * 0.55))
    ry = rx * 0.75
    cy = trunk + 2 + ry * 0.4
    blobs = [(q[0], cy, q[2], rx * 0.75, ry) for q in tops] + [(0, cy + 0.5, 0, rx, ry)]
    leaves = shade_leaves(blob_cloud(blobs, R, 0.35), 0, cy, 0, "oak_leaves", "jungle_leaves", R, core=0.2)
    for k in list(leaves):
        if k in wood:
            del leaves[k]
    return wood, airy(leaves)


def poplar(seed, H):
    """Lombardy poplar by the streams and village lanes: a tall narrow spire of light leaves
    on a grey trunk, the landmark of the valley floor."""
    R = random.Random(seed)
    wood = {}
    for y in range(0, H - 1):
        wood[0, y, 0] = "birch_log" if rnd(seed, y, 9) < 0.6 else "pale_oak_log"
    base = int(H * R.uniform(0.15, 0.25))
    r = R.uniform(1.3, 1.9)
    blobs = []
    for k in range(4):
        y = base + (H - base) * (k + 0.5) / 4
        rr = r * (1.0 - 0.18 * abs(k - 1.2))
        blobs.append((R.uniform(-0.3, 0.3), y, R.uniform(-0.3, 0.3), rr, (H - base) / 4 + 0.6))
    for y in range(base + 1, H - 2, 3):
        dx, dz = R.choice([(1, 0), (-1, 0), (0, 1), (0, -1)])
        wood[dx, y, dz] = f"birch_log[axis={'x' if dx else 'z'}]"
    leaves = shade_leaves(blob_cloud(blobs, R, 0.3), 0, (base + H) / 2, 0, "birch_leaves", "oak_leaves", R,
                          core=0.05)
    for k in list(leaves):
        if k in wood:
            del leaves[k]
    return wood, airy(leaves)


def olive(seed, H):
    """Olea europaea: a short gnarled grey trunk, two or three twisting limbs, a small round
    silver crown."""
    R = random.Random(seed)
    wood = {}
    trunk = R.randrange(1, 3)
    for y in range(trunk + 1):
        wood[0, y, 0] = "pale_oak_log"
    tops = []
    for k in range(R.randrange(2, 4)):
        b = R.uniform(0, 2 * math.pi)
        d = R.uniform(0.8, 1.8)
        q = (round(math.cos(b) * d), trunk + R.randrange(1, 3), round(math.sin(b) * d))
        limb(wood, (0, trunk, 0), q, "pale_oak_log")
        tops.append(q)
    rx = max(1.8, min(3.4, H * 0.55))
    ry = rx * 0.7
    cy = trunk + 2 + ry * 0.4
    blobs = [(q[0], cy, q[2], rx * 0.75, ry) for q in tops] + [(0, cy + 0.5, 0, rx, ry)]
    leaves = shade_leaves(blob_cloud(blobs, R, 0.35), 0, cy, 0, "pale_oak_leaves", "spruce_leaves", R, core=0.3)
    for k in list(leaves):
        if k in wood:
            del leaves[k]
    return wood, leaves


def recolour(tree, logs: dict, leaves: dict):
    wood, lv = tree
    def sub(b, table):
        name, _, rest = b.partition("[")
        name = table.get(name, name)
        return name + ("[" + rest if rest else "")
    return {k: sub(b, logs) for k, b in wood.items()}, {k: sub(b, leaves) for k, b in lv.items()}


def holm_oak(seed, H):
    """Quercus ilex, the encina of the plateau: a short dark trunk, a dense dark grey-green
    dome; lit leaves only on the sunny top."""
    return recolour(oak(seed, H), {"oak_log": "dark_oak_log", "oak_fence": "dark_oak_fence"},
                    {"oak_leaves": "spruce_leaves", "azalea_leaves": "azalea_leaves",
                     "dark_oak_leaves": "dark_oak_leaves"})


def plane(seed, H):
    """London plane on the avenues and fair paths: a mottled pale trunk, a broad light crown."""
    R = random.Random(seed)
    wood, lv = oak(seed, H)
    wood = {k: (b.replace("oak_log", "stripped_birch_log" if R.random() < 0.5 else "birch_log")
                .replace("oak_fence", "birch_fence")) for k, b in wood.items()}
    lv = {k: b.replace("dark_oak_leaves", "jungle_leaves").replace("azalea_leaves", "birch_leaves")
          for k, b in lv.items()}
    return wood, lv


def young(seed, H):
    """A tree the new district planted a few years ago: a staked thin stem, a small crown."""
    R = random.Random(seed)
    wood = {}
    stem = max(2, H - 3)
    for y in range(stem):
        wood[0, y, 0] = "birch_fence" if y < stem - 1 else "birch_log"
    if R.random() < 0.6:                    # the stake beside it
        dx, dz = R.choice([(1, 0), (-1, 0), (0, 1), (0, -1)])
        wood[dx, 0, dz] = "spruce_fence"
        wood[dx, 1, dz] = "spruce_fence"
    kind = R.choice([("oak_leaves", "jungle_leaves"), ("birch_leaves", "oak_leaves"),
                     ("cherry_leaves", "oak_leaves"), ("azalea_leaves", "oak_leaves")])
    r = R.uniform(1.2, 1.9)
    cloud = blob_cloud([(0, stem + 0.8, 0, r, r * 0.95)], R, 0.35)
    leaves = shade_leaves(cloud, 0, stem + 0.8, 0, kind[0], kind[1], R, core=0.0)
    for k in list(leaves):
        if k in wood or k[1] < stem - 1:
            del leaves[k]
    return wood, leaves


def cypress(seed, H):
    """Italian cypress in the gardens: a dark narrow flame."""
    return recolour(poplar(seed, H), {"birch_log": "spruce_log", "pale_oak_log": "spruce_log"},
                    {"birch_leaves": "spruce_leaves", "oak_leaves": "dark_oak_leaves"})


SHRUB_KINDS = [  # (dark, light): broom (retama), rosemary, kermes oak, lentisk
    ("azalea_leaves", "flowering_azalea_leaves"),
    ("spruce_leaves", "pale_oak_leaves"),
    ("dark_oak_leaves", "azalea_leaves"),
    ("spruce_leaves", "azalea_leaves"),
]


def shrub(seed, size, wet=False):
    R = random.Random(seed)
    if wet:   # tamarisk and willow along the water: silver-green
        dark, light = "oak_leaves", "pale_oak_leaves"
    else:
        dark, light = SHRUB_KINDS[min(len(SHRUB_KINDS) - 1, int(R.random() ** 1.6 * len(SHRUB_KINDS)))]
    r = R.uniform(0.9, 1.0 + size)
    ry = R.uniform(0.8, 1.3)
    blobs = [(0, ry * 0.5, 0, r, ry)]
    if R.random() < 0.5:
        blobs.append((R.uniform(-1, 1), ry * 0.4, R.uniform(-1, 1), r * 0.7, ry * 0.8))
    cloud = blob_cloud(blobs, R, 0.45)
    leaves = {}
    for (dx, dy, dz), e in cloud.items():
        if dy < 0:
            continue
        top = (dx, dy + 1, dz) not in cloud
        b = light if (top and R.random() < 0.6) else dark
        leaves[dx, dy, dz] = f"{b}[persistent=true]"
    return {}, leaves


def snag(seed, height):
    """A dead pine, grey and broken: the drought's casualty in a plantation."""
    R = random.Random(seed)
    wood = {}
    H = max(4, int(height * R.uniform(0.5, 0.8)))
    for y in range(H):
        wood[0, y, 0] = "stripped_spruce_log" if y > H * 0.4 else "spruce_log"
    for _ in range(R.randrange(1, 4)):
        y = R.randrange(H // 2, H)
        dx, dz = R.choice([(1, 0), (-1, 0), (0, 1), (0, -1)])
        wood[dx, y, dz] = "spruce_fence"
    return wood, {}


HEIGHTS = {"spine": (9, 15), "apine": (9, 15), "holm": (5, 9), "olive": (4, 6), "plane": (10, 16),
           "young": (4, 6), "cypress": (8, 13), "poplar": (14, 22), "dead": (6, 10)}
RADIUS = {"spine": 6, "apine": 4, "holm": 5, "olive": 3, "plane": 6, "young": 2, "cypress": 2, "poplar": 2,
          "dead": 2, "shrub": 2, "willow": 2}


def tree_for(x, z, kind, cap):
    seed = h32(x, z, 99)
    R = random.Random(seed)
    if kind in ("shrub", "willow"):
        return shrub(seed, R.uniform(0.2, 1.1), wet=(kind == "willow"))
    lo, hi = HEIGHTS[kind]
    H = max(2, round(R.randrange(lo, hi + 1) / S))
    if cap:
        H = max(4, min(H, cap))
    return {"spine": stone_pine, "apine": black_pine, "holm": holm_oak, "olive": olive, "plane": plane,
            "young": young, "cypress": cypress, "poplar": poplar, "dead": snag}[kind](seed, H)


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
    for gx in range((p.tx1 - reach) // PINE_ROW, (p.tx2 + reach) // PINE_ROW + 1):
        for gz in range((p.tz1 - reach) // PINE_ROW, (p.tz2 + reach) // PINE_ROW + 1):
            cands.append((gx * PINE_ROW + h32(gx, gz, 7) % 2, gz * PINE_ROW + h32(gx, gz, 8) % 2,
                          rnd(gx, gz, 9), rnd(gx, gz, 10), "row"))
    for gx in range((p.tx1 - reach) // OLIVE_ROW, (p.tx2 + reach) // OLIVE_ROW + 1):
        for gz in range((p.tz1 - reach) // OLIVE_ROW, (p.tz2 + reach) // OLIVE_ROW + 1):
            cands.append((gx * OLIVE_ROW + 3, gz * OLIVE_ROW + 3, rnd(gx, gz, 11), rnd(gx, gz, 12), "olive"))
    for x, z in MAP["trees"]:
        cands.append((math.floor(x), math.floor(z), 0.0, rnd(math.floor(x), math.floor(z), 5), "map"))
    taken = set()
    for x, z, keep, pick, src in cands:
        if not (p.tx1 - reach <= x <= p.tx2 + reach and p.tz1 - reach <= z <= p.tz2 + reach):
            continue
        c = (x, z)
        if not in_box(x, z) or c not in p.surf or c in taken:
            continue
        cov = p.cover.get(c)
        wd = p.wdist.get(c, 9)
        kind = None
        if src == "row":
            if cov == "N" and keep < 0.75:
                kind = "spine" if pick < 0.6 else ("apine" if pick < 0.96 else "dead")
            elif cov == "Y" and keep < 0.7:
                kind = "young" if pick < 0.6 else ("holm" if pick < 0.8 else "spine")
        elif src == "olive":
            if cov == "o" and keep < 0.9:
                kind = "olive"
        elif src == "map":
            if cov in ("m", "Y"):
                kind = "young" if pick < 0.4 else ("plane" if pick < 0.65 else ("spine" if pick < 0.85 else "cypress"))
            elif cov in ("s", "N", "E"):
                kind = "holm" if pick < 0.5 else ("spine" if pick < 0.8 else "young")
            else:   # the streets, plazas, car parks and yards
                kind = "plane" if pick < 0.5 else ("young" if pick < 0.85 else "holm")
        else:
            if 2 <= wd <= 4 and cov not in ("P", "Z", "f") and keep < 0.3:
                kind = "poplar" if pick < 0.25 else "willow"
            elif c in p.cut:
                if keep < 0.16:
                    kind = "shrub"
                elif keep < 0.17:
                    kind = "spine"
            elif cov == "N":
                if keep < 0.15:
                    kind = "shrub"
            elif cov == "Y":
                if keep < 0.06:
                    kind = "shrub"
            elif cov == "s":
                if p.race.get(c, 999) < VERGE:
                    kind = "shrub" if keep < 0.03 else None
                elif keep < 0.012:
                    kind = "holm" if pick < 0.6 else ("spine" if pick < 0.85 else ("olive" if pick < 0.95 else "dead"))
                elif keep < 0.13 + 0.12 * vnoise(x, z, 60 / S, 83):
                    kind = "shrub"       # broom and rosemary in clumps
            elif cov == "m":
                if keep < 0.03:
                    kind = "young" if pick < 0.45 else ("plane" if pick < 0.7 else ("spine" if pick < 0.88 else "cypress"))
                elif keep < 0.07:
                    kind = "shrub"
            elif cov == "r":
                if keep < 0.015:
                    kind = "plane" if pick < 0.4 else ("young" if pick < 0.8 else "cypress")
                elif keep < 0.04:
                    kind = "shrub"
            elif cov == "I":
                if keep < 0.04 and p.surface_block(x, z) == "grass_block":
                    kind = "young" if pick < 0.5 else "plane"
        if kind is None:
            continue
        rad = RADIUS[kind]
        if p.race.get(c, 999) < CORRIDOR + rad + 1:
            continue
        if c in p.bld or p.bdist.get(c, 99) < rad // 2 + 2:
            continue
        if (c in p.road and p.road[c][1] == "R") or c in p.deck or c in p.water or c in p.drain or wd <= 1:
            continue
        if src != "map" and (c in p.road or p.pdist.get(c, 9) <= 1):
            continue
        if cov in ("f",) or (cov in ("P", "Z", "E") and src != "map"):
            continue
        cap = None
        if p.bdist.get(c, 99) < 30 and kind not in ("shrub", "willow"):
            near = [p.bh[b] for b in p.bh if abs(b[0] - x) <= 30 and abs(b[1] - z) <= 30]
            if near:
                cap = max(4, int(max(near) * SCALE_NEAR_BUILDING))
        taken.add(c)
        out.append((x, z, kind, cap))
    return out


def rock_sites(p: Plan):
    """Lumps of the plateau's stone turned up by the graders, on scrub and earthworks."""
    out = []
    for gx in range((p.tx1 - 4) // ROCK_GRID, (p.tx2 + 4) // ROCK_GRID + 1):
        for gz in range((p.tz1 - 4) // ROCK_GRID, (p.tz2 + 4) // ROCK_GRID + 1):
            x = gx * ROCK_GRID + h32(gx, gz, 31) % ROCK_GRID
            z = gz * ROCK_GRID + h32(gx, gz, 32) % ROCK_GRID
            c = (x, z)
            if c not in p.surf or not in_box(x, z):
                continue
            cov = p.cover.get(c)
            if cov not in ("s", "E") or rnd(gx, gz, 33) > (0.12 if cov == "s" else 0.25):
                continue
            if p.race.get(c, 999) < CORRIDOR + 4 or c in p.road or p.bdist.get(c, 99) < 4 \
                    or p.wdist.get(c, 9) <= 2 or c in p.cut or c in p.deck:
                continue
            out.append((x, z, h32(gx, gz, 34)))
    return out


def rock(seed):
    """A small boulder half buried: pale and sun-bleached on top, darker below."""
    R = random.Random(seed)
    rx, rz, ry = R.uniform(0.9, 2.0), R.uniform(0.9, 1.8), R.uniform(1.0, 1.8)
    cy = -ry * 0.6
    cells = {}
    for dx in range(-3, 4):
        for dz in range(-3, 4):
            for dy in range(-3, 3):
                e = (dx / rx) ** 2 + ((dy - cy) / ry) ** 2 + (dz / rz) ** 2 + 0.3 * (R.random() - 0.5)
                if e <= 1 and dy >= 1:
                    cells[dx, dy, dz] = None
    for (dx, dy, dz) in cells:
        top = (dx, dy + 1, dz) not in cells
        r = R.random()
        if top:
            cells[dx, dy, dz] = "smooth_sandstone" if r < 0.4 else ("diorite" if r < 0.8 else "calcite")
        else:
            cells[dx, dy, dz] = "granite" if r < 0.4 else ("andesite" if r < 0.75 else "tuff")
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
            else:   # the world's own ground (here the sea floor): solid all the way down to it
                thick = max(SHELL, top - low + 2, top - nat[0])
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
                    ("sandstone" if blk == "sand" else "dirt")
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
    # decks over the cutting: a slab of road on a beam, a parapet at the edge, air under
    for c, (dy, kind) in p.deck.items():
        x, z = c
        if not p.own(x, z) or (redo and protected(p, c)):
            continue
        ground[x, dy, z] = "gray_concrete" if kind == "R" else "smooth_stone"
        # the beam only where 5 of air stay under it for a rider; a lower deck is one slab thick
        # (keralis-madring, clearance pass)
        ground[x, dy - 1, z] = "smooth_stone" if dy - p.top(c) >= 7 else "air"
        for y in range(p.top(c) + 1, dy - 1):
            if ground.get((x, y, z), "air") == "air":
                ground[x, y, z] = "air"
        if any(n not in p.deck and n in p.surf for n in ((x + 1, z), (x - 1, z), (x, z + 1), (x, z - 1))):
            ground[x, dy + 1, z] = "andesite_wall"
        plants.pop((x, p.surf[c] + 1, z), None)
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
    """The lap as drawn, from the start of the main straight."""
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


PLAN_RGB = {"grass_block": (128, 120, 72), "podzol": (90, 64, 38), "rooted_dirt": (130, 94, 66),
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
                    rgb = {"spruce_leaves": (40, 70, 45), "azalea_leaves": (90, 125, 45),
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
