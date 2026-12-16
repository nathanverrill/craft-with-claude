"""Monza buildings: the plan as data (keralis). Run from app/.

Purpose: the buildings of the Autodromo Nazionale Monza inside the royal park, at
real size: the race buildings along the main straight (the pit building with the
podium out over the pit lane, the paddock, the hospitality building, the medical
centre, the main grandstand and every other stand round the lap, the two old
timing towers) and the park's own buildings inside the box (the cascine Costa
Alta and Costa Bassa, the Molini di San Giorgio, Villa Segramora, the Serraglio
dei cervi), plus the edge of Monza, Biassono and Vedano where the box takes them.

Space budget (the big pieces, placed before the rest): the Palazzina Box (230 m
long) with the Podio over the pit lane; Paddock 1 behind it, filled with the
teams' trucks and motorhomes; the Hospitality Building and Centro Medico; the
Tribuna Centrale facing the pits; 43 stands round the lap; the two towers; the
cascine in their yards. Everything else is the OSM footprints.

Approach: organic. The plan is the real place: OSM footprints, heights from tags
(levels x 3 m) or by kind, roofs Lombard (terracotta, hipped) except the race
buildings (flat, white, glass). The main route is the main straight: density
rises from the Parabolica's stands up past the Tribuna Centrale to the pit
building and podium, the one skyline structure; the towers stay below nothing
(they are the two tall marks at each end of the straight).

Focal point: the podium's disc over the pit lane, seen down the main straight
from the Parabolica; the Tribuna Centrale's roof closes the view across the
straight from the pits.
"""
import json
import math
from pathlib import Path

from bridge import geo

HERE = Path(__file__).resolve().parent
APP = HERE.parents[2]
F = json.load(open(APP / "builds/monza/frame.json"))
FRAME = geo.Frame(F["lat0"], F["lon0"], F["scale"], F["x0"], F["z0"], F["y0"], F["base"])
SCALE = F["scale"]
OSM = json.load(open(APP / "out/geo/monza.osm.json"))["features"]
TERRAIN = json.load(open(APP / "out/geo/monza.terrain.json"))
LAP_PTS = json.load(open(APP / "out/geo/monza.lap_points.json"))
BY_ID = {(f["kind"], f["id"]): f for f in OSM}
BOX = F["world_box"]
TILE = F["tile"]
TX0, TZ0 = BOX[0], BOX[1]
TOP_Y = 316
START = (F["main_straight_start"][0], F["main_straight_start"][2])
CASINO_SQ = (0, 0)  # unused here (Monaco's Belle Epoque square)


def blocks(metres):
    return metres / SCALE


def latlon(x, z):
    return (FRAME.lat0 - (z + 0.5 - FRAME.z0) * SCALE / geo.M_PER_DEG,
            FRAME.lon0 + (x + 0.5 - FRAME.x0) * SCALE / FRAME.east)


def in_box(x, z):
    return BOX[0] <= x <= BOX[2] and BOX[1] <= z <= BOX[3]


def tile_of(x, z):
    return (x - TX0) // TILE, (z - TZ0) // TILE


def ground_m(x, z):
    return geo.ground_at(TERRAIN, *latlon(x, z))


def ground_y(x, z):
    return FRAME.y(ground_m(x, z))


# -- the lap, the pit lane, the other raceways: the keep-out ------------------------------

LAP_RADIUS = blocks(7.0 + 5.0)  # half the track (about 14 m wide) plus the 5 m the brief keeps clear
PIT_RADIUS = blocks(6.0)        # the pit lane: fast lane and working lane
RACE_RADIUS = blocks(7.0)       # the banking and the other raceways (rage's corridor)
PIT_WAY = 38168747


def _xz(lat, lon):
    return (FRAME.x0 + (lon - FRAME.lon0) * FRAME.east / SCALE, FRAME.z0 - (lat - FRAME.lat0) * geo.M_PER_DEG / SCALE)


def _dense(pts, closed=False):
    xs = [_xz(*p) for p in pts]
    if closed:
        xs.append(xs[0])
    out = []
    for (x1, z1), (x2, z2) in zip(xs, xs[1:]):
        n = max(1, int(math.hypot(x2 - x1, z2 - z1) * 2))
        for k in range(n):
            out.append((x1 + (x2 - x1) * k / n, z1 + (z2 - z1) * k / n))
    if xs and not closed:
        out.append(xs[-1])
    return out


LAP_LINE = _dense(LAP_PTS, True)
PIT_LINE = _dense(BY_ID[("way", PIT_WAY)]["points"])
RACE_LINES = [_dense(f["points"]) for f in OSM if f["kind"] == "way" and f["tags"].get("highway") == "raceway"
              and f.get("points") and f["id"] != PIT_WAY and f["tags"].get("historic") != "ruins"]


def _band(line, r):
    out = set()
    ri = math.ceil(r) + 1
    for x, z in line:
        for dx in range(-ri, ri + 1):
            for dz in range(-ri, ri + 1):
                cx, cz = math.floor(x) + dx, math.floor(z) + dz
                if (cx + 0.5 - x) ** 2 + (cz + 0.5 - z) ** 2 <= r * r:
                    out.add((cx, cz))
    return out


_KEEP = None


def keepout():
    """Columns nothing of ours may stand on from the ground up."""
    global _KEEP
    if _KEEP is None:
        k = _band(LAP_LINE, LAP_RADIUS) | _band(PIT_LINE, PIT_RADIUS)
        for line in RACE_LINES:
            k |= _band(line, RACE_RADIUS)
        _KEEP = k
    return _KEEP


def over_track(x, z):
    return None  # nothing of ours stands on the track; the podium is lifted over it (landmarks)


def rage():
    return {}, {}


ROAD_KINDS = ("primary", "secondary", "tertiary", "unclassified", "residential", "service", "trunk",
              "living_street", "pedestrian", "primary_link", "secondary_link", "tertiary_link", "track",
              "footway", "path")
ROAD_LINES = [(f["tags"].get("highway"), _dense(f["points"])) for f in OSM
              if f["kind"] == "way" and f["tags"].get("highway") in ROAD_KINDS and f.get("points")
              and f["tags"].get("tunnel") != "yes" and f["tags"].get("layer") not in ("-1", "1")]
PASSAGES = [_dense(f["points"]) for f in OSM if f["kind"] == "way" and f.get("points") and
            (f["tags"].get("tunnel") == "building_passage" or
             (f["tags"].get("covered") == "yes" and "highway" in f["tags"] and f["tags"]["highway"] != "raceway"))]


def road_cells():
    out = set()
    for _, line in ROAD_LINES:
        for x, z in line[::2]:
            out.add((math.floor(x), math.floor(z)))
    return out


def nearest_on(lines, x, z):
    """(distance, (px, pz)) to the nearest point of any of the lines."""
    best, bp = 1e18, None
    for line in lines:
        for px, pz in line[::2]:
            d = (px - x) ** 2 + (pz - z) ** 2
            if d < best:
                best, bp = d, (px, pz)
    return math.sqrt(best), bp


# -- buildings ---------------------------------------------------------------------------------

LANDMARKS = {
    ("way", 34404652): "pits",          # Palazzina Box
    ("way", 219396377): "podium",       # Podio, over the pit lane
    ("way", 194458105): "hospitality",  # Hospitality Building
    ("way", 194458108): "medical",      # Centro Medico
    ("way", 356500624): "villa",        # Villa Segramora
    ("way", 244271681): "church",
    ("way", 194448513): "church",       # Oratorio di Santa Maria delle Selve
}
TOWERS = {("node", 2396630508): "Torre Nord", ("node", 2396630532): "Torre Sud"}
COVERED_STANDS = {193647796, 34404645, 193647795}  # Centrale, Laterale Destra and Sinistra: roofed
FARM = ("farm", "farm_auxiliary", "barn", "stable", "cowshed")
LOW = ("garage", "garages", "shed", "roof", "transformer_tower", "greenhouse", "service", "kiosk", "hut")
MODERN = ("commercial", "industrial", "warehouse", "retail", "school", "hospital", "public", "stadium",
          "train_station", "kindergarten")

KIND_LEVELS = {"house": 2, "detached": 2, "residential": 3, "apartments": 5, "terrace": 3, "yes": 2,
               "farm": 2, "farm_auxiliary": 2, "villa": 3, "commercial": 3, "school": 3, "industrial": 3,
               "warehouse": 3, "retail": 2, "public": 2, "chapel": 2, "church": 4, "hospital": 2,
               "restaurant": 2, "kindergarten": 1, "train_station": 2, "stadium": 4, "pavilion": 1}


class Building:
    def __init__(self, f, cells, kind):
        self.f, self.id, self.tags = f, f["id"], f["tags"]
        self.key = (f["kind"], f["id"])
        self.name = self.tags.get("name", "")
        self.cells = cells
        self.kind = kind
        xs = [c[0] for c in cells]
        zs = [c[1] for c in cells]
        self.bbox = (min(xs), min(zs), max(xs), max(zs))
        self.centre = (sum(xs) / len(xs), sum(zs) / len(zs))
        self.colour = None
        bt = self.tags.get("building", "yes")
        lv = self.tags.get("building:levels")
        try:
            levels = float(lv)
        except (TypeError, ValueError):
            levels = None
        h = self.tags.get("height")
        try:
            h = float(str(h).split()[0])
        except (TypeError, ValueError):
            h = None
        if h is None:
            if bt in LOW:
                h = 3.5 if levels is None else 3.0 * levels + 0.5
            else:
                if levels is None:
                    levels = KIND_LEVELS.get(bt, 2)
                    if bt in ("yes", "residential") and len(cells) > 600:
                        levels = 4  # a block of flats on the town edge
                h = 3.0 * levels + 1.0
        self.eave_m = h
        self.btype = bt


def _cells(f):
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
    """Every building footprint inside the area, with its kind."""
    global _ALL
    if _ALL is not None:
        return _ALL
    out = []
    for f in OSM:
        t = f["tags"]
        if "building" not in t or t.get("building") in ("no", "construction", "roof"):
            continue
        cells = {c for c in _cells(f) if in_box(*c)}
        if len(cells) < 4:
            continue
        kind = LANDMARKS.get((f["kind"], f["id"]))
        if kind is None:
            bt = t["building"]
            if bt == "grandstand":
                kind = "stand"
            elif bt in FARM or "Cascina" in t.get("name", "") or "Serraglio" in t.get("name", ""):
                kind = "farm"
            elif bt in LOW:
                kind = "low"
            elif bt in MODERN:
                kind = "modern"
            elif bt == "tower":
                kind = "low"
            else:
                kind = "building"
        out.append(Building(f, cells, kind))
    _ALL = out
    return out


if __name__ == "__main__":
    from collections import Counter
    bs = load()
    print(len(bs), Counter(b.kind for b in bs), sum(len(b.cells) for b in bs), "cells", len(keepout()), "keep-out")
    for b in bs:
        if b.kind != "building" and b.name:
            print(b.key, b.kind, b.name, len(b.cells), b.bbox, b.eave_m)
