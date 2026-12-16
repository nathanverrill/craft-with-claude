#!/usr/bin/env python3
"""Suzuka Circuit, the ground: any 128 x 128 tile of the JPN plot, in synn0's way.

Run from app/:
    python3 builds/suzuka/ground/gen.py order            # the tiles, lap first
    python3 builds/suzuka/ground/gen.py tile I J [--dry]  # one tile: chunks, cube, grids, put, compare, done
    python3 builds/suzuka/ground/gen.py loop [N]         # the next N tiles not done yet
    python3 builds/suzuka/ground/gen.py plan             # a top-down picture of the planned cover

Purpose: the land the circuit sits in, a figure of eight laid over low wooded hills at
the edge of Suzuka town, among terraced rice paddies and old irrigation ponds (tameike).
The focal build is the track (and the Ferris wheel by it), so the land is a quiet,
muffled backdrop: dark laurel-and-pine woods on the slopes, flat paddies stepping down
the valleys in green and brown, ponds held behind earth banks, concrete-lined channels.
Value rises toward the track: darker woods far off, lighter grass verges at the corridor.

Passes per tile (each put as soon as written):
  1. ground: the real terrain as a shell at least 6 thick, cleared above, land cover,
     paddies terraced parcel by parcel, ponds and streams and channels, roads, car parks,
     plain level pads under the buildings;
  2. trunks and limbs;
  3. crowns (base leaves on a checkerboard, a shading layer patched over) and ground plants.

Map data (c) OpenStreetMap contributors (ODbL); terrain from the Tilezen joerd sources;
aerial reference (c) Geospatial Information Authority of Japan.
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
from bridge.cube import to_grid, load as load_grid  # noqa: E402

HERE = Path("builds/suzuka/ground")
SUZ = Path("builds/suzuka")
TILES = HERE / "tiles"
F = json.load(open(SUZ / "frame.json"))
FRAME = geo.Frame(F["lat0"], F["lon0"], F["scale"], F["x0"], F["z0"], F["y0"], F["base"])
BX1, BZ1, BX2, BZ2 = F["world_box"]
TILE = F["tile"]
BLEND = F["blend"]
NI = (BX2 - BX1) // TILE + 1
NJ = (BZ2 - BZ1) // TILE + 1
M = 22                      # margin planned round a tile, so tiles agree at their seams
CORRIDOR = 25               # metres either side of any raceway: no trees, no plants
SHELL = 6                   # least thickness of the ground shell
TREE_GRID = 7               # one forest tree per 7 x 7 m, jittered
SCALE_NEAR_BUILDING = 0.8   # a tree within 30 m of a building is at most this x its height
SUN = (0.45, 0.75, 0.48)    # light from the south-east and above (x east, y up, z south)
CUBE_Y = (30, 200)          # the height range surveyed with `bridge cube`
PADDY_W, PADDY_D = 30, 64   # paddy parcels: 30 m across (x), 64 m long (z), rows staggered
ROOT = Path(os.getcwd()).parent   # repo root: bridge commands run from there
BY = "synn0"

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


def rings_of(f):
    """The outlines of a way or multipolygon, as lists of [lat, lon]."""
    if f.get("points") and len(f["points"]) > 3:
        return [f["points"]]
    return [r for r in (f.get("rings") or []) if len(r) > 3]


COVER = [  # (test, class); smaller polygons paint over larger ones
    (lambda t: t.get("amenity") == "parking", "P"),
    (lambda t: t.get("landuse") == "forest" or t.get("natural") == "wood", "F"),
    (lambda t: t.get("natural") == "scrub" or t.get("landuse") == "orchard", "s"),
    (lambda t: t.get("landuse") == "farmland", "a"),
    (lambda t: t.get("landuse") in ("meadow", "grass", "flowerbed", "cemetery", "village_green")
     or t.get("natural") == "grassland" or t.get("leisure") in ("park", "garden", "pitch"), "m"),
    (lambda t: t.get("leisure") == "sports_centre" and t.get("sport") == "motor", "C"),
    (lambda t: t.get("landuse") in ("residential", "farmyard", "industrial", "commercial", "retail")
     or t.get("leisure") == "sports_centre" or t.get("amenity") == "school", "r"),
    (lambda t: t.get("natural") == "wetland" or t.get("landuse") == "basin", "w"),
    (lambda t: t.get("natural") in ("shingle", "scree"), "g"),
    (lambda t: t.get("natural") in ("bare_rock", "cliff"), "k"),
    (lambda t: t.get("natural") in ("sand", "beach"), "n"),
]
PAVED = {"trunk": 9, "trunk_link": 6, "primary": 8, "secondary": 7, "tertiary": 6, "unclassified": 5,
         "residential": 5, "living_street": 4, "service": 4, "primary_link": 6, "secondary_link": 6,
         "tertiary_link": 5}
TRACKS = {"track": 3, "path": 2, "footway": 2, "cycleway": 2, "bridleway": 2, "steps": 2, "pedestrian": 3}


def load_map() -> dict:
    cache = HERE / "map.pkl"
    if cache.exists():
        return pickle.loads(cache.read_bytes())
    osm = json.load(open("out/geo/suzuka.osm.json"))["features"]
    polys, buildings, race, roads, streams, lakes, trees, keep = [], [], [], [], [], [], [], []
    rels = []
    for f in osm:
        t, pts = f["tags"], f.get("points") or []
        rings = rings_of(f)
        if f["kind"] == "relation" and rings:
            rels.append([edges_of(r) for r in rings])
        if "building" in t or "building:part" in t:
            for ring in rings:
                e = edges_of(ring)
                bottom, top = geo.height(t)
                buildings.append({"id": f["id"], "edges": e, "bbox": bbox_of(e), "h": top})
            continue
        if t.get("leisure") in ("bleachers", "swimming_pool") or t.get("man_made") in ("storage_tank", "tower"):
            for ring in rings:   # stands and structures that follow the slope: no pad, no plants
                e = edges_of(ring)
                keep.append({"edges": e, "bbox": bbox_of(e)})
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
                    width = min(10.0, max(3.0, width or PAVED[hw]))
                    if hw == "service" and t.get("service") in ("parking_aisle", "driveway"):
                        width = 4.0
                    kind = "R"
                else:
                    width = TRACKS[hw]
                    kind = "t" if hw in ("track", "pedestrian") else "p"
                roads.append({"kind": kind, "w": width, "pts": [W(*q) for q in pts]})
            continue
        if t.get("waterway") in ("stream", "river", "drain", "ditch", "canal") \
                and t.get("tunnel") in (None, "no") and len(pts) > 1:
            ww = t["waterway"]
            width = geo.metres(t.get("width")) or {"river": 8.0, "canal": 4.0, "stream": 2.5}.get(ww, 1.5)
            streams.append({"w": width, "pts": [W(*q) for q in pts], "kind": "c" if ww in ("drain", "ditch", "canal")
                            else "s"})
            continue
        if t.get("natural") == "water" or t.get("water") or t.get("leisure") == "swimming_pool":
            if t.get("amenity") == "fountain":
                continue
            for ring in rings:
                e = edges_of(ring)
                lakes.append({"edges": e, "bbox": bbox_of(e)})
            continue
        if t.get("natural") == "tree" and f["kind"] == "node":
            trees.append(W(*pts[0]))
            continue
        if t.get("natural") == "tree_row" and len(pts) > 1:
            p = [W(*q) for q in pts]
            for a, b in zip(p, p[1:]):
                n = max(1, int(math.dist(a, b) / 8))
                trees += [(a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n) for k in range(n)]
            continue
        for test, cls in COVER:
            if test(t):
                for ring in rings:
                    e = edges_of(ring)
                    polys.append({"cls": cls, "edges": e, "bbox": bbox_of(e), "area": area_of(ring)})
                break
    polys.sort(key=lambda p: -p["area"])
    data = {"polys": polys, "buildings": buildings, "race": race, "roads": roads, "streams": streams,
            "lakes": lakes, "trees": trees, "keep": keep, "rels": rels}
    cache.write_bytes(pickle.dumps(data))
    return data


MAP = load_map()
TERRAIN = json.load(open("out/geo/suzuka.terrain.json"))


def real_y(x: float, z: float) -> float:
    lon = FRAME.lon0 + (x + 0.5 - FRAME.x0) * FRAME.scale / FRAME.east
    lat = FRAME.lat0 + (FRAME.z0 - (z + 0.5)) * FRAME.scale / geo.M_PER_DEG
    return FRAME.y0 + (geo.ground_at(TERRAIN, lat, lon) - FRAME.base) / FRAME.vscale


def slope_at(x: float, z: float) -> float:
    d = 8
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


# -- the world's own ground (natural), surveyed before a tile is changed ---------------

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


NATURAL: dict = {}
_SOLID: dict = {}


def natural_tile_cache(i, j):
    path = HERE / "natural" / f"{i}_{j}.json"
    if path.exists():
        raw = json.loads(path.read_text())
        return {tuple(map(int, k.split(","))): (tuple(v) if v else None) for k, v in raw.items()}
    return None


def natural(x: int, z: int):
    """(ground, top) of the world's own column: from a built tile's saved record, else from
    this tile's cube survey, else from the saved world as it is."""
    if (x, z) in NATURAL:
        return NATURAL[x, z]
    i, j = tile_of(x, z)
    if 0 <= i < NI and 0 <= j < NJ and (i, j) in done_tiles():
        cache = natural_tile_cache(i, j)
        if cache is not None:
            NATURAL.update(cache)
            if (x, z) in NATURAL:
                return NATURAL[x, z]
    v = read_column(x, z)
    NATURAL[x, z] = v
    return v


def survey_tile(i, j):
    """`bridge cube` over the tile, and the natural ground of each column from it. A tile
    already built keeps the natural ground recorded before it was first changed."""
    x1, z1, x2, z2 = tile_box(i, j)
    rec = natural_tile_cache(i, j)
    if rec is not None:
        NATURAL.update(rec)
    name = f"suzuka-ground-survey-{i}-{j}"
    at = [x1 + TILE // 2, CUBE_Y[0], z2]
    bridge("cube", "--at", *map(str, at), "--facing", "north", "--size", str(TILE), str(CUBE_Y[1] - CUBE_Y[0]),
           str(TILE), "--name", name, check=True)
    from bridge import ledger
    path = Path("out") / f"{ledger.slug(name)}.grid.json"
    _, (w, h, d), cells = load_grid(path)
    cols: dict = {}
    for (r, u, f), b in cells.items():
        if b in AIRS or b.split("[")[0] in AIRS:
            continue
        x, z, y = at[0] + r, at[2] - f, at[1] + u
        c = cols.setdefault((x, z), [None, None])
        if c[1] is None or y > c[1]:
            c[1] = y
        if is_ground(b) and (c[0] is None or y > c[0]):
            c[0] = y
    n = 0
    for x in range(x1, x2 + 1):
        for z in range(z1, z2 + 1):
            if (x, z) in NATURAL:
                continue
            c = cols.get((x, z))
            if c and c[0] is not None:
                NATURAL[x, z] = (c[0], min(c[1], c[0] + 40))
                n += 1
    path.unlink(missing_ok=True)   # the survey is used; the tile's natural record keeps it
    return n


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
    p = SUZ / "ground_done.json"
    if not p.exists():
        return set()
    try:
        return {tuple(v) for v in json.loads(p.read_text())}
    except json.JSONDecodeError:
        return set()


def mark_done(i, j):
    p = SUZ / "ground_done.json"
    done = json.loads(p.read_text()) if p.exists() else []
    if [i, j] not in done:
        done.append([i, j])
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(done))
    tmp.replace(p)


# -- paddies: parcels in staggered rows, each held level ------------------------------

def parcel_of(x, z):
    row = math.floor(z / PADDY_D)
    off = h32(row, 5) % PADDY_W
    col = math.floor((x + off) / PADDY_W)
    return row, col


def parcel_box(row, col):
    off = h32(row, 5) % PADDY_W
    return col * PADDY_W - off, row * PADDY_D, (col + 1) * PADDY_W - off - 1, (row + 1) * PADDY_D - 1


def on_bund(x, z):
    row, col = parcel_of(x, z)
    bx1, bz1, bx2, bz2 = parcel_box(row, col)
    return x == bx1 or z == bz1


_PL = {}


def parcel_level(row, col):
    """(level, flat enough) for a parcel: its centre's height, and whether the ground
    under it is gentle enough to terrace."""
    if (row, col) in _PL:
        return _PL[row, col]
    bx1, bz1, bx2, bz2 = parcel_box(row, col)
    pts = [(bx1, bz1), (bx2, bz1), (bx1, bz2), (bx2, bz2), ((bx1 + bx2) // 2, (bz1 + bz2) // 2)]
    hs = [real_y(*p) for p in pts]
    lvl = math.floor(hs[-1] + 0.5)
    _PL[row, col] = (lvl, max(hs) - min(hs) <= 3.5)
    return _PL[row, col]


def paddy_tone(row, col):
    """Each parcel one tone: brown stubble after the harvest, or green (winter grass, young
    rice, a fallow field)."""
    r = rnd(row, col, 61)
    return "brown" if r < 0.55 else ("green" if r < 0.85 else "moss")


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


_PC = {}
_LOW = {}


def lowness(x, z):
    """Height above the lowest ground within about 160 m: valley floors are near 0."""
    g = 32
    gx, gz = math.floor(x / g), math.floor(z / g)
    if (gx, gz) not in _LOW:
        hs = [real_y((gx + a) * g + 16, (gz + b) * g + 16) for a in range(-5, 6) for b in range(-5, 6)]
        _LOW[gx, gz] = min(hs)
    return real_y(x, z) - _LOW[gx, gz]


def default_cover(x, z, grounds=False):
    """Where the map says nothing: paddies on gentle low ground, wood on the slopes,
    decided parcel by parcel so fields stay whole rectangles. Inside the circuit's grounds
    the flat parts are grass instead of paddies."""
    row, col = parcel_of(x, z)
    if (row, col) not in _PC:
        bx1, bz1, bx2, bz2 = parcel_box(row, col)
        cx, cz = (bx1 + bx2) / 2, (bz1 + bz2) / 2
        flat = parcel_level(row, col)[1] and slope_at(cx, cz) < 0.08 and lowness(cx, cz) < 9
        _PC[row, col] = flat
    if _PC[row, col]:
        return "m" if grounds else "a"
    if grounds and slope_at(x, z) < 0.06:
        return "m"
    return "F"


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
        cover = {}
        for p in MAP["polys"]:
            bx1, bz1, bx2, bz2 = p["bbox"]
            if bx2 < x1 or bx1 > x2 + 1 or bz2 < z1 or bz1 > z2 + 1:
                continue
            for c in scan_fill(p["edges"], x1, z1, x2, z2):
                cover[c] = p["cls"]
        # buildings: level pads where the ground under them is gentle; stands keep the slope
        self.bld = {}
        self.bh = {}
        self.keep = set()
        for b in MAP["buildings"]:
            bx1, bz1, bx2, bz2 = b["bbox"]
            if bx2 < x1 - 2 or bx1 > x2 + 2 or bz2 < z1 - 2 or bz1 > z2 + 2:
                continue
            full = scan_fill(b["edges"], math.floor(bx1) - 1, math.floor(bz1) - 1, math.ceil(bx2) + 1,
                             math.ceil(bz2) + 1)
            if not full:
                continue
            ts = [target(x, z) for x, z in full[::max(1, len(full) // 200)]]
            gentle = max(ts) - min(ts) <= 4
            pad = math.floor(min(ts) + 0.5)
            for c in full:
                if x1 <= c[0] <= x2 and z1 <= c[1] <= z2:
                    if gentle:
                        if c not in self.bld or pad < self.bld[c]:
                            self.bld[c] = pad
                    else:
                        self.keep.add(c)
                    self.bh[c] = max(self.bh.get(c, 0), b["h"])
        for k in MAP["keep"]:
            bx1, bz1, bx2, bz2 = k["bbox"]
            if bx2 < x1 - 2 or bx1 > x2 + 2 or bz2 < z1 - 2 or bz1 > z2 + 2:
                continue
            self.keep.update(scan_fill(k["edges"], x1, z1, x2, z2))
        # the track corridor: distance to the nearest raceway
        self.race = {}
        segs = [s for s in MAP["race"] if not (max(s[0], s[2]) < x1 - 60 or min(s[0], s[2]) > x2 + 60
                                               or max(s[1], s[3]) < z1 - 60 or min(s[1], s[3]) > z2 + 60)]
        for ax, az, bx, bz in segs:
            for x in range(max(x1, math.floor(min(ax, bx)) - 60), min(x2, math.ceil(max(ax, bx)) + 60) + 1):
                for z in range(max(z1, math.floor(min(az, bz)) - 60), min(z2, math.ceil(max(az, bz)) + 60) + 1):
                    d = seg_dist(x + 0.5, z + 0.5, ax, az, bx, bz)
                    if d < self.race.get((x, z), 99):
                        self.race[x, z] = d
        bd = bfs_dist(self.reg, list(self.bld) + list(self.keep), 30)
        self.bdist = bd
        # default cover where the map says nothing
        for x, z in self.cells():
            grounds = cover.get((x, z)) == "C"
            if (x, z) not in cover or grounds:
                if bd.get((x, z), 99) < 22:
                    cover[x, z] = "r"
                elif self.race.get((x, z), 99) < 45:
                    cover[x, z] = "m"
                else:
                    cover[x, z] = default_cover(x, z, grounds)
        # mapped farmland on ground too steep to terrace is grass instead
        for c, v in cover.items():
            if v == "a" and not parcel_level(*parcel_of(*c))[1]:
                cover[c] = "m"
        self.cover = cover
        # ground height: real terrain eased at the edge; paddies level parcel by parcel
        h = {}
        for c in self.cells():
            if cover[c] == "a" and self.race.get(c, 99) >= CORRIDOR:
                lvl = parcel_level(*parcel_of(*c))[0]
                w = edge_weight(*c)
                h[c] = lvl if w >= 1 else target(*c) + (lvl - target(*c)) * w
            else:
                h[c] = target(*c)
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
            rad = r["w"] / 2
            ir = math.ceil(rad)
            centre = polyline_cells(pts)
            best = {}
            for cx, cz in centre:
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
                        if c in self.bld or c in self.keep or self.race.get(c, 99) < CORRIDOR:
                            continue
                        if c not in best or d < best[c][0]:
                            best[c] = (d, cy, r["kind"])
            for c, (d, cy, kind) in best.items():
                old = self.road.get(c)
                if old is None or "Rtp".index(kind) < "Rtp".index(old[1]):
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
                if lo[c] <= hi[c]:
                    y = min(max(y, lo[c]), hi[c])
                else:
                    y = lo[c]
            surf[c] = y
        self.surf = surf
        # water: streams and channels in their beds, ponds at one level
        self.water = {}   # (x, z) -> (water level, bed y)
        self.wkind = {}
        centre_cells = set()
        stream_cells = {}
        for s in MAP["streams"]:
            pts = s["pts"]
            xs = [p[0] for p in pts]
            zs = [p[1] for p in pts]
            if max(xs) < x1 - 5 or min(xs) > x2 + 5 or max(zs) < z1 - 5 or min(zs) > z2 + 5:
                continue
            rad = max(0.6, (s["w"] - 1) / 2)
            ir = math.ceil(rad)
            for cx, cz in polyline_cells(pts):
                centre_cells.add((cx, cz))
                for dx in range(-ir, ir + 1):
                    for dz in range(-ir, ir + 1):
                        if math.hypot(dx, dz) <= rad:
                            stream_cells.setdefault((cx + dx, cz + dz), s["kind"])
        for lk in MAP["lakes"]:
            bx1, bz1, bx2, bz2 = lk["bbox"]
            if bx2 < x1 - 2 or bx1 > x2 + 2 or bz2 < z1 - 2 or bz1 > z2 + 2:
                continue
            full = scan_fill(lk["edges"], math.floor(bx1) - 1, math.floor(bz1) - 1, math.ceil(bx2) + 1,
                             math.ceil(bz2) + 1)
            fs = set(full)
            if not fs:
                continue
            ring = {(x + dx, z + dz) for x, z in full for dx in (-1, 0, 1) for dz in (-1, 0, 1)} - fs
            level = math.floor(min(target(*c) for c in ring) + 0.5) - 1
            area = len(fs)
            depth = 2 if area < 400 else (3 if area < 4000 else 4)
            dist_in = bfs_dist(bbox_int(fs), [c for c in ring], 4)
            for c in full:
                if c in surf and self.allowed_water(c):
                    di = dist_in.get(c, 5)
                    self.water[c] = (level, min(surf[c], level) - min(depth, di))
                    self.wkind[c] = "p"
        for c, kind in stream_cells.items():
            if c not in surf or not self.allowed_water(c) or c in self.water:
                continue
            x, z = c
            nb = [surf.get((x + dx, z + dz)) for dx in (-1, 0, 1) for dz in (-1, 0, 1)]
            nb = [v for v in nb if v is not None]
            lvl = min(nb) - 1
            deep = c in centre_cells and kind == "s"
            self.water[c] = (lvl, lvl - (2 if deep else 1))
            self.wkind[c] = kind
        # no water within 2 of the area's edge: the world's own ground lies past it
        for c in list(self.water):
            if min(c[0] - BX1, BX2 - c[0], c[1] - BZ1, BZ2 - c[1]) < 2:
                del self.water[c]
                self.wkind.pop(c, None)
        self.wdist = bfs_dist(self.reg, [c for c in self.water], 4)
        self.chan = bfs_dist(self.reg, [c for c, k in self.wkind.items() if k == "c"], 1)
        # open water's distance from the shore (lily pads stay off the edge)
        self.shore = bfs_dist(self.reg, [c for c in self.cells() if c not in self.water], 3)
        # wood edge distance (broadleaf at the edges, pine within)
        nonf = [c for c in self.cells() if self.cover.get(c) != "F" or c in self.road or c in self.water
                or c in self.bld]
        self.fdist = bfs_dist(self.reg, nonf, 14)
        self.pdist = bfs_dist(self.reg, [c for c, v in self.road.items()] +
                              [c for c in self.cells() if self.cover.get(c) == "P"], 2)
        return self

    def allowed_water(self, c):
        return c not in self.bld and c not in self.keep and c not in self.road \
            and self.race.get(c, 99) >= CORRIDOR + 3 and self.cover.get(c) != "P"

    def top(self, c):
        """The column's top solid y (the bed for water)."""
        if c in self.water:
            return self.water[c][1]
        return self.surf[c]

    # -- what the surface is made of ----------------------------------------------------

    def surface_block(self, x, z):
        c = (x, z)
        y = self.surf[c]
        if c in self.bld or c in self.keep:
            return "grass_block"
        if self.race.get(c, 99) < CORRIDOR:
            return "grass_block"
        if c in self.road:
            kind = self.road[c][1]
            if kind == "R":
                return "gray_concrete"
            n = rnd(x, z, 31)
            if kind == "t":  # farm track: gravel in the ruts, coarse dirt between
                return "gravel" if n < 0.45 else ("coarse_dirt" if n < 0.85 else "dirt")
            return "dirt_path" if n < 0.7 else "coarse_dirt"
        cov = self.cover.get(c, "F")
        if cov == "P":
            return "gray_concrete"
        if self.chan.get(c, 9) == 1 and c not in self.water:   # concrete-lined irrigation channel
            return "smooth_stone"
        wd = self.wdist.get(c, 9)
        if wd == 1:
            return "mud" if rnd(x, z, 5) < 0.6 else ("packed_mud" if rnd(x, z, 51) < 0.5 else "moss_block")
        if wd == 2 and cov != "a":
            return "packed_mud" if rnd(x, z, 6) < 0.45 else "coarse_dirt"
        if cov == "a":
            return self.paddy_block(x, z)
        if cov == "w":
            v = fbm(x, z, 6, 13)
            return "mud" if v < -0.2 else ("moss_block" if v < 0.25 else "grass_block")
        if cov == "g":
            return "gravel"
        if cov == "k":
            return "andesite" if rnd(x, z, 9) < 0.4 else ("tuff" if rnd(x, z, 19) < 0.3 else "stone")
        if cov == "n":   # mapped sand by the track is a gravel trap past the corridor
            return "gravel" if self.race.get(c, 99) < 80 else "sand"
        if wd == 3:
            return "coarse_dirt" if rnd(x, z, 7) < 0.35 else "grass_block"
        hf = min(1.0, max(0.0, (y - 75) / 60))           # 0 in the valleys, 1 on the hilltops
        near = max(0.0, 1 - self.race.get(c, 200) / 150)  # toward the focal build: lighter, cleaner
        n = fbm(x, z, 18, 3)
        n2 = fbm(x, z, 7, 4)
        if cov == "F":
            v = n - 0.45 * (1 - hf) + 0.2 * near
            if self.fdist.get(c, 99) <= 2 and n2 > -0.2:
                return "grass_block"
            if v < -0.6:
                return "moss_block"
            if n2 > 0.55:
                return "coarse_dirt"
            if rnd(x, z, 11) < 0.04:
                return "rooted_dirt"
            if v > 0.2:
                return "grass_block"
            return "podzol"
        if cov == "s":
            return "coarse_dirt" if n2 > 0.4 else "grass_block"
        # verge, meadow, gardens, the town's grass
        v = n - 0.35 * (1 - hf) + 0.3 * near
        if v < -0.75 and n2 < 0:
            return "moss_block"
        if n2 > 0.65 and near < 0.5:
            return "coarse_dirt"
        return "grass_block"

    def paddy_block(self, x, z):
        if on_bund(x, z):
            return "dirt_path"   # the raised bund between parcels: a worn path
        row, col = parcel_of(x, z)
        tone = paddy_tone(row, col)
        n = vnoise(x, z, 9, row * 31 + col)
        stripe = (x % 2 == 0)    # rows of stubble or seedlings run the parcel's length (z)
        if tone == "brown":      # dark to light: mud, packed mud, coarse dirt, dirt
            if n < -0.45:
                return "mud" if stripe else "packed_mud"
            if n < 0.35:
                return "coarse_dirt" if stripe else "packed_mud"
            return "dirt" if stripe else "coarse_dirt"
        if tone == "moss":
            return "moss_block" if stripe or n < 0 else "grass_block"
        return "grass_block" if stripe or n > -0.3 else "moss_block"

    def plant(self, x, z, surface):
        c = (x, z)
        if c in self.bld or c in self.keep or c in self.road or c in self.water \
                or self.race.get(c, 99) < CORRIDOR + 1:
            return None
        if self.pdist.get(c, 9) <= 1 or self.bdist.get(c, 99) <= 1 or self.wdist.get(c, 9) <= 1:
            return None
        if surface not in ("grass_block", "podzol", "moss_block", "coarse_dirt", "rooted_dirt"):
            return None
        cov = self.cover.get(c, "F")
        r = rnd(x, z, 21)
        if cov == "a":           # paddies stay flat; a little winter grass on the green ones
            if surface == "grass_block" and vnoise(x, z, 5, 26) > 0.35 and r < 0.15:
                return "short_grass"
            return None
        if cov == "F":
            if self.fdist.get(c, 99) <= 6 and r < 0.22 and surface != "moss_block":
                return f"leaf_litter[facing={'north east south west'.split()[h32(x, z, 3) % 4]}," \
                       f"segment_amount={1 + h32(x, z, 4) % 4}]"
            if vnoise(x, z, 9, 22) > 0.2 and r < 0.35:
                return "fern"      # ferns as dark spots, in patches
            if surface == "grass_block" and r < 0.25:
                return "short_grass"
            return None
        if cov == "s":
            if r < 0.08:
                return "bush"
            if r < 0.35 and surface == "grass_block":
                return "short_grass"
            return None
        if cov == "w":
            if self.wdist.get(c, 9) <= 3 and r < 0.06:
                return "firefly_bush"
            if r < 0.4 and surface in ("grass_block", "moss_block"):
                return "tall_grass[half=lower]" if r < 0.12 else "short_grass"
            return None
        if surface != "grass_block" or cov == "P":
            return None
        if self.wdist.get(c, 9) <= 3 and r > 0.97:
            return "firefly_bush"
        # flowers in same-colour patches, muffled by grass around them
        nf = vnoise(x, z, 13, 23)
        if nf > 0.66 and r < 0.22:
            return "oxeye_daisy" if vnoise(x, z, 40, 27) > 0 else "azure_bluet"
        if vnoise(x, z, 6, 24) > 0.0 and r < 0.38:
            return "short_grass"
        return None


def bbox_int(cells):
    xs = [c[0] for c in cells]
    zs = [c[1] for c in cells]
    return min(xs) - 1, min(zs) - 1, max(xs) + 1, max(zs) + 1


# -- trees: trunks first, crowns last ----------------------------------------------------
# The leaf rule: the base leaves sit on a world checkerboard ((x + y + z) even), so they
# touch only diagonally; a shading layer is patched over some of the odd cells, darker in
# the crown's core and on the side away from the sun, lighter (azalea) on the lit outside.

def place_crown(cells_e, centre, kind, wx, wy, wz, leaves):
    """Leaves for a crown at world offset (wx, wy, wz): base on the checkerboard, shading
    patched over, by light and depth."""
    sx, sy, sz = SUN
    if kind == "pine":
        lit_base, dark_base = "spruce_leaves[persistent=true]", "spruce_leaves[persistent=true]"
        shade_lit, shade_dark = "azalea_leaves[persistent=true]", "dark_oak_leaves[persistent=true]"
    else:  # the evergreen broadleaf of a laurel wood: glossy dark green
        lit_base, dark_base = "oak_leaves[persistent=true]", "dark_oak_leaves[persistent=true]"
        shade_lit, shade_dark = "azalea_leaves[persistent=true]", "dark_oak_leaves[persistent=true]"
    cx, cy, cz = centre
    for (dx, dy, dz), e in cells_e.items():
        x, y, z = wx + dx, wy + dy, wz + dz
        ox, oy, oz = dx - cx, dy - cy, dz - cz
        n = math.sqrt(ox * ox + oy * oy + oz * oz) or 1
        lit = (ox * sx + oy * sy + oz * sz) / n > -0.1
        if (x + y + z) % 2 == 0:
            leaves[dx, dy, dz] = lit_base if lit else dark_base
        else:
            patch = vnoise(x, z + 3 * y, 3.0, 91)
            if e < 0.55:
                if patch > -0.35:
                    leaves[dx, dy, dz] = shade_dark
            elif patch > 0.05:
                leaves[dx, dy, dz] = shade_lit if lit else shade_dark


def broadleaf(seed, height, wx, wy, wz, small=False):
    """An evergreen laurel-wood tree (chinquapin, evergreen oak): a short leaning trunk that
    forks into limbs, a broad rounded crown of a few sub-crowns, a dead branch now and then."""
    R = random.Random(seed)
    wood, leaves = {}, {}
    log = "oak_log"
    H = height
    lean = R.uniform(0, 2 * math.pi)
    la = R.uniform(0.05, 0.2)
    lx, lz = math.cos(lean) * la, math.sin(lean) * la
    fork = max(2, int(H * R.uniform(0.35, 0.5)))
    for y in range(0, fork + 1):
        wood[round(lx * y), y, round(lz * y)] = log
    tx, tz = round(lx * fork), round(lz * fork)
    rx = max(2.5, min(6.5, H * R.uniform(0.38, 0.48)))
    ry = rx * R.uniform(0.6, 0.75)
    cy = fork + ry + R.uniform(0.5, 1.5)
    blobs = [(tx, cy, tz, rx * 0.8, ry * 0.85)]
    for k in range(R.randrange(2, 5) if not small else 1):
        a = R.uniform(0, 2 * math.pi)
        d = rx * R.uniform(0.4, 0.7)
        bx, bz = tx + math.cos(a) * d, tz + math.sin(a) * d
        by = cy + R.uniform(-ry * 0.4, ry * 0.25)
        br = rx * R.uniform(0.45, 0.65)
        blobs.append((bx, by, bz, br, br * 0.7))
        # the limb: logs where thick, then a fence at the thin end inside the leaves
        n = int(max(abs(bx - tx), abs(by - fork), abs(bz - tz))) + 1
        for s in range(1, n):
            p = (round(tx + (bx - tx) * s / n), round(fork + (by - fork) * s / n), round(tz + (bz - tz) * s / n))
            horiz = abs(by - fork) < max(abs(bx - tx), abs(bz - tz))
            ax = "x" if abs(bx - tx) >= abs(bz - tz) else "z"
            if s < n * 0.7:
                wood[p] = f"{log}[axis={ax}]" if horiz else log
            elif p not in wood:
                wood[p] = "oak_fence"
    cells = {}
    for bx, by, bz, br, bry in blobs:
        for dx in range(math.floor(bx - br), math.ceil(bx + br) + 1):
            for dy in range(math.floor(by - bry), math.ceil(by + bry) + 1):
                for dz in range(math.floor(bz - br), math.ceil(bz + br) + 1):
                    e = ((dx - bx) / br) ** 2 + ((dy - by) / bry) ** 2 + ((dz - bz) / br) ** 2
                    e += 0.3 * (R.random() - 0.5)
                    if e <= 1:
                        cells[dx, dy, dz] = min(cells.get((dx, dy, dz), 9), e)
    cells = {k: v for k, v in cells.items() if v >= 0.3 and k not in wood}  # hollow core
    place_crown(cells, (tx, cy, tz), "broad", wx, wy, wz, leaves)
    if R.random() < 0.3:   # a dead branch
        y = R.randrange(2, max(3, fork))
        dx, dz = R.choice([(1, 0), (-1, 0), (0, 1), (0, -1)])
        wood[round(lx * y) + dx, y, round(lz * y) + dz] = "oak_fence"
    for dx, dz in R.sample([(1, 0), (-1, 0), (0, 1), (0, -1)], R.randrange(1, 3)):
        wood[dx, 0, dz] = f"{log}[axis={'x' if dx else 'z'}]"
    return wood, leaves


def pine(seed, height, wx, wy, wz):
    """A Japanese red pine: a tall leaning trunk, dark rough bark below and red above, bare
    to two-thirds, then flat layered pads of needles on short limbs and a pad on top."""
    R = random.Random(seed)
    wood, leaves = {}, {}
    H = height
    lean = R.uniform(0, 2 * math.pi)
    la = R.uniform(0.04, 0.16)
    lx, lz = math.cos(lean) * la, math.sin(lean) * la
    for y in range(0, H):
        wood[round(lx * y), y, round(lz * y)] = "spruce_log" if y < H * 0.4 else "mangrove_log"
    tx, tz = round(lx * (H - 1)), round(lz * (H - 1))
    base = int(H * R.uniform(0.55, 0.7))
    pads = [(tx, H, tz, R.uniform(2.2, 3.2))]
    for k in range(R.randrange(2, 5)):
        y = R.randrange(base, H - 1)
        a = R.uniform(0, 2 * math.pi)
        L = R.uniform(1.5, 3.5)
        ox, oz = round(lx * y), round(lz * y)
        px, pz = ox + math.cos(a) * L, oz + math.sin(a) * L
        for s in range(1, int(L) + 1):
            p = (round(ox + math.cos(a) * s), y + (s // 2), round(oz + math.sin(a) * s))
            ax = "x" if abs(math.cos(a)) >= abs(math.sin(a)) else "z"
            wood.setdefault(p, f"mangrove_log[axis={ax}]" if s < L * 0.6 else "spruce_fence")
        pads.append((px, y + L / 2 + 0.6, pz, R.uniform(1.6, 2.8)))
    cells = {}
    for px, py, pz, pr in pads:
        pry = 1.15
        for dx in range(math.floor(px - pr), math.ceil(px + pr) + 1):
            for dy in range(math.floor(py - pry), math.ceil(py + pry) + 1):
                for dz in range(math.floor(pz - pr), math.ceil(pz + pr) + 1):
                    e = ((dx - px) / pr) ** 2 + ((dy - py) / pry) ** 2 + ((dz - pz) / pr) ** 2
                    e += 0.3 * (R.random() - 0.5)
                    if e <= 1 and (dx, dy, dz) not in wood:
                        cells[dx, dy, dz] = min(cells.get((dx, dy, dz), 9), max(e, 0.6))
    place_crown(cells, (tx, H - 1, tz), "pine", wx, wy, wz, leaves)
    if R.random() < 0.4:
        y = R.randrange(3, max(4, base))
        dx, dz = R.choice([(1, 0), (-1, 0), (0, 1), (0, -1)])
        wood[round(lx * y) + dx, y, round(lz * y) + dz] = "spruce_fence"
    return wood, leaves


def tree_for(x, z, kind, cap, base_y):
    seed = h32(x, z, 99)
    R = random.Random(seed)
    H = {"broad": R.randrange(8, 15), "pine": R.randrange(12, 20), "small": R.randrange(5, 8)}[kind]
    if cap:
        H = max(5, min(H, cap))
    if kind == "pine":
        return pine(seed, H, x, base_y, z)
    return broadleaf(seed, H, x, base_y, z, small=(kind == "small"))


def radius_of(kind):
    return {"pine": 4, "broad": 7, "small": 3}[kind]


def tree_sites(p: Plan):
    """Global, seeded tree positions near this tile: (x, z, kind, cap)."""
    out = []
    reach = 8
    gx1 = (p.tx1 - reach) // TREE_GRID
    gx2 = (p.tx2 + reach) // TREE_GRID
    gz1 = (p.tz1 - reach) // TREE_GRID
    gz2 = (p.tz2 + reach) // TREE_GRID
    cands = []
    for gx in range(gx1, gx2 + 1):
        for gz in range(gz1, gz2 + 1):
            x = gx * TREE_GRID + h32(gx, gz, 1) % TREE_GRID
            z = gz * TREE_GRID + h32(gx, gz, 2) % TREE_GRID
            cands.append((x, z, rnd(gx, gz, 3), rnd(gx, gz, 4), "grid"))
    for x, z in MAP["trees"]:
        cands.append((math.floor(x), math.floor(z), 0.0, rnd(math.floor(x), math.floor(z), 5), "map"))
    for x, z, keep, pick, src in cands:
        if not (p.tx1 - reach <= x <= p.tx2 + reach and p.tz1 - reach <= z <= p.tz2 + reach):
            continue
        c = (x, z)
        if not in_box(x, z) or c not in p.surf:
            continue
        cov = p.cover.get(c)
        if src == "grid":
            if cov == "F":
                if keep > 0.9:
                    continue
                hf = min(1.0, max(0.0, (p.surf[c] - 75) / 50))
                e = p.fdist.get(c, 99)
                pine_p = 0.25 + 0.35 * hf + (0.15 if e > 8 else -0.1)   # pines on the ridges
                kind = "pine" if pick < pine_p else "broad"
            elif cov == "s":
                if keep > 0.15:
                    continue
                kind = "small"
            elif cov == "r":
                if keep > 0.05:   # a garden tree now and then
                    continue
                kind = "pine" if pick < 0.4 else "small"
            else:
                continue
        else:
            kind = "pine"
        rad = radius_of(kind)
        if p.race.get(c, 99) < CORRIDOR + rad + 1:
            continue
        if c in p.bld or c in p.keep or p.bdist.get(c, 99) < rad // 2 + 2:
            continue
        if c in p.road or c in p.water or p.wdist.get(c, 9) <= 1 or p.pdist.get(c, 9) <= 1:
            continue
        if cov in ("P", "a"):
            continue
        cap = None
        if p.bdist.get(c, 99) < 30:
            near = [p.bh[b] for b in p.bh if abs(b[0] - x) <= 30 and abs(b[1] - z) <= 30]
            if near:
                cap = max(5, int(max(near) * SCALE_NEAR_BUILDING))
        out.append((x, z, kind, cap))
    return out


# -- writing the tile's cube ---------------------------------------------------------------

def to_local(p: Plan, x, y, z, ybase):
    # facing north: right is +x, forward is -z; origin at the tile's south edge, middle
    return (x - (p.tx1 + TILE // 2), y - ybase, p.tz2 - z)


def relation_mask(p):
    """For a redo: the columns the map's multipolygons (ponds, woods) cover, 8 m round them,
    off the track corridor and off building footprints, so other builders' work is kept."""
    cells = set()
    for rings in MAP["rels"]:
        edges = [e for r in rings for e in r]
        bx1, bz1, bx2, bz2 = bbox_of(edges)
        if bx2 < p.tx1 - 8 or bx1 > p.tx2 + 8 or bz2 < p.tz1 - 8 or bz1 > p.tz2 + 8:
            continue
        inside = scan_fill(edges, p.tx1 - 8, p.tz1 - 8, p.tx2 + 8, p.tz2 + 8)
        if inside:
            d = bfs_dist(p.reg, inside, 8)
            cells.update(c for c in d if p.own(*c))
    return {c for c in cells if p.race.get(c, 99) >= CORRIDOR and c not in p.bld and c not in p.keep
            and p.bdist.get(c, 99) > 2}


def old_tops(i, j):
    """Per column, the highest cell the tile's earlier trunk and crown passes placed."""
    tops = {}
    for name in ("trunks", "crowns"):
        path = TILES / f"{name}_{i}_{j}.grid.json"
        if not path.exists():
            continue
        hdr, size, cells = load_grid(path)
        ox, oy, oz = hdr["origin"]
        for (r, u, f), b in cells.items():
            if b.split("[")[0] in AIRS:
                continue
            c = (ox + r, oz - f)
            tops[c] = max(tops.get(c, -999), oy + u)
    return tops


def build(i, j, redo=False):
    p = Plan(i, j).make()
    mask = relation_mask(p) if redo else None
    tops = old_tops(i, j) if redo else {}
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
                dammed = False
                for n in ((x + 1, z), (x - 1, z), (x, z + 1), (x, z - 1)):
                    if not p.own(*n) and in_box(*n) and tile_of(*n) not in done and n in p.water:
                        dammed = True
                deep = bed < lvl - 1
                if p.wkind.get(c) == "c":
                    ground[x, bed, z] = "smooth_stone"
                else:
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
                if not dammed and p.wkind.get(c) == "p" and p.shore.get(c, 9) >= 3 \
                        and vnoise(x, z, 7, 71) > 0.45 and rnd(x, z, 72) < 0.35:
                    plants[x, lvl + 1, z] = "lily_pad"
            else:
                blk = p.surface_block(x, z)
                ground[x, s, z] = blk
                under = "stone" if blk in ("gray_concrete", "andesite", "stone", "tuff", "smooth_stone") else \
                    ("sandstone" if blk == "sand" else "dirt")
                for k in range(1, thick):
                    ground[x, s - k, z] = under if k <= 3 else "stone"
                clear_from = s + 1
                pl = p.plant(x, z, blk)
                if pl:
                    plants[x, s + 1, z] = pl
                    if pl.startswith("tall_grass"):
                        plants[x, s + 2, z] = "tall_grass[half=upper]"
            ntop = nat[1] if nat else clear_from - 1
            ntop = max(ntop, tops.get(c, -999))   # a redo clears the old trees too
            for y in range(clear_from, max(ntop, s) + 1):
                ground.setdefault((x, y, z), "air")
    # trees: global sites, cells kept inside this tile, above the ground, off pads
    for tx, tz, kind, cap in tree_sites(p):
        base = p.surf[tx, tz] + 1
        wood, leaves = tree_for(tx, tz, kind, cap, base)
        for part, out in ((wood, trunks), (leaves, crowns)):
            for (dx, dy, dz), b in part.items():
                x, y, z = tx + dx, base + dy, tz + dz
                c = (x, z)
                if not p.own(x, z) or c in p.bld or c in p.keep or p.race.get(c, 99) < CORRIDOR:
                    continue
                if c in p.road and y <= p.surf.get(c, 0) + 4:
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
    for k in list(plants):   # tall grass keeps both halves or neither
        if k not in plants:
            continue
        b = plants[k]
        if b.endswith("half=lower]") and plants.get((k[0], k[1] + 1, k[2]), "") != "tall_grass[half=upper]":
            del plants[k]
        elif b.endswith("half=upper]") and plants.get((k[0], k[1] - 1, k[2]), "") != "tall_grass[half=lower]":
            del plants[k]
    if mask is not None:
        for part in (ground, plants, trunks, crowns):
            for k in [k for k in part if (k[0], k[2]) not in mask]:
                del part[k]
        dams = [d for d in dams if (d[0], d[2]) in mask]
    for k in trunks:
        ground.pop(k, None)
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


# -- the protocol for one tile ------------------------------------------------------------

def generate_chunks(i, j):
    x1, z1, x2, z2 = tile_box(i, j)
    x1, z1, x2, z2 = x1 - 32, z1 - 32, x2 + 32, z2 + 32
    bridge("cmd", f"forceload add {x1} {z1} {x2} {z2}", check=True)
    pts = [(x1, z1), (x2, z1), (x1, z2), (x2, z2), ((x1 + x2) // 2, (z1 + z2) // 2)]
    for _ in range(90):
        ok = all("passed" in bridge("cmd", f"execute if loaded {x} 0 {z}").stdout for x, z in pts)
        if ok:
            break
        time.sleep(2)
    time.sleep(1)
    bridge("cmd", f"forceload remove {x1} {z1} {x2} {z2}")
    bridge("cmd", "save-all flush")
    global _world
    _world = None  # read the fresh save
    _SOLID.clear()


def put_and_check(path: Path, origin, say):
    at = [str(v) for v in origin]
    rel = str(Path("app") / path)
    r = bridge("put", rel, "--at", *at, "--facing", "north", "--say", say, "--by", BY)
    if r.returncode:
        print(r.stdout[-1500:], r.stderr[-1500:])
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


def do_tile(i, j, dry=False, redo=False):
    t0 = time.time()
    say = f"Suzuka: ground tile {i},{j}"
    if not dry:
        status(f"Ground tile {i},{j}")
        generate_chunks(i, j)
    n = survey_tile(i, j)
    p, ground, plants, trunks, crowns, dams, natural_rec = build(i, j, redo)
    if redo:
        natural_rec = None   # keep the record made before the first build
        say = f"Suzuka: ground redo tile {i},{j}"
        if not ground:
            print(f"tile {i},{j}: redo touches nothing", flush=True)
            return
    if not ground:
        print(f"tile {i},{j}: outside the area")
        if not dry:
            mark_done(i, j)
        return
    if natural_rec is not None:
        (HERE / "natural").mkdir(parents=True, exist_ok=True)
        (HERE / "natural" / f"{i}_{j}.json").write_text(json.dumps(natural_rec))
    tag = "redo_" if redo else ""
    g1 = TILES / f"{tag}ground_{i}_{j}.grid.json"
    g2 = TILES / f"{tag}trunks_{i}_{j}.grid.json"
    g3 = TILES / f"{tag}crowns_{i}_{j}.grid.json"
    T = "Suzuka redo" if redo else "Suzuka"
    o1 = write_grid(p, ground, f"{T} ground {i} {j}", g1)
    o2 = write_grid(p, trunks, f"{T} trunks {i} {j}", g2) if trunks else None
    o3 = write_grid(p, {**crowns, **plants}, f"{T} crowns {i} {j}", g3) if crowns or plants else None
    surf = [p.surf[c] for c in p.surf if p.own(*c)]
    info = (f"tile {i},{j}: y {min(surf)}..{max(surf)}, surveyed {n}, {len(ground)} ground, {len(trunks)} wood, "
            f"{len(crowns)} leaves, {len(plants)} plants, {len(dams)} dams; plan {time.time() - t0:.0f}s")
    print(info, flush=True)
    if dry:
        return
    res = [put_and_check(g1, o1, say)]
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
    osm = {f["id"]: f for f in json.load(open("out/geo/suzuka.osm.json"))["features"]}
    ids = json.load(open("out/geo/suzuka.lap.json"))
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


def plan_picture(step=4):
    """A top-down picture of the planned cover over the whole plot (no world read)."""
    from bridge.survey import png
    colours = {"F": (40, 70, 35), "a": (150, 120, 70), "m": (110, 160, 80), "r": (170, 160, 140),
               "P": (110, 110, 110), "s": (90, 120, 60), "w": (80, 110, 100), "n": (220, 210, 150),
               "k": (120, 120, 120), "g": (140, 140, 130)}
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
            cl = cover.get((x, z))
            if cl is None or cl == "C":
                cl = default_cover(x, z, cl == "C")
            col = colours[cl]
            if cl == "a":
                tone = paddy_tone(*parcel_of(x, z))
                col = (150, 120, 70) if tone == "brown" else (120, 170, 80)
            y = real_y(x, z)
            sh = (real_y(x - 4, z - 4) - y) * 6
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
    for lk in MAP["lakes"]:
        for c in scan_fill(lk["edges"], BX1, BZ1, BX2, BZ2):
            if (c[0] - BX1) % step == 0 and (c[1] - BZ1) % step == 0:
                rows[(c[1] - BZ1) // step][(c[0] - BX1) // step] = (50, 90, 200)
    out = Path("out") / "suzuka-ground-plan.png"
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
    elif cmd == "redo":   # done tiles a multipolygon touches, then on with the loop
        hit = []
        for t in sorted(done_tiles()):
            x1, z1, x2, z2 = tile_box(*t)
            for rings in MAP["rels"]:
                bx1, bz1, bx2, bz2 = bbox_of([e for r in rings for e in r])
                if not (bx2 < x1 - 8 or bx1 > x2 + 8 or bz2 < z1 - 8 or bz1 > z2 + 8):
                    hit.append(t)
                    break
        print(f"redo {hit}", flush=True)
        for t in hit:
            try:
                do_tile(*t, redo=True)
            except Exception as e:
                print(f"redo {t} FAILED: {e!r}", flush=True)
        sys.argv = sys.argv[:1] + ["loop"]
        main()
        return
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
