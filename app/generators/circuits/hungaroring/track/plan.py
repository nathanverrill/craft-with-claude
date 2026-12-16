"""The plan of Hungaroring's track corridor, column by column, for the whole lap.

`build_plan()` returns a Plan: for each world column (x, z) the corridor touches,
the new top y and the blocks from the top down, and the structures above it.
Tiles are cut from it by tile.py. Run from app/ with PYTHONPATH=.:builds/hungaroring/track.
"""
import heapq
import math
import pickle
from pathlib import Path

from line import (BY_ID, FRAME, LAP, OSM, STEP, Line, chain, ground_m, lap, smooth, xz)
from bridge import geo

HERE = Path(__file__).resolve().parent
CACHE = HERE / "plan.pickle"

HALF = 7.5        # main straight half width (15 m); elsewhere each way's width tag
KERB = 2          # kerb width outside the line
VERGE = 12        # default distance from centre to the barrier
RUNOFF = 22       # outside of a corner: run-off to here
REACH = 40        # columns looked at either side of a centre line
SLOPE = 30        # slopes reach at most this far beyond the flat corridor
PIT_HALF = 6      # pit lane: 12 m

# (name, start s, end s, turns, outside run-off): for marshal posts; kerbs and run-off come from the photos
CORNERS = [   # lap distances from the curvature of the mapped lap (s 0 = the start of the main straight)
    ("Turn 1", 771, 868, "R", "asphalt"),
    ("Turn 2", 1253, 1404, "L", "gravel"),
    ("Turn 3", 1482, 1551, "R", "asphalt"),
    ("Turn 4", 1972, 2026, "L", "gravel"),
    ("Turn 5", 2162, 2320, "R", "gravel"),
    ("Turn 6", 2540, 2586, "R", "asphalt"),
    ("Turn 7", 2588, 2628, "L", "asphalt"),
    ("Turn 8", 2746, 2810, "L", "gravel"),
    ("Turn 9", 2864, 2958, "R", "gravel"),
    ("Turn 10", 3080, 3159, "L", "gravel"),
    ("Turn 11", 3248, 3352, "R", "gravel"),
    ("Turn 12", 3683, 3748, "R", "asphalt"),
    ("Turn 13", 3832, 3858, "L", "asphalt"),
    ("Turn 14", 3906, 4048, "L", "asphalt"),
]
START_LINE = 222.0    # just short of the gantry's shadow across the straight in the photo (s 236)
GANTRY = START_LINE + 8
# the figure of eight: the upper level (the run from Spoon into 130R) crosses over the lower
# (Degner to the hairpin) at about lap distance 5,096 m over 2,715 m
CROSS_UP = (5040, 5150)       # lap distances carried on the bridge and its approaches
CROSS_LOW = (2600, 2830)      # the lower run, held at its own ground under the bridge
DECK_Y = 112                  # the upper deck's surface
GRID_FRONT = 3        # pole's yellow line this far behind the start line
POLE_SIDE = +1        # +1 left of travel (outside of the right-hand La Source)
COL_OFFSET = 3.5      # grid column centres 7 m apart

ASPHALT, LINE, RACING, DITHER, KERB_R, KERB_W, RUNOFF_A, GRAVEL, GRASS, BAND_R, BAND_Y, BAND_G = range(12)
SURF = {ASPHALT: "gray_concrete", LINE: "white_concrete", RACING: "black_concrete",
        KERB_R: "red_concrete", KERB_W: "white_concrete", RUNOFF_A: "gray_concrete",
        GRAVEL: "gravel", GRASS: "grass_block", 100: "yellow_concrete", BAND_R: "red_concrete", BAND_Y: "yellow_concrete",
        BAND_G: "green_concrete", "post_floor": "smooth_stone"}


def nearest_map(line, reach, keep=None):
    """{col: (i, d)} for columns within `reach` of the line: nearest sample i and the
    signed offset d (+ left of travel). `keep(i)` limits the samples looked at."""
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
    # refine: true nearest sample among neighbours, and fill gaps on the outside of bends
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
        d = (px - x) * lx + (pz - z) * lz
        return bi, d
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
    """The natural ground's top block y at a column, as scar builds it from the data."""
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


def corner_at(s):
    for c in CORNERS:
        if c[1] - 5 <= s <= c[2] + 20:
            return c
    return None


PHOTO_CLASS = {}
PHOTO_REACH = 34


def photo_classes(cols):
    """Reduced photo class per column: A asphalt, G gravel, R red, Y yellow, P painted green,
    O orange (kerb), L white line, N grass or trees. Gravel is a bright area, a line a thin one."""
    import photo
    raw = {}
    for c in cols:
        k = photo.classify(photo.rgb(*c))
        raw[c] = {"red": "R", "yellow": "Y", "paint_green": "P", "white": "W", "asphalt": "A", "dark": "A",
                  "gravel": "A", "gravel_light": "A", "grass": "N", "tree": "N", "other": "O", None: "N"}[k]
    out = {}
    for (x, z), k in raw.items():
        if k == "W":
            # Esri's summer photos: a broad white patch is pale asphalt run-off, a thin one a line
            n = sum(raw.get((x + a, z + b)) == "W" for a in (-2, 0, 2) for b in (-2, 0, 2))
            k = "A" if n >= 6 else "L"
        out[(x, z)] = k
    # majority over 3 x 3 for the broad classes, so specks of shadow or a parked car go
    sm = {}
    for (x, z), k in out.items():
        if k in ("A", "G", "N"):
            cnt = {}
            for a in (-1, 0, 1):
                for b in (-1, 0, 1):
                    v = out.get((x + a, z + b))
                    if v in ("A", "G", "N"):
                        cnt[v] = cnt.get(v, 0) + 1
            k = max(cnt, key=cnt.get)
        sm[(x, z)] = k
    return sm


def road_cells():
    """Columns of the map's other roads and paths (not raceways), 2 m either side of their lines."""
    out = set()
    for f in OSM:
        t = f["tags"]
        if "highway" in t and t["highway"] != "raceway" and f.get("points") and t.get("tunnel") != "yes":
            for x, z in geo.line(FRAME, f["points"]):
                for a in (-2, -1, 0, 1, 2):
                    for b in (-2, -1, 0, 1, 2):
                        out.add((x + a, z + b))
    return out


HW = []   # half width per lap sample


def photo_profile(L, lapmap, buildings):
    """{(i // 2, side): (kerb width, run-off reach |d|)} from the photographs, smoothed along the lap."""
    cols = [c for c, (i, d) in lapmap.items() if abs(d) <= PHOTO_REACH]
    PHOTO_CLASS.update(photo_classes(cols))
    roads = road_cells()
    n = len(L.pts)
    raw = {}
    for i in range(0, n, 2):
        x, z = L.pts[i]
        lx, lz = L.left(i)
        for side in (1, -1):
            seq = []
            d = HW[i]
            while d <= PHOTO_REACH:
                col = (math.floor(x + lx * d * side), math.floor(z + lz * d * side))
                k = "B" if col in buildings or col in roads else PHOTO_CLASS.get(col, "N")
                if d > 25 and k != "G":
                    k = "B"
                seq.append((d, k))
                d += 0.5
            kerb = any(k in ("R", "O") for dd, k in seq if dd < HW[i] + 2.5)
            # GSI blurs a red and white kerb to white: a white strip just outside the edge,
            # in a corner, is a kerb
            if not kerb and abs(L.k[i]) > 1 / 400:
                kerb = any(k == "L" for dd, k in seq if HW[i] + 0.5 <= dd < HW[i] + 2)
            kw = 0
            if kerb:
                kw = max(1, min(2, sum(1 for dd, k in seq if dd < HW[i] + 3 and k in ("R", "O", "L")) // 2))
            reach = HW[i]
            run_n = 0
            for dd, k in seq:
                if k in ("N", "B"):
                    run_n += 1
                    if run_n >= 3 or k == "B":
                        break
                else:
                    run_n = 0
                    reach = dd + 0.5
            raw[(i // 2, side)] = (kw, reach)
    m = n // 2 + (n % 2)
    out = {}
    for side in (1, -1):
        kws = [raw[(k, side)][0] for k in range(m)]
        rs = [raw[(k, side)][1] for k in range(m)]
        for k in range(m):
            win = [kws[(k + t) % m] for t in range(-3, 4)]       # +-3 m
            kw = sorted(win)[3]
            rw = sorted(rs[(k + t) % m] for t in range(-8, 9))[8]  # +-8 m median
            out[(k, side)] = (kw, rw if rw >= HW[k * 2 % n] + kw + 2 else 0)
    return out


def crossover_heights(raw):
    """The lap's heights, smoothed, with the figure of eight made to clear itself: the lower
    run at its own ground under the bridge (the data's bump there is the bridge itself), the
    upper run raised to the deck and back."""
    raw = list(raw)
    n = len(raw)
    i1, i2 = int(CROSS_LOW[0] / STEP), int(CROSS_LOW[1] / STEP)
    for i in range(i1, i2 + 1):
        t = (i - i1) / (i2 - i1)
        raw[i] = raw[i1] * (1 - t) + raw[i2] * t
    a, b = int(4990 / STEP), int(5150 / STEP)
    top0, top1 = int(5075 / STEP), int(5120 / STEP)
    for i in range(a, b + 1):
        if i < top0:
            t = (i - a) / (top0 - a)
            want = raw[a] * (1 - t) + DECK_Y * t
        elif i <= top1:
            want = DECK_Y
        else:
            t = (i - top1) / (b - top1)
            want = DECK_Y * (1 - t) + raw[b] * t
        raw[i] = want
    h = smooth(raw, 24, True)
    for i in range(int(5080 / STEP), int(5112 / STEP) + 1):
        h[i] = DECK_Y           # the deck itself stays level
    return h


def way_half_widths(L):
    """Half the `width` tag of the way each sample lies on (14 m where untagged)."""
    bounds = []
    s = 0.0
    for w in LAP:
        pts = chain([w])
        seg = sum(math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(pts, pts[1:]))
        width = float(BY_ID[w]["tags"].get("width", 14))
        bounds.append((s + seg, width / 2))
        s += seg
    out = []
    k = 0
    for si in L.s:
        while k < len(bounds) - 1 and si > bounds[k][0]:
            k += 1
        out.append(bounds[k][1])
    return smooth(out, 20, True)


def build_plan(verbose=True):
    L = Line(chain(LAP), closed=True)
    HW[:] = way_half_widths(L)
    pit_way = BY_ID[231417580]   # Bokszutca, the pit lane
    pit_pts = chain([pit_way["id"]])

    def pit_heights(raw):
        own = smooth(raw, 24, False)
        out = []
        for k, (x, z) in enumerate(P_pts[0]):
            # nearest lap height, so the pit lane meets the track at both ends
            bi = min(range(0, len(L.pts), 4), key=lambda i: (L.pts[i][0] - x) ** 2 + (L.pts[i][1] - z) ** 2)
            dist = math.hypot(L.pts[bi][0] - x, L.pts[bi][1] - z)
            w = min(1.0, max(0.0, (dist - 8) / 20))
            out.append(L.h[bi] * (1 - w) + own[k] * w)
        return smooth(out, 8, False)

    P_pts = [None]
    from line import resample
    P_pts[0] = resample(pit_pts, False)
    P = Line(pit_pts, closed=False, h_override=pit_heights)

    n_s = len(L.pts)
    up = set()   # no crossover at the Hungaroring
    lapmap = nearest_map(L, REACH, keep=lambda i: i not in up)
    upmap = {}
    pitmap = nearest_map(P, 24)
    buildings = polygon_cells(lambda t: "building" in t or "building:part" in t or t.get("leisure") == "bleachers"
                              or t.get("man_made") in ("tower", "mast"))   # zonex builds these
    shingle = polygon_cells(lambda t: t.get("natural") == "shingle")
    if verbose:
        print(f"lap {L.length:.1f} m, {len(lapmap)} lap columns, {len(pitmap)} pit columns, "
              f"{len(buildings)} building columns, {len(shingle)} gravel columns")

    T = lambda i: round(L.h[i])
    PT = lambda j: round(P.h[j])
    n = len(L.pts)
    # racing line: towards the inside of bends, anticipating them
    kr = smooth(L.k, 50, True)
    rl = [max(-4.5, min(4.5, 450 * v)) for v in kr]

    def corner_info(i, d):
        """(kerb?, run-off kind or None) for a lap sample and side."""
        s = L.s[i]
        side = 1 if d > 0 else -1
        kerb, run = False, None
        for name, a, b, turn, kind in CORNERS:
            inside = (1 if turn == "L" else -1)
            mid = (a + b) / 2
            if side == inside and a + 0.2 * (b - a) <= s <= a + 0.8 * (b - a):
                kerb = True
            if side == -inside and mid <= s <= b + 15:
                kerb = True
            if side == -inside and a - 35 <= s <= b + 65:
                # full width from a - 10 to b + 40, tapering over 25 m at each end
                t = min(1.0, (s - (a - 35)) / 25, ((b + 65) - s) / 25)
                width = VERGE + (RUNOFF - VERGE) * t
                if not run or width > run[1]:
                    run = (kind, width)
        return kerb, run

    surf = {}      # col -> (y, kind)
    flat = set()
    # 1. the lap: the racing surface from the data, everything beside it from the photographs
    prof = photo_profile(L, lapmap, buildings)
    for col, (i, d) in lapmap.items():
        if col in buildings:
            continue
        ad = abs(d)
        s = L.s[i]
        y = T(i)
        hw = HW[i]
        if ad < hw:
            if ad >= hw - 1:
                kind = LINE
            else:
                off = abs(d - rl[i])
                kind = RACING if off < 1.0 else (DITHER if off < 1.6 else ASPHALT)
            surf[col] = (y, kind)
            flat.add(col)
            continue
        side = 1 if d > 0 else -1
        kw, wrun = prof[(i // 2, side)]
        if ad < hw + kw:
            surf[col] = (y, KERB_R if int(s / 2) % 2 else KERB_W)
            flat.add(col)
            continue
        if ad < wrun:
            c = PHOTO_CLASS.get(col, "A")
            # in summer photos pale asphalt and gravel look alike: gravel only on the outside
            # of the corners known to have a gravel trap, asphalt run-off everywhere else
            cn = corner_at(s)
            if c in ("A", "G", "L", "O", "N") and cn and cn[4] == "gravel" and side == (1 if cn[3] == "R" else -1) \
                    and ad >= hw + kw + 3:
                c = "G"
            kind = {"A": RUNOFF_A, "G": GRAVEL, "R": BAND_R, "Y": BAND_Y, "P": BAND_G, "L": RUNOFF_A,
                    "O": RUNOFF_A, "N": RUNOFF_A}.get(c, RUNOFF_A)
            surf[col] = (y, kind)
            flat.add(col)
            continue
        if ad < VERGE:
            surf[col] = (y, GRASS)
            flat.add(col)

    # 1b. the figure of eight: the upper run on its embankment, and its deck over the lower track
    deck = {}
    fill_block = {}
    for col, (i, d) in upmap.items():
        if col in buildings:
            continue
        ad, hw, yu = abs(d), HW[i], T(i)
        if ad >= hw + 2:
            continue
        if ad < hw:
            off = abs(d - rl[i])
            kind = LINE if ad >= hw - 1 else (RACING if off < 1.0 else (DITHER if off < 1.6 else ASPHALT))
        else:
            kind = "parapet"
        low = surf.get(col)
        if low and low[0] <= yu - 4:
            # over the lower track: a deck slab on air
            if kind == "parapet":
                deck[(col[0], yu, col[1])] = "smooth_stone"
                deck[(col[0], yu + 1, col[1])] = "white_concrete"
                deck[(col[0], yu + 2, col[1])] = "iron_bars"
                deck[(col[0], yu + 3, col[1])] = "iron_bars"
            else:
                b = SURF[kind] if kind != DITHER else ("black_concrete" if (col[0] + col[1]) % 2 else "gray_concrete")
                deck[(col[0], yu, col[1])] = b
            deck[(col[0], yu - 1, col[1])] = "smooth_stone"
            continue
        if kind == "parapet":
            kind = GRASS
        surf[col] = (yu, kind)
        flat.add(col)
        fill_block[col] = "stone_bricks"   # the embankment and abutments
    deck_cols = {(x, z) for x, y, z in deck}

    # 2. the pit lane: asphalt, a line between fast and inner lane, wall on the track side
    pitwall = set()
    for col, (j, d) in pitmap.items():
        if col in buildings:
            continue
        li = lapmap.get(col)
        li = abs(li[1]) if li else 99
        if li < HALF:
            continue  # the track itself wins
        x, z = P.pts[j]
        # which side of the pit lane is the track on, and how far?
        bi = lapmap.get((math.floor(x), math.floor(z)))
        track_side, sep = 0, 99
        if bi:
            lx, lz = P.left(j)
            tx, tz = L.pts[bi[0]]
            dot = (tx - x) * lx + (tz - z) * lz
            sep = math.hypot(tx - x, tz - z)
            if sep > HALF + PIT_HALF:
                track_side = 1 if dot > 0 else -1
        y = PT(j)
        if not track_side:
            if abs(d) < PIT_HALF:
                surf[col] = (y, ASPHALT)
                flat.add(col)
            elif abs(d) < PIT_HALF + 3 and col not in surf:
                surf[col] = (y, GRASS)
                flat.add(col)
            continue
        sd = d * track_side
        w = min(PIT_HALF, sep - 8)          # the wall: 1 m clear of the track's white line
        if w <= sd < w + 1:
            surf[col] = (y, ASPHALT)
            flat.add(col)
            pitwall.add(col)
        elif w - 2 * PIT_HALF <= sd < w:
            dash = int(P.s[j] / 3) % 2 == 0
            surf[col] = (y, LINE if w - 4.5 <= sd < w - 3.5 and dash else ASPHALT)
            flat.add(col)
        elif w - 2 * PIT_HALF - 3 <= sd < w and col not in surf:
            surf[col] = (y, GRASS)
            flat.add(col)

    # pit entry and exit lines across the fast lane, where the lane parts from the track
    sep = []
    for j, (x, z) in enumerate(P.pts):
        bi = lapmap.get((math.floor(x), math.floor(z)))
        sep.append(abs(bi[1]) if bi else 99)
    apart = [j for j, v in enumerate(sep) if v > HALF + PIT_HALF + 2]
    pit_lines = (apart[0] + 10, apart[-1] - 10) if apart else ()

    # 3. barriers: the outer edge of the flat corridor
    def lap_d(col):
        v = lapmap.get(col)
        return abs(v[1]) if v else 99

    barrier = {}
    for col in list(flat):
        y, kind = surf[col]
        if kind not in (GRASS, RUNOFF_A, GRAVEL, BAND_R, BAND_Y, BAND_G, LINE) or col in pitwall:
            continue
        x, z = col
        for nb in ((x + 1, z), (x - 1, z), (x, z + 1), (x, z - 1)):
            if nb not in flat and nb not in buildings and lap_d(nb) >= lap_d(col) - 0.5:
                barrier[col] = "armco" if kind == GRASS else "tyre"
                break
    fence = set()
    for (x, z) in barrier:
        for nb in ((x + 1, z), (x - 1, z), (x, z + 1), (x, z - 1)):
            if nb not in flat and nb not in buildings:
                fence.add(nb)
    fence_y = {}
    for (x, z) in fence:
        ys = [surf[nb][0] for nb in ((x + 1, z), (x - 1, z), (x, z + 1), (x, z - 1)) if nb in barrier]
        fence_y[(x, z)] = max(ys)
        surf[(x, z)] = (max(ys), GRASS)

    # 4. structures above the surface
    above = {}   # (x, y, z) -> block
    above.update(deck)

    def put(x, y, z, b):
        above[(x, y, z)] = b

    for (x, z), kind in barrier.items():
        y = surf[(x, z)][0]
        if kind == "armco":
            put(x, y + 1, z, "light_gray_concrete")
            put(x, y + 2, z, "iron_bars")
        else:
            put(x, y + 1, z, "black_wool")
            put(x, y + 2, z, ["red_wool", "white_wool", "blue_wool"][((x + z) // 3) % 3])
    for (x, z) in fence:
        y = fence_y[(x, z)]
        post = (x * 7 + z * 13) % 4 == 0
        for k in range(1, 5):
            put(x, y + k, z, "andesite_wall" if post else "iron_bars")
        if post:
            put(x, y + 5, z, "andesite_wall")
    for (x, z) in pitwall:
        y = surf[(x, z)][0]
        put(x, y + 1, z, "white_concrete")
        put(x, y + 2, z, "white_concrete")
        for k in (3, 4, 5):
            put(x, y + k, z, "iron_bars")

    # pit entry/exit lines
    for j in pit_lines:
        x, z = P.pts[j]
        lx, lz = P.left(j)
        dd = -PIT_HALF
        while dd < PIT_HALF:
            col = (math.floor(x + lx * dd), math.floor(z + lz * dd))
            if col in surf and surf[col][1] in (ASPHALT, LINE):
                surf[col] = (surf[col][0], LINE)
            dd += 0.5

    # 5. start line, grid boxes, gantry
    def at_s(s):
        return int(round(s / STEP)) % n

    def stamp(i, d, kind):
        x, z = L.pts[i]
        lx, lz = L.left(i)
        col = (math.floor(x + lx * d), math.floor(z + lz * d))
        if col in surf:
            surf[col] = (surf[col][0], kind)
        return col

    i0 = at_s(START_LINE)
    for k in range(0, 2):
        dd = -HALF + 0.25
        while dd < HALF:
            stamp(at_s(START_LINE + k * 0.5), dd, LINE)
            dd += 0.25
    YELLOW = 100
    SURF[YELLOW] = "yellow_concrete"
    for p in range(1, 23):
        front = START_LINE - GRID_FRONT - 8 * (p - 1)
        c = COL_OFFSET * (POLE_SIDE if p % 2 else -POLE_SIDE)
        dd = c - 1.5
        while dd <= c + 1.5:
            stamp(at_s(front), dd, YELLOW)
            dd += 0.25
        t = 0.0
        while t <= 6:
            stamp(at_s(front - t), c - 2, LINE)
            stamp(at_s(front - t), c + 2, LINE)
            t += 0.5
    gi = at_s(GANTRY)
    gy = T(gi)
    gx, gz = L.pts[gi]
    lx, lz = L.left(gi)
    gantry_cols = []
    dd = -8.0
    while dd <= 8.0:
        gantry_cols.append((dd, (math.floor(gx + lx * dd), math.floor(gz + lz * dd))))
        dd += 0.5
    # Clear for a rider on a horse (WORLD_CONFIG "Room to ride under"): 7 blocks of air under the panel.
    LIFT = 3
    for dd, (x, z) in gantry_cols:
        if abs(dd) >= 8:
            for k in range(1, 10 + LIFT):
                put(x, gy + k, z, "light_gray_concrete")
        put(x, gy + 8 + LIFT, z, "black_concrete")
        put(x, gy + 9 + LIFT, z, "black_concrete")
        if abs(dd) <= 4.5:
            put(x, gy + 5 + LIFT, z, "black_concrete")
            put(x, gy + 6 + LIFT, z, "black_concrete")
            put(x, gy + 7 + LIFT, z, "black_concrete")
    for c in (-4, -2, 0, 2, 4):
        x, z = math.floor(gx + lx * c), math.floor(gz + lz * c)
        put(x, gy + 7 + LIFT, z, "red_concrete")
        put(x, gy + 6 + LIFT, z, "red_concrete")
        put(x, gy + 5 + LIFT, z, "lime_concrete")

    # 6. marshal posts: outside every corner, and no more than 400 m apart
    post_s = [((a + b) / 2, turn) for _, a, b, turn, _ in CORNERS]
    post_s.sort()
    filled = []
    for k, (s, turn) in enumerate(post_s):
        filled.append((s, turn))
        nxt = post_s[(k + 1) % len(post_s)][0] + (L.length if k + 1 == len(post_s) else 0)
        gap = nxt - s
        extra = int(gap // 400)
        for e in range(1, extra + 1):
            filled.append(((s + gap * e / (extra + 1)) % L.length, "L"))
    posts = []
    pads = set()
    for s, turn in filled:
        i = at_s(s)
        side = -1 if turn == "L" else 1   # outside of the corner
        x, z = L.pts[i]
        lx, lz = L.left(i)
        dd = HALF
        while dd < 34:
            col = (math.floor(x + lx * dd * side), math.floor(z + lz * dd * side))
            if col not in flat and col not in fence:
                break
            dd += 0.5
        cx, cz = math.floor(x + lx * (dd + 2) * side), math.floor(z + lz * (dd + 2) * side)
        box = [(cx + a, cz + b) for a in (-1, 0, 1) for b in (-1, 0, 1)]
        if any(c in buildings or c in flat for c in box):
            continue
        y = T(i)
        for c in box:
            surf[c] = (y, "post_floor")
            pads.add(c)
        # open towards the track
        tx, tz = -lx * side, -lz * side
        front = (round(tx), 0) if abs(tx) >= abs(tz) else (0, round(tz))
        for a, b in [(a, b) for a in (-1, 0, 1) for b in (-1, 0, 1)]:
            if (a, b) == (0, 0):
                continue
            if (a, b)[0] * front[0] + (a, b)[1] * front[1] > 0:
                continue  # the open front row
            for k in (1, 2):
                put(cx + a, y + k, cz + b, "orange_concrete")
        for a in (-1, 0, 1):
            for b in (-1, 0, 1):
                put(cx + a, y + 3, cz + b, "smooth_stone_slab")
        # light panel on the roof's front edge, facing oncoming cars
        fx, fz = cx + front[0], cz + front[1]
        px, pz = (front[1], front[0])  # across the front
        put(fx - px, y + 4, fz - pz, "black_concrete")
        put(fx, y + 4, fz, "verdant_froglight")
        put(fx + px, y + 4, fz + pz, "black_concrete")
        posts.append((s, cx, y, cz))
    SURF["post_floor"] = "smooth_stone"

    # 7. slopes: from the flat corridor's edge to the natural ground, one up for one across
    solid = flat | fence | pads
    edge_y = {c: surf[c][0] for c in solid}
    dist = {c: 0.0 for c in solid}
    heap = [(0.0, c) for c in solid]
    heapq.heapify(heap)
    steps = [(1, 0, 1), (-1, 0, 1), (0, 1, 1), (0, -1, 1), (1, 1, 1.414), (1, -1, 1.414), (-1, 1, 1.414), (-1, -1, 1.414)]
    src = {c: c for c in solid}
    while heap:
        dv, c = heapq.heappop(heap)
        if dv > dist.get(c, 1e9) or dv >= SLOPE:
            continue
        for a, b, w in steps:
            nb = (c[0] + a, c[1] + b)
            if nb in solid or nb in buildings:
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
        surf[c] = (y, GRASS)

    carve = tunnels_and_culverts(surf, solid)
    # no barrier or fence left hanging over a tunnel's open approach
    cut = {(x, z) for (x, y, z), b in carve.items() if b == "air" and (x, z) in surf and y == surf[(x, z)][0]}
    for k in [k for k in above if (k[0], k[2]) in cut]:
        del above[k]
    plan = Plan()
    plan.fill_block = fill_block
    plan.keep_clear = buildings
    plan.deck = deck
    plan.carve = carve
    plan.surf = surf
    plan.above = above
    plan.slope = set(slope)
    plan.flat = solid
    plan.lap_len = L.length
    plan.posts = posts
    at = lambda v: T(at_s(v))
    plan.track_y = {"start line": T(i0), "Turn 1": at(820), "Turn 4": at(2000), "Turn 5 (low)": at(2240),
                    "Turn 11": at(3300), "Turn 14": at(3980)}
    plan.lap_pts = [(L.s[i], L.pts[i], L.h[i]) for i in range(0, n, 20)]
    plan.pit_pts = [(P.s[j], P.pts[j], P.h[j]) for j in range(0, len(P.pts), 20)]
    if verbose:
        print(f"{len(surf)} surface columns ({len(slope)} slope), {len(above)} structure blocks, "
              f"{len(barrier)} barrier, {len(fence)} fence, {len(pitwall)} pit wall, {len(posts)} marshal posts")
        print("heights", plan.track_y, "pit lines at", [round(P.s[j]) for j in pit_lines])
    return plan


def _under(t):
    return t.get("tunnel") in ("yes", "culvert") or t.get("layer", "0").lstrip("-").isdigit() and int(t.get("layer", "0")) < 0


TUNNELS = [f["id"] for f in OSM if f.get("points") and _under(f["tags"]) and "highway" in f["tags"]
           and f["tags"]["highway"] != "raceway"]
CULVERTS = [f["id"] for f in OSM if f.get("points") and _under(f["tags"]) and "waterway" in f["tags"]]


def four_connected(cells):
    out = []
    for c in cells:
        if out and abs(c[0] - out[-1][0]) == 1 and abs(c[1] - out[-1][1]) == 1:
            out.append((c[0], out[-1][1]))
        if not out or out[-1] != c:
            out.append(c)
    return out


def _world():
    import os
    from bridge.common import load_env
    from bridge import worlds
    from bridge.region import World
    load_env()
    return World(os.environ.get("WORLD_REGION_DIR") or worlds.region_dir())


def water_top(W, c, lo=60, hi=230):
    for y in range(hi, lo, -1):
        b = W.block(c[0], y, c[1]).replace("minecraft:", "")
        if b.startswith("water") or b.startswith("ice"):
            return y if b.startswith("water") else y - 1
        if b not in ("air", "cave_air") and not b.startswith(("short_grass", "tall_grass", "fern")):
            if any(k in b for k in ("leaves", "log")):
                continue
            return None
    return None


TUNNEL_AIR = 5  # finishing pass (rage-hungaroring): 5 of air, the floor one lower; was 4


def tunnels_and_culverts(surf, solid):
    """Walkable tunnels under the track where the map has them, with open ramps to grade,
    and the streams through culverts, every water cell walled, floored and roofed."""
    carve = {}
    top = lambda c: surf[c][0] if c in surf else model_top(c)
    for wid in TUNNELS:
        f = BY_ID[wid]
        if f["points"][0] == f["points"][-1] or f["tags"].get("area") == "yes":
            continue    # a closed outline (an underground area or a loop) is no route under the track
        foot = f["tags"].get("highway") in ("footway", "path", "steps", "cycleway")
        # TUNNEL_AIR of air even on foot: a rider on a horse must pass (WORLD_CONFIG "Room to ride under")
        H, half = (TUNNEL_AIR, 1) if foot else (TUNNEL_AIR, 2)
        pts = f["points"]
        # extend the line 20 m past each end so the ramps can reach grade
        a, b = xz(*pts[0]), xz(*pts[1])
        c2, d2 = xz(*pts[-2]), xz(*pts[-1])
        def ext(p, q, m):
            L_ = math.hypot(q[0] - p[0], q[1] - p[1]) or 1
            return (q[0] + (q[0] - p[0]) / L_ * m, q[1] + (q[1] - p[1]) / L_ * m)
        from line import latlon
        start = latlon(*ext(b, a, 20))
        end = latlon(*ext(c2, d2, 20))
        cells = four_connected(geo.line(FRAME, [start] + pts + [end]))
        def across(k):
            x, z = cells[k]
            if k + 1 < len(cells):
                dx = cells[k + 1][0] - x
            else:
                dx = x - cells[k - 1][0]
            ax, az = (0, 1) if dx else (1, 0)
            return [(x + ax * o, z + az * o) for o in range(-half - 1, half + 2)]
        # covered wherever any cell across the way (lanes and walls) lies under the track
        under = [k for k in range(len(cells))
                 if any(c in solid and surf[c][1] != GRASS for c in across(k))]
        if not under:
            continue
        k1, k2 = min(under), max(under)
        # the roof goes under the lowest ground it crosses, so it never stands on the track
        T = min(top(c) for k in range(k1, k2 + 1) for c in across(k))
        floor = T - 2 - H
        floors = {}
        for k in range(k1, k2 + 1):
            floors[k] = floor
        for direction, rng in ((-1, range(k1 - 1, -1, -1)), (1, range(k2 + 1, len(cells)))):
            steps = 0
            for k in rng:
                steps += 1
                fl = floor + steps // 3
                g = top(cells[k])
                if fl >= g:
                    break
                floors[k] = fl
        for k, fl in floors.items():
            x, z = cells[k]
            # across the line: the line runs mostly along x or z
            if k + 1 < len(cells):
                dx, dz = cells[k + 1][0] - x, cells[k + 1][1] - z
            else:
                dx, dz = x - cells[k - 1][0], z - cells[k - 1][1]
            ax, az = (0, 1) if dx else (1, 0)
            covered = k1 <= k <= k2
            g_line = top((x, z))
            for o in range(-half - 1, half + 2):
                c = (x + ax * o, z + az * o)
                g = max(top(c), g_line)
                wall = abs(o) == half + 1
                if wall:
                    yt = (T - 1) if covered else g
                    for y in range(fl, yt + 1):
                        if (c[0], y, c[1]) not in carve or carve[(c[0], y, c[1])] != "air":
                            carve[(c[0], y, c[1])] = "stone_bricks"
                    continue
                carve[(c[0], fl, c[1])] = "polished_andesite" if foot else "gray_concrete"
                carve[(c[0], fl - 1, c[1])] = "stone"
                ceiling = fl + H
                for y in range(fl + 1, ceiling + 1):
                    carve[(c[0], y, c[1])] = "air"
                if covered:
                    carve[(c[0], ceiling + 1, c[1])] = "stone_bricks"
                    if o == 0 and k % 6 == 0:
                        carve[(c[0], ceiling + 1, c[1])] = "sea_lantern"
                else:
                    for y in range(ceiling + 1, g + 2):
                        carve[(c[0], y, c[1])] = "air"
    # nothing of a tunnel may stand on the track, kerbs, run-off or gravel, nor open a hole in them
    for (x, y, z), b in list(carve.items()):
        col = (x, z)
        if col in solid and surf[col][1] != GRASS and y >= surf[col][0] - (1 if b == "air" else 0):
            del carve[(x, y, z)]
    for (x, y, z), b in list(carve.items()):
        col = (x, z)
        if b == "air" and col in solid and surf[col][1] != GRASS and y == surf[col][0] - 2:
            carve[(x, y + 1, z)] = "stone_bricks"     # roof the cut: the surface must not hang over air
    W = _world()
    for wid in CULVERTS:
        f = BY_ID[wid]
        cells = four_connected(geo.line(FRAME, f["points"]))
        # reach out along the stream to scar's water at each end
        def reach(seq):
            for k, c in enumerate(seq):
                wt = water_top(W, c)
                if wt is not None:
                    return k, wt
            return None, None
        # the neighbouring open stream ways continue the line
        prev = [w for w in OSM if w.get("points") and w["points"][-1] == f["points"][0] and w["tags"].get("waterway")]
        nxt = [w for w in OSM if w.get("points") and w["points"][0] == f["points"][-1] and w["tags"].get("waterway")]
        up = four_connected(geo.line(FRAME, prev[0]["points"]))[::-1][:40] if prev else []
        down = four_connected(geo.line(FRAME, nxt[0]["points"]))[:40] if nxt else []
        ku, wu = reach(up)
        kd, wd = reach(down)
        if wu is None or wd is None:
            print("culvert", wid, "no water found at an end", wu, wd)
            continue
        path = four_connected(up[:ku + 1][::-1] + cells + down[:kd + 1])
        n = len(path)
        cellset = set()
        levels = {}
        level = min(wu, wd, min(top(c) - 1 for c in path if c in solid) if any(c in solid for c in path) else 999)
        for k, c in enumerate(path):
            w = level
            for o in (0, 1):
                cc = (c[0] + o, c[1]) if k + 1 < n and path[k + 1][0] == c[0] else (c[0], c[1] + o)
                levels[cc] = min(levels.get(cc, 999), w)
                cellset.add(cc)
        for c, w in list(levels.items()):
            if water_top(W, c) is not None:
                del levels[c]     # scar's open stream: leave it as it is
        for c, w in levels.items():
            g = top(c)
            carve[(c[0], w, c[1])] = "water"
            carve[(c[0], w - 1, c[1])] = "mud_bricks"
            if g > w:
                for y in range(w + 1, g):
                    carve[(c[0], y, c[1])] = "stone_bricks"
            else:
                carve[(c[0], w + 1, c[1])] = "air"
            for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nb = (c[0] + a, c[1] + b)
                if nb in levels:
                    continue
                if W.block(nb[0], w, nb[1]).replace("minecraft:", "").startswith(("water", "ice")):
                    continue
                if (nb[0], w, nb[1]) not in carve or carve[(nb[0], w, nb[1])] in ("air", "water"):
                    carve[(nb[0], w, nb[1])] = "stone_bricks"
                carve[(nb[0], w - 1, nb[1])] = carve.get((nb[0], w - 1, nb[1]), "stone_bricks") if carve.get((nb[0], w - 1, nb[1])) != "air" else "stone_bricks"
        print(f"culvert {wid}: {len(levels)} water cells at y {level} (stream {wu} above, {wd} below)")
    return carve


def load(rebuild=False):
    if CACHE.exists() and not rebuild:
        return pickle.loads(CACHE.read_bytes())
    p = build_plan()
    CACHE.write_bytes(pickle.dumps(p))
    return p


if __name__ == "__main__":
    import plan as _plan
    _plan.load(rebuild=True)
