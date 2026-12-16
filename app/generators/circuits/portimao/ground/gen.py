#!/usr/bin/env python3
"""Algarve International Circuit (Portimão), the ground: any 128 x 128 tile of the POR plot,
in Scar's way.

Run from app/:
    python3 builds/portimao/ground/gen.py order            # the tiles, lap first
    python3 builds/portimao/ground/gen.py tile I J [--dry]  # one tile: chunks, read, grids, put, compare, done
    python3 builds/portimao/ground/gen.py loop [N]          # the next N tiles not done yet
    python3 builds/portimao/ground/gen.py plan I J [I2 J2]  # a top-down picture of the planned ground

Storyboard: the barrocal hills north of Portimão in late summer, a circuit laid over the
rollercoaster ground. The focal build is the track itself, above all the blind crest into
Curva Portimão (turn 11) and the drop to turn 12, with the Torre VIP inside the lap. The
land is its backdrop and its stage: it rises in value toward the lap.

Three depths from the main grandstand and from the crest at turn 11:
  foreground: the verges inside 45 m of the lap, olive-brown dry grass broken by pale
      buff earth, kept low and open so the crests read;
  midground: the ochre cut banks where the lap cuts through crests, dry-stone terraces of
      olives and carob on the slopes, cork oaks and stone pines standing alone on the
      scrub (montado), farm ponds behind earth dams;
  background: the outer hills under eucalyptus plantations in rows and maritime-pine
      woods, darker and busier, with the stream gullies (ribeiras) darkest of all.

Value: darkest at the gully floors (podzol, mud, dark shrubs: oleander and lentisk), then
coarse ochre soil and scrub on the slopes, to light buff earth and pale grass at the
corridor's edge. Banks wet to dry at every pond and stream.

Passes per tile (each put as soon as written):
  1. ground: the real terrain as a shell at least 6 thick, cleared above, land cover,
     cut banks in ochre strata, dry-stone terraces, ponds and streams, roads, car parks,
     plain level pads under the buildings, buried limestone rocks;
  2. trunks and limbs (the sculpt);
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

SLUG = "portimao"
NAME = "Algarve International Circuit"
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
EUC_ROW = max(2, round(4 / S))       # eucalyptus planted on a 4 m lattice
OLIVE_ROW = max(3, round(7 / S))     # olives and vines in rows 7 m apart
TERRACE = 2                          # dry-stone terrace step, blocks
ROCK_GRID = max(6, round(23 / S))    # limestone outcrop candidates
SCALE_NEAR_BUILDING = 0.8            # a tree within 30 m of a building is at most this x its height
SUN = (0.45, 0.75, 0.48)             # light from the south-east and above (x east, y up, z south)
Y_LOW, Y_HIGH = 75, 136              # the area's lowest and highest ground, for the value pass
ROOT = Path(os.getcwd()).parent      # repo root: bridge commands run from there
BY = "scar-portimao"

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
#   P parking   F forest (split by polygon into E eucalyptus, N pine, C cork montado)
#   s scrub (matos)   o orchard (olive, carob)   v vineyard   a farmland (dry fields)
#   m meadow and grass   r yards, commercial, the solar farm   g scree   n sand
#   B the plots of the grandstands (the buildings builder's): plain grass, nothing planted
# The circuit's own outline (leisure=sports_centre, sport=motor) is no cover: it holds everything.
COVER = [  # (test, class); smaller polygons paint over larger ones
    (lambda t: t.get("amenity") == "parking", "P"),
    (lambda t: t.get("landuse") == "commercial" and str(t.get("name", "")).startswith("Bancada"), "B"),
    (lambda t: t.get("landuse") == "forest" or t.get("natural") == "wood", "F"),
    (lambda t: t.get("natural") in ("scrub", "heath"), "s"),
    (lambda t: t.get("landuse") == "orchard", "o"),
    (lambda t: t.get("landuse") == "vineyard", "v"),
    (lambda t: t.get("landuse") == "farmland", "a"),
    (lambda t: t.get("landuse") in ("meadow", "grass", "village_green", "flowerbed") or t.get("leisure") in
     ("grass", "park", "garden", "pitch") or t.get("natural") == "grassland", "m"),
    (lambda t: t.get("landuse") in ("residential", "farmyard", "industrial", "commercial", "retail")
     or t.get("power") == "plant" or (t.get("leisure") == "sports_centre" and t.get("sport") != "motor"), "r"),
    (lambda t: t.get("natural") in ("shingle", "scree"), "g"),
    (lambda t: t.get("natural") in ("bare_rock", "cliff"), "k"),
    (lambda t: t.get("natural") in ("sand", "beach"), "n"),
]
FOREST = {"E", "N", "C"}
TERRACED = {"o", "v", "a"}
PAVED = {"primary": 7, "secondary": 7, "tertiary": 6, "unclassified": 5, "residential": 5,
         "living_street": 5, "service": 5, "primary_link": 6, "secondary_link": 6, "tertiary_link": 5}
TRACKS = {"track": 3, "path": 2, "footway": 2, "cycleway": 2, "bridleway": 2, "steps": 2, "pedestrian": 3}
UNPAVED = ("gravel", "fine_gravel", "dirt", "ground", "unpaved", "compacted", "grass", "sand", "earth")


def forest_kind(pid) -> str:
    """Each mapped wood is one kind: eucalyptus plantation, maritime/stone-pine wood or cork montado."""
    r = rnd(pid, 404)
    return "E" if r < 0.5 else ("N" if r < 0.8 else "C")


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
                buildings.append({"id": f["id"], "edges": e, "bbox": bbox_of(e), "h": top / S})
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
                    kind = "t" if t.get("surface") in UNPAVED else "R"
                else:
                    width = TRACKS[hw]
                    kind = "t" if hw in ("track", "pedestrian") else "p"
                    if t.get("surface") in ("asphalt", "concrete", "paving_stones", "paved"):
                        kind = "q"
                roads.append({"kind": kind, "w": width / S, "pts": [W(*q) for q in pts]})
            continue
        if t.get("waterway") in ("stream", "river", "ditch", "drain", "canal") and \
                t.get("tunnel") in (None, "no") and len(pts) > 1:
            ww = t["waterway"]
            width = geo.metres(t.get("width")) or {"river": 6.0, "canal": 4.0, "stream": 2.5}.get(ww, 1.5)
            streams.append({"w": width / S, "pts": [W(*q) for q in pts], "name": t.get("name", ""),
                            "dry": ww in ("ditch", "drain")})
            continue
        if t.get("natural") == "water" and len(pts) > 3:
            e = edges_of(pts)
            lakes.append({"edges": e, "bbox": bbox_of(e), "id": f["id"]})
            continue
        if t.get("natural") == "tree" and f["kind"] == "node":
            trees.append(W(*pts[0]))
            continue
        if t.get("natural") == "tree_row" and len(pts) > 1:
            p = [W(*q) for q in pts]
            for a, b in zip(p, p[1:]):
                n = max(1, int(math.dist(a, b) / (8 / S)))
                trees += [(a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n) for k in range(n)]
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
                if cls == "F":
                    cls = forest_kind(f["id"])
                area = area_of(rings[0]) if len(rings) == 1 else \
                    (lambda b: (b[2] - b[0]) * (b[3] - b[1]))(bbox_of(e))
                polys.append({"cls": cls, "edges": e, "bbox": bbox_of(e), "area": area, "id": f["id"]})
                break
    polys.sort(key=lambda p: -p["area"])
    data = {"polys": polys, "buildings": buildings, "race": race, "roads": roads, "streams": streams,
            "lakes": lakes, "trees": trees}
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


def old_terraces(x, z) -> bool:
    """Abandoned dry-stone terraces on the scrub slopes: big soft patches."""
    return vnoise(x, z, 110 / S, 55) > 0.38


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
        # where the map says nothing: yards by buildings, the open verge by the lap, else matos
        for x, z in self.cells():
            if (x, z) not in cover:
                if self.bdist.get((x, z), 99) < 12:
                    cover[x, z] = "r"
                elif self.race.get((x, z), 999) < VERGE:
                    cover[x, z] = "m"
                else:
                    cover[x, z] = "s"
        self.cover = cover
        # ground height: real terrain, eased at the edge; terraces stepped; pads and roads level
        h = {}
        self.terr = set()
        for c in self.cells():
            v = target(*c)
            cov = cover[c]
            if (cov in TERRACED or (cov == "s" and old_terraces(*c))) and edge_weight(*c) >= 1 \
                    and self.race.get(c, 999) >= CORRIDOR + 4 and c not in self.bld:
                off = 0.9 * vnoise(c[0], c[1], 21 / S, 7)
                v = TERRACE * math.floor((v + off) / TERRACE + 0.5) - off * 0.0
                self.terr.add(c)
            h[c] = v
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
                        if c in self.bld or self.race.get(c, 999) < CORRIDOR:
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
        # water: streams in their beds, ponds at one level
        self.water = {}
        centre_cells, stream_cells, dry_cells = set(), set(), set()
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
        # drains: dry concrete-lined channels a block deep (they run only in winter)
        self.drain = {}
        for c in dry_cells:
            if c in surf and self.allowed_water(c) and c not in self.water:
                self.drain[c] = surf[c] - 1
        for c in list(self.water):
            if min(c[0] - BX1, BX2 - c[0], c[1] - BZ1, BZ2 - c[1]) < 2:
                del self.water[c]
        self.wdist = bfs_dist(self.reg, list(self.water), 5)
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

    # -- value: dark in the gullies, light toward the track -------------------------------

    def value(self, x, z):
        y = self.surf[x, z]
        hf = min(1.0, max(0.0, (y - Y_LOW) / (Y_HIGH - Y_LOW)))
        near = max(0.0, 1 - self.race.get((x, z), 999) * S / 160)
        wet = max(0.0, 1 - self.wdist.get((x, z), 9) / 6)
        return 0.45 * hf + 0.45 * near - 0.35 * wet + 0.3 * fbm(x, z, 26 / S, 3)

    # -- what the surface is made of ----------------------------------------------------

    def surface_block(self, x, z):
        c = (x, z)
        y = self.surf[c]
        if c in self.bld or self.race.get(c, 999) < CORRIDOR:
            return "grass_block"
        if c in self.road:
            kind = self.road[c][1]
            n = rnd(x, z, 31)
            if kind == "R":
                return "gray_concrete"
            if kind == "q":
                return "smooth_stone" if n < 0.8 else "andesite"
            if kind == "t":   # farm track: ochre ruts and a grassy crown
                return "coarse_dirt" if n < 0.45 else ("packed_mud" if n < 0.75 else "dirt")
            return "dirt_path" if n < 0.7 else "coarse_dirt"
        cov = self.cover.get(c, "s")
        if cov == "P":
            return "gray_concrete"
        wd = self.wdist.get(c, 9)
        if wd == 1:
            return "mud" if rnd(x, z, 5) < 0.65 else "muddy_mangrove_roots" if rnd(x, z, 51) < 0.1 else "mud"
        if wd == 2:
            return "packed_mud" if rnd(x, z, 6) < 0.55 else "mud"
        if wd == 3:
            return "coarse_dirt" if rnd(x, z, 7) < 0.5 else ("rooted_dirt" if rnd(x, z, 8) < 0.4 else "grass_block")
        if cov == "g":
            return "gravel" if rnd(x, z, 9) < 0.6 else "tuff"
        if cov == "k":
            return "calcite" if rnd(x, z, 9) < 0.4 else "diorite"
        if cov == "n":
            return "sand"
        drop = y - self.low_nb(c)
        if drop >= 3 and c not in self.terr:     # the lip of a cut bank: eroding soil, never grass
            return "coarse_dirt" if rnd(x, z, 12) < 0.6 else "packed_mud"
        v = self.value(x, z)
        n2 = fbm(x, z, 9 / S, 4)
        hf = min(1.0, max(0.0, (y - Y_LOW) / (Y_HIGH - Y_LOW)))
        if cov in FOREST:
            if self.fdist.get(c, 99) <= 2 and n2 > -0.1:
                return "grass_block"
            if cov == "E":     # eucalyptus: bark strips and bare soil, little grows under it
                return "podzol" if n2 < -0.1 else ("coarse_dirt" if n2 < 0.35 else "rooted_dirt")
            if cov == "N":     # pine: needle floor over sandy soil
                return "podzol" if n2 < 0.1 else ("coarse_dirt" if n2 < 0.45 else "grass_block")
            return "grass_block" if n2 < 0.3 else "coarse_dirt"    # cork montado: grazed pasture
        if cov in ("o", "a"):
            if cov == "a" and (x // 3) % 2 == 0 and n2 > -0.3:   # ploughed strips across the field
                return "coarse_dirt"
            return "grass_block" if n2 < 0.15 else ("coarse_dirt" if n2 < 0.5 else "packed_mud")
        if cov == "v":
            return "coarse_dirt" if (x % OLIVE_ROW) else "grass_block"
        if cov == "B":
            return "grass_block" if n2 < 0.45 else "coarse_dirt"
        if cov == "r":
            return "grass_block" if n2 < 0.2 else ("coarse_dirt" if n2 < 0.55 else "gravel")
        # scrub and meadow: olive-brown dry grass broken by bare ochre and buff earth;
        # the crests drier and barer, the bare patches lighter toward the track
        bare = n2 > 0.26 - 0.35 * hf - (0.12 if cov == "s" else 0.0) + 0.1 * vnoise(x, z, 4, 13)
        if not bare:
            return "grass_block"
        pal = ["podzol", "rooted_dirt", "coarse_dirt", "packed_mud", "terracotta", "smooth_sandstone"]
        k = int((v + 0.25) * 4.2)
        if cov == "m" and k < 2:
            k = 2
        return pal[max(0, min(len(pal) - 1, k))]

    def face_block(self, x, y, z, c, low):
        """The exposed side of a column: dry-stone on terraces, ochre strata on cut banks,
        dark at the foot and lighter up the face."""
        if c in self.terr:
            r = rnd(x, y, z, 61)
            return "cobblestone" if r < 0.45 else ("mossy_cobblestone" if r < 0.55 else
                                                  ("tuff" if r < 0.75 else "andesite"))
        top = self.surf[c]
        frac = (y - low) / max(1, top - low)
        band = vnoise(x + z * 0.3, y * 3.1, 7, 63) * 0.8
        idx = frac * 3.2 + band
        pal = ["brown_terracotta", "terracotta", "packed_mud", "white_terracotta"]
        if rnd(x, y, z, 64) < 0.06:
            return "calcite"      # a limestone nodule
        return pal[max(0, min(3, int(idx)))]

    def plant(self, x, z, surface):
        c = (x, z)
        if c in self.bld or c in self.road or c in self.water or c in self.drain or \
                self.race.get(c, 999) < CORRIDOR + 1:
            return None
        if self.pdist.get(c, 9) <= 1 or self.bdist.get(c, 99) <= 1 or self.wdist.get(c, 9) <= 1:
            return None
        if surface not in ("grass_block", "podzol", "coarse_dirt", "rooted_dirt", "packed_mud", "terracotta",
                           "mud", "dirt"):
            return None
        cov = self.cover.get(c, "s")
        r = rnd(x, z, 21)
        wd = self.wdist.get(c, 9)
        if wd <= 3 and surface in ("grass_block", "mud", "rooted_dirt", "coarse_dirt"):
            if r < 0.25:
                return "short_grass"
            if r > 0.97:
                return "firefly_bush"
            return None
        if cov in FOREST:
            if cov == "E" and r < 0.22 and surface != "grass_block":
                return f"leaf_litter[facing={'north east south west'.split()[h32(x, z, 3) % 4]}," \
                       f"segment_amount={1 + h32(x, z, 4) % 4}]"
            if cov == "N" and r < 0.12:
                return f"leaf_litter[facing={'north east south west'.split()[h32(x, z, 3) % 4]}," \
                       f"segment_amount={1 + h32(x, z, 4) % 2}]"
            if surface == "grass_block" and r < 0.3:
                return "short_dry_grass"
            return None
        if cov == "s":
            if r < 0.07:
                return "bush"
            if surface == "grass_block" and r < 0.32:
                return "short_dry_grass" if r < 0.25 else "tall_dry_grass"
            if surface in ("coarse_dirt", "packed_mud", "terracotta") and r < 0.03:
                return "dead_bush"
            return None
        if surface != "grass_block" or cov in ("P", "r", "B"):
            return None
        nf = vnoise(x, z, 13 / S, 23)
        if nf > 0.6 and r < 0.18:       # a drift of yellow wildflowers, a few per clump
            return f"wildflowers[facing={'north east south west'.split()[h32(x, z, 5) % 4]}," \
                   f"flower_amount={1 + h32(x, z, 6) % 3}]"
        if vnoise(x, z, 6, 24) > -0.1 and r < 0.38:
            return "short_dry_grass" if r < 0.3 else "tall_dry_grass"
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
        wood[round(lx * y), y, round(lz * y)] = "spruce_log"
    tx, tz = round(lx * fork), round(lz * fork)
    rx = min(6.5, max(3.0, R.uniform(0.38, 0.5) * H))
    ry = R.uniform(1.2, 1.9)
    cy = H - ry * 0.6
    blobs = [(tx, cy, tz, rx * 0.75, ry)]
    for k in range(R.randrange(2, 5)):
        b = a + R.uniform(-2.4, 2.4) if k == 0 else R.uniform(0, 2 * math.pi)
        d = rx * R.uniform(0.35, 0.6)
        bx, bz = tx + math.cos(b) * d, tz + math.sin(b) * d
        by = cy + R.uniform(-0.6, 0.5)
        limb(wood, (tx, fork, tz), (round(bx), round(by - ry * 0.7), round(bz)), "spruce_log")
        blobs.append((bx, by, bz, rx * R.uniform(0.5, 0.65), ry * R.uniform(0.8, 1.1)))
    cloud = blob_cloud(blobs, R, 0.3)
    for (dx, dy, dz), e in cloud.items():
        if (dx, dy, dz) in wood:
            continue
        if e < 0.3:
            continue
        under = dy < cy - ry * 0.25
        top = (dx, dy + 1, dz) not in cloud
        if under:
            leaves[dx, dy, dz] = "spruce_leaves[persistent=true]"
        elif top and R.random() < 0.3:
            leaves[dx, dy, dz] = "birch_leaves[persistent=true]"
        else:
            leaves[dx, dy, dz] = "azalea_leaves[persistent=true]"
    if R.random() < 0.4:      # a dead lower stub
        y = R.randrange(3, max(4, fork - 2))
        dx, dz = R.choice([(1, 0), (-1, 0), (0, 1), (0, -1)])
        wood[round(lx * y) + dx, y, round(lz * y) + dz] = "spruce_fence"
    for dx, dz in R.sample([(1, 0), (-1, 0), (0, 1), (0, -1)], R.randrange(1, 3)):
        wood[dx, 0, dz] = f"spruce_log[axis={'x' if dx else 'z'}]"
    return wood, leaves


def maritime_pine(seed, H):
    """Pinus pinaster: taller, crooked trunk, an open irregular crown in tufts."""
    R = random.Random(seed)
    wood, leaves = {}, {}
    a = R.uniform(0, 2 * math.pi)
    x = z = 0.0
    for y in range(0, H):
        if y % 4 == 3:
            a += R.uniform(-0.9, 0.9)
        x += math.cos(a) * 0.15
        z += math.sin(a) * 0.15
        wood[round(x), y, round(z)] = "spruce_log"
    tx, tz = round(x), round(z)
    base = int(H * R.uniform(0.5, 0.65))
    blobs = []
    for k in range(R.randrange(4, 8)):
        y = R.uniform(base, H)
        b = R.uniform(0, 2 * math.pi)
        d = R.uniform(1.0, 3.2) * (1 - 0.5 * (y - base) / max(1, H - base))
        px = tx + math.cos(b) * d
        pz = tz + math.sin(b) * d
        limb(wood, (tx, int(y) - 1, tz), (round(px), int(y), round(pz)), "spruce_log")
        blobs.append((px, y + 0.5, pz, R.uniform(1.4, 2.3), R.uniform(0.9, 1.3)))
    blobs.append((tx, H, tz, 1.6, 1.3))
    leaves = shade_leaves(blob_cloud(blobs, R, 0.3), tx, (base + H) / 2, tz, "azalea_leaves",
                          "spruce_leaves", R, core=0.25)
    for k in list(leaves):
        if k in wood:
            del leaves[k]
    return wood, leaves


def cork_oak(seed, H):
    """Quercus suber: a short thick trunk leaning, forking low into wide limbs under a broad
    domed crown; often the lower trunk is freshly stripped of its cork, rust red."""
    R = random.Random(seed)
    wood, leaves = {}, {}
    a = R.uniform(0, 2 * math.pi)
    amt = R.uniform(0.12, 0.35)
    lx, lz = math.cos(a) * amt, math.sin(a) * amt
    fork = max(2, int(H * R.uniform(0.3, 0.42)))
    stripped = R.random() < 0.5
    strip_h = R.randrange(2, 4)
    for y in range(0, fork + 1):
        wood[round(lx * y), y, round(lz * y)] = "stripped_mangrove_log" if stripped and y < strip_h else "dark_oak_log"
    if H >= 8:   # a two-wide foot
        wood[round(lx) + 1, 0, round(lz)] = "stripped_mangrove_log" if stripped else "dark_oak_log"
    tx, tz = round(lx * fork), round(lz * fork)
    rx = min(6.0, max(2.8, H * R.uniform(0.48, 0.62)))
    ry = rx * R.uniform(0.45, 0.6)
    cy = fork + ry * 1.1
    blobs = [(tx, cy, tz, rx * 0.7, ry)]
    for k in range(R.randrange(3, 6)):
        b = R.uniform(0, 2 * math.pi)
        d = rx * R.uniform(0.45, 0.7)
        bx, bz = tx + math.cos(b) * d, tz + math.sin(b) * d
        by = cy + R.uniform(-ry * 0.3, ry * 0.4)
        limb(wood, (tx, fork, tz), (round(bx), round(by - ry * 0.5), round(bz)), "dark_oak_log")
        blobs.append((bx, by, bz, rx * R.uniform(0.45, 0.6), ry * R.uniform(0.7, 0.95)))
    leaves = shade_leaves(blob_cloud(blobs, R), tx, cy, tz, "azalea_leaves", "spruce_leaves", R,
                          core=0.45)
    for k in list(leaves):
        if k in wood:
            del leaves[k]
    under = {}
    for (dx, dy, dz) in leaves:
        if (dx, dy - 1, dz) not in leaves:
            if (dx, dz) not in under or dy < under[dx, dz]:
                under[dx, dz] = dy
    cap = 6
    for (dx, dz), dy in sorted(under.items(), key=lambda kv: R.random()):
        if cap == 0:
            break
        if R.random() < 0.15 and dy > 2:
            for k in range(1, R.randrange(2, 3) + 1):
                leaves[dx, dy - k, dz] = "spruce_leaves[persistent=true]"
            cap -= 1
    if R.random() < 0.5:
        y = R.randrange(1, max(2, fork))
        dx, dz = R.choice([(1, 0), (-1, 0), (0, 1), (0, -1)])
        wood[round(lx * y) + dx, y, round(lz * y) + dz] = "dark_oak_fence"
    return wood, leaves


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
        p = (round(math.cos(b) * d), trunk + R.randrange(1, 3), round(math.sin(b) * d))
        limb(wood, (0, trunk, 0), p, "pale_oak_log")
        tops.append(p)
    rx = max(1.8, min(3.4, H * 0.55))
    ry = rx * 0.7
    cy = trunk + 2 + ry * 0.4
    blobs = [(p[0], cy, p[2], rx * 0.75, ry) for p in tops] + [(0, cy + 0.5, 0, rx, ry)]
    leaves = shade_leaves(blob_cloud(blobs, R, 0.35), 0, cy, 0, "pale_oak_leaves", "spruce_leaves", R, core=0.35)
    for k in list(leaves):
        if k in wood:
            del leaves[k]
    return wood, leaves


def eucalyptus(seed, H):
    """Eucalyptus globulus: tall, slim, pale peeling trunk, a high sparse crown of drooping
    blue-grey tufts."""
    R = random.Random(seed)
    wood = {}
    a = R.uniform(0, 2 * math.pi)
    amt = R.uniform(0.0, 0.08)
    lx, lz = math.cos(a) * amt, math.sin(a) * amt
    for y in range(0, H):
        r = rnd(seed, y, 9)
        log = "birch_log" if r < 0.5 else ("stripped_birch_log" if r < 0.8 else "pale_oak_log")
        if y < 3:
            log = "pale_oak_log" if r < 0.6 else "birch_log"   # the rough stocking at the foot
        wood[round(lx * y), y, round(lz * y)] = log
    tx, tz = round(lx * H), round(lz * H)
    base = int(H * R.uniform(0.55, 0.7))
    blobs = []
    for k in range(R.randrange(3, 6)):
        y = R.uniform(base, H)
        b = R.uniform(0, 2 * math.pi)
        d = R.uniform(0.8, 2.2)
        px, pz = tx + math.cos(b) * d, tz + math.sin(b) * d
        limb(wood, (round(lx * y), int(y) - 1, round(lz * y)), (round(px), int(y), round(pz)), "birch_log")
        blobs.append((px, y, pz, R.uniform(1.2, 2.0), R.uniform(1.0, 1.6)))
    blobs.append((tx, H, tz, 1.3, 1.2))
    cloud = blob_cloud(blobs, R, 0.4)
    cloud = {k: e for k, e in cloud.items() if R.random() < 0.8}      # thin: light falls through
    leaves = shade_leaves(cloud, tx, (base + H) / 2, tz, "pale_oak_leaves", "spruce_leaves", R, core=0.2,
                          hi="azalea_leaves")
    # drooping tips
    for (dx, dy, dz) in list(leaves):
        if (dx, dy - 1, dz) not in leaves and R.random() < 0.12:
            leaves[dx, dy - 1, dz] = "pale_oak_leaves[persistent=true]"
    for k in list(leaves):
        if k in wood:
            del leaves[k]
    return wood, leaves


SHRUB_KINDS = [  # (dark, light): lentisk, cistus, broom and gorse, rosemary
    ("spruce_leaves", "azalea_leaves"),
    ("pale_oak_leaves", "pale_oak_leaves"),
    ("azalea_leaves", "flowering_azalea_leaves"),
    ("spruce_leaves", "spruce_leaves"),
]


def shrub(seed, size, wet=False):
    R = random.Random(seed)
    if wet:   # oleander along the water: green with pink flowers
        dark, light = "azalea_leaves", "cherry_leaves"
    else:
        dark, light = SHRUB_KINDS[R.randrange(len(SHRUB_KINDS))]
    r = R.uniform(0.9, 1.0 + size)
    ry = R.uniform(0.8, 1.4)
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
    """A dead cork oak or pine, grey and broken."""
    R = random.Random(seed)
    wood = {}
    H = max(4, int(height * R.uniform(0.5, 0.8)))
    for y in range(H):
        wood[0, y, 0] = "stripped_dark_oak_log" if y > H * 0.4 else "dark_oak_log"
    for _ in range(R.randrange(1, 4)):
        y = R.randrange(H // 2, H)
        dx, dz = R.choice([(1, 0), (-1, 0), (0, 1), (0, -1)])
        wood[dx, y, dz] = "dark_oak_fence"
        if R.random() < 0.5:
            wood[2 * dx, y + 1, 2 * dz] = "dark_oak_fence"
    return wood, {}


HEIGHTS = {"spine": (9, 15), "mpine": (13, 20), "cork": (6, 11), "olive": (4, 6), "euc": (15, 23),
           "dead": (7, 12)}
RADIUS = {"spine": 6, "mpine": 4, "cork": 6, "olive": 3, "euc": 3, "dead": 2, "shrub": 2, "oleander": 2}


def tree_for(x, z, kind, cap):
    seed = h32(x, z, 99)
    R = random.Random(seed)
    if kind in ("shrub", "oleander"):
        return shrub(seed, R.uniform(0.3, 1.3), wet=(kind == "oleander"))
    lo, hi = HEIGHTS[kind]
    H = max(2, round(R.randrange(lo, hi + 1) / S))
    if cap:
        H = max(4, min(H, cap))
    return {"spine": stone_pine, "mpine": maritime_pine, "cork": cork_oak, "olive": olive,
            "euc": eucalyptus, "dead": snag}[kind](seed, H)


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
    for gx in range((p.tx1 - reach) // EUC_ROW, (p.tx2 + reach) // EUC_ROW + 1):
        for gz in range((p.tz1 - reach) // EUC_ROW, (p.tz2 + reach) // EUC_ROW + 1):
            cands.append((gx * EUC_ROW + h32(gx, gz, 7) % 2, gz * EUC_ROW + h32(gx, gz, 8) % 2,
                          rnd(gx, gz, 9), rnd(gx, gz, 10), "euc"))
    for gx in range((p.tx1 - reach) // OLIVE_ROW, (p.tx2 + reach) // OLIVE_ROW + 1):
        for gz in range((p.tz1 - reach) // OLIVE_ROW, (p.tz2 + reach) // OLIVE_ROW + 1):
            cands.append((gx * OLIVE_ROW + 3, gz * OLIVE_ROW + 3, rnd(gx, gz, 11), rnd(gx, gz, 12), "row"))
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
        if src == "euc":
            if cov == "E" and keep < 0.86:
                kind = "euc" if pick > 0.02 else "dead"
        elif src == "row":
            if cov == "o" and keep < 0.9:
                kind = "olive" if pick < 0.8 else "cork"
            elif c in p.terr and cov == "s" and keep < 0.45:
                kind = "olive"      # the old terraces keep a few olives and carobs
        elif src == "map":
            kind = "cork" if pick < 0.45 else ("spine" if pick < 0.75 else "olive")
        else:
            if 2 <= wd <= 4 and cov not in ("P", "r") and keep < 0.5:
                kind = "oleander"
            elif cov == "N":
                if keep < 0.42:
                    kind = "mpine" if pick < 0.55 else ("spine" if pick < 0.93 else ("cork" if pick < 0.99 else "dead"))
                elif keep < 0.62:
                    kind = "shrub"
            elif cov == "C":
                if keep < 0.16:
                    kind = "cork" if pick < 0.85 else ("spine" if pick < 0.97 else "dead")
                elif keep < 0.3:
                    kind = "shrub"
            elif cov == "E":
                if keep < 0.06:
                    kind = "shrub"
            elif cov == "s":
                if keep < 0.045:
                    kind = "cork" if pick < 0.5 else ("spine" if pick < 0.8 else ("olive" if pick < 0.95 else "dead"))
                elif keep < 0.36:
                    kind = "shrub"
            elif cov == "m":
                if keep < 0.012 and p.race.get(c, 999) > VERGE:
                    kind = "spine" if pick < 0.6 else "cork"
                elif keep < 0.05:
                    kind = "shrub"
            elif cov == "a":
                if keep < 0.01:
                    kind = "cork" if pick < 0.6 else "olive"     # the lone tree left in a field
        if kind is None:
            continue
        rad = RADIUS[kind]
        if p.race.get(c, 999) < CORRIDOR + rad + 1:
            continue
        if c in p.bld or p.bdist.get(c, 99) < rad // 2 + 2:
            continue
        if c in p.road or c in p.water or c in p.drain or wd <= 1 or p.pdist.get(c, 9) <= 1:
            continue
        if cov in ("P", "B"):
            continue
        cap = None
        if p.bdist.get(c, 99) < 30 and kind not in ("shrub", "oleander"):
            near = [p.bh[b] for b in p.bh if abs(b[0] - x) <= 30 and abs(b[1] - z) <= 30]
            if near:
                cap = max(4, int(max(near) * SCALE_NEAR_BUILDING))
        taken.add(c)
        out.append((x, z, kind, cap))
    return out


def rock_sites(p: Plan):
    """Limestone outcrops on the scrub and crests: (x, z, seed)."""
    out = []
    for gx in range((p.tx1 - 4) // ROCK_GRID, (p.tx2 + 4) // ROCK_GRID + 1):
        for gz in range((p.tz1 - 4) // ROCK_GRID, (p.tz2 + 4) // ROCK_GRID + 1):
            x = gx * ROCK_GRID + h32(gx, gz, 31) % ROCK_GRID
            z = gz * ROCK_GRID + h32(gx, gz, 32) % ROCK_GRID
            c = (x, z)
            if c not in p.surf or not in_box(x, z):
                continue
            cov = p.cover.get(c)
            hf = (p.surf[c] - Y_LOW) / (Y_HIGH - Y_LOW)
            if cov not in ("s", "C", "N", "m") or rnd(gx, gz, 33) > 0.2 + 0.5 * hf:
                continue
            if p.race.get(c, 999) < CORRIDOR + 4 or c in p.road or p.bdist.get(c, 99) < 4 \
                    or p.wdist.get(c, 9) <= 2 or c in p.terr:
                continue
            out.append((x, z, h32(gx, gz, 34)))
    return out


def rock(seed):
    """A small limestone boulder three quarters buried: cells at offsets from the soil line,
    lighter on top."""
    R = random.Random(seed)
    rx, rz, ry = R.uniform(1.0, 2.4), R.uniform(1.0, 2.2), R.uniform(1.2, 2.2)
    cy = -ry * 0.55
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
            cells[dx, dy, dz] = "calcite" if r < 0.55 else ("diorite" if r < 0.85 else "smooth_stone")
        else:
            cells[dx, dy, dz] = "tuff" if r < 0.4 else ("andesite" if r < 0.75 else "stone")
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
            thick = max(SHELL, top - low + 2)
            if c in p.water:
                lvl, bed = p.water[c]
                dammed = any(not p.own(*n) and in_box(*n) and tile_of(*n) not in done and n in p.water
                             for n in ((x + 1, z), (x - 1, z), (x, z + 1), (x, z - 1)))
                deep = bed < lvl - 1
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
                ground[x, d, z] = "smooth_stone" if rnd(x, z, 42) < 0.8 else "gravel"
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
            ntop = nat[1] if nat else clear_from - 1
            if redo:
                ntop = max(ntop, s + REDO_CLEAR)
            for y in range(clear_from, max(ntop, s) + 1):
                ground.setdefault((x, y, z), "air")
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
    res = [put_and_check(g1, o1, f"{NAME}: ground tile {i},{j}")]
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
            if since_backup >= 30:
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
