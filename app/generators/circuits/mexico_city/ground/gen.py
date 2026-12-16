#!/usr/bin/env python3
"""Autódromo Hermanos Rodríguez, Mexico City, the ground: any 128 x 128 tile of the MEX plot, in synn0's way.

Run from app/ (in the offline window with BRIDGE_OFFLINE=1 and PYTHONPATH set to app/):
    python3 builds/mexico_city/ground/gen.py order            # the tiles, lap first
    python3 builds/mexico_city/ground/gen.py tile I J [--dry]  # one tile: grids, put, compare, done
    python3 builds/mexico_city/ground/gen.py loop [N]          # the next N tiles not done yet
    python3 builds/mexico_city/ground/gen.py plan I J [I2 J2]  # a top-down picture of the planned ground
    python3 builds/mexico_city/ground/gen.py levels            # a quick check of the landform

Purpose: the Ciudad Deportiva Magdalena Mixhuca, a public sports park laid out in the 1950s on
the dry bed of Lake Texcoco, 2,235 m up. Weekend football on dozens of pitches, runners under
the eucalyptus, families in the shade of the fresnos (Mexican ash) and jacarandas, car parks
that fill once a year when the Grand Prix comes; the city (Iztacalco, Venustiano Carranza)
pressed close round its fence.

Composition: the approach is the main straight. The one focal build is the Foro Sol bowl and
the paddock beside it (built by others); the ground stays quiet and brightens toward them:
mown lawn by the paddock, the park greener and darker toward its edges and woods, the city's
yards grey beyond. One height limit: no tree near the stands taller than the stands.

Landform: the old lake bed is flat. The terrain source is a surface model whose stands,
trees and roofs add +-15 m of noise, so the ground is taken as a low quantile per 16 m,
blurred over about 150 m (real heights, y = 175 + metres - 2217), with swells of a few
tenths of a block so no lawn is dead level. Within 200 m of the plot's edge it eases down
to the world's own ground (y 64 where never generated): a long grass ramp.

Water: the park's one mapped pond and a tiny one, each a block under its lowest bank, held
in by the ground; no rowing course (the Olympic course is at Cuemanco, Xochimilco).

Passes per tile (each put as soon as written):
  0. the deep ground: stone, deepslate and bedrock under the land never generated;
  1. ground: terrain, ponds, lawns, pitches, car parks, paths, woods floor, the edge ramp;
  2. trunks (fresnos, eucalyptus, jacarandas, cypresses, pirules, the odd dead tree);
  3. crowns, shrubs, grasses, the few flowers.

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

SLUG = "mexico_city"
NAME = "Autódromo Hermanos Rodríguez"
HERE = Path(f"builds/{SLUG}/ground")
CIR = Path(f"builds/{SLUG}")
TILES = HERE / "tiles"
F = json.load(open(CIR / "frame.json"))
FRAME = geo.Frame(F["lat0"], F["lon0"], F["scale"], F["x0"], F["z0"], F["y0"], F["base"])
BX1, BZ1, BX2, BZ2 = F["world_box"]
TILE = F["tile"]
BLEND = F["blend"]
SEA = F["sea_y"]
S = F["scale"]                       # metres a block
NAT_REF = 64                         # the world's own ground where it was never generated
RIVER_Y = NAT_REF                    # (the floor no ground goes under)
WATERS = {}                          # every water here is a pond at its own level
NI = (BX2 - BX1) // TILE + 1
NJ = (BZ2 - BZ1) // TILE + 1
M = 24                               # margin planned round a tile, so tiles agree at their seams
CORRIDOR = 25 / S                    # the track corridor (brief): 25 m either side of the lap
LAKE_CLEAR = 12 / S                  # water keeps this far from the lap's centre line
WATERSIDE = 40 / S
SHELL = 6                            # least thickness of the ground shell
TREE_GRID = max(3, round(5 / S))     # candidate sites every 5 m, jittered
STREET_TREES = 10 / S
ROW_TREES = 8 / S
SUN = (0.35, 0.75, 0.55)             # light from the south and above (x east, y up, z south)
DEEP_FLOOR = -64
Y_LOW, Y_HIGH = 186, 198
PADDOCK_W = 120 / S                  # the paddock south of the pit straight: mown lawn
PADDOCK_S = ((3990 / S, 99999), (0, 560 / S))   # along the lap from the start line (wraps)
PADDOCK_SIDE = 1                     # right of the lap (south, going east)
ROOT = Path(os.getcwd()).parent
BY = "synn0-mexico_city"
PARK_ID = 346399050                  # Ciudad Deportiva Magdalena Mixhuca
OFFLINE = os.environ.get("BRIDGE_OFFLINE") == "1"
QUANT_CELL = 16                      # the terrain's low quantile is taken per 16 m
BLUR_M = 48                          # box blur radius (m), three passes: about 150 m wide
BELT = (140 / S, 215 / S)            # the eucalyptus belt along the top of the edge ramp (m from the edge)


def edge_d(x, z):
    return min(x - BX1, BX2 - x, z - BZ1, BZ2 - z)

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


def ring_edges(pts):
    if pts and pts[0] != pts[-1]:
        pts = pts + [pts[0]]
    return [(a[0], a[1], b[0], b[1]) for a, b in zip(pts, pts[1:])]


def edges_of(points):
    return ring_edges([W(*p) for p in points])


def bbox_of(edges):
    xs = [e[0] for e in edges] + [e[2] for e in edges]
    zs = [e[1] for e in edges] + [e[3] for e in edges]
    return min(xs), min(zs), max(xs), max(zs)


def area_of(pts):
    return abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(pts, pts[1:] + pts[:1]))) / 2


def join_chains(lines):
    """Open ways joined end to end, either way round (multipolygon members, the coastline)."""
    chains = [list(c) for c in lines]
    merged = True
    while merged:
        merged = False
        for a in chains:
            for b in chains:
                if a is b:
                    continue
                if math.dist(a[-1], b[0]) < 0.5:
                    a.extend(b[1:])
                elif math.dist(a[-1], b[-1]) < 0.5:
                    a.extend(b[::-1][1:])
                elif math.dist(a[0], b[-1]) < 0.5:
                    a[:0] = b[:-1]
                elif math.dist(a[0], b[0]) < 0.5:
                    a[:0] = b[::-1][:-1]
                else:
                    continue
                chains.remove(b)
                merged = True
                break
            if merged:
                break
    return chains


# Land cover classes:
#   p car park   T a grass pitch or oval   A artificial turf / tennis   P a hard court
#   X a running track (tartan)   C clay   g golf   B a bunker   m lawn (park, grass)
#   F a garden   k woods   n sand, beach   r the city (yards, forecourts)   S a pool
#   w wetland
# decided per tile: v the paddock lawn by the pit straight
COVER = [  # (test, class); smaller polygons paint over larger ones
    (lambda t: t.get("amenity") == "parking", "p"),
    (lambda t: t.get("golf") == "bunker", "B"),
    (lambda t: t.get("leisure") == "swimming_pool", "S"),
    (lambda t: t.get("leisure") in ("track",) or t.get("surface") in ("tartan", "synthetic_rubber"), "X"),
    (lambda t: t.get("leisure") == "pitch" and t.get("surface") in ("asphalt", "paved", "concrete"), "P"),
    (lambda t: t.get("leisure") == "pitch" and t.get("surface") in ("clay", "fine_gravel", "sand"), "C"),
    (lambda t: t.get("leisure") == "pitch" and (t.get("surface") == "artificial_turf"
                                               or (t.get("sport") == "tennis" and t.get("surface") is None)), "A"),
    (lambda t: t.get("leisure") in ("pitch", "playground"), "T"),
    (lambda t: t.get("leisure") == "golf_course", "g"),
    (lambda t: t.get("landuse") == "forest" or t.get("natural") == "wood", "k"),
    (lambda t: t.get("natural") == "wetland", "w"),
    (lambda t: t.get("natural") in ("beach", "sand"), "n"),
    (lambda t: t.get("leisure") == "garden", "F"),
    (lambda t: t.get("landuse") in ("meadow", "grass", "village_green", "recreation_ground", "cemetery")
     or t.get("leisure") in ("park", "common", "dog_park") or t.get("natural") == "grassland", "m"),
    (lambda t: t.get("landuse") in ("residential", "industrial", "commercial", "retail", "railway")
     or t.get("amenity") in ("school", "university", "fuel", "kindergarten", "hospital", "childcare"), "r"),
]
GREEN = {"m", "F", "k", "g", "T", "v", "w", "e"}
FLAT = {"T", "A", "P", "X", "C"}      # pitches and courts: laid level
PAVED = {"motorway": 14, "trunk": 16, "primary": 13, "secondary": 11, "tertiary": 9, "unclassified": 7,
         "residential": 8, "living_street": 6, "service": 5, "primary_link": 7, "secondary_link": 6,
         "tertiary_link": 6, "trunk_link": 7, "motorway_link": 7}
TRACKS = {"track": 3, "path": 2, "footway": 2, "cycleway": 3, "bridleway": 2, "steps": 2, "pedestrian": 4}
UNPAVED = ("gravel", "fine_gravel", "dirt", "ground", "unpaved", "compacted", "grass", "sand", "earth")
CITY_ROADS = ("trunk", "primary", "secondary", "tertiary", "residential", "unclassified")


def load_map() -> dict:
    cache = HERE / "map.pkl"
    if cache.exists():
        return pickle.loads(cache.read_bytes())
    osm = json.load(open(f"out/geo/{SLUG}.osm.json"))["features"]
    polys, buildings, roads, waters, trees, rows, coast = [], [], [], [], [], [], []
    park = None
    for f in osm:
        t, pts = f["tags"], f.get("points") or []
        if "building" in t or "building:part" in t:
            if len(pts) > 3 and t.get("building") not in ("roof",) and "building:part" not in t:
                e = edges_of(pts)
                bottom, top = geo.height(t)
                buildings.append({"id": f["id"], "edges": e, "bbox": bbox_of(e), "h": top / S})
            continue
        if t.get("natural") == "tree" and f["kind"] == "node" and pts:
            x, z = W(*pts[0])
            trees.append((x, z, t.get("genus") or t.get("leaf_type") or t.get("species") or ""))
            continue
        if t.get("natural") == "tree_row" and len(pts) > 1:
            rows.append([W(*q) for q in pts])
            continue
        if t.get("natural") == "coastline" and len(pts) > 1:
            coast.append([W(*q) for q in pts])
            continue
        if t.get("natural") == "water" and (f.get("rings") or len(pts) > 3) and t.get("tunnel") in (None, "no"):
            if f.get("rings"):
                roles = f.get("roles") or ["outer"] * len(f["rings"])
                outer = join_chains([[W(*q) for q in r] for r, ro in zip(f["rings"], roles) if ro != "inner"])
                inner = join_chains([[W(*q) for q in r] for r, ro in zip(f["rings"], roles) if ro == "inner"])
            else:
                outer, inner = [[W(*q) for q in pts]], []
            e = []
            for ring in outer + inner:
                if len(ring) > 3:
                    e += ring_edges(ring)
            if e:
                kind, level = WATERS.get(f["id"], ("pond", None))
                if t.get("water") in ("reflecting_pool", "fountain") or t.get("intermittent") == "yes":
                    kind = "pool" if kind == "pond" else kind
                waters.append({"edges": e, "bbox": bbox_of(e), "id": f["id"], "kind": kind, "level": level,
                               "outer": max(outer, key=len), "islands": [r for r in inner if len(r) > 3]})
            continue
        if t.get("railway") == "tram" and t.get("bridge") in (None, "no") and len(pts) > 1:
            roads.append({"kind": "b", "w": 3.4 / S, "pts": [W(*q) for q in pts], "hw": "tram"})
            continue
        if t.get("highway") in PAVED or t.get("highway") in TRACKS:
            if t.get("bridge") in (None, "no") and t.get("tunnel") in (None, "no") and t.get("area") != "yes" \
                    and t.get("covered") in (None, "no") and len(pts) > 1 and t.get("layer", "0") in ("0", ""):
                hw = t["highway"]
                width = geo.metres(t.get("width"))
                if hw in PAVED:
                    width = min(18.0, max(4.0, width or PAVED[hw]))
                    if hw == "service" and t.get("service") in ("parking_aisle", "driveway"):
                        width = 4.0
                    kind = "t" if t.get("surface") in UNPAVED else "R"
                else:
                    width = min(4.0, width or TRACKS[hw])
                    kind = "t" if t.get("surface") in UNPAVED or hw in ("track", "path") else "q"
                roads.append({"kind": kind, "w": width / S, "pts": [W(*q) for q in pts], "hw": hw})
            continue
        rings = []
        if f["kind"] == "relation" and f.get("rings"):
            roles = f.get("roles") or ["outer"] * len(f["rings"])
            rings = [r for r in join_chains([[W(*q) for q in r] for r, ro in zip(f["rings"], roles) if ro != "inner"])
                     if len(r) > 3]
            rings += [r for r in join_chains([[W(*q) for q in r] for r, ro in zip(f["rings"], roles) if ro == "inner"])
                      if len(r) > 3]
        elif len(pts) > 3:
            rings = [[W(*q) for q in pts]]
        if not rings:
            continue
        if f["id"] == PARK_ID:
            e = ring_edges(rings[0])
            park = {"edges": e, "bbox": bbox_of(e)}
        for test, cls in COVER:
            if test(t):
                e = []
                for ring in rings:
                    e += ring_edges(ring)
                polys.append({"cls": cls, "edges": e, "bbox": bbox_of(e), "area": area_of(rings[0]), "id": f["id"],
                              "cricket": "cricket" in (t.get("sport") or "")})
                break
    polys.sort(key=lambda p: -p["area"])
    sea = None
    # the lap, from the start of the main straight
    lap = [W(*q) for q in json.load(open(f"out/geo/{SLUG}.lap_points.json"))]
    race = [(a[0], a[1], b[0], b[1]) for a, b in zip(lap, lap[1:] + lap[:1])]
    # the paddock: south of the pit straight (right of the lap going east), from the last
    # bend before the line round to the end of the pit lane, as one strip across the start
    s, segs = 0.0, []
    for a, b in zip(lap, lap[1:] + lap[:1]):
        segs.append((s, a, b))
        s += math.dist(a, b)
    first = [g for g in segs if g[0] >= PADDOCK_S[0][0]] + [g for g in segs if g[0] <= PADDOCK_S[1][1]]
    side, inner = [], []
    for s0, a, b in first:
        L = math.dist(a, b)
        if L > 0:
            nx, nz = -(b[1] - a[1]) / L * PADDOCK_SIDE, (b[0] - a[0]) / L * PADDOCK_SIDE
            for q in (a, b):
                side.append(q)
                inner.append((q[0] + nx * PADDOCK_W, q[1] + nz * PADDOCK_W))
    paddock = ring_edges(side + inner[::-1]) if side else []
    # room round each mapped tree (a fig needs space)
    buck = {}
    for k, (x, z, _) in enumerate(trees):
        buck.setdefault((int(x // 16), int(z // 16)), []).append(k)
    room = []
    for k, (x, z, _) in enumerate(trees):
        d = 99.0
        for a in (-1, 0, 1):
            for b in (-1, 0, 1):
                for o in buck.get((int(x // 16) + a, int(z // 16) + b), []):
                    if o != k:
                        d = min(d, math.dist((x, z), trees[o][:2]))
        room.append(d)
    data = {"polys": polys, "buildings": buildings, "roads": roads, "waters": waters, "trees": trees,
            "room": room, "rows": rows, "sea": sea, "park": park, "race": race, "lap": lap,
            "paddock": paddock, "tree_buckets": buck}
    cache.write_bytes(pickle.dumps(data))
    return data


MAP = load_map()
TERRAIN = json.load(open(f"out/geo/{SLUG}.terrain.json"))
_lap = MAP["lap"]
_pad = [(e[0], e[1]) for e in MAP["paddock"]] or [_lap[0]]
FOCAL = (sum(q[0] for q in _pad) / len(_pad), sum(q[1] for q in _pad) / len(_pad))
_CB = 64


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


def pip(edges, x, z):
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


def in_box(x, z):
    return BX1 <= x <= BX2 and BZ1 <= z <= BZ2


def tile_of(x, z):
    return (x - BX1) // TILE, (z - BZ1) // TILE


def tile_box(i, j):
    x0, z0 = BX1 + TILE * i, BZ1 + TILE * j
    return x0, z0, x0 + TILE - 1, z0 + TILE - 1


def edge_weight(x: int, z: int) -> float:
    """1 inside, easing to 0 at the plot's edge over the edge band."""
    d = min(x - BX1, BX2 - x, z - BZ1, BZ2 - z)
    return smoothstep(d / BLEND)


# -- the landform: global fields, computed once ----------------------------------------

RES = 4                     # the fields' raster, blocks a cell
PADR = 64                   # the fields reach this far past the box
FX0, FZ0 = BX1 - PADR, BZ1 - PADR
FNU, FNV = (BX2 - BX1 + 2 * PADR) // RES + 2, (BZ2 - BZ1 + 2 * PADR) // RES + 2


def raw_m(x: float, z: float) -> float:
    lon = FRAME.lon0 + (x + 0.5 - FRAME.x0) * FRAME.scale / FRAME.east
    lat = FRAME.lat0 + (FRAME.z0 - (z + 0.5)) * FRAME.scale / geo.M_PER_DEG
    return geo.ground_at(TERRAIN, lat, lon)


def _chamfer(mask):
    """Approximate Euclidean distance (raster cells) from the cells set in mask."""
    INF = 1e9
    nu, nv = FNU, FNV
    d = [0.0 if m else INF for m in mask]
    a, b = 1.0, 1.4142
    for v in range(nv):
        for u in range(nu):
            k = v * nu + u
            if d[k] == 0:
                continue
            best = d[k]
            if u > 0:
                best = min(best, d[k - 1] + a)
            if v > 0:
                best = min(best, d[k - nu] + a)
                if u > 0:
                    best = min(best, d[k - nu - 1] + b)
                if u < nu - 1:
                    best = min(best, d[k - nu + 1] + b)
            d[k] = best
    for v in range(nv - 1, -1, -1):
        for u in range(nu - 1, -1, -1):
            k = v * nu + u
            best = d[k]
            if u < nu - 1:
                best = min(best, d[k + 1] + a)
            if v < nv - 1:
                best = min(best, d[k + nu] + a)
                if u < nu - 1:
                    best = min(best, d[k + nu + 1] + b)
                if u > 0:
                    best = min(best, d[k + nu - 1] + b)
            d[k] = best
    return d


def _raster(edges):
    """Mask of raster cells whose centres are inside the polygon."""
    e = [((ax - FX0) / RES, (az - FZ0) / RES, (bx - FX0) / RES, (bz - FZ0) / RES) for ax, az, bx, bz in edges]
    mask = [False] * (FNU * FNV)
    for u, v in scan_fill(e, 0, 0, FNU - 1, FNV - 1):
        mask[v * FNU + u] = True
    return mask


def _box_blur(arr, r):
    """One pass of a box blur of radius r cells over the raster (separable, edges clamped)."""
    nu, nv = FNU, FNV
    out = [0.0] * (nu * nv)
    for v in range(nv):
        row = arr[v * nu:(v + 1) * nu]
        acc = sum(row[0] for _ in range(r + 1)) + sum(row[min(nu - 1, u)] for u in range(1, r + 1))
        for u in range(nu):
            out[v * nu + u] = acc / (2 * r + 1)
            acc += row[min(nu - 1, u + r + 1)] - row[max(0, u - r)]
    res = [0.0] * (nu * nv)
    for u in range(nu):
        col = [out[v * nu + u] for v in range(nv)]
        acc = sum(col[0] for _ in range(r + 1)) + sum(col[min(nv - 1, v)] for v in range(1, r + 1))
        for v in range(nv):
            res[v * nu + u] = acc / (2 * r + 1)
            acc += col[min(nv - 1, v + r + 1)] - col[max(0, v - r)]
    return res


def load_fields() -> dict:
    """Kept once: the distance (raster cells) to any water polygon, for the banks and the
    trees' lean; and the lake bed, the terrain's low quantile per QUANT_CELL metres (the
    surface model's stands, roofs and crowns stand above it) blurred over about 150 m."""
    cache = HERE / "fields.pkl"
    if cache.exists():
        return pickle.loads(cache.read_bytes())
    mask = [False] * (FNU * FNV)
    for w in MAP["waters"]:
        if w["kind"] in ("pool",):
            continue
        for k, v in enumerate(_raster(w["edges"])):
            if v:
                mask[k] = True
    raw = [raw_m(FX0 + u * RES + RES / 2, FZ0 + v * RES + RES / 2) for v in range(FNV) for u in range(FNU)]
    q = max(1, round(QUANT_CELL / S / RES))
    low = [0.0] * (FNU * FNV)
    for v0 in range(0, FNV, q):
        for u0 in range(0, FNU, q):
            vals = sorted(raw[v * FNU + u] for v in range(v0, min(FNV, v0 + q)) for u in range(u0, min(FNU, u0 + q)))
            lv = vals[len(vals) // 5]                    # the 20th percentile
            for v in range(v0, min(FNV, v0 + q)):
                for u in range(u0, min(FNU, u0 + q)):
                    low[v * FNU + u] = lv
    r = max(1, round(BLUR_M / S / RES))
    for _ in range(3):
        low = _box_blur(low, r)
    data = {"wat_d": _chamfer(mask), "bed": low}
    cache.write_bytes(pickle.dumps(data))
    return data


FIELDS = load_fields()


def _field(arr, x, z):
    fu, fv = (x - FX0) / RES - 0.5, (z - FZ0) / RES - 0.5
    u, v = min(max(0, math.floor(fu)), FNU - 2), min(max(0, math.floor(fv)), FNV - 2)
    tu, tv = min(1, max(0, fu - u)), min(1, max(0, fv - v))
    k = v * FNU + u
    return ((arr[k] * (1 - tu) + arr[k + 1] * tu) * (1 - tv) + (arr[k + FNU] * (1 - tu) + arr[k + FNU + 1] * tu) * tv) \
        * RES * S


def lake_dist_m(x, z):
    """Metres to the nearest water (river, Seaway, basin, lakes, ponds)."""
    return _field(FIELDS["wat_d"], x + 0.5, z + 0.5)


def real_y(x: float, z: float) -> float:
    """The landform: the lake bed at its real height (smoothed, see load_fields) with gentle
    swells of a few tenths of a block, softer by the water."""
    fu, fv = (x + 0.5 - FX0) / RES - 0.5, (z + 0.5 - FZ0) / RES - 0.5
    u, v = min(max(0, math.floor(fu)), FNU - 2), min(max(0, math.floor(fv)), FNV - 2)
    tu, tv = min(1, max(0, fu - u)), min(1, max(0, fv - v))
    a, k = FIELDS["bed"], v * FNU + u
    m = (a[k] * (1 - tu) + a[k + 1] * tu) * (1 - tv) + (a[k + FNU] * (1 - tu) + a[k + FNU + 1] * tu) * tv
    y = FRAME.y0 + (m - FRAME.base) / FRAME.vscale
    wd = lake_dist_m(x, z)
    amp = 0.35 + 0.35 * smoothstep((wd * S - 20) / 120)
    y += amp * fbm(x, z, 70 / S, 11) + 0.15 * vnoise(x, z, 19 / S, 12)
    return y


_T = {}
TERRACE_M = 60


def _terraces():
    out = []
    for w in MAP["waters"]:
        ring = w["outer"]
        cx, cz = sum(q[0] for q in ring) / len(ring), sum(q[1] for q in ring) / len(ring)
        out.append((cx, cz, NAT_REF + (real_y(cx, cz) - NAT_REF) * edge_weight(cx, cz) + 1))
    return out


TERRACES = _terraces() or [(0, 0, 0)]


def target(x: int, z: int) -> float:
    """The ground's height before roads and pads: real, eased to the world's own ground
    within BLEND of the area's edge (land never generated: y 64)."""
    if (x, z) in _T:
        return _T[x, z]
    r = real_y(x, z)
    w = edge_weight(x, z)
    if w < 1:
        r = NAT_REF + (r - NAT_REF) * w
        wd = lake_dist_m(x, z)
        if wd < TERRACE_M:                   # a pond on the ramp sits in its own level terrace
            lp = min(TERRACES, key=lambda t: math.dist((x, z), t[:2]))[2]
            r += (lp - r) * smoothstep(1 - wd / TERRACE_M)
    _T[x, z] = r
    return r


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


# -- one tile: the plan ------------------------------------------------------------------

N4 = ((1, 0), (-1, 0), (0, 1), (0, -1))
_PLV: dict = {}


def flat_level(poly) -> int:
    """A pitch or court is level: the mean ground over its whole outline."""
    if poly["id"] not in _PLV:
        bx1, bz1, bx2, bz2 = poly["bbox"]
        cells = scan_fill(poly["edges"], math.floor(bx1), math.floor(bz1), math.ceil(bx2), math.ceil(bz2))
        cells = cells[::max(1, len(cells) // 400)]
        _PLV[poly["id"]] = math.floor(sum(target(*c) for c in cells) / len(cells) + 0.5) if cells else 66
    return _PLV[poly["id"]]


_PONDLV: dict = {}


def pond_level(w) -> int:
    if w["id"] not in _PONDLV:
        bx1, bz1, bx2, bz2 = w["bbox"]
        ring = [c for c in scan_fill(w["edges"], math.floor(bx1) - 2, math.floor(bz1) - 2, math.ceil(bx2) + 2,
                                     math.ceil(bz2) + 2)]
        vals = [target(*c) for c in ring[::max(1, len(ring) // 200)]] or [66]
        _PONDLV[w["id"]] = max(SEA + 1, math.floor(min(vals)) - 1)
    return _PONDLV[w["id"]]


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
        cover, self.flat, self.wicket = {}, {}, set()
        for p in MAP["polys"]:
            if hits(p["bbox"]):
                got = scan_fill(p["edges"], x1, z1, x2, z2)
                for c in got:
                    cover[c] = p["cls"]
                    if p["cls"] in FLAT:
                        self.flat[c] = flat_level(p)
                    else:
                        self.flat.pop(c, None)
                if p["cricket"] and p["cls"] == "T" and p["area"] > 4000 / (S * S):
                    bx1, bz1, bx2, bz2 = p["bbox"]   # the wicket: a pale strip, north-south, mid oval
                    cx, cz = math.floor((bx1 + bx2) / 2), math.floor((bz1 + bz2) / 2)
                    for dz in range(-round(10 / S), round(10 / S) + 1):
                        for dx in (-1, 0, 1):
                            self.wicket.add((cx + dx, cz + dz))
        pk = MAP["park"]
        self.park = set(scan_fill(pk["edges"], x1, z1, x2, z2)) if pk and hits(pk["bbox"]) else set()
        self.paddock = set(scan_fill(MAP["paddock"], x1, z1, x2, z2)) if MAP["paddock"] else set()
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
            pad = max(RIVER_Y + 1, math.floor(min(target(x, z) for x, z in full[::max(1, len(full) // 60)]) + 0.5))
            for c in full:
                if x1 <= c[0] <= x2 and z1 <= c[1] <= z2:
                    if c not in self.bld or pad < self.bld[c]:
                        self.bld[c] = pad
                    self.bh[c] = max(self.bh.get(c, 0), b["h"])
        # the track corridor: distance to the lap
        self.race = {}
        reach = int(CORRIDOR + 30)
        segs = [s for s in MAP["race"] if not (max(s[0], s[2]) < x1 - reach or min(s[0], s[2]) > x2 + reach
                                               or max(s[1], s[3]) < z1 - reach or min(s[1], s[3]) > z2 + reach)]
        for ax, az, bx, bz in segs:
            for x in range(max(x1, math.floor(min(ax, bx)) - reach), min(x2, math.ceil(max(ax, bx)) + reach) + 1):
                for z in range(max(z1, math.floor(min(az, bz)) - reach), min(z2, math.ceil(max(az, bz)) + reach) + 1):
                    d = seg_dist(x + 0.5, z + 0.5, ax, az, bx, bz)
                    if d < self.race.get((x, z), 999):
                        self.race[x, z] = d
        # water: every body at its own level; smaller bodies paint over larger ones
        wat, pool = {}, set()
        bodies = [w for w in MAP["waters"] if hits(w["bbox"], 2)]
        bodies.sort(key=lambda w: -(w["bbox"][2] - w["bbox"][0]) * (w["bbox"][3] - w["bbox"][1]))
        for w in bodies:
            got = scan_fill(w["edges"], x1, z1, x2, z2)
            if w["kind"] == "pool":
                pool.update(got)
                continue
            lv = w["level"] if w["level"] is not None else pond_level(w)
            for c in got:
                wat[c] = (lv, w["kind"])
        for c in cells:
            if cover.get(c) == "S":
                pool.add(c)
        ok = lambda c: c not in self.bld and self.race.get(c, 999) >= LAKE_CLEAR and in_box(*c)  # noqa: E731
        wat = {c: v for c, v in wat.items() if ok(c)}
        # where water meets the plot's edge a bar holds it in (the world beyond is unknown)
        self.bar = {c: v[0] + 1 for c, v in wat.items() if min(c[0] - BX1, BX2 - c[0], c[1] - BZ1, BZ2 - c[1]) < 1}
        for c in self.bar:
            del wat[c]
        pool = {c for c in pool if ok(c) and c not in wat}
        self.bdist = bfs_dist(self.reg, list(self.bld), 30)
        # where the map says nothing: the park's lawns, the city's yards
        for c in cells:
            if c in self.paddock and cover.get(c) not in FLAT and self.race.get(c, 999) >= 4:
                cover[c] = "v"
            elif c not in cover:
                cover[c] = "m" if c in self.park else "r"
            if BELT[0] <= edge_d(*c) <= BELT[1] and cover[c] in ("r", "m", "g") \
                    and vnoise(c[0], c[1], 40, 404) * 25 + edge_d(*c) < BELT[1]:
                cover[c] = "k"                   # the belt's floor: litter and shade
            elif edge_weight(*c) < 0.93 and cover[c] in ("r", "m", "g"):
                cover[c] = "e"                   # the edge ramp down to the world: rough grass
        self.cover = cover
        # roads, paths and the light rail's ballast
        h = {c: target(*c) for c in cells}
        fixed = dict(self.bld)
        for c, lv in self.flat.items():
            if c not in fixed and c in h:
                fixed[c] = lv
        self.road = {}
        for r in MAP["roads"]:
            pts = r["pts"]
            xs = [q[0] for q in pts]
            zs = [q[1] for q in pts]
            if max(xs) < x1 - 10 or min(xs) > x2 + 10 or max(zs) < z1 - 10 or min(zs) > z2 + 10:
                continue
            for c, d in stamp_line(pts, r["w"] / 2, x1, z1, x2, z2).items():
                if c in self.bld or self.race.get(c, 999) < CORRIDOR:
                    continue
                kind = r["kind"]
                old = self.road.get(c)
                if old is None or "Rqtb".index(kind) < "Rqtb".index(old[1]):
                    self.road[c] = (max(RIVER_Y + 1, math.floor(target(*c) + 0.5)), kind)
        for c in list(self.road):
            if (c in wat or c in pool) and self.road[c][1] != "R":
                del self.road[c]             # walks along the shore stay on the bank
            elif c in wat or c in pool:
                wat.pop(c, None)             # a road crosses on a causeway
                pool.discard(c)
        # the dykes: every water holds a crest a block over it for two blocks, falling a block
        # every two; where that rises over lower water (the Seaway beside the river), the dyke
        # takes the ground
        levels = sorted({v[0] for v in wat.values()})
        hold, hold_lv = {}, {}
        for L in levels:
            src = [c for c, v in wat.items() if v[0] == L]
            for c, d in bfs_dist(self.reg, src, 4).items():
                if d == 0:
                    continue
                v = L + 1 - max(0, d - 2) * 0.5
                if v > hold.get(c, -999):
                    hold[c], hold_lv[c] = v, L
        for c in list(wat):
            if hold.get(c, -999) > wat[c][0] + 0.5 and hold_lv[c] > wat[c][0]:
                del wat[c]
        for c, (cy, kind) in self.road.items():
            if c not in fixed:
                fixed[c] = max(cy, math.ceil(hold.get(c, -999)))
        self.hold = hold
        self.wl = bfs_dist(self.reg, list(wat), int(WATERSIDE) + 1)   # 0 in the water
        self.wd = self.wl
        # the nearest water's level and kind, the higher level winning a tie
        self.near = {}
        front = sorted(wat, key=lambda c: -wat[c][0])
        for c in front:
            self.near[c] = wat[c]
        for _ in range(8):
            nxt = []
            for c in front:
                for a, b in N4:
                    n = (c[0] + a, c[1] + b)
                    if n not in self.near and x1 <= n[0] <= x2 and z1 <= n[1] <= z2:
                        self.near[n] = self.near[c]
                        nxt.append(n)
            front = nxt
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
        # the banks, never the same profile twice in a row: the basin in straight concrete,
        # the Seaway's dyke in rip-rap; the river by noise along the shore between rip-rap,
        # grass bank and reed shelf; the lakes between reed shelf, grass bank and stone edge;
        # beaches where the map has sand. Rock by the roads, paths and buildings and the track.
        self.shore = {}
        for c in cells:
            wl = self.wl.get(c, 99)
            if wl == 0 or wl > 6 or c not in self.near:
                continue
            L, kind = self.near[c]
            cov = cover.get(c)
            n = vnoise(c[0], c[1], 55 / S, 31)
            if cov == "n":
                self.shore[c] = "beach"
            elif self.bdist.get(c, 99) < 12 or self.rdist.get(c, 99) <= 2 or cov in ("p", "r") \
                    or self.race.get(c, 999) < CORRIDOR + 8:
                self.shore[c] = "rock"
            else:
                self.shore[c] = "reed" if n > -0.15 else ("rock" if n < -0.55 else "bank")
        surf = {}
        for c, v in h.items():
            if c in fixed:
                surf[c] = fixed[c]
                continue
            y = math.floor(v + 0.5)
            if cover.get(c) == "B":
                y -= 1                                   # bunkers dug in
            if c in lo:
                y = min(max(y, lo[c]), hi[c]) if lo[c] <= hi[c] else lo[c]
            else:
                sh = self.shore.get(c)
                L = self.near[c][0] if c in self.near else RIVER_Y
                wl = self.wl.get(c, 99)
                if sh == "reed":                         # the reed shelf at the water, then the bank
                    nn = vnoise(c[0], c[1], 13 / S, 32)
                    sw = 1 + (nn > -0.1) + (nn > 0.4)
                    if wl <= sw:
                        y = L
                    elif wl <= sw + 2:
                        y = min(y, L + wl - sw)
                elif sh == "bank":                       # grass straight to a low earth face
                    y = max(L + 1, min(y, L + 1 + wl // 3))
                elif sh == "beach":
                    y = max(L, min(y, L + wl // 4))
                elif sh == "wall" and wl <= 2:           # the basin's concrete coping
                    y = L + 1
            hv = hold.get(c)
            if hv is not None and not (self.shore.get(c) == "reed" and y == (self.near.get(c) or (0,))[0]):
                y = max(y, math.ceil(hv - 0.01))
            surf[c] = y
        for c, v in self.bar.items():
            surf[c] = v
        self.surf = surf
        # the water, its beds darkening with depth
        self.water, self.wkind = {}, {}
        idist = bfs_dist(self.reg, [c for c in wat if any((c[0] + a, c[1] + b) not in wat for a, b in N4)], 60)
        for c, (L, kind) in wat.items():
            q = idist.get(c, 60)
            wob = 0.6 * vnoise(c[0], c[1], 6, 41)
            if kind == "lake":
                bed = min(L - 1 - min(2, q // 4), math.floor(L - 1 + wob))
            else:                                        # the ponds: shelving to 2 m
                bed = min(L - 1 - min(1, q // 3), math.floor(L - 1 + wob))
            self.water[c] = (L, bed)
            self.wkind[c] = kind
        for c in pool:
            lv = surf.get(c, 66)
            self.water[c] = (lv, lv - 2)
            self.wkind[c] = "pool"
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
        # the edging: land touching the water on a rock or wall shore; the pools' white rim
        self.quay, self.rim = {}, set()
        for c in cells:
            if c in self.water or c not in surf:
                continue
            kinds = {self.wkind.get((c[0] + a, c[1] + b)) for a, b in N4} - {None}
            if kinds - {"pool"}:
                sh = self.shore.get(c)
                if sh == "wall" or "basin" in kinds:
                    self.quay[c] = "wall"
                elif sh == "rock" or c in lo or c in fixed:
                    self.quay[c] = "rock"
            if "pool" in kinds:
                self.rim.add(c)
        # rip-rap runs a few blocks up from the water's edge on rock shores
        for c in cells:
            if c not in self.quay and c not in self.water and self.shore.get(c) == "rock" and self.wl.get(c, 99) <= 3 \
                    and c not in self.road and c not in self.bld and vnoise(c[0], c[1], 7, 83) > -0.3 + 0.25 * self.wl[c]:
                self.quay[c] = "rock"
        self.gedge = bfs_dist(self.reg, [c for c in cells if self.cover.get(c) not in GREEN], 3)
        self.pdist = bfs_dist(self.reg, [c for c in self.road] + [c for c in cells if self.cover.get(c) == "p"]
                              + list(self.quay), 2)
        self.wd2 = bfs_dist(self.reg, [c for c in self.water if self.wkind.get(c) != "pool"], 3)
        # the hill's slope, for its rock faces
        self.slope = {}
        for c in cells:
            if c not in self.water:
                nb = [surf[n] for n in ((c[0] + a, c[1] + b) for a, b in N4) if n in surf]
                self.slope[c] = max(abs(surf[c] - v) for v in nb) if nb else 0
        self.shade = {}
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

    # -- value: dark and damp at the water, brightening up the slopes and toward the paddock --

    def focal(self, x, z):
        return max(0.0, 1 - math.dist((x, z), FOCAL) * S / 650)

    def value(self, x, z):
        """0 dark .. 1 bright: height, nearness to the focal build, away from the water."""
        y = self.surf[x, z]
        hf = min(1.0, max(0.0, (y - Y_LOW) / (Y_HIGH - Y_LOW)))
        wet = max(0.0, 1 - self.wd.get((x, z), 99) / (WATERSIDE))
        return 0.35 * hf + 0.4 * self.focal(x, z) - 0.3 * wet + 0.25 * fbm(x, z, 31 / S, 3)

    # -- what the surface is made of ----------------------------------------------------

    def lawn(self, x, z, stripes=False):
        """Park lawn: grass with darker moss drifts where the value is low (by the water, in
        the hollows), thinning to clean bright grass toward the paddock; coarse earth and
        bark litter under the big trees; mown bands on the ovals and the paddock."""
        n = rnd(x, z, 33)
        v = self.value(x, z)
        sh = self.shade.get((x, z), 0.0)
        if sh > 0.35 and vnoise(x, z, 4, 36) + sh > 0.75:
            return ("coarse_dirt", "rooted_dirt", "podzol")[h32(x, z, 37) % 3] if n < 0.7 else "grass_block"
        if stripes:
            band = math.floor((x - z * 0.3) / (6 / S)) % 2 == 0
            return "moss_block" if band and v < 0.55 else "grass_block"
        if fbm(x, z, 11 / S, 4) - v > 0.35 and n < 0.7:
            return "moss_block"
        if fbm(x, z, 19 / S, 5) > 0.55 and n < 0.15:
            return "coarse_dirt"                         # a worn, dry patch now and then
        return "grass_block"

    def paving(self, x, z):
        n = rnd(x, z, 34)
        v = vnoise(x, z, 7 / S, 35)
        if v > 0.45:
            return "stone_bricks" if n < 0.7 else "polished_andesite"
        return "smooth_stone" if n < 0.9 else "andesite"

    def rock(self, x, y, z):
        """synn0's cliff palette where the edge ramp is steep: cobbled deepslate and tuff in
        the shadowed foot, andesite and stone up the face, diorite catching the light on top;
        blotches from a low-frequency field, never single specks."""
        f = (y - 64) / 130 + 0.2 * vnoise(x, z + y * 3, 11, 85)
        bl = vnoise(x + y, z - y, 7, 86)
        if bl > 0.55:
            return "tuff" if f < 0.5 else "mossy_cobblestone"
        if f < 0.2:
            return "cobbled_deepslate" if rnd(x, y, z, 87) < 0.5 else "tuff"
        if f < 0.5:
            return "andesite" if rnd(x // 2, y, z // 2, 87) < 0.6 else "tuff"
        if f < 0.8:
            return "stone" if rnd(x // 2, y, z // 2, 87) < 0.65 else "andesite"
        return "diorite" if rnd(x // 2, y, z // 2, 87) < 0.4 else "stone"

    def riprap(self, x, y, z, low=False):
        """The rip-rap of the islands' shores: grey limestone blocks, darker and mossy at the
        waterline."""
        if low:
            return ("mossy_cobblestone", "mossy_cobblestone", "andesite", "tuff", "cobblestone")[h32(x, y, z, 82) % 5]
        return ("andesite", "andesite", "stone", "cobblestone", "tuff", "diorite", "polished_andesite",
                "stone")[h32(x // 2, y, z // 2, 38) % 8]

    def surface_block(self, x, z):
        c = (x, z)
        n = rnd(x, z, 31)
        y = self.surf[c]
        if c in self.bar:
            return "gravel" if n < 0.5 else "andesite"
        if c in self.rim:
            return "smooth_quartz"
        q = self.quay.get(c)
        if q == "wall":             # the basin's concrete coping
            return "smooth_stone" if n < 0.85 else "light_gray_concrete"
        if q == "rock":
            return self.riprap(x, y, z, low=self.wl.get(c, 99) <= 1 and n < 0.3)
        if c in self.road:
            kind = self.road[c][1]
            if kind == "R":
                return "gray_concrete" if n < 0.97 else "cyan_terracotta"
            if kind == "q":
                return self.paving(x, z)
            if kind == "b":
                return "gravel" if n < 0.6 else ("andesite" if n < 0.85 else "tuff")
            v = vnoise(x, z, 5, 39)                     # the gravel paths: packed, warm
            return "dirt_path" if v < 0.2 else ("gravel" if n < 0.5 else "coarse_dirt")
        if c in self.bld:
            return "smooth_stone"
        cov = self.cover.get(c, "m")
        sl = self.slope.get(c, 0)
        if sl >= 3 or (sl >= 2 and vnoise(x, z, 8, 88) > 0.1):   # the hill's steep faces: bare rock
            return self.rock(x, y, z)
        if sl >= 2:
            return "coarse_dirt" if n < 0.5 else ("rooted_dirt" if n < 0.75 else "moss_block")
        sh = self.shore.get(c)
        wl = self.wl.get(c, 99)
        L = self.near.get(c, (RIVER_Y,))[0]
        if sh == "reed" and y <= L + 2 and cov not in ("p", "r"):
            # wet to dry: mud at the water, packed mud, then coarse earth into the grass
            v = vnoise(x, z, 4, 59) * 0.8 + (wl - 1.5) * 0.7
            if v < -0.2:
                return "mud" if n > 0.15 else "muddy_mangrove_roots"
            if v < 0.5:
                return "packed_mud" if n < 0.6 else "mud"
            if v < 1.2:
                return "coarse_dirt" if n < 0.5 else "rooted_dirt"
            return "grass_block"
        if sh == "bank" and wl <= 1:
            return "grass_block" if n < 0.7 else "rooted_dirt"
        if sh == "beach" or cov == "n":
            return "sand" if n < 0.93 else "smooth_sandstone"
        n2 = fbm(x, z, 9 / S, 4)
        if cov == "p":
            return "gray_concrete" if n < 0.95 else "light_gray_concrete"
        if cov in ("T", "v"):
            return self.lawn(x, z, stripes=True)
        if cov == "A":
            return "green_concrete" if n < 0.98 else "white_concrete"
        if cov == "P":
            return "gray_concrete"
        if cov == "X":
            return "red_terracotta"
        if cov == "C":
            return "terracotta" if n < 0.8 else "packed_mud"
        if cov == "B":
            return "sand" if n < 0.9 else "smooth_sandstone"
        if cov == "k":                                   # woods: leaf litter, moss, grass in the gaps
            if y >= 80 and n2 > 0.45 and n < 0.4:
                return "moss_block"
            return "podzol" if n2 > 0.2 else ("coarse_dirt" if n2 > -0.1 else
                                              ("rooted_dirt" if n < 0.3 else "grass_block"))
        if cov == "w":
            return "mud" if n2 < 0 else "grass_block"
        if cov == "e":                                   # the ramp: rough grass, bare earth in drifts
            w = edge_weight(x, z)
            if w < 0.6 and vnoise(x, z, 23, 405) + 0.5 * (0.6 - w) > 0.45:
                return self.rock(x, y, z)                # rock breaking through the outer face
            if w < 0.6 and n2 > 0.1:
                return "coarse_dirt" if n < 0.55 else ("rooted_dirt" if n < 0.8 else "packed_mud")
            if n2 > 0.4:
                return "coarse_dirt" if n < 0.6 else "rooted_dirt"
            return "grass_block" if n2 > -0.45 else "moss_block"
        if cov == "F":
            return "rooted_dirt" if vnoise(x, z, 6 / S, 42) > 0.35 else self.lawn(x, z)
        if cov == "r":                                   # yards, forecourts, works
            k = 0.5 + 0.55 * vnoise(x + 9 * vnoise(x, z, 30, 91), z, 40 / S, 93)
            return self.paving(x, z) if k < 0.45 else self.lawn(x, z)
        return self.lawn(x, z)                           # m

    def face_block(self, x, y, z, c, low):
        """An exposed side: rip-rap dark and mossy at the water line, the basin's concrete
        wall, the hill's rock under a lip of rooted earth; earth banks damp low; else dirt."""
        top = self.surf[c]
        q = self.quay.get(c)
        L = self.near.get(c, (RIVER_Y,))[0]
        if q == "wall":
            return "stone_bricks" if y <= L else ("smooth_stone" if rnd(x, y, z, 81) < 0.8 else "stone")
        if q == "rock":
            return self.riprap(x, y, z, low=y <= L + 1)
        if self.slope.get(c, 0) >= 2:
            if top - y <= 1 and self.slope.get(c, 0) < 4:
                return "rooted_dirt" if rnd(x, y, z, 84) < 0.6 else "coarse_dirt"   # the eroding lip
            return self.rock(x, y, z)
        if self.wl.get(c, 99) <= 2 and y <= L + 1:
            return "mud" if rnd(x, y, z, 68) < 0.6 else "packed_mud"
        if self.cover.get(c) in GREEN or self.shore.get(c) in ("reed", "bank"):
            return "rooted_dirt" if top - y <= 1 else ("dirt" if rnd(x, y, z, 67) < 0.75 else "coarse_dirt")
        if self.shore.get(c) == "beach" or self.cover.get(c) == "n":
            return "sand" if top - y <= 2 else "sandstone"
        return "dirt" if rnd(x, y, z, 66) < 0.7 else "coarse_dirt"

    def plant(self, x, z, surface):
        """What stands on a dry cell: reeds, grasses, leaf litter, the few flowers. A list of
        blocks from the surface up."""
        c = (x, z)
        if c in self.bld or c in self.road or c in self.water or c in self.quay or c in self.rim or \
                self.race.get(c, 999) < CORRIDOR + 1 or self.bdist.get(c, 99) <= 1 or c in self.wicket:
            return None
        cov = self.cover.get(c, "m")
        r = rnd(x, z, 21)
        fc = "north east south west".split()[h32(x, z, 3) % 4]
        # the reed beds: sugar cane where the shelf meets the water, rushes and grass behind
        if self.shore.get(c) == "reed" and surface in ("grass_block", "mud", "packed_mud", "coarse_dirt", "rooted_dirt"):
            wet = any(self.wkind.get((x + a, z + b)) in ("lake", "pond", "river") and self.water[(x + a, z + b)][0] == self.surf[c]
                      for a, b in N4)
            reedy = vnoise(x, z, 11 / S, 71) > -0.35
            if wet and reedy and r < 0.8 and surface != "coarse_dirt":
                return ["sugar_cane"] * (2 + h32(x, z, 72) % 2)
            if self.wl.get(c, 99) <= 5 and surface in ("grass_block", "rooted_dirt", "coarse_dirt", "packed_mud"):
                if r < 0.2:
                    return ["tall_grass[half=lower]", "tall_grass[half=upper]"]
                if r < 0.35:
                    return ["short_grass"]
                if r < 0.4:
                    return ["fern"]
            return None
        if cov == "w" and surface == "mud" and r < 0.5:
            return ["sugar_cane"] * (1 + h32(x, z, 72) % 2) if self.wl.get(c, 99) <= 1 else ["short_grass"]
        if surface in ("sand",):
            if self.shore.get(c) == "beach" and self.wl.get(c, 99) >= 5 and r < 0.06:
                return ["short_dry_grass"]
            return None
        sh = self.shade.get(c, 0.0)
        if sh > 0.3 and surface in ("grass_block", "coarse_dirt", "podzol", "rooted_dirt") and r < 0.45 * sh:
            return [f"leaf_litter[facing={fc},segment_amount={1 + h32(x, z, 6) % 4}]"]
        if surface not in ("grass_block", "moss_block", "rooted_dirt", "podzol", "coarse_dirt"):
            return None
        if cov in ("T", "v", "A", "P", "X", "C", "B", "p") or self.flat.get(c) is not None:
            return None                                  # ovals, courts and the paddock: mown clean
        if cov == "F":                                   # gardens: drifts of one white, purple behind
            if surface == "rooted_dirt" and r < 0.45:
                pick = h32(math.floor(x / 6), math.floor(z / 6), 24) % 4
                return [("oxeye_daisy", "lily_of_the_valley", "allium", "oxeye_daisy")[pick]]
            return ["short_grass"] if r < 0.03 else None
        if cov == "e" and edge_weight(x, z) < 0.6:      # scrub on the outer faces, in drifts
            if vnoise(x, z, 17, 406) > 0.0:
                if r < 0.06:
                    return ["bush"]
                if r < 0.09 and surface in ("coarse_dirt", "rooted_dirt"):
                    return ["dead_bush"]
                if r < 0.2:
                    return ["tall_dry_grass"] if r < 0.13 else ["short_dry_grass"]
            elif r < 0.05:
                return ["short_dry_grass"]
            return None
        if cov == "e":
            if r < 0.08:
                return ["short_dry_grass"] if vnoise(x, z, 30, 403) > -0.1 else ["short_grass"]
            if r < 0.1:
                return ["tall_grass[half=lower]", "tall_grass[half=upper]"]
            if r < 0.11:
                return ["bush"]
            return None
        if cov == "k":
            if r < 0.07:
                return ["fern"]
            if r < 0.1:
                return ["bush"]
            if r < 0.16:
                return ["short_dry_grass"]
            return None
        if cov == "g" and vnoise(x, z, 70 / S, 401) <= -0.15:   # the rough
            if r < 0.06:
                return ["tall_grass[half=lower]", "tall_grass[half=upper]"]
            if r < 0.18:
                return ["short_grass"] if vnoise(x, z, 25, 402) > 0 else ["short_dry_grass"]
            return None
        if cov == "g":
            return None
        # park lawns: summer-dry patches up the slopes, lush grass near the water
        dry = vnoise(x, z, 37 / S, 26) > 0.35 and self.wd.get(c, 99) > 12
        if dry and r < 0.14:
            return ["short_dry_grass"] if r < 0.11 else ["tall_dry_grass"]
        if surface == "grass_block" and r < 0.035:
            return ["short_grass"]
        if cov == "m" and vnoise(x, z, 23 / S, 27) > 0.6 and r < 0.04 and self.pdist.get(c, 9) > 2:
            return ["oxeye_daisy" if r < 0.03 else "azure_bluet"]   # a few white flowers in the grass
        return None


# -- trees: trunks first, crowns last -----------------------------------------------------

def scar_leaves(cells, cx, cy, cz, bands, R, core=0.45):
    """Leaves shaded like a histogram: dark low and in the core, bright on top; one band
    darker on the side away from the (northern) sun; the hidden core left out."""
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
        f = (dy - y0) / max(1, y1 - y0) + 0.2 * (R.random() - 0.5)
        i = 0 if f < 0.34 else (1 if f < 0.7 else 2)
        if k < -0.3:
            i = max(0, i - 1)
        elif k > 0.55:
            i = min(2, i + 1)
        out[dx, dy, dz] = f"{bands[i]}[persistent=true]"
    return out


def airy(leaves, R, keep=0.4):
    """A leaf that would touch two others face to face is mostly dropped, so light gets
    through the canopy."""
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


def limb(wood, a, b, log, thin=None):
    """Wood from a to b; the far third steps down to `thin` (a fence) if given."""
    ax, ay, az = a
    bx, by, bz = b
    n = int(max(abs(bx - ax), abs(by - ay), abs(bz - az))) + 1
    for s in range(1, n + 1):
        p = (round(ax + (bx - ax) * s / n), round(ay + (by - ay) * s / n), round(az + (bz - az) * s / n))
        if thin and s > n * 0.7:
            wood.setdefault(p, thin)
            continue
        flat = abs(by - ay) < max(abs(bx - ax), abs(bz - az))
        axis = "x" if abs(bx - ax) >= abs(bz - az) else "z"
        wood.setdefault(p, f"{log}[axis={axis}]" if flat else log)


def hang(leaves, R, count, light):
    """Hanging pieces under the canopy: short runs down from the lower shell."""
    under = [k for k in leaves if (k[0], k[1] - 1, k[2]) not in leaves]
    R.shuffle(under)
    for (x, y, z) in under[:count]:
        for s in range(1, R.randint(1, 3) + 1):
            if y - s < 3:
                break
            leaves.setdefault((x, y - s, z), f"{light}[persistent=true]")


def _bark(R, bark):
    k = R.random()
    return bark[0] if k < 0.45 else (bark[1] if k < 0.7 else bark[2])


COTTON = {"bark": ("pale_oak_log", "oak_log", "pale_oak_log"), "log": "pale_oak_log", "dead": "stripped_oak_log",
          "fence": "oak_fence", "bands": ("dark_oak_leaves", "oak_leaves", "birch_leaves"), "hang": "oak_leaves"}


def gum(seed, H, lean, dead=False, sp=COTTON):
    """A river red gum: a crooked pale trunk leaning (toward the water if it is near),
    forking into a few long limbs that reach out and up, the crown in separate clumps at
    their ends with sky between; a dead limb now and then; grey-green leaves, the sun
    side bright. Dead: no leaves, bleached limbs tapering to fences."""
    R = random.Random(seed)
    wood = {}
    lx, lz = lean
    amt = R.uniform(0.12, 0.3)
    fork = max(4, int(H * R.uniform(0.35, 0.5)))
    thick = H >= 16
    kx = kz = 0.0
    for y in range(fork + 1):
        if y > 2 and R.random() < 0.25:
            kx += R.choice((-0.6, 0.6))
            kz += R.choice((-0.6, 0.6))
        x, z = round(lx * amt * y + kx), round(lz * amt * y + kz)
        wood[x, y, z] = sp["dead"] if dead else _bark(R, sp["bark"])
        if thick and y < fork * 0.55:
            for a, b in ((1, 0), (0, 1), (1, 1)):
                wood[x + a, y, z + b] = sp["dead"] if dead else _bark(R, sp["bark"])
    tx, tz = round(lx * amt * fork + kx), round(lz * amt * fork + kz)
    top = (tx, fork, tz)
    reach_r = min(8.0, H * R.uniform(0.35, 0.48))
    n = R.randrange(2, 5)
    a0 = R.uniform(0, 2 * math.pi)
    blobs = []
    log = sp["dead"] if dead else sp["log"]
    for k in range(n):
        a = a0 + k * 2 * math.pi / n + R.uniform(-0.5, 0.5)
        reach = reach_r * R.uniform(0.6, 1.0)
        rise = (H - fork) * R.uniform(0.55, 0.95)
        mid = (tx + math.cos(a) * reach * 0.4, fork + rise * 0.55, tz + math.sin(a) * reach * 0.4)
        end = (tx + math.cos(a) * reach * 0.85, fork + rise, tz + math.sin(a) * reach * 0.85)
        limb(wood, top, tuple(round(v) for v in mid), log)
        bare = dead or (k == 0 and R.random() < 0.35)
        limb(wood, tuple(round(v) for v in mid), tuple(round(v) for v in end), log,
             thin=sp["fence"] if bare else None)
        if bare:
            continue
        blobs.append((end[0], end[1] + 0.6, end[2], R.uniform(2.2, 3.4), R.uniform(1.2, 1.8)))
        if R.random() < 0.6:
            b = a + R.choice((-0.9, 0.9))
            blobs.append((mid[0] + math.cos(b) * 2.2, mid[1] + 1.2, mid[2] + math.sin(b) * 2.2,
                          R.uniform(1.6, 2.4), R.uniform(1.0, 1.4)))
    if dead or not blobs:
        return wood, {}
    cloud = blob_cloud(blobs, R, 0.45)
    cx = sum(b[0] for b in blobs) / len(blobs)
    cz = sum(b[2] for b in blobs) / len(blobs)
    cy = sum(b[1] for b in blobs) / len(blobs)
    leaves = scar_leaves(cloud, cx, cy, cz, sp["bands"], R, core=0.3)
    leaves = airy(leaves, R, 0.35)
    hang(leaves, R, 4 + H // 3, sp["hang"])
    for k in list(leaves):
        if k in wood:
            del leaves[k]
    return wood, leaves


def elm(seed, H, lean, log="dark_oak_log", foot="dark_oak_wood",
        bands=("dark_oak_leaves", "oak_leaves", "azalea_leaves"), hangb="oak_leaves"):
    """An English elm of the avenues: a dark trunk forking low into a vase of limbs rising
    and spreading, a broad dense dome on top, the sun side bright."""
    R = random.Random(seed)
    wood = {}
    lx, lz = lean
    fork = max(3, int(H * R.uniform(0.28, 0.38)))
    for y in range(fork + 1):
        x, z = round(lx * 0.12 * y), round(lz * 0.12 * y)
        wood[x, y, z] = log
        if H >= 17 and y <= 1:
            for a, b in ((1, 0), (0, 1), (-1, 0), (0, -1)):
                if R.random() < 0.6:
                    wood[x + a, y, z + b] = foot     # the flare at the foot
    tx, tz = round(lx * 0.12 * fork), round(lz * 0.12 * fork)
    crown = min(7.5, H * R.uniform(0.38, 0.46))
    n = R.randrange(3, 6)
    a0 = R.uniform(0, 2 * math.pi)
    blobs = []
    for k in range(n):
        a = a0 + k * 2 * math.pi / n + R.uniform(-0.35, 0.35)
        out = crown * R.uniform(0.5, 0.75)
        end = (round(tx + math.cos(a) * out), round(H * R.uniform(0.62, 0.75)), round(tz + math.sin(a) * out))
        limb(wood, (tx, fork, tz), end, log)
        blobs.append((end[0] + math.cos(a) * 0.8, end[1] + 1.2, end[2] + math.sin(a) * 0.8,
                      crown * R.uniform(0.45, 0.6), crown * R.uniform(0.32, 0.42)))
    blobs.append((tx, H * 0.8, tz, crown * 0.75, crown * 0.45))
    cloud = blob_cloud(blobs, R, 0.35)
    leaves = scar_leaves(cloud, tx, H * 0.75, tz, bands, R, core=0.3)
    leaves = airy(leaves, R, 0.5)
    hang(leaves, R, 3 + H // 4, hangb)
    for k in list(leaves):
        if k in wood:
            del leaves[k]
    return wood, leaves


def plane(seed, H, lean, logs=("birch_log", "stripped_birch_log"), fence="birch_fence",
          bands=("dark_oak_leaves", "oak_leaves", "birch_leaves"), slim=False):
    """A London plane on the city streets: a pale mottled trunk forking into limbs that
    taper to fences, a tall broad crown, dark below and bright on top."""
    R = random.Random(seed)
    wood = {}
    fork = max(3, int(H * R.uniform(0.38, 0.48)))
    for y in range(0, fork + 1):
        wood[0, y, 0] = logs[0] if R.random() < 0.5 else logs[1]
    rx = min(4.5, max(2.5, H * R.uniform(0.38, 0.5)))
    if slim:
        rx = min(3.0, max(2.0, H * R.uniform(0.22, 0.3)))
    ry = rx * R.uniform(0.75, 0.95)
    cy = fork + ry * 0.9
    blobs = [(0, cy, 0, rx * 0.8, ry)]
    for k in range(R.randrange(2, 5)):
        b = R.uniform(0, 2 * math.pi)
        d = rx * R.uniform(0.35, 0.6)
        bx, bz = math.cos(b) * d, math.sin(b) * d
        by = cy + R.uniform(-ry * 0.3, ry * 0.3)
        end = (round(bx * 0.8), round(by - ry * 0.4), round(bz * 0.8))
        limb(wood, (0, fork, 0), end, logs[0])
        tip = (round(bx * 1.15), end[1] + 1, round(bz * 1.15))
        if tip not in wood:
            wood[tip] = fence
        blobs.append((bx, by, bz, rx * R.uniform(0.45, 0.6), ry * R.uniform(0.7, 0.95)))
    leaves = scar_leaves(blob_cloud(blobs, R, 0.35), 0, cy, 0, bands, R, core=0.3)
    leaves = airy(leaves, R)
    for k in list(leaves):
        if k in wood:
            del leaves[k]
    return wood, leaves


def shrub(seed, size, garden=False):
    """Native understorey and garden shrubs: dark inside, light on top."""
    R = random.Random(seed)
    if garden:
        dark, light = ("azalea_leaves", "flowering_azalea_leaves") if R.random() < 0.3 else \
            ("dark_oak_leaves", "azalea_leaves")
    else:
        dark, light = ("spruce_leaves", "pale_oak_leaves") if R.random() < 0.5 else ("dark_oak_leaves", "birch_leaves")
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
        topc = (dx, dy + 1, dz) not in cloud
        b = light if (topc and R.random() < 0.6) else dark
        leaves[dx, dy, dz] = f"{b}[persistent=true]"
    return {}, leaves


def willow(seed, H, lean):
    """A weeping willow by the water: a short thick trunk leaning out over the bank, a few
    limbs arching up and out, a loose dome, and long curtains hanging almost to the ground."""
    R = random.Random(seed)
    wood = {}
    lx, lz = lean
    amt = R.uniform(0.25, 0.45)
    fork = max(3, int(H * R.uniform(0.3, 0.4)))
    for y in range(fork + 1):
        x, z = round(lx * amt * y), round(lz * amt * y)
        wood[x, y, z] = "oak_log" if R.random() < 0.7 else "spruce_log"
        if y <= 1 and H >= 10:
            for a, b in ((1, 0), (0, 1)):
                if R.random() < 0.5:
                    wood[x + a, y, z + b] = "oak_wood"
    tx, tz = round(lx * amt * fork), round(lz * amt * fork)
    crown = min(6.5, H * R.uniform(0.45, 0.6))
    blobs = []
    a0 = R.uniform(0, 2 * math.pi)
    for k in range(R.randrange(3, 5)):
        a = a0 + k * 2 * math.pi / 4 + R.uniform(-0.4, 0.4)
        out = crown * R.uniform(0.45, 0.7)
        end = (round(tx + math.cos(a) * out + lx * 1.5), round(H * R.uniform(0.7, 0.85)),
               round(tz + math.sin(a) * out + lz * 1.5))
        limb(wood, (tx, fork, tz), end, "oak_log")
        blobs.append((end[0], end[1] + 0.5, end[2], crown * R.uniform(0.45, 0.6), R.uniform(1.6, 2.4)))
    blobs.append((tx + lx * 1.5, H * 0.85, tz + lz * 1.5, crown * 0.7, crown * 0.35))
    cloud = blob_cloud(blobs, R, 0.35)
    leaves = scar_leaves(cloud, tx, H * 0.8, tz, ("oak_leaves", "azalea_leaves", "birch_leaves"), R, core=0.35)
    leaves = airy(leaves, R, 0.55)
    # the curtains: long runs down from the outer lower shell, longest on the water side
    under = [k for k in leaves if (k[0], k[1] - 1, k[2]) not in leaves
             and math.hypot(k[0] - tx, k[2] - tz) > crown * 0.45]
    R.shuffle(under)
    for (x, y, z) in under[:10 + H]:
        toward = (x - tx) * lx + (z - tz) * lz > 0
        run = R.randint(3, 6) + (2 if toward else 0)
        for s_ in range(1, run + 1):
            if y - s_ < 2:
                break
            leaves.setdefault((x, y - s_, z), f"{'birch_leaves' if s_ > 2 else 'azalea_leaves'}[persistent=true]")
    for k in list(leaves):
        if k in wood:
            del leaves[k]
    return wood, leaves


def pine(seed, H, lean):
    """An eastern white pine on the hill: a straight dark trunk bare low down, branches in
    flat tiers that reach further on the lee side, the top swept by the wind, never even."""
    R = random.Random(seed)
    wood, cloud = {}, {}
    lx, lz = lean
    for y in range(H):
        wood[round(lx * 0.08 * y), y, round(lz * 0.08 * y)] = "spruce_log"
    y = max(3, int(H * R.uniform(0.3, 0.42)))
    while y < H + 1:
        tx, tz = round(lx * 0.08 * y), round(lz * 0.08 * y)
        frac = (y / max(1, H))
        reach = max(1.5, (1.15 - frac) * H * R.uniform(0.22, 0.32))
        for k in range(R.randrange(2, 5)):
            a = R.uniform(0, 2 * math.pi)
            lee = 1 + 0.5 * max(0.0, math.cos(a) * lx + math.sin(a) * lz)
            L = reach * lee * R.uniform(0.6, 1.0)
            end = (round(tx + math.cos(a) * L), y + R.choice((0, 0, 1)), round(tz + math.sin(a) * L))
            limb(wood, (tx, y, tz), end, "spruce_log", thin="spruce_fence" if L > 3 else None)
            # the tier: a flat pad of needles over the branch
            for (bx, by, bz, br, bry) in ((end[0], end[1] + 0.6, end[2], max(1.3, L * 0.55), 0.8),
                                          ((tx + end[0]) / 2, y + 0.6, (tz + end[2]) / 2, max(1.2, L * 0.45), 0.7)):
                for dx in range(math.floor(bx - br), math.ceil(bx + br) + 1):
                    for dz in range(math.floor(bz - br), math.ceil(bz + br) + 1):
                        for dy in (math.floor(by), math.floor(by) + 1):
                            e = ((dx - bx) / br) ** 2 + ((dz - bz) / br) ** 2 + ((dy - by) / bry) ** 2
                            e += 0.4 * (R.random() - 0.5)
                            if e <= 1:
                                cloud[dx, dy, dz] = min(cloud.get((dx, dy, dz), 9), e)
        y += R.choice((2, 3, 3, 4))
    leaves = scar_leaves(cloud, 0, H * 0.7, 0, ("spruce_leaves", "spruce_leaves", "dark_oak_leaves"), R, core=0.0)
    leaves = airy(leaves, R, 0.7)
    for k in list(leaves):
        if k in wood:
            del leaves[k]
    return wood, leaves


def jacaranda(seed, H, lean):
    """A jacaranda of the avenues: a dark, slightly crooked trunk forking low into three or
    four limbs that spread wide, an umbrella crown broader than tall, fern-green leaves with
    the bloom showing through in patches, never all at once (muffled colour)."""
    R = random.Random(seed)
    wood = {}
    lx, lz = lean
    fork = max(2, int(H * R.uniform(0.3, 0.4)))
    kx = kz = 0
    for y in range(fork + 1):
        if y > 1 and R.random() < 0.3:
            kx += R.choice((-1, 0, 1))
            kz += R.choice((-1, 0, 1))
        wood[kx + round(lx * 0.15 * y), y, kz + round(lz * 0.15 * y)] = "dark_oak_log"
    tx, tz = kx + round(lx * 0.15 * fork), kz + round(lz * 0.15 * fork)
    spread = min(6.5, H * R.uniform(0.55, 0.7))
    blobs = []
    a0 = R.uniform(0, 2 * math.pi)
    n = R.randrange(3, 5)
    for k in range(n):
        a = a0 + k * 2 * math.pi / n + R.uniform(-0.4, 0.4)
        out = spread * R.uniform(0.55, 0.8)
        end = (round(tx + math.cos(a) * out), round(H * R.uniform(0.62, 0.78)), round(tz + math.sin(a) * out))
        limb(wood, (tx, fork, tz), end, "dark_oak_log", thin="dark_oak_fence" if R.random() < 0.3 else None)
        blobs.append((end[0], end[1] + 0.8, end[2], spread * R.uniform(0.4, 0.55), R.uniform(1.0, 1.6)))
    blobs.append((tx, H * 0.85, tz, spread * 0.6, 1.4))
    cloud = blob_cloud(blobs, R, 0.4)
    leaves = scar_leaves(cloud, tx, H * 0.8, tz, ("azalea_leaves", "azalea_leaves", "flowering_azalea_leaves"),
                         R, core=0.3)
    for k in list(leaves):                               # the bloom peeks: a few patches on the sun side
        if leaves[k].startswith("flowering") and vnoise(k[0] + seed % 97, k[2], 3, 51) > 0.6 and R.random() < 0.3:
            leaves[k] = "cherry_leaves[persistent=true]"
    leaves = airy(leaves, R, 0.45)
    for k in list(leaves):
        if k in wood:
            del leaves[k]
    return wood, leaves


def cypress(seed, H, lean):
    """A Mexican cypress (cedro blanco): a straight trunk inside a narrow dark spire,
    the needles in loose tiers, the top bent a little by the wind."""
    R = random.Random(seed)
    wood, cloud = {}, {}
    lx, lz = lean
    for y in range(H - 1):
        wood[round(lx * 0.05 * y), y, round(lz * 0.05 * y)] = "spruce_log"
    base = max(2, int(H * 0.15))
    for y in range(base, H + 1):
        f = (y - base) / max(1, H - base)
        r = max(0.6, 2.6 * (1 - f) ** 0.9 * R.uniform(0.85, 1.1))
        cx, cz = lx * 0.05 * y + (lx * 0.6 if f > 0.8 else 0), lz * 0.05 * y + (lz * 0.6 if f > 0.8 else 0)
        for dx in range(math.floor(cx - r), math.ceil(cx + r) + 1):
            for dz in range(math.floor(cz - r), math.ceil(cz + r) + 1):
                e = ((dx - cx) ** 2 + (dz - cz) ** 2) / (r * r) + 0.35 * (R.random() - 0.5)
                if e <= 1:
                    cloud[dx, y, dz] = e
    leaves = scar_leaves(cloud, 0, H * 0.6, 0, ("spruce_leaves", "spruce_leaves", "dark_oak_leaves"), R, core=0.0)
    leaves = airy(leaves, R, 0.75)
    for k in list(leaves):
        if k in wood:
            del leaves[k]
    return wood, leaves


FRESNO = {"log": "pale_oak_log", "foot": "pale_oak_wood", "bands": ("dark_oak_leaves", "oak_leaves", "azalea_leaves"),
          "hangb": "oak_leaves"}
EUCALYPT = {"bark": ("stripped_birch_log", "birch_log", "stripped_pale_oak_log"), "log": "birch_log",
            "dead": "stripped_birch_log", "fence": "birch_fence",
            "bands": ("oak_leaves", "pale_oak_leaves", "birch_leaves"), "hang": "pale_oak_leaves"}
EUC_DARK = dict(EUCALYPT, bands=("spruce_leaves", "dark_oak_leaves", "oak_leaves"), hang="dark_oak_leaves")
HEIGHTS = {"belt": (16, 24), "fresno": (12, 18), "euc": (18, 27), "jacaranda": (8, 12), "cypress": (11, 17), "pirul": (7, 10),
           "dead": (10, 16)}
RADIUS = {"belt": 5, "fresno": 7, "euc": 6, "jacaranda": 6, "cypress": 3, "pirul": 5, "dead": 4, "shrub": 2, "hedge": 2}
SHADING = {"belt", "fresno", "euc", "jacaranda", "pirul"}
LEANING = {"belt", "euc", "pirul", "dead", "fresno", "jacaranda", "cypress"}


def tree_for(x, z, kind, cap, lean=(0, 0)):
    seed = h32(x, z, 99)
    R = random.Random(seed)
    if kind in ("shrub", "hedge"):
        return shrub(seed, R.uniform(0.2, 1.0), garden=(kind == "hedge"))
    lo, hi = HEIGHTS[kind]
    H = max(3, round(R.randrange(lo, hi + 1) / S))
    if cap:
        H = max(6, min(H, cap))
    if kind == "euc":
        return gum(seed, H, lean, sp=EUCALYPT)
    if kind == "belt":
        return gum(seed, H, lean, sp=EUC_DARK)
    if kind == "dead":
        return gum(seed, H, lean, dead=True, sp=EUCALYPT)
    if kind == "fresno":
        return elm(seed, H, lean, **FRESNO)
    if kind == "jacaranda":
        return jacaranda(seed, H, lean)
    if kind == "cypress":
        return cypress(seed, H, lean)
    return willow(seed, H, lean)                         # pirul: a weeping pepper tree


def _walk(line, step, fn, start=None):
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


def _near_mapped(x, z, r):
    b = MAP["tree_buckets"]
    for a in (-1, 0, 1):
        for c in (-1, 0, 1):
            for k in b.get((int(x // 16) + a, int(z // 16) + c), []):
                if math.dist((x, z), MAP["trees"][k][:2]) < r:
                    return True
    return False


def _rows():
    """The set sites: every mapped tree (kind from where it stands, decided per tile), the
    mapped tree rows, and plane trees along the city's streets where none is mapped.
    (x, z, kind or None, source, extra)."""
    out = []
    for k, (x, z, genus) in enumerate(MAP["trees"]):
        if in_box(x, z):
            out.append((math.floor(x), math.floor(z), "cypress" if genus in ("Pinus", "Cupressus", "needleleaved") else None, "map", MAP["room"][k]))
    for line in MAP["rows"]:
        _walk(line, ROW_TREES, lambda x, z, nx, nz: out.append((math.floor(x), math.floor(z), None, "row", 9.0)))
    pk = MAP["park"]
    for r in MAP["roads"]:
        if r.get("hw") not in CITY_ROADS:
            continue
        off = r["w"] / 2 + 3.0 / S

        def kerb(x, z, nx, nz):
            for sgn in (1, -1):
                px, pz = x + sgn * nx * off, z + sgn * nz * off
                if not in_box(px, pz) or _near_mapped(px, pz, 9 / S):
                    continue
                if pk and pip(pk["edges"], px, pz):
                    continue
                if rnd(math.floor(px), math.floor(pz), 62) < 0.15:
                    continue                        # a gap now and then: no street is complete
                out.append((math.floor(px), math.floor(pz), "jacaranda" if rnd(math.floor(px), math.floor(pz), 63) < 0.55 else "fresno", "street", 9.0))
        _walk(r["pts"], STREET_TREES, kerb)
    return out


ROWS = _rows()


def lake_lean(x, z):
    """The way down to the lake from here (unit), from the distance field's gradient."""
    g = 6
    dx = lake_dist_m(x + g, z) - lake_dist_m(x - g, z)
    dz = lake_dist_m(x, z + g) - lake_dist_m(x, z - g)
    L = math.hypot(dx, dz)
    return (-dx / L, -dz / L) if L > 1e-6 else (0.0, 0.0)


def pick_kind(p: Plan, c, src, room, keep, pick):
    """A mapped tree's kind from where it stands: pirules and fresnos by the ponds;
    jacarandas and fresnos along the roads and rows; in the park fresnos, eucalyptus,
    jacarandas and the odd cypress; gardens favour jacaranda."""
    x, z = c
    near_water = lake_dist_m(x, z) < 25 / S
    by_road = p.rdist.get(c, 99) <= 4
    if near_water:
        return "pirul" if pick < 0.5 else "fresno"
    if by_road or src == "row":
        return "jacaranda" if pick < 0.5 else ("fresno" if pick < 0.9 else "euc")
    if p.cover.get(c) == "F":
        return "jacaranda" if pick < 0.5 else ("fresno" if pick < 0.8 else "cypress")
    return "fresno" if pick < 0.4 else ("euc" if pick < 0.7 else ("jacaranda" if pick < 0.9 else "cypress"))


def tree_sites(p: Plan):
    """Global, seeded tree and shrub positions near this tile: (x, z, kind, cap, lean)."""
    out = []
    reach = 10
    cands = []
    for x, z, kind, src, room in ROWS:
        if p.tx1 - reach <= x <= p.tx2 + reach and p.tz1 - reach <= z <= p.tz2 + reach:
            cands.append((x, z, rnd(x, z, 5), rnd(x, z, 6), src, kind, room))
    for gx in range((p.tx1 - reach) // TREE_GRID, (p.tx2 + reach) // TREE_GRID + 1):
        for gz in range((p.tz1 - reach) // TREE_GRID, (p.tz2 + reach) // TREE_GRID + 1):
            x = gx * TREE_GRID + h32(gx, gz, 1) % TREE_GRID
            z = gz * TREE_GRID + h32(gx, gz, 2) % TREE_GRID
            cands.append((x, z, rnd(gx, gz, 3), rnd(gx, gz, 4), "grid", None, 9.0))
    taken = set()
    for x, z, keep, pick, src, kind, room in cands:
        if not (p.tx1 - reach <= x <= p.tx2 + reach and p.tz1 - reach <= z <= p.tz2 + reach):
            continue
        c = (x, z)
        if not in_box(x, z) or c not in p.surf or c in taken:
            continue
        sp = 2 if src in ("map", "row", "street") else 4
        if any((x + dx, z + dz) in taken for dx in range(-sp, sp + 1) for dz in range(-sp, sp + 1)):
            continue
        cov = p.cover.get(c)
        if src in ("map", "row"):
            kind = kind or pick_kind(p, c, src, room, keep, pick)
        elif src == "grid":
            kind = None
            if cov == "k":                               # the woods: eucalyptus groves, fresnos, a dead one
                if vnoise(x, z, 40 / S, 303) > -0.3 and keep < 0.3:
                    if pick < 0.03:
                        kind = "dead"
                    else:
                        kind = "euc" if pick < 0.55 else ("fresno" if pick < 0.8 else ("cypress" if pick < 0.88 else "shrub"))
                elif keep < 0.06:
                    kind = "shrub"
            if BELT[0] <= edge_d(x, z) <= BELT[1] and cov in ("k", "e", "m") and keep < 0.32 \
                    and vnoise(x, z, 40, 404) * 25 + edge_d(x, z) < BELT[1] + 10:
                kind = "belt" if pick < 0.8 else ("cypress" if pick < 0.92 else "shrub")   # the dark belt
            elif cov == "e" and edge_weight(x, z) < 0.6:  # the outer faces: scrub, a stunted tree
                if keep < 0.03:
                    kind = "shrub"
                elif keep < 0.036:
                    kind = "cypress"
            elif cov == "e":                             # the ramp: low-detail trees, few
                if keep < 0.006:
                    kind = "euc" if pick < 0.5 else ("cypress" if pick < 0.75 else "fresno")
            elif cov == "m" and c in p.park:
                if lake_dist_m(x, z) < 18 / S and p.shore.get(c) in ("bank", "reed") and keep < 0.05:
                    kind = "pirul" if pick < 0.6 else "fresno"   # pirules leaning over the ponds
                elif keep < 0.008 and not _near_mapped(x, z, 12):
                    kind = "fresno" if pick < 0.45 else ("euc" if pick < 0.75 else ("jacaranda" if pick < 0.92 else "cypress"))
                elif keep < 0.012 and p.gedge.get(c, 9) >= 3 and vnoise(x, z, 60 / S, 305) > 0.3:
                    kind = "shrub"
            elif cov == "F":
                if keep < 0.06:
                    kind = "hedge"
            elif cov == "r":
                if keep < 0.006 and p.gedge.get(c, 9) >= 1 and p.bdist.get(c, 99) >= 3:
                    kind = "hedge"
        if kind is None:
            continue
        rad = RADIUS[kind]
        if p.race.get(c, 999) < CORRIDOR + 2:
            continue
        if c in p.paddock:
            continue
        if c in p.bld or p.bdist.get(c, 99) < (rad // 2 + 2 if src not in ("street",) else 2):
            continue
        if c in p.road or c in p.water or c in p.quay or c in p.rim or c in p.bar:
            continue
        if src == "grid" and p.pdist.get(c, 9) <= 1:
            continue
        if cov in ("p", "T", "A", "P", "X", "C", "B", "S", "v") or p.flat.get(c) is not None:
            continue
        if p.surf[c] <= p.near.get(c, (RIVER_Y,))[0] and p.shore.get(c) == "reed":
            continue                                     # trees stand on the bank, not in the reeds
        if p.slope.get(c, 0) >= 3:
            continue                                     # nor on the bare rock faces
        lean = (0.0, 0.0)
        if kind in LEANING:
            if lake_dist_m(x, z) < 40 / S and kind in ("pirul", "euc", "dead"):
                lean = lake_lean(x, z)
            else:
                a = 0.8 + 0.9 * (rnd(x, z, 9) - 0.5)        # a slight lean, mostly north-east
                lean = (math.cos(a) * 0.7, -math.sin(a) * 0.7)
        cap = None
        if p.bdist.get(c, 99) < 20 and kind not in ("shrub", "hedge"):
            near = [p.bh[b] for b in p.bh if abs(b[0] - x) <= 20 and abs(b[1] - z) <= 20]
            if near:
                hb = max(near)
                cap = max(8, round(hb * 0.85)) if hb >= 12 else max(8, round(hb * 1.3))
        taken.add(c)
        out.append((x, z, kind, cap, lean))
    return out


# -- writing the tile's cube ---------------------------------------------------------------

def to_local(p: Plan, x, y, z, ybase):
    # facing north: right is +x, forward is -z; origin at the tile's south edge, middle
    return (x - (p.tx1 + TILE // 2), y - ybase, p.tz2 - z)


def protected(p, c):
    """Columns other builders own once a tile is done: the corridor and the pads."""
    return p.race.get(c, 999) < CORRIDOR or c in p.bld or p.bdist.get(c, 99) <= 1


REDO_CLEAR = 30
HARD = ("gray_concrete", "smooth_stone", "andesite", "light_gray_concrete", "polished_andesite", "stone_bricks",
        "green_concrete", "gravel", "red_terracotta", "terracotta", "smooth_quartz", "smooth_basalt", "tuff",
        "cobblestone", "mossy_cobblestone", "stone", "cyan_terracotta", "white_concrete", "smooth_sandstone")


RIDE_AIR = 5   # blocks of air a rider needs under a limb (WORLD_CONFIG.md)
PAVED = {"smooth_stone", "stone_bricks", "polished_andesite", "andesite", "gray_concrete", "light_gray_concrete",
         "cyan_terracotta", "dirt_path", "gravel"}   # paving(), car parks, roads: surfaces a rider uses


def build(i, j, redo=False):
    p = Plan(i, j).make()
    ground, plants, trunks, crowns = {}, {}, {}, {}
    dams = []
    done = done_tiles()
    natural_rec = {}
    owned = [(x, z) for z in range(p.tz1, p.tz2 + 1) for x in range(p.tx1, p.tx2 + 1) if in_box(x, z)]
    deep_top = min((p.top(c) for c in owned), default=0) - SHELL - 1
    p.deep_top, p.deep_cols = deep_top, set()
    sites = tree_sites(p)
    # the shade of the big trees, for the bark and leaf litter under them
    for tx, tz, kind, cap, lean in sites:
        if kind not in SHADING:
            continue
        r = RADIUS[kind] * 0.8 / S
        ir = math.ceil(r)
        for dx in range(-ir, ir + 1):
            for dz in range(-ir, ir + 1):
                c = (tx + dx + round(lean[0] * 2), tz + dz + round(lean[1] * 2))
                d = math.hypot(dx, dz) / r
                if d < 1 and p.own(*c):
                    p.shade[c] = max(p.shade.get(c, 0.0), 1 - d)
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
            else:
                thick = max(SHELL, top - low + 2, top - nat[0] + 1)   # solid down to the world's own ground
            if c in p.water:
                lvl, bed = p.water[c]
                k = p.wkind.get(c)
                dammed = any(not p.own(*n) and in_box(*n) and tile_of(*n) not in done
                             for n in ((x + 1, z), (x - 1, z), (x, z + 1), (x, z - 1)))
                q = lvl - bed
                v = fbm(x, z, 11 / S, 41)
                if k == "pool":
                    bb = "light_blue_terracotta"
                else:                                    # sand carried in at the edge, mud dark in the deep
                    bb = ("sand" if v > 0 else "gravel") if q <= 1 else ("clay" if q == 2 and v > 0.1 else "mud")
                ground[x, bed, z] = bb
                for y in range(bed - 1, bed - thick, -1):
                    ground[x, y, z] = "dirt" if y > bed - 3 else "stone"
                for y in range(bed + 1, lvl + 1):
                    ground[x, y, z] = "mud" if dammed else "water"
                    if dammed:
                        dams.append([x, y, z])
                if not dammed and k in ("lake", "pond") and 2 <= q <= 6 and vnoise(x, z, 9 / S, 61) > 0.15 \
                        and rnd(x, z, 66) < 0.4:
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
    for tx, tz, kind, cap, lean in sites:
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
                if (c in p.road or c in p.quay or c in p.rim) and y - p.surf[c] <= 5:
                    continue          # room to ride under: 5 blocks of air over every way
                if y <= p.top(c) or (c in p.water and y <= p.water[c][0] + 1):
                    continue
                if ground.get((x, y, z), "air") != "air":
                    continue
                if out is crowns and (x, y, z) in trunks:
                    continue
                out[x, y, z] = b
    # room to ride under over paving too (rage-mexico_city, finishing pass): a limb or crown
    # cell with air between it and a paved yard, forecourt or car park (not a road: done above)
    # less than RIDE_AIR + 1 up is cut; a trunk or bush standing solid on the paving stays
    for part in (trunks, crowns):
        for (x, y, z) in list(part):
            c = (x, z)
            s = p.surf.get(c)
            if s is None or ground.get((x, s, z)) not in PAVED or y - s > RIDE_AIR:
                continue
            if all((x, yy, z) in trunks or (x, yy, z) in crowns for yy in range(s + 1, y)):
                continue
            del part[x, y, z]
    for k in list(plants):
        if k in trunks or k in crowns:
            del plants[k]
        elif ground.get(k, "air") not in ("air",):
            del plants[k]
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
                not ground.get((x, y - 1, z), "").startswith(("grass", "mud", "dirt", "coarse", "rooted", "packed",
                                                               "muddy", "sand")):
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
        ores = "cig" if kind == "s" else "rdIG"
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
    columns of land never generated."""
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
    """Online only: let the server make the tile's chunks, then read them. Offline the land
    is never generated and the bridge answers these as done, so this is skipped."""
    if OFFLINE:
        return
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
    _world = None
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
    """Water held back by mud where the lake or bay ran into a tile not yet built: once
    every neighbour is done, the mud becomes water (a small grid put)."""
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
    short = [r for r in res for a, b in re.findall(r"(\d+) of (\d+) cells", r.split("after fix:")[-1])
             if int(b) - int(a) > 50] + [r for r in res if "cells as wanted" not in r.split("after fix:")[-1]]
    if short:
        raise RuntimeError(f"tile {i},{j} compared short: {short[0][-160:]}")
    if dams:
        path = HERE / "dams.json"
        old = json.loads(path.read_text()) if path.exists() else []
        path.write_text(json.dumps(old + dams))
    mark_done(i, j)
    n = open_dams()
    print(f"  done in {time.time() - t0:.0f}s; dams opened {n}; " + " / ".join(res), flush=True)


# -- the order: along the lap from the main straight, then the rest ---------------------------

def lap_order():
    chain = MAP["lap"]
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
        return min(math.dist((cx, cz), q) for q in chain[::3])
    rest.sort(key=dist)
    return order, rest


PLAN_RGB = {"grass_block": (92, 140, 58), "moss_block": (89, 110, 45), "podzol": (90, 64, 38),
            "rooted_dirt": (130, 94, 66), "coarse_dirt": (119, 85, 59), "packed_mud": (142, 106, 79),
            "mud": (60, 57, 60), "water": (40, 70, 70), "gray_concrete": (54, 57, 61), "dirt_path": (148, 122, 65),
            "sand": (219, 207, 163), "gravel": (131, 127, 126), "smooth_stone": (158, 158, 158), "dirt": (134, 96, 67),
            "light_gray_concrete": (125, 125, 115), "andesite": (136, 136, 136), "polished_andesite": (132, 135, 134),
            "stone": (125, 125, 125), "clay": (160, 166, 179), "stone_bricks": (122, 121, 122),
            "green_concrete": (73, 91, 36), "red_terracotta": (143, 61, 47), "terracotta": (152, 94, 67),
            "smooth_sandstone": (216, 203, 155), "sandstone": (216, 200, 150), "smooth_quartz": (235, 230, 222),
            "smooth_basalt": (72, 72, 78), "tuff": (108, 109, 102), "cobblestone": (120, 120, 120),
            "mossy_cobblestone": (100, 118, 90), "polished_basalt": (90, 90, 95), "muddy_mangrove_roots": (70, 58, 45),
            "cyan_terracotta": (87, 91, 91), "white_concrete": (207, 213, 214), "light_blue_terracotta": (113, 108, 137),
            "seagrass": (40, 110, 60), "sugar_cane": (140, 190, 90), "pale_oak_leaves": (110, 118, 100),
            "spruce_leaves": (60, 95, 60), "birch_leaves": (128, 167, 85), "dark_oak_leaves": (40, 70, 30),
            "oak_leaves": (60, 110, 40), "azalea_leaves": (90, 125, 45), "jungle_leaves": (50, 120, 40),
            "flowering_azalea_leaves": (200, 110, 170), "leaf_litter": (140, 100, 60),
            "short_dry_grass": (180, 170, 100), "tall_dry_grass": (185, 172, 100)}


def plan_picture(i1, j1, i2, j2, step=1):
    """A top-down picture of the planned ground (PNG), for review."""
    import struct
    import zlib
    W_, H_ = (i2 - i1 + 1) * TILE // step, (j2 - j1 + 1) * TILE // step
    img = bytearray(W_ * H_ * 3)
    for i in range(i1, i2 + 1):
        for j in range(j1, j2 + 1):
            p, ground, plants, trunks, crowns, _, _ = build(i, j)
            top = {}
            for (x, y, z), b in list(ground.items()) + list(crowns.items()) + list(plants.items()):
                if b == "air":
                    continue
                if (x, z) not in top or y > top[x, z][0]:
                    top[x, z] = (y, b)
            for (x, z), (y, b) in top.items():
                if (x % step) or (z % step):
                    continue
                rgb = PLAN_RGB.get(b.split("[")[0], (150, 120, 90))
                shade = max(0.4, min(1.4, 1 + 0.04 * (y - 192)))
                rgb = tuple(max(0, min(255, int(v * shade))) for v in rgb)
                px, pz = (x - (BX1 + TILE * i1)) // step, (z - (BZ1 + TILE * j1)) // step
                if 0 <= px < W_ and 0 <= pz < H_:
                    o = (pz * W_ + px) * 3
                    img[o:o + 3] = bytes(rgb)
    for (ax, az), (bx, bz) in zip(MAP["lap"], MAP["lap"][1:]):     # the lap's centre line, red
        n = max(1, int(math.dist((ax, az), (bx, bz))))
        for k in range(n + 1):
            px = int((ax + (bx - ax) * k / n - (BX1 + TILE * i1)) // step)
            pz = int((az + (bz - az) * k / n - (BZ1 + TILE * j1)) // step)
            if 0 <= px < W_ and 0 <= pz < H_:
                o = (pz * W_ + px) * 3
                img[o:o + 3] = bytes((220, 30, 30))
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
    elif cmd == "plan":
        a = [int(v) for v in sys.argv[2:] if not v.startswith("--")]
        i1, j1 = a[0], a[1]
        i2, j2 = (a[2], a[3]) if len(a) >= 4 else (i1, j1)
        step = 4 if "--coarse" in sys.argv else 1
        print(plan_picture(i1, j1, i2, j2, step))
    elif cmd == "levels":                                # a quick check of the landform
        for name, (x, z) in {"start": (-36550, 13988), "paddock": (int(FOCAL[0]), int(FOCAL[1])),
                             "foro sol": (-36772, 14115), "turn 1": (-35508, 14129), "velodrome": (-36356, 14362),
                             "baseball": (-35666, 14264), "pond": (-36050, 15165), "centre": (-36163, 14477),
                             "edge W": (BX1 + 5, 14477), "band W": (BX1 + 100, 14477), "NE": (BX2 - 300, BZ1 + 300)}.items():
            print(f"{name:10} {x} {z}: real y {real_y(x, z):.1f}, target {target(x, z):.1f}, "
                  f"water {lake_dist_m(x, z):.0f} m, edge w {edge_weight(x, z):.2f}")
        print("focal", FOCAL)
    elif cmd == "loop":
        n = int(sys.argv[2]) if len(sys.argv) > 2 else 999
        lap, rest = lap_order()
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
                time.sleep(30)
            n -= 1
        status()


if __name__ == "__main__":
    main()
