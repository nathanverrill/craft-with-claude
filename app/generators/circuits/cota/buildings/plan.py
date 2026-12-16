"""Circuit of the Americas buildings: the plan as data (zonex). Run from app/.

The look in one sentence: a pale Texas stadium of light concrete and dark steel, every
line drawn toward one red tower whose veil of red tubes falls like a tent onto the
amphitheatre stage.

  mass    white and light grey concrete (calcite, smooth stone, polished diorite as texture)
  edge    smooth quartz lines and slabs, one block proud; dark steel (polished blackstone)
          for masts, the stage and the tower's stair
  accent  red: the tower's veil and deck ring, the amphitheatre's seats; kept under a tenth

Focal point: the observation tower (OSM node 7911006730, 76.5 m), its veil sweeping down
to the stage canopy of the amphitheatre; the bowl of seats and the lawn are symmetric
about the line from the tower through the stage. The low stands, the paddock's motorhomes
and the grandstand masts give it scale.

Heights from OSM where given (the tower 76.5 m, small buildings); the main grandstand, pit
building, stands and stage are guesses logged in app/builds/f1_issues.md. Everything in
metres goes through geo.Frame and F["scale"].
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
SLUG = "cota"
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
PIT_LANE = 514836373
PIT_CELLS = geo.line(FRAME, BY_ID[PIT_LANE]["points"])
ENTRY_CELLS = []
ROAD_KINDS = ("primary", "secondary", "tertiary", "unclassified", "residential", "service", "track",
              "living_street", "pedestrian", "tertiary_link", "secondary_link", "footway", "path")
ROADS = _lines(lambda t: t.get("highway") in ROAD_KINDS)
ROAD_CELLS = [c for _, cs in ROADS for c in cs[::2]]

LAP_HALF = blocks(8.0)     # the lap is 15 m wide, 16 on the straight
CLEAR = blocks(5.0)        # nothing within 5 m of the lap
PIT_HALF = blocks(7.0)     # the pit lane and its wall
KART_HALF = blocks(5.0)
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
    raceways' surfaces, and rage's planned surfaces."""
    if _KEEP[0] is None:
        k = _band(LAP_CELLS, LAP_HALF + CLEAR) | _band(PIT_CELLS, PIT_HALF)
        for f, cs in RACEWAYS:
            if f["id"] not in LAP_IDS and f["id"] != PIT_LANE:
                k |= _band(cs, KART_HALF if f["tags"].get("sport") == "karting" else OTHER_HALF)
        _KEEP[0] = k
    return _KEEP[0] | set(rage_surface())


# -- what each map piece is ----------------------------------------------------------------

TOWER_NODE = 7911006730
TOWER = 847781224            # its footprint, height 76.5
TOWER_H = 76.5
STAGE = 847781223            # Germania Insurance Amphitheater: the crescent of the stage canopy
AMPH_SEATS = [460658893, 460658894, 460658895, 460658896]  # the fixed seats round the stage
MAIN_STAND = [460658889, 460658888, 376713393]  # the front stand, its bleachers, the block behind
PIT = 376713391              # Pit Garages
T1_STAND = 460658890         # on the hill at turn 1
T15_STAND = 460658892        # Turn 15 Grandstands
T1_APEX = (-33909, 9548)
# race control and the Circuit Club's terrace at the turn 1 end of the pit building
T1 = (-34104, 9360)
NAMED_STANDS = {460658889: "Main Grandstand", T15_STAND: "Turn 15 Grandstands", T1_STAND: "Turn 1 Grandstand"}
STAND_SEATS = {i: "polished_andesite_stairs" for i in NAMED_STANDS}
HALLS = ("industrial", "warehouse", "hangar", "service")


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
    if b == "static_caravan":
        return "motorhome"
    if b == "roof":
        return "canopy"
    if b in HALLS:
        return "hall"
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


PADDOCK = 847737828          # The Paddock (a parking area): the teams' units stand in it
TEAMS = 11                   # 2026: eleven teams, one hospitality unit each
UNIT_L, UNIT_W = 18.0, 9.0   # working size of a team's unit (m)


def paddock_units(pit, avoid):
    """Eleven team units in a row behind the pit building, square to it, in the Paddock;
    a unit is dropped where it would stand on a road, a building or the track."""
    pad = cells_of(PADDOCK)
    roads = _band(ROAD_CELLS, 1.5)
    ax, az = pit.axis
    nx, nz = -az, ax
    (px, pz), _ = nearest(PIT_CELLS, *pit.centre)
    if nx * (px - pit.centre[0]) + nz * (pz - pit.centre[1]) > 0:
        nx, nz = -nx, -nz          # away from the pit lane
    us = [pit.uv(*c)[0] for c in pit.cells]
    vs = [pit.uv(*c)[1] for c in pit.cells]
    off = (max(vs) - min(vs)) / 2 + blocks(22.0)
    span = blocks(UNIT_L + 6.0)
    out = []
    for k in range(TEAMS):
        u = (k - (TEAMS - 1) / 2) * span
        cx = pit.centre[0] + ax * u + nx * off
        cz = pit.centre[1] + az * u + nz * off
        cells = set()
        R = int(blocks(UNIT_L)) + 2
        for x in range(int(cx) - R, int(cx) + R + 1):
            for z in range(int(cz) - R, int(cz) + R + 1):
                a = (x - cx) * ax + (z - cz) * az
                c = (x - cx) * nx + (z - cz) * nz
                if abs(a) <= blocks(UNIT_L) / 2 and abs(c) <= blocks(UNIT_W) / 2:
                    cells.add((x, z))
        if not cells or len(cells & pad) < 0.9 * len(cells) or cells & (avoid | roads):
            continue
        m = _synthetic(-(1000 + k), f"Team unit {k + 1}", cells, "motorhome")
        m.team = k
        m.axis = (ax, az)
        out.append(m)
    return out


_ALL = []


def load():
    """Every building inside the area, classified and cut back from the track. The tower
    (with its veil, which reaches over the stage), the amphitheatre (stage, seats, lawn),
    the main grandstand and the named stands are put together first; the rest are whole
    buildings, biggest first."""
    if _ALL:
        return _ALL
    keep = keepout()
    lap = LAP_CELLS[::3]
    special, taken = [], set()
    stage = cells_of(STAGE) - keep
    tower_fp = cells_of(TOWER)
    seats = {i: cells_of(i) - keep for i in AMPH_SEATS}
    # the tower: footprint, and the whole fan of its veil out to the stage front (bbox only;
    # the veil's cells are worked out in gen)
    tc = centroid(tower_fp)
    sc = centroid(stage)
    fan = set(tower_fp) | set(stage)
    t = _synthetic(TOWER, "Observation Tower", fan, "tower", {"height": str(TOWER_H)})
    t.foot = set(tower_fp)
    t.stage = stage
    t.tc, t.sc = tc, sc
    special.append(t)
    # the amphitheatre: the fixed seats round the stage, and the lawn beyond (drawn in gen)
    allseats = set().union(*seats.values())
    a = _synthetic(STAGE, "Germania Insurance Amphitheater", allseats, "amph")
    a.seats = seats
    a.stage = stage
    a.tc, a.sc = tc, sc
    rs = max(math.hypot(x - sc[0], z - sc[1]) for x, z in allseats) + blocks(42.0)  # the lawn's rim
    a.bbox = (min(a.bbox[0], int(sc[0] - rs)), min(a.bbox[1], int(sc[1] - rs)),
              max(a.bbox[2], int(sc[0] + rs)), max(a.bbox[3], int(sc[1] + rs)))
    special.append(a)
    # the main grandstand: the front stand, its bleachers and the block behind as one
    ms = set().union(*(cells_of(i) for i in MAIN_STAND)) - keep
    m = _synthetic(MAIN_STAND[0], "Main Grandstand", ms, "mainstand")
    special.append(m)
    # the named stands and the pit building
    for sid, kind in ((T15_STAND, "t15"), (T1_STAND, "t1stand"), (PIT, "pit")):
        cs = cells_of(sid) - keep
        s = _synthetic(sid, BY_ID[sid]["tags"].get("name", NAMED_STANDS.get(sid, "")), cs, kind)
        special.append(s)
    for b in special:
        taken |= b.foot if b.kind == "tower" else b.cells
    taken |= stage
    special.extend(paddock_units(special[-1], taken | keep))
    for b in special:
        if b.kind == "motorhome":
            taken |= b.cells
    skip = {TOWER, STAGE, PIT, T15_STAND, T1_STAND, *AMPH_SEATS, *MAIN_STAND}
    feats = []
    for f in OSM:
        tg = f["tags"]
        if "building" not in tg and tg.get("leisure") != "bleachers":
            continue
        if tg.get("building") == "no" or f["id"] in skip:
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
    _ALL.extend(special + out)
    return _ALL


if __name__ == "__main__":
    from collections import Counter
    bs = load()
    print(len(bs), Counter(b.kind for b in bs))
    for b in bs:
        if b.kind not in ("shed",) and (b.name or len(b.cells) > 1500 or b.kind not in ("modern",)):
            print(b.id, b.kind, b.name, len(b.cells), b.bbox, f"{b.dist:.0f}", b.height)
