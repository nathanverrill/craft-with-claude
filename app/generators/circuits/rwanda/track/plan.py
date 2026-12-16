"""The plan of Rwanda's track corridor, column by column, for the whole lap, under construction.

`build_plan()` returns a Plan:
  surf[(x, z)]   = (top y, kind)       flat corridor columns (track, kerbs, run-off, pit lane, verges)
  half[(x, z)]   = slab block          a bottom slab on top of the column (banked corners, half steps)
  slope[(x, z)]  = (edge y, distance)  columns beside the corridor eased to the ground at tile time
  above[(x,y,z)] = block               everything standing on the surface
Tiles are cut from it by tile.py. Run from app/:  python3 builds/rwanda/track/plan.py
The circuit is a proposal: this is our reading of it, built as a track being built.
"""
import heapq
import math
import pickle
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from line import Line, smooth, FRAME, ground_m  # noqa: E402

CACHE = HERE / "plan.pickle"

REACH = 50        # columns looked at either side of the centre line
VERGE = 12        # straights: flat verge to here from the centre
RUNOFF = 22       # outside of an ordinary corner
BAND_REACH = 42   # outside of a banded corner
SLOPE = 30
KERB = 2

# construction stages along the lap (s in metres from the grid end of the straight)
FIN, BINDER, BASE, KBASE, GRADED = "finished", "binder", "base", "kerbed base", "graded"


def stage(s):
    if s >= 5480 or s < 760:
        return FIN
    if s < 1320:
        return BINDER       # T1 exit, T2 and its compression: first asphalt down, kerbs in
    if s < 2950:
        return BASE         # T3, the technical section, the back straight
    if s < 4650:
        return GRADED       # hairpin, forest loop, hill B: earthworks and survey stakes
    return KBASE            # crest, compression, lake esses: base course with bare kerbs


# corners (from the curvature of the line; see line.py): (start, end, turn, banded run-off outside)
CORNERS = [
    (661, 923, "L", True),      # T1 into T2
    (1226, 1272, "R", False),
    (1315, 1621, "R", False),   # T3
    (1667, 1739, "R", False),
    (1797, 1946, "L", False),
    (2986, 3186, "L", False),   # hairpin
    (4212, 4359, "L", False),
    (4382, 4609, "R", False),
    (4846, 4977, "L", False),   # into the compression
    (4999, 5103, "R", False),   # lake esses
    (5133, 5238, "L", False),
    (5262, 5477, "R", False),
    (5508, 5937, "L", True),    # final curve
]
# banking, fraction of rise per metre across, towards the inside (left turns: inside is +d)
BANK = [(700, 760, 960, 1050, 0.12, "L"),     # T2: ramp in, full, ease to 6 then 4 percent, out
        (5490, 5530, 5900, 5960, 0.12, "L")]  # final curve
START_LINE = 185
GANTRY = START_LINE + 6
GRID_FRONT = 3
POLE_SIDE = +1       # pole on the left, the inside of T1
COL_OFFSET = 3.5
PIT_IN, PIT_FULL_IN, PIT_FULL_OUT, PIT_OUT = 5850, 5930, 650, 730
PIT_D, PIT_HALF = 17.0, 6.0
BRIDGE_S = 5905      # the haul-road bridge over the lap, just before the final curve's exit
MARSHAL = [5560, 5760, 450, 640]


def bank_at(s):
    for a, b, c, d, mag, turn in BANK:
        sign = 1 if turn == "L" else -1
        if a <= s < b:
            return sign * mag * (s - a) / (b - a)
        if b <= s < c:
            return sign * mag
        if c <= s < d:
            t = (s - c) / (d - c)     # 12 -> 6 -> 4 -> 0 percent over the exit
            v = mag * (1 - t) if turn != "L" or a > 1000 else (0.06 if t < 0.5 else 0.04 if t < 0.85 else 0.0)
            return sign * v
    return 0.0


def hw_at(s):
    """Half width: 16 m on the main straight and through T1 and T2, 14 m elsewhere."""
    if s < 1300 or s > 5990:
        w = 8.0
        if 1270 <= s < 1300:
            w = 8 - (s - 1270) / 30
        if 5990 < s <= 6020:
            w = 7 + (s - 5990) / 30
        return w
    return 7.0


def h32(x, z, k=0):
    v = (x * 73856093) ^ (z * 19349663) ^ (k * 83492791)
    return (v & 0xFFFF) / 65536


def model_top(col):
    return FRAME.y(ground_m(col[0] + 0.5, col[1] + 0.5))


class Plan:
    pass


def nearest_map(L, reach):
    n = len(L.pts)
    best = {}
    for i in range(n):
        cx, cz = L.pts[i]
        lx, lz = L.left(i)
        d = -reach
        while d <= reach:
            col = (math.floor(cx + lx * d), math.floor(cz + lz * d))
            if col not in best or abs(d) < abs(best[col][1]):
                best[col] = (i, d)
            d += 0.5

    def refine(col, i0):
        px, pz = col[0] + 0.5, col[1] + 0.5
        bi, bd = i0, 1e9
        for di in range(-25, 26):
            i = (i0 + di) % n
            x, z = L.pts[i]
            dd = (x - px) ** 2 + (z - pz) ** 2
            if dd < bd:
                bi, bd = i, dd
        x, z = L.pts[bi]
        lx, lz = L.left(bi)
        return bi, (px - x) * lx + (pz - z) * lz

    out = {c: refine(c, i) for c, (i, _) in best.items()}
    for _ in range(2):
        add = {}
        for (x, z), (i, _) in out.items():
            for nb in ((x + 1, z), (x - 1, z), (x, z + 1), (x, z - 1)):
                if nb not in out and nb not in add:
                    add[nb] = refine(nb, i)
        out.update({c: v for c, v in add.items() if abs(v[1]) <= reach})
    return out


# ---- models: (right, up, forward, block); forward 0 is the back ----------------------------

def _box(r1, r2, u1, u2, f1, f2, b):
    return [(r, u, f, b) for r in range(r1, r2 + 1) for u in range(u1, u2 + 1) for f in range(f1, f2 + 1)]


def dump_truck(load="gravel"):
    m = []
    for f in (1, 2, 6, 7):
        m += _box(-2, -2, 0, 1, f, f, "black_wool") + _box(2, 2, 0, 1, f, f, "black_wool")
    m += _box(-1, 1, 0, 1, 0, 8, "gray_concrete")
    m += _box(-2, 2, 2, 2, 0, 5, "yellow_concrete")               # bed floor
    m += _box(-2, -2, 3, 4, 0, 5, "yellow_concrete") + _box(2, 2, 3, 4, 0, 5, "yellow_concrete")
    m += _box(-1, 1, 3, 3, 0, 0, "yellow_concrete")               # tailgate
    m += _box(-2, 2, 3, 5, 6, 6, "yellow_concrete")               # bed front, canopy over the cab
    m += _box(-2, 2, 6, 6, 6, 8, "yellow_concrete")
    m += _box(-1, 1, 3, 3, 1, 5, load)                            # the load
    m += _box(-1, 1, 4, 4, 2, 4, load)
    m += _box(-2, 2, 2, 3, 7, 8, "yellow_concrete")               # engine
    m += _box(-2, -1, 4, 5, 7, 8, "gray_stained_glass")           # cab
    m += [(-2, 2, 9, "black_concrete"), (2, 2, 9, "black_concrete"), (0, 2, 9, "black_concrete")]
    return m


def excavator():
    m = []
    m += _box(-2, -2, 0, 1, 0, 5, "black_concrete") + _box(2, 2, 0, 1, 0, 5, "black_concrete")
    m += _box(-1, 1, 1, 1, 1, 4, "gray_concrete")
    m += _box(-2, 2, 2, 3, 0, 4, "yellow_concrete")
    m += _box(-2, 2, 2, 3, 0, 0, "black_concrete")                # counterweight
    m += _box(0, 2, 4, 4, 0, 2, "yellow_concrete")                # engine hood
    m += _box(-2, -1, 4, 5, 3, 4, "gray_stained_glass")           # cab
    m += _box(-2, -1, 6, 6, 3, 4, "yellow_concrete")
    boom = [(5, 4), (6, 5), (7, 6), (8, 7), (9, 7), (10, 6), (10, 5), (10, 4), (10, 3)]
    for f, u in boom:
        m += [(0, u, f, "yellow_concrete"), (1, u, f, "yellow_concrete")]
    m += [(0, 2, 10, "iron_block"), (1, 2, 10, "iron_block"), (0, 1, 11, "iron_block"), (1, 1, 11, "iron_block"),
          (0, 2, 11, "iron_block"), (1, 2, 11, "iron_block")]
    return m


def roller():
    m = []
    m += _box(-2, 2, 0, 1, 5, 6, "iron_block")                    # the drum
    m += _box(-2, -2, 0, 1, 0, 1, "black_wool") + _box(2, 2, 0, 1, 0, 1, "black_wool")
    m += _box(-1, 1, 1, 2, 0, 4, "yellow_concrete")
    m += _box(-2, 2, 2, 2, 5, 6, "yellow_concrete")               # drum frame
    m += [(0, 3, 2, "black_concrete")]                            # seat
    for r, f in ((-1, 1), (1, 1), (-1, 3), (1, 3)):
        m += [(r, 3, f, "iron_bars"), (r, 4, f, "iron_bars")]
    m += _box(-1, 1, 5, 5, 1, 3, "yellow_concrete")
    return m


def paver():
    m = []
    m += _box(-2, -2, 0, 0, 1, 5, "black_concrete") + _box(2, 2, 0, 0, 1, 5, "black_concrete")
    m += _box(-3, 3, 1, 2, 1, 5, "yellow_concrete")
    m += _box(-3, 3, 2, 3, 6, 6, "yellow_concrete")               # hopper front
    m += _box(-3, -3, 3, 3, 5, 5, "yellow_concrete") + _box(3, 3, 3, 3, 5, 5, "yellow_concrete")
    m += _box(-2, 2, 3, 3, 5, 5, "black_concrete")                # asphalt in the hopper
    m += _box(-4, 4, 0, 1, 0, 0, "light_gray_concrete")           # the screed, wider than the body
    m += _box(-2, 2, 3, 3, 1, 2, "black_concrete")                # operator's deck
    for r, f in ((-2, 1), (2, 1), (-2, 3), (2, 3)):
        m += [(r, 4, f, "iron_bars")]
    m += _box(-2, 2, 5, 5, 1, 3, "yellow_concrete")
    return m


def barrier_stack(k):
    """Waiting materials beside a gap: concrete barrier sections, armco rails or tyre bundles."""
    kind = k % 3
    m = _box(0, 1, 0, 0, 0, 3, "spruce_slab")
    if kind == 0:
        m += _box(0, 1, 1, 2, 0, 3, "light_gray_concrete")
    elif kind == 1:
        m += _box(0, 1, 1, 3, 0, 3, "iron_bars")
        m += _box(0, 1, 4, 4, 0, 3, "light_gray_concrete")
    else:
        m = []
        for r, f in ((0, 0), (0, 2), (1, 1), (0, 4)):
            m += _box(r, r + 1, 0, 2, f, f + 1, "black_wool")
        m += [(1, 3, 1, "black_wool"), (2, 3, 2, "black_wool")]
    return m


def gravel_heap():
    m = []
    for r in range(-3, 4):
        for f in range(-3, 4):
            h = 3 - max(abs(r), abs(f))
            for u in range(0, h + 1):
                m.append((r, u, f, "gravel"))
    return m


# ---- the plan ------------------------------------------------------------------------------------

def build_plan(verbose=True):
    L = Line()
    n = len(L.pts)
    T = [round(v) for v in L.h]
    lapmap = nearest_map(L, REACH)
    kr = smooth(L.k, 25)
    rl = [max(-4.5, min(4.5, 450 * v)) for v in kr]
    if verbose:
        print(f"lap {L.length:.0f} m, {len(lapmap)} columns in reach")

    def corner_info(s, d):
        side = 1 if d > 0 else -1
        kerb, run = False, None
        for a, b, turn, banded in CORNERS:
            inside = 1 if turn == "L" else -1
            mid = (a + b) / 2
            if side == inside and a + 0.2 * (b - a) <= s <= a + 0.8 * (b - a):
                kerb = True
            if side == -inside and mid <= s <= b + 15:
                kerb = True
            if side == -inside and a - 35 <= s <= b + 65:
                t = max(0.0, min(1.0, (s - (a - 35)) / 25, ((b + 65) - s) / 25))
                full = BAND_REACH if banded else RUNOFF
                width = VERGE + (full - VERGE) * t
                if not run or width > run[1]:
                    run = (banded, width, a, b)
        return kerb, run

    def bank_h(i, d):
        """Height of the surface over T at a signed offset (inside lower), in half blocks."""
        b = bank_at(L.s[i])
        if not b:
            return 0.0
        hw = hw_at(L.s[i])
        dd = max(-hw, min(hw, d))
        return round(2 * (-b * dd)) / 2

    surf, half, flat = {}, {}, set()
    pit_cols = {}

    def pit_d(s):
        if PIT_FULL_IN <= s or s <= PIT_FULL_OUT:
            return PIT_D
        if PIT_IN <= s < PIT_FULL_IN:
            t = (s - PIT_IN) / (PIT_FULL_IN - PIT_IN)
        elif PIT_FULL_OUT < s <= PIT_OUT:
            t = (PIT_OUT - s) / (PIT_OUT - PIT_FULL_OUT)
        else:
            return None
        t = t * t * (3 - 2 * t)
        return 8 + (PIT_D - 8) * t

    for col, (i, d) in lapmap.items():
        s = L.s[i]
        st = stage(s)
        ad = abs(d)
        hw = hw_at(s)
        bh = bank_h(i, d)
        y = T[i] + math.floor(bh)
        slab = bh - math.floor(bh) > 0.25
        x, z = col
        if ad < hw:
            if st == FIN:
                if ad >= hw - 1:
                    kind = "line"
                else:
                    off = abs(d - rl[i])
                    kind = "racing" if off < 1.0 else ("dither" if off < 1.6 else "asphalt")
            elif st == BINDER:
                kind = "binder"
            elif st in (BASE, KBASE):
                kind = "base_edge" if ad >= hw - 1 else "base"
            else:
                kind = "graded"
            surf[col] = (y, kind)
            if slab:
                half[col] = kind
            flat.add(col)
            continue
        # beyond the edge the banked height holds level
        y = T[i] + round(bh)
        pd = pit_d(s)
        if d > 0 and pd is not None and st == FIN:
            if d < pd + PIT_HALF:
                if pd >= PIT_D - 0.5 and hw + 1.5 <= d < hw + 3:
                    kind = "pitwall"
                elif d >= pd - PIT_HALF:
                    lane = pd - 0.5 <= d < pd + 0.5 and int(s / 3) % 2 == 0 and pd >= PIT_D - 0.5
                    kind = "line" if lane else "asphalt"
                else:
                    kind = "asphalt" if pd < PIT_D - 0.5 else "grass"
                surf[col] = (T[i], kind)
                pit_cols[col] = i
                flat.add(col)
                continue
            if d < (28.5 if pd >= PIT_D - 0.5 else pd + PIT_HALF + 1.5):
                surf[col] = (T[i], "asphalt" if pd >= PIT_D - 0.5 else "grass")   # the garages' apron to zonex's pit building (29 m)
                pit_cols[col] = i
                flat.add(col)
                continue
        kerb_ok = st in (FIN, BINDER, KBASE)
        kerb, run = corner_info(s, d)
        if kerb and kerb_ok and ad < hw + KERB:
            kind = ("kerb_r" if int(s / 2) % 2 else "kerb_w") if st != KBASE else "kerb_bare"
            surf[col] = (y, kind)
            flat.add(col)
            continue
        reach = run[1] if run else VERGE
        if 0 <= s < 700 and d < 0:
            reach = min(reach, VERGE)        # the stands' side of the straight stays to zonex
        if ad < reach:
            kind = verge_kind(st, s, ad, hw, run)
            surf[col] = (y, kind)
            flat.add(col)

    # barriers at the corridor's outer edge
    def lap_d(c):
        v = lapmap.get(c)
        return abs(v[1]) if v else 99

    barrier = {}
    for col in list(flat):
        y, kind = surf[col]
        if kind in ("asphalt", "line", "racing", "dither", "binder", "base", "base_edge", "graded",
                    "kerb_r", "kerb_w", "kerb_bare", "pitwall") or col in pit_cols:
            continue
        x, z = col
        for nb in ((x + 1, z), (x - 1, z), (x, z + 1), (x, z - 1)):
            if nb not in flat and lap_d(nb) >= lap_d(col) - 0.5:
                barrier[col] = "armco" if kind in ("grass", "earth") else "tyre"
                break

    above = {}

    def put(x, y, z, b):
        above[(x, y, z)] = b

    fence = {}
    for (x, z), kind in barrier.items():
        i = lapmap[(x, z)][0]
        s = L.s[i]
        st = stage(s)
        seg = int(s / 30)
        y = surf[(x, z)][0]
        installed = st == FIN or (st == BINDER and seg % 3 != 0)
        if installed:
            if kind == "armco":
                put(x, y + 1, z, "light_gray_concrete")
                put(x, y + 2, z, "iron_bars")
            else:
                put(x, y + 1, z, "black_wool")
                put(x, y + 2, z, ["red_wool", "white_wool", "blue_wool"][((x + z) // 3) % 3])
        if st in (FIN, BINDER) or (st in (BASE, KBASE) and seg % 2 == 0):
            for nb in ((x + 1, z), (x - 1, z), (x, z + 1), (x, z - 1)):
                if nb not in flat:
                    fence[nb] = (max(fence.get(nb, (0,))[0], y), st)
    for (x, z), (y, st) in fence.items():
        post = (x * 7 + z * 13) % 5 == 0
        surf[(x, z)] = (y, "grass" if st == FIN else "earth")
        if st == FIN:
            for k in range(1, 5):
                put(x, y + k, z, "andesite_wall" if post else "iron_bars")
            if post:
                put(x, y + 5, z, "andesite_wall")
        elif post:
            for k in range(1, 6):        # posts in, mesh still to come
                put(x, y + k, z, "andesite_wall")
    fence_cols = set(fence)

    # pit wall: concrete in all along, the fence above only near the line
    for col, i in pit_cols.items():
        if surf[col][1] == "pitwall":
            x, z = col
            y = surf[col][0]
            put(x, y + 1, z, "white_concrete")
            put(x, y + 2, z, "white_concrete")
            if L.s[i] < 420 or L.s[i] > 6000:
                for k in (3, 4, 5):
                    put(x, y + k, z, "iron_bars")

    # start line, grid boxes
    def at_s(s):
        return int(round(s)) % n

    def stamp(i, d, kind):
        x, z = L.pts[i]
        lx, lz = L.left(i)
        col = (math.floor(x + lx * d), math.floor(z + lz * d))
        if col in surf:
            surf[col] = (surf[col][0], kind)
        return col

    for k4 in range(0, 4):
        dd = -8 + 0.25
        while dd < 8:
            stamp(at_s(START_LINE + k4 * 0.5), dd, "line")
            dd += 0.25
    for p in range(1, 23):
        front = START_LINE - GRID_FRONT - 8 * (p - 1)
        c = COL_OFFSET * (POLE_SIDE if p % 2 else -POLE_SIDE)
        dd = c - 1.5
        while dd <= c + 1.5:
            stamp(at_s(front), dd, "yellow")
            dd += 0.25
        t = 0.0
        while t <= 6:
            stamp(at_s(front - t), c - 2, "line")
            stamp(at_s(front - t), c + 2, "line")
            t += 0.5

    # the start gantry: a bare steel frame, no lights yet (6 blocks of air under it)
    gi = at_s(GANTRY)
    gy = T[gi]
    gx, gz = L.pts[gi]
    lx, lz = L.left(gi)
    hx, hz = L.heading[gi]
    dd = -10.0
    while dd <= 10.0:
        x, z = math.floor(gx + lx * dd), math.floor(gz + lz * dd)
        if abs(dd) >= 9.5:
            for k in range(1, 10):
                put(x, gy + k, z, "gray_concrete")
            bx, bz = math.floor(gx + lx * dd + hx), math.floor(gz + lz * dd + hz)
            for k in range(1, 10):
                put(bx, gy + k, bz, "iron_bars")
        put(x, gy + 7, z, "light_gray_concrete")
        put(x, gy + 8, z, "iron_bars" if int(dd * 2) % 4 else "light_gray_concrete")
        put(x, gy + 9, z, "light_gray_concrete")
        dd += 0.5
    for dd in (-13.0, -12.0):      # scaffold tower against the left-hand post (outside the track)
        for t in (0.0, 1.0):
            x, z = math.floor(gx - lx * dd * -1 + hx * t), math.floor(gz - lz * dd * -1 + hz * t)
            for k in range(1, 11):
                put(x, gy + k, z, "scaffolding")
    gantry_clear = (gy + 1, gy + 6)

    # marshal posts in the finished part
    posts = []
    for s in MARSHAL:
        i = at_s(s)
        side = -1                       # outside (right) of the left-hand lap
        x, z = L.pts[i]
        lx, lz = L.left(i)
        dd = 7.0
        while dd < 48:
            c = (math.floor(x + lx * dd * side), math.floor(z + lz * dd * side))
            if c not in flat and c not in fence_cols:
                break
            dd += 0.5
        cx, cz = math.floor(x + lx * (dd + 2) * side), math.floor(z + lz * (dd + 2) * side)
        box = [(cx + a, cz + b) for a in (-1, 0, 1) for b in (-1, 0, 1)]
        if any(c in flat for c in box):
            continue
        y = T[i] + round(bank_h(i, -8))
        for c in box:
            surf[c] = (y, "post_floor")
            flat.add(c)
        tx, tz = -lx * side, -lz * side
        front = (round(tx), 0) if abs(tx) >= abs(tz) else (0, round(tz))
        for a in (-1, 0, 1):
            for b in (-1, 0, 1):
                if (a, b) != (0, 0) and a * front[0] + b * front[1] <= 0:
                    put(cx + a, y + 1, cz + b, "orange_concrete")
                    put(cx + a, y + 2, cz + b, "orange_concrete")
                put(cx + a, y + 3, cz + b, "smooth_stone_slab")
        fx, fz = cx + front[0], cz + front[1]
        px, pz = front[1], front[0]
        put(fx - px, y + 4, fz - pz, "black_concrete")
        put(fx, y + 4, fz, "verdant_froglight")
        put(fx + px, y + 4, fz + pz, "black_concrete")
        posts.append((s, cx, y, cz))

    # survey stakes and string lines on the graded stretches; edge stakes on base course
    for i in range(n):
        s = L.s[i]
        st = stage(s)
        x, z = L.pts[i]
        lx, lz = L.left(i)
        hw = hw_at(s)
        if st == GRADED:
            for side in (1, -1):
                c = (math.floor(x + lx * (hw - 0.5) * side), math.floor(z + lz * (hw - 0.5) * side))
                if c in surf:
                    y = surf[c][0]
                    if int(s) % 10 == 0:
                        put(c[0], y + 1, c[1], "oak_fence")
                        put(c[0], y + 2, c[1], "end_rod")
                    elif (c[0], y + 1, c[1]) not in above:
                        put(c[0], y + 1, c[1], "white_carpet")
            if int(s) % 20 == 0:
                c = (math.floor(x), math.floor(z))
                if c in surf:
                    put(c[0], surf[c][0] + 1, c[1], "oak_fence")
        elif st in (BASE, KBASE) and int(s) % 20 == 0:
            for side in (1, -1):
                c = (math.floor(x + lx * (hw + 2.5) * side), math.floor(z + lz * (hw + 2.5) * side))
                if c in surf and surf[c][1] in ("earth", "grass"):
                    put(c[0], surf[c][0] + 1, c[1], "oak_fence")
                    put(c[0], surf[c][0] + 2, c[1], "end_rod")

    # models: machines at the working fronts, materials beside the gaps
    def place(s, d, model, back=False):
        i = at_s(s)
        x, z = L.pts[i]
        lx, lz = L.left(i)
        hx, hz = L.heading[i]
        if back:
            hx, hz = -hx, -hz
        fx, fz = (round(hx), 0) if abs(hx) >= abs(hz) else (0, round(hz))
        rx, rz = -fz, fx
        bx, bz = math.floor(x + lx * d), math.floor(z + lz * d)
        cells = [(bx + rx * r + fx * f, u, bz + rz * r + fz * f, b) for r, u, f, b in model]
        tops = [surf[(cx, cz)][0] + (1 if (cx, cz) in half else 0) for cx, _, cz, _ in cells if (cx, cz) in surf]
        if not tops:
            return
        base = max(tops) + 1
        for cx, u, cz, b in cells:
            above[(cx, base + u, cz)] = b
        # chocks under the low side, so nothing hangs in the air
        for cx, u, cz, b in cells:
            if u == 0 and (cx, cz) in surf:
                top = surf[(cx, cz)][0] + (1 if (cx, cz) in half else 0)
                for yy in range(top + 1, base):
                    above[(cx, yy, cz)] = "coarse_dirt"

    machines = [
        (1416, -3.5, paver(), False),       # laying binder: the screed on the new asphalt
        (1426, -3.5, dump_truck("black_concrete"), False),   # feeding the paver's hopper
        (1380, 3.5, roller(), False),
        (2955, 3.5, dump_truck("gravel"), True),             # tipping base course at the front
        (2975, -3.0, gravel_heap(), False),
        (2925, -3.5, roller(), False),
        (3240, -14.0, excavator(), False),
        (3252, 3.0, dump_truck("coarse_dirt"), False),
        (4080, 14.0, excavator(), True),
        (4100, -3.0, dump_truck("coarse_dirt"), True),
        (4640, -15.0, excavator(), False),
        (4662, 3.0, dump_truck("gravel"), False),
        (4672, -3.0, gravel_heap(), False),
        (5468, -3.5, roller(), False),
    ]
    for s, d, m, back in machines:
        place(s, d, m, back)
    k = 0
    for s in range(760, 5480, 30):
        st = stage(s)
        seg = int(s / 30)
        gap = (st == BINDER and seg % 3 == 0) or (st in (BASE, KBASE) and seg % 4 == 1)
        if gap:
            side = 1 if seg % 2 else -1
            place(s + 10, side * 10.0, barrier_stack(k))
            k += 1

    # the haul-road bridge over the lap: deck and piers in, parapet on one side only
    bi = at_s(BRIDGE_S)
    bx0, bz0 = L.pts[bi]
    blx, blz = L.left(bi)
    bhx, bhz = L.heading[bi]
    span = []
    d = -50.0
    while d <= 27:
        for t in [v / 2 for v in range(-8, 9)]:
            span.append((d, t, (math.floor(bx0 + blx * d + bhx * t), math.floor(bz0 + blz * d + bhz * t))))
        d += 0.5
    under = [surf[c][0] + (1 if c in half else 0) for d, t, c in span if c in surf]
    deck = max(under) + 7          # 6 blocks of air over the highest surface under it
    lo_end, hi_end = -50.0, 27.0
    for d, t, (x, z) in span:
        edge = abs(t) >= 3.5
        put(x, deck, z, "smooth_stone" if not edge else "light_gray_concrete")
        put(x, deck - 1, z, "light_gray_concrete" if abs(t) in (1.0, 3.0) or edge else "air")
        if t >= 3.5:
            put(x, deck + 1, z, "iron_bars")
        if (abs(d - lo_end) < 1 or abs(d - hi_end) < 1 or abs(d - 10.5) < 0.6 or abs(d + 30) < 0.6) and abs(t) in (2.0, 2.5, -2.0):
            c = (x, z)
            top = surf[c][0] if c in surf else model_top(c)
            for yy in range(top + 1, deck - 1):
                put(x, yy, z, "gray_concrete")
    for k2 in list(above):
        if above[k2] == "air":
            del above[k2]
    # ramps: earth embankments either side, rising one in two to the deck
    ramp = {}
    for end, sign in ((lo_end, -1), (hi_end, 1)):
        for r in range(1, 15):
            d = end + sign * r
            for t in [v / 2 for v in range(-8, 9)]:
                c = (math.floor(bx0 + blx * d + bhx * t), math.floor(bz0 + blz * d + bhz * t))
                yr = deck - (r + 1) // 2
                if c in surf and c not in fence_cols:
                    continue
                ramp[c] = max(ramp.get(c, 0), yr)
    bridge_cols = {c for _, _, c in span}

    # slopes: from the corridor's edge to the ground, one up for one across (done at tile time)
    solid = set(flat) | fence_cols
    dist = {c: 0.0 for c in solid}
    heap = [(0.0, c) for c in solid]
    heapq.heapify(heap)
    steps = [(1, 0, 1), (-1, 0, 1), (0, 1, 1), (0, -1, 1), (1, 1, 1.414), (1, -1, 1.414), (-1, 1, 1.414),
             (-1, -1, 1.414)]
    src = {c: c for c in solid}
    while heap:
        dv, c = heapq.heappop(heap)
        if dv > dist.get(c, 1e9) or dv >= SLOPE:
            continue
        for a, b, w in steps:
            nb = (c[0] + a, c[1] + b)
            if nb in solid:
                continue
            nd = dv + w
            if nd < dist.get(nb, 1e9):
                dist[nb] = nd
                src[nb] = src[c]
                heapq.heappush(heap, (nd, nb))
    slope = {}
    for c, dv in dist.items():
        if c in solid:
            continue
        v = lapmap.get(c)
        if v and 0 <= L.s[v[0]] < 700 and v[1] < -VERGE - 8:
            continue                    # the stands' platform: not ours
        if v and (L.s[v[0]] < 700 or L.s[v[0]] > 5850) and v[1] > 24:
            continue                    # the pit building's platform: not ours
        sv = lapmap.get(src[c])
        st = stage(L.s[sv[0]]) if sv else GRADED
        slope[c] = (surf[src[c]][0], math.floor(dv), st)
    for c, yr in ramp.items():
        slope.pop(c, None)
        surf[c] = (yr, "haul")
        flat.add(c)

    plan = Plan()
    plan.surf, plan.half, plan.above, plan.slope = surf, half, above, slope
    plan.flat = flat
    plan.lap_len = L.length
    plan.posts = posts
    plan.gantry = (gi, gantry_clear)
    plan.bridge = dict(s=BRIDGE_S, deck=deck, cols=sorted(bridge_cols), under_max=max(under))
    plan.lap_pts = [(L.s[i], L.pts[i], L.h[i]) for i in range(0, n, 10)]
    plan.T = T
    if verbose:
        print(f"{len(surf)} surface columns, {len(half)} half steps, {len(slope)} slope columns, "
              f"{len(above)} blocks above, {len(barrier)} barrier, {len(fence)} fence, {len(posts)} marshal posts")
        print(f"gantry at s {GANTRY} y {gy} (air {gantry_clear}); bridge deck y {deck} over max surface {max(under)}")
    return plan


def verge_kind(st, s, ad, hw, run):
    """Run-off and verges by stage. Banded run-off: black, yellow, red, green (+ pale blue), sand."""
    if run and run[0] and st in (FIN, BINDER):
        _, width, a, b = run
        k = ad - hw - KERB
        mid = (a + b) / 2
        if k < 6:
            return "black"
        if st == BINDER and s > mid + 20:
            return "sand" if s < b + 30 else "earth"       # bands not yet painted; base sand, then bare
        stripes = ["yellow", "red", "green"] + (["blue"] if a > 5000 else [])
        j = int((k - 6) / 2.5)
        if j < len(stripes):
            return stripes[j]
        return "sand"
    if st == FIN:
        return "grass"
    if st == BINDER:
        return "earth"
    if st in (BASE, KBASE):
        return "earth"
    return "earth"


SURF = {
    "asphalt": "gray_concrete", "line": "white_concrete", "racing": "black_concrete", "yellow": "yellow_concrete",
    "kerb_r": "red_concrete", "kerb_w": "white_concrete", "kerb_bare": "smooth_stone",
    "binder": "polished_blackstone", "black": "black_concrete", "red": "red_concrete", "green": "green_concrete",
    "blue": "light_blue_concrete", "sand": "sand", "grass": "grass_block", "pitwall": "gray_concrete",
    "post_floor": "smooth_stone", "haul": "coarse_dirt",
}
SLAB = {"asphalt": "deepslate_tile_slab", "dither": "deepslate_tile_slab", "racing": "blackstone_slab",
        "line": "smooth_quartz_slab", "yellow": "smooth_quartz_slab", "binder": "polished_blackstone_slab"}


def surface_block(kind, x, z):
    if kind == "dither":
        return "black_concrete" if (x + z) % 2 else "gray_concrete"
    if kind == "base":
        return "andesite" if h32(x, z, 1) < 0.18 else "gravel"
    if kind == "base_edge":
        return "coarse_dirt" if h32(x, z, 2) < 0.5 else "gravel"
    if kind in ("graded", "earth"):
        v = h32(x // 3, z // 3, 3) * 0.6 + h32(x, z, 4) * 0.4
        return "coarse_dirt" if v < 0.45 else ("packed_mud" if v < 0.72 else "terracotta")
    if kind == "haul":
        return "gravel" if h32(x, z, 5) < 0.3 else "coarse_dirt"
    return SURF[kind]


def load(rebuild=False):
    if CACHE.exists() and not rebuild:
        return pickle.loads(CACHE.read_bytes())
    p = build_plan()
    CACHE.write_bytes(pickle.dumps(p))
    return p


if __name__ == "__main__":
    import plan as _plan
    _plan.load(rebuild=True)
