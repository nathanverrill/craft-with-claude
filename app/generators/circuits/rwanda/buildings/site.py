"""Rwanda buildings: shared site data (zonex). Run from app/.

Ground, the lap, the aerial photos (a guide only, never placed) and the tile grid.
"""
import json
import math
import struct
from pathlib import Path

from bridge import geo

HERE = Path(__file__).resolve().parent
APP = HERE.parents[2]
F = json.load(open(APP / "builds/rwanda/frame.json"))
FRAME = geo.Frame(F["lat0"], F["lon0"], F["scale"], F["x0"], F["z0"], F["y0"], F["base"])
TERRAIN = json.load(open(APP / "out/geo/rwanda.terrain.json"))
LAP = json.load(open(APP / "builds/rwanda/lap_plan.json"))["points"]
BOX = F["world_box"]
TILE = 128
TX0, TZ0 = BOX[0], BOX[1]
LAKE_Y = 160
BMP = Path("/private/tmp/claude-501/s/234164386831/scratchpad/bmp")


def latlon(x, z):
    return (FRAME.lat0 - (z + 0.5 - FRAME.z0) / geo.M_PER_DEG,
            FRAME.lon0 + (x + 0.5 - FRAME.x0) / FRAME.east)


def ground_y(x, z):
    return FRAME.y(geo.ground_at(TERRAIN, *latlon(x, z)))


def tile_of(x, z):
    return (x - TX0) // TILE, (z - TZ0) // TILE


def in_box(x, z):
    return BOX[0] <= x <= BOX[2] and BOX[1] <= z <= BOX[3]


# -- the lap ---------------------------------------------------------------------
_LAPXZ = [(p["x"], p["z"]) for p in LAP]
_BUCKET = {}
for _k, (_x, _z) in enumerate(_LAPXZ):
    _BUCKET.setdefault((_x // 32, _z // 32), []).append(_k)


def nearest_lap(x, z, reach=96):
    """(distance, index) of the nearest lap point within reach, else (inf, None)."""
    best, bi = float("inf"), None
    r = reach // 32 + 1
    for bx in range(x // 32 - r, x // 32 + r + 1):
        for bz in range(z // 32 - r, z // 32 + r + 1):
            for k in _BUCKET.get((bx, bz), ()):
                px, pz = _LAPXZ[k]
                d = math.hypot(px - x, pz - z)
                if d < best:
                    best, bi = d, k
    return best, bi


# -- photographs -------------------------------------------------------------------
_img = {}
_IDX = {}


def _index(zoom):
    if zoom not in _IDX:
        _IDX[zoom] = {(t["x"], t["y"]): t for t in json.load(open(APP / f"out/geo/rwanda.esri.z{zoom}.json"))["tiles"]}
    return _IDX[zoom]


def _load(t):
    f = t["file"]
    if f not in _img:
        p = BMP / f"{t['z']}_{Path(f).stem}.bmp"
        if not p.exists():
            _img[f] = None
            return None
        data = p.read_bytes()
        off = struct.unpack("<I", data[10:14])[0]
        w, h = struct.unpack("<ii", data[18:26])
        bpp = struct.unpack("<H", data[28:30])[0] // 8
        td = h < 0
        h = abs(h)
        row = (w * bpp + 3) & ~3
        _img[f] = (data, off, w, h, bpp, row, td)
    return _img[f]


def _merc(lat):
    return math.log(math.tan(math.pi / 4 + math.radians(lat) / 2))


def photo_rgb(x, z, zoom=18):
    lat, lon = latlon(x, z)
    for zz in ((zoom, 17) if zoom == 18 else (17,)):
        n = 2 ** zz
        fx = (lon + 180) / 360 * n
        fy = (1 - _merc(lat) / math.pi) / 2 * n
        t = _index(zz).get((int(fx), int(fy)))
        if not t:
            continue
        im = _load(t)
        if not im:
            continue
        data, off, w, h, bpp, row, td = im
        px, py = min(w - 1, int((fx - int(fx)) * w)), min(h - 1, int((fy - int(fy)) * h))
        rr = py if td else h - 1 - py
        i = off + rr * row + px * bpp
        return data[i + 2], data[i + 1], data[i]
    return None
