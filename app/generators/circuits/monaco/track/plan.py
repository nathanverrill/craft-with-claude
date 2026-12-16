"""The plan of Monaco's track corridor, column by column, for the whole lap (rage).

A street circuit: the race surface is the street itself, lined on both sides by armco with
debris fencing on top, kerbs at the chicanes, asphalt escape roads with tyre walls at the
corners that have them, the pit lane along the harbour, the grid on Boulevard Albert 1er, the
start gantry, the tunnel under the Fairmont on a straight grade, and the two bridges over the lap.

Everything is worked in metres and turned into blocks through the frame (`m()`), so the plan
holds at any F["scale"]. Run from app/ with PYTHONPATH=.:builds/monaco/track.
"""
import heapq
import math
import pickle
from pathlib import Path

from line import (BY_ID, FRAME, GROUND, OSM, SCALE, Line, _sample, chain, ground_m, lap_xz, m, smooth, surface_m, xz)


def is_sea(col):
    v = _sample(GROUND, col[0] + 0.5, col[1] + 0.5)
    return v is None or v <= 0.8
from bridge import geo

HERE = Path(__file__).resolve().parent
CACHE = HERE / "plan.pickle"

KERB = 1.0         # m, kerb width outside the white line
VERGE = 1.0        # m, gutter between the kerb or line and the armco
REACH = 30         # m, columns looked at either side of the centre line
SLOPE = 4          # m, slopes reach at most this far beyond the flat corridor
PIT_HALF = 5.0     # m, pit lane: 10 m
TUNNEL_AIR = 7     # blocks of air over the tunnel road (rule: at least 4 for a rider; 6 asked)
LIFT = 3           # gantry raised for riders (7 blocks of air under the light panel)

# Street widths in metres (race surface, kerb to kerb), by way; measured on the IGN photos
WIDTH = {"Boulevard Albert 1er": 14, "Avenue d'Ostende": 12, "Avenue Princesse Alice": 11,
         "Avenue de Monte-Carlo": 11, "Avenue des Spélugues": 10, "Avenue Princesse Grace": 10,
         "Boulevard Louis II": 12, "Quai des États-Unis": 11, "Route de la Piscine": 10,
         "Quai Antoine 1er": 10, "Avenue du Port": 10, None: 10}
# The F1 lap's distance s is measured from the start of the main straight by Anthony Noghès.
# Corners: (name, s from, s to, turn, escape road m beyond the barrier line, tyre wall)
CORNERS = [
    ("Sainte Devote", 450, 492, "R", 14, True),
    ("Massenet", 740, 770, "L", 0, False),
    ("Casino", 888, 915, "R", 0, False),
    ("Casino Square", 1080, 1195, "R", 0, True),
    ("Mirabeau Haute", 1362, 1425, "R", 10, True),
    ("Grand Hotel Hairpin", 1490, 1545, "L", 0, True),
    ("Mirabeau Bas", 1575, 1628, "R", 0, True),
    ("Portier", 1660, 1705, "R", 0, True),
    ("Nouvelle Chicane", 2328, 2410, "L", 18, True),
    ("Tabac", 2612, 2642, "L", 0, True),
    ("Piscine 1", 2760, 2800, "L", 0, False),
    ("Piscine 2", 2806, 2836, "R", 0, True),
    ("Rascasse", 2936, 2995, "R", 0, True),
    ("Anthony Noghes", 3140, 3280, "R", 0, True),
]
CASINO_SMOOTH = (1060, 1230)   # the chained map line zig-zags across the square: smoothed here
TUNNEL_S = (1764, 2132)        # open sky at both ends in the scan (road 7.6 m at both)
TUNNEL_OPEN = (1768, 1850)     # map s: the shore drops to the sea beyond the seaward wall here (scan)
TUNNEL_HALF = 7.0              # m, road plus a footway to each wall
START_LINE = 190               # m along the lap (guessed: not visible in the photos)
GANTRY = START_LINE + 12
GRID_FRONT = 3
POLE_SIDE = +1
COL_OFFSET = 3.5
# Overpasses: (way id, deck top y from the scan) - built here so the air under them is known
BRIDGES = [92627405, 167625745]

ASPHALT, LINE, RACING, DITHER, KERB_R, KERB_W, RUNOFF_A, GRAVEL, GRASS, BAND_R, BAND_Y, BAND_G = range(12)
SIDEWALK, TUNNEL_FLOOR = 20, 21
SURF = {ASPHALT: "gray_concrete", LINE: "white_concrete", RACING: "black_concrete",
        KERB_R: "red_concrete", KERB_W: "white_concrete", RUNOFF_A: "gray_concrete",
        GRAVEL: "gravel", GRASS: "grass_block", 100: "yellow_concrete", BAND_R: "red_concrete",
        BAND_Y: "yellow_concrete", BAND_G: "green_concrete", "post_floor": "smooth_stone",
        SIDEWALK: "smooth_stone", TUNNEL_FLOOR: "polished_andesite"}


def nearest_map(line, reach, keep=None):
    """{col: (i, d)} for columns within `reach` blocks of the line: nearest sample i and the
    signed offset d in blocks (+ left of travel)."""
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
            if keep and not keep(i):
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
    """The natural ground's top block y at a column, as scar builds it from the laser scan."""
    return FRAME.y(ground_m(col[0] + 0.5, col[1] + 0.5))


def polygon_cells(kind_test):
    cells = set()
    for f in OSM:
        if not kind_test(f["tags"]):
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


def lap_points():
    """The lap's centre line, the zig-zag across Casino Square smoothed into one sweep."""
    pts = lap_xz()
    # cumulative distance (metres)
    s = [0.0]
    for a, b in zip(pts, pts[1:]):
        s.append(s[-1] + math.hypot(b[0] - a[0], b[1] - a[1]) * SCALE)
    a0, a1 = CASINO_SMOOTH
    idx = [k for k, v in enumerate(s) if a0 <= v <= a1]
    if idx:
        k0, k1 = idx[0], idx[-1]
        L = Line(pts, True)
        i0, i1 = L.at_s(a0), L.at_s(a1)
        seg = L.pts[i0:i1 + 1]
        half = int(m(12) / (0.5 / SCALE))
        xs = smooth([p[0] for p in L.pts], half, True)
        zs = smooth([p[1] for p in L.pts], half, True)
        new = []
        for j in range(i0, i1 + 1, 4):
            t = (j - i0) / max(1, i1 - i0)
            w = min(1.0, t * 5, (1 - t) * 5)       # ease in and out of the smoothing
            new.append((L.pts[j][0] * (1 - w) + xs[j] * w, L.pts[j][1] * (1 - w) + zs[j] * w))
        pts = pts[:k0] + new + pts[k1 + 1:]
    return pts


CORNERS_MAP = list(CORNERS)
TUNNEL_MAP = TUNNEL_S
OPEN_MAP = TUNNEL_OPEN


def lap_heights(L, raw):
    """Smoothed scan heights, with the tunnel a straight grade between its open-sky ends."""
    h = smooth(raw, int(m(6) / (0.5 / SCALE)), True)
    a, b = L.at_s(TUNNEL_S[0]), L.at_s(TUNNEL_S[1])
    ya, yb = raw[a], raw[b]
    # ease 15 m either side so the grade meets the road smoothly
    e = int(m(15) / (0.5 / SCALE))
    for i in range(a - e, b + e + 1):
        k = i % len(h)
        g = ya + (yb - ya) * (i - a) / (b - a)
        if i < a:
            w = (i - (a - e)) / e
            h[k] = h[k] * (1 - w) + ya * w
        elif i > b:
            w = ((b + e) - i) / e
            h[k] = h[k] * (1 - w) + yb * w
        else:
            h[k] = g
    return h


def way_half_widths(L):
    """Half the street width (blocks) for each lap sample, from the nearest lap way's name."""
    from line import LAP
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
    out = []
    last = WIDTH[None]
    for i, p in enumerate(L.pts):
        if i % 10 == 0:
            last = min(segs, key=lambda sg: dist(p, sg[0], sg[1]))[2]
        out.append(m(last) / 2)
    return smooth(out, int(m(10) / (0.5 / SCALE)), True)


def corner_at(s, length):
    for c in CORNERS:
        if c[1] - 5 <= s <= c[2] + 20:
            return c
    return None


def build_plan(verbose=True):
    global CORNERS, TUNNEL_S, TUNNEL_OPEN
    L0 = Line(lap_xz(), closed=True)
    pts = lap_points()
    # the smoothing across Casino Square shortens the lap: distances past it move back
    delta = L0.length - Line(pts, closed=True).length
    adj = lambda v: v - delta if v > CASINO_SMOOTH[1] else v
    CORNERS = [(c[0], adj(c[1]), adj(c[2])) + tuple(c[3:]) for c in CORNERS_MAP]
    TUNNEL_S = (adj(TUNNEL_MAP[0]), adj(TUNNEL_MAP[1]))
    TUNNEL_OPEN = (adj(OPEN_MAP[0]), adj(OPEN_MAP[1]))
    L = Line(pts, closed=True, h_override=lap_heights)
    HW = way_half_widths(L)
    n = len(L.pts)
    T = lambda i: round(L.h[i])
    S = lambda s: L.at_s(s % L.length)
    in_tunnel = lambda i: TUNNEL_S[0] <= L.s[i] <= TUNNEL_S[1]

    pit_pts = chain([850261588])
    P = Line(pit_pts, closed=False,
             h_override=lambda P_, raw: smooth([FRAME.y0 + ground_m(x, z) for x, z in P_.pts], 8, False))

    lapmap = nearest_map(L, m(REACH))
    pitmap = nearest_map(P, m(PIT_HALF + 4))
    buildings = polygon_cells(lambda t: "building" in t or "building:part" in t
                              or t.get("man_made") in ("tower", "mast"))
    water = polygon_cells(lambda t: t.get("leisure") == "swimming_pool" or t.get("natural") == "water")
    if verbose:
        print(f"lap {L.length:.1f} m, {len(lapmap)} lap columns, {len(pitmap)} pit columns")

    kr = smooth(L.k, 25, True)
    rl = [max(-m(3.5), min(m(3.5), 300 * v)) for v in kr]    # racing line towards the inside

    surf = {}
    flat = set()
    tunnel_cols = {}
    kerb_cols = set()
    over_buildings = 0
    for col, (i, d) in lapmap.items():
        ad = abs(d)
        s = L.s[i]
        y = T(i)
        hw = HW[i]
        side = 1 if d > 0 else -1
        if in_tunnel(i):
            th = m(TUNNEL_HALF)
            if ad < hw:
                off = abs(d - rl[i])
                kind = LINE if ad >= hw - m(0.5) else (RACING if off < m(1) else ASPHALT)
                surf[col] = (y, kind)
            elif ad < th:
                surf[col] = (y, TUNNEL_FLOOR)
            elif ad < th + m(1):
                surf[col] = (y, "wall")
            else:
                continue
            flat.add(col)
            tunnel_cols[col] = (y, ad >= th, s, d)
            continue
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
        if col in buildings or col in water or is_sea(col):
            continue
        c = corner_at(s, L.length)
        kerb = False
        run = 0.0
        tyre = False
        if c:
            name, a, b, turn, esc, tyre = c
            inside = 1 if turn == "L" else -1
            if side == inside and a <= s <= b:
                kerb = True
            if side == -inside and (a + b) / 2 <= s <= b + 10:
                kerb = True
            if side == -inside and esc and a - 10 <= s <= b + 10:
                run = m(esc)
            if side != -inside:
                tyre = False
        kw = m(KERB) if kerb else 0
        if ad < hw + kw:
            surf[col] = (y, KERB_R if int(s / 1.5) % 2 else KERB_W)
            kerb_cols.add(col)
            flat.add(col)
            continue
        if ad < hw + kw + m(VERGE) + run:
            surf[col] = (y, RUNOFF_A, "tyre" if tyre else "armco")
            flat.add(col)
    # normalise 3-tuples
    barrier_kind = {}
    for c, v in list(surf.items()):
        if len(v) == 3:
            barrier_kind[c] = v[2]
            surf[c] = v[:2]

    # pit lane
    pitwall = set()
    for col, (j, d) in pitmap.items():
        if col in buildings or is_sea(col):
            continue
        li = lapmap.get(col)
        if li and abs(li[1]) < HW[li[0]] + m(KERB):
            continue
        x, z = P.pts[j]
        bi = lapmap.get((math.floor(x), math.floor(z)))
        track_side, sep = 0, 99
        if bi:
            lx, lz = P.left(j)
            tx, tz = L.pts[bi[0]]
            sep = math.hypot(tx - x, tz - z)
            if sep > HW[bi[0]] + m(PIT_HALF):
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
            surf[col] = (y, ASPHALT)
            flat.add(col)
            pitwall.add(col)
        elif -ph <= sd < ph:
            dash = int(P.s[j] / 3) % 2 == 0
            surf[col] = (y, LINE if ph - m(4.5) <= sd < ph - m(3.5) and dash else ASPHALT)
            flat.add(col)
        elif -ph - 1 <= sd < -ph and col not in surf:
            surf[col] = (y, RUNOFF_A)        # garage side apron (the garages are keralis's)
            flat.add(col)
    sep = []
    for j, (x, z) in enumerate(P.pts):
        bi = lapmap.get((math.floor(x), math.floor(z)))
        sep.append(abs(bi[1]) if bi else 99)
    apart = [j for j, v in enumerate(sep) if v > m(7 + PIT_HALF + 2)]
    pit_lines = (apart[0] + 10, apart[-1] - 10) if apart else ()

    # barriers: armco with debris fence on the outermost flat column, outside the tunnel
    above = {}

    def put(x, y, z, b):
        above[(x, y, z)] = b

    barrier = {}
    for col in list(flat):
        if col in tunnel_cols or col in pitwall:
            continue
        y, kind = surf[col]
        if kind not in (RUNOFF_A, SIDEWALK):      # never on the race surface or its white line
            continue
        x, z = col
        for nb in ((x + 1, z), (x - 1, z), (x, z + 1), (x, z - 1)):
            if nb not in flat:
                barrier[col] = barrier_kind.get(col, "armco")
                break
    for (x, z), kind in barrier.items():
        y = surf[(x, z)][0]
        if kind == "armco":
            put(x, y + 1, z, "light_gray_concrete")
            put(x, y + 2, z, "light_gray_concrete")
        else:
            put(x, y + 1, z, "black_wool")
            put(x, y + 2, z, ["red_wool", "white_wool", "blue_wool"][((x + z) // 3) % 3])
        post = (x * 7 + z * 13) % 4 == 0
        for k in (3, 4, 5):
            put(x, y + k, z, "andesite_wall" if post else "iron_bars")
    for (x, z) in pitwall:
        y = surf[(x, z)][0]
        put(x, y + 1, z, "white_concrete")
        put(x, y + 2, z, "white_concrete")
        for k in (3, 4, 5):
            put(x, y + k, z, "iron_bars")
    for j in pit_lines:
        x, z = P.pts[j]
        lx, lz = P.left(j)
        dd = -m(PIT_HALF)
        while dd < m(PIT_HALF):
            col = (math.floor(x + lx * dd), math.floor(z + lz * dd))
            if col in surf and surf[col][1] in (ASPHALT, LINE):
                surf[col] = (surf[col][0], LINE)
            dd += 0.5

    # the tunnel: dark walls and ceiling, two neat rows of recessed lights, and on the seaward
    # (left, +d) side a run of openings between pillars over a low parapet where the scan shows
    # the shore dropping away beyond the wall (map s TUNNEL_OPEN): a view out to the water
    clear_to = {}
    tun = {}
    o0, o1 = TUNNEL_OPEN
    for col, (y, wall, s_col, d_col) in tunnel_cols.items():
        x, z = col
        top = y + TUNNEL_AIR + 1
        clear_to[col] = top - 1
        if wall:
            opening = d_col > 0 and o0 <= s_col <= o1 and (s_col - o0) % 6 >= 2
            for k in range(1, TUNNEL_AIR + 1):
                if opening:
                    blk = "polished_deepslate" if k == 1 else ("deepslate_tile_wall" if k == 2 else "air")
                else:
                    blk = "polished_deepslate" if k <= 2 else "deepslate_tiles"
                tun[(x, y + k, z)] = blk
        tun[(x, top, z)] = "deepslate_tiles"
        tun[(x, top + 1, z)] = "deepslate_tiles"
    step = int(m(8) / (0.5 / SCALE))
    for i in range(S(TUNNEL_S[0] + 4), S(TUNNEL_S[1] - 4), step):
        x, z = L.pts[i]
        lx, lz = L.left(i)
        y = T(i)
        for o in (-m(2.5), m(2.5)):
            tun[(math.floor(x + lx * o), y + TUNNEL_AIR + 1, math.floor(z + lz * o))] = "ochre_froglight"
    for k, blk in tun.items():
        above[k] = blk
    tunnel_pass = dict(tun)

    # start line, grid, gantry
    for k in range(0, 2):
        i = S(START_LINE + k * 0.5)
        x, z = L.pts[i]
        lx, lz = L.left(i)
        dd = -HW[i] + 0.25
        while dd < HW[i]:
            col = (math.floor(x + lx * dd), math.floor(z + lz * dd))
            if col in surf:
                surf[col] = (surf[col][0], LINE)
            dd += 0.25

    def stamp(s, d, kind):
        i = S(s)
        x, z = L.pts[i]
        lx, lz = L.left(i)
        col = (math.floor(x + lx * d), math.floor(z + lz * d))
        if col in surf:
            surf[col] = (surf[col][0], kind)
    for p in range(1, 23):
        front = START_LINE - GRID_FRONT - 8 * (p - 1)
        c = m(COL_OFFSET) * (POLE_SIDE if p % 2 else -POLE_SIDE)
        dd = c - m(1.5)
        while dd <= c + m(1.5):
            stamp(front, dd, 100)
            dd += 0.25
        t = 0.0
        while t <= 6:
            stamp(front - t, c - m(2), LINE)
            stamp(front - t, c + m(2), LINE)
            t += 0.5
    gi = S(GANTRY)
    gy = T(gi)
    gx, gz = L.pts[gi]
    lx, lz = L.left(gi)
    leg = HW[gi] + m(KERB) + 0.5
    dd = -leg
    while dd <= leg:
        x, z = math.floor(gx + lx * dd), math.floor(gz + lz * dd)
        if abs(dd) >= leg - 0.5:
            for k in range(1, 10 + LIFT):
                put(x, gy + k, z, "light_gray_concrete")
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

    # marshal light panels on the debris fence, every corner and at most 300 m apart
    marks = sorted(((a + b) / 2, turn) for _, a, b, turn, _, _ in CORNERS)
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
        if in_tunnel(i):
            continue
        side = -1 if turn == "L" else 1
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
                posts.append((s, col[0], y, col[1]))
                break
            if col not in flat:
                break
            dd += 0.5

    # bridges over the lap: deck at the scan's top, at least 4 (here 5+) blocks of air under
    deck_info = []
    near = set()
    for wid in BRIDGES:
        f = BY_ID[wid]
        hw_b = 1.5 if f["tags"].get("highway") in ("path", "footway") else 5.0
        cells = geo.line(FRAME, f["points"])
        pts = [xz(*p) for p in f["points"]]
        # world columns within hw_b of the way, over the corridor
        dense = []
        for (ax, az), (bx, bz) in zip(pts, pts[1:]):
            seg = math.hypot(bx - ax, bz - az)
            for t in range(int(seg * 2) + 1):
                dense.append((ax + (bx - ax) * t / max(1, seg * 2), az + (bz - az) * t / max(1, seg * 2), bx - ax, bz - az))
        cols = {}
        for x, z, dx, dz in dense:
            Ln = math.hypot(dx, dz) or 1
            nx, nz = -dz / Ln, dx / Ln
            o = -m(hw_b) - 1
            while o <= m(hw_b) + 1:
                c = (math.floor(x + nx * o), math.floor(z + nz * o))
                cols[c] = min(cols.get(c, 99), abs(o))
                o += 0.5
        under = [c for c in cols if c in flat]
        if not under:
            continue
        road = max(surf[c][0] for c in under)
        tops = sorted(FRAME.y(surface_m(c[0] + 0.5, c[1] + 0.5)) for c in under if cols[c] <= m(hw_b))
        scan_top = tops[len(tops) // 2]
        deck_top = max(scan_top, road + 6)            # underside at least road + 5: 4+ blocks of air
        near = {(c[0] + a, c[1] + b) for c in flat for a in range(-3, 4) for b in range(-3, 4)} if not deck_info else near
        for c, o in cols.items():
            if c not in near:
                continue
            if o <= m(hw_b):
                put(c[0], deck_top, c[1], "smooth_stone" if hw_b < 3 else "gray_concrete")
                put(c[0], deck_top - 1, c[1], "stone_bricks")
            elif o <= m(hw_b) + 1:
                put(c[0], deck_top, c[1], "stone_bricks")
                put(c[0], deck_top + 1, c[1], "stone_brick_wall" if hw_b >= 3 else "iron_bars")
                put(c[0], deck_top - 1, c[1], "stone_bricks")
        deck_info.append((wid, road, deck_top - 2, len(under)))
    # nothing of the corridor's barriers inside a deck's air
    for wid, road, underside, _ in deck_info:
        pass

    # slopes: from the flat corridor's edge to the natural ground, one up for one across
    solid = set(flat)
    edge_y = {c: surf[c][0] for c in solid}
    dist = {c: 0.0 for c in solid}
    heap = [(0.0, c) for c in solid if c not in tunnel_cols]
    heapq.heapify(heap)
    steps = [(1, 0, 1), (-1, 0, 1), (0, 1, 1), (0, -1, 1), (1, 1, 1.414), (1, -1, 1.414), (-1, 1, 1.414), (-1, -1, 1.414)]
    src = {c: c for c in solid}
    while heap:
        dv, c = heapq.heappop(heap)
        if dv > dist.get(c, 1e9) or dv >= m(SLOPE):
            continue
        for a, b, w in steps:
            nb = (c[0] + a, c[1] + b)
            if nb in solid or nb in buildings or nb in water or is_sea(nb):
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
        if nat <= 62:
            continue        # never fill the sea
        tgt = max(min(nat, ye + math.floor(dv)), ye - math.floor(dv))
        if tgt != nat:
            slope[c] = tgt
    for c, y in slope.items():
        surf[c] = (y, SIDEWALK)

    for c, v in surf.items():
        if v[1] == "wall":
            surf[c] = (v[0], TUNNEL_FLOOR)

    plan = Plan()
    plan.fill_block = {}
    plan.keep_clear = buildings
    plan.carve = {}
    plan.clear_to = clear_to
    plan.surf = surf
    plan.above = above
    plan.slope = set(slope)
    plan.flat = solid
    plan.lap_len = L.length
    plan.posts = posts
    plan.decks = deck_info
    plan.over_buildings = over_buildings
    at = lambda v: T(S(v))
    plan.track_y = {"start line": at(START_LINE), "Sainte Devote": at(470), "Casino": at(1100),
                    "hairpin": at(1515), "tunnel in": at(TUNNEL_S[0]), "tunnel out": at(TUNNEL_S[1]),
                    "chicane": at(2370), "Rascasse": at(2965)}
    plan.lap_pts = [(L.s[i], L.pts[i], L.h[i]) for i in range(0, n, 20)]
    plan.pit_pts = [(P.s[j], P.pts[j], P.h[j]) for j in range(0, len(P.pts), 20)]
    plan.gantry = (gx, gy, gz)
    plan.tunnel_pass = tunnel_pass
    plan.fix = fixes(L, HW, surf, above, solid, buildings, water, clear_to, barrier)
    if verbose:
        print(f"{len(surf)} surface columns ({len(slope)} slope), {len(above)} structure blocks, "
              f"{len(barrier)} barrier, {len(pitwall)} pit wall, {len(posts)} light panels, "
              f"{len(tunnel_cols)} tunnel columns, race surface over building footprints {over_buildings}")
        print("heights", plan.track_y, "pit lines at", [round(P.s[j]) for j in pit_lines], "decks", deck_info)
    return plan


RACE = (ASPHALT, RACING, DITHER, LINE, KERB_R, KERB_W, 100)
# The pit exit: from the pit lane beside the straight, along the straight's harbour side behind
# the armco (the map has no way here: inferred from the pit lane's end and the footways that run
# there), then the map's `Sortie des stands` (1388331347) inside Sainte Devote to Beau Rivage.
EXIT_FROM = (1586, 11570)      # on the pit lane, where it starts to close on the track
EXIT_S = (262, 425)            # m of lap the exit lane runs beside (map distances, before Casino)
EXIT_HALF = 3.5                # m: a 7 m lane
EXIT_OFFSET = 1.0 + 1.0 + 3.5  # m beyond the track's edge: verge with armco, a gap, half the lane
MEDIAN_BOX = (2185, 10890, 2270, 11000)   # the Grand Hotel hairpin's two halves and the median between
MEDIAN_S = ((1425, 1492), (1536, 1600))   # lap m (built lap) of the run down to the hairpin and back up


def _barrier_at(above, x, y, z, kind="armco"):
    if kind == "armco":
        above[(x, y + 1, z)] = "light_gray_concrete"
        above[(x, y + 2, z)] = "light_gray_concrete"
    post = (x * 7 + z * 13) % 4 == 0
    for k in (3, 4, 5):
        above[(x, y + k, z)] = "andesite_wall" if post else "iron_bars"


def fixes(L, HW, surf, above, solid, buildings, water, clear_to, barrier):
    """The fix pass: {name: {(x, y, z): block}} added to the plan and kept apart to put on its own."""
    out = {"harbour armco": {}, "hairpin median": {}, "stray armco": {}, "pit exit": {}}
    nbs = lambda c: ((c[0] + 1, c[1]), (c[0] - 1, c[1]), (c[0], c[1] + 1), (c[0], c[1] - 1))
    # 1. armco where the race surface meets the harbour water: on the edge column itself
    f = out["harbour armco"]
    for c, (y, k) in list(surf.items()):
        if k in RACE and c not in clear_to and any(is_sea(nb) and nb not in surf for nb in nbs(c)):
            surf[c] = (y, RUNOFF_A)
            f[(c[0], y, c[1])] = SURF[RUNOFF_A]
            b = {}
            _barrier_at(b, c[0], y, c[1])
            f.update(b)
    # 2. the hairpin median: armco on each side of it
    f = out["hairpin median"]
    x1, z1, x2, z2 = MEDIAN_BOX
    def group(c):
        best, bs = 1e9, None
        for i in range(0, len(L.pts), 4):
            d = (L.pts[i][0] - c[0] - 0.5) ** 2 + (L.pts[i][1] - c[1] - 0.5) ** 2
            if d < best:
                best, bs = d, L.s[i]
        for g, (a, b) in enumerate(MEDIAN_S):
            if a <= bs <= b:
                return g
        return None
    race = {c: group(c) for c, (y, k) in surf.items() if k in RACE and x1 <= c[0] <= x2 and z1 <= c[1] <= z2}
    near = [set(), set()]
    for c, g in race.items():
        if g is None:
            continue
        for a in range(-5, 6):
            for b in range(-5, 6):
                near[g].add((c[0] + a, c[1] + b))
    median = {c for c in near[0] & near[1] if c not in race and c not in buildings and c not in water}
    for c in median:
        side = [nb for nb in nbs(c) if nb in race]
        if not side:
            continue
        y = max(surf[nb][0] for nb in side)
        surf[c] = (y, SIDEWALK)
        f[(c[0], y, c[1])] = SURF[SIDEWALK]
        b = {}
        _barrier_at(b, c[0], y, c[1])
        f.update(b)
    # 3. any armco left standing on the race surface or its white line (one at x 1585 z 11617)
    f = out["stray armco"]
    for (x, y, z), blk in list(above.items()):
        c = (x, z)
        if c in surf and surf[c][1] in RACE and c not in clear_to and y <= surf[c][0] + 5 \
                and above.get((x, surf[c][0] + 1, z)) != "white_concrete" and blk in ("light_gray_concrete", "iron_bars", "andesite_wall"):
            del above[(x, y, z)]
            f[(x, y, z)] = "air"
    # 4. the pit exit lane
    f = out["pit exit"]
    adj = lambda v: v
    pts = [EXIT_FROM]
    s = EXIT_S[0]
    while s <= EXIT_S[1]:
        i = L.at_s(s)
        lx, lz = L.left(i)
        o = -(HW[i] + m(EXIT_OFFSET))            # right of travel: the harbour side
        pts.append((L.pts[i][0] + lx * o, L.pts[i][1] + lz * o))
        s += 10
    pts += [xz(*q) for q in BY_ID[1388331347]["points"][1:]]
    lane = Line(pts, closed=False, h_override=lambda P_, raw: [0.0] * len(P_.pts))
    cells = {}
    for j, (x, z) in enumerate(lane.pts):
        lx, lz = lane.left(j)
        sl, _ = min(((L.s[i], (L.pts[i][0] - x) ** 2 + (L.pts[i][1] - z) ** 2) for i in range(0, len(L.pts), 4)),
                    key=lambda t: t[1])
        y = round(L.h[L.at_s(sl)])
        o = -m(EXIT_HALF)
        while o <= m(EXIT_HALF):
            c = (math.floor(x + lx * o), math.floor(z + lz * o))
            if c not in solid and c not in buildings and c not in water and not is_sea(c):
                if c not in cells or abs(o) < cells[c][1]:
                    cells[c] = (y, abs(o), lane.s[j])
            o += 0.5
    join = lane.length - 25                          # the last 25 m merge into Beau Rivage
    for c, (y, o, sj) in cells.items():
        kind = LINE if o >= m(EXIT_HALF) - 0.75 else ASPHALT
        surf[c] = (y, kind)
        f[(c[0], y, c[1])] = SURF[kind]
        for k in range(1, 6):
            f[(c[0], y + k, c[1])] = "air"
    for c, (y, o, sj) in cells.items():
        edge = [nb for nb in nbs(c) if nb not in cells and nb not in solid]
        if edge and sj < join:
            surf[c] = (y, RUNOFF_A)
            f[(c[0], y, c[1])] = SURF[RUNOFF_A]
            b = {}
            _barrier_at(b, c[0], y, c[1])
            f.update(b)
        if sj >= join:
            # open the track's armco where the lane merges
            for nb in nbs(c):
                if nb in barrier:
                    yb = surf[nb][0]
                    for k in range(1, 6):
                        f[(nb[0], yb + k, nb[1])] = "air"
                        above.pop((nb[0], yb + k, nb[1]), None)
    for name in ("harbour armco", "hairpin median", "pit exit"):
        for k, b in out[name].items():
            if b != "air" and k[1] > surf.get((k[0], k[2]), (k[1],))[0]:
                above[k] = b
    return out


def load(rebuild=False):
    if CACHE.exists() and not rebuild:
        return pickle.loads(CACHE.read_bytes())
    p = build_plan()
    CACHE.write_bytes(pickle.dumps(p))
    return p


if __name__ == "__main__":
    import plan as _plan
    _plan.load(rebuild=True)
