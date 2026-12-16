"""Hungaroring buildings: the plan as data (keralis). Run from app/.

Purpose: the built world of a race weekend in a valley. The crowd, the pits and
the cars are packed along the main straight; the buildings thin out from there
to the stands on the banks, the kart centre and the training ground inside the
lap, and the farms and industrial edge of Mogyoród at the corners.

Space budget (placed before anything small):
  - the pit building (OSM 123905481, ~300 x 14 m; the README's "paddock building"):
    garages onto the pit lane, Paddock Club above, media and race control, the podium;
  - the paddock street behind it: one hospitality unit per 2026 team (guessed: the
    map has only the car park, 231305725);
  - the Super Gold covered stand (230979479, the README's "main building": the photos
    and the map put it across the straight from the pits, ~300 x 30 m, a white
    cantilever roof with a row of dark panels);
  - the open stands: Grid 1-3, Podium, Club, Grand Prix 1-2, Apex 1-2, T1, Pit Exit
    1-2, Chicane 1-3, Silver 5, the red-seated stand by Apex 2 and the unnamed one at
    turn 4 (leisure=bleachers, or building=yes that the photos show as seats);
  - the kart centre (container hall 481768604 and its huts), the Groupama training
    building, the main entrance and the numbered gates, the floodlight and phone masts;
  - the north-west industrial park, the Aquarena and campsite huts, the MOL station,
    the last houses of the villages at the east edge.

Approach: organic. The plan is the real map (OSM footprints, ODbL); the main route
is the main straight, where density is highest, falling off round the lap.
Heights: the Super Gold roof is the one skyline structure (~21 m over its pad);
the pit building stays under it (garages 5, Paddock Club 5, media 5, race control 3);
open stands rise 1 in 2 from their front; halls 7 to 9 m; houses two storeys under
red tile.
Focal point: the main straight downhill to turn 1, framed by the Super Gold roof
on the left and the pit building on the right.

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
SLUG = "hungaroring"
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
T1 = (15040, 2630)  # the turn 1 hairpin (README)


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


# -- the ground as pearl built it, read from the saved region files -----------------------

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
PIT_LANE = 231417580
PIT_CELLS = geo.line(FRAME, BY_ID[PIT_LANE]["points"])
ROAD_KINDS = ("primary", "secondary", "tertiary", "unclassified", "residential", "service", "track",
              "living_street", "pedestrian", "tertiary_link", "secondary_link")
ROADS = _lines(lambda t: t.get("highway") in ROAD_KINDS)
ROAD_CELLS = [c for _, cs in ROADS for c in cs[::2]]

LAP_HALF = blocks(7.5)     # the straight is 15 m wide (OSM width); the rest is ~12-15
CLEAR = blocks(5.0)        # nothing within 5 m of the lap
PIT_HALF = blocks(7.0)     # the pit lane's fast and working lanes
KART_HALF = blocks(4.5)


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
        k = _band(LAP_CELLS, LAP_HALF + CLEAR) | _band(PIT_CELLS, PIT_HALF)
        for f, cs in RACEWAYS:
            if f["id"] not in LAP_IDS and f["id"] != PIT_LANE:
                k |= _band(cs, KART_HALF)
        _KEEP[0] = k
    return _KEEP[0] | set(rage_surface())


# -- classification -----------------------------------------------------------------------

PIT = 123905481
MAIN_STAND = 230979479
KART_HALL = 481768604
SEAT_STANDS = {230979485: "Silver 5", 1085151666: "Apex stand"}  # building=yes, seats in the photos
STAND_SEATS = {  # seat colours from the photos: grey-blue mostly, Silver 5 lilac-blue, one red
    MAIN_STAND: "dark_prismarine_stairs",
    230979487: "polished_andesite_stairs",   # T1
    658606806: "stone_stairs", 1412550387: "stone_stairs",  # Pit Exit 1, 2
    1085151668: "polished_andesite_stairs", 1085151669: "cobblestone_stairs", 230979498: "polished_andesite_stairs",
    1085151661: "polished_diorite_stairs", 1085151660: "quartz_stairs",  # Podium, Club
    230979489: "polished_andesite_stairs", 230979482: "stone_stairs",  # Grand Prix 1, 2
    230979493: "cobblestone_stairs", 230979476: "polished_andesite_stairs",  # Apex 1, 2
    230979485: "purpur_stairs", 1085151666: "mangrove_stairs",
    231059800: "polished_andesite_stairs", 231059801: "stone_stairs", 231059802: "cobblestone_stairs",
    1085151671: "polished_andesite_stairs",
}
HOUSES = ("house", "semidetached_house", "residential", "detached", "apartments")
HALLS = ("industrial", "warehouse")
INDUSTRIAL_PARK = (14729, 1619, 15260, 1900)  # the Mogyoród industrial estate, NW corner


def classify(f, n, dist):
    t = f["tags"]
    b = t.get("building") or ("yes" if f["id"] == PIT else None)
    if f["id"] == PIT:
        return "pit"
    if f["id"] == MAIN_STAND:
        return "mainstand"
    if t.get("leisure") == "bleachers" or f["id"] in SEAT_STANDS:
        return "stand"
    if f["id"] == KART_HALL:
        return "container"
    if b == "roof":
        return "canopy"
    if b == "marquee":
        return "marquee"
    if b == "construction":
        return "site"
    if b in HALLS:
        return "hall"
    x0, z0, x1, z1 = INDUSTRIAL_PARK
    if b in HOUSES:
        return "house"
    cx, cz = f["_centre"]
    if x0 <= cx <= x1 and z0 <= cz <= z1:
        return "hall" if n > 500 else "office" if n > 90 else "shed"
    if n < 30:
        return "shed"
    if dist < 160:
        return "modern"  # circuit buildings: service blocks, toilets, kiosks, offices
    if n > 500:
        return "hall"
    return "house"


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
        if not ("building" in t or t.get("leisure") == "bleachers" or f["id"] == PIT):
            continue
        if t.get("building") == "no":
            continue
        cells = {c for c in _cells(f) if in_box(*c)}
        cells -= keep
        if len(cells) < 4:
            continue
        xs = [c[0] for c in cells]
        zs = [c[1] for c in cells]
        f["_centre"] = (sum(xs) / len(xs), sum(zs) / len(zs))
        _, dist = nearest(lap, *f["_centre"])
        out.append(Building(f, cells, classify(f, len(cells), dist), dist))
    taken = set().union(*(b.cells for b in out))
    out += paddock(out, taken)
    out += points(taken)
    _ALL.extend(out)
    return out


# -- what the map leaves out (guessed, keralis) -------------------------------------------

# 2026 teams along the paddock, nearest turn 1 first: (name, wall, piers, glass accent).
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


def _synthetic(fid, name, cells, kind, tags=None):
    f = {"kind": "way", "id": fid, "tags": {"name": name, **(tags or {})}}
    return Building(f, cells, kind, 0.0)


def paddock(buildings, taken):
    """Team hospitality units, 16 x 9 m, one row 10 m behind the pit building's paddock
    wall, a unit every 21 m from the turn 1 end; the paddock street runs between."""
    pit = next(b for b in buildings if b.kind == "pit")
    keep = keepout()
    pad = set()
    for b in buildings:
        for x, z in b.cells:
            for dx in range(-3, 4):
                for dz in range(-3, 4):
                    pad.add((x + dx, z + dz))
    ax, az = pit.axis
    (tx, tz), _ = nearest(PIT_CELLS, *pit.centre)
    nx, nz = -az, ax
    if nx * (tx - pit.centre[0]) + nz * (tz - pit.centre[1]) < 0:
        nx, nz = -nx, -nz
    px, pz = -nx, -nz  # into the paddock
    back = {}
    for c in pit.cells:
        u = round(pit.uv(*c)[0])
        s_ = (c[0] - pit.centre[0]) * px + (c[1] - pit.centre[1]) * pz
        back[u] = max(back.get(u, -1e9), s_)
    us = sorted(back)
    # count from the turn 1 end
    t1u = pit.uv(*T1)[0]
    sign = 1 if t1u < 0 else -1
    W, D, OFF, STEP = blocks(16), blocks(9), blocks(10), blocks(21)
    out = []
    team = 0
    k = 0
    start = us[0] + 8 if sign == 1 else us[-1] - 8 - W
    while team < len(TEAMS) and k < 30:
        u0 = start + sign * k * STEP
        k += 1
        if u0 < us[0] or u0 + W > us[-1]:
            continue
        bk = max(back.get(round(u0 + q), -1e9) for q in range(0, int(W) + 1))
        unit = set()  # the rectangle's cells: scan its bounding box
        corners = [(u0 + a * W, bk + OFF + c * D) for a in (0, 1) for c in (0, 1)]
        wx = [pit.centre[0] + ax * u + px * s for u, s in corners]
        wz = [pit.centre[1] + az * u + pz * s for u, s in corners]
        for x in range(math.floor(min(wx)) - 1, math.ceil(max(wx)) + 2):
            for z in range(math.floor(min(wz)) - 1, math.ceil(max(wz)) + 2):
                u = (x + 0.5 - pit.centre[0]) * ax + (z + 0.5 - pit.centre[1]) * az
                s_ = (x + 0.5 - pit.centre[0]) * px + (z + 0.5 - pit.centre[1]) * pz
                if u0 <= u < u0 + W and bk + OFF <= s_ < bk + OFF + D:
                    unit.add((x, z))
        if unit and not (unit & pad) and not (unit & keep) and all(in_box(*c) for c in unit):
            name, wall, pier, glass = TEAMS[team]
            team += 1
            b = _synthetic(-1000 - team, name, unit, "team")
            b.colours = (wall, pier, glass)
            b.front = (nx, nz)  # toward the pit building, across the paddock street
            out.append(b)
            for x, z in unit:
                for dx in range(-2, 3):
                    for dz in range(-2, 3):
                        pad.add((x + dx, z + dz))
                        taken.add((x + dx, z + dz))
    return out


GATE_NAMES = {"Főbejárat": "main"}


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
        elif t.get("man_made") == "tower":
            kind = "tower"
        elif t.get("man_made") == "mast":
            kind = "phonemast" if t.get("tower:type") == "communication" else "lightmast"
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


if __name__ == "__main__":
    from collections import Counter
    bs = load()
    print(len(bs), Counter(b.kind for b in bs))
    for b in bs:
        if b.kind not in ("house", "shed") or b.name:
            print(b.id, b.kind, b.name, len(b.cells), b.bbox, f"{b.dist:.0f}", f"aspect {b.aspect:.1f}")
