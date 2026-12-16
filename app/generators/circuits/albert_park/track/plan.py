"""The plan of Albert Park's track corridor, column by column, for the whole lap (rage-albert_park).

A semi-street circuit on the park roads round the lake: the race surface is the road itself,
held level across, lined both sides by concrete walls with debris fencing on top, red and white
kerbs at the corners, gravel traps outside the fast corners and asphalt run-off outside the slow
ones (tyres in front of the wall where a trap ends), the pit lane on Aughtie Drive beside the
straight with its pit wall (not on the map: placed from the photographs), the grid, the start
gantry, marshal light panels, one race-week footbridge, and the two real underpasses that carry
the park's service road and footpath under the lap (OSM 28119449, 28119452), with their ramps.

Reused from the Baku track generator (rage-baku). Everything is worked in metres and turned
into blocks through the frame (`m()`), so the plan holds at any F["scale"]. Run from app/ with
PYTHONPATH=.:builds/albert_park/track:
    python3 builds/albert_park/track/plan.py      # rebuild plan.pickle and print a summary
"""
import json
import math
import pickle
from pathlib import Path

from bridge import geo, reroute
from line import BY_ID, FRAME, LAP, OSM, SCALE, STEP, Line, chain, ground_m, lap_xz, m, nearest_s, smooth, xz, y_of

F = json.load(open(Path(__file__).resolve().parents[1] / "frame.json"))
HERE = Path(__file__).resolve().parent
CACHE = HERE / "plan.pickle"

KERB = 1.0          # m, kerb outside the white line at corners
VERGE = 1.0         # m, between the line or kerb and the wall on a plain stretch
REACH = 40          # m looked at either side of the centre line
LIFT = 3            # the gantry raised for riders: 7 blocks of air under the light panel
SEAM_GAP = 120      # m of lap apart: two parts of the lap side by side, a wall between
CORNER_K = 1 / 60   # 1/m: tighter than this is a corner (kerbs, marshal panel, run-off)
FAST_R = 28         # m: a corner of wider radius than this is fast: a gravel trap outside it
ESCAPE_SLOW = 9.0   # m of asphalt run-off outside a slow corner
ESCAPE_FAST = 16.0  # m outside a fast corner: 3 m of asphalt, then gravel
APRON = 3.0         # m of asphalt between the kerb and the gravel
# Race surface width (metres) by park road, estimated from the photographs (published 12-15 m)
WIDTH = {"Aughtie Drive": 14, "Albert Road Drive": 13, "Lakeside Drive": 14, "Ross Gregory Drive": 13, None: 13}
# The pit straight: from the photographs at s 500 the asphalt runs 8 m left (south-west) and
# 10 m right of the map line; then the pit wall (1 m), the pit lane (14 m: fast lane and working
# lane) and a 2.5 m apron before the garages (grian's pit building at about 29 m).
STRAIGHT = (150, 960)        # lap m: turn 16 exit to the braking zone for turn 1
STRAIGHT_L, STRAIGHT_R = 8.0, 9.0
PIT_WALL = 1.0
PIT_HALF = 5.0
PIT_APRON = 1.5
PIT_IN = (80, 240)           # lap m: the pit lane leaves inside turn 16 and reaches its full offset
PIT_OUT = (680, 775)         # lap m: it closes in and rejoins before the service-road underpass
START_S = 480                # lap m: the start line, about the middle of the pit building (guess)
FOOTBRIDGE_S = 905           # lap m: a race-week footbridge over the straight before turn 1 (guess)
FOOTBRIDGE_AIR = 6           # blocks of air over the race surface (rule: 5 at least)
TUNNELS = {28119449: 5.0, 28119452: 4.0}   # underpasses under the lap: internal width, metres
TUNNEL_AIR = 5               # blocks of headroom inside (rule: 5)
RAMP_GRADE = 5.0             # m along for 1 m down on the ramps (the photos: about 35 m ramps)

ASPHALT, LINE, RACING, DITHER, KERB_R, KERB_W, RUNOFF_A, PITLANE, CHECK_B, CHECK_W, GRID, GRAVEL = range(12)
SURF = {ASPHALT: "gray_concrete", LINE: "white_concrete", RACING: "black_concrete",
        KERB_R: "red_concrete", KERB_W: "white_concrete", RUNOFF_A: "gray_concrete",
        PITLANE: "gray_concrete", CHECK_B: "black_concrete", CHECK_W: "white_concrete",
        GRID: "white_concrete", GRAVEL: "gravel", "apron": "smooth_stone"}
RACE = (ASPHALT, LINE, RACING, DITHER, KERB_R, KERB_W, CHECK_B, CHECK_W, GRID)
PER = lambda metres: max(1, int(m(metres) / STEP))


def model_top(col):
    """The terrain's own top block at a column (what the ground builder starts from)."""
    return FRAME.y(ground_m(col[0] + 0.5, col[1] + 0.5))


def polygon_cells(test, max_m=2500):
    """Columns inside matching outlines; outlines wider than max_m (the Caspian) are left out."""
    cells = set()
    for f in OSM:
        if not test(f["tags"]):
            continue
        ring0 = f.get("points") or (f.get("rings") or [[]])[0]
        if ring0:
            la = [p[0] for p in ring0]
            lo = [p[1] for p in ring0]
            if (max(la) - min(la)) * geo.M_PER_DEG > max_m or (max(lo) - min(lo)) * FRAME.east > max_m:
                continue
        if f.get("points"):
            pts = f["points"]
            if pts[0] == pts[-1] and len(pts) > 3:
                cells |= geo.footprint(FRAME, pts)
        elif f.get("rings"):
            outer = [r for r, role in zip(f["rings"], f.get("roles", [])) if role == "outer"]
            inner = [r for r, role in zip(f["rings"], f.get("roles", [])) if role == "inner"]
            for r in outer:
                cells |= geo.footprint(FRAME, r, holes=inner)
    return cells


def nearest_map(line, reach):
    """{col: (i, d)}: nearest sample and signed offset (blocks, + left of travel)."""
    best = {}
    n = len(line.pts)
    for i in range(0, n, 2):
        cx, cz = line.pts[i]
        lx, lz = line.left(i)
        d = -reach
        while d <= reach:
            col = (math.floor(cx + lx * d), math.floor(cz + lz * d))
            if col not in best or abs(d) < abs(best[col][1]):
                best[col] = (i, d)
            d += 0.5

    def refine(col, i0):
        px, pz = col[0] + 0.5, col[1] + 0.5
        bi, bd = i0, 1e18
        for di in range(-30, 31):
            i = i0 + di
            if line.closed:
                i %= n
            elif not 0 <= i < n:
                continue
            x, z = line.pts[i]
            dd = (x - px) ** 2 + (z - pz) ** 2
            if dd < bd:
                bi, bd = i, dd
        x, z = line.pts[bi]
        lx, lz = line.left(bi)
        return bi, (px - x) * lx + (pz - z) * lz
    out = {c: refine(c, i) for c, (i, _) in best.items()}
    # a column may sit nearer another part of the lap than the one that found it
    return out


def ds(L, a, b):
    d = abs(a - b)
    return min(d, L.length - d) if L.closed else d


def corners(L):
    """[(s_from, s_to, turn)] where the lap turns tighter than CORNER_K."""
    out = []
    n = len(L.pts)
    kk = smooth(L.k, int(m(4) / (0.5 / SCALE)), True)
    inside = False
    for i in range(n):
        c = abs(kk[i]) * SCALE > CORNER_K
        if c and not inside:
            a = i
            inside = True
        elif not c and inside:
            inside = False
            seg = kk[a:i]
            turn = "L" if sum(seg) > 0 else "R"
            if L.s[i] - L.s[a] >= 3:
                out.append([L.s[a], L.s[i], turn])
    merged = []
    for c in out:
        if merged and c[0] - merged[-1][1] < 12 and c[2] == merged[-1][2]:
            merged[-1][1] = c[1]
        else:
            merged.append(c)
    return [tuple(c) for c in merged]


def ease(s, a, b, e):
    """1 inside [a, b], easing to 0 over e metres outside."""
    if a <= s <= b:
        return 1.0
    d = a - s if s < a else s - b
    return max(0.0, 1 - d / e)


def lap_heights(L):
    """Track heights: the terrain's low envelope (tree tops in the source lift it) smoothed; the
    pit straight held to an even grade."""
    n = len(L.pts)
    raw = L.raw
    w = PER(15)
    env = [min(raw[(i + k) % n] for k in range(-w, w + 1, 4)) for i in range(n)]
    h = smooth(env, PER(35), True)
    long = smooth(env, PER(150), True)
    for i in range(n):
        e = ease(L.s[i], *STRAIGHT, 60)
        if e:
            h[i] = h[i] * (1 - e) + long[i] * e
    return smooth(h, PER(8), True)


def half_widths(L):
    segs = []
    for w in LAP:
        width = WIDTH.get(BY_ID[w]["tags"].get("name"), WIDTH[None])
        p = chain([w])
        for a, b in zip(p, p[1:]):
            segs.append((a, b, width))

    def dist(p, a, b):
        dx, dz = b[0] - a[0], b[1] - a[1]
        L2 = dx * dx + dz * dz or 1e-9
        t = max(0, min(1, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dz) / L2))
        return math.hypot(p[0] - a[0] - t * dx, p[1] - a[1] - t * dz)
    left, right = [], []
    last = WIDTH[None]
    for i, p in enumerate(L.pts):
        if i % 10 == 0:
            last = min(segs, key=lambda sg: dist(p, sg[0], sg[1]))[2]
        e = ease(L.s[i], *STRAIGHT, 50)
        left.append(m(last / 2 * (1 - e) + STRAIGHT_L * e))
        right.append(m(last / 2 * (1 - e) + STRAIGHT_R * e))
    k = PER(8)
    return smooth(left, k, True), smooth(right, k, True)


def pit_line(L, HR):
    """The pit lane's centre: the lap's line offset to the right (towards the pit building)."""
    full = STRAIGHT_R + PIT_WALL + PIT_HALF
    pts = []
    s = PIT_IN[0]
    while s <= PIT_OUT[1]:
        i = L.at_s(s)
        if s < PIT_IN[1]:
            t = (s - PIT_IN[0]) / (PIT_IN[1] - PIT_IN[0])
        elif s > PIT_OUT[0]:
            t = (PIT_OUT[1] - s) / (PIT_OUT[1] - PIT_OUT[0])
        else:
            t = 1.0
        t = t * t * (3 - 2 * t)
        start = HR[i] / SCALE - PIT_HALF + 1.5      # the lane's inner edge just inside the track edge
        off = m(start + (full - start) * t)
        x, z = L.pts[i]
        lx, lz = L.left(i)
        pts.append((x - lx * off, z - lz * off))
        s += 1.0
    return Line(pts, closed=False)


class Plan:
    pass


def build_plan(verbose=True):
    L = Line(reroute.splice(lap_xz(), "albert_park"), closed=True)   # stretches corrected from F1 positions
    L.h = lap_heights(L)
    n = len(L.pts)
    T = lambda i: round(L.h[i])
    S = lambda s: L.at_s(s % L.length)
    HL, HR = half_widths(L)
    P = pit_line(L, HR)
    ph = []
    for x, z in P.pts:
        s, _ = nearest_s(L, x, z, every=4)
        ph.append(L.h[S(s)])
    P.h = smooth(ph, 10, False)
    CORN = corners(L)
    start_s = START_S

    lapmap = nearest_map(L, m(REACH))
    pitmap = nearest_map(P, m(PIT_HALF + PIT_WALL + PIT_APRON + 2))
    buildings = polygon_cells(lambda t: "building" in t or "building:part" in t)
    water = polygon_cells(lambda t: t.get("natural") == "water" or t.get("leisure") == "swimming_pool"
                          or t.get("water") is not None)

    kr = smooth(L.k, 25, True)
    rl = [max(-m(3), min(m(3), 260 * v)) for v in kr]     # the racing line towards the inside
    kk = smooth(L.k, PER(4), True)
    corner_info = []
    for a, b, turn in CORN:
        ia, ib = S(a), S(b)
        idx = range(ia, ib) if ib > ia else list(range(ia, n)) + list(range(0, ib))
        kmax = max(abs(kk[i]) for i in idx) / SCALE
        corner_info.append((a, b, turn, 1 / max(kmax, 1e-6)))

    def corner_at(s):
        for a, b, turn, r in corner_info:
            if a - 8 <= s <= b + 25:
                return a, b, turn, r
        return None

    surf = {}
    flat = set()
    owner = {}
    over_buildings = 0
    escape_cols = set()
    for col, (i, d) in lapmap.items():
        s = L.s[i]
        y = T(i)
        hw = HL[i] if d > 0 else HR[i]
        ad = abs(d)
        side = 1 if d > 0 else -1
        if ad < hw:
            if col in buildings:
                over_buildings += 1
            if ad >= hw - m(0.5):
                kind = LINE
            else:
                off = abs(d - (HL[i] - HR[i]) / 2 - rl[i])
                kind = RACING if off < m(0.8) else (DITHER if off < m(1.4) else ASPHALT)
            surf[col] = (y, kind)
            flat.add(col)
            owner[col] = s
            continue
        if col in buildings or col in water:
            continue
        c = corner_at(s)
        kerb = False
        run, fast = 0.0, False
        if c:
            a, b, turn, r = c
            inside = 1 if turn == "L" else -1
            if side == inside and a <= s <= b:
                kerb = True
            if side == -inside and (a + b) / 2 <= s <= b + 15:
                kerb = True
            if side == -inside and a - 5 <= s <= b + 20:
                fast = r >= FAST_R
                run = m(ESCAPE_FAST if fast else ESCAPE_SLOW)
            if STRAIGHT[0] + 30 <= s <= PIT_OUT[1] + 10 and side == -1:
                run = 0.0                           # the pit lane side of the straight
        kw = m(KERB) if kerb else 0
        if ad < hw + kw:
            surf[col] = (y, KERB_R if int(s / 1.5) % 2 else KERB_W)
            flat.add(col)
            owner[col] = s
            continue
        if ad < hw + kw + m(VERGE) + run:
            if ad >= hw + kw + m(VERGE):
                escape_cols.add(col)
            kind = RUNOFF_A
            if fast and ad >= hw + kw + m(APRON) and ad < hw + kw + m(VERGE) + run - m(1):
                kind = GRAVEL
            surf[col] = (y, kind)
            flat.add(col)
            owner[col] = s

    # notches on the outside of tight corners: a closing of radius 2
    R = 2
    near = {}
    for (x, z) in flat:
        for a_ in range(-R, R + 1):
            for b_ in range(-R, R + 1):
                near.setdefault((x + a_, z + b_), (x, z))
    for c, src in near.items():
        if c in flat or c in buildings or c in water:
            continue
        if all((c[0] + a_, c[1] + b_) in near for a_ in range(-R, R + 1) for b_ in range(-R, R + 1)):
            k = surf[src][1]
            surf[c] = (surf[src][0], GRAVEL if k == GRAVEL else RUNOFF_A)
            owner[c] = owner[src]
            if src in escape_cols:
                escape_cols.add(c)
    flat |= set(surf)

    # the pit lane, its wall on the track side, the apron on the garage side
    pitwall = set()
    pit_cols = set()
    for col, (j, d) in pitmap.items():
        if col in buildings or col in water:
            continue
        if col in surf and surf[col][1] in RACE:
            continue
        x, z = P.pts[j]
        s_l, sep = nearest_s(L, x, z, every=8)
        i = S(s_l)
        lx, lz = P.left(j)
        tx, tz = L.pts[i]
        track_side = 1 if (tx - x) * lx + (tz - z) * lz > 0 else -1
        y = round(P.h[j])
        sd = d * track_side
        pw = m(PIT_HALF)
        walled = sep >= HR[i] + pw + m(PIT_WALL) * 0.5
        if walled and pw <= sd < pw + m(PIT_WALL):
            surf[col] = (y, RUNOFF_A)
            pitwall.add(col)
        elif -pw <= sd < pw:
            dash = int(P.s[j] / 3) % 2 == 0
            kind = LINE if (abs(sd) < m(0.5) and dash) else PITLANE
            surf[col] = (y, kind)
            pit_cols.add(col)
        elif -pw - m(PIT_APRON) <= sd < -pw and col not in surf:
            surf[col] = (y, "apron")
            pit_cols.add(col)
        else:
            continue
        flat.add(col)
        owner.setdefault(col, PIT_IN[0] + P.s[j])
    # pit entry and exit lines across the lane where it reaches its wall
    for sl in (PIT_IN[1], PIT_OUT[0]):
        j = min(range(len(P.pts)), key=lambda k: abs(P.s[k] - (sl - PIT_IN[0])))
        x, z = P.pts[j]
        lx, lz = P.left(j)
        dd = -m(PIT_HALF)
        while dd < m(PIT_HALF):
            col = (math.floor(x + lx * dd), math.floor(z + lz * dd))
            if col in pit_cols and surf[col][1] in (PITLANE, LINE):
                surf[col] = (surf[col][0], LINE)
            dd += 0.5

    seam = set()
    for (x, z), s in list(owner.items()):
        for nb in ((x + 1, z), (x - 1, z), (x, z + 1), (x, z - 1)):
            if nb in owner and ds(L, owner[nb], s) > SEAM_GAP and (x, z) not in pit_cols and nb not in pit_cols:
                seam.add((x, z))
    for c in seam:
        surf[c] = (surf[c][0], RUNOFF_A)

    above = {}

    def put(x, y, z, b):
        above[(x, y, z)] = b

    # walls: concrete, two blocks, with debris fencing to five, on the outermost flat column
    barrier = set(seam)
    for col in flat:
        if col in pitwall or col in pit_cols:
            continue
        if surf[col][1] not in (RUNOFF_A, GRAVEL):
            continue
        x, z = col
        if any(nb not in flat for nb in ((x + 1, z), (x - 1, z), (x, z + 1), (x, z - 1))):
            barrier.add(col)
    for c in barrier:
        surf[c] = (surf[c][0], RUNOFF_A)
    tyre = {c for c in barrier if c in escape_cols and c not in seam}
    for (x, z) in barrier:
        y = surf[(x, z)][0]
        if (x, z) in tyre:
            put(x, y + 1, z, "black_wool")
            put(x, y + 2, z, ["red_wool", "white_wool"][((x + z) // 2) % 2])
        else:
            put(x, y + 1, z, "light_gray_concrete")
            put(x, y + 2, z, "light_gray_concrete")
        post = (x * 7 + z * 13) % 4 == 0
        for k in (3, 4, 5):
            put(x, y + k, z, "andesite_wall" if post else "iron_bars")
    for (x, z) in pitwall:
        y = surf[(x, z)][0]
        put(x, y + 1, z, "white_concrete")
        put(x, y + 2, z, "white_concrete")
        for k in (3, 4, 5):
            put(x, y + k, z, "iron_bars")
    # gaps in the track's wall where the pit lane leaves and rejoins
    for col in list(barrier):
        if col in seam:
            continue
        x, z = col
        if any(nb in pit_cols for nb in ((x + 1, z), (x - 1, z), (x, z + 1), (x, z - 1),
                                         (x + 2, z), (x - 2, z), (x, z + 2), (x, z - 2))):
            y = surf[col][0]
            for k in range(1, 6):
                above.pop((x, y + k, z), None)
            barrier.discard(col)
            surf[col] = (y, PITLANE)
            pit_cols.add(col)

    # start line, finish line (chequered, just past it), grid, gantry
    def across(s, fn, extra=0.0):
        i = S(s)
        x, z = L.pts[i]
        lx, lz = L.left(i)
        dd = -HR[i] - extra
        while dd < HL[i] + extra:
            col = (math.floor(x + lx * dd), math.floor(z + lz * dd))
            if col in surf and surf[col][1] in RACE:
                fn(col, dd)
            dd += 0.25
    for k in range(2):
        across(start_s + k * 0.5, lambda col, dd: surf.__setitem__(col, (surf[col][0], LINE)))
    for k in range(2):
        across(start_s + 2 + k, lambda col, dd: surf.__setitem__(
            col, (surf[col][0], CHECK_B if (col[0] + col[1]) % 2 else CHECK_W)))

    def stamp(s, d, kind):
        i = S(s)
        x, z = L.pts[i]
        lx, lz = L.left(i)
        col = (math.floor(x + lx * d), math.floor(z + lz * d))
        if col in surf and surf[col][1] in RACE:
            surf[col] = (surf[col][0], kind)
    gi = S(start_s)
    mid = (HL[gi] - HR[gi]) / 2
    for p in range(1, 23):               # 22 cars, two staggered columns 8 m apart (f1-rules)
        front = start_s - 3 - 8 * (p - 1)
        c = mid + m(3.5) * (-1 if p % 2 else 1)     # pole on the right: the inside for turn 1
        dd = c - m(1.5)
        while dd <= c + m(1.5):
            stamp(front, dd, GRID)
            dd += 0.25
        t = 0.0
        while t <= 5:
            stamp(front - t, c - m(1.6), GRID)
            stamp(front - t, c + m(1.6), GRID)
            t += 0.5
    gs = start_s + 6
    gi = S(gs)
    gy = T(gi)
    gx, gz = L.pts[gi]
    lx, lz = L.left(gi)
    lo_d = -HR[gi] - m(PIT_WALL) * 0.5         # right leg on the pit wall
    hi_d = HL[gi] + m(VERGE) - 0.5              # left leg on the verge by the outer wall
    dmid = (lo_d + hi_d) / 2
    dd = lo_d
    while dd <= hi_d:
        x, z = math.floor(gx + lx * dd), math.floor(gz + lz * dd)
        leg = dd - lo_d < 0.5 or hi_d - dd < 0.5
        if leg:
            for k in range(1, 10 + LIFT):
                put(x, gy + k, z, "light_gray_concrete")
        put(x, gy + 8 + LIFT, z, "black_concrete")
        put(x, gy + 9 + LIFT, z, "black_concrete")
        if abs(dd - dmid) <= 4.5:
            for k in (5, 6, 7):
                put(x, gy + k + LIFT, z, "black_concrete")
        dd += 0.5
    for c in (-4, -2, 0, 2, 4):
        x, z = math.floor(gx + lx * (dmid + c)), math.floor(gz + lz * (dmid + c))
        put(x, gy + 7 + LIFT, z, "red_concrete")
        put(x, gy + 6 + LIFT, z, "red_concrete")
        put(x, gy + 5 + LIFT, z, "lime_concrete")

    # marshal light panels on the fence: every corner and at most 300 m apart, on the outside
    marks = sorted(((a + b) / 2, turn) for a, b, turn in CORN)
    filled = []
    for k, (s, turn) in enumerate(marks):
        filled.append((s, turn))
        nxt = marks[(k + 1) % len(marks)][0] + (L.length if k + 1 == len(marks) else 0)
        extra = int((nxt - s) // 300)
        for e in range(1, extra + 1):
            filled.append(((s + (nxt - s) * e / (extra + 1)) % L.length, "R"))
    posts = []
    for s, turn in filled:
        i = S(s)
        side = -1 if turn == "L" else 1
        x, z = L.pts[i]
        lx, lz = L.left(i)
        dd = 0.0
        while dd < m(REACH):
            col = (math.floor(x + lx * dd * side), math.floor(z + lz * dd * side))
            if col in barrier and col not in seam:
                y = surf[col][0]
                put(col[0], y + 6, col[1], "black_concrete")
                put(col[0], y + 5, col[1], "verdant_froglight")
                put(col[0], y + 4, col[1], "orange_concrete")
                posts.append((round(s), col[0], y, col[1]))
                break
            if col not in flat:
                break
            dd += 0.5

    # the footbridge: a steel deck across the straight, piers outside the walls
    i = S(FOOTBRIDGE_S)
    cx, cz = L.pts[i]
    lx, lz = L.left(i)
    hx, hz = L.heading[i]
    span = []
    o = -HR[i] - m(VERGE) - m(3)
    while o <= HL[i] + m(VERGE) + m(3):
        span.append(o)
        o += 0.5
    bridge_cols = {}
    for o in span:
        for w in (-2.0, -1.5, -1.0, -0.5, 0.0, 0.5, 1.0, 1.5, 2.0):
            c = (math.floor(cx + lx * o + hx * w), math.floor(cz + lz * o + hz * w))
            bridge_cols[c] = max(bridge_cols.get(c, 0), 1 if abs(w) > 1.5 else 0)
    road = fb_road = max(surf[c][0] for c in bridge_cols if c in surf)
    deck = road + FOOTBRIDGE_AIR + 2            # the steel under the deck sits over the air
    for c, edge in bridge_cols.items():
        put(c[0], deck, c[1], "light_gray_concrete" if edge else "polished_andesite")
        put(c[0], deck - 1, c[1], "iron_block" if edge else "light_gray_concrete")
        if edge:
            put(c[0], deck + 1, c[1], "iron_bars")
            put(c[0], deck + 2, c[1], "iron_bars")
    for o in (span[0] - 1, span[-1] + 1):
        for w in (-1.5, 1.5):
            c = (math.floor(cx + lx * o + hx * w), math.floor(cz + lz * o + hz * w))
            if c in surf and surf[c][1] in RACE + (PITLANE,):
                continue
            yb = surf[c][0] if c in surf else model_top(c)
            for yy in range(yb + 1, deck - 1):
                put(c[0], yy, c[1], "iron_block" if (yy - yb) % 4 else "light_gray_concrete")
        # stairs down each end, along the track, outside the wall
        for st in range(1, deck - road):
            for w in (-0.5, 0.5):
                for side in (1,):
                    c = (math.floor(cx + lx * (o + (1 if o > 0 else -1) * (1 + 0.0)) + hx * (2.5 + st)),
                         math.floor(cz + lz * (o + (1 if o > 0 else -1) * (1 + 0.0)) + hz * (2.5 + st)))
                    if c in flat:
                        continue
                    put(c[0], deck - st, c[1], "polished_andesite")

    # the underpasses: a concrete box under the lap, ramps down to it from each side
    cut = {}          # (x, y, z) -> block, laid over everything else
    tunnels = []
    for wid, width in TUNNELS.items():
        q = [xz(*p) for p in BY_ID[wid]["points"]]
        (ax, az), (bx, bz) = q[0], q[-1]
        ln = math.hypot(bx - ax, bz - az)
        ux, uz = (bx - ax) / ln, (bz - az) / ln
        nx, nz = -uz, ux
        half = m(width) / 2
        acr = []
        o = -half - 1
        while o <= half + 1:
            acr.append(o)
            o += 0.5

        def cols_at(t):
            return {(math.floor(ax + ux * t + nx * o), math.floor(az + uz * t + nz * o)): abs(o) > half
                    for o in acr}
        # the covered part runs until the corridor's flat ground ends on each side
        t0, t1 = 0.0, ln
        while any(c in flat for c in cols_at(t0 - 0.5)):
            t0 -= 0.5
        while any(c in flat for c in cols_at(t1 + 0.5)):
            t1 += 0.5
        t0 -= 1
        t1 += 1
        road = max(surf[c][0] for t in (t0, (t0 + t1) / 2, t1) for c in cols_at(t) if c in surf)
        floor = road - 2 - TUNNEL_AIR          # surface, one block of roof, then the air
        drop_lo = min(model_top(c) for c in cols_at(t0 - 1)) - floor
        ramp = m(RAMP_GRADE) * max(1, road - floor)
        t = t0 - ramp
        while t <= t1 + ramp:
            if t < t0:
                fl = floor + (t0 - t) / m(RAMP_GRADE)
            elif t > t1:
                fl = floor + (t - t1) / m(RAMP_GRADE)
            else:
                fl = floor
            fl = math.floor(fl)
            covered = t0 <= t <= t1
            for c, wall in cols_at(t).items():
                gtop = max(road, model_top(c))
                if covered:
                    top = road - 2
                    for yy in range(fl, top + 1):
                        if wall:
                            cut[(c[0], yy, c[1])] = "light_gray_concrete"
                        else:
                            cut[(c[0], yy, c[1])] = "smooth_stone" if yy == fl else "air"
                    cut[(c[0], fl - 1, c[1])] = "stone"
                else:
                    if fl >= gtop:
                        continue
                    for yy in range(fl, gtop + 3):
                        if wall:
                            cut[(c[0], yy, c[1])] = "light_gray_concrete" if yy <= gtop else (
                                "iron_bars" if yy == gtop + 1 else "air")
                        else:
                            cut[(c[0], yy, c[1])] = "smooth_stone" if yy == fl else "air"
                    cut[(c[0], fl - 1, c[1])] = "stone"
            t += 0.5
        # lights in the tunnel walls every 6 m
        t = t0 + 2
        while t < t1 - 1:
            for o in (-half - 0.75, half + 0.75):
                c = (math.floor(ax + ux * t + nx * o), math.floor(az + uz * t + nz * o))
                cut[(c[0], floor + 3, c[1])] = "ochre_froglight"
            t += 6
        tunnels.append((wid, round(t0, 1), round(t1, 1), road, floor, round(ramp)))

    plan = Plan()
    plan.surf = surf
    plan.above = above
    plan.cut = cut
    plan.flat = flat
    plan.buildings = buildings
    plan.water = water
    plan.barrier = barrier
    plan.seam = seam
    plan.pit_cols = pit_cols
    plan.slope_src = {c: surf[c][0] for c in flat
                      if any(nb not in flat for nb in ((c[0] + 1, c[1]), (c[0] - 1, c[1]), (c[0], c[1] + 1), (c[0], c[1] - 1)))}
    plan.lap_len = L.length
    plan.posts = posts
    plan.corners = corner_info
    plan.over_buildings = over_buildings
    plan.lap_pts = [(L.s[i], L.pts[i], L.h[i]) for i in range(0, n, 20)]
    plan.pit_pts = [(P.s[j], P.pts[j], P.h[j]) for j in range(0, len(P.pts), 20)]
    plan.gantry = (round(gx), gy, round(gz))
    plan.footbridge = (deck, fb_road)
    plan.tunnels = tunnels
    plan.start_s = start_s
    if verbose:
        ng = sum(1 for v in surf.values() if v[1] == GRAVEL)
        print(f"lap {L.length:.1f} m, {len(surf)} surface columns ({ng} gravel), {len(above)} structure blocks, "
              f"{len(cut)} tunnel cells, {len(barrier)} wall columns ({len(seam)} seam, {len(tyre)} tyre), "
              f"{len(pitwall)} pit wall, {len(pit_cols)} pit lane, {len(posts)} light panels, "
              f"race surface over building footprints {over_buildings}")
        print("corners", [(round(a), round(b), t, round(r)) for a, b, t, r in corner_info])
        print("gantry", plan.gantry, "footbridge deck/road", plan.footbridge, "tunnels", tunnels)
        print("heights", [(s, T(S(s))) for s in range(0, int(L.length), 250)])
    return plan


def load(rebuild=False):
    if CACHE.exists() and not rebuild:
        return pickle.loads(CACHE.read_bytes())
    p = build_plan()
    CACHE.write_bytes(pickle.dumps(p))
    return p


if __name__ == "__main__":
    import plan as _plan
    _plan.load(rebuild=True)
