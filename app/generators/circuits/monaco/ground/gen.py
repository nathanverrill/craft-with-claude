#!/usr/bin/env python3
"""Circuit de Monaco, the ground: any 128 x 128 tile of the MON plot, in Scar's way.

Run from app/:
    python3 builds/monaco/ground/gen.py prepare           # the whole-plot rasters, once (map.pkl)
    python3 builds/monaco/ground/gen.py order             # the tiles, lap first
    python3 builds/monaco/ground/gen.py tile I J [--dry]  # one tile: chunks, read, grids, put, compare, done
    python3 builds/monaco/ground/gen.py loop [N]          # the next N tiles not done yet
    python3 builds/monaco/ground/gen.py plan              # a top-down picture of the planned ground

Purpose: the land of Monaco, a city stepped down a limestone amphitheatre into the sea.
The focal build is the circuit and its high point, Casino Square (y about 105); the land is
its backdrop. Foreground of the main view (from the harbour): Port Hercule's water and
quays; midground: the terraced slopes, retaining walls and gardens; background: the high
hills of Beausoleil and the Corniche, eased down into the sea at the plot's north and west
edges like headlands.

Heights are the IGN laser scan's bare ground (1 m), kept as they are. The sea is y 62.
Value: rock and wall faces climb dark to light with height and toward the sun (south);
banks go wet to dry (moss at the waterline, sand shelving to gravel, a dark harbour mud);
trees stand where the scan's canopy is (surface minus ground), at their real height, and
palms where the crown is narrow.

Passes per tile (each put as soon as written):
  1. ground: the shell (at least 6 thick, solid to the sea floor at the coast), faces
     (rock, retaining walls, quays), land cover, the sea and harbour water and floor, piers;
  2. trunks and limbs;
  3. crowns, hedges and ground plants.

Map data (c) OpenStreetMap contributors (ODbL); heights IGN LiDAR HD (Etalab Open
Licence 2.0); aerial reference (c) IGN-F / Geoportail.
"""

import json
import math
import os
import pickle
import subprocess
import sys
import time
from array import array
from collections import deque
from pathlib import Path

sys.path.insert(0, os.getcwd())
from bridge import geo  # noqa: E402
from bridge.cube import to_grid  # noqa: E402

HERE = Path("builds/monaco/ground")
MON = Path("builds/monaco")
TILES = HERE / "tiles"
F = json.load(open(MON / "frame.json"))
FRAME = geo.Frame(F["lat0"], F["lon0"], F["scale"], F["x0"], F["z0"], F["y0"], F["base"])
SC = F["scale"]                      # metres a block
BX1, BZ1, BX2, BZ2 = F["world_box"]
NC, NR = BX2 - BX1 + 1, BZ2 - BZ1 + 1
TILE = F["tile"]
NI = (BX2 - BX1) // TILE + 1
NJ = (BZ2 - BZ1) // TILE + 1
SEA_Y = F["sea_y"]                   # the top water block


def B(metres: float) -> float:
    """Metres across, in blocks."""
    return metres / SC


def Y(metres_above_sea: float) -> float:
    """Metres above sea, as a (fractional) world y."""
    return FRAME.y0 + (metres_above_sea - FRAME.base) / FRAME.vscale


NAT_FLOOR = 45                       # the world's own sea floor here (surveyed y 44 to 47)
BLEND = B(F["blend"])                # the edge band
CORRIDOR = B(20)                     # 15 m either side of a ~10 m street: no plants
SHELL = 6                            # least thickness of the ground shell
HARBOUR_FLOOR = Y(-10) - 1           # Port Hercule basin floor, a guess (y 52)
DEEPEST = 40                         # the open sea floor at most this deep (y)
SHELF = 4                            # one block deeper for every SHELF blocks out
SUN = (0.35, 0.72, 0.6)              # light from the south and a little east (x east, y up, z south)
PALM_AREA = 28                       # a crown of at most this many cells on a tall tree is a palm
ROOT = Path(os.getcwd()).parent
BY = "scar"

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


def clamp(v, a, b):
    return a if v < a else b if v > b else v


def bridge(*args, check=False) -> subprocess.CompletedProcess:
    r = subprocess.run([sys.executable, "-m", "bridge", *args], cwd=ROOT, capture_output=True, text=True)
    if check and r.returncode:
        raise SystemExit(f"bridge {' '.join(args[:2])} failed: {r.stdout[-800:]} {r.stderr[-800:]}")
    return r


def status(text: str = "") -> None:
    bridge("status", "agent", BY, *([text] if text else []))


def K(x, z):
    """Raster index of a block inside the world box."""
    return (z - BZ1) * NC + (x - BX1)


def in_box(x, z):
    return BX1 <= x <= BX2 and BZ1 <= z <= BZ2


def tile_of(x, z):
    return (x - BX1) // TILE, (z - BZ1) // TILE


def tile_box(i, j):
    x0, z0 = BX1 + TILE * i, BZ1 + TILE * j
    return x0, z0, x0 + TILE - 1, z0 + TILE - 1


N4 = ((1, 0), (-1, 0), (0, 1), (0, -1))
N8 = N4 + ((1, 1), (1, -1), (-1, 1), (-1, -1))

# -- geometry: map features in world blocks -------------------------------------------


def W(lat, lon):
    return ((lon - FRAME.lon0) * FRAME.east / FRAME.scale + FRAME.x0,
            FRAME.z0 - (lat - FRAME.lat0) * geo.M_PER_DEG / FRAME.scale)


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


def rings_of(f):
    if f.get("rings"):
        return join_rings(f["rings"])
    pts = f.get("points") or []
    if len(pts) > 3 and pts[0] == pts[-1]:
        return [pts]
    return []


def fill_rings(rings_ll):
    """Block cells (x, z) in the box whose centres fall inside the rings (even-odd)."""
    edges = []
    for ring in rings_ll:
        pts = [W(*p) for p in ring]
        if pts[0] != pts[-1]:
            pts.append(pts[0])
        edges += [(a[0], a[1], b[0], b[1]) for a, b in zip(pts, pts[1:])]
    if not edges:
        return []
    zs = [e[1] for e in edges] + [e[3] for e in edges]
    z1, z2 = max(BZ1, math.floor(min(zs))), min(BZ2, math.ceil(max(zs)))
    out = []
    for z in range(z1, z2 + 1):
        cz = z + 0.5
        xs = []
        for ax, az, bx, bz in edges:
            if (az > cz) != (bz > cz):
                xs.append(ax + (cz - az) * (bx - ax) / (bz - az))
        xs.sort()
        for a, b in zip(xs[0::2], xs[1::2]):
            for x in range(max(BX1, math.ceil(a - 0.5)), min(BX2, math.floor(b - 0.5)) + 1):
                out.append((x, z))
    return out


def seg_dist(px, pz, ax, az, bx, bz):
    dx, dz = bx - ax, bz - az
    L = dx * dx + dz * dz
    t = 0 if L == 0 else clamp(((px - ax) * dx + (pz - az) * dz) / L, 0, 1)
    return math.hypot(px - ax - t * dx, pz - az - t * dz)


def buffer_line(pts_ll, r, closed=False):
    """Cells within r blocks of a polyline of [lat, lon]: {(x, z): distance}."""
    pts = [W(*p) for p in pts_ll]
    if closed and pts[0] != pts[-1]:
        pts.append(pts[0])
    out = {}
    for (ax, az), (bx, bz) in zip(pts, pts[1:]):
        for z in range(max(BZ1, math.floor(min(az, bz) - r)), min(BZ2, math.ceil(max(az, bz) + r)) + 1):
            for x in range(max(BX1, math.floor(min(ax, bx) - r)), min(BX2, math.ceil(max(ax, bx) + r)) + 1):
                d = seg_dist(x + 0.5, z + 0.5, ax, az, bx, bz)
                if d <= r and d < out.get((x, z), 1e9):
                    out[x, z] = d
    return out


# -- whole-plot rasters (prepare) ---------------------------------------------------------

# land cover classes
C_URBAN, C_LAWN, C_FLOWER, C_WOOD, C_SCRUB, C_ORCHARD, C_ROCK, C_PEBBLE, C_ASPHALT, C_PITCH, \
    C_PARK, C_EXOTIC, C_CEMETERY, C_PLAY, C_TRACK, C_ROSE, C_PIERTOP = range(17)
# road classes
R_NONE, R_ROAD, R_FOOT, R_STEPS, R_TRACK, R_WALK, R_PLAZA = range(7)
# kinds of column
K_LAND, K_SEA, K_POND, K_FLOAT, K_DIGUE = range(5)

PAVED = {"trunk": 9, "trunk_link": 6, "primary": 9, "secondary": 8, "tertiary": 7, "unclassified": 6,
         "residential": 6, "living_street": 5, "service": 4, "primary_link": 6, "secondary_link": 6,
         "tertiary_link": 5, "motorway_link": 7, "raceway": 9}
FOOT = {"footway": 2.5, "path": 2, "cycleway": 2, "bridleway": 2, "pedestrian": 4, "corridor": 2,
        "platform": 3}


def cover_class(t):
    name = (t.get("name") or "")
    if "Exotique" in name:
        return C_EXOTIC
    if "Roseraie" in name:
        return C_ROSE
    if t.get("natural") in ("bare_rock", "cliff", "rock"):
        return C_ROCK
    if t.get("natural") == "beach":
        return C_ASPHALT if t.get("surface") == "asphalt" else C_PEBBLE
    if t.get("landuse") == "flowerbed":
        return C_FLOWER
    if t.get("landuse") == "forest" or t.get("natural") == "wood":
        return C_WOOD
    if t.get("natural") == "scrub":
        return C_SCRUB
    if t.get("landuse") == "orchard":
        return C_ORCHARD
    if t.get("leisure") == "pitch":
        return C_PITCH
    if t.get("leisure") == "track":
        return C_TRACK
    if t.get("leisure") == "playground":
        return C_PLAY
    if t.get("landuse") == "cemetery" or t.get("amenity") == "grave_yard":
        return C_CEMETERY
    if t.get("leisure") in ("park", "garden"):
        return C_PARK
    if t.get("landuse") in ("grass", "meadow", "village_green") or t.get("natural") == "grassland":
        return C_LAWN
    return None


def load_scan(kind):
    d = json.load(open(f"out/geo/monaco.ign_{kind}.json"))
    s, w, n, e = d["bbox"]
    cols, rows = d["size"]
    H = d["heights"]
    out = array("f", [0.0]) * (NC * NR)
    nod = bytearray(NC * NR)
    for z in range(BZ1, BZ2 + 1):
        lat = FRAME.lat0 + (FRAME.z0 - (z + 0.5)) * FRAME.scale / geo.M_PER_DEG
        r = clamp(int((n - lat) / (n - s) * rows), 0, rows - 1)
        row = H[r]
        base = (z - BZ1) * NC
        for x in range(BX1, BX2 + 1):
            lon = FRAME.lon0 + (x + 0.5 - FRAME.x0) * FRAME.scale / FRAME.east
            c = clamp(int((lon - w) / (e - w) * cols), 0, cols - 1)
            v = row[c]
            k = base + x - BX1
            if v is None:
                nod[k] = 1
                out[k] = -5.0
            else:
                out[k] = v
    return out, nod


def median3(A, mask_skip):
    """3x3 median of A (skipping cells flagged in mask_skip, which keep their value)."""
    out = array("f", A)
    for r in range(1, NR - 1):
        b = r * NC
        for c in range(1, NC - 1):
            k = b + c
            if mask_skip[k]:
                continue
            v = sorted((A[k - NC - 1], A[k - NC], A[k - NC + 1], A[k - 1], A[k], A[k + 1],
                        A[k + NC - 1], A[k + NC], A[k + NC + 1]))
            out[k] = v[4]
    return out


def bfs(seeds, passable, limit):
    """Chebyshev-ish (4-neighbour) distance from seeds over passable cells, capped."""
    D = bytearray([255]) * (NC * NR)
    q = deque()
    for k in seeds:
        D[k] = 0
        q.append(k)
    while q:
        k = q.popleft()
        d = D[k] + 1
        if d > limit:
            continue
        r, c = divmod(k, NC)
        for dc, dr in N4:
            cc, rr = c + dc, r + dr
            if 0 <= cc < NC and 0 <= rr < NR:
                k2 = rr * NC + cc
                if D[k2] > d and passable(k2):
                    D[k2] = d
                    q.append(k2)
    return D


def prepare():
    t0 = time.time()
    print("reading the scan", flush=True)
    G0, gnod = load_scan("ground")
    S, snod = load_scan("surface")
    osm = json.load(open("out/geo/monaco.osm.json"))["features"]
    byid = {f["id"]: f for f in osm}

    # sea: low or no-data cells joined to the open sea; marinas; less piers and structures
    low = bytearray(NC * NR)
    for k in range(NC * NR):
        if gnod[k] or G0[k] < 0.35:
            low[k] = 1
    seeds = [k for k in range(NC * NR) if low[k] and (k < NC or k >= NC * (NR - 1) or k % NC in (0, NC - 1))]
    SEA = bytearray(NC * NR)
    q = deque(seeds)
    for k in seeds:
        SEA[k] = 1
    while q:
        k = q.popleft()
        r, c = divmod(k, NC)
        for dc, dr in N4:
            cc, rr = c + dc, r + dr
            if 0 <= cc < NC and 0 <= rr < NR:
                k2 = rr * NC + cc
                if not SEA[k2] and low[k2]:
                    SEA[k2] = 1
                    q.append(k2)
    MAR = bytearray(NC * NR)
    for f in osm:
        if f["tags"].get("leisure") == "marina":
            for x, z in fill_rings(rings_of(f)):
                MAR[K(x, z)] = 1
    print(f"  sea {sum(SEA)} cells, marina {sum(MAR)} ({time.time() - t0:.0f}s)", flush=True)

    # piers
    PIER = bytearray(NC * NR)          # 1 fixed, 2 floating
    PIERY = {}
    for f in osm:
        t = f["tags"]
        if t.get("man_made") not in ("pier", "breakwater", "groyne"):
            continue
        rings = rings_of(f)
        if rings:
            cells = fill_rings(rings)
        elif f.get("points"):
            cells = list(buffer_line(f["points"], B(1.5)))
        else:
            continue
        kind = 2 if t.get("floating") == "yes" else 1
        surf = sorted(S[K(*c)] for c in cells if not snod[K(*c)])
        top = surf[len(surf) // 2] if surf else 1.0
        for c in cells:
            PIER[K(*c)] = kind
            PIERY[K(*c)] = top

    # buildings (and bridges): no plants, plain ground
    BLD = bytearray(NC * NR)
    for f in osm:
        t = f["tags"]
        if "building" in t or "building:part" in t or t.get("man_made") == "bridge" \
                or t.get("amenity") == "fountain" or t.get("leisure") == "swimming_pool":
            for c in fill_rings(rings_of(f)):
                BLD[K(*c)] = 1
    # cover polygons: bigger first, smaller paint over
    COV = bytearray(NC * NR)           # 0 = urban default
    polys = []
    for f in osm:
        cl = cover_class(f["tags"])
        if cl is None:
            if f["tags"].get("amenity") == "parking" and f["tags"].get("parking") not in ("underground", "multi-storey"):
                cl = C_ASPHALT
            elif f["tags"].get("highway") == "pedestrian" and f["tags"].get("area") == "yes":
                cl = -1
            else:
                continue
        rings = rings_of(f)
        if not rings:
            continue
        cells = fill_rings(rings)
        polys.append((len(cells), cl, cells))
    polys.sort(key=lambda p: -p[0])
    ROAD = bytearray(NC * NR)
    for _, cl, cells in polys:
        for c in cells:
            if cl == -1:
                ROAD[K(*c)] = R_PLAZA
            else:
                COV[K(*c)] = cl
    # roads and paths on the ground
    for f in osm:
        t = f["tags"]
        hw = t.get("highway")
        if f["kind"] != "way" or not hw or t.get("area") == "yes":
            continue
        if t.get("bridge") not in (None, "no") or t.get("tunnel") not in (None, "no", "building_passage") \
                or t.get("layer") not in (None, "0") or t.get("indoor") == "yes":
            continue
        pts = f.get("points") or []
        if len(pts) < 2:
            continue
        if hw in PAVED:
            w = geo.metres(t.get("width")) or PAVED[hw]
            w = clamp(w, 3, 16)
            cls = R_ROAD
        elif hw in FOOT:
            w, cls = FOOT[hw], R_FOOT
        elif hw == "steps":
            w, cls = 2.5, R_STEPS
        elif hw == "track":
            w, cls = 3, R_TRACK
        else:
            continue
        for (x, z), d in buffer_line(pts, B(w) / 2).items():
            k = K(x, z)
            if cls == R_ROAD or ROAD[k] in (R_NONE, R_PLAZA):
                ROAD[k] = cls
    # pavement either side of the paved roads
    for k in range(NC * NR):
        if ROAD[k] == R_ROAD:
            r, c = divmod(k, NC)
            for dc in (-2, -1, 0, 1, 2):
                for dr in (-2, -1, 0, 1, 2):
                    cc, rr = c + dc, r + dr
                    if 0 <= cc < NC and 0 <= rr < NR:
                        k2 = rr * NC + cc
                        if ROAD[k2] == R_NONE and not BLD[k2] and COV[k2] in (C_URBAN,):
                            ROAD[k2] = R_WALK
    print(f"  roads and cover ({time.time() - t0:.0f}s)", flush=True)

    # the track corridor: the lap's centre line and the pit lane
    CORR = bytearray(NC * NR)
    lap = json.load(open("out/geo/monaco.lap_points.json"))
    lines = [lap + lap[:1]]
    for wid in (850261588, 1388331347):
        if wid in byid and byid[wid].get("points"):
            lines.append(byid[wid]["points"])
    for ln in lines:
        for c in buffer_line(ln, CORRIDOR):
            CORR[K(*c)] = 1

    # walls, cliffs, hedges
    LINE = bytearray(NC * NR)          # 1 retaining wall, 2 cliff, 3 hedge
    for f in osm:
        t = f["tags"]
        pts = f.get("points") or []
        if len(pts) < 2:
            continue
        if t.get("natural") == "cliff":
            for c in buffer_line(pts, B(3)):
                LINE[K(*c)] = 2
        elif t.get("barrier") == "retaining_wall":
            for c in buffer_line(pts, B(1.5)):
                if LINE[K(*c)] != 2:
                    LINE[K(*c)] = 1
    HEDGE = set()
    for f in osm:
        t = f["tags"]
        if t.get("barrier") == "hedge" and f.get("points") and len(f["points"]) > 1:
            for (x, z), d in buffer_line(f["points"], 0.75).items():
                HEDGE.add((x, z))

    # ponds and basins on the ground (not on roofs)
    PONDS = []
    for f in osm:
        t = f["tags"]
        if t.get("natural") != "water" or t.get("water") not in (None, "pond", "basin", "reservoir", "lake"):
            continue
        cells = [c for c in fill_rings(rings_of(f)) if not BLD[K(*c)]]
        if len(cells) < 4:
            continue
        PONDS.append(cells)

    G = median3(G0, gnod)

    # the floating breakwater and other large structures standing in the sea
    DIG = bytearray(NC * NR)
    seen = bytearray(NC * NR)
    for k in range(NC * NR):
        if seen[k] or not SEA[k] or snod[k] or S[k] < 1.5 or PIER[k]:
            continue
        comp, q = [], deque([k])
        seen[k] = 1
        while q:
            a = q.popleft()
            comp.append(a)
            r, c = divmod(a, NC)
            for dc, dr in N4:
                cc, rr = c + dc, r + dr
                if 0 <= cc < NC and 0 <= rr < NR:
                    b = rr * NC + cc
                    if not seen[b] and SEA[b] and not snod[b] and S[b] >= 1.5:
                        seen[b] = 1
                        q.append(b)
        if len(comp) >= 4000:
            for a in comp:
                DIG[a] = 1
    print(f"  structures in the sea: {sum(DIG)} cells ({time.time() - t0:.0f}s)", flush=True)

    # marina water: everything in the marina that is not a pier is water (yachts are keralis's)
    for k in range(NC * NR):
        if MAR[k] and not PIER[k]:
            SEA[k] = 1
    # small islands of 'land' standing in the sea (moored yachts) are sea
    seen = bytearray(NC * NR)
    for k in range(NC * NR):
        if seen[k] or SEA[k]:
            continue
        comp, q, touches_edge, has_osm = [], deque([k]), False, False
        seen[k] = 1
        while q and len(comp) < 3000:
            a = q.popleft()
            comp.append(a)
            if BLD[a] or PIER[a] or ROAD[a]:
                has_osm = True
            r, c = divmod(a, NC)
            if r in (0, NR - 1) or c in (0, NC - 1):
                touches_edge = True
            for dc, dr in N4:
                cc, rr = c + dc, r + dr
                if 0 <= cc < NC and 0 <= rr < NR:
                    b = rr * NC + cc
                    if not seen[b] and not SEA[b]:
                        seen[b] = 1
                        q.append(b)
        if len(comp) < 3000 and not q and not touches_edge and not has_osm:
            for a in comp:
                SEA[a] = 1
    for k in range(NC * NR):
        if PIER[k] and G0[k] >= 0.35 and not MAR[k]:
            PIER[k] = 0            # a pier the scan shows as solid ground: ordinary land
    for k in range(NC * NR):
        if PIER[k] and not SEA[k]:
            PIER[k] = 0 if G0[k] >= 0.35 else PIER[k]
    print(f"  sea after marinas and yachts: {sum(SEA)} ({time.time() - t0:.0f}s)", flush=True)

    # distances: from land (for the shelving floor) and from the marina
    land_seed = [k for k in range(NC * NR) if not SEA[k] or PIER[k] == 1]
    DL = bfs(land_seed, lambda k: SEA[k] and PIER[k] != 1, 120)
    DM = bfs([k for k in range(NC * NR) if MAR[k] and SEA[k]], lambda k: SEA[k], 60)
    print(f"  distances ({time.time() - t0:.0f}s)", flush=True)

    # trees from the canopy (surface minus ground), off buildings, roads and the sea
    VEG = bytearray(NC * NR)
    for r in range(1, NR - 1):
        b = r * NC
        for c in range(1, NC - 1):
            k = b + c
            if SEA[k] or BLD[k] or snod[k] or gnod[k]:
                continue
            h = S[k] - G0[k]
            if h < 1.8 or h > 45:
                continue
            nb = (S[k - 1], S[k + 1], S[k - NC], S[k + NC], S[k - NC - 1], S[k + NC + 1], S[k - NC + 1], S[k + NC - 1])
            m = sum(nb) / 8
            var = sum((v - m) ** 2 for v in nb) / 8
            if var < 0.09 and COV[k] in (C_URBAN, C_ASPHALT):
                continue                      # flat: a roof or a canopy not a tree
            VEG[k] = 1
    # drop veg next to buildings (scan bleed at walls) unless clearly a crown
    for k in range(NC * NR):
        if VEG[k]:
            r, c = divmod(k, NC)
            near = any(BLD[(r + dr) * NC + c + dc] for dc, dr in N8 if 0 <= c + dc < NC and 0 <= r + dr < NR)
            if near and S[k] - G0[k] < 4:
                VEG[k] = 0
    # tree tops: canopy maxima within 3 m
    TOPS = []
    R3 = max(2, round(B(3)))
    for r in range(R3, NR - R3):
        b = r * NC
        for c in range(R3, NC - R3):
            k = b + c
            if not VEG[k]:
                continue
            h = S[k] - G0[k]
            if h < 3:
                continue
            ok = True
            for dr in range(-R3, R3 + 1):
                bb = k + dr * NC
                for dc in range(-R3, R3 + 1):
                    if (dr or dc) and VEG[bb + dc]:
                        h2 = S[bb + dc] - G0[bb + dc]
                        if h2 > h or (h2 == h and (dr, dc) < (0, 0)):
                            ok = False
                            break
                if not ok:
                    break
            if ok:
                TOPS.append(k)
    # crowns: veg cells to the nearest top by a flood out from the tops
    OWN = array("i", [-1]) * (NC * NR)
    DD = bytearray([255]) * (NC * NR)
    q = deque()
    for n, k in enumerate(TOPS):
        OWN[k] = n
        DD[k] = 0
        q.append(k)
    while q:
        k = q.popleft()
        d = DD[k] + 1
        if d > B(9):
            continue
        r, c = divmod(k, NC)
        for dc, dr in N4:
            cc, rr = c + dc, r + dr
            if 0 <= cc < NC and 0 <= rr < NR:
                k2 = rr * NC + cc
                if VEG[k2] and DD[k2] > d:
                    DD[k2] = d
                    OWN[k2] = OWN[k]
                    q.append(k2)
    crowns = [[] for _ in TOPS]
    for k in range(NC * NR):
        if OWN[k] >= 0:
            crowns[OWN[k]].append(k)
    TREES = []
    needle = []
    for f in osm:
        t = f["tags"]
        if t.get("natural") == "tree" and f.get("points"):
            x, z = W(*f["points"][0])
            kind = "pine" if t.get("leaf_type") == "needleleaved" else \
                "palm" if (t.get("genus") or "").lower() in ("areca", "phoenix", "washingtonia", "chamaerops", "trachycarpus") \
                else None
            if kind:
                needle.append((x, z, kind))
    for n, k in enumerate(TOPS):
        cells = crowns[n]
        if len(cells) < 4:
            continue
        r, c = divmod(k, NC)
        x, z = BX1 + c, BZ1 + r
        h = S[k] - G0[k]
        rad = max(math.hypot((a % NC) - c, (a // NC) - r) for a in cells) + 0.5
        kind = None
        for nx, nz, nk in needle:
            if abs(nx - x) < 4 and abs(nz - z) < 4:
                kind = nk
        if kind is None:
            if len(cells) <= 12 and h >= 9 and rad <= 2.6:
                kind = "cypress"
            elif len(cells) <= PALM_AREA and h >= 7:
                kind = "palm"
            elif COV[k] in (C_WOOD, C_SCRUB) and rnd(x, z, 3) < 0.35 or (h > 12 and rad > 5 and rnd(x, z, 4) < 0.25):
                kind = "pine"
            else:
                kind = "broad"
        TREES.append({"x": x, "z": z, "h": h, "g": G0[k], "s": S[k], "rad": rad, "kind": kind,
                      "cells": [(BX1 + a % NC, BZ1 + a // NC, S[a]) for a in cells]})
    print(f"  {len(TREES)} trees ({sum(1 for t in TREES if t['kind'] == 'palm')} palms, "
          f"{sum(1 for t in TREES if t['kind'] == 'pine')} pines) ({time.time() - t0:.0f}s)", flush=True)

    data = {"G": G, "G0": G0, "S": S, "SEA": SEA, "MAR": MAR, "PIER": PIER, "PIERY": PIERY, "BLD": BLD,
            "COV": COV, "ROAD": ROAD, "CORR": CORR, "LINE": LINE, "HEDGE": HEDGE, "PONDS": PONDS,
            "DIG": DIG, "DL": DL, "DM": DM, "VEG": VEG, "TREES": TREES}
    (HERE / "map.pkl").write_bytes(pickle.dumps(data, protocol=pickle.HIGHEST_PROTOCOL))
    print(f"prepared in {time.time() - t0:.0f}s", flush=True)
    return data


_MAP = None


def MAPD():
    global _MAP
    if _MAP is None:
        p = HERE / "map.pkl"
        _MAP = pickle.loads(p.read_bytes()) if p.exists() else prepare()
    return _MAP


# -- the target: per column, what it should be ----------------------------------------------


def edge_cap(x, z, land: bool) -> float:
    """The highest the ground may stand near the plot's edge. North and west (the land side)
    ease down at no more than one block a block, like a headland; south and east (the sea
    side) only within 25 blocks of the edge, so the Rock's sea cliffs stand as they are."""
    dn, dw = z - BZ1, x - BX1
    ds, de = BZ2 - z, BX2 - x
    k = 0.72 + 0.16 * fbm(x, z, 90, 11)                         # every face of the ramp different
    d1 = max(0.0, min(dn, dw) + 14 * fbm(x, z, 55, 12))
    cap1 = NAT_FLOOR + k * d1
    d2 = max(0.0, min(ds, de) + 6 * fbm(x, z, 40, 13))
    cap2 = NAT_FLOOR + 0.9 * d2 + 3 * max(0.0, d2 - 25)
    return min(cap1, cap2)


PADDOCK = (1600, 11560, 1700, 11810)   # the quay on the harbour side of the pit lane (photos)


def in_paddock(x, z):
    return PADDOCK[0] <= x <= PADDOCK[2] and PADDOCK[1] <= z <= PADDOCK[3]


class Target:
    """Top-of-solid y, kind and water level per column, for any block in the box (memoised)."""

    def __init__(self):
        self.m = MAPD()
        self.memo = {}
        self.pond = {}
        for cells in self.m["PONDS"]:
            cs = set(cells)
            rim = set()
            for x, z in cells:
                for dx, dz in N4:
                    n = (x + dx, z + dz)
                    if n not in cs and in_box(*n):
                        rim.add(n)
            if not rim:
                continue
            lvl = min(round(Y(self.m["G"][K(*n)])) for n in rim) - 1
            for c in cells:
                self.pond[c] = lvl

    def sea_floor(self, x, z, k):
        m = self.m
        d = m["DL"][k]
        f = SEA_Y - 1 - d / SHELF
        if m["MAR"][k]:
            f = HARBOUR_FLOOR
        elif m["DM"][k] < 60:
            f = min(f, HARBOUR_FLOOR + m["DM"][k] / 5)
        f = max(DEEPEST, f) + 1.2 * fbm(x, z, 23, 21)
        de = min(x - BX1, BX2 - x, z - BZ1, BZ2 - z)
        w = smoothstep(de / BLEND)
        return NAT_FLOOR + (f - NAT_FLOOR) * w

    def get(self, x, z):
        """(kind, top y, water level y or None, deck y or None, cut)."""
        if (x, z) in self.memo:
            return self.memo[x, z]
        if not in_box(x, z):
            v = (K_SEA, NAT_FLOOR, SEA_Y, None, False)
            self.memo[x, z] = v
            return v
        m = self.m
        k = K(x, z)
        cap = edge_cap(x, z, True)
        if m["SEA"][k] and not m["MAR"][k] and in_paddock(x, z):
            v = (K_LAND, round(Y(max(m["G0"][k], 1.0))), None, None, False)   # the paddock quay, paved
        elif m["SEA"][k]:
            f = round(min(self.sea_floor(x, z, k), cap))
            f = min(f, SEA_Y - 1)
            pier = m["PIER"][k]
            if m["DIG"][k]:
                deck = round(Y(clamp(m["S"][k], 1, 6)))
                v = (K_DIGUE, f, SEA_Y, deck, False)
            elif pier == 2:
                v = (K_FLOAT, f, SEA_Y, SEA_Y + 1, False)
            elif pier == 1:
                top = round(Y(clamp(m["PIERY"].get(k, 1.0), 0.6, 3.0)))
                v = (K_LAND, top, None, None, False)
            else:
                v = (K_SEA, f, SEA_Y, None, False)
        else:
            real = Y(m["G"][k])
            top = min(real, cap)
            cut = real - top > 1.5
            t = round(top)
            if t <= SEA_Y - 1 and cut:
                v = (K_SEA, t, SEA_Y, None, cut)        # the edge ramp runs on under the sea
            elif t <= SEA_Y - 1:
                v = (K_LAND, t, None, None, False)      # a dry pit below sea level (a ramp, an underpass)
            elif (x, z) in self.pond and not cut:
                lvl = self.pond[x, z]
                v = (K_POND, lvl - 2, lvl, None, False)
            else:
                v = (K_LAND, t, None, None, cut)
        self.memo[x, z] = v
        return v

    def solid_top(self, x, z):
        """The top of the solid part (the sea or pond floor under water)."""
        return self.get(x, z)[1]


# -- the world's own columns -----------------------------------------------------------------

AIRS = ("air", "cave_air", "void_air")
WATERY = ("water", "kelp", "kelp_plant", "seagrass", "tall_seagrass", "bubble_column")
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


def read_natural(x, z):
    """{y: block} for the column from y 20 up to the highest non-air, as saved; None if
    the chunk was never generated."""
    secs = world()._chunk(x >> 4, z >> 4)
    if not secs:
        return None
    col = {}
    for sy in sorted(secs, reverse=True):
        if sy * 16 + 15 < 20:
            break
        sec = secs[sy]
        for ly in range(15, -1, -1):
            y = sy * 16 + ly
            if y < 20:
                break
            b = sec[(ly << 8) | ((z & 15) << 4) | (x & 15)]
            if b not in AIRS:
                col[y] = b
    return col


def nat_summary(col):
    """(floor y: the top solid under any water, top y: highest non-air)."""
    if not col:
        return None
    top = max(col)
    floor = None
    for y in sorted(col, reverse=True):
        if col[y].split("[")[0] not in WATERY:
            floor = y
            break
    return floor, top


# -- blocks --------------------------------------------------------------------------------

ROCK = ["tuff", "andesite", "stone", "diorite", "calcite"]       # dark base to light top


def rock_block(x, y, z, base, top, facing_sun):
    t = 0.45 * (y - base) / max(1, top - base) + 0.4 * clamp((y - 63) / 170, 0, 1) \
        + 0.18 * fbm(x + y * 0.7, z - y * 0.3, 7, 31) + 0.18 * facing_sun
    i = clamp(int(t * len(ROCK)), 0, len(ROCK) - 1)
    return ROCK[i]


def wall_style(x, z):
    v = vnoise(x, z, 38, 41)
    return "render" if v > 0.25 else "rubble" if v < -0.45 else "masonry"


def wall_block(x, y, z, base, top, shade):
    st = wall_style(x, z)
    low = y - base <= 1
    if st == "render":
        if y == top - 1:
            return "cut_sandstone"
        return "smooth_sandstone" if not (low and shade) else "sandstone"
    if st == "rubble":
        if low and shade:
            return "mossy_cobblestone"
        return "cobblestone" if rnd(x, y, z, 5) < 0.7 else "andesite"
    if low and (shade or rnd(x, y, z, 6) < 0.3):
        return "mossy_stone_bricks"
    return "cracked_stone_bricks" if rnd(x, y, z, 7) < 0.06 else "stone_bricks"


def quay_block(x, y, z):
    if SEA_Y - 2 <= y <= SEA_Y + 1:
        return "mossy_stone_bricks"                     # wet at the waterline
    if y < SEA_Y - 2:
        return "mossy_stone_bricks" if rnd(x, y, z, 8) < 0.5 else "stone_bricks"
    return "stone_bricks"


GREENS = (C_LAWN, C_FLOWER, C_WOOD, C_SCRUB, C_ORCHARD, C_PARK, C_EXOTIC, C_CEMETERY, C_ROSE)


class Plan:
    def __init__(self, i, j, T: Target):
        self.i, self.j = i, j
        self.tx1, self.tz1, self.tx2, self.tz2 = tile_box(i, j)
        self.T = T
        self.m = T.m

    def own(self, x, z):
        return self.tx1 <= x <= self.tx2 and self.tz1 <= z <= self.tz2 and in_box(x, z)

    def green(self, x, z):
        k = K(x, z)
        return self.m["COV"][k] in GREENS or (self.m["VEG"][k] and self.m["COV"][k] == C_URBAN
                                              and not self.m["ROAD"][k] and not self.m["BLD"][k])

    def coastal(self, x, z, r=2):
        for dx in range(-r, r + 1):
            for dz in range(-r, r + 1):
                if self.T.get(x + dx, z + dz)[0] != K_LAND:
                    return True
        return False

    def face_class(self, x, z, height, cut):
        m = self.m
        k = K(x, z)
        if m["LINE"][k] == 2 or m["COV"][k] == C_ROCK or cut:
            return "rock"
        if m["LINE"][k] == 1:
            return "wall"
        sea_nb = any(self.T.get(x + dx, z + dz)[0] in (K_SEA, K_FLOAT, K_DIGUE) for dx, dz in N4)
        if self.green(x, z) or m["COV"][k] == C_EXOTIC:
            if height >= 3:
                return "rock"
            return "soil"
        if sea_nb:
            return "quay"
        if m["ROAD"][k] or m["BLD"][k] or m["COV"][k] == C_URBAN:
            return "wall"
        return "rock" if height >= 3 else "soil"

    def surface_block(self, x, z, top, cut):
        m = self.m
        k = K(x, z)
        cov, road = m["COV"][k], m["ROAD"][k]
        n1 = fbm(x, z, 14, 51)
        n2 = vnoise(x, z, 5, 52)
        if cut:                                          # the headland ramps at the plot's edge
            if self.slope(x, z) >= 3:
                return rock_block(x, top, z, top - 6, top, 0.3)
            return "coarse_dirt" if n1 > 0.55 else "podzol" if n1 < -0.62 else \
                "rooted_dirt" if n2 > 0.85 else "grass_block"
        if m["PIER"][k] == 1 and m["SEA"][k]:
            return "smooth_stone"
        if m["BLD"][k]:
            return "stone"
        if m["CORR"][k] and road in (R_ROAD, R_NONE, R_WALK, R_PLAZA):
            return "gray_concrete" if road == R_ROAD else "smooth_stone"
        if road == R_ROAD:
            return "gray_concrete"
        if road == R_STEPS:
            return "stone_bricks"
        if road == R_TRACK:
            return "dirt_path" if n2 > -0.3 else "coarse_dirt"
        if road in (R_FOOT, R_PLAZA):
            if self.green(x, z):
                return "smooth_sandstone" if n2 > -0.5 else "sandstone"
            return "smooth_stone" if road == R_FOOT else ("polished_diorite" if n1 > 0.2 else "smooth_stone")
        if road == R_WALK:
            return "smooth_stone"
        if cov == C_ASPHALT:
            return "gray_concrete"
        if cov == C_PEBBLE:
            return "gravel" if n2 > -0.2 else "cobblestone"
        if cov == C_PITCH:
            return "green_concrete"
        if cov == C_TRACK:
            return "terracotta"
        if cov == C_PLAY:
            return "smooth_sandstone" if n2 > 0 else "grass_block"
        if cov == C_ROCK:
            return rock_block(x, top, z, top - 8, top, 0.5)
        if self.coastal(x, z, 1) and not self.green(x, z):
            return "smooth_stone"                            # the quay's coping
        if cov == C_EXOTIC:
            s = self.slope(x, z)
            if s >= 2.5:
                return rock_block(x, top, z, top - 10, top, 0.6)
            return "sand" if n2 > 0.35 else "coarse_dirt" if n1 > 0.15 else "red_sand" if n2 < -0.6 else "grass_block"
        if self.green(x, z):
            under = self.m["VEG"][k]
            if self.slope(x, z) >= 3:
                return rock_block(x, top, z, top - 6, top, 0.4)
            if cov in (C_WOOD, C_SCRUB):
                return "podzol" if n1 > 0.35 else "coarse_dirt" if n2 > 0.4 else "grass_block"
            if under and n1 > 0.2:
                return "moss_block" if n2 > 0.1 else "rooted_dirt"
            if n1 < -0.5:
                return "coarse_dirt"                         # a dry patch, a little at a time
            return "grass_block"
        # the city's default ground: paving in big quiet patches
        return "polished_andesite" if n1 > 0.45 else "smooth_stone"

    def slope(self, x, z):
        t = self.T.solid_top(x, z)
        return max(abs(t - self.T.solid_top(x + dx, z + dz)) for dx, dz in N4)

    def under_block(self, surface, depth):
        if surface in ("grass_block", "podzol", "coarse_dirt", "moss_block", "rooted_dirt", "dirt_path"):
            return "dirt" if depth <= 3 else "stone"
        if surface in ("sand", "red_sand"):
            return ("sandstone" if surface == "sand" else "red_sandstone") if depth <= 2 else "stone"
        if surface == "gravel":
            return "stone"
        return "stone"


# -- the ground pass -----------------------------------------------------------------------


def floor_block(x, z, f, marina, d):
    n = vnoise(x, z, 9, 61)
    if marina:
        return "mud" if n > -0.3 else "gravel"            # the harbour's dark floor
    if f >= SEA_Y - 5:
        return "sand"
    if f >= 50:
        return "sand" if n > -0.1 else "gravel"
    return "gravel" if n > -0.4 else "clay"


def build_ground(p: Plan):
    T, m = p.T, p.m
    ground, plants = {}, {}
    nat_rec = {}
    for z in range(p.tz1, p.tz2 + 1):
        for x in range(p.tx1, p.tx2 + 1):
            if not in_box(x, z):
                continue
            k = K(x, z)
            kind, top, lvl, deck, cut = T.get(x, z)
            col = read_natural(x, z)
            ns = nat_summary(col)
            nat_rec[f"{x},{z}"] = ns
            nfloor, ntop = ns if ns else (None, None)
            nbt = [T.solid_top(x + dx, z + dz) for dx, dz in N4]
            nbmin = min(nbt)

            def natb(y):
                return (col or {}).get(y, "air").split("[")[0]

            if kind == K_LAND:
                surf = p.surface_block(x, z, top, cut)
                thick = max(SHELL, top - nbmin + 2)
                bottom = top - thick + 1
                if p.coastal(x, z):
                    bottom = min(bottom, min(nbmin, top - SHELL) - 1)
                # solid land: no old sea or hollow left under it, down to the world's own floor
                if nfloor is not None and nfloor < bottom:
                    bottom = max(nfloor + 1, 20)
                elif nfloor is None:
                    bottom = min(bottom, NAT_FLOOR)
                face_cls = p.face_class(x, z, top - nbmin, cut) if top - nbmin >= 1 else None
                sun = 0.0
                for (dx, dz), t2 in zip(N4, nbt):
                    if t2 < top:
                        sun = max(sun, dx * SUN[0] + dz * SUN[2])
                shade = sun <= 0.1
                for y in range(top, bottom - 1, -1):
                    if y == top:
                        b = surf
                    else:
                        exposed = y > nbmin
                        if exposed and face_cls:
                            if face_cls == "rock":
                                b = "coarse_dirt" if (y >= top - 1 and p.green(x, z) and top - nbmin >= 3) \
                                    else rock_block(x, y, z, nbmin, top, sun)
                                if y <= SEA_Y + 1 and any(T.get(x + dx, z + dz)[0] != K_LAND for dx, dz in N4):
                                    b = "mossy_cobblestone" if rnd(x, y, z, 9) < 0.6 else "tuff"
                            elif face_cls == "quay":
                                b = quay_block(x, y, z)
                            elif face_cls == "wall":
                                b = wall_block(x, y, z, nbmin + 1, top, shade)
                            else:
                                b = "coarse_dirt" if y == top - 1 else "dirt"
                        else:
                            b = p.under_block(surf, top - y)
                    if natb(y) != b:
                        ground[x, y, z] = b
                # clear what the world had above
                if ntop is not None:
                    for y in range(top + 1, ntop + 1):
                        if natb(y) not in AIRS:
                            ground[x, y, z] = "air"
            else:
                f = top
                marina = bool(m["MAR"][k])
                fb = floor_block(x, z, f, marina, m["DL"][k]) if kind != K_POND else \
                    ("clay" if rnd(x, z, 3) < 0.5 else "mud")
                ground[x, f, z] = fb
                low = (nfloor if nfloor is not None else f - 4)
                thick = max(4, f - nbmin + 2)
                for y in range(f - 1, min(f - thick, low + 1) - 1, -1):
                    if y < 20:
                        break
                    b = ("sandstone" if fb == "sand" else "dirt" if fb == "mud" else "stone") if f - y <= 2 else "stone"
                    if natb(y) != b:
                        ground[x, y, z] = b
                for y in range(f + 1, lvl + 1):
                    if natb(y) != "water":
                        ground[x, y, z] = "water"
                top_clear = lvl + 1
                if kind == K_FLOAT:
                    ground[x, deck, z] = "smooth_stone"
                    top_clear = deck + 1
                elif kind == K_DIGUE:
                    for y in range(deck, SEA_Y - 6, -1):
                        ground[x, y, z] = "smooth_stone" if y == deck else "stone_bricks" if y > SEA_Y - 3 else "mossy_stone_bricks"
                    top_clear = deck + 1
                if ntop is not None:
                    for y in range(top_clear, ntop + 1):
                        if natb(y) not in AIRS:
                            ground[x, y, z] = "air"
                # seagrass meadows on the sandy shelf (Posidonia), in splotches
                if kind == K_SEA and not marina and fb in ("sand", "gravel") and 46 <= f <= SEA_Y - 4 \
                        and fbm(x, z, 26, 71) > 0.25 and rnd(x, z, 72) < 0.55:
                    plants[x, f + 1, z] = "seagrass"
    return ground, plants, nat_rec


# -- trees -----------------------------------------------------------------------------------

LEAVES = {"broad": ["dark_oak_leaves", "oak_leaves", "azalea_leaves"],
          "pine": ["spruce_leaves", "spruce_leaves", "oak_leaves"],
          "palm": ["jungle_leaves", "jungle_leaves", "oak_leaves"]}
WOOD = {"broad": "oak_log", "pine": "spruce_log", "palm": "jungle_log", "holm": "dark_oak_log"}


def leaf(name):
    return f"{name}[persistent=true]"


def log(name, axis="y"):
    return f"{name}[axis={axis}]"


def grow_tree(t, T: Target):
    """{(x, y, z): block} for wood and leaves of one tree, from the scan's crown."""
    wood, leaves = {}, {}
    x0, z0 = t["x"], t["z"]
    base = T.solid_top(x0, z0) + 1
    apex = round(Y(t["s"]))
    h = apex - base + 1
    kind = t["kind"]
    seed = h32(x0, z0, 1)
    if h < 3:
        return wood, leaves
    if kind == "palm":
        trunk_h = max(3, h - 2)
        lean = ((seed % 3) - 1, ((seed >> 3) % 3) - 1)
        for dy in range(trunk_h):
            f = dy / max(1, trunk_h - 1)
            ox, oz = round(lean[0] * f * f * 1.5), round(lean[1] * f * f * 1.5)
            wood[x0 + ox, base + dy, z0 + oz] = log("jungle_log")
        cx, cz = x0 + round(lean[0] * 1.5), z0 + round(lean[1] * 1.5)
        cy = base + trunk_h
        leaves[cx, cy, cz] = leaf("jungle_leaves")
        L = 3 + (seed >> 6) % 2 + (1 if h > 12 else 0)
        dirs = N8
        for n, (dx, dz) in enumerate(dirs):
            ln = L - (1 if (seed >> (8 + n)) & 1 else 0) - (1 if dx and dz else 0)
            for s in range(1, ln + 1):
                y = cy + (1 if s == 1 else 0) - (1 if s >= ln - 1 and s > 2 else 0) - (1 if s == ln and ln > 3 else 0)
                leaves[cx + dx * s, y, cz + dz * s] = leaf("jungle_leaves" if s < ln else "oak_leaves")
        leaves[cx, cy + 1, cz] = leaf("jungle_leaves")
        return wood, leaves
    if kind == "cypress":                     # Italian cypress: a dark column, a trunk inside
        lean = (seed % 5 == 0)
        for dy in range(h - 1):
            wood[x0, base + dy, z0] = log("spruce_log")
        top = base + h - 1
        for y in range(base + 1, top + 1):
            f = (y - base) / max(1, h - 1)
            r = 1.4 if f < 0.75 else 1.0 if f < 0.92 else 0.0
            for dx in (-1, 0, 1):
                for dz in (-1, 0, 1):
                    if math.hypot(dx, dz) <= r or (dx == 0 and dz == 0):
                        if (x0 + dx, y, z0 + dz) in wood:
                            continue
                        sun = dx * SUN[0] + dz * SUN[2]
                        leaves[x0 + dx, y, z0 + dz] = leaf("oak_leaves" if sun > 0.3 and rnd(x0 + dx, y, z0 + dz, 5) < 0.5
                                                           else "spruce_leaves")
        leaves[x0, top + 1, z0] = leaf("spruce_leaves")
        return wood, leaves
    crown_top = {(cx, cz): round(Y(s)) for cx, cz, s in t["cells"]}
    rad = max(1.5, t["rad"])
    depth0 = max(2, round(h * (0.55 if kind == "broad" else 0.45)))
    pal = LEAVES[kind]
    wname = WOOD[kind] if not (kind == "broad" and rnd(x0, z0, 9) < 0.35) else WOOD["holm"]
    # the trunk leans a little, toward the open side, as if to the light
    lx, lz = (((seed >> 4) % 3) - 1), (((seed >> 7) % 3) - 1)
    tx, tz = x0 - lx, z0 - lz          # base offset so the top is at the crown's peak
    if T.solid_top(tx, tz) + 1 != base or h < 7:
        tx, tz = x0, z0
    trunk_top = apex - max(1, depth0 // 2)
    for y in range(base, trunk_top + 1):
        f = (y - base) / max(1, trunk_top - base)
        px = round(tx + (x0 - tx) * f)
        pz = round(tz + (z0 - tz) * f)
        wood[px, y, pz] = log(wname)
        if h >= 16 and y < base + h // 3:                   # a big trunk: two blocks thick low down
            wood[px + 1, y, pz] = log(wname)
    if h >= 10:                                              # root flare at the foot
        for n, (dx, dz) in enumerate(N4):
            if (seed >> (12 + n)) & 1:
                wood[tx + dx, base, tz + dz] = log(wname, "x" if dx else "z")
    # limbs: from the trunk out toward the crown's edge
    nlimb = 2 + (seed >> 16) % 3 if h >= 7 else 0
    cells = list(crown_top)
    for n in range(nlimb):
        if not cells:
            break
        ex, ez = cells[h32(seed, n) % len(cells)]
        sy = base + int((0.45 + 0.25 * rnd(seed, n, 2)) * (trunk_top - base))
        ey = min(crown_top[ex, ez] - 2, sy + 4)
        dist = max(abs(ex - x0), abs(ez - z0))
        if dist < 2:
            continue
        for s in range(1, dist):
            f = s / dist
            px, pz = round(x0 + (ex - x0) * f), round(z0 + (ez - z0) * f)
            py = round(sy + (ey - sy) * f)
            axis = "x" if abs(ex - x0) >= abs(ez - z0) else "z"
            wood[px, py, pz] = log(wname, axis)
    # leaves: from the scan's canopy top down, deeper at the middle; shaded by the sun
    for (cx, cz), ctop in crown_top.items():
        r = math.hypot(cx - x0, cz - z0)
        f = clamp(r / rad, 0, 1)
        dep = max(1, round(depth0 * (1 - f ** 1.6)) + (1 if rnd(cx, cz, 13) < 0.3 else 0))
        low = max(base + 2, ctop - dep + 1)
        for y in range(low, ctop + 1):
            ox, oy, oz = cx - x0, y - (apex - depth0 / 2), cz - z0
            L = math.sqrt(ox * ox + oy * oy + oz * oz) or 1
            e = (ox * SUN[0] + oy * SUN[1] + oz * SUN[2]) / L
            shell = 1 if (y == ctop or y == low or f > 0.8) else 0
            idx = clamp(int(1 + e * 1.3 + 0.5 * shell - (0.6 if y == low else 0) + 0.3 * rnd(cx, y, cz, 14)), 0, 2)
            leaves[cx, y, cz] = leaf(pal[idx])
        # a few hanging pieces under the crown
        if f > 0.4 and rnd(cx, cz, 15) < 0.07 and low - 2 > base + 1:
            leaves[cx, low - 1, cz] = leaf(pal[0])
            if rnd(cx, cz, 16) < 0.4:
                leaves[cx, low - 2, cz] = leaf(pal[0])
    # one dead stub branch on some older trees
    if h >= 9 and rnd(seed, 17) < 0.3:
        dx, dz = N4[seed % 4]
        sy = base + h // 3
        for s in (1, 2):
            if (x0 + dx * s, sy, z0 + dz * s) not in leaves:
                wood[x0 + dx * s, sy, z0 + dz * s] = log("stripped_" + wname if not wname.startswith("stripped") else wname,
                                                         "x" if dx else "z")
    return wood, leaves


def tree_index(trees):
    idx = {}
    for n, t in enumerate(trees):
        idx.setdefault(tile_of(t["x"], t["z"]), []).append(n)
    return idx


_TIDX = None


def plant_pass(p: Plan, ground):
    """Trunks, crowns, hedges and ground plants for the tile (cells kept inside it)."""
    global _TIDX
    T, m = p.T, p.m
    if _TIDX is None:
        _TIDX = tree_index(m["TREES"])
    trunks, crowns, plants = {}, {}, {}

    def blocked(x, z):
        k = K(x, z)
        return m["CORR"][k] or m["BLD"][k]

    def over_way(x, y, z):
        k = K(x, z)
        return m["ROAD"][k] and y <= T.solid_top(x, z) + 4

    for di in (-1, 0, 1):
        for dj in (-1, 0, 1):
            for n in _TIDX.get((p.i + di, p.j + dj), []):
                t = m["TREES"][n]
                if blocked(t["x"], t["z"]) or T.get(t["x"], t["z"])[0] != K_LAND or T.get(t["x"], t["z"])[4]:
                    continue
                if m["ROAD"][K(t["x"], t["z"])] in (R_ROAD, R_STEPS):
                    continue
                wood, leaves = grow_tree(t, T)
                for part, out in ((wood, trunks), (leaves, crowns)):
                    for (x, y, z), b in part.items():
                        if not p.own(x, z) or blocked(x, z) or over_way(x, y, z):
                            continue
                        kind, top = T.get(x, z)[:2]
                        if kind != K_LAND or y <= top or y > 318:
                            continue
                        if out is crowns and (x, y, z) in trunks:
                            continue
                        out[x, y, z] = b
    # hedges: two high, off roads and the corridor
    for (x, z) in m["HEDGE"]:
        if not p.own(x, z) or blocked(x, z) or m["ROAD"][K(x, z)]:
            continue
        kind, top = T.get(x, z)[:2]
        if kind != K_LAND:
            continue
        for y in (top + 1, top + 2):
            crowns[x, y, z] = leaf("azalea_leaves" if rnd(x, y, z, 21) < 0.35 else "oak_leaves")
    # ground plants: subtle, clumped, few kinds a bed
    for z in range(p.tz1, p.tz2 + 1):
        for x in range(p.tx1, p.tx2 + 1):
            if not in_box(x, z) or blocked(x, z):
                continue
            k = K(x, z)
            kind, top, _, _, cut = T.get(x, z)
            if kind != K_LAND or m["ROAD"][k]:
                continue
            sb = ground.get((x, top, z))
            if sb is None:
                continue
            y = top + 1
            if (x, y, z) in trunks or (x, y, z) in crowns:
                continue
            cov = m["COV"][k]
            r = rnd(x, z, 31)
            clump = fbm(x, z, 9, 32)
            if cov == C_EXOTIC and sb in ("sand", "red_sand") and clump > 0.1 and r < 0.12:
                if all(T.solid_top(x + dx, z + dz) < y for dx, dz in N4):
                    hgt = 1 + h32(x, z, 33) % 3
                    for dy in range(hgt):
                        plants[x, y + dy, z] = "cactus"
                continue
            if cov == C_EXOTIC and sb in ("coarse_dirt", "sand", "red_sand", "grass_block") and r < 0.08:
                plants[x, y, z] = "dead_bush" if clump < 0 else "short_dry_grass"
                continue
            if sb not in ("grass_block", "moss_block", "podzol", "coarse_dirt", "rooted_dirt"):
                continue
            if cov in (C_FLOWER, C_ROSE):
                if clump > -0.1 and r < 0.45:
                    if cov == C_ROSE:
                        plants[x, y, z] = "poppy" if r < 0.3 else "pink_tulip" if r < 0.4 else "white_tulip"
                    else:
                        plants[x, y, z] = "oxeye_daisy" if vnoise(x, z, 6, 34) > -0.2 else "allium"
                continue
            if sb == "grass_block":
                if clump > 0.45 and r < 0.25:
                    plants[x, y, z] = "bush"
                elif r < 0.14:
                    plants[x, y, z] = "short_grass"
                elif cov in (C_PARK, C_LAWN) and clump < -0.55 and r < 0.3:
                    plants[x, y, z] = "lily_of_the_valley" if r < 0.2 else "azure_bluet"
                elif cov in (C_WOOD, C_SCRUB, C_PARK) and clump > 0.3 and r > 0.96:
                    plants[x, y, z] = "flowering_azalea" if r > 0.993 else "azalea"
            elif sb in ("podzol", "coarse_dirt") and cov in (C_WOOD, C_SCRUB) and r < 0.08:
                plants[x, y, z] = "fern" if clump > 0 else "sweet_berry_bush[age=1]" if r < 0.01 else "short_grass"
            elif sb == "moss_block" and r < 0.12:
                plants[x, y, z] = "fern"
    for k in list(plants):
        b = plants[k]
        if b.endswith("half=lower]") and plants.get((k[0], k[1] + 1, k[2]), "").split("[")[0] != b.split("[")[0]:
            del plants[k]
        elif b.endswith("half=upper]") and plants.get((k[0], k[1] - 1, k[2]), "").split("[")[0] != b.split("[")[0]:
            del plants[k]
    for k in list(plants):
        if k in trunks or k in crowns:
            del plants[k]
    return trunks, crowns, plants


# -- the protocol for one tile -----------------------------------------------------------------


def done_tiles() -> set:
    p = MON / "ground_done.json"
    try:
        return {tuple(v) for v in json.loads(p.read_text())}
    except (FileNotFoundError, json.JSONDecodeError):
        return set()


def mark_done(i, j):
    p = MON / "ground_done.json"
    try:
        done = json.loads(p.read_text())
    except (FileNotFoundError, json.JSONDecodeError):
        done = []
    if [i, j] not in done:
        done.append([i, j])
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(done))
    tmp.replace(p)


def generate_chunks(i, j):
    x1, z1, x2, z2 = tile_box(i, j)
    x1, z1, x2, z2 = max(x1, BX1), max(z1, BZ1), min(x2, BX2), min(z2, BZ2)
    bridge("cmd", f"forceload add {x1} {z1} {x2} {z2}", check=True)
    pts = [(x1, z1), (x2, z1), (x1, z2), (x2, z2), ((x1 + x2) // 2, (z1 + z2) // 2)]
    for _ in range(90):
        if all("passed" in bridge("cmd", f"execute if loaded {x} 0 {z}").stdout for x, z in pts):
            break
        time.sleep(2)
    time.sleep(1)
    bridge("cmd", f"forceload remove {x1} {z1} {x2} {z2}")
    bridge("cmd", "save-all flush")
    time.sleep(1)
    global _world
    _world = None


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


_TARGET = None


def target():
    global _TARGET
    if _TARGET is None:
        _TARGET = Target()
    return _TARGET


def do_tile(i, j, dry=False):
    t0 = time.time()
    say = f"Monaco: ground tile {i},{j}"
    if not dry:
        status(f"Ground tile {i},{j}")
        generate_chunks(i, j)
    T = target()
    p = Plan(i, j, T)
    ground, seagrass, nat_rec = build_ground(p)
    trunks, crowns, plants = plant_pass(p, {**{k: v for k, v in ground.items()}, **_surface_of(p)})
    plants.update(seagrass)
    for k in trunks:
        ground.pop(k, None)
    for k in list(ground):
        if ground[k] == "air" and (k in crowns or k in plants):
            del ground[k]
    (HERE / "natural").mkdir(parents=True, exist_ok=True)
    nfile = HERE / "natural" / f"{i}_{j}.json"
    if not nfile.exists():
        nfile.write_text(json.dumps(nat_rec))
    info = (f"tile {i},{j}: {len(ground)} ground, {len(trunks)} wood, {len(crowns)} leaves, "
            f"{len(plants)} plants; plan {time.time() - t0:.0f}s")
    print(info, flush=True)
    g1 = TILES / f"ground_{i}_{j}.grid.json"
    g2 = TILES / f"trunks_{i}_{j}.grid.json"
    g3 = TILES / f"crowns_{i}_{j}.grid.json"
    o1 = write_grid(p, ground, f"Monaco ground {i} {j}", g1) if ground else None
    o2 = write_grid(p, trunks, f"Monaco trunks {i} {j}", g2) if trunks else None
    o3 = write_grid(p, {**crowns, **plants}, f"Monaco crowns {i} {j}", g3) if crowns or plants else None
    if dry:
        return
    res = []
    if o1:
        res.append(put_and_check(g1, o1, say))
    if o2:
        status(f"Trunks tile {i},{j}")
        res.append(put_and_check(g2, o2, say))
    if o3:
        status(f"Leaves tile {i},{j}")
        res.append(put_and_check(g3, o3, say))
    mark_done(i, j)
    print(f"  done in {time.time() - t0:.0f}s; " + " / ".join(res), flush=True)


def _surface_of(p: Plan):
    """The surface block of every land column of the tile, as planned (for the plant pass,
    which needs it even where the world already held that block)."""
    out = {}
    for z in range(p.tz1, p.tz2 + 1):
        for x in range(p.tx1, p.tx2 + 1):
            if not in_box(x, z):
                continue
            kind, top, _, _, cut = p.T.get(x, z)
            if kind == K_LAND:
                out[x, top, z] = p.surface_block(x, z, top, cut)
    return out


def pit_cells(p: Plan):
    out = set()
    for z in range(p.tz1, p.tz2 + 1):
        for x in range(p.tx1, p.tx2 + 1):
            if in_box(x, z) and not p.m["SEA"][K(x, z)]:
                kind, top = p.T.get(x, z)[:2]
                if kind == K_LAND and top <= SEA_Y - 1:
                    out.add((x, z))
    return out


def patch_pits(i, j):
    """For a built tile: rewrite the dry pits below sea level and the walls round them, only
    up to each column's ground (nothing anyone built above is touched)."""
    T = target()
    p = Plan(i, j, T)
    pits = pit_cells(p)
    if not pits:
        print(f"tile {i},{j}: no pits")
        return
    near = {(x + dx, z + dz) for x, z in pits for dx in range(-2, 3) for dz in range(-2, 3)}
    ground, _, _ = build_ground(p)
    cells = {}
    for (x, y, z), b in ground.items():
        if (x, z) not in near:
            continue
        top = T.solid_top(x, z)
        if (x, z) in pits and y <= SEA_Y or y <= top:
            cells[x, y, z] = b
    path = TILES / f"pits_{i}_{j}.grid.json"
    o = write_grid(p, cells, f"Monaco pits {i} {j}", path)
    print(f"tile {i},{j}: {len(pits)} pit columns, {len(cells)} cells;",
          put_and_check(path, o, f"Monaco: ground fix tile {i},{j}"), flush=True)


SOLIDS_SKIP = AIRS + WATERY


def solidify(i, j):
    """For a built tile: fill the old sea (and any hollow) left under the land's shell with
    stone, down to the world's own sea floor. Under the track corridor and building
    footprints only the old seawater (y 62 and below) is filled, never air, so tunnels and
    basements others carve are kept. Nothing at or above a column's ground changes."""
    T = target()
    p = Plan(i, j, T)
    nat = natural_tile_cache(i, j) or {}
    cells = {}
    for z in range(p.tz1, p.tz2 + 1):
        for x in range(p.tx1, p.tx2 + 1):
            if not in_box(x, z):
                continue
            kind, top = T.get(x, z)[:2]
            if kind != K_LAND:
                continue
            k = K(x, z)
            col = read_natural(x, z) or {}
            ns = nat.get((x, z))
            floor = ns[0] if ns else None
            strict = bool(p.m["CORR"][k] or p.m["BLD"][k])
            y = top - 1
            while y > 20 and col.get(y, "air").split("[")[0] not in SOLIDS_SKIP:
                y -= 1                     # down through the shell
            while y > 20:
                b = col.get(y, "air").split("[")[0]
                if b not in SOLIDS_SKIP:
                    if floor is None or y <= floor:
                        break
                    y -= 1                 # something solid inside the old sea: leave it
                    continue
                if floor is not None and y <= floor:
                    break
                if not strict or (y <= SEA_Y and b not in AIRS):
                    cells[x, y, z] = "stone" if y < top - 4 else "dirt"
                y -= 1
    if not cells:
        print(f"tile {i},{j}: solid already", flush=True)
        return
    path = TILES / f"solid_{i}_{j}.grid.json"
    o = write_grid(p, cells, f"Monaco solid {i} {j}", path)
    t0 = time.time()
    line = put_and_check(path, o, f"Monaco: solid ground tile {i},{j}")
    print(f"tile {i},{j}: {len(cells)} cells filled in {time.time() - t0:.0f}s; {line}", flush=True)


def natural_tile_cache(i, j):
    path = HERE / "natural" / f"{i}_{j}.json"
    if not path.exists():
        return None
    raw = json.loads(path.read_text())
    return {tuple(map(int, k.split(","))): v for k, v in raw.items()}


def small_pine(x0, z0, base, seed):
    """An Aleppo pine of the maquis: a leaning trunk and a flat, uneven crown."""
    wood, leaves = {}, {}
    h = 5 + h32(seed, 1) % 5
    lx, lz = N8[h32(seed, 2) % 8]
    for dy in range(h):
        f = dy / max(1, h - 1)
        wood[x0 + round(lx * f * 1.4), base + dy, z0 + round(lz * f * 1.4)] = log("spruce_log")
    cx, cz, cy = x0 + round(lx * 1.4), z0 + round(lz * 1.4), base + h
    r = 2 + h32(seed, 3) % 2
    for dx in range(-r, r + 1):
        for dz in range(-r, r + 1):
            d = math.hypot(dx, dz)
            if d > r + 0.3 or rnd(seed, dx, dz) < 0.15 * d:
                continue
            leaves[cx + dx, cy - 1, cz + dz] = leaf("spruce_leaves" if dx * SUN[0] + dz * SUN[2] < 0.5 else "oak_leaves")
            if d < r - 0.5:
                leaves[cx + dx, cy, cz + dz] = leaf("oak_leaves" if dx * SUN[0] + dz * SUN[2] > 0.3 else "spruce_leaves")
    return wood, leaves


def recover_cut(i, j):
    """For a built tile: the headland ramps' cover again (fewer bare patches), with maquis
    scrub and small pines. Only each cut column's surface block and the air above it."""
    T = target()
    p = Plan(i, j, T)
    m = p.m
    cells, wood = {}, {}
    cut = set()
    for z in range(p.tz1, p.tz2 + 1):
        for x in range(p.tx1, p.tx2 + 1):
            if not in_box(x, z):
                continue
            kind, top, _, _, c = T.get(x, z)
            k = K(x, z)
            if kind != K_LAND or not c or m["BLD"][k] or m["ROAD"][k] or m["CORR"][k]:
                continue
            col = read_natural(x, z) or {}
            if any(col.get(y, "air") not in AIRS for y in range(top + 1, top + 4)):
                continue                       # something stands here: leave it
            cut.add((x, z))
            sb = p.surface_block(x, z, top, True)
            cells[x, top, z] = sb
            r = rnd(x, z, 81)
            clump = fbm(x, z, 11, 82)
            if sb == "grass_block":
                if clump > 0.35 and r < 0.22:
                    cells[x, top + 1, z] = "azalea" if r < 0.15 else "flowering_azalea" if r < 0.155 else "bush"
                elif r < 0.12:
                    cells[x, top + 1, z] = "short_grass"
                elif clump < -0.5 and r < 0.17:
                    cells[x, top + 1, z] = "short_dry_grass"
            elif sb in ("podzol", "coarse_dirt") and r < 0.07:
                cells[x, top + 1, z] = "fern" if clump > 0 else "dead_bush"
    for z in range(p.tz1 - 4, p.tz2 + 5, 9):
        for x in range(p.tx1 - 4, p.tx2 + 5, 9):
            tx, tz = x + h32(x, z, 83) % 7, z + h32(x, z, 84) % 7
            if (tx, tz) not in cut and not (in_box(tx, tz) and not p.own(tx, tz)):
                if p.own(tx, tz) or not in_box(tx, tz):
                    continue
            kind, top, _, _, c = T.get(tx, tz)
            if kind != K_LAND or not c or fbm(tx, tz, 40, 85) < -0.2 or p.slope(tx, tz) > 2:
                continue
            w, lv = small_pine(tx, tz, top + 1, h32(tx, tz, 86))
            for part, isw in ((w, True), (lv, False)):
                for (x, y, z), b in part.items():
                    if (x, z) in cut and y > T.solid_top(x, z) and (isw or (x, y, z) not in wood):
                        (wood if isw else cells)[x, y, z] = b
    for k in wood:
        cells.pop(k, None)
    if not cells:
        print(f"tile {i},{j}: no cut ground", flush=True)
        return
    say = f"Monaco: headland cover tile {i},{j}"
    res = []
    if wood:
        pw = TILES / f"cutwood_{i}_{j}.grid.json"
        res.append(put_and_check(pw, write_grid(p, wood, f"Monaco cut wood {i} {j}", pw), say))
    pc = TILES / f"cutcover_{i}_{j}.grid.json"
    res.append(put_and_check(pc, write_grid(p, cells, f"Monaco cut cover {i} {j}", pc), say))
    print(f"tile {i},{j}: {len(cut)} cut columns, {len(wood)} wood; " + " / ".join(res), flush=True)


def patch_quay(i, j):
    """For a built tile: the paddock quay solid and paved. New land (was sea): its whole column
    up to the surface. Existing land: only water under its surface, down to the floor. Nothing
    at or above an existing surface changes."""
    T = target()
    p = Plan(i, j, T)
    m = p.m
    ground, _, _ = build_ground(p)
    cells = {}
    for (x, y, z), b in ground.items():
        if not in_paddock(x, z):
            continue
        k = K(x, z)
        kind, top = T.get(x, z)[:2]
        if kind != K_LAND or m["MAR"][k]:
            continue
        col = read_natural(x, z) or {}
        now = col.get(y, "air").split("[")[0]
        newland = bool(m["SEA"][k])
        if newland and y <= top and (y < top or now in AIRS or now in WATERY):
            cells[x, y, z] = b
        elif y < top and y <= SEA_Y and now in WATERY:
            cells[x, y, z] = "stone" if b in ("air", "water") else b
    if not cells:
        print(f"tile {i},{j}: quay already solid", flush=True)
        return
    path = TILES / f"quay_{i}_{j}.grid.json"
    o = write_grid(p, cells, f"Monaco quay {i} {j}", path)
    print(f"tile {i},{j}: {len(cells)} cells;", put_and_check(path, o, f"Monaco: paddock quay tile {i},{j}"), flush=True)
    mark_done(i, j)


def drain(i, j):
    """For a built tile: any water (kelp, seagrass) left under a land column's surface, at
    y 62 and below, becomes stone, down to y 30, through shipwrecks and ruins of the old sea.
    Air and everything else are left as they are."""
    T = target()
    p = Plan(i, j, T)
    cells = {}
    for z in range(p.tz1, p.tz2 + 1):
        for x in range(p.tx1, p.tx2 + 1):
            if not in_box(x, z):
                continue
            kind, top = T.get(x, z)[:2]
            if kind != K_LAND:
                continue
            col = read_natural(x, z) or {}
            for y in range(min(top - 1, SEA_Y), 29, -1):
                if col.get(y, "air").split("[")[0] in WATERY:
                    cells[x, y, z] = "stone"
    if not cells:
        print(f"tile {i},{j}: dry", flush=True)
        return
    path = TILES / f"drain_{i}_{j}.grid.json"
    o = write_grid(p, cells, f"Monaco drain {i} {j}", path)
    print(f"tile {i},{j}: {len(cells)} cells;", put_and_check(path, o, f"Monaco: solid ground tile {i},{j}"), flush=True)


# -- the order: along the lap from the main straight, then the rest -------------------------


def lap_order():
    lap = [W(*q) for q in json.load(open("out/geo/monaco.lap_points.json"))]
    sx, sz = F["main_straight_start"][0], F["main_straight_start"][2]
    s0 = min(range(len(lap)), key=lambda n: math.dist(lap[n], (sx, sz)))
    lap = lap[s0:] + lap[:s0] + [lap[s0]]
    order = []
    for (ax, az), (bx, bz) in zip(lap, lap[1:]):
        n = max(1, int(math.dist((ax, az), (bx, bz)) / 4))
        for k in range(n + 1):
            x, z = ax + (bx - ax) * k / n, az + (bz - az) * k / n
            for dx in (-CORRIDOR, 0, CORRIDOR):
                for dz in (-CORRIDOR, 0, CORRIDOR):
                    t = tile_of(math.floor(x + dx), math.floor(z + dz))
                    if 0 <= t[0] < NI and 0 <= t[1] < NJ and t not in order:
                        order.append(t)
    rest = [(i, j) for i in range(NI) for j in range(NJ) if (i, j) not in order]

    def dist(t):
        cx, cz = BX1 + TILE * t[0] + 64, BZ1 + TILE * t[1] + 64
        return min(math.dist((cx, cz), q) for q in lap[::5])
    rest.sort(key=dist)
    return order, rest


def plan_picture(step=2):
    from bridge.survey import png, color
    T = target()
    rows = []
    for z in range(BZ1, BZ2 + 1, step):
        row = []
        for x in range(BX1, BX2 + 1, step):
            kind, top, lvl, deck, cut = T.get(x, z)
            k = K(x, z)
            if kind in (K_SEA, K_POND):
                d = (lvl - top) if lvl else 0
                row.append((max(0, 60 - d * 3), max(20, 110 - d * 4), max(90, 220 - d * 6)))
                continue
            if kind in (K_FLOAT, K_DIGUE):
                row.append((200, 200, 200))
                continue
            p = Plan(0, 0, T)
            col = color(p.surface_block(x, z, top, cut))
            if T.m["VEG"][k] and not T.m["CORR"][k] and not T.m["BLD"][k]:
                col = (60, 110, 50)
            if T.m["CORR"][k] and T.m["ROAD"][k] == R_ROAD:
                col = (200, 60, 60)
            sh = (T.solid_top(x - step, z - step) - top) * 4
            row.append(tuple(int(clamp(v - sh, 0, 255)) for v in col))
        rows.append(row)
    out = Path("out") / "monaco-ground-plan.png"
    out.write_bytes(png(rows, scale=1))
    print(out)


def main():
    os.chdir(Path(__file__).resolve().parents[3])
    cmd = sys.argv[1] if len(sys.argv) > 1 else "order"
    if cmd == "prepare":
        prepare()
    elif cmd == "order":
        lap, rest = lap_order()
        print("lap:", lap)
        print("rest:", rest)
    elif cmd == "tile":
        do_tile(int(sys.argv[2]), int(sys.argv[3]), dry="--dry" in sys.argv)
    elif cmd == "loop":
        n = int(sys.argv[2]) if len(sys.argv) > 2 and sys.argv[2].isdigit() else 999
        lap, rest = lap_order()
        order = lap + rest
        if "--reverse" in sys.argv:
            order = order[::-1]
        for t in order:
            if n <= 0:
                break
            if t in done_tiles():
                continue
            lock = TILES / f"lock_{t[0]}_{t[1]}"
            try:
                fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
                os.close(fd)
            except FileExistsError:
                continue
            try:
                do_tile(*t)
            except Exception as e:  # keep going; the tile stays not done
                print(f"tile {t}: failed: {e!r}", flush=True)
            n -= 1
        status()
    elif cmd == "solid":
        for t in ([(int(sys.argv[2]), int(sys.argv[3]))] if len(sys.argv) > 3 else sorted(done_tiles())):
            solidify(*t)
    elif cmd == "recover":
        for t in ([(int(sys.argv[2]), int(sys.argv[3]))] if len(sys.argv) > 3 else sorted(done_tiles())):
            recover_cut(*t)
    elif cmd == "quay":
        for t in ((2, 7), (2, 8), (2, 9), (3, 7), (3, 8), (3, 9)):
            patch_quay(*t)
    elif cmd == "drain":
        for t in ([(int(sys.argv[2]), int(sys.argv[3]))] if len(sys.argv) > 3 else sorted(done_tiles())):
            drain(*t)
    elif cmd == "pits":
        patch_pits(int(sys.argv[2]), int(sys.argv[3]))
    elif cmd == "plan":
        plan_picture(int(sys.argv[2]) if len(sys.argv) > 2 else 2)


if __name__ == "__main__":
    main()
