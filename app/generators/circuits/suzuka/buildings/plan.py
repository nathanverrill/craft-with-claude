"""Suzuka buildings: the plan as data (zonex). Run from app/.

The look, in one sentence: Suzuka in white and steel under a red-and-white
wheel - long pale masses with sharp dark-glass edges, red accents at their
ends, lit from within at night.

Blocks with fixed roles:
  mass   white_concrete (texture: smooth_quartz, calcite, light grey near the ground)
  edge   dark glass and polished deepslate: window bands, parapet lines, plinths
  accent red_concrete (Suzuka's red): the wheel's spokes and legs, stair cores, gate ends

Focal point: the Ferris wheel at the north end of the main straight, a true
circle 46 m across in a vertical plane, symmetric about its hub, the
tallest thing on the site. Everything else stays low and long so it reads
huge: the pit building at 17 m owns the straight, stands stay under it,
Japanese houses and booths at the edges are 1 or 2 storeys and give scale.

Scale: 1 block = 1 m, real size, so zOnex's proportions are kept by ratio:
1-thick outlines on everything (no wall here is a megabase wall), the accent
held to stair cores and ends, gradients only on the big roofs and the
pit building's long face.

Every building with building=* or building:part=* in the map inside the
area, plus the grandstands (leisure=bleachers), the wheel and the monorail
rides of the amusement park.
"""
import json
import math
import struct
from pathlib import Path

from bridge import geo

HERE = Path(__file__).resolve().parent
APP = HERE.parents[2]
F = json.load(open(APP / "builds/suzuka/frame.json"))
FRAME = geo.Frame(F["lat0"], F["lon0"], F["scale"], F["x0"], F["z0"], F["y0"], F["base"])
OSM = json.load(open(APP / "out/geo/suzuka.osm.json"))["features"]
TERRAIN = json.load(open(APP / "out/geo/suzuka.terrain.json"))
LAP_IDS = json.load(open(APP / "out/geo/suzuka.lap.json"))
PHOTOS = json.load(open(APP / "out/geo/suzuka.gsi.z18.json"))
BY_ID = {f["id"]: f for f in OSM}
BOX = F["world_box"]
TILE = 128
TX0, TZ0 = BOX[0], BOX[1]
START = (F["main_straight_start"][0], F["main_straight_start"][2])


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


# -- photographs: mean colour over a footprint (a guide, never placed as a picture) --

BMP = Path("/private/tmp/claude-501/s/547139830213/scratchpad/bmp_suzuka")
_img = {}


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
        top_down = h < 0
        h = abs(h)
        row = (w * bpp + 3) & ~3
        _img[file] = (data, off, w, h, bpp, row, top_down)
    return _img[file]


def _merc_y(lat):
    return math.log(math.tan(math.pi / 4 + math.radians(lat) / 2))


_BY_XY = {(t["x"], t["y"]): t for t in PHOTOS["tiles"]}


def photo_rgb(x, z):
    lat, lon = latlon(x, z)
    n = 2 ** PHOTOS["zoom"]
    fx = (lon + 180) / 360 * n
    fy = (1 - _merc_y(lat) / math.pi) / 2 * n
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


def mean_colour(cells, inset=True):
    """Mean photo colour over the inner part of a footprint, or None."""
    cs = list(cells)
    if inset:
        inner = [c for c in cs if all((c[0] + dx, c[1] + dz) in cells for dx in (-2, 2) for dz in (-2, 2))]
        cs = inner or cs
    acc, n = [0, 0, 0], 0
    for c in cs[:: max(1, len(cs) // 400)]:
        p = photo_rgb(*c)
        if p:
            for k in range(3):
                acc[k] += p[k]
            n += 1
    return tuple(v / n for v in acc) if n >= 4 else None


def hue_name(c):
    """white, light, grey, dark, blue, green, red, brown, orange, yellow."""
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


# -- the track, for facing and keep-out ---------------------------------------------

def _lines(pred):
    out = []
    for f in OSM:
        if f["kind"] == "way" and pred(f["tags"]):
            out.append((f, geo.line(FRAME, f["points"])))
    return out


RACEWAYS = _lines(lambda t: t.get("highway") == "raceway")
ROADS = _lines(lambda t: t.get("highway") in ("primary", "secondary", "tertiary", "unclassified",
                                               "residential", "service", "trunk"))
LAP_CELLS = [c for i in LAP_IDS for c in geo.line(FRAME, BY_ID[i]["points"])]
PIT_LANE = [cs for f, cs in RACEWAYS if f["tags"].get("name") == "Pit Lane"]


def _half_width(tags):
    w = geo.metres(tags.get("width"))
    if w:
        return w / 2
    if tags.get("sport") == "karting":
        return 3.0
    return 6.0


_RAGE = None
GRASS = 8  # rage's grass kind: a building on its own footprint may stand there


def rage_surface():
    """rage's track plan: column -> (surface y, kind), or {} before it exists."""
    global _RAGE
    if _RAGE is None:
        import pickle
        import sys
        path = APP / "builds/suzuka/track/plan.pickle"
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

PIT = 184422099
COVERED = {"V1", "V2", "VIP"}
# the Mobility Resort amusement park: north-east of the main straight's start
PARK = (46440, 5560, 47180, 6090)
NEAR_TRACK = 150


def in_park(x, z):
    return PARK[0] <= x <= PARK[2] and PARK[1] <= z <= PARK[3]


def classify(f, area, dist, centre):
    t = f["tags"]
    b = t.get("building") or t.get("building:part")
    name = t.get("name", "")
    if f["id"] == PIT:
        return "pit"
    if t.get("leisure") == "bleachers" or t.get("grandstand") == "yes":
        return "stand"
    if t.get("man_made") == "storage_tank":
        return "tank"
    if t.get("man_made") == "tower":
        return "tower"
    if b == "roof":
        return "canopy"
    if t.get("tourism") == "hotel":
        return "hotel"
    if b in ("industrial", "warehouse"):
        return "factory"
    if t.get("amenity") == "toilets":
        return "toilet"
    if t.get("amenity") == "place_of_worship":
        return "chapel"
    if b == "school" or "スポーツ" in name or "テニス" in name or "教育" in name:
        return "modern"
    if in_park(*centre) and t.get("tourism") != "hotel":
        return "ride" if area < 1500 else "modern"
    if name or (dist < NEAR_TRACK and area > 40):
        return "modern" if area > 25 else "shed"
    if area < 30:
        return "shed"
    if area > 700:
        return "factory"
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
        big = 0.5 * (sxx + szz) + math.sqrt(0.25 * (sxx - szz) ** 2 + sxz * sxz)
        small = 0.5 * (sxx + szz) - math.sqrt(0.25 * (sxx - szz) ** 2 + sxz * sxz)
        self.aspect = math.sqrt(big / max(small, 1e-6))
        self.front = None
        self._colour = False

    def uv(self, x, z):
        ax, az = self.axis
        dx, dz = x - self.centre[0], z - self.centre[1]
        return dx * ax + dz * az, dx * -az + dz * ax

    @property
    def colour(self):
        """The roof's hue from the photographs, or None where none cover it."""
        if self._colour is False:
            c = mean_colour(self.cells)
            self._colour = hue_name(c) if c else None
        return self._colour


def load():
    """Every building and stand inside the area, classified, plus the landmarks."""
    track = [c for f, cells in RACEWAYS if f["tags"].get("sport") == "motor" for c in cells[::3]]
    out = []
    for f in OSM:
        t = f["tags"]
        if not ("building" in t or "building:part" in t or t.get("leisure") == "bleachers"
                or (t.get("man_made") == "tower" and f["kind"] == "way")):
            continue
        if f["kind"] == "way":
            if f["points"][0] != f["points"][-1]:
                continue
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
        kind = classify(f, len(cells), dist, (cx, cz))
        out.append(Building(f, cells, kind, dist))
    out += landmarks()
    return out


# -- the landmarks the map leaves out --------------------------------------------------

# The Ferris wheel: in the photograph (tile 230496_103971) its rim is a red and white
# line 57 m long from (46553, 5968) to (46588, 6013), on red lattice legs: hub at its middle.
WHEEL_HUB = (46571, 5991)
WHEEL_R = 23  # rim radius in metres: the rim's top 52 m up, gondolas to 55 m


def _synthetic(fid, name, cells, kind, tags=None):
    f = {"kind": "way", "id": fid, "tags": {"name": name, **(tags or {})}}
    return Building(f, cells, kind, 0.0)


def landmarks():
    out = []
    hx, hz = WHEEL_HUB
    r = WHEEL_R + 6
    cells = {(hx + dx, hz + dz) for dx in range(-r, r + 1) for dz in range(-r, r + 1)
             if abs(dx - dz) <= 14}  # the plane runs along x = z, legs spread 7 each side
    out.append(_synthetic(-3000, "Ferris wheel", cells, "wheel"))
    for f in OSM:
        t = f["tags"]
        if t.get("railway") == "monorail" and t.get("layer") != "-1" and f["kind"] == "way":
            pts = geo.line(FRAME, f["points"])
            pts = [c for c in pts if in_box(*c)]
            if len(pts) > 3:
                b = _synthetic(-4000 - len(out), t.get("name", "monorail"), set(pts), "monorail")
                b.path = pts
                b.bridge = t.get("bridge") == "yes"
                out.append(b)
    return out


if __name__ == "__main__":
    from collections import Counter
    bs = load()
    print(len(bs), Counter(b.kind for b in bs))
    for b in bs:
        if b.kind not in ("house", "shed") or b.name:
            print(b.id, b.kind, b.name, len(b.cells), b.bbox, f"{b.dist:.0f}m", b.colour)
