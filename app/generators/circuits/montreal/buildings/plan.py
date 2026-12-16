"""Circuit Gilles Villeneuve buildings: the plan as data (grian; machinery after Albert Park's,
itself after Jeddah's). Run from app/.

Purpose: the built edge of an island circuit made out of a world's fair. The lap runs round
Île Notre-Dame, the ground of Expo 67: the pit building and paddock on the rowing basin's west
bank at the south, the Casino (the French and Québec pavilions) on the back straight, the
basin's boathouses and finish tower at the north end by the hairpin, and the Expo pavilions
that stayed (Canada, Jamaica, Tunisia, Korea) in the park on the west side. Across the canal on
Île Sainte-Hélène stands the focal point of the whole area, Buckminster Fuller's Biosphère.

Style and scale: Expo 67 modernism - white and grey concrete, steel and glass, one structural
colour per building, glass set one back behind piers, flat roofs with an overhang ring -
with the island's older stone buildings (the Hélène-de-Champlain pavilion, the Lévis tower)
in rustic stone under steep slate roofs, and the race-week stands and team units in white.
Small scale (one block, one thing) everywhere; real size through geo.Frame.

Focal point: the Biosphère, a 76 m lattice sphere 62 m high seen over the trees from the
hairpin and the Casino straight; the Casino's white fins on the basin are the second.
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
SLUG = "montreal"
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


STRAIGHT_S = (0.0, 760.0)  # the pit straight: the final chicane's exit to the braking zone for turn 1
STRAIGHT_POLY = lap_part(*STRAIGHT_S)
ROAD_KINDS = ("primary", "secondary", "tertiary", "unclassified", "residential", "service", "track",
              "living_street", "pedestrian", "tertiary_link", "secondary_link", "primary_link", "trunk",
              "trunk_link", "busway")
ROADS = _lines(lambda t: t.get("highway") in ROAD_KINDS)
ROAD_CELLS = [c for _, cs in ROADS for c in cs[::2] if in_box(*c)]
CAR_ROADS = {c for f, cs in ROADS if f["tags"].get("highway") not in ("service", "track", "pedestrian")
             for c in cs if in_box(*c)}
RACEWAYS = _lines(lambda t: t.get("highway") == "raceway")

LAP_HALF = blocks(7.5)     # the race surface about 12 to 15 m wide (the map says 8)
CLEAR = blocks(5.0)        # nothing within 5 m of the lap
PIT_HALF = blocks(6.0)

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


PIT_WAY = 413000959       # the pit lane, mapped (north to south)
PIT_MAIN = 42229671       # "Paddocks": the pit building (2019), garages to the pit lane
T1 = (-25360, 2975)       # race control goes at the pit building's north end (guess)
PIT_POLY = [fxz(*p) for p in BY_ID[PIT_WAY]["points"]]
PIT_CELLS = geo.line(FRAME, BY_ID[PIT_WAY]["points"])
PIT_LANE_HALF = PIT_HALF


def _pit_side():
    cells = geo.footprint(FRAME, BY_ID[PIT_MAIN]["points"])
    ds = [along(STRAIGHT_POLY, x + .5, z + .5) for x, z in cells]
    side = 1 if sum(d for s, d in ds) > 0 else -1
    dd = [d * side for s, d in ds]
    return side, min(dd), max(dd), (min(s for s, d in ds), max(s for s, d in ds))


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
            w |= {c for c in _cells(f) if in_box(*c)}
        _WATER[0] = w
    return _WATER[0]


# -- classification -----------------------------------------------------------------------------

BIOSPHERE = 26288030      # Buckminster Fuller's US pavilion, 62 m (the map), 76 m across
CASINO_MAIN = 26698931    # the French pavilion, the footbridge over the canal and the Québec pavilion
CASINO_ANNEX = 439917766  # the casino's later wing on the north-west side
CANADA = 46866695         # Pavillon du Canada (the park's offices today)
JAMAICA = 433151288
TUNISIA = 46866700
KOREA = 310084402
ROTONDE = 438638927
LEVIS = 433277863         # the Lévis tower: a stone water tower like a keep (1936)
CHAMPLAIN = 82141843      # Pavillon Hélène-de-Champlain: fieldstone, steep roofs (1938), 10 m
LIGHTHOUSE = 697865988    # Phare de l'Île Notre-Dame
PIRELLI = 1074327625      # Tour Pirelli: a race-week tower by the back straight
FINISH = 1245018630       # the rowing basin's finish tower
BOATHALLS = {115814115: "boathouses", 697858334: "boathouse wing", 433151283: "Pavillon des activités nautiques",
             46866698: "Pavillon 76"}
PAVILIONS = {433148457, 433148456, 82008613, 697029049, 82249721, 1208644114}
AQUATIC = 46866854
METRO = 91535518          # Jean-Drapeau metro station
TOWER_M = 24.0            # at and over this a tower (tower kit), under it a block (modern kit)
HOUSES = ("house", "terrace", "semidetached_house", "detached", "bungalow", "cabin")
SHEDS = ("shed", "garage", "garages", "carport", "toilets", "kiosk", "shelter", "service", "greenhouse")
SEATS = {}
# Île Sainte-Hélène's festival ground: mapped stands round a covered stage
FEST_STANDS = {643008816, 643008817, 643008818, 643008819, 643008820, 643008821, 645487299, 645487301,
               645815489, 645815490}
FEST_STAGE = 643207351


def num(v):
    if v is None:
        return None
    try:
        return float(str(v).replace("m", "").split(";")[0].strip())
    except ValueError:
        return None


def height_m(b, floor_y):
    """The building's height above its floor in metres, or None when the map says nothing."""
    t = b.tags
    h, lv = num(t.get("height")), num(t.get("building:levels"))
    if h and lv and h > lv * 6:
        h = lv * 3.5
    if not h and lv:
        h = lv * 3.4 + 0.6
    return h


def classify(f, n):
    t = f["tags"]
    b = t.get("building")
    i = f["id"]
    named = {PIT_MAIN: "pit", BIOSPHERE: "biosphere", CASINO_MAIN: "casino", CASINO_ANNEX: "casino_annex",
             CANADA: "canada", JAMAICA: "jamaica", TUNISIA: "tunisia", KOREA: "korea", ROTONDE: "rotonde",
             LEVIS: "levis", CHAMPLAIN: "champlain", LIGHTHOUSE: "lighthouse", PIRELLI: "pirelli",
             FINISH: "finish", AQUATIC: "aquatic", METRO: "metro", FEST_STAGE: "stage"}
    if i in named:
        return named[i]
    if i in BOATHALLS:
        return "boathall"
    if i in FEST_STANDS:
        return "feststand"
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
    if t.get("name") and t.get("historic"):
        return "pavilion"
    if b in ("apartments", "office", "commercial", "hotel", "residential", "retail", "school", "public",
             "military", "industrial", "warehouse", "train_station", "kindergarten", "parking", "hospital",
             "college", "transportation", "hangar") or tall or n > 400 or t.get("name"):
        if b in ("commercial", "retail") and n < 400 and not tall:
            return "kiosk"
        return "modern"
    return "kiosk" if n < 200 else "modern"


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


def _ring(pts):
    return [fxz(lat, lon) for lat, lon in pts]


def scan_fill(rings, clip=None):
    """Columns whose centres fall inside the rings (even-odd, so holes cut out), by scanlines,
    clipped to the box (a river outline is far bigger than the area)."""
    edges = []
    zmin, zmax = 1e18, -1e18
    for r in rings:
        for (x1, z1), (x2, z2) in zip(r, r[1:] + r[:1]):
            if z1 == z2:
                continue
            edges.append((x1, z1, x2, z2))
            zmin, zmax = min(zmin, z1, z2), max(zmax, z1, z2)
    if not edges:
        return set()
    bx0, bz0, bx1, bz1 = clip or BOX
    out = set()
    for z in range(max(math.floor(zmin), bz0), min(math.ceil(zmax), bz1) + 1):
        cz = z + 0.5
        xs = []
        for x1, z1, x2, z2 in edges:
            if (z1 <= cz < z2) or (z2 <= cz < z1):
                xs.append(x1 + (cz - z1) * (x2 - x1) / (z2 - z1))
        xs.sort()
        for a, b in zip(xs[::2], xs[1::2]):
            for x in range(max(math.ceil(a - 0.5), bx0), min(math.floor(b - 0.5), bx1) + 1):
                out.add((x, z))
    return out


def _cells(f):
    if f["kind"] == "way" and f.get("points") and len(f["points"]) > 3:
        return scan_fill([_ring(f["points"])])
    if f["kind"] == "relation" and f.get("rings"):
        return scan_fill([_ring(r) for r in join_rings(f["rings"])])
    return set()


def join_rings(pieces):
    """A relation's member ways joined end to end into closed rings (open leftovers dropped)."""
    key = lambda p: (round(p[0], 7), round(p[1], 7))
    todo = [list(map(tuple, r)) for r in pieces if len(r) >= 2]
    rings = []
    while todo:
        cur = todo.pop()
        changed = True
        while key(cur[0]) != key(cur[-1]) and changed:
            changed = False
            for i, r in enumerate(todo):
                if key(r[0]) == key(cur[-1]):
                    cur += r[1:]
                elif key(r[-1]) == key(cur[-1]):
                    cur += r[::-1][1:]
                elif key(r[-1]) == key(cur[0]):
                    cur = r[:-1] + cur
                elif key(r[0]) == key(cur[0]):
                    cur = r[::-1][:-1] + cur
                else:
                    continue
                todo.pop(i)
                changed = True
                break
        if key(cur[0]) == key(cur[-1]) and len(cur) > 3:
            rings.append(cur[:-1])
    return rings


_ALL = []
FOOT = {}  # (x, z) -> building id, every footprint (overhangs and verandahs never go over another)
FIRST = ("pit", "biosphere", "casino", "casino_annex", "canada", "jamaica", "tunisia", "korea", "rotonde",
         "levis", "champlain", "lighthouse", "pirelli", "finish", "boathall", "aquatic", "metro", "stage",
         "feststand", "pavilion", "stand")


def _split_casino(cells):
    """The casino way holds three things: the French pavilion (the big mass), a footbridge
    over the canal, and the Québec pavilion (the square block south of the canal). An opening
    of 3 cuts the footbridge off; the two big pieces are the pavilions."""
    def erode(cs, n):
        for _ in range(n):
            cs = {c for c in cs if all((c[0] + dx, c[1] + dz) in cs for dx in (-1, 0, 1) for dz in (-1, 0, 1))}
        return cs

    def dil(cs, n, within):
        for _ in range(n):
            cs = {(x + dx, z + dz) for x, z in cs for dx in (-1, 0, 1) for dz in (-1, 0, 1)} & within
        return cs
    core = dil(erode(set(cells), 5), 5, set(cells))
    comps = []
    left = set(core)
    while left:
        c = left.pop()
        comp, todo = {c}, [c]
        while todo:
            x, z = todo.pop()
            for q in ((x + 1, z), (x - 1, z), (x, z + 1), (x, z - 1)):
                if q in left:
                    left.discard(q)
                    comp.add(q)
                    todo.append(q)
        comps.append(comp)
    comps.sort(key=len, reverse=True)
    france = comps[0]
    quebec = comps[1] if len(comps) > 1 else set()
    rest = set(cells) - france - quebec
    near = lambda c, cs: any((c[0] + dx, c[1] + dz) in cs for dx in range(-6, 7) for dz in range(-6, 7))
    link = set()
    for c in rest:
        if near(c, france) and not near(c, quebec):
            france.add(c)
        elif near(c, quebec) and not near(c, france):
            quebec.add(c)
        else:
            link.add(c)
    return france, quebec, link


def load():
    """Every building inside the area, classified, cut back from the track, landmarks
    first (a later footprint gives up what an earlier one holds), plus what the map
    leaves out (the team units behind the pit building and the race grandstands)."""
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
        if kind == "casino":
            france, quebec, link = _split_casino(cells)
            for fid, nm, cs, k in ((f["id"], "Casino: the French pavilion", france, "france"),
                                   (-7401, "Casino: the Québec pavilion", quebec, "quebec"),
                                   (-7402, "Casino: footbridge over the canal", link, "casino_link")):
                if cs:
                    b = _synthetic(fid, nm, cs, k, tags=dict(f["tags"]))
                    b.f = f if fid == f["id"] else b.f
                    out.append(b)
            taken |= cells
            continue
        xs = [c[0] for c in cells]
        zs = [c[1] for c in cells]
        _, dist = nearest(lap, sum(xs) / len(xs), sum(zs) / len(zs))
        out.append(Building(f, cells, kind, dist))
        taken |= cells
    from . import landmarks
    out += landmarks.unmapped(taken)
    for b in out:
        if b.kind == "casino_link":
            continue  # a footbridge: a roof over it may reach either pavilion's eaves
        for c in b.cells:
            FOOT.setdefault(c, b.id)
    _ALL.extend(out)
    return out


if __name__ == "__main__":
    from collections import Counter
    bs = load()
    print(len(bs), Counter(b.kind for b in bs))
    print("pit side", _pit_side())
    for b in bs:
        if b.kind not in ("house", "shed", "modern", "kiosk") or b.name:
            print(b.id, b.kind, b.name, len(b.cells), b.bbox, f"{b.dist:.0f}")
