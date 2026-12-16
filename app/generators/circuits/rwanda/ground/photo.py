"""The aerial photographs (Esri z17, about 1.2 m a pixel) as colours per world column.

A guide only: the colours decide land cover; nothing of the picture goes in the world.
Imagery (c) Esri, Maxar, Earthstar Geographics and the GIS user community.

Run from app/. The JPEG tiles are turned into BMP once with macOS `sips` (kept in bmp/).
"""
import json
import os
import struct
import subprocess
from pathlib import Path

HERE = Path("builds/rwanda/ground")
BMP = HERE / "bmp"
INDEX = "out/geo/rwanda.esri.z17.json"

_TILES = None


def _bmp(path: Path):
    d = path.read_bytes()
    off, = struct.unpack("<I", d[10:14])
    w, h, _, bpp = struct.unpack("<iiHH", d[18:30])
    step = bpp // 8
    stride = (w * step + 3) & ~3
    top_down = h < 0
    h = abs(h)
    return d, off, w, h, step, stride, top_down


def tiles():
    global _TILES
    if _TILES is None:
        BMP.mkdir(parents=True, exist_ok=True)
        idx = json.loads(Path(INDEX).read_text())["tiles"]
        _TILES = []
        for t in idx:
            src = Path(t["file"])
            out = BMP / f"z17_{src.stem}.bmp"
            if not out.exists():
                subprocess.run(["sips", "-s", "format", "bmp", str(src), "--out", str(out)],
                               capture_output=True, check=True)
            _TILES.append((t["world"], _bmp(out)))
    return _TILES


def rgb(x: float, z: float):
    """The photo's colour at world (x, z), or None outside the photos."""
    for (wx, nz, ex, sz), (d, off, w, h, step, stride, td) in tiles():
        if wx <= x < ex + 1 and nz <= z < sz + 1:
            px = min(w - 1, max(0, int((x - wx) / (ex + 1 - wx) * w)))
            py = min(h - 1, max(0, int((z - nz) / (sz + 1 - nz) * h)))
            row = py if td else h - 1 - py
            o = off + row * stride + px * step
            b, g, r = d[o], d[o + 1], d[o + 2]
            return r, g, b
    return None


BOX = (12939, 26209, 15170, 28436)
_MOS = None


def mosaic():
    """The photos resampled to one colour per world column over the box, cached."""
    global _MOS
    if _MOS is not None:
        return _MOS
    x1, z1, x2, z2 = BOX
    w, h = x2 - x1 + 1, z2 - z1 + 1
    path = HERE / "mosaic.bin"
    if path.exists() and path.stat().st_size == w * h * 3:
        _MOS = bytearray(path.read_bytes())
        return _MOS
    m = bytearray(w * h * 3)
    for (wx, nz, ex, sz), (d, off, tw, th, step, stride, td) in tiles():
        for z in range(max(z1, nz), min(z2, sz) + 1):
            py = min(th - 1, int((z + 0.5 - nz) / (sz + 1 - nz) * th))
            row = py if td else th - 1 - py
            base = off + row * stride
            for x in range(max(x1, wx), min(x2, ex) + 1):
                px = min(tw - 1, int((x + 0.5 - wx) / (ex + 1 - wx) * tw))
                o = base + px * step
                k = ((z - z1) * w + (x - x1)) * 3
                m[k], m[k + 1], m[k + 2] = d[o + 2], d[o + 1], d[o]
    path.write_bytes(bytes(m))
    _MOS = m
    return m


def at(x: int, z: int):
    x1, z1, x2, z2 = BOX
    if not (x1 <= x <= x2 and z1 <= z <= z2):
        return None
    k = ((z - z1) * (x2 - x1 + 1) + (x - x1)) * 3
    m = mosaic()
    return m[k], m[k + 1], m[k + 2]
