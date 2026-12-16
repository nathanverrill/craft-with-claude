#!/usr/bin/env python3
"""Marina Bay Street Circuit, the ground: any 128 x 128 tile of the SIN plot, in synn0's way.

Run from app/:
    python3 builds/marina_bay/ground/gen.py order             # the tiles, lap first
    python3 builds/marina_bay/ground/gen.py tile I J [--dry]  # one tile: hold, read, grids, put, compare, done
    python3 builds/marina_bay/ground/gen.py loop [N]          # every tile not done (restart-safe), relights first
    python3 builds/marina_bay/ground/gen.py plan I J [I2 J2]  # a top-down picture of the planned ground
    python3 builds/marina_bay/ground/gen.py relight I J       # re-put one done tile's lights from lighting.json

Purpose: the reclaimed waterfront Singapore built round Marina Bay, the stage of a night
street race. People walk the promenades, sit on the Padang and Esplanade lawns, wander the
Gardens by the Bay. The ground is quiet; the focal point is the bay itself, a still dark
water sheet ringed by pale promenades, with Marina Bay Sands and the Flyer at its rim (the
buildings builder's). Boulevards are squeezed under dark rain-tree canopies, then release
onto the bright waterfront.

Heights: the terrain file is useless over the city (towers and noise), so the ground is
modelled: reclaimed Marina Centre, Marina South and the Bayfront at 3 to 4 m, the Civic
District at 5 to 7 m, rising to about 12 m at the foot of Fort Canning (west edge). Gentle
mounds in parks and gardens. Sea and bay water at y 62 (Marina Reservoir is held at sea
level by the barrage), the bay floor shelving from the quays to about 9 m deep.

Value, dark to light: bay floor mud and clay; mossy stone at the waterline; quay faces of
stone bricks; a dark andesite coping as the edge line; pale promenade paving (lightest,
the lit edge); mid-grey asphalt; green lawns; dark canopies. Trees: rain trees (wide
umbrella crowns, dark bark, epiphytes on the limbs) on boulevards and lawns, angsana and
tembusu in parks, palms along the water and in the Gardens.

Light is a separate pass driven by lighting.json, which follows mead's LIGHTING.md (part for
synn0): the bay stays a dark mirror; low lantern posts every 8 m on the quay edge with a sea
lantern set in the quay wall under each; warm hanging street lanterns in the Civic District,
cool end rods by Marina Centre and MBS; green froglights flush beside park paths under moss;
a warm shroomlight hidden in one crown in three; faked reflections (dashed sunken glass over
light) under the Flyer, MBS, the Fullerton and the Esplanade. When lighting.json or this file changes, the running
loop re-puts the lights of every done tile (restoring cells a lamp no longer uses).

Passes per tile (each put as soon as written, then compared): 1 ground and water,
2 trunks and limbs, 3 crowns and plants, 4 lights. A tile is marked done in
ground_done.json only after every pass compares clean.

Map data (c) OpenStreetMap contributors (ODbL); aerial reference Imagery (c) Esri, Maxar,
Earthstar Geographics (looked at, never placed).
"""

import contextlib
import hashlib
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

SLUG = "marina_bay"
NAME = "Marina Bay"
HERE = Path(f"builds/{SLUG}/ground")
CIR = Path(f"builds/{SLUG}")
TILES = HERE / "tiles"
LIGHTING = HERE / "lighting.json"
F = json.load(open(CIR / "frame.json"))
FRAME = geo.Frame(F["lat0"], F["lon0"], F["scale"], F["x0"], F["z0"], F["y0"], F["base"])
BX1, BZ1, BX2, BZ2 = F["world_box"]
TILE = F["tile"]
NI = (BX2 - BX1) // TILE + 1
NJ = (BZ2 - BZ1) // TILE + 1
S = F["scale"]                        # metres a block
SEA = F["sea_y"]                      # top water block, y 62
M = 30                                # margin planned round a tile, so tiles agree at seams
CORRIDOR = 25 / S                     # 25 m either side of the lap: no plants, trees or lamps
SHELL = 6
DEEP = 30
EASE = 0.3                            # the edge band: at most this many blocks up per block across
BAY_FLOOR = 53                        # the bay's deepest floor (9 m of water)
RIVER_FLOOR = 57
SUN = (0.3, 0.75, 0.6)                # light from the south and a little east
ROOT = Path(os.getcwd()).parent
BY = "synn0-marina_bay"
SELF = Path(__file__).resolve()

# the modelled ground: (x, z, metres above sea); inverse-distance blended
ANCHORS = [
    (40100, 20950, 12.0),   # foot of Fort Canning
    (40080, 21250, 9.0),
    (40350, 21000, 7.0),    # City Hall, St Andrew's
    (40530, 21350, 5.0),    # the Padang
    (40700, 20700, 6.0),    # Bras Basah
    (40950, 20950, 4.5),    # Raffles City, Suntec
    (40300, 21700, 4.0),    # Boat Quay
    (40350, 22050, 5.0),    # Raffles Place
    (40150, 22300, 6.0),    # Telok Ayer
    (40800, 21700, 3.5),    # Esplanade waterfront
    (41100, 21250, 3.5),    # Marina Centre
    (41626, 21561, 3.0),    # the pit straight
    (41750, 20850, 4.0),    # Nicoll Highway
    (41350, 22100, 4.0),    # Marina South, MBS
    (41800, 22250, 4.0),    # Gardens by the Bay
    (40700, 22250, 4.0),    # Marina Bay Financial Centre
]
NO_WATER_IDS = {172307481}            # the Rain Oculus is part of the Shoppes (buildings builder)
PLAZA_IDS = {1221351351, 20185412}    # NS Square (the old Float), a public square by 2027
SUPERTREE_GROVE = 171979084           # paved grove with low beds: no tall trees (the Supertrees are keralis's)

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
        if t.get("man_made") == "tower" and closed(f) and "building" not in t:
            e = edges_of(f)            # the Supertrees' footprints: left clear for the buildings builder
            buildings.append({"id": f["id"], "edges": e, "bbox": bbox_of(e)})
            continue
        if f["id"] == SUPERTREE_GROVE:
            e = edges_of(f)
            bx = bbox_of(e)
            polys.append({"cls": "S", "edges": e, "bbox": bx, "area": (bx[2] - bx[0]) * (bx[3] - bx[1]),
                          "name": t.get("name", "")})
            continue
        if f["id"] in PLAZA_IDS:
            e = edges_of(f)
            polys.append({"cls": "Q", "edges": e, "bbox": bbox_of(e), "area": 1e5})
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
        if t.get("natural") == "water" and f["id"] not in NO_WATER_IDS and closed(f):
            e = edges_of(f)
            kind = "bay" if t.get("water") in ("reservoir", "river") else "lake"
            (bay if kind == "bay" else lakes).append({"id": f["id"], "edges": e, "bbox": bbox_of(e),
                                                      "river": t.get("water") == "river"})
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
    # the open sea: right of the coastline (land is on its left), closed far out to sea
    for chain in chain_lines(coast):
        p = [W(*q) for q in chain]
        if len(p) < 2 or p[0] == p[-1]:
            continue

        def right(a, b):
            dx, dz = b[0] - a[0], b[1] - a[1]
            n = math.hypot(dx, dz) or 1
            return (-dz / n * 6000, dx / n * 6000)
        ra, rb = right(p[0], p[1]), right(p[-2], p[-1])
        ring = p + [(p[-1][0] + rb[0], p[-1][1] + rb[1]), (p[0][0] + ra[0], p[0][1] + ra[1]), p[0]]
        e = [(a[0], a[1], b[0], b[1]) for a, b in zip(ring, ring[1:])]
        bay.append({"id": "sea", "edges": e, "bbox": bbox_of(e), "river": False})
    lap = [W(*q) for q in json.load(open(f"out/geo/{SLUG}.lap_points.json"))]
    data = {"bay": bay, "lakes": lakes, "polys": polys, "buildings": buildings, "roads": roads,
            "trees": trees, "rows": rows, "piers": piers,
            "lap": [(a[0], a[1], b[0], b[1]) for a, b in zip(lap, lap[1:] + lap[:1])]}
    cache.write_bytes(pickle.dumps(data))
    return data


MAP = load_map()


def model_m(x, z):
    """The modelled ground, metres above sea."""
    num = den = 0.0
    for ax, az, m in ANCHORS:
        w = 1.0 / ((x - ax) ** 2 + (z - az) ** 2 + 160.0 ** 2)
        num += w * m
        den += w
    return num / den + 0.35 * fbm(x, z, 150, 5)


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
        self.wet = {}      # c -> water level (sea 62 or a lake level)
        for c in cells:
            x, z = c
            if c in self.bay:
                d = self.bayd.get(c, 32)
                lo = RIVER_FLOOR if c in self.river else BAY_FLOOR
                real = max(lo, SEA - 3 - d / 3.5) + 0.8 * fbm(x, z, 23, 21)
            elif c in self.pier:
                real = FRAME.y0 + self.deck.get(c, 2.0) / FRAME.vscale - 1
            else:
                real = FRAME.y0 + model_m(x, z) / FRAME.vscale
                if cover.get(c) in ("g", "G", "F") and c not in self.road and c not in self.bld:
                    real += 1.6 * max(0.0, fbm(x, z, 45, 9))      # gentle garden mounds
            de = min(x - BX1, BX2 - x, z - BZ1, BZ2 - z)
            if de < 200 / S:
                nat = natural(x, z)
                if nat:
                    k = EASE * (1 + 0.3 * fbm(x, z, 60, 12))
                    lim = max(0.0, de + 8 * fbm(x, z, 50, 13)) * k
                    real = min(max(real, nat[0] - lim), nat[0] + lim)
                    real = min(real, 318)
            y = math.floor(real + 0.5)
            self.surf[c] = y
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
        """Pale promenade granite: smooth stone in broad blotches of polished diorite."""
        v = fbm(x, z, 18, 31)
        if v > 0.3:
            return "polished_andesite"
        if (x % 6 == 0 or z % 6 == 0) and rnd(x, z, 32) < 0.06:
            return "polished_andesite"
        return "smooth_stone"

    def pavement(self, x, z):
        return "smooth_stone" if fbm(x, z, 30, 33) > -0.45 else "light_gray_concrete"

    def surface_block(self, x, z):
        c = (x, z)
        if c in self.pier:
            return "polished_deepslate" if self.shore.get(c, 99) == 1 else "smooth_stone"
        if c in self.bld:
            return "stone"
        if c in self.road:
            kind, hw = self.road[c]
            if kind == "R":
                return "gray_concrete"
            return self.pavement(x, z)
        sh = self.shore.get(c, 99)
        if sh == 1:
            return "polished_deepslate"           # the coping: the dark edge line over the water
        cov = self.cover.get(c)
        if sh <= 6 and cov not in ("F", "s"):
            return self.paving(x, z)
        if cov == "Q":
            return self.paving(x, z)
        if cov == "S":    # the grove: pale paving with grass beds in drifts
            return "grass_block" if fbm(x, z, 16, 37) > -0.1 else self.paving(x, z)
        if cov == "P":
            return "gray_concrete"
        if cov == "C":
            v = fbm(x, z, 14, 34)
            return "packed_mud" if v > 0.3 else ("gravel" if v < -0.4 else "coarse_dirt")
        if self.wdist.get(c, 9) == 1 and cov in ("G", "g", "F", "s"):
            return "moss_block" if rnd(x, z, 35) < 0.5 else "mud"
        if cov in ("F",):
            n = fbm(x, z, 12, 36)
            return "podzol" if n < -0.35 else ("rooted_dirt" if n > 0.55 else "grass_block")
        if cov in ("g", "G", "s", "p"):
            return "grass_block"
        # unmapped city ground: pavement by roads and buildings, else a grass verge
        if self.rdist.get(c, 9) <= 3 or self.bdist.get(c, 9) <= 2 or self.qdist.get(c, 9) <= 0:
            return self.pavement(x, z)
        return "grass_block"

    def plant(self, x, z, surface):
        c = (x, z)
        if c in self.wet:
            lvl = self.wet[c]
            if lvl > SEA and lvl - self.surf[c] <= 2 and rnd(x, z, 64) < 0.12 and vnoise(x, z, 7, 65) > 0.1:
                return [(lvl - self.surf[c] + 1, "lily_pad")]
            return None
        if self.lap(c) < CORRIDOR or c in self.bld or c in self.road:
            return None
        if surface not in ("grass_block", "podzol", "moss_block", "rooted_dirt"):
            return None
        cov = self.cover.get(c)
        r = rnd(x, z, 21)
        if self.wdist.get(c, 9) == 1 and cov in ("G", "g", "F"):
            if r < 0.25:
                return [(1, "tall_grass[half=lower]"), (2, "tall_grass[half=upper]")]
            return None
        if cov == "F":
            if vnoise(x, z, 10, 22) > 0.3 and r < 0.5:
                return [(1, "large_fern[half=lower]"), (2, "large_fern[half=upper]")] if r < 0.15 else [(1, "fern")]
            if r < 0.15:
                return [(1, "short_grass")]
            return None
        if cov == "G":
            # flower beds in same-colour drifts, peeking from grass
            nf = vnoise(x, z, 9, 23)
            if nf > 0.45:
                k = h32(x // 9, z // 9, 24) % 5
                fl = ("pink_tulip", "red_tulip", "orange_tulip", "allium", "azure_bluet")[k]
                return [(1, fl)] if r < 0.55 else [(1, "short_grass")]
            if nf < -0.55 and r < 0.35:
                return [(1, "fern")]
            return [(1, "short_grass")] if r < 0.12 else None
        if cov == "s":
            return [(1, "bush")] if r < 0.1 else ([(1, "short_grass")] if r < 0.4 else None)
        if cov == "S":
            nf = vnoise(x, z, 7, 25)
            if nf > 0.3:
                return [(1, ("pink_tulip", "allium", "azure_bluet")[h32(x // 8, z // 8, 26) % 3])] if r < 0.5 else [(1, "fern")]
            return [(1, "short_grass")] if r < 0.3 else None
        if cov == "p":
            return None                          # the Padang and pitches are mown
        return [(1, "short_grass")] if r < 0.05 else None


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


def rain_tree(seed, H):
    """Samanea saman: a short dark trunk, limbs spreading low and wide, a flat umbrella crown
    about twice as wide as it is tall, ferns and moss riding the limbs."""
    R = random.Random(seed)
    wood, leaves, extra = {}, {}, {}
    log = "dark_oak_log"
    trunk = max(3, int(H * R.uniform(0.25, 0.33)))
    for y in range(trunk + 1):
        wood[0, y, 0] = f"{log}[axis=y]"
    for dx, dz in R.sample(list(N4), R.randrange(2, 4)):                 # buttress roots
        wood[dx, 0, dz] = f"{log}[axis={'x' if dx else 'z'}]"
    Rc = min(12, max(6, H * R.uniform(0.55, 0.7)))
    blobs = []
    nl = R.randrange(4, 7)
    a0 = R.uniform(0, 2 * math.pi)
    for k in range(nl):
        a = a0 + 2 * math.pi * k / nl + R.uniform(-0.3, 0.3)
        d = Rc * R.uniform(0.5, 0.75)
        tip = (math.cos(a) * d, H * R.uniform(0.62, 0.75), math.sin(a) * d)
        mid = (tip[0] * 0.45, trunk + (tip[1] - trunk) * 0.55, tip[2] * 0.45)
        limb(wood, (0, trunk, 0), mid, log)
        limb(wood, mid, tip, "dark_oak_log" if d < 6 else "spruce_log")
        blobs.append((tip[0], tip[1] + 1.2, tip[2], Rc * R.uniform(0.42, 0.55), R.uniform(1.8, 2.6)))
        # an epiphyte on the limb's upper side
        mx, my, mz = round(mid[0]), round(mid[1]) + 1, round(mid[2])
        if R.random() < 0.6:
            extra[mx, my, mz] = "moss_carpet" if R.random() < 0.6 else "fern"
    blobs.append((0, H * 0.78, 0, Rc * 0.6, 2.2))
    cells = shell(ellipsoids(blobs, R), R, 0.12)
    for k in list(cells):
        if k in wood or k in extra:
            del cells[k]
    leaves = paint(cells, (0, H * 0.7, 0), ("dark_oak", "oak", "oak", "jungle"), R, 0.12)
    return wood, leaves, extra, (0, round(H * 0.62), 0)


def round_tree(seed, H, kind):
    """Angsana (a broad round crown, weeping a little) or tembusu (tall and narrow, dark)."""
    R = random.Random(seed)
    wood = {}
    log = "oak_log" if kind == "angsana" else "dark_oak_log"
    bands = ("dark_oak", "oak", "jungle") if kind == "angsana" else ("dark_oak", "dark_oak", "oak")
    cy0 = int(H * (0.4 if kind == "angsana" else 0.35))
    lean = R.uniform(0, 2 * math.pi)
    la = R.uniform(0, 0.1)
    lx, lz = math.cos(lean) * la, math.sin(lean) * la
    for y in range(cy0 + 2):
        wood[round(lx * y), y, round(lz * y)] = f"{log}[axis=y]"
    tx, tz = round(lx * cy0), round(lz * cy0)
    if kind == "angsana":
        rx = min(7, max(3.5, H * R.uniform(0.38, 0.45)))
        ry = rx * R.uniform(0.6, 0.75)
    else:
        rx = min(4.5, max(2.5, H * R.uniform(0.2, 0.26)))
        ry = rx * R.uniform(1.5, 1.9)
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
    cells = shell(ellipsoids(blobs, R), R, 0.12)
    for k in list(cells):
        if k in wood:
            del cells[k]
    leaves = paint(cells, (tx, cy, tz), bands, R, 0.1)
    if kind == "angsana":   # a weeping fringe: a few leaves hanging under the crown's rim
        for (dx, dy, dz), b in list(leaves.items()):
            if dy <= cy - ry * 0.5 and R.random() < 0.25 and (dx, dy - 1, dz) not in wood:
                leaves[dx, dy - 1, dz] = L("oak")
    return wood, leaves, {}, (tx, cy0 + 1, tz)


def palm(seed, H):
    """A coconut or royal palm: a slender trunk with a slight lean, a crown of drooping fronds."""
    R = random.Random(seed)
    wood, leaves, extra = {}, {}, {}
    royal = R.random() < 0.4
    log = "pale_oak_log" if royal else "jungle_log"
    a = R.uniform(0, 2 * math.pi)
    la = 0 if royal else R.uniform(0.05, 0.18)
    pos = (0, 0)
    for y in range(H):
        pos = (round(math.cos(a) * la * y * y / H), round(math.sin(a) * la * y * y / H))
        wood[pos[0], y, pos[1]] = f"{log}[axis=y]"
    tx, tz = pos
    top = H
    leaves[tx, top, tz] = L("jungle")
    if royal:
        wood[tx, top - 1, tz] = "moss_block"   # the green crownshaft
    nf = R.randrange(7, 10)
    a0 = R.uniform(0, 2 * math.pi)
    for k in range(nf):
        b = a0 + 2 * math.pi * k / nf + R.uniform(-0.2, 0.2)
        ln = R.uniform(3.2, 4.6)
        up = R.uniform(0.2, 0.6)
        for s in range(1, int(ln * 2) + 1):
            d = s / 2
            dy = round(up * d - 0.18 * d * d)
            p = (tx + round(math.cos(b) * d), top + dy, tz + round(math.sin(b) * d))
            if p not in wood:
                lit = math.cos(b) * SUN[0] + math.sin(b) * SUN[2] > -0.2
                leaves[p] = L("jungle" if lit else "oak")
    if not royal:
        for dx, dz, f in ((1, 0, "west"), (-1, 0, "east"), (0, 1, "north"), (0, -1, "south")):
            if R.random() < 0.35 and (tx + dx, top - 2, tz + dz) not in leaves:
                extra[tx + dx, top - 2, tz + dz] = f"cocoa[age=2,facing={f}]"
    return wood, leaves, extra, None


def shrub(seed, size):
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
                            L(R.choice(("azalea", "azalea", "flowering_azalea", "oak")))
    return {}, leaves, {}, None


HEIGHTS = {"rain": (14, 20), "angsana": (11, 16), "tembusu": (14, 19), "palm": (9, 15), "shrub": (1, 2)}
RADIUS = {"rain": 11, "angsana": 7, "tembusu": 5, "palm": 5, "shrub": 3}


def tree_for(x, z, kind):
    seed = h32(x, z, 99)
    R = random.Random(seed)
    lo, hi = HEIGHTS[kind]
    H = max(4, round(R.randrange(lo, hi + 1) / S))
    if kind == "rain":
        return rain_tree(seed, H)
    if kind == "palm":
        return palm(seed, H)
    if kind == "shrub":
        return shrub(seed, R.uniform(1.2, 2.0))
    return round_tree(seed, H, kind)


def tree_sites(p: Plan):
    """Seeded tree positions near this tile: (x, z, kind)."""
    reach = 13
    cands = []
    G = round(12 / S)
    for gx in range((p.tx1 - reach) // G, (p.tx2 + reach) // G + 1):
        for gz in range((p.tz1 - reach) // G, (p.tz2 + reach) // G + 1):
            x = gx * G + h32(gx, gz, 1) % G
            z = gz * G + h32(gx, gz, 2) % G
            cands.append((x, z, rnd(gx, gz, 3), rnd(gx, gz, 4), "grid"))
    for x, z in MAP["trees"]:
        cands.append((math.floor(x), math.floor(z), 0.0, rnd(math.floor(x), math.floor(z), 5), "map"))
    for x, z in MAP["rows"]:
        cands.append((math.floor(x), math.floor(z), 0.0, rnd(math.floor(x), math.floor(z), 6), "map"))
    # street trees: rain trees along the big roads, on the verge either side, every 14 m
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
            k0 = math.ceil((ax * 0.37 + az * 0.61) / (14 / S))
            n = int(Ls / (14 / S))
            for k in range(n + 1):
                t = k * 14 / S
                for side in (1, -1):
                    x = ax + ux * t - uz * off * side
                    z = az + uz * t + ux * off * side
                    cands.append((math.floor(x), math.floor(z), 0.0, rnd(math.floor(x), math.floor(z), 7 + k0), "street"))
    out = []
    taken = []
    for x, z, keep, pick, src in cands:
        if not (p.tx1 - reach <= x <= p.tx2 + reach and p.tz1 - reach <= z <= p.tz2 + reach):
            continue
        c = (x, z)
        if not in_box(x, z) or not p.dry(c):
            continue
        cov = p.cover.get(c)
        near_bay = p.shore.get(c, 99) <= 8 or any(p.shore.get((x + a, z + b), 99) <= 8 for a, b in ((20, 0), (-20, 0), (0, 20), (0, -20)))
        if src == "grid":
            if cov == "F":
                if keep > 0.85:
                    continue
                kind = ("tembusu", "angsana", "rain", "shrub", "palm")[min(4, int(pick * 5))]
            elif cov == "G":
                if keep > 0.4:
                    continue
                kind = "palm" if pick < 0.35 else ("shrub" if pick < 0.6 else ("angsana" if pick < 0.8 else "rain"))
            elif cov == "g":
                if keep > 0.22:
                    continue
                kind = "rain" if pick < 0.45 else ("angsana" if pick < 0.7 else ("tembusu" if pick < 0.85 else "palm"))
            elif cov in ("s", "S"):
                if keep > (0.5 if cov == "s" else 0.3):
                    continue
                kind = "shrub"
            elif cov is None and p.surface_block(x, z) == "grass_block":
                if keep > 0.1:
                    continue
                kind = "angsana" if pick < 0.5 else "shrub"
            else:
                continue
            if near_bay and kind in ("rain", "tembusu") and pick < 0.7:
                kind = "palm"
        elif src == "street":
            if cov == "S":
                continue
            if p.surface_block(x, z) not in ("grass_block", "smooth_stone", "light_gray_concrete"):
                continue
            kind = "palm" if near_bay else "rain"
        else:
            kind = "palm" if near_bay and pick < 0.6 else ("rain" if pick < 0.55 else "angsana")
            if cov == "S":
                kind = "shrub"
        # near the lap, smaller trees; nothing inside the corridor's reach
        rad = RADIUS[kind]
        if p.lap(c) < CORRIDOR + rad + 1:
            if kind in ("rain", "angsana", "tembusu") and p.lap(c) >= CORRIDOR + RADIUS["palm"] + 1:
                kind = "palm"
                rad = RADIUS[kind]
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


# -- lights -------------------------------------------------------------------------------

def lighting():
    try:
        return json.loads(LIGHTING.read_text())
    except Exception:
        return {}


def lighting_hash():
    h = hashlib.sha1()
    for f in (LIGHTING, SELF):
        try:
            h.update(f.read_bytes())
        except Exception:
            pass
    return h.hexdigest()[:12]


def spaced(cands, spacing, seed):
    """One cell per spacing x spacing square of the world, the one nearest its centre."""
    best = {}
    for c in cands:
        sq = (c[0] // spacing, c[1] // spacing)
        mx = sq[0] * spacing + spacing / 2 + (rnd(sq[0], sq[1], seed) - 0.5) * spacing * 0.4
        mz = sq[1] * spacing + spacing / 2 + (rnd(sq[0], sq[1], seed + 1) - 0.5) * spacing * 0.4
        d = (c[0] - mx) ** 2 + (c[1] - mz) ** 2
        if sq not in best or d < best[sq][0]:
            best[sq] = (d, c)
    return [v[1] for v in best.values()]


def in_zone(post, c):
    """The first zone (a world box) holding the cell, else {}."""
    for z in post.get("zones", []):
        x1, z1, x2, z2 = z["box"]
        if x1 <= c[0] <= x2 and z1 <= c[1] <= z2:
            return z
    return {}


def light_cells(p: Plan, trees_out, crowns, trunks):
    """{(x, y, z): block} for the lights pass, from lighting.json (which follows LIGHTING.md)."""
    spec = lighting()
    out = {}
    allc = [c for c in p.cells() if in_box(*c)]

    def free(c, keep):
        return p.dry(c) and c not in p.bld and c not in p.road and p.lap(c) >= keep and c not in p.pier \
            and not any((c[0], y, c[1]) in trunks for y in range(p.surf[c] + 1, p.surf[c] + 4))
    for k, post in enumerate(spec.get("posts", [])):
        where, sp, inset = post.get("where"), max(4, round(post.get("spacing", 20) / S)), post.get("inset", 1)
        keep = post.get("keep_off_lap", spec.get("keep_off_lap", 25)) / S
        toward = None
        if where == "promenade":
            cands = [c for c in allc if p.shore.get(c) == 1 + inset and free(c, keep)]
        elif where == "street":
            roads = set(post.get("roads", LIT_ROADS))
            lit = [c for c, v in p.road.items() if v[0] == "R" and v[1] in roads]
            toward = bfs_dist(p.reg, lit, inset + 2)
            cands = [c for c in allc if toward.get(c) == inset + 1 and free(c, keep) and p.shore.get(c, 99) > 4]
        elif where == "park_path":
            paths = [c for c, v in p.road.items() if v[0] == "q" and p.cover.get(c) in tuple(post.get("covers", "gGF"))]
            d = bfs_dist(p.reg, paths, inset)
            cands = [c for c in allc if d.get(c) == inset and free(c, keep) and p.shore.get(c, 99) > 4
                     and p.cover.get(c) in tuple(post.get("covers", "gGF"))]
        elif where == "plaza":
            cands = [c for c in allc if p.cover.get(c) == "Q" and free(c, keep) and p.shore.get(c, 99) > 6]
        else:
            continue
        for c in spaced(cands, sp, 300 + k):
            if not p.own(*c):
                continue
            s = p.surf[c]
            if post.get("flush"):        # a light set flush in the ground, a cover on it
                out[c[0], s, c[1]] = post["flush"]
                if post.get("cap"):
                    out[c[0], s + 1, c[1]] = post["cap"]
                continue
            zone = in_zone(post, c)
            stack = list(post.get("stack", []))
            if zone.get("top"):
                stack.append(zone["top"])
            for dy, b in enumerate(stack, start=1):
                out[c[0], s + dy, c[1]] = b
            arm = zone.get("arm", post.get("arm"))
            hang = zone.get("hang", post.get("hang"))
            if arm and toward is not None:
                for dx, dz in N4:
                    a = (c[0] + dx, c[1] + dz)
                    if toward.get(a, 99) < toward[c] and p.own(*a) and a not in p.bld:
                        out[a[0], s + len(stack), a[1]] = arm
                        if hang:
                            out[a[0], s + len(stack) - 1, a[1]] = hang
                        break
            under = post.get("under")
            if under and s >= under["y"] + 1 and p.shore.get(c) == 1:
                out[c[0], under["y"], c[1]] = under["block"]
    up = spec.get("canopy_uplight")
    if up:
        keep = up.get("keep_off_lap", 25) / S
        for (tx, tz, kind, anchor, base) in trees_out:
            if anchor is None or kind not in up.get("trees", []) or rnd(tx, tz, 401) >= up.get("chance", 1):
                continue
            ax, ay, az = anchor
            cell = (tx + ax, base + ay, tz + az)
            # hidden under the crown, beside the trunk: the canopy reads as a dark mass with a warm core
            for dx, dz in N4:
                q = (cell[0] + dx, cell[1], cell[2] + dz)
                if q not in trunks and p.own(q[0], q[2]) and p.lap((q[0], q[2])) >= keep:
                    out[q] = up.get("block", "shroomlight")
                    break
    qg = spec.get("quay_glow")
    if qg:
        y = SEA - qg.get("below_water", 1)
        cands = [c for c in allc if p.shore.get(c) == 1 and p.surf.get(c, 0) >= SEA]
        for c in spaced(cands, max(4, round(qg.get("spacing", 10) / S)), 500):
            if p.own(*c):
                out[c[0], y, c[1]] = qg.get("block", "sea_lantern")
    # faked reflections: dashed sunken columns of glass over light under each landmark,
    # pointing away from it across the water
    for k, r in enumerate(spec.get("reflections", [])):
        cx, cz = r["centre"]
        rad = r.get("radius", 120) / S
        starts = [c for c in allc if p.wet.get(c) == SEA and p.bayd.get(c) == 1
                  and math.hypot(c[0] - cx, c[1] - cz) <= rad]
        glass = r.get("glass", ["light_blue_stained_glass"])
        lo, hi = r.get("length", [6, 15])
        ylight, yglass = r.get("y", [60, 61])
        for st in spaced(starts, max(2, round(r.get("every", 3) / S)), 700 + k):
            dx, dz = st[0] - cx, st[1] - cz
            n = math.hypot(dx, dz) or 1
            dx, dz = dx / n, dz / n
            ln = (lo + (hi - lo) * rnd(st[0], st[1], 701 + k)) / S
            t = 0.0
            while t <= ln:
                q = (math.floor(st[0] + 0.5 + dx * t), math.floor(st[1] + 0.5 + dz * t))
                t += 1
                if not p.own(*q) or p.wet.get(q) != SEA or p.surf.get(q, 99) >= ylight:
                    continue
                if rnd(q[0], q[1], 702 + k) >= r.get("keep", 0.33):
                    continue
                out[q[0], yglass, q[1]] = glass[h32(q[0], q[1], 703) % len(glass)]
                out[q[0], ylight, q[1]] = r.get("light", "sea_lantern")
    return out


# -- writing the tile's cube --------------------------------------------------------------

def quay_block(x, y, z):
    if y >= SEA - 1 and y <= SEA:
        return "mossy_stone_bricks" if rnd(x, y, z, 81) < 0.6 else "stone_bricks"
    if y < SEA - 1:
        return "mossy_stone_bricks" if rnd(x, y, z, 82) < 0.25 else ("cracked_stone_bricks" if rnd(x, y, z, 83) < 0.1 else "stone_bricks")
    return "stone_bricks" if rnd(x, y, z, 84) < 0.85 else "polished_andesite"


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
            nb = [p.surf[n] for n in ((x + 1, z), (x - 1, z), (x, z + 1), (x, z - 1)) if n in p.surf]
            thick = max(SHELL, s - min(nb) + 2) if nb else SHELL
            if nat:
                thick = max(thick, min(DEEP, s - nat[0] + 1))
            face = c not in p.wet and any(n in p.wet for n in ((x + 1, z), (x - 1, z), (x, z + 1), (x, z - 1)))
            if c in p.wet:
                lvl = p.wet[c]
                if lvl == SEA:
                    d = p.bayd.get(c, 0)
                    v = fbm(x, z, 11, 41)
                    bed = "gravel" if d <= 2 else ("mud" if v > 0.1 or d > 14 else ("clay" if v > -0.4 else "sand"))
                else:
                    bed = "mud" if lvl - s > 1 else ("gravel" if rnd(x, z, 42) < 0.4 else "clay")
                ground[x, s, z] = bed
                for k in range(1, thick):
                    ground[x, s - k, z] = "dirt" if k <= 2 and bed != "gravel" else "stone"
                for y in range(s + 1, lvl + 1):
                    ground[x, y, z] = "water"
                clear_from = lvl + 1
            else:
                blk = p.surface_block(x, z)
                if face and p.shore.get(c, 99) == 1 and c not in p.bld:
                    ground[x, s, z] = blk if blk in ("polished_deepslate", "smooth_stone") else "polished_deepslate"
                    low = min(p.surf[n] for n in ((x + 1, z), (x - 1, z), (x, z + 1), (x, z - 1)) if n in p.surf)
                    for y in range(s - 1, min(low, s - SHELL) - 1, -1):
                        ground[x, y, z] = quay_block(x, y, z)
                    for y in range(min(low, s - SHELL) - 1, s - thick, -1):
                        ground[x, y, z] = "stone"
                else:
                    ground[x, s, z] = blk
                    under = "dirt" if blk in ("grass_block", "podzol", "moss_block", "mud", "rooted_dirt",
                                               "coarse_dirt", "packed_mud") else "stone"
                    for k in range(1, thick):
                        ground[x, s - k, z] = under if k <= 2 else "stone"
                    if face:   # a lake's or pool's rim: a stone face down to the bed
                        low = min(p.surf[n] for n in ((x + 1, z), (x - 1, z), (x, z + 1), (x, z - 1)) if n in p.surf)
                        for y in range(s - 1, low - 1, -1):
                            ground[x, y, z] = "mossy_cobblestone" if rnd(x, y, z, 85) < 0.4 else "stone"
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
        if b.startswith("cocoa") or below in trunks:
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
    lights = light_cells(p, trees_out, crowns, trunks)
    for k in lights:
        trunks.pop(k, None)
        crowns.pop(k, None)
        plants.pop(k, None)
    for k in list(plants):
        if (k[0], k[1] - 1, k[2]) in lights:
            del plants[k]
    for k in list(ground):
        if ground[k] == "air" and (k in trunks or k in crowns or k in plants or k in lights):
            del ground[k]
    return p, ground, plants, trunks, crowns, lights, natural_rec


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
    r = bridge("put", rel, "--at", *at, "--facing", "north", "--say", say, "--by", BY)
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
        bridge("put", str(Path("app") / fix), "--at", *at, "--facing", "north", "--say", say, "--by", BY)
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


LIT = HERE / "lit.json"        # per done tile: the lighting hash its lights were put with


def lit_load():
    try:
        return json.loads(LIT.read_text())
    except Exception:
        return {}


def lit_mark(i, j, h):
    d = lit_load()
    d[f"{i},{j}"] = h
    LIT.write_text(json.dumps(d, indent=0))


def lights_file(i, j):
    return HERE / "lights" / f"{i}_{j}.json"


def do_tile(i, j, dry=False):
    t0 = time.time()
    NATURAL.clear()
    x1, z1, x2, z2 = tile_box(i, j)
    if dry:
        return _plan_tile(i, j, t0, dry=True)
    status(f"Ground tile {i},{j}")
    with held(max(BX1, x1 - 32), max(BZ1, z1 - 32), min(BX2, x2 + 32), min(BZ2, z2 + 32)):
        cmd("save-all flush")
        time.sleep(2)
        global _world
        _world = None
        return _plan_tile(i, j, t0)


def _plan_tile(i, j, t0, dry=False):
    h = lighting_hash()
    p, ground, plants, trunks, crowns, lights, natural_rec = build(i, j)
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
    g4 = TILES / f"lights_{i}_{j}.grid.json"
    o1 = write_grid(p, ground, f"{NAME} ground {i} {j}", g1)
    o2 = write_grid(p, trunks, f"{NAME} trunks {i} {j}", g2) if trunks else None
    o3 = write_grid(p, {**crowns, **plants}, f"{NAME} crowns {i} {j}", g3) if crowns or plants else None
    o4 = write_grid(p, lights, f"{NAME} lights {i} {j}", g4) if lights else None
    surf = [p.surf[c] for c in p.surf if p.own(*c)]
    log(f"tile {i},{j}: y {min(surf)}..{max(surf)}, {len(ground)} ground, {len(trunks)} wood, "
        f"{len(crowns)} leaves, {len(plants)} plants, {len(lights)} lights; plan {time.time() - t0:.0f}s")
    if dry:
        return p, ground, plants, trunks, crowns, lights
    res = [put_and_check(g1, o1, f"{NAME}: ground tile {i},{j}")]
    if o2:
        status(f"Trunks tile {i},{j}")
        res.append(put_and_check(g2, o2, f"{NAME}: trunks tile {i},{j}"))
    if o3:
        status(f"Planting tile {i},{j}")
        res.append(put_and_check(g3, o3, f"{NAME}: planting tile {i},{j}"))
    if o4:
        status(f"Lights tile {i},{j}")
        res.append(put_and_check(g4, o4, f"{NAME}: lights tile {i},{j}"))
    ok = all(c for c, _ in res)
    if ok:
        lights_file(i, j).parent.mkdir(parents=True, exist_ok=True)
        lights_file(i, j).write_text(json.dumps([[*k, b] for k, b in lights.items()]))
        lit_mark(i, j, h)
        mark_done(i, j)
    log(f"  {'DONE' if ok else 'NOT CLEAN'} in {time.time() - t0:.0f}s; " + " / ".join(l for _, l in res))
    return ok


def relight(i, j):
    """Re-put one done tile's lights from the current lighting.json; cells an old lamp used and
    the new plan does not are given back what the ground, trees and plants want there."""
    t0 = time.time()
    h = lighting_hash()
    NATURAL.clear()
    x1, z1, x2, z2 = tile_box(i, j)
    status(f"Relight tile {i},{j}")
    with held(max(BX1, x1 - 2), max(BZ1, z1 - 2), min(BX2, x2 + 2), min(BZ2, z2 + 2)):
        p, ground, plants, trunks, crowns, lights, _ = build(i, j)
        try:
            old = {tuple(v[:3]): v[3] for v in json.loads(lights_file(i, j).read_text())}
        except Exception:
            old = {}
        cells = dict(lights)
        for k in old:
            if k not in lights:
                cells[k] = trunks.get(k) or crowns.get(k) or plants.get(k) or ground.get(k) or "air"
        if not cells:
            lit_mark(i, j, h)
            return True
        g = TILES / f"relight_{i}_{j}.grid.json"
        o = write_grid(p, cells, f"{NAME} relight {i} {j}", g)
        ok, line = put_and_check(g, o, f"{NAME}: lights tile {i},{j}")
    if ok:
        lights_file(i, j).write_text(json.dumps([[*k, b] for k, b in lights.items()]))
        lit_mark(i, j, h)
    log(f"relight {i},{j}: {'clean' if ok else 'NOT CLEAN'} in {time.time() - t0:.0f}s; {line}")
    return ok


# -- the order: along the lap from the start of the pit straight, then the rest -------------

PRIORITY = [   # put early so the buildings builder can start: MBS and the Shoppes, the Supertree Grove, the domes
    (41290, 21956, 41450, 22275),
    (40994, 21838, 41380, 22327),
    (41656, 22165, 41855, 22433),
    (41751, 21973, 42033, 22143),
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
    return order, rest


def plan_picture(i1, j1, i2, j2):
    from bridge.survey import color, png
    pics = {}
    for j in range(j1, j2 + 1):
        for i in range(i1, i2 + 1):
            _, ground, plants, trunks, crowns, lights, _ = build(i, j)
            for d in (ground, plants, trunks, crowns, lights):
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


def stale_lights():
    h = lighting_hash()
    lit = lit_load()
    return [t for t in sorted(done_tiles()) if lit.get(f"{t[0]},{t[1]}") != h]


def loop(n=999):
    """Every tile not done yet, lap first; done tiles whose lights are out of date are relit
    first. A tile is done only after every grid compares clean; one that does not is tried
    again later (three tries at most). A server restart is waited out, never counted. If this
    file changes while running, the loop restarts itself between tiles to use the new code."""
    start_mtime = SELF.stat().st_mtime
    wait_server()
    release_leftovers()
    lap, rest = lap_order()
    order = lap + rest
    tries, rtries = {}, {}
    while n > 0:
        if SELF.stat().st_mtime != start_mtime:
            log("generator changed: restarting with the new code")
            os.execv(sys.executable, [sys.executable, str(SELF), *sys.argv[1:]])
        wait_server()
        stale = [t for t in stale_lights() if rtries.get(t, 0) < 3]
        if stale:
            t = stale[0]
            try:
                ok = relight(*t)
            except (Exception, SystemExit) as e:
                traceback.print_exc()
                log(f"relight {t} FAILED: {e!r}")
                ok = False
            if not ok and server_up():
                rtries[t] = rtries.get(t, 0) + 1
            continue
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
            if server_up():
                tries[t] = tries.get(t, 0) + 1
            else:
                wait_server()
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
    elif c == "relight":
        wait_server()
        relight(int(sys.argv[2]), int(sys.argv[3]))
    elif c == "plan":
        a = [int(v) for v in sys.argv[2:6]]
        if len(a) == 2:
            a += a
        plan_picture(*a)
    elif c == "loop":
        loop(int(sys.argv[2]) if len(sys.argv) > 2 else 999)


if __name__ == "__main__":
    main()
