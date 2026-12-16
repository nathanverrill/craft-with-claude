"""The plan of Silverstone's track corridor, column by column, for the whole lap (rage-silverstone).

`build_plan()` returns a Plan: for each world column (x, z) the corridor touches, the new top
y and its surface kind, and the structures above it (barriers, catch fencing, pit wall, the
start gantry and the pit-entry gantry, marshal posts with light panels, the bridges over the
Hangar and Wellington Straights with their ramps, the piers of the glazed footbridge over the
Hamilton Straight) and what is carved under it (the tunnels under Copse). Tiles are cut from it
by tile.py. Run from app/ with PYTHONPATH=.:builds/silverstone/track.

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

HALF = 8.5        # Hamilton Straight half width (17 m in the photos); elsewhere each way's width tag, else 15 m
DEFAULT_W = 15.0
WIDTHS = {55224167: 17.0}   # Hamilton Straight
VERGE = 12        # default distance from centre to the barrier
RUNOFF = 26       # outside of a corner where the photos are under cloud: run-off to here
REACH = 42        # columns looked at either side of a centre line
SLOPE = 30        # slopes reach at most this far beyond the flat corridor
PIT_HALF = 6      # pit lane: 12 m (fast lane and working lane)
PIT_WAY = 227902927
BAND = 2          # the green painted band outside a corner's kerb

# (name, start s, end s, turns, outside run-off) by curvature along the lap from the Hamilton Straight
CORNERS = [
    ("Abbey", 454, 556, "R", "asphalt"),
    ("Farm", 644, 759, "L", "asphalt"),
    ("Village", 932, 1004, "R", "asphalt"),
    ("The Loop", 1080, 1172, "L", "asphalt"),
    ("Aintree", 1288, 1352, "L", "asphalt"),
    ("Brooklands", 1968, 2114, "L", "gravel"),
    ("Luffield", 2164, 2366, "R", "asphalt"),
    ("Woodcote", 2487, 2694, "R", "asphalt"),
    ("Copse", 3106, 3226, "R", "gravel"),
    ("Maggotts", 3656, 3742, "L", "gravel"),
    ("Becketts 1", 3756, 3830, "R", "gravel"),
    ("Becketts 2", 3895, 4004, "L", "gravel"),
    ("Becketts 3", 4034, 4168, "R", "gravel"),
    ("Chapel", 4224, 4296, "L", "gravel"),
    ("Stowe", 5036, 5237, "R", "gravel"),
    ("Vale", 5568, 5624, "L", "gravel"),
    ("Club 1", 5634, 5706, "R", "asphalt"),
    ("Club 2", 5722, 5872, "R", "asphalt"),
]
GANTRY = 210.0        # the start gantry (OSM way 1412628539) crosses the lap here
START_LINE = 205.0    # the start line just before it
GRID_FRONT = 3        # pole's yellow line this far behind the start line
POLE_SIDE = +1        # +1 left of travel (guessed: the pit-wall side)
COL_OFFSET = 3.5      # grid column centres 7 m apart

ASPHALT, LINE, RACING, DITHER, KERB_R, KERB_W, RUNOFF_A, GRAVEL, GRASS, BAND_R, BAND_Y, BAND_G = range(12)
YELLOW, ROAD, PATH, PIER = 100, 101, 102, 103
SURF = {ASPHALT: "gray_concrete", LINE: "white_concrete", RACING: "black_concrete",
        KERB_R: "red_concrete", KERB_W: "white_concrete", RUNOFF_A: "gray_concrete",
        GRAVEL: "gravel", GRASS: "grass_block", BAND_R: "red_concrete", BAND_Y: "yellow_concrete",
        BAND_G: "green_concrete", YELLOW: "yellow_concrete", ROAD: "andesite", PATH: "polished_andesite",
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
PHOTO_REACH = 34


def photo_classes(cols):
    """Reduced photo class per column: A asphalt, G gravel, R red, Y yellow, P painted green,
    L white line, N grass or trees, X no photo (cloud). Gravel is a bright area, a line a thin one."""
    import photo
    raw = {}
    for c in cols:
        k = photo.classify(photo.rgb(*c))
        raw[c] = {"red": "R", "yellow": "Y", "paint_green": "P", "white": "W", "asphalt": "A", "dark": "A",
                  "gravel_light": "G", "grass": "N", "tree": "N", None: "X"}[k]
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
                if d > 25 and k not in ("G", "X"):
                    k = "B"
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
    """Half the `width` tag of the way each sample lies on (WIDTHS, else 15 m)."""
    bounds = []
    s = 0.0
    for w in LAP:
        pts = chain([w])
        seg = sum(math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(pts, pts[1:]))
        width = WIDTHS.get(w) or float(BY_ID[w]["tags"].get("width", DEFAULT_W))
        bounds.append((s + seg, width / 2))
        s += seg
    out = []
    k = 0
    for si in L.s:
        while k < len(bounds) - 1 and si > bounds[k][0]:
            k += 1
        out.append(bounds[k][1])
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
    L = Line(chain(LAP), closed=True)
    HW[:] = way_half_widths(L)
    pit_pts = chain([PIT_WAY])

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
                kind = BAND_G               # Silverstone's green painted strip behind the kerb
            elif ad >= a_end:
                kind = GRAVEL
            elif key in RULE or wrun == 0:
                kind = RUNOFF_A
            else:
                c = PHOTO_CLASS.get(col, "A")
                kind = {"A": RUNOFF_A, "G": GRAVEL, "R": BAND_R, "Y": BAND_Y, "P": BAND_G, "L": RUNOFF_A,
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
            if sep > HW[bi[0]] + PIT_HALF:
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

    road_bridge(4851856, 3, ROAD, "Hangar Straight service bridge")
    road_bridge(126446852, 3, ROAD, "Wellington Straight service bridge")
    road_bridge(360074746, 1, PATH, "Wellington Straight footbridge west")
    road_bridge(360077715, 1, PATH, "Wellington Straight footbridge east")

    # the pit-entry gantry near Club (OSM 1418514093): legs outside the lane, beam 7 over it
    f = BY_ID[1418514093]
    lanes = lane_cells(extend([xz(*q) for q in f["points"]], 6), 0)
    sp = span_of(lanes, paved_only=True)
    if sp:
        k1, k2 = sp
        base = under_y([lanes[k][0] for k in range(k1, k2 + 1)])
        for k in range(k1, k2 + 1):
            (x, z), _, _ = lanes[k]
            if k in (k1, k2):
                g = surf[(x, z)][0] if (x, z) in surf else model_top((x, z))
                for y in range(g + 1, base + 10):
                    put(x, y, z, "light_gray_concrete")
            put(x, base + 8, z, "black_concrete")
            put(x, base + 9, z, "black_concrete")
            if k % 3 == 0 and k1 < k < k2:
                put(x, base + 8, z, "lime_concrete")
            for y in range(base + 1, base + 8):
                if k1 < k < k2:
                    open_air[(x, y, z)] = True
        bridge_info.append(("pit entry gantry", 1418514093, base, base + 9, k2 - k1 + 1))

    # the glazed footbridge over the Hamilton Straight (zonex builds its deck 14.5 m up): its piers
    f = BY_ID[1412628538]
    pts = [xz(*q) for q in f["points"]]
    piers = 0
    for (px_, pz_) in (pts[0], pts[-1]):
        c0 = (math.floor(px_), math.floor(pz_))
        box = [(c0[0] + a, c0[1] + b) for a in (-1, 0) for b in (-1, 0)]
        if any(c in buildings or (c in flat and surf[c][1] != GRASS) or c in pitmap for c in box):
            continue
        g = max(surf[c][0] if c in surf else model_top(c) for c in box)
        top = round(L.h[gi]) + 14
        for c in box:
            surf[c] = (g, PIER)
            for y in range(g + 1, top + 1):
                put(c[0], y, c[1], "light_gray_concrete" if y < top else "smooth_stone")
        piers += 1
    bridge_info.append(("Wing footbridge piers", 1412628538, round(L.h[gi]), round(L.h[gi]) + 14, piers))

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
    plan.flat = solid
    plan.lap_len = L.length
    plan.posts = posts
    plan.bridges = bridge_info
    plan.fill = {c: FILL[v[1]] for c, v in surf.items() if v[1] in FILL}
    at = lambda v: T(at_s(v))
    plan.track_y = {"start line": T(i0), "Abbey": at(505), "Copse": at(3166), "Becketts": at(3900),
                    "Stowe": at(5136), "Club": at(5700)}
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


TUNNEL_AIR = 5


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
        # 5 of air even on foot: a rider on a horse must pass (WORLD_CONFIG "Room to ride under");
        # the roof stays under the track, so the floor goes one deeper (finishing pass: it had 4)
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
