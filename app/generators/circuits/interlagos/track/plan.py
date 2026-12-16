"""The plan of Interlagos's track corridor (Autódromo José Carlos Pace), column by column, for the whole lap.

bdubs: an old, much-repaired circuit. The surface is painted by cause: rubber laid down on the
racing line and in the braking zones, lock-up streaks before the corners, launch marks off the grid,
patches of newer and older asphalt where it was resurfaced, tar seals over cracks, sun-faded and
rubbered kerbs, faded green run-off paint, and grimy concrete walls under the catch fencing.

`build_plan()` returns a Plan: for each world column (x, z) the corridor touches,
the new top y and the blocks from the top down, and the structures above it.
Tiles are cut from it by tile.py. Run from app/ with PYTHONPATH=.:builds/interlagos/track.
"""
import heapq
import math
import pickle
from pathlib import Path

from line import (BY_ID, FRAME, LAP, OSM, STEP, Line, chain, corrected_lap, ground_m, lap, smooth, xz)
from bridge import geo

HERE = Path(__file__).resolve().parent
CACHE = HERE / "plan.pickle"

HALF = 7.0        # main straight half width (14 m, the photos); elsewhere 13 m (the photos: median 13 m)
KERB = 2          # kerb width outside the line
VERGE = 12        # default distance from centre to the barrier
RUNOFF = 22       # outside of a corner: run-off to here
REACH = 40        # columns looked at either side of a centre line
SLOPE = 30        # slopes reach at most this far beyond the flat corridor
PIT_HALF = 5.0    # pit lane: fast lane and working lane, 10 m (the photos: wall to garages about 8 to 10 m)
PIT_SHIFT = 0.0   # the map's pit lane line already lies between the pit wall and the garages (the photos)
PIT_WAY = 33779109
STRAIGHT_WAYS = {190164733, 138567241, 138567234}   # Arquibancadas, the main straight, the top of Subida dos Boxes

# (name, start s, end s, turns, outside run-off): computed from the named ways and the curvature
CORNERS = []
START_LINE = 444.0    # the end of the white paint across the straight in the photos (guessed, logged)
GANTRY = START_LINE + 12
GRID_FRONT = 3        # pole's yellow line this far behind the start line
POLE_SIDE = 1         # +1 left of travel: the inside of the left-hand Senna S
COL_OFFSET = 3.5      # grid column centres 7 m apart

ASPHALT, LINE, RACING, DITHER, KERB_R, KERB_W, RUNOFF_A, GRAVEL, GRASS, BAND_R, BAND_Y, BAND_G = range(12)
SURF = {ASPHALT: "gray_concrete", LINE: "white_concrete", RACING: "black_concrete",
        KERB_R: "red_concrete", KERB_W: "white_concrete", RUNOFF_A: "gray_concrete",
        GRAVEL: "gravel", GRASS: "grass_block", 100: "yellow_concrete", BAND_R: "red_concrete", BAND_Y: "yellow_concrete",
        BAND_G: "dark_prismarine", "post_floor": "smooth_stone"}


SOFT_KINDS = (GRAVEL, GRASS, RUNOFF_A, BAND_R, BAND_Y, BAND_G)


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
PHOTO_REACH = 38


def photo_classes(cols):
    """Reduced photo class per column: A asphalt, G gravel, R red, Y yellow, P painted green,
    O orange (kerb), L white line, N grass or trees. Gravel is a bright area, a line a thin one."""
    import photo
    raw = {}
    for c in cols:
        k = photo.classify(photo.rgb(*c))
        raw[c] = {"red": "R", "yellow": "Y", "paint_green": "P", "white": "W", "asphalt": "A", "dark": "A",
                  "gravel": "A", "gravel_light": "G", "grass": "N", "tree": "N", "other": "O", None: "N"}[k]
    out = {}
    for (x, z), k in raw.items():
        if k == "W":
            n = sum(raw.get((x + a, z + b)) == "W" for a in (-2, 0, 2) for b in (-2, 0, 2))
            k = "G" if n >= 6 else "L"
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
        if ("highway" in t and t["highway"] != "raceway" and f.get("points") and t.get("tunnel") != "yes"
                and t.get("area") != "yes"):     # an area's outline is no road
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
                if d > 32 and k != "G":
                    k = "B"
                if k == "G" and side * L.k[i] > 1 / 600:
                    k = "N"     # pale ground on the inside of a bend is dry earth, not a gravel trap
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
                    if run_n >= 8 or k == "B":     # 4 m of grass ends the run-off (a thin strip does not)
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


def way_spans(L):
    """[(way id, start s, end s)] along the lap (s scaled to the corrected line's length)."""
    out, s0 = [], 0.0
    segs = []
    for w in LAP:
        pts = chain([w])
        segs.append((w, sum(math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(pts, pts[1:]))))
    k = L.length / sum(v for _, v in segs)
    for w, v in segs:
        out.append((w, s0 * k, (s0 + v) * k))
        s0 += v
    return out


def find_corners(L):
    """Each numbered corner of the map: where the curvature runs over 1/250 within its way
    (plus 40 m either side), and which way it turns (+ left)."""
    n = len(L.pts)
    out = []
    for w, a, b in way_spans(L):
        t = BY_ID[w]["tags"]
        if "raceway:corner_number" not in t:
            continue
        idx = [i % n for i in range(int((a - 40) / STEP), int((b + 40) / STEP))]
        # the strongest run of one turning sense
        runs, cur = [], []
        for i in idx:
            if abs(L.k[i]) > 1 / 250 and (not cur or (L.k[i] > 0) == (L.k[cur[-1]] > 0)):
                cur.append(i)
            else:
                if cur:
                    runs.append(cur)
                cur = [i] if abs(L.k[i]) > 1 / 250 else []
        if cur:
            runs.append(cur)
        hot = max(runs, key=lambda r: sum(abs(L.k[i]) for i in r)) if runs else idx[len(idx) // 3: 2 * len(idx) // 3]
        turn = "L" if sum(L.k[i] for i in hot) > 0 else "R"
        s1, s2 = L.s[hot[0]], L.s[hot[-1]]
        if s2 < s1:
            s2 += L.length
        name = f"{t.get('name', 'Turn')} (T{t['raceway:corner_number']})"
        out.append((name, s1, min(s2, s1 + 250), turn, "asphalt"))
    return out


def way_half_widths(L):
    """Half the `width` tag of the way each sample lies on (14 m where untagged)."""
    bounds = []
    s = 0.0
    for w in LAP:
        pts = chain([w])
        seg = sum(math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(pts, pts[1:]))
        width = float(BY_ID[w]["tags"].get("width", 14 if w in STRAIGHT_WAYS else 13))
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
    L = corrected_lap()
    HW[:] = way_half_widths(L)
    CORNERS[:] = find_corners(L)
    pit_way = BY_ID[PIT_WAY]            # Pit Lane: from the top of Subida dos Boxes to the Reta Oposta
    pit_pts = chain([pit_way["id"]])
    # the map draws the pit lane on the green strip by the wall; the photos put the lanes'
    # middle 20 m from the track's (wall 11 m, garages 29 m): move it out where it runs alongside
    moved = []
    for (x, z) in pit_pts:
        i = min(range(0, len(L.pts), 2), key=lambda q: (L.pts[q][0] - x) ** 2 + (L.pts[q][1] - z) ** 2)
        lx, lz = L.left(i)
        d = (x - L.pts[i][0]) * lx + (z - L.pts[i][1]) * lz
        ad = abs(d)
        k = PIT_SHIFT * max(0.0, min(1.0, (ad - 4) / 10, (30 - ad) / 10))
        sg = 1 if d > 0 else -1
        moved.append((x + lx * sg * k, z + lz * sg * k))
    pit_pts = moved

    def pit_heights(raw):
        own = smooth(raw, 24, False)
        out = []
        for k, (x, z) in enumerate(P_pts[0]):
            # nearest lap height, so the pit lane meets the track at both ends
            bi = min(range(0, len(L.pts), 4), key=lambda i: (L.pts[i][0] - x) ** 2 + (L.pts[i][1] - z) ** 2)
            dist = math.hypot(L.pts[bi][0] - x, L.pts[bi][1] - z)
            w = min(1.0, max(0.0, (dist - 25) / 20))   # alongside the straight: the track's height
            out.append(L.h[bi] * (1 - w) + own[k] * w)
        return smooth(out, 8, False)

    P_pts = [None]
    from line import resample
    P_pts[0] = resample(pit_pts, False)
    P = Line(pit_pts, closed=False, h_override=pit_heights)

    n_s = len(L.pts)
    up = set()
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
        if not kw and corner_info(i, d)[0]:
            kw = 1      # every corner has its kerbs, even where the photo blurs them away
        if ad < hw + kw:
            surf[col] = (y, KERB_R if int(s / 2) % 2 else KERB_W)
            flat.add(col)
            continue
        if ad < wrun:
            c = PHOTO_CLASS.get(col, "A")
            kind = {"A": RUNOFF_A, "G": GRAVEL, "R": BAND_R, "Y": BAND_Y, "P": BAND_G, "L": RUNOFF_A,
                    "O": RUNOFF_A, "N": GRASS}.get(c, RUNOFF_A)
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
            surf[col] = (y, LINE if w - 8.5 <= sd < w - 7.5 and dash else ASPHALT)   # fast lane | working lane
            flat.add(col)
        elif w - 2 * PIT_HALF - 8 <= sd < w and (col not in surf or surf[col][1] in SOFT_KINDS):
            surf[col] = (y, ASPHALT)         # the apron to the garage doors (never the lap's run-off)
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
                li = lapmap.get(col)
                in_corner = li and kind != GRASS and corner_at(L.s[li[0]]) is not None
                barrier[col] = "tyre" if in_corner else "wall"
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
        if kind == "wall":
            lo_b, hi_b = wall_blocks(x, z, lapmap.get((x, z)), L)
            put(x, y + 1, z, lo_b)
            put(x, y + 2, z, hi_b)
        else:
            # old tyre stacks: mostly black, a few greyed by the sun, belted at the top
            put(x, y + 1, z, "gray_wool" if hash01(x, z, 31) < 0.12 else "black_wool")
            put(x, y + 2, z, ["red_wool", "white_wool", "red_wool", "white_wool", "black_wool"][((x + z) // 3) % 5])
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

    def leg_at(side):
        # the gantry's legs stand on the pit wall or the barrier, never on a lane
        dd = HW[gi] + 1.5
        while dd < 20:
            c = (math.floor(gx + lx * dd * side), math.floor(gz + lz * dd * side))
            if c in pitwall or c in barrier:
                return dd
            dd += 0.5
        return HW[gi] + 1.5
    GL, GR = leg_at(1), leg_at(-1)
    dd = -GR
    while dd <= GL:
        gantry_cols.append((dd, (math.floor(gx + lx * dd), math.floor(gz + lz * dd))))
        dd += 0.5
    # Clear for a rider on a horse (WORLD_CONFIG "Room to ride under"): 7 blocks of air under the panel.
    LIFT = 3
    for dd, (x, z) in gantry_cols:
        if dd >= GL or dd <= -GR:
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
        while dd < 46:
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

    paint = texture(L, lapmap, surf, prof, rl, pitmap, P)
    # launch marks: two black lines a car's track apart, from each grid box forward
    for p in range(1, 23):
        front = START_LINE - GRID_FRONT - 8 * (p - 1)
        c = COL_OFFSET * (POLE_SIDE if p % 2 else -POLE_SIDE)
        for tyre in (-0.8, 0.8):
            t = -2.0
            while t <= 9 - p * 0.25:
                i = at_s(front + t)
                x, z = L.pts[i]
                lx, lz = L.left(i)
                col = (math.floor(x + lx * (c + tyre)), math.floor(z + lz * (c + tyre)))
                if col in surf and surf[col][1] in (ASPHALT, RACING, DITHER) and hash01(*col, 77) < 0.8:
                    paint[col] = "black_concrete"
                t += 0.5
    bridge_blocks = footbridges(surf, solid)
    for k, b in bridge_blocks.items():
        above[k] = b
    carve = tunnels_and_culverts(surf, solid)
    # no barrier or fence left hanging over a tunnel's open approach
    cut = {(x, z) for (x, y, z), b in carve.items() if b == "air" and (x, z) in surf and y == surf[(x, z)][0]}
    for k in [k for k in above if (k[0], k[2]) in cut]:
        del above[k]
    plan = Plan()
    plan.fill_block = fill_block
    plan.paint = paint
    plan.corners = list(CORNERS)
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
    plan.track_y = {"start line": T(i0)}
    for name, a, b, turn, _ in CORNERS:
        plan.track_y[name] = at((a + b) / 2)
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
    W = _world()
    for wid in CULVERTS:
        f = BY_ID[wid]
        cells = four_connected(geo.line(FRAME, f["points"]))
        if not any(c in surf for c in cells):
            continue    # not under the corridor: the ground builder's stream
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


# ---------------------------------------------------------------- bdubs: weathering by cause

CONTRAST = 1.0      # spread of the surface wear; the lap is seen from the stands and the track, 10 to 150 m away
PATCH_EVERY = (60, 150)   # metres between resurfaced patches along the lap
SEAL_EVERY = (35, 90)     # metres between tar-sealed cracks
SKIDS_PER_CORNER = 3      # lock-up streak pairs in each braking zone
BRAKE_ZONE = 90           # metres of braking before a corner, where the rubber widens


def hash01(x, z, seed=0):
    h = (x * 73856093) ^ (z * 19349663) ^ (seed * 83492791)
    h = (h ^ (h >> 13)) * 1274126177 & 0xFFFFFFFF
    return ((h ^ (h >> 16)) & 0xFFFF) / 65536.0


def vnoise(x, z, scale, seed=0):
    """Smooth value noise in [0, 1): blobs about `scale` blocks across."""
    fx, fz = x / scale, z / scale
    x0, z0 = math.floor(fx), math.floor(fz)
    tx, tz = fx - x0, fz - z0
    tx, tz = tx * tx * (3 - 2 * tx), tz * tz * (3 - 2 * tz)
    a, b = hash01(x0, z0, seed), hash01(x0 + 1, z0, seed)
    c, d = hash01(x0, z0 + 1, seed), hash01(x0 + 1, z0 + 1, seed)
    return (a * (1 - tx) + b * tx) * (1 - tz) + (c * (1 - tx) + d * tx) * tz


def wall_blocks(x, z, li, L):
    """The two courses of a concrete wall: grime and old repairs at the foot (rain splash, cars),
    a cleaner top course with the odd recast cap; scuffed grey where cars brush it in a corner."""
    v = vnoise(x, z, 5, 11) * 0.7 + hash01(x, z, 12) * 0.3
    lo = "andesite" if v < 0.30 else ("stone" if v < 0.38 else "light_gray_concrete")
    hi = "smooth_stone" if vnoise(x, z, 7, 13) > 0.78 else "light_gray_concrete"
    if li and corner_at(L.s[li[0]]) and hash01(x, z, 14) < 0.12:
        lo = "gray_concrete"    # tyre scuff
    return lo, hi


def _seeded_list(length, every, seed):
    out, s, k = [], 0.0, 0
    while True:
        s += every[0] + (every[1] - every[0]) * hash01(k, seed, 5)
        if s >= length:
            return out
        out.append((s, k))
        k += 1


def texture(L, lapmap, surf, prof, rl, pitmap, P):
    """{col: block} painting the surface by cause, over the kinds the plan laid."""
    paint = {}
    n = len(L.pts)
    length = L.length
    patches = []
    for s0, k in _seeded_list(length, PATCH_EVERY, 1):
        plen = 3 + 9 * hash01(k, 2, 3)
        side = hash01(k, 3, 3)
        # a full-width strip across, or one half of the track
        span = (-99, 99) if side < 0.4 else ((0, 99) if side < 0.7 else (-99, 0))
        block = "polished_blackstone" if hash01(k, 4, 3) < 0.55 else "polished_deepslate"
        patches.append((s0, s0 + plen, span, block))
    seals = []
    for s0, k in _seeded_list(length, SEAL_EVERY, 2):
        seals.append((s0, (hash01(k, 7, 2) - 0.5) * 1.2, (hash01(k, 8, 2) - 0.5) * 10, 3 + 6 * hash01(k, 9, 2)))
    skids = []
    for name, a, b, turn, _ in CORNERS:
        for q in range(SKIDS_PER_CORNER):
            end = a - 25 * hash01(q, int(a), 21)
            ln = 6 + 14 * hash01(q, int(a), 22)
            skids.append((end - ln, end, (hash01(q, int(a), 23) - 0.5) * 6))

    def in_brake(s):
        for name, a, b, turn, _ in CORNERS:
            if a - BRAKE_ZONE <= s <= a + 0.5 * (b - a):
                return (name, a, b, turn)
        return None

    def wrap(ds):
        return (ds + length / 2) % length - length / 2

    for col, (i, d) in lapmap.items():
        if col not in surf:
            continue
        y, kind = surf[col]
        x, z = col
        s = L.s[i]
        ad = abs(d)
        hw = HW[i]
        if kind in (ASPHALT, RACING, DITHER):
            off = d - rl[i]
            b = None
            # rubber: the racing line widens where cars brake hardest
            if in_brake(s) and abs(off) < 2.2:
                b = "black_concrete" if abs(off) < 1.2 or (x + z) % 2 else None
            # lock-ups: a pair of streaks a car's track apart
            for s1, s2, dd in skids:
                if 0 <= wrap(s - s1) <= s2 - s1 and (abs(d - rl[i] - dd - 0.8) < 0.5 or abs(d - rl[i] - dd + 0.8) < 0.5):
                    b = "black_concrete"
            # dust and grit off-line, along the edges where the water runs off
            if b is None and ad > hw - 2.5 and vnoise(x, z, 6, 41) > 0.72 - 0.1 * (CONTRAST - 1):
                b = "polished_deepslate"
            # resurfaced patches (straight edges), then crack seals over everything but the paint
            for s1, s2, span, block in patches:
                if 0 <= wrap(s - s1) <= s2 - s1 and span[0] <= d <= span[1]:
                    if kind == RACING and block == "polished_deepslate":
                        block = "polished_blackstone"     # the line rubbers a patch over quickly
                    b = block
            for s1, slant, dmid, half in seals:
                if abs(wrap(s - s1) - slant * (d - dmid)) < 0.35 and abs(d - dmid) < half:
                    b = "black_concrete"
            if b:
                paint[col] = b
        elif kind in (KERB_R, KERB_W):
            red = kind == KERB_R
            b = None
            c = corner_at(s)
            inner_row = ad < hw + 1
            if c and inner_row and hash01(x, z, 51) < 0.35:
                b = "gray_terracotta" if red else "light_gray_concrete"   # rubber where cars ride it
            elif vnoise(x, z, 10, 52) > 0.62:
                b = "red_terracotta" if red else "white_terracotta"       # sun-faded, dirty
            if b:
                paint[col] = b
        elif kind == BAND_G:
            if vnoise(x, z, 8, 61) > 0.66:
                paint[col] = "waxed_weathered_copper"     # the green paint faded to grey-green
            elif corner_at(s) and ad < hw + 4 and hash01(x, z, 62) < 0.18:
                paint[col] = "gray_concrete"              # cars running wide wear it through
        elif kind == RUNOFF_A:
            v = vnoise(x, z, 9, 71)
            if v > 0.68:
                paint[col] = "polished_deepslate"         # older, paler asphalt
            elif v < 0.2:
                paint[col] = "polished_blackstone"        # newer patch
    # the pit lane: oil-stained where the cars stop, by the garages
    for col, (j, d) in pitmap.items():
        if col in surf and surf[col][1] == ASPHALT and col not in paint and col not in lapmap:
            if hash01(*col, 81) < 0.03:
                paint[col] = "black_concrete"
            elif vnoise(*col, 7, 82) > 0.75:
                paint[col] = "polished_deepslate"
    return paint


FOOTBRIDGES = [[243399137, 189535484, 189535482]]   # steps, deck, steps: over the pit exit by the Senna S
BRIDGE_AIR = 5


def footbridges(surf, solid):
    """Footbridges from the map over the corridor: a 3-wide deck with railings, BRIDGE_AIR of air
    over the surface it crosses, stairs down to the ground at each end, piers off the surfaces."""
    out = {}
    top = lambda c: surf[c][0] if c in surf else model_top(c)
    for ids in FOOTBRIDGES:
        pts = []
        for w in ids:
            wp = list(BY_ID[w]["points"])
            if pts and wp[-1] == pts[-1]:
                wp.reverse()            # ways drawn the other way round
            elif pts and wp[0] != pts[-1] and wp[-1] == pts[0]:
                pts.reverse()
            for p in wp:
                if not pts or p != pts[-1]:
                    pts.append(p)
        cells = four_connected(geo.line(FRAME, pts))
        n = len(cells)
        if n < 4:
            continue

        def across(k):
            a = cells[min(k + 1, n - 1)]
            b = cells[max(k - 1, 0)]
            dx, dz = a[0] - b[0], a[1] - b[1]
            ax, az = (0, 1) if abs(dx) >= abs(dz) else (1, 0)
            return [(cells[k][0] + ax * o, cells[k][1] + az * o, o) for o in (-2, -1, 0, 1, 2)]

        hard = lambda c: c in surf and surf[c][1] != GRASS
        over = [k for k in range(n) if any(hard((x, z)) for x, z, _ in across(k))]
        if not over:
            continue
        H = max(top((x, z)) for k in over for x, z, _ in across(k)) + BRIDGE_AIR + 1
        g = [max(top((x, z)) for x, z, _ in across(k)) for k in range(n)]
        hk = [min(H, g[k] + 1 + min(k, n - 1 - k)) for k in range(n)]
        for k in range(n):
            if hk[k] <= g[k]:
                continue
            a = cells[min(k + 1, n - 1)]
            b = cells[max(k - 1, 0)]
            up = 1 if (k + 1 < n and hk[k + 1] > hk[k]) else (-1 if k > 0 and hk[k - 1] > hk[k] else 0)
            dx, dz = a[0] - b[0], a[1] - b[1]
            if abs(dx) >= abs(dz):
                facing = ("east" if dx > 0 else "west") if up >= 0 else ("west" if dx > 0 else "east")
            else:
                facing = ("south" if dz > 0 else "north") if up >= 0 else ("north" if dz > 0 else "south")
            for x, z, o in across(k):
                y = hk[k]
                if abs(o) == 2:
                    out[(x, y + 1, z)] = "iron_bars"
                    out[(x, y, z)] = "polished_andesite"
                else:
                    out[(x, y, z)] = f"stone_brick_stairs[facing={facing}]" if up else "smooth_stone"
                # underneath: solid on open ground under the stairs, piers every 8, air over the surfaces
                if hard((x, z)):
                    continue
                if up or k % 8 == 0:
                    for yy in range(top((x, z)) + 1, y):
                        out[(x, yy, z)] = "stone_bricks" if (yy + k) % 5 else "mossy_stone_bricks"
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
