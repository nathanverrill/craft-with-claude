"""The aerial photographs as colours by world column (a guide to look at and measure, never
placed in the world). Tiles are the index's JPEGs, converted to BMP with `sips` into BMP_DIR.

Imagery © Esri, Maxar, Earthstar Geographics and the GIS user community.
"""
import json
import math
import os
import struct
from pathlib import Path

from line import latlon

APP = Path(__file__).resolve().parents[3]
INDEX = json.loads((APP / "out/geo/red_bull_ring.esri.z18.json").read_text())
BMP_DIR = Path(os.environ.get("RBR_BMP", "/private/tmp/claude-501/s/234164386831/scratchpad/bmp_rbr"))
_cache = {}


def _load(t):
    key = t["file"]
    if key not in _cache:
        data = (BMP_DIR / (Path(key).stem + ".bmp")).read_bytes()
        off = struct.unpack("<I", data[10:14])[0]
        w, h = struct.unpack("<ii", data[18:26])
        bpp = struct.unpack("<H", data[28:30])[0] // 8
        top_down = h < 0
        h = abs(h)
        row = (w * bpp + 3) & ~3
        px = []
        for r in range(h):
            rr = r if top_down else h - 1 - r
            b = data[off + rr * row: off + rr * row + w * bpp]
            px.append([(b[i * bpp + 2], b[i * bpp + 1], b[i * bpp]) for i in range(w)])
        _cache[key] = px
    return _cache[key]


def _merc_y(lat):
    return math.log(math.tan(math.pi / 4 + math.radians(lat) / 2))


# spatial lookup of tiles by world box
_tiles = INDEX["tiles"]


def tile_for(x, z):
    for t in _tiles:
        wx, nz, ex, sz = t["world"]
        if wx <= x <= ex and nz <= z <= sz:
            return t
    return None


_by_xy = {(t["x"], t["y"]): t for t in _tiles}
_Z = INDEX["zoom"]


def pixel(x, z):
    """(tile, px, py) of world point (x, z) (floats)."""
    lat, lon = latlon(x, z)
    n = 2 ** _Z
    fx = (lon + 180) / 360 * n
    fy = (1 - _merc_y(lat) / math.pi) / 2 * n
    t = _by_xy.get((int(fx), int(fy)))
    if not t:
        return None
    return t, (fx - int(fx)) * 256, (fy - int(fy)) * 256


def rgb(x, z):
    """Mean colour over the block (x, z), or None where no photo covers it."""
    acc = [0, 0, 0]
    n = 0
    for fx in (0.2, 0.5, 0.8):
        for fz in (0.2, 0.5, 0.8):
            p = pixel(x + fx, z + fz)
            if not p:
                continue
            t, px, py = p
            img = _load(t)
            c = img[min(255, int(py))][min(255, int(px))]
            for k in range(3):
                acc[k] += c[k]
            n += 1
    if not n:
        return None
    return tuple(v / n for v in acc)


def classify(c):
    """A surface name for a colour: red, yellow, paint_green, white, asphalt, dark, gravel, grass, tree."""
    if c is None:
        return None
    r, g, b = c
    mx, mn = max(c), min(c)
    sat = (mx - mn) / (mx + 1)
    lum = 0.3 * r + 0.59 * g + 0.11 * b
    if r > 110 and r > g * 1.35 and r > b * 1.4:
        return "red"
    if r > 130 and g > 110 and b < 0.7 * g and r < g * 1.3 and sat > 0.3:
        return "yellow"
    if b > r * 1.2 and b > g * 1.02 and sat > 0.15 and lum > 70:
        return "paint_blue"      # the Red Bull Ring's blue run-off bands
    if g > r * 1.15 and b > r * 1.05 and g >= b:
        return "paint_green"
    if lum > 170 and sat < 0.2:
        return "white"
    if g > r * 1.05 and g > b * 1.1:
        return "tree" if lum < 65 else "grass"
    if r > b * 1.12 and lum > 115:
        return "gravel"
    if sat < 0.2:
        return "dark" if lum < 60 else "asphalt"
    return "other"
