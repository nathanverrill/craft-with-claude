#!/usr/bin/env python3
"""Red Bull Ring, the ground: any 128 x 128 tile of the AUT plot, in BdoubleO100's way.

Run from app/:
    python3 builds/red_bull_ring/ground/gen.py order            # the tiles, lap first
    python3 builds/red_bull_ring/ground/gen.py tile I J [--dry]  # one tile: chunks, read, grids, put, compare, done
    python3 builds/red_bull_ring/ground/gen.py loop [N]         # the next N tiles not done yet
    python3 builds/red_bull_ring/ground/gen.py plan             # top-down picture of the planned cover

Purpose: the Murtal around Spielberg, a working Styrian valley the circuit was cut into.
Farms own the flat valley floor (hay meadows, pasture behind spruce rail fences, wheat,
potatoes and fresh-ploughed strips, hedgerows with a lone lime in them), the steep slopes
are spruce forest worked for timber (log piles by the forest tracks, larch and beech at
the edges), and the banks round the track are mown short for the crowds.

Approach and frames: people come up from the motorway and Spielberg in the south along
the farm lanes; the lanes run between hedgerows and fences that point north at the
hillside, where the forest edges on the bank (inside turns 1 to 3) and on the north
slope make a V round the climb to Remus. Focal point: the climb from Niki Lauda Kurve to
Remus, and the pit straight below it. Value rises toward the track: dark spruce far off,
the mown banks lightest at the corridor.

Weathering, each with a cause: gravel ruts with a grass strip down the middle of farm
tracks (wheels), worn headlands at the field ends (tractors turning), trodden mud at
pasture gates (cattle), packed mud and gravel in farmyards (traffic), mud and moss at
stream banks (water), moss on north-facing damp hollows in the forest, rock where the
ground is too steep to hold soil (bright on sunlit faces, dark and mossy in shade).

Passes per tile (each put as soon as written):
  1. ground: the real terrain as a shell, cleared above, land cover, streams, roads, pads;
  2. trunks and limbs;
  3. crowns, hedges, fences, crops and ground plants.

Map data (c) OpenStreetMap contributors (ODbL); terrain from the Tilezen joerd sources.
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

SLUG = "red_bull_ring"
HERE = Path(f"builds/{SLUG}/ground")
CIR = Path(f"builds/{SLUG}")
TILES = HERE / "tiles"
F = json.load(open(CIR / "frame.json"))
FRAME = geo.Frame(F["lat0"], F["lon0"], F["scale"], F["x0"], F["z0"], F["y0"], F["base"])
SC = F["scale"]               # metres per block
BX1, BZ1, BX2, BZ2 = F["world_box"]
TILE = F["tile"]
BLEND = F["blend"]
NI = (BX2 - BX1) // TILE + 1
NJ = (BZ2 - BZ1) // TILE + 1
M = 22                        # margin planned round a tile, so tiles agree at their seams


def mb(metres: float) -> float:
    """Metres to blocks."""
    return metres / SC


CORRIDOR = mb(25)             # either side of any raceway: no trees, no plants
MOWN = mb(45)                 # the mown verge and banks round the lap
SHELL = 6                     # least thickness of the ground shell
SHELL_CORRIDOR = 14           # thicker under the track corridor: room for cuttings and tunnels
TREE_GRID = max(3, round(mb(6)))   # one forest tree per 6 x 6 m, jittered
SCALE_NEAR_BUILDING = 0.8     # a tree within 30 m of a building is at most this x its height
SUN = (0.45, 0.75, 0.48)      # light from the south-east and above (x east, y up, z south)
TOP_Y = 318                   # nothing of the ground over this (world top 319)
TOP_EASE = 310                # heights over this roll over smoothly toward TOP_Y
SKY_Y = 319                   # no block above this
PARCEL_W, PARCEL_L = mb(34), mb(110)   # field strips: 34 m across, about 110 m long
PARCEL_ANGLE = 0.33           # the strips run north-north-west, up the valley side
STEEP = 3                     # a drop of this many blocks to a neighbour bares the rock
ROOT = Path(os.getcwd()).parent
BY = f"bdubs-{SLUG}"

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


def _parking(t):
    return "P" if t.get("surface") in (None, "asphalt", "paved", "concrete", "paving_stones") else "p"


COVER = [  # (test, class); smaller polygons paint over larger ones
    (lambda t: t.get("amenity") == "parking", _parking),
    (lambda t: t.get("landuse") == "forest" or t.get("natural") == "wood", "F"),
    (lambda t: t.get("natural") in ("scrub", "heath"), "s"),
    (lambda t: t.get("landuse") == "orchard", "o"),
    (lambda t: t.get("landuse") == "farmland", "A"),
    (lambda t: t.get("landuse") == "farmyard", "y"),
    (lambda t: t.get("landuse") in ("meadow",) or t.get("natural") == "grassland", "m"),
    (lambda t: t.get("landuse") in ("grass", "flowerbed") or t.get("leisure") in ("park", "golf_course", "pitch"),
     "M"),
    (lambda t: t.get("landuse") in ("industrial", "commercial", "military")
     or t.get("leisure") == "sports_centre", "M"),     # the circuit's own grounds: mown
    (lambda t: t.get("landuse") in ("residential", "cemetery"), "r"),
    (lambda t: t.get("natural") in ("shingle", "scree"), "g"),
    (lambda t: t.get("natural") == "bare_rock", "k"),
]
PAVED = {"primary": 7, "secondary": 7, "tertiary": 6, "unclassified": 5, "residential": 5,
         "living_street": 5, "service": 4, "primary_link": 6, "secondary_link": 6, "tertiary_link": 5,
         "motorway": 11, "motorway_link": 6}
TRACKS = {"track": 3, "path": 2, "footway": 2, "cycleway": 2, "bridleway": 2, "steps": 2, "pedestrian": 3}


def load_map() -> dict:
    cache = HERE / "map.pkl"
    if cache.exists():
        return pickle.loads(cache.read_bytes())
    osm = json.load(open(f"out/geo/{SLUG}.osm.json"))["features"]
    polys, buildings, race, roads, streams, lakes, trees = [], [], [], [], [], [], []
    for f in osm:
        t, pts = f["tags"], f.get("points") or []
        if "building" in t or "building:part" in t:
            if len(pts) > 3:
                e = edges_of(pts)
                bottom, top = geo.height(t)
                buildings.append({"id": f["id"], "edges": e, "bbox": bbox_of(e), "h": top,
                                  "stand": t.get("building") in ("grandstand", "roof")})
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
                surf = t.get("surface")
                if hw in PAVED and surf not in ("gravel", "fine_gravel", "unpaved", "compacted", "ground",
                                                "dirt", "grass"):
                    width = min(12.0, max(3.5, width or PAVED[hw]))
                    if hw == "service" and t.get("service") in ("parking_aisle", "driveway"):
                        width = 3.5
                    kind = "R"
                else:
                    width = TRACKS.get(hw, 3)
                    kind = "t" if hw in ("track", "pedestrian", "service") else "p"
                    if surf in ("asphalt", "paved"):
                        kind = "R"
                        width = 3.5
                roads.append({"kind": kind, "w": width, "pts": [W(*q) for q in pts]})
            continue
        if t.get("waterway") in ("stream", "river", "ditch", "drain") and t.get("tunnel") in (None, "no") \
                and len(pts) > 1:
            dflt = {"river": 6.0, "stream": 2.5, "ditch": 1.2, "drain": 1.2}[t["waterway"]]
            width = geo.metres(t.get("width")) or dflt
            streams.append({"w": width, "pts": [W(*q) for q in pts], "name": t.get("name", "")})
            continue
        if t.get("natural") == "water" and t.get("water") not in ("swimming_pool",) and len(pts) > 3:
            e = edges_of(pts)
            lakes.append({"edges": e, "bbox": bbox_of(e)})
            continue
        if t.get("natural") == "tree" and f["kind"] == "node":
            trees.append(W(*pts[0]))
            continue
        if t.get("natural") == "tree_row" and len(pts) > 1:
            p = [W(*q) for q in pts]
            for a, b in zip(p, p[1:]):
                n = max(1, int(math.dist(a, b) / mb(9)))
                trees += [(a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n) for k in range(n)]
            continue
        if f["kind"] == "relation" and f.get("rings"):
            e = []
            for ring in f["rings"]:
                q = [W(*a) for a in ring]
                e += [(a[0], a[1], b[0], b[1]) for a, b in zip(q, q[1:])]
            for test, cls in COVER:
                if test(t) and e:
                    bx = bbox_of(e)
                    polys.append({"cls": cls(t) if callable(cls) else cls, "edges": e, "bbox": bx,
                                  "area": (bx[2] - bx[0]) * (bx[3] - bx[1]), "rel": f["id"]})
                    break
            if t.get("natural") == "water" and e:
                lakes.append({"edges": e, "bbox": bbox_of(e)})
            continue
        for test, cls in COVER:
            if test(t) and len(pts) > 3:
                e = edges_of(pts)
                polys.append({"cls": cls(t) if callable(cls) else cls, "edges": e, "bbox": bbox_of(e),
                              "area": area_of(pts)})
                break
    polys.sort(key=lambda p: -p["area"])
    data = {"polys": polys, "buildings": buildings, "race": race, "roads": roads, "streams": streams,
            "lakes": lakes, "trees": trees}
    cache.parent.mkdir(parents=True, exist_ok=True)
    cache.write_bytes(pickle.dumps(data))
    return data


MAP = load_map()
TERRAIN = json.load(open(f"out/geo/{SLUG}.terrain.json"))


def real_y(x: float, z: float) -> float:
    lon = FRAME.lon0 + (x + 0.5 - FRAME.x0) * FRAME.scale / FRAME.east
    lat = FRAME.lat0 + (FRAME.z0 - (z + 0.5)) * FRAME.scale / geo.M_PER_DEG
    return FRAME.y0 + (geo.ground_at(TERRAIN, lat, lon) - FRAME.base) / FRAME.vscale


def slope_at(x: float, z: float) -> float:
    d = mb(8)
    gx = (real_y(x + d, z) - real_y(x - d, z)) / (2 * d)
    gz = (real_y(x, z + d) - real_y(x, z - d)) / (2 * d)
    return math.hypot(gx, gz)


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


# -- the world's own ground (natural), read from the save before a tile is changed -------

VEG = ("leaves", "log", "wood", "short_grass", "tall_grass", "fern", "vine", "bush", "sapling", "mushroom",
       "bamboo", "cane", "kelp", "seagrass", "dandelion", "poppy", "tulip", "orchid", "allium", "bluet",
       "daisy", "cornflower", "lily", "berry", "pumpkin", "melon", "cocoa", "lichen", "carpet", "dripleaf",
       "petals", "litter", "cactus", "wildflowers", "rose", "peony", "lilac", "sunflower", "torchflower",
       "pitcher", "hanging_roots", "spore", "azalea", "propagule", "eyeblossom", "creaking", "pale_moss")
AIRS = ("air", "cave_air", "void_air")
_world = None


def world():
    """The saved world on disk, read only (the same read `bridge cube` makes)."""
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
    if b.startswith("water") or b.startswith("lava"):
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
    """(ground, top) of the world's own column: from a built tile's saved record, else
    from the saved world as it is."""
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


def cap_top(r: float) -> float:
    """Heights near the world's top roll over smoothly below TOP_Y (the map is never squeezed
    sideways: only the top is rounded)."""
    if r <= TOP_EASE:
        return r
    span = TOP_Y - TOP_EASE
    return TOP_EASE + span * (1 - math.exp(-(r - TOP_EASE) / span))


_T = {}


def target(x: int, z: int) -> float:
    """The ground's height before roads and pads: real, eased to the world's own ground
    within BLEND of the area's edge, and kept under the world's top."""
    if (x, z) in _T:
        return _T[x, z]
    r = real_y(x, z)
    w = edge_weight(x, z)
    if w < 1:
        nat = natural(x, z)
        n = nat[0] if nat else 64
        r = n + (r - n) * w
    r = cap_top(r)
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


# -- the field pattern: long strips up the valley side ----------------------------------

CA, SA = math.cos(PARCEL_ANGLE), math.sin(PARCEL_ANGLE)
CROPS = [("hay", 0.30), ("pasture", 0.18), ("wheat", 0.11), ("plough", 0.11), ("young", 0.08),
         ("potato", 0.06), ("carrot", 0.04), ("fallow", 0.07), ("flower", 0.05)]


def parcel_uv(x, z):
    u = x * CA + z * SA
    v = -x * SA + z * CA
    return u, v


def parcel_of(x, z):
    """(col, row, fu, fv, length): the strip a cell is in and where in it."""
    u, v = parcel_uv(x, z)
    col = math.floor(u / PARCEL_W)
    length = PARCEL_L * (0.7 + 0.6 * rnd(col, 501))
    off = rnd(col, 502) * length
    row = math.floor((v + off) / length)
    return col, row, u - col * PARCEL_W, v + off - row * length, length


MEADOW_CROPS = [("hay", 0.55), ("pasture", 0.30), ("fallow", 0.10), ("flower", 0.05)]


def crop_of(col, row, meadow=False):
    """What a strip grows: crops on farmland, only grass kinds on mapped meadow."""
    r = rnd(col, row, 503)
    acc = 0
    for name, w in (MEADOW_CROPS if meadow else CROPS):
        acc += w
        if r < acc:
            return name
    return "hay"


def forest_score(x, z):
    s = slope_at(x, z)
    y = real_y(x, z)
    return 3.2 * s + 0.45 * fbm(x, z, mb(150), 9) + 0.5 * smoothstep((y - 205) / 50) - 0.62


_DC = {}


def default_cover(x, z, race_d, bdist):
    """The cover where the map says nothing: mown banks by the track, yards by buildings,
    forest where the ground is steep or high, fields in strips on the rest."""
    if race_d < MOWN:
        return "M"
    if bdist < mb(22):
        return "y" if race_d > mb(250) else "M"
    k = (x, z)
    if k not in _DC:
        _DC[k] = "F" if forest_score(x, z) > 0 else "A"
    return _DC[k]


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
        # buildings: level pads; grandstands keep the bank they sit on
        self.bld, self.bh, self.stand = {}, {}, set()
        for b in MAP["buildings"]:
            bx1, bz1, bx2, bz2 = b["bbox"]
            if bx2 < x1 - 2 or bx1 > x2 + 2 or bz2 < z1 - 2 or bz1 > z2 + 2:
                continue
            full = scan_fill(b["edges"], math.floor(bx1) - 1, math.floor(bz1) - 1, math.ceil(bx2) + 1,
                             math.ceil(bz2) + 1)
            if not full:
                continue
            ts = [target(x, z) for x, z in full]
            if b["stand"]:
                for c in full:
                    if x1 <= c[0] <= x2 and z1 <= c[1] <= z2:
                        self.stand.add(c)
                        self.bh[c] = max(self.bh.get(c, 0), b["h"])
                continue
            lo, hi = min(ts), max(ts)
            pad = math.floor(lo + 0.5) if hi - lo <= 4 else math.floor(sum(ts) / len(ts) + 0.5)
            for c in full:
                if x1 <= c[0] <= x2 and z1 <= c[1] <= z2:
                    if c not in self.bld or pad < self.bld[c]:
                        self.bld[c] = pad
                    self.bh[c] = max(self.bh.get(c, 0), b["h"])
        # the track corridor: distance to the nearest raceway
        self.race = {}
        R = int(mb(260))
        segs = [s for s in MAP["race"] if not (max(s[0], s[2]) < x1 - R or min(s[0], s[2]) > x2 + R
                                               or max(s[1], s[3]) < z1 - R or min(s[1], s[3]) > z2 + R)]
        if segs:
            for z in range(z1, z2 + 1):
                for x in range(x1, x2 + 1):
                    best = 999
                    for ax, az, bx, bz in segs:
                        if min(ax, bx) - best > x or max(ax, bx) + best < x or \
                                min(az, bz) - best > z or max(az, bz) + best < z:
                            continue
                        d = seg_dist(x + 0.5, z + 0.5, ax, az, bx, bz)
                        if d < best:
                            best = d
                    self.race[x, z] = best
        allb = list(self.bld) + list(self.stand)
        self.bdist = bfs_dist(self.reg, allb, 30)
        for x, z in self.cells():
            if (x, z) not in cover:
                cover[x, z] = default_cover(x, z, self.race.get((x, z), 999), self.bdist.get((x, z), 99))
            elif cover[x, z] in ("m", "A", "F") and self.race.get((x, z), 999) < CORRIDOR + 3:
                cover[x, z] = "M"
        self.cover = cover
        # ground height: real terrain, eased at the edge, pads level, roads level across
        h = {c: target(*c) for c in self.cells()}
        fixed = dict(self.bld)
        self.road = {}
        for r in MAP["roads"]:
            pts = r["pts"]
            xs = [p[0] for p in pts]
            zs = [p[1] for p in pts]
            if max(xs) < x1 - 10 or min(xs) > x2 + 10 or max(zs) < z1 - 10 or min(zs) > z2 + 10:
                continue
            rad = mb(r["w"]) / 2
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
                        if c in self.bld or c in self.stand or self.race.get(c, 999) < CORRIDOR:
                            continue
                        if c not in best or d < best[c][0]:
                            best[c] = (d, cy, r["kind"], rad)
            for c, (d, cy, kind, rad_) in best.items():
                old = self.road.get(c)
                if old is None or "Rtp".index(kind) < "Rtp".index(old[1]):
                    self.road[c] = (cy, kind, d, rad_)
        for c, v in self.road.items():
            if v[1] == "R" and c not in fixed:
                fixed[c] = v[0]
        lo, hi = {}, {}
        RR = 6
        for (fx, fz), fy in fixed.items():
            for dx in range(-RR, RR + 1):
                for dz in range(-RR, RR + 1):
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
            surf[c] = min(y, TOP_Y)
        self.surf = surf
        # water: streams in their beds, ponds at one level
        self.water = {}
        centre_cells, stream_cells = set(), set()
        for s in MAP["streams"]:
            pts = s["pts"]
            xs = [p[0] for p in pts]
            zs = [p[1] for p in pts]
            if max(xs) < x1 - 5 or min(xs) > x2 + 5 or max(zs) < z1 - 5 or min(zs) > z2 + 5:
                continue
            rad = max(0.6, (mb(s["w"]) - 1) / 2)
            ir = math.ceil(rad)
            for cx, cz in polyline_cells(pts):
                centre_cells.add((cx, cz))
                for dx in range(-ir, ir + 1):
                    for dz in range(-ir, ir + 1):
                        if math.hypot(dx, dz) <= rad:
                            stream_cells.add((cx + dx, cz + dz))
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
            for c in full:
                if c in surf and self.allowed_water(c):
                    self.water[c] = (level, min(surf[c], level) - 2)
        for c in stream_cells:
            if c not in surf or c in self.water or not self.allowed_water(c):
                continue
            x, z = c
            nb = [surf.get((x + dx, z + dz)) for dx in (-1, 0, 1) for dz in (-1, 0, 1)]
            nb = [v for v in nb if v is not None]
            lvl = min(nb) - 1
            self.water[c] = (lvl, lvl - (2 if c in centre_cells else 1))
        for c in list(self.water):  # held back from the area's edge
            if min(c[0] - BX1, BX2 - c[0], c[1] - BZ1, BZ2 - c[1]) < 3:
                del self.water[c]
        self.wdist = bfs_dist(self.reg, list(self.water), 6)
        nonf = [c for c in self.cells() if self.cover.get(c) != "F" or c in self.road or c in self.water
                or c in self.bld]
        self.fdist = bfs_dist(self.reg, nonf, 14)
        self.pdist = bfs_dist(self.reg, [c for c, v in self.road.items()] +
                              [c for c in self.cells() if self.cover.get(c) == "P"], 3)
        tracks = [c for c, v in self.road.items() if v[1] == "t"]
        self.tdist = bfs_dist(self.reg, tracks, 3)
        return self

    def allowed_water(self, c):
        return c not in self.bld and c not in self.stand and c not in self.road \
            and self.race.get(c, 999) >= CORRIDOR and self.cover.get(c) not in ("P",)

    def top(self, c):
        if c in self.water:
            return self.water[c][1]
        return self.surf[c]

    def drop(self, x, z):
        """How far the ground falls to its lowest neighbour, and which way it faces."""
        s = self.surf[x, z]
        best, face = 0, (0, 0)
        for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            n = self.surf.get((x + dx, z + dz))
            if n is not None and s - n > best:
                best, face = s - n, (dx, dz)
        return best, face

    # -- what the surface is made of ----------------------------------------------------

    def rock(self, x, z, y, face):
        """Bare rock where the ground is too steep to hold soil, shaded by its facing:
        light stone on faces toward the sun, dark and mossy on the north and in hollows."""
        lit = face[0] * SUN[0] + face[1] * SUN[2]       # > 0 faces the sun (south-east)
        blob = fbm(x, y * 2.5, mb(9), 61) + 0.5 * fbm(z, y * 2.5, mb(9), 62)   # streaks run down the face
        v = 0.5 + 0.35 * lit + 0.35 * blob
        damp = self.wdist.get((x, z), 9) <= 4 or (lit < -0.2 and vnoise(x, z, mb(7), 63) > 0.2)
        pal = ["deepslate", "tuff", "cobblestone", "stone", "andesite", "stone", "andesite"]
        b = pal[max(0, min(len(pal) - 1, int(v * len(pal))))]
        if damp and b in ("cobblestone", "stone", "tuff"):
            b = "mossy_cobblestone" if rnd(x, y, z, 64) < 0.5 else "moss_block"
        return b

    def surface_block(self, x, z):
        c = (x, z)
        y = self.surf[c]
        if c in self.bld or c in self.stand:
            return "grass_block"
        if self.race.get(c, 999) < CORRIDOR:
            return "grass_block"
        if c in self.road:
            cy, kind, d, rad = self.road[c]
            n = rnd(x, z, 31)
            if kind == "R":
                if rad >= 2.5 and d > rad - 1.2:       # the worn shoulder
                    return "gravel" if n < 0.5 else ("coarse_dirt" if n < 0.7 else "gray_concrete")
                if vnoise(x, z, mb(5), 32) > 0.55 and n < 0.7:   # an old tar patch
                    return "black_concrete" if n < 0.15 else "gray_concrete"
                return "gray_concrete"
            if kind == "t":   # farm and forest tracks: gravel ruts, a grass strip down the middle
                if d < 0.6:
                    return "grass_block" if n < 0.8 else "coarse_dirt"
                return "gravel" if n < 0.5 else ("coarse_dirt" if n < 0.85 else "dirt")
            return "dirt_path" if n < 0.75 else "coarse_dirt"
        drop, face = self.drop(x, z)
        cov = self.cover.get(c, "A")
        if drop >= STEEP and cov not in ("P", "r", "y"):
            return self.rock(x, z, y, face)
        if cov == "P":
            return "gray_concrete" if self.pdist.get(c, 9) > 0 or rnd(x, z, 33) < 0.9 else "gravel"
        wd = self.wdist.get(c, 9)
        if wd == 1:
            r = rnd(x, z, 5)
            return "mud" if r < 0.45 else ("moss_block" if r < 0.7 else ("gravel" if r < 0.85 else "coarse_dirt"))
        if wd == 2:
            return "packed_mud" if rnd(x, z, 6) < 0.35 else ("mud" if rnd(x, z, 7) < 0.4 else "grass_block")
        if cov == "g":
            return "gravel" if rnd(x, z, 8) < 0.8 else "cobblestone"
        if cov == "k":
            return self.rock(x, z, y, face)
        near = max(0.0, 1 - self.race.get(c, 999) / mb(180))
        n = fbm(x, z, mb(18), 3)
        n2 = fbm(x, z, mb(7), 4)
        if cov == "F":
            north = -face[1] if drop else 0     # damp on the north-facing slopes
            v = n + 0.2 * near - 0.25 * (north > 0)
            if self.fdist.get(c, 99) <= 2 and n2 > -0.25:
                return "grass_block"
            if v < -0.55:
                return "moss_block"
            if n2 > 0.55:
                return "coarse_dirt"
            if rnd(x, z, 11) < 0.04:
                return "rooted_dirt"
            if v > 0.35:
                return "grass_block"
            return "podzol"
        if cov == "s":
            return "coarse_dirt" if n2 > 0.35 else "grass_block"
        if cov == "y":   # farmyard: worn most near the buildings
            bd = self.bdist.get(c, 99)
            wear = 1 - bd / mb(18) + 0.5 * n2
            r = rnd(x, z, 12)
            if wear > 0.75:
                return "gravel" if r < 0.45 else ("packed_mud" if r < 0.75 else "coarse_dirt")
            if wear > 0.45:
                return "coarse_dirt" if r < 0.4 else "grass_block"
            return "grass_block"
        if cov == "p":   # event parking on grass: ruts where the cars turn in
            return "coarse_dirt" if vnoise(x * 0.4, z, mb(4), 13) > 0.45 else (
                "dirt_path" if vnoise(x, z, mb(6), 14) > 0.6 else "grass_block")
        if cov in ("M", "r", "o"):
            return "grass_block"
        if cov == "m" and n < -0.72 and n2 < 0:
            return "moss_block"      # a damp hollow in the meadow
        # fields and meadows, in strips
        col, row, fu, fv, L = parcel_of(x, z)
        crop = crop_of(col, row, cov == "m")
        edge_u = fu < 1 or PARCEL_W - fu < 1
        edge_v = fv < 2 or L - fv < 2
        if edge_v and crop in ("wheat", "plough", "young", "potato", "carrot"):   # headland
            return "coarse_dirt" if rnd(x, z, 15) < 0.35 else "grass_block"
        if edge_u:
            return "grass_block"
        if crop in ("wheat", "young", "potato", "carrot"):
            return "farmland[moisture=7]"
        if crop == "plough":
            furrow = int(fu) % 2
            return ("coarse_dirt" if furrow else "dirt") if rnd(x, z, 16) < 0.9 else "rooted_dirt"
        if crop == "pasture":
            gate = (fu < mb(6) and fv < mb(8))
            if gate and rnd(x, z, 17) < 0.75:
                return "mud" if rnd(x, z, 18) < 0.4 else "coarse_dirt"
            return "grass_block"
        return "grass_block"

    def plant(self, x, z, surface):
        c = (x, z)
        if c in self.bld or c in self.stand or c in self.road or c in self.water \
                or self.race.get(c, 999) < CORRIDOR + 1:
            return None
        if self.pdist.get(c, 9) <= 1 or self.bdist.get(c, 99) <= 1 or self.wdist.get(c, 9) <= 1:
            return None
        cov = self.cover.get(c, "A")
        r = rnd(x, z, 21)
        if surface.startswith("farmland"):
            col, row, fu, fv, L = parcel_of(x, z)
            crop = crop_of(col, row)
            if crop == "wheat":
                return "wheat[age=7]" if vnoise(x, z, mb(6), 25) > -0.45 else "wheat[age=6]"
            if crop == "young":
                return f"wheat[age={2 + (1 if vnoise(x, z, mb(5), 26) > 0 else 0)}]"
            if crop == "potato":
                return "potatoes[age=7]"
            if crop == "carrot":
                return "carrots[age=7]"
            return None
        if surface not in ("grass_block", "podzol", "moss_block", "coarse_dirt", "rooted_dirt"):
            return None
        if cov == "F":
            if self.fdist.get(c, 99) <= 8 and r < 0.25 and surface != "moss_block":
                return f"leaf_litter[facing={'north east south west'.split()[h32(x, z, 3) % 4]}," \
                       f"segment_amount={1 + h32(x, z, 4) % 4}]"
            if self.fdist.get(c, 99) <= 3 and r > 0.993:
                return "sweet_berry_bush[age=3]"
            if vnoise(x, z, mb(9), 22) > 0.2 and r < 0.32:
                return "fern"
            if surface == "moss_block" and r < 0.2:
                return "moss_carpet"
            if self.fdist.get(c, 99) > 6 and r > 0.996:
                return "brown_mushroom"
            if surface == "grass_block" and r < 0.25:
                return "short_grass"
            if self.wdist.get(c, 9) <= 3 and r > 0.985:
                return "firefly_bush"
            return None
        if cov == "s":
            if r < 0.12:
                return "bush"
            if r < 0.35 and surface == "grass_block":
                return "short_grass"
            return None
        if surface != "grass_block":
            return None
        if self.wdist.get(c, 9) <= 3:
            if r < 0.3:
                return "tall_grass" if r < 0.12 else "fern"
            if r > 0.99:
                return "firefly_bush"
        if cov == "M":     # mown: a few tufts, clover patches; rough where the mower does not reach
            if fbm(x, z, mb(14), 71) > 0.22 + 0.3 * max(0.0, 1 - (self.race.get(c, 999) - CORRIDOR) / mb(15)):
                if r < 0.42:
                    return "short_grass"
                if r < 0.46:
                    return "oxeye_daisy" if r < 0.44 else "dandelion"
                return None
            if r < 0.05:
                return "short_grass"
            if vnoise(x, z, mb(5), 27) > 0.75 and r < 0.12:
                return f"pink_petals[facing=north,flower_amount={1 + h32(x, z, 28) % 3}]"
            return None
        if cov in ("r", "o"):
            if r < 0.1:
                return "short_grass"
            if cov == "r" and vnoise(x, z, mb(4), 29) > 0.6 and r < 0.3:
                return ("peony", "rose_bush", "lilac", "poppy", "azure_bluet")[h32(x, z, 30) % 5]
            return None
        if cov == "y":
            return "short_grass" if r < 0.12 else None
        if cov == "p":
            return "short_grass" if r < 0.15 else None
        crop = "hay"
        if cov in ("A", "m"):
            col, row, fu, fv, L = parcel_of(x, z)
            crop = crop_of(col, row, cov == "m")
            if fu < 1 or PARCEL_W - fu < 1:
                return "short_grass" if r < 0.5 else ("tall_grass" if r < 0.6 else None)
        if crop == "pasture":
            if r < 0.12:
                return "short_grass"
            if vnoise(x, z, mb(10), 34) > 0.5 and r < 0.18:
                return "oxeye_daisy" if r < 0.15 else "dandelion"
            return None
        if crop == "fallow":
            if r < 0.3:
                return "tall_grass" if r < 0.15 else "short_grass"
            if r < 0.36:
                return "bush"
            return None
        if crop == "flower":    # the accent field: one colour family, a field of yellow
            f = vnoise(x, z, mb(6), 35)
            if r < 0.55:
                return "dandelion" if f > 0 else (f"wildflowers[facing=east,flower_amount={1 + h32(x, z, 36) % 4}]")
            return "short_grass" if r < 0.75 else None
        # hay meadow (from the map or a strip): lush grass, flowers in clumps
        nf = vnoise(x, z, mb(11), 23)
        if nf > 0.6 and r < 0.30:
            return "oxeye_daisy"
        if 0.5 < nf <= 0.6 and r < 0.14:
            return "cornflower"
        if nf < -0.65 and r < 0.15:
            return "azure_bluet"
        if vnoise(x, z, mb(6), 24) > -0.1 and r < 0.5:
            return "short_grass" if r > 0.05 else "tall_grass"
        return None


# -- trees: trunks first, crowns last -------------------------------------------------------

def P(b):
    return b + "[persistent=true]" if b.endswith("leaves") else b


def conifer(seed, height, kind="spruce"):
    """Norway spruce (dark, whorled tiers drooping at the tips), silver fir (narrow, flat
    tiers) or larch (light, sparse, birch-green). Returns ({cell: wood}, {cell: leaves})."""
    R = random.Random(seed)
    wood, leaves = {}, {}
    H = height
    fir, larch = kind == "fir", kind == "larch"
    leaf = P("birch_leaves") if larch else P("spruce_leaves")
    for y in range(0, H):
        wood[0, y, 0] = "spruce_log"
    base = int(H * (R.uniform(0.38, 0.5) if fir else R.uniform(0.3, 0.45) if larch else R.uniform(0.25, 0.38)))
    rb = (R.uniform(2.2, 3.0) if fir else R.uniform(2.6, 3.4) if larch else R.uniform(3.0, 4.2)) * (0.7 + 0.3 * H / 22)
    harm = [(R.uniform(0, 0.18 if not fir else 0.08), R.uniform(0, 6.3), k) for k in (1, 2, 3)]
    phase = R.randrange(3)
    tier = 2 if fir else 3
    for y in range(base, H + (3 if fir else 2)):
        frac = (y - base) / max(1, H + 1 - base)
        r = rb * (1 - frac) ** 0.95 + 0.5
        step = ((y - base + phase) % tier) / max(1, tier - 1)
        r *= 1.0 - (0.3 if fir else 0.42) * step
        if y >= H:
            r = 0.5
        ir = math.ceil(r)
        for dx in range(-ir, ir + 1):
            for dz in range(-ir, ir + 1):
                d = math.hypot(dx, dz)
                ang = math.atan2(dz, dx)
                rr = r * (1 + sum(a * math.cos(k * ang + p) for a, p, k in harm))
                if larch and R.random() < 0.3:
                    continue
                if d <= rr and d >= rr - 1.8:
                    leaves[dx, y, dz] = leaf
                elif d < rr and (dx, dz) == (0, 0):
                    leaves[dx, y, dz] = leaf
                if step == 0 and rr - 1 < d <= rr and R.random() < 0.35 and y > base:
                    leaves[dx, y - 1, dz] = leaf
    for _ in range(R.randrange(0, 3)):   # dead lower branches
        y = R.randrange(2, max(3, base))
        dx, dz = R.choice([(1, 0), (-1, 0), (0, 1), (0, -1)])
        wood[dx, y, dz] = "spruce_fence"
    for dx, dz in R.sample([(1, 0), (-1, 0), (0, 1), (0, -1)], R.randrange(1, 4)):
        wood[dx, 0, dz] = f"spruce_log[axis={'x' if dx else 'z'}]"
        if R.random() < 0.5:
            wood[2 * dx, -1, 2 * dz] = f"spruce_log[axis={'x' if dx else 'z'}]"
    return wood, leaves


def broadleaf(seed, height, kind="beech"):
    """Beech (pale grey bark, tall domed crown), lime or oak (field and hedge trees: a
    wide crown on near-level limbs), alder (by water, dark) or a fruit tree (small, low,
    a little blossom). Crowns two-toned from the sun side."""
    R = random.Random(seed)
    wood, leaves = {}, {}
    log = {"beech": "pale_oak_log", "oak": "oak_log", "alder": "dark_oak_log", "fruit": "oak_log",
           "small": "oak_log"}[kind]
    lit_leaf, shade_leaf = {"beech": ("oak_leaves", "dark_oak_leaves"), "oak": ("oak_leaves", "dark_oak_leaves"),
                            "alder": ("dark_oak_leaves", "mangrove_leaves"), "fruit": ("oak_leaves", "azalea_leaves"),
                            "small": ("oak_leaves", "dark_oak_leaves")}[kind]
    H = height
    lean = R.uniform(0, 2 * math.pi)
    lean_amt = R.uniform(0.0, 0.12) if kind == "beech" else R.uniform(0.05, 0.22)
    lx, lz = math.cos(lean) * lean_amt, math.sin(lean) * lean_amt
    crown_y = int(H * (R.uniform(0.55, 0.68) if kind == "beech" else R.uniform(0.38, 0.55)))
    for y in range(0, crown_y + 1):
        wood[round(lx * y), y, round(lz * y)] = log
    if H >= 14 and kind in ("beech", "oak"):
        for y in range(0, 3):
            wood[round(lx * y) + 1, y, round(lz * y)] = log
    tx, tz = round(lx * crown_y), round(lz * crown_y)
    if kind == "beech":
        rx = R.uniform(4.0, 5.5) * H / 16
    elif kind in ("fruit", "small"):
        rx = R.uniform(2.2, 3.0)
    else:
        rx = R.uniform(4.5, 6.0) * H / 13
    rx = max(2.2, min(rx, 7.0))
    ry = rx * (R.uniform(0.75, 0.95) if kind == "beech" else R.uniform(0.55, 0.72))
    cy = crown_y + ry * 0.55
    blobs = [(tx, cy, tz, rx, ry)]
    for _ in range(R.randrange(3, 6)):
        a = R.uniform(0, 2 * math.pi)
        d = rx * R.uniform(0.45, 0.75)
        bx, bz = tx + math.cos(a) * d, tz + math.sin(a) * d
        by = cy + R.uniform(-ry * 0.35, ry * 0.25)    # limbs mostly near level: strong ones
        br = rx * R.uniform(0.45, 0.65)
        blobs.append((bx, by, bz, br, br * 0.8))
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
                    e += 0.25 * (R.random() - 0.5)
                    if e <= 1:
                        cells[dx, dy, dz] = min(cells.get((dx, dy, dz), 9), e)
    for (dx, dy, dz), e in cells.items():
        if e < 0.45 and (dx, dy, dz) not in wood:
            continue
        ox, oy, oz = dx - tx, dy - cy, dz - tz
        n = math.sqrt(ox * ox + oy * oy + oz * oz) or 1
        lit = (ox * sx + oy * sy + oz * sz) / n > -0.15
        b = lit_leaf if lit else shade_leaf
        if kind == "fruit" and lit and R.random() < 0.18:
            b = "flowering_azalea_leaves"
        if (dx, dy, dz) not in wood:
            leaves[dx, dy, dz] = P(b)
    under = {}
    for (dx, dy, dz) in leaves:
        if (dx, dy - 1, dz) not in leaves and (dx, dy - 1, dz) not in cells:
            if (dx, dz) not in under or dy < under[dx, dz]:
                under[dx, dz] = dy
    cap = 8
    for (dx, dz), dy in sorted(under.items(), key=lambda kv: R.random()):
        if cap == 0:
            break
        if R.random() < 0.12 and dy - 2 > 1:
            for k in range(1, R.randrange(2, 3)):
                leaves[dx, dy - k, dz] = P(shade_leaf)
            cap -= 1
    for _ in range(R.randrange(0, 2)):
        y = R.randrange(2, max(3, crown_y))
        dx, dz = R.choice([(1, 0), (-1, 0), (0, 1), (0, -1)])
        wood[round(lx * y) + dx, y, round(lz * y) + dz] = "pale_oak_fence" if kind == "beech" else "oak_fence"
    for dx, dz in R.sample([(1, 0), (-1, 0), (0, 1), (0, -1)], R.randrange(1, 3)):
        wood[dx, 0, dz] = f"{log}[axis={'x' if dx else 'z'}]"
    return wood, leaves


def snag(seed, height):
    """A dead spruce, bark coming off the top half."""
    R = random.Random(seed)
    wood = {}
    H = max(5, int(height * R.uniform(0.4, 0.7)))
    for y in range(H):
        wood[0, y, 0] = "stripped_spruce_log" if y > H * 0.4 else "spruce_log"
    for _ in range(R.randrange(1, 4)):
        y = R.randrange(H // 2, H)
        dx, dz = R.choice([(1, 0), (-1, 0), (0, 1), (0, -1)])
        wood[dx, y, dz] = "spruce_fence"
    return wood, {}


HEIGHTS = {"spruce": (18, 30), "fir": (16, 26), "larch": (15, 24), "beech": (13, 20), "oak": (10, 16),
           "alder": (9, 14), "fruit": (5, 8), "small": (5, 9), "dead": (10, 20)}


def tree_for(x, z, kind, cap):
    seed = h32(x, z, 99)
    R = random.Random(seed)
    a, b = HEIGHTS[kind]
    H = max(4, round(mb(R.randrange(a, b))))
    if cap:
        H = max(4, min(H, cap))
    if kind in ("spruce", "fir", "larch"):
        return conifer(seed, H, kind)
    if kind == "dead":
        return snag(seed, H)
    return broadleaf(seed, H, kind)


def radius_of(kind):
    return {"spruce": 5, "fir": 4, "larch": 4, "beech": 7, "oak": 7, "alder": 5, "fruit": 3, "small": 3,
            "dead": 2}[kind]


def hedge_line(col, v):
    """Does the long edge on the low side of strip `col` carry a hedge here?"""
    return rnd(col, math.floor(v / mb(70)), 601) < 0.38


def tree_sites(p: Plan):
    """Global, seeded tree positions near this tile: (x, z, kind, cap)."""
    out = []
    reach = 8
    gx1, gx2 = (p.tx1 - reach) // TREE_GRID, (p.tx2 + reach) // TREE_GRID
    gz1, gz2 = (p.tz1 - reach) // TREE_GRID, (p.tz2 + reach) // TREE_GRID
    cands = []
    for gx in range(gx1, gx2 + 1):
        for gz in range(gz1, gz2 + 1):
            x = gx * TREE_GRID + h32(gx, gz, 1) % TREE_GRID
            z = gz * TREE_GRID + h32(gx, gz, 2) % TREE_GRID
            cands.append((x, z, rnd(gx, gz, 3), rnd(gx, gz, 4), "grid"))
    for x, z in MAP["trees"]:
        cands.append((math.floor(x), math.floor(z), 0.0, rnd(math.floor(x), math.floor(z), 5), "map"))
    # hedge trees and lone field trees, from the strip pattern
    step = max(2, round(mb(4)))
    for x in range(p.tx1 - reach, p.tx2 + reach + 1, step):
        for z in range(p.tz1 - reach, p.tz2 + reach + 1, step):
            cands.append((x, z, rnd(x, z, 7), rnd(x, z, 8), "field"))
    for x, z, keep, pick, src in cands:
        if not (p.tx1 - reach <= x <= p.tx2 + reach and p.tz1 - reach <= z <= p.tz2 + reach):
            continue
        c = (x, z)
        if not in_box(x, z) or c not in p.surf:
            continue
        cov = p.cover.get(c)
        wd = p.wdist.get(c, 9)
        if src == "grid":
            if cov == "F":
                if keep > 0.92:
                    continue
                e = p.fdist.get(c, 99)
                if e <= 9:      # the forest edge: lighter trees in front of the spruce
                    kind = "beech" if pick < 0.32 else ("larch" if pick < 0.5 else ("small" if pick < 0.58
                                                                                     else "spruce"))
                else:
                    kind = "spruce" if pick < 0.66 else ("fir" if pick < 0.86 else (
                        "larch" if pick < 0.94 else ("beech" if pick < 0.985 else "dead")))
            elif cov == "s":
                if keep > 0.14:
                    continue
                kind = "small"
            elif cov == "o":
                if keep > 0.75:
                    continue
                kind = "fruit"
            elif 2 <= wd <= 4 and keep < 0.22:
                kind = "alder"     # the stream's line of alders
            elif cov == "y" and p.bdist.get(c, 99) >= 5 and keep < 0.05:
                kind = "fruit" if pick < 0.6 else "oak"   # a tree by the farmhouse
            elif cov == "r" and keep < 0.04:
                kind = "fruit" if pick < 0.5 else "small"
            else:
                continue
        elif src == "field":
            if cov not in ("A", "m"):
                continue
            col, row, fu, fv, L = parcel_of(x, z)
            if fu < 1.2 and hedge_line(col, parcel_uv(x, z)[1]) and keep < 0.05:
                kind = "oak"           # a lime or oak grown up out of the hedge
            elif crop_of(col, row, cov == "m") in ("hay", "pasture") and abs(fu - PARCEL_W / 2) < 2 and \
                    abs(fv - L / 2) < 2 and rnd(col, row, 604) < 0.22 and keep < 0.5:
                kind = "oak"           # the lone shade tree in a meadow
            else:
                continue
        else:
            kind = "oak" if pick < 0.6 else "beech"
        rad = radius_of(kind)
        if p.race.get(c, 999) < CORRIDOR + rad + 1:
            continue
        if c in p.bld or c in p.stand or p.bdist.get(c, 99) < rad // 2 + 2:
            continue
        if c in p.road or c in p.water or wd <= 1 or p.pdist.get(c, 9) <= 1:
            continue
        if cov in ("P", "p", "M") and src != "map":
            continue
        cap = None
        if p.bdist.get(c, 99) < 30:
            near = [p.bh[b] for b in p.bh if abs(b[0] - x) <= 30 and abs(b[1] - z) <= 30]
            if near:
                cap = max(4, int(mb(max(near)) * SCALE_NEAR_BUILDING))
        room = SKY_Y - (p.surf[c] + 1) - 3
        cap = room if cap is None else min(cap, room)
        if cap < 4:
            continue
        out.append((x, z, kind, cap))
    return out


# -- small things on the ground: hedges, fences, bales, log piles -------------------------------

def dressing(p: Plan):
    """{(x, y, z): block} for hedges, pasture fences, hay stacks and log piles in this tile."""
    out = {}
    for z in range(p.tz1, p.tz2 + 1):
        for x in range(p.tx1, p.tx2 + 1):
            c = (x, z)
            if not p.own(x, z) or c not in p.surf:
                continue
            if c in p.bld or c in p.stand or c in p.road or c in p.water or p.race.get(c, 999) < CORRIDOR + 2:
                continue
            if p.pdist.get(c, 9) <= 0 or p.bdist.get(c, 99) <= 1 or p.wdist.get(c, 9) <= 1:
                continue
            s = p.surf[c]
            if p.drop(x, z)[0] >= STEEP:
                continue
            cov = p.cover.get(c)
            if cov in ("A", "m"):
                col, row, fu, fv, L = parcel_of(x, z)
                u, v = parcel_uv(x, z)
                if fu < 1 and hedge_line(col, v):
                    if rnd(x, z, 41) < 0.1:      # a gap where the cattle push through
                        continue
                    leaf = ("oak_leaves", "oak_leaves", "birch_leaves", "dark_oak_leaves")[
                        int((vnoise(x, z, mb(5), 42) + 1) * 2) % 4]
                    out[x, s + 1, z] = P(leaf)
                    if vnoise(x, z, mb(4), 43) > -0.2:
                        out[x, s + 2, z] = P(leaf)
                    continue
                crop = crop_of(col, row, cov == "m")
                if crop == "pasture" and (fu < 1.6 or PARCEL_W - fu < 1.6 or fv < 2.5 or L - fv < 2.5):
                    gate = fu < mb(6) and fv < 2.5
                    if not gate and not (fu < 1 and hedge_line(col, v)):
                        out[x, s + 1, z] = "spruce_fence"
                    continue
                if crop == "hay" and rnd(x, z, 44) > 0.9992 and fu > 3 and fv > 3:
                    out[x, s + 1, z] = "hay_block"
                    if rnd(x, z, 45) < 0.5:
                        out[x, s + 2, z] = "hay_block"
            elif cov == "y":
                bd = p.bdist.get(c, 99)
                if 3 <= bd <= 6 and rnd(x, z, 46) > 0.996:      # a stack of hay by the barn
                    for k in range(1 + h32(x, z, 47) % 3):
                        out[x, s + 1 + k, z] = "hay_block"
                elif 2 <= bd <= 4 and rnd(x, z, 48) > 0.997:
                    out[x, s + 1, z] = ("barrel[facing=up]", "composter", "cauldron")[h32(x, z, 49) % 3]
            elif cov == "F" and p.tdist.get(c, 9) == 2 and rnd(x, z, 50) > 0.993:
                # a log pile by the forest track, waiting for the timber lorry
                ax = "x" if h32(x, z, 51) % 2 else "z"
                for k in range(4):
                    for hgt in range(2 if k < 3 else 1):
                        cx, cz = (x + k, z) if ax == "x" else (x, z + k)
                        if (cx, cz) in p.surf and p.own(cx, cz) and p.surf[cx, cz] == s \
                                and (cx, cz) not in p.road:
                            out[cx, s + 1 + hgt, cz] = f"spruce_log[axis={ax}]"
    # fences joined up
    for (x, y, z), b in list(out.items()):
        if b == "spruce_fence":
            con = []
            for name, dx, dz in (("east", 1, 0), ("west", -1, 0), ("south", 0, 1), ("north", 0, -1)):
                nb = out.get((x + dx, y, z + dz))
                con.append(f"{name}={'true' if nb == 'spruce_fence' else 'false'}")
            out[x, y, z] = "spruce_fence[" + ",".join(con) + "]"
    return out


# -- writing the tile's cube ---------------------------------------------------------------

def to_local(p: Plan, x, y, z, ybase):
    return (x - (p.tx1 + TILE // 2), y - ybase, p.tz2 - z)


TALL = ("tall_grass", "large_fern", "peony", "rose_bush", "lilac", "sunflower")
SINGLE = {"tall_grass": "short_grass", "large_fern": "fern", "peony": "pink_tulip", "rose_bush": "poppy",
          "lilac": "allium", "sunflower": "dandelion"}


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
            base_shell = SHELL_CORRIDOR if p.race.get(c, 999) < CORRIDOR + 5 else (8 if c in p.bld else SHELL)
            thick = max(base_shell, top - min(nb) + 2) if nb else base_shell
            if c in p.water:
                lvl, bed = p.water[c]
                dammed = False
                for n in ((x + 1, z), (x - 1, z), (x, z + 1), (x, z - 1)):
                    if not p.own(*n) and in_box(*n) and tile_of(*n) not in done and n in p.water:
                        dammed = True
                deep = bed < lvl - 1
                ground[x, bed, z] = "mud" if deep else ("gravel" if rnd(x, z, 41) < 0.6 else "mud")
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
                rocky = blk in ("stone", "andesite", "tuff", "deepslate", "cobblestone", "mossy_cobblestone",
                                "gray_concrete", "black_concrete")
                for k in range(1, thick):
                    if rocky:
                        under = "stone" if k > 1 or blk in ("gray_concrete", "black_concrete") else blk
                    else:
                        under = "dirt" if k <= 3 else "stone"
                    ground[x, s - k, z] = under
                clear_from = s + 1
                pl = p.plant(x, z, blk)
                if pl:
                    plants[x, s + 1, z] = pl
            ntop = nat[1] if nat else clear_from - 1
            for y in range(clear_from, max(ntop, s) + 1):
                ground.setdefault((x, y, z), "air")
    for (x, y, z), b in list(plants.items()):   # two-block plants do not survive a put: one-block kin
        if b.split("[")[0] in TALL:
            plants[x, y, z] = SINGLE[b.split("[")[0]]
    for k, b in dressing(p).items():
        plants[k] = b
    for tx, tz, kind, cap in tree_sites(p):
        wood, leaves = tree_for(tx, tz, kind, cap)
        base = p.surf[tx, tz] + 1
        for part, out in ((wood, trunks), (leaves, crowns)):
            for (dx, dy, dz), b in part.items():
                x, y, z = tx + dx, base + dy, tz + dz
                c = (x, z)
                if not p.own(x, z) or c in p.bld or c in p.stand or p.race.get(c, 999) < CORRIDOR:
                    continue
                if y > SKY_Y:
                    continue
                if dy == -1:
                    if c in p.water or c in p.road or y != p.surf.get(c):
                        continue
                elif y <= p.top(c) or (c in p.water and y <= p.water[c][0]):
                    continue
                if out is crowns and (x, y, z) in trunks:
                    continue
                out[x, y, z] = b
    for k in list(plants):
        if k in trunks or k in crowns:
            del plants[k]
    for (x, y, z), b in list(plants.items()):
        if b.endswith("[half=upper]") and (x, y - 1, z) not in plants:
            del plants[x, y, z]
        elif b.endswith("[half=lower]") and (x, y + 1, z) not in plants:
            plants[x, y, z] = "short_grass"
    for k in list(plants):       # a crop or flower needs its ground under it
        if (k[0], k[1] - 1, k[2]) in trunks:
            del plants[k]
    for k in trunks:
        ground.pop(k, None)
    for k in list(ground):
        if ground[k] == "air" and (k in trunks or k in crowns or k in plants):
            del ground[k]
    # a root or log in place of farmland leaves a crop floating: drop it
    for k in list(plants):
        below = (k[0], k[1] - 1, k[2])
        if ground.get(below, "").startswith("farmland") is False and plants[k].split("[")[0] in (
                "wheat", "potatoes", "carrots"):
            del plants[k]
    return p, ground, plants, trunks, crowns, dams, natural_rec


def write_grid(p: Plan, cells: dict, name: str, path: Path):
    cells = {k: v for k, v in cells.items() if -64 <= k[1] <= SKY_Y}
    ys = [k[1] for k in cells]
    ybase = min(ys)
    height = max(ys) - ybase + 1
    local = {to_local(p, x, y, z, ybase): b for (x, y, z), b in cells.items()}
    origin = [p.tx1 + TILE // 2, ybase, p.tz2]
    grid = to_grid((TILE, height, TILE), local, name=name, origin=origin, facing="north")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(grid, ensure_ascii=False), encoding="utf-8")
    return origin


# -- the protocol for one tile ------------------------------------------------------------

def generate_chunks(i, j):
    x1, z1, x2, z2 = tile_box(i, j)
    x1, z1, x2, z2 = x1 - 32, z1 - 32, x2 + 32, z2 + 32
    bridge("cmd", f"forceload add {x1} {z1} {x2} {z2}", check=True)
    pts = [(x1, z1), (x2, z1), (x1, z2), (x2, z2), ((x1 + x2) // 2, (z1 + z2) // 2)]
    for _ in range(150):
        ok = all("passed" in bridge("cmd", f"execute if loaded {x} 0 {z}").stdout for x, z in pts)
        if ok:
            break
        time.sleep(2)
    time.sleep(1)
    bridge("cmd", f"forceload remove {x1} {z1} {x2} {z2}")
    bridge("cmd", "save-all flush")
    global _world
    _world = None
    _SOLID.clear()


def put_and_check(path: Path, origin, say):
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
    say = f"Red Bull Ring: ground tile {i},{j}"
    if not dry:
        status(f"Ground tile {i},{j}")
        if natural_tile_cache(i, j) is None:
            generate_chunks(i, j)
    p, ground, plants, trunks, crowns, dams, natural_rec = build(i, j)
    if not ground:
        print(f"tile {i},{j}: outside the area")
        if not dry:
            mark_done(i, j)
        return
    (HERE / "natural").mkdir(parents=True, exist_ok=True)
    if not (HERE / "natural" / f"{i}_{j}.json").exists() and not dry:
        (HERE / "natural" / f"{i}_{j}.json").write_text(json.dumps(natural_rec))
    g1 = TILES / f"ground_{i}_{j}.grid.json"
    g2 = TILES / f"trunks_{i}_{j}.grid.json"
    g3 = TILES / f"crowns_{i}_{j}.grid.json"
    o1 = write_grid(p, ground, f"Red Bull Ring ground {i} {j}", g1)
    o2 = write_grid(p, trunks, f"Red Bull Ring trunks {i} {j}", g2) if trunks else None
    o3 = write_grid(p, {**crowns, **plants}, f"Red Bull Ring crowns {i} {j}", g3) if crowns or plants else None
    surf = [p.surf[c] for c in p.surf if p.own(*c)]
    info = (f"tile {i},{j}: y {min(surf)}..{max(surf)}, {len(ground)} ground, {len(trunks)} wood, "
            f"{len(crowns)} leaves, {len(plants)} plants, {len(dams)} dams; plan {time.time() - t0:.0f}s")
    print(info, flush=True)
    if dry:
        return
    res = [put_and_check(g1, o1, say)]
    import re
    m = re.findall(r"(\d+) of (\d+) cells as wanted", res[0])
    if not m or int(m[-1][0]) < 0.99 * int(m[-1][1]):   # the ground did not go in: not done
        raise RuntimeError(f"ground tile {i},{j} not in: {res[0][:200]}")
    if o2:
        res.append(put_and_check(g2, o2, say))
    if o3:
        res.append(put_and_check(g3, o3, say))
    if dams:
        path = HERE / "dams.json"
        old = json.loads(path.read_text()) if path.exists() else []
        path.write_text(json.dumps(old + dams))
    mark_done(i, j)
    n = open_dams()
    print(f"  done in {time.time() - t0:.0f}s; dams opened {n}; " + " / ".join(res), flush=True)


# -- the order: along the lap from the main straight, then the rest -------------------------

def lap_chain():
    pts = json.load(open(f"out/geo/{SLUG}.lap_points.json"))
    return [W(*q) for q in pts]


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


def plan_picture(step=4):
    """A top-down picture of the planned cover over the whole plot (no world read)."""
    from bridge.survey import png
    colours = {"F": (38, 66, 34), "A": (150, 120, 70), "m": (120, 165, 80), "M": (150, 200, 100),
               "r": (175, 165, 145), "y": (160, 140, 110), "P": (110, 110, 110), "p": (130, 150, 100),
               "s": (90, 120, 60), "o": (110, 150, 70), "k": (120, 120, 120), "g": (140, 140, 130)}
    crop_col = {"hay": (125, 170, 80), "pasture": (105, 155, 70), "wheat": (210, 185, 100),
                "plough": (120, 85, 55), "young": (150, 190, 90), "potato": (90, 130, 60),
                "carrot": (100, 140, 60), "fallow": (130, 150, 85), "flower": (225, 210, 70)}
    cover = {}
    for p in MAP["polys"]:
        for c in scan_fill(p["edges"], BX1, BZ1, BX2, BZ2):
            if (c[0] - BX1) % step == 0 and (c[1] - BZ1) % step == 0:
                cover[c] = p["cls"]
    race = MAP["race"]
    rows = []
    for z in range(BZ1, BZ2 + 1, step):
        row = []
        for x in range(BX1, BX2 + 1, step):
            rd = min((seg_dist(x, z, *s) for s in race if abs(s[0] - x) < 300 and abs(s[1] - z) < 300),
                     default=999)
            cl = cover.get((x, z)) or default_cover(x, z, rd, 99)
            col = colours[cl]
            if cl in ("A", "m"):
                cc, rr, fu, fv, L = parcel_of(x, z)
                col = crop_col[crop_of(cc, rr, cl == "m")]
                if fu < 1 * step and hedge_line(cc, parcel_uv(x, z)[1]):
                    col = (60, 95, 45)
            y = cap_top(real_y(x, z))
            sh = (cap_top(real_y(x - 4, z - 4)) - y) * 5
            col = tuple(max(0, min(255, int(v - sh))) for v in col)
            row.append(col)
        rows.append(row)
    for s in race:
        for k in range(0, 21):
            x = s[0] + (s[2] - s[0]) * k / 20
            z = s[1] + (s[3] - s[1]) * k / 20
            ci, cj = int((x - BX1) // step), int((z - BZ1) // step)
            if 0 <= cj < len(rows) and 0 <= ci < len(rows[0]):
                rows[cj][ci] = (230, 40, 40)
    for r in MAP["roads"]:
        for cx, cz in polyline_cells(r["pts"]):
            ci, cj = int((cx - BX1) // step), int((cz - BZ1) // step)
            if 0 <= cj < len(rows) and 0 <= ci < len(rows[0]):
                rows[cj][ci] = (90, 90, 90) if r["kind"] == "R" else (180, 160, 120)
    for s in MAP["streams"]:
        for cx, cz in polyline_cells(s["pts"]):
            ci, cj = int((cx - BX1) // step), int((cz - BZ1) // step)
            if 0 <= cj < len(rows) and 0 <= ci < len(rows[0]):
                rows[cj][ci] = (50, 90, 200)
    for b in MAP["buildings"]:
        for c in scan_fill(b["edges"], BX1, BZ1, BX2, BZ2):
            if (c[0] - BX1) % step == 0 and (c[1] - BZ1) % step == 0:
                rows[(c[1] - BZ1) // step][(c[0] - BX1) // step] = (200, 60, 160) if b["stand"] else (230, 220, 210)
    out = Path("out") / f"{SLUG}-ground-plan.png"
    out.write_bytes(png(rows, scale=1))
    print(out)


def main():
    os.chdir(Path(__file__).resolve().parents[3])
    cmd = sys.argv[1] if len(sys.argv) > 1 else "order"
    if cmd == "order":
        lap, rest = lap_order()
        print(f"{len(lap)} lap tiles: {lap}")
        print(f"{len(rest)} others: {rest}")
    elif cmd == "plan":
        plan_picture(int(sys.argv[2]) if len(sys.argv) > 2 else 4)
    elif cmd == "tile":
        do_tile(int(sys.argv[2]), int(sys.argv[3]), dry="--dry" in sys.argv)
    elif cmd == "loop":
        n = int(sys.argv[2]) if len(sys.argv) > 2 else 999
        lap, rest = lap_order()
        since_backup = 0
        for t in lap + rest:
            if n <= 0:
                break
            if t in done_tiles():
                continue
            if since_backup >= 40:
                status("Backing up")
                r = subprocess.run(["bash", "scripts/backup.sh"], capture_output=True, text=True)
                print("  " + (r.stdout.strip().splitlines() or ["backup?"])[-1], flush=True)
                since_backup = 0
            try:
                do_tile(*t)
            except (Exception, SystemExit) as e:  # one bad tile does not stop the rest
                print(f"tile {t[0]},{t[1]} FAILED: {e!r}", flush=True)
                for _ in range(60):   # the server may be restarting: wait until it answers
                    if bridge("cmd", "list").returncode == 0:
                        break
                    time.sleep(10)
            since_backup += 1
            n -= 1
        status()


if __name__ == "__main__":
    main()
