#!/usr/bin/env python3
"""Bugesera, Rwanda: the ground, real size, as a circuit under construction, in synn0's way.

Run from app/:
    python3 builds/rwanda/ground/gen.py order            # the tiles, lap first
    python3 builds/rwanda/ground/gen.py plan [STEP]      # a top-down picture of the plan (no world read)
    python3 builds/rwanda/ground/gen.py tile I J [--dry]  # one tile: chunks, cube, grids, put, compare, done
    python3 builds/rwanda/ground/gen.py loop [N]         # the next N tiles not done yet
    python3 builds/rwanda/ground/gen.py pads             # write builds/rwanda/pads.json for the other builders

Purpose: the land a Formula 1 circuit is being built in, on the south shore of Lake Kidogo
in the dry, red-earth farmland of Bugesera. Approach from the north-east down the main
straight; the focal point is the raised red-earth platform of the straight and the pits
(the pit building and the white tower will stand on it), above the lake arm. The rest is
a quiet backdrop: the lake and its marsh, dark forest belts, a patchwork of dry plots read
from the aerial photos, and between them the works: graded platforms, benched cuts, fill
slopes under matting, haul roads, spoil heaps, a compound pad, trenches and culvert rings.

Passes per tile (each put as soon as written): 1. ground (shell, lake, works, cover);
2. trunks, stumps and culvert rings; 3. crowns, plants and matting.

Terrain from the Tilezen joerd sources via AWS Open Data; land cover read from aerial
photographs (Imagery (c) Esri, Maxar, Earthstar Geographics and the GIS user community),
used as a guide only.
"""

import heapq
import json
import math
import os
import random
import re
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, os.getcwd())
sys.path.insert(0, str(Path(__file__).resolve().parent))
from bridge import geo  # noqa: E402
from bridge.cube import to_grid, load as load_grid  # noqa: E402
import landcover as LC  # noqa: E402

HERE = Path("builds/rwanda/ground")
RWA = Path("builds/rwanda")
TILES = HERE / "tiles"
F = json.load(open(RWA / "frame.json"))
BX1, BZ1, BX2, BZ2 = F["world_box"]
TILE = F["tile"]
BLEND = F["blend"]
NI = (BX2 - BX1) // TILE + 1
NJ = (BZ2 - BZ1) // TILE + 1
LAKE = 160                  # Lake Kidogo's surface, y
M = 26                      # margin planned round a tile, so tiles agree at their seams
CLEAR = 35                  # metres either side of the lap's centre: no plants
W_LAP = 22                  # graded platform, metres either side of the centre line
W_PIT = 50                  # on the inside along the main straight: pit lane and pit building
SHELL = 6
TREE_GRID = 6
SUN = (0.45, 0.75, 0.48)
CUBE_Y = (40, 150)          # the world's own ground here is about y 64 to 75
ROOT = Path(os.getcwd()).parent
BY = "synn0-rwanda"
NO_WORLD = False


# -- small helpers -------------------------------------------------------------------

def h32(*vals) -> int:
    v = 0x9E3779B1
    for a in vals:
        v ^= (int(a) * 0x85EBCA6B + 0xC2B2AE35 + (v << 6) + (v >> 2)) & 0xFFFFFFFF
        v = (v * 0x27D4EB2F) & 0xFFFFFFFF
    return v


def rnd(*vals) -> float:
    return h32(*vals) / 4294967296.0


def vnoise(x, z, s, seed=0):
    fx, fz = x / s, z / s
    ix, iz = math.floor(fx), math.floor(fz)
    tx, tz = fx - ix, fz - iz
    tx, tz = tx * tx * (3 - 2 * tx), tz * tz * (3 - 2 * tz)

    def g(a, b):
        return rnd(a, b, seed, 77) * 2 - 1
    top = g(ix, iz) * (1 - tx) + g(ix + 1, iz) * tx
    bot = g(ix, iz + 1) * (1 - tx) + g(ix + 1, iz + 1) * tx
    return top * (1 - tz) + bot * tz


def fbm(x, z, s, seed=0):
    return 0.6 * vnoise(x, z, s, seed) + 0.3 * vnoise(x, z, s / 2.3, seed + 1) + 0.1 * vnoise(x, z, s / 5, seed + 2)


def smoothstep(t):
    t = min(1.0, max(0.0, t))
    return t * t * (3 - 2 * t)


def bridge(*args, check=False):
    r = subprocess.run([sys.executable, "-m", "bridge", *args], cwd=ROOT, capture_output=True, text=True)
    if check and r.returncode:
        raise SystemExit(f"bridge {' '.join(args[:2])} failed: {r.stdout[-800:]} {r.stderr[-800:]}")
    return r


def status(text=""):
    bridge("status", "agent", BY, *([text] if text else []))


def in_box(x, z):
    return BX1 <= x <= BX2 and BZ1 <= z <= BZ2


def tile_of(x, z):
    return (x - BX1) // TILE, (z - BZ1) // TILE


def tile_box(i, j):
    x0, z0 = BX1 + TILE * i, BZ1 + TILE * j
    return x0, z0, min(BX2, x0 + TILE - 1), min(BZ2, z0 + TILE - 1)


def edge_dist(x, z):
    return min(x - BX1, BX2 - x, z - BZ1, BZ2 - z)


def edge_weight(x, z):
    return smoothstep(edge_dist(x, z) / BLEND)


real_y = LC.dem_y


def slope_at(x, z):
    d = 6
    gx = (real_y(x + d, z) - real_y(x - d, z)) / (2 * d)
    gz = (real_y(x, z + d) - real_y(x, z - d)) / (2 * d)
    return math.hypot(gx, gz)


# -- the lap ----------------------------------------------------------------------------

LAP = json.load(open(RWA / "lap_plan.json"))["points"]
LAP_LEN = LAP[-1]["s"] + 2
LX = [p["x"] + 0.5 for p in LAP]
LZ = [p["z"] + 0.5 for p in LAP]
LY = [p["track_y"] for p in LAP]
LS = [p["s"] for p in LAP]
NL = len(LAP)
BUCK = 20
_LB: dict = {}
for _k in range(NL):
    _LB.setdefault((int(LX[_k] // BUCK), int(LZ[_k] // BUCK)), []).append(_k)


def lap_near(x, z, limit=170.0):
    """(distance to the centre line, index of the nearest point, side +1 left / -1 right)."""
    px, pz = x + 0.5, z + 0.5
    bx, bz = int(px // BUCK), int(pz // BUCK)
    best, bk = limit * limit, -1
    for r in range(0, int(limit // BUCK) + 2):
        if bk >= 0 and (r - 1) * BUCK > math.sqrt(best):
            break
        for a in range(-r, r + 1):
            for b in (-r, r) if abs(a) != r else range(-r, r + 1):
                for k in _LB.get((bx + a, bz + b), ()):
                    d2 = (LX[k] - px) ** 2 + (LZ[k] - pz) ** 2
                    if d2 < best:
                        best, bk = d2, k
    if bk < 0:
        return 999.0, -1, 0
    # refine on the two segments either side
    d = math.sqrt(best)
    tx, tz = LX[(bk + 1) % NL] - LX[bk - 1], LZ[(bk + 1) % NL] - LZ[bk - 1]
    for k2 in ((bk - 1) % NL, (bk + 1) % NL):
        ax, az, cx, cz = LX[bk], LZ[bk], LX[k2], LZ[k2]
        dx, dz = cx - ax, cz - az
        L2 = dx * dx + dz * dz
        if L2:
            t = max(0, min(1, ((px - ax) * dx + (pz - az) * dz) / L2))
            d = min(d, math.hypot(px - ax - t * dx, pz - az - t * dz))
    cross = tx * (pz - LZ[bk]) - tz * (px - LX[bk])
    # x east, z south: heading north (tz < 0), a point to the west (px < x) is on the left
    side = 1 if cross < 0 else -1
    return d, bk, side


def s_dist(a, b):
    d = abs(a - b) % LAP_LEN
    return min(d, LAP_LEN - d)


def lap_halfwidth(k, side):
    """The graded platform's half width on one side at lap point k: wider on the inside
    (left) along the main straight, for the pit lane and pit building."""
    if side < 0:
        return W_LAP
    s = LS[k]
    # pits from s -110 (final curve's exit) to s 700 (after T1's braking), tapering 50 m
    a = s if s < LAP_LEN / 2 else s - LAP_LEN
    lo, hi, tp = -110, 700, 50
    if lo <= a <= hi:
        f = min(1.0, (a - lo) / tp, (hi - a) / tp)
        return W_LAP + (W_PIT - W_LAP) * smoothstep(f)
    return W_LAP


def straight_xc(z):
    """The main straight's centre x at a given z."""
    return 14860 - (27879 - z) * (16 / 620)


# -- pads for the buildings and the works ------------------------------------------------

_pads = None


def track_y_at_z(z):
    k = min(range(0, 320), key=lambda i: abs(LZ[i] - z))
    return LY[k]


def mean_real(pts):
    return sum(real_y(x, z) for x, z in pts) / len(pts)


def pads():
    """Level pads: (id, kind, frame, (a1, z1, a2, z2), level). frame 'u' means a1..a2 are
    offsets east of the main straight's centre line; 'x' means world x."""
    global _pads
    if _pads is not None:
        return _pads
    out = []
    # paddock: four bands stepping down west from the pit building, in six sections along z
    z0 = 27330
    for m in range(6):
        za, zb = z0 + 72 * m, z0 + 72 * m + 71
        zc = (za + zb) / 2
        prev = round(track_y_at_z(zc))
        for k in range(4):
            ua, ub = -50 - 30 * (k + 1), -50 - 30 * k - 1
            if k == 0:
                lvl = prev
            else:
                g = mean_real([(round(straight_xc(zc) + u), z) for u in (ua, (ua + ub) // 2, ub)
                               for z in (za, zc, zb)])
                lvl = min(prev - 3, max(prev - 6, round(g) + 2))
            out.append({"id": f"paddock_{k}_{m}", "kind": "paddock terrace", "frame": "u",
                        "rect": [ua, za, ub, zb], "level": lvl})
            prev = lvl
    # grandstands east of the straight
    for n, (za, zb) in enumerate([(27734, 27824), (27624, 27714), (27514, 27604), (27404, 27494)]):
        zc = (za + zb) / 2
        out.append({"id": f"stand_{n + 1}", "kind": "grandstand", "frame": "u", "rect": [23, za, 52, zb],
                    "level": round(track_y_at_z(zc))})
    # the site compound, inside the final curve
    cx = [(x, z) for x in range(14680, 14791, 10) for z in range(27920, 28041, 10)]
    out.append({"id": "compound", "kind": "site compound (cabins, containers, batching plant)", "frame": "x",
                "rect": [14680, 27920, 14790, 28040], "level": round(mean_real(cx))})
    _pads = out
    return out


def pad_e(p, x, z):
    """Distance from a cell to a pad (0 or less inside)."""
    a1, z1, a2, z2 = p["rect"]
    a = x - straight_xc(z) if p["frame"] == "u" else x
    da = max(a1 - a, a - a2 - 1, 0)
    dz = max(z1 - z, z - z2 - 1, 0)
    if da == 0 and dz == 0:
        return -min(a - a1, a2 - a, z - z1, z2 - z)
    return math.hypot(da, dz)


def write_pads():
    out = {"about": "Level pads graded by the ground builder (synn0-rwanda). frame 'u': rect is "
                    "[east offset from the main straight's centre line from, z from, to, z to], the centre line "
                    "x = 14860 - (27879 - z) * 16/620; frame 'x': [x1, z1, x2, z2] in world. level is the pad's top "
                    "block y (stand on level + 1). The lap's own platform is graded to track_y of the nearest lap "
                    f"point, {W_LAP} m either side of the centre line, {W_PIT} m on the inside (west) along the main "
                    "straight from the final curve's exit to after T1's braking (pit lane and pit building). "
                    "Culvert rings and trenches lie at the platform's edge in cuttings. The compound pad is bare: "
                    "cabins, containers and the batching plant are left to the buildings builder.",
           "pads": pads(), "heaps": heaps(), "haul_roads": [[list(p) for p in r["pts"]] for r in HAUL]}
    (RWA / "pads.json").write_text(json.dumps(out, indent=1))
    print(RWA / "pads.json")


# -- the profiles of cuts and fills ------------------------------------------------------

def cut_hi(e):
    """Highest ground at e metres beyond a platform in a cutting: raw benches, a 3-block
    face then a 4-block bench."""
    return 3 * math.ceil(e / 4)


def fill_lo(e):
    """Lowest ground at e metres beyond a platform on fill: a slope of 2 in 3."""
    return e * 0.66


# -- haul roads and spoil heaps (global, so tiles agree) ---------------------------------

HAUL = [  # earth haul roads, 8 m: (x, z) points; each follows the graded ground
    {"w": 8, "pts": [(14735, 28045), (14700, 28140), (14640, 28230)]},                 # compound -> south road
    {"w": 8, "pts": [(14735, 27920), (14760, 27860), (14775, 27780), (14770, 27700)]},  # compound -> paddock
    {"w": 8, "pts": [(14660, 27330), (14640, 27260), (14700, 27200)]},                 # paddock -> T1/T2
    {"w": 8, "pts": [(14910, 27610), (14990, 27620), (15040, 27700)]},                 # stands -> east
    {"w": 8, "pts": [(14250, 27640), (14180, 27700), (14100, 27720)]},                 # lake esses -> crest
    {"w": 8, "pts": [(13760, 26900), (13700, 27000), (13650, 27120)]},                 # back straight dip -> south
    {"w": 8, "pts": [(13420, 27200), (13480, 27300), (13560, 27380)]},                 # forest loop -> hill B
]


def _poly_d(pts, x, z):
    best = 1e9
    for (ax, az), (bx, bz) in zip(pts, pts[1:]):
        dx, dz = bx - ax, bz - az
        L = dx * dx + dz * dz
        t = 0 if L == 0 else max(0, min(1, ((x - ax) * dx + (z - az) * dz) / L))
        best = min(best, math.hypot(x - ax - t * dx, z - az - t * dz))
    return best


_heaps = None


def heaps():
    """Spoil heaps: (x, z, radius, height), near the lap's cuttings, off pads and water."""
    global _heaps
    if _heaps is not None:
        return _heaps
    out = []
    G = 110
    for gx in range(BX1 // G, BX2 // G + 1):
        for gz in range(BZ1 // G, BZ2 // G + 1):
            x = gx * G + h32(gx, gz, 11) % G
            z = gz * G + h32(gx, gz, 12) % G
            if edge_dist(x, z) < 230 or rnd(gx, gz, 13) > 0.6:
                continue
            d, k, side = lap_near(x, z)
            if k < 0:
                continue
            e = d - lap_halfwidth(k, side)
            if not (14 <= e <= 45):
                continue
            if any(pad_e(p, x, z) < 25 for p in pads()):
                continue
            if LC.cls_at(x, z) == "W" or real_y(x, z) < LAKE + 4 or slope_at(x, z) > 0.12:
                continue
            if any(_poly_d(r["pts"], x, z) < 18 for r in HAUL):
                continue
            r = 7 + 7 * rnd(gx, gz, 14)
            out.append([x, z, round(r, 1), round(3 + 4 * rnd(gx, gz, 15), 1)])
    _heaps = out
    return out


def heap_h(x, z):
    best = 0.0
    for hx, hz, r, hh in heaps():
        if abs(x - hx) > r + 3 or abs(z - hz) > r + 3:
            continue
        rr = r * (1 + 0.18 * vnoise(x, z, 5, h32(hx, hz)))
        d = math.hypot(x - hx, (z - hz) * 1.3)
        if d < rr:
            best = max(best, hh * min(1.0, 1.35 * (1 - (d / rr) ** 2)))
    return best


# -- culvert rings, along the lap in its cuttings -------------------------------------------

def culvert_sites():
    """(x, z, axis, level): concrete rings lying at the platform's edge in cuttings."""
    out = []
    for s in range(140, LAP_LEN, 260):
        k = s // 2
        tx, tz = LX[(k + 1) % NL] - LX[k - 1], LZ[(k + 1) % NL] - LZ[k - 1]
        n = math.hypot(tx, tz)
        tx, tz = tx / n, tz / n
        for side in (-1, 1):
            # left normal (heading north, left is west): (tz, -tx) * ... in x east z south
            nx, nz = (tz, -tx) if side > 0 else (-tz, tx)
            w = lap_halfwidth(k, side)
            px, pz = LX[k] + nx * (w + 6), LZ[k] + nz * (w + 6)
            if real_y(px, pz) > LY[k] + 2.5:   # a cutting on this side
                ax = "x" if abs(tx) > abs(tz) else "z"
                for j in range(3):   # three rings in a row along the edge
                    qx = LX[k] + nx * (w - 3.5) + tx * (j * 3.5 - 3.5)
                    qz = LZ[k] + nz * (w - 3.5) + tz * (j * 3.5 - 3.5)
                    out.append((math.floor(qx), math.floor(qz), ax, round(LY[k])))
                break
    return out


CULVERTS = culvert_sites()


def ring_cells(x, z, ax, lvl):
    """A concrete ring 3 across lying on its side, 2 long: the ring's blocks."""
    cells = {}
    for t in (0, 1):
        for a in (-1, 0, 1):
            for b in (0, 1, 2):
                if a == 0 and b == 1:
                    continue
                y = lvl + 1 + b
                if ax == "z":   # axis along z: the ring's face is in x-y
                    c = (x + a, y, z + t)
                else:
                    c = (x + t, y, z + a)
                blk = "smooth_stone" if b != 1 else "light_gray_concrete"
                cells[c] = blk
    return cells


# -- the world's own ground ---------------------------------------------------------------

VEG = ("leaves", "log", "wood", "short_grass", "tall_grass", "fern", "vine", "bush", "sapling", "mushroom",
       "bamboo", "cane", "kelp", "seagrass", "dandelion", "poppy", "tulip", "orchid", "allium", "bluet",
       "daisy", "cornflower", "lily", "berry", "pumpkin", "melon", "cocoa", "lichen", "carpet", "dripleaf",
       "petals", "litter", "cactus", "wildflowers", "rose", "peony", "lilac", "sunflower", "torchflower",
       "pitcher", "hanging_roots", "spore", "azalea", "propagule", "eyeblossom", "creaking", "pale_moss",
       "dry_grass", "snow")
AIRS = ("air", "cave_air", "void_air")
_world = None
NATURAL: dict = {}
_SOLID: dict = {}


def world():
    global _world
    if _world is None:
        from bridge.common import load_env
        from bridge import worlds
        from bridge.region import World
        load_env()
        _world = World(os.environ.get("WORLD_REGION_DIR") or worlds.region_dir())
    return _world


def is_ground(b):
    if b in AIRS:
        return False
    if b == "grass_block" or b.startswith("grass_block["):
        return True
    if b.startswith("water") or b.startswith("lava"):
        return True
    return not any(v in b for v in VEG)


def read_column(x, z):
    key = (x >> 4, z >> 4)
    secs = world()._chunk(*key)
    if not secs:
        return None
    if key not in _SOLID:
        _SOLID[key] = sorted((sy for sy, sec in secs.items()
                              if not (sec[0] in AIRS and sec.count(sec[0]) == 4096)), reverse=True)
    top, ground = None, None
    for sy in _SOLID[key]:
        sec = secs[sy]
        for ly in range(15, -1, -1):
            b = sec[(ly << 8) | ((z & 15) << 4) | (x & 15)]
            if b in AIRS:
                continue
            y = sy * 16 + ly
            if top is None:
                top = y
            if is_ground(b):
                ground = y
                break
        if ground is not None:
            break
    if ground is None:
        return None
    return ground, min(top, ground + 40)


def natural_tile_cache(i, j):
    path = HERE / "natural" / f"{i}_{j}.json"
    if path.exists():
        raw = json.loads(path.read_text())
        return {tuple(map(int, k.split(","))): (tuple(v) if v else None) for k, v in raw.items()}
    return None


def natural(x, z):
    if NO_WORLD:
        return (68, 68)
    if (x, z) in NATURAL:
        return NATURAL[x, z]
    i, j = tile_of(x, z)
    if 0 <= i < NI and 0 <= j < NJ and (i, j) in done_tiles():
        cache = natural_tile_cache(i, j)
        if cache is not None:
            NATURAL.update(cache)
            if (x, z) in NATURAL:
                return NATURAL[x, z]
    v = read_column(x, z)
    NATURAL[x, z] = v
    return v


def survey_tile(i, j):
    x1, z1, x2, z2 = tile_box(i, j)
    rec = natural_tile_cache(i, j)
    if rec is not None:
        NATURAL.update(rec)
    name = f"rwanda-ground-survey-{i}-{j}"
    at = [BX1 + TILE * i + TILE // 2, CUBE_Y[0], BZ1 + TILE * j + TILE - 1]
    bridge("cube", "--at", *map(str, at), "--facing", "north", "--size", str(TILE), str(CUBE_Y[1] - CUBE_Y[0]),
           str(TILE), "--name", name, check=True)
    from bridge import ledger
    path = Path("out") / f"{ledger.slug(name)}.grid.json"
    _, (w, h, d), cells = load_grid(path)
    cols: dict = {}
    for (r, u, f), b in cells.items():
        if b in AIRS or b.split("[")[0] in AIRS:
            continue
        x, z, y = at[0] + r, at[2] - f, at[1] + u
        c = cols.setdefault((x, z), [None, None])
        if c[1] is None or y > c[1]:
            c[1] = y
        if is_ground(b) and (c[0] is None or y > c[0]):
            c[0] = y
    n = 0
    for x in range(x1, x2 + 1):
        for z in range(z1, z2 + 1):
            if (x, z) in NATURAL and NATURAL[x, z] is not None:
                continue
            c = cols.get((x, z))
            if c and c[0] is not None:
                NATURAL[x, z] = (c[0], min(c[1], c[0] + 40))
                n += 1
    path.unlink(missing_ok=True)
    return n


_T: dict = {}


def target(x, z):
    """Real ground, eased to the world's own ground within BLEND of the box's edge."""
    if (x, z) in _T:
        return _T[x, z]
    r = real_y(x, z)
    w = edge_weight(x, z)
    if w < 1:
        nat = natural(x, z)
        n = nat[0] if nat else 66
        r = n + (r - n) * w
    _T[x, z] = r
    return r


def is_water(x, z):
    return LC.cls_at(x, z) == "W" and edge_dist(x, z) >= 175 and in_box(x, z)


def done_tiles():
    p = RWA / "ground_done.json"
    if not p.exists():
        return set()
    try:
        return {tuple(v) for v in json.loads(p.read_text())}
    except json.JSONDecodeError:
        return set()


def mark_done(i, j):
    p = RWA / "ground_done.json"
    done = json.loads(p.read_text()) if p.exists() else []
    if [i, j] not in done:
        done.append([i, j])
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(done))
    tmp.replace(p)


def bfs_dist(region, sources, limit):
    x1, z1, x2, z2 = region
    dist = {c: 0 for c in sources}
    front = list(sources)
    for d in range(1, limit + 1):
        nxt = []
        for x, z in front:
            for dx in (-1, 0, 1):
                for dz in (-1, 0, 1):
                    c = (x + dx, z + dz)
                    if c not in dist and x1 <= c[0] <= x2 and z1 <= c[1] <= z2:
                        dist[c] = d
                        nxt.append(c)
        front = nxt
    return dist


def edist(region, sources, limit):
    """Euclidean distance from source cells (nearest-seed propagation), up to limit."""
    x1, z1, x2, z2 = region
    best = {}
    hq = []
    for c in sources:
        best[c] = (0.0, c)
        heapq.heappush(hq, (0.0, c, c))
    while hq:
        d, c, s = heapq.heappop(hq)
        if best.get(c, (1e9,))[0] < d:
            continue
        for dx in (-1, 0, 1):
            for dz in (-1, 0, 1):
                n = (c[0] + dx, c[1] + dz)
                if not (x1 <= n[0] <= x2 and z1 <= n[1] <= z2):
                    continue
                nd = math.hypot(n[0] - s[0], n[1] - s[1])
                if nd <= limit and nd < best.get(n, (1e9,))[0]:
                    best[n] = (nd, s)
                    heapq.heappush(hq, (nd, n, s))
    return {c: v[0] for c, v in best.items()}


# -- one tile: the plan -------------------------------------------------------------------

class Plan:
    def __init__(self, i, j, x1=None, z1=None, x2=None, z2=None):
        if x1 is None:
            self.tx1, self.tz1, self.tx2, self.tz2 = tile_box(i, j)
        else:
            self.tx1, self.tz1, self.tx2, self.tz2 = x1, z1, x2, z2
        self.i, self.j = i, j
        self.rx1, self.rz1, self.rx2, self.rz2 = self.tx1 - M, self.tz1 - M, self.tx2 + M, self.tz2 + M
        self.reg = (self.rx1, self.rz1, self.rx2, self.rz2)

    def own(self, x, z):
        return self.tx1 <= x <= self.tx2 and self.tz1 <= z <= self.tz2 and in_box(x, z)

    def cells(self):
        for z in range(self.rz1, self.rz2 + 1):
            for x in range(self.rx1, self.rx2 + 1):
                yield x, z

    def make(self):
        reg = self.reg
        x1, z1, x2, z2 = reg
        # water and the distance to it (shores ease down to the lake)
        wreg = (x1 - 40, z1 - 40, x2 + 40, z2 + 40)
        wsrc = [(x, z) for z in range(wreg[1], wreg[3] + 1) for x in range(wreg[0], wreg[2] + 1) if is_water(x, z)]
        self.wd0 = edist(wreg, wsrc, 40) if wsrc else {}
        # the lap, pads and features
        self.lap = {}
        self.fix = {}       # (x, z) -> (level, what): 'lap', 'pad:<id>'
        self.lo, self.hi = {}, {}
        self.kind = {}      # works ground: 'plat', 'pad', 'cut', 'fill', 'heap', 'road'
        self.mat = {}
        near_pads = [p for p in pads() if min(pad_e(p, x, z) for x, z in ((x1, z1), (x2, z1), (x1, z2), (x2, z2),
                                                                           ((x1 + x2) // 2, (z1 + z2) // 2)))
                     < 260]
        self.t = {}
        for c in self.cells():
            x, z = c
            t = target(x, z)
            wd = self.wd0.get(c)
            if wd is not None and not is_water(x, z):
                if t > LAKE:
                    t = LAKE + 0.6 + (t - LAKE - 0.6) * smoothstep(wd / 40)
                t = max(t, LAKE)
            self.t[c] = t
            d, k, side = lap_near(x, z)
            self.lap[c] = (d, k, side)
            hi, lo = 999, -999
            if k >= 0:
                L = round(LY[k])
                e = d - lap_halfwidth(k, side)
                if e <= 0:
                    self.fix[c] = (L, "lap")
                elif e < 80:
                    hi = min(hi, L + cut_hi(e))
                    lo = max(lo, L - fill_lo(e))
            for p in near_pads:
                e = pad_e(p, x, z)
                if e <= 0:
                    if c not in self.fix:
                        self.fix[c] = (p["level"], "pad:" + p["id"])
                elif e < 80:
                    hi = min(hi, p["level"] + cut_hi(e))
                    lo = max(lo, p["level"] - fill_lo(e))
            self.hi[c], self.lo[c] = hi, lo
        # the surface before roads and heaps
        surf = {}
        for c in self.cells():
            if c in self.fix:
                surf[c] = self.fix[c][0]
                continue
            y = math.floor(self.t[c] + 0.5)
            lo, hi = self.lo[c], self.hi[c]
            lo_i = math.ceil(lo - 0.01) if lo > -999 else -999
            if lo_i > hi:
                y2 = lo_i
            else:
                y2 = min(max(y, lo_i), hi)
            if y2 < y:
                self.kind[c] = "cut"
            elif y2 > y:
                self.kind[c] = "fill"
            surf[c] = y2
        # haul roads: the graded ground averaged along the road, 1 up for 1 across beside it
        self.road = {}
        for r in HAUL:
            pts = r["pts"]
            xs = [p[0] for p in pts]
            zs = [p[1] for p in pts]
            if max(xs) < x1 - 60 or min(xs) > x2 + 60 or max(zs) < z1 - 60 or min(zs) > z2 + 60:
                continue
            for c in self.cells():
                if c in self.fix:
                    continue
                dd = _poly_d(pts, c[0] + 0.5, c[1] + 0.5)
                if dd <= r["w"] / 2:
                    self.road[c] = dd
        if self.road:
            # level of each road cell: mean of the graded ground within 14 m along the road
            rs = list(self.road)
            lvl = {}
            for c in rs:
                acc, n = 0.0, 0
                for dx in range(-14, 15, 2):
                    for dz in range(-14, 15, 2):
                        q = (c[0] + dx, c[1] + dz)
                        if q in self.road or q in self.fix:
                            v = surf.get(q)
                            if v is not None:
                                acc += v
                                n += 1
                lvl[c] = round(acc / n) if n else surf[c]
            for c in rs:
                surf[c] = lvl[c]
                self.kind[c] = "road"
            # 1 up for 1 across beside the road
            for c in rs:
                for dx in range(-4, 5):
                    for dz in range(-4, 5):
                        q = (c[0] + dx, c[1] + dz)
                        if q in self.road or q in self.fix or q not in surf:
                            continue
                        dd = max(abs(dx), abs(dz))
                        if surf[q] > lvl[c] + dd:
                            surf[q] = lvl[c] + dd
                            self.kind[q] = "cut"
                        elif surf[q] < lvl[c] - dd:
                            surf[q] = lvl[c] - dd
                            self.kind[q] = "fill"
        # spoil heaps
        self.heap = {}
        for c in self.cells():
            if c in self.fix or c in self.road:
                continue
            hh = heap_h(*c)
            if hh >= 0.5:
                self.heap[c] = hh
                surf[c] += round(hh)
                self.kind[c] = "heap"
        self.surf = surf
        # water: the lake at y 160, its bed sloping from the shore
        self.water = {}
        wcells = [c for c in self.cells() if is_water(*c) and c not in self.fix and c not in self.road
                  and c not in self.heap and self.lo[c] <= LAKE]
        wset = set(wcells)
        land = [c for c in self.cells() if c not in wset]
        sh = bfs_dist(reg, land, 12)
        self.shore = sh
        for c in wcells:
            dsh = sh.get(c, 13)
            depth = 1 + min(6, int(dsh / 2.2))
            self.water[c] = (LAKE, LAKE - depth)
        # land next to water: at least the lake's level (the rim holds it)
        for c in land:
            if c in self.fix:
                continue
            x, z = c
            if any((x + a, z + b) in wset for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1))):
                if surf[c] < LAKE:
                    surf[c] = LAKE
        self.wd = bfs_dist(reg, wcells, 6)
        # disturbance: where the works changed the ground
        self.works = {c for c in self.cells() if c in self.fix or c in self.kind}
        self.wdist = bfs_dist(reg, list(self.works), 8)
        return self

    def top(self, c):
        if c in self.water:
            return self.water[c][1]
        return self.surf[c]

    # -- what the surface is made of ----------------------------------------------------------

    def is_marsh(self, c):
        return c not in self.works and (self.wd.get(c, 99) <= 4 or
                                        (self.t[c] < LAKE + 4.5 and self.wd0.get(c, 99) < 40) or
                                        (self.t[c] < LAKE + 5.5 and 14300 < c[0] < 14800 and 26950 < c[1] < 27650))

    def field(self, x, z):
        """A dry plot's colour from the photo, smoothed over about 6 m: (lum, red)."""
        ls = rs = 0
        for a in (-3, 0, 3):
            for b in (-3, 0, 3):
                ls += LC.lum_at(x + a, z + b)
                rs += LC.red_at(x + a, z + b)
        return ls / 9, rs / 9

    def surface_block(self, x, z):
        c = (x, z)
        y = self.surf[c]
        n = fbm(x, z, 14, 3)
        n2 = vnoise(x, z, 4, 4)
        if c in self.fix:
            what = self.fix[c][1]
            if what == "pad:compound" or what.startswith("pad:stand"):
                return "gravel" if n < -0.1 else ("coarse_dirt" if n2 < 0.2 else "packed_mud")
            if what == "lap":
                d, k, side = self.lap[c]
                e = d - lap_halfwidth(k, side)
                if e > -1.5 and self.t[c] > y + 2:
                    return "gravel"   # the trench's bed, set below
                # graded red earth: compacted lanes run along the lap
                if n < -0.35:
                    return "coarse_dirt"
                if n > 0.45 and n2 > 0:
                    return "red_sand"
                lane = int(d) % 9
                if lane in (3, 4) and n2 > -0.3 and vnoise(x, z, 70, 5) > 0.15:
                    return "packed_mud"
                return "terracotta"
            # paddock terraces: red earth
            if n < -0.4:
                return "coarse_dirt"
            return "packed_mud" if n2 > 0.45 else "terracotta"
        kind = self.kind.get(c)
        if kind == "road":
            dd = self.road[c]
            if 1.2 < dd < 2.4 and n2 > -0.5:
                return "gravel"   # wheel ruts
            return "packed_mud" if n > -0.3 else "coarse_dirt"
        if kind == "heap":
            hh = self.heap[c]
            if hh < 1.5:
                return "coarse_dirt"
            return "red_sand" if (hh > 3.5 and n2 > -0.4) else "terracotta"
        if kind == "cut":
            return "terracotta" if n2 > -0.35 else "red_terracotta"
        if kind == "fill":
            return "coarse_dirt" if n2 < -0.1 else ("dirt" if n < 0 else "terracotta")
        # natural ground
        if self.is_marsh(c):
            v = fbm(x, z, 6, 13)
            if self.wd.get(c, 99) <= 1:
                return "mud" if v < 0.1 else "moss_block"
            return "mud" if v < -0.35 else ("moss_block" if v < 0.05 else "grass_block")
        cls = LC.cls_at(x, z)
        if cls in ("P", "B"):   # earth roads and yards
            return "packed_mud" if n2 > -0.2 else "coarse_dirt"
        if cls == "T":
            if n < -0.4:
                return "podzol"
            return "coarse_dirt" if n2 > 0.55 else "grass_block"
        lum, red = self.field(x, z)
        if red < -2 and lum < 105:      # green: grass, crops, scrub
            return "moss_block" if lum < 70 and n2 < 0 else "grass_block"
        # dry plots, dark to light: coarse dirt, dirt, terracotta, packed mud
        if lum < 88:
            return "coarse_dirt"
        if lum < 100:
            return "terracotta" if red > 18 else "dirt"
        if lum < 116:
            return "grass_block" if red < 4 else ("terracotta" if red > 16 else "dirt")
        return "packed_mud" if red > 8 else "grass_block"

    def under(self, x, y, z, s, blk):
        """The ground below the surface: soil, then red earth in bands."""
        k = s - y
        if blk in ("mud", "moss_block") and k <= 2:
            return "mud"
        if k <= 2 and blk in ("grass_block", "dirt", "coarse_dirt", "podzol", "packed_mud"):
            return "dirt"
        if blk == "gravel" and k <= 1:
            return "gravel"
        if blk == "red_sand" and k <= 1:
            return "red_sandstone"
        band = (y + int(3 * vnoise(x, z, 40, 8))) % 9
        if band == 0:
            return "brown_terracotta"
        if band == 5 and vnoise(x + y, z, 12, 9) > -0.2:
            return "red_terracotta"
        return "terracotta"

    def plant(self, x, z, surface):
        c = (x, z)
        if c in self.works or c in self.water or self.lap[c][0] < CLEAR + 1:
            return None
        if self.wdist.get(c, 99) <= 1:
            return None
        if surface not in ("grass_block", "podzol", "moss_block", "coarse_dirt", "dirt", "mud"):
            return None
        r = rnd(x, z, 21)
        if self.is_marsh(c):
            if self.wd.get(c, 99) == 1 and surface == "mud" and r < 0.35:
                return "sugar_cane"   # reeds at the water's edge
            if surface in ("grass_block", "moss_block") and r < 0.45:
                return "tall_grass[half=lower]" if r < 0.25 else "short_grass"
            if r > 0.985:
                return "firefly_bush"
            return None
        cls = LC.cls_at(x, z)
        if cls == "T":
            if r < 0.2:
                return f"leaf_litter[facing={'north east south west'.split()[h32(x, z, 3) % 4]}," \
                       f"segment_amount={1 + h32(x, z, 4) % 4}]"
            if vnoise(x, z, 9, 22) > 0.25 and r < 0.4:
                return "fern"
            if surface == "grass_block" and r < 0.3:
                return "short_grass"
            return None
        if cls in ("P", "B"):
            return None
        # fields and grass: straw-coloured dry grass in patches, bushes now and then
        dry = vnoise(x, z, 11, 23)
        if surface in ("grass_block", "coarse_dirt", "dirt"):
            if dry > 0.3 and r < 0.3:
                return "tall_dry_grass" if r < 0.08 else "short_dry_grass"
            if surface == "grass_block" and vnoise(x, z, 6, 24) > 0.1 and r < 0.3:
                return "short_grass"
            if r > 0.996:
                return "bush"
        return None


# -- trees ------------------------------------------------------------------------------------
# Leaf rule: base leaves on a world checkerboard ((x + y + z) even) so they touch only
# diagonally; a shading layer patched over the odd cells, darker inside and away from the sun.

def place_crown(cells_e, centre, kind, wx, wy, wz, leaves):
    sx, sy, sz = SUN
    if kind == "umbrella":
        lit_base, dark_base = "acacia_leaves[persistent=true]", "jungle_leaves[persistent=true]"
        shade_lit, shade_dark = "azalea_leaves[persistent=true]", "dark_oak_leaves[persistent=true]"
    else:
        lit_base, dark_base = "jungle_leaves[persistent=true]", "dark_oak_leaves[persistent=true]"
        shade_lit, shade_dark = "azalea_leaves[persistent=true]", "dark_oak_leaves[persistent=true]"
    cx, cy, cz = centre
    for (dx, dy, dz), e in cells_e.items():
        x, y, z = wx + dx, wy + dy, wz + dz
        ox, oy, oz = dx - cx, dy - cy, dz - cz
        n = math.sqrt(ox * ox + oy * oy + oz * oz) or 1
        lit = (ox * sx + oy * sy + oz * sz) / n > -0.1
        if (x + y + z) % 2 == 0:
            leaves[dx, dy, dz] = lit_base if lit else dark_base
        else:
            patch = vnoise(x, z + 3 * y, 3.0, 91)
            if e < 0.55:
                if patch > -0.35:
                    leaves[dx, dy, dz] = shade_dark
            elif patch > 0.05:
                leaves[dx, dy, dz] = shade_lit if lit else shade_dark


def broadleaf(seed, height, wx, wy, wz, small=False):
    """A dense, round-crowned tree of the forest belts: a short trunk forking into limbs,
    a round crown of a few sub-crowns, a dead branch now and then."""
    R = random.Random(seed)
    wood, leaves = {}, {}
    log = "jungle_log"
    H = height
    lean = R.uniform(0, 2 * math.pi)
    la = R.uniform(0.05, 0.18)
    lx, lz = math.cos(lean) * la, math.sin(lean) * la
    fork = max(2, int(H * R.uniform(0.35, 0.5)))
    for y in range(0, fork + 1):
        wood[round(lx * y), y, round(lz * y)] = log
    tx, tz = round(lx * fork), round(lz * fork)
    rx = max(2.5, min(6.0, H * R.uniform(0.38, 0.46)))
    ry = rx * R.uniform(0.65, 0.8)
    cy = fork + ry + R.uniform(0.5, 1.5)
    blobs = [(tx, cy, tz, rx * 0.8, ry * 0.85)]
    for _ in range(R.randrange(2, 5) if not small else 1):
        a = R.uniform(0, 2 * math.pi)
        d = rx * R.uniform(0.4, 0.7)
        bx, bz = tx + math.cos(a) * d, tz + math.sin(a) * d
        by = cy + R.uniform(-ry * 0.4, ry * 0.25)
        br = rx * R.uniform(0.45, 0.65)
        blobs.append((bx, by, bz, br, br * 0.75))
        n = int(max(abs(bx - tx), abs(by - fork), abs(bz - tz))) + 1
        for s in range(1, n):
            p = (round(tx + (bx - tx) * s / n), round(fork + (by - fork) * s / n), round(tz + (bz - tz) * s / n))
            horiz = abs(by - fork) < max(abs(bx - tx), abs(bz - tz))
            ax = "x" if abs(bx - tx) >= abs(bz - tz) else "z"
            if s < n * 0.7:
                wood[p] = f"{log}[axis={ax}]" if horiz else log
            elif p not in wood:
                wood[p] = "jungle_fence"
    cells = {}
    for bx, by, bz, br, bry in blobs:
        for dx in range(math.floor(bx - br), math.ceil(bx + br) + 1):
            for dy in range(math.floor(by - bry), math.ceil(by + bry) + 1):
                for dz in range(math.floor(bz - br), math.ceil(bz + br) + 1):
                    e = ((dx - bx) / br) ** 2 + ((dy - by) / bry) ** 2 + ((dz - bz) / br) ** 2
                    e += 0.3 * (R.random() - 0.5)
                    if e <= 1:
                        cells[dx, dy, dz] = min(cells.get((dx, dy, dz), 9), e)
    cells = {k: v for k, v in cells.items() if v >= 0.3 and k not in wood}
    place_crown(cells, (tx, cy, tz), "broad", wx, wy, wz, leaves)
    if R.random() < 0.3:
        y = R.randrange(2, max(3, fork))
        dx, dz = R.choice([(1, 0), (-1, 0), (0, 1), (0, -1)])
        wood[round(lx * y) + dx, y, round(lz * y) + dz] = "jungle_fence"
    for dx, dz in R.sample([(1, 0), (-1, 0), (0, 1), (0, -1)], R.randrange(1, 3)):
        wood[dx, 0, dz] = f"{log}[axis={'x' if dx else 'z'}]"
    return wood, leaves


def umbrella(seed, height, wx, wy, wz):
    """A lone tree of the dry fields: a grey leaning trunk forking into two or three limbs,
    each holding a flat, airy pad of leaves; the pads together make a wide flat top."""
    R = random.Random(seed)
    wood, leaves = {}, {}
    H = height
    lean = R.uniform(0, 2 * math.pi)
    la = R.uniform(0.05, 0.2)
    lx, lz = math.cos(lean) * la, math.sin(lean) * la
    fork = max(2, int(H * R.uniform(0.45, 0.6)))
    for y in range(0, fork + 1):
        wood[round(lx * y), y, round(lz * y)] = "acacia_log"
    tx, tz = round(lx * fork), round(lz * fork)
    pads_ = []
    nlimb = R.randrange(2, 4)
    a0 = R.uniform(0, 2 * math.pi)
    for k in range(nlimb):
        a = a0 + k * 2 * math.pi / nlimb + R.uniform(-0.5, 0.5)
        L = R.uniform(2.0, 4.0)
        top = H - R.randrange(0, 2)
        ex, ez = tx + math.cos(a) * L, tz + math.sin(a) * L
        n = max(1, top - fork)
        for s in range(1, n + 1):
            p = (round(tx + (ex - tx) * s / n), fork + s, round(tz + (ez - tz) * s / n))
            wood.setdefault(p, "acacia_log" if s < n * 0.6 else "acacia_fence")
        pads_.append((ex, top + 0.8, ez, R.uniform(2.6, 4.0)))
    pads_.append((tx, H + 0.5, tz, R.uniform(2.4, 3.2)))
    cells = {}
    for px, py, pz, pr in pads_:
        pry = 0.9
        for dx in range(math.floor(px - pr), math.ceil(px + pr) + 1):
            for dy in range(math.floor(py - pry), math.ceil(py + pry) + 1):
                for dz in range(math.floor(pz - pr), math.ceil(pz + pr) + 1):
                    e = ((dx - px) / pr) ** 2 + ((dy - py) / pry) ** 2 + ((dz - pz) / pr) ** 2
                    e += 0.3 * (R.random() - 0.5)
                    if e <= 1 and (dx, dy, dz) not in wood:
                        cells[dx, dy, dz] = min(cells.get((dx, dy, dz), 9), max(e, 0.6))
    place_crown(cells, (tx, H, tz), "umbrella", wx, wy, wz, leaves)
    return wood, leaves


def tree_for(x, z, kind):
    seed = h32(x, z, 99)
    R = random.Random(seed)
    if kind == "umbrella":
        return umbrella(seed, R.randrange(6, 10), x, 0, z)
    H = {"broad": R.randrange(8, 14), "small": R.randrange(5, 8)}[kind]
    return broadleaf(seed, H, x, 0, z, small=(kind == "small"))


RADIUS = {"broad": 6, "small": 3, "umbrella": 6}


def tdens(x, z, r):
    n = t = 0
    for a in range(-r, r + 1, 4):
        for b in range(-r, r + 1, 4):
            n += 1
            t += LC.cls_at(x + a, z + b) == "T"
    return t / n


def tree_sites(p: Plan):
    """(x, z, kind, stump): trees where the photos show canopy; a stump where the works
    have cleared one."""
    out = []
    reach = 8
    for gx in range((p.tx1 - reach) // TREE_GRID, (p.tx2 + reach) // TREE_GRID + 1):
        for gz in range((p.tz1 - reach) // TREE_GRID, (p.tz2 + reach) // TREE_GRID + 1):
            x = gx * TREE_GRID + h32(gx, gz, 1) % TREE_GRID
            z = gz * TREE_GRID + h32(gx, gz, 2) % TREE_GRID
            c = (x, z)
            if c not in p.surf or not in_box(x, z):
                continue
            if tdens(x, z, 2) < 0.5:
                continue
            dense = tdens(x, z, 16)
            pick = rnd(gx, gz, 4)
            if dense > 0.5:
                kind = "broad" if pick < 0.85 else "small"
            elif dense > 0.2:
                kind = "broad" if pick < 0.5 else ("umbrella" if pick < 0.8 else "small")
            else:
                if rnd(gx, gz, 3) > 0.7:
                    continue
                kind = "umbrella" if pick < 0.7 else "small"
            rad = RADIUS[kind]
            cleared = c in p.works or p.wdist.get(c, 99) <= rad // 2 + 1 or p.lap[c][0] < CLEAR + rad
            if c in p.water or p.wd.get(c, 99) <= 1:
                continue
            if cleared:
                if c in p.fix or c in p.road or p.lap[c][0] < W_LAP + 6:
                    continue
                out.append((x, z, kind, True))
            else:
                out.append((x, z, kind, False))
    return out


# -- writing the tile ---------------------------------------------------------------------------

def to_local(p: Plan, x, y, z, ybase):
    x0 = BX1 + TILE * p.i + TILE // 2
    z2 = BZ1 + TILE * p.j + TILE - 1
    return (x - x0, y - ybase, z2 - z)


def build(i, j):
    p = Plan(i, j).make()
    ground, plants, trunks, crowns = {}, {}, {}, {}
    dams = []
    done = done_tiles()
    natural_rec = {}
    for z in range(p.tz1, p.tz2 + 1):
        for x in range(p.tx1, p.tx2 + 1):
            if not in_box(x, z):
                continue
            c = (x, z)
            nat = natural(x, z)
            natural_rec[f"{x},{z}"] = nat
            s = p.surf[c]
            top = p.top(c)
            nb = [p.top(n) for n in ((x + 1, z), (x - 1, z), (x, z + 1), (x, z - 1)) if n in p.surf]
            thick = max(SHELL, top - min(nb) + 2) if nb else SHELL
            if c in p.water:
                lvl, bed = p.water[c]
                dammed = any(not p.own(*n) and in_box(*n) and tile_of(*n) not in done and n in p.water
                             for n in ((x + 1, z), (x - 1, z), (x, z + 1), (x, z - 1)))
                ground[x, bed, z] = "mud" if bed < lvl - 2 else ("clay" if rnd(x, z, 41) < 0.5 else "mud")
                for y in range(bed - 1, bed - thick, -1):
                    ground[x, y, z] = "dirt" if y > bed - 3 else "stone"
                sh = p.shore.get(c, 13)
                mat = sh <= 7 and vnoise(x, z, 9, 71) > 0.2 and not dammed
                for y in range(bed + 1, lvl + 1):
                    if dammed:
                        ground[x, y, z] = "mud"
                        dams.append([x, y, z])
                    elif y == lvl and mat:
                        ground[x, y, z] = "moss_block"   # a floating mat, flush with the water
                    else:
                        ground[x, y, z] = "water"
                clear_from = lvl + 1
                if not dammed and not mat and sh >= 2 and sh <= 12 and vnoise(x, z, 6, 72) > 0.3 \
                        and rnd(x, z, 73) < 0.4:
                    plants[x, lvl + 1, z] = "lily_pad"
            else:
                blk = p.surface_block(x, z)
                if blk == "gravel" and c in p.fix and p.fix[c][1] == "lap":
                    # the trench: one block down, gravel bed, at the foot of the cut face
                    ground[x, s, z] = "air"
                    ground[x, s - 1, z] = "gravel"
                    for k in range(2, thick):
                        ground[x, s - k, z] = p.under(x, s - k, z, s, "terracotta")
                    clear_from = s + 1
                else:
                    ground[x, s, z] = blk
                    for k in range(1, thick):
                        ground[x, s - k, z] = p.under(x, s - k, z, s, blk)
                    clear_from = s + 1
                    pl = p.plant(x, z, blk)
                    if pl:
                        plants[x, s + 1, z] = pl
                        if pl.startswith("tall_grass"):
                            plants[x, s + 2, z] = "tall_grass[half=upper]"
                        if pl == "sugar_cane" and rnd(x, z, 74) < 0.6:
                            plants[x, s + 2, z] = "sugar_cane"
                    # erosion matting on fresh fill slopes and some bench treads: strips down the slope
                    kd = p.kind.get(c)
                    if kd in ("fill", "cut") and c not in p.fix:
                        d, k, side = p.lap[c]
                        strip = int(LS[k] // 3) % 3 if k >= 0 else 0
                        if kd == "fill" and strip != 0 and vnoise(x, z, 30, 75) > -0.35:
                            plants[x, s + 1, z] = "brown_carpet" if vnoise(x, z, 25, 76) < 0.3 else "green_carpet"
                        elif kd == "cut" and strip == 1 and vnoise(x, z, 30, 77) > 0.35:
                            plants[x, s + 1, z] = "green_carpet"
            ntop = nat[1] if nat else clear_from - 1
            for y in range(clear_from, max(ntop, s) + 1):
                ground.setdefault((x, y, z), "air")
    # culvert rings
    for cx, cz, ax, lvl in CULVERTS:
        if not (p.tx1 - 3 <= cx <= p.tx2 + 3 and p.tz1 - 3 <= cz <= p.tz2 + 3):
            continue
        for (x, y, z), b in ring_cells(cx, cz, ax, lvl).items():
            if p.own(x, z) and (x, z) in p.fix and p.surf[x, z] == lvl:
                trunks[x, y, z] = b
    # trees and stumps
    for tx, tz, kind, stump in tree_sites(p):
        base = p.surf[tx, tz] + 1
        if stump:
            if p.own(tx, tz):
                trunks[tx, base, tz] = "jungle_log" if kind != "umbrella" else "acacia_log"
                if rnd(tx, tz, 81) < 0.3:   # a felled trunk lying beside it
                    ax = "x" if rnd(tx, tz, 82) < 0.5 else "z"
                    for q in range(1, 4):
                        xx, zz = (tx + q, tz) if ax == "x" else (tx, tz + q)
                        if p.own(xx, zz) and (xx, zz) in p.surf and p.surf[xx, zz] + 1 == base:
                            trunks[xx, base, zz] = f"stripped_jungle_log[axis={ax}]"
            continue
        wood, leaves = tree_for(tx, tz, kind)
        for part, out in ((wood, trunks), (leaves, crowns)):
            for (dx, dy, dz), b in part.items():
                x, y, z = tx + dx, base + dy, tz + dz
                c = (x, z)
                if not p.own(x, z) or c in p.works or p.lap[c][0] < CLEAR:
                    continue
                if dy == -1 or y <= p.top(c) or (c in p.water and y <= p.water[c][0] + 1):
                    continue
                if out is crowns and (x, y, z) in trunks:
                    continue
                out[x, y, z] = b
    for k in list(plants):
        if k in trunks or k in crowns:
            del plants[k]
    for k in list(plants):
        if k not in plants:
            continue
        b = plants[k]
        if b.endswith("half=lower]") and plants.get((k[0], k[1] + 1, k[2]), "") != "tall_grass[half=upper]":
            del plants[k]
        elif b.endswith("half=upper]") and plants.get((k[0], k[1] - 1, k[2]), "") != "tall_grass[half=lower]":
            del plants[k]
    for k in trunks:
        ground.pop(k, None)
    for k in list(ground):
        if ground[k] == "air" and (k in trunks or k in crowns or k in plants):
            del ground[k]
    return p, ground, plants, trunks, crowns, dams, natural_rec


def write_grid(p: Plan, cells: dict, name: str, path: Path):
    ys = [k[1] for k in cells]
    ybase = min(ys)
    height = max(ys) - ybase + 1
    local = {to_local(p, x, y, z, ybase): b for (x, y, z), b in cells.items()}
    origin = [BX1 + TILE * p.i + TILE // 2, ybase, BZ1 + TILE * p.j + TILE - 1]
    grid = to_grid((TILE, height, TILE), local, name=name, origin=origin, facing="north")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(grid, ensure_ascii=False), encoding="utf-8")
    return origin


# -- the protocol for one tile ---------------------------------------------------------------

def generate_chunks(i, j):
    x1, z1, x2, z2 = tile_box(i, j)
    x1, z1, x2, z2 = x1 - 32, z1 - 32, x2 + 32, z2 + 32
    bridge("cmd", f"forceload add {x1} {z1} {x2} {z2}", check=True)
    pts = [(x1, z1), (x2, z1), (x1, z2), (x2, z2), ((x1 + x2) // 2, (z1 + z2) // 2)]
    for _ in range(90):
        if all("passed" in bridge("cmd", f"execute if loaded {x} 0 {z}").stdout for x, z in pts):
            break
        time.sleep(2)
    time.sleep(1)
    bridge("cmd", f"forceload remove {x1} {z1} {x2} {z2}")
    bridge("cmd", "save-all flush")
    global _world
    _world = None
    _SOLID.clear()


def put_and_check(path: Path, origin, say):
    at = [str(v) for v in origin]
    rel = str(Path("app") / path)
    r = bridge("put", rel, "--at", *at, "--facing", "north", "--say", say, "--by", BY)
    if r.returncode:
        print(r.stdout[-1500:], r.stderr[-1500:], flush=True)
    c = bridge("compare", rel, "--at", *at, "--facing", "north")
    line = (c.stdout.strip().splitlines() or [""])[0]
    if c.returncode or "differ" in c.stdout:
        stem = json.loads(path.read_text())["name"]
        from bridge import ledger
        fix = Path("out") / f"{ledger.slug(stem)}.fix.grid.json"
        if fix.exists():
            bridge("put", str(Path("app") / fix), "--at", *at, "--facing", "north", "--say", say, "--by", BY)
            c = bridge("compare", rel, "--at", *at, "--facing", "north")
            line += " | after fix: " + (c.stdout.strip().splitlines() or [""])[0]
    return line


def open_dams():
    """Mud dams held water back at seams with tiles not yet built; open those whose
    neighbours are all built now, one fill per column, sent as one command file."""
    path = HERE / "dams.json"
    if not path.exists():
        return 0
    dams = json.loads(path.read_text())
    done = done_tiles()
    keep, cols = [], {}
    for d in dams:
        x, y, z = d
        nbr = [(x + 1, z), (x - 1, z), (x, z + 1), (x, z - 1)]
        if all(not in_box(*n) or tile_of(*n) in done for n in nbr):
            lo, hi = cols.get((x, z), (y, y))
            cols[x, z] = (min(lo, y), max(hi, y))
        else:
            keep.append(d)
    if cols:
        cmds = [f"fill {x} {lo} {z} {x} {hi} {z} water replace mud" for (x, z), (lo, hi) in cols.items()]
        f = Path("out") / "rwanda-ground-dams.txt"
        f.write_text("\n".join(cmds) + "\n")
        r = bridge("run", str(Path("app") / f), "--say", "Rwanda: ground, opening lake seams")
        if r.returncode:
            print("  dams run failed:", r.stdout[-500:], r.stderr[-500:], flush=True)
            return 0
    path.write_text(json.dumps(keep))
    return len(cols)


def wait_for_player():
    """`bridge put` needs someone online (its status beacon); wait for them."""
    told = False
    while True:
        r = bridge("cmd", "list")
        m = re.search(r"There are (\d+)", r.stdout)
        if r.returncode == 0 and m and int(m.group(1)) > 0:
            return
        if not told:
            print("  waiting for a player to be online", flush=True)
            told = True
        time.sleep(60)


def do_tile(i, j, dry=False):
    t0 = time.time()
    say = f"Rwanda: ground tile {i},{j}"
    if not dry:
        status(f"Ground tile {i},{j}")
        generate_chunks(i, j)
        n = survey_tile(i, j)
    else:
        n = 0
    p, ground, plants, trunks, crowns, dams, natural_rec = build(i, j)
    if not ground:
        print(f"tile {i},{j}: outside the area", flush=True)
        if not dry:
            mark_done(i, j)
        return
    if not dry:
        (HERE / "natural").mkdir(parents=True, exist_ok=True)
        if not (HERE / "natural" / f"{i}_{j}.json").exists():
            (HERE / "natural" / f"{i}_{j}.json").write_text(json.dumps(natural_rec))
    g1 = TILES / f"ground_{i}_{j}.grid.json"
    g2 = TILES / f"trunks_{i}_{j}.grid.json"
    g3 = TILES / f"crowns_{i}_{j}.grid.json"
    o1 = write_grid(p, ground, f"Rwanda ground {i} {j}", g1)
    o2 = write_grid(p, trunks, f"Rwanda trunks {i} {j}", g2) if trunks else None
    o3 = write_grid(p, {**crowns, **plants}, f"Rwanda crowns {i} {j}", g3) if crowns or plants else None
    surf = [p.surf[c] for c in p.surf if p.own(*c)]
    info = (f"tile {i},{j}: y {min(surf)}..{max(surf)}, surveyed {n}, {len(ground)} ground, {len(p.water)} water"
            f" cols, {len(trunks)} wood, {len(crowns)} leaves, {len(plants)} plants, {len(dams)} dams; "
            f"plan {time.time() - t0:.0f}s")
    print(info, flush=True)
    if dry:
        return
    res = [put_and_check(g1, o1, say)]
    if o2:
        res.append(put_and_check(g2, o2, say))
    if o3:
        res.append(put_and_check(g3, o3, say))
    ok = all(re.search(r"(\d+) of \1 cells as wanted\s*$", r.split("| after fix:")[-1].strip()) for r in res)
    if not ok:
        print(f"  tile {i},{j} NOT DONE: " + " / ".join(res), flush=True)
        return
    if dams:
        path = HERE / "dams.json"
        old = json.loads(path.read_text()) if path.exists() else []
        path.write_text(json.dumps(old + dams))
    mark_done(i, j)
    n = open_dams()
    print(f"  done in {time.time() - t0:.0f}s; dams opened {n}; " + " / ".join(res), flush=True)


# -- more spoil heaps, by the big cuts (a pass over built tiles) -------------------------------

def big_cut_heaps():
    """(x, z, r, h): heaps just past the top of the deeper cuttings, beside the lap."""
    out = []
    for s in range(30, LAP_LEN, 70):
        k = s // 2
        tx, tz = LX[(k + 1) % NL] - LX[k - 1], LZ[(k + 1) % NL] - LZ[k - 1]
        n = math.hypot(tx, tz)
        tx, tz = tx / n, tz / n
        for side in (1, -1):
            nx, nz = (tz, -tx) if side > 0 else (-tz, tx)
            w = lap_halfwidth(k, side)
            depth = real_y(LX[k] + nx * (w + 8), LZ[k] + nz * (w + 8)) - LY[k]
            if depth < 2.5 or rnd(s, side, 31) > 0.85:
                continue
            r = 6 + 5 * rnd(s, side, 32)
            off = w + depth * 4 / 3 + r + 6
            x, z = math.floor(LX[k] + nx * off), math.floor(LZ[k] + nz * off)
            if edge_dist(x, z) < 230 or is_water(x, z) or tdens(x, z, 8) > 0.45:
                continue
            if any(pad_e(p, x, z) < r + 8 for p in pads()) or lap_near(x, z)[0] < W_LAP + r + 6:
                continue
            if any(math.hypot(x - a, z - b) < r + c + 6 for a, b, c, _ in heaps() + out):
                continue
            out.append([x, z, round(r, 1), round(3 + 3 * rnd(s, side, 33), 1)])
    return out


def heap_pass():
    hs = big_cut_heaps()
    print(f"{len(hs)} heaps by the cuts", flush=True)
    plans = {}
    for n, (hx, hz, r, hh) in enumerate(hs):
        cells = {}
        for x in range(math.floor(hx - r - 2), math.ceil(hx + r + 3)):
            for z in range(math.floor(hz - r - 2), math.ceil(hz + r + 3)):
                rr = r * (1 + 0.18 * vnoise(x, z, 5, h32(hx, hz)))
                d = math.hypot(x - hx, (z - hz) * 1.3)
                if d >= rr:
                    continue
                h = round(hh * min(1.0, 1.35 * (1 - (d / rr) ** 2)))
                if h < 1:
                    continue
                t = tile_of(x, z)
                if t not in plans:
                    plans[t] = Plan(*t).make()
                p = plans[t]
                c = (x, z)
                if c in p.works or c in p.water or c not in p.surf:
                    continue
                y0 = p.surf[c]
                n2 = vnoise(x, z, 4, 4)
                for k in range(1, h + 1):
                    top = k == h
                    cells[x, y0 + k, z] = ("red_sand" if (h > 3 and n2 > -0.4) else "terracotta") if top \
                        else ("coarse_dirt" if k == 1 else "terracotta")
        if not cells:
            continue
        xs = [c[0] for c in cells]; ys = [c[1] for c in cells]; zs = [c[2] for c in cells]
        w, d = max(xs) - min(xs) + 1, max(zs) - min(zs) + 1
        ox, oy, oz = min(xs) + w // 2, min(ys), max(zs)
        local = {(x - ox, y - oy, oz - z): b for (x, y, z), b in cells.items()}
        grid = to_grid((w, max(ys) - oy + 1, d), local, name=f"Rwanda heap {n}", origin=[ox, oy, oz], facing="north")
        path = TILES / f"heap_{n}.grid.json"
        path.write_text(json.dumps(grid), encoding="utf-8")
        print(f"heap {n} at {hx} {hz}: " + put_and_check(path, [ox, oy, oz], "Rwanda: ground, spoil heaps by the cuts"),
              flush=True)


# -- order ----------------------------------------------------------------------------------

LAP_TILES = ("14,12 14,13 15,12 15,13 14,11 15,11 14,10 15,10 14,9 15,9 14,8 15,8 14,7 15,7 14,6 13,6 13,7 "
             "13,8 12,7 12,8 12,9 13,9 12,10 11,9 11,10 10,10 10,9 9,9 9,10 9,8 10,8 9,7 10,7 9,6 8,6 8,7 7,6 "
             "7,5 8,5 6,5 6,6 6,4 5,4 5,5 4,4 4,3 5,3 3,3 3,2 4,2 2,2 2,3 2,4 3,4 2,5 3,5 2,6 3,6 3,7 3,8 4,7 "
             "4,8 3,9 4,9 4,10 5,10 4,11 5,11 6,10 6,11 7,10 7,11 8,11 7,12 8,12 9,12 9,13 10,12 10,13 11,12 "
             "11,13 12,12 12,13 13,12 13,13 12,14 13,14 13,15 14,14 14,15 15,14")


def lap_order():
    order = [tuple(map(int, t.split(","))) for t in LAP_TILES.split()]
    rest = [(i, j) for i in range(NI) for j in range(NJ) if (i, j) not in order]

    def dist(t):
        cx, cz = BX1 + TILE * t[0] + 64, BZ1 + TILE * t[1] + 64
        return lap_near(cx, cz, 2000)[0]
    rest.sort(key=dist)
    return order, rest


def plan_picture(step=4, box=None):
    """A top-down picture of the planned surface (no world read; the edge eases to y 68)."""
    global NO_WORLD
    NO_WORLD = True
    from bridge.survey import png, color
    x1, z1, x2, z2 = box or (BX1, BZ1, BX2, BZ2)
    rows = []
    T = 256
    cache = {}
    for z in range(z1, z2 + 1, step):
        row = []
        for x in range(x1, x2 + 1, step):
            key = ((x - x1) // T, (z - z1) // T)
            if key not in cache:
                for kk in [kk for kk in cache if kk[1] != key[1]]:
                    del cache[kk]
                bx, bz = x1 + key[0] * T, z1 + key[1] * T
                pl = Plan(0, 0, bx, bz, bx + T - 1, bz + T - 1)
                pl.rx1, pl.rz1, pl.rx2, pl.rz2 = bx - M, bz - M, bx + T - 1 + M, bz + T - 1 + M
                pl.reg = (pl.rx1, pl.rz1, pl.rx2, pl.rz2)
                cache[key] = pl.make()
            pl = cache[key]
            c = (x, z)
            if c in pl.water:
                col = (40, 80, 170) if pl.shore.get(c, 9) > 7 else (60, 120, 90)
            else:
                b = pl.surface_block(x, z)
                col = color(b)
                if b == "gravel" and c in pl.fix:
                    col = (90, 90, 100)
                if LC.cls_at(x, z) == "T" and c not in pl.works and pl.lap[c][0] > CLEAR + 4:
                    col = (25, 60, 25)
            y = pl.surf[c]
            sh = (pl.surf.get((x - step, z - step), y) - y) * 5
            col = tuple(max(0, min(255, int(v - sh))) for v in col)
            row.append(col)
        rows.append(row)
    out = Path("out") / "rwanda-ground-plan.png"
    out.write_bytes(png(rows, scale=1))
    print(out)


def main():
    os.chdir(Path(__file__).resolve().parents[3])
    cmd = sys.argv[1] if len(sys.argv) > 1 else "order"
    if cmd == "order":
        lap, rest = lap_order()
        print(f"{len(lap)} lap tiles: {lap}")
        print(f"{len(rest)} others: {rest}")
    elif cmd == "plan":
        step = int(sys.argv[2]) if len(sys.argv) > 2 else 4
        box = tuple(map(int, sys.argv[3:7])) if len(sys.argv) > 6 else None
        plan_picture(step, box)
    elif cmd == "heaps":
        heap_pass()
    elif cmd == "pads":
        write_pads()
    elif cmd == "tile":
        do_tile(int(sys.argv[2]), int(sys.argv[3]), dry="--dry" in sys.argv)
    elif cmd == "loop":
        n = int(sys.argv[2]) if len(sys.argv) > 2 else 999
        lap, rest = lap_order()
        since_backup = 0
        for t in lap + rest:
            if n <= 0:
                break
            if t in done_tiles():
                continue
            if since_backup >= 40:
                status("Backing up")
                r = subprocess.run(["bash", "scripts/backup.sh"], capture_output=True, text=True)
                print("  " + (r.stdout.strip().splitlines() or ["backup?"])[-1], flush=True)
                since_backup = 0
            try:
                do_tile(*t)
            except (Exception, SystemExit) as e:
                import traceback
                traceback.print_exc()
                print(f"tile {t[0]},{t[1]} FAILED: {e!r}", flush=True)
            since_backup += 1
            n -= 1
        status()


if __name__ == "__main__":
    main()
