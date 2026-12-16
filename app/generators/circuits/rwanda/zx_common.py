"""Rwanda F1 structure (zOnex passes): shared geometry.

Cube --at -648 50 426 --facing west, 140 x 60 x 110. Cells are (r, u, f):
r = right of centre (+ north), u = y - 50, f = forward from the east edge.
"""
import json
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent.parent))
from bridge.cube import read_grid, to_grid  # noqa: E402

W, H, D = 140, 60, 110
Y0 = 50
RMIN, RMAX = -70, 69


def inside(r, f):
    return RMIN <= r <= RMAX and 0 <= f < D


def noise(*a):
    """Deterministic hash noise in [0, 1)."""
    h = 2166136261
    for v in a:
        h ^= (int(v) * 2654435761) & 0xFFFFFFFF
        h = (h * 16777619) & 0xFFFFFFFF
    h ^= h >> 13
    h = (h * 1274126177) & 0xFFFFFFFF
    h ^= h >> 16
    return (h & 0xFFFFFF) / float(0x1000000)


def smooth_noise(x, y, scale, seed=0):
    """Value noise, smooth, in [0, 1)."""
    gx, gy = x / scale, y / scale
    x0, y0 = math.floor(gx), math.floor(gy)
    tx, ty = gx - x0, gy - y0
    tx, ty = tx * tx * (3 - 2 * tx), ty * ty * (3 - 2 * ty)
    a = noise(x0, y0, seed)
    b = noise(x0 + 1, y0, seed)
    c = noise(x0, y0 + 1, seed)
    d = noise(x0 + 1, y0 + 1, seed)
    return (a * (1 - tx) + b * tx) * (1 - ty) + (c * (1 - tx) + d * tx) * ty


# ---- existing cube -------------------------------------------------------
def load_site():
    data = json.loads((HERE.parent.parent / "out" / "rwanda_site.grid.json").read_text())
    _, cells = read_grid(data)
    return cells


SOFT = ("air", "water", "cave_air", "kelp", "seagrass", "bubble_column", "leaves", "vine", "grass",
        "flower", "dandelion", "poppy", "bush", "leaf_litter", "sugar_cane", "wildflowers")


def is_soft(b):
    return b is None or any(s in b for s in SOFT)


# ---- the lap ---------------------------------------------------------------
# (r, f, y, bank) waypoints; bank = outside-edge rise in blocks across the track
WP = [
    (-44, 16, 68, 0.0),   # 1 straight begins
    (4, 16, 68, 0.0),     # 2 start / finish
    (34, 16, 68, 0.0),    # 3 end of straight, braking 1
    (44, 18, 68.3, 0.0),  # 4 T1 left, R ~10
    (50, 25, 69.5, 0.0),
    (52, 34, 71, 0.0),    # 5 crest
    (49, 46, 69, 0.5),
    (42, 57, 67, 1.0),    # 6 T2 dip, banked
    (36, 65, 68.5, 0.6),
    (30, 71, 70, 0.25),   # 7 T2 exit climbing
    (22, 77, 72, 0.0),    # 8 T3
    (13, 80, 73, 0.0),    # 9 T4 right, braking 2
    (7, 86, 73.5, 0.0),
    (6, 93, 74, 0.0),     # 10 T5 left
    (2, 101, 75, 0.0),    # 11 back straight
    (-10, 102, 72, 0.0),
    (-22, 102, 69, 0.0),  # 12 dip
    (-36, 102, 70.5, 0.0),
    (-47, 102, 72, 0.0),  # 13 braking 3
    (-56, 99, 72, 0.0),
    (-61, 92, 72, 0.0),   # 14 hairpin
    (-57, 84, 72, 0.0),
    (-47, 81, 72, 0.0),
    (-35, 82, 72.5, 0.0),  # 15 forest leg
    (-26, 81.5, 73, 0.0),   # 16 double right
    (-20, 79.5, 72.5, 0.0),
    (-16.5, 75, 72, 0.0),
    (-18, 69.5, 70.5, 0.0),
    (-24, 66, 69.5, 0.0),  # 17 crest into the lake area
    (-27, 60, 68, 0.0),   # compression; esses L
    (-35, 55.5, 68, 0.0),   # R
    (-37, 47, 67.5, 0.0),  # L
    (-46, 42.5, 67.5, 0.0),  # R
    (-51, 34, 68, 0.0),   # 19 shore run
    (-57, 28, 68, 0.6),
    (-58, 22, 68, 1.0),   # 20 final curve, banked
    (-54, 17, 68, 0.6),
    (-48, 15.7, 68, 0.0),
]


def catmull(points, n=24):
    out = []
    P = points + points[:3]
    for k in range(len(points)):
        p0, p1, p2, p3 = P[k - 1] if k else points[-1], P[k], P[k + 1], P[k + 2]
        for j in range(n):
            t = j / n
            t2, t3 = t * t, t * t * t
            out.append(tuple(0.5 * ((2 * p1[c]) + (-p0[c] + p2[c]) * t
                                    + (2 * p0[c] - 5 * p1[c] + 4 * p2[c] - p3[c]) * t2
                                    + (-p0[c] + 3 * p1[c] - 3 * p2[c] + p3[c]) * t3)
                             for c in range(4)))
    return out


def lap():
    """Samples: list of dict(r, f, y, bank, s, tx, tf, kappa, width)."""
    raw = catmull(WP, 40)
    pts = [raw[0]]
    acc = 0.0
    for k in range(1, len(raw)):
        q, p = raw[k], raw[k - 1]
        acc += math.hypot(q[0] - p[0], q[1] - p[1])
        if acc >= 0.5:
            pts.append(q)
            acc = 0.0
    S = []
    s = 0.0
    n = len(pts)
    for k in range(n):
        r, f, y, b = pts[k]
        r2, f2 = pts[(k + 1) % n][:2]
        rp, fp = pts[k - 1][:2]
        tr, tf = r2 - rp, f2 - fp
        L = math.hypot(tr, tf) or 1
        tr, tf = tr / L, tf / L
        S.append(dict(r=r, f=f, y=y, bank=b, s=s, tr=tr, tf=tf))
        s += math.hypot(r2 - r, f2 - f)
    total = s
    # curvature (signed: + = left turn). Left of heading (tr, tf) in (r, f) plane:
    # seen from above with north (+r) up and west (+f) left, left of heading +r is +f.
    for k in range(n):
        a, c = S[k - 6], S[(k + 6) % n]
        cross = a["tr"] * c["tf"] - a["tf"] * c["tr"]
        ds = (c["s"] - a["s"]) % total or 1
        S[k]["kappa"] = math.asin(max(-1, min(1, cross))) / ds
    for p in S:
        on_straight = -46 <= p["r"] <= 36 and abs(p["f"] - 16) < 0.8
        p["hw"] = 5.0 if on_straight else 4.0
        p["straight"] = on_straight
    return S, total


def left_normal(p):
    # left of heading: rotate (tr, tf) by +90 deg in (r, f) with +f to the left of +r
    return (-p["tf"], p["tr"])


# ---- cell map: nearest centre-line sample for every cell -----------------
def cell_map(S, reach=15.0):
    best = {}
    for k, p in enumerate(S):
        nr, nf = left_normal(p)
        for dr in range(-16, 17):
            for df in range(-16, 17):
                r, f = round(p["r"]) + dr, round(p["f"]) + df
                if not inside(r, f):
                    continue
                vr, vf = r - p["r"], f - p["f"]
                dist = math.hypot(vr, vf)
                if dist > reach:
                    continue
                cur = best.get((r, f))
                if cur is None or dist < cur[1]:
                    lat = vr * nr + vf * nf
                    best[(r, f)] = (k, dist, lat)
    return best


def level_at(p, lat):
    """Top-of-surface level (y + 1 of a full block) at lateral offset lat."""
    base = p["y"] + 1
    if p["bank"] <= 0:
        return base
    hw = p["hw"]
    side = 1 if p["kappa"] > 0 else -1          # + = left turn, inside is +lat
    out = max(-hw, min(hw, -lat * side))       # + toward outside
    return base + p["bank"] * (out + hw) / (2 * hw)


def quant(level):
    """(y of top full block, has_slab_above)."""
    q = round(level * 2) / 2
    if q == int(q):
        return int(q) - 1, False
    return int(math.floor(q)) - 1, True


# ---- writing -----------------------------------------------------------------
# World rule: no light-emitting blocks (no lanterns, froglights, shroomlight, lamps,
# end rods). Each is swapped for the nearest plain block at write time, so the
# design logic above still sees the names it was written with.
NO_LIGHT = {
    "sea_lantern": "white_concrete",              # ceiling lamps, bay lamps
    "redstone_lamp[lit=false]": "white_concrete", # start-light columns
    "shroomlight": "orange_terracotta",           # warm glow in the bays
    "pearlescent_froglight": "smooth_quartz",     # pavilion/roof centre glints
    "ochre_froglight": "yellow_terracotta",       # pavilion inner glow
    "end_rod[facing=up]": "iron_bars",            # tower and stand posts
}


def write(cells, name, label):
    """cells: {(r, y, f): block} in world y; writes app/builds/rwanda/<name>.grid.json."""
    local = {}
    for (r, y, f), b in cells.items():
        u = y - Y0
        if inside(r, f) and 0 <= u < H and b is not None:
            local[(r, u, f)] = b
    grid = to_grid((W, H, D), local, name=label)
    path = HERE / f"{name}.grid.json"
    path.write_text(json.dumps(grid))
    print(f"wrote {path} ({len(local)} cells, {len(grid['palette'])} blocks)")
    return path
