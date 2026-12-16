"""Silverstone buildings: the plan as data (zonex). Run from app/.

The look, in one sentence: Silverstone in white, silver and graphite - long low
pale masses under bands of dark glass, every edge drawn in a sharp dark line, a
touch of racing green, and the Wing's silver wave over all of it.

Blocks with fixed roles:
  mass    white_concrete (texture: smooth_quartz, calcite; light grey at the foot)
  edge    polished_deepslate and gray_stained_glass: parapets, corners, floor lines,
          the Wing's leading edge
  accent  green_concrete (British racing green, the BRDC's colour): the Wing's end
          cores, the stands' end walls, the clubhouse band. Under a tenth of the surface.

Focal point: the Silverstone Wing, 390 m of pit and paddock building beside the
Hamilton Straight, its roof a silver wave rising from 16 m at the paddock end to
the 30 m wing tip over the start line. Everything else stays low and long so it
reads huge: stands under 15 m, the old National pits two storeys, the WW2 hangar
(the Silverstone Museum) one tall storey, farms and the tech park's sheds at
ordinary size round the edges give it scale.

Symmetry: the real Wing is not symmetric along its length, so the method's
symmetry is kept where the real place allows it - every repeated element (garage
bay, stand section, mullion rhythm) is designed once and repeated, and each
building's two ends carry the same accent.

Scale: 1 block = 1 m, real size. zOnex's proportions kept by ratio: 1-thick
outlines on everything (no wall here is a megabase wall), the accent held to the
ends, gradients on the big roofs (the Wing, the hangar) only.

Every building, building:part and stand (building=grandstand, leisure=bleachers)
in the map inside the area. Heights from the map where it has them (the Wing's
parts, the Hilton's levels, the bridge); otherwise guessed per kind from the
aerial photos (logged in f1_issues.md).
"""
import json
import math
import struct
from pathlib import Path

from bridge import geo

HERE = Path(__file__).resolve().parent
APP = HERE.parents[2]
F = json.load(open(APP / "builds/silverstone/frame.json"))
FRAME = geo.Frame(F["lat0"], F["lon0"], F["scale"], F["x0"], F["z0"], F["y0"], F["base"])
SCALE = F["scale"]
OSM = json.load(open(APP / "out/geo/silverstone.osm.json"))["features"]
TERRAIN = json.load(open(APP / "out/geo/silverstone.terrain.json"))
LAP_IDS = json.load(open(APP / "out/geo/silverstone.lap.json"))
LAP_PTS = json.load(open(APP / "out/geo/silverstone.lap_points.json"))
PHOTOS = json.load(open(APP / "out/geo/silverstone.esri.z18.json"))
BY_ID = {f["id"]: f for f in OSM if f["kind"] == "way"}
BOX = F["world_box"]
TILE = F["tile"]
TX0, TZ0 = BOX[0], BOX[1]
TOP_Y = 316
START = (F["main_straight_start"][0], F["main_straight_start"][2])


def blocks(metres):
    return metres / SCALE


def latlon(x, z):
    return (FRAME.lat0 - (z + 0.5 - FRAME.z0) * SCALE / geo.M_PER_DEG,
            FRAME.lon0 + (x + 0.5 - FRAME.x0) * SCALE / FRAME.east)


def real_y(x, z):
    """The ground's height as a float block y (the ground builder's own rule)."""
    lat, lon = latlon(x, z)
    return FRAME.y0 + (geo.ground_at(TERRAIN, lat, lon) - FRAME.base) / FRAME.vscale


def ground_y(x, z):
    return math.floor(real_y(x, z) + 0.5)


def tile_of(x, z):
    return (x - TX0) // TILE, (z - TZ0) // TILE


def in_box(x, z):
    return BOX[0] <= x <= BOX[2] and BOX[1] <= z <= BOX[3]


# -- photographs: mean colour over a footprint (a guide, never placed) ----------------

BMP = Path("/private/tmp/claude-501/s/234164386831/scratchpad/bmp_silverstone")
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
    if n < 4:
        return None
    c = tuple(v / n for v in acc)
    # cloud: the photos have cloud over the old pits; a bright, flat, greenish-white mean is cloud
    if min(c) > 170 and max(c) - min(c) < 30:
        return None
    return c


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
        return "green" if g > b * 1.1 else "blue"
    if r > 150 and g > 130 and b < g * 0.75:
        return "yellow"
    if r > g * 1.5 and r > 120:
        return "red" if g < r * 0.55 else "orange"
    return "brown"


# -- the track: keep-out ---------------------------------------------------------------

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
    return out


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


LAP_LINE = _dense(LAP_PTS, True)
LAP_CELLS = sorted({(math.floor(x), math.floor(z)) for x, z in LAP_LINE[::2]})
PIT_WAY = 227902927
RACEWAYS = [f for f in OSM if f["kind"] == "way" and f["tags"].get("highway") == "raceway" and f.get("points")]
PIT_LINE = _dense(BY_ID[PIT_WAY]["points"]) if PIT_WAY in BY_ID else []
LAP_HALF = blocks(8.0)  # Silverstone's lap is 15-18 m wide
ROADS = [geo.line(FRAME, f["points"]) for f in OSM if f["kind"] == "way" and f.get("points") and
         f["tags"].get("highway") in ("primary", "secondary", "tertiary", "unclassified", "residential",
                                      "service", "trunk", "track")]
ROAD = [c for cs in ROADS for c in cs[::2]]

_RAGE = None
_RAGE_MTIME = [None]
RAGE_PLAN = APP / "builds/silverstone/track/plan.pickle"


def rage_surface():
    """rage's planned track surface {col: ...}, or {} before it exists; reloaded when it changes."""
    global _RAGE, _KEEP
    try:
        m = RAGE_PLAN.stat().st_mtime
    except OSError:
        m = None
    if _RAGE is None or m != _RAGE_MTIME[0]:
        _RAGE_MTIME[0] = m
        _KEEP = None
        _RAGE = {}
        if m is not None:
            import pickle
            import sys
            try:
                sys.path.insert(0, str(RAGE_PLAN.parent))
                import plan as _rp  # noqa: F401  (the pickle's class)
                _RAGE = dict(pickle.loads(RAGE_PLAN.read_bytes()).surf)
            except Exception as e:
                print("no track plan:", e)
            finally:
                if str(RAGE_PLAN.parent) in sys.path:
                    sys.path.remove(str(RAGE_PLAN.parent))
                sys.modules.pop("plan", None)
    return _RAGE


_KEEP = None
_LAPB = []


def lap_band(extra=0.0):
    """Cells of the lap's own surface (plus `extra` metres each side)."""
    for e, cells in _LAPB:
        if e == extra:
            return cells
    cells = _band(LAP_LINE, LAP_HALF + blocks(extra))
    _LAPB.append((extra, cells))
    return cells


def keepout_bands():
    """The lap and 5 m beyond its edges, the pit lane, and every other racing surface with a kerb."""
    global _KEEP
    if _KEEP is None:
        lap = set(LAP_IDS)
        k = _band(LAP_LINE, LAP_HALF + blocks(5.0)) | _band(PIT_LINE, blocks(6.5))
        for f in RACEWAYS:
            if f["id"] in lap or f["id"] == PIT_WAY:
                continue
            w = geo.metres(f["tags"].get("width"))
            r = (w / 2 if w else 3.0 if f["tags"].get("sport") == "karting" else 5.0) + 1.0
            k |= _band(_dense(f["points"]), blocks(r))
        _KEEP = k
    return _KEEP


def nearest(cells, x, z):
    best, bd = None, 1e18
    for c in cells:
        d = (c[0] - x) ** 2 + (c[1] - z) ** 2
        if d < bd:
            best, bd = c, d
    return best, math.sqrt(bd)


# -- classification ----------------------------------------------------------------------

WING = 227332429
HOTEL = 227342443
MUSEUM = 437429280
CLUBHOUSE = 360603862
OLD_PITS = {4859937, 4859939}  # the National pits' garage rows between Woodcote and Copse
STAND_NAMES = {"Club A", "Club B", "Vale", "Stowe A", "Stowe B", "Stowe C", "Village A"}
COVERED = {"Abbey", "Becketts", "Hamilton Straight A", "Luffield", "Woodcote A", "Woodcote B", "Club B",
           "International Paddock", "Copse A", "National Pit Straight", "Village A"}
EXPERIENCE = {169852619, 359423684, 436789622, 437085862}  # the Experience Centre, Porsche, Stowe Complex, visitor centre


def classify(f, area, dist):
    t = f["tags"]
    b = t.get("building") or t.get("building:part")
    name = t.get("name", "")
    fid = f["id"]
    if fid == MUSEUM:
        return "hangar"
    if fid == CLUBHOUSE:
        return "clubhouse"
    if fid in OLD_PITS:
        return "oldpits"
    if b == "bridge":
        return "bridge"
    if t.get("leisure") == "bleachers" or b == "grandstand" or name in STAND_NAMES:
        return "stand"
    if b == "roof":
        return "canopy"
    if t.get("tourism") == "hotel" or b == "hotel":
        return "hotel"
    if fid in EXPERIENCE or b == "school":
        return "modern"
    if b in ("barn", "farm_auxiliary", "stable", "cowshed"):
        return "barn"
    if b in ("house", "detached", "farm", "residential", "bungalow") or "Farm" in name:
        return "house"
    if b in ("garage", "garages") and area < 400:
        return "shed"
    if b in ("industrial", "warehouse") or (area > 1500 and dist > 60):
        return "factory"
    if b in ("commercial", "office", "transportation") or name or (dist < 200 and area > 60):
        return "modern"
    if area < 40:
        return "shed"
    if dist > 400 and area < 600:
        return "house"
    return "factory" if area > 900 else "modern"


class Building:
    def __init__(self, f, cells, kind, dist):
        self.f, self.id, self.tags = f, f["id"], f["tags"]
        self.key = ("w", f["id"])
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
        self.parts = []  # for the Wing: its building:part members
        self.pad = None  # floor block y (the ground builder's pad); set in load()
        self.covered = False
        self._colour = False

    def uv(self, x, z):
        ax, az = self.axis
        dx, dz = x - self.centre[0], z - self.centre[1]
        return dx * ax + dz * az, dx * -az + dz * ax

    @property
    def colour(self):
        if self._colour is False:
            c = mean_colour(self.cells)
            self._colour = hue_name(c) if c else None
        return self._colour


def _cells(f):
    if f["kind"] == "way":
        if not f.get("points") or len(f["points"]) < 4 or f["points"][0] != f["points"][-1]:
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


def pad_of(cells):
    """The ground builder levels each footprint at floor(min ground + 0.5)."""
    return math.floor(min(real_y(*c) for c in cells) + 0.5)


_ALL = None


def load():
    """Every building, part and stand inside the area, classified. A building whose parts
    cover most of it is replaced by its parts (the Wing, the Hilton); roof parts over a stand
    make the stand covered."""
    global _ALL
    if _ALL is not None:
        return _ALL
    track = LAP_CELLS[::3]
    raw = []
    for f in OSM:
        t = f["tags"]
        if not ("building" in t or "building:part" in t or t.get("leisure") == "bleachers"):
            continue
        if t.get("building") in ("no", "construction"):
            continue
        cells = {c for c in _cells(f) if in_box(*c)}
        if len(cells) < 4:
            continue
        raw.append((f, cells))
    parts = [(f, c) for f, c in raw if "building:part" in f["tags"] and "building" not in f["tags"]]
    whole = [(f, c) for f, c in raw if not ("building:part" in f["tags"] and "building" not in f["tags"])]
    out = []
    stands = []
    for f, cells in whole:
        xs = [c[0] for c in cells]
        zs = [c[1] for c in cells]
        cx, cz = sum(xs) / len(xs), sum(zs) / len(zs)
        _, dist = nearest(track, cx, cz)
        kind = classify(f, len(cells), dist)
        if f["id"] == WING:
            kind = "wing"
        if kind not in ("wing", "stand") and (f["tags"].get("level") or f["tags"].get("layer")) and cells & lap_band():
            kind = "bridge"  # a raised building over the lap (507977621 near Maggotts, 507976158 over the National Pit Straight)
        b = Building(f, cells, kind, dist)
        b.pad = pad_of(cells)
        mine = [(pf, pc) for pf, pc in parts if len(pc & cells) > 0.6 * len(pc)]
        if kind == "stand":
            stands.append(b)
            if f["tags"].get("roof:shape") or b.name in COVERED:
                b.covered = True
        if kind == "wing":
            b.parts = [Building(pf, pc, "wingpart", dist) for pf, pc in mine]
            for p in b.parts:
                p.pad = b.pad
            out.append(b)
            continue
        if mine and kind != "stand":
            covered = set().union(*(pc for _, pc in mine))
            if len(covered & cells) > 0.8 * len(cells):
                for pf, pc in mine:
                    if pf["tags"].get("building:part") in ("roof", "grandstand"):
                        continue
                    p = Building(pf, pc & cells, kind, dist)
                    p.parent = b
                    p.pad = b.pad
                    out.append(p)
                continue
        out.append(b)
    # roof parts over stands: the stand is covered; leftover roof parts are canopies
    for pf, pc in parts:
        host = [b for b in stands if len(pc & b.cells) > 0.5 * len(pc)]
        if host:
            for b in host:
                b.covered = True
            continue
        if any(len(pc & b.cells) > 0.6 * len(pc) for b in out if b.kind != "stand") or \
                any(pc and len(pc & w.cells) > 0.6 * len(pc) for w in out if w.kind == "wing"):
            continue  # already in its building
    # the farms: the unnamed buildings round BRDC Farm and the outlying farmhouses are farm buildings
    farms = [b for b in out if "Farm" in b.name or b.kind in ("barn",)]
    for b in out:
        if b.kind in ("modern", "factory", "shed") and not b.name and \
                any(math.hypot(b.centre[0] - f.centre[0], b.centre[1] - f.centre[1]) < 70 for f in farms):
            b.kind = "barn" if len(b.cells) > 150 else "shed"
    _ALL = out
    return out


if __name__ == "__main__":
    from collections import Counter
    bs = load()
    print(len(bs), Counter(b.kind for b in bs), sum(len(b.cells) for b in bs), "cells")
    for b in bs:
        if b.kind not in ("house", "shed", "factory") or b.name:
            print(b.id, b.kind, b.name, len(b.cells), b.bbox, f"{b.dist:.0f}m", b.colour,
                  "covered" if b.covered else "", len(b.parts) or "")
