"""Lusail buildings: the plan as data (rizzial). Run from app/.

Purpose: the built world of a night race in the desert north of Doha. Everything is
packed along the main straight: the main grandstand on the outside under its long
swooping white roof, reached by six spiral ramp drums from the car parks; the pit
building on the inside (garages, hospitality, media, race control), dark-roofed with
planted roof gardens and a wing bridging east over the paddock street; the paddock's
white L-shaped team buildings round green courts; then open steel bleachers at the
corners, the lattice dome at turn 1, service sheds, car-park shades, and the edge of
Lusail Sports Arena in the south-east corner.

None of the 260 map buildings has a height or a name: every size below is from the
aerial photos (0.54 m a pixel) and the map outlines, and every height is a guess
recorded in app/builds/f1_issues.md.

Footprints (metres along the pit building's axis u, across it v, from the photos):
  pit building 152483597   410 x 28; garages 6, hospitality 5, media 5, roof 17;
                           the bridge wing 20 x 55 east at u -15..8, over the street
  main grandstand 152483596 418 x 20 across the track, rows to 13, roof to ~22
  north bleachers 1567982803 open steel rows (dark seats in the photos)
  ramp drums               six, ~20 m across (OSM spiral footways, bridge=yes)

Floodlight masts are rage's; they are left out here.
Everything in metres goes through geo.Frame and F["scale"].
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
SLUG = "lusail"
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
T1 = (22650, 19260)  # turn 1 (README): race control goes at this end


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
PIT_LANE = 196193732
PIT_ENTRY = 1037707300  # the F1 pit entry, modified for Formula 1
PIT_CELLS = geo.line(FRAME, BY_ID[PIT_LANE]["points"])
ENTRY_CELLS = geo.line(FRAME, BY_ID[PIT_ENTRY]["points"])
ROAD_KINDS = ("primary", "secondary", "tertiary", "unclassified", "residential", "service", "track",
              "living_street", "pedestrian", "tertiary_link", "secondary_link")
ROADS = _lines(lambda t: t.get("highway") in ROAD_KINDS)
ROAD_CELLS = [c for _, cs in ROADS for c in cs[::2]]

LAP_HALF = blocks(9.0)     # rage: the straight is 18 m wide, the rest 15
CLEAR = blocks(5.0)        # nothing within 5 m of the lap
PIT_HALF = blocks(7.0)     # the pit lane's fast and working lanes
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


# -- classification -----------------------------------------------------------------------

PIT = 152483597          # the pit building (photos: dark roof, green roof gardens, white edge)
MAIN_STAND = 152483596   # the main grandstand (photos: long white ribbed roof over the seats)
ARENA = 322578389        # Lusail Sports Arena (15,300 seats); only its west edge is in the box
DOME = 1316236404        # the lattice dome inside turn 1 (photos: a white diagrid over glass)
MEDIA = 1316027525       # the big pale block south of the paddock (photos: plant rows on the roof)
GREEN_ROOF = {1316027524}  # its neighbour with a planted roof (photos)
LONG_SHED = 1316027508   # the long white shed with roof fins east of the paddock (photos)
FLAT_HALLS = {1568466960, 1568466961}  # the two big flat-roofed blocks at the pit building's north end
GLASS_HOUSE = 1316253593   # the glazed block by the north roundabout (photos)
PADDOCK = [1316027518, 1316027517, 1316027520, 1316027519]  # the L-shaped team buildings, north to south
OPEN_SEATS = "polished_blackstone_stairs"  # the bleachers' dark seats (photos)
STAND_SEATS = {MAIN_STAND: "smooth_quartz_stairs"}
HALLS = ("industrial", "warehouse", "hangar")


def classify(f, n, dist):
    t = f["tags"]
    b = t.get("building")
    i = f["id"]
    if i == PIT:
        return "pit"
    if i == MAIN_STAND:
        return "mainstand"
    if i == ARENA:
        return "arena"
    if i == DOME:
        return "dome"
    if i in PADDOCK:
        return "team"
    if b == "grandstand" or t.get("leisure") == "bleachers":
        return "stand"
    if b == "carport":
        return "shade"
    if b == "roof":
        return "canopy"
    if b in HALLS or i == LONG_SHED:
        return "hall"
    if n < 30:
        return "shed"
    if n > 2500:
        return "hall"
    return "modern"  # service blocks, offices, kiosks, toilets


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
    """Every building and stand inside the area, classified, cut back from the track,
    plus what the map leaves out (team units, gates, masts)."""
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
        full = _cells(f)
        cells = {c for c in full if in_box(*c)}
        cells -= keep
        if len(cells) < 4:
            continue
        xs = [c[0] for c in cells]
        zs = [c[1] for c in cells]
        f["_centre"] = (sum(xs) / len(xs), sum(zs) / len(zs))
        _, dist = nearest(lap, *f["_centre"])
        bld = Building(f, cells, classify(f, len(cells), dist), dist)
        bld.full = full
        out.append(bld)
    taken = set().union(*(b.cells for b in out))
    out += paddock(out, taken)
    out += points(taken)
    out += extras(taken)
    _ALL.extend(out)
    return out


# -- the paddock: two 2026 teams to each team building (guessed order) -----------------------

# (name, wall, piers, glass accent): the accent band and glass carry the team colour.
TEAMS = [("McLaren", "orange_concrete", "gray_concrete", "orange_stained_glass"),
         ("Mercedes", "light_gray_concrete", "black_concrete", "cyan_stained_glass"),
         ("Red Bull", "blue_terracotta", "red_concrete", "yellow_stained_glass"),
         ("Ferrari", "red_concrete", "white_concrete", "yellow_stained_glass"),
         ("Williams", "blue_concrete", "white_concrete", "light_blue_stained_glass"),
         ("Racing Bulls", "white_concrete", "blue_concrete", "blue_stained_glass"),
         ("Aston Martin", "green_concrete", "lime_concrete", "lime_stained_glass"),
         ("Haas", "white_concrete", "black_concrete", "red_stained_glass"),
         ("Audi", "gray_concrete", "red_concrete", "red_stained_glass"),
         ("Alpine", "light_blue_concrete", "pink_concrete", "pink_stained_glass"),
         ("Cadillac", "black_concrete", "white_concrete", "light_gray_stained_glass")]


def paddock(buildings, taken):
    """No synthetic units: the map has four team buildings. Eleven teams in 2026, so
    three to a building (the last has two), in the 2025 championship order from the
    north (guessed: the real allocation is not on the map)."""
    k = 0
    for n, i in zip((3, 3, 3, 2), PADDOCK):
        b = next((b for b in buildings if b.id == i), None)
        if b is None:
            continue
        b.teams = tuple(TEAMS[(k + q) % len(TEAMS)] for q in range(n))
        k += n
    return []


GATE_NAMES = {}


def points(taken):
    """Gates, floodlight masts and phone towers mapped as nodes, as small footprints."""
    out = []
    keep = keepout()
    for f in OSM:
        if f["kind"] != "node" or not f.get("points"):
            continue
        t = f["tags"]
        x, z = FRAME.block(*f["points"][0])
        if not in_box(x, z) or (x, z) in keep:
            continue
        kind = None
        if t.get("barrier") == "gate" and (t.get("name") or t.get("entrance")):
            kind = "gate"
        elif t.get("man_made") == "mast" and t.get("tower:type") == "communication":
            kind = "phonemast"  # lighting masts are rage's floodlights
        if not kind:
            continue
        r = 1 if kind == "tower" else 0
        cells = {(x + dx, z + dz) for dx in range(-r, r + 1) for dz in range(-r, r + 1)}
        if cells & taken:
            continue
        b = _synthetic(f["id"], t.get("name", ""), cells, kind, t)
        b.node = (x, z)
        b.main = t.get("entrance") == "main"
        if kind == "gate":
            (rx, rz), d = nearest(ROAD_CELLS, x, z)
            if d > 6:
                continue
            # the road's direction at the gate, from its cells within 8
            near = [c for c in ROAD_CELLS if abs(c[0] - rx) <= 8 and abs(c[1] - rz) <= 8]
            n = len(near)
            mx, mz = sum(c[0] for c in near) / n, sum(c[1] for c in near) / n
            sxx = sum((c[0] - mx) ** 2 for c in near)
            szz = sum((c[1] - mz) ** 2 for c in near)
            sxz = sum((c[0] - mx) * (c[1] - mz) for c in near)
            ang = 0.5 * math.atan2(2 * sxz, sxx - szz)
            b.road = (math.cos(ang), math.sin(ang))
            b.node = (rx, rz)
        out.append(b)
    return out


def _synthetic(i, name, cells, kind, tags=None):
    f = {"id": i, "kind": "node", "tags": dict(tags or {}, name=name)}
    xs = [c[0] for c in cells]
    zs = [c[1] for c in cells]
    f["_centre"] = (sum(xs) / len(xs), sum(zs) / len(zs))
    _, dist = nearest(LAP_CELLS[::3], *f["_centre"])
    b = Building(f, set(cells), kind, dist)
    b.full = set(cells)
    return b


# -- what the map leaves out ------------------------------------------------------------------

# The main grandstand's spiral ramps: each a ring of footway with a bridge=yes, incline=up
# arc onto the stand's concourse (OSM); the drums round them are in the photos, ~20 m across.
RAMPS = [(1316236378, 0), (1316236376, 1316236375), (1316236374, 0), (1316236372, 0),
         (1316236368, 1316236367), (1316236369, 1316236370)]
RAMP_R = 10.0          # metres, the drum's outer radius (photos: 36-40 px across)
ROTUNDA = (22655, 19111)  # the white ring with a dark oculus beside the dome (photos; not mapped)
ROTUNDA_R = (16.0, 5.0)   # outer and oculus radii, metres (photos)


def _circle(pts):
    """Least-squares circle (cx, cz, r) through points."""
    n = len(pts)
    mx = sum(p[0] for p in pts) / n
    mz = sum(p[1] for p in pts) / n
    suu = sum((p[0] - mx) ** 2 for p in pts)
    svv = sum((p[1] - mz) ** 2 for p in pts)
    suv = sum((p[0] - mx) * (p[1] - mz) for p in pts)
    suuu = sum((p[0] - mx) ** 3 for p in pts)
    svvv = sum((p[1] - mz) ** 3 for p in pts)
    suvv = sum((p[0] - mx) * (p[1] - mz) ** 2 for p in pts)
    svuu = sum((p[1] - mz) * (p[0] - mx) ** 2 for p in pts)
    a, b_, c = suu, suv, svv
    r1, r2 = 0.5 * (suuu + suvv), 0.5 * (svvv + svuu)
    det = a * c - b_ * b_ or 1e-9
    uc = (r1 * c - b_ * r2) / det
    vc = (a * r2 - b_ * r1) / det
    r = math.sqrt(uc * uc + vc * vc + (suu + svv) / n)
    return mx + uc, mz + vc, r


def _disc(cx, cz, r):
    ri = math.ceil(r)
    return {(round(cx) + dx, round(cz) + dz) for dx in range(-ri, ri + 1) for dz in range(-ri, ri + 1)
            if (round(cx) + dx - cx) ** 2 + (round(cz) + dz - cz) ** 2 <= r * r}


def extras(taken):
    out = []
    keep = keepout()
    for k, (wid, wid2) in enumerate(RAMPS):
        pts = [FRAME.block(*p) for p in BY_ID[wid]["points"]]
        if wid2:
            pts += [FRAME.block(*p) for p in BY_ID[wid2]["points"]]
        cx, cz, r = _circle(pts)
        cells = {c for c in _disc(cx, cz, blocks(RAMP_R)) if c not in keep and c not in taken and in_box(*c)}
        b = _synthetic(-100 - k, f"ramp {k + 1}", cells, "ramp")
        b.circle = (cx, cz)
        out.append(b)
    cx, cz = ROTUNDA
    cells = {c for c in _disc(cx, cz, blocks(ROTUNDA_R[0])) if c not in keep and c not in taken}
    b = _synthetic(-200, "rotunda", cells, "rotunda")
    b.circle = (cx, cz)
    out.append(b)
    return out


if __name__ == "__main__":
    from collections import Counter
    bs = load()
    print(len(bs), Counter(b.kind for b in bs))
    for b in bs:
        if b.kind not in ("house", "shed") or b.name:
            print(b.id, b.kind, b.name, len(b.cells), b.bbox, f"{b.dist:.0f}", f"aspect {b.aspect:.1f}")
