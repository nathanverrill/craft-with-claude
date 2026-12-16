"""Yas Marina buildings: the plan as data (zonex). Run from app/.

The look in one sentence: a white-and-glass race resort under one great red roof,
pale masses with crisp white edges, lit from within, with two accents only: the W
Hotel's grid shell glowing in changing colours over the track, and Ferrari World's red.

  mass    white concrete and smooth quartz (calcite, diorite as texture)
  edge    smooth quartz and white concrete lines, one block proud
  accent  coloured glass over light (the W shell) and red (Ferrari World)

Focal point: the W Hotel straddling the lap, its two wings joined by the link over the
track, mirrored about the link's axis; everything else is low and white round it.
Scale by contrast: the marina's yachts, kiosks and cabins are small beside it.

Heights: OSM where given (W Hotel 47 m and the Marina Wing 52 m, each with a 9 m glass
roof; Ferrari World's roof 40 m; the North Grandstand 27 m); every other height is a
guess logged in app/builds/f1_issues.md.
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
SLUG = "yas_marina"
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
T1 = (27250, 15100)  # turn 1 end of the pit building (README): race control goes at this end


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
PIT_LANE = 176695254
PIT_ENTRY = 176695255  # the pit exit, in its tunnel under the track
PIT_CELLS = geo.line(FRAME, BY_ID[PIT_LANE]["points"])
ENTRY_CELLS = geo.line(FRAME, BY_ID[PIT_ENTRY]["points"])
ROAD_KINDS = ("primary", "secondary", "tertiary", "unclassified", "residential", "service", "track",
              "living_street", "pedestrian", "tertiary_link", "secondary_link")
ROADS = _lines(lambda t: t.get("highway") in ROAD_KINDS)
ROAD_CELLS = [c for _, cs in ROADS for c in cs[::2]]

LAP_HALF = blocks(7.0)     # rage: the straight is 14 m wide, the rest 12
CLEAR = blocks(5.0)        # nothing within 5 m of the lap
PIT_HALF = blocks(8.0)     # the pit lane (12 m) and its walls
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

MAIN_STAND = 188731381
NAMED_STANDS = {188731381: "Main Grandstand", 168411369: "North Grandstand", 133907352: "West Grandstand",
                133907079: "Marina Grandstand", 133907081: "South Grandstand"}
STAND_SEATS = {i: "smooth_quartz_stairs" for i in NAMED_STANDS}
PIT = 133907082          # the pit building along the main straight (photos: long white block)
MEDIA = 188732696        # the Media Center
W_MAIN = 1228229328      # W Hotel, 47 m incl. a 9 m glass roof
W_MARINA = 520940413     # Marina Wing, 52 m incl. a 9 m glass roof
W_SITE = {2541470, 1387292014}  # the hotel's whole plot and its podium: built as the podium under the wings
W_LINK = (27018, 15386, 27060, 15410)  # x0 z0 x1 z1 of the link over the lap (README, photos)
FERRARI_ROOF = 139010069
FERRARI_FUNNEL = 1368817947  # the glass funnel through the roof (photos), 40 m
CONTROL_TOWERS = {1473728616, 1473728614}
SOLAR_ROOFS = {188339057, 1473728615}  # the control towers' long solar canopies
HALLS = ("industrial", "warehouse", "hangar", "service")
PONTOONS = [188466584, 188214722, 520932308, 188732724]


def _num(v, d=None):
    try:
        return float(str(v).split()[0].replace(",", "."))
    except (TypeError, ValueError):
        return d


def classify(f, n, dist):
    t = f["tags"]
    b = t.get("building") or t.get("building:part")
    i = f["id"]
    if i == PIT:
        return "pit"
    if i in NAMED_STANDS:
        return "mainstand"
    if i in CONTROL_TOWERS:
        return "ctower"
    if i in SOLAR_ROOFS:
        return "solar"
    if b == "grandstand" or t.get("leisure") == "bleachers":
        return "stand"
    if b == "carport":
        return "shade"
    if b == "roof":
        return "canopy"
    if b == "construction":
        return "site"
    if b == "cabin":
        return "cabin"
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


def _synthetic(i, name, cells, kind, tags=None):
    f = {"id": i, "kind": "node", "tags": dict(tags or {}, name=name)}
    xs = [c[0] for c in cells]
    zs = [c[1] for c in cells]
    f["_centre"] = (sum(xs) / len(xs), sum(zs) / len(zs))
    _, dist = nearest(LAP_CELLS[::3], *f["_centre"])
    b = Building(f, set(cells), kind, dist)
    b.full = set(cells)
    return b


_ALL = []
ROOF_CELLS = set()


def load():
    """Every building inside the area, classified and cut back from the track; the W
    Hotel and Ferrari World as one piece each; a yacht at every berth."""
    if _ALL:
        return _ALL
    keep = keepout()
    lap = LAP_CELLS[::3]
    ROOF_CELLS.update(_cells(BY_ID[FERRARI_ROOF]))
    out = []
    taken = set()
    special = []
    feats = []
    for f in OSM:
        t = f["tags"]
        if not ("building" in t or "building:part" in t or t.get("leisure") == "bleachers"):
            continue
        if t.get("building") == "no":
            continue
        feats.append((f, _cells(f)))
    # the W Hotel: its wings and plot as one piece
    w = {f["id"]: c for f, c in feats if f["id"] in (W_MAIN, W_MARINA) or f["id"] in W_SITE}
    hotel = _synthetic(-1, "W Abu Dhabi - Yas Island", {c for cs in w.values() for c in cs if in_box(*c)} - keep,
                       "whotel", {"height": "52"})
    hotel.parts = w
    hotel.full = set().union(*w.values())
    special.append(hotel)
    # Ferrari World: the roof over everything under it
    fw = _synthetic(-2, "Ferrari World Abu Dhabi", {c for c in ROOF_CELLS if in_box(*c)}, "ferrari", {"height": "40"})
    fw.funnel = _cells(BY_ID[FERRARI_FUNNEL])
    fw.hall = _cells(BY_ID[18857785])
    special.append(fw)
    for b in special:
        taken |= b.cells
    # the rest, biggest first, each losing what an earlier one took
    feats.sort(key=lambda fc: -len(fc[1]))
    for f, full in feats:
        if f["id"] in w or f["id"] == FERRARI_ROOF:
            continue
        cells = {c for c in full if in_box(*c)} - keep
        if full and len(full & ROOF_CELLS) > 0.5 * len(full):
            continue  # under Ferrari World's roof
        cells -= taken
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
    out = special + out
    out += yachts(taken)
    _ALL.extend(out)
    return out


# -- the marina: a yacht at every berth --------------------------------------------------------

MARINA = 2535742
YACHT_LEN = (14.0, 34.0)   # metres, stern-to on the pontoons (photos: 25-70 px at 0.54 m)
YACHT_BEAM = 0.27          # beam as a share of length
BERTH = 9.0                # metres between berths along a pontoon (working)


def marina_cells():
    return _cells(BY_ID[MARINA])


def yachts(taken):
    """Yachts moored stern-to along the pontoons, alternating sides, inside the marina
    polygon, clear of the pontoons, the keep-out and each other. The builder skips any
    whose hull is not over water in the world."""
    import random
    rng = random.Random(2535742)
    water = marina_cells()
    keep = keepout()
    pier = set()
    lines = []
    for i in PONTOONS:
        f = BY_ID.get(i)
        if not f or not f.get("points"):
            continue
        cs = geo.line(FRAME, f["points"])
        lines.append(cs)
        pier |= _band(cs, 1.5)
    out = []
    used = set(pier)
    k = 0
    for cs in lines:
        step = max(1, round(blocks(BERTH)))
        for n in range(3, len(cs) - 3, step):
            (x0, z0), (x1, z1) = cs[n - 3], cs[n + 3]
            dx, dz = x1 - x0, z1 - z0
            L = math.hypot(dx, dz) or 1
            nx, nz = -dz / L, dx / L
            x, z = cs[n]
            for side in (1, -1):
                ax, az = nx * side, nz * side
                first = rng.uniform(*YACHT_LEN)
                for metres in [first] + [m for m in (28.0, 22.0, 17.0, 13.0, 10.0) if m < first]:
                    length = blocks(metres)
                    beam = max(4.0, length * YACHT_BEAM)
                    cells = set()
                    for t in range(int(length) + 1):
                        a = t / max(1, length)
                        half = beam / 2 * (1.0 if a < 0.6 else max(0.15, 1 - (a - 0.6) / 0.4 * 0.85))
                        for s in range(-math.ceil(half), math.ceil(half) + 1):
                            if abs(s) <= half:
                                cells.add((round(x + ax * (2.5 + t) + dx / L * s),
                                           round(z + az * (2.5 + t) + dz / L * s)))
                    if not cells or not cells <= water or cells & keep or cells & taken:
                        continue
                    if any((cx + ex, cz + ez) in used for cx, cz in cells for ex in (-1, 0, 1) for ez in (-1, 0, 1)):
                        continue
                    break
                else:
                    continue
                used |= cells
                b = _synthetic(-1000 - k, f"yacht {k + 1}", cells, "yacht")
                b.heading = (ax, az)
                b.stern = (x + ax * 2.5, z + az * 2.5)
                b.length = length
                b.beam = beam
                out.append(b)
                k += 1
    return out


if __name__ == "__main__":
    from collections import Counter
    bs = load()
    print(len(bs), Counter(b.kind for b in bs))
    for b in bs:
        if b.kind not in ("shed", "yacht", "cabin") and (b.name or len(b.cells) > 2000):
            print(b.id, b.kind, b.name, len(b.cells), b.bbox, f"{b.dist:.0f}", b.height)
