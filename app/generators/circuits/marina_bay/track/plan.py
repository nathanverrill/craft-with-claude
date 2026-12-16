"""The plan of the Marina Bay Street Circuit's track corridor, column by column (rage-marina_bay).

A night street circuit: the race surface is the city street, lined almost everywhere by concrete
walls with debris fencing on top; red and white kerbs at the corners and short asphalt escape
roads on the outside of the tight ones; the pit lane beside the pit straight with its pit wall,
the grid and the start gantry; marshal light panels on the fence; the Anderson Bridge (steel
arches, stone portals) and the Esplanade Bridge carrying the lap over the river mouth; and the
floodlight towers, dark poles with white lamp heads, along both sides of the whole lap.

Everything is in metres through the frame (`m()`), so the plan holds at any F["scale"].
Run from app/ with PYTHONPATH=.:builds/marina_bay/track.
"""
import json
import math
import pickle
from pathlib import Path

from line import BY_ID, FRAME, LAP, OSM, SCALE, Line, chain, ground_m, lap_xz, m, nearest_s, smooth, xz
from bridge import geo, reroute

HERE = Path(__file__).resolve().parent
CACHE = HERE / "plan.pickle"
LIGHTING_JSON = HERE / "lighting.json"     # the floodlight settings (from LIGHTING.md once it exists)

KERB = 1.0          # m, kerb outside the white line at corners
VERGE = 1.0         # m, gutter between the line or kerb and the wall
REACH = 30          # m looked at either side of the centre line
PIT_HALF = 6.0      # m: the pit lane is 12 m (fast lane and working lane)
LIFT = 3            # gantry raised: 7 blocks of air under the light panel
CLEAR_ALL = 4       # blocks above the surface cleared of anything
CLEAR_SOFT = 8      # and of plants and loose ground up to this

# lap distances (m, from the start of the pit straight by the Flyer)
START_LINE = 440            # opposite the middle of the F1 Pit Building (OSM 49890775), guessed
GANTRY = START_LINE + 6
GRID_FRONT = 3
POLE_SIDE = +1              # pole on the left (west, the pit side)
COL_OFFSET = 3.5
ANDERSON = (3309, 3380)     # OSM 29377119, Fullerton Road over Anderson Bridge
ESPLANADE = (3545, 3673)    # OSM 763010995, Esplanade Drive over the Esplanade Bridge
RAISED = (3290, 3692)       # held at DECK_Y: both bridges and Fullerton Road between them
DECK_Y = 70                 # deck top: 7 m over the river (y 62), 4 of air over a promenade at y 64
EASE = 70                   # m to ease from the ground to the deck height

# width of the race surface (m, wall line to wall line less the verges), by OSM lanes
def lane_width(tags):
    if tags.get("highway") == "raceway":
        return 15.0
    if tags.get("highway") in ("footway", "service"):
        return 11.0                      # Fullerton Road and Anderson Bridge, closed for the race
    lanes = tags.get("lanes")
    try:
        n = int(lanes)
    except (TypeError, ValueError):
        return 12.0
    return max(11.0, min(15.0, n * 3.0))


ASPHALT, LINE, RACING, DITHER, KERB_R, KERB_W, RUNOFF_A, PIT, VERGE_K = range(9)
RACE = (ASPHALT, LINE, RACING, DITHER, KERB_R, KERB_W)
SURF = {ASPHALT: "gray_concrete", LINE: "white_concrete", RACING: "black_concrete",
        KERB_R: "red_concrete", KERB_W: "white_concrete", RUNOFF_A: "gray_concrete",
        PIT: "gray_concrete", VERGE_K: "light_gray_concrete"}

DEFAULT_LIGHTING = {
    # from LIGHTING.md (mead), part for rage
    "pole_spacing_m": 30, "pole_offset_m": 15, "pole_height_m": 20, "clear_of_bridges_m": 12,
    "pole": "polished_deepslate_wall", "plinth": "polished_andesite",
    "head": "sea_lantern", "head_roof": "smooth_stone_slab[type=bottom]", "beam": "end_rod[facing=down]",
    "wall_every_m": 3, "lane_line_m": 3.0, "wall_every_pit_straight_m": 3, "wall_lamp": "sea_lantern", "line_lamp": "sea_lantern", "line_every_m": 3,
    "kerb_every_m": 8, "kerb_lamp": "pearlescent_froglight",
    "pit_wall_every_m": 4, "pit_wall_lamp": "pearlescent_froglight",
    "pit_straight_from_m": 100, "pit_straight_to_m": 760,
}


def lighting():
    L = dict(DEFAULT_LIGHTING)
    if LIGHTING_JSON.exists():
        L.update(json.loads(LIGHTING_JSON.read_text()))
    return L


def nearest_map(line, reach):
    """{col: (i, d)}: nearest sample i and signed offset d in blocks (+ left of travel)."""
    best = {}
    n = len(line.pts)
    for i in range(n):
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
        bi, bd = i0, 1e9
        for di in range(-40, 41):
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
    return {c: refine(c, i) for c, (i, _) in best.items()}


def polygon_cells(test):
    cells = set()
    for f in OSM:
        if not test(f["tags"]):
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


class Plan:
    pass


def lap_heights(L, raw):
    """The modelled ground, smoothed, held at the deck height over both bridges."""
    h = smooth(raw, int(m(20) / (0.5 / SCALE)), True)
    out = []
    for i, v in enumerate(h):
        s = L.s[i]
        a, b = RAISED
        if a <= s <= b:
            w = 1.0
        elif a - EASE < s < a:
            w = (s - (a - EASE)) / EASE
        elif b < s < b + EASE:
            w = ((b + EASE) - s) / EASE
        else:
            w = 0.0
        w = w * w * (3 - 2 * w)
        out.append(v * (1 - w) + DECK_Y * w)
    return out


def way_half_widths(L):
    segs = []
    for w in LAP:
        width = lane_width(BY_ID[w]["tags"])
        p = chain([w])
        for a, b in zip(p, p[1:]):
            segs.append((a, b, width))

    def dist(p, a, b):
        dx, dz = b[0] - a[0], b[1] - a[1]
        L2 = dx * dx + dz * dz or 1e-9
        t = max(0, min(1, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dz) / L2))
        return math.hypot(p[0] - a[0] - t * dx, p[1] - a[1] - t * dz)
    out, last = [], 12.0
    for i, p in enumerate(L.pts):
        if i % 10 == 0:
            last = min(segs, key=lambda sg: dist(p, sg[0], sg[1]))[2]
        out.append(m(last) / 2)
    return smooth(out, int(m(15) / (0.5 / SCALE)), True)


def corners(L):
    """(s_from, s_to, turn 'L'/'R', sharpness) from the curvature: every stretch tighter than
    a 120 m radius that turns at least 25 degrees."""
    k = smooth(L.k, int(m(6) / (0.5 / SCALE)), True)
    n = len(k)
    lim = 1 / m(120)
    out = []
    i = 0
    # start where the curvature is low, so a corner is not split by the lap's seam
    while i < n:
        if abs(k[i]) > lim:
            j = i
            sgn = 1 if k[i] > 0 else -1
            ang = 0.0
            while j < n and abs(k[j]) > lim * 0.6 and (k[j] > 0) == (sgn > 0):
                ang += abs(k[j]) * 0.5 / SCALE
                j += 1
            if math.degrees(ang) >= 25:
                out.append((L.s[i], L.s[min(j, n - 1)], "L" if sgn > 0 else "R", math.degrees(ang)))
            i = j + 1
        else:
            i += 1
    return out


def build_plan(verbose=True):
    L0 = Line(reroute.splice(lap_xz(), "marina_bay"), closed=True)   # stretches corrected from F1 positions
    half = int(m(5) / (0.5 / SCALE))                  # the chained streets' kinks smoothed out
    pts = list(zip(smooth([p[0] for p in L0.pts], half, True), smooth([p[1] for p in L0.pts], half, True)))[::2]
    Lflat = Line(pts, closed=True)
    global ANDERSON, ESPLANADE, RAISED, START_LINE, GANTRY
    def way_s(w):
        v = sorted(nearest_s(Lflat, *xz(*p), 2)[0] for p in BY_ID[w]["points"])
        return (round(v[0]), round(v[-1]))
    ANDERSON, ESPLANADE = way_s(29377119), way_s(763010995)
    RAISED = (ANDERSON[0] - 20, ESPLANADE[1] + 20)
    START_LINE = round(nearest_s(Lflat, 41749, 21268, 2)[0])     # opposite the pit building's middle
    GANTRY = START_LINE + 6
    L = Line(pts, closed=True, h_override=lap_heights)
    HW = way_half_widths(L)
    n = len(L.pts)
    T = lambda i: round(L.h[i])
    S = lambda s: L.at_s(s % L.length)
    CORNERS = corners(L)

    P = Line(chain([100484287]), closed=False, h_override=lambda P_, raw: [0.0] * len(P_.pts))
    # the pit lane takes its height from the lap beside it
    P.h = [L.h[L.at_s(nearest_s(L, x, z, 4)[0])] for x, z in P.pts]

    lapmap = nearest_map(L, m(REACH))
    pitmap = nearest_map(P, m(PIT_HALF + 3))
    buildings = polygon_cells(lambda t: ("building" in t or "building:part" in t)
                              and t.get("tunnel") != "building_passage" and t.get("layer", "0") in ("0", "1", "-1")
                              and "bridge" not in t.get("building", ""))
    # the map's water relations (Marina Reservoir) cover land too, so water is read from the world
    # in each tile instead (synn0's sea and river at y 62)
    water = set()
    if verbose:
        print(f"lap {L.length:.1f} m, {len(lapmap)} lap columns, {len(pitmap)} pit columns, {len(CORNERS)} corners")

    kr = smooth(L.k, 25, True)
    rl = [max(-m(3.5), min(m(3.5), 300 * v)) for v in kr]     # racing line towards the inside

    def corner_at(s):
        for c in CORNERS:
            if c[0] - 5 <= s <= c[1] + 20:
                return c
        return None

    surf, flat, info = {}, set(), {}
    barrier_kind = {}
    for col, (i, d) in lapmap.items():
        ad, s, y, hw = abs(d), L.s[i], T(i), HW[i]
        side = 1 if d > 0 else -1
        info[col] = (s, d)
        if ad < hw:
            if ad >= hw - m(0.5):
                kind = LINE
            else:
                off = abs(d - rl[i])
                kind = RACING if off < m(0.8) else (DITHER if off < m(1.4) else ASPHALT)
            surf[col] = (y, kind)
            flat.add(col)
            continue
        c = corner_at(s)
        kerb, run = False, 0.0
        if c:
            a, b, turn, ang = c
            inside = 1 if turn == "L" else -1
            if side == inside and a <= s <= b:
                kerb = True
            if side == -inside and (a + b) / 2 <= s <= b + 15:
                kerb = True
            if side == -inside and ang >= 60 and a - 15 <= s <= b + 10:
                run = m(6)                       # an escape road on the outside of the tight ones
        kw = m(KERB) if kerb else 0
        if ad < hw + kw:
            surf[col] = (y, KERB_R if int(s / 1.5) % 2 else KERB_W)
            flat.add(col)
            continue
        if ad < hw + kw + m(VERGE) + run:
            if col in water and not (RAISED[0] <= s <= RAISED[1]):
                continue
            if col in buildings and ad >= hw + kw + m(VERGE):
                continue                         # no escape road into a building
            surf[col] = (y, RUNOFF_A if run and ad >= hw + kw + m(VERGE) else VERGE_K)
            flat.add(col)

    # pit lane: 12 m, pit wall on the track side, a white line between fast and working lanes
    pitwall, apron = set(), set()
    for col, (j, d) in pitmap.items():
        li = lapmap.get(col)
        if li and abs(li[1]) < HW[li[0]] + m(0.5):
            continue                              # the lap's race surface wins (entry and exit)
        if col in buildings:
            continue
        x, z = P.pts[j]
        bi = lapmap.get((math.floor(x), math.floor(z)))
        track_side, sep = 0, 0
        if bi:
            lx, lz = P.left(j)
            tx, tz = L.pts[bi[0]]
            sep = math.hypot(tx - x, tz - z)
            if sep > HW[bi[0]] + m(PIT_HALF):
                track_side = 1 if (tx - x) * lx + (tz - z) * lz > 0 else -1
        y = round(P.h[j])
        ph = m(PIT_HALF)
        sd = d * track_side if track_side else abs(d)
        if not track_side:
            if abs(d) < ph:
                surf[col] = (y, PIT)
                flat.add(col)
                info[col] = info.get(col, (P.s[j], 0))
            continue
        if ph <= sd < ph + 1:
            surf[col] = (y, VERGE_K)
            flat.add(col)
            pitwall.add(col)
        elif -ph <= sd < ph:
            dash = int(P.s[j] / 3) % 2 == 0
            surf[col] = (y, LINE if (ph - m(4.0) <= sd < ph - m(3.5) and dash) else PIT)
            flat.add(col)
        elif -ph - 2 <= sd < -ph and col not in surf:
            surf[col] = (y, VERGE_K)              # garage apron (the pit building itself is keralis's)
            flat.add(col)
            if sd < -ph - 1:
                apron.add(col)
        info.setdefault(col, (P.s[j], 0))

    # a pit wall wherever the pit lane runs right beside the race surface, between entry and exit
    for col, (j, d) in pitmap.items():
        if col not in surf or surf[col][1] not in (PIT, VERGE_K, LINE) or not 150 <= P.s[j] <= 760:
            continue
        li = lapmap.get(col)
        if li and abs(li[1]) < HW[li[0]] + m(0.5):
            continue
        for nb in ((col[0] + 1, col[1]), (col[0] - 1, col[1]), (col[0], col[1] + 1), (col[0], col[1] - 1)):
            ln = lapmap.get(nb)
            if nb in surf and surf[nb][1] in RACE and ln and abs(ln[1]) < HW[ln[0]] + m(0.5):
                pitwall.add(col)
                surf[col] = (surf[col][0], VERGE_K)
                break

    above = {}

    def put(x, y, z, b):
        above[(x, y, z)] = b

    # walls: concrete 2 high with debris fence to 5 on the outermost flat column, and between two
    # stretches of the lap that run side by side (a median)
    nbs = lambda c: ((c[0] + 1, c[1]), (c[0] - 1, c[1]), (c[0], c[1] + 1), (c[0], c[1] - 1))
    barrier = set()
    for col in flat:
        if col in pitwall:
            continue
        y, kind = surf[col]
        if kind not in (VERGE_K, RUNOFF_A):
            continue
        s0 = info.get(col, (None, 0))[0]
        for nb in nbs(col):
            if nb not in flat:
                barrier.add(col)
                break
            s1 = info.get(nb, (None, 0))[0]
            if s0 is not None and s1 is not None and nb in lapmap and col in lapmap:
                ds = abs(s0 - s1)
                if min(ds, L.length - ds) > 60:
                    barrier.add(col)
                    break
    for (x, z) in barrier:
        y = surf[(x, z)][0]
        put(x, y + 1, z, "light_gray_concrete")
        put(x, y + 2, z, "light_gray_concrete")
        post = (x * 7 + z * 13) % 4 == 0
        for k in (3, 4, 5):
            put(x, y + k, z, "andesite_wall" if post else "iron_bars")
    for (x, z) in pitwall:
        y = surf[(x, z)][0]
        put(x, y + 1, z, "white_concrete")
        put(x, y + 2, z, "white_concrete")
        for k in (3, 4):
            put(x, y + k, z, "iron_bars")
    # pit entry and exit lines across the lane where it leaves the lap
    sep = []
    for j, (x, z) in enumerate(P.pts):
        bi = lapmap.get((math.floor(x), math.floor(z)))
        sep.append(abs(bi[1]) if bi else 99)
    apart = [j for j, v in enumerate(sep) if v > HW[0] + m(PIT_HALF) + 1]
    pit_lines = (apart[0] + 8, apart[-1] - 8) if apart else ()
    for j in pit_lines:
        x, z = P.pts[j]
        lx, lz = P.left(j)
        dd = -m(PIT_HALF)
        while dd < m(PIT_HALF):
            col = (math.floor(x + lx * dd), math.floor(z + lz * dd))
            if col in surf and surf[col][1] == PIT:
                surf[col] = (surf[col][0], LINE)
            dd += 0.5

    # start line, grid, gantry
    def stamp(s, d, kind):
        i = S(s)
        x, z = L.pts[i]
        lx, lz = L.left(i)
        col = (math.floor(x + lx * d), math.floor(z + lz * d))
        if col in surf and surf[col][1] in RACE:
            surf[col] = (surf[col][0], kind)
    for k in range(0, 2):
        i = S(START_LINE + k * 0.5)
        dd = -HW[i] + 0.25
        while dd < HW[i]:
            stamp(START_LINE + k * 0.5, dd, LINE)
            dd += 0.25
    for p in range(1, 23):
        front = START_LINE - GRID_FRONT - 8 * (p - 1)
        c = m(COL_OFFSET) * (POLE_SIDE if p % 2 else -POLE_SIDE)
        dd = c - m(1.5)
        while dd <= c + m(1.5):
            stamp(front, dd, LINE)
            dd += 0.25
        t = 0.0
        while t <= 5:
            stamp(front - t, c - m(2), LINE)
            stamp(front - t, c + m(2), LINE)
            t += 0.5
    gi = S(GANTRY)
    gy = T(gi)
    gx, gz = L.pts[gi]
    lx, lz = L.left(gi)
    leg = HW[gi] + m(VERGE) + 0.5
    dd = -leg
    while dd <= leg:
        x, z = math.floor(gx + lx * dd), math.floor(gz + lz * dd)
        if abs(dd) >= leg - 0.5:
            for k in range(1, 10 + LIFT):
                put(x, gy + k, z, "gray_concrete")
        put(x, gy + 8 + LIFT, z, "black_concrete")
        put(x, gy + 9 + LIFT, z, "black_concrete")
        if abs(dd) <= 4.5:
            for k in (5, 6, 7):
                put(x, gy + k + LIFT, z, "black_concrete")
        dd += 0.5
    for c in (-4, -2, 0, 2, 4):
        x, z = math.floor(gx + lx * c), math.floor(gz + lz * c)
        put(x, gy + 7 + LIFT, z, "red_concrete")
        put(x, gy + 6 + LIFT, z, "red_concrete")
        put(x, gy + 5 + LIFT, z, "lime_concrete")

    # marshal posts: a light panel on the fence at every corner and at most 250 m apart, with a
    # small orange-roofed post just behind the wall where there is room
    marks = sorted(((a + b) / 2, turn) for a, b, turn, _ in CORNERS)
    filled = []
    for k, (s, turn) in enumerate(marks):
        filled.append((s, turn))
        nxt = marks[(k + 1) % len(marks)][0] + (L.length if k + 1 == len(marks) else 0)
        extra = int((nxt - s) // 250)
        for e in range(1, extra + 1):
            filled.append(((s + (nxt - s) * e / (extra + 1)) % L.length, "L"))
    posts = []
    for s, turn in filled:
        i = S(s)
        side = -1 if turn == "L" else 1          # on the outside
        x, z = L.pts[i]
        lx, lz = L.left(i)
        dd = HW[i]
        while dd < m(REACH):
            col = (math.floor(x + lx * dd * side), math.floor(z + lz * dd * side))
            if col in barrier:
                y = surf[col][0]
                put(col[0], y + 6, col[1], "black_concrete")
                put(col[0], y + 5, col[1], "verdant_froglight")
                put(col[0], y + 4, col[1], "orange_concrete")
                posts.append((round(s), col[0], y, col[1]))
                break
            if col not in flat:
                break
            dd += 0.5

    # the Anderson Bridge: two steel arch ribs outside the walls, hangers down to the deck, and
    # pale stone portals at both ends; the Esplanade Bridge is a plain concrete deck
    arches = {}
    a0, a1 = ANDERSON
    for side in (-1, 1):
        s = a0
        while s <= a1:
            i = S(s)
            x, z = L.pts[i]
            lx, lz = L.left(i)
            o = side * (HW[i] + m(VERGE) + 1)
            col = (math.floor(x + lx * o), math.floor(z + lz * o))
            t = (s - a0) / (a1 - a0)
            y = T(i)
            top = y + 1 + round(m(9) * math.sin(math.pi * t))
            arches[(col[0], top, col[1])] = "white_concrete"
            arches[(col[0], y, col[1])] = "light_gray_concrete"
            if int(s) % 4 == 0:
                for yy in range(y + 1, top):
                    arches.setdefault((col[0], yy, col[1]), "iron_bars")
            s += 0.5
        for s, sgn in ((a0 - 2, -1), (a1 + 2, 1)):
            i = S(s)
            x, z = L.pts[i]
            lx, lz = L.left(i)
            hd = L.heading[i]
            y = T(i)
            o = side * (HW[i] + m(VERGE) + 1)
            for a in (0, 1):
                for b in (0, 1):
                    cx = math.floor(x + lx * (o + side * a) + hd[0] * b * sgn)
                    cz = math.floor(z + lz * (o + side * a) + hd[1] * b * sgn)
                    for yy in range(y, y + 11):
                        arches[(cx, yy, cz)] = "smooth_sandstone" if yy < y + 10 else "chiseled_sandstone"
    for k, b in arches.items():
        above[k] = b
    deck_cols = {c for c in flat if RAISED[0] <= info.get(c, (0, 0))[0] <= RAISED[1]}
    deck_cols |= {(k[0], k[2]) for k in arches}

    # piers under the two bridges: a row across the deck every 18 m
    piers = set()
    for a, b in (ANDERSON, ESPLANADE):
        s = a + 9
        while s < b:
            i = S(s)
            x, z = L.pts[i]
            lx, lz = L.left(i)
            hd = L.heading[i]
            o = -HW[i] - m(VERGE)
            while o <= HW[i] + m(VERGE):
                for t in (0, 1):
                    piers.add((math.floor(x + lx * o + hd[0] * t), math.floor(z + lz * o + hd[1] * t)))
                o += 0.5
            s += 18

    plan = Plan()
    plan.surf = surf
    plan.above = above
    plan.flat = flat
    plan.barrier = barrier
    plan.buildings = buildings
    plan.water = water
    plan.deck_cols = deck_cols
    plan.piers = piers
    plan.lights = floodlights(L, HW, surf, flat, barrier, buildings, above, info, pitwall, S, T, apron, deck_cols)
    plan.info = info
    plan.dark_fill = fill_dark(surf, above, plan.lights)
    plan.lights.update(plan.dark_fill)
    plan.lap_len = L.length
    plan.corners = CORNERS
    plan.posts = posts
    plan.gantry = (gx, gy, gz)
    plan.lap_pts = [(L.s[i], L.pts[i], L.h[i]) for i in range(0, n, 20)]
    plan.pit_pts = [(P.s[j], P.pts[j], P.h[j]) for j in range(0, len(P.pts), 20)]
    plan.pit_lines = [round(P.s[j]) for j in pit_lines]
    if verbose:
        print(f"{len(surf)} surface columns, {len(above)} structure blocks, {len(barrier)} wall, "
              f"{len(pitwall)} pit wall, {len(posts)} marshal posts, {len(plan.lights)} light blocks, "
              f"{len(deck_cols)} deck columns, {len(piers)} pier columns")
        print("corners", [(round(a), round(b), t, round(g)) for a, b, t, g in CORNERS])
        print("gantry", plan.gantry, "pit lines at", plan.pit_lines, "start", START_LINE, "Anderson", ANDERSON, "Esplanade", ESPLANADE)
    return plan


def floodlights(L, HW, surf, flat, barrier, buildings, above, info, pitwall, S, T, apron, deck_cols):
    """The lighting of the lap, from mead's LIGHTING.md (part for rage):

    - poles on both sides behind the wall, each side every 30 m, the other side offset 15 m:
      a polished deepslate wall pole 20 m tall on a 2x2 polished andesite plinth, a 3-wide bar
      of sea lanterns along the track one block in from the pole, a smooth stone slab roof over
      it and an end rod pointing down under its middle;
    - the even wash from low sources: a sea lantern flush in the base of the wall (track level
      + 1) every 6 m on both sides, every 3 m along the pit straight and grid; a sea lantern
      flush in the white edge line every 6 m, offset 3 m from the wall's; a pearlescent
      froglight flush in the kerbs and the escape roads' outer edge every 8 m; pearlescent
      froglights in the pit wall every 4 m and a line of sea lanterns along the garage apron;
      on the bridges one sea lantern every 12 m under the deck edge, low over the water.
    Poles are left out within 12 m of a highway or footbridge crossing over the lap.
    Returns {(x, y, z): block}; these cells replace what the plan has there."""
    C = lighting()
    lapset = set(LAP)
    overhead = []
    for f in OSM:
        t = f["tags"]
        if t.get("bridge") and f["id"] not in lapset and f.get("points") and t.get("highway"):
            pts = [xz(*p) for p in f["points"]]
            overhead += pts
            for (ax, az), (bx, bz) in zip(pts, pts[1:]):
                seg = math.hypot(bx - ax, bz - az)
                for k in range(1, int(seg / 4)):
                    overhead.append((ax + (bx - ax) * k * 4 / seg, az + (bz - az) * k * 4 / seg))
    grid = {}
    for x, z in overhead:
        grid.setdefault((int(x // 16), int(z // 16)), []).append((x, z))

    def near_overhead(x, z, r):
        gx, gz = int(x // 16), int(z // 16)
        for a in (-1, 0, 1):
            for b in (-1, 0, 1):
                for px, pz in grid.get((gx + a, gz + b), ()):
                    if (px - x) ** 2 + (pz - z) ** 2 < r * r:
                        return True
        return False

    out = {}
    taken = {(k[0], k[2]) for k in above}
    H = round(m(C["pole_height_m"]))
    pit_straight = (C["pit_straight_from_m"], C["pit_straight_to_m"])

    def wall_at(i, side):
        """The wall column on one side of lap sample i, and the offset to it."""
        x, z = L.pts[i]
        lx, lz = L.left(i)
        dd = HW[i]
        while dd < m(REACH):
            col = (math.floor(x + lx * dd * side), math.floor(z + lz * dd * side))
            if col in barrier:
                return col, dd
            if col not in flat:
                return None, dd
            dd += 0.5
        return None, dd

    # poles
    for side in (1, -1):
        s = C["pole_offset_m"] if side < 0 else 0.0
        while s < L.length:
            i = L.at_s(s)
            x, z = L.pts[i]
            lx, lz = L.left(i)
            hx, hz = L.heading[i]
            spot, dd = wall_at(i, side)
            s += C["pole_spacing_m"]
            if spot is None:
                continue
            out_x, out_z = lx * side, lz * side            # outward
            b1 = (math.floor(x + out_x * (dd + 1)), math.floor(z + out_z * (dd + 1)))
            b2 = (math.floor(x + out_x * (dd + 2)), math.floor(z + out_z * (dd + 2)))
            b1n = (math.floor(x + out_x * (dd + 1) + hx), math.floor(z + out_z * (dd + 1) + hz))
            b2n = (math.floor(x + out_x * (dd + 2) + hx), math.floor(z + out_z * (dd + 2) + hz))
            plinth = [b1, b2, b1n, b2n]
            free = all(c not in flat and c not in buildings and c not in taken for c in plinth)
            pole = b1 if free else spot
            if near_overhead(pole[0] + 0.5, pole[1] + 0.5, m(C["clear_of_bridges_m"])):
                continue
            y = surf[spot][0]
            if free:
                for c in set(plinth):
                    out[(c[0], y, c[1])] = C["plinth"]          # flush with the street, 1 m proud
                    out[(c[0], y + 1, c[1])] = C["plinth"]
                k0 = 2
            else:
                k0 = 3
            for k in range(k0, H + 1):
                out[(pole[0], y + k, pole[1])] = C["pole"]
            # the bar: one block in towards the track from the pole, three long along the lap
            ix = math.floor(pole[0] + 0.5 - out_x)
            iz = math.floor(pole[1] + 0.5 - out_z)
            for t in (-1, 0, 1):
                bx, bz = math.floor(ix + 0.5 + hx * t), math.floor(iz + 0.5 + hz * t)
                out[(bx, y + H, bz)] = C["head"]
                out[(bx, y + H + 1, bz)] = C["head_roof"]
            out[(ix, y + H - 1, iz)] = C["beam"]
            taken |= set(plinth) | {pole}

    # the wash: lanterns in the base of the wall and in the edge lines
    step = 0.5 / SCALE
    for side in (1, -1):
        s = 0.0
        while s < L.length:
            i = L.at_s(s)
            on_straight = pit_straight[0] <= s <= pit_straight[1]
            every = C["wall_every_pit_straight_m"] if on_straight else C["wall_every_m"]
            spot, dd = wall_at(i, side)
            if spot is not None:
                y = surf[spot][0]
                k = (spot[0], y + 1, spot[1])
                if k not in out:
                    out[k] = C["wall_lamp"]
            # the edge line, every line_every_m, between the wall's
            t = every / 2 if C["line_every_m"] >= every else 0.0
            while t < every:
                j = L.at_s(s + t + C["line_every_m"] / 2 * (C["line_every_m"] < every))
                x, z = L.pts[j]
                lx, lz = L.left(j)
                e = HW[j] - m(0.25)
                col = (math.floor(x + lx * e * side), math.floor(z + lz * e * side))
                if col in surf and surf[col][1] == LINE:
                    out[(col[0], surf[col][0], col[1])] = C["line_lamp"]
                t += max(C["line_every_m"], 0.5)
            s += every
    # two lit lane lines 3 m either side of the centre (as at Las Vegas): the middle of a 12-15 m
    # street is out of reach of the wall lights, and the brief asks level 11 everywhere
    for (x, z), (y, kind) in surf.items():
        if kind not in (ASPHALT, RACING, DITHER) or (x, z) not in info:
            continue
        d = abs(info[(x, z)][1])
        if abs(d - m(C["lane_line_m"])) < 0.5:
            out[(x, y, z)] = C["kerb_lamp"] if (x + 2 * z) % 4 == 0 else C["line_lamp"]
    # kerbs and escape roads, the pit wall, the garage apron, the bridges' water side
    for (x, z), (y, kind) in surf.items():
        sc = info.get((x, z), (0, 0))[0]
        if kind in (KERB_R, KERB_W) and int(sc) % round(C["kerb_every_m"]) == 0 and (x + z) % 2 == 0:
            out[(x, y, z)] = C["kerb_lamp"]
        if kind == RUNOFF_A and (x, z) in barrier and int(sc) % round(C["kerb_every_m"]) == 0:
            out[(x, y, z)] = C["kerb_lamp"]
    for (x, z) in pitwall:
        y = surf[(x, z)][0]
        if (x * 7 + z * 3) % round(C["pit_wall_every_m"]) == 0:
            out[(x, y + 1, z)] = C["pit_wall_lamp"]
    for (x, z) in apron:
        if (x, z) not in barrier:
            out[(x, surf[(x, z)][1] and surf[(x, z)][0], z)] = C["wall_lamp"]
    for (x, z) in barrier & deck_cols:
        sc = info.get((x, z), (0, 0))[0]
        if int(sc) % 12 == 0 and (x + z) % 3 == 0:
            out[(x, surf[(x, z)][0] - 1, z)] = C["wall_lamp"]
    return out


EMIT = {"sea_lantern": 15, "pearlescent_froglight": 15, "end_rod": 14, "verdant_froglight": 15}
CLEAR = ("air", "iron_bars", "_wall", "end_rod", "slab")


def light_levels(surf, above, lights, cols):
    """Block light one above the surface at `cols`, from the plan's blocks only (no sky, no
    other builders' blocks: the ground outside the corridor counted as solid up to the street)."""
    blocks = {}
    for (x, z), (y, k) in surf.items():
        for yy in range(y - 1, y + 1):
            blocks[(x, yy, z)] = "stone"
    blocks.update(above)
    blocks.update(lights)
    want = {(x, surf[(x, z)][0] + 1, z) for x, z in cols}
    ys = {c: surf[c][0] for c in surf}

    def opaque(c):
        b = blocks.get(c)
        if b is None:
            y = ys.get((c[0], c[2]))
            return y is None and c[1] <= 66
        base = b.split("[")[0]
        return not any(t in base for t in CLEAR) and base not in EMIT
    from collections import deque
    light, q = {}, deque()
    for c, b in blocks.items():
        e = EMIT.get(b.split("[")[0])
        if e:
            light[c] = e
            q.append(c)
    while q:
        c = q.popleft()
        v = light[c] - 1
        if v <= 0:
            continue
        x, y, z = c
        for n in ((x + 1, y, z), (x - 1, y, z), (x, y + 1, z), (x, y - 1, z), (x, y, z + 1), (x, y, z - 1)):
            if light.get(n, 0) >= v or opaque(n):
                continue
            light[n] = v
            q.append(n)
    return {(x, z): light.get((x, y, z), 0) for x, y, z in want}


def fill_dark(surf, above, lights, need=11):
    """Measure the race surface and set a flush pearlescent froglight in the darkest spots until
    every column reads `need` or more (at most two rounds)."""
    added = {}
    for _ in range(2):
        cols = [c for c, (y, k) in surf.items() if k in RACE]
        lv = light_levels(surf, above, {**lights, **added}, cols)
        dark = sorted((v, c) for c, v in lv.items() if v < need)
        if not dark:
            break
        near = set()
        for v, (x, z) in dark:
            if (x, z) in near:
                continue
            added[(x, surf[(x, z)][0], z)] = "pearlescent_froglight"
            for a in range(-3, 4):
                for b in range(-3 + abs(a), 4 - abs(a)):
                    near.add((x + a, z + b))
    return added


def load(rebuild=False):
    if CACHE.exists() and not rebuild:
        return pickle.loads(CACHE.read_bytes())
    p = build_plan()
    CACHE.write_bytes(pickle.dumps(p))
    return p


if __name__ == "__main__":
    import plan as _plan
    _plan.load(rebuild=True)
