"""The plan of the Miami International Autodrome's track corridor, column by column (rage-miami).

A temporary circuit laid on the car parks and service roads round Hard Rock Stadium (day race):
the race road with a 2 m teal painted verge each side, kerbs at the corners and grey asphalt
run-off outside the slow ones, concrete walls (red and white at the corners) with debris fencing
on both sides, the pit lane and pit wall along the main straight, the grid, the start gantry,
marshal light panels on the fence, the two map footbridges and the temporary footbridge at the
start (from the photos), and the Florida's Turnpike ramps over turns 14-16, each with its real
height or more over the race road (never under 5 blocks of air).

Adapted from Las Vegas's street-circuit plan (rage-las_vegas). Everything is in metres and turned
into blocks through the frame (`m()`), so the plan holds at any F["scale"]. Run from app/ with
PYTHONPATH=<app>:<app>/builds/miami/track (absolute paths).
"""
import heapq
import math
import pickle
from pathlib import Path

from line import BY_ID, FRAME, OSM, SCALE, Line, chain, ground_m, lap_xz, latlon, m, resample, smooth, xz
from bridge import geo

HERE = Path(__file__).resolve().parent
CACHE = HERE / "plan.pickle"

KERB = 1.0          # m, kerb outside the white line at corners
VERGE = 2.0         # m, teal painted verge between the white line (or kerb) and the wall
REACH = 36          # m, columns looked at either side of the centre line
SLOPE = 3           # m, easing to the ground beyond the corridor
PIT_HALF = 5.0      # m, pit lane 10 m (fast lane and working lane)
LIFT = 3            # gantry lifted for riders (7 blocks of air under the light panel)
BRIDGE_AIR = 6      # blocks of air under a footbridge deck (rule: 5)
RAMP_AIR = {39361952: 8, 39361975: 15, 39362012: 8}   # air over the race road under each Turnpike ramp
RAMP_GRADE = 12     # m along for 1 m of rise on a ramp's approaches
RAMP_REACH = 240    # m followed along the connecting road from each end of a ramp bridge
PIER_EVERY = 30     # m between a ramp's piers
RIDE_AIR = 5        # blocks of air a rider needs: lower than this, a ramp approach is a solid embankment

# Race road width (m, white line to white line) and the shift of its centre off the lap line
# (m, + to the left of travel), by lap distance from the start of the map lap. Guessed from the photos.
SEGMENTS = [(0, 500, 15, 0.0),        # main straight to turn 1
            (500, 3760, 13, 0.0),     # turns 1-16
            (3760, 5010, 15, 0.0),    # the back straight along the north side
            (5010, 5250, 13, 0.0),    # turns 17-19
            (5250, 99999, 15, 0.0)]   # main straight
SMOOTH_AT = []
# Corners: (name, s from, s to, escape run-off m beyond the verge on the outside), from the map lap's
# curvature (line.py); the side comes from the line itself.
CORNERS = [("T1", 500, 566, 22), ("T2", 592, 664, 10), ("T3", 673, 750, 8),
           ("T4-6", 780, 960, 0), ("T7-8", 960, 1100, 0),
           ("T9", 1232, 1344, 8), ("T10", 1372, 1478, 8), ("T11 approach", 1523, 1614, 0),
           ("T11", 1686, 1832, 18), ("T12", 3238, 3296, 10), ("T13", 3320, 3458, 10),
           ("T14", 3494, 3550, 6), ("T14-15 chicane", 3584, 3649, 8), ("T16", 3702, 3751, 8),
           ("T17", 5016, 5088, 15), ("T18", 5161, 5194, 0), ("T19", 5210, 5243, 0)]
START_LINE = 200     # m along the lap (guessed: opposite the pit building's middle)
GANTRY = START_LINE + 10
GRID_FRONT = 3
POLE_SIDE = -1       # pole on the right (the pit side, inside of the right-hand turn 1) - guessed
COL_OFFSET = 3.5
PIT_WAY = 1017340352
FOOTBRIDGES = [1525113996, 1525113997, "start"]
# The temporary footbridge over both straights at the start (green truss in the photos, not mapped)
START_BRIDGE = [(-28956.5, 12183), (-28956.5, 12296)]

ASPHALT, LINE, RACING, DITHER, KERB_R, KERB_W, RUNOFF_A, VERGE_K, SIDEWALK = range(9)
GRIDBOX = 100
SURF = {ASPHALT: "gray_concrete", LINE: "white_concrete", RACING: "black_concrete",
        KERB_R: "red_concrete", KERB_W: "white_concrete", RUNOFF_A: "gray_concrete",
        VERGE_K: "light_blue_concrete", SIDEWALK: "smooth_stone", GRIDBOX: "white_concrete"}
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


_LAND = {}


def land_top(col):
    """The ground's top block y as the ground builder really laid it (pearl's smoothed, clamped
    terrain, ground/gen.py `target`), not the raw scan, whose Turnpike ramps and stadium hump
    stand 3-5 m over Miami's flat ground. The ramps' approaches, embankments and piers stand on
    this (rage-miami, clearance pass 2026-12-13). Needs cwd app/, as the ground generator does."""
    global _G
    if col not in _LAND:
        if "_G" not in globals():
            import importlib.util
            spec = importlib.util.spec_from_file_location("miami_ground_gen", HERE.parent / "ground" / "gen.py")
            _G = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(_G)
        _LAND[col] = math.floor(_G.target(*col) + 0.5)
    return _LAND[col]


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
    incorner = set()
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
            incorner.add(col)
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
        if ad < hw + kw + m(VERGE):
            surf[col] = (y, VERGE_K)
            flat.add(col)
            continue
        if ad < hw + kw + m(VERGE) + run:
            surf[col] = (y, RUNOFF_A)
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
        if (x, z) in incorner:                  # red and white at the corners (photos)
            put(x, y + 1, z, "red_concrete" if ((x + z) // 3) % 2 else "white_concrete")
        else:
            put(x, y + 1, z, "white_concrete")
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
    leg = HW[gi] + m(VERGE) - 0.5              # legs on the teal verge, off the race road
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

    # bridges over the lap: footbridges (deck with glass sides and a roof) and the Turnpike ramps
    flat_y = {c: surf[c][0] for c in flat}
    near = {(c[0] + a, c[1] + b) for c in flat for a in range(-4, 5) for b in range(-4, 5)}
    deck_info = []

    def way_cols(P_, half):
        """{col: (|offset|, t)} for a polyline of world (x, z), t from 0 to 1 along each segment."""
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

    for wid in FOOTBRIDGES:
        if wid == "start":
            P_ = START_BRIDGE
            frame_b = "green_concrete"             # the green truss of the start footbridge
        else:
            P_ = [xz(*q) for q in BY_ID[wid]["points"]]
            frame_b = "white_concrete"
        half = m(2.5)
        cols = way_cols(P_, half)
        under = [c for c in cols if c in flat]
        if not under:
            continue
        road = max(flat_y[c] for c in under)
        deck = road + BRIDGE_AIR + 2                 # deck block; deck - 1 the soffit; air road+1 .. road+BRIDGE_AIR
        for c, (o, _) in cols.items():
            if c not in near or c in buildings:
                continue
            if o <= half:
                put(c[0], deck, c[1], "smooth_stone")
                put(c[0], deck - 1, c[1], frame_b)
                put(c[0], deck + 4, c[1], frame_b)              # roof
            elif o <= half + 1:
                put(c[0], deck, c[1], frame_b)
                put(c[0], deck - 1, c[1], frame_b)
                for kk in (1, 2, 3):
                    put(c[0], deck + kk, c[1], "light_blue_stained_glass")
                put(c[0], deck + 4, c[1], frame_b)
        # piers where the bridge meets the corridor's outer edge (never on the race road)
        for c, (o, _) in cols.items():
            if o > half or c not in near or c in flat or c in buildings:
                continue
            nbs = [(c[0] + a, c[1] + b) for a in (-1, 0, 1) for b in (-1, 0, 1)]
            if any(nb in flat for nb in nbs) and (c[0] + c[1]) % 3 == 0:
                for yy in range(model_top(c) + 1, deck - 1):
                    put(c[0], yy, c[1], frame_b)
        deck_info.append((wid, road, deck, len(under)))

    # the Florida's Turnpike ramps over turns 14-16: each bridge way followed out along the roads
    # it joins, held at full height over the corridor and easing down to the ground at 1 in RAMP_GRADE
    ends = {}
    for f in OSM:
        if f.get("points") and f["tags"].get("highway") in ("motorway", "motorway_link"):
            for e in (tuple(f["points"][0]), tuple(f["points"][-1])):
                ends.setdefault(e, []).append(f)

    def grow(cur, prev_id, heading):
        out, total = [], 0.0
        while total < m(RAMP_REACH):
            nbs = [g for g in ends.get(cur, []) if g["id"] != prev_id]
            if not nbs:
                break

            def turn(g):
                pts = g["points"] if tuple(g["points"][0]) == cur else g["points"][::-1]
                a, b = xz(*pts[0]), xz(*pts[1])
                L_ = math.hypot(b[0] - a[0], b[1] - a[1]) or 1
                return -((b[0] - a[0]) * heading[0] + (b[1] - a[1]) * heading[1]) / L_
            g = min(nbs, key=turn)
            pts = g["points"] if tuple(g["points"][0]) == cur else g["points"][::-1]
            for p0, p1 in zip(pts, pts[1:]):
                a, b = xz(*p0), xz(*p1)
                d = math.hypot(b[0] - a[0], b[1] - a[1]) or 1e-9
                out.append(b)
                heading = ((b[0] - a[0]) / d, (b[1] - a[1]) / d)
                total += d * SCALE
            cur, prev_id = tuple(pts[-1]), g["id"]
        return out

    ramp_cells = {}
    ramp_deck = {}
    for wid, air in RAMP_AIR.items():
        f = BY_ID[wid]
        core = [xz(*q) for q in f["points"]]
        h0 = (core[0][0] - core[1][0], core[0][1] - core[1][1])
        h1 = (core[-1][0] - core[-2][0], core[-1][1] - core[-2][1])
        n0, n1 = math.hypot(*h0) or 1, math.hypot(*h1) or 1
        back = grow(tuple(f["points"][0]), wid, (h0[0] / n0, h0[1] / n0))
        fwd = grow(tuple(f["points"][-1]), wid, (h1[0] / n1, h1[1] / n1))
        poly = back[::-1] + core + fwd
        R = resample(poly, False)
        lanes = int(f["tags"].get("lanes", "1"))
        half = m(3.0 + 1.8 * lanes)                 # 1 lane 9.6 m, 2 lanes 13.2 m over the parapets
        high = [lapmap.get((math.floor(x), math.floor(z))) is not None for x, z in R]
        if not any(high):
            continue
        hcols = [(math.floor(x), math.floor(z)) for (x, z), h in zip(R, high) if h]
        road = max([flat_y[c] for c in hcols if c in flat] or [model_top(c) for c in hcols])   # the race road under it
        top = road + air + 2
        # distance along to the nearest high sample, both ways
        far = [1e9] * len(R)
        last = None
        for k in range(len(R)):
            if high[k]:
                last = k
            if last is not None:
                far[k] = min(far[k], (k - last) * 0.5 / SCALE)
        last = None
        for k in range(len(R) - 1, -1, -1):
            if high[k]:
                last = k
            if last is not None:
                far[k] = min(far[k], (last - k) * 0.5 / SCALE)
        dy = [max(land_top((math.floor(x), math.floor(z))) + 1, round(top - far[k] / m(RAMP_GRADE)))
              for k, (x, z) in enumerate(R)]
        # the deck: columns across each sample, each taking its nearest sample's height
        best = {}
        for k, (x, z) in enumerate(R):
            a = R[max(0, k - 2)]
            b = R[min(len(R) - 1, k + 2)]
            L_ = math.hypot(b[0] - a[0], b[1] - a[1]) or 1
            nx, nz = -(b[1] - a[1]) / L_, (b[0] - a[0]) / L_
            o = -half
            while o <= half:
                c = (math.floor(x + nx * o), math.floor(z + nz * o))
                if abs(o) < best.get(c, (99,))[0]:
                    best[c] = (abs(o), k)
                o += 0.5
        clipped = 0
        for c, (o, k) in best.items():
            y = dy[k]
            if c in buildings:
                continue
            if c in flat and y < flat_y[c] + 7:    # never lower than 5 of air over the corridor
                clipped += 1
                continue
            g = land_top(c)
            if c not in flat and y - 2 - g < RIDE_AIR:    # low approach: a solid embankment, no slot to ride into
                for yy in range(g, y - 1):
                    ramp_cells.setdefault((c[0], yy, c[1]), "smooth_stone")
            ramp_deck[(c[0], y, c[1])] = "gray_concrete"
            ramp_deck[(c[0], y - 1, c[1])] = "light_gray_concrete"
            if o > half - 1:
                ramp_deck[(c[0], y + 1, c[1])] = "light_gray_concrete"      # parapet
        # piers: a bent across the deck every PIER_EVERY metres, off the corridor
        step = int(m(PIER_EVERY) / 0.5) or 1
        for k in range(0, len(R), step):
            x, z = R[k]
            if dy[k] - 2 - land_top((math.floor(x), math.floor(z))) < RIDE_AIR:
                continue
            a = R[max(0, k - 2)]
            b = R[min(len(R) - 1, k + 2)]
            L_ = math.hypot(b[0] - a[0], b[1] - a[1]) or 1
            nx, nz = -(b[1] - a[1]) / L_, (b[0] - a[0]) / L_
            o = -(half - 1.5)
            while o <= half - 1.5:
                c = (math.floor(x + nx * o), math.floor(z + nz * o))
                if (c not in buildings and c not in flat
                        and not any((c[0] + p, c[1] + q) in flat for p in (-1, 0, 1) for q in (-1, 0, 1))):
                    for yy in range(land_top(c), dy[k] - 1):
                        ramp_cells[(c[0], yy, c[1])] = "light_gray_concrete"
                o += 0.5
        deck_info.append((wid, road, top, len([c for c in best if c in flat]), clipped, round(len(R) * 0.5 * SCALE)))
    ramp_cells.update(ramp_deck)
    for (x, y, z), b in ramp_cells.items():
        put(x, y, z, b)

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
    plan.carve = {}
    plan.open_air = []
    plan.fill = {}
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
        print("decks (way, road y, deck y, columns under[, clipped, length m])", deck_info)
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
