"""The aerial photographs as colours by world column (a guide to look at and measure, never
placed in the world). Tiles are the index's JPEGs, converted to BMP with `sips` into BMP_DIR.

Imagery © Esri, Maxar, Earthstar Geographics and the GIS user community (a guide only).
"""
import json
import math
import os
import struct
from pathlib import Path

from line import latlon

APP = Path(__file__).resolve().parents[3]
INDEX = json.loads((APP / "out/geo/yas_marina.esri.z18.json").read_text())
BMP_DIR = Path(os.environ.get("YAS_BMP", "/private/tmp/claude-501/s/234164386831/scratchpad/bmp_yas_marina"))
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
    """A surface name for a colour in Esri's photographs of Yas Marina (as for Sakhir before it, plus
    the blue run-off bands) (desert, a green cast over
    everything): the track and run-off a dark grey-green asphalt, the sand a warm beige (called
    gravel_light, read as ground), the painted green bands and irrigated grass a clear green,
    red and white kerbs, palms dark green."""
    if c is None:
        return None
    r, g, b = c
    lum = (r + g + b) / 3
    spread = max(c) - min(c)
    if b > r + 25 and b > g + 8:
        return "blue"                  # Yas Marina's painted blue run-off bands
    if r > 110 and r > g * 1.3 and r > b * 1.3:
        return "red"
    if r > 140 and g > 120 and b < 0.65 * g:
        return "yellow"
    if g - r >= 22 and g - b >= 12 and lum < 150:
        return "paint_green"
    if lum > 185 and spread < 30:
        return "white"
    if r >= g - 3 and r - b >= 22 and lum >= 100:
        return "gravel_light"          # desert sand
    if lum > 128 and spread <= 30:
        return "concrete"
    if lum <= 128 and spread <= 24 and lum >= 45:
        return "asphalt"
    if spread <= 13:
        return "dark"
    if lum < 70 and not (g > r + 6 and g > b + 6):
        return "dark"                  # Yas Marina's dark track and shadowed asphalt (olive-brown in the photos)
    return "tree" if lum < 70 else "grass"


_cloudy = {}


def cloudy(t):
    """True for a tile that is mostly cloud (the photos over Wellington to Copse are)."""
    key = t["file"]
    if key not in _cloudy:
        img = _load(t)
        n = b = 0
        for row in img[::4]:
            for (r, g, bb) in row[::4]:
                n += 1
                if (r + g + bb) / 3 > 140 and max(r, g, bb) - min(r, g, bb) < 40:
                    b += 1
        _cloudy[key] = False   # no cloud over Yas Marina
    return _cloudy[key]


_rgb = rgb


def rgb(x, z):
    """As before, but None under cloud."""
    p = pixel(x + 0.5, z + 0.5)
    if not p or cloudy(p[0]):
        return None
    return _rgb(x, z)
