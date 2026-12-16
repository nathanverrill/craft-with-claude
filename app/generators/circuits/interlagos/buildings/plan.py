"""Interlagos buildings: the plan as data (keralis). Run from app/.

Purpose and space budget (keralis-city-planning): the bowl of Interlagos inside a dense
São Paulo city. The big pieces: the pit building and paddock under its white membrane
bays on the high west side; the covered stands on the bank along the main straight
('M', its roof painted CITY OF SAO PAULO / ALWAYS AHEAD), and Setor A on the infield bank
looking down on the Senna S; the long ribbed hall in the infield; the kart track's garage
rows; then about 8,000 houses, small blocks and towers of the city, at their mapped heights.

Approach: the city is the map's own (a grid bent by the hills, Avenida Interlagos and
Avenida Senador Teotônio Vilela as the main routes); density and height rise toward the
avenues and the north, where the tallest block (56 m) stands. Focal point: the pit
building's white bays, the one long white line on the west bank, seen from every stand.

Kinds: house (render or brick, flat laje roof with a blue tank, or a low clay or fibre-cement
roof), favela (small, packed tight on steep ground: bare ceramic brick and grey laje),
predio (9.5-20 m: small blocks of flats over shops on the avenues), tower (20 m and up),
hall (sheds, supermarkets), circuit (unheighted circuit buildings), kart (garage rows),
church, station, tank, canopy (fuel station roofs), site, shed.

Heights are the map's (7,987 of 8,274 have one). Everything in metres goes through
geo.Frame and F["scale"].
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
SLUG = "interlagos"
F = json.load(open(APP / f"builds/{SLUG}/frame.json"))
FRAME = geo.Frame(F["lat0"], F["lon0"], F["scale"], F["x0"], F["z0"], F["y0"], F["base"])
SCALE = F["scale"]
OSM = json.load(open(APP / f"out/geo/{SLUG}.osm.json"))["features"]
LAP_IDS = json.load(open(APP / f"out/geo/{SLUG}.lap.json"))
BY_ID = {f["id"]: f for f in OSM}
BOX = F["world_box"]
TILE = F["tile"]
TX0, TZ0 = BOX[0], BOX[1]
NI = (BOX[2] - BOX[0]) // TILE + 1
NJ = (BOX[3] - BOX[1]) // TILE + 1
TOP_Y = 316  # a flat walkable roof at most here
START = (F["main_straight_start"][0], F["main_straight_start"][2])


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


# -- the ground as bdubs built it, read from the saved region files -----------------------

NOT_GROUND = ("air", "leaves", "_log", "_wood", "grass", "fern", "flower", "sapling", "bush", "vine", "snow",
              "litter", "dandelion", "poppy", "tulip", "orchid", "allium", "bluet", "daisy", "cornflower", "lily",
              "berry", "petals", "carpet", "torch", "lantern", "kelp", "seagrass", "mushroom", "dripleaf", "azalea",
              "rose", "peony", "lilac", "sunflower", "eyeblossom", "cactus", "cane", "bamboo", "lichen", "wheat",
              "carrots", "potatoes", "beetroots", "hay_block", "pumpkin", "melon", "roots", "cobweb", "pale_moss",
              "dry_grass", "bush", "wildflowers", "firefly", "water", "button", "pressure_plate", "rail", "sign",
              "banner", "candle", "fence", "wall", "chain", "lightning_rod")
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


def column_top(x, z, hi=260, lo=-20):
    """(top ground y, is water) of a column: the highest ground block, skipping plants."""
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


RACEWAYS = _lines(lambda t: t.get("highway") == "raceway")
LAP_CELLS = [c for i in LAP_IDS for c in geo.line(FRAME, BY_ID[i]["points"])]
PIT_LANES = (33779109, 542523199)
PIT_CELLS = [c for i in PIT_LANES[:1] for c in geo.line(FRAME, BY_ID[i]["points"])]  # the F1 pit lane; the kart
# pit lane (the second) is kept clear with the kart track's own band
ENTRY_CELLS = []
ROAD_KINDS = ("primary", "secondary", "tertiary", "unclassified", "residential", "service", "track",
              "living_street", "pedestrian", "tertiary_link", "secondary_link", "footway", "path")
ROADS = _lines(lambda t: t.get("highway") in ROAD_KINDS)
ROAD_CELLS = [c for _, cs in ROADS for c in cs[::2]]

LAP_HALF = blocks(8.0)     # the lap is 12 to 15 m wide; 8 m each side with its kerbs
CLEAR = blocks(5.0)        # nothing within 5 m of the lap
PIT_HALF = blocks(7.0)     # the pit lane and its wall
KART_HALF = blocks(4.0)     # the kart track and its pit lane, 6 to 8 m wide
OTHER_HALF = blocks(7.0)   # the short course and the other links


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
    """bdubs's planned track surfaces {col: (y, ...)} if a plan exists (reloaded when it changes)."""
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
            # bdubs's verges and slopes (GRASS, 8) may take buildings; the hard surfaces may not
            surf = {c: v for c, v in surf.items() if not (isinstance(v, tuple) and len(v) > 1 and v[1] == 8)}
        except Exception as e:  # not there yet, or a format we do not know
            print("no track plan:", e, flush=True)
        finally:
            if str(RAGE_PLAN.parent) in sys.path:
                sys.path.remove(str(RAGE_PLAN.parent))
            sys.modules.pop("plan", None)
        _RAGE[:] = [m, surf]
    return _RAGE[1]


_KEEP = [None, None]
TRACK_CLEAR = blocks(5.0)
PIT_HALF_TRACK = 8.5        # bdubs's pit lane half width    # nothing within 5 m of bdubs's track edge


def track_plan():
    """bdubs's track plan (reloaded when it changes), or None."""
    try:
        m = RAGE_PLAN.stat().st_mtime
    except OSError:
        return None
    if _TP[0] != m:
        p = None
        try:
            sys.path.insert(0, str(RAGE_PLAN.parent))
            import plan as _tp  # noqa: F401  (the pickle's class)
            p = pickle.loads(RAGE_PLAN.read_bytes())
        except Exception as e:
            print("no track plan:", e, flush=True)
        finally:
            if str(RAGE_PLAN.parent) in sys.path:
                sys.path.remove(str(RAGE_PLAN.parent))
            sys.modules.pop("plan", None)
            sys.modules.pop("line", None)
        _TP[:] = [m, p]
    return _TP[1]


_TP = [None, None]


def keepout():
    """Columns nothing of ours stands on: the map's lap plus 5 m, the pit lane, the other
    raceways; and, from bdubs's track plan (the lap moved onto the photographed asphalt),
    every hard surface (asphalt, kerbs, run-off, gravel, pit lane, posts) plus 5 m, and the
    moved lap and pit lane centre lines with their bands."""
    m = None
    try:
        m = RAGE_PLAN.stat().st_mtime
    except OSError:
        pass
    if _KEEP[0] is None or _KEEP[1] != m:
        k = _band(LAP_CELLS, LAP_HALF + CLEAR) | _band(PIT_CELLS, PIT_HALF)
        for f, cs in RACEWAYS:
            if f["id"] not in LAP_IDS and f["id"] != PIT_LANES[0] and "Formula E" not in f["tags"].get("note", "") \
                    and f["tags"].get("sport") != "motocross":
                k |= _band(cs, KART_HALF if f["tags"].get("sport") == "karting" else OTHER_HALF)
        tp = track_plan()
        if tp is not None:
            hard = {c for c, v in tp.surf.items() if not (isinstance(v, tuple) and len(v) > 1 and v[1] == 8)}
            edge = [c for c in hard if any((c[0] + dx, c[1] + dz) not in hard
                                           for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)))]
            lap = [(round(p[0]), round(p[1])) for _, p, _ in tp.lap_pts]
            pit = [(round(p[0]), round(p[1])) for _, p, _ in tp.pit_pts]
            # the pit lane's apron runs to the garage doors: its edge takes no 5 m margin
            apron = _band(_dense(pit, False), blocks(PIT_HALF_TRACK + 8.0))
            k |= hard | _band([c for c in edge if c not in apron], TRACK_CLEAR)
            k |= _band(_dense(lap, True), LAP_HALF + CLEAR) | _band(_dense(pit, False), PIT_HALF)
        _KEEP[:] = [k, m]
    return _KEEP[0]


def _dense(pts, closed):
    """Every column along a polyline of points."""
    out = []
    seq = pts + pts[:1] if closed else pts
    for (x1, z1), (x2, z2) in zip(seq, seq[1:]):
        n = max(abs(x2 - x1), abs(z2 - z1), 1)
        out += [(round(x1 + (x2 - x1) * t / n), round(z1 + (z2 - z1) * t / n)) for t in range(n)]
    return out


def _num(v, d=None):
    try:
        return float(str(v).split()[0].replace(",", "."))
    except (TypeError, ValueError):
        return d


def classify(f, n, dist):
    t = f["tags"]
    b = t.get("building") or t.get("building:part")
    if b == "grandstand" or t.get("leisure") == "bleachers":
        return "stand"
    if b == "roof":
        return "canopy"
    if b in HALLS:
        return "hall"
    if b == "construction":
        return "site"
    if b == "transportation":
        return "elevated"        # the metro stations stand over the road on piers
    if b in ("house", "residential", "outbuilding") or (b == "yes" and n < 400):
        return "mxhouse"
    if b in ("apartments", "dormitory", "hotel"):
        return "flats"
    if n < 30:
        return "shed"
    return "modern"


class Building:
    def __init__(self, f, cells, kind, dist):
        self.f, self.id, self.tags = f, f["id"], f["tags"]
        self.name = self.tags.get("name:en") or self.tags.get("name", "")
        self.cells = cells
        self.kind = kind
        self.dist = dist  # blocks to the nearest lap centre line cell
        self.height = _num(self.tags.get("height"))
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


def cells_of(i):
    return _cells(BY_ID[i])


def _synthetic(i, name, cells, kind, tags=None):
    f = {"id": i, "kind": "node", "tags": dict(tags or {}, name=name)}
    xs = [c[0] for c in cells]
    zs = [c[1] for c in cells]
    f["_centre"] = (sum(xs) / len(xs), sum(zs) / len(zs))
    _, dist = nearest(LAP_CELLS[::3], *f["_centre"])
    b = Building(f, set(cells), kind, dist)
    b.full = set(cells)
    return b


def dilate_cells(cells, r):
    return _band(list(cells), r)


def centroid(cells):
    xs = [c[0] for c in cells]
    zs = [c[1] for c in cells]
    return sum(xs) / len(xs), sum(zs) / len(zs)





# -- the Interlagos pieces --------------------------------------------------------------------

PAVILION = 33779114          # the pit building and paddock under its white membrane bays (photos)
STAND_M = 138420844          # 'M': the covered stand on the main straight's approach to the S, its roof
                             # painted CITY OF SAO PAULO / ALWAYS AHEAD (read in the aerial photo)
MAIN_STANDS = [138420848, 138550780]   # the covered stands along the main straight's west bank
M_TEXT = ("CITY OF SAO PAULO", "ALWAYS AHEAD")
# Setor A: the stand on the infield bank inside the Senna S, looking west and south over turns 1-2
# and the end of the straight. Not in the map: from the photos (a paved terrace above the S exit)
# and the place's own sector name; outline guessed and logged.
SETOR_A = [(-20582, 33700), (-20520, 33706), (-20470, 33742), (-20478, 33760), (-20530, 33738),
           (-20582, 33738)]
RIBBED_HALL = 138433083      # the long ribbed barrel-roofed hall in the infield (photos)
CONSTRUCTION = 1563340820    # a building site by the S (map: building=construction)
WATER_TANK = 138542326       # man_made=storage_tank, content water
KART = 1314540189            # the Kartodromo's outline (leisure=sports_centre)
KART_WAYS = [138424048, 138424049, 138424050, 138424051, 138424052, 138424053, 138424054, 138424056,
             138424057, 164060478, 164060479, 164060480, 542523197, 542523198, 542523199]
POSTS = {191727012, 191727013, 191577974, 191577975, 191577976, 190168361, 190168362, 190168363,
         190167517, 190165588, 190165589, 189535478}   # the numbered marshal posts: bdubs's corridor
T1 = (-20634, 33828)         # race control goes at the Senna S end of the pit building
STAND_SEATS = {}
HALLS = ("industrial", "warehouse", "hangar", "service", "retail", "commercial", "supermarket")
SKIP = set(POSTS)
NEAR_CIRCUIT = 140           # unheighted buildings this near the lap are circuit buildings

MAIN_ROADS = ("primary", "secondary", "tertiary", "primary_link", "secondary_link", "tertiary_link")
MAIN_ROAD_CELLS = [c for f, cs in ROADS if f["tags"].get("highway") in MAIN_ROADS for c in cs]
HALF_WIDTH = {"primary": 9.0, "primary_link": 6.0, "secondary": 7.0, "secondary_link": 5.0, "tertiary": 6.0,
              "tertiary_link": 5.0, "residential": 4.5, "living_street": 3.5, "unclassified": 4.5}


def kart_cells():
    out = set()
    for i in KART_WAYS:
        if i in BY_ID and BY_ID[i].get("points"):
            out |= set(geo.line(FRAME, BY_ID[i]["points"]))
    return out


# -- the terrain: slope and density pick the hillside blocks (favela-style) -------------------

TERRAIN = json.load(open(APP / f"out/geo/{SLUG}.terrain.json"))


def ground_m(x, z):
    lon = FRAME.lon0 + (x - FRAME.x0) * FRAME.scale / FRAME.east
    lat = FRAME.lat0 - (z - FRAME.z0) * FRAME.scale / geo.M_PER_DEG
    return geo.ground_at(TERRAIN, lat, lon)


def slope_at(x, z, r=8):
    r = blocks(r)
    gx = (ground_m(x + r, z) - ground_m(x - r, z)) / (2 * r * SCALE)
    gz = (ground_m(x, z + r) - ground_m(x, z - r)) / (2 * r * SCALE)
    return math.hypot(gx, gz)


FAVELA_MAX_M2 = 110          # small houses only
FAVELA_SLOPE = 0.10          # 1 in 10 or steeper ...
FAVELA_DENSE = 14            # ... with this many buildings within 30 m, or very dense on any ground
FAVELA_VERY_DENSE = 24


def classify(f, n, dist):
    t = f["tags"]
    b = t.get("building") or t.get("building:part")
    h = _num(t.get("height"))
    lv = _num(t.get("building:levels"))
    if h is None and lv:
        h = lv * 3.0
    if b == "grandstand":
        return "stand"
    if b == "roof":
        return "canopy"
    if b == "construction":
        return "site"
    if t.get("man_made") == "storage_tank":
        return "tank"
    if b in ("train_station", "transportation"):
        return "station"
    if b == "church" or t.get("amenity") == "place_of_worship":
        return "church"
    if h is not None:
        if h >= 20:
            return "tower"
        if h >= 9.5 and n >= 60:
            return "predio"
        if n >= 600 or (b in HALLS and n >= 250):
            return "hall"
        if n < 12:
            return "shed"
        return "house"
    if dist < NEAR_CIRCUIT and 150 <= n < 2500:
        return "circuit"
    if b in HALLS or n >= 900:
        return "hall"
    if n < 12:
        return "shed"
    return "house"


_ALL = []


def load():
    """Every building inside the area, classified and cut back from the track: the landmarks
    first (the pit building and paddock, the stands, Setor A, the ribbed hall, the kart
    buildings), then the city, biggest first."""
    if _ALL:
        return _ALL
    keep = keepout()
    lap = LAP_CELLS[::3]
    special, taken = [], set()
    pit = _synthetic(PAVILION, "Pit building and paddock", cells_of(PAVILION) - keep, "pit")
    special.append(pit)
    s = _synthetic(STAND_M, "Grandstand M", cells_of(STAND_M) - keep, "stand_m")
    special.append(s)
    for sid in MAIN_STANDS:
        special.append(_synthetic(sid, "Main straight stand", cells_of(sid) - keep, "mainstand"))
    ring = [(x + 0.5, z + 0.5) for x, z in SETOR_A]
    xs, zs = [p[0] for p in ring], [p[1] for p in ring]
    sa = {(x, z) for x in range(int(min(xs)), int(max(xs)) + 1) for z in range(int(min(zs)), int(max(zs)) + 1)
          if geo.inside(ring, x + 0.5, z + 0.5)}
    special.append(_synthetic(-2, "Setor A", sa - keep, "setor_a"))
    special.append(_synthetic(RIBBED_HALL, "Ribbed hall", cells_of(RIBBED_HALL) - keep, "ribbed"))
    for b in special:
        taken |= b.cells
    kart_area = cells_of(KART)
    kart_track = kart_cells()
    skip = SKIP | {b.id for b in special}
    feats = []
    for f in OSM:
        tg = f["tags"]
        if "building" not in tg:
            continue
        if tg.get("building") in ("no", "bridge") or f["id"] in skip:
            continue
        feats.append((f, _cells(f)))
    feats.sort(key=lambda fc: -len(fc[1]))
    cents = []
    out = []
    for f, full in feats:
        cells = {c for c in full if in_box(*c)} - keep - taken
        if len(cells) < 4:
            continue
        xs = [c[0] for c in cells]
        zs = [c[1] for c in cells]
        f["_centre"] = (sum(xs) / len(xs), sum(zs) / len(zs))
        _, dist = nearest(lap, *f["_centre"])
        bld = Building(f, cells, classify(f, len(cells), dist), dist)
        bld.full = full
        if f["id"] == CONSTRUCTION:
            bld.kind = "site"
        elif bld.kind in ("house", "circuit", "hall", "shed") and len(cells & kart_area) > len(cells) / 2:
            bld.kind = "kart"
            bld.kart = kart_track
        out.append(bld)
        cents.append(f["_centre"])
        taken |= cells
    # hillside blocks: small houses packed tight on steep ground
    grid = {}
    for k, (x, z) in enumerate(cents):
        grid.setdefault((int(x // 30), int(z // 30)), []).append(k)
    for k, b in enumerate(out):
        if b.kind != "house" or len(b.full) > FAVELA_MAX_M2 / (SCALE * SCALE):
            continue
        x, z = cents[k]
        gi, gj = int(x // 30), int(z // 30)
        near = sum(1 for di in (-1, 0, 1) for dj in (-1, 0, 1) for q in grid.get((gi + di, gj + dj), ())
                   if (cents[q][0] - x) ** 2 + (cents[q][1] - z) ** 2 <= 900)
        b.density = near
        if near >= FAVELA_VERY_DENSE or (near >= FAVELA_DENSE and slope_at(x, z) >= FAVELA_SLOPE):
            b.kind = "favela"
    _ALL.extend(special + out)
    _ALL.extend(street_lamps(taken, keep))
    return _ALL


LAMP_EVERY = 30.0            # metres between lamps along a street, sides alternating


def street_lamps(taken, keep):
    """keralis-streetscape: lamps along every street at a spacing, alternating sides, just off
    the carriageway (its half width plus a metre), never on a footprint, the keep-out, or
    another street; grouped per tile as one 'building' each."""
    near = dilate_cells(taken, 1)
    road_band = set()
    for f, cs in ROADS:
        hw = HALF_WIDTH.get(f["tags"].get("highway"))
        if hw:
            road_band |= _band(cs, blocks(hw), step=2)
    per_tile = {}
    for f, cs in ROADS:
        hw = HALF_WIDTH.get(f["tags"].get("highway"))
        if not hw or len(cs) < 3:
            continue
        step = max(3, round(blocks(LAMP_EVERY)))
        off = blocks(hw + 1.0)
        for k in range(step // 2, len(cs) - 1, step):
            (x1, z1), (x2, z2) = cs[max(0, k - 2)], cs[min(len(cs) - 1, k + 2)]
            dx, dz = x2 - x1, z2 - z1
            L = math.hypot(dx, dz) or 1
            side = 1 if (k // step) % 2 == 0 else -1
            x = round(cs[k][0] - dz / L * off * side)
            z = round(cs[k][1] + dx / L * off * side)
            c = (x, z)
            if not in_box(x, z) or c in near or c in keep or c in road_band:
                continue
            per_tile.setdefault(tile_of(x, z), set()).add(c)
    out = []
    for (i, j), cells in sorted(per_tile.items()):
        b = _synthetic(-1000 - i * 100 - j, f"Street lamps {i},{j}", cells, "lamps")
        out.append(b)
    return out


if __name__ == "__main__":
    from collections import Counter
    bs = load()
    print(len(bs), Counter(b.kind for b in bs))
    for b in bs:
        if b.kind not in ("shed", "house", "favela") and (b.name or len(b.cells) > 1500 or b.kind not in ("hall",)):
            print(b.id, b.kind, b.name, len(b.cells), b.bbox, f"{b.dist:.0f}", b.height)
