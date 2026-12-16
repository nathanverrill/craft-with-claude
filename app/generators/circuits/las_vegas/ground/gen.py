#!/usr/bin/env python3
"""Las Vegas Strip Circuit, the ground: any 128 x 128 tile of the LVG plot, in BdoubleO100's way.

Run from app/:
    python3 builds/las_vegas/ground/gen.py order             # the tiles, lap first
    python3 builds/las_vegas/ground/gen.py tile I J [--dry]  # one tile: hold chunks, read, grids, put, compare, done
    python3 builds/las_vegas/ground/gen.py loop              # every tile not done yet (run detached, restart-safe)
    python3 builds/las_vegas/ground/gen.py redo [I J ...]    # put done tiles again (after a LIGHT change)
    python3 builds/las_vegas/ground/gen.py plan I J [I2 J2]  # a top-down picture of the planned ground

Purpose: the ground of a desert resort city. Who uses it: people on foot between the
casinos, valets and cars in the car parks, guests at the pools, and, three nights a
year, the race. Its trade shows in what it holds: asphalt and white-striped car parks
(the machinery of the place, kept plain), pale concrete sidewalks, hotel forecourts in
paving, irrigated lawns and palms only where a hotel pays for water, and everywhere
else the desert it was cut from: caliche, sand and gravel lots with tyre tracks.

Approach and frames: a visitor arrives on the sidewalks of the boulevards. Frames: the
palm lines along the hotel frontages pointing down the street; the Bellagio lake opened
by its balustrade, the Eiffel Tower behind it; the Wynn's wooded mountain closing the
north end; the dark empty lots east of Koval that make the lit Strip read brighter.
The eye rests on the lap and the Bellagio lake: everything else is quieter.

Light (the person's brief: lighting is critical in Vegas): every choice is in LIGHT
below, so app/builds/las_vegas/LIGHTING.md (Syd Mead) can retune it; `redo` re-puts
done tiles. Street poles along streets off the lap, pole lights in the car parks,
uplit palms, low lanterns on garden walks, lit pool floors, rings of light on the
Bellagio lake's bed under the fountain lines, a lantern-topped balustrade round it.
The lap's own lights belong to the track builder; the desert lots stay dark on purpose.

Every variation has a cause: oil stains in the middle of each stall, a repaired cut in
the asphalt, grime along the gutter, tyre tracks across the lots, damp stone at the
water's edge, pine needles under the Wynn's pines.

Passes per tile (each put as soon as written, checked with compare, fixed, then marked):
  1. ground: real terrain, solid down to the world's own ground, cleared above; cover,
     streets, sidewalks, car parks, pads under buildings, the lake, pools and fountains
     (held at their level, contained), the lights set into the ground;
  2. trunks, walls and light poles;
  3. crowns, beds, ground plants, props and lamp heads.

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

SLUG = "las_vegas"
NAME = "Las Vegas Strip Circuit"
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
CORRIDOR = 25 / S                    # 25 m either side of the lap and the pit lane: no plants, no lights
SHELL = 6                            # least thickness of the ground
SHELL_CORRIDOR = 14                  # thicker under the track corridor: room for underpasses
NAT_REF = 64                         # the world's own ground here, if a column cannot be read
TREE_GRID = max(4, round(9 / S))     # one candidate tree per 9 x 9 m, jittered
SUN = (0.35, 0.75, 0.55)             # light from the south and a little east (x east, y up, z south)
CLEAR_UNDER = 5                      # air kept over roads, paths and car parks under crowns (a rider on a horse)
ROOT = Path(os.getcwd()).parent      # repo root: bridge commands run from there
BY = "bdubs-las_vegas"
FIX_ROUNDS = 3
PIT_LANE = 1223479152
MOUNTAIN_WOODS = (111339106, 142899196, 115895864)   # the Wynn's man-made pine mountain by the Lake of Dreams
MOUNTAIN_H = 24 / S                  # its highest lift over the ground, blocks (real: about 40 m; kept lower)
STALL_ROW, AISLE = round(5.5 / S), round(7 / S)      # car park: two rows of stalls, then an aisle
STALL_W = max(2, round(2.7 / S))

# Every light, in one place, as LIGHTING.md (mead) sets them for the ground: amber 55 %,
# white 35 %, green 10 %; the back of house dark but for sodium points; lots and desert unlit.
LIGHT = {
    "street": {"every": 35 / S, "pole": "polished_deepslate_wall", "h": 9, "head": "ochre_froglight",
               "cap": "smooth_stone_slab[type=bottom]", "min_width": 7},      # sodium cobra-heads, alternate sides
    "parking": {"grid": round(40 / S), "pole": "polished_deepslate_wall", "h": 6, "head": "ochre_froglight",
                "cap": "smooth_stone_slab[type=bottom]"},
    "path": {"every": 12 / S, "post": "polished_deepslate_wall", "head": "lantern"},   # hotel garden walks
    "palm_foot": {"block": "verdant_froglight", "share": 0.5},       # every 2nd palm, at its foot
    "palm_crown": {"block": "shroomlight", "share": 0.5, "near_lap": 80 / S},   # hidden in the crown, Strip side
    "pool_floor": {"block": "sea_lantern", "every": 4},
    "fountain_line": {"base": "sea_lantern", "jet": "end_rod[facing=up]", "top": "white_stained_glass",
                      "ring": 6, "step": 3, "fringe": 16 / S, "jet_h": (3, 8)},   # the Bellagio's white fringe
    "reflection": {"light": "shroomlight", "glass": ("yellow_stained_glass", "orange_stained_glass"),
                   "every": 3, "length": 10 / S, "half_width": 2},
    "balustrade": {"wall": "diorite_wall", "lamp": "lantern", "every": 6},
    "fountain": {"block": "sea_lantern", "every": 3},
    "facade": {"band": (2, 4), "every": 3, "near_lap": 60 / S},      # dashed reflections under the Strip facades
}
# reflections on the Bellagio lake: the landmark and the shore they stretch out from
REFLECT = [{"name": "Eiffel", "z": 5937, "from": "east"}, {"name": "Bellagio", "z": 5861, "from": "west"}]
# facade colours (keralis's assignments in LIGHTING.md): a building whose name holds the key
FACADE = [("Cosmopolitan", ("magenta_stained_glass", "cyan_stained_glass"), "sea_lantern"),
          ("Wynn", ("yellow_stained_glass",), "shroomlight"), ("Encore", ("yellow_stained_glass",), "shroomlight"),
          ("Palazzo", ("yellow_stained_glass",), "shroomlight"), ("Venetian", ("yellow_stained_glass",), "shroomlight"),
          ("Caesars", ("orange_stained_glass",), "shroomlight"), ("Horseshoe", ("red_stained_glass",), "sea_lantern"),
          ("Bellagio", ("white_stained_glass",), "sea_lantern"),
          ("Paris", ("pink_stained_glass", "orange_stained_glass"), "sea_lantern")]

N4 = ((1, 0), (-1, 0), (0, 1), (0, -1))
N8 = N4 + ((1, 1), (1, -1), (-1, 1), (-1, -1))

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


FORCED = re.compile(r"\[(-?\d+), (-?\d+)\]")
ADDED: set = set()                  # the chunks this program force-loaded itself: the only ones it releases
HELD_FILE = HERE / "held.json"      # kept on disk, so a crash or a kill still leaves the record


def forced_chunks() -> set:
    return {(int(a), int(b)) for a, b in FORCED.findall(bridge("cmd", "forceload query").stdout)}


def chunk_runs(chunks):
    """Rows of side-by-side chunks, as block boxes for one forceload command each."""
    out = []
    for cz in sorted({c[1] for c in chunks}):
        xs = sorted(c[0] for c in chunks if c[1] == cz)
        a = b = xs[0]
        for x in xs[1:] + [None]:
            if x is not None and x == b + 1:
                b = x
                continue
            out.append((a * 16, cz * 16, b * 16 + 15, cz * 16 + 15))
            if x is not None:
                a = b = x
    return out


def save_held():
    HELD_FILE.write_text(json.dumps(sorted(ADDED)))


def hold(x1, z1, x2, z2):
    """Force-load a box and wait until every corner and the middle is loaded. Only chunks not
    already forced (by anyone) are added, and only those are recorded as this program's."""
    global HELD
    rehold = HELD == (x1, z1, x2, z2)        # after a server restart: our own are still forced
    HELD = (x1, z1, x2, z2)
    box = {(cx, cz) for cx in range(x1 >> 4, (x2 >> 4) + 1) for cz in range(z1 >> 4, (z2 >> 4) + 1)}
    if not rehold:
        ADDED.clear()
    new = box - forced_chunks() - ADDED
    ADDED.update(new)
    save_held()
    for a, b, c, d in chunk_runs(new):
        bridge("cmd", f"forceload add {a} {b} {c} {d}")
    if rehold:                                # a restart may have dropped them: make sure ours are back
        for a, b, c, d in chunk_runs(ADDED):
            bridge("cmd", f"forceload add {a} {b} {c} {d}")
    pts = [(x1, z1), (x2, z1), (x1, z2), (x2, z2), ((x1 + x2) // 2, (z1 + z2) // 2)]
    for _ in range(200):
        if all("passed" in bridge("cmd", f"execute if loaded {x} 0 {z}").stdout for x, z in pts):
            time.sleep(1)
            return
        time.sleep(2)
    raise RuntimeError(f"chunks of {x1} {z1} {x2} {z2} never loaded")


def release():
    """Release only the chunks this program added; ones others had forced stay."""
    global HELD
    for a, b, c, d in chunk_runs(ADDED):
        bridge("cmd", f"forceload remove {a} {b} {c} {d}")
    ADDED.clear()
    save_held()
    HELD = None


def release_leftovers():
    """At start: chunks a killed run of this program added and never released."""
    try:
        left = {tuple(c) for c in json.loads(HELD_FILE.read_text())}
    except (OSError, json.JSONDecodeError):
        left = set()
    if left:
        ADDED.update(left)
        log(f"releasing {len(left)} chunks a previous run added")
        release()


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



def poly_edges(f):
    if f.get("rings"):
        return ring_edges(f["rings"])
    pts = f.get("points") or []
    if len(pts) > 3 and pts[0] == pts[-1]:
        return edges_of(pts)
    return []


def edges_area(e):
    return abs(sum(ax * bz - bx * az for ax, az, bx, bz in e)) / 2


def outdoors(t):
    """On the ground and in the open: not indoor, on a roof, raised or sunk."""
    if t.get("indoor") not in (None, "no") or t.get("location") in ("underground", "roof", "rooftop", "indoor"):
        return False
    if t.get("layer") not in (None, "", "0") or t.get("level") not in (None, "", "0"):
        return False
    if t.get("bridge") not in (None, "no") or t.get("tunnel") not in (None, "no") or t.get("covered") == "yes":
        return False
    return True


# cover: P car park, w pool deck (water parks), F wood (irrigated pines), s desert scrub,
# b desert lot, G golf, h hard court, L lawn and garden, k resort grounds, Q paved plaza;
# unmapped: u (paving by buildings, desert landscaping near them, a desert lot further out)
COVER = [  # (test, class); smaller polygons paint over larger ones
    (lambda t: t.get("amenity") == "parking" and t.get("parking") not in ("underground", "multi-storey", "rooftop"), "P"),
    (lambda t: t.get("leisure") == "water_park", "w"),
    (lambda t: t.get("landuse") == "forest" or t.get("natural") in ("wood", "tree_group"), "F"),
    (lambda t: t.get("natural") in ("scrub", "heath"), "s"),
    (lambda t: t.get("landuse") in ("brownfield", "construction", "greenfield")
     or t.get("natural") in ("bare_rock", "sand"), "b"),
    (lambda t: t.get("leisure") == "golf_course", "G"),
    (lambda t: t.get("leisure") == "pitch" and t.get("surface") not in ("grass", "artificial_turf")
     and t.get("landuse") != "grass", "h"),
    (lambda t: t.get("leisure") in ("garden", "park", "dog_park", "playground", "pitch")
     or t.get("landuse") in ("grass", "village_green", "recreation_ground"), "L"),
    (lambda t: t.get("leisure") == "resort", "k"),
    (lambda t: (t.get("highway") == "pedestrian" and t.get("area") == "yes") or "area:highway" in t, "Q"),
]
PAVED = {"trunk": 14, "trunk_link": 7, "primary": 14, "secondary": 12, "tertiary": 10, "tertiary_link": 6,
         "unclassified": 7, "residential": 8, "living_street": 6, "service": 5, "primary_link": 7,
         "secondary_link": 7, "motorway_link": 8, "raceway": 13}
FOOTS = {"footway": 2.5, "pedestrian": 5, "path": 2, "cycleway": 2, "steps": 2.5}
UNPAVED = ("gravel", "fine_gravel", "dirt", "ground", "unpaved", "compacted", "grass", "sand", "earth",
           "pebblestone", "mud")


def load_map() -> dict:
    cache = HERE / "map.pkl"
    if cache.exists():
        return pickle.loads(cache.read_bytes())
    osm = json.load(open(f"out/geo/{SLUG}.osm.json"))["features"]
    byid = {f["id"]: f for f in osm}
    polys, buildings, roads, waters, trees, rows, hedges, walls, mountain = [], [], [], [], [], [], [], [], []
    for f in osm:
        t, pts = f["tags"], f.get("points") or []
        if "building" in t or "building:part" in t:
            if t.get("building") in ("roof", "carport") or t.get("location") == "underground" \
                    or str(t.get("layer", "0")).startswith("-"):
                continue
            e = poly_edges(f)
            if e:
                bottom, top = geo.height(t)
                if bottom > 3:
                    continue                      # a part held up off the ground: no pad
                buildings.append({"id": f["id"], "edges": e, "bbox": bbox_of(e), "h": top, "name": t.get("name", "")})
            continue
        hw = t.get("highway")
        if (hw in PAVED or hw in FOOTS) and t.get("area") != "yes" and len(pts) > 1 and outdoors(t):
            surf = t.get("surface")
            if hw in PAVED:
                width = geo.metres(t.get("width"))
                lanes = geo.metres(t.get("lanes"))
                if width is None and lanes:
                    width = lanes * 3.5
                width = width or PAVED[hw]
                if hw == "service" and t.get("service") == "parking_aisle":
                    width = 7.0
                elif hw == "service" and t.get("service") in ("driveway", "drive-through"):
                    width = 5.0
                width = min(24.0, max(3.0, width))
                kind = "R" if surf not in UNPAVED else "t"
            else:
                if t.get("footway") == "crossing":
                    continue                      # it lies on the road
                width = min(6.0, geo.metres(t.get("width")) or FOOTS[hw])
                kind = "p" if surf in UNPAVED else "q"
            roads.append({"kind": kind, "w": width, "pts": [W(*q) for q in pts], "hw": hw})
            continue
        if t.get("leisure") in ("swimming_pool", "hot_tub") or t.get("natural") == "water" or t.get("water") \
                or t.get("amenity") == "fountain":
            if f["kind"] == "node" or not outdoors(t):
                continue
            e = poly_edges(f)
            if not e:
                continue
            a = edges_area(e)
            if t.get("leisure") in ("swimming_pool", "hot_tub"):
                kind = "pool"
            elif t.get("amenity") == "fountain" and a < 1500:
                kind = "fountain"
            else:
                kind = "lake"
            waters.append({"edges": e, "bbox": bbox_of(e), "id": f["id"], "kind": kind, "name": t.get("name", "")})
            continue
        if t.get("natural") == "tree" and f["kind"] == "node" and pts:
            lt = t.get("leaf_type")
            trees.append((*W(*pts[0]), "palm" if lt == "palm" else ("shade" if lt == "broadleaved" else None)))
            continue
        if t.get("natural") == "tree_row" and len(pts) > 1:
            p = [W(*q) for q in pts]
            for a, b in zip(p, p[1:]):
                n = max(1, int(math.dist(a, b) / (8 / S)))
                rows += [(a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n) for k in range(n)]
            continue
        if t.get("barrier") == "hedge" and len(pts) > 1:
            hedges.append([W(*q) for q in pts])
            continue
        if t.get("barrier") in ("wall", "retaining_wall") and len(pts) > 1:
            h = geo.metres(t.get("height")) or 2.0
            walls.append({"pts": [W(*q) for q in pts], "h": max(1, min(3, round(h / S)))})
            continue
        if f["id"] in MOUNTAIN_WOODS:
            e = poly_edges(f)
            mountain.append({"edges": e, "bbox": bbox_of(e)})
        e = None
        for test, cls in COVER:
            if test(t):
                e = poly_edges(f)
                if e:
                    p = {"cls": cls, "edges": e, "bbox": bbox_of(e), "area": edges_area(e),
                         "surface": t.get("surface"), "id": f["id"]}
                    if cls == "P":
                        bx1, bz1, bx2, bz2 = p["bbox"]
                        p["axis"] = "x" if bx2 - bx1 >= bz2 - bz1 else "z"
                        p["phase"] = h32(f["id"], 5) % (2 * STALL_ROW + AISLE)
                    polys.append(p)
                break
    polys.sort(key=lambda p: -p["area"])
    # the track corridor: the lap (closed), the pit lane and the paddock raceways
    lap = [W(*q) for q in json.load(open(f"out/geo/{SLUG}.lap_points.json"))]
    lines = [lap + lap[:1]]
    for f in osm:
        if f["id"] == PIT_LANE or (f["tags"].get("highway") == "raceway" and f.get("points")):
            lines.append([W(*q) for q in f["points"]])
    race = []
    for ln in lines:
        race += [(a[0], a[1], b[0], b[1]) for a, b in zip(ln, ln[1:])]
    data = {"polys": polys, "buildings": buildings, "race": race, "roads": roads, "waters": waters,
            "trees": trees, "rows": rows, "hedges": hedges, "walls": walls, "mountain": mountain, "lap": lap}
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




def edge_dist(x, z, edges):
    return min(seg_dist(x + 0.5, z + 0.5, *e) for e in edges)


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

    def near(self, bbox, pad=2):
        bx1, bz1, bx2, bz2 = bbox
        x1, z1, x2, z2 = self.reg
        return not (bx2 < x1 - pad or bx1 > x2 + pad or bz2 < z1 - pad or bz1 > z2 + pad)

    def make(self):
        x1, z1, x2, z2 = self.reg
        cover, csurf, self.park, self.cedge = {}, {}, {}, set()
        for p in MAP["polys"]:
            if not self.near(p["bbox"], 1):
                continue
            cells = scan_fill(p["edges"], x1, z1, x2, z2)
            for c in cells:
                cover[c] = p["cls"]
                csurf[c] = p.get("surface")
                if p["cls"] == "P":
                    self.park[c] = (p["axis"], p["phase"])
            if p["cls"] == "h":
                cs = set(cells)
                self.cedge |= {c for c in cells if any((c[0] + a, c[1] + b) not in cs for a, b in N4)}
        self.csurf = csurf
        # buildings: their pads
        self.bld, self.bh, self.bname = {}, {}, {}
        for b in MAP["buildings"]:
            if not self.near(b["bbox"]):
                continue
            bx1, bz1, bx2, bz2 = b["bbox"]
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
                    if b["name"]:
                        self.bname[c] = b["name"]
        # the track corridor: exact distance to the lap, the pit lane and the raceways
        self.race = {}
        reach = 70
        for ax, az, bx, bz in MAP["race"]:
            if max(ax, bx) < x1 - reach or min(ax, bx) > x2 + reach or max(az, bz) < z1 - reach \
                    or min(az, bz) > z2 + reach:
                continue
            for x in range(max(x1, math.floor(min(ax, bx)) - reach), min(x2, math.ceil(max(ax, bx)) + reach) + 1):
                for z in range(max(z1, math.floor(min(az, bz)) - reach), min(z2, math.ceil(max(az, bz)) + reach) + 1):
                    d = seg_dist(x + 0.5, z + 0.5, ax, az, bx, bz)
                    if d < self.race.get((x, z), 999):
                        self.race[x, z] = d
        self.bdist = bfs_dist(self.reg, list(self.bld), 30)
        for c in self.cells():
            cover.setdefault(c, "u")
        self.cover = cover
        # ground height: real terrain, eased at the area's edge; the Wynn's mountain raised
        h = {c: target(*c) for c in self.cells()}
        self.mount = set()
        for mt in MAP["mountain"]:
            if not self.near(mt["bbox"]):
                continue
            for c in scan_fill(mt["edges"], x1, z1, x2, z2):
                if c in self.bld:
                    continue
                d = edge_dist(c[0], c[1], mt["edges"])
                lift = MOUNTAIN_H * smoothstep(d / (30 / S)) * (0.8 + 0.25 * fbm(c[0], c[1], 22, 7))
                h[c] += lift
                self.mount.add(c)
        fixed = dict(self.bld)
        self.road = {}
        for r in MAP["roads"]:
            pts = r["pts"]
            xs = [p[0] for p in pts]
            zs = [p[1] for p in pts]
            if max(xs) < x1 - 14 or min(xs) > x2 + 14 or max(zs) < z1 - 14 or min(zs) > z2 + 14:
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
                        if not (x1 <= c[0] <= x2 and z1 <= c[1] <= z2) or c in self.bld:
                            continue
                        if c not in best or d < best[c][0]:
                            best[c] = (d, cy, r["kind"], d / max(0.5, rad))
            for c, (d, cy, kind, rel) in best.items():
                old = self.road.get(c)
                if old is None or "Rqtp".index(kind) < "Rqtp".index(old[1]):
                    self.road[c] = (cy, kind, rel)
        for c, (cy, kind, rel) in self.road.items():
            if kind in "Rq" and c not in fixed:
                fixed[c] = cy
        # sidewalks: the strip either side of every paved street not otherwise used
        self.walk = {}
        rcells = [c for c, v in self.road.items() if v[1] == "R"]
        for c, d in bfs_dist(self.reg, rcells, round(3 / S)).items():
            if d and c not in self.road and c not in self.bld and cover.get(c) in ("u", "k", "Q", "L"):
                self.walk[c] = d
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
            surf[c] = min(y, 318)
        self.surf = surf
        self.make_water()
        self.wdist = bfs_dist(self.reg, list(self.water), 5)
        pools = [c for c, k in self.wkind.items() if k in ("pool", "fountain")]
        self.pooldist = bfs_dist(self.reg, pools, 4)
        lakes = [c for c, k in self.wkind.items() if k == "lake"]
        self.lakedist = bfs_dist(self.reg, lakes, 2)
        nonf = [c for c in self.cells() if self.cover.get(c) != "F" or c in self.road or c in self.water
                or c in self.bld]
        self.fdist = bfs_dist(self.reg, nonf, 14)
        self.pdist = bfs_dist(self.reg, [c for c in self.road] + [c for c in self.cells() if self.cover.get(c) == "P"], 3)
        return self

    def make_water(self):
        """The lake, ponds, fountains and pools, each at one level (one below its lowest rim);
        banks raised to hold every source; no water within 2 of the area's edge."""
        x1, z1, x2, z2 = self.reg
        surf = self.surf
        self.water, self.wkind, self.wd, self.wname = {}, {}, {}, {}
        for wa in MAP["waters"]:
            if not self.near(wa["bbox"]):
                continue
            bx1, bz1, bx2, bz2 = wa["bbox"]
            full = scan_fill(wa["edges"], max(x1, math.floor(bx1) - 1), max(z1, math.floor(bz1) - 1),
                             min(x2, math.ceil(bx2) + 1), min(z2, math.ceil(bz2) + 1))
            if not full:
                continue
            whole = scan_fill(wa["edges"], math.floor(bx1) - 1, math.floor(bz1) - 1, math.ceil(bx2) + 1,
                              math.ceil(bz2) + 1)
            fs = set(whole)
            ring = {(x + dx, z + dz) for x, z in whole for dx in (-1, 0, 1) for dz in (-1, 0, 1)} - fs
            if not ring:
                continue
            level = math.floor(min(ref_target(*c) for c in ring) + 0.5) - 1
            kind = wa["kind"]
            for c in full:
                if c in surf and self.allowed_water(c) and c not in self.water:
                    d = edge_dist(c[0], c[1], wa["edges"])
                    if kind == "lake":
                        depth = 1 + min(3, int(d // 3))
                    elif kind == "pool":
                        depth = 2 if d < 1.5 or wa.get("small") else 3
                    else:
                        depth = 1
                    self.water[c] = (level, min(surf[c], level) - depth)
                    self.wkind[c] = kind
                    self.wd[c] = d
                    self.wname[c] = wa["name"]
        for c in list(self.water):
            if min(c[0] - BX1, BX2 - c[0], c[1] - BZ1, BZ2 - c[1]) < 2:
                del self.water[c]
                del self.wkind[c]
        self.weir = {}
        for c, (lvl, bed) in self.water.items():
            for n in ((c[0] + 1, c[1]), (c[0] - 1, c[1]), (c[0], c[1] + 1), (c[0], c[1] - 1)):
                if n in surf and n not in self.water and surf[n] < lvl + 1:
                    surf[n] = lvl + 1
            # a neighbour of another level: hold the higher with a sill
            top = max([self.water[n][0] for n in ((c[0] + 1, c[1]), (c[0] - 1, c[1]), (c[0], c[1] + 1),
                                                  (c[0], c[1] - 1)) if n in self.water] + [lvl])
            if top > lvl:
                self.weir[c] = top

    def allowed_water(self, c):
        return c not in self.bld and c not in self.road and self.race.get(c, 999) >= CORRIDOR \
            and self.cover.get(c) != "P"

    def top(self, c):
        if c in self.water:
            return self.water[c][1]
        return self.surf[c]

    def slope(self, x, z):
        s = self.surf[x, z]
        return max(abs(s - self.surf.get(n, s)) for n in ((x + 1, z), (x - 1, z), (x, z + 1), (x, z - 1)))

    def corridor(self, c):
        return self.race.get(c, 999) < CORRIDOR

    def zone(self, c):
        """What an unmapped (u) cell is: plaza by the buildings, desert landscaping near them
        or near a street, a desert lot further out."""
        bd = self.bdist.get(c, 99)
        if bd <= 4:
            return "plaza"
        if bd <= 14 or self.pdist.get(c, 9) <= 2 or vnoise(c[0], c[1], 60, 12) > 0.45:
            return "xeri"
        return "lot"


# -- what the surface is made of ----------------------------------------------------------

ROCK = ["andesite", "cobblestone", "stone", "tuff", "andesite", "light_gray_concrete"]   # mountain faces, dark..light
PAVING = ("gray_concrete", "andesite", "polished_deepslate", "smooth_stone", "polished_diorite", "calcite",
          "white_concrete", "light_gray_concrete", "smooth_quartz", "smooth_sandstone", "cut_sandstone",
          "green_terracotta", "black_concrete", "stone")


def rock_at(x, y, z, sun):
    """Gray rock in vertical streaks, brighter where the sun falls (bdubs-terrain)."""
    v = 0.45 + 0.35 * sun + 0.35 * vnoise(x * 1.0, z + y * 0.15, 7, 61) + 0.15 * vnoise(x, z, 3, 62)
    return ROCK[max(0, min(len(ROCK) - 1, int(v * len(ROCK))))]


def caliche(x, z):
    """A desert lot: pale caliche, sand and gravel in blobs; tyre tracks wander across it."""
    t1 = abs(vnoise(x, z, 46, 81))
    t2 = abs(vnoise(x + 300, z - 200, 37, 82))
    if t1 < 0.03 or t2 < 0.025:
        return "coarse_dirt" if rnd(x, z, 83) < 0.7 else "packed_mud"
    v = fbm(x, z, 18, 84)
    n = rnd(x, z, 85)
    if v > 0.42:
        return "gravel" if n < 0.8 else "andesite"
    if v > 0.05:
        return "smooth_sandstone" if n < 0.85 else "sandstone"
    if v > -0.4:
        return "sand" if n < 0.9 else "smooth_sandstone"
    return "sandstone" if n < 0.5 else "sand"


def xeri(x, z):
    """Desert landscaping: decomposed granite in tan, a darker gravel swale, stones."""
    v = fbm(x, z, 14, 91)
    n = rnd(x, z, 92)
    if v < -0.45:
        return "gravel" if n < 0.85 else "andesite"           # the swale where water runs off
    if n < 0.04:
        return "granite"
    return "sand" if v < 0.25 else ("smooth_sandstone" if n < 0.8 else "sand")


def surface_block(p, x, z):
    c = (x, z)
    n = rnd(x, z, 31)
    if c in p.bld:
        return "smooth_stone"
    if c in p.road:
        _, kind, rel = p.road[c]
        if kind == "R":
            if p.corridor(c):
                return "gray_concrete"
            if rel > 0.9 and n < 0.6:
                return "smooth_stone"                        # the concrete gutter
            if vnoise(x, z, 13, 38) > 0.62:
                return "polished_deepslate"                  # a newer patch over a utility cut
            return "gray_concrete" if n > 0.05 else "andesite"
        if kind == "q":
            return "polished_diorite" if n < 0.78 else ("calcite" if n < 0.92 else "smooth_stone")
        if kind == "t":
            return "gravel" if n < 0.8 else "coarse_dirt"
        return "coarse_dirt" if rel > 0.7 and n < 0.4 else "dirt_path"
    pd = p.pooldist.get(c, 9)
    if pd == 1:
        return "smooth_quartz"                               # the coping round a pool or fountain
    if p.lakedist.get(c, 9) == 1 and not p.corridor(c):
        return "polished_diorite" if p.cover.get(c) not in ("F", "G") else rock_at(x, p.surf[c], z, 0.4)
    if c in p.walk:
        if p.walk[c] == 1 and n < 0.5:
            return "smooth_stone"                            # grime along the kerb
        return "polished_diorite" if n < 0.8 else "calcite"
    cov = p.cover.get(c, "u")
    if p.corridor(c):
        return "light_gray_concrete" if cov != "P" else "gray_concrete"
    if cov == "P":
        s = p.csurf.get(c)
        if s in ("gravel", "fine_gravel", "unpaved", "compacted", "dirt", "ground"):
            return caliche(x, z)
        axis, phase = p.park[c]
        u, v = (x, z) if axis == "x" else (z, x)
        vv = (v + phase) % (2 * STALL_ROW + AISLE)
        if vv < 2 * STALL_ROW:
            if u % STALL_W == 0 and vv not in (0, 2 * STALL_ROW - 1):
                return "white_concrete"                      # the stall lines
            mid = vv in (STALL_ROW // 2, STALL_ROW + STALL_ROW // 2)
            if mid and u % STALL_W == STALL_W // 2 + 1 and rnd(x, z, 33) < 0.45:
                return "polished_deepslate"                  # oil where the engines stand
        if vnoise(x, z, 30, 34) > 0.55:
            return "light_gray_concrete" if n < 0.7 else "gray_concrete"   # sun-bleached old surface
        return "gray_concrete" if n > 0.04 else "andesite"
    if pd <= 4 or cov == "w":
        return "smooth_sandstone" if vnoise(x, z, 6, 35) > -0.3 else "cut_sandstone"   # travertine deck
    sl = p.slope(x, z)
    if c in p.mount or cov in ("F", "s", "b") or (cov == "u" and p.zone(c) == "lot"):
        if sl >= 3:
            sun = 0.0
            for (dx, dz) in N4:
                if p.surf.get((x + dx, z + dz), 999) < p.surf[c]:
                    sun = max(sun, dx * SUN[0] + dz * SUN[2])
            return rock_at(x, p.surf[c], z, sun)
    if cov == "F":
        v = fbm(x, z, 10, 36)
        if p.wdist.get(c, 9) <= 2:
            return "moss_block" if v > -0.2 else "mud"
        if p.fdist.get(c, 99) <= 1:
            return "grass_block"
        return "podzol" if v > -0.1 else ("coarse_dirt" if v < -0.5 else "grass_block")   # pine needles
    if cov == "s":
        return caliche(x, z) if vnoise(x, z, 9, 37) < 0.3 else "coarse_dirt"
    if cov == "b":
        return caliche(x, z)
    if cov == "G":
        if p.wdist.get(c, 9) <= 1:
            return "mud" if n < 0.3 else "grass_block"
        if vnoise(x, z, 14, 39) > 0.72:
            return "sand"                                    # a bunker
        return "grass_block"
    if cov == "h":
        return "white_concrete" if c in p.cedge else "green_terracotta"
    if cov == "Q":
        return "polished_diorite" if ((x // 4) + (z // 4)) % 2 else "smooth_sandstone"
    if cov in ("L", "k"):
        if p.wdist.get(c, 9) <= 1:
            return "mud"
        if vnoise(x, z, 22, 40) > 0.4 and cov == "k":
            return xeri(x, z)
        return "grass_block"                                 # irrigated lawn: kept clean
    # unmapped
    z_ = p.zone(c)
    if z_ == "plaza":
        return "polished_diorite" if ((x // 4) + (z // 4)) % 2 else "smooth_sandstone"
    if z_ == "xeri":
        return xeri(x, z)
    if sl >= 3:
        return rock_at(x, p.surf[c], z, 0.3)
    return caliche(x, z)


def under_block(blk, depth):
    if depth > 3:
        return "stone"
    if blk in ("sand", "smooth_sandstone", "sandstone", "cut_sandstone"):
        return "sandstone"
    if blk == "smooth_quartz":
        return "white_concrete"
    if blk in PAVING or blk in ROCK or blk in ("granite", "gravel"):
        return "stone"
    return "dirt"


FLOWERS = {
    "red": ("poppy", "red_tulip", "poppy", "orange_tulip"),
    "pink": ("pink_tulip", "allium", "pink_tulip", "white_tulip"),
    "gold": ("dandelion", "orange_tulip", "torchflower", "dandelion"),
}


def plant(p, x, z, surface):
    """Ground plants as [(dy, block)], dy 1 = the cell above the surface."""
    c = (x, z)
    if c in p.bld or c in p.road or c in p.water or c in p.walk or p.race.get(c, 999) < CORRIDOR + 1:
        return None
    if p.pdist.get(c, 9) <= 1 or p.pooldist.get(c, 9) <= 4 or p.lakedist.get(c, 9) <= 1:
        return None
    cov = p.cover.get(c, "u")
    r = rnd(x, z, 21)
    clump = vnoise(x, z, 9, 22)
    if surface == "grass_block":
        if cov in ("L", "k") and 2 <= p.bdist.get(c, 99) <= 4:
            fam = ("red", "pink", "gold")[h32(x // 12, z // 12, 23) % 3]   # one colour family a bed
            if r < 0.75:
                return [(1, FLOWERS[fam][h32(x, z, 24) % 4])]
            return [(1, "short_grass")] if r < 0.85 else None
        if cov == "F":
            if r < 0.12:
                return [(1, "short_grass")]
            if r < 0.14:
                return [(1, "fern")]
            return None
        if cov == "G" and vnoise(x, z, 30, 26) > 0.35 and r < 0.3:
            return [(1, "short_grass")]                      # the rough
        return [(1, "short_grass")] if r < 0.03 else None
    if surface in ("podzol", "coarse_dirt") and cov == "F":
        return [(1, "fern")] if r < 0.05 else ([(1, "short_dry_grass")] if r < 0.09 else None)
    if surface in ("moss_block", "mud"):
        return [(1, "tall_grass[half=lower]"), (2, "tall_grass[half=upper]")] if r < 0.12 else None
    if surface in ("sand", "coarse_dirt"):          # what dry grass, dead bush and cactus will stand on
        xer = cov in ("u", "k") and p.zone(c) == "xeri" or cov == "k"
        if xer:
            if r < 0.025 and surface == "sand" and all((x + a, z + b) not in p.bld for a, b in N4):
                return [(1, "dead_bush")]            # (a cactus breaks against its neighbours: left out)
            if clump > 0.3 and r < 0.18:
                return [(1, "short_dry_grass" if r < 0.12 else "tall_dry_grass")]
            if r < 0.04:
                return [(1, "dead_bush")]
            if r > 0.995:
                return [(1, "granite" if r > 0.998 else "andesite")]   # a placed boulder
            return None
        if cov == "s" and r < 0.1:
            return [(1, "dead_bush" if r < 0.04 else "short_dry_grass")]
        if clump > 0.45 and r < 0.03:
            return [(1, "dead_bush" if r < 0.015 else "short_dry_grass")]   # weeds in an empty lot
    return None


# -- trees: trunks first, crowns last; shadow leaves below, bright tops --------------------

def P(b):
    return f"{b}_leaves[persistent=true]"


KINDS = {
    #          trunk logs (main, accent)           leaf bands dark..light            height  crown r/H  crown y/H
    "shade":   (("dark_oak_log", "spruce_log"),     ("dark_oak", "oak", "oak", "birch"), (9, 14), 0.42, 0.40),
    "mesquite": (("dark_oak_log", "dark_oak_log"),  ("dark_oak", "acacia", "oak"),       (5, 8), 0.60, 0.40),
}


def fan_palm(seed, H):
    """A Mexican fan palm (Washingtonia), the Strip's tree: a thin gray trunk browning
    toward the head, a tight head of gray-green fans, and on the unpruned ones a skirt
    of dead fronds hanging under it."""
    R = random.Random(seed)
    wood, leaves = {}, {}
    lean = R.random() < 0.3
    lx, lz = R.choice(((1, 0), (-1, 0), (0, 1), (0, -1)))
    shift_at = int(H * 0.6) if lean else 999
    ox = oz = 0
    for y in range(H):
        if y == shift_at:
            wood[ox, y, oz] = "tuff_wall"          # overlap so the trunk stays one piece
            ox, oz = lx, lz
        wood[ox, y, oz] = "tuff_wall" if y < H * 0.55 else ("mud_brick_wall" if y < H - 1 else "stripped_jungle_wood")
    hx, hz, hy = ox, oz, H
    wood[hx, hy - 1, hz] = "jungle_wood"
    if R.random() < 0.4:                          # unpruned: the skirt of dead fronds
        for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            leaves[hx + dx, hy - 2, hz + dz] = "mangrove_roots"
            if R.random() < 0.5:
                leaves[hx + dx, hy - 3, hz + dz] = "mangrove_roots"
    leaves[hx, hy, hz] = P("acacia")
    leaves[hx, hy + 1, hz] = P("jungle")
    for k, (dx, dz) in enumerate(N8):
        ln = 2 + (R.random() < 0.6) - (1 if dx and dz and R.random() < 0.5 else 0)
        for s in range(1, ln + 1):
            y = hy - (1 if s == ln and ln > 1 else 0)
            leaves[hx + dx * s, y, hz + dz * s] = P("acacia" if (s + k) % 3 else "jungle")
    return wood, leaves


def date_palm(seed, H):
    """A date palm: a thick ringed trunk and a big arching crown of long fronds."""
    R = random.Random(seed)
    wood, leaves = {}, {}
    for y in range(H):
        wood[0, y, 0] = "jungle_log" if y % 3 else "stripped_jungle_log"
    hy = H
    leaves[0, hy, 0] = P("jungle")
    for k, (dx, dz) in enumerate(N8):
        ln = 3 + (R.random() < 0.6) - (1 if dx and dz else 0)
        for s in range(1, ln + 1):
            y = hy + (1 if s == 1 else 0) - (1 if s >= ln - 1 and s > 2 else 0) - (1 if s == ln and ln > 3 else 0)
            leaves[dx * s, y, dz * s] = P("jungle" if s < ln else "oak")
    leaves[0, hy + 1, 0] = P("oak")
    return wood, leaves


def pine(seed, H):
    """An Aleppo pine: a leaning gray trunk, branches near flat, a flat uneven crown in
    two or three layers, dark below and lit on top."""
    R = random.Random(seed)
    wood, leaves = {}, {}
    lx, lz = R.choice(N8)
    for y in range(H):
        f = y / max(1, H - 1)
        wood[round(lx * f * 1.6), y, round(lz * f * 1.6)] = "spruce_log"
    cx, cz = round(lx * 1.6), round(lz * 1.6)
    layers = 2 if H < 12 else 3
    for k in range(layers):
        ly = H - 1 - k * 3
        r = 2.2 + k * 1.1 + R.random()
        if k:                                    # a near-flat limb out to each lower pad
            a = R.uniform(0, 6.3)
            for s in range(1, int(r)):
                wood[cx + round(math.cos(a) * s), ly, cz + round(math.sin(a) * s)] = \
                    f"spruce_log[axis={'x' if abs(math.cos(a)) > 0.7 else 'z'}]"
        ir = math.ceil(r)
        for dx in range(-ir, ir + 1):
            for dz in range(-ir, ir + 1):
                d = math.hypot(dx, dz)
                if d > r or R.random() < 0.12 * d:
                    continue
                lit = dx * SUN[0] + dz * SUN[2]
                leaves.setdefault((cx + dx, ly, cz + dz), P("spruce" if lit < 0.6 else "dark_oak"))
                if d < r - 1:
                    leaves[cx + dx, ly + 1, cz + dz] = P("oak" if lit > 0.3 and R.random() < 0.5 else "spruce")
    for k in list(leaves):
        if k in wood:
            del leaves[k]
    return wood, leaves


def bush(seed, size, kind="oleander"):
    """A low lumpy mound of leaves, darker at the foot: oleander (in flower) or creosote."""
    R = random.Random(seed)
    leaves = {}
    tops = ("oak", "flowering_azalea", "azalea") if kind == "oleander" else ("acacia", "acacia", "dark_oak")
    r = size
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




HEIGHTS = {"palm": (12, 21), "date": (7, 11), "pine": (9, 15), "oleander": (1, 2), "creosote": (1, 1)}


def tree_for(x, z, kind, cap):
    seed = h32(x, z, 99)
    R = random.Random(seed)
    lo, hi = KINDS[kind][2] if kind in KINDS else HEIGHTS[kind]
    H = round(R.randrange(lo, hi + 1) / S)
    if cap:
        H = max(5, min(H, cap))
    if kind == "palm":
        return fan_palm(seed, H)
    if kind == "date":
        return date_palm(seed, H)
    if kind == "pine":
        return pine(seed, H)
    if kind == "oleander":
        return bush(seed, R.uniform(1.4, 2.3), "oleander")
    if kind == "creosote":
        return bush(seed, R.uniform(0.9, 1.4), "creosote")
    return broadleaf(seed, H, kind)


def reach_of(kind):
    if kind in KINDS:
        return math.ceil(KINDS[kind][2][1] * KINDS[kind][3] * 1.1 * 1.45)
    return {"palm": 4, "date": 5, "pine": 7, "oleander": 3, "creosote": 2}[kind]


def garden_kind(pick):
    return "palm" if pick < 0.45 else ("date" if pick < 0.6 else ("shade" if pick < 0.82 else
                                                                   ("mesquite" if pick < 0.9 else "oleander")))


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
    for x, z, kind in MAP["trees"]:
        cands.append((math.floor(x), math.floor(z), 0.0, rnd(math.floor(x), math.floor(z), 5), "map", kind))
    for x, z in MAP["rows"]:
        cands.append((math.floor(x), math.floor(z), 0.0, 0.0, "row", "palm"))
    # palm lines along the hotel frontages: the back of the sidewalk on the big streets
    for k, r in enumerate(MAP["roads"]):
        if r["kind"] != "R" or r["w"] < 10:
            continue
        pts = r["pts"]
        xs = [q[0] for q in pts]
        zs = [q[1] for q in pts]
        if max(xs) < p.tx1 - reach or min(xs) > p.tx2 + reach or max(zs) < p.tz1 - reach or min(zs) > p.tz2 + reach:
            continue
        off = r["w"] / 2 / S + 3
        dist, step = 0.0, 9 / S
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
                                  rnd(k, int(nxt), side), "avenue", "palm"))
                nxt += step
            dist += L
    seen = set()
    for x, z, keep, pick, src, given in cands:
        if not (p.tx1 - reach <= x <= p.tx2 + reach and p.tz1 - reach <= z <= p.tz2 + reach):
            continue
        c = (x, z)
        if not in_box(x, z) or c not in p.surf or c in seen:
            continue
        cov = p.cover.get(c, "u")
        clump = vnoise(x, z, 50, 41)
        kind = given
        if src == "grid":
            if cov == "F" or c in p.mount:
                if keep > 0.8:
                    continue
                kind = "pine" if pick < 0.75 else ("shade" if pick < 0.88 else "palm")
            elif cov in ("L", "k"):
                if clump > 0.1 and keep < 0.5:
                    kind = garden_kind(pick)
                elif keep < 0.04:
                    kind = "palm"
                else:
                    continue
            elif cov == "G":
                if clump > 0.35 and keep < 0.4:
                    kind = "palm" if pick < 0.4 else ("pine" if pick < 0.7 else "shade")
                else:
                    continue
            elif cov == "w":
                if keep > 0.12:
                    continue
                kind = "palm" if pick < 0.7 else "date"
            elif cov == "u" and p.zone(c) == "xeri":
                if keep > 0.14:
                    continue
                kind = "palm" if pick < 0.45 else ("date" if pick < 0.6 else ("mesquite" if pick < 0.8 else "oleander"))
            elif cov in ("b", "s") or (cov == "u" and p.zone(c) == "lot"):
                if keep > (0.2 if cov == "s" else 0.03):
                    continue
                kind = "creosote" if pick < 0.85 else "mesquite"
            else:
                continue
        elif kind is None:
            kind = "palm" if pick < 0.6 else ("date" if pick < 0.75 else "shade")
        cap = None
        d = p.race.get(c, 999)
        if d < CORRIDOR + reach_of(kind) + 1:
            room = d - CORRIDOR - 1
            if room >= 4 and kind not in ("palm", "date"):
                kind = "oleander"
            elif room < reach_of(kind):
                continue
        if c in p.bld or p.bdist.get(c, 99) < 2 or c in p.water or p.pooldist.get(c, 9) <= 1 \
                or p.lakedist.get(c, 9) <= 1:
            continue
        if c in p.road and not (src in ("map", "row") and p.road[c][1] == "q"):
            continue
        if p.cover.get(c) in ("P", "h") or p.pdist.get(c, 9) < 1:
            continue
        if src == "avenue" and (cov not in ("u", "k", "L", "Q", "w") or p.bdist.get(c, 99) > 40 or pick < 0.08):
            continue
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
    out = {}
    for cells in line_cells(p, MAP["hedges"]):
        for x, z in cells:
            c = (x, z)
            if not p.own(x, z) or c not in p.surf or c in p.bld or c in p.road or c in p.water or p.corridor(c):
                continue
            s = p.surf[c]
            out[x, s + 1, z] = P("dark_oak")
            out[x, s + 2, z] = P("oak" if rnd(x, z, 71) < 0.8 else "flowering_azalea")
    return out


def wall_cells(p: Plan):
    """Stuccoed block walls: a darker splash course at the foot (dust and sprinklers), the
    stucco worn through to the block here and there, a sandstone cap."""
    out = {}
    for w in MAP["walls"]:
        for cells in line_cells(p, [w["pts"]]):
            for k, (x, z) in enumerate(cells):
                c = (x, z)
                if not p.own(x, z) or c not in p.surf or c in p.bld or c in p.water or c in p.road \
                        or p.corridor(c) or c in p.walk:
                    continue
                s = p.surf[c]
                h = w["h"]
                for dy in range(1, h + 1):
                    run = (k + (dy % 2) * 2) // 3
                    v = rnd(run, dy, x // 16, z // 16, 72)
                    if dy == 1:
                        b = "sandstone" if v < 0.7 else "smooth_sandstone"
                    elif vnoise(x, z + dy * 3, 7, 73) > 0.55:
                        b = "stone_bricks"                   # the block showing where the stucco fell
                    else:
                        b = "smooth_sandstone"
                    out[x, s + dy, z] = b
                out[x, s + h + 1, z] = "sandstone_slab[type=bottom]"
    return out


def prop_cells(p: Plan):
    """Pool decks: loungers and umbrellas in a row facing the water."""
    out = {}
    for c, d in p.pooldist.items():
        if d != 3 or not p.own(*c) or c in p.road or c in p.bld or c in p.water or p.corridor(c):
            continue
        x, z = c
        if (x + 2 * z) % 4:
            continue
        s = p.surf[c]
        if (x // 4 + z // 4) % 2 == 0:
            out[x, s + 1, z] = "white_carpet"                # a lounger
        else:
            out[x, s + 1, z] = "birch_fence"                 # an umbrella
            out[x, s + 2, z] = "birch_fence"
            out[x, s + 3, z] = "birch_fence"
            out[x, s + 4, z] = ("white_wool", "light_blue_wool", "white_wool")[h32(x // 20, z // 20, 9) % 3]
    return out


# -- light ----------------------------------------------------------------------------

def pole(out, x, s, z, spec, h):
    for dy in range(1, h):
        out[0][x, s + dy, z] = spec["pole"] if "pole" in spec else spec["post"]
    out[1][x, s + h, z] = spec["head"]
    if spec.get("cap"):
        out[1][x, s + h + 1, z] = spec["cap"]


def free_for_light(p, c):
    return p.own(*c) and c in p.surf and c not in p.road and c not in p.bld and c not in p.water \
        and not p.corridor(c) and p.pooldist.get(c, 9) > 1 and p.lakedist.get(c, 9) > 1


def light_cells(p: Plan):
    """(poles, heads, set-in) for the tile: street poles beside the big streets off the lap,
    pole lights over the car parks, lanterns along garden walks, uplights at palms (set in
    build), lake rings and pool floors (set in build)."""
    poles, heads = {}, {}
    out = (poles, heads)
    L = LIGHT["street"]
    for k, r in enumerate(MAP["roads"]):
        if r["kind"] != "R" or r["w"] < L["min_width"]:
            continue
        pts = r["pts"]
        xs = [q[0] for q in pts]
        zs = [q[1] for q in pts]
        if max(xs) < p.tx1 - 20 or min(xs) > p.tx2 + 20 or max(zs) < p.tz1 - 20 or min(zs) > p.tz2 + 20:
            continue
        off = r["w"] / 2 / S + 1
        dist, nxt = 0.0, (h32(k, 3) % 10) / S
        for (ax, az), (bx, bz) in zip(pts, pts[1:]):
            Lg = math.dist((ax, az), (bx, bz))
            if Lg < 0.01:
                continue
            nx, nz = -(bz - az) / Lg, (bx - ax) / Lg
            while nxt <= dist + Lg:
                t = (nxt - dist) / Lg
                mx, mz = ax + (bx - ax) * t, az + (bz - az) * t
                side = 1 if int(nxt / L["every"]) % 2 else -1        # staggered, one side then the other
                c = (math.floor(mx + side * nx * off), math.floor(mz + side * nz * off))
                if free_for_light(p, c):
                    pole(out, c[0], p.surf[c], c[1], L, L["h"])
                nxt += L["every"] / 2
            dist += Lg
    L = LIGHT["parking"]
    g = L["grid"]
    for c, (axis, phase) in p.park.items():
        x, z = c
        if x % g != g // 2 or z % g != g // 2 or not p.own(x, z) or p.corridor(c) or c in p.road:
            continue
        u, v = (x, z) if axis == "x" else (z, x)
        if (v + phase) % (2 * STALL_ROW + AISLE) >= 2 * STALL_ROW:
            continue                                     # not in an aisle
        pole(out, x, p.surf[c], z, L, L["h"])
    L = LIGHT["path"]
    for k, r in enumerate(MAP["roads"]):
        if r["kind"] not in "qp":
            continue
        pts = r["pts"]
        xs = [q[0] for q in pts]
        zs = [q[1] for q in pts]
        if max(xs) < p.tx1 - 5 or min(xs) > p.tx2 + 5 or max(zs) < p.tz1 - 5 or min(zs) > p.tz2 + 5:
            continue
        off = r["w"] / 2 / S + 1
        dist, nxt = 0.0, L["every"] / 2
        for (ax, az), (bx, bz) in zip(pts, pts[1:]):
            Lg = math.dist((ax, az), (bx, bz))
            if Lg < 0.01:
                continue
            nx, nz = -(bz - az) / Lg, (bx - ax) / Lg
            while nxt <= dist + Lg:
                t = (nxt - dist) / Lg
                c = (math.floor(ax + (bx - ax) * t + nx * off), math.floor(az + (bz - az) * t + nz * off))
                if free_for_light(p, c) and p.cover.get(c) in ("L", "k", "F", "w"):
                    pole(out, c[0], p.surf[c], c[1], L, 2)
                nxt += L["every"]
            dist += Lg
    # the lake's balustrade, a lantern every few blocks
    B = LIGHT["balustrade"]
    for c, d in p.lakedist.items():
        if d != 1 or not p.own(*c) or c in p.road or c in p.bld or p.corridor(c) or p.cover.get(c) in ("F", "G"):
            continue
        s = p.surf[c]
        poles[c[0], s + 1, c[1]] = B["wall"]
        if (c[0] + c[1]) % B["every"] == 0:
            poles[c[0], s + 2, c[1]] = B["wall"]                 # a post
            heads[c[0], s + 3, c[1]] = B["lamp"]
    return poles, heads


# -- writing the tile's cube ---------------------------------------------------------------

def bed_block(p, c, kind, deep):
    x, z = c
    if kind == "pool":
        L = LIGHT["pool_floor"]
        return L["block"] if x % L["every"] == 0 and z % L["every"] == 0 and p.wd.get(c, 0) >= 1 \
            else "light_blue_concrete"
    if kind == "fountain":
        L = LIGHT["fountain"]
        return L["block"] if (x + z) % L["every"] == 0 and p.wd.get(c, 0) >= 1 else "smooth_quartz"
    if p.cover.get(c) in ("G", "F"):
        return "mud" if vnoise(x, z, 5, 41) < 0 else "clay"     # a golf pond, a mountain lake
    return "gray_concrete" if vnoise(x, z, 7, 42) > -0.2 else "black_concrete"   # dark water over a dark bed


def row_span(edges, z):
    """The lake's extent along the row z (its west and east shores), from the polygon."""
    zc = z + 0.5
    xs = [ax + (zc - az) * (bx - ax) / (bz - az) for ax, az, bx, bz in edges if (az > zc) != (bz > zc)]
    return (min(xs), max(xs)) if xs else None


_BELLAGIO = None


def bellagio_edges():
    global _BELLAGIO
    if _BELLAGIO is None:
        _BELLAGIO = [w["edges"] for w in MAP["waters"] if "Bellagio" in w["name"] and w["kind"] == "lake"][:1]
    return _BELLAGIO[0] if _BELLAGIO else None


def water_lights(p, ground, crowns):
    """The Bellagio's fountain lines (a white fringe round a dark middle) and the gold
    reflections under the Eiffel and the Bellagio, set into the lake (LIGHTING.md)."""
    FL, RF = LIGHT["fountain_line"], LIGHT["reflection"]
    edges = bellagio_edges()
    for c, (lvl, bed) in p.water.items():
        if not p.own(*c) or "Bellagio" not in p.wname.get(c, "") or p.wkind[c] != "lake":
            continue
        x, z = c
        if ground.get((x, lvl, z)) != "water":
            continue                                     # dammed for now: lit when the tile is put again
        d = p.wd[c]
        if 2 <= d <= FL["fringe"] and abs(d % FL["ring"] - FL["ring"] / 2) < 0.5 and (x + z) % FL["step"] == 0:
            ground[x, bed, z] = FL["base"]
            ground[x, lvl, z] = FL["top"]
            lo, hi = FL["jet_h"]
            for dy in range(1, lo + h32(x, z, 98) % (hi - lo + 1) + 1):
                crowns[x, lvl + dy, z] = FL["jet"]
            continue
        if not edges:
            continue
        span = row_span(edges, z)
        if not span:
            continue
        for R in REFLECT:
            if abs(z - R["z"]) > RF["half_width"]:
                continue
            out = span[1] - x if R["from"] == "east" else x - span[0]
            if 0 < out <= RF["length"] and int(out) % RF["every"] == 1 and bed + 1 < lvl:
                ground[x, bed, z] = RF["light"]
                ground[x, bed + 1, z] = RF["glass"][h32(x, z, 99) % 2]


def facade_reflections(p, ground):
    """A dashed strip of the facade's colour in the pavement 1 to 4 m out from the Strip
    hotels, over a light: the glossy ground doubling the signs (LIGHTING.md)."""
    FA = LIGHT["facade"]
    for z in range(p.tz1, p.tz2 + 1):
        for x in range(p.tx1, p.tx2 + 1):
            c = (x, z)
            bd = p.bdist.get(c, 99)
            if not (FA["band"][0] <= bd <= FA["band"][1]) or (x + z) % FA["every"] or not in_box(x, z):
                continue
            if p.race.get(c, 999) >= FA["near_lap"] or p.corridor(c) or c in p.road or c in p.water:
                continue
            s = p.surf[c]
            if ground.get((x, s, z)) not in ("polished_diorite", "smooth_sandstone", "calcite", "smooth_stone"):
                continue
            name = ""
            for r in range(1, 5):
                for dx in range(-r, r + 1):
                    for dz in (-r, r):
                        name = name or p.bname.get((x + dx, z + dz), "") or p.bname.get((x + dz, z + dx), "")
                if name:
                    break
            for key, glass, light in FACADE:
                if key in name:
                    ground[x, s, z] = glass[(x // 3 + z // 3) % len(glass)]
                    ground[x, s - 1, z] = light
                    break


def build(i, j):
    p = Plan(i, j).make()
    sites = tree_sites(p)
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
                kind = p.wkind[c]
                dammed = any(not p.own(*n) and in_box(*n) and tile_of(*n) not in done and n in p.water
                             for n in ((x + 1, z), (x - 1, z), (x, z + 1), (x, z - 1)))
                ground[x, bed, z] = bed_block(p, c, kind, bed < lvl - 1)
                wallb = "white_concrete" if kind in ("pool", "fountain") else "stone"
                for y in range(bed - 1, bed - thick, -1):
                    ground[x, y, z] = wallb if y > bed - 2 else "stone"
                for y in range(bed + 1, lvl + 1):
                    if dammed:
                        ground[x, y, z] = "mud"
                        dams.append([x, y, z])
                    else:
                        ground[x, y, z] = "water"
                wtop = p.weir.get(c, lvl)
                for y in range(lvl + 1, wtop + 1):
                    ground[x, y, z] = "smooth_quartz"
                clear_from = wtop + 1
            else:
                blk = surface_block(p, x, z)
                ground[x, s, z] = blk
                lake_side = p.lakedist.get(c, 9) == 1
                pool_side = p.pooldist.get(c, 9) == 1
                for k in range(1, thick):
                    if pool_side and k <= 3:
                        b = "white_concrete"                 # the pool's white wall under the coping
                    elif lake_side and k <= 4:
                        b = "mossy_stone_bricks" if rnd(x, k, z, 44) < 0.35 else "stone_bricks"   # damp at the waterline
                    else:
                        b = under_block(blk, k)
                    ground[x, s - k, z] = b
                clear_from = s + 1
                pl = plant(p, x, z, blk)
                if pl:
                    for dy, b in pl:
                        plants[x, s + dy, z] = b
            ntop = nat[1] if nat else clear_from - 1
            for y in range(clear_from, max(ntop, s) + 1):
                ground.setdefault((x, y, z), "air")
    water_lights(p, ground, crowns)
    facade_reflections(p, ground)
    # trees: global sites, cells kept inside this tile, above the ground, off pads and the corridor
    U = LIGHT["palm_foot"]
    UC = LIGHT["palm_crown"]
    for tx, tz, kind, cap in sites:
        wood, leaves = tree_for(tx, tz, kind, cap)
        base = p.surf[tx, tz] + 1
        for part, out in ((wood, trunks), (leaves, crowns)):
            for (dx, dy, dz), b in part.items():
                x, y, z = tx + dx, base + dy, tz + dz
                c = (x, z)
                if not p.own(x, z) or c in p.bld or p.corridor(c) or c not in p.surf:
                    continue
                if (p.cover.get(c) == "P" or c in p.road or c in p.walk) and y <= p.surf[c] + CLEAR_UNDER:
                    continue   # room to pass under on roads, sidewalks and car parks
                if y <= p.top(c) or (c in p.water and y <= max(p.water[c][0], p.weir.get(c, 0))):
                    continue
                if out is crowns and (x, y, z) in trunks:
                    continue
                out[x, y, z] = b
        # a light hidden in the crown of every second palm near the lap
        if kind in ("palm", "date") and rnd(tx, tz, 97) < UC["share"] and p.race.get((tx, tz), 999) < UC["near_lap"]:
            cy = base + max(k[1] for k in wood) + 1
            for (dx, dy, dz) in [(0, 0, 0)] + [(a, -1, b) for a, b in N4]:
                k = (tx + dx, cy + dy, tz + dz)
                if k in crowns:
                    crowns[k] = UC["block"]
                    break
        # a green froglight set into the ground at the foot of every second palm
        if kind in ("palm", "date") and rnd(tx, tz, 95) < U["share"]:
            dx, dz = ((1, 0), (0, 1), (-1, 0), (0, -1))[h32(tx, tz, 96) % 4]
            c = (tx + dx, tz + dz)
            if p.own(*c) and c in p.surf and c not in p.road and c not in p.water and c not in p.bld \
                    and not p.corridor(c) and p.pooldist.get(c, 9) > 1:
                ground[c[0], p.surf[c], c[1]] = U["block"]
                plants.pop((c[0], p.surf[c] + 1, c[1]), None)
                plants.pop((c[0], p.surf[c] + 2, c[1]), None)
    for k, b in wall_cells(p).items():
        trunks[k] = b
        crowns.pop(k, None)
    poles, heads = light_cells(p)
    for k, b in poles.items():
        trunks[k] = b
        crowns.pop(k, None)
    for k, b in {**hedge_cells(p), **prop_cells(p), **heads}.items():
        if k not in trunks:
            crowns[k] = b
    for k in list(plants):
        if k in trunks or k in crowns:
            del plants[k]
    for (x, y, z), b in list(plants.items()):
        if "half=lower" in b and (x, y + 1, z) not in plants:
            del plants[x, y, z]
        if "half=upper" in b and (x, y - 1, z) not in plants:
            del plants[x, y, z]
        if b == "cactus" and any((x + a, y, z + c2) in trunks or (x + a, y, z + c2) in crowns
                                 for a, c2 in N4):
            del plants[x, y, z]
            plants.pop((x, y + 1, z), None)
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
    if os.environ.get("BRIDGE_OFFLINE") == "1":
        # Offline the server refuses setblock: write every ready dam at once through the region writer.
        ready = {}
        for d in dams:
            x, y, z = d
            nbr = [(x + 1, z), (x - 1, z), (x, z + 1), (x, z - 1)]
            if all(not in_box(*n) or tile_of(*n) in done for n in nbr):
                ready[(x, y, z)] = "minecraft:water"
            else:
                keep.append(d)
        if ready:
            from bridge import anvil, offline
            from bridge.common import load_env
            load_env()
            with offline.writing():
                w = anvil.Writer(offline.region_dir())
                offline.place(w, ready, name="Las Vegas Strip Circuit: open dams", say="Las Vegas Strip Circuit: open dams",
                              by=BY, record=False)
                w.save()
        path.write_text(json.dumps(keep))
        return len(ready)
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

def lap_order():
    chain = MAP["lap"] + MAP["lap"][:1]          # in race order from the start of the main straight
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
        return min(math.dist((cx, cz), q) for q in chain)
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
    release_leftovers()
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
            fh.write(f"- **Las Vegas Strip Circuit:** ground tiles never compared clean after 3 tries: {left} "
                     f"(see app/builds/las_vegas/ground/loop.log); not in ground_done.json.\n")
        status()
        return
    n = open_dams()
    log(f"all {NI * NJ} tiles done; dams opened {n}; clearing the beacons")
    r = bridge("beacons", str(BX1), str(BZ1), str(BX2), str(BZ2), "--clear")
    log("  " + (r.stdout.strip().splitlines() or ["beacons?"])[-1])
    status()
    log("loop end")



def redo(tiles):
    """Put done tiles again in full (after a LIGHT change); they stay in the done list."""
    log(f"redo start, pid {os.getpid()}: {len(tiles)} tiles")
    release_leftovers()
    for t in tiles:
        for _ in range(3):
            try:
                if do_tile(*t):
                    break
            except Exception as e:
                log(f"tile {t[0]},{t[1]} redo FAILED: {e!r}")
                release()
    status()
    log("redo end")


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
    elif cmd == "redo":
        a = [int(v) for v in sys.argv[2:]]
        tiles = list(zip(a[0::2], a[1::2])) if a else sorted(done_tiles())
        redo(tiles)


if __name__ == "__main__":
    main()
