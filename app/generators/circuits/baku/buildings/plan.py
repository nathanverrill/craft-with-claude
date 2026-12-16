"""Baku buildings: the plan as data (keralis). Run from app/.

Purpose: the city around the Baku City Circuit at real size, reading at first
sight as Baku: the walled Old City (Icherisheher) on its hill, the oil-boom
sandstone boulevards around it, Soviet blocks behind, glass towers at the east.

Space budget (the big pieces, placed before the housing):
  - the Old City walls with their round towers and the Gosha Gala double gates
    (traced from the photos: only the north wall is on the map), the Maiden
    Tower, the Palace of the Shirvanshahs and its enclosure, the caravanserais
    and mosques with their minarets;
  - the Philharmonic, the Government House, the pit building and the race-week
    grandstands on the seafront, the Fountains Square fountains;
  - the Crescent towers, JW Marriott and Hilton at the east;
  - the housing: every other OSM footprint (1,288 in the area), heights from
    the map's height and levels, else by district.

Approach: organic, the real plan. The main route is the lap: low by the sea
(the boulevard pavilions), rising inland through the Belle Epoque streets of
turns 2 to 8 (three to six storeys of carved sandstone), the Old City kept low
inside its walls (two or three storeys, never above the Maiden Tower's 29.5 m),
Soviet blocks of five to sixteen storeys behind, and the towers at the east and
the hill.

Focal point: the Maiden Tower, seen up the seafront straight from turn 16 and
over the castle section; the Government House closes the view up the straight
from the pits.

Everything in metres goes through geo.Frame and F["scale"].
"""
import json
import math
from pathlib import Path

from bridge import geo

HERE = Path(__file__).resolve().parent
APP = HERE.parents[2]
F = json.load(open(APP / "builds/baku/frame.json"))
FRAME = geo.Frame(F["lat0"], F["lon0"], F["scale"], F["x0"], F["z0"], F["y0"], F["base"])
SCALE = F["scale"]
OSM = json.load(open(APP / "out/geo/baku.osm.json"))["features"]
TERRAIN = json.load(open(APP / "out/geo/baku.terrain.json"))
LAP_IDS = json.load(open(APP / "out/geo/baku.lap.json"))
LAP_PTS = json.load(open(APP / "out/geo/baku.lap_points.json"))
PHOTOS = json.load(open(APP / "out/geo/baku.esri.z18.json"))
BY_ID = {(f["kind"], f["id"]): f for f in OSM}
BOX = F["world_box"]
TILE = F["tile"]
TX0, TZ0 = BOX[0], BOX[1]
TOP_Y = 316  # brief: a building too tall is cut with a flat walkable roof at y 316 at most
START = (F["main_straight_start"][0], F["main_straight_start"][2])
SEA_M = F["base"]  # the Caspian, -28 m


def blocks(metres):
    return metres / SCALE


def latlon(x, z):
    """Centre of block (x, z)."""
    return (FRAME.lat0 - (z + 0.5 - FRAME.z0) * SCALE / geo.M_PER_DEG,
            FRAME.lon0 + (x + 0.5 - FRAME.x0) * SCALE / FRAME.east)


def in_box(x, z):
    return BOX[0] <= x <= BOX[2] and BOX[1] <= z <= BOX[3]


def tile_of(x, z):
    return (x - TX0) // TILE, (z - TZ0) // TILE


def ground_m(x, z):
    """Ground height in metres (README: samples under -100 m are bad data in the sea)."""
    v = geo.ground_at(TERRAIN, *latlon(x, z))
    return max(SEA_M, v) if v > -100 else SEA_M


def ground_y(x, z):
    """The top block of the real ground (the frame's rule)."""
    return FRAME.y(ground_m(x, z))


def xz(lat, lon):
    return (FRAME.x0 + (lon - FRAME.lon0) * FRAME.east / SCALE, FRAME.z0 - (lat - FRAME.lat0) * geo.M_PER_DEG / SCALE)


def dense(pts, closed=False):
    """[lat, lon] points to world (x, z) floats every half block."""
    xs = [xz(*p) for p in pts]
    if closed:
        xs.append(xs[0])
    return dense_xz(xs)


def dense_xz(xs):
    out = []
    for (x1, z1), (x2, z2) in zip(xs, xs[1:]):
        n = max(1, int(math.hypot(x2 - x1, z2 - z1) * 2))
        for k in range(n):
            out.append((x1 + (x2 - x1) * k / n, z1 + (z2 - z1) * k / n))
    if xs:
        out.append(xs[-1])
    return out


def band(line, r):
    out = set()
    ri = math.ceil(r) + 1
    r2 = r * r
    last = None
    for x, z in line:
        fx, fz = math.floor(x), math.floor(z)
        if last and abs(last[0] - x) < 0.5 and abs(last[1] - z) < 0.5:
            continue
        last = (x, z)
        for dx in range(-ri, ri + 1):
            for dz in range(-ri, ri + 1):
                cx, cz = fx + dx, fz + dz
                if (cx + 0.5 - x) ** 2 + (cz + 0.5 - z) ** 2 <= r2:
                    out.add((cx, cz))
    return out


def way_line(wid):
    f = BY_ID.get(("way", wid))
    return dense(f["points"]) if f and f.get("points") else []


# -- the lap, the pit lane: the keep-out --------------------------------------------------

LAP_LINE = dense(LAP_PTS, True)
PIT_WAY = 1513267145
PIT_LINE = way_line(PIT_WAY)
CASTLE_WAYS = (639403533, 1558839567, 1069034735)  # the narrow climb past the Old City walls


def half_width(tags):
    """Half the racing surface in metres, from the street's kind and lanes (no width tags here):
    7.6 m in the castle section (published), about 3.3 m a lane elsewhere, 6 m on raceway links."""
    hw = tags.get("highway")
    lanes = geo.metres(tags.get("lanes"))
    if hw == "raceway":
        return 6.0
    if hw in ("service", "pedestrian"):
        return 3.8
    if lanes:
        return min(8.0, max(4.5, lanes * 3.3 / 2 + 0.5))
    return {"trunk": 6.5, "primary": 6.0, "secondary": 6.0}.get(hw, 5.0)


LAP_SEGS = []  # (way id, dense line, half width m)
for _w in LAP_IDS:
    _f = BY_ID.get(("way", _w))
    if _f and _f.get("points"):
        LAP_SEGS.append((_w, dense(_f["points"]), half_width(_f["tags"])))
PIT_HALF = 6.0  # fast lane and working lane

_KEEP = {}


def keepout(margin=5.0):
    """Columns no building may stand on: the racing surface plus `margin` metres (brief:
    nothing within 5 m of the lap), and the pit lane. rage's own planned surface, when his
    plan exists, is added."""
    if margin not in _KEEP:
        s = set()
        for w, line, hwid in LAP_SEGS:
            s |= band(line, blocks(hwid + margin))
        s |= band(PIT_LINE, blocks(PIT_HALF))
        _KEEP[margin] = s
    return _KEEP[margin] | rage_cells()


def tight_keepout():
    """For the Old City walls and gates (README: hard against the track in the castle
    section) and for the race-week pieces that stand against the barriers: the racing
    surface plus 1 m, and the pit lane."""
    return keepout(1.0)


_RAGE = [None, None]


def rage_cells():
    """rage's planned track cells, if he has written them as builds/baku/track/cells.json
    ([[x, z], ...]); empty otherwise."""
    p = APP / "builds/baku/track/cells.json"
    try:
        m = p.stat().st_mtime
    except OSError:
        return set()
    if _RAGE[0] != m:
        try:
            _RAGE[1] = {tuple(c) for c in json.loads(p.read_text())}
        except (OSError, ValueError):
            _RAGE[1] = set()
        _RAGE[0] = m
    return _RAGE[1]


ROAD_KINDS = ("primary", "secondary", "tertiary", "unclassified", "residential", "service", "trunk",
              "living_street", "pedestrian", "primary_link", "secondary_link", "tertiary_link", "trunk_link")
ROAD_LINES = [(f["tags"].get("highway"), dense(f["points"])) for f in OSM
              if f["kind"] == "way" and f["tags"].get("highway") in ROAD_KINDS and f.get("points")
              and f["tags"].get("tunnel") not in ("yes",)]
PASSAGES = [dense(f["points"]) for f in OSM if f["kind"] == "way" and f.get("points") and
            (f["tags"].get("tunnel") == "building_passage" or
             (f["tags"].get("covered") == "yes" and "highway" in f["tags"]))]

_ROADS = []


def road_cells():
    if not _ROADS:
        s = set()
        for _, line in ROAD_LINES:
            for x, z in line[::2]:
                s.add((math.floor(x), math.floor(z)))
        for _, line, _h in LAP_SEGS:
            for x, z in line[::2]:
                s.add((math.floor(x), math.floor(z)))
        _ROADS.append(s)
    return _ROADS[0]


# -- the Old City: the wall line, traced (README: not on the map but the north wall) ----------

def _kichik_offset(d=5.0):
    """Kichik Gala street runs along the inside of the walls on the north-west, west and
    south: the wall stands about 5 m outside it (from the photos, where a pale band of wall
    top shows beside the street at x 22225, z 5440..5560 and along the north-west diagonal)."""
    f = BY_ID[("way", 173754725)]
    pts = [xz(*p) for p in f["points"]]
    cx, cz = 22440.0, 5390.0  # the Old City's middle
    out = []
    for i, (x, z) in enumerate(pts):
        a = pts[max(0, i - 1)]
        b = pts[min(len(pts) - 1, i + 1)]
        tx, tz = b[0] - a[0], b[1] - a[1]
        n = math.hypot(tx, tz) or 1
        nx, nz = -tz / n, tx / n
        if (x + nx - cx) ** 2 + (z + nz - cz) ** 2 < (x - cx) ** 2 + (z - cz) ** 2:
            nx, nz = -nx, -nz
        out.append((x + nx * d, z + nz * d))
    return out


# North wall: the map has it as two thin buildings (1502989778/9, 3 levels) with round
# towers every 25 m; the wall line runs through the tower bases. Gosha Gala sits between
# the towers at x 22547 and 22576.
NORTH_WALL = [(22628.5, 5111.0), (22609.0, 5095.0), (22578.0, 5095.0), (22547.0, 5095.0), (22520.0, 5095.0),
              (22490.0, 5102.0), (22466.0, 5115.5), (22441.0, 5128.0), (22415.0, 5139.5), (22394.0, 5147.0)]
NORTH_TOWERS = [(22607.5, 5093.0), (22576.5, 5093.5), (22547.5, 5093.0), (22518.5, 5092.5), (22489.0, 5101.0),
                (22465.0, 5114.0), (22440.0, 5127.0), (22414.5, 5138.5)]
GOSHA = (22563, 5096)  # the double gates (node 4827120023)
_K = _kichik_offset()
# from the north wall's west end round the west to the south end at the boulevard; the
# Kichik Gala points east of x 22392 duplicate the mapped north wall
WEST_WALL = [(22394.0, 5147.0)] + [p for p in _K if p[0] < 22392 or p[1] > 5160]
# The south side faces the sea: its wall was mostly pulled down in the 19th century. A
# lower restored stretch runs on from the south-west corner along the edge of the Old City
# to the bastion by the Philharmonic garden (photos: a pale band south of the houses).
SOUTH_WALL = [WEST_WALL[-1], (22372.0, 5641.0), (22405.0, 5622.0)]
WALL_LINE = NORTH_WALL + WEST_WALL[1:] + SOUTH_WALL[1:]
# the Old City's outline (for the district): the wall, then its south-east edge along the
# streets by the Maiden Tower and Aziz Aliyev street
OLD_CITY = WALL_LINE + [(22470.0, 5590.0), (22560.0, 5470.0), (22650.0, 5425.0), (22690.0, 5300.0),
                        (22660.0, 5200.0), (22630.0, 5115.0)]


def in_old_city(x, z):
    return geo.inside(OLD_CITY, x + 0.5, z + 0.5)


# Districts by distance: the Belle Epoque centre (the 1880-1914 oil-boom city round the
# Old City and up to the streets of turns 2 to 8), Soviet blocks beyond, towers at the east.
CENTRE_BOX = (22100, 4200, 23760, 5350)


def in_centre(x, z):
    return CENTRE_BOX[0] <= x <= CENTRE_BOX[2] and CENTRE_BOX[1] <= z <= CENTRE_BOX[3]


# -- buildings -------------------------------------------------------------------------------

LANDMARKS = {
    ("way", 299418016): "maiden",          # the Maiden Tower (Qiz Qalasi)
    ("way", 152809510): "govhouse",        # the Government House (Hokumet Evi)
    ("way", 152190848): "philharmonic",
    ("way", 822375068): "pits",            # the pit building (a carport on the map)
    ("way", 253082269): "carpet",          # the Carpet Museum, a rolled carpet
    ("way", 299450765): "mosque",          # the Shah Mosque (Shirvanshahs)
    ("way", 299418024): "mosque",          # Juma Mosque
    ("way", 299418023): "mosque",          # Seyid Murtuza Mosque
    ("way", 1325630834): "mosque",         # Khidir Mosque
    ("way", 174900792): "mosque",          # Taza Pir Mosque
    ("way", 299450764): "tomb",            # Tomb of the Shirvanshahs' family
    ("way", 1311487146): "tomb",           # Tomb of Seyid Yahya Bakuvi (the round mausoleum)
    ("way", 1311487144): "divankhana",
    ("way", 1067699501): "glasstower",     # Crescent City Tower 1
    ("way", 901738189): "crescent",        # the Crescent Hotel, the half moon
    ("way", 253081850): "flame",           # Flame Towers 1 (181.8 m)
    ("way", 253082095): "flame",           # Flame Towers 2 (164.6 m)
    ("way", 253081914): "flame",           # Flame Towers 3 (160.8 m)
    ("way", 153128834): "glasstower",      # JW Marriott
    ("way", 152192792): "glasstower",      # Hilton
}
SKIP = {("way", 418164347)}  # the Maiden Tower's part: the landmark carries its 29.5 m
# the north wall's two thin "buildings" are the wall itself: built by landmarks.py
WALL_BUILDINGS = {("way", 1502989778), ("way", 1502989779)}
HEIGHT_OVERRIDE = {("way", 299418016): 29.5}


class Building:
    def __init__(self, f, cells, kind):
        self.f, self.id, self.tags = f, f["id"], f["tags"]
        self.key = (f["kind"], f["id"])
        self.name = self.tags.get("name:en") or self.tags.get("name", "")
        self.cells = cells
        self.kind = kind
        xs = [c[0] for c in cells]
        zs = [c[1] for c in cells]
        self.bbox = (min(xs), min(zs), max(xs), max(zs))
        self.centre = (sum(xs) / len(xs), sum(zs) / len(zs))
        self.height_m, self.levels = self._height()
        self.old = in_old_city(*self.centre)

    def _height(self):
        t = self.tags
        h = HEIGHT_OVERRIDE.get(self.key) or geo.metres(t.get("height"))
        lv = geo.metres(t.get("building:levels"))
        return h, lv


def cells_of(f):
    if f["kind"] == "way":
        if not f.get("points") or f["points"][0] != f["points"][-1]:
            return set()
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


_ALL = None


def load():
    """Every building footprint inside the area. Building parts stand on their own with
    their own heights and take their cells from the building they belong to."""
    global _ALL
    if _ALL is not None:
        return _ALL
    parts, whole = [], []
    for f in OSM:
        t = f["tags"]
        key = (f["kind"], f["id"])
        if key in SKIP or key in WALL_BUILDINGS:
            continue
        if "building:part" in t and "building" not in t:
            if t["building:part"] in ("no",):
                continue
            target = parts
        elif "building" in t:
            if t.get("building") in ("no", "construction", "ruins"):
                continue
            target = whole
        else:
            continue
        cells = {c for c in cells_of(f) if in_box(*c)}
        if len(cells) < 4:
            continue
        kind = LANDMARKS.get(key, "building")
        if t.get("building") == "roof" or t.get("building") == "carport" and kind == "building":
            kind = "canopy"
        target.append(Building(f, cells, kind))
    taken = set()
    for p in parts:
        taken |= p.cells
    out = list(parts)
    for b in whole:
        if b.kind == "building" or b.kind == "canopy":
            b.cells = b.cells - taken
            if len(b.cells) < 4:
                continue
            xs = [c[0] for c in b.cells]
            zs = [c[1] for c in b.cells]
            b.bbox = (min(xs), min(zs), max(xs), max(zs))
        out.append(b)
    _ALL = out
    return out


if __name__ == "__main__":
    from collections import Counter
    bs = load()
    print(len(bs), Counter(b.kind for b in bs), sum(len(b.cells) for b in bs), "cells",
          sum(b.old for b in bs), "in the Old City")
    k = keepout()
    cut = sum(len(b.cells & k) for b in bs)
    print("cells in the keep-out:", cut, "of", sum(len(b.cells) for b in bs))
    for b in bs:
        if b.kind != "building":
            print(b.key, b.kind, b.name, len(b.cells), b.bbox, b.height_m, b.levels)
