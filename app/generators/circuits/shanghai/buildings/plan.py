"""Shanghai buildings: the plan as data (zonex). Run from app/.

The look in one sentence: a white lotus temple for racing - long pale masses with
crisp smooth-quartz edges and lit glass, two great curved white wings lifted over the
straight on a glass drum and a red drum, red the only accent.

  mass    white concrete and calcite (diorite and smooth stone as texture)
  edge    smooth quartz lines and slabs, one block proud
  accent  red (the two red drums, a red line under each wing), kept under a tenth

Focal point: the two wing bridges over the start-finish straight, mirror images about the
main grandstand's middle, the grandstand roof hung between them. Everything else is low
and pale round them; the paddock's small glass pavilions on the lake and the hill stands
give them scale.

Heights from OSM where given (stand A 35 m, its seat block 24.5 m, wings 24.5-35 m,
drums 29.75 m, pit building 12 m with 16 m glass boxes, H and K stands 13 m under 19 and
23.5 m sails on 29 and 33 m masts, team pavilions 5.5 m); every other height is a guess
logged in app/builds/f1_issues.md. Everything in metres goes through geo.Frame and F["scale"].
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
SLUG = "shanghai"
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
T1 = (40420, 9680)  # the turn 1 (west) end of the pit building: race control goes at this end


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


# -- the ground as zonex built it, read from the saved region files -----------------------

NOT_GROUND = ("air", "leaves", "_log", "_wood", "grass", "fern", "flower", "sapling", "bush", "vine", "snow",
              "litter", "dandelion", "poppy", "tulip", "orchid", "allium", "bluet", "daisy", "cornflower", "lily",
              "berry", "petals", "carpet", "torch", "lantern", "kelp", "seagrass", "mushroom", "dripleaf", "azalea",
              "rose", "peony", "lilac", "sunflower", "eyeblossom", "cactus", "cane", "bamboo", "lichen", "wheat",
              "carrots", "potatoes", "beetroots", "hay_block", "pumpkin", "melon", "roots", "cobweb", "pale_moss",
              "dry_grass", "bush", "wildflowers", "firefly", "water", "button", "pressure_plate", "rail", "sign",
              "banner", "candle")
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
PIT_LANE = 107371138
PIT_ENTRY = 107371147  # the entry spur off turn 16
PIT_CELLS = geo.line(FRAME, BY_ID[PIT_LANE]["points"])
ENTRY_CELLS = geo.line(FRAME, BY_ID[PIT_ENTRY]["points"])
ROAD_KINDS = ("primary", "secondary", "tertiary", "unclassified", "residential", "service", "track",
              "living_street", "pedestrian", "tertiary_link", "secondary_link")
ROADS = _lines(lambda t: t.get("highway") in ROAD_KINDS)
ROAD_CELLS = [c for _, cs in ROADS for c in cs[::2]]

LAP_HALF = blocks(8.0)     # rage: the straight is 16 m wide, the rest 15
CLEAR = blocks(5.0)        # nothing within 5 m of the lap
PIT_HALF = blocks(7.0)     # the pit lane (12 m) and its wall
KART_HALF = blocks(5.0)
OTHER_HALF = blocks(7.0)   # the other layouts' links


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
    """Columns nothing of ours stands on: the lap plus 5 m, the pit lane, the kart and
    other raceways' surfaces, and rage's planned surfaces."""
    if _KEEP[0] is None:
        k = _band(LAP_CELLS, LAP_HALF + CLEAR) | _band(PIT_CELLS, PIT_HALF) | _band(ENTRY_CELLS, PIT_HALF)
        for f, cs in RACEWAYS:
            if f["id"] not in LAP_IDS and f["id"] not in (PIT_LANE, PIT_ENTRY):
                k |= _band(cs, KART_HALF if f["tags"].get("sport") == "karting" else OTHER_HALF)
        _KEEP[0] = k
    return _KEEP[0] | set(rage_surface())


# -- what each map piece is ----------------------------------------------------------------

# the main grandstand, section A (OSM 107371135): its parts
STAND_A = 107371135
STAND_BODY = 1372574254      # the seat block, 24.5 m at the back, a skillion falling to the track
STAND_ROOF = 1371942058      # the roof, 29.75 m at the back to 35 m at the front, hung between the wings
# the two wings over the straight: (roof part 24.5-35 m, glass drum on the pit side, red drum at the stand)
WINGS = {"east": (1371942059, 1371943623, 1372574253, 1275055573),
         "west": (1371942060, 1371943624, 1372574252, 1275055572)}
PIT = 156328694              # the pit building: garages, 2 levels, 12 m (part 1371944279)
PIT_BODY = 1371944279
PIT_GLASS = [1371944280, 1371944281, 1371944282, 1371944283, 1371944284, 1371944285]  # 16 m glass boxes
# the H and K stands by the turn 14 hairpin: seats, white sails, masts with cones, stair blocks
HK = {1372223261: ("H", 156346102), 1372223262: ("K", 156346098)}
STATION = 21496622           # Shanghai Circuit Station (metro line 11)
NAMED_STANDS = {107371135: "Section A", 156341844: "Section B1", 156341848: "Section B2",
                156341851: "Section B3", 1372223261: "Section H", 1372223262: "Section K"}
STAND_SEATS = {i: "smooth_quartz_stairs" for i in NAMED_STANDS}
FOOTBRIDGES = [156346106, 156346107, 156346113, 156346114, 156346116, 156346126, 156346129]
HALLS = ("industrial", "warehouse", "hangar", "service")


def _num(v, d=None):
    try:
        return float(str(v).split()[0].replace(",", "."))
    except (TypeError, ValueError):
        return d


def classify(f, n, dist):
    t = f["tags"]
    b = t.get("building") or t.get("building:part")
    if f["id"] == STATION:
        return "station"
    if b == "grandstand" or t.get("leisure") == "bleachers":
        return "stand"
    if b == "roof":
        return "canopy"
    if b in HALLS:
        return "hall"
    if 0 < _num(t.get("height"), 0) <= 6 and n < 900 and t.get("building:levels") == "1":
        return "pavilion"   # the paddock's team buildings on the lake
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


def _parts_inside(outline, test):
    """building:part ids whose footprint lies mostly inside `outline` and pass test(tags)."""
    out = []
    for f in OSM:
        t = f["tags"]
        if "building:part" not in t or not test(t):
            continue
        cs = _cells(f)
        if cs and len(cs & outline) > 0.5 * len(cs):
            out.append(f["id"])
    return out


_ALL = []


def load():
    """Every building inside the area, classified and cut back from the track. The wings,
    stand A, the pit building and the H and K stands are put together from their parts;
    every other building:part is left to the building it belongs to."""
    if _ALL:
        return _ALL
    keep = keepout()
    lap = LAP_CELLS[::3]
    special, taken = [], set()
    # the wings: the whole span (they pass over the keep-out high up), drums cut back from it
    for side, (roof, glass, red, deck) in WINGS.items():
        span = cells_of(roof)
        gl = cells_of(glass) - keep
        rd = cells_of(red) - keep
        w = _synthetic(roof, f"{side} wing", span | gl | rd, "wing", {"height": "35"})
        w.span, w.glass, w.red, w.side = span, gl, rd, side
        w.deck = cells_of(deck)
        special.append(w)
    # stand A: the seat block (cut from the keep-out) under the roof hung between the wings
    body = cells_of(STAND_BODY) - keep
    a = _synthetic(STAND_A, "Section A", body, "mainstand", {"height": "35"})
    a.roof = cells_of(STAND_ROOF)  # high over everything: not cut back
    a.cells |= a.roof
    special.append(a)
    # the pit building and its glass boxes
    pit = _synthetic(PIT, "Pit building", cells_of(PIT_BODY) - keep, "pit", {"height": "12"})
    pit.glass = [cells_of(i) & pit.cells for i in PIT_GLASS]
    special.append(pit)
    # the H and K stands
    for sid, (letter, seats) in HK.items():
        outline = cells_of(sid)
        s = _synthetic(sid, f"Section {letter}", (outline | cells_of(seats)) - keep, "hkstand", {"height": "13"})
        s.seats = cells_of(seats) - keep
        s.letter = letter
        s.sails = [(cells_of(i), _num(BY_ID[i]["tags"].get("height"), 19))
                   for i in _parts_inside(outline, lambda t: t.get("building:part") == "roof")]
        s.masts = [(cells_of(i), _num(BY_ID[i]["tags"].get("height"), 29))
                   for i in _parts_inside(outline | dilate_cells(outline, 3), lambda t: t.get("roof:shape") == "cone")]
        s.blocks8 = [cells_of(i) for i in _parts_inside(dilate_cells(outline, 3),
                                                       lambda t: str(t.get("ref", "")).startswith(letter))]
        special.append(s)
    for b in special:
        if b.kind != "wing":
            taken |= b.cells
        else:
            taken |= b.glass | b.red
    # the rest: whole buildings only (parts belong to them), biggest first
    feats = []
    for f in OSM:
        t = f["tags"]
        if "building" not in t and t.get("leisure") != "bleachers":
            continue
        if t.get("building") == "no" or f["id"] in (STAND_A, PIT) or f["id"] in HK:
            continue
        feats.append((f, _cells(f)))
    feats.sort(key=lambda fc: -len(fc[1]))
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
        out.append(bld)
        taken |= cells
    # the paddock footbridges (bridge=yes footways): 3 m decks between the pavilions
    for i in FOOTBRIDGES:
        f = BY_ID.get(i)
        if not f or not f.get("points"):
            continue
        line = geo.line(FRAME, f["points"])
        cells = _band(line, blocks(1.5)) - keep
        if len(cells) < 4:
            continue
        fb = _synthetic(i, "footbridge", cells, "footbridge")
        fb.line = line
        out.append(fb)
    _ALL.extend(special + out)
    return _ALL


def dilate_cells(cells, r):
    return _band(list(cells), r)


if __name__ == "__main__":
    from collections import Counter
    bs = load()
    print(len(bs), Counter(b.kind for b in bs))
    for b in bs:
        if b.kind not in ("shed",) and (b.name or len(b.cells) > 1500 or b.kind != "modern"):
            extra = ""
            if b.kind == "hkstand":
                extra = f" sails {len(b.sails)} masts {len(b.masts)} blocks {len(b.blocks8)}"
            print(b.id, b.kind, b.name, len(b.cells), b.bbox, f"{b.dist:.0f}", b.height, extra)
