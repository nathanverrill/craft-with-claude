"""Miami International Autodrome buildings: the plan as data (zonex). Run from app/.

The look in one sentence: a white canopy floating on four tall white masts over a deep
bowl of aqua seats, its grey concrete mass ringed by clean quartz edges and lit from
within, with orange the one hot accent.

  mass    grey concrete (gray, light grey, andesite and tuff as texture), darkest at the foot
  edge    smooth quartz lines and slabs, one block proud: every level of the bowl, the
          canopy's rim, the masts
  accent  aqua (the seats; prismarine and cyan) and a thin orange line under each level;
          kept under a tenth of what shows

Focal point: Hard Rock Stadium (way 171419981), symmetric about its field's two axes: the
canopy with its open oculus over the field, the four corner masts and their cables, and
on the field the teams' paddock in two rows down a centre street. Everything else is low
and plain and points back at it: the pit building along the main straight, the tennis
centre's stands, the temporary grandstands round the lap, the yachts of the fake marina
and the Florida houses beyond the canal give the bowl its scale.

Heights: OSM gives heights for the houses only. The bowl (46 m), canopy (48 to 52 m),
masts (92 m), pit building, tennis stands and grandstands are working values from the
photos and logged in app/builds/f1_issues.md. Everything in metres goes through geo.Frame
and F["scale"].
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
SLUG = "miami"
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


# -- the ground as pearl built it, read from the saved region files -----------------------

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
PIT_LANE = 1017340352
PIT_CELLS = geo.line(FRAME, BY_ID[PIT_LANE]["points"])
ENTRY_CELLS = []
ROAD_KINDS = ("primary", "secondary", "tertiary", "unclassified", "residential", "service", "track",
              "living_street", "pedestrian", "tertiary_link", "secondary_link", "footway", "path")
ROADS = _lines(lambda t: t.get("highway") in ROAD_KINDS)
ROAD_CELLS = [c for _, cs in ROADS for c in cs[::2]]

LAP_HALF = blocks(8.0)     # the lap is 15 m wide, 16 on the straight
CLEAR = blocks(7.0)        # 15 m from the lap's centre line (the ground builder's rule); 5 m past its edge at least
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

STADIUM = 171419981          # Hard Rock Stadium: the bowl's outline (leisure=stadium)
STADIUM_REL = 2278785        # the same bowl as building=stadium, the field its hole
PITCH = 171419978            # the field: its long side gives the stadium's axis
PIT = 1017340353             # "Paddock/Garage": the pit building along the pit lane
GRANDSTAND_STADIUM = 1368495807
GRANDSTAND_COURT = 972670165
BUTCH = 1368495808           # Butch Buchholz stadium court
BUTCH_COURT = 1368495809
# race control at the turn 1 end of the pit building
T1 = (-28523, 12481)
NAMED_STANDS = {}
STAND_SEATS = {}
OPEN_SEATS = "polished_andesite_stairs"
HALLS = ("industrial", "warehouse", "hangar", "service", "retail", "commercial")
# the fake marina: pearl painted it on the lawn south of the stadium, between the lap's legs at
# turns 6-8 (builds/miami/marina.json; the README's candidate near the pit lane is a helipad)
MARINA_AT = (-28977, 12657)
MARINA_BOX = (-29033, 12620, -28921, 12694)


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
    if b in ("house", "detached", "residential", "bungalow", "semidetached_house") or (b == "yes" and n < 320):
        return "flhouse"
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




# -- the stadium's own frame: u along the field, v across, from the bowl's middle -----------

def _stadium_frame():
    p = [FRAME.block(*q) for q in BY_ID[PITCH]["points"]]
    p = [(q[0], q[-1]) for q in p]
    sides = [(p[k], p[k + 1]) for k in range(len(p) - 1)]
    (ax0, az0), (ax1, az1) = max(sides, key=lambda s: math.dist(*s))
    L = math.dist((ax0, az0), (ax1, az1))
    ax, az = (ax1 - ax0) / L, (az1 - az0) / L
    if ax < 0:
        ax, az = -ax, -az
    ring = [FRAME.block(*q) for q in BY_ID[STADIUM]["points"]]
    ring = [(q[0], q[-1]) for q in ring]
    us = [x * ax + z * az for x, z in ring]
    vs = [-x * az + z * ax for x, z in ring]
    uc, vc = (min(us) + max(us)) / 2, (min(vs) + max(vs)) / 2
    cx, cz = uc * ax - vc * az, uc * az + vc * ax
    return (cx, cz), (ax, az), ((max(us) - min(us)) / 2, (max(vs) - min(vs)) / 2)


ST_C, ST_AX, ST_HALF = _stadium_frame()


def st_uv(x, z):
    """(u, v) of a column in the stadium's frame: u along the field, v across."""
    ax, az = ST_AX
    dx, dz = x - ST_C[0], z - ST_C[1]
    return dx * ax + dz * az, -dx * az + dz * ax


def st_xz(u, v):
    ax, az = ST_AX
    return ST_C[0] + u * ax - v * az, ST_C[1] + u * az + v * ax


def field_cells():
    """The field: the hole in the bowl (building=stadium's inner ring)."""
    r = BY_ID[STADIUM_REL]
    inner = [q for q, role in zip(r["rings"], r["roles"]) if role == "inner"]
    out = set()
    for q in inner:
        out |= geo.footprint(FRAME, q)
    return out


# -- the paddock: the teams' units on the field, two rows down a centre street ----------------

TEAMS = ["McLaren", "Mercedes", "Red Bull", "Ferrari", "Williams", "Racing Bulls", "Aston Martin", "Haas",
         "Audi", "Alpine", "Cadillac", "Formula 1"]   # the twelfth slot: Formula 1's own unit (working)
UNIT_L, UNIT_W, UNIT_GAP, STREET = 15.0, 10.0, 3.0, 10.0   # working sizes (m)


def paddock_units():
    fc = field_cells()
    fu = [st_uv(*c)[0] for c in fc]
    fv = [st_uv(*c)[1] for c in fc]
    u_mid, v_mid = (min(fu) + max(fu)) / 2, (min(fv) + max(fv)) / 2
    L, W, G, S = blocks(UNIT_L), blocks(UNIT_W), blocks(UNIT_GAP), blocks(STREET)
    per_row = len(TEAMS) // 2
    span = per_row * L + (per_row - 1) * G
    out = []
    for k, team in enumerate(TEAMS):
        row, slot = divmod(k, per_row)
        u0 = u_mid - span / 2 + slot * (L + G)
        side = -1 if row == 0 else 1
        v0, v1 = (v_mid + side * S / 2, v_mid + side * (S / 2 + W))
        lo_v, hi_v = min(v0, v1), max(v0, v1)
        cells = {c for c in fc if u0 <= st_uv(*c)[0] < u0 + L and lo_v <= st_uv(*c)[1] < hi_v}
        if not cells:
            continue
        m = _synthetic(-(1000 + k), f"{team} hospitality", cells, "unit")
        m.team = k
        m.axis = ST_AX
        m.street = st_xz(u0 + L / 2, v_mid)
        out.append(m)
    return out


# -- the temporary grandstands round the lap (not in the map: placed from the race layout) ----

LAP_PTS = None


def lap_points():
    global LAP_PTS
    if LAP_PTS is None:
        pts = json.load(open(APP / f"out/geo/{SLUG}.lap_points.json"))
        P = [FRAME.block(*q) for q in pts]
        P = [(q[0], q[-1]) for q in P]
        s, out, last = 0.0, [], None
        for q in P:
            if last is not None:
                s += math.dist(q, last) * SCALE
            out.append((s, q))
            last = q
        LAP_PTS = out
    return LAP_PTS


# (name, from, to metres along the lap from the start line, side seen in race direction,
#  offset from the centre line and depth, metres; working, from the race layout)
LAP_STANDS = [
    ("Main Grandstand", 40, 250, "left", 18, 26),
    ("Turn 1 Grandstand", 430, 540, "left", 20, 22),
    ("South Grandstand", 800, 930, "left", 18, 20),
    ("East Grandstand", 3340, 3440, "auto", 18, 20),
    ("Turn 17 Grandstand", 4960, 5060, "auto", 18, 20),
    ("Turn 18 Grandstand", 5120, 5210, "auto", 18, 18),
]


def _stand_cells(s0, s1, side, off, depth):
    pts = [(s, q) for s, q in lap_points() if s0 <= s <= s1]
    cells = set()
    for k in range(1, len(pts)):
        (sa, a), (sb, b) = pts[k - 1], pts[k]
        tx, tz = b[0] - a[0], b[1] - a[1]
        L = math.hypot(tx, tz)
        if not L:
            continue
        tx, tz = tx / L, tz / L
        nx, nz = (tz, -tx) if side == "left" else (-tz, tx)   # left of travel with +z south
        for f in range(0, int(L * 2) + 1):
            px, pz = a[0] + tx * f / 2, a[1] + tz * f / 2
            for o in range(int(blocks(off) * 2), int(blocks(off + depth) * 2) + 1):
                cells.add((round(px + nx * o / 2), round(pz + nz * o / 2)))
    return cells


def lap_stands(avoid):
    roads = _band(ROAD_CELLS, 2.0)
    out = []
    for k, (nm, s0, s1, side, off, depth) in enumerate(LAP_STANDS):
        best = None
        for sd in (("left", "right") if side == "auto" else (side,)):
            raw = _stand_cells(s0, s1, sd, off, depth)
            ok = {c for c in raw if in_box(*c)} - avoid - roads
            if best is None or len(ok) > len(best[1]):
                best = (raw, ok)
        raw, ok = best
        if len(ok) < 0.5 * len(raw):
            print(f"{nm}: only {len(ok)} of {len(raw)} cells free: left out", flush=True)
            continue
        out.append(_synthetic(-(2000 + k), nm, ok, "lapstand"))
    return out


_ALL = []


def load():
    """Every building inside the area, classified and cut back from the track: the stadium
    (bowl, canopy, masts and the field), the paddock's units on the field, the pit building,
    the tennis centre's stadium courts, the grandstands round the lap, the marina's yachts,
    then the rest, biggest first."""
    if _ALL:
        return _ALL
    keep = keepout()
    lap = LAP_CELLS[::3]
    special, taken = [], set()
    st = cells_of(STADIUM) - keep
    s = _synthetic(STADIUM, "Hard Rock Stadium", st, "stadium")
    special.append(s)
    taken |= st
    units = paddock_units()
    special.extend(units)
    pit = _synthetic(PIT, "Paddock/Garage", cells_of(PIT) - keep - taken, "pit")
    special.append(pit)
    taken |= pit.cells
    # the tennis centre's two stadium courts: Butch Buchholz's stands round its court
    bc = cells_of(BUTCH_COURT)
    ring = cells_of(BUTCH) - dilate_cells(bc, blocks(6.0)) - keep - taken
    b = _synthetic(BUTCH, "Butch Buchholz stadium", ring, "tennisring")
    b.target = centroid(bc)
    special.append(b)
    taken |= ring
    # every tennis court's surface (painted on the ground)
    for f in OSM:
        if f["tags"].get("leisure") == "pitch" and f["tags"].get("sport") == "tennis":
            cs = {c for c in _cells(f) if in_box(*c)} - keep
            if len(cs) > 50:
                c = _synthetic(f["id"], f["tags"].get("name", "Court"), cs, "court")
                c.pts = [(q[0], q[-1]) for q in (FRAME.block(*p) for p in f["points"])]
                special.append(c)
    courts = [c for c in special if c.kind == "court"]
    # the marina's yachts (where on the deck is worked out from pearl's paint, in gen)
    x0, z0, x1, z1 = MARINA_BOX
    m = _synthetic(-3000, "MIA Marina yachts", {(x0, z0), (x1, z1)}, "marina")
    m.cells = set()
    m.bbox = MARINA_BOX
    special.append(m)
    skip = {STADIUM, STADIUM_REL, PIT}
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
        if bld.kind == "stand":   # a tennis bleacher faces its court
            cc = [centroid(c.cells) for c in courts]
            if cc:
                t, d = nearest(cc, *bld.centre)
                if d < 45:
                    bld.target = t
        out.append(bld)
        taken |= cells
    # the grandstands round the lap go where nothing else stands
    avoid = keep | taken | dilate_cells(taken, 3) | {c for c in special for c in c.cells}
    for f in OSM:
        if (f["tags"].get("natural") == "water" or f["tags"].get("leisure") == "pitch") and f.get("points"):
            q = [FRAME.block(*p) for p in f["points"]]
            if (max(p[0] for p in q) - min(p[0] for p in q)) * (max(p[-1] for p in q) - min(p[-1] for p in q)) < 4e6:
                avoid |= {c for c in _cells(f) if in_box(*c)}
    avoid |= {(x, z) for x in range(x0 - 3, x1 + 4) for z in range(z0 - 3, z1 + 4)}   # the marina
    stands = lap_stands(avoid)
    _ALL.extend(special + stands + out)
    return _ALL


if __name__ == "__main__":
    from collections import Counter
    bs = load()
    print(len(bs), Counter(b.kind for b in bs))
    for b in bs:
        if b.kind not in ("shed", "flhouse", "court") and (b.name or len(b.cells) > 1500 or b.kind not in ("modern",)):
            print(b.id, b.kind, b.name, len(b.cells), b.bbox, f"{b.dist:.0f}", b.height)
    print("stadium centre", ST_C, "axis", ST_AX, "half", ST_HALF)
