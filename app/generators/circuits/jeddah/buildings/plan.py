"""Jeddah buildings: the plan as data (grian). Run from app/.

Purpose: the built edge of a night street race on the Red Sea Corniche. The crowd,
the pits and the paddock are packed along the main straight; the rest of the lap
runs between the sea and the city, with the landmarks strung along the shore.

Style and scale: Red Sea modern. White render and pale stone, one splash of colour
per building (team colours in the paddock, timber on the hotel), flat roofs with
parapets and roof terraces; large scale for the landmarks, small scale (one block,
one thing) for the service blocks. Real size, 1 block = 1 m, through geo.Frame.

Focal point: the main straight looking north, the pit building and paddock on the
left, the main grandstand on the right, the two hospitality bridges over the lap at
the end, the Corniche Mosque on the shore beyond them.

Landmarks (see gen.py and landmarks.py):
  - the pit building and paddock (not mapped; placed from the photos along the pit
    lane), the main grandstand (1154622779) and an unmapped covered stand north of it;
  - the two hospitality bridges over the lap (1257884698, 1257884705), clear of the
    track by HOSP_CLEAR;
  - the grandstands by the shore (1154622780, 1154622782) and between the legs
    (1154622781);
  - the Corniche Mosque (node 608700976, El-Wakil) and the Al-Rahmah "floating"
    mosque (node 539501874) on piers in the sea;
  - the Jeddah EDITION hotel (1258744123);
  - the Diamond Tower (1244131504, mapped 432 m, unfinished) and the Sail Tower
    (1041158265, 264 m), both cut at a flat walkable roof at y 316.
"""
import json
import math
import os
import pickle
import sys
from pathlib import Path

from bridge import geo

HERE = Path(__file__).resolve().parent
APP = HERE.parents[2]
SLUG = "jeddah"
F = json.load(open(APP / f"builds/{SLUG}/frame.json"))
FRAME = geo.Frame(F["lat0"], F["lon0"], F["scale"], F["x0"], F["z0"], F["y0"], F["base"])
SCALE = F["scale"]
OSM = json.load(open(APP / f"out/geo/{SLUG}.osm.json"))["features"]
LAP_IDS = json.load(open(APP / f"out/geo/{SLUG}.lap.json"))
TERRAIN = json.load(open(APP / f"out/geo/{SLUG}.terrain.json"))
BY_ID = {f["id"]: f for f in OSM}
BOX = F["world_box"]
TILE = F["tile"]
TX0, TZ0 = BOX[0], BOX[1]
NI = (BOX[2] - BOX[0]) // TILE + 1
NJ = (BOX[3] - BOX[1]) // TILE + 1
TOP_Y = 316  # a flat walkable roof at most here (air at 317 and 318)
SEA_Y = F["sea_y"]
START = (F["main_straight_start"][0], F["main_straight_start"][2])
T1 = (17423, 17732)  # the end of the main straight (turn 1)


def blocks(metres):
    """A length in metres as blocks."""
    return metres / SCALE


def in_box(x, z):
    return BOX[0] <= x <= BOX[2] and BOX[1] <= z <= BOX[3]


def tile_of(x, z):
    return (x - TX0) // TILE, (z - TZ0) // TILE


def nearest(cells, x, z):
    best, bd = None, 1e18
    for c in cells:
        d = (c[0] - x) ** 2 + (c[1] - z) ** 2
        if d < bd:
            best, bd = c, d
    return best, math.sqrt(bd)


def latlon(x, z):
    """The block's centre as [lat, lon] (the frame's inverse)."""
    lat = FRAME.lat0 - (z + 0.5 - FRAME.z0) * FRAME.scale / geo.M_PER_DEG
    lon = FRAME.lon0 + (x + 0.5 - FRAME.x0) * FRAME.scale / FRAME.east
    return lat, lon


def terrain_m(x, z):
    """The real ground (or sea floor) at a block, metres above sea."""
    return geo.ground_at(TERRAIN, *latlon(x, z))


# -- the ground as synn0 built it, read from the saved region files ------------------------

NOT_GROUND = ("air", "leaves", "_log", "_wood", "grass", "fern", "flower", "sapling", "bush", "vine", "snow",
              "litter", "dandelion", "poppy", "tulip", "orchid", "allium", "bluet", "daisy", "cornflower", "lily",
              "berry", "petals", "carpet", "torch", "lantern", "kelp", "seagrass", "mushroom", "dripleaf", "azalea",
              "rose", "peony", "lilac", "sunflower", "eyeblossom", "cactus", "cane", "bamboo", "lichen", "wheat",
              "carrots", "potatoes", "beetroots", "hay_block", "pumpkin", "melon", "roots", "cobweb", "pale_moss",
              "dry_grass", "bush", "wildflowers", "firefly", "water", "button", "pressure_plate", "rail", "sign",
              "banner", "candle", "fence", "wall", "slab", "stairs", "trapdoor", "chain", "bars", "rod", "pane",
              "coral", "sea_pickle")
_WORLD = [None]


def new_world():
    """A fresh reader over the world's region files (each tile reads what is there now)."""
    from bridge.common import load_env
    from bridge import worlds
    from bridge.region import World
    load_env()
    _WORLD[0] = World(os.environ.get("WORLD_REGION_DIR") or worlds.region_dir())
    return _WORLD[0]


def world():
    return _WORLD[0] or new_world()


def is_ground(b):
    if b == "grass_block" or b.startswith("grass_block[") or b.startswith("dirt_path"):
        return True
    return not any(k in b for k in NOT_GROUND)


def column_top(x, z, hi=140, lo=-20):
    """(top ground y, is water) of a column: the highest ground block, skipping plants
    and street furniture; water counts as its surface."""
    w = world()
    secs = w._chunk(x >> 4, z >> 4)
    for sy in sorted((s for s in secs if lo >> 4 <= s <= hi >> 4), reverse=True):
        sec = secs[sy]
        if sec[0] == "air" and sec.count("air") == 4096:
            continue
        for ly in range(15, -1, -1):
            b = sec[(ly << 8) | ((z & 15) << 4) | (x & 15)]
            if b == "air" or b == "cave_air":
                continue
            if b.startswith("water"):
                return sy * 16 + ly, True
            if is_ground(b):
                return sy * 16 + ly, False
    return None, False


# -- the track: the keep-out ------------------------------------------------------------

def _lines(pred):
    out = []
    for f in OSM:
        if f["kind"] == "way" and pred(f["tags"]) and f.get("points"):
            out.append((f, geo.line(FRAME, f["points"])))
    return out


def _poly(ids):
    """A chain of ways as one list of float (x, z) vertices."""
    pts = []
    for i in ids:
        for lat, lon in BY_ID[i]["points"]:
            x = FRAME.x0 + (lon - FRAME.lon0) * FRAME.east / FRAME.scale
            z = FRAME.z0 - (lat - FRAME.lat0) * geo.M_PER_DEG / FRAME.scale
            if not pts or (abs(pts[-1][0] - x) + abs(pts[-1][1] - z)) > 0.1:
                pts.append((x, z))
    return pts


RACEWAYS = _lines(lambda t: t.get("highway") == "raceway")
LAP_CELLS = [c for i in LAP_IDS for c in geo.line(FRAME, BY_ID[i]["points"])]
PIT_IDS = [1121870473, 1257884704, 1257884703]  # south to north, the tunnel between
PIT_CELLS = [c for i in PIT_IDS for c in geo.line(FRAME, BY_ID[i]["points"])]
PIT_POLY = _poly(PIT_IDS)
STRAIGHT = 1359884758  # the main straight, north from the pits to turn 1
STRAIGHT_POLY = _poly([STRAIGHT])
ROAD_KINDS = ("primary", "secondary", "tertiary", "unclassified", "residential", "service", "track",
              "living_street", "pedestrian", "tertiary_link", "secondary_link", "primary_link", "trunk",
              "trunk_link")
ROADS = _lines(lambda t: t.get("highway") in ROAD_KINDS)
ROAD_CELLS = [c for _, cs in ROADS for c in cs[::2]]

LAP_HALF = blocks(7.5)     # a street circuit about 15 m wide
CLEAR = blocks(5.0)        # nothing within 5 m of the lap
PIT_HALF = blocks(7.0)     # the pit lane's fast and working lanes
OTHER_HALF = blocks(7.0)   # the Formula E and WTCR links
HOSP_CLEAR = blocks(7.0)   # air under the hospitality bridges over the track (real not known; 4 at least)


def _band(cells, r, step=1):
    out = set()
    ri = math.ceil(r)
    for x, z in cells[::step]:
        for dx in range(-ri, ri + 1):
            for dz in range(-ri, ri + 1):
                if dx * dx + dz * dz <= r * r:
                    out.add((x + dx, z + dz))
    return out


_RAGE = [None, None]
RAGE_PLAN = APP / f"builds/{SLUG}/track/plan.pickle"


def rage_surface():
    """rage's planned track surfaces {col: (y, ...)} if a plan exists (reloaded when it changes)."""
    try:
        m = RAGE_PLAN.stat().st_mtime
    except OSError:
        return {}
    if _RAGE[0] != m:
        surf = {}
        try:
            sys.path.insert(0, str(RAGE_PLAN.parent))
            import plan as _rp  # noqa: F401  (the pickle's class)
            p = pickle.loads(RAGE_PLAN.read_bytes())
            surf = getattr(p, "surf", {}) if not isinstance(p, dict) else p.get("surf", {})
        except Exception as e:  # not there yet, or a format we do not know
            print("no track plan:", e, flush=True)
        finally:
            if str(RAGE_PLAN.parent) in sys.path:
                sys.path.remove(str(RAGE_PLAN.parent))
            sys.modules.pop("plan", None)
        _RAGE[:] = [m, surf]
    return _RAGE[1]


_KEEP = [None]


def keepout():
    """Columns nothing of ours stands on: the lap plus 5 m, the pit lane, the other
    raceway links, and rage's planned surfaces."""
    if _KEEP[0] is None:
        k = _band(LAP_CELLS, LAP_HALF + CLEAR) | _band(PIT_CELLS, PIT_HALF)
        for f, cs in RACEWAYS:
            if f["id"] not in LAP_IDS and f["id"] not in PIT_IDS:
                k |= _band(cs, OTHER_HALF)
        _KEEP[0] = k
    return _KEEP[0] | set(rage_surface())


def along(poly, x, z):
    """(s, d) of a point against a polyline: s the distance along it, d the signed
    distance off it (+ to the right of its direction of travel)."""
    best = (1e18, 0.0, 0.0)
    s0 = 0.0
    for (ax, az), (bx, bz) in zip(poly, poly[1:]):
        dx, dz = bx - ax, bz - az
        L = math.hypot(dx, dz) or 1e-9
        t = max(0.0, min(1.0, ((x - ax) * dx + (z - az) * dz) / (L * L)))
        px, pz = ax + t * dx, az + t * dz
        dd = math.hypot(x - px, z - pz)
        if dd < best[0]:
            side = (dx * (z - az) - dz * (x - ax)) / L
            best = (dd, s0 + t * L, side)
        s0 += L
    return best[1], best[2]


# -- classification -----------------------------------------------------------------------

RAHMA_HALL = 1258945369  # the Al-Rahmah mosque's prayer hall outline
CONCERT = 1258945353  # "Formula 1 Concert Zone": an open-air venue
HOSP_BRIDGES = (1257884698, 1257884705)
MAIN_STAND = 1154622779
DIAMOND = 1244131504
SAIL = 1041158265
EDITION = 1258744123
MOSQUE_BLD = 1490239276  # a neighbourhood mosque in the city
CORNICHE_MOSQUE = 608700976
RAHMA = 539501874
STAND_SEATS = {  # the stands are pale under white roofs; a little colour per stand
    MAIN_STAND: "smooth_sandstone_stairs", 1154622780: "sandstone_stairs", 1154622782: "sandstone_stairs",
    1154622781: "smooth_sandstone_stairs", -7101: "smooth_sandstone_stairs",
}
HALLS = ("industrial", "warehouse", "hangar")


def classify(f, n, dist):
    t = f["tags"]
    b = t.get("building")
    i = f["id"]
    if i == RAHMA_HALL:
        return "open"  # built as part of the Al-Rahmah mosque (landmarks)
    if i == CONCERT:
        return "open"  # an open-air venue: nothing built
    if i in HOSP_BRIDGES:
        return "hospbridge"
    if i == DIAMOND:
        return "diamond"
    if i == SAIL:
        return "sail"
    if i == EDITION:
        return "edition"
    if b == "mosque" or (t.get("amenity") == "place_of_worship" and b):
        return "mosque"
    if b == "grandstand" or t.get("leisure") == "bleachers":
        return "stand"
    if b == "carport":
        return "shade"
    if b == "roof":
        return "canopy"
    if b == "construction":
        return "site"
    if b in HALLS:
        return "hall"
    if n < 30:
        return "shed"
    if n > 6000:
        return "hall"
    return "modern"


class Building:
    def __init__(self, f, cells, kind, dist):
        self.f, self.id, self.tags = f, f["id"], f["tags"]
        self.name = self.tags.get("name", "")
        self.cells = cells
        self.kind = kind
        self.dist = dist  # blocks to the nearest lap centre line cell
        xs = [c[0] for c in cells]
        zs = [c[1] for c in cells]
        self.bbox = (min(xs), min(zs), max(xs), max(zs))
        n = len(cells)
        mx, mz = sum(xs) / n, sum(zs) / n
        self.centre = (mx, mz)
        sxx = sum((x - mx) ** 2 for x in xs) / n
        szz = sum((z - mz) ** 2 for z in zs) / n
        sxz = sum((x - mx) * (z - mz) for x, z in cells) / n
        ang = 0.5 * math.atan2(2 * sxz, sxx - szz)
        self.axis = (math.cos(ang), math.sin(ang))  # long axis
        big = 0.5 * (sxx + szz) + math.sqrt(0.25 * (sxx - szz) ** 2 + sxz * sxz)
        small = 0.5 * (sxx + szz) - math.sqrt(0.25 * (sxx - szz) ** 2 + sxz * sxz)
        self.aspect = math.sqrt(big / max(small, 1e-6))
        self.front = None

    def uv(self, x, z):
        ax, az = self.axis
        dx, dz = x - self.centre[0], z - self.centre[1]
        return dx * ax + dz * az, dx * -az + dz * ax

    def tiles(self, margin=6):
        x0, z0, x1, z1 = self.bbox
        a = tile_of(max(BOX[0], x0 - margin), max(BOX[1], z0 - margin))
        b = tile_of(min(BOX[2], x1 + margin), min(BOX[3], z1 + margin))
        return {(i, j) for i in range(a[0], b[0] + 1) for j in range(a[1], b[1] + 1)}


def _synthetic(fid, name, cells, kind, tags=None):
    f = {"id": fid, "kind": "synthetic", "tags": dict(tags or {}, name=name)}
    xs = [c[0] for c in cells]
    zs = [c[1] for c in cells]
    _, dist = nearest(LAP_CELLS[::3], sum(xs) / len(xs), sum(zs) / len(zs))
    return Building(f, set(cells), kind, dist)


def _cells(f):
    if f["kind"] == "way" and f.get("points") and len(f["points"]) > 3:
        return geo.footprint(FRAME, f["points"])
    if f["kind"] == "relation" and f.get("rings"):
        outer = [r for r, role in zip(f["rings"], f["roles"]) if role != "inner"]
        inner = [r for r, role in zip(f["rings"], f["roles"]) if role == "inner"]
        cells = set()
        for r in outer:
            if len(r) > 2:
                cells |= geo.footprint(FRAME, r, holes=inner)
        return cells
    return set()


_ALL = []


def load():
    """Every building and stand inside the area, classified, cut back from the track
    (the hospitality bridges keep their span over it), plus what the map leaves out."""
    if _ALL:
        return _ALL
    keep = keepout()
    lap = LAP_CELLS[::3]
    out = []
    for f in OSM:
        t = f["tags"]
        if not ("building" in t or t.get("leisure") == "bleachers"):
            continue
        if t.get("building") == "no":
            continue
        cells = {c for c in _cells(f) if in_box(*c)}
        if f["id"] not in HOSP_BRIDGES:
            cells -= keep
        if len(cells) < 4:
            continue
        xs = [c[0] for c in cells]
        zs = [c[1] for c in cells]
        _, dist = nearest(lap, sum(xs) / len(xs), sum(zs) / len(zs))
        out.append(Building(f, cells, classify(f, len(cells), dist), dist))
    out = [b for b in out if b.kind != "open"]
    taken = set().union(*(b.cells for b in out))
    from . import landmarks
    out += landmarks.unmapped(taken)
    _ALL.extend(out)
    return out


if __name__ == "__main__":
    from collections import Counter
    bs = load()
    print(len(bs), Counter(b.kind for b in bs))
    for b in bs:
        if b.kind not in ("modern", "shed") or b.name:
            print(b.id, b.kind, b.name, len(b.cells), b.bbox, f"{b.dist:.0f}", f"aspect {b.aspect:.1f}")
