#!/usr/bin/env python3
"""Spa-Francorchamps, the ground: any 128 x 128 tile of the area, in Scar's way.

Run from app/:
    python3 builds/spa/ground/gen.py order            # the tiles, lap first
    python3 builds/spa/ground/gen.py tile I J [--dry]  # one tile: chunks, read, grids, put, compare, done
    python3 builds/spa/ground/gen.py loop [N]         # the next N tiles not done yet

The place: the Ardennes, a circuit cut into wooded valleys. The focal build is the
track itself (Eau Rouge and Raidillon above all), so the land is its backdrop: dark,
damp spruce valleys low down (moss, podzol, mud by the streams), lighter cleaner grass
rising toward the track. Foreground is the verge and meadow at the corridor's edge,
midground the beech-and-oak forest edge, background the dense spruce and fir slopes.

Passes per tile (each put as soon as written):
  1. ground: the real terrain as a shell at least 6 thick, cleared above, land cover,
     streams with wet-to-dry banks, paved roads, car parks, plain level building pads;
  2. trees: trunks and limbs (the sculpt), then crowns, plus ground plants.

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

HERE = Path("builds/spa/ground")
SPA = Path("builds/spa")
TILES = HERE / "tiles"
F = json.load(open(SPA / "frame.json"))
FRAME = geo.Frame(F["lat0"], F["lon0"], F["scale"], F["x0"], F["z0"], F["y0"], F["base"])
BX1, BZ1, BX2, BZ2 = F["world_box"]
TILE = F["tile"]
BLEND = F["blend"]
NI = (BX2 - BX1) // TILE + 1
NJ = (BZ2 - BZ1) // TILE + 1
M = 22                      # margin read round a tile, so tiles agree at their seams
CORRIDOR = 25               # metres either side of any raceway: no trees, no plants
SHELL = 6                   # least thickness of the ground shell
TREE_GRID = 6               # one forest tree per 6 x 6 m, jittered (dense Ardennes spruce)
SCALE_NEAR_BUILDING = 0.8   # a tree within 30 m of a building is at most this x its height
SUN = (0.45, 0.75, 0.48)    # light from the south-east and above (x east, y up, z south)
ROOT = Path(os.getcwd()).parent   # repo root: bridge commands run from there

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
    bridge("status", "agent", "scar", *([text] if text else []))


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


COVER = [  # (test, class); smaller polygons paint over larger ones
    (lambda t: t.get("amenity") == "parking", "P"),
    (lambda t: t.get("landuse") == "forest" or t.get("natural") == "wood", "F"),
    (lambda t: t.get("natural") == "scrub", "s"),
    (lambda t: t.get("landuse") in ("meadow", "grass", "farmland", "flowerbed") or t.get("natural") == "grassland", "m"),
    (lambda t: t.get("landuse") in ("residential", "farmyard", "industrial") or t.get("leisure") == "sports_centre", "r"),
    (lambda t: t.get("natural") in ("shingle", "scree"), "g"),
    (lambda t: t.get("natural") == "bare_rock", "k"),
    (lambda t: t.get("natural") in ("sand", "beach"), "n"),
]
PAVED = {"primary": 7, "secondary": 7, "tertiary": 6, "unclassified": 5, "residential": 5,
         "living_street": 5, "service": 5, "primary_link": 6, "secondary_link": 6, "tertiary_link": 5}
TRACKS = {"track": 3, "path": 2, "footway": 2, "cycleway": 2, "bridleway": 2, "steps": 2, "pedestrian": 3}


def load_map() -> dict:
    cache = HERE / "map.pkl"
    if cache.exists():
        return pickle.loads(cache.read_bytes())
    osm = json.load(open("out/geo/spa.osm.json"))["features"]
    polys, buildings, race, roads, streams, lakes, trees = [], [], [], [], [], [], []
    for f in osm:
        t, pts = f["tags"], f.get("points") or []
        if "building" in t or "building:part" in t:
            if len(pts) > 3:
                e = edges_of(pts)
                bottom, top = geo.height(t)
                buildings.append({"id": f["id"], "edges": e, "bbox": bbox_of(e), "h": top})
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
                    width = min(9.0, max(4.0, width or PAVED[hw]))
                    if hw == "service" and t.get("service") in ("parking_aisle", "driveway"):
                        width = 4.0
                    kind = "R"
                else:
                    width = TRACKS[hw]
                    kind = "t" if hw in ("track", "pedestrian") else "p"
                roads.append({"kind": kind, "w": width, "pts": [W(*q) for q in pts]})
            continue
        if t.get("waterway") in ("stream", "river") and t.get("tunnel") in (None, "no") and len(pts) > 1:
            width = geo.metres(t.get("width")) or (6.0 if t["waterway"] == "river" else 2.5)
            streams.append({"w": width, "pts": [W(*q) for q in pts], "name": t.get("name", "")})
            continue
        if t.get("natural") == "water" and len(pts) > 3:
            e = edges_of(pts)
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
        if f["kind"] == "relation" and f.get("rings"):
            e = []
            for ring in f["rings"]:
                q = [W(*a) for a in ring]
                e += [(a[0], a[1], b[0], b[1]) for a, b in zip(q, q[1:])]
            for test, cls in COVER:
                if test(t) and e:
                    bx = bbox_of(e)
                    polys.append({"cls": cls, "edges": e, "bbox": bx,
                                  "area": (bx[2] - bx[0]) * (bx[3] - bx[1]), "rel": f["id"]})
                    break
            continue
        for test, cls in COVER:
            if test(t) and len(pts) > 3:
                e = edges_of(pts)
                polys.append({"cls": cls, "edges": e, "bbox": bbox_of(e), "area": area_of(pts)})
                break
    polys.sort(key=lambda p: -p["area"])
    data = {"polys": polys, "buildings": buildings, "race": race, "roads": roads, "streams": streams,
            "lakes": lakes, "trees": trees}
    cache.write_bytes(pickle.dumps(data))
    return data


MAP = load_map()
TERRAIN = json.load(open("out/geo/spa.terrain.json"))


def real_y(x: int, z: int) -> float:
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
       "pitcher", "hanging_roots", "spore", "azalea", "propagule", "eyeblossom", "creaking", "pale_moss")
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


def read_column(x: int, z: int) -> tuple[int, int]:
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


def natural_tile_cache(i, j) -> dict:
    path = HERE / "natural" / f"{i}_{j}.json"
    if path.exists():
        raw = json.loads(path.read_text())
        return {tuple(map(int, k.split(","))): tuple(v) for k, v in raw.items()}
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
    p = SPA / "ground_done.json"
    if not p.exists():
        return set()
    try:
        return {tuple(v) for v in json.loads(p.read_text())}
    except json.JSONDecodeError:
        return set()


def mark_done(i, j):
    p = SPA / "ground_done.json"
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
        # land cover from the map
        cover = {}
        for p in MAP["polys"]:
            bx1, bz1, bx2, bz2 = p["bbox"]
            if bx2 < x1 or bx1 > x2 + 1 or bz2 < z1 or bz1 > z2 + 1:
                continue
            for c in scan_fill(p["edges"], x1, z1, x2, z2):
                cover[c] = p["cls"]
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
        # building distance and the nearest building's height (for tree scale)
        bd = bfs_dist(self.reg, list(self.bld), 30)
        self.bdist = bd
        # default cover where the map says nothing: the Ardennes forest, except near
        # buildings (gardens, village grass) and the track's verge
        for x, z in self.cells():
            if (x, z) not in cover:
                if bd.get((x, z), 99) < 30:
                    cover[x, z] = "r"
                elif self.race.get((x, z), 99) < 45:
                    cover[x, z] = "m"
                else:
                    cover[x, z] = "F"
        self.cover = cover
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
                        if c in self.bld or self.race.get(c, 99) < CORRIDOR:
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
            if c in self.road:  # tracks and paths follow the ground
                pass
            surf[c] = y
        self.surf = surf
        # water: streams in their beds, lakes at one level
        self.water = {}   # (x, z) -> (water level, bed y)
        centre_cells = set()
        stream_cells = set()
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
                            stream_cells.add((cx + dx, cz + dz))
        for lk in MAP["lakes"]:
            bx1, bz1, bx2, bz2 = lk["bbox"]
            if bx2 < x1 - 2 or bx1 > x2 + 2 or bz2 < z1 - 2 or bz1 > z2 + 2:
                continue
            full = scan_fill(lk["edges"], math.floor(bx1) - 1, math.floor(bz1) - 1, math.ceil(bx2) + 1,
                             math.ceil(bz2) + 1)
            fs = set(full)
            ring = {(x + dx, z + dz) for x, z in full for dx in (-1, 0, 1) for dz in (-1, 0, 1)} - fs
            level = math.floor(min(target(*c) for c in ring) + 0.5) - 1
            for c in full:
                if c in surf and self.allowed_water(c):
                    self.water[c] = (level, min(surf[c], level) - 2)
        for c in stream_cells:
            if c not in surf or not self.allowed_water(c):
                continue
            x, z = c
            nb = [surf.get((x + dx, z + dz)) for dx in (-1, 0, 1) for dz in (-1, 0, 1)]
            nb = [v for v in nb if v is not None]
            lvl = min(nb) - 1
            deep = c in centre_cells
            self.water[c] = (lvl, lvl - (2 if deep else 1))
        # no water within 2 of the area's edge: the world's own ground lies past it
        for c in list(self.water):
            if min(c[0] - BX1, BX2 - c[0], c[1] - BZ1, BZ2 - c[1]) < 2:
                del self.water[c]
        self.wdist = bfs_dist(self.reg, [c for c in self.water], 4)
        # forest edge distance (for beech and oak at the edges)
        nonf = [c for c in self.cells() if self.cover.get(c) != "F" or c in self.road or c in self.water
                or c in self.bld]
        self.fdist = bfs_dist(self.reg, nonf, 14)
        # distance to paved things (breathing room for plants)
        self.pdist = bfs_dist(self.reg, [c for c, v in self.road.items()] +
                              [c for c in self.cells() if self.cover.get(c) == "P"], 2)
        return self

    def allowed_water(self, c):
        return c not in self.bld and c not in self.road and self.race.get(c, 99) >= CORRIDOR \
            and self.cover.get(c) != "P"

    def top(self, c):
        """The column's top solid y (the bed for water)."""
        if c in self.water:
            return self.water[c][1]
        return self.surf[c]

    # -- what the surface is made of ----------------------------------------------------

    def surface_block(self, x, z):
        c = (x, z)
        y = self.surf[c]
        if c in self.bld:
            return "grass_block"
        if self.race.get(c, 99) < CORRIDOR:
            return "grass_block"
        if c in self.road:
            kind = self.road[c][1]
            if kind == "R":
                return "gray_concrete"
            n = rnd(x, z, 31)
            if kind == "t":  # forest track: gravel in the ruts, coarse dirt between
                return "gravel" if n < 0.45 else ("coarse_dirt" if n < 0.85 else "dirt")
            return "dirt_path" if n < 0.7 else "coarse_dirt"
        cov = self.cover.get(c, "F")
        if cov == "P":
            return "gray_concrete"
        wd = self.wdist.get(c, 9)
        if wd == 1:
            return "mud" if rnd(x, z, 5) < 0.7 else "moss_block"
        if wd == 2:
            return "packed_mud" if rnd(x, z, 6) < 0.55 else "mud"
        if wd == 3:
            return "coarse_dirt" if rnd(x, z, 7) < 0.5 else ("rooted_dirt" if rnd(x, z, 8) < 0.4 else "grass_block")
        if cov == "g":
            return "gravel"
        if cov == "k":
            return "andesite" if rnd(x, z, 9) < 0.4 else "stone"
        if cov == "n":
            return "sand"
        hf = min(1.0, max(0.0, (y - 70) / 120))          # 0 in the valleys, 1 on the heights
        near = max(0.0, 1 - self.race.get(c, 200) / 150)  # toward the focal build: lighter, cleaner
        n = fbm(x, z, 18, 3)
        n2 = fbm(x, z, 7, 4)
        if cov == "F":
            v = n - 0.45 * (1 - hf) + 0.2 * near
            if self.fdist.get(c, 99) <= 2 and n2 > -0.2:
                return "grass_block"
            if v < -0.62:
                return "moss_block"
            if n2 > 0.55:
                return "coarse_dirt"
            if rnd(x, z, 11) < 0.04:
                return "rooted_dirt"
            if v > 0.25:
                return "grass_block"
            return "podzol"
        if cov == "s":
            return "coarse_dirt" if n2 > 0.35 else "grass_block"
        # meadow, grass, gardens
        v = n - 0.35 * (1 - hf) + 0.3 * near
        if v < -0.7 and n2 < 0:
            return "moss_block"
        if n2 > 0.62 and near < 0.6:
            return "coarse_dirt"
        return "grass_block"

    def plant(self, x, z, surface):
        c = (x, z)
        if c in self.bld or c in self.road or c in self.water or self.race.get(c, 99) < CORRIDOR + 1:
            return None
        if self.pdist.get(c, 9) <= 1 or self.bdist.get(c, 99) <= 1 or self.wdist.get(c, 9) <= 1:
            return None
        if surface not in ("grass_block", "podzol", "moss_block", "coarse_dirt", "rooted_dirt"):
            return None
        cov = self.cover.get(c, "F")
        r = rnd(x, z, 21)
        if cov == "F":
            if self.fdist.get(c, 99) <= 8 and r < 0.28 and surface != "moss_block":
                return f"leaf_litter[facing={'north east south west'.split()[h32(x, z, 3) % 4]}," \
                       f"segment_amount={1 + h32(x, z, 4) % 4}]"
            if vnoise(x, z, 9, 22) > 0.25 and r < 0.3:
                return "fern"
            if surface == "grass_block" and r < 0.25:
                return "short_grass"
            if self.wdist.get(c, 9) <= 3 and r > 0.985:
                return "firefly_bush"
            return None
        if cov == "s":
            if r < 0.10:
                return "bush"
            if r < 0.35 and surface == "grass_block":
                return "short_grass"
            return None
        if surface != "grass_block":
            return None
        if cov == "P":
            return None
        nf = vnoise(x, z, 11, 23)
        if nf > 0.62 and r < 0.30:
            return "oxeye_daisy"
        if nf > 0.55 and nf < 0.62 and r < 0.12:
            return "cornflower"
        if vnoise(x, z, 6, 24) > 0.05 and r < 0.40:
            return "short_grass"
        return None


# -- trees: trunks sculpted first, crowns last ------------------------------------------

def leaf(sunlit: bool, kind: str) -> str:
    if kind == "conifer":
        return "spruce_leaves[persistent=true]"
    return "oak_leaves[persistent=true]" if sunlit else "dark_oak_leaves[persistent=true]"


def conifer(seed, height, fir=False):
    """A Norway spruce or a silver fir: one trunk, whorled tiers drooping at the tips,
    a spire, a few surface roots. Returns ({cell: wood}, {cell: leaves})."""
    R = random.Random(seed)
    wood, leaves = {}, {}
    H = height
    for y in range(0, H):
        wood[0, y, 0] = "spruce_log"
    base = int(H * (R.uniform(0.38, 0.5) if fir else R.uniform(0.25, 0.38)))
    rb = (R.uniform(2.2, 3.0) if fir else R.uniform(3.0, 4.2)) * (0.7 + 0.3 * H / 22)
    harm = [(R.uniform(0, 0.18 if not fir else 0.08), R.uniform(0, 6.3), k) for k in (1, 2, 3)]
    phase = R.randrange(3)
    tier = 3 if not fir else 2
    for y in range(base, H + (3 if fir else 2)):
        frac = (y - base) / max(1, H + 1 - base)
        r = rb * (1 - frac) ** 0.95 + 0.5
        step = ((y - base + phase) % tier) / max(1, tier - 1)
        r *= 1.0 - (0.42 if not fir else 0.3) * step
        if y >= H:
            r = 0.5
        ir = math.ceil(r)
        for dx in range(-ir, ir + 1):
            for dz in range(-ir, ir + 1):
                d = math.hypot(dx, dz)
                ang = math.atan2(dz, dx)
                rr = r * (1 + sum(a * math.cos(k * ang + p) for a, p, k in harm))
                if d <= rr and d >= rr - 1.8:
                    leaves[dx, y, dz] = "spruce_leaves[persistent=true]"
                elif d < rr and (dx, dz) == (0, 0):
                    leaves[dx, y, dz] = "spruce_leaves[persistent=true]"
                # drooping tips under each tier's widest ring
                if step == 0 and rr - 1 < d <= rr and R.random() < 0.35 and y > base:
                    leaves[dx, y - 1, dz] = "spruce_leaves[persistent=true]"
    # a couple of dead lower branches, and surface roots
    for _ in range(R.randrange(0, 3)):
        y = R.randrange(2, max(3, base))
        dx, dz = R.choice([(1, 0), (-1, 0), (0, 1), (0, -1)])
        wood[dx, y, dz] = f"spruce_fence"
    for dx, dz in R.sample([(1, 0), (-1, 0), (0, 1), (0, -1)], R.randrange(1, 4)):
        wood[dx, 0, dz] = f"spruce_log[axis={'x' if dx else 'z'}]"
        if R.random() < 0.5:
            wood[2 * dx, -1, 2 * dz] = f"spruce_log[axis={'x' if dx else 'z'}]"
    return wood, leaves


def broadleaf(seed, height, beech=True):
    """A beech (smooth grey bark, tall domed crown) or an oak (leaning, gnarled, wide):
    trunk leaning one way, limbs to sub-crowns, the crown shaded from the sun side,
    hanging pieces underneath."""
    R = random.Random(seed)
    wood, leaves = {}, {}
    log = "pale_oak_log" if beech else "oak_log"
    H = height
    lean = R.uniform(0, 2 * math.pi)
    lean_amt = R.uniform(0.0, 0.12) if beech else R.uniform(0.08, 0.25)
    lx, lz = math.cos(lean) * lean_amt, math.sin(lean) * lean_amt
    crown_y = int(H * (R.uniform(0.55, 0.68) if beech else R.uniform(0.5, 0.6)))
    for y in range(0, crown_y + 1):
        wood[round(lx * y), y, round(lz * y)] = log
    if H >= 15 and beech:
        for y in range(0, 3):
            wood[round(lx * y) + 1, y, round(lz * y)] = log
    tx, tz = round(lx * crown_y), round(lz * crown_y)
    # sub-crowns on limbs
    rx = R.uniform(4.0, 5.5) * H / 16 if beech else R.uniform(4.5, 6.0) * H / 13
    rx = max(2.5, min(rx, 6.5))
    ry = rx * (R.uniform(0.75, 0.95) if beech else R.uniform(0.55, 0.7))
    cy = crown_y + ry * 0.55
    blobs = [(tx, cy, tz, rx, ry)]
    for k in range(R.randrange(3, 6)):
        a = R.uniform(0, 2 * math.pi)
        d = rx * R.uniform(0.45, 0.75)
        bx, bz = tx + math.cos(a) * d, tz + math.sin(a) * d
        by = cy + R.uniform(-ry * 0.35, ry * 0.3)
        br = rx * R.uniform(0.45, 0.65)
        blobs.append((bx, by, bz, br, br * 0.8))
        # the limb to it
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
        if e < 0.45:  # the hidden core is left out, except near limbs
            continue
        ox, oy, oz = dx - tx, dy - cy, dz - tz
        n = math.sqrt(ox * ox + oy * oy + oz * oz) or 1
        lit = (ox * sx + oy * sy + oz * sz) / n > -0.15
        leaves[dx, dy, dz] = leaf(lit, "broad")
    # hanging pieces under the canopy
    under = {}
    for (dx, dy, dz) in leaves:
        if (dx, dy - 1, dz) not in leaves and (dx, dy - 1, dz) not in cells:
            if (dx, dz) not in under or dy < under[dx, dz]:
                under[dx, dz] = dy
    cap = 10
    for (dx, dz), dy in sorted(under.items(), key=lambda kv: R.random()):
        if cap == 0:
            break
        if R.random() < 0.12:
            for k in range(1, R.randrange(2, 4)):
                leaves[dx, dy - k, dz] = "dark_oak_leaves[persistent=true]"
            cap -= 1
    # a dead branch or two
    for _ in range(R.randrange(0, 2)):
        y = R.randrange(3, max(4, crown_y))
        dx, dz = R.choice([(1, 0), (-1, 0), (0, 1), (0, -1)])
        wood[round(lx * y) + dx, y, round(lz * y) + dz] = "oak_fence" if not beech else "pale_oak_fence"
    # root flare
    for dx, dz in R.sample([(1, 0), (-1, 0), (0, 1), (0, -1)], R.randrange(1, 3)):
        wood[dx, 0, dz] = f"{log}[axis={'x' if dx else 'z'}]"
    return wood, leaves


def snag(seed, height):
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


def tree_for(x, z, kind, cap):
    seed = h32(x, z, 99)
    R = random.Random(seed)
    if kind == "spruce":
        H = R.randrange(17, 28)
    elif kind == "fir":
        H = R.randrange(15, 25)
    elif kind == "beech":
        H = R.randrange(12, 19)
    elif kind == "oak":
        H = R.randrange(9, 15)
    elif kind == "small":
        H = R.randrange(6, 10)
    else:
        H = R.randrange(10, 20)
    if cap:
        H = max(5, min(H, cap))
    if kind in ("spruce", "fir"):
        return conifer(seed, H, fir=(kind == "fir"))
    if kind == "dead":
        return snag(seed, H)
    return broadleaf(seed, H, beech=(kind in ("beech", "small") and R.random() < 0.7 or kind == "beech"))


def radius_of(kind):
    return {"spruce": 5, "fir": 4, "beech": 7, "oak": 7, "small": 4, "dead": 2}[kind]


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
                e = p.fdist.get(c, 99)
                if e <= 10:
                    kind = "beech" if pick < 0.4 else ("oak" if pick < 0.62 else "spruce")
                else:
                    kind = "spruce" if pick < 0.6 else ("fir" if pick < 0.93 else ("beech" if pick < 0.985 else "dead"))
            elif cov == "s":
                if keep > 0.12:
                    continue
                kind = "small"
            else:
                continue
        else:
            kind = "beech" if pick < 0.5 else "oak"
        rad = radius_of(kind)
        if p.race.get(c, 99) < CORRIDOR + rad + 1:
            continue
        if c in p.bld or p.bdist.get(c, 99) < rad // 2 + 2:
            continue
        if c in p.road or c in p.water or p.wdist.get(c, 9) <= 1 or p.pdist.get(c, 9) <= 1:
            continue
        if cov == "P":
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


REDO_CLEAR = 42  # on a redo, air this high over the ground clears the old trees


def protected(p, c):
    """Columns other builders own once a tile is done: the corridor and the pads."""
    return p.race.get(c, 99) < CORRIDOR or c in p.bld or p.bdist.get(c, 99) <= 1


def build(i, j, redo=False):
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
            if redo and protected(p, c):
                continue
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
                under = "stone" if blk in ("gray_concrete", "andesite", "stone") else \
                    ("sandstone" if blk == "sand" else "dirt")
                for k in range(1, thick):
                    ground[x, s - k, z] = under if k <= 3 else "stone"
                clear_from = s + 1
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
        base = p.surf[tx, tz] + 1
        for part, out in ((wood, trunks), (leaves, crowns)):
            for (dx, dy, dz), b in part.items():
                x, y, z = tx + dx, base + dy, tz + dz
                c = (x, z)
                if not p.own(x, z) or c in p.bld or p.race.get(c, 99) < CORRIDOR:
                    continue
                if redo and protected(p, c):
                    continue
                if dy == -1:  # a root set into the ground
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
    for k in trunks:  # a root in the ground replaces the surface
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
    r = bridge("put", rel, "--at", *at, "--facing", "north", "--say", say, "--by", "scar")
    if r.returncode:
        print(r.stdout[-1500:], r.stderr[-1500:])
    c = bridge("compare", rel, "--at", *at, "--facing", "north")
    line = (c.stdout.strip().splitlines() or [""])[0]
    if c.returncode:
        stem = json.loads(path.read_text())["name"]
        from bridge import ledger
        fix = Path("out") / f"{ledger.slug(stem)}.fix.grid.json"
        if fix.exists():
            bridge("put", str(Path("app") / fix), "--at", *at, "--facing", "north", "--say", say, "--by", "scar")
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
    say = f"Spa: ground tile {i},{j}"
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
    if not (HERE / "natural" / f"{i}_{j}.json").exists():
        (HERE / "natural" / f"{i}_{j}.json").write_text(json.dumps(natural_rec))
    g1 = TILES / f"ground_{i}_{j}.grid.json"
    g2 = TILES / f"trunks_{i}_{j}.grid.json"
    g3 = TILES / f"crowns_{i}_{j}.grid.json"
    o1 = write_grid(p, ground, f"Spa ground {i} {j}", g1)
    o2 = write_grid(p, trunks, f"Spa trunks {i} {j}", g2) if trunks else None
    o3 = write_grid(p, {**crowns, **plants}, f"Spa crowns {i} {j}", g3) if crowns or plants else None
    surf = [p.surf[c] for c in p.surf if p.own(*c)]
    info = (f"tile {i},{j}: y {min(surf)}..{max(surf)}, {len(ground)} ground, {len(trunks)} wood, "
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


# -- the order: along the lap from La Source, then the rest ---------------------------------

def lap_order():
    osm = {f["id"]: f for f in json.load(open("out/geo/spa.osm.json"))["features"]}
    ids = json.load(open("out/geo/spa.lap.json"))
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


def main():
    os.chdir(Path(__file__).resolve().parents[3])
    cmd = sys.argv[1] if len(sys.argv) > 1 else "order"
    if cmd == "order":
        lap, rest = lap_order()
        print(f"{len(lap)} lap tiles: {lap}")
        print(f"{len(rest)} others: {rest}")
    elif cmd == "tile":
        do_tile(int(sys.argv[2]), int(sys.argv[3]), dry="--dry" in sys.argv)
    elif cmd in ("redo-list", "redo"):
        rels = [q for q in MAP["polys"] if q.get("rel")]
        todo_path = HERE / "redo.json"
        if todo_path.exists():
            todo = [tuple(t) for t in json.loads(todo_path.read_text())]
        else:
            todo = []
            for t in sorted(done_tiles()):
                x1, z1, x2, z2 = tile_box(*t)
                x1, z1, x2, z2 = x1 - 8, z1 - 8, x2 + 8, z2 + 8
                for q in rels:
                    b = q["bbox"]
                    if b[2] < x1 or b[0] > x2 or b[3] < z1 or b[1] > z2:
                        continue
                    if scan_fill(q["edges"], x1, z1, x2, z2):
                        todo.append(t)
                        break
            todo_path.write_text(json.dumps(todo))
        print(f"{len(todo)} tiles to redo: {todo}", flush=True)
        if cmd == "redo":
            while todo:
                t = todo[0]
                try:
                    do_tile(*t, redo=True)
                except Exception as e:
                    print(f"redo {t[0]},{t[1]} FAILED: {e!r}", flush=True)
                todo.pop(0)
                todo_path.write_text(json.dumps(todo))
            status()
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
