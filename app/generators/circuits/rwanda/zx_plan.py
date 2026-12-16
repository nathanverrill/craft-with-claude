"""The plan: every footprint as single-layer zones, with its surface heights."""
import math
from zx_common import (lap, cell_map, level_at, quant, inside, load_site, is_soft, noise,
                       smooth_noise, Y0)

S, LAP = lap()
NEAR = cell_map(S, reach=16.0)

# ---- fixed footprints (r1, r2, f1, f2 inclusive) -----------------------------
PIT_LANE = (-42, 36, 22, 27)      # y68
PIT_WALL_F = 21
PIT_BLDG = (-24, 22, 28, 37)      # floor y68
PADDOCK = [(-22, 22, 38, 41, 67), (-22, 22, 42, 45, 66), (-22, 22, 46, 50, 65)]
STANDS = [(-34, -18), (-12, 6), (12, 28)]   # f 3..10
STAND_F = (3, 10)
TOWER = (-4, 46, 65)               # centre r, f, base y
PAVILIONS = [  # (group, r, f, diameter, floor y); placed on synn0's dry terraces
    ("A", -66, 3, 5, 63), ("A", -62, 8, 8, 64), ("A", -67, 14, 6, 63),
    ("B", -26, 49, 5, 66),
    ("C", 17, 55, 6, 66), ("C", 18, 64, 8, 66), ("C", 25, 58, 5, 65),
]
BRIDGE_AT = (-50, 36)

CORRIDOR = 6.3


def in_box(r, f, box):
    r1, r2, f1, f2 = box[:4]
    return r1 <= r <= r2 and f1 <= f <= f2


def zone_of(r, f):
    """What fixed footprint (r, f) is in, or None."""
    if in_box(r, f, PIT_LANE) or (f == PIT_WALL_F and PIT_LANE[0] <= r <= PIT_LANE[1]):
        return "pit"
    if in_box(r, f, PIT_BLDG):
        return "pitbldg"
    for box in PADDOCK:
        if in_box(r, f, box):
            return "paddock"
    if STAND_F[0] <= f <= STAND_F[1]:
        for r1, r2 in STANDS:
            if r1 <= r <= r2:
                return "stand"
    return None


def track_cells():
    """{(r, f): dict(k, lat, dist, track, ytop, slab)} for the corridor (and bands
    reach, flagged by dist)."""
    out = {}
    for (r, f), (k, dist, lat) in NEAR.items():
        p = S[k]
        z = zone_of(r, f)
        if z in ("pit", "pitbldg", "paddock") or (z == "stand" and f < 10):
            continue
        if -46 <= r <= 34 and 9 <= f <= 22:
            # the main straight, exact: f 11..20, level at y68
            lat = f - 15.5
            track = 11 <= f <= 20
            ytop, slab = 68, False
            dist = abs(lat) + 0.5
        else:
            track = abs(lat) < p["hw"]
            lv = level_at(p, max(-p["hw"] + 0.5, min(p["hw"] - 0.5, lat)))
            ytop, slab = quant(lv)
        out[(r, f)] = dict(k=k, lat=lat, dist=dist, track=track, ytop=ytop, slab=slab,
                           corridor=dist <= CORRIDOR)
    return out


TRACK = track_cells()


def kerb_side(k):
    """Kerb flags for sample k: (inside, outside) where the lap turns."""
    p = S[k]
    kap = p["kappa"]
    if abs(kap) < 1 / 16 or p["straight"]:
        return False, False
    # exit: curvature is falling along the lap
    nxt = S[(k + 8) % len(S)]["kappa"]
    exit_ = abs(nxt) < abs(kap) * 0.85
    return True, exit_


SITE = None


def site():
    global SITE
    if SITE is None:
        SITE = load_site()
    return SITE


def existing(r, y, f):
    return site().get((r, y - Y0, f))


def site_top(r, f):
    """Highest solid (non-soft) y in the column, or None."""
    top = None
    for u in range(0, 60):
        b = site().get((r, u, f))
        if b is not None and not is_soft(b):
            top = u + Y0
    return top


def foundation_block(r, y, f):
    n = noise(r, y, f, 7)
    sn = smooth_noise(r + y * 0.7, f, 5, 3)
    if y <= 60:
        return ("tuff" if sn < 0.3 else "andesite" if sn < 0.45 else "stone") if n > 0.1 else "cobblestone"
    if y <= 63:
        return "packed_mud" if sn < 0.45 else ("brown_terracotta" if n < 0.6 else "mud_bricks")
    if y <= 65:
        return "brown_terracotta" if sn < 0.35 else "terracotta"
    return ("red_terracotta" if sn < 0.4 else "terracotta") if n > 0.12 else "brown_terracotta"


def fill_column(cells, r, f, ytop, top_block=None, clear_above=True):
    """Foundation from the sea floor to ytop, then optionally clear above it."""
    for y in range(Y0 + 1, ytop):
        b = existing(r, y, f)
        if is_soft(b) or y >= ytop - 2:
            cells[(r, y, f)] = foundation_block(r, y, f)
    if top_block:
        cells[(r, ytop, f)] = top_block
    if clear_above:
        for y in range(ytop + 1, Y0 + 60):
            b = existing(r, y, f)
            if b is not None and b != "air":
                cells[(r, y, f)] = "air"
