"""Autódromo Hermanos Rodríguez buildings: the plan as data (zonex). Run from app/.

The look in one sentence: a pale concrete sports park under a high sun, its long white
stands, halls and tents drawn in crisp quartz edges, and at its heart the salmon-red bowl of
the Foro Sol rising round the podium.

  mass    light concrete (white and light grey concrete, calcite; polished diorite as texture);
          the Foro Sol's seats in salmon granite, the park's houses in their own render colours
  edge    smooth quartz lines and slabs, one block proud
  accent  red: the paddock's roof, the podium, the line under the stand roofs; under a tenth

Focal point: the podium in the Foro Sol, on the field east of the stadium section, facing
west over the lap to the two great stands (north and south) that close round it. The
low houses of the colonias round the park, the white tent bays on the main straight and
the little dugouts of the baseball park give the bowl its scale.

Heights: OSM gives almost none. The Foro Sol stands, the paddock, the velodrome, the
baseball stadium's trident roof and the other stands are guesses from the photos and
logged in app/builds/f1_issues.md. Everything in metres goes through geo.Frame and
F["scale"].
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
SLUG = "mexico_city"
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
PIT_LANES = (638504647, 772763791)
PIT_CELLS = [c for i in PIT_LANES for c in geo.line(FRAME, BY_ID[i]["points"])]
ENTRY_CELLS = []
ROAD_KINDS = ("primary", "secondary", "tertiary", "unclassified", "residential", "service", "track",
              "living_street", "pedestrian", "tertiary_link", "secondary_link", "footway", "path")
ROADS = _lines(lambda t: t.get("highway") in ROAD_KINDS)
ROAD_CELLS = [c for _, cs in ROADS for c in cs[::2]]

LAP_HALF = blocks(8.0)     # the lap is 12 to 15 m wide; 8 m each side with its kerbs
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
            if f["id"] not in LAP_IDS and f["id"] not in PIT_LANES and "Formula E" not in f["tags"].get("note", "") \
                    and f["tags"].get("sport") != "motocross":
                k |= _band(cs, KART_HALF if f["tags"].get("sport") == "karting" else OTHER_HALF)
        _KEEP[0] = k
    return _KEEP[0] | set(rage_surface())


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



# -- the Mexico City pieces -----------------------------------------------------------------

FORO = 1315412542            # Estadio GNP Seguros (Foro Sol): the outline of the bowl
FORO_N = 377679562           # its north stand (between the pit lane and the field), an L
FORO_N_LEG_X = -36828       # east of this the north stand's long body (its west leg is west)
FORO_S = 1315400018          # its south stand, the long curve on the south-west
FORO_BRIDGE = 1315400019     # the stand bridge joining them over the lap (building=bridge)
FORO_STANDS = {FORO_N: "Foro Sol north stand", FORO_S: "Foro Sol south stand"}
PODIUM_AT = (-36660, 14108)  # on the field east of the stadium section, facing west (working)
PODIUM_W, PODIUM_D = 26.0, 14.0
PADDOCK_BLD = 377679570      # "Paddock": the pit building, 3 levels, seashell walls, indianred roof
MAIN_STANDS = [377679571, 736211980, 377679572, 999255082, 999255083, 999255084, 999255085, 999255086,
               999255087]    # the stands along the main straight under white tent bays (photos)
PALILLO = 1197776848         # Estadio Jesus Martinez "Palillo"
PALILLO_PITCH = 1191525039
PALILLO_STANDS = [999253128, 999253129]
GYM = 999253131              # Gimnasio Constancio Cordoba Alvarez (tagged grandstand: a gym)
VELODROME = 377679564        # Velodromo CNAR: a mint-green oval roof with white ribs (photos)
BASEBALL = 827822088         # Estadio Alfredo Harp Helu
DIAMOND = 828705073
TRIDENT = 828705077          # the white trident roof over the home-plate stands
TRIDENT_LOW, TRIDENT_HIGH = 18.0, 60.0   # its field edge and its tips (OSM roof:height 60)
BB_STANDS = {828705058: (2.0, 10.0), 828705060: (3.0, 10.0), 1313865160: (3.0, 10.0),
             828705068: (2.0, 8.0), 828705069: (2.0, 8.0), 828705076: (1.0, 7.0)}
BB_DUGOUTS = [828705066, 828705067]
BB_PALCO = 828705061
PALACIO = 20951534           # Palacio de los Deportes: its dome's centre is outside the box
SKIP = {PALACIO, FORO}
STAND_SEATS = {}
HALLS = ("industrial", "warehouse", "hangar", "service")
OPEN_SEATS = "polished_andesite_stairs"
T1 = (-35300, 14100)         # (the kit's race-control end: the turn 1 end of the pit building)

LAP_Y_FILE = APP / f"builds/{SLUG}/track/lap_y.json"


def lap_y_near(x, z):
    """The race surface's y at the lap point nearest (x, z), from rage's lap_y.json."""
    try:
        pts = json.loads(LAP_Y_FILE.read_text())
    except (OSError, ValueError):
        return None
    best = min(pts, key=lambda p: (p[1] - x) ** 2 + (p[2] - z) ** 2)
    return best[3]


def podium_cells():
    cx, cz = PODIUM_AT
    hw, hd = blocks(PODIUM_W) / 2, blocks(PODIUM_D) / 2
    return {(x, z) for x in range(int(cx - hd), int(cx + hd) + 1)
            for z in range(int(cz - hw), int(cz + hw) + 1)}


_ALL = []


def load():
    """Every building inside the area, classified and cut back from the track: the landmarks
    first (the Foro Sol's stands, bridge and podium, the paddock, the main stands, the
    velodrome, the baseball stadium and its trident roof, the Palillo), then the rest,
    biggest first."""
    if _ALL:
        return _ALL
    keep = keepout()
    lap = LAP_CELLS[::3]
    special, taken = [], set()
    foro_c = centroid(cells_of(FORO))
    for sid, nm in FORO_STANDS.items():
        cs = cells_of(sid) - keep
        s = _synthetic(sid, nm, cs, "foro")
        s.target = foro_c
        special.append(s)
    bcs = cells_of(FORO_BRIDGE)
    s = _synthetic(FORO_BRIDGE, "Foro Sol stand bridge", bcs, "forobridge")
    s.target = foro_c
    special.append(s)
    pc = podium_cells()
    if pc & keep:
        print("podium on the keep-out:", len(pc & keep), flush=True)
    special.append(_synthetic(-1, "Podium", pc - keep, "podium"))
    pit = _synthetic(PADDOCK_BLD, "Paddock", cells_of(PADDOCK_BLD) - keep, "pit")
    special.append(pit)
    for sid in MAIN_STANDS:
        cs = cells_of(sid) - keep
        if len(cs) > 8:
            special.append(_synthetic(sid, "Main straight stand", cs, "tentstand"))
    pitch_c = centroid(cells_of(PALILLO_PITCH))
    for sid in PALILLO_STANDS:
        s = _synthetic(sid, "Palillo stand", cells_of(sid) - keep, "palillo")
        s.target = pitch_c
        special.append(s)
    special.append(_synthetic(GYM, "Gimnasio Constancio Cordoba Alvarez", cells_of(GYM) - keep, "gym"))
    special.append(_synthetic(VELODROME, "Velodromo CNAR", cells_of(VELODROME) - keep, "velodrome"))
    dia = centroid(cells_of(DIAMOND))
    for sid, (hf, hb) in BB_STANDS.items():
        s = _synthetic(sid, BY_ID[sid]["tags"].get("name", "Baseball stand"), cells_of(sid) - keep, "bbstand")
        s.target, s.h = dia, (hf, hb)
        special.append(s)
    for sid in BB_DUGOUTS:
        s = _synthetic(sid, BY_ID[sid]["tags"].get("name", ""), cells_of(sid) - keep, "dugout")
        s.target = dia
        special.append(s)
    s = _synthetic(BB_PALCO, "Palco Central", cells_of(BB_PALCO) - keep, "palco")
    s.target = dia
    special.append(s)
    for b in special:
        taken |= b.cells
    t = _synthetic(TRIDENT, "Tridente", cells_of(TRIDENT) - keep, "trident")
    t.target = dia
    special.append(t)
    skip = SKIP | {b.id for b in special}
    feats = []
    for f in OSM:
        tg = f["tags"]
        if "building" not in tg and tg.get("leisure") != "bleachers":
            continue
        if tg.get("building") in ("no", "bridge") or f["id"] in skip:
            continue
        feats.append((f, _cells(f)))
    feats.sort(key=lambda fc: -len(fc[1]))
    trident = t.cells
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
        if cells & trident and bld.kind in ("mxhouse", "modern", "shed"):
            bld.kind = "lowmodern"   # under the trident roof: kept low
        out.append(bld)
        taken |= cells
    _ALL.extend(special + out)
    return _ALL


if __name__ == "__main__":
    from collections import Counter
    bs = load()
    print(len(bs), Counter(b.kind for b in bs))
    for b in bs:
        if b.kind not in ("shed", "mxhouse") and (b.name or len(b.cells) > 1500 or b.kind not in ("modern",)):
            print(b.id, b.kind, b.name, len(b.cells), b.bbox, f"{b.dist:.0f}", b.height)
