"""The plan of the Las Vegas Strip Circuit's track corridor, column by column (rage-las_vegas).

A night street circuit on public streets: the race road laid over Koval Lane, Westchester Drive,
the service road round the Sphere, Sands Avenue, Las Vegas Boulevard (the Strip) and Harmon
Avenue, plus the paddock straight past the Grand Prix Plaza. Concrete walls with debris fencing on
both sides, kerbs at the corners, asphalt escape roads where the street is wide enough, the pit lane
and pit wall along the Plaza, the grid, the start gantry, marshal light panels, the footbridges
and the monorail over the lap (each with 4+ blocks of air), and the light towers for the night race
(their blocks come from lights.py, so the lighting design can change without a new plan).

Everything is in metres and turned into blocks through the frame (`m()`), so the plan holds at
any F["scale"]. Run from app/ with PYTHONPATH=.:builds/las_vegas/track.
"""
import heapq
import math
import pickle
from pathlib import Path

from line import BY_ID, FRAME, OSM, SCALE, Line, chain, ground_m, lap_xz, m, smooth, xz
from bridge import geo

HERE = Path(__file__).resolve().parent
CACHE = HERE / "plan.pickle"

KERB = 1.0          # m, kerb outside the white line at corners
VERGE = 1.0         # m, between the white line (or kerb) and the wall
REACH = 30          # m, columns looked at either side of the centre line
SLOPE = 3           # m, easing to the ground beyond the corridor
PIT_HALF = 4.5      # m, pit lane 9 m
LIFT = 3            # gantry lifted for riders (7 blocks of air under the light panel)
BRIDGE_AIR = 5      # blocks of air under a footbridge deck (rule: 5; Vegas bridges ~5.5 m)
BRIDGE_OVER_ALL = True  # finishing pass (rage-las_vegas, 2026-12-13): the deck clears the highest
                        # surface anywhere under the bridge (pavements, medians, the ground under
                        # keralis's continuation), not only the race road; False rebuilds the old decks
GROUND_SLACK = 1    # a pavement, kerb or rock stands up to 1 over the terrain off the corridor
MONORAIL_AIR = 9    # blocks of air under the monorail beams (real guideway ~ 9-10 m up on Sands)

# Race road width (m, white line to white line) and the shift of its centre off the lap line
# (m, + to the left of travel), by lap distance (map lap, before smoothing). Measured on the photos.
SEGMENTS = [(0, 862, 14, 0.0),        # paddock straight and turns 1-4 (pit wall on the left)
            (862, 1760, 16, 2.0),     # Koval Lane: whole street; the line runs on its east half
            (1760, 2012, 13, 0.0),    # Westchester Drive
            (2012, 2420, 13, 0.0),    # the service road round the Sphere's east side
            (2420, 2950, 16, 2.0),    # Sands Avenue: the south carriageway, monorail over the median
            (2950, 3380, 15, 0.0),    # the link from Sands onto the Strip
            (3380, 5298, 16, 0.0),    # Las Vegas Boulevard, the Strip straight
            (5298, 6140, 16, 0.0)]    # Harmon Avenue
# The chained street lines zig-zag at three junctions: smoothed into one line there (map s)
SMOOTH_AT = [(6070, 6190), (2700, 2800), (2215, 2265)]
# Corners: (name, s from, s to, escape road m beyond the line on the outside); the side comes
# from the line itself. Map s (before smoothing).
CORNERS = [("T1", 430, 520, 12), ("T2-3", 520, 625, 0), ("T4", 660, 830, 0), ("T5", 845, 885, 8),
           ("T6", 1735, 1775, 10), ("T7-8", 2000, 2160, 0), ("T9-10", 2225, 2345, 0),
           ("T11", 2355, 2435, 10), ("Sands jog", 2725, 2775, 0), ("T12", 2810, 2930, 0),
           ("T13", 2980, 3015, 0), ("T13b", 3110, 3270, 0), ("T14", 3355, 3390, 12),
           ("T15", 5275, 5305, 15), ("T16", 5330, 5425, 0), ("T17", 6100, 6139, 8)]
START_LINE = 330     # m along the lap (guessed: opposite the middle of the Plaza's pit garages)
GANTRY = START_LINE + 10
GRID_FRONT = 3
POLE_SIDE = +1       # pole on the left (pit side) - guessed
COL_OFFSET = 3.5
PIT_WAY = 1223479152
FOOTBRIDGES = [155133670, 146617830, 1197488766, 1436531125, 1500147046, 25724074, 1436581612,
               25724071, 1089979918, 1089979919, 133878942, 297110936]
MONORAIL = [43875943, 395310512]
SIGN_GANTRY = 1424222075

ASPHALT, LINE, RACING, DITHER, KERB_R, KERB_W, RUNOFF_A, VERGE_K, SIDEWALK = range(9)
GRIDBOX = 100
SURF = {ASPHALT: "gray_concrete", LINE: "white_concrete", RACING: "black_concrete",
        KERB_R: "red_concrete", KERB_W: "white_concrete", RUNOFF_A: "gray_concrete",
        VERGE_K: "light_gray_concrete", SIDEWALK: "smooth_stone", GRIDBOX: "white_concrete"}
RACE = (ASPHALT, RACING, DITHER, LINE, KERB_R, KERB_W, GRIDBOX)


def nearest_map(line, reach, keep=None):
    """{col: (i, d)}: nearest sample i and signed offset d in blocks (+ left of travel)."""
    best = {}
    n = len(line.pts)
    for i in range(n):
        if keep and not keep(i):
            continue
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
    out = {c: refine(c, i) for c, (i, _) in best.items()}
    for _ in range(3):
        add = {}
        for (x, z), (i, _) in out.items():
            for nb in ((x + 1, z), (x - 1, z), (x, z + 1), (x, z - 1)):
                if nb not in out and nb not in add:
                    add[nb] = refine(nb, i)
        out.update({c: v for c, v in add.items() if abs(v[1]) <= reach})
    return out


def model_top(col):
    """The ground's top block y at a column, from the terrain (as the ground builder lays it)."""
    return FRAME.y(ground_m(col[0] + 0.5, col[1] + 0.5))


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


def smoothed_lap():
    """The lap's points with the junction zig-zags smoothed out, and a map from map s to built s."""
    L0 = Line(lap_xz(), closed=True)
    n = len(L0.pts)
    half = int(m(18) / (0.5 / SCALE))
    xs = smooth([p[0] for p in L0.pts], half, True)
    zs = smooth([p[1] for p in L0.pts], half, True)
    ease = m(20)
    pts, smap = [], []
    for i in range(0, n, 2):
        s = L0.s[i]
        w = 0.0
        for a, b in SMOOTH_AT:
            for off in (0, L0.length, -L0.length):
                aa, bb = a + off, b + off
                if aa - ease <= s <= bb + ease:
                    w = max(w, min(1.0, (s - (aa - ease)) / ease, ((bb + ease) - s) / ease))
        pts.append((L0.pts[i][0] * (1 - w) + xs[i] * w, L0.pts[i][1] * (1 - w) + zs[i] * w))
        smap.append(s)
    return pts, smap, L0.length


def build_plan(verbose=True):
    pts, smap, len0 = smoothed_lap()
    L = Line(pts, closed=True)
    ratio = L.length / len0
    S_MAP = lambda s: (s * ratio) % L.length        # map s -> built s (shortening spread evenly)
    n = len(L.pts)
    T = lambda i: round(L.h[i])
    S = lambda s: L.at_s(s % L.length)

    # width and centre shift per sample
    def seg_of(s_map):
        for a, b, w, sh in SEGMENTS:
            if a <= s_map < b:
                return w, sh
        return SEGMENTS[-1][2:]
    hw_raw, sh_raw = [], []
    for i in range(n):
        w, sh = seg_of(L.s[i] / ratio)
        hw_raw.append(m(w) / 2)
        sh_raw.append(m(sh))
    k = int(m(12) / (0.5 / SCALE))
    HW = smooth(hw_raw, k, True)
    SH = smooth(sh_raw, k, True)
    corners = []
    for name, a, b, esc in CORNERS:
        ia, ib = S(S_MAP(a)), S(S_MAP(b))
        turn = 0.0
        i = ia
        while i != ib:
            turn += L.k[i] * (0.5 / SCALE)
            i = (i + 1) % n
        corners.append((name, S_MAP(a), S_MAP(b), "L" if turn > 0 else "R", esc, round(math.degrees(turn))))

    def corner_at(s):
        for c in corners:
            if c[1] - 5 <= s <= c[2] + 15:
                return c
        return None

    P = Line(chain([PIT_WAY]), closed=False,
             h_override=lambda P_, raw: smooth(raw, 20, False))
    lapmap = nearest_map(L, m(REACH))
    pitmap = nearest_map(P, m(PIT_HALF + 4))
    buildings = polygon_cells(lambda t: ("building" in t or "building:part" in t
                                         or t.get("man_made") in ("tower", "mast"))
                              and t.get("building") not in ("roof",) and t.get("layer") not in ("1", "2"))
    water = polygon_cells(lambda t: t.get("leisure") == "swimming_pool" or t.get("natural") == "water"
                          or t.get("water"))
    if verbose:
        print(f"lap {L.length:.1f} m (map {len0:.1f}), {len(lapmap)} lap columns, {len(pitmap)} pit columns")
        for c in corners:
            print("  corner", c)

    kr = smooth(L.k, 40, True)
    rl = [max(-m(4), min(m(4), 400 * v)) for v in kr]    # racing line, towards the inside

    surf = {}
    flat = set()
    over_buildings = 0
    for col, (i, d0) in lapmap.items():
        d = d0 - SH[i]                     # offset from the race road's centre
        ad = abs(d)
        s = L.s[i]
        y = T(i)
        hw = HW[i]
        side = 1 if d > 0 else -1
        if ad < hw:
            if col in buildings:
                over_buildings += 1
            if ad >= hw - m(0.5):
                kind = LINE
            else:
                off = abs(d - rl[i])
                kind = RACING if off < m(0.8) else (DITHER if off < m(1.4) else ASPHALT)
            surf[col] = (y, kind)
            flat.add(col)
            continue
        if col in buildings or col in water:
            continue
        c = corner_at(s)
        kerb, run = False, 0.0
        if c:
            name, a, b, turn, esc, _ = c
            inside = 1 if turn == "L" else -1
            if side == inside and a <= s <= b:
                kerb = True
            if side == -inside and (a + b) / 2 <= s <= b + 10:
                kerb = True
            if side == -inside and esc and a - 10 <= s <= b + 15:
                run = m(esc)
        kw = m(KERB) if kerb else 0
        if ad < hw + kw:
            surf[col] = (y, KERB_R if int(s / 1.5) % 2 else KERB_W)
            flat.add(col)
            continue
        if ad < hw + kw + m(VERGE) + run:
            surf[col] = (y, RUNOFF_A if run else VERGE_K)
            flat.add(col)

    # pit lane: beside the straight on the left, behind the pit wall
    pitwall = set()
    for col, (j, d) in pitmap.items():
        if col in buildings:
            continue
        li = lapmap.get(col)
        if li and abs(li[1] - SH[li[0]]) < HW[li[0]] + m(0.5):
            continue
        x, z = P.pts[j]
        bi = lapmap.get((math.floor(x), math.floor(z)))
        track_side = 0
        if bi:
            lx, lz = P.left(j)
            tx, tz = L.pts[bi[0]]
            if math.hypot(tx - x, tz - z) > HW[bi[0]] + m(PIT_HALF) - 0.5:
                track_side = 1 if (tx - x) * lx + (tz - z) * lz > 0 else -1
        y = round(P.h[j])
        ph = m(PIT_HALF)
        if not track_side:
            if abs(d) < ph:
                surf[col] = (y, ASPHALT)
                flat.add(col)
            continue
        sd = d * track_side
        if ph <= sd < ph + 1:
            surf[col] = (y, VERGE_K)
            flat.add(col)
            pitwall.add(col)
        elif -ph <= sd < ph:
            dash = int(P.s[j] / 3) % 2 == 0
            kind = LINE if (ph - m(4.0) <= sd < ph - m(3.4) and dash) else ASPHALT
            surf[col] = (y, kind)
            flat.add(col)
        elif -ph - 1 <= sd < -ph and col not in surf:
            surf[col] = (y, LINE)              # the garage-side line (the garages are keralis's)
            flat.add(col)
    sep = []
    for j, (x, z) in enumerate(P.pts):
        bi = lapmap.get((math.floor(x), math.floor(z)))
        sep.append(abs(bi[1]) if bi else 99)
    apart = [j for j, v in enumerate(sep) if v > m(7 + PIT_HALF + 1)]
    pit_lines = (apart[0] + 10, apart[-1] - 10) if apart else ()
    for j in pit_lines:
        x, z = P.pts[j]
        lx, lz = P.left(j)
        dd = -m(PIT_HALF)
        while dd < m(PIT_HALF):
            col = (math.floor(x + lx * dd), math.floor(z + lz * dd))
            if col in surf and surf[col][1] in (ASPHALT, LINE):
                surf[col] = (surf[col][0], LINE)
            dd += 0.5

    above = {}

    def put(x, y, z, b):
        above[(x, y, z)] = b

    # walls: precast concrete blocks with debris fencing, on the outermost flat column
    barrier = {}
    for col in list(flat):
        if col in pitwall:
            continue
        y, kind = surf[col]
        if kind not in (RUNOFF_A, VERGE_K):
            continue
        x, z = col
        for nb in ((x + 1, z), (x - 1, z), (x, z + 1), (x, z - 1)):
            if nb not in flat:
                barrier[col] = True
                break
    for (x, z) in barrier:
        y = surf[(x, z)][0]
        put(x, y + 1, z, "white_concrete" if ((x + z) // 4) % 2 else "light_gray_concrete")
        post = (x * 7 + z * 13) % 4 == 0
        for kk in (2, 3, 4):
            put(x, y + kk, z, "andesite_wall" if post else "iron_bars")
    for (x, z) in pitwall:
        y = surf[(x, z)][0]
        put(x, y + 1, z, "white_concrete")
        put(x, y + 2, z, "white_concrete")
        for kk in (3, 4):
            put(x, y + kk, z, "iron_bars")

    # start line, grid
    for kk in range(0, 2):
        i = S(START_LINE + kk * 0.5)
        x, z = L.pts[i]
        lx, lz = L.left(i)
        dd = -HW[i] + 0.25
        while dd < HW[i]:
            col = (math.floor(x + lx * (dd + SH[i])), math.floor(z + lz * (dd + SH[i])))
            if col in surf:
                surf[col] = (surf[col][0], LINE)
            dd += 0.25

    def stamp(s, d, kind):
        i = S(s)
        x, z = L.pts[i]
        lx, lz = L.left(i)
        col = (math.floor(x + lx * (d + SH[i])), math.floor(z + lz * (d + SH[i])))
        if col in surf and surf[col][1] in RACE:
            surf[col] = (surf[col][0], kind)
    for p in range(1, 23):
        front = START_LINE - GRID_FRONT - 8 * (p - 1)
        c = m(COL_OFFSET) * (POLE_SIDE if p % 2 else -POLE_SIDE)
        dd = c - m(1.5)
        while dd <= c + m(1.5):
            stamp(front, dd, GRIDBOX)
            dd += 0.25
        t = 0.0
        while t <= 6:
            stamp(front - t, c - m(2), LINE)
            stamp(front - t, c + m(2), LINE)
            t += 0.5

    # the start gantry: legs beyond the white lines, light panel with 7 blocks of air under it
    gi = S(GANTRY)
    gy = T(gi)
    gx, gz = L.pts[gi]
    lx, lz = L.left(gi)
    leg = HW[gi] + 0.5
    dd = -leg
    while dd <= leg:
        x, z = math.floor(gx + lx * (dd + SH[gi])), math.floor(gz + lz * (dd + SH[gi]))
        if abs(dd) >= leg - 0.5:
            for kk in range(1, 10 + LIFT):
                put(x, gy + kk, z, "light_gray_concrete")
        put(x, gy + 8 + LIFT, z, "black_concrete")
        put(x, gy + 9 + LIFT, z, "black_concrete")
        if abs(dd) <= 4.5:
            for kk in (5, 6, 7):
                put(x, gy + kk + LIFT, z, "black_concrete")
        dd += 0.5
    for c in (-4, -2, 0, 2, 4):
        x, z = math.floor(gx + lx * (c + SH[gi])), math.floor(gz + lz * (c + SH[gi]))
        put(x, gy + 7 + LIFT, z, "red_concrete")
        put(x, gy + 6 + LIFT, z, "red_concrete")
        put(x, gy + 5 + LIFT, z, "lime_concrete")

    # marshal posts: a light panel on the debris fence at every corner and at most 250 m apart
    marks = sorted(((a + b) / 2, turn) for _, a, b, turn, _, _ in corners)
    filled = []
    for kk, (s, turn) in enumerate(marks):
        filled.append((s, turn))
        nxt = marks[(kk + 1) % len(marks)][0] + (L.length if kk + 1 == len(marks) else 0)
        extra = int((nxt - s) // 250)
        for e in range(1, extra + 1):
            filled.append(((s + (nxt - s) * e / (extra + 1)) % L.length, "L"))
    posts = []
    for s, turn in filled:
        i = S(s)
        side = -1 if turn == "L" else 1        # on the outside of the corner
        x, z = L.pts[i]
        lx, lz = L.left(i)
        dd = 0
        while dd < m(REACH):
            o = SH[i] + dd * side
            col = (math.floor(x + lx * o), math.floor(z + lz * o))
            if col in barrier:
                y = surf[col][0]
                put(col[0], y + 5, col[1], "black_concrete")
                put(col[0], y + 4, col[1], "verdant_froglight")
                put(col[0], y + 3, col[1], "orange_concrete")
                put(col[0], y + 2, col[1], "orange_concrete")
                posts.append((round(s), col[0], y, col[1]))
                break
            if col not in flat:
                break
            dd += 0.5

    # bridges over the lap: footbridges (deck with glass sides) and the monorail beams
    flat_y = {c: surf[c][0] for c in flat}
    near = {(c[0] + a, c[1] + b) for c in flat for a in range(-4, 5) for b in range(-4, 5)}
    deck_info = []

    def way_cols(f, half):
        P_ = [xz(*q) for q in f["points"]]
        cols = {}
        for (ax, az), (bx, bz) in zip(P_, P_[1:]):
            seg = math.hypot(bx - ax, bz - az) or 1e-9
            nx, nz = -(bz - az) / seg, (bx - ax) / seg
            for t in range(int(seg * 2) + 1):
                x = ax + (bx - ax) * t / max(1, seg * 2)
                z = az + (bz - az) * t / max(1, seg * 2)
                o = -half - 1
                while o <= half + 1:
                    c = (math.floor(x + nx * o), math.floor(z + nz * o))
                    if abs(o) < cols.get(c, (99,))[0]:
                        cols[c] = (abs(o), t / max(1, seg * 2))
                    o += 0.5
        return cols

    clear_to = {}
    for wid in FOOTBRIDGES:
        f = BY_ID[wid]
        half = m(3.0)                               # Strip footbridges are about 6 m wide
        cols = way_cols(f, half)
        under = [c for c in cols if c in flat]
        if not under:
            continue
        road = max(flat_y[c] for c in under)
        if BRIDGE_OVER_ALL:
            off = [surf[c][0] if c in surf else model_top(c) + GROUND_SLACK
                   for c, (o, _) in cols.items() if o <= half + 1 and c not in flat and c not in buildings]
            road = max([road] + off)
        deck = road + BRIDGE_AIR + 2                 # deck block; deck - 1 is the soffit; air road+1 .. road+BRIDGE_AIR
        for c, (o, _) in cols.items():
            if c not in near or c in buildings:
                continue
            if o <= half:
                put(c[0], deck, c[1], "smooth_stone")
                put(c[0], deck - 1, c[1], "white_concrete")
                put(c[0], deck + 4, c[1], "white_concrete")          # roof
            elif o <= half + 1:
                put(c[0], deck, c[1], "white_concrete")
                put(c[0], deck - 1, c[1], "white_concrete")
                for kk in (1, 2, 3):
                    put(c[0], deck + kk, c[1], "light_blue_stained_glass")
                put(c[0], deck + 4, c[1], "white_concrete")
        # piers where the bridge meets the corridor's outer edge (never on the race road)
        for c, (o, _) in cols.items():
            if o > half or c not in near or c in flat or c in buildings:
                continue
            nbs = [(c[0] + a, c[1] + b) for a in (-1, 0, 1) for b in (-1, 0, 1)]
            if any(nb in flat for nb in nbs) and (c[0] + c[1]) % 3 == 0:
                for yy in range(model_top(c) + 1, deck - 1):
                    put(c[0], yy, c[1], "white_concrete")
        deck_info.append((wid, road, deck, len(under)))
    for wid in MONORAIL:
        f = BY_ID[wid]
        cols = way_cols(f, m(0.75))
        under = [c for c in cols if c in flat]
        if not under:
            continue
        bucket = {}
        for c in under:
            bucket.setdefault((c[0] // 16, c[1] // 16), []).append(c)

        def local_road(c):
            best, by = 1e9, None
            for a in (-1, 0, 1):
                for b in (-1, 0, 1):
                    for u in bucket.get((c[0] // 16 + a, c[1] // 16 + b), ()):
                        d = (u[0] - c[0]) ** 2 + (u[1] - c[1]) ** 2
                        if d < best:
                            best, by = d, flat_y[u]
            return by if by is not None else model_top(c)
        road = max(flat_y[c] for c in under)
        for c, (o, t) in cols.items():
            if c not in near or c in buildings:
                continue
            beam = local_road(c) + MONORAIL_AIR + 1      # lowest beam block over the local road
            if o <= m(0.75):                         # one guide beam per way (one per direction)
                put(c[0], beam, c[1], "light_gray_concrete")
                put(c[0], beam + 1, c[1], "light_gray_concrete")
        # columns every ~30 m, only where they stand off the race road
        P_ = [xz(*q) for q in f["points"]]
        dist = 0.0
        for (ax, az), (bx, bz) in zip(P_, P_[1:]):
            seg = math.hypot(bx - ax, bz - az)
            t = (30 - dist % 30) if dist else 0
            while t <= seg:
                x, z = ax + (bx - ax) * t / seg, az + (bz - az) * t / seg
                c = (math.floor(x), math.floor(z))
                if c in near and c not in buildings and not (c in surf and surf[c][1] in RACE + (VERGE_K, RUNOFF_A)):
                    base = surf[c][0] if c in surf else model_top(c)
                    beam = local_road(c) + MONORAIL_AIR + 1
                    for a in (0, 1):
                        for b in (0, 1):
                            cc = (c[0] + a, c[1] + b)
                            if cc in surf and surf[cc][1] in RACE:
                                continue
                            for yy in range(base + 1, beam):
                                put(cc[0], yy, cc[1], "light_gray_concrete")
                t += m(30)
            dist += seg
        deck_info.append((wid, road, beam, len(under)))
    # the overhead sign gantry over the Strip (a man_made=gantry): beam 6 blocks up
    f = BY_ID[SIGN_GANTRY]
    cols = way_cols(f, 0.5)
    under = [c for c in cols if c in flat]
    if under:
        road = max(flat_y[c] for c in under)
        ends = [c for c in cols if c in near and c not in flat]
        for c, (o, t) in cols.items():
            if c in near and o <= 0.5:
                put(c[0], road + 7, c[1], "light_gray_concrete")
                put(c[0], road + 8, c[1], "light_gray_concrete")
        for c in (min(cols, key=lambda c: cols[c][1]), max(cols, key=lambda c: cols[c][1])):
            if c in surf and surf[c][1] in RACE:
                continue
            for yy in range((surf[c][0] if c in surf else model_top(c)) + 1, road + 7):
                put(c[0], yy, c[1], "andesite_wall")
        deck_info.append((SIGN_GANTRY, road, road + 7, len(under)))
    # nothing of the walls inside a bridge's air: open nothing, walls stay (they are below y+5)

    # slopes: from the flat corridor's edge to the ground, one up for one across
    solid = set(flat)
    edge_y = {c: surf[c][0] for c in solid}
    dist = {c: 0.0 for c in solid}
    heap = [(0.0, c) for c in solid]
    heapq.heapify(heap)
    steps = [(1, 0, 1), (-1, 0, 1), (0, 1, 1), (0, -1, 1), (1, 1, 1.414), (1, -1, 1.414),
             (-1, 1, 1.414), (-1, -1, 1.414)]
    src = {c: c for c in solid}
    while heap:
        dv, c = heapq.heappop(heap)
        if dv > dist.get(c, 1e9) or dv >= m(SLOPE):
            continue
        for a, b, w in steps:
            nb = (c[0] + a, c[1] + b)
            if nb in solid or nb in buildings or nb in water:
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
        ye = edge_y[src[c]]
        nat = model_top(c)
        tgt = max(min(nat, ye + math.floor(dv)), ye - math.floor(dv))
        if tgt != nat:
            slope[c] = tgt
    for c, y in slope.items():
        surf[c] = (y, SIDEWALK)

    # stray structure on the race surface (never): drop it, except bridges/gantry high above
    for (x, y, z), blk in list(above.items()):
        c = (x, z)
        if c in surf and surf[c][1] in RACE and y <= surf[c][0] + 4:
            del above[(x, y, z)]

    plan = Plan()
    plan.surf = surf
    plan.above = above
    plan.slope = set(slope)
    plan.flat = solid
    plan.keep_clear = buildings
    plan.clear_to = clear_to
    plan.barrier = set(barrier)
    plan.pitwall = pitwall
    plan.lap_len = L.length
    plan.posts = posts
    plan.decks = deck_info
    plan.corners = corners
    plan.over_buildings = over_buildings
    plan.lap_pts = [(L.s[i], L.pts[i], L.h[i]) for i in range(0, n, 20)]
    plan.pit_pts = [(P.s[j], P.pts[j], P.h[j]) for j in range(0, len(P.pts), 20)]
    plan.gantry = (gx, gy, gz)
    # what lights.py needs: the line every metre, its width and shift, and the corners
    every = int(1 / (0.5 / SCALE)) or 1
    plan.ctx = {"s": L.s[::every], "pts": L.pts[::every], "left": [L.left(i) for i in range(0, n, every)],
                "hw": HW[::every], "sh": SH[::every], "y": [T(i) for i in range(0, n, every)],
                "length": L.length, "corners": corners, "start": START_LINE, "gantry": GANTRY,
                "scale": SCALE}
    if verbose:
        print(f"{len(surf)} surface columns ({len(slope)} slope), {len(above)} structure blocks, "
              f"{len(barrier)} wall, {len(pitwall)} pit wall, {len(posts)} light panels, "
              f"race surface over building footprints {over_buildings}")
        print("decks (way, road y, deck y, columns under)", deck_info)
        print("pit lines at", [round(P.s[j]) for j in pit_lines], "gantry", (round(gx), gy, round(gz)))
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
