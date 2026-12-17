"""A still of the world with no downloads: rays traced through the saved region files.

    PYTHONPATH=app python3 app/generators/voxel_render.py --box X1 Y1 Z1 X2 Y2 Z2 \
        --camera X Y Z --yaw YAW --pitch PITCH [--fov 60] [--size 1280x720] [--sun 225 35] --out app/out/x.png

Standard library only (Chunky, `bridge render`, is the better picture when it is installed). Blocks
are flat colours from their names, lit by the sun with shadows and a sky fill, with water that
reflects the sky and shows what is under it, tinted glass, and haze with distance. Minecraft's yaw
and pitch (yaw 0 looks south, 90 west; pitch down is positive). Reads the world the server last
saved: run `bridge cmd "save-all flush"` first. Rows are traced in parallel, one process a core.
"""
from __future__ import annotations

import argparse
import math
import os
import struct
import sys
import zlib
from multiprocessing import get_context
from pathlib import Path

APP = Path(__file__).resolve().parents[1]

# colours by name: the first rule a block's name contains wins
RULES = [
    ("water", (40, 90, 140)), ("glass_pane", None), ("iron_bars", (90, 90, 95)), ("chain", (60, 60, 65)),
    ("oxidized_cut_copper", (80, 160, 132)), ("oxidized_copper", (82, 162, 134)), ("oxidized", (80, 160, 130)),
    ("weathered", (100, 155, 120)), ("exposed", (160, 125, 100)), ("copper", (190, 110, 80)),
    ("gold", (240, 200, 70)), ("lantern", (250, 210, 140)), ("glowstone", (250, 220, 150)), ("sea_lantern", (220, 235, 230)),
    ("end_rod", (240, 235, 225)), ("torch", (250, 200, 120)), ("shroomlight", (240, 150, 70)),
    ("black_stained", (35, 40, 50)), ("gray_stained", (80, 88, 98)), ("light_gray_stained", (140, 150, 160)),
    ("light_blue_stained", (110, 160, 200)), ("cyan_stained", (70, 130, 150)), ("blue_stained", (60, 80, 150)),
    ("white_stained", (210, 220, 225)), ("brown_stained", (110, 80, 55)), ("stained_glass", (120, 140, 160)),
    ("tinted_glass", (45, 40, 50)), ("glass", (170, 200, 215)),
    ("jungle_leaves", (60, 125, 40)), ("dark_oak_leaves", (50, 100, 35)), ("spruce_leaves", (45, 85, 55)),
    ("azalea_leaves", (85, 120, 50)), ("birch_leaves", (110, 140, 70)), ("leaves", (65, 115, 40)),
    ("grass_block", (95, 140, 60)), ("moss", (90, 120, 50)), ("short_grass", (95, 145, 60)), ("fern", (80, 130, 55)),
    ("flower", (200, 120, 140)), ("poppy", (190, 40, 40)), ("dandelion", (230, 210, 60)),
    ("stripped_jungle", (175, 135, 90)), ("stripped_birch", (200, 180, 130)), ("stripped_oak", (175, 140, 90)),
    ("jungle_log", (95, 75, 40)), ("oak_log", (105, 85, 50)), ("dark_oak_log", (60, 45, 30)), ("spruce_log", (60, 45, 30)),
    ("birch_planks", (195, 175, 120)), ("oak_planks", (165, 135, 85)), ("spruce", (115, 85, 55)), ("dark_oak", (70, 50, 30)),
    ("jungle", (160, 115, 80)), ("acacia", (170, 95, 55)), ("cherry", (225, 175, 170)), ("mangrove", (115, 55, 45)),
    ("chiseled_sandstone", (215, 200, 150)), ("cut_sandstone", (220, 205, 155)), ("smooth_sandstone", (222, 208, 160)),
    ("red_sandstone", (185, 100, 40)), ("sandstone", (215, 200, 150)), ("sand", (215, 200, 155)),
    ("quartz", (235, 230, 222)), ("calcite", (225, 225, 222)), ("diorite", (190, 190, 190)),
    ("polished_andesite", (135, 137, 136)), ("andesite", (130, 130, 130)), ("granite", (155, 105, 85)),
    ("smooth_stone", (160, 160, 160)), ("stone_brick", (122, 121, 122)), ("deepslate", (75, 75, 80)),
    ("blackstone", (45, 40, 48)), ("basalt", (85, 85, 90)), ("tuff", (110, 110, 100)), ("cobble", (120, 120, 120)),
    ("gravel", (130, 125, 122)), ("dirt", (125, 90, 60)), ("mud", (90, 75, 60)), ("clay", (160, 165, 175)),
    ("white_concrete", (215, 218, 220)), ("light_gray_concrete", (140, 140, 132)), ("gray_concrete", (62, 66, 70)),
    ("black_concrete", (20, 22, 27)), ("red_concrete", (142, 33, 33)), ("blue_concrete", (45, 47, 143)),
    ("white_terracotta", (210, 180, 162)), ("light_gray_terracotta", (135, 107, 98)), ("terracotta", (155, 90, 65)),
    ("bricks", (150, 95, 80)), ("nether_wart", (115, 5, 5)), ("red_wool", (160, 40, 35)), ("white_wool", (230, 230, 230)),
    ("red", (160, 45, 40)), ("white", (225, 225, 225)), ("black", (25, 25, 30)), ("yellow", (230, 190, 50)),
    ("orange", (220, 120, 40)), ("green", (85, 110, 40)), ("blue", (55, 70, 150)), ("cyan", (40, 120, 135)),
    ("purple", (110, 45, 150)), ("brown", (110, 75, 45)), ("pink", (215, 130, 155)), ("gray", (80, 80, 85)),
    ("stone", (125, 125, 125)), ("iron", (210, 210, 210)), ("lodestone", (120, 120, 125)),
]
SEE_THROUGH = {"air", "cave_air", "void_air", "light", "barrier", "structure_void"}
GLASS_WORDS = ("glass",)
THIN_WORDS = ("pane", "iron_bars", "chain", "rail", "carpet", "button", "torch", "sign", "flower_pot",
              "short_grass", "fern", "lever", "tripwire", "pressure_plate", "ladder", "vine", "redstone")


def colour(name: str):
    name = name.split("[")[0].replace("minecraft:", "")   # states (waterlogged=false) are not names
    for word, c in RULES:
        if word in name:
            return c
    return (150, 150, 150)


def load(box):
    """The box's blocks as a bytearray of palette ids (x fastest, then z, then y), and the palette."""
    os.chdir(APP)
    from bridge.common import load_env
    load_env()
    from bridge.offline import region_dir
    from bridge.region import World
    w = World(os.environ.get("WORLD_REGION_DIR") or region_dir())
    x1, y1, z1, x2, y2, z2 = box
    nx, ny, nz = x2 - x1 + 1, y2 - y1 + 1, z2 - z1 + 1
    grid = bytearray(nx * ny * nz)
    names = ["air"]
    ids = {"air": 0}
    for cx in range(x1 >> 4, (x2 >> 4) + 1):
        for cz in range(z1 >> 4, (z2 >> 4) + 1):
            secs = w._chunk(cx, cz)
            for sy, blocks in secs.items():
                if (sy + 1) * 16 <= y1 or sy * 16 > y2:
                    continue
                local = []
                for b in blocks:
                    if b in SEE_THROUGH:
                        local.append(0)
                        continue
                    k = ids.get(b)
                    if k is None:
                        if len(names) >= 255:
                            k = ids["stone"] if "stone" in ids else 1
                        else:
                            k = ids[b] = len(names)
                            names.append(b)
                    local.append(k)
                for ly in range(16):
                    y = sy * 16 + ly
                    if not y1 <= y <= y2:
                        continue
                    for lz in range(16):
                        z = cz * 16 + lz
                        if not z1 <= z <= z2:
                            continue
                        xa, xb = max(x1, cx * 16), min(x2, cx * 16 + 15)
                        if xa > xb:
                            continue
                        src = (ly << 8) | (lz << 4)
                        dst = ((y - y1) * nz + (z - z1)) * nx + (xa - x1)
                        grid[dst:dst + xb - xa + 1] = bytes(local[src + (xa & 15): src + (xb & 15) + 1])
    return grid, names


G = {}


def _init(state):
    G.update(state)


def march(ox, oy, oz, dx, dy, dz, maxd, skip_water=False):
    """First block a ray hits: (distance, block id, face axis 0/1/2, step sign) or None. Water and
    glass are reported like any block."""
    grid, nx, ny, nz, x1, y1, z1 = G["grid"], G["nx"], G["ny"], G["nz"], G["x1"], G["y1"], G["z1"]
    x, y, z = math.floor(ox), math.floor(oy), math.floor(oz)
    sx = 1 if dx > 0 else -1
    sy = 1 if dy > 0 else -1
    sz = 1 if dz > 0 else -1
    inf = 1e30
    tdx = abs(1 / dx) if dx else inf
    tdy = abs(1 / dy) if dy else inf
    tdz = abs(1 / dz) if dz else inf
    tx = ((x + 1 - ox) if dx > 0 else (ox - x)) * tdx if dx else inf
    ty = ((y + 1 - oy) if dy > 0 else (oy - y)) * tdy if dy else inf
    tz = ((z + 1 - oz) if dz > 0 else (oz - z)) * tdz if dz else inf
    t = 0.0
    axis = 1
    water = G["water"]
    while t < maxd:
        if tx < ty and tx < tz:
            x += sx; t = tx; tx += tdx; axis = 0
        elif ty < tz:
            y += sy; t = ty; ty += tdy; axis = 1
        else:
            z += sz; t = tz; tz += tdz; axis = 2
        gx, gy, gz = x - x1, y - y1, z - z1
        if gx < 0 or gy < 0 or gz < 0 or gx >= nx or gy >= ny or gz >= nz:
            if (gy >= ny and dy > 0) or (gy < 0 and dy < 0):
                return None
            if gx < -1 or gz < -1 or gx > nx or gz > nz:
                return None
            continue
        b = grid[(gy * nz + gz) * nx + gx]
        if b and not (skip_water and b in water):
            return t, b, axis, (sx, sy, sz)[axis], x, y, z
    return None


def sky(dy):
    k = max(0.0, min(1.0, dy * 1.6 + 0.15))
    return (200 - 95 * k, 220 - 70 * k, 240 - 20 * k)


def shade(ox, oy, oz, dx, dy, dz, depth=0):
    hit = march(ox, oy, oz, dx, dy, dz, G["maxd"])
    if not hit:
        return sky(dy), G["maxd"]
    t, b, axis, s, x, y, z = hit
    px, py, pz = ox + dx * t, oy + dy * t, oz + dz * t
    if b in G["water"] and depth < 2:
        # sky reflected by angle, and what lies under the surface
        fres = 0.08 + 0.7 * (1 - abs(dy)) ** 4
        under = march(px + dx * 1e-3, py + dy * 1e-3, pz + dz * 1e-3, dx, dy, dz, 40, skip_water=True)
        deep = under[0] if under else 40
        if under:
            uc = shade_block(under, px + dx * deep, py + dy * deep, pz + dz * deep)
        else:
            uc = (20, 50, 80)
        k = math.exp(-deep * 0.18)
        wc = G["colours"][b]
        body = tuple(uc[i] * k + wc[i] * 0.55 * (1 - k) for i in range(3))
        refl = sky(-dy)
        return tuple(body[i] * (1 - fres) + refl[i] * fres for i in range(3)), t
    if b in G["glass"] and depth < 2:
        behind, _ = shade(px + dx * 1e-3, py + dy * 1e-3, pz + dz * 1e-3, dx, dy, dz, depth + 1)
        gc = shade_block(hit, px, py, pz)
        return tuple(gc[i] * 0.55 + behind[i] * 0.45 * gc[i] / 255 + 10 for i in range(3)), t
    return shade_block(hit, px, py, pz), t


def shade_block(hit, px, py, pz):
    t, b, axis, s, x, y, z = hit
    c = G["colours"][b]
    n = [0.0, 0.0, 0.0]
    n[axis] = -s
    lx, ly, lz = G["sun"]
    lam = max(0.0, n[0] * lx + n[1] * ly + n[2] * lz)
    lit = 0.0
    if lam > 0:
        e = 1e-3
        blocked = march(px + n[0] * e, py + n[1] * e, pz + n[2] * e, lx, ly, lz, 220, skip_water=True)
        lit = 0.0 if blocked else lam
    up = 0.5 + 0.5 * n[1]
    amb = 0.38 + 0.17 * up
    h = ((x * 73856093) ^ (y * 19349663) ^ (z * 83492791)) & 255
    j = 0.94 + 0.12 * h / 255
    warm = (1.0, 0.96, 0.88)
    return tuple(c[i] * j * (amb + 0.85 * lit * warm[i]) for i in range(3))


def render_rows(rows):
    W, H = G["W"], G["H"]
    cx, cy, cz = G["cam"]
    fw, rt, upv = G["basis"]
    tanf = math.tan(math.radians(G["fov"]) / 2)
    aspect = W / H
    out = []
    for r in rows:
        line = bytearray()
        for c in range(W):
            acc = [0.0, 0.0, 0.0]
            for sx, sy in G["samples"]:
                u = (2 * (c + sx) / W - 1) * tanf * aspect
                v = (1 - 2 * (r + sy) / H) * tanf
                dx = fw[0] + u * rt[0] + v * upv[0]
                dy = fw[1] + u * rt[1] + v * upv[1]
                dz = fw[2] + u * rt[2] + v * upv[2]
                m = math.sqrt(dx * dx + dy * dy + dz * dz)
                dx, dy, dz = dx / m, dy / m, dz / m
                col, t = shade(cx, cy, cz, dx, dy, dz)
                haze = 1 - math.exp(-t * G["haze"])
                hz = sky(0.05)
                for i in range(3):
                    acc[i] += col[i] * (1 - haze) + hz[i] * haze
            ns = len(G["samples"])
            line += bytes(max(0, min(255, int(a / ns))) for a in acc)
        out.append((r, bytes(line)))
    return out


def png(path, W, H, rows):
    raw = b"".join(b"\0" + rows[r] for r in range(H))
    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
    Path(path).write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
                           + chunk(b"IDAT", zlib.compress(raw, 6)) + chunk(b"IEND", b""))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--box", type=int, nargs=6, required=True, metavar=("X1", "Y1", "Z1", "X2", "Y2", "Z2"))
    ap.add_argument("--camera", type=float, nargs=3, required=True)
    ap.add_argument("--yaw", type=float, required=True)
    ap.add_argument("--pitch", type=float, required=True)
    ap.add_argument("--fov", type=float, default=60)
    ap.add_argument("--size", default="1280x720")
    ap.add_argument("--sun", type=float, nargs=2, default=(225, 35), metavar=("AZIMUTH", "ALTITUDE"),
                    help="compass degrees (0 north, 90 east) and height")
    ap.add_argument("--aa", type=int, default=1, help="samples a pixel side (2 = 4 samples)")
    ap.add_argument("--haze", type=float, default=0.0007)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    out = Path(a.out).resolve()
    grid, names = load(a.box)
    W, H = map(int, a.size.split("x"))
    yaw, pitch = math.radians(a.yaw), math.radians(a.pitch)
    fw = (-math.sin(yaw) * math.cos(pitch), -math.sin(pitch), math.cos(yaw) * math.cos(pitch))
    rt = (-math.cos(yaw), 0.0, -math.sin(yaw))
    upv = (rt[1] * fw[2] - rt[2] * fw[1], rt[2] * fw[0] - rt[0] * fw[2], rt[0] * fw[1] - rt[1] * fw[0])
    if upv[1] < 0:
        upv = tuple(-v for v in upv)
    az, alt = math.radians(a.sun[0]), math.radians(a.sun[1])
    sun = (math.sin(az) * math.cos(alt), math.sin(alt), -math.cos(az) * math.cos(alt))
    x1, y1, z1, x2, y2, z2 = a.box
    k = a.aa
    state = {"grid": grid, "nx": x2 - x1 + 1, "ny": y2 - y1 + 1, "nz": z2 - z1 + 1, "x1": x1, "y1": y1, "z1": z1,
             "colours": [colour(n) or (150, 150, 150) for n in names],
             "water": {i for i, n in enumerate(names) if n.split("[")[0].replace("minecraft:", "") == "water"},
             "glass": {i for i, n in enumerate(names) if any(w in n.split("[")[0] for w in GLASS_WORDS)},
             "sun": sun, "W": W, "H": H, "cam": tuple(a.camera), "basis": (fw, rt, upv), "fov": a.fov,
             "maxd": 1.8 * max(x2 - x1, z2 - z1), "haze": a.haze,
             "samples": [((i + 0.5) / k, (j + 0.5) / k) for i in range(k) for j in range(k)]}
    # thin blocks read as their colour at a fifth of a block: shown as solid, but darker
    for i, n in enumerate(names):
        if any(w in n for w in THIN_WORDS) and "glass" not in n:
            c = state["colours"][i]
            state["colours"][i] = tuple(v * 0.8 for v in c)
    chunks = [list(range(r, H, os.cpu_count() * 4)) for r in range(os.cpu_count() * 4)]
    rows = {}
    _init(state)
    with get_context("fork").Pool(os.cpu_count()) as pool:   # the workers share the grid, copy on write
        for part in pool.imap_unordered(render_rows, chunks):
            rows.update(dict(part))
    png(out, W, H, rows)
    print(f"rendered {W}x{H} from {len(names)} kinds of block: {out}")


if __name__ == "__main__":
    main()
