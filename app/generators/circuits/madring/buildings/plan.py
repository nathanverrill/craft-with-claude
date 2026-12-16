"""Madring buildings: the plan as data (zonex). Run from app/.

Look, in one sentence: a strict row of vast pale-grey exhibition halls with clean
smooth-quartz edges, dark glass skylight bands lit from within and a thin red line
under every eave, mirrored along IFEMA's glazed central boulevard, with the pit
building and the main grandstand facing each other across the straight in front.

Blocks with fixed roles: mass = light grey concrete (hall cladding, darkening to
grey and andesite at the foot: a gradient, never one block), edge = smooth quartz
(frames 1 thick under 9 m, 2 on the hall corners and cornices), accent = red
concrete (one line per hall, well under a tenth of any face). Glass panels run
light grey stained glass, glass, light blue stained glass by height.

Focal point: the South Convention Centre's glass rotunda between halls 1 and 2,
straight behind the pit building; the halls are mirrored about IFEMA's north-south
boulevard and every hall gets the same frame, corner towers and skylights.
Small things for scale: the team units in the paddock, the kiosks, masts and
pitches round the big halls, the houses of Las Carcavas beside the Valdebebas towers.

Space budget (the big pieces first):
  - IFEMA: halls 1 to 14, the North and South Convention Centres, the Palacio
    Municipal de Congresos, the Campo de las Naciones offices round them;
  - the pit building (not on the map: placed x -4092..-3832 between the pit lane and
    halls 1 and 3, where the photos show open earthworks; 16 m deep, garages
    onto the lane, hospitality above, race control at the turn 1 end, podium);
  - the paddock: one hospitality unit per 2026 team behind its west half;
  - the grandstands (none mapped): the main stand across the straight from the
    pits, a stand on the outside of turn 1 and a big curved stand round the
    outside of La Monumental (published plans put the largest crowd there);
  - Ciudad Real Madrid: the Alfredo Di Stefano stadium (stands round its pitch,
    the main stand roof 156210003), the basketball pavilion, the training pitches;
  - Valdebebas: the housing blocks (levels from the map, 6 where missing) and
    the Las Carcavas houses west of the loop.

Heights: building:levels x 3 m (halls 18 m, convention centres 20 to 30 m);
nothing reaches the world's top.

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
SLUG = "madring"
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
T1 = (-4110, 11030)  # the south-west corner at the end of the straight (README)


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
LAP_PTS = json.load(open(APP / f"out/geo/{SLUG}.lap_points.json"))
LAP_CELLS = geo.line(FRAME, LAP_PTS + LAP_PTS[:1])  # the closed lap, main straight included
PIT_LANE = 1552567031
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

HALLS_IFEMA = {  # IFEMA halls (building=public): footprint ids -> hall number
    4681838: 1, 79851606: 2, 79851588: 3, 79851586: 4, 79851601: 5, 79851596: 6, 79851599: 7,
    79851604: 8, 79851589: 9, 79851587: 10, 79852010: 12, 23978680: 14}
CONV_NORTE = 79851593       # Centro de Convenciones Norte
CONV_SUR = 7504723          # Centro de Convenciones Sur: the glass rotunda (photos)
CONGRESOS = 28943785        # Palacio Municipal de Congresos
STADIUM = 2093499           # Estadio Alfredo Di Stefano (relation; the bowl, layer -1)
STADIUM_PITCH = 156209433
STADIUM_ROOF = 156210003    # building=roof over the main (west) stand
BASKET = 827420871          # Real Madrid basketball training pavilion (building=stadium)
CIUDAD = 31738407           # Ciudad Real Madrid (sports_centre)
BUNKER = 7802966396
STAND_SEATS = {}            # synthetic stand id -> seat stair block (set where made)
HOUSES = ("house", "semidetached_house", "detached", "terrace", "hut")
FLATS = ("apartments", "residential")
HALLS = ("industrial", "warehouse")
OFFICES = ("office", "commercial", "hotel", "government", "college", "school", "hospital", "retail")
LAS_CARCAVAS = (-4805, 9300, -4500, 10060)  # the small houses west of the loop


def levels(t, default):
    try:
        return max(1, int(float(str(t.get("building:levels")).split(";")[0])))
    except (TypeError, ValueError):
        return default


def classify(f, n, dist):
    t = f["tags"]
    b = t.get("building")
    fid = f["id"]
    if fid in HALLS_IFEMA:
        return "pavilion"
    if fid in (CONV_NORTE, CONV_SUR, CONGRESOS):
        return "convention"
    if fid == STADIUM:
        return "stadium"
    if fid == STADIUM_ROOF:
        return "stadiumroof"
    if fid == BASKET:
        return "arena"
    if t.get("leisure") == "pitch":
        return "pitch"
    if t.get("leisure") == "bleachers":
        return "stand"
    if b == "roof":
        return "canopy"
    if b == "construction":
        return "site"
    if b in HALLS:
        return "hall"
    if b in FLATS:
        return "flats"
    if b in HOUSES:
        return "house"
    if b in OFFICES:
        return "office"
    cx, cz = f["_centre"]
    x0, z0, x1, z1 = LAS_CARCAVAS
    if x0 <= cx <= x1 and z0 <= cz <= z1 and n < 700:
        return "house"
    if n < 30:
        return "shed"
    if n > 6000:
        return "hall" if n < 20000 else "pavilion"
    if n > 1500:
        return "office"
    if n > 400:
        return "modern"
    return "house" if n < 250 else "modern"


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
    """Every building, stand and sports pitch inside the area, classified, cut back from
    the track, plus what the map leaves out (pit building, paddock, grandstands, masts)."""
    if _ALL:
        return _ALL
    keep = keepout()
    lap = LAP_CELLS[::3]
    out = []
    for f in OSM:
        t = f["tags"]
        if not ("building" in t or t.get("leisure") in ("bleachers", "pitch")):
            continue
        if t.get("building") == "no" or f["kind"] == "node":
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
    # the stadium's pitch is drawn by the stadium; its stands are the bowl less the pitch
    st = next((b for b in out if b.id == STADIUM), None)
    pt = next((b for b in out if b.id == STADIUM_PITCH), None)
    if st and pt:
        st.pitch = pt
        out.remove(pt)
    rf = next((b for b in out if b.id == STADIUM_ROOF), None)
    if st and rf:
        st.roof = rf.cells
        out.remove(rf)
    built = [b for b in out if b.kind != "pitch"]
    taken = set().union(*(b.cells for b in built))
    out += pit_and_stands(built, taken)
    out += paddock([b for b in out if b.kind != "pitch"], taken)
    out += points(taken)
    _ALL.extend(out)
    return out


# -- the pit building and the grandstands (not on the map: placed, zonex) ----------------

PIT_X = (-4092, -3832)     # along the pit lane, where the photos show open earthworks
PIT_DEPTH = 16             # m, north of the pit lane's working lane (1 m gap)
MAIN_STAND_X = (-4040, -3850)
STAND_OFF = (15, 42)       # m from the lap's centre line: the main stand
T1_STAND = (-4230, -4130, 11010, 11120)   # outside of turn 1 (box to search)
MONUMENTAL = (-4367, 9220)  # the tip of the banked corner (README, a guess)
MON_OFF = (26, 62)          # m from the lap: room for the banking's run-off


def _band_cells(x0, x1, z0, z1):
    return {(x, z) for x in range(x0, x1 + 1) for z in range(z0, z1 + 1)}


def _dist_map(cells, line):
    """Distance from each cell to the nearest line cell (coarse: the line every 2)."""
    from bisect import bisect_left
    pts = sorted(line[::2])
    xs = [p[0] for p in pts]
    out = {}
    for (x, z) in cells:
        lo, hi = bisect_left(xs, x - 80), bisect_left(xs, x + 81)
        best = 1e9
        for k in range(lo, hi):
            px, pz = pts[k]
            d = (px - x) ** 2 + (pz - z) ** 2
            if d < best:
                best = d
        out[x, z] = math.sqrt(best)
    return out


def _roads_band(r):
    """Columns of mapped roads (not the lap or pit lane) plus r either side."""
    cs = [c for f, cs in ROADS for c in cs]
    return _band(cs, r)


def pit_and_stands(buildings, taken):
    out = []
    keep = keepout()
    pad = set()
    for b in buildings:
        for x, z in b.cells:
            for dx in range(-3, 4):
                for dz in range(-3, 4):
                    pad.add((x + dx, z + dz))
    # the pit building: from the pit lane's north band edge, PIT_DEPTH deep
    cells = set()
    for x, pz in PIT_CELLS:
        if PIT_X[0] <= x <= PIT_X[1]:
            edge = pz - math.ceil(PIT_HALF) - 1
            for z in range(edge - round(blocks(PIT_DEPTH)) + 1, edge + 1):
                cells.add((x, z))
    cells -= keep
    cells -= pad
    pit = _synthetic(-1, "Madring pit building", cells, "pit")
    out.append(pit)
    taken |= cells
    roads = _roads_band(4)
    # the main stand: across the straight from the pits, STAND_OFF from the lap, south side
    box = _band_cells(MAIN_STAND_X[0], MAIN_STAND_X[1], 10900, 11120)
    dm = _dist_map(box, LAP_CELLS)
    lapz = {}
    for x, z in LAP_CELLS:
        if MAIN_STAND_X[0] - 2 <= x <= MAIN_STAND_X[1] + 2 and z > 10850:
            lapz[x] = max(lapz.get(x, -1e9), z)
    ms = {c for c in box if c[0] in lapz and c[1] > lapz[c[0]] and STAND_OFF[0] <= dm[c] <= STAND_OFF[1]}
    ms -= keep | pad | roads | taken
    if len(ms) > 200:
        b = _synthetic(-2, "Main grandstand", ms, "mainstand")
        STAND_SEATS[-2] = "red_nether_brick_stairs"
        out.append(b)
        taken |= ms
    # turn 1: the outside of the south-west corner
    x0, x1, z0, z1 = T1_STAND
    box = _band_cells(x0, x1, z0, z1)
    dm = _dist_map(box, LAP_CELLS)
    t1 = {c for c in box if 16 <= dm[c] <= 36}
    # outside the corner: farther from the infield centre than the lap there
    cx, cz = -3900, 10600  # inside the southern part of the lap
    near = [c for c in LAP_CELLS if c[1] > 10700][::2]

    def outside(c):
        p, _ = nearest(near, *c)
        return math.hypot(c[0] - cx, c[1] - cz) > math.hypot(p[0] - cx, p[1] - cz)
    t1 = {c for c in t1 if outside(c)}
    t1 -= keep | pad | roads | taken
    if len(t1) > 150:
        b = _synthetic(-3, "Turn 1 grandstand", t1, "stand")
        STAND_SEATS[-3] = "polished_blackstone_brick_stairs"
        out.append(b)
        taken |= t1
    # La Monumental: a curved stand round the outside of the banked hairpin
    mx, mz = MONUMENTAL
    box = _band_cells(mx - 140, mx + 140, BOX[1], mz + 60)
    dm = _dist_map(box, LAP_CELLS)
    loop = [c for c in LAP_CELLS if c[1] < 10120]
    lcx, lcz = sum(c[0] for c in loop) / len(loop), sum(c[1] for c in loop) / len(loop)
    near = loop[::2]
    mon = set()
    for c in box:
        if not (MON_OFF[0] <= dm[c] <= MON_OFF[1]):
            continue
        p, _ = nearest(near, *c)
        if p[1] > mz + 90:  # only round the tip of the hairpin
            continue
        if math.hypot(c[0] - lcx, c[1] - lcz) > math.hypot(p[0] - lcx, p[1] - lcz):
            mon.add(c)
    mon -= keep | pad | roads | taken
    if len(mon) > 200:
        b = _synthetic(-4, "La Monumental grandstand", mon, "stand")
        b.target = (mx, mz + 40)
        STAND_SEATS[-4] = "dark_prismarine_stairs"
        out.append(b)
        taken |= mon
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
    """Team hospitality units, 16 x 9 m, two rows (zonex: one did not fit) 10 m behind the pit building's paddock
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
    slots = [(r, kk) for r in (0, 1) for kk in range(30)]  # a second row behind the first (zonex)
    while team < len(TEAMS) and k < len(slots):
        row, kk = slots[k]
        k += 1
        u0 = start + sign * kk * STEP
        roff = OFF + row * (D + blocks(10))
        if u0 < us[0] or u0 + W > us[-1]:
            continue
        bk = max(back.get(round(u0 + q), -1e9) for q in range(0, int(W) + 1))
        unit = set()  # the rectangle's cells: scan its bounding box
        corners = [(u0 + a * W, bk + roff + c * D) for a in (0, 1) for c in (0, 1)]
        wx = [pit.centre[0] + ax * u + px * s for u, s in corners]
        wz = [pit.centre[1] + az * u + pz * s for u, s in corners]
        for x in range(math.floor(min(wx)) - 1, math.ceil(max(wx)) + 2):
            for z in range(math.floor(min(wz)) - 1, math.ceil(max(wz)) + 2):
                u = (x + 0.5 - pit.centre[0]) * ax + (z + 0.5 - pit.centre[1]) * az
                s_ = (x + 0.5 - pit.centre[0]) * px + (z + 0.5 - pit.centre[1]) * pz
                if u0 <= u < u0 + W and bk + roff <= s_ < bk + roff + D:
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
        elif t.get("military") == "bunker":
            kind = "bunker"
        elif t.get("man_made") == "tower":
            kind = "tower"
        elif t.get("man_made") == "mast":
            kind = "phonemast" if t.get("tower:type") == "communication" else "lightmast"
        if not kind:
            continue
        r = 1 if kind == "tower" else 2 if kind == "bunker" else 0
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
