#!/usr/bin/env python3
"""Baku City Circuit, the ground: any 128 x 128 tile of the AZE plot, in synn0's way.

Run from app/ (in the offline build window with BRIDGE_OFFLINE=1 in the environment):
    python3 builds/baku/ground/gen.py order             # the tiles, lap first
    python3 builds/baku/ground/gen.py tile I J [--dry]  # one tile: read, grids, put, compare, done
    python3 builds/baku/ground/gen.py loop [N]          # every tile not done (restart-safe)
    python3 builds/baku/ground/gen.py plan I J [I2 J2]  # a top-down picture of the planned ground

Purpose: a city on a bay, the stage of a street race. Bakuvians walk the Bulvar (the
Seaside National Park) along the Caspian in the evening, sit under its pines and mulberries,
cross the squares, climb the lanes of the Old City (İçərişəhər) on its hill. The ground is
quiet and pale; the focal point of the seafront is the bay itself, a dark still sheet held
under a pale stone promenade, with the Old City's walls and the Maiden Tower (the buildings
builder's) on the rise behind. The boulevard is a squeeze and release: dark groves of Eldar
pine and cypress close over the paths, then open onto the bright promenade and the water.

Heights: the real terrain (joerd, every 4 m) through the world's height rule, y = 59 + (m + 28).
The Caspian (−28 m) has its top water block at y 58, four under the world's sea. Land is at
least y 61 (the boulevard and the seafront, −26 m by the README), so the seawall stands three
blocks over the water. The sea floor shelves from the quay to 10 m deep. Within 200 m of the
area's edge the ground eases to the world's own (y 64 where the world was never generated),
so where the edge crosses the bay the sea floor rises into a rubble breakwater at y 63 to 64
that holds the Caspian at y 58. The ground is solid down to bedrock (the land under it was
never generated: no shell over the void).

Value, dark to light: sea floor mud, sand and clay; mossy stone at the waterline; quay faces of
stone bricks; a dark deepslate coping as the edge line; the pale warm promenade (smooth
sandstone, the lightest, the lit edge, Absheron limestone like the city's walls); grey
squares; mid asphalt; irrigated green lawns in the Bulvar against dry ground elsewhere
(coarse dirt, dry grass); dark canopies. Old City lanes are darker cobbles so the pale
limestone walls stand out from them. Trees: Eldar pine and cypress in the Bulvar's groves,
plane trees (pale mottled bark) on the streets and in the Old City, olives and mulberries
(grey-green, small) in squares and gardens, Washingtonia palms along the promenade,
oleander shrubs.

Passes per tile (each put as soon as written, then compared): 1 ground and water,
2 trunks and limbs, 3 crowns and plants. A tile is marked done in ground_done.json only
after every pass compares clean.

Map data (c) OpenStreetMap contributors (ODbL); terrain Tilezen joerd (AWS Open Data); aerial
reference Imagery (c) Esri, Maxar, Earthstar Geographics (looked at, never placed).
"""

import contextlib
import json
import math
import os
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

SLUG = "baku"
NAME = "Baku City Circuit"
HERE = Path(f"builds/{SLUG}/ground")
CIR = Path(f"builds/{SLUG}")
TILES = HERE / "tiles"
F = json.load(open(CIR / "frame.json"))
FRAME = geo.Frame(F["lat0"], F["lon0"], F["scale"], F["x0"], F["z0"], F["y0"], F["base"])
BX1, BZ1, BX2, BZ2 = F["world_box"]
TILE = F["tile"]
NI = (BX2 - BX1) // TILE + 1
NJ = (BZ2 - BZ1) // TILE + 1
S = F["scale"]                        # metres a block
SEA = FRAME.y0 - 1                    # the Caspian's top water block, y 58 (world sea y 62)
LAND_MIN = FRAME.y(-26.0)             # the boulevard and seafront, y 61: the seawall stands 3 over the water
EDGE_Y = 64                           # the world's own ground where it was never generated
DEEP_FLOOR = -64                      # the bottom of the world: bedrock; the plot was never generated, so the
                                      # ground is solid from its surface down to here (stone to y 0, deepslate below)
M = 30                                # margin planned round a tile, so tiles agree at seams
CORRIDOR = 15 / S                     # 15 m either side of the lap's streets: no plants or trees
SHELL = 6
EASE = 0.3                            # the edge band: at most this many blocks up per block across
BAY_FLOOR = SEA - 10                  # the bay's deepest floor (10 m of water)
SUN = (0.3, 0.75, 0.6)                # light from the south and a little east
ROOT = Path(os.getcwd()).parent
BY = "synn0-baku"
SELF = Path(__file__).resolve()
LITTLE_VENICE_WAY = 356483868         # its relation 5320705 has the islands; the way alone would flood them
CASPIAN = 3987743                     # the Caspian's relation: open here, so the coastline ways give the sea
BULVAR = 249016043                    # the Seaside National Park

# the Old City (İçərişəhər): traced round its dense lanes inside the lap's loop (no outline on the map)
OLD_CITY = [(22390, 5100), (22640, 5094), (22674, 5170), (22686, 5280), (22650, 5420), (22520, 5540),
            (22330, 5630), (22240, 5580), (22210, 5410), (22250, 5270), (22310, 5170)]

# -- small helpers ---------------------------------------------------------------------


def h32(*vals) -> int:
    v = 0x9E3779B1
    for a in vals:
        v ^= (int(a) * 0x85EBCA6B + 0xC2B2AE35 + (v << 6) + (v >> 2)) & 0xFFFFFFFF
        v = (v * 0x27D4EB2F) & 0xFFFFFFFF
    return v


def rnd(*vals) -> float:
    return h32(*vals) / 4294967296.0


def vnoise(x, z, s, seed=0):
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


def bridge(*args) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, "-m", "bridge", *args], cwd=ROOT, capture_output=True, text=True)


def status(text: str = "") -> None:
    try:
        bridge("status", "agent", BY, *([text] if text else []))
    except Exception:
        pass


def log(msg: str) -> None:
    print(time.strftime("%H:%M:%S ") + msg, flush=True)


N4 = ((1, 0), (-1, 0), (0, 1), (0, -1))


def in_box(x, z):
    return BX1 <= x <= BX2 and BZ1 <= z <= BZ2


def tile_of(x, z):
    return (x - BX1) // TILE, (z - BZ1) // TILE


def tile_box(i, j):
    x0, z0 = BX1 + TILE * i, BZ1 + TILE * j
    return x0, z0, x0 + TILE - 1, z0 + TILE - 1


# -- the server: one connection, waited for across restarts ---------------------------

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


def server_up() -> bool:
    try:
        return "players online" in cmd("list")
    except Exception:
        return False


def wait_server(limit=12 * 3600):
    """Block until the server answers (a restart takes a few minutes)."""
    t0, said = time.time(), False
    while True:
        if server_up():
            if said:
                log("server is back")
                time.sleep(30)
                release_leftovers()
            return
        if not said:
            log("server not answering: waiting")
            said = True
        if time.time() - t0 > limit:
            raise SystemExit("server down too long")
        time.sleep(20)


HELD = HERE / "held.json"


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


# -- the map, once, in world coordinates --------------------------------------------

def W(lat, lon):
    return ((lon - FRAME.lon0) * FRAME.east / FRAME.scale + FRAME.x0,
            FRAME.z0 - (lat - FRAME.lat0) * geo.M_PER_DEG / FRAME.scale)


def edges_of_ring(points):
    pts = [W(*p) for p in points]
    if pts and pts[0] != pts[-1]:
        pts.append(pts[0])
    return [(a[0], a[1], b[0], b[1]) for a, b in zip(pts, pts[1:])]


def join_rings(pieces):
    """Chain a relation's open member ways into closed rings."""
    pieces = [list(p) for p in pieces if len(p) > 1]
    rings = []
    while pieces:
        cur = pieces.pop(0)
        changed = True
        while cur[0] != cur[-1] and changed:
            changed = False
            for k, p in enumerate(pieces):
                if p[0] == cur[-1]:
                    cur += p[1:]
                elif p[-1] == cur[-1]:
                    cur += p[::-1][1:]
                elif p[-1] == cur[0]:
                    cur = p[:-1] + cur
                elif p[0] == cur[0]:
                    cur = p[::-1][:-1] + cur
                else:
                    continue
                pieces.pop(k)
                changed = True
                break
        if len(cur) > 3:
            rings.append(cur)
    return rings


def chain_lines(pieces):
    """Join open ways end to end into the longest chains (coastline pieces)."""
    pieces = [list(p) for p in pieces if len(p) > 1]
    out = []
    while pieces:
        cur = pieces.pop(0)
        grown = True
        while grown:
            grown = False
            for k, p in enumerate(pieces):
                if p[0] == cur[-1]:
                    cur += p[1:]
                elif p[-1] == cur[0]:
                    cur = p[:-1] + cur
                else:
                    continue
                pieces.pop(k)
                grown = True
                break
        out.append(cur)
    return out


def edges_of(f):
    if f.get("rings"):
        e = []
        for r in join_rings(f["rings"]):
            e += edges_of_ring(r)
        return e
    return edges_of_ring(f.get("points") or [])


def bbox_of(edges):
    xs = [e[0] for e in edges] + [e[2] for e in edges]
    zs = [e[1] for e in edges] + [e[3] for e in edges]
    return min(xs), min(zs), max(xs), max(zs)


def closed(f):
    if f.get("rings"):
        return True
    p = f.get("points") or []
    return len(p) > 3 and p[0] == p[-1]


# cover classes, smaller polygons painting over larger: F woods, s scrub, G garden,
# g lawn and park, p pitch (mown, open), C construction, Q plaza, P car park
COVER = [
    (lambda t: t.get("landuse") == "forest" or t.get("natural") in ("wood", "tree_group"), "F"),
    (lambda t: t.get("natural") in ("scrub", "heath"), "s"),
    (lambda t: t.get("leisure") == "garden", "G"),
    (lambda t: t.get("leisure") == "pitch", "p"),
    (lambda t: t.get("landuse") in ("grass", "meadow", "village_green") or t.get("leisure") == "park", "g"),
    (lambda t: t.get("landuse") == "construction", "C"),
    (lambda t: t.get("amenity") == "parking" and t.get("parking") in (None, "surface"), "P"),
    (lambda t: t.get("highway") == "pedestrian" and t.get("area") == "yes", "Q"),
    (lambda t: t.get("place") == "square", "Q"),
]
PAVED = {"motorway": 14, "trunk": 13, "primary": 11, "secondary": 9, "tertiary": 8, "unclassified": 6,
         "residential": 6, "living_street": 5, "service": 4, "motorway_link": 7, "trunk_link": 7,
         "primary_link": 7, "secondary_link": 6, "tertiary_link": 6}
FOOT = {"footway": 2.5, "pedestrian": 4, "cycleway": 2.5, "path": 2, "steps": 2}
PAVED_MAIN = ("trunk", "primary", "secondary", "tertiary", "trunk_link", "primary_link", "secondary_link")
LIT_ROADS = ("trunk", "primary", "secondary", "tertiary", "trunk_link", "primary_link", "secondary_link",
             "motorway", "motorway_link")


def underground(t):
    try:
        lay = float(t.get("layer", 0))
    except ValueError:
        lay = 0
    return lay < 0 or t.get("tunnel") not in (None, "no") or t.get("location") in ("underground",) \
        or t.get("indoor") == "yes" or t.get("level", "0").startswith("-")


def load_map():
    import pickle
    cache = HERE / "map.pkl"
    if cache.exists():
        return pickle.loads(cache.read_bytes())
    osm = json.load(open(f"out/geo/{SLUG}.osm.json"))["features"]
    seen = {f["id"] for f in osm}
    for extra in F.get("extra_osm", []):
        for f in json.load(open(extra))["features"]:
            if f["id"] not in seen:
                seen.add(f["id"])
                osm.append(f)
    coast = []
    bay, lakes, polys, buildings, roads, trees, rows, piers = [], [], [], [], [], [], [], []
    for f in osm:
        t = f["tags"]
        pts = f.get("points") or []
        if t.get("natural") == "coastline" and len(pts) > 1:
            coast.append(pts)
            continue
        if t.get("waterway") == "dam" or t.get("man_made") == "breakwater":
            if closed(f):
                e = edges_of(f)
                piers.append({"edges": e, "bbox": bbox_of(e), "deck": 4.0})
            elif len(pts) > 1:
                piers.append({"line": [W(*q) for q in pts], "w": 6.0, "deck": 3.0})
            continue
        if f["id"] in (CASPIAN, LITTLE_VENICE_WAY):
            continue
        if t.get("man_made") == "tower" and closed(f) and "building" not in t:
            e = edges_of(f)
            buildings.append({"id": f["id"], "edges": e, "bbox": bbox_of(e)})
            continue
        if "building" in t or "building:part" in t:
            if t.get("building") == "roof" or underground(t) or not closed(f):
                continue
            try:
                minh = float(str(t.get("min_height", "0")).split()[0])
            except ValueError:
                minh = 0
            if minh > 4:
                continue
            e = edges_of(f)
            if e:
                buildings.append({"id": f["id"], "edges": e, "bbox": bbox_of(e)})
            continue
        if t.get("natural") == "water" and closed(f):
            e = edges_of(f)              # canals, ponds and fountain pools: held at their own level
            lakes.append({"id": f["id"], "edges": e, "bbox": bbox_of(e), "river": False})
            continue
        if t.get("man_made") == "pier" and len(pts) > 1:
            if closed(f):
                e = edges_of(f)
                piers.append({"edges": e, "bbox": bbox_of(e)})
            else:
                piers.append({"line": [W(*q) for q in pts], "w": geo.metres(t.get("width")) or 3.0})
            continue
        hw = t.get("highway")
        if hw in PAVED or hw in FOOT:
            if t.get("bridge") not in (None, "no") or underground(t) or len(pts) < 2:
                continue
            if t.get("area") == "yes":
                if closed(f):
                    e = edges_of(f)
                    polys.append({"cls": "Q", "edges": e, "bbox": bbox_of(e), "area": 2e4})
                continue
            if hw in PAVED:
                lanes = t.get("lanes")
                try:
                    w = float(lanes) * 3.3 + 1 if lanes else PAVED[hw]
                except ValueError:
                    w = PAVED[hw]
                w = geo.metres(t.get("width")) or w
                if hw == "service" and t.get("service") in ("parking_aisle", "driveway"):
                    w = 4
                roads.append({"kind": "R", "hw": hw, "w": min(w, 16), "pts": [W(*q) for q in pts]})
            else:
                roads.append({"kind": "q", "hw": hw, "w": FOOT[hw], "pts": [W(*q) for q in pts]})
            continue
        if t.get("natural") == "tree" and f["kind"] == "node":
            trees.append(W(*pts[0]))
            continue
        if t.get("natural") == "tree_row" and len(pts) > 1:
            p = [W(*q) for q in pts]
            for a, b in zip(p, p[1:]):
                n = max(1, int(math.dist(a, b) / (11 / S)))
                rows += [(a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n) for k in range(n)]
            continue
        for test, cls in COVER:
            if test(t) and closed(f):
                e = edges_of(f)
                bx = bbox_of(e)
                polys.append({"cls": cls, "edges": e, "bbox": bx, "area": (bx[2] - bx[0]) * (bx[3] - bx[1]),
                              "name": t.get("name", "")})
                break
    polys.sort(key=lambda p: -p["area"])
    # the Caspian: the two coastline ways chained (land on their left); both ends lie far to the
    # south and east of the area, so the ring is closed straight from the last point to the first
    for chain in chain_lines(coast):
        p = [W(*q) for q in chain]
        if len(p) < 3:
            continue
        ring = p + [p[0]]
        e = [(a[0], a[1], b[0], b[1]) for a, b in zip(ring, ring[1:])]
        bay.append({"id": "sea", "edges": e, "bbox": bbox_of(e), "river": False})
    lap = [W(*q) for q in json.load(open(f"out/geo/{SLUG}.lap_points.json"))]
    data = {"bay": bay, "lakes": lakes, "polys": polys, "buildings": buildings, "roads": roads,
            "trees": trees, "rows": rows, "piers": piers,
            "lap": [(a[0], a[1], b[0], b[1]) for a, b in zip(lap, lap[1:] + lap[:1])]}
    cache.write_bytes(pickle.dumps(data))
    return data


MAP = load_map()


def _terrain():
    t = json.load(open(f"out/geo/{SLUG}.terrain.json"))
    for row in t["heights"]:
        for k, v in enumerate(row):
            if v < -100:              # four bad samples in the sea (−287 to −351 m): the Caspian's surface
                row[k] = F["base"]
    return t


TERRAIN = _terrain()


def terrain_y(x, z):
    """The real ground at a block, as a fractional y under the height rule."""
    lon = (x + 0.5 - FRAME.x0) * FRAME.scale / FRAME.east + FRAME.lon0
    lat = FRAME.lat0 - (z + 0.5 - FRAME.z0) * FRAME.scale / geo.M_PER_DEG
    return FRAME.y0 + (geo.ground_at(TERRAIN, lat, lon) - FRAME.base) / FRAME.vscale


# -- the world's own ground, read before a tile is changed --------------------------------

AIRS = ("air", "cave_air", "void_air")
WATERY = ("water", "kelp", "kelp_plant", "seagrass", "tall_seagrass", "bubble_column", "bubble")
VEG = ("leaves", "log", "wood", "grass", "fern", "vine", "bush", "sapling", "mushroom", "bamboo", "cane",
       "kelp", "seagrass", "dandelion", "poppy", "tulip", "orchid", "allium", "bluet", "daisy", "cornflower",
       "lily", "berry", "pumpkin", "melon", "cocoa", "lichen", "carpet", "dripleaf", "petals", "litter",
       "cactus", "wildflowers", "rose", "peony", "lilac", "sunflower", "pitcher", "roots", "azalea",
       "eyeblossom", "pale_moss", "snow", "coral", "pickle")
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


def is_floor(b):
    if b in AIRS or b.split("[")[0] in WATERY:
        return False
    if b.startswith("grass_block"):
        return True
    return not any(v in b for v in VEG)


NATURAL: dict = {}


def read_column(x, z):
    """[floor y (top solid ground), top y (highest non-air within 40 above), wet (water over floor)]."""
    secs = world()._chunk(x >> 4, z >> 4)
    if not secs:
        return None
    top = floor = None
    wet = False
    for sy in sorted(secs, reverse=True):
        sec = secs[sy]
        if sec[0] in AIRS and sec.count(sec[0]) == 4096:
            continue
        for ly in range(15, -1, -1):
            b = sec[(ly << 8) | ((z & 15) << 4) | (x & 15)]
            if b in AIRS:
                continue
            y = sy * 16 + ly
            if top is None:
                top = y
            if b.split("[")[0] in WATERY:
                wet = True
            if is_floor(b):
                floor = y
                break
        if floor is not None:
            break
    if floor is None:
        return None
    return [floor, min(top, floor + 40), wet]


def natural_tile_cache(i, j):
    path = HERE / "natural" / f"{i}_{j}.json"
    if path.exists():
        return {tuple(map(int, k.split(","))): v for k, v in json.loads(path.read_text()).items()}
    return None


def natural(x, z):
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


# -- rasterising ------------------------------------------------------------------------

def scan_fill(edges, x1, z1, x2, z2):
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


def bfs_dist(region, sources, limit, passable=None):
    x1, z1, x2, z2 = region
    dist = {c: 0 for c in sources}
    front = list(sources)
    for d in range(1, limit + 1):
        nxt = []
        for x, z in front:
            for dx, dz in N4:
                c = (x + dx, z + dz)
                if c not in dist and x1 <= c[0] <= x2 and z1 <= c[1] <= z2 and (passable is None or c in passable):
                    dist[c] = d
                    nxt.append(c)
        front = nxt
    return dist


def overlaps(bb, x1, z1, x2, z2, pad=2):
    return not (bb[2] < x1 - pad or bb[0] > x2 + pad or bb[3] < z1 - pad or bb[1] > z2 + pad)


# -- one tile: the plan ------------------------------------------------------------------

class Plan:
    def __init__(self, i, j):
        self.i, self.j = i, j
        self.tx1, self.tz1, self.tx2, self.tz2 = tile_box(i, j)
        self.reg = (self.tx1 - M, self.tz1 - M, self.tx2 + M, self.tz2 + M)

    def own(self, x, z):
        return self.tx1 <= x <= self.tx2 and self.tz1 <= z <= self.tz2 and in_box(x, z)

    def cells(self):
        x1, z1, x2, z2 = self.reg
        for z in range(z1, z2 + 1):
            for x in range(x1, x2 + 1):
                yield x, z

    def make(self):
        x1, z1, x2, z2 = self.reg
        cells = [c for c in self.cells() if in_box(*c)]
        cset = set(cells)
        # water: the bay and the river (sea level), garden lakes and pools
        self.bay, self.river = set(), set()
        for w in MAP["bay"]:
            if overlaps(w["bbox"], x1, z1, x2, z2):
                for c in scan_fill(w["edges"], x1, z1, x2, z2):
                    if c in cset:
                        self.bay.add(c)
                        if w["river"]:
                            self.river.add(c)
        lake_polys = []
        for w in MAP["lakes"]:
            if overlaps(w["bbox"], x1, z1, x2, z2):
                bx1, bz1, bx2, bz2 = w["bbox"]
                full = scan_fill(w["edges"], math.floor(bx1) - 1, math.floor(bz1) - 1,
                                 math.ceil(bx2) + 1, math.ceil(bz2) + 1)
                lake_polys.append(set(full) - self.bay)
        # piers and landing stages stand out of the bay
        self.pier = set()
        self.deck = {}
        for p in MAP["piers"]:
            if "edges" in p:
                if overlaps(p["bbox"], x1, z1, x2, z2):
                    for c in scan_fill(p["edges"], x1, z1, x2, z2):
                        if c in cset:
                            self.pier.add(c)
                            self.deck[c] = max(self.deck.get(c, 0), p.get("deck", 2.0))
            else:
                r = p["w"] / 2 / S
                ir = math.ceil(r)
                for cx, cz in polyline_cells(p["line"]):
                    for dx in range(-ir, ir + 1):
                        for dz in range(-ir, ir + 1):
                            if math.hypot(dx, dz) <= r and (cx + dx, cz + dz) in cset:
                                self.pier.add((cx + dx, cz + dz))
                                self.deck[cx + dx, cz + dz] = max(self.deck.get((cx + dx, cz + dz), 0), p.get("deck", 2.0))
        # land cover
        cover = {}
        self.pname = {}
        for p in MAP["polys"]:
            if overlaps(p["bbox"], x1, z1, x2, z2):
                for c in scan_fill(p["edges"], x1, z1, x2, z2):
                    cover[c] = p["cls"]
                    if p.get("name"):
                        self.pname[c] = p["name"]
        # buildings
        self.bld = set()
        for b in MAP["buildings"]:
            if overlaps(b["bbox"], x1, z1, x2, z2):
                for c in scan_fill(b["edges"], math.floor(b["bbox"][0]) - 1, math.floor(b["bbox"][1]) - 1,
                                   math.ceil(b["bbox"][2]) + 1, math.ceil(b["bbox"][3]) + 1):
                    if x1 <= c[0] <= x2 and z1 <= c[1] <= z2:
                        self.bld.add(c)
        # the Old City's lanes
        oc = OLD_CITY + OLD_CITY[:1]
        self.old = set(scan_fill([(a[0], a[1], b[0], b[1]) for a, b in zip(oc, oc[1:])], x1, z1, x2, z2))
        # roads and footways
        self.road = {}     # c -> (kind R/q, hw)
        for r in MAP["roads"]:
            pts = r["pts"]
            xs = [p[0] for p in pts]
            zs = [p[1] for p in pts]
            if max(xs) < x1 - 20 or min(xs) > x2 + 20 or max(zs) < z1 - 20 or min(zs) > z2 + 20:
                continue
            rad = r["w"] / 2 / S
            ir = math.ceil(rad)
            for cx, cz in polyline_cells(pts):
                if not (x1 - ir <= cx <= x2 + ir and z1 - ir <= cz <= z2 + ir):
                    continue
                for dx in range(-ir, ir + 1):
                    for dz in range(-ir, ir + 1):
                        if math.hypot(dx, dz) > max(0.5, rad - 0.25):
                            continue
                        c = (cx + dx, cz + dz)
                        if c not in cset:
                            continue
                        old = self.road.get(c)
                        if old is None or (old[0] == "q" and r["kind"] == "R"):
                            self.road[c] = (r["kind"], r["hw"])
        # the lap: exact distance near, coarse farther
        self.race = {}
        reach = 70
        segs = [s for s in MAP["lap"] if not (max(s[0], s[2]) < x1 - reach or min(s[0], s[2]) > x2 + reach
                                              or max(s[1], s[3]) < z1 - reach or min(s[1], s[3]) > z2 + reach)]
        for ax, az, bx, bz in segs:
            for x in range(max(x1, math.floor(min(ax, bx)) - reach), min(x2, math.ceil(max(ax, bx)) + reach) + 1):
                for z in range(max(z1, math.floor(min(az, bz)) - reach), min(z2, math.ceil(max(az, bz)) + reach) + 1):
                    d = seg_dist(x + 0.5, z + 0.5, ax, az, bx, bz)
                    if d < self.race.get((x, z), 999):
                        self.race[x, z] = d
        # water sets: the bay (minus piers), lakes (inland, off roads and buildings)
        self.bay -= self.pier
        land = [c for c in cells if c not in self.bay]
        self.bayd = bfs_dist(self.reg, land, 32, self.bay)                 # distance from shore, in the bay
        self.shore = bfs_dist(self.reg, list(self.bay), 8, set(land))     # distance from the bay, on land
        # ground heights
        self.surf = {}
        self.wet = {}      # c -> water level (the Caspian y 58, or a canal's or pool's level)
        self.rim = set()   # the bay's floor risen out of the water at the area's edge: the breakwater
        for c in cells:
            x, z = c
            if c in self.bay:
                d = self.bayd.get(c, 32)
                real = max(BAY_FLOOR, SEA - 2 - d / 3.0) + 0.8 * fbm(x, z, 23, 21)
            elif c in self.pier:
                real = LAND_MIN                                   # the jetties: level with the promenade
            else:
                real = max(LAND_MIN, terrain_y(x, z))
                if cover.get(c) in ("g", "G", "F") and c not in self.road and c not in self.bld \
                        and self.race.get(c, 999) > CORRIDOR + 4:
                    real += 1.4 * max(0.0, fbm(x, z, 45, 9))      # gentle garden mounds
            de = min(x - BX1, BX2 - x, z - BZ1, BZ2 - z)
            if de < 200 / S:
                # ease to the world's own ground; never generated here, so to the world's usual y 64
                nat = natural(x, z)
                to = nat[0] if nat else EDGE_Y
                k = EASE * (1 + 0.3 * fbm(x, z, 60, 12))
                lim = max(0.0, de - 3 + 8 * fbm(x, z, 50, 13)) * k
                real = min(max(real, to - lim), to + lim)
                real = min(real, 318)
            y = math.floor(real + 0.5)
            self.surf[c] = y
            if c in self.bay and y >= SEA:
                self.rim.add(c)
            if y < SEA:
                self.wet[c] = SEA
        for full in lake_polys:
            inner = [c for c in full if c in cset and c not in self.bld and c not in self.road]
            if not inner:
                continue
            fs = set(full)
            ring = {(x + dx, z + dz) for x, z in full for dx, dz in N4} - fs
            ring = [c for c in ring if c in self.surf and c not in self.wet]
            if not ring:
                continue
            lvl = min(self.surf[c] for c in ring) - 1
            idist = bfs_dist(self.reg, [c for c in full if any((c[0] + a, c[1] + b) not in fs for a, b in N4)], 4, fs)
            for c in inner:
                if c in self.wet:
                    continue
                self.wet[c] = lvl
                self.surf[c] = min(self.surf[c], lvl) - 1 - min(2, idist.get(c, 4) // 2)
        # no inland water within 2 of the area's edge; water must sit below every dry neighbour
        changed = True
        while changed:
            changed = False
            for c in list(self.wet):
                lvl = self.wet[c]
                x, z = c
                for n in ((x + 1, z), (x - 1, z), (x, z + 1), (x, z - 1)):
                    if n in self.wet:
                        continue
                    if n in self.surf:
                        if self.surf[n] < lvl:
                            del self.wet[c]
                            self.surf[c] = max(self.surf[c], lvl)
                            changed = True
                            break
                    elif not in_box(*n):
                        nat = natural(*n)
                        if nat is None or (nat[0] < lvl and not nat[2]):
                            del self.wet[c]
                            self.surf[c] = max(self.surf[c], lvl)
                            changed = True
                            break
        self.cover = cover
        self.wdist = bfs_dist(self.reg, list(self.wet), 4)
        self.bdist = bfs_dist(self.reg, list(self.bld), 6)
        self.rdist = bfs_dist(self.reg, [c for c, v in self.road.items() if v[0] == "R"], 6)
        self.qdist = bfs_dist(self.reg, [c for c, v in self.road.items() if v[0] == "q"], 3)
        return self

    def lap(self, c):
        return self.race.get(c, 999)

    def dry(self, c):
        return c in self.surf and c not in self.wet

    # -- what the surface is made of --------------------------------------------------------

    def paving(self, x, z):
        """Squares: pale grey granite, smooth stone in broad blotches of polished andesite."""
        v = fbm(x, z, 18, 31)
        if v > 0.32:
            return "polished_andesite"
        if (x % 6 == 0 or z % 6 == 0) and rnd(x, z, 32) < 0.05:
            return "polished_andesite"
        return "smooth_stone"

    def promenade(self, x, z):
        """The Bulvar's promenade: warm pale limestone, the lightest thing on the seafront."""
        v = fbm(x, z, 22, 38)
        if v > 0.38:
            return "sandstone"
        if v < -0.5:
            return "polished_diorite"
        return "smooth_sandstone"

    def lane(self, x, z):
        """Old City lanes: worn grey setts, darker than the limestone walls, shadowed at their foot."""
        if self.bdist.get((x, z), 9) == 1:
            return "andesite" if rnd(x, z, 39) < 0.7 else "cobblestone"
        v = fbm(x, z, 9, 40)
        if v > 0.35:
            return "stone"
        if v < -0.45:
            return "tuff"
        return "cobblestone"

    def pavement(self, x, z):
        return "smooth_stone" if fbm(x, z, 30, 33) > -0.45 else "light_gray_concrete"

    def dry_ground(self, x, z):
        """Unwatered Absheron ground: grass in patches over coarse dirt."""
        v = fbm(x, z, 26, 44)
        if v > 0.15:
            return "grass_block"
        if v > -0.35:
            return "coarse_dirt"
        return "rooted_dirt" if rnd(x, z, 45) < 0.3 else "coarse_dirt"

    def rubble(self, x, z, wet_edge=False):
        """The breakwater: a rubble mound, dark at the waterline, lighter where the sun falls."""
        if wet_edge:
            return "mossy_cobblestone" if rnd(x, z, 46) < 0.6 else "cobblestone"
        v = fbm(x, z, 7, 47)
        if v > 0.35:
            return "andesite"
        if v < -0.4:
            return "tuff"
        return "cobblestone" if rnd(x, z, 48) < 0.55 else "stone"

    def steep(self, c):
        x, z = c
        s = self.surf[c]
        return max((s - self.surf[n] for n in ((x + 1, z), (x - 1, z), (x, z + 1), (x, z - 1)) if n in self.surf),
                   default=0)

    def surface_block(self, x, z):
        c = (x, z)
        if c in self.rim:
            return self.rubble(x, z, self.wdist.get(c, 9) == 1)
        if c in self.pier:
            return "polished_deepslate" if self.shore.get(c, 99) == 1 else self.promenade(x, z)
        if c in self.bld:
            return "stone"
        old = c in self.old
        if c in self.road:
            kind, hw = self.road[c]
            if kind == "R":
                return self.lane(x, z) if old and hw not in PAVED_MAIN else "gray_concrete"
            if old:
                return self.lane(x, z)
            if self.shore.get(c, 99) <= 12 or self.cover.get(c) == "g" and self.pname.get(c, "").startswith("Dənizkənarı"):
                return self.promenade(x, z)
            return self.pavement(x, z)
        sh = self.shore.get(c, 99)
        if sh == 1:
            return "polished_deepslate"           # the coping: the dark edge line over the water
        cov = self.cover.get(c)
        if sh <= 8 and cov not in ("F", "s"):
            return self.promenade(x, z)
        if cov == "Q":
            return self.lane(x, z) if old else self.paving(x, z)
        if cov == "P":
            return "gray_concrete"
        if cov == "C":
            v = fbm(x, z, 14, 34)
            return "packed_mud" if v > 0.3 else ("gravel" if v < -0.4 else "coarse_dirt")
        if self.wdist.get(c, 9) == 1 and cov in ("G", "g", "F", "s"):
            return "moss_block" if rnd(x, z, 35) < 0.5 else "mud"
        if cov == "F":                            # the planted groves: needles and dry litter under pines
            n = fbm(x, z, 12, 36)
            return "podzol" if n < -0.3 else ("coarse_dirt" if n > 0.5 else "grass_block")
        if cov in ("g", "G", "p"):
            return "grass_block"                  # irrigated lawns
        if cov == "s":
            return self.dry_ground(x, z)
        if old:
            return self.lane(x, z)
        if self.steep(c) >= 3:
            return "coarse_dirt" if rnd(x, z, 49) < 0.6 else "rooted_dirt"
        # unmapped city ground: pavement by roads and buildings, else a dry verge
        if self.rdist.get(c, 9) <= 3 or self.bdist.get(c, 9) <= 2 or self.qdist.get(c, 9) <= 0:
            return self.pavement(x, z)
        return self.dry_ground(x, z)

    def plant(self, x, z, surface):
        c = (x, z)
        if c in self.wet:
            lvl = self.wet[c]
            if lvl > SEA and lvl - self.surf[c] <= 2 and rnd(x, z, 64) < 0.08 and vnoise(x, z, 7, 65) > 0.2:
                return [(lvl - self.surf[c] + 1, "lily_pad")]
            return None
        if self.lap(c) < CORRIDOR or c in self.bld or c in self.road or c in self.rim:
            return None
        if surface not in ("grass_block", "podzol", "moss_block", "rooted_dirt", "coarse_dirt"):
            return None
        cov = self.cover.get(c)
        r = rnd(x, z, 21)
        if self.wdist.get(c, 9) == 1 and cov in ("G", "g", "F"):
            if r < 0.25:
                return [(1, "tall_grass[half=lower]"), (2, "tall_grass[half=upper]")]
            return None
        if cov == "F":
            if surface == "podzol":
                return [(1, "leaf_litter[facing=" + ("north", "east", "south", "west")[h32(x, z, 22) % 4] + "]")] if r < 0.25 else None
            if vnoise(x, z, 10, 22) > 0.35 and r < 0.4:
                return [(1, "fern")]
            return [(1, "short_grass")] if r < 0.15 else None
        if cov == "G":
            # flower beds in same-colour drifts, peeking from grass: Baku's roses and tulips
            nf = vnoise(x, z, 9, 23)
            if nf > 0.45:
                k = h32(x // 9, z // 9, 24) % 4
                fl = ("red_tulip", "poppy", "pink_tulip", "oxeye_daisy")[k]
                return [(1, fl)] if r < 0.5 else [(1, "short_grass")]
            return [(1, "short_grass")] if r < 0.1 else None
        if cov == "p":
            return None                          # pitches are mown
        if cov == "g":
            if vnoise(x, z, 11, 25) > 0.55 and r < 0.3:
                return [(1, "dandelion")] if r < 0.08 else [(1, "short_grass")]
            return [(1, "short_grass")] if r < 0.05 else None
        # dry ground: dry grass in drifts, a dead bush here and there
        nd = vnoise(x, z, 8, 26)
        if surface == "grass_block":
            if nd > 0.3 and r < 0.35:
                return [(1, "tall_dry_grass")] if r < 0.08 else [(1, "short_dry_grass")]
            return [(1, "short_grass")] if r < 0.06 else None
        if surface == "coarse_dirt" and nd > 0.1 and r < 0.12:
            return [(1, "dead_bush")] if r < 0.03 else [(1, "short_dry_grass")]
        return None


# -- trees: rain trees, angsana, tembusu, palms, shrubs -------------------------------------

def L(b):
    return f"{b}_leaves[persistent=true]"


def shell(cells, R, holes):
    """Keep a blob's outer shell only, with holes: an airy crown with light through it."""
    return {k: e for k, e in cells.items() if e >= 0.42 and R.random() >= holes}


def ellipsoids(blobs, R):
    cells = {}
    for bx, by, bz, br, bry in blobs:
        for dx in range(math.floor(bx - br), math.ceil(bx + br) + 1):
            for dy in range(math.floor(by - bry), math.ceil(by + bry) + 1):
                for dz in range(math.floor(bz - br), math.ceil(bz + br) + 1):
                    e = ((dx - bx) / br) ** 2 + ((dy - by) / bry) ** 2 + ((dz - bz) / br) ** 2
                    e += 0.3 * (R.random() - 0.5)
                    if e <= 1:
                        cells[dx, dy, dz] = min(cells.get((dx, dy, dz), 9), e)
    return cells


def paint(cells, centre, bands, R, azalea=0.1):
    sx, sy, sz = SUN
    cx, cy, cz = centre
    if not cells:
        return {}
    ylo = min(k[1] for k in cells)
    yhi = max(k[1] for k in cells)
    out = {}
    for (dx, dy, dz) in cells:
        ox, oy, oz = dx - cx, dy - cy, dz - cz
        n = math.sqrt(ox * ox + oy * oy + oz * oz) or 1
        lit = (ox * sx + oy * sy + oz * sz) / n > -0.15
        t = (dy - ylo) / max(1, yhi - ylo) + 0.12 * (R.random() - 0.5)
        k = min(len(bands) - 1, max(0, int(t * len(bands))))
        if not lit:
            k = max(0, k - 1)
        b = L(bands[k])
        if lit and R.random() < azalea:
            b = L("azalea")
        out[dx, dy, dz] = b
    return out


def limb(wood, a, b, log):
    (ax, ay, az), (bx, by, bz) = a, b
    n = int(max(abs(bx - ax), abs(by - ay), abs(bz - az))) + 1
    for s in range(1, n + 1):
        p = (round(ax + (bx - ax) * s / n), round(ay + (by - ay) * s / n), round(az + (bz - az) * s / n))
        horiz = max(abs(bx - ax), abs(bz - az))
        if horiz > abs(by - ay):
            wood[p] = f"{log}[axis={'x' if abs(bx - ax) >= abs(bz - az) else 'z'}]"
        else:
            wood[p] = f"{log}[axis=y]"


def pine(seed, H):
    """Eldar pine, the Bulvar's tree: a straight dark trunk, short level limbs, a dense crown
    rounded at the top, dark inside and olive-green outside."""
    R = random.Random(seed)
    wood = {}
    log = "spruce_log"
    top = int(H * 0.85)
    for y in range(top + 1):
        wood[0, y, 0] = f"{log}[axis=y]"
    base = int(H * R.uniform(0.3, 0.4))
    rmax = min(5.0, max(2.5, H * R.uniform(0.26, 0.32)))
    blobs = []
    tiers = R.randrange(3, 5)
    for k in range(tiers):
        t = k / max(1, tiers - 1)
        y = base + (H - base) * (0.15 + 0.7 * t)
        r = rmax * (1.0 - 0.55 * t) * R.uniform(0.85, 1.1)
        a = R.uniform(0, 2 * math.pi)
        off = r * 0.25
        blobs.append((math.cos(a) * off, y, math.sin(a) * off, r, max(1.4, r * 0.55)))
        if r > 2.5 and k < tiers - 1:                 # a level limb under each wide tier
            tip = (round(math.cos(a) * r * 0.7), round(y - 1), round(math.sin(a) * r * 0.7))
            limb(wood, (0, round(y - 1), 0), tip, log)
    cells = shell(ellipsoids(blobs, R), R, 0.1)
    for k in list(cells):
        if k in wood:
            del cells[k]
    leaves = paint(cells, (0, H * 0.6, 0), ("dark_oak", "spruce", "spruce", "oak"), R, 0.04)
    return wood, leaves, {}, None


def cypress(seed, H):
    """Italian cypress: a dark narrow column, a point at the top; the trunk hidden inside."""
    R = random.Random(seed)
    wood = {}
    for y in range(int(H * 0.75)):
        wood[0, y, 0] = "spruce_log[axis=y]"
    r = R.uniform(1.1, 1.7)
    cells = ellipsoids([(0, H * 0.55, 0, r, H * 0.48), (0, H * 0.3, 0, r * 0.9, H * 0.25)], R)
    cells = {k: e for k, e in cells.items() if k[1] >= 1 and k not in wood}
    leaves = {}
    for (dx, dy, dz) in cells:
        leaves[dx, dy, dz] = L("spruce") if (dx + dz + dy) % 3 or R.random() < 0.5 else L("dark_oak")
    return wood, leaves, {}, None


def round_tree(seed, H, kind):
    """Plane (chinar: pale mottled bark, a broad round crown), mulberry (a round mid-green
    crown on a short oak trunk) or olive (low, grey-green, on a dark gnarled trunk)."""
    R = random.Random(seed)
    wood = {}
    log, bands = {"plane": ("birch_log", ("dark_oak", "oak", "jungle")),
                  "mulberry": ("oak_log", ("dark_oak", "oak", "oak")),
                  "olive": ("dark_oak_log", ("pale_oak", "pale_oak", "azalea"))}[kind]
    cy0 = int(H * (0.4 if kind == "plane" else 0.35))
    lean = R.uniform(0, 2 * math.pi)
    la = R.uniform(0, 0.12 if kind != "olive" else 0.3)
    lx, lz = math.cos(lean) * la, math.sin(lean) * la
    for y in range(cy0 + 2):
        wood[round(lx * y), y, round(lz * y)] = f"{log}[axis=y]"
    tx, tz = round(lx * cy0), round(lz * cy0)
    if kind == "plane":
        rx = min(8, max(4, H * R.uniform(0.38, 0.45)))
        ry = rx * R.uniform(0.65, 0.8)
    elif kind == "mulberry":
        rx = min(5, max(3, H * R.uniform(0.45, 0.55)))
        ry = rx * R.uniform(0.6, 0.75)
    else:
        rx = min(4, max(2.5, H * R.uniform(0.5, 0.6)))
        ry = rx * R.uniform(0.5, 0.65)
    cy = cy0 + ry * 0.8
    blobs = [(tx, cy, tz, rx, ry)]
    for _ in range(R.randrange(2, 5)):
        a = R.uniform(0, 2 * math.pi)
        d = rx * R.uniform(0.45, 0.8)
        bx, bz = tx + math.cos(a) * d, tz + math.sin(a) * d
        by = cy + R.uniform(-ry * 0.35, ry * 0.3)
        br = rx * R.uniform(0.4, 0.6)
        blobs.append((bx, by, bz, br, br * 0.8))
        limb(wood, (tx, cy0, tz), (bx * 0.7 + tx * 0.3, by - 1, bz * 0.7 + tz * 0.3), log)
    if kind == "plane" and R.random() < 0.3:          # a dead limb poking out of the crown
        a = R.uniform(0, 2 * math.pi)
        limb(wood, (tx, round(cy), tz), (round(tx + math.cos(a) * (rx + 1)), round(cy + 1), round(tz + math.sin(a) * (rx + 1))), log)
    cells = shell(ellipsoids(blobs, R), R, 0.14)
    for k in list(cells):
        if k in wood:
            del cells[k]
    leaves = paint(cells, (tx, cy, tz), bands, R, 0.06 if kind != "olive" else 0.15)
    return wood, leaves, {}, (tx, cy0 + 1, tz)


SKIRT = ((1, 0, "east"), (-1, 0, "west"), (0, 1, "south"), (0, -1, "north"))


def palm(seed, H):
    """Washingtonia: a tall straight grey-brown trunk, a skirt of dead fronds under a round head
    of fan leaves."""
    R = random.Random(seed)
    wood, leaves, extra = {}, {}, {}
    a = R.uniform(0, 2 * math.pi)
    la = R.uniform(0.0, 0.08)
    pos = (0, 0)
    for y in range(H):
        pos = (round(math.cos(a) * la * y * y / H), round(math.sin(a) * la * y * y / H))
        wood[pos[0], y, pos[1]] = ("stripped_spruce_log" if y < H - 3 else "spruce_log") + "[axis=y]"
    tx, tz = pos
    top = H
    leaves[tx, top, tz] = L("jungle")
    for dy in (2, 3):                                   # the skirt: dead fronds hanging against the trunk
        for dx, dz, f in SKIRT:
            if R.random() < 0.8:
                extra[tx + dx, top - dy, tz + dz] = f"spruce_trapdoor[open=true,facing={f},half=top]"
    nf = R.randrange(8, 11)
    a0 = R.uniform(0, 2 * math.pi)
    for k in range(nf):
        b = a0 + 2 * math.pi * k / nf + R.uniform(-0.2, 0.2)
        ln = R.uniform(2.6, 3.8)
        up = R.uniform(0.3, 0.7)
        for st in range(1, int(ln * 2) + 1):
            d = st / 2
            dy = round(up * d - 0.15 * d * d)
            q = (tx + round(math.cos(b) * d), top + dy, tz + round(math.sin(b) * d))
            if q not in wood:
                lit = math.cos(b) * SUN[0] + math.sin(b) * SUN[2] > -0.2
                leaves[q] = L("jungle" if lit else "oak")
    return wood, leaves, extra, None


def shrub(seed, size):
    """Oleander: azalea mounds, a few pink flowers peeking through."""
    R = random.Random(seed)
    leaves = {}
    for _ in range(R.randrange(1, 4)):
        bx, bz = R.uniform(-1, 1), R.uniform(-1, 1)
        rr = size * R.uniform(0.7, 1.0)
        for dx in range(-math.ceil(rr) - 1, math.ceil(rr) + 2):
            for dz in range(-math.ceil(rr) - 1, math.ceil(rr) + 2):
                for dy in range(0, 3):
                    e = ((dx - bx) / rr) ** 2 + ((dz - bz) / rr) ** 2 + ((dy - 0.3) / (rr * 0.8)) ** 2
                    if e <= 1 + 0.2 * (R.random() - 0.5):
                        leaves[dx, dy, dz] = L("dark_oak") if dy == 0 else \
                            L(R.choice(("azalea", "azalea", "oak", "flowering_azalea", "cherry")) if dy == 2 else
                              R.choice(("azalea", "oak", "dark_oak")))
    return {}, leaves, {}, None


HEIGHTS = {"pine": (10, 16), "cypress": (8, 14), "plane": (12, 18), "mulberry": (6, 9), "olive": (4, 7),
           "palm": (9, 16), "shrub": (1, 2)}
RADIUS = {"pine": 5, "cypress": 2, "plane": 8, "mulberry": 5, "olive": 4, "palm": 4, "shrub": 3}


def tree_for(x, z, kind):
    seed = h32(x, z, 99)
    R = random.Random(seed)
    lo, hi = HEIGHTS[kind]
    H = max(3, round(R.randrange(lo, hi + 1) / S))
    if kind == "pine":
        return pine(seed, H)
    if kind == "cypress":
        return cypress(seed, H)
    if kind == "palm":
        return palm(seed, H)
    if kind == "shrub":
        return shrub(seed, R.uniform(1.2, 2.0))
    return round_tree(seed, H, kind)


def pick(table, u):
    """A kind from [(kind, weight), ...] by a uniform u in [0, 1)."""
    tot = sum(w for _, w in table)
    acc = 0.0
    for k, w in table:
        acc += w / tot
        if u < acc:
            return k
    return table[-1][0]


def tree_sites(p: Plan):
    """Seeded tree positions near this tile: (x, z, kind)."""
    reach = 13
    cands = []
    G = round(11 / S)
    for gx in range((p.tx1 - reach) // G, (p.tx2 + reach) // G + 1):
        for gz in range((p.tz1 - reach) // G, (p.tz2 + reach) // G + 1):
            x = gx * G + h32(gx, gz, 1) % G
            z = gz * G + h32(gx, gz, 2) % G
            cands.append((x, z, rnd(gx, gz, 3), rnd(gx, gz, 4), "grid"))
    for x, z in MAP["trees"]:
        cands.append((math.floor(x), math.floor(z), 0.0, rnd(math.floor(x), math.floor(z), 5), "map"))
    for x, z in MAP["rows"]:
        cands.append((math.floor(x), math.floor(z), 0.0, rnd(math.floor(x), math.floor(z), 6), "map"))
    # street trees: planes along the big roads, on the verge either side, every 13 m
    for r in MAP["roads"]:
        if r["kind"] != "R" or r["hw"] not in LIT_ROADS:
            continue
        pts = r["pts"]
        xs = [q[0] for q in pts]
        zs = [q[1] for q in pts]
        if max(xs) < p.tx1 - 40 or min(xs) > p.tx2 + 40 or max(zs) < p.tz1 - 40 or min(zs) > p.tz2 + 40:
            continue
        off = r["w"] / 2 / S + 3
        for (ax, az), (bx, bz) in zip(pts, pts[1:]):
            Ls = math.dist((ax, az), (bx, bz))
            if Ls < 1:
                continue
            ux, uz = (bx - ax) / Ls, (bz - az) / Ls
            k0 = math.ceil((ax * 0.37 + az * 0.61) / (13 / S))
            n = int(Ls / (13 / S))
            for k in range(n + 1):
                t = k * 13 / S
                for side in (1, -1):
                    x = ax + ux * t - uz * off * side
                    z = az + uz * t + ux * off * side
                    cands.append((math.floor(x), math.floor(z), 0.0, rnd(math.floor(x), math.floor(z), 7 + k0), "street"))
    out = []
    taken = []
    for x, z, keep, u, src in cands:
        if not (p.tx1 - reach <= x <= p.tx2 + reach and p.tz1 - reach <= z <= p.tz2 + reach):
            continue
        c = (x, z)
        if not in_box(x, z) or not p.dry(c) or c in p.rim:
            continue
        cov = p.cover.get(c)
        old = c in p.old
        near_bay = p.shore.get(c, 99) <= 8 or any(p.shore.get((x + a, z + b), 99) <= 8
                                                  for a, b in ((20, 0), (-20, 0), (0, 20), (0, -20)))
        if src == "grid":
            if old:
                if keep > 0.04:
                    continue
                kind = pick((("mulberry", 3), ("plane", 2), ("olive", 1)), u)
            elif cov == "F":
                if keep > 0.82:
                    continue
                kind = pick((("pine", 9), ("cypress", 3), ("mulberry", 3), ("olive", 2), ("shrub", 3)), u)
            elif cov == "G":
                if keep > 0.4:
                    continue
                kind = pick((("cypress", 3), ("olive", 3), ("shrub", 4), ("palm", 2)), u)
            elif cov == "g":
                if keep > 0.24:
                    continue
                kind = pick((("pine", 4), ("mulberry", 2), ("plane", 2), ("olive", 2), ("cypress", 1)), u)
            elif cov == "s":
                if keep > 0.5:
                    continue
                kind = pick((("shrub", 3), ("olive", 1)), u)
            elif cov is None and p.surface_block(x, z) in ("grass_block", "coarse_dirt"):
                if keep > 0.07:
                    continue
                kind = pick((("olive", 2), ("mulberry", 2), ("shrub", 2), ("pine", 1)), u)
            else:
                continue
            if near_bay and kind in ("plane", "mulberry") and u < 0.7:
                kind = "palm"
        elif src == "street":
            if old or p.surface_block(x, z) not in ("grass_block", "coarse_dirt", "rooted_dirt", "smooth_stone",
                                                     "light_gray_concrete", "smooth_sandstone", "sandstone",
                                                     "polished_diorite"):
                continue
            kind = "palm" if near_bay else ("plane" if u < 0.7 else "pine")
        else:
            if old:
                kind = "plane" if u < 0.5 else "mulberry"
            elif near_bay:
                kind = pick((("palm", 4), ("pine", 3), ("olive", 1)), u)
            else:
                kind = pick((("plane", 4), ("pine", 3), ("mulberry", 2), ("olive", 1)), u)
        # near the lap, smaller trees; nothing inside the corridor's reach
        rad = RADIUS[kind]
        if p.lap(c) < CORRIDOR + rad + 1:
            small = "cypress" if kind in ("pine", "plane") else ("olive" if kind == "mulberry" else None)
            if small and p.lap(c) >= CORRIDOR + RADIUS[small] + 1:
                kind = small
            else:
                continue
        if c in p.bld or p.bdist.get(c, 99) < 3 or c in p.road or p.wdist.get(c, 9) <= 1 or c in p.pier:
            continue
        if p.cover.get(c) in ("p", "C", "P") and src == "grid":
            continue
        if p.shore.get(c, 99) <= 2:
            continue
        if any(abs(x - a) < 4 and abs(z - b) < 4 for a, b in taken):
            continue
        taken.append((x, z))
        out.append((x, z, kind))
    return out


# -- writing the tile's cube --------------------------------------------------------------

def quay_block(x, y, z):
    if y >= SEA - 1 and y <= SEA + 1:
        return "mossy_stone_bricks" if rnd(x, y, z, 81) < 0.6 else "stone_bricks"
    if y < SEA - 1:
        return "mossy_stone_bricks" if rnd(x, y, z, 82) < 0.25 else ("cracked_stone_bricks" if rnd(x, y, z, 83) < 0.1 else "stone_bricks")
    return "stone_bricks" if rnd(x, y, z, 84) < 0.85 else "polished_andesite"


def cliff_block(x, y, z, top, lit):
    """A steep face in Absheron limestone: shadowed mud low down, pale stone where the sun falls."""
    t = top - y
    n = fbm(x + y * 3, z, 9, 86)
    if t <= 1:
        return "coarse_dirt"
    if not lit or n < -0.35:
        return "packed_mud" if n < 0.1 else "terracotta"
    return "smooth_sandstone" if n > 0.3 else "sandstone"


def build(i, j):
    p = Plan(i, j).make()
    ground, plants, trunks, crowns = {}, {}, {}, {}
    natural_rec = {}
    # the deep floor: the ground grid reaches down to just under the tile's lowest surface less the
    # shell; the deep grid holds stone, deepslate and bedrock from there to the bottom of the world
    owned = [c for c in p.surf if p.own(*c)]
    p.deep_top = min(p.surf[c] for c in owned) - SHELL - 1
    p.deep_cols = set(owned)
    bottom = p.deep_top + 1
    for z in range(p.tz1, p.tz2 + 1):
        for x in range(p.tx1, p.tx2 + 1):
            if not in_box(x, z):
                continue
            c = (x, z)
            nat = natural(x, z)
            natural_rec[f"{x},{z}"] = nat
            s = p.surf[c]
            nbs = [(n, p.surf[n]) for n in ((x + 1, z), (x - 1, z), (x, z + 1), (x, z - 1)) if n in p.surf]
            face = c not in p.wet and any(n in p.wet for n, _ in nbs)
            if c in p.wet:
                lvl = p.wet[c]
                if lvl == SEA:
                    d = p.bayd.get(c, 0)
                    v = fbm(x, z, 11, 41)
                    bed = "gravel" if d <= 2 else ("mud" if v > 0.15 or d > 16 else ("clay" if v > -0.35 else "sand"))
                else:
                    bed = "mud" if lvl - s > 1 else ("gravel" if rnd(x, z, 42) < 0.4 else "clay")
                ground[x, s, z] = bed
                for y in range(s - 1, bottom - 1, -1):
                    ground[x, y, z] = "dirt" if s - y <= 2 and bed != "gravel" else "stone"
                for y in range(s + 1, lvl + 1):
                    ground[x, y, z] = "water"
                clear_from = lvl + 1
            else:
                blk = p.surface_block(x, z)
                low = min((h for _, h in nbs), default=s)
                if c in p.rim:
                    ground[x, s, z] = blk
                    for y in range(s - 1, bottom - 1, -1):
                        ground[x, y, z] = p.rubble(x, z + y * 7, y <= SEA) if y >= low else "stone"
                elif face and p.shore.get(c, 99) == 1 and c not in p.bld:
                    ground[x, s, z] = blk if blk in ("polished_deepslate",) or c in p.pier else "polished_deepslate"
                    for y in range(s - 1, bottom - 1, -1):
                        ground[x, y, z] = quay_block(x, y, z) if y >= low - 1 else "stone"
                else:
                    ground[x, s, z] = blk
                    soil = blk in ("grass_block", "podzol", "moss_block", "mud", "rooted_dirt", "coarse_dirt",
                                   "packed_mud")
                    drop = s - low
                    sun = [n for n, h in nbs if h < s - 1]
                    lit = any((n[0] - x) * SUN[0] + (n[1] - z) * SUN[2] > 0 for n in sun)
                    for y in range(s - 1, bottom - 1, -1):
                        if face and y >= low:      # a canal's or pool's rim: a stone face down to the bed
                            ground[x, y, z] = "mossy_cobblestone" if rnd(x, y, z, 85) < 0.4 else "stone"
                        elif drop >= 3 and y > low and c not in p.bld and c not in p.road:
                            ground[x, y, z] = cliff_block(x, y, z, s, lit)
                        elif s - y <= 2 and soil:
                            ground[x, y, z] = "dirt"
                        else:
                            ground[x, y, z] = "stone"
                clear_from = s + 1
                pl = p.plant(x, z, ground[x, s, z])
                if pl:
                    for dy, b in pl:
                        plants[x, s + dy, z] = b
            if c in p.wet:
                pl = p.plant(x, z, ground[x, s, z])
                if pl:
                    for dy, b in pl:
                        plants[x, s + dy, z] = b
            ntop = nat[1] if nat else clear_from - 1
            for y in range(clear_from, max(ntop, clear_from - 1) + 1):
                ground.setdefault((x, y, z), "air")
    trees_out = []
    extras = {}
    for tx, tz, kind in tree_sites(p):
        wood, leaves, extra, anchor = tree_for(tx, tz, kind)
        base = p.surf[tx, tz] + 1
        trees_out.append((tx, tz, kind, anchor, base))
        for part, out in ((wood, trunks), (leaves, crowns), (extra, extras)):
            for (dx, dy, dz), b in part.items():
                x, y, z = tx + dx, base + dy, tz + dz
                cc = (x, z)
                if not p.own(x, z) or cc in p.bld or p.lap(cc) < CORRIDOR or cc not in p.surf:
                    continue
                if cc in p.wet and y <= p.wet[cc]:
                    continue
                if y <= p.surf[cc]:
                    continue
                if (cc in p.road or p.shore.get(cc, 99) <= 6) and y <= p.surf[cc] + 4 and part is not wood:
                    continue   # room to ride under on roads, paths and the promenade
                if cc in p.road and y <= p.surf[cc] + 4 and (dx, dz) != (0, 0):
                    continue
                if out is crowns and (x, y, z) in trunks:
                    continue
                out[x, y, z] = b
    # trunks sit on dirt, not grass
    for (x, y, z) in list(trunks):
        g = ground.get((x, y - 1, z))
        if g in ("grass_block", "podzol"):
            ground[x, y - 1, z] = "rooted_dirt"
        plants.pop((x, y, z), None)
    for k, b in extras.items():
        below = (k[0], k[1] - 1, k[2])
        if b.startswith(("cocoa", "spruce_trapdoor")) or below in trunks:
            if k not in crowns and k not in trunks:
                crowns[k] = b
    for k in list(plants):
        if k in trunks or k in crowns:
            del plants[k]
    for (x, y, z), b in list(plants.items()):
        if "half=lower" in b and (x, y + 1, z) not in plants:
            del plants[x, y, z]
        if "half=upper" in b and (x, y - 1, z) not in plants:
            del plants[x, y, z]
    for k in list(ground):
        if ground[k] == "air" and (k in trunks or k in crowns or k in plants):
            del ground[k]
    return p, ground, plants, trunks, crowns, natural_rec


def write_grid(p: Plan, cells: dict, name: str, path: Path):
    ys = [k[1] for k in cells]
    ybase = min(ys)
    height = max(ys) - ybase + 1
    cx = p.tx1 + TILE // 2
    local = {(x - cx, y - ybase, p.tz2 - z): b for (x, y, z), b in cells.items()}
    origin = [cx, ybase, p.tz2]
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


# -- the protocol for one tile --------------------------------------------------------------

CELLS = re.compile(r"(\d+) of (\d+) cells")
BEACON = ("iron_block", "beacon", "yellow_stained_glass", "green_stained_glass", "red_stained_glass")


def beacon_caused(d) -> bool:
    """A difference that is not ours to fix: the bridge's status beacon, or grass turned to
    dirt under a solid block put on it (a beacon base, a later builder's work)."""
    if d.get("found", "").split("[")[0] in BEACON:
        return True
    if d.get("want", "").startswith(("grass_block", "podzol", "moss_block")) and d.get("found", "").startswith("dirt"):
        x, y, z = d["at"]
        try:
            return not cmd(f"execute if block {x} {y + 1} {z} #minecraft:replaceable").startswith("Test passed")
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
    at = [str(v) for v in origin]
    rel = str(Path("app") / path)
    nonbt = ["--no-nbt"] if os.environ.get("BRIDGE_OFFLINE") else []   # the tile grids are kept anyway
    r = bridge("put", rel, "--at", *at, "--facing", "north", "--say", say, "--by", BY, *nonbt)
    if r.returncode:
        log("  put said: " + (r.stdout[-400:] + r.stderr[-400:]).replace("\n", " "))
    clean, line = compare(rel, at)
    tries = 0
    while not clean and tries < 3 and server_up():
        tries += 1
        stem = json.loads(path.read_text())["name"]
        from bridge import ledger
        fix = Path("out") / f"{ledger.slug(stem)}.fix.grid.json"
        if not fix.exists():
            break
        bridge("put", str(Path("app") / fix), "--at", *at, "--facing", "north", "--say", say, "--by", BY, *nonbt)
        clean, again = compare(rel, at)
        line += f" | fix {tries}: {again}"
    return clean, line


def done_tiles() -> set:
    try:
        return {tuple(v) for v in json.loads((CIR / "ground_done.json").read_text())}
    except Exception:
        return set()


def mark_done(i, j):
    p = CIR / "ground_done.json"
    try:
        done = json.loads(p.read_text())
    except Exception:
        done = []
    if [i, j] not in done:
        done.append([i, j])
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(done))
    tmp.replace(p)


def do_tile(i, j, dry=False):
    t0 = time.time()
    NATURAL.clear()
    x1, z1, x2, z2 = tile_box(i, j)
    if dry:
        return _plan_tile(i, j, t0, dry=True)
    status(f"Ground tile {i},{j}")
    with held(max(BX1, x1 - 32), max(BZ1, z1 - 32), min(BX2, x2 + 32), min(BZ2, z2 + 32)):
        cmd("save-all flush")
        global _world
        _world = None
        return _plan_tile(i, j, t0)


def _plan_tile(i, j, t0, dry=False):
    p, ground, plants, trunks, crowns, natural_rec = build(i, j)
    if not ground:
        if not dry:
            mark_done(i, j)
        return True
    (HERE / "natural").mkdir(parents=True, exist_ok=True)
    nf = HERE / "natural" / f"{i}_{j}.json"
    if not dry and not nf.exists():
        nf.write_text(json.dumps(natural_rec))
    g1 = TILES / f"ground_{i}_{j}.grid.json"
    g2 = TILES / f"trunks_{i}_{j}.grid.json"
    g3 = TILES / f"crowns_{i}_{j}.grid.json"
    g0 = TILES / f"deep_{i}_{j}.grid.json"
    o0 = write_deep_grid(p, g0)
    o1 = write_grid(p, ground, f"{NAME} ground {i} {j}", g1)
    o2 = write_grid(p, trunks, f"{NAME} trunks {i} {j}", g2) if trunks else None
    o3 = write_grid(p, {**crowns, **plants}, f"{NAME} crowns {i} {j}", g3) if crowns or plants else None
    surf = [p.surf[c] for c in p.surf if p.own(*c)]
    wet = sum(1 for c in p.wet if p.own(*c))
    rim = sum(1 for c in p.rim if p.own(*c))
    log(f"tile {i},{j}: y {min(surf)}..{max(surf)}, {len(ground)} ground ({wet} wet, {rim} rim columns), "
        f"{len(trunks)} wood, {len(crowns)} leaves, {len(plants)} plants; plan {time.time() - t0:.0f}s")
    if dry:
        return p, ground, plants, trunks, crowns
    res = []
    if o0:
        status(f"Deep ground {i},{j}")
        res.append(put_and_check(g0, o0, f"{NAME}: deep ground tile {i},{j}"))
    res.append(put_and_check(g1, o1, f"{NAME}: ground tile {i},{j}"))
    if o2:
        status(f"Trunks tile {i},{j}")
        res.append(put_and_check(g2, o2, f"{NAME}: trunks tile {i},{j}"))
    if o3:
        status(f"Planting tile {i},{j}")
        res.append(put_and_check(g3, o3, f"{NAME}: planting tile {i},{j}"))
    ok = all(c for c, _ in res)
    if ok:
        mark_done(i, j)
    log(f"  {'DONE' if ok else 'NOT CLEAN'} in {time.time() - t0:.0f}s; " + " / ".join(l for _, l in res))
    return ok


# -- the order: along the lap from the start of the pit straight, then the rest -------------

PRIORITY = [   # after the lap: the landmarks the widened area was made for
    (21600, 5950, 21900, 6300),   # the Flame Towers on the Highland Park hill
    (24250, 4450, 24850, 4950),   # the Crescent development: City Tower 1 and the Crescent Hotel
]


def lap_order():
    chain = [W(*q) for q in json.load(open(f"out/geo/{SLUG}.lap_points.json"))]
    sx, sz = F["main_straight_start"][0], F["main_straight_start"][2]
    s0 = min(range(len(chain)), key=lambda n: math.dist(chain[n], (sx, sz)))
    chain = chain[s0:] + chain[:s0] + [chain[s0]]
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
        return min(math.dist((cx, cz), q) for q in chain[::4])
    rest.sort(key=dist)
    early = []
    for (ax, az, bx, bz) in PRIORITY:
        for i in range((ax - BX1) // TILE, (bx - BX1) // TILE + 1):
            for j in range((az - BZ1) // TILE, (bz - BZ1) // TILE + 1):
                if 0 <= i < NI and 0 <= j < NJ and (i, j) not in early:
                    early.append((i, j))
    head = order[:6]
    order = head + [t for t in early if t not in head] + [t for t in order[6:] if t not in early]
    rest = [t for t in rest if t not in early]
    # tiles that were in the old box's edge band and are inside now: put again (lap tiles first)
    return order, rest


def plan_picture(i1, j1, i2, j2):
    from bridge.survey import color, png
    pics = {}
    for j in range(j1, j2 + 1):
        for i in range(i1, i2 + 1):
            _, ground, plants, trunks, crowns, _ = build(i, j)
            for d in (ground, plants, trunks, crowns):
                for (x, y, z), b in d.items():
                    if b == "air":
                        continue
                    if (x, z) not in pics or y > pics[x, z][0]:
                        pics[x, z] = (y, b)
    x1, z1 = BX1 + TILE * i1, BZ1 + TILE * j1
    x2, z2 = min(BX2, BX1 + TILE * (i2 + 1) - 1), min(BZ2, BZ1 + TILE * (j2 + 1) - 1)
    rows = []
    for z in range(z1, z2 + 1):
        row = []
        for x in range(x1, x2 + 1):
            if (x, z) not in pics:
                row.append((0, 0, 0))
                continue
            y, b = pics[x, z]
            r, g, bl = color(b.split("[")[0])
            sl = y - pics.get((x - 1, z - 1), (y,))[0]
            k = max(0.55, min(1.4, 1 + 0.08 * sl))
            row.append(tuple(max(0, min(255, int(v * k))) for v in (r, g, bl)))
        rows.append(row)
    out = Path("out") / f"{SLUG}-ground-plan-{i1}-{j1}-{i2}-{j2}.png"
    out.write_bytes(png(rows, scale=1))
    print(out)


def loop(n=999):
    """Every tile not done yet, lap first. A tile is done only after every grid compares clean;
    one that does not is tried again later (three tries at most). If this file changes while
    running, the loop restarts itself between tiles to use the new code."""
    start_mtime = SELF.stat().st_mtime
    wait_server()
    release_leftovers()
    lap, rest = lap_order()
    order = lap + rest
    tries = {}
    while n > 0:
        if SELF.stat().st_mtime != start_mtime:
            log("generator changed: restarting with the new code")
            os.execv(sys.executable, [sys.executable, str(SELF), *sys.argv[1:]])
        todo = [t for t in order if t not in done_tiles() and tries.get(t, 0) < 3]
        if not todo:
            break
        t = todo[0]
        ok = False
        try:
            ok = do_tile(*t)
        except (Exception, SystemExit) as e:
            traceback.print_exc()
            log(f"tile {t[0]},{t[1]} FAILED: {e!r}")
        if not ok:
            tries[t] = tries.get(t, 0) + 1
        n -= 1
    left = [t for t in order if t not in done_tiles()]
    log(f"loop finished: {len(order) - len(left)} of {len(order)} tiles done; not done: {left}")
    if not left:
        x1, z1, x2, z2 = F["world_box"]
        r = bridge("beacons", str(x1), str(z1), str(x2), str(z2), "--clear")
        log("beacons: " + (r.stdout.strip().splitlines() or [r.stderr.strip()[-200:]])[-1])
    status()


def main():
    os.chdir(Path(__file__).resolve().parents[3])
    c = sys.argv[1] if len(sys.argv) > 1 else "order"
    if c == "order":
        lap, rest = lap_order()
        print(f"{len(lap)} lap tiles: {lap}")
        print(f"{len(rest)} others: {rest}")
    elif c == "tile":
        if "--dry" not in sys.argv:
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
