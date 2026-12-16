"""Spa buildings: the plan as data (keralis).

Every building in the map inside the area, classified, with its footprint
cells in world blocks, its principal axis, the side it faces and its floor
levels (in segments along its length, so long buildings step with the
ground). Run from app/.

Purpose: the circuit's built world. Space budget, in the order the lap meets
it: the La Source stands and hotel; the pit building (the landmark: 330 m of
garages, hospitality, race control and media, with the podium); the paddock
between it and the Endurance pits; the stands from Silver 1 down to the
Raidillon; the Eau Rouge hamlet (salons, hotel, fan shops); then the stands
at Les Combes, Pouhon and Blanchimont; the karting, campus and RSR; the
farms and the village houses at the far corners.
Heights: the pit building owns the skyline at 17 m; stands stay below it,
houses and farms are 2 storeys under slate.
"""
import json
import math
import re
from pathlib import Path

from bridge import geo

HERE = Path(__file__).resolve().parent
APP = HERE.parents[2]
F = json.load(open(APP / "builds/spa/frame.json"))
FRAME = geo.Frame(F["lat0"], F["lon0"], F["scale"], F["x0"], F["z0"], F["y0"], F["base"])
OSM = json.load(open(APP / "out/geo/spa.osm.json"))["features"]
TERRAIN = json.load(open(APP / "out/geo/spa.terrain.json"))
LAP_IDS = json.load(open(APP / "out/geo/spa.lap.json"))
BY_ID = {f["id"]: f for f in OSM}
BOX = F["world_box"]
TILE = 128
TX0, TZ0 = BOX[0], BOX[1]


def latlon(x, z):
    return (FRAME.lat0 - (z + 0.5 - FRAME.z0) / geo.M_PER_DEG,
            FRAME.lon0 + (x + 0.5 - FRAME.x0) / FRAME.east)


def ground_y(x, z):
    """Terrain surface block y at a column (the top solid block)."""
    return FRAME.y(geo.ground_at(TERRAIN, *latlon(x, z)))


def tile_of(x, z):
    return (x - TX0) // TILE, (z - TZ0) // TILE


def in_box(x, z):
    return BOX[0] <= x <= BOX[2] and BOX[1] <= z <= BOX[3]


# -- the track and roads, for facing and keep-out ---------------------------------

def _lines(pred):
    out = []
    for f in OSM:
        if f["kind"] == "way" and pred(f["tags"]):
            out.append((f, geo.line(FRAME, f["points"])))
    return out


RACEWAYS = _lines(lambda t: t.get("highway") == "raceway")
ROADS = _lines(lambda t: t.get("highway") in ("primary", "secondary", "tertiary", "unclassified",
                                               "residential", "service"))
LAP_CELLS = [c for i in LAP_IDS for c in geo.line(FRAME, BY_ID[i]["points"])]


def _half_width(tags):
    w = geo.metres(tags.get("width"))
    if w:
        return w / 2
    name = tags.get("name", "")
    if tags.get("sport") == "karting":
        return 4.5
    if "Pit" in name:
        return 6.0
    return 7.5


_RAGE = None


def rage_surface():
    """rage's track plan: column -> (surface y, kind), or {} before it exists."""
    global _RAGE
    if _RAGE is None:
        import pickle
        import sys
        path = APP / "builds/spa/track/plan.pickle"
        try:
            sys.path.insert(0, str(path.parent))
            import plan as _rage_plan  # noqa: F401  (the pickle's class)
            _RAGE = pickle.loads(path.read_bytes()).surf
        except Exception as e:  # not there yet, or changed
            print("no track plan:", e)
            _RAGE = {}
        finally:
            sys.path.remove(str(path.parent))
    return _RAGE


def keepout():
    """Columns of the track corridor: rage's planned surfaces, and the racing
    surfaces' half width plus a kerb where rage has no plan yet."""
    out = set(rage_surface())
    for f, cells in RACEWAYS:
        r = _half_width(f["tags"]) + 1.5
        ri = math.ceil(r)
        for x, z in cells[::2]:
            for dx in range(-ri, ri + 1):
                for dz in range(-ri, ri + 1):
                    if dx * dx + dz * dz <= r * r:
                        out.add((x + dx, z + dz))
    return out


def nearest(cells, x, z):
    best, bd = None, 1e18
    for c in cells:
        d = (c[0] - x) ** 2 + (c[1] - z) ** 2
        if d < bd:
            best, bd = c, d
    return best, math.sqrt(bd)


# -- classification ------------------------------------------------------------

MARSHAL = re.compile(r"^P\d+[A-Z]?$")
PIT = 77352246            # Stand F1: the 2007 F1 pit building
ENDURANCE_PIT = 77352249  # Stand Endurance: the second pit building, onto the support pit lane
RX_STAND = 868882525      # Tribune RX: horseshoe of terraces round the rallycross loop
COVERED = {174882363, 1353159437, 1366085152, 1366085153, 1366085154, 1134053908}
MODERN_NAMES = ("Salons", "Fan Shop", "Virtex", "Conteneur", "Conciergerie", "Campus", "RSR",
                "Karting", "Protection", "Hotel de l'Eau Rouge", "Ancienne douane")
NEAR_TRACK = 120  # metres: closer than this, a plain building is a circuit building


def classify(f, area, dist):
    t = f["tags"]
    b = t.get("building") or t.get("building:part")
    name = t.get("name", "")
    if f["id"] == PIT:
        return "pit"
    if f["id"] == ENDURANCE_PIT:
        return "endurance"
    if MARSHAL.match(name):
        return "marshal"  # marshal posts: rage's, left alone
    if b == "grandstand":
        return "stand"
    if b == "roof":
        return "canopy"
    if b == "construction":
        return "site"
    if b == "hotel":
        return "hotel"
    if any(k in name for k in MODERN_NAMES) or b in ("retail", "toilets"):
        return "modern"
    if "Ferme" in name or b in ("farm_auxiliary", "farm", "barn"):
        return "farm"
    if dist < NEAR_TRACK and b == "yes" and area > 40:
        return "modern"
    if area < 30:
        return "shed"
    if area > 450:
        return "barn"
    return "house"


class Building:
    def __init__(self, f, cells, kind, dist):
        self.f, self.id, self.tags = f, f["id"], f["tags"]
        self.name = self.tags.get("name", "")
        self.cells = cells
        self.kind = kind
        self.dist = dist  # metres to the nearest racing surface centre line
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
        self.aspect = math.sqrt(max(sxx, szz, 1e-6) / max(min(sxx, szz), 1e-6))
        big = 0.5 * (sxx + szz) + math.sqrt(0.25 * (sxx - szz) ** 2 + sxz * sxz)
        small = 0.5 * (sxx + szz) - math.sqrt(0.25 * (sxx - szz) ** 2 + sxz * sxz)
        self.aspect = math.sqrt(big / max(small, 1e-6))
        self.front = None  # unit vector from the building toward what it faces
        self.floors = {}  # cell -> floor block y

    def uv(self, x, z):
        ax, az = self.axis
        dx, dz = x - self.centre[0], z - self.centre[1]
        return dx * ax + dz * az, dx * -az + dz * ax


def load():
    """Every building inside the area, classified."""
    track = [c for _, cells in RACEWAYS for c in cells[::3]]
    out = []
    for f in OSM:
        t = f["tags"]
        if "building" not in t and "building:part" not in t:
            continue
        if f["kind"] == "way":
            cells = geo.footprint(FRAME, f["points"])
        elif f["kind"] == "relation":
            outer = [r for r, role in zip(f["rings"], f["roles"]) if role != "inner"]
            inner = [r for r, role in zip(f["rings"], f["roles"]) if role == "inner"]
            cells = set()
            for r in outer:
                cells |= geo.footprint(FRAME, r, holes=inner)
        else:
            continue
        cells = {c for c in cells if in_box(*c)}
        if len(cells) < 4:
            continue
        xs = [c[0] for c in cells]
        zs = [c[1] for c in cells]
        cx, cz = sum(xs) / len(xs), sum(zs) / len(zs)
        _, dist = nearest(track, cx, cz)
        kind = classify(f, len(cells), dist)
        out.append(Building(f, cells, kind, dist))
    out += paddock(out) + corner_stands(out)
    return out


# -- what the map leaves out (guessed, keralis) ------------------------------------

# 2026 teams in the paddock, nearest La Source first: (name, wall, piers, glass accent).
# Colours from knowledge; no names or logos.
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
    b = Building(f, cells, kind, 0.0)
    return b


def paddock(buildings):
    """Team hospitality units in two rows behind the pit building: 16 x 9, 12 m back
    from its paddock wall; the second row for the support series, white and grey."""
    pit = next(b for b in buildings if b.kind == "pit")
    taken = set()
    for b in buildings:
        for x, z in b.cells:
            for dx in range(-3, 4):
                for dz in range(-3, 4):
                    taken.add((x + dx, z + dz))
    rage = rage_surface()
    ax, az = pit.axis
    # the paddock side is away from the pit lane
    lane = [c for f, cs in RACEWAYS if f["tags"].get("name") == "Pit Lane" and f["tags"].get("sport") == "motor"
            for c in cs]
    (tx, tz), _ = nearest(lane, *pit.centre)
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
    out = []
    team = 0
    fid = -1000
    for row, (off, depth) in enumerate([(12, 9), (30, 9)]):
        u0 = us[0] + 8
        while u0 + 16 < us[-1] - 4:
            bk = max(back.get(round(u0 + k), -1e9) for k in range(0, 17))
            cells = set()
            for k in range(-2, 19):
                for dd in range(-2, depth + 3):
                    u = u0 + k * 1.0
                    s_ = bk + off + dd
                    x = pit.centre[0] + ax * u + px * s_
                    z = pit.centre[1] + az * u + pz * s_
                    cells.add((math.floor(x), math.floor(z)))
            # the unit is the set of cells whose (u, s) fall inside its rectangle
            unit = set()
            for (x, z) in cells:
                u = (x + 0.5 - pit.centre[0]) * ax + (z + 0.5 - pit.centre[1]) * az
                s_ = (x + 0.5 - pit.centre[0]) * px + (z + 0.5 - pit.centre[1]) * pz
                if u0 <= u < u0 + 16 and bk + off <= s_ < bk + off + depth:
                    unit.add((x, z))
            if unit and not (unit & taken) and not any(c in rage for c in unit) and all(in_box(*c) for c in unit):
                if row == 0 and team < len(TEAMS):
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
                for x, z in unit:
                    for dx in range(-2, 3):
                        for dz in range(-2, 3):
                            taken.add((x + dx, z + dz))
            u0 += 21
    return out


CORNER_WAYS = {"Les Combes": 24449918, "Pouhon": 126807103, "Blanchimont": 176133745}
STAND_SEATS = {"Les Combes": "prismarine_stairs", "Pouhon": "cut_copper_stairs", "Blanchimont": "stone_stairs"}


def corner_stands(buildings):
    """Uncovered stands on the outside of Les Combes, Pouhon and Blanchimont, 48 x 14,
    square to the track, set back just beyond the track corridor."""
    taken = set().union(*(b.cells for b in buildings)) if buildings else set()
    rage = rage_surface()
    est = keepout()
    out = []
    for k, (name, wid) in enumerate(CORNER_WAYS.items()):
        pts = geo.line(FRAME, BY_ID[wid]["points"])
        apex = pts[len(pts) // 2]
        a, b2 = pts[0], pts[-1]
        mx, mz = (a[0] + b2[0]) / 2, (a[1] + b2[1]) / 2
        ox, oz = apex[0] - mx, apex[1] - mz  # outside of the bend
        L = math.hypot(ox, oz) or 1
        ox, oz = ox / L, oz / L
        tx, tz = oz, -ox  # along the track
        for dist in range(24, 90, 2):
            cells = set()
            for i in range(-24, 24):
                for d in range(0, 14):
                    for e in (0.25, 0.75):
                        x = apex[0] + 0.5 + tx * (i + e) + ox * (dist + d + e)
                        z = apex[1] + 0.5 + tz * (i + e) + oz * (dist + d + e)
                        cells.add((math.floor(x), math.floor(z)))
            if not (cells & est) and not (cells & taken) and not any(c in rage for c in cells) and all(
                    in_box(*c) for c in cells):
                b = _synthetic(-2000 - k, f"{name} stand", cells, "stand", {"building": "grandstand"})
                b.seat = STAND_SEATS[name]
                b.target = (apex[0], apex[1])
                out.append(b)
                break
    return out


if __name__ == "__main__":
    from collections import Counter
    bs = load()
    print(len(bs), Counter(b.kind for b in bs))
    for b in bs:
        if b.kind in ("pit", "endurance", "stand", "hotel", "farm", "canopy", "site") or b.name:
            print(b.id, b.kind, b.name, len(b.cells), b.bbox, f"{b.dist:.0f}m", f"aspect {b.aspect:.1f}")
