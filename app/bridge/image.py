"""Turn a picture into blocks: read an image at a given size, match every pixel
to the nearest block colour (in a perceptual colour space), optionally with
error diffusion so gradients read as gradients.

Images are resized and converted by macOS `sips` (or Pillow, if installed) and
read with the standard library's zlib, so the bridge needs nothing else.
Block colours are the average colours of each block's face texture, close
enough for murals; tune BLOCK_COLOURS if a block reads wrong in the game.
"""

import shutil
import struct
import subprocess
import tempfile
import zlib
from pathlib import Path

BLOCK_COLOURS = {
    # concrete
    "white_concrete": (207, 213, 214), "orange_concrete": (224, 97, 1), "magenta_concrete": (169, 48, 159),
    "light_blue_concrete": (36, 137, 199), "yellow_concrete": (241, 175, 21), "lime_concrete": (94, 169, 24),
    "pink_concrete": (214, 101, 143), "gray_concrete": (55, 58, 62), "light_gray_concrete": (125, 125, 115),
    "cyan_concrete": (21, 119, 136), "purple_concrete": (100, 32, 156), "blue_concrete": (45, 47, 143),
    "brown_concrete": (96, 60, 32), "green_concrete": (73, 91, 36), "red_concrete": (142, 33, 33),
    "black_concrete": (8, 10, 15),
    # wool
    "white_wool": (234, 236, 237), "orange_wool": (241, 118, 20), "magenta_wool": (189, 68, 179),
    "light_blue_wool": (58, 175, 217), "yellow_wool": (249, 198, 40), "lime_wool": (112, 185, 26),
    "pink_wool": (238, 141, 172), "gray_wool": (63, 68, 72), "light_gray_wool": (142, 142, 135),
    "cyan_wool": (21, 138, 145), "purple_wool": (122, 42, 173), "blue_wool": (53, 57, 157),
    "brown_wool": (114, 72, 41), "green_wool": (85, 110, 28), "red_wool": (161, 39, 35),
    "black_wool": (21, 21, 26),
    # terracotta
    "terracotta": (152, 94, 68), "white_terracotta": (210, 178, 161), "orange_terracotta": (162, 84, 38),
    "magenta_terracotta": (150, 88, 109), "light_blue_terracotta": (113, 109, 138),
    "yellow_terracotta": (186, 133, 35), "lime_terracotta": (104, 118, 53), "pink_terracotta": (162, 78, 79),
    "gray_terracotta": (58, 42, 36), "light_gray_terracotta": (135, 107, 98), "cyan_terracotta": (87, 91, 91),
    "purple_terracotta": (118, 70, 86), "blue_terracotta": (74, 60, 91), "brown_terracotta": (77, 51, 36),
    "green_terracotta": (76, 83, 42), "red_terracotta": (143, 61, 47), "black_terracotta": (37, 23, 16),
    # stone, wood and others with flat-looking faces
    "smooth_quartz": (236, 230, 223), "snow_block": (249, 254, 254), "calcite": (223, 224, 220),
    "stone": (126, 126, 126), "andesite": (136, 136, 137), "diorite": (189, 188, 189), "granite": (149, 103, 86),
    "tuff": (108, 109, 103), "deepslate": (80, 80, 82), "sandstone": (216, 203, 155),
    "smooth_sandstone": (224, 214, 170), "red_sandstone": (181, 98, 31), "end_stone": (219, 222, 158),
    "birch_planks": (192, 175, 121), "oak_planks": (162, 131, 79), "spruce_planks": (115, 85, 49),
    "dark_oak_planks": (67, 43, 20), "acacia_planks": (168, 90, 50), "cherry_planks": (226, 178, 172),
    "mangrove_planks": (117, 54, 48), "jungle_planks": (160, 115, 81), "warped_planks": (43, 104, 99),
    "crimson_planks": (101, 48, 70), "moss_block": (89, 109, 45), "mud": (60, 57, 61),
    "packed_mud": (142, 106, 80), "prismarine": (99, 156, 151), "dark_prismarine": (51, 91, 75),
    "lapis_block": (31, 67, 140), "clay": (160, 166, 179), "packed_ice": (141, 180, 250),
    "bone_block": (229, 225, 207), "purpur_block": (169, 125, 169), "amethyst_block": (133, 97, 191),
    "mushroom_stem": (203, 196, 185), "honeycomb_block": (229, 148, 29),
}


def _lab(rgb):
    """sRGB 0-255 to CIE L*a*b* (D65)."""
    def lin(c):
        c /= 255
        return c / 12.92 if c <= .04045 else ((c + .055) / 1.055) ** 2.4
    r, g, b = map(lin, rgb)
    x = (r * .4124 + g * .3576 + b * .1805) / .95047
    y = r * .2126 + g * .7152 + b * .0722
    z = (r * .0193 + g * .1192 + b * .9505) / 1.08883

    def f(t):
        return t ** (1 / 3) if t > .008856 else 7.787 * t + 16 / 116
    fx, fy, fz = f(x), f(y), f(z)
    return 116 * fy - 16, 500 * (fx - fy), 200 * (fy - fz)


class Palette:
    def __init__(self, blocks=None):
        names = blocks or list(BLOCK_COLOURS)
        self.items = [(n, BLOCK_COLOURS[n], _lab(BLOCK_COLOURS[n])) for n in names]
        self.cache = {}

    def nearest(self, rgb):
        key = tuple(max(0, min(255, round(v))) >> 2 for v in rgb)  # 6 bits a channel
        hit = self.cache.get(key)
        if hit is None:
            lab = _lab([k * 4 + 2 for k in key])
            hit = min(self.items, key=lambda it: sum((a - b) ** 2 for a, b in zip(it[2], lab, strict=True)))
            self.cache[key] = hit
        return hit[0], hit[1]


def decode_png(data: bytes):
    """(width, height, rows of (r, g, b)) for an 8-bit, non-interlaced PNG."""
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError("not a PNG")
    pos, idat, w = 8, b"", None
    while pos < len(data):
        n, kind = struct.unpack(">I4s", data[pos:pos + 8])
        body = data[pos + 8:pos + 8 + n]
        if kind == b"IHDR":
            w, h, depth, ctype, _, _, interlace = struct.unpack(">IIBBBBB", body)
            if depth != 8 or interlace or ctype not in (0, 2, 4, 6):
                raise ValueError("only 8-bit, non-interlaced grey, RGB or RGBA PNGs")
        elif kind == b"IDAT":
            idat += body
        pos += n + 12
    bpp = {0: 1, 2: 3, 4: 2, 6: 4}[ctype]
    raw, stride, rows, prev = zlib.decompress(idat), w * bpp, [], bytearray(w * bpp)
    for y in range(h):
        ft, line = raw[y * (stride + 1)], bytearray(raw[y * (stride + 1) + 1:(y + 1) * (stride + 1)])
        for i in range(stride):
            a = line[i - bpp] if i >= bpp else 0
            b, c = prev[i], prev[i - bpp] if i >= bpp else 0
            if ft == 1:
                line[i] = (line[i] + a) & 255
            elif ft == 2:
                line[i] = (line[i] + b) & 255
            elif ft == 3:
                line[i] = (line[i] + (a + b) // 2) & 255
            elif ft == 4:
                p = a + b - c
                pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                line[i] = (line[i] + (a if pa <= pb and pa <= pc else b if pb <= pc else c)) & 255
        rows.append([tuple(line[x * bpp:x * bpp + 3]) if ctype in (2, 6) else (line[x * bpp],) * 3
                     for x in range(w)])
        prev = line
    return w, h, rows


def load(path, width: int, height: int | None = None):
    """The image at `path` resized to `width` (and `height`, else keeping its
    shape), as rows of (r, g, b), top row first."""
    path = Path(path)
    try:
        from PIL import Image  # optional
        im = Image.open(path).convert("RGB")
        height = height or max(1, round(im.height * width / im.width))
        im = im.resize((width, height), Image.LANCZOS)
        return [[im.getpixel((x, y)) for x in range(width)] for y in range(height)]
    except ImportError:
        pass
    if not shutil.which("sips"):
        raise SystemExit("Reading images needs macOS sips or Pillow (pip install pillow)")
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / "img.png"
        if height is None:
            probe = subprocess.run(["sips", "-g", "pixelWidth", "-g", "pixelHeight", str(path)],
                                   capture_output=True, text=True, check=True).stdout.split()
            pw, ph = int(probe[probe.index("pixelWidth:") + 1]), int(probe[probe.index("pixelHeight:") + 1])
            height = max(1, round(ph * width / pw))
        subprocess.run(["sips", "-s", "format", "png", "-s", "formatOptions", "default",
                        "-z", str(height), str(width), str(path), "--out", str(out)],
                       capture_output=True, check=True)
        _, _, rows = decode_png(out.read_bytes())
    return rows


def to_blocks(rows, palette: Palette | None = None, dither: bool = True):
    """Rows of block names for rows of colours. With dither, each pixel's
    colour error is spread to its neighbours (Floyd-Steinberg)."""
    palette = palette or Palette()
    h, w = len(rows), len(rows[0])
    err = [[list(map(float, px)) for px in row] for row in rows]
    out = []
    for y in range(h):
        line = []
        for x in range(w):
            name, rgb = palette.nearest(err[y][x])
            line.append(name)
            if not dither:
                continue
            e = [a - b for a, b in zip(err[y][x], rgb, strict=True)]
            for dx, dy, k in ((1, 0, 7 / 16), (-1, 1, 3 / 16), (0, 1, 5 / 16), (1, 1, 1 / 16)):
                if 0 <= x + dx < w and y + dy < h:
                    p = err[y + dy][x + dx]
                    for i in range(3):
                        p[i] += e[i] * k
        out.append(line)
    return out


def preview_png(blocks) -> bytes:
    """A PNG of the block colours, one pixel a block, to check before building."""
    from .survey import png
    return png([[BLOCK_COLOURS[b] for b in row] for row in blocks])
