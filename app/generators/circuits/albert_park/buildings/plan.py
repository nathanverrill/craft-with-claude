"""Albert Park buildings: the plan as data (grian; machinery after Jeddah's). Run from app/.

Purpose: the built edge of a park circuit round a lake in Melbourne. The pit building
and the race-week paddock and grandstands line the pit straight on Aughtie Drive; the
lap runs round Albert Park Lake past the Melbourne Sports and Aquatic Centre, Lakeside
Stadium, the boathouses and the golf course, with the St Kilda Road and Queens Road
towers as the skyline across the water and Victorian terraces of Albert Park, Middle
Park and South Melbourne all round.

Style and scale: Melbourne Victorian for the houses (red and cream brick, render, a
hipped corrugated-iron or slate roof with an overhang, a front verandah with iron
lace); late-modern for the towers (one structural colour per tower, a repeated floor
pattern, glass set one back behind piers and spandrels, a plant-room crown); the park
buildings in timber and brick under iron roofs with deep eaves. Small scale (one
block, one thing) everywhere except the roof lettering. Real size through geo.Frame.

Focal point: the pit straight looking north-west, the long pit building with
MELBOURNE on its roof on the right, the Fangio stand on the left, the towers across
the lake ahead.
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
SLUG = "albert_park"
F = json.load(open(APP / f"builds/{SLUG}/frame.json"))
FRAME = geo.Frame(F["lat0"], F["lon0"], F["scale"], F["x0"], F["z0"], F["y0"], F["base"])
SCALE = F["scale"]
OSM = json.load(open(APP / f"out/geo/{SLUG}.osm.json"))["features"]
LAP_PTS = json.load(open(APP / f"out/geo/{SLUG}.lap_points.json"))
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


def blocks(metres):
    """A length in metres as blocks."""
    return metres / SCALE


def metres_at(y):
    """Metres above sea level of a block y (the frame's height rule, base 0)."""
    return (y - FRAME.y0) * SCALE + F["base"]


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
    lat = FRAME.lat0 - (z + 0.5 - FRAME.z0) * FRAME.scale / geo.M_PER_DEG
    lon = FRAME.lon0 + (x + 0.5 - FRAME.x0) * FRAME.scale / FRAME.east
    return lat, lon


def fxz(lat, lon):
    """A [lat, lon] as float world (x, z)."""
    return (FRAME.x0 + (lon - FRAME.lon0) * FRAME.east / FRAME.scale,
            FRAME.z0 - (lat - FRAME.lat0) * geo.M_PER_DEG / FRAME.scale)


# -- the ground as scar built it, read from the saved region files ---------------------------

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


def column_top(x, z, hi=200, lo=-20):
    """(top ground y, is water) of a column, skipping plants and street furniture."""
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


# -- the lap, the pit straight and the keep-out ------------------------------------------------

def _lines(pred):
    out = []
    for f in OSM:
        if f["kind"] == "way" and pred(f["tags"]) and f.get("points"):
            out.append((f, geo.line(FRAME, f["points"])))
    return out


LAP_F = [fxz(*p) for p in LAP_PTS]  # race order from the start of the pit straight
LAP_S = [0.0]
for _a, _b in zip(LAP_F, LAP_F[1:]):
    LAP_S.append(LAP_S[-1] + math.dist(_a, _b))
LAP_LEN = LAP_S[-1]
LAP_CELLS = geo.line(FRAME, LAP_PTS + [LAP_PTS[0]])


def lap_part(s0, s1):
    """The lap's float vertices between s0 and s1 metres from the start, the ends
    interpolated (the straights have few vertices)."""
    a, b = blocks(s0), blocks(s1)

    def at(s):
        for (p, sp), (q, sq) in zip(zip(LAP_F, LAP_S), zip(LAP_F[1:], LAP_S[1:])):
            if sp <= s <= sq:
                t = (s - sp) / ((sq - sp) or 1)
                return (p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t)
        return LAP_F[-1] if s > 0 else LAP_F[0]
    pts = [at(max(0.0, a))] + [p for p, s in zip(LAP_F, LAP_S) if a < s < b] + [at(min(LAP_LEN, b))]
    dense = [pts[0]]
    for p, q in zip(pts, pts[1:]):  # a vertex every 4 blocks at most
        n = max(1, math.ceil(math.dist(p, q) / 4))
        dense += [(p[0] + (q[0] - p[0]) * k / n, p[1] + (q[1] - p[1]) * k / n) for k in range(1, n + 1)]
    return dense


STRAIGHT_S = (150.0, 960.0)  # the pit straight on Aughtie Drive, to turn 1
STRAIGHT_POLY = lap_part(*STRAIGHT_S)
T1 = (56890, 35133)  # turn 1, at the north-west end of the straight
ROAD_KINDS = ("primary", "secondary", "tertiary", "unclassified", "residential", "service", "track",
              "living_street", "pedestrian", "tertiary_link", "secondary_link", "primary_link", "trunk",
              "trunk_link")
ROADS = _lines(lambda t: t.get("highway") in ROAD_KINDS)
ROAD_CELLS = [c for _, cs in ROADS for c in cs[::2]]
CAR_ROADS = {c for f, cs in ROADS if f["tags"].get("highway") not in ("service", "track", "pedestrian")
             for c in cs}
RACEWAYS = _lines(lambda t: t.get("highway") == "raceway")

LAP_HALF = blocks(7.5)     # the park roads as a circuit, about 12 to 15 m wide
CLEAR = blocks(5.0)        # nothing within 5 m of the lap
PIT_HALF = blocks(6.0)

# the pit building: the sports pavilions on Aughtie Drive (photos: one long grey roof with
# MELBOURNE in blue letters, garages to the straight), 3-level pavilion at the turn 1 end
PIT_MAIN = (321789097, 321789093, 321789092, 321789094, 321789095)
PIT_END = 993669986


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


def offset(poly, d):
    """A polyline moved d blocks to the right of its direction of travel."""
    out = []
    for i, (x, z) in enumerate(poly):
        a = poly[max(0, i - 1)]
        b = poly[min(len(poly) - 1, i + 1)]
        dx, dz = b[0] - a[0], b[1] - a[1]
        L = math.hypot(dx, dz) or 1
        out.append((x - dz / L * d, z + dx / L * d))
    return out


def _band(cells, r, step=1):
    out = set()
    ri = math.ceil(r)
    for x, z in cells[::step]:
        for dx in range(-ri, ri + 1):
            for dz in range(-ri, ri + 1):
                if dx * dx + dz * dz <= r * r:
                    out.add((x + dx, z + dz))
    return out


def _poly_cells(ids):
    cells = set()
    for i in ids:
        f = BY_ID[i]
        cells |= geo.footprint(FRAME, f["points"])
    return cells


def _pit_lane():
    """The pit lane is not mapped: halfway between the straight's edge and the pit
    building's front, along the length of the building plus its entry and exit."""
    cells = _poly_cells(PIT_MAIN + (PIT_END,))
    ds = [along(STRAIGHT_POLY, x + .5, z + .5) for x, z in cells]
    front = min(d for s, d in ds if d > 0)
    s0, s1 = min(s for s, d in ds), max(s for s, d in ds)
    mid = (LAP_HALF + front) / 2
    half = max(PIT_HALF, (front - LAP_HALF) / 2 - 0.5)
    pts = [p for p in STRAIGHT_POLY if s0 - 60 <= along(STRAIGHT_POLY, *p)[0] <= s1 + 60]
    return offset(pts, mid), half, front, (s0, s1), max(d for s, d in ds)


PIT_POLY, PIT_LANE_HALF, PIT_FRONT, PIT_SPAN, PIT_BACK = _pit_lane()
PIT_CELLS = []
for (_a, _b) in zip(PIT_POLY, PIT_POLY[1:]):
    n = max(1, int(math.dist(_a, _b)))
    for k in range(n):
        t = k / n
        PIT_CELLS.append((round(_a[0] + (_b[0] - _a[0]) * t), round(_a[1] + (_b[1] - _a[1]) * t)))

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
            import plan as _rp  # noqa: F401
            p = pickle.loads(RAGE_PLAN.read_bytes())
            surf = getattr(p, "surf", {}) if not isinstance(p, dict) else p.get("surf", {})
        except Exception as e:
            print("no track plan:", e, flush=True)
        finally:
            if str(RAGE_PLAN.parent) in sys.path:
                sys.path.remove(str(RAGE_PLAN.parent))
            sys.modules.pop("plan", None)
        _RAGE[:] = [m, surf]
    return _RAGE[1]


_KEEP = [None, None, None]


def keepout():
    """Columns nothing of ours stands on: the lap plus 5 m, the pit lane, and rage's
    planned surfaces (the union kept until rage's plan changes)."""
    if _KEEP[0] is None:
        _KEEP[0] = _band(LAP_CELLS, LAP_HALF + CLEAR) | _band(PIT_CELLS, PIT_LANE_HALF)
    surf = rage_surface()
    if _KEEP[1] is not surf:
        _KEEP[1] = surf
        _KEEP[2] = _KEEP[0] | set(surf)
    return _KEEP[2]


_WATER = [None]


def water():
    """Columns of mapped open water (the lake, ponds): no stand or unit goes there."""
    if _WATER[0] is None:
        w = set()
        for f in OSM:
            if f["tags"].get("natural") != "water":
                continue
            w |= _cells(f)
        _WATER[0] = w
    return _WATER[0]


# -- classification -----------------------------------------------------------------------------

MSAC = 154881920          # the main hall of the Melbourne Sports and Aquatic Centre (13 m)
MSAC_ROOF = 321791822     # the outdoor pool canopy (building=roof, 10 m)
LAKESIDE_STANDS = (45381088, 154181818)  # Lakeside Stadium's two stands (12 m)
LAKESIDE_CENTRE = (56820, 34315)          # the athletics track's middle
BOATHOUSES = {208150115: "The Boatshed", 488129125: "Albert Sailing Club", 208150114: "1st Victorian Sea Scouts",
              208150113: "boathouse", 45390514: "boathouse", 154188513: "jetty shelter"}
POINT = 26812017          # The Point restaurant on the lake (mapped 11 levels: two in fact)
POWERHOUSE = 26811587
GOLF_HOUSE = 205284426    # the golf clubhouse off Lakeside Drive (3 m, a low hall)
PAVILIONS = {154529390, 45118481, 45391275, 45391282, 45021156, 154708921, 154532560, 698804415, 340058998,
             205282763, 154708922}
TOWER_M = 24.0            # at and over this a tower (tower kit), under it a block (modern kit)
# heights imported in one batch (ids 1081..., and these relations) are roof levels above sea
AHD_REL = {14454812, 17035618, 17323272, 19274356}
HOUSES = ("house", "terrace", "semidetached_house", "detached", "bungalow", "cabin")
SHEDS = ("shed", "garage", "garages", "carport", "toilets", "kiosk", "shelter", "service", "greenhouse")
SEATS = {}


def num(v):
    if v is None:
        return None
    try:
        return float(str(v).replace("m", "").split(";")[0].strip())
    except ValueError:
        return None


def height_m(b, floor_y):
    """The building's height above its floor in metres, or None when the map says nothing.
    The 1081... batch tags the roof's height above sea: the floor's own height comes off."""
    t = b.tags
    h, lv = num(t.get("height")), num(t.get("building:levels"))
    if b.id == POINT:
        return 8.0
    if h and (1081000000 <= b.id < 1082000000 or b.id in AHD_REL):
        g = metres_at(floor_y)
        if h - g >= 2.5:
            h = h - g
        elif h > 8:
            h = None
    if h and lv and h > lv * 6:
        h = lv * 3.5
    if not h and lv:
        h = lv * 3.4 + 0.6
    return h


def classify(f, n):
    t = f["tags"]
    b = t.get("building")
    i = f["id"]
    if i in PIT_MAIN:
        return "pit"
    if i == PIT_END:
        return "pitend"
    if i == MSAC:
        return "msac"
    if i in LAKESIDE_STANDS:
        return "lstand"
    if i in BOATHOUSES or i == POWERHOUSE:
        return "boathouse"
    if i == POINT:
        return "point"
    if i == GOLF_HOUSE:
        return "clubhouse"
    if i in PAVILIONS or b == "pavilion":
        return "pavilion"
    if b in ("church", "synagogue", "cathedral", "chapel") or t.get("amenity") == "place_of_worship":
        return "church"
    if b == "grandstand" or t.get("leisure") == "bleachers":
        return "stand"
    if b == "roof" or b == "carport":
        return "canopy"
    if b == "construction":
        return "site"
    if b in ("bridge",):
        return "open"
    lv = num(t.get("building:levels")) or 0
    tall = lv >= 4 or (num(t.get("height")) or 0) > 14
    if b in SHEDS or n < 25:
        return "shed"
    if b in HOUSES and not tall:
        return "house"
    if b in ("apartments", "office", "commercial", "hotel", "residential", "retail", "school", "public",
             "military", "industrial", "warehouse", "train_station", "kindergarten", "parking", "hospital") \
            or tall or n > 400 or t.get("name"):
        if b in ("commercial", "retail") and n < 400 and not tall:
            return "shop"
        return "modern"
    return "house"


class Building:
    def __init__(self, f, cells, kind, dist):
        self.f, self.id, self.tags = f, f["id"], f["tags"]
        self.name = self.tags.get("name", "")
        self.cells = cells
        self.kind = kind
        self.dist = dist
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
        self.axis = (math.cos(ang), math.sin(ang))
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
FOOT = {}  # (x, z) -> building id, every footprint (overhangs and verandahs never go over another)
FIRST = ("pit", "pitend", "msac", "lstand", "boathouse", "point", "clubhouse", "pavilion", "church", "stand")


def load():
    """Every building inside the area, classified, cut back from the track, landmarks
    first (a later footprint gives up what an earlier one holds), plus what the map
    leaves out (the race-week paddock and grandstands)."""
    if _ALL:
        return _ALL
    keep = keepout()
    lap = LAP_CELLS[::3]
    found = []
    for f in OSM:
        t = f["tags"]
        if "building" not in t or t.get("building") == "no" or f["kind"] == "node":
            continue
        cells = {c for c in _cells(f) if in_box(*c)}
        cells -= keep
        if len(cells) < 4:
            continue
        found.append((f, cells, classify(f, len(cells))))
    found.sort(key=lambda r: (0 if r[2] in FIRST else 1, -len(r[1])))
    taken = set()
    out = []
    for f, cells, kind in found:
        if kind == "open":
            continue
        n0 = len(cells)
        cells = cells - taken
        if len(cells) < max(4, 0.5 * n0):
            continue
        xs = [c[0] for c in cells]
        zs = [c[1] for c in cells]
        _, dist = nearest(lap, sum(xs) / len(xs), sum(zs) / len(zs))
        out.append(Building(f, cells, kind, dist))
        taken |= cells
    pits = [b for b in out if b.kind == "pit"]
    if pits:  # the pavilions are one pit building: one long block in the photos, so the band
        out = [b for b in out if b.kind != "pit"]  # along the straight from the first to the last
        union = set().union(*(b.cells for b in pits))
        sd = {c: along(STRAIGHT_POLY, c[0] + .5, c[1] + .5) for c in union}
        s0, s1 = min(s for s, d in sd.values()), max(s for s, d in sd.values())
        xs, zs = [c[0] for c in union], [c[1] for c in union]
        band = set()
        for x in range(min(xs) - 30, max(xs) + 31):
            for z in range(min(zs) - 30, max(zs) + 31):
                s, d = along(STRAIGHT_POLY, x + .5, z + .5)
                if s0 <= s <= s1 and PIT_FRONT <= d <= PIT_BACK:
                    band.add((x, z))
        pav = {c for b in out if b.kind == "pitend" for c in b.cells}
        band = band - pav - keep - (taken - union)
        out.insert(0, _synthetic(-7001, "pit building", band, "pit", tags={"building": "yes"}))
        taken |= band
    from . import landmarks
    out += landmarks.unmapped(taken)
    for b in out:
        for c in b.cells:
            FOOT.setdefault(c, b.id)
    _ALL.extend(out)
    return out


if __name__ == "__main__":
    from collections import Counter
    bs = load()
    print(len(bs), Counter(b.kind for b in bs))
    print("pit lane: front of the building", round(PIT_FRONT, 1), "back", round(PIT_BACK, 1), "half", PIT_LANE_HALF,
          "span", PIT_SPAN)
    for b in bs:
        if b.kind not in ("house", "shed", "modern", "shop") or b.name:
            print(b.id, b.kind, b.name, len(b.cells), b.bbox, f"{b.dist:.0f}")
