"""The plan of Baku's track corridor, column by column, for the whole lap (rage-baku).

A street circuit: the race surface is the street itself, held level across, lined on both sides
by concrete walls with debris fencing on top, kerbs at the corners, asphalt escape roads where
a corner has room, a double wall where the lap runs back along the other carriageway of
Neftchilar Avenue, the narrow castle section past the Old City walls, the pit lane along
Azadliq Square with its pit wall, the grid, the start gantry, the finish line before it, marshal
light panels and the footbridge over the straight.

Everything is worked in metres and turned into blocks through the frame (`m()`), so the plan
holds at any F["scale"]. Run from app/ with PYTHONPATH=.:builds/baku/track:
    python3 builds/baku/track/plan.py         # rebuild plan.pickle and print a summary
"""
import math
import pickle
from pathlib import Path

from bridge import geo
from line import BY_ID, FRAME, LAP, OSM, SCALE, Line, chain, ground_m, lap_xz, m, nearest_s, smooth, xz, y_of

import json
F = json.load(open(Path(__file__).resolve().parents[1] / "frame.json"))

HERE = Path(__file__).resolve().parent
CACHE = HERE / "plan.pickle"

KERB = 1.0          # m, kerb outside the white line at corners
VERGE = 1.0         # m, between the line or kerb and the wall
REACH = 34          # m looked at either side of the centre line
PIT_HALF = 5.0      # m, pit lane 10 m (fast lane and working lane)
PIT_WALL = 1.0      # m
LIFT = 3            # the gantry raised for riders: 7 blocks of air under the light panel
SEAM_GAP = 120      # m of lap apart: two parts of the lap side by side, a wall between
CORNER_K = 1 / 45   # 1/m: tighter than this is a corner (kerbs, marshal panel, escape road)
ESCAPE = 10.0       # m of asphalt escape road beyond the outside of a corner, where there is room
FOOTBRIDGE = 715443013
FOOTBRIDGE_AIR = 6  # blocks of air over the straight under the footbridge (rule: 4 at least)

# Race surface width (kerb to kerb, metres) by street, from the aerial photographs
WIDTH = {"Neftçilər prospekti": 14, "Puşkin küçəsi": 12, "Xaqani küçəsi": 10, "Bülbül prospekti": 12,
         "Zərifə Əliyeva küçəsi": 12, "İstiqlaliyyət küçəsi": 12, "Niyazi küçəsi": 11,
         "Əziz Əliyev küçəsi": 8.5, None: 12}
INLAND = (3917, 4275)       # lap m: Neftchilar's inland carriageway, back west beside the straight
INLAND_W = 10.5
CASTLE = (4440, 4700)       # lap m: the castle section by the Old City walls, 7.6 m (published)
CASTLE_W = 7.6
STRAIGHT = (-60, 2125)      # lap m: turn 16 to turn 1, held to a gentle even grade

ASPHALT, LINE, RACING, DITHER, KERB_R, KERB_W, RUNOFF_A, PITLANE, CHECK_B, CHECK_W, GRID = range(11)
SURF = {ASPHALT: "gray_concrete", LINE: "white_concrete", RACING: "black_concrete",
        KERB_R: "red_concrete", KERB_W: "white_concrete", RUNOFF_A: "gray_concrete",
        PITLANE: "gray_concrete", CHECK_B: "black_concrete", CHECK_W: "white_concrete",
        GRID: "white_concrete", "apron": "smooth_stone"}
RACE = (ASPHALT, LINE, RACING, DITHER, KERB_R, KERB_W, CHECK_B, CHECK_W, GRID)


def model_top(col):
    """The terrain's own top block at a column (what the ground builder starts from)."""
    return FRAME.y(ground_m(col[0] + 0.5, col[1] + 0.5))


def polygon_cells(test, max_m=600):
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


def lap_heights(L):
    """Track heights: the terrain smoothed over 25 m; the straight held to an even grade (a 200 m
    window); both carriageways of Neftchilar at one height where they run side by side."""
    n = len(L.pts)
    per = lambda metres: max(1, int(m(metres) / (0.5 / SCALE)))
    h = smooth(L.raw, per(25), True)
    long = smooth(L.raw, per(200), True)
    a, b = STRAIGHT
    ease = 60
    for i in range(n):
        s = L.s[i]
        s2 = s - L.length if s > L.length / 2 + 1000 else s
        if a - ease <= s2 <= b + ease:
            w = 1.0 if a <= s2 <= b else (1 - (a - s2) / ease if s2 < a else 1 - (s2 - b) / ease)
            h[i] = h[i] * (1 - w) + long[i] * w
    # the inland carriageway takes the straight's height beside it
    pair = {}
    for i in range(0, n, 4):
        if INLAND[0] - 40 <= L.s[i] <= INLAND[1] + 40:
            x, z = L.pts[i]
            j = min((k for k in range(0, n, 4) if L.s[k] < 1300),
                    key=lambda k: (L.pts[k][0] - x) ** 2 + (L.pts[k][1] - z) ** 2)
            pair[i] = j
    for i, j in pair.items():
        s = L.s[i]
        w = 1.0 if INLAND[0] <= s <= INLAND[1] else max(0.0, 1 - min(abs(s - INLAND[0]), abs(s - INLAND[1])) / 40)
        for k in range(i, min(n, i + 4)):
            h[k] = h[k] * (1 - w) + h[j] * w
    return smooth(h, per(6), True)


def half_widths(L, P):
    """(left, right) extent of the race surface (blocks) at each lap sample."""
    segs = []
    for w in LAP:
        name = BY_ID[w]["tags"].get("name")
        width = WIDTH.get(name, WIDTH[None])
        p = chain([w])
        for a, b in zip(p, p[1:]):
            segs.append((a, b, width))

    def dist(p, a, b):
        dx, dz = b[0] - a[0], b[1] - a[1]
        L2 = dx * dx + dz * dz or 1e-9
        t = max(0, min(1, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dz) / L2))
        return math.hypot(p[0] - a[0] - t * dx, p[1] - a[1] - t * dz)
    width = []
    last = WIDTH[None]
    for i, p in enumerate(L.pts):
        if i % 10 == 0:
            last = min(segs, key=lambda sg: dist(p, sg[0], sg[1]))[2]
        s = L.s[i]
        w = last
        if INLAND[0] <= s <= INLAND[1]:
            w = INLAND_W
        if CASTLE[0] <= s <= CASTLE[1]:
            w = CASTLE_W
        width.append(m(w))
    width = smooth(width, int(m(8) / (0.5 / SCALE)), True)
    left = [v / 2 for v in width]
    right = [v / 2 for v in width]
    # beside the pit lane (on the left), the track's left edge stops at the pit wall and the race
    # surface takes its full width towards the sea, as the photographs show
    for i, (x, z) in enumerate(L.pts):
        if not 1440 <= L.s[i] <= 2075:
            continue
        j = min(range(0, len(P.pts), 4), key=lambda k: (P.pts[k][0] - x) ** 2 + (P.pts[k][1] - z) ** 2)
        lx, lz = L.left(i)
        d = (P.pts[j][0] - x) * lx + (P.pts[j][1] - z) * lz
        if d <= 0:
            continue
        edge = d - m(PIT_HALF) - m(PIT_WALL)
        if edge < left[i]:
            shift = left[i] - edge
            left[i] = edge
            right[i] = right[i] + shift
    return left, right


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


class Plan:
    pass


def build_plan(verbose=True):
    L = Line(lap_xz(), closed=True)
    L.h = lap_heights(L)
    n = len(L.pts)
    T = lambda i: round(L.h[i])
    S = lambda s: L.at_s(s % L.length)
    P = Line(chain([1513267145]), closed=False)
    # the pit lane at the height of the straight beside it
    ph = []
    for x, z in P.pts:
        s, _ = nearest_s(L, x, z, every=4)
        ph.append(L.h[S(s)])
    P.h = smooth(ph, 10, False)
    HL, HR = half_widths(L, P)
    CORN = corners(L)
    start_s = nearest_s(L, F["start_line"][0], F["start_line"][2])[0]
    finish_s = nearest_s(L, F["finish_line"][0], F["finish_line"][2])[0]

    lapmap = nearest_map(L, m(REACH))
    pitmap = nearest_map(P, m(PIT_HALF + 3))
    buildings = polygon_cells(lambda t: "building" in t or "building:part" in t)
    water = polygon_cells(lambda t: t.get("natural") == "water" or t.get("leisure") == "swimming_pool"
                          or t.get("water") is not None)

    kr = smooth(L.k, 25, True)
    rl = [max(-m(3), min(m(3), 260 * v)) for v in kr]     # the racing line towards the inside

    def corner_at(s):
        for a, b, turn in CORN:
            if a - 8 <= s <= b + 25:
                return a, b, turn
        return None

    surf = {}
    flat = set()
    owner = {}          # col -> lap s of the part it belongs to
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
        run = 0.0
        if c:
            a, b, turn = c
            inside = 1 if turn == "L" else -1
            if side == inside and a <= s <= b:
                kerb = True
            if side == -inside and (a + b) / 2 <= s <= b + 15:
                kerb = True
            if side == -inside and a <= s <= b + 15 and not (CASTLE[0] <= s <= CASTLE[1]):
                run = m(ESCAPE)
        kw = m(KERB) if kerb else 0
        if ad < hw + kw:
            surf[col] = (y, KERB_R if int(s / 1.5) % 2 else KERB_W)
            flat.add(col)
            owner[col] = s
            continue
        if ad < hw + kw + m(VERGE) + run:
            if ad >= hw + kw + m(VERGE):
                escape_cols.add(col)
            surf[col] = (y, RUNOFF_A)
            flat.add(col)
            owner[col] = s

    # notches left by the sampling on the outside of tight corners: a closing of radius 2 (filled
    # as run-off at the height of the nearest flat column)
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
            surf[c] = (surf[src][0], RUNOFF_A)
            owner[c] = owner[src]
            if any(n in escape_cols for n in ((c[0] + 1, c[1]), (c[0] - 1, c[1]), (c[0], c[1] + 1), (c[0], c[1] - 1))) \
                    or src in escape_cols:
                escape_cols.add(c)
    flat |= {c for c in surf}

    # the pit lane, its wall on the track side, the garage apron on the other
    pitwall = set()
    pit_cols = set()
    for col, (j, d) in pitmap.items():
        if col in buildings:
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
        near_track = sep < HL[i] + pw + m(PIT_WALL) + m(4)
        if near_track and pw <= sd < pw + m(PIT_WALL):
            surf[col] = (y, RUNOFF_A)
            pitwall.add(col)
        elif -pw <= sd < pw:
            dash = int(P.s[j] / 3) % 2 == 0
            kind = LINE if (pw - m(4.0) <= sd < pw - m(3.5) and dash) else PITLANE
            surf[col] = (y, kind)
            pit_cols.add(col)
        elif -pw - m(1.5) <= sd < -pw and col not in surf:
            surf[col] = (y, "apron")
            pit_cols.add(col)
        else:
            continue
        flat.add(col)
        owner.setdefault(col, 1450 + P.s[j] * 0.85)
    # pit entry and exit lines across the lane
    for j in (int(m(25) / (0.5 / SCALE)), len(P.pts) - 1 - int(m(25) / (0.5 / SCALE))):
        x, z = P.pts[j]
        lx, lz = P.left(j)
        dd = -m(PIT_HALF)
        while dd < m(PIT_HALF):
            col = (math.floor(x + lx * dd), math.floor(z + lz * dd))
            if col in pit_cols and surf[col][1] in (PITLANE, LINE):
                surf[col] = (surf[col][0], LINE)
            dd += 0.5

    # two parts of the lap side by side: the columns where they meet become a wall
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

    # walls: concrete, two blocks, with debris fencing to five; on the outermost flat column
    barrier = set(seam)
    for col in flat:
        if col in pitwall or col in pit_cols:
            continue
        if surf[col][1] != RUNOFF_A:
            continue
        x, z = col
        if any(nb not in flat for nb in ((x + 1, z), (x - 1, z), (x, z + 1), (x, z - 1))):
            barrier.add(col)
    # a tyre wall in front of the concrete only where an escape road ends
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
    # a gap in the wall where the pit lane leaves and rejoins the lap
    for j in list(range(0, int(m(30) / (0.5 / SCALE)))) + list(range(len(P.pts) - int(m(30) / (0.5 / SCALE)), len(P.pts))):
        x, z = P.pts[j]
        lx, lz = P.left(j)
        dd = -m(PIT_HALF) - 1
        while dd <= m(PIT_HALF) + 1:
            col = (math.floor(x + lx * dd), math.floor(z + lz * dd))
            if col in barrier and col not in pitwall:
                y = surf[col][0]
                for k in range(1, 6):
                    above.pop((col[0], y + k, col[1]), None)
                barrier.discard(col)
            dd += 0.5

    # start line, finish line (chequered, before the start: Baku), grid, gantry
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
        across(finish_s + k, lambda col, dd: surf.__setitem__(
            col, (surf[col][0], CHECK_B if (col[0] + col[1]) % 2 else CHECK_W)))

    def stamp(s, d, kind):
        i = S(s)
        x, z = L.pts[i]
        lx, lz = L.left(i)
        col = (math.floor(x + lx * d), math.floor(z + lz * d))
        if col in surf and surf[col][1] in RACE:
            surf[col] = (surf[col][0], kind)
    gi = S(start_s)
    mid = (HL[gi] - HR[gi]) / 2         # the middle of the race surface (shifted off the map line)
    for p in range(1, 23):               # 22 cars, two staggered columns 8 m apart (f1-rules)
        front = start_s - 3 - 8 * (p - 1)
        c = mid + m(3.5) * (-1 if p % 2 else 1)     # pole on the right, the racing line into turn 1
        dd = c - m(1.5)
        while dd <= c + m(1.5):
            stamp(front, dd, GRID)
            dd += 0.25
        t = 0.0
        while t <= 5:
            stamp(front - t, c - m(1.6), GRID)
            stamp(front - t, c + m(1.6), GRID)
            t += 0.5
    gs = start_s + 12
    gi = S(gs)
    gy = T(gi)
    gx, gz = L.pts[gi]
    lx, lz = L.left(gi)
    lo_d, hi_d = -HR[gi] - m(VERGE) - 0.5, HL[gi] + 0.5
    if HL[gi] < m(7):          # beside the pit wall the left leg stands on the wall
        hi_d = HL[gi] + m(PIT_WALL) * 0.5
    dmid = (lo_d + hi_d) / 2
    dd = lo_d
    gantry_cols = set()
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
        gantry_cols.add((x, z))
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
            filled.append(((s + (nxt - s) * e / (extra + 1)) % L.length, "L"))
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

    # the footbridge over the straight by the pit entry: a metal deck with 6 blocks of air under it
    f = BY_ID[FOOTBRIDGE]
    q = [xz(*p) for p in f["points"]]
    (ax, az), (bx, bz) = q[0], q[-1]
    ln = math.hypot(bx - ax, bz - az)
    ux, uz = (bx - ax) / ln, (bz - az) / ln
    nx, nz = -uz, ux
    under = [c for c in flat if abs((c[0] + 0.5 - ax) * nx + (c[1] + 0.5 - az) * nz) <= 2.5
             and -1 <= (c[0] + 0.5 - ax) * ux + (c[1] + 0.5 - az) * uz <= ln + 1]
    t = -1.0
    bridge_cols = {}
    while t <= ln + 1:
        o = -2.0
        while o <= 2.0:
            c = (math.floor(ax + ux * t + nx * o), math.floor(az + uz * t + nz * o))
            bridge_cols[c] = max(bridge_cols.get(c, 0), 1 if abs(o) > 1.5 else 0)
            o += 0.5
        t += 0.5
    # the deck clears the highest ground anywhere under it, the street past the far end too
    # (rage-baku, finishing pass: that street stood one block above the track, 4 of air)
    road = max([surf[c][0] for c in under] + [surf[c][0] if c in surf else model_top(c) for c in bridge_cols])
    deck = road + FOOTBRIDGE_AIR + 1
    for c, edge in bridge_cols.items():
        put(c[0], deck, c[1], "light_gray_concrete" if edge else "polished_andesite")
        put(c[0], deck - 1, c[1], "iron_block" if edge else "light_gray_concrete")
        if edge:
            put(c[0], deck + 1, c[1], "iron_bars")
            put(c[0], deck + 2, c[1], "iron_bars")
    for tt in (-1.0, ln + 1):          # a steel pier at each end, off the race surface
        for o in (-1.5, 1.5):
            c = (math.floor(ax + ux * tt + nx * o), math.floor(az + uz * tt + nz * o))
            if c in surf and surf[c][1] in RACE + (PITLANE, LINE):
                continue
            yb = surf[c][0] if c in surf else model_top(c)
            for yy in range(yb + 1, deck - 1):
                put(c[0], yy, c[1], "iron_block" if (yy - yb) % 4 else "light_gray_concrete")

    for c, v in surf.items():
        if v[1] == DITHER:
            pass

    plan = Plan()
    plan.surf = surf
    plan.above = above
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
    plan.corners = CORN
    plan.over_buildings = over_buildings
    plan.lap_pts = [(L.s[i], L.pts[i], L.h[i]) for i in range(0, n, 20)]
    plan.pit_pts = [(P.s[j], P.pts[j], P.h[j]) for j in range(0, len(P.pts), 20)]
    plan.gantry = (round(gx), gy, round(gz))
    plan.footbridge = (deck, road, len(under))
    plan.start_s, plan.finish_s = start_s, finish_s
    at = lambda v: T(S(v))
    plan.track_y = {"main straight": at(0), "start line": at(start_s), "turn 1": at(2110),
                    "castle": at(4560), "top (turns 13-14)": at(5300), "turn 15": at(5500)}
    if verbose:
        print(f"lap {L.length:.1f} m, {len(surf)} surface columns, {len(above)} structure blocks, "
              f"{len(barrier)} wall columns ({len(seam)} between carriageways, {len(tyre)} tyre), "
              f"{len(pitwall)} pit wall, {len(pit_cols)} pit lane, {len(posts)} light panels, "
              f"race surface over building footprints {over_buildings}")
        print("corners", [(round(a), round(b), t) for a, b, t in CORN])
        print("heights", plan.track_y, "start", round(start_s), "finish", round(finish_s),
              "gantry", plan.gantry, "footbridge deck/road/cols", plan.footbridge)
        print("castle width", round(HL[S(4560)] + HR[S(4560)], 1), "straight at pits L/R",
              round(HL[S(1800)], 1), round(HR[S(1800)], 1))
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
