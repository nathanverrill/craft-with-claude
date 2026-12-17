"""Which cells the aerial photos show as vegetation, so a dense, smooth tree canopy (a row of plane
trees) found in the scan is not raised as a building.

    green_mask(frame, index) -> bytearray: 0 no photo, 1 vegetation, 2 something else (cached)

The photos (a tile index in out/geo, JPEG tiles north up in web mercator) are decoded to BMP with
macOS's `sips` once (standard library only otherwise), and each block takes the pixel at its
centre. Vegetation is excess green: 2G - R - B over GREEN_EXCESS, and not bright (white tents and
pale roofs are excluded), or a dark canopy (green over red: IGN's foliage is blue-grey); shadows are too dark to judge and count as no photo.
"""
from __future__ import annotations

import json
import math
import shutil
import struct
import subprocess
from pathlib import Path

from generators.circuit.common import GEO, Frame, out_dir

GREEN_EXCESS = 12
DARK = 40          # mean under this: a shadow, no judgement
DARK_CANOPY = 120  # a canopy in shade or deep foliage is darker than this


def read_bmp(path: Path):
    """(width, height, rows top-down of (r, g, b) bytes) from a 24- or 32-bit BMP."""
    raw = path.read_bytes()
    off = struct.unpack_from("<I", raw, 10)[0]
    w, h = struct.unpack_from("<ii", raw, 18)
    bpp = struct.unpack_from("<H", raw, 28)[0] // 8
    stride = (w * bpp + 3) // 4 * 4
    rows = []
    for r in range(abs(h)):
        src = (abs(h) - 1 - r) if h > 0 else r
        rows.append(raw[off + src * stride: off + src * stride + w * bpp])
    return w, abs(h), bpp, rows


def classify(r: int, g: int, b: int) -> int:
    mean = (r + g + b) / 3
    if mean < DARK:
        return 0
    if 2 * g - r - b > GREEN_EXCESS and g < 200:
        return 1
    if mean < DARK_CANOPY and g - r >= 5 and g >= b - 3:
        return 1   # IGN's dark, blue-grey tree canopy: green over red, where asphalt is level grey
    return 2


def green_mask(f: Frame, index: str) -> bytearray:
    path = out_dir(f.slug) / "green.u8"
    n = f.cols * f.rows
    if path.exists() and path.stat().st_size == n:
        return bytearray(path.read_bytes())
    if not shutil.which("sips"):
        return bytearray(n)
    idx = json.loads((GEO / index).read_text())
    cache = out_dir(f.slug) / "tiles_bmp"
    cache.mkdir(exist_ok=True)
    out = bytearray(n)

    def my(la):
        return math.log(math.tan(math.pi / 4 + math.radians(la) / 2))

    for t in idx["tiles"]:
        jpg = (GEO.parent / t["file"]) if not Path(t["file"]).is_absolute() else Path(t["file"])
        if not jpg.exists():
            jpg = GEO.parent.parent / t["file"]
        bmp = cache / (Path(t["file"]).stem + ".bmp")
        if not bmp.exists():
            subprocess.run(["sips", "-s", "format", "bmp", str(jpg), "--out", str(bmp)],
                           check=True, capture_output=True)
        w, h, bpp, rows = read_bmp(bmp)
        s_, w_, n_, e_ = t["bbox"]
        x1, z2 = f.xz(s_, w_)
        x2, z1 = f.xz(n_, e_)
        for z in range(math.floor(z1), math.ceil(z2) + 1):
            r = z - f.z0
            if not 0 <= r < f.rows:
                continue
            lat, _ = f.latlon(f.x0, z)
            py = int((my(n_) - my(lat)) / (my(n_) - my(s_)) * h)
            if not 0 <= py < h:
                continue
            row = rows[py]
            for x in range(math.floor(x1), math.ceil(x2) + 1):
                c = x - f.x0
                if not 0 <= c < f.cols:
                    continue
                _, lon = f.latlon(x, f.z0)
                px = int((lon - w_) / (e_ - w_) * w)
                if not 0 <= px < w:
                    continue
                b_, g_, r_ = row[px * bpp], row[px * bpp + 1], row[px * bpp + 2]
                out[r * f.cols + c] = classify(r_, g_, b_)
    path.write_bytes(bytes(out))
    return out
