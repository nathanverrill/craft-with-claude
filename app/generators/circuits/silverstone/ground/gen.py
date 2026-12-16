#!/usr/bin/env python3
"""Silverstone, the ground: any 128 x 128 tile of the GBR plot, in synn0's way.

Run from app/:
    python3 builds/silverstone/ground/gen.py order            # the tiles, lap first
    python3 builds/silverstone/ground/gen.py tile I J [--dry]  # one tile: chunks, read, grids, put, compare, done
    python3 builds/silverstone/ground/gen.py loop [N]          # the next N tiles not done yet (restart-safe)
    python3 builds/silverstone/ground/gen.py plan I J [I2 J2]  # a top-down picture of the planned ground

Purpose: the land Silverstone sits in. A WW2 bomber airfield on the Northamptonshire and
Buckinghamshire border, turned into a race estate: flat, open, a little windswept, ringed
by hedged farmland and the old forests (Whittlebury and Chapel Copse east, Hazelborough
west). References: the aerial photos (pale concrete hard standing with bay lines, mown
infield grass with worn desire lines, wheat with tramlines, dark broadleaf woods).

Composition: the Wing and the Hamilton Straight are the focal point. The ground is quiet
and graded by value: pale concrete and clean mown verges by the lap (the bright stage),
mid-value crop fields in hedged parcels around it, and dark woods at the edges (the
vignette that frames it). One big wood mass (east), one small (west): asymmetric.
Statement trees are few: lone hedgerow oaks.

Passes per tile (each put as soon as written):
  1. ground: the real terrain filled solid down to the world's own ground (at least 6
     thick), cleared above; land cover; fields parcel by parcel; the old airfield's
     concrete; lakes, ponds, streams and marsh; roads, car parks; level pads under buildings;
  2. trunks and limbs;
  3. crowns (dark inside and below, light on the sunny south-west), hedges and their
     field gates, crops and ground plants.

Map data (c) OpenStreetMap contributors (ODbL); terrain from the Tilezen joerd sources;
aerial reference Imagery (c) Esri, Maxar, Earthstar Geographics (looked at, never placed).
"""

import contextlib
import json
import math
import os
import pickle
import random
import re
import subprocess
import sys
import time
import traceback
from pathlib import Path

sys.path.insert(0, os.getcwd())
from bridge import geo  # noqa: E402
from bridge.cube import to_grid  # noqa: E402

SLUG = "silverstone"
NAME = "Silverstone"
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
ESTATE = 110 / S                     # mown estate grass within this of any raceway (where unmapped)
SHELL = 6                            # least thickness of the ground
DEEP = 40                            # fill solid down to the world's own ground, at most this deep
TREE_GRID = max(3, round(7 / S))     # one wood tree per 7 x 7 m, jittered
FIELD = round(230 / S)               # field sites, jittered: irregular enclosure fields
HEDGE_TREE = round(55 / S)           # about one hedgerow tree per 55 m of hedge
SCALE_NEAR_BUILDING = 0.8            # a tree within 30 m of a building is at most this x its height
SUN = (-0.35, 0.75, 0.55)            # light from the south-west and above (x east, y up, z south)
ROOT = Path(os.getcwd()).parent      # repo root: bridge commands run from there
BY = "synn0-silverstone"
CONCRETE_PARKS = {4859900, 4859976, 4859977, 4859979}   # Car Parks 49 and 50: the old hard standing
RUNWAY_W = 30 / S                    # the runway remnant's width (guessed; WW2 runways were 46 m)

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


def bridge(*args) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, "-m", "bridge", *args], cwd=ROOT, capture_output=True, text=True)


def status(text: str = "") -> None:
    try:
        bridge("status", "agent", BY, *([text] if text else []))
    except Exception:
        pass


def log(msg: str) -> None:
    print(time.strftime("%H:%M:%S ") + msg, flush=True)


# -- the server: one connection, waited for across restarts ------------------------------

_rcon = None


def rcon():
    global _rcon
    if _rcon is None:
        from bridge.common import load_env, connect
        load_env()
        _rcon = connect()
        _rcon.sock.settimeout(120)
    return _rcon


def cmd(c: str) -> str:
    global _rcon
    try:
        return rcon().command(c)
    except Exception:
        try:
            if _rcon:
                _rcon.close()
        except Exception:
            pass
        _rcon = None
        raise


def wait_server(limit=4 * 3600):
    """Block until the server answers (a restart takes a few minutes)."""
    t0, said = time.time(), False
    while True:
        try:
            if "players online" in cmd("list"):
                if said:
                    log("server is back")
                    time.sleep(20)   # let it settle after a restart
                    release_leftovers()
                return
        except Exception:
            pass
        if not said:
            log("server not answering: waiting")
            said = True
        if time.time() - t0 > limit:
            raise SystemExit("server down too long")
        time.sleep(20)


HELD = HERE / "held.json"     # chunks this program force-loaded, so a crash or restart can release them


def _held_load():
    try:
        return {tuple(c) for c in json.loads(HELD.read_text())}
    except Exception:
        return set()


def _held_save(s):
    HELD.write_text(json.dumps(sorted(s)))


def release_leftovers():
    left = _held_load()
    for cx, cz in sorted(left):
        try:
            cmd(f"forceload remove {cx * 16} {cz * 16}")
        except Exception:
            return
    _held_save(set())


@contextlib.contextmanager
def held(x1, z1, x2, z2):
    """Hold every chunk of the box loaded; release only the chunks added here."""
    from bridge.placing import FORCED
    chunks = {(cx, cz) for cx in range(x1 >> 4, (x2 >> 4) + 1) for cz in range(z1 >> 4, (z2 >> 4) + 1)}
    before = {(int(a), int(b)) for a, b in FORCED.findall(cmd("forceload query"))}
    added = sorted(chunks - before)
    _held_save(_held_load() | set(added))
    for cx, cz in added:
        cmd(f"forceload add {cx * 16} {cz * 16}")
    probe = sorted(chunks)[:: max(1, len(chunks) // 12)] + [max(chunks), min(chunks)]
    for _ in range(300):
        if all(cmd(f"execute if loaded {cx * 16} 64 {cz * 16}").startswith("Test passed") for cx, cz in probe):
            break
        time.sleep(2)
    else:
        raise RuntimeError("chunks did not load")
    try:
        yield
    finally:
        try:
            for cx, cz in added:
                cmd(f"forceload remove {cx * 16} {cz * 16}")
            _held_save(_held_load() - set(added))
        except Exception:
            pass   # the server went away: release_leftovers() does it when it is back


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


# cover classes: P asphalt car park, Q grass car park, C old airfield concrete, F wood,
# s scrub, w marsh, k keep clear (gravel traps and run-off, the track builder's), a fields,
# m meadow and pasture, g mown grass, r yards, b the estate's verges (default only)
COVER = [  # (test, class); smaller polygons paint over larger ones
    (lambda t: t.get("landuse") == "forest" or t.get("natural") in ("wood", "tree_group"), "F"),
    (lambda t: t.get("natural") in ("scrub", "heath"), "s"),
    (lambda t: t.get("natural") == "wetland" or (t.get("natural") == "water" and t.get("intermittent") == "yes"), "w"),
    (lambda t: t.get("natural") in ("sand", "shingle", "bare_rock"), "k"),
    (lambda t: t.get("landuse") == "farmland", "a"),
    (lambda t: t.get("landuse") == "meadow", "m"),
    (lambda t: t.get("landuse") in ("grass", "village_green") or t.get("natural") == "grassland"
     or t.get("leisure") in ("golf_course", "pitch", "park", "garden", "track"), "g"),
    (lambda t: t.get("landuse") in ("residential", "farmyard", "industrial", "retail", "construction",
                                    "cemetery", "allotments")
     or t.get("leisure") in ("sports_centre", "playground"), "r"),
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
            if len(pts) > 3 and t.get("building") not in ("roof",):
                e = edges_of(pts)
                bottom, top = geo.height(t)
                buildings.append({"id": f["id"], "edges": e, "bbox": bbox_of(e), "h": top})
            continue
        if t.get("highway") == "raceway" and len(pts) > 1:
            p = [W(*q) for q in pts]
            race += [(a[0], a[1], b[0], b[1]) for a, b in zip(p, p[1:])]
            continue
        if t.get("aeroway") == "runway" and len(pts) > 1:
            roads.append({"kind": "C", "w": RUNWAY_W * S, "pts": [W(*q) for q in pts]})
            continue
        if t.get("amenity") == "parking" and len(pts) > 3:
            a = area_of(pts)
            if f["id"] in CONCRETE_PARKS:
                cls = "C"
            elif t.get("surface") == "grass" or (a > 10000 and t.get("name") != "Paddock" and not t.get("surface")):
                cls = "Q"      # race-week car parks on grass
            else:
                cls = "P"
            e = edges_of(pts)
            polys.append({"cls": cls, "edges": e, "bbox": bbox_of(e), "area": a, "surface": t.get("surface")})
            continue
        if t.get("highway") in PAVED or t.get("highway") in TRACKS:
            if t.get("bridge") in (None, "no") and t.get("tunnel") in (None, "no") and t.get("area") != "yes" \
                    and len(pts) > 1:
                hw = t["highway"]
                width = geo.metres(t.get("width"))
                if hw in PAVED:
                    width = min(12.0 if hw.startswith("trunk") else 9.0, max(4.0, width or PAVED[hw]))
                    if hw == "service" and t.get("service") in ("parking_aisle", "driveway"):
                        width = 4.0
                    kind = "R" if t.get("surface") not in ("gravel", "fine_gravel", "dirt", "ground", "unpaved",
                                                         "compacted", "grass", "sand") else "t"
                else:
                    width = TRACKS[hw]
                    kind = "t" if hw in ("track", "pedestrian") else "p"
                    if t.get("surface") in ("asphalt", "concrete", "paving_stones", "paved"):
                        kind = "q"   # paved footway: a quiet stone path
                    if t.get("surface") == "grass":
                        continue
                roads.append({"kind": kind, "w": width, "pts": [W(*q) for q in pts]})
            continue
        if t.get("waterway") in ("stream", "river", "ditch", "drain", "canal") and t.get("tunnel") in (None, "no", "") \
                and len(pts) > 1:
            ww = t["waterway"]
            width = geo.metres(t.get("width")) or {"river": 6.0, "canal": 4.0, "stream": 2.0}.get(ww, 1.2)
            streams.append({"w": width, "pts": [W(*q) for q in pts],
                            "dry": ww in ("ditch", "drain") or t.get("intermittent") == "yes"})
            continue
        if t.get("natural") == "water" and t.get("intermittent") != "yes" and len(pts) > 3:
            e = edges_of(pts)
            lakes.append({"edges": e, "bbox": bbox_of(e), "id": f["id"]})
            continue
        if t.get("natural") == "tree" and f["kind"] == "node":
            trees.append(W(*pts[0]))
            continue
        if t.get("natural") == "tree_row" and len(pts) > 1:
            p = [W(*q) for q in pts]
            for a, b in zip(p, p[1:]):
                n = max(1, int(math.dist(a, b) / (9 / S)))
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
                                  "area": (bx[2] - bx[0]) * (bx[3] - bx[1])})
                    break
            continue
        for test, cls in COVER:
            if test(t) and len(pts) > 3:
                e = edges_of(pts)
                polys.append({"cls": cls, "edges": e, "bbox": bbox_of(e), "area": area_of(pts),
                              "surface": t.get("surface")})
                break
    polys.sort(key=lambda p: -p["area"])
    lap = [W(*q) for q in json.load(open(f"out/geo/{SLUG}.lap_points.json"))]
    data = {"polys": polys, "buildings": buildings, "race": race, "roads": roads, "streams": streams,
            "lakes": lakes, "trees": trees, "rows": rows, "hedges": hedges,
            "lap": [(a[0], a[1], b[0], b[1]) for a, b in zip(lap, lap[1:] + lap[:1])]}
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


# -- fields: irregular enclosure parcels (jittered Voronoi), one crop each -----------------

CROPS = [("wheat", 0.30), ("stubble", 0.22), ("ley", 0.16), ("pasture", 0.20), ("ploughed", 0.07),
         ("beans", 0.05)]


def field_site(gx, gz):
    return (gx * FIELD + FIELD * (0.15 + 0.7 * rnd(gx, gz, 81)),
            gz * FIELD + FIELD * (0.15 + 0.7 * rnd(gx, gz, 82)))


def field_of(x, z):
    """(parcel id, distance to its boundary) for a cell."""
    gx, gz = math.floor(x / FIELD), math.floor(z / FIELD)
    best = []
    for a in (-1, 0, 1):
        for b in (-1, 0, 1):
            sx, sz = field_site(gx + a, gz + b)
            best.append(((x + 0.5 - sx) ** 2 + (z + 0.5 - sz) ** 2, (gx + a, gz + b), (sx, sz)))
    best.sort()
    (d1, p1, s1), (d2, p2, s2) = best[0], best[1]
    # distance to the bisector between the two nearest sites
    dx, dz = s2[0] - s1[0], s2[1] - s1[1]
    L = math.hypot(dx, dz) or 1
    edge = (d2 - d1) / (2 * L)
    return p1, edge, p2


def crop_of(pid):
    r = rnd(pid[0], pid[1], 61)
    for name, w in CROPS:
        if r < w:
            return name
        r -= w
    return CROPS[-1][0]


def rows_along(pid, x, z):
    a = rnd(pid[0], pid[1], 63) * math.pi
    # most fields are drilled along their long side; a random angle reads well from above
    return x * math.cos(a) + z * math.sin(a)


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
        # inside the lap's loop: the infield
        infield = set(scan_fill(MAP["lap"], x1, z1, x2, z2))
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
        # distance (every 8 blocks, blended) farther out
        self.race = {}
        reach = 60
        far = int(ESTATE) + 60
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
        # where the map says nothing: yards round buildings, the estate's mown verges near
        # the lap and inside it, else farmland in hedged fields
        for x, z in self.cells():
            cv = cover.get((x, z))
            if cv is not None:
                continue
            if bd.get((x, z), 99) < 12:
                cover[x, z] = "r"
            elif (x, z) in infield or self.rdist(x, z) < ESTATE + 30 * vnoise(x, z, 70, 8):
                cover[x, z] = "b"
            else:
                cover[x, z] = "a"
        self.cover = cover
        # fields: parcel and distance to its hedge
        self.field = {}
        for c in self.cells():
            if cover[c] == "a":
                self.field[c] = field_of(*c)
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
            if max(xs) < x1 - 20 or min(xs) > x2 + 20 or max(zs) < z1 - 20 or min(zs) > z2 + 20:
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
                if old is None or "CRqtp".index(kind) < "CRqtp".index(old[1]):
                    self.road[c] = (cy, kind)
        for c, (cy, kind) in self.road.items():
            if kind in "CR" and c not in fixed:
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
        # water: streams in their beds (ditches dry in summer), lakes and ponds at one level,
        # small pools in the marsh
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
        # marsh pools: one deep, never at the marsh's edge
        marsh = [c for c in self.cells() if cover.get(c) == "w" and self.allowed_water(c)]
        mset = set(marsh)
        for c in marsh:
            x, z = c
            if vnoise(x, z, 9, 91) > 0.25 and all((x + a, z + b) in mset for a in (-2, 0, 2) for b in (-2, 0, 2)):
                lvl = min(surf.get((x + a, z + b), surf[c]) for a in (-1, 0, 1) for b in (-1, 0, 1)) - 0
                self.water[c] = (lvl, lvl - 1)
        self.ditch = {c for c in self.ditch if c in surf and c not in self.water and self.allowed_water(c)}
        for c in self.ditch:
            surf[c] -= 1
        # no water within 2 of the area's edge: the world's own ground lies past it
        for c in list(self.water):
            if min(c[0] - BX1, BX2 - c[0], c[1] - BZ1, BZ2 - c[1]) < 2:
                del self.water[c]
        # water must sit below every dry neighbour's surface, or it would spill
        changed = True
        while changed:
            changed = False
            for c in list(self.water):
                lvl, bed = self.water[c]
                x, z = c
                for n in ((x + 1, z), (x - 1, z), (x, z + 1), (x, z - 1)):
                    if n in self.water or n not in surf:
                        continue
                    if surf[n] < lvl:
                        del self.water[c]
                        changed = True
                        break
        self.wdist = bfs_dist(self.reg, list(self.water), 4)
        # wood edge distance (birch and hawthorn at the edges, dense inside)
        nonf = [c for c in self.cells() if self.cover.get(c) != "F" or c in self.road or c in self.water
                or c in self.bld]
        self.fdist = bfs_dist(self.reg, nonf, 14)
        # distance to paved things (breathing room for plants)
        self.pdist = bfs_dist(self.reg, [c for c, v in self.road.items()] +
                              [c for c in self.cells() if self.cover.get(c) in ("P", "C")], 2)
        # concrete edges: where the hard standing meets grass, it cracks and greens over
        self.cedge = bfs_dist(self.reg, [c for c in self.cells() if not self.is_concrete(c)], 2)
        # hedges: along field boundaries and mapped hedge lines
        self.hedge = set()
        for c, (pid, edge, other) in self.field.items():
            if edge < 0.75 and self.hedge_ok(c):
                self.hedge.add(c)
        for line in MAP["hedges"]:
            xs = [q[0] for q in line]
            zs = [q[1] for q in line]
            if max(xs) < x1 - 2 or min(xs) > x2 + 2 or max(zs) < z1 - 2 or min(zs) > z2 + 2:
                continue
            for c in polyline_cells(line):
                if x1 <= c[0] <= x2 and z1 <= c[1] <= z2 and self.hedge_ok(c):
                    self.hedge.add(c)
        # field gates: one gap per pair of fields, near the middle of their shared hedge
        self.gate = {}
        for c in list(self.hedge):
            if c not in self.field:
                continue
            pid, edge, other = self.field[c]
            a, b = sorted([pid, other])
            if h32(a[0], a[1], b[0], b[1], 7) % 3 == 0:
                continue
            sa, sb = field_site(*a), field_site(*b)
            mx, mz = (sa[0] + sb[0]) / 2, (sa[1] + sb[1]) / 2
            if math.hypot(c[0] + 0.5 - mx, c[1] + 0.5 - mz) < 1.6:
                face = "east" if abs(sb[0] - sa[0]) >= abs(sb[1] - sa[1]) else "south"
                self.gate[c] = face
        return self

    def hedge_ok(self, c):
        return c in self.surf and c not in self.bld and c not in self.road and c not in self.water \
            and self.race.get(c, 999) >= CORRIDOR + 1 and self.bdist.get(c, 99) >= 2 \
            and self.cover.get(c) not in ("P", "C", "Q", "k", "w") and c not in self.ditch

    def is_concrete(self, c):
        return self.cover.get(c) == "C" and c not in self.road or (c in self.road and self.road[c][1] == "C")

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
            and self.cover.get(c) not in ("P", "C", "Q")

    def top(self, c):
        """The column's top solid y (the bed for water)."""
        if c in self.water:
            return self.water[c][1]
        return self.surf[c]

    # -- what the surface is made of ----------------------------------------------------

    def concrete(self, x, z):
        """The old airfield's concrete: pale, weathered in broad blotches, cracked and
        greening where it meets the grass."""
        if self.cedge.get((x, z), 9) <= 1 and rnd(x, z, 51) < 0.35:
            return "moss_block" if rnd(x, z, 52) < 0.4 else "gravel"
        v = fbm(x, z, 26, 53)
        if v > 0.42:
            return "andesite" if rnd(x, z, 54) < 0.7 else "stone"
        if v < -0.5:
            return "smooth_stone"
        if (x % 7 == 0 or z % 7 == 0) and rnd(x, z, 55) < 0.08:
            return "stone"           # a joint between slabs, here and there
        return "light_gray_concrete"

    def surface_block(self, x, z):
        c = (x, z)
        if c in self.bld:
            return "grass_block"
        if self.race.get(c, 999) < CORRIDOR:
            return "grass_block"
        if c in self.road:
            kind = self.road[c][1]
            n = rnd(x, z, 31)
            if kind == "C":
                return self.concrete(x, z)
            if kind == "R":
                return "gray_concrete"
            if kind == "q":
                return "andesite" if n < 0.85 else "stone"
            if kind == "t":  # farm track: two ruts, grass between
                return "coarse_dirt" if n < 0.5 else ("gravel" if n < 0.72 else "grass_block")
            return "dirt_path" if n < 0.75 else "coarse_dirt"
        cov = self.cover.get(c, "a")
        if cov == "C":
            return self.concrete(x, z)
        if cov == "P":
            s = self.csurf.get(c)
            if s in ("gravel", "fine_gravel", "unpaved", "compacted", "ground", "dirt"):
                return "gravel" if rnd(x, z, 32) < 0.7 else "coarse_dirt"
            return "gray_concrete"
        if cov == "Q":   # a grass car park: worn lanes 20 m apart
            if (x + z // 3) % 20 in (0, 1) and vnoise(x, z, 12, 56) > -0.3:
                return "coarse_dirt" if rnd(x, z, 57) < 0.6 else "rooted_dirt"
            return "grass_block"
        if c in self.ditch:
            return "packed_mud" if rnd(x, z, 33) < 0.6 else "coarse_dirt"
        wd = self.wdist.get(c, 9)
        if cov == "w":
            v = vnoise(x, z, 6, 58)
            return "moss_block" if v > 0.1 else ("mud" if v > -0.35 else "grass_block")
        if wd == 1:
            return "mud" if rnd(x, z, 5) < 0.5 else ("moss_block" if rnd(x, z, 8) < 0.5 else "coarse_dirt")
        if wd == 2:
            return "packed_mud" if rnd(x, z, 6) < 0.3 else "grass_block"
        n = fbm(x, z, 20, 3)
        n2 = fbm(x, z, 7, 4)
        if cov == "a":
            pid, edge, _ = self.field[c]
            if edge < 3.0:
                return "grass_block"      # the field margin
            crop = crop_of(pid)
            along = math.floor(rows_along(pid, x, z))
            if crop == "wheat":
                return "coarse_dirt" if along % 24 in (0, 2) else "farmland[moisture=0]"
            if crop == "stubble":
                return "coarse_dirt" if n2 > 0.2 else ("rooted_dirt" if n2 < -0.5 else "grass_block")
            if crop == "beans":
                return "farmland[moisture=0]" if along % 3 else "coarse_dirt"
            if crop == "ploughed":
                return "coarse_dirt" if along % 2 else ("rooted_dirt" if rnd(x, z, 37) < 0.5 else "packed_mud")
            return "grass_block"          # ley and pasture
        if cov == "F":
            if self.fdist.get(c, 99) <= 2 and n2 > -0.2:
                return "grass_block"
            if n < -0.45:
                return "podzol"
            if n2 > 0.55:
                return "coarse_dirt"
            if rnd(x, z, 11) < 0.05:
                return "rooted_dirt"
            return "grass_block"
        if cov == "s":
            return "coarse_dirt" if n2 > 0.45 else "grass_block"
        if cov == "k":
            return "grass_block"
        if cov == "b":
            # the infield: mown grass, with worn desire lines far from the track
            if self.rdist(x, z) > CORRIDOR + 15 and abs(vnoise(x, z, 45, 59)) < 0.035:
                return "coarse_dirt" if rnd(x, z, 60) < 0.55 else "grass_block"
            return "grass_block"
        if cov == "m" and n2 > 0.6:
            return "coarse_dirt"
        return "grass_block"

    def plant(self, x, z, surface):
        """Ground plants as [(dy, block)], dy 1 = the cell above the surface."""
        c = (x, z)
        if c in self.water:
            lvl, bed = self.water[c]
            if self.cover.get(c) in ("w",) or (self.wdist.get(c, 9) == 0 and lvl - bed == 1):
                if rnd(x, z, 64) < 0.18 and vnoise(x, z, 7, 65) > 0.0:
                    return [(lvl - self.surf[c] + 1, "lily_pad")]
            return None
        if c in self.bld or c in self.road or self.race.get(c, 999) < CORRIDOR + 1 or c in self.hedge:
            return None
        if self.pdist.get(c, 9) <= 1 or self.bdist.get(c, 99) <= 1:
            return None
        cov = self.cover.get(c, "a")
        if cov in ("k", "P", "C", "Q"):
            return None
        r = rnd(x, z, 21)
        if cov == "a":
            pid, edge, _ = self.field[c]
            crop = crop_of(pid)
            if edge < 3.0:   # margin: grass, poppies and oxeye daisies in patches
                if surface != "grass_block":
                    return None
                nf = vnoise(x, z, 8, 66)
                if nf > 0.55 and r < 0.35:
                    return [(1, "poppy" if vnoise(x, z, 30, 67) > 0 else "oxeye_daisy")]
                if r < 0.06:
                    return [(1, "tall_grass[half=lower]"), (2, "tall_grass[half=upper]")]
                return [(1, "short_grass")] if r < 0.6 else None
            if crop == "wheat" and surface.startswith("farmland"):
                return [(1, "wheat[age=7]")]
            if crop == "beans" and surface.startswith("farmland"):
                return [(1, "potatoes[age=7]")]
            if crop == "stubble":
                along = math.floor(rows_along(pid, x, z))
                if along % 31 == 15 and h32(x // 11, z // 11, pid[0], pid[1]) % 3 == 0 and rnd(x, z, 68) < 0.5:
                    return [(1, "hay_block")]   # round bales left on the stubble
                if surface in ("grass_block", "coarse_dirt") and r < 0.45:
                    return [(1, "short_dry_grass")]
                return None
            if crop == "ley" and surface == "grass_block":
                return [(1, "short_grass")] if r < 0.55 else None
            if crop == "pasture" and surface == "grass_block":
                nf = vnoise(x, z, 10, 69)
                if nf > 0.6 and r < 0.3:
                    return [(1, "dandelion")]          # buttercups, in drifts
                if nf < -0.65 and r < 0.2:
                    return [(1, "oxeye_daisy")]
                return [(1, "short_grass")] if r < 0.3 else None
            return None
        if surface not in ("grass_block", "podzol", "coarse_dirt", "rooted_dirt", "moss_block", "mud"):
            return None
        if cov == "w":
            if surface == "mud":
                return None
            if r < 0.25:
                return [(1, "tall_grass[half=lower]"), (2, "tall_grass[half=upper]")]
            if r < 0.5:
                return [(1, "short_grass")] if surface != "moss_block" else [(1, "moss_carpet")]
            return None
        if self.wdist.get(c, 9) == 1:
            if r < 0.3 and surface in ("grass_block", "moss_block"):
                return [(1, "tall_grass[half=lower]"), (2, "tall_grass[half=upper]")]
            return None
        if cov == "F":
            if r < 0.28 and surface != "moss_block":
                return [(1, f"leaf_litter[facing={'north east south west'.split()[h32(x, z, 3) % 4]},"
                            f"segment_amount={1 + h32(x, z, 4) % 4}]")]
            if vnoise(x, z, 12, 22) > 0.35 and r < 0.5:   # bracken in drifts
                return [(1, "large_fern[half=lower]"), (2, "large_fern[half=upper]")] if r < 0.12 else [(1, "fern")]
            if surface == "grass_block" and r < 0.4:
                return [(1, "short_grass")]
            return None
        if cov == "s":
            if r < 0.08:
                return [(1, "bush")]
            if r < 0.3 and surface == "grass_block":
                return [(1, "tall_grass[half=lower]"), (2, "tall_grass[half=upper]")] if r < 0.14 else [(1, "short_grass")]
            return None
        if surface != "grass_block":
            return None
        if cov == "b":
            d = self.rdist(x, z)
            if d < CORRIDOR + 10:
                return None   # a clean verge by the track
            if vnoise(x, z, 18, 70) > 0.55 and r < 0.25:
                return [(1, "short_grass")]
            return None
        if cov in ("g", "r"):
            if cov == "r" and 2 <= self.bdist.get(c, 99) <= 3 and r < 0.15:
                return [(1, ("poppy", "cornflower", "oxeye_daisy")[h32(x // 4, z // 4, 9) % 3])]
            return [(1, "short_grass")] if r < 0.12 else None
        # meadow and pasture: grass, buttercups and daisies in drifts, a firefly bush rarely
        nf = vnoise(x, z, 11, 23)
        if nf > 0.6 and r < 0.3:
            return [(1, "dandelion" if vnoise(x, z, 40, 24) > 0 else "oxeye_daisy")]
        if r < 0.004:
            return [(1, "firefly_bush")]
        if r < 0.05:
            return [(1, "tall_grass[half=lower]"), (2, "tall_grass[half=upper]")]
        if r < 0.45:
            return [(1, "short_grass")]
        return None


# -- trees: trunks first, crowns last; dark inside and below, light on the sunny side ------

def P(b):
    return f"{b}_leaves[persistent=true]"


def graded(t, lit, bands):
    """A leaf block from height t in the crown (0 bottom, 1 top); shade drops one band."""
    k = min(len(bands) - 1, int(t * len(bands)))
    if not lit:
        k = max(0, k - 1)
    return P(bands[k])


def broadleaf(seed, height, kind):
    """An English oak (wide, low limbs), an ash (pale bark, open light crown), a birch
    (narrow, at wood edges), a hawthorn (a small round tree in hedges and scrub)."""
    R = random.Random(seed)
    wood, leaves = {}, {}
    log = {"ash": "pale_oak_log", "birch": "birch_log", "hawthorn": "dark_oak_log"}.get(kind, "oak_log")
    bands = {"oak": ("dark_oak", "dark_oak", "oak", "oak"),
             "ash": ("oak", "oak", "jungle"),
             "birch": ("oak", "birch", "birch"),
             "hawthorn": ("dark_oak", "oak", "azalea")}[kind]
    H = height
    lean = R.uniform(0, 2 * math.pi)
    lean_amt = {"birch": R.uniform(0.0, 0.12), "oak": R.uniform(0.03, 0.15)}.get(kind, R.uniform(0.0, 0.1))
    lx, lz = math.cos(lean) * lean_amt, math.sin(lean) * lean_amt
    crown_y = int(H * {"oak": R.uniform(0.32, 0.45), "hawthorn": R.uniform(0.3, 0.4),
                       "birch": R.uniform(0.45, 0.55)}.get(kind, R.uniform(0.45, 0.55)))
    for y in range(0, crown_y + 1):
        wood[round(lx * y), y, round(lz * y)] = log
    tx, tz = round(lx * crown_y), round(lz * crown_y)
    if kind == "birch":
        rx = max(2.0, min(R.uniform(2.2, 3.0) * H / 13, 3.4))
        ry = rx * R.uniform(1.2, 1.5)
    elif kind == "hawthorn":
        rx = max(1.8, min(R.uniform(2.2, 3.0) * H / 6, 3.4))
        ry = rx * R.uniform(0.7, 0.85)
    elif kind == "ash":
        rx = max(2.5, min(R.uniform(4.0, 5.2) * H / 17, 6.0))
        ry = rx * R.uniform(0.75, 0.95)
    else:   # oak: broad, often wider than tall
        rx = max(3.0, min(R.uniform(5.0, 6.8) * H / 17, 8.0))
        ry = rx * R.uniform(0.55, 0.72)
    cy = crown_y + ry * 0.6
    blobs = [(tx, cy, tz, rx, ry)]
    for k in range(R.randrange(3, 7)):
        a = R.uniform(0, 2 * math.pi)
        d = rx * R.uniform(0.45, 0.85)
        bx, bz = tx + math.cos(a) * d, tz + math.sin(a) * d
        by = cy + R.uniform(-ry * 0.35, ry * 0.35)
        br = rx * R.uniform(0.38, 0.6)
        blobs.append((bx, by, bz, br, br * 0.75))
        # limbs taper: logs near the trunk, then a fence twig at the tip (rarely)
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
    holes = {"ash": 0.2, "birch": 0.12}.get(kind, 0.1)
    for (dx, dy, dz), e in cells.items():
        if e < 0.42:                       # the hidden core is left out: airy, light through it
            continue
        if R.random() < holes:
            continue
        ox, oy, oz = dx - tx, dy - cy, dz - tz
        n = math.sqrt(ox * ox + oy * oy + oz * oz) or 1
        lit = (ox * sx + oy * sy + oz * sz) / n > -0.15
        t = (dy - ylo) / max(1, yhi - ylo) + 0.12 * (R.random() - 0.5)
        b = graded(max(0, min(0.999, t)), lit, bands)
        if lit and kind in ("oak", "ash") and R.random() < 0.12:
            b = P("azalea")                # the shading patchwork, on the sunny side
        leaves[dx, dy, dz] = b
    if kind in ("oak", "ash"):
        for _ in range(R.randrange(0, 2)):  # a dead branch
            y = R.randrange(2, max(3, crown_y + 1))
            dx, dz = R.choice([(1, 0), (-1, 0), (0, 1), (0, -1)])
            wood[round(lx * y) + dx, y, round(lz * y) + dz] = "dark_oak_fence"
    for dx, dz in R.sample([(1, 0), (-1, 0), (0, 1), (0, -1)], R.randrange(0, 3)):  # root flare
        wood[dx, 0, dz] = f"{log}[axis={'x' if dx else 'z'}]"
    return wood, leaves


def conifer(seed, height):
    """A plantation spruce or larch from the forestry blocks: a narrow cone in whorls."""
    R = random.Random(seed)
    wood, leaves = {}, {}
    H = height
    larch = R.random() < 0.3
    for y in range(H):
        wood[0, y, 0] = "spruce_log"
    base = int(H * R.uniform(0.3, 0.42))
    rb = R.uniform(2.2, 3.2)
    for y in range(base, H + 2):
        f = (y - base) / max(1, H + 1 - base)
        r = rb * (1 - f) + 0.6
        if (y - base) % 2 == 1:
            r *= 0.7                           # whorls
        ir = math.ceil(r)
        for dx in range(-ir, ir + 1):
            for dz in range(-ir, ir + 1):
                d = math.hypot(dx, dz)
                if d <= r + 0.25 * (R.random() - 0.5) and (dx, y, dz) not in wood:
                    lit = dx * SUN[0] + dz * SUN[2] > 0.3
                    if larch:
                        leaves[dx, y, dz] = P("oak" if lit else "spruce")
                    else:
                        leaves[dx, y, dz] = P("spruce") if (lit or d < r - 1) else P("dark_oak")
    leaves[0, H + 2, 0] = P("spruce")
    return wood, leaves


def bush(seed, size):
    """A hazel or bramble mound: low and lumpy, darker below."""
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
                        leaves[dx, dy - 1, dz] = P("dark_oak") if dy == 1 else P(R.choice(("oak", "oak", "azalea")))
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
        wood[dx, y, dz] = "dark_oak_fence"
    return wood, {}


HEIGHTS = {"oak": (14, 22), "ash": (14, 21), "birch": (10, 16), "hawthorn": (5, 7), "conifer": (14, 22),
           "bush": (1, 2), "dead": (8, 14)}


def tree_for(x, z, kind, cap):
    seed = h32(x, z, 99)
    R = random.Random(seed)
    lo, hi = HEIGHTS[kind]
    H = round(R.randrange(lo, hi + 1) / S)
    if cap:
        H = max(4, min(H, cap))
    if kind == "conifer":
        return conifer(seed, H)
    if kind == "bush":
        return bush(seed, R.uniform(1.2, 2.2))
    if kind == "dead":
        return snag(seed, H)
    return broadleaf(seed, H, kind)


def radius_of(kind):
    return {"oak": 8, "ash": 6, "birch": 4, "hawthorn": 4, "conifer": 4, "bush": 3, "dead": 2}[kind]


def tree_sites(p: Plan):
    """Seeded tree positions near this tile: (x, z, kind, cap)."""
    out = []
    reach = 9
    cands = []
    for gx in range((p.tx1 - reach) // TREE_GRID, (p.tx2 + reach) // TREE_GRID + 1):
        for gz in range((p.tz1 - reach) // TREE_GRID, (p.tz2 + reach) // TREE_GRID + 1):
            x = gx * TREE_GRID + h32(gx, gz, 1) % TREE_GRID
            z = gz * TREE_GRID + h32(gx, gz, 2) % TREE_GRID
            cands.append((x, z, rnd(gx, gz, 3), rnd(gx, gz, 4), "grid"))
    for x, z in MAP["trees"]:
        cands.append((math.floor(x), math.floor(z), 0.0, rnd(math.floor(x), math.floor(z), 5), "map"))
    for x, z in MAP["rows"]:
        cands.append((math.floor(x), math.floor(z), 0.0, rnd(math.floor(x), math.floor(z), 6), "map"))
    # hedgerow trees: picked along the hedges, about one each HEDGE_TREE metres
    for c in p.hedge:
        if h32(c[0], c[1], 17) % HEDGE_TREE == 0 and c not in p.gate:
            cands.append((c[0], c[1], 0.0, rnd(c[0], c[1], 18), "hedge"))
    for x, z, keep, pick, src in cands:
        if not (p.tx1 - reach <= x <= p.tx2 + reach and p.tz1 - reach <= z <= p.tz2 + reach):
            continue
        c = (x, z)
        if not in_box(x, z) or c not in p.surf:
            continue
        cov = p.cover.get(c)
        if src == "hedge":
            kind = "oak" if pick < 0.6 else ("ash" if pick < 0.85 else "hawthorn")
        elif src == "grid":
            clump = vnoise(x, z, 70, 41)
            if cov == "F":
                if keep > 0.92:
                    continue
                plantation = vnoise(x, z, 160, 31) > 0.35
                fd = p.fdist.get(c, 99)
                if fd <= 5:
                    kind = "birch" if pick < 0.3 else ("hawthorn" if pick < 0.55 else ("bush" if pick < 0.75 else "oak"))
                elif plantation:
                    kind = "conifer" if pick < 0.9 else "birch"
                else:
                    kind = "oak" if pick < 0.5 else ("ash" if pick < 0.78 else
                                                     ("bush" if pick < 0.9 else ("birch" if pick < 0.97 else "dead")))
            elif cov == "s":
                if keep > 0.55:
                    continue
                kind = "bush" if pick < 0.55 else ("hawthorn" if pick < 0.85 else "birch")
            elif cov == "w":
                if keep > 0.2:
                    continue
                kind = "bush" if pick < 0.5 else "birch"
            elif cov in ("m", "g"):
                if cov == "m" and clump > 0.55 and keep < 0.3:
                    kind = "hawthorn" if pick < 0.6 else "bush"
                elif keep < 0.004:
                    kind = "oak"            # a lone oak in the pasture: a statement tree
                else:
                    continue
            elif cov == "b":
                if clump > 0.7 and keep < 0.08 and p.rdist(x, z) > CORRIDOR + 40:
                    kind = "hawthorn" if pick < 0.5 else "bush"
                elif keep < 0.0015 and p.rdist(x, z) > CORRIDOR + 50:
                    kind = "oak"
                else:
                    continue
            elif cov == "r":
                if keep > 0.05:
                    continue
                kind = "ash" if pick < 0.4 else ("birch" if pick < 0.7 else "hawthorn")
            else:
                continue
        else:
            kind = "oak" if pick < 0.6 else "ash"
        rad = radius_of(kind)
        if p.race.get(c, 999) < CORRIDOR + rad + 1:
            continue
        if c in p.bld or p.bdist.get(c, 99) < rad // 2 + 2:
            continue
        if c in p.road or c in p.water or c in p.ditch or p.wdist.get(c, 9) <= 1 or p.pdist.get(c, 9) <= 1:
            continue
        if cov in ("P", "C", "Q", "k") and src != "map":
            continue
        cap = None
        if p.bdist.get(c, 99) < 30:
            near = [p.bh[b] for b in p.bh if abs(b[0] - x) <= 30 and abs(b[1] - z) <= 30]
            if near:
                cap = max(5, int(max(near) * SCALE_NEAR_BUILDING))
        out.append((x, z, kind, cap))
    return out


def hedge_cells(p: Plan):
    """Hedgerows: hawthorn and blackthorn two high, dark at the foot, the odd elder in
    flower; a field gate between each pair of fields that has one."""
    out = {}
    for c in p.hedge:
        x, z = c
        if not p.own(x, z):
            continue
        s = p.surf[c]
        if c in p.gate:
            out[x, s + 1, z] = f"spruce_fence_gate[facing={p.gate[c]}]"
            continue
        if any(n in p.gate for n in ((x + 1, z), (x - 1, z), (x, z + 1), (x, z - 1))):
            out[x, s + 1, z] = "spruce_fence"     # the gate post
            continue
        out[x, s + 1, z] = P("dark_oak")
        r = rnd(x, z, 71)
        if vnoise(x, z, 25, 72) > -0.55:          # gaps where the hedge was laid low
            out[x, s + 2, z] = P("oak" if r < 0.7 else ("azalea" if r < 0.94 else "flowering_azalea"))
    return out


# -- writing the tile's cube ---------------------------------------------------------------

def build(i, j):
    p = Plan(i, j).make()
    ground, plants, trunks, crowns = {}, {}, {}, {}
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
            if nat:   # fill solid down to the world's own ground
                thick = max(thick, min(DEEP, top - nat[0] + 1))
            if c in p.water:
                lvl, bed = p.water[c]
                deep = bed < lvl - 1
                ground[x, bed, z] = "mud" if deep else ("gravel" if rnd(x, z, 41) < 0.4 else "clay")
                for y in range(bed - 1, bed - thick, -1):
                    ground[x, y, z] = "dirt" if y > bed - 3 else "stone"
                for y in range(bed + 1, lvl + 1):
                    ground[x, y, z] = "water"
                clear_from = lvl + 1
            else:
                blk = p.surface_block(x, z)
                ground[x, s, z] = blk
                under = "stone" if blk in ("gray_concrete", "andesite", "stone", "light_gray_concrete",
                                           "smooth_stone") else "dirt"
                for k in range(1, thick):
                    ground[x, s - k, z] = under if k <= 3 else "stone"
                clear_from = s + 1
            pl = p.plant(x, z, ground[x, (p.water[c][1] if c in p.water else s), z])
            if pl:
                base = p.surf[c] if c not in p.water else p.surf[c]
                for dy, b in pl:
                    plants[x, base + dy, z] = b
            ntop = nat[1] if nat else clear_from - 1
            for y in range(clear_from, max(ntop, s) + 1):
                ground.setdefault((x, y, z), "air")
    # trees: seeded sites, cells kept inside this tile, above the ground, off pads
    for tx, tz, kind, cap in tree_sites(p):
        wood, leaves = tree_for(tx, tz, kind, cap)
        base = p.surf[tx, tz] + 1
        if (tx, tz) in p.hedge:
            base += 0
        for part, out in ((wood, trunks), (leaves, crowns)):
            for (dx, dy, dz), b in part.items():
                x, y, z = tx + dx, base + dy, tz + dz
                c = (x, z)
                if not p.own(x, z) or c in p.bld or p.race.get(c, 999) < CORRIDOR or c not in p.surf:
                    continue
                if p.cover.get(c) in ("P", "C", "Q") and y <= p.surf[c] + 4:
                    continue
                if c in p.road and y <= p.surf[c] + 4:
                    continue   # room to ride under on roads and paths
                if y <= p.top(c) or (c in p.water and y <= p.water[c][0]):
                    continue
                if out is crowns and (x, y, z) in trunks:
                    continue
                out[x, y, z] = b
    for k, b in hedge_cells(p).items():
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
    # dry farmland with no crop on it turns to dirt: where a crop was barred, bare soil
    for (x, y, z), b in list(ground.items()):
        if b.startswith("farmland") and (x, y + 1, z) not in plants:
            ground[x, y, z] = "coarse_dirt"
    # grass and podzol under a trunk or a bale would turn to dirt on their own: lay it so
    for (x, y, z), b in list(trunks.items()) + [(k, b) for k, b in plants.items() if b == "hay_block"]:
        g = ground.get((x, y - 1, z))
        if g in ("grass_block", "podzol"):
            ground[x, y - 1, z] = "rooted_dirt" if b != "hay_block" else "coarse_dirt"
    for k in list(ground):
        if ground[k] == "air" and (k in trunks or k in crowns or k in plants):
            del ground[k]
    return p, ground, plants, trunks, crowns, natural_rec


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

CELLS = re.compile(r"(\d+) of (\d+) cells")


BEACON = ("iron_block", "beacon", "yellow_stained_glass", "green_stained_glass", "red_stained_glass")


def beacon_caused(d) -> bool:
    """A difference made by the bridge's own status beacon (cleared at the end): its
    blocks themselves, or grass turned to dirt under its iron base."""
    if d.get("found", "").split("[")[0] in BEACON:
        return True
    if d.get("want", "").startswith(("grass_block", "podzol")) and d.get("found", "").startswith("dirt"):
        x, y, z = d["at"]
        try:
            return cmd(f"execute if block {x} {y + 1} {z} iron_block").startswith("Test passed")
        except Exception:
            return False
    return False


def compare(rel, at):
    c = bridge("compare", rel, "--at", *at, "--facing", "north")
    line = (c.stdout.strip().splitlines() or [c.stderr.strip()[-200:]])[0]
    m = CELLS.search(c.stdout)
    if not m:
        return False, line
    if m.group(1) == m.group(2):
        return True, line
    try:
        from bridge import ledger
        stem = json.loads((ROOT / rel).read_text())["name"]
        diffs = json.loads((Path("out") / f"{ledger.slug(stem)}.compare.json").read_text())["differences"]
        real = [d for d in diffs if not beacon_caused(d)]
        if len(diffs) == int(m.group(2)) - int(m.group(1)) and not real:
            return True, line + f" (all {len(diffs)} under the bridge's beacon)"
    except Exception as e:
        line += f" ({e!r})"
    return False, line


def put_and_check(path: Path, origin, say):
    """Put a grid, compare it, and put what differs again until it compares clean."""
    at = [str(v) for v in origin]
    rel = str(Path("app") / path)
    r = bridge("put", rel, "--at", *at, "--facing", "north", "--say", say, "--by", BY)
    if r.returncode:
        log("  put said: " + (r.stdout[-400:] + r.stderr[-400:]).replace("\n", " "))
    clean, line = compare(rel, at)
    tries = 0
    while not clean and tries < 3:
        tries += 1
        stem = json.loads(path.read_text())["name"]
        from bridge import ledger
        fix = Path("out") / f"{ledger.slug(stem)}.fix.grid.json"
        if not fix.exists():
            break
        bridge("put", str(Path("app") / fix), "--at", *at, "--facing", "north", "--say", say, "--by", BY)
        clean, again = compare(rel, at)
        line += f" | fix {tries}: {again}"
    return clean, line


def do_tile(i, j, dry=False):
    t0 = time.time()
    _T.clear()          # caches per tile, so a long run stays small
    NATURAL.clear()
    x1, z1, x2, z2 = tile_box(i, j)
    if dry:
        return _plan_tile(i, j, t0, dry=True)
    status(f"Ground tile {i},{j}")
    # hold the tile and a margin loaded from the first read to the last compare
    with held(max(BX1, x1 - 32), max(BZ1, z1 - 32), min(BX2, x2 + 32), min(BZ2, z2 + 32)):
        cmd("save-all flush")
        time.sleep(2)
        global _world
        _world = None  # read the fresh save
        _SOLID.clear()
        return _plan_tile(i, j, t0)


def _plan_tile(i, j, t0, dry=False):
    p, ground, plants, trunks, crowns, natural_rec = build(i, j)
    if not ground:
        log(f"tile {i},{j}: outside the area")
        if not dry:
            mark_done(i, j)
        return True
    (HERE / "natural").mkdir(parents=True, exist_ok=True)
    if not dry and not (HERE / "natural" / f"{i}_{j}.json").exists():
        (HERE / "natural" / f"{i}_{j}.json").write_text(json.dumps(natural_rec))
    g1 = TILES / f"ground_{i}_{j}.grid.json"
    g2 = TILES / f"trunks_{i}_{j}.grid.json"
    g3 = TILES / f"crowns_{i}_{j}.grid.json"
    o1 = write_grid(p, {**ground, **plants}, f"{NAME} ground {i} {j}", g1)
    o2 = write_grid(p, trunks, f"{NAME} trunks {i} {j}", g2) if trunks else None
    o3 = write_grid(p, crowns, f"{NAME} crowns {i} {j}", g3) if crowns else None
    surf = [p.surf[c] for c in p.surf if p.own(*c)]
    log(f"tile {i},{j}: y {min(surf)}..{max(surf)}, {len(ground)} ground, {len(trunks)} wood, "
        f"{len(crowns)} leaves, {len(plants)} plants; plan {time.time() - t0:.0f}s")
    if dry:
        return p, ground, plants, trunks, crowns
    res = [put_and_check(g1, o1, f"{NAME}: ground tile {i},{j}")]
    if o2:
        res.append(put_and_check(g2, o2, f"{NAME}: trunks tile {i},{j}"))
    if o3:
        res.append(put_and_check(g3, o3, f"{NAME}: planting tile {i},{j}"))
    ok = all(c for c, _ in res)
    if ok:
        mark_done(i, j)
    log(f"  {'DONE' if ok else 'NOT CLEAN'} in {time.time() - t0:.0f}s; " + " / ".join(l for _, l in res))
    return ok


# -- the order: along the lap from the main straight, then the rest ---------------------------

def lap_chain():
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


def plan_picture(i1, j1, i2, j2):
    """A top-down picture of the planned ground (no world needed beyond the edge band)."""
    from bridge.survey import color, png
    pics = {}
    for j in range(j1, j2 + 1):
        for i in range(i1, i2 + 1):
            _, ground, plants, trunks, crowns, _ = build(i, j)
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
    rows = []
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


def loop(n=999):
    """Every tile not done yet, lap first. A tile is done only after every grid compares
    clean; one that does not is tried again on a later pass (three tries at most). A server
    restart is waited out, never counted against a tile."""
    wait_server()
    release_leftovers()
    lap, rest = lap_order()
    order = lap + rest
    tries = {}
    since_backup = 0
    while n > 0:
        todo = [t for t in order if t not in done_tiles() and tries.get(t, 0) < 3]
        if not todo:
            break
        for t in todo:
            if n <= 0 or t in done_tiles():
                continue
            wait_server()
            if since_backup >= 40:
                status("Backing up")
                r = subprocess.run(["bash", "scripts/backup.sh"], capture_output=True, text=True)
                log("  " + (r.stdout.strip().splitlines() or ["backup?"])[-1])
                since_backup = 0
            ok = False
            try:
                ok = do_tile(*t)
            except (Exception, SystemExit) as e:  # one bad tile does not stop the rest
                traceback.print_exc()
                log(f"tile {t[0]},{t[1]} FAILED: {e!r}")
            if not ok:
                up = True
                try:
                    up = "players online" in cmd("list")
                except Exception:
                    up = False
                if up:
                    tries[t] = tries.get(t, 0) + 1   # a real failure, not a restart
                else:
                    wait_server()
            since_backup += 1
            n -= 1
    left = [t for t in order if t not in done_tiles()]
    log(f"loop finished: {len(order) - len(left)} of {len(order)} tiles done; not done: {left}")
    status()


def main():
    os.chdir(Path(__file__).resolve().parents[3])
    c = sys.argv[1] if len(sys.argv) > 1 else "order"
    if c == "order":
        lap, rest = lap_order()
        print(f"{len(lap)} lap tiles: {lap}")
        print(f"{len(rest)} others: {rest}")
    elif c == "tile":
        wait_server()
        do_tile(int(sys.argv[2]), int(sys.argv[3]), dry="--dry" in sys.argv)
    elif c == "plan":
        a = [int(v) for v in sys.argv[2:6]]
        if len(a) == 2:
            a += a
        plan_picture(*a)
    elif c == "loop":
        loop(int(sys.argv[2]) if len(sys.argv) > 2 else 999)


if __name__ == "__main__":
    main()
