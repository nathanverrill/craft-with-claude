"""The plan of the Yas Marina Circuit's track corridor (Abu Dhabi, the 2021 layout), column by
column, for the whole Formula 1 lap (rage-yas_marina).

`build_plan()` returns a Plan: for each world column (x, z) the corridor touches, the new top
y and its surface kind, and the structures above it (tyre walls and armco, catch fencing, pit
wall, the start gantry, marshal posts with light panels, the floodlight masts from the map's
masts set by rule) and what is carved under it: the mapped road and foot tunnels under the lap
and the pit-exit tunnel under turn 1 (pit_tunnel), all with at least 5 blocks of air. The lap is
lifted over the roads at the mapped bridge (188337196), and the road bridge, the footbridge and
the Marina Walk Bridge cross over it with 6 of air. Yas Marina's run-off, from the photographs:
wide painted blue asphalt, with a darker diamond mosaic in places (the photo is followed column
by column), kerbs red and white; slopes follow pearl's ground at tile time (tile.py), and leave
the marina's water alone.
It is a night race: lights.py adds the masts' heads and sea lanterns set flush in the surface
so the whole lap reads evenly lit. Tiles are cut from it by tile.py. Run from app/ with
PYTHONPATH=<app>:<app>/builds/yas_marina/track (absolute paths).

Adapted from Lusail's track generator (rage-lusail), itself from Bahrain's and Istanbul Park's.
Everything is measured in metres through geo.Frame (1 block = F["scale"] metres; scale 1 here).
"""
import heapq
import math
import pickle
from pathlib import Path

from line import (BY_ID, FRAME, LAP, OSM, STEP, Line, chain, ground_m, smooth, xz)
from bridge import geo

HERE = Path(__file__).resolve().parent
CACHE = HERE / "plan.pickle"

HALF = 8.0        # main straight half width (16 m, guessed from the photos); elsewhere 14 m
DEFAULT_W = 14.0
STRAIGHT_W = 16.0
VERGE = 12        # default distance from centre to the barrier
RUNOFF = 36       # outside of a corner where no photo shows it: run-off to here
REACH = 72        # columns looked at either side of a centre line
SLOPE = 30        # slopes reach at most this far beyond the flat corridor
PIT_HALF = 6      # pit lane: 12 m (fast lane and working lane)
PIT_WAYS = [176695254]   # the pit lane; its exit tunnel (176695255) is carved by pit_tunnel
PIT_TUNNEL = 176695255
LAP_BRIDGE = 188337196    # the lap on a bridge over the roads (lifted by lap_heights)
LIFT_TO = 7.0             # m: the lap's surface over the road there (6 of air + the deck)
LAND_MIN = 1.0            # m above the sea: the lap never sinks below this (the elevation data is noisy)
HOTEL_WINGS = [1228229328, 520940413]   # the W Hotel's main building and Marina Wing
HOTEL_LINK = 1387292013   # the link over the lap, 9 m up (zonex builds it)
GRAVEL_PAST = 22  # a corner's gravel trap reaches this far past the paved run-off the photo shows
BAND = 4          # the blue band painted beside the track (photos: 4-5 m)

# (name, start s, end s, turns, outside run-off) by curvature along the lap from the main straight
CORNERS = [
    ("Turn 1", 505, 610, "L", "asphalt"),      # the left at the end of the main straight, over the pit exit
    ("Turn 2", 760, 850, "L", "asphalt"),
    ("Turn 3", 895, 1000, "R", "asphalt"),
    ("Turn 4", 1000, 1105, "R", "asphalt"),
    ("Turn 5", 1540, 1675, "L", "asphalt"),    # the 2021 sweeping hairpin at the north tip
    ("Turn 6", 2795, 2850, "L", "asphalt"),    # the chicane at the end of the back straight
    ("Turn 7", 2865, 2915, "R", "asphalt"),
    ("Turn 8", 3025, 3130, "L", "asphalt"),
    ("Turn 9", 3800, 4080, "L", "asphalt"),    # the long left round the marina
    ("Turn 10", 4250, 4300, "R", "asphalt"),
    ("Turn 11", 4385, 4450, "R", "asphalt"),
    ("Turn 12", 4525, 4570, "R", "asphalt"),
    ("Turn 13", 4625, 4700, "L", "asphalt"),   # into the hotel
    ("Turn 14", 4745, 4870, "L", "asphalt"),   # under the W Hotel's link
    ("Turn 15", 5010, 5110, "R", "asphalt"),
    ("Turn 16", 5250, 5300, "R", "asphalt"),   # the last corner onto the main straight
]
GANTRY_X = 26931      # the start gantry's shadow across the main straight in the photos, x of its crossing
START_X = 26927       # the white start line just before it; the grid runs west from here
GRID_FRONT = 3        # pole's yellow line this far behind the start line
POLE_SIDE = 1         # +1 left of travel (guessed: the inside for turn 1, a left-hander)
COL_OFFSET = 4.0      # grid column centres 8 m apart

ASPHALT, LINE, RACING, DITHER, KERB_R, KERB_W, RUNOFF_A, GRAVEL, GRASS, BAND_R, BAND_Y, BAND_G, BAND_B = range(13)
YELLOW, ROAD, PATH, PIER, LAMP, LAWN = 100, 101, 102, 103, 104, 105
# GRASS is the verge kind: sand (LAWN where the photo is green); slopes copy pearl's ground (tile.py)
SURF = {ASPHALT: "gray_concrete", LINE: "white_concrete", RACING: "black_concrete",
        KERB_R: "red_concrete", KERB_W: "white_concrete", RUNOFF_A: "gray_concrete",
        GRAVEL: "gravel", GRASS: "sand", LAWN: "grass_block", BAND_R: "red_concrete", BAND_Y: "yellow_concrete",
        BAND_G: "green_concrete", BAND_B: "blue_concrete", YELLOW: "yellow_concrete", ROAD: "andesite", PATH: "polished_andesite",
        PIER: "stone_bricks", LAMP: "sea_lantern", "post_floor": "smooth_stone"}
RACE = (ASPHALT, LINE, RACING, DITHER, KERB_R, KERB_W, YELLOW, LAMP)
# blocks a ramp or abutment is filled with (instead of plain stone)
FILL = {ROAD: "stone", PATH: "stone", PIER: "stone_bricks", GRASS: "sandstone", GRAVEL: "sandstone"}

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
    """The natural ground's top block y at a column, from the terrain data."""
    return max(FRAME.y0, FRAME.y(ground_m(col[0] + 0.5, col[1] + 0.5)))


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


PHOTO_CLASS = {}
PHOTO_REACH = 68


def photo_classes(cols):
    """Reduced photo class per column: A asphalt, G gravel, R red, Y yellow, P painted green,
    L white line, N grass or trees, X no photo (cloud). Gravel is a bright area, a line a thin one."""
    import photo
    raw = {}
    for c in cols:
        k = photo.classify(photo.rgb(*c))
        raw[c] = {"blue": "U", "red": "R", "yellow": "Y", "paint_green": "P", "white": "W", "asphalt": "A", "dark": "A",
                  "gravel_light": "N", "grass": "N", "concrete": "A", "tree": "N", None: "X"}[k]
    out = {}
    for (x, z), k in raw.items():
        if k == "W":
            n = sum(raw.get((x + a, z + b)) == "W" for a in (-2, 0, 2) for b in (-2, 0, 2))
            k = "A" if n >= 6 else "L"     # a broad white area here is sunlit concrete, not gravel
        out[(x, z)] = k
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
BLK = {}       # (i // 2, side): distance of the first building or road out from the edge
RULE = set()   # (i // 2, side) profiles made by rule (the photo is cloud there)


def corner_info(L, i, side):
    """(kerb?, (run-off kind, reach) or None) for a lap sample and side, by rule."""
    s = L.s[i]
    kerb, run = False, None
    for name, a, b, turn, kind in CORNERS:
        inside = (1 if turn == "L" else -1)
        mid = (a + b) / 2
        if side == inside and a + 0.2 * (b - a) <= s <= a + 0.8 * (b - a):
            kerb = True
        if side == -inside and mid <= s <= b + 15:
            kerb = True
        if side == -inside and a - 35 <= s <= b + 65:
            t = min(1.0, (s - (a - 35)) / 25, ((b + 65) - s) / 25)
            width = VERGE + (RUNOFF - VERGE) * t
            if not run or width > run[1]:
                run = (kind, width)
    return kerb, run


def photo_profile(L, lapmap, buildings):
    """{(i // 2, side): (kerb width, run-off reach |d|)} from the photographs, smoothed along the
    lap; where the photo is cloud, by rule from CORNERS (those keys go in RULE)."""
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
                seq.append((d, k))
                d += 0.5
            blk = REACH
            d = HW[i]
            while d <= REACH:
                col = (math.floor(x + lx * d * side), math.floor(z + lz * d * side))
                if col in buildings or col in roads:
                    blk = d
                    break
                d += 0.5
            BLK[(i // 2, side)] = blk
            if sum(k == "X" for _, k in seq) >= len(seq) / 2:
                raw[(i // 2, side)] = (0, 0, True)
                continue
            kerb = any(k in ("R",) for dd, k in seq if dd < HW[i] + 2.5)
            if not kerb and abs(L.k[i]) > 1 / 400:
                kerb = any(k == "L" for dd, k in seq if HW[i] + 0.5 <= dd < HW[i] + 2)
            kw = 0
            if kerb:
                kw = max(1, min(2, sum(1 for dd, k in seq if dd < HW[i] + 3 and k in ("R", "L")) // 2))
            reach = HW[i]
            run_n = 0
            for dd, k in seq:
                if k in ("N", "B", "X"):
                    run_n += 1
                    if run_n >= 3 or k == "B":
                        break
                else:
                    run_n = 0
                    reach = dd + 0.5
            raw[(i // 2, side)] = (kw, reach, False)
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
            if raw[(k, side)][2]:
                RULE.add((k, side))
    return out


def way_half_widths(L):
    """Half width per sample: the main straight 16 m (out of turn 16 to turn 1's braking zone), else 14 m."""
    out = [(STRAIGHT_W if si < 480 or si > 5300 else DEFAULT_W) / 2 for si in L.s]
    return smooth(out, 20, True)


def over_track(t):
    """A building drawn over the track (a bridge, a raised walkway): zonex builds it in the air,
    so it does not keep the track off its footprint."""
    def num(v):
        try:
            return float(str(v).split(";")[0])
        except ValueError:
            return 0
    return (t.get("building") == "bridge" or num(t.get("layer", 0)) >= 1 or num(t.get("level", 0)) >= 1
            or num(t.get("min_height", 0)) > 0 or num(t.get("building:min_level", 0)) >= 1)


def lane_cells(pts_xz, half):
    """(cells along a line, four-connected) and for each the cells across it, -half..half."""
    from line import latlon
    cells = four_connected(geo.line(FRAME, [latlon(x, z) for x, z in pts_xz]))
    out = []
    for k, (x, z) in enumerate(cells):
        a = cells[min(k + 1, len(cells) - 1)]
        b = cells[max(k - 1, 0)]
        dx, dz = a[0] - b[0], a[1] - b[1]
        ax, az = (0, 1) if abs(dx) >= abs(dz) else (1, 0)
        out.append(((x, z), [(x + ax * o, z + az * o) for o in range(-half, half + 1)], (ax, az)))
    return out


def extend(pts, m):
    """The polyline (x, z) extended m metres past each end."""
    def ext(p, q):
        L_ = math.hypot(q[0] - p[0], q[1] - p[1]) or 1
        return (q[0] + (q[0] - p[0]) / L_ * m, q[1] + (q[1] - p[1]) / L_ * m)
    return [ext(pts[1], pts[0])] + pts + [ext(pts[-2], pts[-1])]


def build_plan(verbose=True):
    from line import lap_chain
    L = Line(lap_chain(), closed=True, h_override=lap_heights)
    HW[:] = way_half_widths(L)
    pit_pts = chain(PIT_WAYS)

    def joined_heights(pts_rs):
        def f(raw):
            own = smooth(raw, 24, False)
            out = []
            for k, (x, z) in enumerate(pts_rs):
                bi = min(range(0, len(L.pts), 4), key=lambda i: (L.pts[i][0] - x) ** 2 + (L.pts[i][1] - z) ** 2)
                dist = math.hypot(L.pts[bi][0] - x, L.pts[bi][1] - z)
                w = min(1.0, max(0.0, (dist - 8) / 20))
                out.append(L.h[bi] * (1 - w) + own[k] * w)
            return smooth(out, 8, False)
        return f

    def pit_heights(raw):
        own = smooth([max(v, FRAME.y0 + LAND_MIN) for v in raw], 24, False)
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

    lapmap = nearest_map(L, REACH)
    pitmap = nearest_map(P, 24)
    buildings = polygon_cells(lambda t: ("building" in t or "building:part" in t or t.get("leisure") == "bleachers"
                                         or t.get("man_made") in ("tower", "mast")) and not over_track(t)
                              and t.get("name") != "W Abu Dhabi - Yas Island")   # its outline spans the lap
    # the W Hotel's two wings stand on the ground either side of the lap (mapped at layer 1);
    # the link between them (1387292013, from 9 m up) is over the lap and stays zonex's
    for wid in HOTEL_WINGS:
        buildings |= geo.footprint(FRAME, BY_ID[wid]["points"])
    link = geo.footprint(FRAME, BY_ID[HOTEL_LINK]["points"])
    if verbose:
        print(f"lap {L.length:.1f} m, {len(lapmap)} lap columns, {len(pitmap)} pit columns, "
              f"{len(buildings)} building columns")

    T = lambda i: round(L.h[i])
    PT = lambda j: round(P.h[j])
    n = len(L.pts)
    kr = smooth(L.k, 50, True)
    rl = [max(-4.5, min(4.5, 450 * v)) for v in kr]

    surf = {}      # col -> (y, kind)
    flat = set()
    # 1. the lap: the racing surface from the data, everything beside it from the photographs
    prof = photo_profile(L, lapmap, buildings)
    for col, (i, d) in lapmap.items():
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
        if col in buildings:
            continue
        side = 1 if d > 0 else -1
        key = (i // 2, side)
        kw, wrun = prof[key]
        kerb_r, run = corner_info(L, i, side)
        if kerb_r:
            kw = max(kw, 2)
        lim = BLK.get(key, REACH) - 1
        if run:
            rk, rwid = run
            if key in RULE or wrun == 0:
                a_end = min(rwid, hw + kw + BAND + 8) if rk == "gravel" else rwid
                g_end = rwid
            else:
                a_end = wrun
                g_end = max(wrun + GRAVEL_PAST, rwid) if rk == "gravel" else wrun
        else:
            a_end = g_end = wrun
        a_end, g_end = min(a_end, lim), min(g_end, lim)
        if ad < hw + kw:
            surf[col] = (y, KERB_R if int(s / 2) % 2 else KERB_W)
            flat.add(col)
            continue
        if ad < g_end:
            if ad < hw + kw + BAND and PHOTO_CLASS.get(col) == "U":
                kind = BAND_B               # the blue band beside the track
            elif ad >= a_end:
                kind = GRAVEL
            elif key in RULE or wrun == 0:
                kind = RUNOFF_A
            else:
                c = PHOTO_CLASS.get(col, "A")
                kind = {"A": RUNOFF_A, "G": GRAVEL, "R": BAND_R, "Y": BAND_Y, "P": BAND_G, "U": BAND_B, "L": RUNOFF_A,
                        "N": RUNOFF_A, "X": RUNOFF_A}.get(c, RUNOFF_A)
            surf[col] = (y, kind)
            flat.add(col)
            continue
        if ad < VERGE:
            surf[col] = (y, LAWN if PHOTO_CLASS.get(col) == "P" else GRASS)
            flat.add(col)

    # 2. the pit lane: asphalt, a line between fast and inner lane, wall on the track side
    pitwall = set()
    for col, (j, d) in pitmap.items():
        if col in buildings:
            continue
        li = lapmap.get(col)
        li_d = abs(li[1]) if li else 99
        if li and li_d < HW[li[0]]:
            continue  # the track itself wins
        x, z = P.pts[j]
        bi = lapmap.get((math.floor(x), math.floor(z)))
        track_side, sep = 0, 99
        if bi:
            lx, lz = P.left(j)
            tx, tz = L.pts[bi[0]]
            dot = (tx - x) * lx + (tz - z) * lz
            sep = math.hypot(tx - x, tz - z)
            if sep > HW[bi[0]] + 3:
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
        w = min(PIT_HALF, sep - HW[bi[0]] - 1.5)     # the wall: 1 m clear of the track's white line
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

    sep = []
    for j, (x, z) in enumerate(P.pts):
        bi = lapmap.get((math.floor(x), math.floor(z)))
        sep.append(abs(bi[1]) if bi else 99)
    apart = [j for j, v in enumerate(sep) if v > HALF + PIT_HALF - 1]   # Yas Marina's pit lane runs close beside the straight
    pit_lines = (apart[0] + 10, apart[-1] - 10) if apart else ()

    # 3. barriers: the outer edge of the flat corridor
    def lap_d(col):
        v = lapmap.get(col)
        return abs(v[1]) if v else 99

    def garage_side(col):
        """The pit lane's far side opens onto the garages: no barrier or fence there."""
        v = pitmap.get(col)
        return bool(v) and abs(v[1]) < PIT_HALF + 9 and lap_d(col) > HALF + 2

    barrier = {}
    for col in list(flat):
        y, kind = surf[col]
        if kind not in (GRASS, LAWN, RUNOFF_A, GRAVEL, BAND_R, BAND_Y, BAND_G, BAND_B, LINE) or col in pitwall:
            continue
        x, z = col
        for nb in ((x + 1, z), (x - 1, z), (x, z + 1), (x, z - 1)):
            if nb not in flat and nb not in buildings and lap_d(nb) >= lap_d(col) - 0.5 and not garage_side(col):
                barrier[col] = "armco" if kind in (GRASS, LAWN) else "tyre"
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

    for j in pit_lines:
        x, z = P.pts[j]
        lx, lz = P.left(j)
        dd = -PIT_HALF
        while dd < PIT_HALF:
            col = (math.floor(x + lx * dd), math.floor(z + lz * dd))
            if col in surf and surf[col][1] in (ASPHALT, LINE):
                surf[col] = (surf[col][0], LINE)
            dd += 0.5

    # 5. start line, grid boxes, start gantry
    def at_s(s):
        return int(round(s / STEP)) % n

    def stamp(i, d, kind):
        x, z = L.pts[i]
        lx, lz = L.left(i)
        col = (math.floor(x + lx * d), math.floor(z + lz * d))
        if col in surf:
            surf[col] = (surf[col][0], kind)
        return col

    def s_at_z(z0, s_lo=100, s_hi=1100):
        best = min(range(at_s(s_lo), at_s(s_hi)), key=lambda i: abs(L.pts[i][1] - z0))
        return L.s[best]

    def s_at_x(x0, s_lo=100, s_hi=470):
        best = min(range(at_s(s_lo), at_s(s_hi)), key=lambda i: abs(L.pts[i][0] - x0))
        return L.s[best]

    START_LINE = s_at_x(START_X)
    GANTRY = s_at_x(GANTRY_X)
    i0 = at_s(START_LINE)
    for k in range(0, 2):
        dd = -HALF + 0.25
        while dd < HALF:
            stamp(at_s(START_LINE + k * 0.5), dd, LINE)
            dd += 0.25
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
    LEG = HW[gi] + 1.0          # legs just off the track: the east one on the pit wall line (photos)
    # Room to ride under (WORLD_CONFIG): 7 blocks of air under the light panel
    LIFT = 3
    dd = -LEG
    while dd <= LEG:
        x, z = math.floor(gx + lx * dd), math.floor(gz + lz * dd)
        if abs(dd) >= LEG - 0.5:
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

    # 5b. turn 1's braking zone: the race's heaviest stop (from about 330 km/h). Rubber laid down
    # on the braking line (the racing line solid black and widened), and the 150, 100 and 50 m
    # count-down boards (3, 2 and 1 black stripes on white) on the left verge, block signs, no text.
    T1_IN = CORNERS[0][1]                       # turn-in, s
    for i in range(at_s(T1_IN - 230), at_s(T1_IN + 10)):
        x, z = L.pts[i]
        lx, lz = L.left(i)
        w = 1.2 + 1.3 * min(1.0, (L.s[i] - (T1_IN - 230)) / 150)
        dd = -w
        while dd <= w:
            col = (math.floor(x + lx * (rl[i] + dd)), math.floor(z + lz * (rl[i] + dd)))
            if col in surf and surf[col][1] in (ASPHALT, DITHER, RACING):
                surf[col] = (surf[col][0], RACING if abs(dd) < w - 0.6 else DITHER)
            dd += 0.25
    boards = []
    for dist, stripes in ((150, 3), (100, 2), (50, 1)):
        i = at_s(T1_IN - dist)
        x, z = L.pts[i]
        lx, lz = L.left(i)
        for dd in (HW[i] + 4, HW[i] + 5):
            col = (math.floor(x + lx * dd), math.floor(z + lz * dd))
            if col not in surf:
                continue
            y = surf[col][0]
            pattern = ["light_gray_concrete"] + ["white_concrete", "black_concrete"] * stripes + ["white_concrete"]
            for k, b in enumerate(pattern):
                put(col[0], y + 1 + k, col[1], b)
        boards.append(dist)

    # 6. marshal posts: outside every corner, and no more than 400 m apart
    post_s = sorted(((a + b) / 2, turn) for _, a, b, turn, _ in CORNERS)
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
        dd = HW[i]
        while dd < 40:
            col = (math.floor(x + lx * dd * side), math.floor(z + lz * dd * side))
            if col not in flat and col not in fence:
                break
            dd += 0.5
        cx, cz = math.floor(x + lx * (dd + 2) * side), math.floor(z + lz * (dd + 2) * side)
        box = [(cx + a, cz + b) for a in (-1, 0, 1) for b in (-1, 0, 1)]
        if any(c in buildings or c in flat or c in pitmap for c in box):
            continue
        y = T(i)
        for c in box:
            surf[c] = (y, "post_floor")
            pads.add(c)
        tx, tz = -lx * side, -lz * side
        front = (round(tx), 0) if abs(tx) >= abs(tz) else (0, round(tz))
        for a, b in [(a, b) for a in (-1, 0, 1) for b in (-1, 0, 1)]:
            if (a, b) == (0, 0):
                continue
            if a * front[0] + b * front[1] > 0:
                continue  # the open front row
            for k in (1, 2):
                put(cx + a, y + k, cz + b, "orange_concrete")
        for a in (-1, 0, 1):
            for b in (-1, 0, 1):
                put(cx + a, y + 3, cz + b, "smooth_stone_slab")
        fx, fz = cx + front[0], cz + front[1]
        px, pz = (front[1], front[0])
        put(fx - px, y + 4, fz - pz, "black_concrete")
        put(fx, y + 4, fz, "verdant_froglight")
        put(fx + px, y + 4, fz + pz, "black_concrete")
        posts.append((s, cx, y, cz))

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

    # 8. bridges over the lap and the pit-entry gantry
    open_air = {}    # (x, y, z) that must stay air (clearance under decks)
    bridge_info = []

    def under_y(cols):
        ys = [surf[c][0] for c in cols if c in surf and surf[c][1] not in (ROAD, PATH, PIER)]
        return max(ys) if ys else None

    def span_of(lanes, paved_only=False):
        """Indices (one beyond) of the first and last lane step whose cells touch the corridor."""
        def hit_c(c):
            if paved_only:
                return c in flat and surf[c][1] != GRASS
            return c in flat or c in fence or c in pads
        hit = [k for k, (_, across, _) in enumerate(lanes) if any(hit_c(c) for c in across)]
        if not hit:
            return None
        return max(0, min(hit) - 1), min(len(lanes) - 1, max(hit) + 1)

    def road_bridge(wid, half, top_kind, label):
        f = BY_ID[wid]
        pts = extend([xz(*q) for q in f["points"]], 40)
        lanes = lane_cells(pts, half + 1)
        sp = span_of(lanes)
        if not sp:
            print("bridge", wid, "does not cross the corridor")
            return
        k1, k2 = sp
        base = under_y([c for k in range(k1, k2 + 1) for c in lanes[k][1]])
        # deck top 9 above the highest ground under it: girders 2 below the top, 6 of air under them
        top = base + 9
        span_cells = set()
        for k in range(k1, k2 + 1):
            (x, z), across, (ax, az) = lanes[k]
            for o, c in enumerate(across):
                off = o - (half + 1)
                span_cells.add(c)
                edge = abs(off) == half + 1
                put(c[0], top, c[1], "stone_bricks" if edge else SURF[top_kind])
                put(c[0], top - 1, c[1], "smooth_stone")
                if edge:
                    put(c[0], top - 2, c[1], "iron_block")          # the edge girders, shown
                    put(c[0], top + 1, c[1], "andesite_wall")
                    if k % 4 == 0:
                        put(c[0], top + 2, c[1], "andesite_wall")
                elif off == 0 and k % 6 == 3:
                    put(c[0], top - 1, c[1], "sea_lantern")       # light under the deck
                for y in range(base + 1, top - 2 + (0 if edge else 1)):
                    open_air[(c[0], y, c[1])] = True
        # abutments and ramps beyond each end: down one block every two metres to the ground
        for rng in (range(k1 - 1, -1, -1), range(k2 + 1, len(lanes))):
            y = top
            for step, k in enumerate(rng):
                if step and step % 2 == 0:
                    y -= 1
                (x, z), across, _ = lanes[k]
                nat = max(model_top(c) for c in across)
                if y <= nat and step > 2:
                    break
                for o, c in enumerate(across):
                    if c in span_cells or c in buildings:
                        continue
                    off = o - (half + 1)
                    edge = abs(off) == half + 1
                    if c in surf and surf[c][0] > y and c in flat:
                        continue
                    surf[c] = (y, PIER if edge or step < 2 else top_kind)
                    if edge and y > model_top(c):
                        put(c[0], y + 1, c[1], "andesite_wall")
        bridge_info.append((label, wid, base, top, k2 - k1 + 1))

    def footbridge(A, B, label):
        """A covered footbridge from the photos (not in the map): a white walkway 5 wide over the
        corridor, its floor 6 over the highest surface under it (5 of air), glass sides, a white roof,
        and a solid stair tower at each end off the paved corridor."""
        lanes = lane_cells(extend([A, B], 6), 2)
        sp = span_of(lanes)
        if not sp:
            print("footbridge", label, "does not cross the corridor")
            return
        k1, k2 = sp
        base = under_y([c for k in range(k1, k2 + 1) for c in lanes[k][1]])
        fl = base + 6
        for k in range(k1, k2 + 1):
            for o, c in enumerate(lanes[k][1]):
                edge = o in (0, 4)
                put(c[0], fl, c[1], "smooth_stone" if not edge else "white_concrete")
                put(c[0], fl - 1, c[1], "white_concrete" if edge else "smooth_stone_slab[type=top]")
                if edge:
                    put(c[0], fl + 1, c[1], "white_concrete")
                    put(c[0], fl + 2, c[1], "glass_pane" if k % 5 else "white_concrete")
                    put(c[0], fl + 3, c[1], "glass_pane" if k % 5 else "white_concrete")
                put(c[0], fl + 4, c[1], "white_concrete" if (edge or k % 6) else "sea_lantern")
                for y in range(base + 1, fl - 1):
                    open_air[(c[0], y, c[1])] = True
        towers = 0
        for rng in (range(k1 - 1, max(-1, k1 - 6), -1), range(k2 + 1, min(len(lanes), k2 + 6))):
            cells = [c for k in rng for c in lanes[k][1]]
            if not cells or any(c in buildings or (c in flat and surf[c][1] != GRASS) for c in cells):
                continue
            g = min(surf[c][0] if c in surf else model_top(c) for c in cells)
            for c in cells:
                for y in range(g + 1, fl + 5):
                    put(c[0], y, c[1], "white_concrete" if y < fl + 4 else "smooth_stone")
            towers += 1
        bridge_info.append((label, base, fl, k2 - k1 + 1, f"{towers} towers"))

    road_bridge(133904804, 3, ROAD, "road bridge over the lap (west, by the marina section)")
    road_bridge(520933543, 1, PATH, "footbridge beside it")
    road_bridge(188732722, 1, PATH, "Marina Walk Bridge")

    carve = tunnels_and_culverts(surf, solid)
    lapcore = {c for c, (i, d) in lapmap.items() if c in surf and surf[c][1] not in (GRASS, LAWN, ROAD, PATH, PIER)
               and abs(d) < HW[i] + 4 and c not in pitmap}
    bridge_info.append(pit_tunnel(surf, lapcore, above, carve, slope))
    cut = {(x, z) for (x, y, z), b in carve.items() if b == "air" and (x, z) in surf and y == surf[(x, z)][0]}
    for k in [k for k in above if (k[0], k[2]) in cut]:
        del above[k]
    # clearance: nothing of ours left in the air under a deck or gantry
    for k in [k for k in above if k in open_air]:
        del above[k]
    # 9. the night race: floodlight masts and the light in the surface (lights.py)
    import lights as LI
    race = {c for c, (i, d) in lapmap.items() if abs(d) < HW[i] + 2 and c in surf and surf[c][1] in RACE}
    masts = mast_spots(L)
    grid_back = START_LINE - GRID_FRONT - 8 * 21 - 8
    near_bld = {(x + a, z + b) for (x, z) in buildings | link for a in (-3, 0, 3) for b in (-3, 0, 3)}
    lit = LI.light({"scale": FRAME.scale, "L": L, "HW": HW, "surf": surf, "flat": flat | fence | pads,
                    "above": above, "buildings": near_bld, "lapmap": lapmap, "pitmap": pitmap, "P": P,
                    "race": race, "grid_span": (grid_back, START_LINE + 2), "pitwall": pitwall,
                    "fence": fence, "pads": pads, "masts": masts})
    for k in [k for k in above if k in open_air]:
        del above[k]
    plan = Plan()
    plan.lights = lit
    plan.boards = boards
    plan.keep_clear = buildings
    plan.link = link   # the hotel's link over the lap (zonex's): nothing of it is cleared
    plan.carve = carve
    plan.surf = surf
    plan.above = above
    plan.open_air = set(open_air)
    plan.slope = set(slope)
    # slopes are fitted to pearl's ground at tile time: (edge y, reach) per slope column; a column
    # carrying a structure (a mast) keeps its planned height
    held = {(x, z) for (x, y, z) in above} | {(x, z) for (x, y, z) in carve}
    plan.slope_info = {c: (edge_y[src[c]], math.floor(dist[c])) for c in slope if c not in held and c in dist
                       and surf.get(c, (0, GRASS))[1] == GRASS}
    plan.flat = solid
    plan.lap_len = L.length
    plan.posts = posts
    plan.bridges = bridge_info
    plan.fill = {c: FILL[v[1]] for c, v in surf.items() if v[1] in FILL}
    at = lambda v: T(at_s(v))
    plan.track_y = {"start line": T(i0), "turn 1": at(560), "turn 5": at(1600), "lap bridge": at(2400),
                    "turn 6": at(2820), "turn 9": at(3950), "under the hotel": at(4810), "turn 16": at(5280)}
    plan.lap_pts = [(L.s[i], L.pts[i], L.h[i]) for i in range(0, n, 20)]
    plan.pit_pts = [(P.s[j], P.pts[j], P.h[j]) for j in range(0, len(P.pts), 20)]
    if verbose:
        print(f"{len(surf)} surface columns ({len(slope)} slope), {len(above)} structure blocks, "
              f"{len(barrier)} barrier, {len(fence)} fence, {len(pitwall)} pit wall, {len(posts)} marshal posts, "
              f"{len(RULE)} rule profiles (cloud)")
        print("heights", plan.track_y, "pit lines at", [round(P.s[j]) for j in pit_lines])
        print("lights", lit, "boards", boards, "start line s", round(START_LINE), "gantry s", round(GANTRY))
        for b in bridge_info:
            print("  ", b)
    return plan


MAST_EVERY = 30.0   # m between poles, alternating sides (the photos show poles all round, on both sides)


def mast_spots(L):
    """Where the floodlight poles start (lights.py walks each out past the corridor's edge): none
    are on the map, so one every MAST_EVERY metres, alternating sides of the lap."""
    out = []
    s, k = 5.0, 0
    n = len(L.pts)
    while s < L.length:
        i = int(round(s / STEP)) % n
        x, z = L.pts[i]
        lx, lz = L.left(i)
        side = 1 if k % 2 else -1
        d = (HW[i] + 1.0) * side
        out.append((x + lx * d, z + lz * d))
        s += MAST_EVERY / 2 / FRAME.scale
        k += 1
    return out


def _under(t):
    return t.get("tunnel") in ("yes", "culvert") or t.get("layer", "0").lstrip("-").isdigit() and int(t.get("layer", "0")) < 0


TUNNELS = [f["id"] for f in OSM if f.get("points") and _under(f["tags"]) and "highway" in f["tags"]
           and f["tags"]["highway"] != "raceway"]


def four_connected(cells):
    out = []
    for c in cells:
        if out and abs(c[0] - out[-1][0]) == 1 and abs(c[1] - out[-1][1]) == 1:
            out.append((c[0], out[-1][1]))
        if not out or out[-1] != c:
            out.append(c)
    return out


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
        # 5 of air even on foot: a rider on a horse must pass (WORLD_CONFIG "Room to ride under")
        H, half = (5, 1) if foot else (5, 2)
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
                 if any(c in solid and surf[c][1] not in (GRASS, LAWN) for c in across(k))]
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
        if col in solid and surf[col][1] not in (GRASS, LAWN) and y >= surf[col][0] - (1 if b == "air" else 0):
            del carve[(x, y, z)]
    for (x, y, z), b in list(carve.items()):
        col = (x, z)
        if b == "air" and col in solid and surf[col][1] not in (GRASS, LAWN) and y == surf[col][0] - 2:
            carve[(x, y + 1, z)] = "stone_bricks"     # roof the cut: the surface must not hang over air
    return carve


def lap_heights(raw):
    """The lap's height: the noisy elevation data held at least LAND_MIN over the sea and smoothed,
    then lifted LIFT_TO metres over the roads at the mapped lap bridge, easing out over 80 m."""
    from line import lap_chain, resample
    pts = resample(lap_chain(), True)
    n = len(pts)
    h = smooth([max(v, FRAME.y0 + LAND_MIN / FRAME.vscale) for v in raw], 24, True)
    bp = [xz(*q) for q in BY_ID[LAP_BRIDGE]["points"]]
    mx, mz = sum(q[0] for q in bp) / len(bp), sum(q[1] for q in bp) / len(bp)
    c = min(range(n), key=lambda i: (pts[i][0] - mx) ** 2 + (pts[i][1] - mz) ** 2)
    flat_m, ease_m = 28.0 / FRAME.scale, 80.0 / FRAME.scale
    road = h[c]
    out = list(h)
    for i in range(n):
        ds = min(abs(i - c), n - abs(i - c)) * STEP
        if ds <= flat_m:
            w = 1.0
        elif ds <= flat_m + ease_m:
            w = 0.5 * (1 + math.cos(math.pi * (ds - flat_m) / ease_m))
        else:
            continue
        out[i] = max(h[i], h[i] * (1 - w) + (road + LIFT_TO / FRAME.vscale) * w)
    return out


def pit_tunnel(surf, lapcore, above, carve, slope):
    """The pit exit (way 176695255) dives under turn 1 and comes up inside it: a lane 7 m wide
    between stone-brick walls, 6 blocks of air under a lit roof where the lap's corridor is over it,
    open ramps (1 in 4) down from the pit lane and up again, railings on the ramp walls."""
    from line import latlon
    H, half = 6, 4
    pts = [xz(*q) for q in BY_ID[PIT_TUNNEL]["points"]]
    pts = extend(pts, 30)[1:]       # on past the mapped end, so the exit ramp reaches grade
    lanes = lane_cells(pts, half)
    covered = [k for k, (_, across, _) in enumerate(lanes) if any(c in lapcore for c in across)]
    if not covered:
        return ("pit tunnel", "does not pass under the lap")
    k1, k2 = min(covered), max(covered)
    top = lambda c: surf[c][0] if c in surf else model_top(c)
    T = min(top(c) for k in range(k1, k2 + 1) for c in lanes[k][1] if c in lapcore)
    floor = T - 2 - H
    floors = {k: floor for k in range(k1, k2 + 1)}
    for rng in (range(k1 - 1, -1, -1), range(k2 + 1, len(lanes))):
        for steps, k in enumerate(rng, 1):
            fl = floor + steps // 4
            if fl >= top(lanes[k][0]):
                break
            floors[k] = fl
    ramp = set()
    for k, fl in floors.items():
        (x, z), across, _ = lanes[k]
        cov = k1 <= k <= k2
        for o, c in enumerate(across):
            off = o - half
            if c in lapcore and not cov:
                continue          # never cut the track's own surface
            g = top(c)
            if abs(off) == half:
                for y in range(fl, (T - 1 if cov else g) + 1):
                    carve[(c[0], y, c[1])] = "stone_bricks"
                if not cov:
                    above[(c[0], g + 1, c[1])] = "andesite_wall"
                continue
            if cov:
                carve[(c[0], fl, c[1])] = "gray_concrete"
                carve[(c[0], fl - 1, c[1])] = "stone"
                for y in range(fl + 1, fl + H + 1):
                    carve[(c[0], y, c[1])] = "air"
                carve[(c[0], fl + H + 1, c[1])] = "sea_lantern" if off == 0 and k % 5 == 0 else "stone_bricks"
            else:
                surf[c] = (fl, LINE if off == 0 and k % 6 < 3 else ASPHALT)
                ramp.add(c)
                slope.pop(c, None)
    # the rest of the mapped way runs at grade: pit-lane asphalt joining the ramps to the pit lane
    for k, ((x, z), across, _) in enumerate(lanes):
        if k in floors:
            continue
        for o, c in enumerate(across):
            if c in lapcore or c in ramp or (c in surf and surf[c][1] in RACE):
                continue
            if abs(o - half) == half:
                continue
            surf[c] = (top(c), ASPHALT)
            ramp.add(c)
            slope.pop(c, None)
    for k in [k for k in above if (k[0], k[2]) in ramp]:
        del above[k]
    return ("pit-exit tunnel", f"floor y {floor}, {H} of air, roof y {floor + H + 1}, track y {T}",
            f"covered {k2 - k1 + 1} m, {len(floors)} m with ramps")


def load(rebuild=False):
    if CACHE.exists() and not rebuild:
        return pickle.loads(CACHE.read_bytes())
    p = build_plan()
    CACHE.write_bytes(pickle.dumps(p))
    return p


if __name__ == "__main__":
    import plan as _plan
    _plan.load(rebuild=True)
