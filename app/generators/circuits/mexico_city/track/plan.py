"""The plan of the Autódromo Hermanos Rodríguez track corridor, column by column, for the whole lap (rage-mexico_city).

`build_plan()` returns a Plan: for each world column (x, z) the corridor touches, the new top
y and its surface kind, and the structures above it (tyre walls and armco, catch fencing, pit
wall, the start gantry, marshal posts with light panels, the footbridges and the Calle 63 road
bridge over the main and back straights, all from the map) and what is carved under it (the
service tunnel under the main straight). The lap is level and nearly flat (a dry lake bed): the
terrain's 30 m of bumps along it are stands and trees in the source data, so the height is a
heavy smoothing held to y 190..196. The stadium section runs inside the Foro Sol's bowl (the
stands are zonex's); the old Peraltada, which the lap now leaves for the stadium, is built as
plain asphalt with white edges, level (the real curve is banked). Tiles are cut from it by
tile.py. Run from app/ with PYTHONPATH=<app>:<this folder>.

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

HALF = 8.0        # main straight half width (16 m); elsewhere 13 m (the map's raceway areas: ~12-17 m)
DEFAULT_W = 13.0
STRAIGHT_W = 16.0
VERGE = 12        # default distance from centre to the barrier
RUNOFF = 30       # outside of a corner where no photo shows it: run-off to here
REACH = 72        # columns looked at either side of a centre line
SLOPE = 30        # slopes reach at most this far beyond the flat corridor
PIT_HALF = 6      # pit lane: 12 m (fast lane and working lane)
PIT_WAYS = [638504647, 772763791]   # from the Peraltada exit along the south side of the main straight
# the old Peraltada (no longer raced: the lap turns into the stadium instead), 7 m either side
LINKS = [([605367312, 772755822], 7)]
BAND = 2          # the painted band behind a corner's kerb

# (name, start s, end s, turns, outside run-off) by curvature along the lap from the main straight
CORNERS = [
    ("Turn 1", 1050, 1112, "R", "asphalt"),   # the end of the 1.2 km run from the grid: the longest to a first corner
    ("Turn 2", 1145, 1195, "L", "asphalt"),
    ("Turn 3", 1200, 1252, "R", "asphalt"),
    ("Turn 4", 1900, 1960, "L", "asphalt"),
    ("Turn 5", 1970, 2032, "R", "asphalt"),
    ("Turn 6", 2112, 2190, "R", "gravel"),    # the hairpin at the far end
    ("Turn 7", 2460, 2522, "L", "asphalt"),   # 7-11: the esses
    ("Turn 8", 2555, 2628, "R", "asphalt"),
    ("Turn 9", 2632, 2735, "L", "asphalt"),
    ("Turn 10", 2838, 2910, "R", "asphalt"),
    ("Turn 11", 2930, 3000, "L", "asphalt"),
    ("Turn 12", 3510, 3563, "R", "asphalt"),  # off the old Peraltada's line, into the Foro Sol
    ("Turn 13", 3690, 3754, "L", "asphalt"),  # 13-15: the stadium section, inside the stands' bowl
    ("Turn 14", 3756, 3806, "R", "asphalt"),
    ("Turn 15", 3808, 3838, "L", "asphalt"),
    ("Turn 16", 3875, 3990, "R", "asphalt"),  # the last part of the Peraltada, onto the straight
    ("Turn 17", 3990, 4104, "R", "asphalt"),
]
GANTRY_S = 4313       # the start gantry, just before the start line
START_S = 0           # the lap's relation starts on the start line (node 13826403209)
FINISH_S = 0          # start and finish on the same line
GRID_FRONT = 3        # pole's yellow line this far behind the start line
POLE_SIDE = -1        # +1 left of travel; -1 is the pit side, south, the inside of turn 1 (guessed)
COL_OFFSET = 3.5      # grid column centres 7 m apart

ASPHALT, LINE, RACING, DITHER, KERB_R, KERB_W, RUNOFF_A, GRAVEL, GRASS, BAND_R, BAND_Y, BAND_G = range(12)
YELLOW, ROAD, PATH, PIER = 100, 101, 102, 103
SURF = {ASPHALT: "gray_concrete", LINE: "white_concrete", RACING: "black_concrete",
        KERB_R: "red_concrete", KERB_W: "white_concrete", RUNOFF_A: "light_gray_concrete",
        GRAVEL: "gravel", GRASS: "grass_block", BAND_R: "red_concrete", BAND_Y: "yellow_concrete",
        BAND_G: "cyan_concrete", YELLOW: "yellow_concrete", ROAD: "andesite", PATH: "polished_andesite",
        PIER: "stone_bricks", "post_floor": "smooth_stone"}
# blocks a ramp or abutment is filled with (instead of plain stone)
FILL = {ROAD: "stone", PATH: "stone", PIER: "stone_bricks"}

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


PHOTO_CLASS = {}
PHOTO_REACH = 68


def photo_classes(cols):
    """Reduced photo class per column: A asphalt, G gravel, R red, Y yellow, P painted green,
    L white line, N grass or trees, X no photo (cloud). Gravel is a bright area, a line a thin one."""
    import photo
    raw = {}
    for c in cols:
        k = photo.classify(photo.rgb(*c))
        raw[c] = {"red": "R", "yellow": "Y", "paint_green": "P", "white": "W", "asphalt": "A", "dark": "A",
                  "gravel_light": "G", "grass": "N", "concrete": "A", "tree": "N", None: "X"}[k]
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
                if k == "G" and not corner_info(L, i, side)[1]:
                    k = "N"          # dry grass looks like gravel: gravel only outside a corner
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
    """Half width per sample: the main straight 16 m (turn 17 to turn 1's braking zone), else 13 m."""
    out = [(STRAIGHT_W if (si < 1000 or si > 4110) else DEFAULT_W) / 2 for si in L.s]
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


def lap_heights(raw):
    """A very heavy smoothing (about 400 m either side, twice), held to y 190..196."""
    return [min(196.0, max(190.0, v)) for v in smooth(raw, 800, True)]


def build_plan(verbose=True):
    from line import lap_chain
    L = Line(lap_chain(), closed=True, h_override=lap_heights)   # the dry lake bed is flat: the bumps are noise
    HW[:] = way_half_widths(L)
    pit_pts = chain(PIT_WAYS)

    def joined_heights(pts_rs):
        def f(raw):
            own = smooth(raw, 24, False)
            out = []
            for k, (x, z) in enumerate(pts_rs):
                bi = min(range(0, len(L.pts), 4), key=lambda i: (L.pts[i][0] - x) ** 2 + (L.pts[i][1] - z) ** 2)
                dist = math.hypot(L.pts[bi][0] - x, L.pts[bi][1] - z)
                out.append(L.h[bi])     # level with the lap it leaves
            return smooth(out, 8, False)
        return f

    def pit_heights(raw):
        own = smooth(raw, 24, False)
        out = []
        for k, (x, z) in enumerate(P_pts[0]):
            # nearest lap height, so the pit lane meets the track at both ends
            bi = min(range(0, len(L.pts), 4), key=lambda i: (L.pts[i][0] - x) ** 2 + (L.pts[i][1] - z) ** 2)
            dist = math.hypot(L.pts[bi][0] - x, L.pts[bi][1] - z)
            out.append(L.h[bi])     # a flat site: the pit lane is level with the straight beside it
        return smooth(out, 8, False)

    P_pts = [None]
    from line import resample
    P_pts[0] = resample(pit_pts, False)
    P = Line(pit_pts, closed=False, h_override=pit_heights)
    links = []
    for ids, half in LINKS:
        lp = chain(ids)
        if lp[0] == lp[-1]:
            lp = lp[:-1]
            K = Line(lp, closed=True)
        else:
            K = Line(lp, closed=False, h_override=joined_heights(resample(lp, False)))
        links.append((K, half, nearest_map(K, half + 4)))

    lapmap = nearest_map(L, REACH)
    pitmap = nearest_map(P, 24)
    buildings = polygon_cells(lambda t: ("building" in t or "building:part" in t or t.get("leisure") == "bleachers"
                                         or t.get("man_made") in ("tower", "mast")) and not over_track(t))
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
                g_end = wrun + 8 if rk == "gravel" else wrun
        else:
            a_end = g_end = wrun
        a_end, g_end = min(a_end, lim), min(g_end, lim)
        if ad < hw + kw:
            surf[col] = (y, KERB_R if int(s / 2) % 2 else KERB_W)
            flat.add(col)
            continue
        if ad < g_end:
            if kw and ad < hw + kw + BAND:
                kind = BAND_G               # the pale green band behind the kerb
            elif ad >= a_end:
                kind = GRAVEL
            elif key in RULE or wrun == 0:
                kind = RUNOFF_A
            else:
                c = PHOTO_CLASS.get(col, "A")
                kind = {"A": RUNOFF_A, "G": GRAVEL if run else GRASS, "R": BAND_R, "Y": BAND_Y, "P": BAND_G, "L": RUNOFF_A,
                        "N": RUNOFF_A, "X": RUNOFF_A}.get(c, RUNOFF_A)
            surf[col] = (y, kind)
            flat.add(col)
            continue
        if ad < VERGE:
            surf[col] = (y, GRASS)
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

    # 2b. the short-course links and the kart track: asphalt with white edges, joining the lap
    for K, LINK_HALF, linkmap in links:
      for col, (j, d) in linkmap.items():
        if col in buildings or col in surf and surf[col][1] != GRASS:
            continue
        li = lapmap.get(col)
        if li and abs(li[1]) < HW[li[0]] + 3:
            continue
        ad = abs(d)
        y = round(K.h[j])
        if ad < LINK_HALF:
            surf[col] = (y, LINE if ad >= LINK_HALF - 1 else ASPHALT)
            flat.add(col)
        elif ad < LINK_HALF + 3 and col not in surf:
            surf[col] = (y, GRASS)
            flat.add(col)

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

    def s_at_x(x0, s_lo=0, s_hi=600):
        best = min(range(at_s(s_lo), at_s(s_hi)), key=lambda i: abs(L.pts[i][0] - x0))
        return L.s[best]

    START_LINE = START_S
    GANTRY = GANTRY_S
    i0 = at_s(START_LINE)
    for line_s in (START_S, FINISH_S):
        for k in range(0, 2):
            dd = -HALF + 0.25
            while dd < HALF:
                stamp(at_s(line_s + k * 0.5), dd, LINE)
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
    LEG = HW[gi] + 2.5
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
    slope_src = {}
    for c, dv in dist.items():
        if c in solid:
            continue
        ye = edge_y[src[c]]
        slope_src[c] = (ye, math.floor(dv))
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
        fl = base + 7     # 5 of air under the slab at fl - 1 (WORLD_CONFIG: room to ride under)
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


    # the crossings in the map: footbridges (stairs at each end) and the Calle 63 road bridge
    def ends(ids):
        pts = [xz(*q) for w in ids for q in BY_ID[w]["points"]]
        return pts[0], pts[-1]
    footbridge(*ends([736211960, 736211972, 736211973]), "footbridge over the main straight (s 370)")
    footbridge(*ends([736211974]), "footbridge over the main straight (s 760)")
    road_bridge(685930807, 3, ROAD, "Calle 63 over the main straight (s 782)")
    footbridge(*ends([736211969, 736211970, 736211971]), "footbridge over the back straight (s 1436)")
    footbridge(*ends([736211976, 736211978, 736211977]), "footbridge over the back straight (s 1742)")

    carve = tunnels_and_culverts(surf, solid)
    cut = {(x, z) for (x, y, z), b in carve.items() if b == "air" and (x, z) in surf and y == surf[(x, z)][0]}
    for k in [k for k in above if (k[0], k[2]) in cut]:
        del above[k]
    # clearance: nothing of ours left in the air under a deck or gantry
    for k in [k for k in above if k in open_air]:
        del above[k]
    plan = Plan()
    plan.keep_clear = buildings
    plan.carve = carve
    plan.surf = surf
    plan.above = above
    plan.open_air = set(open_air)
    plan.slope = set(slope)
    plan.slope_src = slope_src
    plan.flat = solid
    plan.lap_len = L.length
    plan.posts = posts
    plan.bridges = bridge_info
    plan.fill = {c: FILL[v[1]] for c, v in surf.items() if v[1] in FILL}
    at = lambda v: T(at_s(v))
    plan.track_y = {"start line": T(i0), "turn 1": at(1080), "back straight": at(1600), "turn 6": at(2150),
                    "esses": at(2700), "turn 12": at(3536), "stadium": at(3780), "peraltada": at(3990)}
    plan.lap_pts = [(L.s[i], L.pts[i], L.h[i]) for i in range(0, n, 20)]
    plan.pit_pts = [(P.s[j], P.pts[j], P.h[j]) for j in range(0, len(P.pts), 20)]
    if verbose:
        print(f"{len(surf)} surface columns ({len(slope)} slope), {len(above)} structure blocks, "
              f"{len(barrier)} barrier, {len(fence)} fence, {len(pitwall)} pit wall, {len(posts)} marshal posts, "
              f"{len(RULE)} rule profiles (cloud)")
        print("heights", plan.track_y, "pit lines at", [round(P.s[j]) for j in pit_lines])
        for b in bridge_info:
            print("  ", b)
    return plan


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
