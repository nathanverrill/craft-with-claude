"""Algarve International Circuit (Portimao) buildings: the plan as data (zonex). Run from app/.

The look, in one sentence: a white circuit set into ochre Algarve hills - long
pale masses with sharp dark-glass edges and a red accent at their ends and
aisles, lit from within, all turned toward the round Torre VIP.

Blocks with fixed roles:
  mass    white_concrete (texture: calcite, smooth_quartz; light grey near the ground)
  edge    dark glass (gray_stained_glass) and polished_deepslate: window bands,
          parapet lines, plinths, the stands' front walls
  accent  red_concrete (the circuit's red): stair cores and glowing strips at the
          ends of every long building, the aisles of every stand

Focal point: the Torre VIP inside the lap, a drum of five floors, radially
symmetric, the one round thing on the site; every lettered stand and the pit
building are long and low, so it reads as the hub.

Symmetry: each long building is one module (a garage bay, a stand bay)
repeated, with matching red ends at both ends; the tower is one sector turned.

Scale by contrast: service sheds, kiosks, solar rows and the kart track stay at
their real, small size round the big masses.

Scale: 1 block = 1 m (F["scale"]), real size. zOnex's proportions kept by ratio:
1-thick outlines everywhere (no wall here is a megabase wall), accent under a
tenth of any face.

Machinery after Monaco's buildings (photo colours, survey, tile grid, put,
compare, done) and zonex's Suzuka code.
"""
import json
import math
import struct
import subprocess
import sys
from pathlib import Path

from bridge import geo

HERE = Path(__file__).resolve().parent
APP = HERE.parents[2]
F = json.load(open(APP / "builds/portimao/frame.json"))
FRAME = geo.Frame(F["lat0"], F["lon0"], F["scale"], F["x0"], F["z0"], F["y0"], F["base"])
S = F["scale"]
OSM = json.load(open(APP / "out/geo/portimao.osm.json"))["features"]
TERRAIN = json.load(open(APP / "out/geo/portimao.terrain.json"))
LAP_IDS = json.load(open(APP / "out/geo/portimao.lap.json"))
PHOTOS = json.load(open(APP / "out/geo/portimao.esri.z18.json"))
BY_ID = {(f["kind"], f["id"]): f for f in OSM}
BOX = F["world_box"]
TILE = F["tile"]
TX0, TZ0 = BOX[0], BOX[1]
NI = (BOX[2] - BOX[0]) // TILE + 1
NJ = (BOX[3] - BOX[1]) // TILE + 1
TOP_Y = 316
HEIGHTS = HERE / "heights"
COLOURS = HERE / "colours.json"


def B(metres):
    """Blocks for a length in metres (at least 1)."""
    return max(1, round(metres / S))


def latlon(x, z):
    return (FRAME.lat0 - (z + 0.5 - FRAME.z0) * S / geo.M_PER_DEG,
            FRAME.lon0 + (x + 0.5 - FRAME.x0) * S / FRAME.east)


def xz(lat, lon):
    return (FRAME.x0 + (lon - FRAME.lon0) * FRAME.east / S, FRAME.z0 - (lat - FRAME.lat0) * geo.M_PER_DEG / S)


def in_box(x, z):
    return BOX[0] <= x <= BOX[2] and BOX[1] <= z <= BOX[3]


def tile_of(x, z):
    return (x - TX0) // TILE, (z - TZ0) // TILE


def tile_range(i, j):
    x0, z0 = TX0 + TILE * i, TZ0 + TILE * j
    return x0, z0, min(x0 + TILE - 1, BOX[2]), min(z0 + TILE - 1, BOX[3])


def terrain_y(x, z):
    return FRAME.y(geo.ground_at(TERRAIN, *latlon(x, z)))


# -- lines: the lap (with its widths), the pit lane, the kart track ------------------

def _dense(pts, hw):
    ps = [xz(*p) for p in pts]
    out = []
    for (x1, z1), (x2, z2) in zip(ps, ps[1:]):
        n = max(1, int(math.hypot(x2 - x1, z2 - z1) * 2))
        for k in range(n):
            out.append((x1 + (x2 - x1) * k / n, z1 + (z2 - z1) * k / n, hw))
    if ps:
        out.append((ps[-1][0], ps[-1][1], hw))
    return out


def _way(wid):
    return BY_ID.get(("way", wid))


LAP = []
for _wid in LAP_IDS:
    _f = _way(_wid)
    LAP += _dense(_f["points"], (geo.metres(_f["tags"].get("width")) or 14.0) / 2 / S)
PIT = _dense(_way(157790380)["points"], 2.5 / S) + _dense(_way(511859459)["points"], 2.5 / S)
KART_IDS = [f["id"] for f in OSM if f["kind"] == "way" and f["tags"].get("highway") == "raceway"
            and f["id"] not in LAP_IDS and f.get("points") and xz(*f["points"][0])[0] < -9330]
KART_HW = 4.0 / S  # no width on the map: 8 m, a usual kart track (logged as a guess)
KART = [p for wid in KART_IDS for p in _dense(_way(wid)["points"], KART_HW)]
OTHER_RACE = [p for f in OSM if f["kind"] == "way" and f["tags"].get("highway") == "raceway"
              and f["id"] not in LAP_IDS and f["id"] not in KART_IDS and f.get("points")
              and f["id"] not in (157790380, 511859459)
              for p in _dense(f["points"], (geo.metres(f["tags"].get("width")) or 14.0) / 2 / S)]


class Near:
    """Nearest point of a dense line, by a bucket hash."""

    def __init__(self, pts, cell=8):
        self.pts, self.cell, self.b = pts, cell, {}
        for k, (x, z, _) in enumerate(pts):
            self.b.setdefault((int(x // cell), int(z // cell)), []).append(k)

    def nearest(self, x, z, reach=6):
        """(distance to the centre line, distance to the edge, point index), or None."""
        cx, cz = int((x + 0.5) // self.cell), int((z + 0.5) // self.cell)
        best = None
        for r in range(reach + 1):
            for dx in range(-r, r + 1):
                for dz in range(-r, r + 1):
                    if max(abs(dx), abs(dz)) != r:
                        continue
                    for k in self.b.get((cx + dx, cz + dz), ()):
                        px, pz, hw = self.pts[k]
                        d = math.hypot(px - x - 0.5, pz - z - 0.5)
                        if best is None or d - hw < best[1]:
                            best = (d, d - hw, k)
            if best is not None and best[0] < (r - 1) * self.cell:
                break
        return best


NEAR_LAP = Near(LAP)
NEAR_PIT = Near(PIT)
NEAR_KART = Near(KART)
NEAR_OTHER = Near(OTHER_RACE)
LAP_CLEAR = 5.0 / S  # nothing within 5 m of the lap's edge
PIT_CLEAR = 3.0 / S  # the pit lane's working lane and wall are rage's


def lap_edge(x, z):
    n = NEAR_LAP.nearest(x, z)
    return n[1] if n else 999.0


def keepout(x, z):
    """True where no building may stand: the lap and 5 m round it, the pit lane and its entry,
    the other raceways of the circuit (service loops)."""
    if lap_edge(x, z) < LAP_CLEAR:
        return True
    n = NEAR_PIT.nearest(x, z, 3)
    if n and n[1] < PIT_CLEAR:
        return True
    n = NEAR_OTHER.nearest(x, z, 3)
    return bool(n and n[1] < 2)


# -- the ground as scar built it: one survey per tile, cached -----------------------

NOT_GROUND = ("air", "leaves", "_log", "_wood", "grass", "fern", "flower", "sapling", "bush", "vine", "snow",
              "leaf_litter", "dandelion", "poppy", "tulip", "orchid", "allium", "bluet", "oxeye", "cornflower",
              "lily", "berry", "petals", "carpet", "torch", "lantern", "kelp", "seagrass", "mushroom", "dripleaf",
              "azalea", "rose", "peony", "lilac", "sunflower", "eyeblossom", "cactus", "sugar_cane", "bamboo",
              "glow_lichen", "beacon", "dead_bush", "wildflowers", "cobweb", "pale_moss_carpet", "firefly")
TREE = ("leaves", "_log", "_wood")


def _tile_yrange(i, j):
    x0, z0, x1, z1 = tile_range(i, j)
    ys = [terrain_y(x, z) for x in range(x0, x1 + 1, 8) for z in range(z0, z1 + 1, 8)]
    return min(ys) - 16, max(ys) + 22


def survey(i, j):
    """Read tile (i, j) with `bridge cube` and cache, per column, the top ground block's y,
    that block, and whether a tree stands there. Never resurveyed (our blocks would count)."""
    path = HEIGHTS / f"{i}_{j}.json"
    if path.exists():
        return
    x0, z0, x1, z1 = tile_range(i, j)
    ylo, yhi = _tile_yrange(i, j)
    w, h, d = x1 - x0 + 1, yhi - ylo + 1, z1 - z0 + 1
    name = f"por-bld-survey-{i}-{j}"
    subprocess.run([sys.executable, "-m", "bridge", "cube", "--at", str(x0 + w // 2), str(ylo), str(z1),
                    "--facing", "north", "--size", str(w), str(h), str(d), "--name", name],
                   check=True, capture_output=True, cwd=APP)
    gpath = APP / "out" / f"{name.replace('-', '_')}.grid.json"
    if not gpath.exists():
        gpath = APP / "out" / f"{name}.grid.json"
    data = json.loads(gpath.read_text(encoding="utf-8"))
    pal = data["palette"]
    top, blk, tree = {}, {}, set()
    for u, layer in enumerate(data["layers"]):
        y = ylo + u
        for f, row in enumerate(layer):
            z = z1 - f
            for k, ch in enumerate(row):
                if ch == " ":
                    continue
                b = pal[ch].removeprefix("minecraft:")
                x = x0 + k
                if any(t in b for t in TREE):
                    tree.add((x, z))
                if b.startswith("water"):
                    if y >= top.get((x, z), -999):
                        top[x, z] = y
                        blk[x, z] = "water"
                elif not any(t in b for t in NOT_GROUND) and y > top.get((x, z), -999):
                    top[x, z] = y
                    blk[x, z] = b
    out = {f"{x},{z}": [top[x, z], blk[x, z], int((x, z) in tree)] for (x, z) in top}
    HEIGHTS.mkdir(exist_ok=True)
    path.write_text(json.dumps(out))
    gpath.unlink(missing_ok=True)


_H = {}


def _heights(i, j):
    if (i, j) not in _H:
        p = HEIGHTS / f"{i}_{j}.json"
        if not p.exists():
            return None
        raw = json.loads(p.read_text())
        _H[i, j] = {tuple(map(int, k.split(","))): v for k, v in raw.items()}
    return _H[i, j]


def ground(x, z):
    """(top ground y, block, tree?) from the survey, or the terrain's y if not surveyed."""
    h = _heights(*tile_of(x, z))
    if h and (x, z) in h:
        return h[x, z]
    return [terrain_y(x, z), "?", 0]


def gy(x, z):
    return ground(x, z)[0]


# -- photo colours (Esri, a guide only: sampled to a colour name, never placed) ------

BMP = Path("/private/tmp/claude-501/s/234164386831/scratchpad/por/bmp")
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


def roof_colour(key, cells):
    """The roof's colour name from the photographs, cached in colours.json (so a rebuild
    without the photos converted gives the same blocks)."""
    try:
        cache = json.loads(COLOURS.read_text())
    except (OSError, ValueError):
        cache = {}
    k = f"{key[0]}{key[1]}"
    if k in cache:
        return cache[k]
    cs = [c for c in cells if all((c[0] + dx, c[1] + dz) in cells for dx in (-2, 2) for dz in (-2, 2))] or list(cells)
    acc, n = [0, 0, 0], 0
    for c in cs[:: max(1, len(cs) // 300)]:
        p = photo_rgb(*c)
        if p:
            for q in range(3):
                acc[q] += p[q]
            n += 1
    name = hue_name(tuple(v / n for v in acc)) if n >= 4 else None
    cache[k] = name
    COLOURS.write_text(json.dumps(cache, indent=0))
    return name


# -- the buildings ------------------------------------------------------------------

LANDMARKS = {
    ("way", 38167081): "pits",
    ("way", 38166697): "mainstand",
    ("way", 157736297): "torre",
    ("way", 157736357): "five",
}
STAND_REFS = "BCDEFGHI"


class Building:
    def __init__(self, key, kind, cells, tags, name=""):
        self.key, self.kind, self.cells, self.tags = key, kind, cells, tags
        self.name = name or tags.get("name", "")
        xs = [c[0] for c in cells]
        zs = [c[1] for c in cells]
        self.bbox = (min(xs), min(zs), max(xs), max(zs))
        self.centre = (sum(xs) / len(xs), sum(zs) / len(zs))

    def tiles(self, pad=3):
        x0, z0, x1, z1 = self.bbox
        a, b = tile_of(max(BOX[0], x0 - pad), max(BOX[1], z0 - pad))
        c, d = tile_of(min(BOX[2], x1 + pad), min(BOX[3], z1 + pad))
        return {(i, j) for i in range(a, c + 1) for j in range(b, d + 1)}

    def __repr__(self):
        return f"<{self.kind} {self.key} {self.name} {len(self.cells)} {self.bbox}>"


def _cells(f):
    pts = f.get("points") or []
    if len(pts) < 4 or pts[0] != pts[-1]:
        return set()
    return {c for c in geo.footprint(FRAME, pts) if in_box(*c)}


_ALL = None


def load():
    """Every building of the map inside the box, the lettered stands from their plots,
    the kart track, the solar rows and the mast."""
    global _ALL
    if _ALL is not None:
        return _ALL
    out = []
    for f in OSM:
        t = f["tags"]
        key = (f["kind"], f["id"])
        if f["kind"] != "way":
            continue
        if "building" in t:
            cells = _cells(f)
            if len(cells) >= 4:
                out.append(Building(key, LANDMARKS.get(key, "shed"), cells, t))
        elif t.get("landuse") == "commercial" and str(t.get("name", "")).startswith("Bancadas"):
            cells = _cells(f)
            if cells:
                out.append(Building(key, "stand", cells, t, f"{t.get('ref', 'P')} {t['name']}"))
        elif t.get("power") == "plant" and t.get("plant:source") == "solar":
            cells = _cells(f)
            if cells:
                out.append(Building(key, "solar", cells, t))
    mast = BY_ID.get(("node", 9510424534))
    if mast:
        x, z = (math.floor(v) for v in xz(*mast["points"][0]))
        out.append(Building(("node", 9510424534), "mast", {(x, z)}, mast["tags"], "mast"))
    kart = set()
    for x, z, hw in KART:
        r = int(hw) + 2
        for dx in range(-r, r + 1):
            for dz in range(-r, r + 1):
                c = (math.floor(x) + dx, math.floor(z) + dz)
                if in_box(*c):
                    kart.add(c)
    if kart:
        out.append(Building(("way", KART_IDS[0]), "kart", kart, {}, "Kartodromo (in the box)"))
    _ALL = out
    return out


if __name__ == "__main__":
    from collections import Counter
    bs = load()
    print(len(bs), Counter(b.kind for b in bs))
    for b in bs:
        if b.kind != "shed" or len(b.cells) > 300:
            print(b, b.tiles())
