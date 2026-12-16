"""Monaco buildings: the plan as data (keralis). Run from app/.

Purpose: Monte Carlo and Monaco-Ville around the Circuit de Monaco, at real size,
reading as a dense Riviera city at first sight.

Space budget (the big pieces, placed before the housing): Casino Square (the
Casino and Opera, the Hotel de Paris, the Cafe de Paris, the Hermitage), the
Fairmont over the tunnel, the swimming-pool complex, the pit building and the
race-week grandstands on the harbour, the Yacht Club, the yachts in Port
Hercule, Sainte Devote chapel, the Prince's Palace and the Oceanographic Museum
on the Rock. The housing is every other OSM footprint.

Approach: organic. The plan is the real city: OSM footprints, heights and roof
shapes from the IGN laser scan (surface minus ground, 1 m), so the street
hierarchy is the real one. The main route is the lap: density rises from the
harbour front up Avenue d'Ostende and Beaux-Arts to Casino Square; the towers
stand inland and east (Larvotto) and the old town stays low on the Rock.

Focal point: the Casino's twin-towered facade closing Casino Square, seen up
the hill from Sainte Devote and Beau Rivage; the Palace closes the view across
the harbour from the pits.

Everything in metres goes through geo.Frame and F["scale"].
"""
import json
import math
import struct
from pathlib import Path

from bridge import geo

HERE = Path(__file__).resolve().parent
APP = HERE.parents[2]
F = json.load(open(APP / "builds/monaco/frame.json"))
FRAME = geo.Frame(F["lat0"], F["lon0"], F["scale"], F["x0"], F["z0"], F["y0"], F["base"])
SCALE = F["scale"]
OSM = json.load(open(APP / "out/geo/monaco.osm.json"))["features"]
GROUND = json.load(open(APP / "out/geo/monaco.ign_ground.json"))
SURFACE = json.load(open(APP / "out/geo/monaco.ign_surface.json"))
LAP_IDS = json.load(open(APP / "out/geo/monaco.lap.json"))
LAP_PTS = json.load(open(APP / "out/geo/monaco.lap_points.json"))
PHOTOS = json.load(open(APP / "out/geo/monaco.ign.z18.json"))
BY_ID = {(f["kind"], f["id"]): f for f in OSM}
BOX = F["world_box"]
TILE = F["tile"]
TX0, TZ0 = BOX[0], BOX[1]
TOP_Y = 318  # the world's top is 319
START = (F["main_straight_start"][0], F["main_straight_start"][2])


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


def _sample(grid, x, z):
    s, w, n, e = grid["bbox"]
    cols, rows = grid["size"]
    lat, lon = latlon(x, z)
    i = int((lon - w) / (e - w) * cols)
    j = int((n - lat) / (n - s) * rows)
    if not (0 <= i < cols and 0 <= j < rows):
        return None
    v = grid["heights"][j][i]
    if v is None or v < -1:
        return None
    return v


def ground_m(x, z):
    v = _sample(GROUND, x, z)
    return 0.0 if v is None else max(0.0, v)


def surface_m(x, z):
    return _sample(SURFACE, x, z)


def y_of(metres):
    """World y of the block whose top is `metres` above sea (y 63 is 0 to 1 m)."""
    return min(TOP_Y, FRAME.y(metres) - 1) if metres > 0.5 else 62


def ground_y(x, z):
    """The top block of the real ground (the frame's rule: y = 63 + metres)."""
    return FRAME.y(ground_m(x, z))


# -- photographs: a mean colour over a footprint (a guide, never placed) ---------------

BMP = Path("/private/tmp/claude-501/s/234164386831/scratchpad/bmp_monaco")
_img = {}
_BY_XY = {(t["x"], t["y"]): t for t in PHOTOS["tiles"]}


def _load(file):
    if file not in _img:
        p = BMP / (Path(file).stem + ".bmp")
        if not p.exists():
            _img[file] = None
            return None
        data = p.read_bytes()
        off = struct.unpack("<I", data[10:14])[0]
        w, h = struct.unpack("<ii", data[18:26])
        bpp = struct.unpack("<H", data[28:30])[0] // 8
        td = h < 0
        h = abs(h)
        row = (w * bpp + 3) & ~3
        _img[file] = (data, off, w, h, bpp, row, td)
    return _img[file]


def photo_rgb(x, z):
    lat, lon = latlon(x, z)
    n = 2 ** PHOTOS["zoom"]
    fx = (lon + 180) / 360 * n
    fy = (1 - math.log(math.tan(math.pi / 4 + math.radians(lat) / 2)) / math.pi) / 2 * n
    t = _BY_XY.get((int(fx), int(fy)))
    if not t:
        return None
    im = _load(t["file"])
    if not im:
        return None
    data, off, w, h, bpp, row, td = im
    px, py = min(w - 1, int((fx - int(fx)) * w)), min(h - 1, int((fy - int(fy)) * h))
    rr = py if td else h - 1 - py
    i = off + rr * row + px * bpp
    return data[i + 2], data[i + 1], data[i]


def mean_colour(cells):
    cs = [c for c in cells if all((c[0] + dx, c[1] + dz) in cells for dx in (-2, 2) for dz in (-2, 2))] or list(cells)
    acc, n = [0, 0, 0], 0
    for c in cs[:: max(1, len(cs) // 300)]:
        p = photo_rgb(*c)
        if p:
            for k in range(3):
                acc[k] += p[k]
            n += 1
    return tuple(v / n for v in acc) if n >= 4 else None


def hue_name(c):
    r, g, b = c
    mx, mn = max(c), min(c)
    sat = (mx - mn) / (mx + 1)
    lum = 0.3 * r + 0.59 * g + 0.11 * b
    if sat < 0.16 or mx - mn < 22:
        return "white" if lum > 185 else "light" if lum > 140 else "grey" if lum > 85 else "dark"
    if b >= r and b >= g * 0.95:
        return "blue"
    if g >= r and g > b:
        return "green"
    if r > 150 and g > 130 and b < g * 0.75:
        return "yellow"
    if r > g * 1.25 and r > 110:
        return "red" if g < r * 0.6 else "orange"
    return "brown"


# -- the lap, the pit lane, the tunnel: the keep-out --------------------------------------

LAP_RADIUS = blocks(7.0)  # half a 10-12 m street plus kerb and armco: rage's corridor
PIT_RADIUS = blocks(5.0)
TUNNEL_WAY = 4230891


def _xz(lat, lon):
    return (FRAME.x0 + (lon - FRAME.lon0) * FRAME.east / SCALE, FRAME.z0 - (lat - FRAME.lat0) * geo.M_PER_DEG / SCALE)


def _dense(pts, closed):
    xs = [_xz(*p) for p in pts]
    if closed:
        xs.append(xs[0])
    out = []
    for (x1, z1), (x2, z2) in zip(xs, xs[1:]):
        n = max(1, int(math.hypot(x2 - x1, z2 - z1) * 2))
        for k in range(n):
            out.append((x1 + (x2 - x1) * k / n, z1 + (z2 - z1) * k / n))
    return out


LAP_LINE = _dense(LAP_PTS, True)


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


def _way_line(wid):
    f = BY_ID.get(("way", wid))
    return _dense(f["points"], False) if f else []


PIT_LINE = _way_line(850261588) + _way_line(1388331347)
TUNNEL_LINE = _way_line(TUNNEL_WAY)

_KEEP = None
_RAGE = None
_RAGE_MTIME = [None]
RAGE_PLAN = APP / "builds/monaco/track/plan.pickle"


def rage():
    """rage's track plan: (surface {col: (y, kind, ...)}, roof {col: top y of its structure
    over a road, e.g. the tunnel roof}), or empty before it exists. Reloaded when it changes."""
    global _RAGE, _KEEP
    try:
        m = RAGE_PLAN.stat().st_mtime
    except OSError:
        m = None
    if _RAGE is None or m != _RAGE_MTIME[0]:
        _RAGE_MTIME[0] = m
        _KEEP = None
        import pickle
        import sys
        surf, roof = {}, {}
        try:
            sys.path.insert(0, str(RAGE_PLAN.parent))
            import plan as _rp  # noqa: F401  (the pickle's class)
            p = pickle.loads(RAGE_PLAN.read_bytes())
            surf = p.surf
            for (x, y, z), blk in p.above.items():
                if (x, z) in surf and y >= surf[x, z][0] + 5 and y > roof.get((x, z), -999):
                    roof[x, z] = y
        except Exception as e:
            print("no track plan:", e)
        finally:
            if str(RAGE_PLAN.parent) in sys.path:
                sys.path.remove(str(RAGE_PLAN.parent))
            sys.modules.pop("plan", None)
        _RAGE = (surf, roof)
    return _RAGE


def keepout():
    """Columns nothing of ours may stand on from the ground up: the lap and pit lane
    corridor (ours, and rage's planned surfaces, sidewalks and slopes)."""
    global _KEEP
    surf, _ = rage()
    if _KEEP is None:
        _KEEP = _band(LAP_LINE, LAP_RADIUS) | _band(PIT_LINE, PIT_RADIUS) | set(surf)
    return _KEEP


def over_track(x, z):
    """Where a building may stand over the corridor (the Fairmont over the tunnel): the
    lowest y it may use, one above rage's roof; None where it may not."""
    _, roof = rage()
    if (x, z) in roof and (x, z) in TUNNEL:  # only the tunnel: bridges, footbridges and the gantry are left alone
        return roof[x, z] + 1
    return None


TUNNEL = _band(TUNNEL_LINE, blocks(9.0))
TUNNEL_END_M = (8.0, 12.0)  # README: scan ground at Portier ~8 m, at the exit ~12 m


def tunnel_road_y(x, z):
    """README: the tunnel road follows a straight grade between its ends."""
    if not TUNNEL_LINE:
        return None
    best, bi = 1e18, 0
    for i, (lx, lz) in enumerate(TUNNEL_LINE):
        d = (lx - x) ** 2 + (lz - z) ** 2
        if d < best:
            best, bi = d, i
    t = bi / max(1, len(TUNNEL_LINE) - 1)
    # the way runs from Portier (east) to the exit (west); check which end is first
    sx, _ = TUNNEL_LINE[0]
    a, b = TUNNEL_END_M if sx > TUNNEL_LINE[-1][0] else TUNNEL_END_M[::-1]
    return FRAME.y(a + (b - a) * t)


ROAD_KINDS = ("primary", "secondary", "tertiary", "unclassified", "residential", "service", "trunk",
              "living_street", "pedestrian", "primary_link", "secondary_link", "tertiary_link")
ROAD_LINES = [(f["tags"].get("highway"), _dense(f["points"], False)) for f in OSM
              if f["kind"] == "way" and f["tags"].get("highway") in ROAD_KINDS and "points" in f
              and f["tags"].get("tunnel") not in ("yes",)]
PASSAGES = [_dense(f["points"], False) for f in OSM if f["kind"] == "way" and "points" in f and
            (f["tags"].get("tunnel") == "building_passage" or
             (f["tags"].get("covered") == "yes" and "highway" in f["tags"]))]


def road_cells():
    out = set()
    for _, line in ROAD_LINES:
        for x, z in line[::2]:
            out.add((math.floor(x), math.floor(z)))
    return out


# -- buildings ---------------------------------------------------------------------------------

LANDMARKS = {
    ("way", 161769674): "casino",
    ("relation", 2093796): "fairmont",
    ("way", 94399398): "chapel",
    ("relation", 8269572): "yachtclub",
    ("relation", 393226): "palace",
    ("way", 23715051): "museum",
}
CASINO_SQ = (2080, 11060)  # Casino Square (the lap passes at x 2060): Belle Epoque around it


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
        self._colour = False

    @property
    def colour(self):
        if self._colour is False:
            c = mean_colour(self.cells)
            self._colour = hue_name(c) if c else None
        return self._colour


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
    """Every building footprint inside the area; landmarks by id. Building parts are
    left to the scan (it already holds their heights)."""
    global _ALL
    if _ALL is not None:
        return _ALL
    out = []
    seen = set()
    for f in OSM:
        t = f["tags"]
        if "building" not in t and (f["kind"], f["id"]) not in LANDMARKS:
            continue
        if t.get("building") in ("no", "construction") and (f["kind"], f["id"]) not in LANDMARKS:
            continue
        cells = {c for c in _cells(f) if in_box(*c)}
        if len(cells) < 4:
            continue
        kind = LANDMARKS.get((f["kind"], f["id"]), "building")
        if t.get("wikidata") == "Q2383600":
            kind = "hermitage"  # the Hotel Hermitage (not named on the map; found by its wikidata and the photos)
        if f["kind"] == "relation" and f["id"] == 8280869:
            kind = "hoteldeparis"
        if f["kind"] == "way" and f["id"] == 157719654:
            kind = "cafedeparis"
        b = Building(f, cells, kind)
        out.append(b)
        seen |= cells
    _ALL = out
    return out


if __name__ == "__main__":
    from collections import Counter
    bs = load()
    print(len(bs), Counter(b.kind for b in bs), sum(len(b.cells) for b in bs), "cells")
    for b in bs:
        if b.kind != "building" or b.name:
            print(b.key, b.kind, b.name, len(b.cells), b.bbox, b.colour)
