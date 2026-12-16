"""Rwanda F1 circuit (Bugesera, scaled down) on an island raised from the sea.

Scar's order: land and lake, track and run-off, kerbs and barriers, planting.
Each pass is written as its own grid in this folder:

    python3 -m builds.rwanda.rwanda [land|track|edges|plants|all] [--map]

Cube: --at -648 50 426 --facing west, 140 wide x 60 tall x 110 deep.
Local (r, u, f): r right (north), u up (y = 50 + u), f forward (west).
"""

import json
import math
import sys
from pathlib import Path

from bridge.cube import read_grid, to_grid

HERE = Path(__file__).parent
ROOT = HERE.parent.parent
W, H, D = 140, 60, 110
Y0 = 50
SEA = 62          # sea surface y
LAKE = 63         # lake surface y
STRAIGHT = 66     # y of the asphalt block on the main straight and both strips
HALF = 3.6        # track half width (7 cells)
SEED = 7
MAXG = 0.2       # steepest grade on the lap

# ---------------------------------------------------------------- noise


def _hash(i, j, s):
    n = (i * 374761393 + j * 668265263 + s * 2147483647) & 0xFFFFFFFF
    n = (n ^ (n >> 13)) * 1274126177 & 0xFFFFFFFF
    return ((n ^ (n >> 16)) & 0xFFFF) / 65535.0


def noise(x, y, scale, s=0):
    x, y = x / scale, y / scale
    i, j = math.floor(x), math.floor(y)
    fx, fy = x - i, y - j
    fx, fy = fx * fx * (3 - 2 * fx), fy * fy * (3 - 2 * fy)
    a, b = _hash(i, j, s + SEED), _hash(i + 1, j, s + SEED)
    c, d = _hash(i, j + 1, s + SEED), _hash(i + 1, j + 1, s + SEED)
    return (a + (b - a) * fx) * (1 - fy) + (c + (d - c) * fx) * fy


def fbm(x, y, scale, s=0):
    return 0.6 * noise(x, y, scale, s) + 0.3 * noise(x, y, scale / 2, s + 11) + 0.1 * noise(x, y, scale / 4, s + 23)


# ---------------------------------------------------------------- the lap
# (r, f, y of asphalt) in lap order, anti-clockwise seen from above:
# main straight north along the near (east) side, turn 1 left, climb hill A,
# turn 2 drop / banked compression / climb, forest loop along the far side over
# hill B, crest and drop to the lake, lake esses, final long left onto the straight.
CONTROL = [
    (-40, 16, 66), (-12, 16, 66), (16, 16, 66), (44, 16, 66),      # main straight
    (56, 20, 66), (62, 30, 67.5),                                   # turn 1
    (62, 42, 70.5), (55, 52, 74), (50, 61, 77.5), (53, 70, 80),     # technical climb onto hill A
    (60, 78, 80),                                                   # crest
    (61, 88, 76), (53, 98, 72), (38, 102, 73),                      # turn 2: drop, banked dip, climb out
    (22, 104, 77), (8, 96, 80), (-8, 94, 82), (-22, 103, 83),       # forest loop, double right over hill B
    (-38, 104, 82.5), (-53, 96, 80),                                # crest, turn down to the lake
    (-61, 83, 77), (-57, 72, 74), (-61, 61, 71), (-57, 50, 68.5), (-60, 39, 66.5),  # lake esses
    (-57, 28, 66), (-50, 20, 66),                                   # final curve
]


def catmull(points, steps=24):
    n = len(points)
    out = []
    for k in range(n):
        p0, p1, p2, p3 = (points[(k + i) % n] for i in (-1, 0, 1, 2))
        for t in range(steps):
            t /= steps
            t2, t3 = t * t, t * t * t
            out.append(tuple(0.5 * ((2 * p1[c]) + (-p0[c] + p2[c]) * t + (2 * p0[c] - 5 * p1[c] + 4 * p2[c] - p3[c]) * t2
                                    + (-p0[c] + 3 * p1[c] - 3 * p2[c] + p3[c]) * t3) for c in range(3)))
    return out


def lap():
    pts = catmull(CONTROL)
    # keep the straight dead straight
    n = len(pts)
    # heights: smooth along the lap so no grade is sudden
    ys = [p[2] for p in pts]
    for _ in range(60):
        ys = [(ys[i - 1] + 2 * ys[i] + ys[(i + 1) % n]) / 4 for i in range(n)]
    seg = [math.hypot(pts[(i + 1) % n][0] - pts[i][0], pts[(i + 1) % n][1] - pts[i][1]) for i in range(n)]
    for _ in range(30):   # no grade steeper than 1 in 5
        for i in range(n):
            ys[i] = max(ys[i - 1] - MAXG * seg[i - 1], min(ys[i - 1] + MAXG * seg[i - 1], ys[i]))
        for i in range(n - 1, -1, -1):
            j = (i + 1) % n
            ys[i] = max(ys[j] - MAXG * seg[i], min(ys[j] + MAXG * seg[i], ys[i]))
    pts = [(r, f, 66.0 if -40 <= r <= 44 and abs(f - 16) < 0.5 else y) for (r, f, _), y in zip(pts, ys)]
    s, acc = [], 0.0
    for i in range(n):
        s.append(acc)
        a, b = pts[i], pts[(i + 1) % n]
        acc += math.hypot(b[0] - a[0], b[1] - a[1])
    # heading and signed curvature (positive = left turn, anti-clockwise in plan)
    head, curv = [], []
    for i in range(n):
        a, b = pts[i - 1], pts[(i + 1) % n]
        head.append(math.atan2(b[1] - a[1], b[0] - a[0]))
    for i in range(n):
        dh = head[(i + 1) % n] - head[i - 1]
        dh = (dh + math.pi) % (2 * math.pi) - math.pi
        ds = (s[(i + 1) % n] - s[i - 1]) % acc
        curv.append(dh / max(ds, 1e-6))
    # smooth curvature
    sm = [sum(curv[(i + k) % n] for k in range(-6, 7)) / 13 for i in range(n)]
    return pts, s, acc, head, sm


PTS, S, LAPLEN, HEAD, CURV = lap()
N = len(PTS)

# ---------------------------------------------------------------- nearest point on the lap

NEAR = {}   # (r, f) -> (d, i, lateral)  lateral > 0 = driver's right


def build_near():
    for i, (pr, pf, _) in enumerate(PTS):
        hr, hf = math.cos(HEAD[i]), math.sin(HEAD[i])
        for r in range(int(pr) - 22, int(pr) + 23):
            for f in range(int(pf) - 22, int(pf) + 23):
                dr, df = r - pr, f - pf
                d = math.hypot(dr, df)
                if d > 22:
                    continue
                old = NEAR.get((r, f))
                if old is None or d < old[0]:
                    # right of heading (r,f plane is mirrored vs plan: plan x = -f, y = r)
                    lat = -(hr * df - hf * dr)
                    NEAR[(r, f)] = (d, i, lat)


build_near()


def surface(r, f):
    """Real-valued asphalt height near the lap, with camber to the inside."""
    d, i, lat = NEAR[(r, f)]
    y = PTS[i][2]
    k = CURV[i]
    bank = min(abs(k) * 9.0, 1.0)              # 1.0 = a full block across the width
    out = -lat if k < 0 else lat               # outside of a left turn is the right
    out = 1 if (k >= 0 and lat > 0) or (k < 0 and lat < 0) else -1
    off = max(-HALF, min(HALF, abs(lat))) * out
    return y + 0.5 * bank * off / HALF


# ---------------------------------------------------------------- zones

def island(r, f):
    """Inside the island footprint (the near edge row 0 and far edge kept as sea)."""
    e = (abs(r) / 69.0) ** 4 + (abs(f - 54.5) / 54.0) ** 4
    return e < 0.93 + 0.12 * (fbm(r, f, 14, 3) - 0.5) and 1 <= f <= 108 and -69 <= r <= 68


def edge_dist(r, f):
    """Rough distance to the island's shore."""
    for k in range(1, 7):
        for dr, df in ((k, 0), (-k, 0), (0, k), (0, -k), (k, k), (-k, -k), (k, -k), (-k, k)):
            if not island(r + dr, f + df):
                return k
    return 7


LAKE_C = (-19.0, 60.0)


def lake_val(r, f):
    """< 1 inside the lake. An irregular shore with an arm reaching toward the esses."""
    v = ((r - LAKE_C[0]) / 21.0) ** 2 + ((f - LAKE_C[1]) / 13.0) ** 2
    arm = ((r + 40) / 8.0) ** 2 + ((f - 66) / 6.0) ** 2   # arm toward the lake esses
    v = min(v, arm)
    return v + 0.25 * (fbm(r, f, 9, 5) - 0.5)


def pit_strip(r, f):
    return 21 <= f <= 28 and -38 <= r <= 40


def stand_strip(r, f):
    return 4 <= f <= 11 and -38 <= r <= 40


def paddock(r, f):
    return 29 <= f and -32 <= r <= 22 and lake_val(r, f) >= 1 and f <= 52


HILLS = [((30, 62), 27, 16, 18), ((-28, 90), 26, 15, 12)]   # centre, height, sigma r, sigma f


def natural(r, f):
    y = 64.0 + 1.6 * fbm(r, f, 18, 1)
    for (cr, cf), h, sr, sf in HILLS:
        # skewed so each face differs: steeper toward the sea, long taper inland
        dr, df = r - cr, f - cf
        sr2 = sr * (0.8 if dr > 0 else 1.15)
        sf2 = sf * (0.85 if df > 0 else 1.2)
        y += h * math.exp(-0.5 * ((dr / sr2) ** 2 + (df / sf2) ** 2)) * (0.85 + 0.3 * fbm(r, f, 11, 2))
    lv = lake_val(r, f)
    if lv >= 1:
        # valley down to the lake
        dist = (math.sqrt(lv) - 1) * 16
        y = min(y, LAKE + 1 + 1.0 * dist)
    return y


def surface_edge(i, lat):
    """Height of the ground just off the asphalt on side lat."""
    k = CURV[i]
    bank = min(abs(k) * 9.0, 1.0)
    out = 1 if (k >= 0 and lat > 0) or (k < 0 and lat < 0) else -1
    return PTS[i][2] + 0.5 * bank * out


BAND_CORNERS = []   # arc ranges that get banded run-off


def band_here(i, lat):
    k = CURV[i]
    if k <= 0.03 or lat <= 0:   # outside of a left turn is the driver's right
        return False
    return any(a <= S[i] <= b for a, b in BAND_CORNERS)


def runoff_width(i, lat):
    """Flat ground beside the asphalt: banded run-off outside the chosen corners."""
    return 10.5 if band_here(i, lat) else 2.5


def find_corners(th=0.03):
    spans, inside, start = [], False, 0
    for i in range(N):
        if CURV[i] > th and not inside:
            start, inside = S[i], True
        elif CURV[i] <= th and inside:
            spans.append((start, S[i]))
            inside = False
    if inside:
        spans.append((start, LAPLEN))
    return spans


def pick_bands():
    """Turn 1, turn 2 (the dip) and the final curve."""
    want = []
    for a, b in find_corners():
        i = min(range(N), key=lambda j: abs(S[j] - (a + b) / 2))
        r, f, _ = PTS[i]
        if (r > 40 and f < 40) or (r > 30 and f > 80) or (r < -40 and f < 35):
            want.append((a - 2, b + 2))
    return want


BAND_CORNERS.extend(pick_bands())


# ---------------------------------------------------------------- heightmap

STRAIGHT_RECT = (-40, 44, 4, 28)     # r1, r2, f1, f2: stands strip, track, pit strip, all at STRAIGHT
PADDOCK_RECT = (-32, 22, 29, 55)


def rect_dist(r, f, rect):
    r1, r2, f1, f2 = rect
    return math.hypot(max(r1 - r, 0, r - r2), max(f1 - f, 0, f - f2))


def lake_dist(r, f):
    return (math.sqrt(max(lake_val(r, f), 0)) - 1) * 16


def edge_y(i, lat):
    return surface_edge(i, lat)


def compute():
    """G[(r, f)] = y of the top block; S2[(r, f)] = True where a slab sits on it;
    kind[(r, f)] in land, beach, lake, track, band, shoulder, stand, pit, paddock."""
    G, slab, kind, floor = {}, {}, {}, {}
    for f in range(D):
        for r in range(-70, 70):
            if not island(r, f):
                continue
            ed = edge_dist(r, f)
            y = natural(r, f)
            # settle the land toward the level straight and the paddock
            for rect, lvl, slope in ((STRAIGHT_RECT, STRAIGHT, 0.8), (PADDOCK_RECT, STRAIGHT - 1, 1.1)):
                dd = rect_dist(r, f, rect)
                lim = slope * dd
                y = lvl + max(-lim, min(lim, y - lvl))
            k = "land"
            near = NEAR.get((r, f))
            track_y = None
            if near:
                d, i, lat = near
                if d <= HALF:
                    track_y, k = surface(r, f), "track"
                else:
                    ey = edge_y(i, lat)
                    flat = runoff_width(i, lat)
                    if d <= HALF + flat:
                        y, k = ey, ("band" if band_here(i, lat) else "shoulder")
                    else:
                        lim = 0.95 * (d - HALF - flat)
                        y = ey + max(-lim, min(lim, y - ey))
            r1, r2, f1, f2 = STRAIGHT_RECT
            if r1 <= r <= r2 and f1 <= f <= f2 and k != "track":
                y = STRAIGHT
                if stand_strip(r, f):
                    k = "stand"
                elif pit_strip(r, f):
                    k = "pit"
                elif k == "land":
                    k = "shoulder"
            elif k == "land" and paddock(r, f) and (not near or near[0] > HALF + 5):
                y, k = min(STRAIGHT, LAKE + 1 + math.floor(lake_dist(r, f) / 4.0)), "paddock"
            if k == "land" and lake_val(r, f) < 1:
                depth = min(5, 1 + int((1 - lake_val(r, f)) * 7))
                G[r, f], kind[r, f] = LAKE - depth, "lake"
                continue
            if k == "land" and ed <= 6 and (not near or near[0] > HALF + 9):
                y = min(y, SEA + (ed - 1) * 1.2)
                if ed <= 3 and y < 64.5:
                    k = "beach"
            if track_y is not None:
                G[r, f] = math.floor(track_y)
                slab[r, f] = track_y - math.floor(track_y) >= 0.5
            else:
                G[r, f] = int(math.floor(y + 0.5))
            G[r, f] = max(G[r, f], SEA if ed <= 1 else SEA + 1)
            kind[r, f] = k
    return G, slab, kind


G, SLAB, KIND = compute()


def nbrs(r, f):
    return ((r + 1, f), (r - 1, f), (r, f + 1), (r, f - 1))


def track_edge(r, f):
    return KIND.get((r, f)) == "track" and any(KIND.get(n) != "track" for n in nbrs(r, f))


# ---------------------------------------------------------------- the site as it is

SITE = json.loads((ROOT / "out" / "rwanda_site.grid.json").read_text())
_, OLD = read_grid(SITE)
LEAVE = {"beacon", "iron_block", "yellow_stained_glass"}
SOFT = ("air", "water", "kelp", "seagrass", "tall_seagrass", "bubble_column", "short_grass", "bush",
        "leaf_litter", "dandelion", "poppy", "wildflowers", "sugar_cane", "firefly_bush", "vine")


def old(r, u, f):
    return OLD.get((r, u, f), "air")


def is_soft(b):
    base = b.split("[")[0]
    return base in SOFT or base.endswith("_leaves") or base.endswith("_log")


# ---------------------------------------------------------------- pass 1: land and lake

def pick(seq, v):
    return seq[max(0, min(len(seq) - 1, int(v * len(seq))))]


def land_pass():
    cells = {}

    def put(r, y, f, block, force=False):
        u = y - Y0
        if 0 <= u < H and (force or old(r, u, f) != block):
            cells[r, u, f] = block

    for (r, f), g in G.items():
        k = KIND[(r, f)]
        n1, n2 = fbm(r, f, 7, 31), fbm(r, f, 5, 37)
        ld = lake_dist(r, f)
        for y in range(Y0, g + 1):
            depth = g - y
            if depth == 0:
                if k == "lake":
                    dd = LAKE - g
                    b = "sand" if dd <= 1 else "clay" if dd == 2 and n1 > 0.45 else "gravel" if dd <= 3 else "mud"
                elif k == "beach":
                    b = "gravel" if g <= SEA and n1 > 0.55 else "sand"
                elif k in ("track", "band"):
                    b = "coarse_dirt"
                elif k in ("stand", "pit"):
                    b = "grass_block"
                elif k == "paddock":
                    lower = any(G.get(n, 99) < g and KIND.get(n) in ("paddock", "land", "lake") for n in nbrs(r, f))
                    b = "smooth_sandstone" if lower else ("grass_block" if n1 < 0.62 else "coarse_dirt")
                elif ld < 1.3:
                    b = "mud"
                elif ld < 2.6:
                    b = "packed_mud" if n2 < 0.6 else "mud"
                elif ld < 4 and n1 > 0.45:
                    b = "coarse_dirt"
                else:
                    high = (g - 64) / 24.0
                    if n1 > 0.70 - 0.12 * high:
                        b = "coarse_dirt"
                    elif n2 > 0.74 and g < 70:
                        b = "moss_block"
                    elif n2 < 0.22 + 0.1 * high:
                        b = "rooted_dirt"
                    else:
                        b = "grass_block"
            elif depth <= 3:
                if k == "beach" or (k == "lake" and LAKE - g <= 1):
                    b = "sand" if depth == 1 else "sandstone"
                elif k == "lake" or ld < 2.6:
                    b = "mud" if depth == 1 else "packed_mud"
                elif depth == 1:
                    b = "dirt" if n2 < 0.6 else "coarse_dirt"
                else:
                    # red-brown earth in the banks, darker low, lighter high
                    v = (y - 60) / 30.0 + 0.25 * (n1 - 0.5)
                    b = pick(["packed_mud", "terracotta", "red_terracotta", "granite", "terracotta"], v)
            else:
                cur = old(r, y - Y0, f)
                if not is_soft(cur) and y != 62:
                    continue
                v = (y - Y0) / 14.0 + 0.3 * (n2 - 0.5)
                b = pick(["deepslate", "tuff", "tuff", "stone", "stone", "andesite"], v)
            put(r, y, f, b, force=(y == 62))
        top = g
        if k == "lake":
            for y in range(g + 1, LAKE + 1):
                put(r, y, f, "water", force=True)
            top = LAKE
        for u in range(top + 1 - Y0, H):
            cur = old(r, u, f)
            if cur != "air" and cur.split("[")[0] not in LEAVE:
                cells[r, u, f] = "air"
    return cells


# ---------------------------------------------------------------- pass 2: track and run-off

ASPHALT = ["black_concrete", "gray_concrete", "gray_concrete", "gray_concrete", "gray_concrete", "andesite",
           "gray_concrete", "tuff", "gray_concrete"]


def asphalt(r, f, i):
    n = fbm(r, f, 3, 41)
    d = NEAR[(r, f)][0]
    if abs(CURV[i]) > 0.04 and d < 1.6 and n > 0.35:
        return "black_concrete", "polished_deepslate_slab"      # rubbered line through corners
    if n > 0.68:
        return "andesite", "andesite_slab"
    if n < 0.2:
        return "tuff", "tuff_slab"
    if 0.48 < n < 0.52:
        return "black_concrete", "polished_deepslate_slab"
    return "gray_concrete", "polished_deepslate_slab"


BANDS = [(2.0, "black_concrete"), (3.0, "yellow_concrete"), (4.0, "red_concrete"), (5.0, "green_concrete")]


def track_pass():
    cells = {}
    for (r, f), k in KIND.items():
        g = G[(r, f)]
        if k == "track":
            _, i, _ = NEAR[(r, f)]
            top, sl = asphalt(r, f, i)
            cells[r, g - Y0, f] = top
            if SLAB[(r, f)]:
                cells[r, g + 1 - Y0, f] = f"{sl}[type=bottom]"
        elif k == "band":
            d, i, _ = NEAR[(r, f)]
            x = d - HALF
            b = None
            for lim, blk in BANDS:
                if x < lim:
                    b = blk
                    break
            if b is None:
                final = PTS[i][0] < -35
                b = "light_blue_concrete" if final and x < 6.0 else "sand"
            cells[r, g - Y0, f] = b
        elif k == "shoulder":
            cells[r, g - Y0, f] = "grass_block"
    return cells


# ---------------------------------------------------------------- pass 3: kerbs, lines, barriers

def edges_pass():
    cells = {}
    for (r, f), k in KIND.items():
        g = G[(r, f)]
        if k == "track" and track_edge(r, f):
            d, i, lat = NEAR[(r, f)]
            c = CURV[i]
            inside = (c > 0 and lat < 0) or (c < 0 and lat > 0)
            if abs(c) > 0.05 and inside:
                red = int(S[i] / 1.6) % 2 == 0
                top = "red_concrete" if red else "white_concrete"
                sl = "mangrove_slab" if red else "smooth_quartz_slab"
            else:
                top, sl = "white_concrete", "smooth_quartz_slab"
            cells[r, g - Y0, f] = top
            if SLAB[(r, f)]:
                cells[r, g + 1 - Y0, f] = f"{sl}[type=bottom]"
            continue
        wall = False
        r1, r2, _, _ = STRAIGHT_RECT
        if -38 <= r <= 42 and f == 12:
            wall = True                                  # stands-side barrier
        elif -34 <= r <= 36 and f == 20:
            wall = True                                  # pit wall (gaps at both ends for the pit lane)
        elif k in ("land", "shoulder", "band", "beach") and (r, f) in NEAR and not (r1 <= r <= r2 and 4 <= f <= 28):
            d, i, lat = NEAR[(r, f)]
            c = CURV[i]
            outside = (c > 0 and lat > 0) or (c < 0 and lat < 0)
            x = d - HALF
            if band_here(i, lat):
                wall = 10.5 <= x < 11.5
            elif outside and abs(c) > 0.035:
                wall = 2.5 <= x < 3.5
            if wall and any(KIND.get(n) == "track" for n in nbrs(r, f)):
                wall = False
        if wall:
            _, i, _ = NEAR.get((r, f), (0, 0, 0))
            s = S[i] if (r, f) in NEAR else r
            col = "white_concrete" if int(s / 4) % 2 == 0 else "light_gray_concrete"
            cells[r, g + 1 - Y0, f] = col
    return cells


# ---------------------------------------------------------------- pass 4: planting

LEAF = lambda b: f"{b}[persistent=true]"
SUN = (-0.7, -0.7)    # light from the south-east (the player's left, front)


def tree_ok(r, f):
    k = KIND.get((r, f))
    if k not in ("land",):
        return False
    if (r, f) in NEAR and NEAR[(r, f)][0] < HALF + 5:
        return False
    if rect_dist(r, f, STRAIGHT_RECT) < 3 or rect_dist(r, f, PADDOCK_RECT) < 2:
        return False
    if lake_dist(r, f) < 3 or edge_dist(r, f) <= 4:
        return False
    return True


def density(r, f):
    belt = fbm(r, f, 15, 51)
    v = belt - 0.45
    if f > 78 or (r < -30 and 50 < f < 85):          # forest loop and around the lake arm
        v += 0.25
    if f < 40:                                        # thin near pits and stands
        v -= 0.3
    if G.get((r, f), 0) > 82:                         # keep the hill crowns open as grass stands
        v -= 0.4
    return v


def plants_pass():
    cells = {}
    taken = set()

    def put(r, y, f, b, over=False):
        u = y - Y0
        if not (0 <= u < H and -70 <= r < 70 and 0 <= f < D):
            return
        if (r, f) in G and y <= G[(r, f)] + (1 if SLAB.get((r, f)) else 0):
            return
        if not over and (r, u, f) in cells:
            return
        cells[r, u, f] = b

    trees = []
    for f in range(2, D - 2):
        for r in range(-68, 68):
            if not tree_ok(r, f):
                continue
            dv = density(r, f)
            if dv <= 0:
                continue
            if _hash(r, f, 61) > 0.05 + 0.25 * dv:
                continue
            if any(abs(r - a) < 5 and abs(f - b) < 5 for a, b, _ in trees):
                continue
            trees.append((r, f, len(trees)))
    for r, f, n in trees:
        g = G[(r, f)]
        h = 3 + int(_hash(r, f, 71) * 3)                 # trunk 3-5: small, so the tower reads tall
        lean = ((_hash(r, f, 73) - 0.5) * 0.5, (_hash(r, f, 79) - 0.5) * 0.5)
        dead = _hash(r, f, 83) > 0.96
        wood = "dark_oak_log" if _hash(r, f, 89) > 0.4 else "spruce_log"
        top = (r, f)
        for y in range(1, h + 1):
            tr, tf = round(r + lean[0] * y), round(f + lean[1] * y)
            put(tr, g + y, tf, wood, over=True)
            top = (tr, tf)
        if dead:
            for dr, df, dy in ((1, 0, 0), (2, 0, 1), (-1, 1, 1)):
                put(top[0] + dr, g + h + dy, top[1] + df, "dark_oak_fence")
            continue
        cr, cf, cy = top[0], top[1], g + h + 1
        rad = 2.2 + _hash(r, f, 97) * 1.2
        hy = rad * 0.75
        for dy in range(-2, 4):
            for dr in range(-4, 5):
                for df in range(-4, 5):
                    q = (dr / rad) ** 2 + (df / rad) ** 2 + (dy / hy) ** 2
                    if q > 1.0 + 0.25 * (_hash(cr + dr, cf + df, 101 + dy) - 0.5):
                        continue
                    sun = -(dr * SUN[0] + df * SUN[1]) / rad + dy / hy
                    if q < 0.35:
                        b = "dark_oak_leaves"
                    elif sun > 0.9:
                        b = "azalea_leaves" if _hash(cr + dr, cf + df, dy) > 0.5 else "oak_leaves"
                    elif sun < -0.5:
                        b = "dark_oak_leaves"
                    else:
                        b = "oak_leaves"
                    put(cr + dr, cy + dy, cf + df, LEAF(b))
        # one or two hanging pieces under the canopy
        for k in range(2):
            a = _hash(r, f, 107 + k) * 6.28
            hr, hf = round(cr + math.cos(a) * (rad - 0.5)), round(cf + math.sin(a) * (rad - 0.5))
            put(hr, cy - 2, hf, LEAF("oak_leaves"))
        for y in range(1, h + 1):
            tr, tf = round(r + lean[0] * y), round(f + lean[1] * y)
            cells[tr, g + y - Y0, tf] = wood
    # ground cover, reeds and floating mats
    for (r, f), k in KIND.items():
        g = G[(r, f)]
        if (r, g + 1 - Y0, f) in cells:
            continue
        n = fbm(r, f, 4, 113)
        if k == "lake":
            if LAKE - g <= 2 and fbm(r, f, 6, 127) > 0.58:
                cells[r, LAKE + 1 - Y0, f] = "lily_pad"
            elif LAKE - g >= 3 and _hash(r, f, 131) > 0.9:
                cells[r, g + 1 - Y0, f] = "seagrass"
            continue
        if k == "land":
            ld = lake_dist(r, f)
            wet = any(KIND.get(nb) == "lake" for nb in nbrs(r, f))
            if wet and fbm(r, f, 5, 137) > 0.45:
                hgt = 2 + int(_hash(r, f, 139) * 2)
                for y in range(1, hgt + 1):
                    cells[r, g + y - Y0, f] = "sugar_cane"
                continue
            if (r, f) in NEAR and NEAR[(r, f)][0] < HALF + 1.5:
                continue
            if ld < 6 and n > 0.5:
                cells[r, g + 1 - Y0, f] = "fern" if _hash(r, f, 149) > 0.5 else "short_grass"
            elif n > 0.62:
                cells[r, g + 1 - Y0, f] = "short_grass"
            elif n < 0.18 and _hash(r, f, 151) > 0.6:
                cells[r, g + 1 - Y0, f] = "bush"
            elif 0.4 < n < 0.42 and fbm(r, f, 9, 157) > 0.6 and G[(r, f)] > 70:
                cells[r, g + 1 - Y0, f] = "wildflowers[facing=north,flower_amount=2]"
    return cells, len(trees)


# ---------------------------------------------------------------- output

PASSES = {"land": land_pass, "track": track_pass, "edges": edges_pass, "plants": plants_pass}


def write(name, cells):
    grid = to_grid((W, H, D), cells, name=f"Rwanda F1 - {name}")
    out = HERE / f"{name}.grid.json"
    out.write_text(json.dumps(grid))
    return out, len(grid["palette"])


def png(path, px):
    import struct
    import zlib
    h = len(px)
    w = len(px[0])
    raw = b"".join(b"\x00" + bytes(c for p in row for c in p) for row in px)

    def chunk(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)
    path.write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
                     + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))


COLOURS = {"track": (60, 60, 64), "band": (220, 200, 80), "shoulder": (90, 150, 70), "stand": (200, 120, 120),
           "pit": (120, 120, 220), "paddock": (220, 210, 170), "lake": (40, 80, 200), "beach": (230, 220, 160),
           "land": (70, 140, 60)}


def top_map(path, extra=None):
    """Plan with north up and east right: column = west..east (far..near), row = north..south."""
    rows = []
    for r in range(69, -71, -1):
        row = []
        for f in range(D - 1, -1, -1):
            k = KIND.get((r, f))
            c = COLOURS.get(k, (20, 30, 90)) if k else (20, 30, 90)
            if k and k not in ("lake",):
                shade = 0.6 + 0.4 * (G[(r, f)] - 62) / 28
                c = tuple(max(0, min(255, int(v * shade))) for v in c)
            if extra and (r, f) in extra:
                c = extra[(r, f)]
            row.append(c)
        rows.append([p for p in row for _ in range(4)])
        rows[-1:] = [rows[-1]] * 4
    png(path, rows)


def main(argv):
    which = argv[0] if argv else "all"
    if "--map" in argv:
        top_map(HERE / "plan.png")
        print("wrote", HERE / "plan.png")
    print(f"lap {LAPLEN:.0f} blocks, y {min(p[2] for p in PTS):.0f}-{max(p[2] for p in PTS):.0f}, "
          f"peak ground y {max(G.values())}")
    for name, fn in PASSES.items():
        if which not in ("all", name):
            continue
        res = fn()
        extra = ""
        if isinstance(res, tuple):
            res, nt = res
            extra = f", {nt} trees"
        out, pal = write(name, res)
        print(f"{name}: {len(res)} cells, {pal} blocks{extra} -> {out}")


if __name__ == "__main__":
    main([a for a in sys.argv[1:]])
