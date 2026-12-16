"""Red Bull Ring buildings: the plan as data (grian). Run from app/.

Purpose: the circuit's buildings and the Styrian valley's farms, at real size.
Style and scale: two families, held across the whole plot, small scale (a block
is a metre, a pane is the window).
  - Alpine (Styrian): stone plinth, white render below, spruce boarding above a
    dark beam, shallow gable roofs with a two-block overhang ring in a
    contrasting wood, shutters, flower boxes and a gable balcony.
  - Circuit modern: white piers, glass bands, navy accents, flat roofs; the pit
    building with its wing roof, the stands terraced into the banks.
Focal point: the pit building's white wing roof on the main straight, answered
across the track by the solar roof of the Start/Ziel Tribune, with the steel
bull on the turn 1 hillside above them.

Space budget, in the order the lap meets it: pit building and paddock, Start/Ziel
and Steiermark stands, the steel bull, the Red Bull Tribunen on the bank to Remus,
Tribune Mitte, Nord, Ost, T10, 13; then the farms and Spielberg's houses.

Everything in metres goes through geo.Frame and F["scale"]. Map data (c)
OpenStreetMap contributors (ODbL).
"""
import json
import math
import os
import pickle
import re
from pathlib import Path

from bridge import geo

HERE = Path(__file__).resolve().parent
APP = HERE.parents[2]
F = json.load(open(APP / "builds/red_bull_ring/frame.json"))
FRAME = geo.Frame(F["lat0"], F["lon0"], F["scale"], F["x0"], F["z0"], F["y0"], F["base"])
SC = F["scale"]
OSM = json.load(open(APP / "out/geo/red_bull_ring.osm.json"))["features"]
TERRAIN = json.load(open(APP / "out/geo/red_bull_ring.terrain.json"))
LAP_IDS = json.load(open(APP / "out/geo/red_bull_ring.lap.json"))
BY_ID = {f["id"]: f for f in OSM}
BOX = F["world_box"]
TILE = F["tile"]
TX0, TZ0 = BOX[0], BOX[1]
TOP_Y = 316
PIT_LANE = 289111668
OLD_RING = {1409454488, 1409454489}  # old Osterreichring: old asphalt, not a raceway to keep clear
TURN1 = (9507, 3673)
START = (F["main_straight_start"][0], F["main_straight_start"][2])


def mb(metres):
    """Metres to blocks."""
    return metres / SC


def latlon(x, z):
    return (FRAME.lat0 - (z + 0.5 - FRAME.z0) * SC / geo.M_PER_DEG,
            FRAME.lon0 + (x + 0.5 - FRAME.x0) * SC / FRAME.east)


def terrain_y(x, z):
    return FRAME.y(geo.ground_at(TERRAIN, *latlon(x, z)))


def tile_of(x, z):
    return (x - TX0) // TILE, (z - TZ0) // TILE


def in_box(x, z):
    return BOX[0] <= x <= BOX[2] and BOX[1] <= z <= BOX[3]


# -- the ground as bdubs built it (read once from the saved world, before we build) ----

GROUND_CACHE = HERE / "ground.pkl"
_G = None


def _ground():
    global _G
    if _G is None:
        _G = pickle.loads(GROUND_CACHE.read_bytes()) if GROUND_CACHE.exists() else {}
    return _G


def ground_y(x, z):
    """Top ground block at a column (bdubs's pads, banks and yards), else the terrain."""
    v = _ground().get((x, z))
    return v[0] if v else terrain_y(x, z)


def ground_block(x, z):
    v = _ground().get((x, z))
    return v[1] if v else "grass_block"


# -- the track, for facing and keep-out ------------------------------------------------

def _lines(pred):
    return [(f, geo.line(FRAME, f["points"])) for f in OSM
            if f["kind"] == "way" and f.get("points") and pred(f)]


RACEWAYS = _lines(lambda f: f["tags"].get("highway") == "raceway" and f["id"] not in OLD_RING)
ROADS = _lines(lambda f: f["tags"].get("highway") in ("primary", "secondary", "tertiary", "unclassified",
                                                      "residential", "service", "track", "living_street"))
LAP_CELLS = [c for i in LAP_IDS for c in geo.line(FRAME, BY_ID[i]["points"])]
PIT_CELLS = geo.line(FRAME, BY_ID[PIT_LANE]["points"])

LAP_CLEAR = mb(7.5 + 5.0)   # half the track and 5 m: nothing of ours (brief)
PIT_CLEAR = mb(6.0 + 1.0)   # half the pit lane and a kerb; the pit building fronts it
OTHER_CLEAR = mb(5.0 + 1.5)  # the driving centre and Sudschleife loops


def _band(cells, r):
    out = set()
    ri = math.ceil(r)
    for x, z in cells:
        for dx in range(-ri, ri + 1):
            for dz in range(-ri, ri + 1):
                if dx * dx + dz * dz <= r * r:
                    out.add((x + dx, z + dz))
    return out


_RAGE = None


def rage_surface():
    """rage's track plan, column -> (y, kind, ...), or {} before it exists."""
    global _RAGE
    if _RAGE is None:
        import sys
        path = APP / "builds/red_bull_ring/track/plan.pickle"
        _RAGE = {}
        if path.exists():
            try:
                sys.path.insert(0, str(path.parent))
                import plan as _rp  # noqa: F401
                _RAGE = pickle.loads(path.read_bytes()).surf
            except Exception as e:
                print("no track plan:", e)
            finally:
                sys.path.remove(str(path.parent))
                sys.modules.pop("plan", None)
    return _RAGE


_CORE = None


def core():
    """The racing surface and 2 m: not even a roof reaches over it."""
    global _CORE
    if _CORE is None:
        _CORE = _band(LAP_CELLS[::2], mb(7.5 + 2.0))
    return _CORE


_KEEP = None


def keepout():
    """(hard, soft): hard is the lap and 5 m (nothing of ours, ever); soft is the pit lane
    and the other raceways (a mapped footprint may front them)."""
    global _KEEP
    if _KEEP is None:
        hard = _band(LAP_CELLS[::2], LAP_CLEAR) | set(rage_surface())
        soft = _band(PIT_CELLS, PIT_CLEAR)
        for f, cells in RACEWAYS:
            if f["id"] in LAP_IDS or f["id"] == PIT_LANE:
                continue
            soft |= _band(cells[::2], OTHER_CLEAR)
        _KEEP = (hard, soft - hard)
    return _KEEP


def nearest(cells, x, z):
    best, bd = None, 1e18
    for c in cells:
        d = (c[0] - x) ** 2 + (c[1] - z) ** 2
        if d < bd:
            best, bd = c, d
    return best, math.sqrt(bd)


# -- classification -----------------------------------------------------------------------

PIT = 118364939
SCHLOSS = 8061505
COVERED = {312030921}  # Start/Ziel Tribune: the roof of solar panels in the photos
STAND_SEATS = {  # seat block per stand (photos: blue seats on grey treads; Steiermark green, guessed)
    312030917: "green_concrete",
}
SHED_TYPES = ("garage", "garages", "shed", "hut", "allotment_house", "carport", "transformer_tower")
BARN_TYPES = ("cowshed", "stable", "barn", "farm_auxiliary", "sty")
HOUSE_TYPES = ("house", "detached", "residential", "semidetached_house")
NEAR_TRACK = mb(260)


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


def classify(f, area, dist):
    t = f["tags"]
    b = t.get("building") or t.get("building:part")
    if f["id"] == PIT:
        return "pit"
    if f["id"] == SCHLOSS:
        return "schloss"
    if b == "grandstand":
        return "stand"
    if b == "roof":
        return "canopy"
    if b in ("chapel", "church"):
        return "chapel"
    if t.get("tourism") == "hotel" or b == "hotel":
        return "hotel"
    if b == "apartments":
        return "apartments"
    if b in SHED_TYPES or area < mb(1) ** 2 * 30:
        return "shed"
    if b in BARN_TYPES:
        return "barn"
    if b == "farm":
        return "farmhouse"
    if b in HOUSE_TYPES:
        return "house"
    if b in ("hangar", "commercial", "industrial", "retail", "public", "office") or t.get("shop") or \
            t.get("amenity"):
        return "modern"
    if dist < NEAR_TRACK and area > mb(1) ** 2 * 60:
        return "modern"
    if area > mb(1) ** 2 * 380:
        return "barn"
    return "house"


def _cells(f):
    if f["kind"] == "way" and f.get("points") and len(f["points"]) > 3:
        return geo.footprint(FRAME, f["points"])
    if f["kind"] == "relation" and f.get("rings"):
        roles = f.get("roles") or ["outer"] * len(f["rings"])
        outer = [r for r, role in zip(f["rings"], roles) if role != "inner"]
        inner = [r for r, role in zip(f["rings"], roles) if role == "inner"]
        cells = set()
        for r in outer:
            if len(r) > 2:
                cells |= geo.footprint(FRAME, r, holes=inner)
        return cells
    return set()


_ALL = None


def load():
    """Every building in the area, classified, plus what the map leaves out."""
    global _ALL
    if _ALL is not None:
        return _ALL
    track = LAP_CELLS[::3]
    out = []
    for f in OSM:
        t = f["tags"]
        if "building" not in t and "building:part" not in t:
            continue
        if t.get("building") in ("no", "construction", "ruins"):
            continue
        cells = {c for c in _cells(f) if in_box(*c)}
        if len(cells) < 4:
            continue
        xs = [c[0] for c in cells]
        zs = [c[1] for c in cells]
        _, dist = nearest(track, sum(xs) / len(xs), sum(zs) / len(zs))
        out.append(Building(f, cells, classify(f, len(cells), dist), dist))
    out += paddock(out)
    b = bull(out)
    if b:
        out.append(b)
    _ALL = out
    return out


# -- what the map leaves out (guessed) -------------------------------------------------------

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


def _taken(buildings, pad=3):
    taken = set()
    for b in buildings:
        for x, z in b.cells:
            for dx in range(-pad, pad + 1):
                for dz in range(-pad, pad + 1):
                    taken.add((x + dx, z + dz))
    return taken


def paddock(buildings):
    """Team hospitality units in a row behind the pit building, 16 x 9 m, 12 m back from
    its paddock wall, wherever the paddock is free of mapped buildings."""
    pit = next(b for b in buildings if b.kind == "pit")
    taken = _taken(buildings)
    hard, soft = keepout()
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
    out, team, fid = [], 0, -1000
    L, D, GAP = mb(16), mb(9), mb(5)
    for off in (mb(12), mb(30)):
        u0 = us[0] + 4
        while u0 + L < us[-1] - 2:
            bk = max(back.get(round(u0 + k), -1e9) for k in range(0, int(L) + 1))
            unit = set()
            # rasterise the rectangle by its (u, s) corners
            cs = []
            for k in range(-2, int(L) + 3):
                for dd in range(-2, int(D) + 3):
                    s_ = bk + off + dd
                    x = pit.centre[0] + ax * (u0 + k) + px * s_
                    z = pit.centre[1] + az * (u0 + k) + pz * s_
                    cs.append((math.floor(x), math.floor(z)))
            for (x, z) in set(cs):
                u = (x + 0.5 - pit.centre[0]) * ax + (z + 0.5 - pit.centre[1]) * az
                s_ = (x + 0.5 - pit.centre[0]) * px + (z + 0.5 - pit.centre[1]) * pz
                if u0 <= u < u0 + L and bk + off <= s_ < bk + off + D:
                    unit.add((x, z))
            ok = unit and not (unit & taken) and not (unit & hard) and not (unit & soft) and all(
                in_box(*c) for c in unit)
            if ok:
                ys = [ground_y(*c) for c in unit]
                ok = max(ys) - min(ys) <= 2  # only on the level paddock
            if ok:
                if off == mb(12) and team < len(TEAMS):
                    name, wall, pier, glass = TEAMS[team]
                    team += 1
                else:
                    name, wall, pier, glass = ("Support paddock", "white_concrete", "light_gray_concrete",
                                               "light_gray_stained_glass")
                b = _synthetic(fid, name, unit, "team")
                b.colours = (wall, pier, glass)
                b.front = (nx, nz)
                out.append(b)
                fid -= 1
                taken |= {(x + dx, z + dz) for x, z in unit for dx in range(-2, 3) for dz in range(-2, 3)}
            u0 += L + GAP
    return out


BULL_NEAR = (9440, 3590)   # guessed: the turn 1 hillside, inside the lap, above the start
BULL_SITE = HERE / "bull_site.json"
BULL_L, BULL_W = mb(30), mb(13)  # plinth, metres


def bull(buildings):
    """The steel bull's plinth: the most level open grass near the turn 1 hillside, clear of
    the track (30 m), the roads and every building, its head toward the main straight."""
    if BULL_SITE.exists():
        s = json.loads(BULL_SITE.read_text())
    else:
        if not _ground():
            return None
        taken = _taken(buildings, pad=8)
        hard, soft = keepout()
        clear = _band(LAP_CELLS[::2], mb(30)) | soft
        roads = set()
        for _, cs in ROADS:
            roads |= _band(cs, mb(4))
        best = None
        for cx in range(BULL_NEAR[0] - 110, BULL_NEAR[0] + 111, 4):
            for cz in range(BULL_NEAR[1] - 110, BULL_NEAR[1] + 111, 4):
                (sx, sz), _ = nearest(LAP_CELLS[::4], cx, cz)
                hx, hz = sx - cx, sz - cz
                n = math.hypot(hx, hz) or 1
                hx, hz = hx / n, hz / n
                cells = _rect(cx, cz, hx, hz, BULL_L, BULL_W)
                if cells & taken or cells & clear or cells & roads or not all(in_box(*c) for c in cells):
                    continue
                if any("grass" not in ground_block(*c) for c in cells):
                    continue
                ys = [ground_y(*c) for c in cells]
                score = (max(ys) - min(ys)) * 6 + math.hypot(cx - BULL_NEAR[0], cz - BULL_NEAR[1]) * 0.05
                if best is None or score < best[0]:
                    best = (score, cx, cz, hx, hz)
        if best is None:
            return None
        s = {"centre": [best[1], best[2]], "head": [best[3], best[4]]}
        BULL_SITE.write_text(json.dumps(s))
    cx, cz = s["centre"]
    hx, hz = s["head"]
    b = _synthetic(-3000, "Steel bull", _rect(cx, cz, hx, hz, BULL_L, BULL_W), "bull")
    b.site = (cx, cz)
    b.head = (hx, hz)
    return b


def _rect(cx, cz, hx, hz, L, W):
    """Cells of an L x W rectangle centred on (cx, cz), long side along (hx, hz)."""
    out = set()
    r = math.ceil(math.hypot(L, W) / 2) + 1
    for x in range(cx - r, cx + r + 1):
        for z in range(cz - r, cz + r + 1):
            dx, dz = x + 0.5 - cx, z + 0.5 - cz
            a = dx * hx + dz * hz
            b = -dx * hz + dz * hx
            if abs(a) <= L / 2 and abs(b) <= W / 2:
                out.add((x, z))
    return out


# -- the ground pre-pass ----------------------------------------------------------------------

AIRS = ("air", "cave_air", "void_air")
VEG = ("leaves", "log", "wood", "short_grass", "tall_grass", "fern", "vine", "bush", "sapling", "mushroom",
       "bamboo", "cane", "kelp", "seagrass", "dandelion", "poppy", "tulip", "orchid", "allium", "bluet",
       "daisy", "cornflower", "lily", "berry", "pumpkin", "melon", "lichen", "carpet", "dripleaf", "petals",
       "litter", "cactus", "wildflowers", "rose", "peony", "lilac", "sunflower", "torch", "lantern", "fence",
       "wall", "snow", "hay", "wheat", "carrots", "potatoes", "beetroots", "azalea", "button", "sign",
       "rail", "chain", "bars", "pane", "slab", "stairs", "trapdoor", "door", "pressure", "pointed")


def _is_ground(b):
    if b in AIRS:
        return False
    if b.startswith("grass_block") or b.startswith("water"):
        return True
    return not any(v in b for v in VEG)


def read_ground(columns):
    """Top ground block of each column, read from the saved world (the read `bridge cube`
    makes). Run once before anything of ours is placed."""
    from bridge.common import load_env
    from bridge import worlds
    from bridge.region import World
    load_env()
    w = World(os.environ.get("WORLD_REGION_DIR") or worlds.region_dir())
    out = {}
    secs_cache = {}
    for (x, z) in columns:
        key = (x >> 4, z >> 4)
        if key not in secs_cache:
            secs = w._chunk(*key)
            secs_cache[key] = (secs, sorted((sy for sy, sec in secs.items()
                                             if not (sec[0] in AIRS and sec.count(sec[0]) == 4096)), reverse=True))
        secs, order = secs_cache[key]
        found = None
        for sy in order:
            sec = secs[sy]
            for ly in range(15, -1, -1):
                b = sec[(ly << 8) | ((z & 15) << 4) | (x & 15)]
                if _is_ground(b):
                    found = (sy * 16 + ly, b.split("[")[0])
                    break
            if found:
                break
        if found:
            out[x, z] = found
    return out


def survey_all(margin=8):
    """The ground under and round every building, the bull's search area included."""
    global _ALL
    _ALL = None
    cols = set()
    old = _ground()
    track = LAP_CELLS[::3]
    for f in OSM:
        t = f["tags"]
        if "building" not in t and "building:part" not in t:
            continue
        for x, z in _cells(f):
            for dx in range(-margin, margin + 1):
                for dz in range(-margin, margin + 1):
                    if in_box(x + dx, z + dz):
                        cols.add((x + dx, z + dz))
    # the paddock behind the pit building and the bull's search area
    pit = [c for c in _cells(BY_ID[PIT])]
    px = [c[0] for c in pit]
    pz = [c[1] for c in pit]
    for x in range(min(px) - 30, max(px) + 31):
        for z in range(min(pz) - 90, max(pz) + 31):
            if in_box(x, z):
                cols.add((x, z))
    for x in range(BULL_NEAR[0] - 135, BULL_NEAR[0] + 136):
        for z in range(BULL_NEAR[1] - 135, BULL_NEAR[1] + 136):
            if in_box(x, z):
                cols.add((x, z))
    cols -= set(old)
    print(f"reading {len(cols)} columns", flush=True)
    got = read_ground(sorted(cols, key=lambda c: (c[0] >> 4, c[1] >> 4)))
    old.update(got)
    GROUND_CACHE.write_bytes(pickle.dumps(old))
    print(f"ground cache: {len(old)} columns", flush=True)


if __name__ == "__main__":
    import sys
    if sys.argv[1:] == ["survey"]:
        survey_all()
    from collections import Counter
    bs = load()
    print(len(bs), Counter(b.kind for b in bs))
    for b in bs:
        if b.kind in ("pit", "stand", "hotel", "chapel", "schloss", "canopy", "bull", "team") or b.name:
            print(b.id, b.kind, b.name, len(b.cells), b.bbox, f"{b.dist:.0f}m", f"aspect {b.aspect:.1f}")
