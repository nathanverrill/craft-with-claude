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
INDEX = json.loads((APP / "out/geo/hungaroring.esri.z18.json").read_text())
BMP_DIR = Path(os.environ.get("HUN_BMP", "/private/tmp/claude-501/s/234164386831/scratchpad/bmp_hun"))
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
    """A surface name for a colour in Esri's summer photographs of the Hungaroring (sampled by
    hand): asphalt and pale run-off are a warm grey with blue close to green (b >= 0.87 g),
    grass and dry grass an olive with blue well under green; gravel a light beige."""
    if c is None:
        return None
    r, g, b = c
    lum = (r + g + b) / 3
    spread = max(c) - min(c)
    if r > 120 and r > g * 1.25 and r > b * 1.3:
        return "red"
    if r > 140 and g > 120 and b < 0.6 * g and lum >= 120:
        return "yellow"
    if r - g > 25 and r - b > 25 and g > 0.8 * b:
        return "other"          # pink: a red and white kerb blurred together
    if g > r * 1.15 and b > r * 1.05:
        return "paint_green"
    if lum > 205 and spread < 30:
        return "white"
    if lum < 70:
        return "tree" if g >= r else "dark"
    if b >= 0.87 * g:
        return "asphalt"
    if lum >= 185:
        return "gravel_light"
    return "tree" if lum < 95 and g > r else "grass"
