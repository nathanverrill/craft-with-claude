#!/usr/bin/env python3
"""Monza, the ground: any 128 x 128 tile of the ITA plot, in BdoubleO100's way.

Run from app/:
    python3 builds/monza/ground/gen.py order             # the tiles, lap first
    python3 builds/monza/ground/gen.py tile I J [--dry]  # one tile: hold chunks, read, grids, put, compare, done
    python3 builds/monza/ground/gen.py loop              # every tile not done yet (run detached)
    python3 builds/monza/ground/gen.py plan I J [I2 J2]  # a top-down picture of the planned ground

Purpose: the royal park the Autodromo sits in, the Parco di Monza (walled 1805): a working
landscape park. Old woods of oak, hornbeam, plane and lime with clearings; mown lawns and
uncut hay meadows; farms (cascine) with their yards, hay and barrels; the Lambro along
the east side with its weirs and the Roggia Molinara mill channel; gravel park roads,
asphalt avenues, earth footpaths; the golf club's fairways; old brick walls gone mossy.

Approach and frames: the visitor arrives on the park roads and footpaths, not the track.
Frames: the avenues (two lines of planes or limes pointing down the road), the wood
edges opening onto a meadow or the lap, the Lambro seen between the trees from the mill
paths. The eye rests on the lap: woods step down to it, clean grass verges, then the
track corridor left bare for the track builder; the old banking's line is kept clear too.

Every variation has a cause: podzol and moss under the big trees (leaf fall, shade),
mud and moss at the water's edge, ruts and a grassy hump on farm tracks, worn edges on
asphalt, mossy feet on walls near trees, weirs where the water drops. Contrast is scaled
to distance: the woods are read from far (dark shadow leaves under bright tops), paths
up close (small steps: dirt path, coarse dirt, packed mud).

Passes per tile (each put as soon as written, checked with compare, fixed, then marked):
  1. ground: the real terrain, solid down to the world's own ground, cleared above; cover,
     roads and paths, pads under buildings, river, channel and ponds, weirs;
  2. trunks, branches, walls;
  3. crowns, hedges, crops, ground plants and props.

Map data (c) OpenStreetMap contributors (ODbL); terrain from the Tilezen joerd sources;
aerial reference Imagery (c) Esri, Maxar, Earthstar Geographics (looked at, never placed).
"""

import json
import math
import os
import pickle
import random
import re
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, os.getcwd())
from bridge import geo  # noqa: E402
from bridge.cube import to_grid  # noqa: E402

SLUG = "monza"
NAME = "Monza"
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
M = 24                               # margin planned round a tile, so tiles agree at their seams
HOLD = 32                            # chunks held loaded this far round a tile while it is worked
CORRIDOR = 25 / S                    # 25 m either side of any raceway (banking too): no trees, no plants
SHELL = 6                            # least thickness of the ground
SHELL_CORRIDOR = 14                  # thicker under the track corridor: room for tunnels
NAT_REF = 62                         # the world's own ground here: open sea at y 62 (surveyed)
TREE_GRID = max(4, round(9 / S))     # one wood tree per 9 x 9 m, jittered
PARCEL_W, PARCEL_D = round(50 / S), round(130 / S)
SCALE_NEAR_BUILDING = 0.9            # a tree within 30 m of a building is at most this x its height
SUN = (0.35, 0.75, 0.55)             # light from the south and a little east (x east, y up, z south)
CLEAR_UNDER = 5                      # air kept over roads and paths under crowns (a rider on a horse)
ROOT = Path(os.getcwd()).parent      # repo root: bridge commands run from there
BY = "bdubs-monza"
FIX_ROUNDS = 3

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


def log(msg: str) -> None:
    print(time.strftime("%H:%M:%S ") + msg, flush=True)


# -- the server: every command waits out a restart -----------------------------------

DOWN_SIGNS = ("Cannot reach the server", "RCON password rejected", "Connection reset", "Broken pipe",
              "ConnectionResetError", "ConnectionRefusedError", "timed out", "RconError")
HELD = None          # the box held loaded right now (x1, z1, x2, z2), re-held after a restart
RESTARTS = 0


class ServerAway(Exception):
    pass


def _run(args):
    r = subprocess.run([sys.executable, "-m", "bridge", *args], cwd=ROOT, capture_output=True, text=True)
    text = (r.stdout or "") + (r.stderr or "")
    if any(s in text for s in DOWN_SIGNS):
        raise ServerAway()
    return r


def wait_for_server():
    """Poll until the server answers again, then give it time to settle."""
    global RESTARTS
    t0 = time.time()
    log("  server away: waiting")
    while True:
        try:
            r = _run(["cmd", "list"])
            if "online" in r.stdout:
                break
        except ServerAway:
            pass
        time.sleep(20)
    time.sleep(30)
    RESTARTS += 1
    log(f"  server back after {time.time() - t0:.0f}s")
    if HELD:
        hold(*HELD)


def bridge(*args, check=False) -> subprocess.CompletedProcess:
    while True:
        try:
            r = _run(args)
            break
        except ServerAway:
            wait_for_server()
    if check and r.returncode:
        raise RuntimeError(f"bridge {' '.join(args[:2])} failed: {r.stdout[-400:]}")
    return r


def status(text: str = "") -> None:
    bridge("status", "agent", BY, *([text] if text else []))


def hold(x1, z1, x2, z2):
    """Force-load a box and wait until every corner and the middle is loaded."""
    global HELD
    HELD = (x1, z1, x2, z2)
    bridge("cmd", f"forceload add {x1} {z1} {x2} {z2}")
    pts = [(x1, z1), (x2, z1), (x1, z2), (x2, z2), ((x1 + x2) // 2, (z1 + z2) // 2)]
    for _ in range(200):
        if all("passed" in bridge("cmd", f"execute if loaded {x} 0 {z}").stdout for x, z in pts):
            time.sleep(1)
            return
        time.sleep(2)
    raise RuntimeError(f"chunks of {x1} {z1} {x2} {z2} never loaded")


def release():
    global HELD
    if HELD:
        x1, z1, x2, z2 = HELD
        bridge("cmd", f"forceload remove {x1} {z1} {x2} {z2}")
    HELD = None


# -- the map, once, in world coordinates ------------------------------------------

def W(lat, lon):
    return ((lon - FRAME.lon0) * FRAME.east / FRAME.scale + FRAME.x0,
            FRAME.z0 - (lat - FRAME.lat0) * geo.M_PER_DEG / FRAME.scale)


def edges_of(points):
    pts = [W(*p) for p in points]
    if pts and pts[0] != pts[-1]:
        pts.append(pts[0])
    return [(a[0], a[1], b[0], b[1]) for a, b in zip(pts, pts[1:])]


def join_rings(pieces):
    """Chain a relation's open member ways into closed rings (the data keeps them apart)."""
    pieces = [list(map(tuple, p)) for p in pieces if len(p) > 1]
    rings = []
    while pieces:
        cur = pieces.pop(0)
        changed = True
        while cur[0] != cur[-1] and changed:
            changed = False
            for k, q in enumerate(pieces):
                if q[0] == cur[-1]:
                    cur += q[1:]
                elif q[-1] == cur[-1]:
                    cur += q[::-1][1:]
                elif q[-1] == cur[0]:
                    cur = q[:-1] + cur
                elif q[0] == cur[0]:
                    cur = q[::-1][:-1] + cur
                else:
                    continue
                pieces.pop(k)
                changed = True
                break
        if len(cur) > 3:
            rings.append(cur)
    return rings


def ring_edges(rings):
    e = []
    for ring in join_rings(rings):
        q = [W(*a) for a in ring]
        if q and q[0] != q[-1]:
            q.append(q[0])
        e += [(a[0], a[1], b[0], b[1]) for a, b in zip(q, q[1:])]
    return e


def bbox_of(edges):
    xs = [e[0] for e in edges] + [e[2] for e in edges]
    zs = [e[1] for e in edges] + [e[3] for e in edges]
    return min(xs), min(zs), max(xs), max(zs)


def area_of(points):
    pts = [W(*p) for p in points]
    return abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(pts, pts[1:] + pts[:1]))) / 2


# cover: P parking, F wood, s scrub, a farmland, y farmyard, r town and works, m meadow,
# L mown lawn and pitches, G golf, n sand (bunkers); unmapped: k parkland inside the
# park wall, r outside it
COVER = [  # (test, class); smaller polygons paint over larger ones
    (lambda t: t.get("amenity") == "parking", "P"),
    (lambda t: t.get("landuse") == "forest" or t.get("natural") in ("wood", "tree_group"), "F"),
    (lambda t: t.get("natural") in ("scrub", "heath"), "s"),
    (lambda t: t.get("landuse") == "farmyard", "y"),
    (lambda t: t.get("landuse") in ("farmland", "orchard"), "a"),
    (lambda t: t.get("natural") in ("sand", "beach"), "n"),
    (lambda t: t.get("leisure") == "golf_course", "G"),
    (lambda t: t.get("leisure") in ("pitch", "playground", "garden", "dog_park")
     or t.get("landuse") in ("village_green", "recreation_ground"), "L"),
    (lambda t: t.get("landuse") in ("meadow", "grass") or t.get("natural") == "grassland", "m"),
    (lambda t: t.get("landuse") in ("residential", "industrial", "retail", "commercial", "cemetery",
                                    "allotments", "construction", "railway")
     or t.get("leisure") in ("sports_centre", "water_park", "track", "stadium", "horse_riding")
     or t.get("amenity") in ("school", "hospital", "kindergarten"), "r"),
]
PAVED = {"trunk": 9, "trunk_link": 6, "primary": 8, "secondary": 7, "tertiary": 6, "tertiary_link": 5,
         "unclassified": 5, "residential": 5, "living_street": 5, "service": 4, "primary_link": 6,
         "secondary_link": 6}
TRACKS = {"track": 3, "path": 2, "footway": 2, "cycleway": 2, "bridleway": 3, "steps": 2, "pedestrian": 4}
UNPAVED = ("gravel", "fine_gravel", "dirt", "ground", "unpaved", "compacted", "grass", "sand", "earth",
           "pebblestone", "mud", "wood")
WET_DRAINS = ("Roggia Molinara",)
FARM_BUILDINGS = ("farm", "farm_auxiliary", "barn", "stable", "cowshed", "shed", "greenhouse")


def load_map() -> dict:
    cache = HERE / "map.pkl"
    if cache.exists():
        return pickle.loads(cache.read_bytes())
    osm = json.load(open(f"out/geo/{SLUG}.osm.json"))["features"]
    polys, buildings, race, roads, streams, waters, trees, rows, hedges, walls = [], [], [], [], [], [], [], [], [], []
    benches, tables, park = [], [], []
    for f in osm:
        t, pts = f["tags"], f.get("points") or []
        if "building" in t or "building:part" in t:
            if len(pts) > 3 and t.get("building") != "roof":
                e = edges_of(pts)
                bottom, top = geo.height(t)
                buildings.append({"id": f["id"], "edges": e, "bbox": bbox_of(e), "h": top,
                                  "farm": t.get("building") in FARM_BUILDINGS or "Cascina" in t.get("name", "")})
            continue
        if t.get("highway") == "raceway" and len(pts) > 1:
            p = [W(*q) for q in pts]
            race += [(a[0], a[1], b[0], b[1]) for a, b in zip(p, p[1:])]
            continue
        if t.get("leisure") == "park" and t.get("name") == "Parco di Monza" and f.get("rings"):
            park = ring_edges(f["rings"])
            continue
        if t.get("highway") in PAVED or t.get("highway") in TRACKS:
            if t.get("bridge") in (None, "no") and t.get("tunnel") in (None, "no") and t.get("area") != "yes" \
                    and t.get("layer", "0") in ("0", "") and len(pts) > 1:
                hw = t["highway"]
                width = geo.metres(t.get("width"))
                surf = t.get("surface")
                if hw in PAVED:
                    width = min(9.0, max(3.0, width or PAVED[hw]))
                    if hw == "service" and t.get("service") in ("parking_aisle", "driveway"):
                        width = 3.5
                    kind = "R" if surf not in UNPAVED else "t"
                else:
                    width = min(5.0, width or TRACKS[hw])
                    if hw == "track":
                        kind = "T"                       # a farm track: ruts and a grassy hump
                    elif surf in ("gravel", "fine_gravel", "compacted", "pebblestone"):
                        kind = "t"                       # a white gravel park road
                    elif surf in ("asphalt", "concrete", "paving_stones", "paved", "sett"):
                        kind = "q"                       # a paved footway
                    else:
                        kind = "p"                       # an earth footpath
                roads.append({"kind": kind, "w": width, "pts": [W(*q) for q in pts]})
            continue
        if t.get("waterway") in ("stream", "river", "ditch", "drain", "canal") and t.get("tunnel") in (None, "no", "") \
                and len(pts) > 1:
            ww = t["waterway"]
            wet = ww in ("river", "stream", "canal") or t.get("name") in WET_DRAINS
            width = geo.metres(t.get("width")) or {"river": 14.0, "canal": 4.0, "stream": 2.5}.get(ww, 3.0)
            streams.append({"w": width, "pts": [W(*q) for q in pts], "dry": not wet, "river": ww == "river",
                            "name": t.get("name", "")})
            continue
        if t.get("natural") == "water" or t.get("water"):
            if f.get("rings"):
                e = ring_edges(f["rings"])
            elif len(pts) > 3:
                e = edges_of(pts)
            else:
                continue
            if e:
                waters.append({"edges": e, "bbox": bbox_of(e), "id": f["id"],
                               "river": t.get("water") == "river" or f["kind"] == "relation"})
            continue
        if t.get("natural") == "tree" and f["kind"] == "node":
            trees.append(W(*pts[0]))
            continue
        if t.get("natural") == "tree_row" and len(pts) > 1:
            p = [W(*q) for q in pts]
            kind = "hornbeam" if "Carpino" in str(t.get("species")) else ("lime" if t.get("genus") == "Tilia" else None)
            for a, b in zip(p, p[1:]):
                n = max(1, int(math.dist(a, b) / (8 / S)))
                rows += [(a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n, kind) for k in range(n)]
            continue
        if t.get("barrier") == "hedge" and len(pts) > 1:
            hedges.append([W(*q) for q in pts])
            continue
        if t.get("barrier") == "wall" and len(pts) > 1:
            h = geo.metres(t.get("height")) or 2.4
            walls.append({"pts": [W(*q) for q in pts], "h": max(1, min(3, round(h)))})
            continue
        if f["kind"] == "node" and t.get("amenity") == "bench" and pts:
            benches.append(W(*pts[0]))
            continue
        if f["kind"] == "node" and t.get("leisure") == "picnic_table" and pts:
            tables.append(W(*pts[0]))
            continue
        if t.get("leisure") in ("park", "nature_reserve"):
            continue
        if f["kind"] == "relation" and f.get("rings"):
            e = ring_edges(f["rings"])
            for test, cls in COVER:
                if test(t) and e:
                    bx = bbox_of(e)
                    area = sum(area_of(r) for r in join_rings(f["rings"]))
                    polys.append({"cls": cls, "edges": e, "bbox": bx, "surface": t.get("surface"), "area": area})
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
            "waters": waters, "trees": trees, "rows": rows, "hedges": hedges, "walls": walls,
            "benches": benches, "tables": tables, "park": park}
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
    return x0, z0, min(BX2, x0 + TILE - 1), min(BZ2, z0 + TILE - 1)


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
    """(natural ground y, highest non-air y within 40 above it) of a pristine column.
    Water counts as ground (its surface), as the world's edge meets it."""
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
        n = nat[0] if nat else NAT_REF
        r = n + (r - n) * w
    r = min(r, 318)
    _T[x, z] = r
    return r


def ref_target(x: float, z: float) -> float:
    """Like target, but eased to a fixed reference: the same for every tile, whenever read."""
    r = real_y(x, z)
    w = edge_weight(int(x), int(z))
    return NAT_REF + (r - NAT_REF) * w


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
    try:
        done = json.loads(p.read_text()) if p.exists() else []
    except json.JSONDecodeError:
        done = []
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


def densify(pts, step=2.0):
    out = []
    for (ax, az), (bx, bz) in zip(pts, pts[1:]):
        n = max(1, int(math.dist((ax, az), (bx, bz)) / step))
        for k in range(n):
            out.append((ax + (bx - ax) * k / n, az + (bz - az) * k / n))
    out.append(pts[-1])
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


# -- water levels: each waterway falls downstream (its drawing direction), never rises --

def water_profile():
    """[(x, z, level, river?)] along every wet waterway, levels from the reference ground,
    falling monotonically along the way; cached so every tile agrees."""
    path = HERE / "profile.json"
    if path.exists():
        return json.loads(path.read_text())
    out = []
    for s in MAP["streams"]:
        if s["dry"]:
            continue
        pts = densify(s["pts"], 2.0)
        if not any(BX1 - 50 <= x <= BX2 + 50 and BZ1 - 50 <= z <= BZ2 + 50 for x, z in pts):
            continue
        drop = 2 if s["river"] else 1
        lvl = 999
        for x, z in pts:
            lvl = min(lvl, math.floor(ref_target(x, z) + 0.5) - drop)
            out.append((round(x, 1), round(z, 1), lvl, s["river"]))
    path.write_text(json.dumps(out))
    return out


PROFILE = water_profile()
_PB = {}
for _k, (_x, _z, _l, _r) in enumerate(PROFILE):
    _PB.setdefault((int(_x) >> 4, int(_z) >> 4), []).append(_k)


def nearest_level(x, z, river=None, reach=4):
    best, bl = 1e9, None
    bx, bz = x >> 4, z >> 4
    for gx in range(bx - reach, bx + reach + 1):
        for gz in range(bz - reach, bz + reach + 1):
            for k in _PB.get((gx, gz), ()):
                px, pz, lv, rv = PROFILE[k]
                if river is not None and rv != river:
                    continue
                d = (px - x) ** 2 + (pz - z) ** 2
                if d < best:
                    best, bl = d, lv
    return bl, math.sqrt(best)


# -- fields: strips, one crop each ---------------------------------------------------

CROPS = [("maize", 0.32), ("hay", 0.30), ("wheat", 0.22), ("ploughed", 0.16)]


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
        # land cover from the map; the park's own unmapped ground is parkland
        cover, csurf = {}, {}
        for p in MAP["polys"]:
            bx1, bz1, bx2, bz2 = p["bbox"]
            if bx2 < x1 or bx1 > x2 + 1 or bz2 < z1 or bz1 > z2 + 1:
                continue
            for c in scan_fill(p["edges"], x1, z1, x2, z2):
                cover[c] = p["cls"]
                csurf[c] = p.get("surface")
        self.csurf = csurf
        self.inpark = set(scan_fill(MAP["park"], x1, z1, x2, z2)) if MAP["park"] else set()
        # buildings: their pads
        self.bld, self.bh, self.farm = {}, {}, set()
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
                    if b["farm"]:
                        self.farm.add(c)
        # the track corridor: exact distance to any raceway near it
        self.race = {}
        reach = 70
        for ax, az, bx, bz in MAP["race"]:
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
        bd = bfs_dist(self.reg, list(self.bld), 30)
        self.bdist = bd
        self.fdist_farm = bfs_dist(self.reg, list(self.farm), 6)
        for x, z in self.cells():
            if (x, z) not in cover:
                cover[x, z] = "k" if (x, z) in self.inpark else "r"
        self.cover = cover
        # ground height: real terrain, eased at the area's edge, pads level, roads level across
        h = {c: target(*c) for c in self.cells()}
        fixed = dict(self.bld)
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
                            best[c] = (d, cy, r["kind"], d / max(0.5, rad))
            for c, (d, cy, kind, rel) in best.items():
                old = self.road.get(c)
                if old is None or "RqtTp".index(kind) < "RqtTp".index(old[1]):
                    self.road[c] = (cy, kind, rel)
        for c, (cy, kind, rel) in self.road.items():
            if kind in "Rq" and c not in fixed:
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
        self.make_water()
        self.wdist = bfs_dist(self.reg, list(self.water), 5)
        # wood edge distance (the edge is lighter and bushier, the inside dark and tall)
        nonf = [c for c in self.cells() if self.cover.get(c) != "F" or c in self.road or c in self.water
                or c in self.bld]
        self.fdist = bfs_dist(self.reg, nonf, 14)
        # distance to paved things (breathing room for plants)
        self.pdist = bfs_dist(self.reg, [c for c in self.road] +
                              [c for c in self.cells() if self.cover.get(c) == "P"], 3)
        return self

    def make_water(self):
        """The Lambro and its areas at the profile's level, the Roggia Molinara in its bed,
        ponds and basins at one level; a weir where the level steps down; banks raised to
        hold every source; dry drains as ditches."""
        x1, z1, x2, z2 = self.reg
        surf = self.surf
        self.water = {}   # (x, z) -> (level, bed)
        self.ditch = set()
        lines = {}
        for s in MAP["streams"]:
            pts = s["pts"]
            xs = [p[0] for p in pts]
            zs = [p[1] for p in pts]
            if max(xs) < x1 - 20 or min(xs) > x2 + 20 or max(zs) < z1 - 20 or min(zs) > z2 + 20:
                continue
            rad = max(0.6, (s["w"] / S - 1) / 2)
            ir = math.ceil(rad)
            for cx, cz in polyline_cells(pts):
                for dx in range(-ir, ir + 1):
                    for dz in range(-ir, ir + 1):
                        d = math.hypot(dx, dz)
                        if d <= rad:
                            c = (cx + dx, cz + dz)
                            if s["dry"]:
                                self.ditch.add(c)
                            else:
                                lines[c] = min(lines.get(c, 9), d / max(1, rad))
        area = set()
        for wa in MAP["waters"]:
            bx1, bz1, bx2, bz2 = wa["bbox"]
            if bx2 < x1 - 2 or bx1 > x2 + 2 or bz2 < z1 - 2 or bz1 > z2 + 2:
                continue
            full = scan_fill(wa["edges"], max(x1, math.floor(bx1) - 1), max(z1, math.floor(bz1) - 1),
                             min(x2, math.ceil(bx2) + 1), min(z2, math.ceil(bz2) + 1))
            if not full:
                continue
            if wa["river"]:
                area |= set(full)
                continue
            # a pond or basin: one level, the lowest of its shore by the reference ground
            whole = scan_fill(wa["edges"], math.floor(bx1) - 1, math.floor(bz1) - 1, math.ceil(bx2) + 1,
                              math.ceil(bz2) + 1)
            fs = set(whole)
            ring = {(x + dx, z + dz) for x, z in whole for dx in (-1, 0, 1) for dz in (-1, 0, 1)} - fs
            level = math.floor(min(ref_target(*c) for c in ring) + 0.5) - 1
            inner = bfs_dist((bx1 - 5, bz1 - 5, bx2 + 5, bz2 + 5),
                             [c for c in whole if any((c[0] + a, c[1] + b) not in fs
                                                      for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1)))], 4)
            for c in full:
                if c in surf and self.allowed_water(c):
                    depth = 1 + min(2, inner.get(c, 4) // 2)
                    self.water[c] = (level, min(surf[c], level) - depth)
        # the river areas and the channels: level from the nearest profile point
        river_cells = area | set(lines)
        edge = {c for c in river_cells if any((c[0] + a, c[1] + b) not in river_cells
                                              for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1)))}
        inner = bfs_dist(self.reg, list(edge), 4)
        for c in river_cells:
            if c not in surf or not self.allowed_water(c) or c in self.water:
                continue
            lvl, d = nearest_level(c[0], c[1], river=True if c in area else None)
            if lvl is None or d > 70:
                lvl = math.floor(ref_target(*c) + 0.5) - 1
            if c in area:
                depth = 1 + min(2, inner.get(c, 4) // 2)
            else:
                depth = 2 if lines[c] < 0.5 else 1
            self.water[c] = (lvl, min(surf[c], lvl) - depth)
        # no water within 2 of the area's edge: the world's own ground lies past it
        for c in list(self.water):
            if min(c[0] - BX1, BX2 - c[0], c[1] - BZ1, BZ2 - c[1]) < 2:
                del self.water[c]
        # weirs: where a level steps down, a sill on the lower side holds the upper water
        self.weir = {}
        for c, (lvl, bed) in self.water.items():
            top = max([self.water[n][0] for n in ((c[0] + 1, c[1]), (c[0] - 1, c[1]), (c[0], c[1] + 1),
                                                  (c[0], c[1] - 1)) if n in self.water] + [lvl])
            if top > lvl:
                self.weir[c] = top
        # banks: every dry neighbour stands at least one over the water beside it
        for c, (lvl, bed) in self.water.items():
            hold_to = self.weir.get(c, lvl) + 1
            for n in ((c[0] + 1, c[1]), (c[0] - 1, c[1]), (c[0], c[1] + 1), (c[0], c[1] - 1)):
                if n in surf and n not in self.water and surf[n] < hold_to:
                    surf[n] = hold_to
        self.ditch = {c for c in self.ditch if c in surf and c not in self.water and self.allowed_water(c)}
        for c in self.ditch:
            surf[c] -= 1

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
            return "grass_block" if c not in self.farm else "coarse_dirt"
        if self.race.get(c, 999) < CORRIDOR:
            return "grass_block"
        n = rnd(x, z, 31)
        if c in self.road:
            _, kind, rel = self.road[c]
            if kind == "R":   # asphalt: worn at the edges where the verge eats in, an old patch here and there
                if rel > 0.8 and n < 0.22:
                    return "coarse_dirt" if n < 0.1 else "gravel"
                if vnoise(x, z, 11, 38) > 0.6:
                    return "polished_deepslate" if rnd(x, z, 39) < 0.85 else "gray_concrete"
                return "gray_concrete" if n > 0.06 else "andesite"
            if kind == "q":
                if rel > 0.75 and n < 0.15:
                    return "andesite"
                return "polished_andesite" if n < 0.78 else ("andesite" if n < 0.93 else "cracked_stone_bricks")
            if kind == "t":   # white gravel park road: dust in the middle, coarse at the edges
                if rel > 0.7:
                    return "coarse_dirt" if n < 0.35 else "gravel"
                return "gravel" if n < 0.82 else "diorite"
            if kind == "T":   # farm track: two ruts, a grassy hump between
                if rel < 0.3:
                    return "grass_block" if n < 0.8 else "coarse_dirt"
                if rel < 0.75:
                    return "coarse_dirt" if n < 0.5 else ("dirt_path" if n < 0.85 else "gravel")
                return "grass_block" if n < 0.4 else "coarse_dirt"
            # earth footpath: trodden in the middle, damp where water is near
            if self.wdist.get(c, 9) <= 3 and n < 0.35:
                return "packed_mud"
            if rel > 0.7 and n < 0.4:
                return "coarse_dirt"
            return "dirt_path" if n < 0.85 else "coarse_dirt"
        cov = self.cover.get(c, "k")
        if cov == "P":
            s = self.csurf.get(c)
            if s in ("grass", "grass_paver"):
                return "grass_block"
            if s in ("gravel", "fine_gravel", "unpaved", "compacted", "ground", "dirt"):
                return "gravel" if n < 0.7 else "coarse_dirt"
            return "gray_concrete" if n > 0.05 else "andesite"
        if c in self.ditch:   # a dry channel: damp at the bottom
            v = vnoise(x, z, 6, 33)
            return "packed_mud" if v < -0.1 else ("moss_block" if v > 0.45 else "coarse_dirt")
        wd = self.wdist.get(c, 9)
        if wd == 1:   # the water's edge: mud, moss, a gravel shoal
            v = vnoise(x, z, 5, 5)
            return "mud" if v < -0.2 else ("gravel" if v > 0.55 else "moss_block")
        if wd == 2:
            return "packed_mud" if rnd(x, z, 6) < 0.3 else ("moss_block" if rnd(x, z, 7) < 0.25 else "grass_block")
        if cov == "n":
            return "sand" if vnoise(x, z, 9, 35) > -0.6 else "coarse_dirt"
        sl = self.slope(x, z)
        if sl >= 4:   # a cut bank: earth and a little stone showing, in blobs
            v = vnoise(x, z, 6, 36)
            return "tuff" if v < -0.45 else ("coarse_dirt" if v < 0.1 else ("rooted_dirt" if v < 0.45 else "dirt"))
        if sl == 3 and cov not in ("F",):
            return "coarse_dirt" if vnoise(x, z, 5, 37) > 0.2 else "grass_block"
        n2 = fbm(x, z, 7, 4)
        if (x, z) in self.podzol:
            return "podzol" if n < 0.8 else "coarse_dirt"
        if cov == "a":
            col, row, lx, lz = parcel_of(x, z)
            if lx == 0 or lz == 0:
                return "grass_block"      # the field margin
            crop = crop_of(col, row)
            along = lx if h32(col, row, 7) % 2 else lz
            if crop == "wheat":
                return "dirt" if along % 12 == 6 else "farmland[moisture=7]"
            if crop == "maize":
                return "coarse_dirt" if along % 2 else "dirt"
            if crop == "ploughed":
                return "coarse_dirt" if along % 2 else ("rooted_dirt" if rnd(x, z, 37) < 0.12 else "dirt")
            return "grass_block"          # hay meadow
        if cov == "y":   # a farmyard: trodden earth and gravel in blobs, mud by the troughs
            v = vnoise(x, z, 7, 40)
            if self.fdist_farm.get(c, 9) <= 1 and n < 0.4:
                return "packed_mud"
            return "gravel" if v < -0.35 else ("coarse_dirt" if v < 0.15 else ("dirt_path" if v < 0.45 else "grass_block"))
        if cov == "F":
            fd = self.fdist.get(c, 99)
            if fd <= 2 and n2 > -0.2:
                return "grass_block"
            v = fbm(x, z, 16, 3)
            if wd <= 4 and v > 0.0:
                return "moss_block"
            if v < -0.45:
                return "podzol"
            if n2 > 0.5:
                return "coarse_dirt"
            if rnd(x, z, 11) < 0.04:
                return "rooted_dirt"
            return "grass_block"
        if cov == "s":
            return "coarse_dirt" if n2 > 0.45 else "grass_block"
        # lawns, meadows, parkland, golf, town: grass, a worn patch where paths meet
        if self.pdist.get(c, 9) == 1 and n < 0.12 and cov in ("k", "m", "G"):
            return "coarse_dirt"
        return "grass_block"

    def plant(self, x, z, surface):
        """Ground plants as [(dy, block)], dy 1 = the cell above the surface."""
        c = (x, z)
        if c in self.bld or c in self.road or c in self.water or self.race.get(c, 999) < CORRIDOR + 1:
            return None
        if self.pdist.get(c, 9) <= 1 or self.bdist.get(c, 99) <= 1 or self.wdist.get(c, 9) <= 0:
            return None
        cov = self.cover.get(c, "k")
        r = rnd(x, z, 21)
        if cov == "a" and surface != "grass_block":
            col, row, lx, lz = parcel_of(x, z)
            crop = crop_of(col, row)
            along = lx if h32(col, row, 7) % 2 else lz
            if crop == "wheat" and surface.startswith("farmland"):
                return [(1, "wheat[age=7]" if vnoise(x, z, 20, 62) > -0.5 else "wheat[age=5]")]
            if crop == "maize" and along % 2 == 0 and r < 0.94:
                return [(1, "tall_grass[half=lower]"), (2, "tall_grass[half=upper]")]
            return None
        if surface not in ("grass_block", "podzol", "coarse_dirt", "rooted_dirt", "moss_block", "dirt"):
            return None
        wd = self.wdist.get(c, 9)
        if wd <= 2 and surface in ("grass_block", "moss_block"):   # the bank: reeds of tall grass, ferns
            if r < 0.25:
                return [(1, "tall_grass[half=lower]"), (2, "tall_grass[half=upper]")] if r < 0.12 else [(1, "fern")]
            if r < 0.3 and surface == "moss_block":
                return [(1, "moss_carpet")]
            return None
        if cov == "a":  # margins and hay meadows
            col, row, lx, lz = parcel_of(x, z)
            if lx == 0 or lz == 0:
                if r < 0.06:
                    return [(1, "poppy" if r < 0.03 else "cornflower")]
                return [(1, "short_grass")] if r < 0.55 else None
            if crop_of(col, row) == "hay":
                if h32(x // 11, z // 11, col, row) % 3 == 0 and x % 11 == 5 and z % 11 == 5:
                    return [(1, f"hay_block[axis={'x' if h32(col, row, 7) % 2 else 'z'}]")]   # a bale
                return [(1, "short_grass")] if r < 0.6 else ([(1, "tall_grass[half=lower]"), (2, "tall_grass[half=upper]")]
                                                            if r > 0.97 else None)
            return None
        if cov == "F":
            fd = self.fdist.get(c, 99)
            if surface == "podzol" and fd >= 7 and r < 0.012:
                return [(1, "brown_mushroom" if r < 0.008 else "red_mushroom")]   # deep shade only
            if r < 0.28 and surface != "moss_block":
                return [(1, f"leaf_litter[facing={'north east south west'.split()[h32(x, z, 3) % 4]},"
                            f"segment_amount={1 + h32(x, z, 4) % 4}]")]
            if vnoise(x, z, 9, 22) > 0.4 and r < 0.42:
                return [(1, "fern")] if r < 0.36 else [(1, "large_fern[half=lower]"), (2, "large_fern[half=upper]")]
            if surface == "moss_block" and r < 0.35:
                return [(1, "moss_carpet")]
            if fd <= 3 and r < 0.06:
                return [(1, "sweet_berry_bush[age=1]")]   # brambles at the wood's edge
            if surface == "grass_block" and r < 0.40:
                return [(1, "short_grass")]
            if r > 0.9985 and fd >= 4:
                return [(1, "mossy_cobblestone")]           # an old stone in the wood
            return None
        if cov == "s":
            if r < 0.07:
                return [(1, "bush")]
            if r < 0.12:
                return [(1, "sweet_berry_bush[age=1]")]
            if r < 0.5 and surface == "grass_block":
                return [(1, "short_grass")]
            return None
        if surface not in ("grass_block", "coarse_dirt"):
            return None
        if cov == "y":
            return [(1, "short_grass")] if surface == "grass_block" and r < 0.25 else None
        if cov in ("L",):
            return [(1, "short_grass")] if r < 0.06 else None
        if cov == "G":   # golf: mown fairways, a rough of longer grass in drifts
            if vnoise(x, z, 30, 26) > 0.25 and r < 0.4:
                return [(1, "short_grass")]
            return None
        if cov == "r":
            if 2 <= self.bdist.get(c, 99) <= 3 and r < 0.15:  # a bed of flowers by the house
                return [(1, ("poppy", "cornflower", "oxeye_daisy", "allium")[h32(x // 3, z // 3, 9) % 4])]
            return [(1, "short_grass")] if r < 0.3 else None
        if self.race.get(c, 999) < CORRIDOR + 6:
            return [(1, "short_grass")] if r < 0.1 else None   # a clean verge by the track
        # meadow (uncut hay) and parkland (cut lawn with flowery drifts under the trees)
        nf = vnoise(x, z, 13, 23)
        if cov == "m":
            if nf > 0.45 and r < 0.35:
                return [(1, ("oxeye_daisy", "poppy", "cornflower", "dandelion")[h32(x // 7, z // 7, 2) % 4])]
            if nf < -0.55 and r < 0.3:
                return [(1, f"wildflowers[facing=north,flower_amount={1 + h32(x, z, 8) % 4}]")]
            if r < 0.06:
                return [(1, "tall_grass[half=lower]"), (2, "tall_grass[half=upper]")]
            if r < 0.6:
                return [(1, "short_grass")]
            if r > 0.9993:
                return [(1, "cobblestone" if r > 0.9997 else "mossy_cobblestone")]   # a field stone
            return None
        # parkland
        if nf > 0.6 and r < 0.2:
            return [(1, ("dandelion", "oxeye_daisy")[h32(x // 5, z // 5, 3) % 2])]
        if r < 0.3:
            return [(1, "short_grass")]
        if r > 0.998:
            return [(1, "tall_grass[half=lower]"), (2, "tall_grass[half=upper]")]
        return None


# -- trees: trunks first, crowns last; shadow leaves below, bright tops --------------------

def P(b):
    return f"{b}_leaves[persistent=true]"


KINDS = {
    #            trunk logs (main, accent)              leaf bands dark..light                  height  crown r/H  crown y/H
    "oak":      (("dark_oak_log", "oak_log"),           ("dark_oak", "oak", "oak", "jungle"),   (18, 28), 0.40, 0.38),
    "hornbeam": (("pale_oak_log", "pale_oak_log"),      ("dark_oak", "oak", "oak"),             (12, 18), 0.32, 0.35),
    "plane":    (("birch_log", "stripped_birch_log"),   ("oak", "birch", "jungle"),            (22, 32), 0.36, 0.42),
    "lime":     (("spruce_log", "dark_oak_log"),        ("dark_oak", "azalea", "oak"),          (16, 24), 0.30, 0.35),
    "chestnut": (("spruce_log", "spruce_log"),          ("dark_oak", "dark_oak", "oak"),        (14, 20), 0.36, 0.33),
}


def broadleaf(seed, H, kind):
    """An old park tree in Bdubs's way: a trunk that is thick at the foot and flares into
    roots, strong branches near horizontal ending in fences, a leaf cluster at every tip,
    shadow leaves under the clusters and bright leaves where the sun falls on top."""
    R = random.Random(seed)
    logs, bands, _, rk, ck = KINDS[kind]
    wood, leaves = {}, {}
    fence = {"dark_oak_log": "dark_oak_fence", "oak_log": "oak_fence", "pale_oak_log": "pale_oak_fence",
             "birch_log": "birch_fence", "spruce_log": "spruce_fence"}[logs[0]]
    rx = max(2.5, H * rk * R.uniform(0.85, 1.1))
    crown_y = max(3, int(H * ck * R.uniform(0.9, 1.15)))
    lean = R.uniform(0, 2 * math.pi)
    la = R.uniform(0.0, 0.12)
    lx, lz = math.cos(lean) * la, math.sin(lean) * la
    thick = 2 if H >= 21 else 1
    # the trunk: a 2 x 2 foot on big trees up to a third of the way, then one wide
    tall = int(H * 0.75)
    for y in range(0, tall + 1):
        ox, oz = round(lx * y), round(lz * y)
        w = thick if y <= crown_y * 0.8 else 1
        for dx in range(w):
            for dz in range(w):
                acc = logs[1] if (kind == "plane" and vnoise(dx * 7 + y, dz * 5, 2.5, seed % 997) > 0.2) or \
                    (kind == "oak" and rnd(seed, dx, y, dz) < 0.15) else logs[0]
                wood[ox + dx, y, oz + dz] = acc
    tx, tz = round(lx * crown_y), round(lz * crown_y)
    # roots: buttresses on big trees, a flare on the rest
    for dx, dz in [(1, 0), (-1, 0), (0, 1), (0, -1)]:
        if R.random() < (0.9 if thick == 2 else 0.5):
            ax = "x" if dx else "z"
            wood[(thick if dx > 0 else -1) if dx else R.randrange(thick), 0,
                 (thick if dz > 0 else -1) if dz else R.randrange(thick)] = f"{logs[0]}[axis={ax}]"
            if thick == 2 and R.random() < 0.5:
                wood[(thick + 1 if dx > 0 else -2) if dx else 0, 0,
                     (thick + 1 if dz > 0 else -2) if dz else 0] = f"{fence}"
    clusters = []
    # branches: mostly near horizontal (0-25 degrees), one may climb
    nb = R.randrange(4, 7) if H >= 16 else R.randrange(3, 5)
    a0 = R.uniform(0, 2 * math.pi)
    steep_done = False
    for k in range(nb):
        az = a0 + k * 2 * math.pi / nb + R.uniform(-0.35, 0.35)
        if not steep_done and R.random() < 0.25:
            el = math.radians(R.uniform(40, 55))
            steep_done = True
        else:
            el = math.radians(R.uniform(3, 25))
        y0 = crown_y + R.randrange(0, max(1, int(H * 0.3)))
        L = rx * R.uniform(0.55, 0.85)
        sx, sz = round(lx * y0), round(lz * y0)
        n = max(2, int(L))
        end = None
        for s in range(1, n + 1):
            px = sx + math.cos(az) * s
            pz = sz + math.sin(az) * s
            py = y0 + math.tan(el) * s
            cell = (round(px), round(py), round(pz))
            ax = "x" if abs(math.cos(az)) >= abs(math.sin(az)) else "z"
            if s > n * 0.7:
                wood.setdefault(cell, fence)
            else:
                wood[cell] = f"{logs[0]}[axis={ax}]" if el < math.radians(35) else logs[0]
            end = (px, py, pz)
        cr = rx * R.uniform(0.42, 0.6)
        clusters.append((end[0], end[1] + cr * 0.35, end[2], cr, cr * R.uniform(0.55, 0.7)))
    # the top: over the trunk
    top_r = rx * R.uniform(0.5, 0.65)
    clusters.append((round(lx * tall), tall + top_r * 0.3, round(lz * tall), top_r, top_r * 0.75))
    if kind in ("lime", "plane"):   # taller crowns: a second cluster high on the trunk
        clusters.append((round(lx * tall), tall + top_r * 1.0, round(lz * tall), top_r * 0.75, top_r * 0.6))
    cells = {}
    for bx, by, bz, br, bry in clusters:
        for dx in range(math.floor(bx - br), math.ceil(bx + br) + 1):
            for dy in range(math.floor(by - bry), math.ceil(by + bry) + 1):
                for dz in range(math.floor(bz - br), math.ceil(bz + br) + 1):
                    e = ((dx - bx) / br) ** 2 + ((dy - by) / bry) ** 2 + ((dz - bz) / br) ** 2
                    e += 0.35 * (R.random() - 0.5)
                    if e <= 1:
                        lowpart = (dy - (by - bry)) / (2 * bry)
                        old = cells.get((dx, dy, dz))
                        if old is None or e < old[0]:
                            cells[dx, dy, dz] = (e, lowpart)
    if not cells:
        return wood, leaves
    sx, sy, sz = SUN
    cx = sum(k[0] for k in cells) / len(cells)
    cz = sum(k[2] for k in cells) / len(cells)
    ylo = min(k[1] for k in cells)
    yhi = max(k[1] for k in cells)
    cyy = (ylo + yhi) / 2
    for (dx, dy, dz), (e, lowpart) in cells.items():
        if e < 0.35:   # the hidden core is left out
            continue
        if (dx, dy, dz) in wood and not wood[dx, dy, dz].endswith("fence"):
            continue
        ox, oy, oz = dx - cx, dy - cyy, dz - cz
        nn = math.sqrt(ox * ox + oy * oy + oz * oz) or 1
        lit = (ox * sx + oy * sy + oz * sz) / nn
        t = (dy - ylo) / max(1, yhi - ylo)
        v = 0.55 * t + 0.35 * lit + 0.3 * (R.random() - 0.5)   # broken tops: no 3 x 3 of one leaf
        if lowpart < 0.3:
            v -= 0.35   # the underside of each cluster is in shade
        k = max(0, min(len(bands) - 1, int((v + 0.35) / 1.25 * len(bands))))
        leaves[dx, dy, dz] = P(bands[k])
    return wood, leaves


def cedar(seed, H):
    """A cedar of Lebanon from the villa gardens: flat dark tiers on a stout trunk."""
    R = random.Random(seed)
    wood, leaves = {}, {}
    for y in range(H):
        wood[0, y, 0] = "spruce_log"
    base = int(H * 0.3)
    k = 0
    for ty in range(base, H, R.randrange(3, 5)):
        r = (H - ty) / H * H * 0.42 + 1.5
        a0 = R.uniform(0, 6.3)
        for dy in (0, 1):
            rr = r - 1.2 * dy
            ir = math.ceil(rr)
            for dx in range(-ir, ir + 1):
                for dz in range(-ir, ir + 1):
                    d = math.hypot(dx, dz) * (1 + 0.2 * math.cos(3 * math.atan2(dz, dx) + a0))
                    if d <= rr and (dx, ty + dy, dz) not in wood:
                        leaves[dx, ty + dy, dz] = P("spruce") if dy == 1 or d > rr - 1.2 else P("dark_oak")
            if dy == 0:
                for a in range(4):
                    ang = a0 + a * math.pi / 2
                    for s in range(1, int(r * 0.6)):
                        wood[round(math.cos(ang) * s), ty, round(math.sin(ang) * s)] = \
                            f"spruce_log[axis={'x' if abs(math.cos(ang)) > 0.7 else 'z'}]"
        k += 1
    leaves[0, H, 0] = P("spruce")
    return wood, leaves


def bush(seed, size, kind="hazel"):
    """A hazel or hawthorn: a low lumpy mound of leaves, darker at the foot."""
    R = random.Random(seed)
    leaves = {}
    r = size
    tops = ("oak", "azalea", "oak") if kind == "hazel" else ("oak", "flowering_azalea", "azalea")
    for k in range(R.randrange(1, 4)):
        bx, bz = R.uniform(-1, 1), R.uniform(-1, 1)
        rr = r * R.uniform(0.7, 1.0)
        for dx in range(-math.ceil(rr) - 1, math.ceil(rr) + 2):
            for dz in range(-math.ceil(rr) - 1, math.ceil(rr) + 2):
                for dy in range(1, 4):
                    e = ((dx - bx) / rr) ** 2 + ((dz - bz) / rr) ** 2 + ((dy - 0.5) / (rr * 0.8)) ** 2
                    if e <= 1 + 0.2 * (R.random() - 0.5):
                        leaves[dx, dy - 1, dz] = P("dark_oak") if dy == 1 else P(R.choice(tops))
    return {}, leaves


def snag(seed, height):
    """A dead oak left standing: bare, pale where the bark is gone, broken branch stubs."""
    R = random.Random(seed)
    wood = {}
    H = max(5, int(height * R.uniform(0.35, 0.6)))
    for y in range(H):
        wood[0, y, 0] = "stripped_oak_log" if y > H * 0.45 else "dark_oak_log"
    for _ in range(R.randrange(1, 4)):
        y = R.randrange(H // 2, H)
        dx, dz = R.choice([(1, 0), (-1, 0), (0, 1), (0, -1)])
        wood[dx, y, dz] = f"stripped_oak_log[axis={'x' if dx else 'z'}]"
        if R.random() < 0.6:
            wood[2 * dx, y + 1, 2 * dz] = "oak_fence"
    return wood, {}


def tree_for(x, z, kind, cap):
    seed = h32(x, z, 99)
    R = random.Random(seed)
    if kind in KINDS:
        lo, hi = KINDS[kind][2]
    else:
        lo, hi = {"cedar": (16, 24), "bush": (1, 2), "hawthorn": (1, 2), "dead": (12, 20)}[kind]
    H = round(R.randrange(lo, hi + 1) / S)
    if cap:
        H = max(5, min(H, cap))
    if kind == "cedar":
        return cedar(seed, H)
    if kind in ("bush", "hawthorn"):
        return bush(seed, R.uniform(1.3, 2.4), "hazel" if kind == "bush" else "hawthorn")
    if kind == "dead":
        return snag(seed, H)
    return broadleaf(seed, H, kind)


def reach_of(kind, cap=None):
    """How far a tree's crown reaches from its trunk (for keeping it off the corridor)."""
    if kind in KINDS:
        hi = cap or KINDS[kind][2][1]
        return math.ceil(hi * KINDS[kind][3] * 1.1 * 1.45)
    return {"cedar": 10, "bush": 3, "hawthorn": 3, "dead": 3}[kind]


def park_kind(pick):
    return "plane" if pick < 0.3 else ("oak" if pick < 0.58 else ("lime" if pick < 0.8 else
                                                                   ("chestnut" if pick < 0.92 else "hornbeam")))


def tree_sites(p: Plan):
    """Global, seeded tree positions near this tile: (x, z, kind, cap)."""
    out = []
    reach = 14
    cands = []
    for gx in range((p.tx1 - reach) // TREE_GRID, (p.tx2 + reach) // TREE_GRID + 1):
        for gz in range((p.tz1 - reach) // TREE_GRID, (p.tz2 + reach) // TREE_GRID + 1):
            x = gx * TREE_GRID + h32(gx, gz, 1) % TREE_GRID
            z = gz * TREE_GRID + h32(gx, gz, 2) % TREE_GRID
            cands.append((x, z, rnd(gx, gz, 3), rnd(gx, gz, 4), "grid", None))
            # an understory: a small hornbeam or hazel between the big trees in the wood
            ux = gx * TREE_GRID + (h32(gx, gz, 11) % TREE_GRID + TREE_GRID // 2) % TREE_GRID
            uz = gz * TREE_GRID + (h32(gx, gz, 12) % TREE_GRID + TREE_GRID // 2) % TREE_GRID
            cands.append((ux, uz, rnd(gx, gz, 13), rnd(gx, gz, 14), "under", None))
    for x, z in MAP["trees"]:
        cands.append((math.floor(x), math.floor(z), 0.0, rnd(math.floor(x), math.floor(z), 5), "map", None))
    for x, z, kind in MAP["rows"]:
        cands.append((math.floor(x), math.floor(z), 0.0, rnd(math.floor(x), math.floor(z), 6), "row", kind))
    # avenues: the park's paved and gravel roads lined both sides, one kind to a road
    for k, r in enumerate(MAP["roads"]):
        if r["kind"] not in "Rt" or r["w"] < 4:
            continue
        pts = r["pts"]
        xs = [q[0] for q in pts]
        zs = [q[1] for q in pts]
        if max(xs) < p.tx1 - reach or min(xs) > p.tx2 + reach or max(zs) < p.tz1 - reach or min(zs) > p.tz2 + reach:
            continue
        kind = ("plane", "lime", "chestnut", "plane")[h32(k, 88) % 4]
        off = r["w"] / 2 / S + 3
        dist = 0.0
        step = 11 / S
        nxt = step / 2
        for (ax, az), (bx, bz) in zip(pts, pts[1:]):
            L = math.dist((ax, az), (bx, bz))
            if L < 0.01:
                continue
            nx, nz = -(bz - az) / L, (bx - ax) / L
            while nxt <= dist + L:
                t = (nxt - dist) / L
                mx, mz = ax + (bx - ax) * t, az + (bz - az) * t
                for side in (-1, 1):
                    cands.append((math.floor(mx + side * nx * off), math.floor(mz + side * nz * off), 0.0,
                                  rnd(k, int(nxt), side), "avenue", kind))
                nxt += step
            dist += L
    seen = set()
    for x, z, keep, pick, src, given in cands:
        if not (p.tx1 - reach <= x <= p.tx2 + reach and p.tz1 - reach <= z <= p.tz2 + reach):
            continue
        c = (x, z)
        if not in_box(x, z) or c not in p.surf or c in seen:
            continue
        cov = p.cover.get(c)
        clump = vnoise(x, z, 60, 41)
        if src == "grid":
            if cov == "F":
                if keep > 0.93:
                    continue   # a gap: light gets in
                fd = p.fdist.get(c, 99)
                if fd <= 5:
                    kind = "oak" if pick < 0.4 else ("hornbeam" if pick < 0.6 else ("bush" if pick < 0.88 else "lime"))
                else:
                    kind = "oak" if pick < 0.42 else ("hornbeam" if pick < 0.72 else
                                                      ("lime" if pick < 0.82 else ("plane" if pick < 0.88 else
                                                                                   ("chestnut" if pick < 0.95 else "dead"))))
            elif cov == "s":
                if keep > 0.55:
                    continue
                kind = "bush" if pick < 0.5 else ("hawthorn" if pick < 0.7 else "hornbeam")
            elif cov == "k":
                if clump > 0.3 and keep < 0.6:
                    kind = park_kind(pick) if clump > 0.45 or pick < 0.7 else "bush"
                elif keep < 0.012:
                    kind = "cedar" if pick < 0.1 else park_kind(pick)   # a specimen alone on the lawn
                else:
                    continue
            elif cov == "m":
                if clump > 0.5 and keep < 0.35:
                    kind = "oak" if pick < 0.5 else ("hawthorn" if pick < 0.75 else "hornbeam")
                elif keep < 0.005:
                    kind = "oak"
                else:
                    continue
            elif cov == "G":
                if clump > 0.25 and keep < 0.5:
                    kind = park_kind(pick)
                else:
                    continue
            elif cov in ("r", "y"):
                if keep > (0.05 if cov == "r" else 0.06):
                    continue
                kind = "lime" if pick < 0.4 else ("chestnut" if pick < 0.7 else "hornbeam")
            else:
                continue
        elif src == "under":
            if cov != "F" or p.fdist.get(c, 99) < 4 or keep > 0.45:
                continue
            kind = "hornbeam" if pick < 0.35 else "bush"
        elif src == "row":
            kind = given or ("lime" if pick < 0.5 else "plane")
        elif src == "avenue":
            if cov not in ("k", "m", "G", "y", "r", "L") or (cov == "r" and c not in p.inpark):
                continue
            if pick < 0.06:
                continue   # a gap where one fell
            kind = given
        else:
            kind = park_kind(pick)
        cap = None
        d = p.race.get(c, 999)
        rad = reach_of(kind)
        if d < CORRIDOR + rad + 1:
            # near the track: a smaller tree that keeps its crown off the corridor
            room = d - CORRIDOR - 1
            if kind in KINDS:
                cap = int(room / (KINDS[kind][3] * 1.1 * 1.45))
                if cap < 8:
                    if room >= 4:
                        kind, cap = "bush", None
                    else:
                        continue
            elif room < reach_of(kind):
                continue
        if c in p.bld or p.bdist.get(c, 99) < 3:
            continue
        if c in p.road or c in p.water or c in p.ditch or p.wdist.get(c, 9) <= 1 or p.pdist.get(c, 9) <= 1:
            continue
        if cov in ("P", "a", "n", "L") and src not in ("row", "map", "avenue"):
            continue
        if p.bdist.get(c, 99) < 30 and kind in KINDS:
            near = [p.bh[b] for b in p.bh if abs(b[0] - x) <= 30 and abs(b[1] - z) <= 30]
            if near:
                lim = max(8, int(max(near) * SCALE_NEAR_BUILDING) + 6)
                cap = min(cap or 99, lim)
        seen.add(c)
        out.append((x, z, kind, cap))
    return out


def line_cells(p: Plan, lines, pad=2):
    for line in lines:
        xs = [q[0] for q in line]
        zs = [q[1] for q in line]
        if max(xs) < p.tx1 - pad or min(xs) > p.tx2 + pad or max(zs) < p.tz1 - pad or min(zs) > p.tz2 + pad:
            continue
        yield polyline_cells(line)


def hedge_cells(p: Plan):
    """Map hedges: a two-high wall of leaves, dark at the foot, a flowering top here and there."""
    out = {}
    for cells in line_cells(p, MAP["hedges"]):
        for x, z in cells:
            c = (x, z)
            if not p.own(x, z) or c not in p.surf or c in p.bld or c in p.road or c in p.water:
                continue
            if p.race.get(c, 999) < CORRIDOR or p.bdist.get(c, 99) < 1:
                continue
            s = p.surf[c]
            out[x, s + 1, z] = P("dark_oak")
            out[x, s + 2, z] = P("oak" if rnd(x, z, 71) < 0.8 else "azalea")
    return out


BRICK = ["mud_bricks", "bricks", "bricks", "granite"]     # pale (worn) to dark


def wall_cells(p: Plan):
    """The park's old brick walls: courses laid in runs, mossy at the foot where trees
    shade them, a darker damp course at the base, a stone coping on top. Gaps for roads."""
    out = {}
    for w in MAP["walls"]:
        for cells in line_cells(p, [w["pts"]]):
            for k, (x, z) in enumerate(cells):
                c = (x, z)
                if not p.own(x, z) or c not in p.surf or c in p.bld or c in p.water:
                    continue
                if c in p.road or p.pdist.get(c, 9) == 0 or p.race.get(c, 999) < CORRIDOR:
                    continue
                s = p.surf[c]
                h = w["h"]
                damp = p.cover.get(c) == "F" or p.wdist.get(c, 9) <= 4 or p.fdist.get(c, 99) <= 3
                for dy in range(1, h + 1):
                    run = (k + (dy % 2) * 2) // 3       # runs of three, offset on alternate courses
                    v = rnd(run, dy, x // 16, z // 16, 72)
                    if dy == 1 and (damp or v < 0.3):
                        b = "mossy_stone_bricks" if damp and v < 0.6 else "stone_bricks"
                    elif dy == h and vnoise(x, z, 9, 73) > 0.35:   # stucco where the coping kept it dry
                        b = "smooth_sandstone" if v < 0.7 else "mud_bricks"
                    else:
                        b = BRICK[min(3, int(v * 4))]
                    out[x, s + dy, z] = b
                out[x, s + h + 1, z] = "stone_brick_slab[type=bottom]" if not damp or rnd(x, z, 74) < 0.7 \
                    else "mossy_stone_brick_slab[type=bottom]"
    return out


def prop_cells(p: Plan):
    """Benches and picnic tables from the map; hay, barrels, troughs and log piles round
    the farm buildings, saying what the cascine keep."""
    out = {}

    def free(c):
        return p.own(*c) and c in p.surf and c not in p.bld and c not in p.road and c not in p.water \
            and p.race.get(c, 999) >= CORRIDOR + 1
    for bx, bz in MAP["benches"]:
        c = (math.floor(bx), math.floor(bz))
        if not free(c):
            continue
        best = None
        for dx in range(-5, 6):
            for dz in range(-5, 6):
                n = (c[0] + dx, c[1] + dz)
                if n in p.road and (best is None or abs(dx) + abs(dz) < best[0]):
                    best = (abs(dx) + abs(dz), dx, dz)
        if best:
            _, dx, dz = best
            # the seat faces the path: the stair's back is on the far side
            face = ("east" if dx < 0 else "west") if abs(dx) >= abs(dz) else ("south" if dz < 0 else "north")
        else:
            face = "north"
        out[c[0], p.surf[c] + 1, c[1]] = f"dark_oak_stairs[facing={face}]"
    for tx, tz in MAP["tables"]:
        c = (math.floor(tx), math.floor(tz))
        if free(c):
            out[c[0], p.surf[c] + 1, c[1]] = "spruce_fence"
            out[c[0], p.surf[c] + 2, c[1]] = "spruce_pressure_plate"
    kit = ["hay_block[axis=x]", "hay_block[axis=z]", "barrel[facing=up]", "composter", "cauldron",
           "oak_log[axis=x]", "hay_block[axis=x]"]
    for c, d in p.fdist_farm.items():
        if d != 1 or not free(c) or p.cover.get(c) not in ("y", "k", "r", "m", "a"):
            continue
        r = rnd(c[0], c[1], 81)
        if r > 0.10:
            continue
        b = kit[h32(c[0] // 3, c[1] // 3, 82) % len(kit)]
        s = p.surf[c]
        out[c[0], s + 1, c[1]] = b
        if b.startswith("hay") and r < 0.04:
            out[c[0], s + 2, c[1]] = b     # a stack
    return out


# -- writing the tile's cube ---------------------------------------------------------------

def podzol_of(p: Plan, sites):
    """Under the big trees: leaf fall makes podzol round the trunk."""
    out = set()
    for x, z, kind, cap in sites:
        if kind not in ("oak", "plane", "lime", "chestnut", "cedar"):
            continue
        r = 2 if kind != "cedar" else 3
        for dx in range(-r, r + 2):
            for dz in range(-r, r + 2):
                if math.hypot(dx, dz) <= r + 0.3 * rnd(x + dx, z + dz, 90) and p.cover.get((x, z)) != "L":
                    out.add((x + dx, z + dz))
    return out


def build(i, j):
    p = Plan(i, j).make()
    sites = tree_sites(p)
    p.podzol = podzol_of(p, sites)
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
            floor = nat[0] if nat else NAT_REF - 6
            s = p.surf[c]
            top = p.top(c)
            least = SHELL_CORRIDOR if p.race.get(c, 999) < CORRIDOR + 5 else SHELL
            thick = max(least, top - floor)   # solid down to the world's own ground
            if c in p.water:
                lvl, bed = p.water[c]
                dammed = any(not p.own(*n) and in_box(*n) and tile_of(*n) not in done and n in p.water
                             for n in ((x + 1, z), (x - 1, z), (x, z + 1), (x, z - 1)))
                deep = bed < lvl - 1
                v = vnoise(x, z, 5, 41)
                ground[x, bed, z] = ("mud" if v < 0 else "clay") if deep else ("gravel" if v < 0.3 else "sand")
                for y in range(bed - 1, bed - thick, -1):
                    ground[x, y, z] = "dirt" if y > bed - 3 else "stone"
                for y in range(bed + 1, lvl + 1):
                    if dammed:
                        ground[x, y, z] = "mud"
                        dams.append([x, y, z])
                    else:
                        ground[x, y, z] = "water"
                wtop = p.weir.get(c, lvl)
                for y in range(lvl + 1, wtop + 1):   # a weir sill: mossy where the water runs over
                    ground[x, y, z] = "mossy_cobblestone" if rnd(x, y, z, 42) < 0.55 else (
                        "mossy_stone_bricks" if rnd(x, y, z, 43) < 0.6 else "cobblestone")
                clear_from = wtop + 1
            else:
                blk = p.surface_block(x, z)
                ground[x, s, z] = blk
                under = "stone" if blk in ("gray_concrete", "polished_andesite", "andesite", "polished_deepslate",
                                           "cracked_stone_bricks") else ("sandstone" if blk == "sand" else "dirt")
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
    # trees: global sites, cells kept inside this tile, above the ground, off pads and the corridor
    for tx, tz, kind, cap in sites:
        wood, leaves = tree_for(tx, tz, kind, cap)
        base = p.surf[tx, tz] + 1
        for part, out in ((wood, trunks), (leaves, crowns)):
            for (dx, dy, dz), b in part.items():
                x, y, z = tx + dx, base + dy, tz + dz
                c = (x, z)
                if not p.own(x, z) or c in p.bld or p.race.get(c, 999) < CORRIDOR or c not in p.surf:
                    continue
                if (p.cover.get(c) == "P" or c in p.road) and y <= p.surf[c] + CLEAR_UNDER:
                    continue   # room to pass under on roads, paths and car parks
                if y <= p.top(c) or (c in p.water and y <= max(p.water[c][0], p.weir.get(c, 0))):
                    continue
                if out is crowns and (x, y, z) in trunks:
                    continue
                out[x, y, z] = b
    for k, b in wall_cells(p).items():
        trunks[k] = b
        crowns.pop(k, None)
    for k, b in {**hedge_cells(p), **prop_cells(p)}.items():
        if k not in trunks:
            crowns.setdefault(k, b)
    # a wood's edge or a wall: moss carpet on the shaded north foot of the big trunks
    for (x, y, z), b in list(trunks.items()):
        if b in ("dark_oak_log", "spruce_log") and (x, z) in p.surf and y == p.surf[x, z] + 1:
            n = (x, z - 1)
            if n in p.surf and p.own(*n) and n not in p.road and n not in p.water and rnd(x, z, 91) < 0.6:
                k = (x, p.surf[n] + 1, z - 1)
                if k not in trunks and k not in crowns:
                    plants[k] = "moss_carpet"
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
    depth = p.tz2 - p.tz1 + 1
    grid = to_grid((TILE, height, depth), local, name=name, origin=origin, facing="north")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(grid, ensure_ascii=False), encoding="utf-8")
    return origin


# -- the protocol for one tile ------------------------------------------------------------

CMP = re.compile(r"(\d+) of (\d+) cells as wanted")


def clean(text: str) -> bool:
    m = CMP.findall(text)
    return bool(m) and all(a == b for a, b in m)


def only_smothered_grass(stem: str) -> bool:
    """True when every difference left is grass that turned to dirt under a block someone
    else has since set on it (a beacon, a sketch): that is grass doing what grass does."""
    from bridge import ledger
    f = Path("out") / f"{ledger.slug(stem)}.compare.json"
    try:
        diffs = json.loads(f.read_text()).get("differences") or []
    except (OSError, json.JSONDecodeError):
        return False
    return bool(diffs) and all(d.get("want") == "grass_block" and d.get("found") == "dirt" for d in diffs)


def put_and_check(path: Path, origin, say):
    """Put a grid, compare it, put the differences again up to FIX_ROUNDS times.
    Returns (clean, the compare's first line)."""
    at = [str(v) for v in origin]
    rel = str(Path("app") / path)
    stem = json.loads(path.read_text())["name"]
    from bridge import ledger
    fix = Path("out") / f"{ledger.slug(stem)}.fix.grid.json"
    restarts = RESTARTS
    r = bridge("put", rel, "--at", *at, "--facing", "north", "--say", say, "--by", BY)
    if r.returncode:
        log("  put failed: " + (r.stdout.strip().splitlines() or ["?"])[-1][:300])
    line = ""
    for k in range(FIX_ROUNDS + 1):
        if RESTARTS != restarts:   # the server went away mid-put: put it all again
            restarts = RESTARTS
            bridge("put", rel, "--at", *at, "--facing", "north", "--say", say, "--by", BY)
        c = bridge("compare", rel, "--at", *at, "--facing", "north", "--flush")
        line = (c.stdout.strip().splitlines() or [""])[0]
        if clean(c.stdout) and RESTARTS == restarts:
            return True, line + (f" (after {k} fix)" if k else "")
        if k == FIX_ROUNDS and RESTARTS == restarts and only_smothered_grass(stem):
            return True, line + " (the rest: grass gone to dirt under another builder's block)"
        if k < FIX_ROUNDS and fix.exists():
            time.sleep(2)
            bridge("put", str(Path("app") / fix), "--at", *at, "--facing", "north", "--say", say, "--by", BY)
    return False, line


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
            r = bridge("cmd", f"setblock {x} {y} {z} water")
            if "Changed" in r.stdout or "could not" in r.stdout.lower():
                opened += 1
                continue
        keep.append(d)
    path.write_text(json.dumps(keep))
    return opened


def do_tile(i, j, dry=False):
    """One tile, start to finish, with its chunks held loaded the whole time.
    True when every pass compared clean and the tile is marked done."""
    t0 = time.time()
    x1, z1, x2, z2 = tile_box(i, j)
    if not dry:
        status(f"Ground {i},{j}")
        hold(max(BX1, x1 - HOLD), max(BZ1, z1 - HOLD), min(BX2, x2 + HOLD), min(BZ2, z2 + HOLD))
        bridge("cmd", "save-all flush")
        time.sleep(2)
        global _world
        _world = None  # read the fresh save
        _SOLID.clear()
        NATURAL.clear()
        _T.clear()
    try:
        p, ground, plants, trunks, crowns, dams, natural_rec = build(i, j)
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
        o1 = write_grid(p, ground, f"{NAME} ground {i} {j}", g1)
        o2 = write_grid(p, trunks, f"{NAME} trunks {i} {j}", g2) if trunks else None
        o3 = write_grid(p, {**crowns, **plants}, f"{NAME} crowns {i} {j}", g3) if crowns or plants else None
        surf = [p.surf[c] for c in p.surf if p.own(*c)]
        log(f"tile {i},{j}: y {min(surf)}..{max(surf)}, {len(ground)} ground, {len(trunks)} wood+walls, "
            f"{len(crowns)} leaves+props, {len(plants)} plants, {len(p.weir)} weir, {len(dams)} dams; "
            f"plan {time.time() - t0:.0f}s")
        if dry:
            return p, ground, plants, trunks, crowns
        res, ok = [], True
        for g, o, say in ((g1, o1, f"{NAME}: ground tile {i},{j}"), (g2, o2, f"{NAME}: trunks tile {i},{j}"),
                          (g3, o3, f"{NAME}: planting tile {i},{j}")):
            if o is None:
                continue
            good, line = put_and_check(g, o, say)
            res.append(line)
            ok = ok and good
        if not ok:
            log(f"  NOT CLEAN in {time.time() - t0:.0f}s: " + " / ".join(res))
            return False
        if dams:
            path = HERE / "dams.json"
            old = json.loads(path.read_text()) if path.exists() else []
            path.write_text(json.dumps(old + [d for d in dams if d not in old]))
        mark_done(i, j)
        n = open_dams()
        log(f"  done in {time.time() - t0:.0f}s; dams opened {n}; " + " / ".join(res))
        return True
    finally:
        if not dry:
            release()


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
    pics = {}
    for j in range(j1, j2 + 1):
        for i in range(i1, i2 + 1):
            _, ground, plants, trunks, crowns, _, _ = build(i, j)
            for d in (ground, trunks, crowns):   # plants left out: the picture shows what they stand on
                for (x, y, z), b in d.items():
                    if b == "air":
                        continue
                    if (x, z) not in pics or y > pics[x, z][0]:
                        pics[x, z] = (y, b)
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


def loop():
    log(f"loop start, pid {os.getpid()}")
    lap, rest = lap_order()
    tries = {}
    while True:
        todo = [t for t in lap + rest if t not in done_tiles() and tries.get(t, 0) < 3]
        if not todo:
            break
        for t in todo:
            if t in done_tiles():
                continue
            try:
                ok = do_tile(*t)
            except Exception as e:  # one bad tile does not stop the rest
                log(f"tile {t[0]},{t[1]} FAILED: {e!r}")
                ok = False
                release()
            if not ok:
                tries[t] = tries.get(t, 0) + 1
    left = [t for t in lap + rest if t not in done_tiles()]
    if left:
        log(f"loop end: {len(left)} tiles never compared clean: {left}")
        with open(Path("builds") / "f1_issues.md", "a") as fh:
            fh.write(f"- **Monza:** ground tiles never compared clean after 3 tries: {left} "
                     f"(see app/builds/monza/ground/loop.log); not in ground_done.json.\n")
        status()
        return
    n = open_dams()
    log(f"all {NI * NJ} tiles done; dams opened {n}; clearing the beacons")
    r = bridge("beacons", str(BX1), str(BZ1), str(BX2), str(BZ2), "--clear")
    log("  " + (r.stdout.strip().splitlines() or ["beacons?"])[-1])
    status()
    log("loop end")


def main():
    os.chdir(Path(__file__).resolve().parents[3])
    cmd = sys.argv[1] if len(sys.argv) > 1 else "order"
    if cmd == "order":
        lap, rest = lap_order()
        print(f"{len(lap)} lap tiles: {lap}")
        print(f"{len(rest)} others: {rest}")
    elif cmd == "tile":
        do_tile(int(sys.argv[2]), int(sys.argv[3]), dry="--dry" in sys.argv)
    elif cmd == "plan":
        a = [int(v) for v in sys.argv[2:6]]
        if len(a) == 2:
            a += a
        plan_picture(*a)
    elif cmd == "loop":
        loop()


if __name__ == "__main__":
    main()
