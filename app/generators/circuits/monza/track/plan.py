"""The plan of Monza's track corridor, column by column (rage-monza).

What it does: the lap as it is raced (5,793 m clockwise: the Rettifilo, Curva Grande, the
Roggia, both Lesmos, the Serraglio under the old banking, Ascari, the back straight and the
Parabolica), the pit lane, grid, start gantry, marshal posts, barriers and debris fencing;
the old high-speed oval (1955) as a working-looking structure: steep concrete bankings on
pillars and beams, its back straight, and its three bridges (over the lap, over the Pirelli
road, over a park road), raised so a rider passes under; the paddock tunnels under the
track; the two footbridges over the back straight with their stairs.

How we know it works: every surface is a closed loop of the published length (5,801 m from
the data), each crossing leaves 5 blocks of air over the lower road (checked per column in
`check()`), every tunnel clears 4 blocks, and every tile compares clean.

`build_plan()` returns a Plan: surface columns, structures above, tunnel carving, the oval
deck per column and the piers that go down to whatever ground the ground builder left.
Run from app/ with PYTHONPATH=.:builds/monza/track.
"""
import heapq
import math
import pickle
from pathlib import Path

from line import (BY_ID, FRAME, LAP, OSM, STEP, Line, chain, ground_m, latlon, resample, smooth, xz)
from bridge import geo

HERE = Path(__file__).resolve().parent
CACHE = HERE / "plan.pickle"

HALF = 7.5        # main straight half width (15 m, measured in the photos)
DEF_HALF = 7.0    # elsewhere (the lap ways carry no width tag)
VERGE = 12
RUNOFF = 22
REACH = 40
SLOPE = 30
PIT_HALF = 6

# the old oval: 15 m wide (measured where the bridge crosses the lap in the photo); the banking
# rises to 7 m at the outer edge on a curve whose top slope is about 80 %
OVAL_W = 15.0
BANK_H = 7.0
BANK_N = 1.7
CLEAR = 7          # a crossing deck's top this far over what passes under (5 of air, 2 of deck)
LIFT_AIR = 5       # the oval stands on pillars only where a rider fits under its beams (5 of air);
                   # lower than that it sits on a solid embankment (rage-monza, clearance pass)
TUNNEL_AIR = 5     # air in every tunnel (WORLD_CONFIG "Room to ride under")
RAMP = 12          # 1 in 12 approaches
OVAL = [1313097098, 19982933, 725687995, 725687994, 34404729, 34404730, 231256008,
        231256009, 34404638, 19983025, 1313098146, 1313098145]
OVAL_BRIDGES = [725687995, 34404729, 34404638]
PLAIN = [38168756, 179968267, 34404709, 34405200]      # motorcycle chicane, junior link, Tondo
RUINS = [193475050, 231262585, 1443867790, 1443867791]  # Ex Circuito Pirelli
FOOTBRIDGES = [(194458112, [1409145221, 1409145222], False),
               (194458113, [1357168027, 1357168026], True)]
SIDE_PATH = 51791412      # the path carried beside the banking over the lap

START_LINE = 230.0        # guessed: the photos show no clear line; grid back to s 50
GANTRY = START_LINE + 6
GRID_FRONT = 3
POLE_SIDE = -1            # right of travel: the inside of the first chicane's right-hander
COL_OFFSET = 3.5

ASPHALT, LINE, RACING, DITHER, KERB_R, KERB_W, RUNOFF_A, GRAVEL, GRASS, BAND_R, BAND_Y, BAND_G = range(12)
RUIN = 50
YELLOW = 100
CORE = (ASPHALT, LINE, RACING, DITHER, KERB_R, KERB_W, YELLOW)
SURF = {ASPHALT: "gray_concrete", LINE: "white_concrete", RACING: "black_concrete",
        KERB_R: "red_concrete", KERB_W: "white_concrete", RUNOFF_A: "gray_concrete",
        GRAVEL: "gravel", GRASS: "grass_block", BAND_R: "red_concrete", BAND_Y: "yellow_concrete",
        BAND_G: "green_concrete", YELLOW: "yellow_concrete", "post_floor": "smooth_stone"}


def rnd(x, z, salt=0):
    h = (x * 73856093) ^ (z * 19349663) ^ (salt * 83492791)
    h = (h ^ (h >> 13)) * 1274126177 & 0xFFFFFFFF
    return (h ^ (h >> 16)) / 0xFFFFFFFF


def vnoise(x, z, cell, salt=0):
    gx, gz = x / cell, z / cell
    x0, z0 = math.floor(gx), math.floor(gz)
    fx, fz = gx - x0, gz - z0
    fx, fz = fx * fx * (3 - 2 * fx), fz * fz * (3 - 2 * fz)
    a, b = rnd(x0, z0, salt), rnd(x0 + 1, z0, salt)
    c, d = rnd(x0, z0 + 1, salt), rnd(x0 + 1, z0 + 1, salt)
    return (a * (1 - fx) + b * fx) * (1 - fz) + (c * (1 - fx) + d * fx) * fz


def ruin_block(x, z):
    """Old asphalt of a closed road: grey, cracked, moss and grass in the cracks."""
    n = rnd(x, z, 5)
    if vnoise(x, z, 6, 7) > 0.7 and n < 0.5:
        return "moss_block" if n < 0.2 else "grass_block"
    if n < 0.08:
        return "cobblestone"
    return "gray_concrete" if n < 0.7 else ("andesite" if n < 0.9 else "tuff")


def bank_block(x, z, rel, s, flat):
    """The banking's concrete: moss and grime washed to the low inner edge, clean pale concrete
    high up, a joint every 10 m. Returns (full block, slab of the same)."""
    n = rnd(x, z, 11)
    v = vnoise(x, z, 7, 13)
    if s % 10 < 0.75:
        return "polished_andesite", "polished_andesite_slab"
    if flat:
        if v > 0.72 and n < 0.45:
            return ("moss_block" if n < 0.15 else "mossy_cobblestone"), "mossy_cobblestone_slab"
        return ("gray_concrete", "smooth_stone_slab") if n < 0.55 else (("andesite", "andesite_slab") if n < 0.85
                                                                         else ("cobblestone", "cobblestone_slab"))
    if rel < 0.18:
        if n < 0.45:
            return ("moss_block" if n < 0.12 else "mossy_cobblestone"), "mossy_cobblestone_slab"
        return "andesite", "andesite_slab"
    if rel < 0.5:
        if v > 0.66 and n < 0.4:
            return "mossy_stone_bricks", "mossy_stone_brick_slab"
        return ("andesite", "andesite_slab") if n < 0.35 else ("stone", "stone_slab")
    if v < 0.3:
        return "light_gray_concrete", "smooth_stone_slab"
    return ("smooth_stone", "smooth_stone_slab") if n < 0.8 else ("stone", "stone_slab")


def nearest_map(line, reach, keep=None):
    """{col: (i, d)} for columns within `reach` of the line: nearest sample i and the signed
    offset d (+ left of travel)."""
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
    O other (kerb), L white line, N grass or trees."""
    import photo
    raw = {}
    for c in cols:
        k = photo.classify(photo.rgb(*c))
        raw[c] = {"red": "R", "yellow": "Y", "paint_green": "P", "white": "W", "asphalt": "A", "dark": "A",
                  "gravel": "G", "grass": "N", "tree": "N", "other": "O", None: "N"}[k]
    out = {}
    for (x, z), k in raw.items():
        if k == "W":
            n = sum(raw.get((x + a, z + b)) == "W" for a in (-2, 0, 2) for b in (-2, 0, 2))
            k = "G" if n >= 6 else "L"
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
    out = set()
    for f in OSM:
        t = f["tags"]
        if "highway" in t and t["highway"] != "raceway" and f.get("points") and t.get("tunnel") != "yes" \
                and t.get("layer", "0") in ("0", ""):
            for x, z in geo.line(FRAME, f["points"]):
                for a in (-2, -1, 0, 1, 2):
                    for b in (-2, -1, 0, 1, 2):
                        out.add((x + a, z + b))
    return out


HW = []


def photo_profile(L, lapmap, buildings):
    """{(i // 2, side): (kerb width, run-off reach |d|)} from the photographs."""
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
            kw = sorted(kws[(k + t) % m] for t in range(-3, 4))[3]
            rw = sorted(rs[(k + t) % m] for t in range(-8, 9))[8]
            out[(k, side)] = (kw, rw if rw >= HW[k * 2 % n] + kw + 2 else 0)
    return out


def way_bounds(ids):
    out = []
    s = 0.0
    for w in ids:
        pts = chain([w])
        seg = sum(math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(pts, pts[1:]))
        out.append((w, s, s + seg))
        s += seg
    return out


def way_half_widths(L):
    bounds = way_bounds(LAP)
    out = []
    k = 0
    for si in L.s:
        while k < len(bounds) - 1 and si > bounds[k][2]:
            k += 1
        w = bounds[k][0]
        t = BY_ID[w]["tags"]
        out.append(float(t["width"]) / 2 if "width" in t else (HALF if w == LAP[0] else DEF_HALF))
    return smooth(out, 20, True)


def corners(L):
    """(name, start s, end s, turn) of every named corner, the turn read from the curvature."""
    out = []
    for w, a, b in way_bounds(LAP):
        name = BY_ID[w]["tags"].get("name", "")
        if not name or name.startswith("Rettifilo"):
            continue
        i1, i2 = int(a / STEP), int(b / STEP)
        ks = L.k[i1:i2]
        if name.startswith("Variante"):     # a chicane: split where the turn changes hands
            mid = (a + b) / 2
            for s1, s2 in ((a, mid), (mid, b)):
                kk = L.k[int(s1 / STEP):int(s2 / STEP)]
                out.append((name, s1, s2, "L" if sum(kk) > 0 else "R"))
        else:
            out.append((name, a, b, "L" if sum(ks) > 0 else "R"))
    return out


def chain_open(ids):
    return chain(ids)


def build_plan(verbose=True):
    L = Line(chain(LAP), closed=True)
    n = len(L.pts)
    HW[:] = way_half_widths(L)
    CORNERS = corners(L)
    pit_pts = chain([38168747])

    def pit_heights(raw):
        own = smooth(raw, 24, False)
        out = []
        for k, (x, z) in enumerate(P_pts[0]):
            bi = min(range(0, n, 4), key=lambda i: (L.pts[i][0] - x) ** 2 + (L.pts[i][1] - z) ** 2)
            dist = math.hypot(L.pts[bi][0] - x, L.pts[bi][1] - z)
            w = min(1.0, max(0.0, (dist - 8) / 20))
            out.append(L.h[bi] * (1 - w) + own[k] * w)
        return smooth(out, 8, False)

    P_pts = [resample(pit_pts, False)]
    P = Line(pit_pts, closed=False, h_override=pit_heights)

    lapmap = nearest_map(L, REACH)
    pitmap = nearest_map(P, 24)
    buildings = polygon_cells(lambda t: ("building" in t and t.get("building") != "roof") or "building:part" in t
                              or t.get("leisure") == "bleachers" or t.get("man_made") in ("tower", "mast"))
    if verbose:
        print(f"lap {L.length:.1f} m, {len(lapmap)} lap columns, {len(pitmap)} pit columns, "
              f"{len(buildings)} building columns; corners {[(c[0], round(c[1]), c[3]) for c in CORNERS]}")

    T = lambda i: round(L.h[i])
    PT = lambda j: round(P.h[j])
    kr = smooth(L.k, 50, True)
    rl = [max(-4.5, min(4.5, 450 * v)) for v in kr]

    surf = {}
    flat = set()
    # 1. the lap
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
            kind = {"A": RUNOFF_A, "G": GRAVEL, "R": BAND_R, "Y": BAND_Y, "P": BAND_G}.get(c, RUNOFF_A)
            surf[col] = (y, kind)
            flat.add(col)
            continue
        if ad < VERGE:
            surf[col] = (y, GRASS)
            flat.add(col)
    lap_track = {c for c in flat if surf[c][1] != GRASS}

    # 2. the pit lane
    pitwall = set()
    for col, (j, d) in pitmap.items():
        if col in buildings:
            continue
        li = lapmap.get(col)
        li = abs(li[1]) if li else 99
        if li < HW[lapmap[col][0]] if col in lapmap else False:
            continue
        x, z = P.pts[j]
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
        w = min(PIT_HALF, sep - 8)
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

    def near_lap_h(x, z):
        bi = min(range(0, n, 4), key=lambda i: (L.pts[i][0] - x) ** 2 + (L.pts[i][1] - z) ** 2)
        return L.h[bi], math.hypot(L.pts[bi][0] - x, L.pts[bi][1] - z)

    # 2b. the other raceways as plain asphalt, blended into the lap where they meet it
    for wid in PLAIN:
        pts = chain([wid])
        rs = resample(pts, False)

        def blend(raw, rs=rs):
            own = smooth(raw, 16, False)
            out = []
            for k, (x, z) in enumerate(rs):
                h, dist = near_lap_h(x, z)
                w = min(1.0, max(0.0, (dist - 8) / 25))
                out.append(h * (1 - w) + own[k] * w)
            return smooth(out, 6, False)
        W_ = Line(pts, closed=False, h_override=blend)
        for col, (j, d) in nearest_map(W_, 9).items():
            if col in buildings or (col in surf and surf[col][1] != GRASS):
                continue
            if abs(d) < 5:
                surf[col] = (round(W_.h[j]), ASPHALT if abs(d) < 4.5 else LINE)
                flat.add(col)
            elif abs(d) < 7 and col not in surf:
                surf[col] = (round(W_.h[j]), GRASS)
                flat.add(col)
    area = polygon_cells(lambda t: t.get("highway") == "raceway" and t.get("area") == "yes")
    if area:
        ay = sorted(model_top(c) for c in area)[len(area) // 2]
        for c in area:
            if c not in surf and c not in buildings:
                surf[c] = (ay, ASPHALT)
                flat.add(c)
    # the Pirelli ruins: a cracked strip laid on the ground as it is (y None: follow the ground)
    ruins = {}
    for wid in RUINS:
        R_ = Line(chain([wid]), closed=False)
        for col, (j, d) in nearest_map(R_, 5).items():
            if abs(d) < 3.5 and col not in surf and col not in buildings:
                ruins[col] = ruin_block(*col)

    # 2c. islands: ground the corridor encloses (a chicane's infield) is grass verge, not walled in
    seen = set()
    stack = []
    for c, (i, d) in lapmap.items():
        if c in flat:
            continue
        x, z = c
        if abs(d) > REACH - 2 or any(nb not in lapmap for nb in ((x + 1, z), (x - 1, z), (x, z + 1), (x, z - 1))):
            seen.add(c)
            stack.append(c)
    while stack:
        x, z = stack.pop()
        for nb in ((x + 1, z), (x - 1, z), (x, z + 1), (x, z - 1)):
            if nb in lapmap and nb not in flat and nb not in seen:
                seen.add(nb)
                stack.append(nb)
    islands = 0
    for c, (i, d) in lapmap.items():
        if c not in flat and c not in seen and c not in buildings:
            surf[c] = (T(i), GRASS)
            flat.add(c)
            islands += 1
    if verbose:
        print(f"{islands} enclosed columns made verge")

    # 2d. the old oval: over the lap on its bridges; elsewhere it takes the lap's run-off and
    # verge where they overlap (a barrier then parts them: the oval is closed to racing)
    above = {}
    oval, piers, oval_info, taken = build_oval(L, lapmap, surf, lap_track, buildings, near_lap_h, above)
    for c in taken:
        surf.pop(c, None)
        flat.discard(c)

    # 3. barriers
    def lap_d(col):
        v = lapmap.get(col)
        return abs(v[1]) if v else 99

    barrier = {}
    for col in list(flat):
        y, kind = surf[col]
        if kind not in (GRASS, RUNOFF_A, GRAVEL, BAND_R, BAND_Y, BAND_G, LINE) or col in pitwall:
            continue
        if col not in lapmap or lap_d(col) > REACH - 2:
            continue
        x, z = col
        for nb in ((x + 1, z), (x - 1, z), (x, z + 1), (x, z - 1)):
            if nb not in flat and nb not in buildings and lap_d(nb) >= lap_d(col) - 0.5:
                barrier[col] = "armco" if kind == GRASS else "tyre"
                break
    fence = set()
    for (x, z) in barrier:
        for nb in ((x + 1, z), (x - 1, z), (x, z + 1), (x, z - 1)):
            if nb not in flat and nb not in buildings and nb not in oval:
                fence.add(nb)
    fence_y = {}
    for (x, z) in list(fence):
        ys = [surf[nb][0] for nb in ((x + 1, z), (x - 1, z), (x, z + 1), (x, z - 1)) if nb in barrier]
        fence_y[(x, z)] = max(ys)
        surf[(x, z)] = (max(ys), GRASS)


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

    # 4. start line, grid, gantry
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
    for p_ in range(1, 23):
        front = START_LINE - GRID_FRONT - 8 * (p_ - 1)
        c = COL_OFFSET * (POLE_SIDE if p_ % 2 else -POLE_SIDE)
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
    LIFT = 3     # 7 blocks of air under the light panel
    dd = -(HALF + 1)
    while dd <= HALF + 1:
        x, z = math.floor(gx + lx * dd), math.floor(gz + lz * dd)
        if abs(dd) >= HALF + 1:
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

    # 5. marshal posts: outside every corner and no more than 400 m apart
    post_s = sorted(((a + b) / 2, turn) for _, a, b, turn in CORNERS)
    filled = []
    for k, (s, turn) in enumerate(post_s):
        filled.append((s, turn))
        nxt = post_s[(k + 1) % len(post_s)][0] + (L.length if k + 1 == len(post_s) else 0)
        gap = nxt - s
        extra = int(gap // 400)
        for e in range(1, extra + 1):
            filled.append(((s + gap * e / (extra + 1)) % L.length, "R"))
    posts = []
    pads = set()
    for s, turn in filled:
        i = at_s(s)
        side = -1 if turn == "L" else 1
        x, z = L.pts[i]
        lx, lz = L.left(i)
        dd = HW[i]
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
        tx, tz = -lx * side, -lz * side
        front = (round(tx), 0) if abs(tx) >= abs(tz) else (0, round(tz))
        for a in (-1, 0, 1):
            for b in (-1, 0, 1):
                if (a, b) != (0, 0) and a * front[0] + b * front[1] <= 0:
                    for k in (1, 2):
                        put(cx + a, y + k, cz + b, "orange_concrete")
                put(cx + a, y + 3, cz + b, "smooth_stone_slab")
        fx, fz = cx + front[0], cz + front[1]
        px, pz = (front[1], front[0])
        put(fx - px, y + 4, fz - pz, "black_concrete")
        put(fx, y + 4, fz, "verdant_froglight")
        put(fx + px, y + 4, fz + pz, "black_concrete")
        posts.append((round(s), cx, y, cz))

    # 7. footbridges over the back straight, and the path beside the banking bridge
    foot_info = build_footbridges(surf, lap_track, above, piers, oval)

    solid = flat | fence | pads
    plan = Plan()
    plan.buildings = buildings
    plan.surf = surf
    plan.solid = solid
    plan.above = above
    plan.ruins = ruins
    plan.oval = oval
    plan.piers = piers
    tops = {c: surf[c][0] for c in solid}
    for c, o in oval.items():
        if not o.get("over") and c not in tops:
            tops[c] = o["y"]
    plan.carve = tunnels(surf, solid, oval, tops)
    cut = {(x, z) for (x, y, z), b in plan.carve.items() if b == "air"}
    for k in [k for k in above if (k[0], k[2]) in cut and k[2] is not None
              and (k[0], k[2]) in surf and k[1] <= surf[(k[0], k[2])][0] + 5]:
        del above[k]
    # slope sources: the flat corridor and the oval where it lies on the ground
    plan.slope_src = {c: surf[c][0] for c in solid}
    for c, o in oval.items():
        if not o.get("over") and o["y"] - 3 - model_top(c) < LIFT_AIR:
            plan.slope_src.setdefault(c, o["y"])
    plan.lap_len = L.length
    plan.posts = posts
    plan.lap_pts = [(L.s[i], L.pts[i], L.h[i]) for i in range(0, n, 20)]
    plan.oval_pts = OVAL_PTS[:]
    at = lambda v: T(at_s(v))
    plan.track_y = {"start line": T(i0), "Rettifilo": at(950), "Lesmo 1": at(2570), "underpass": at(3610),
                    "Ascari": at(4100), "Parabolica": at(5400)}
    plan.info = {"oval": oval_info, "footbridges": foot_info, "start_line_s": START_LINE,
                 "gantry": (gx, gy, gz)}
    if verbose:
        print(f"{len(surf)} surface columns, {len(above)} structure blocks, {len(barrier)} barrier, "
              f"{len(fence)} fence, {len(pitwall)} pit wall, {len(posts)} marshal posts, {len(ruins)} ruin, "
              f"{len(oval)} oval columns, {len(piers)} pier columns, {len(plan.carve)} tunnel cells")
        print("heights", plan.track_y, "pit lines at", [round(P.s[j]) for j in pit_lines])
        print("oval", oval_info)
        print("footbridges", foot_info)
    return plan


OVAL_PTS = []


def build_oval(L, lapmap, surf, lap_track, buildings, near_lap_h, above):
    """The 1955 high-speed oval: a 15 m concrete road, banked on the two curves up to 7 m at
    the outer edge, standing on pillars and beams wherever it is high enough to walk under,
    raised over the lap, the Pirelli road and a park road. Returns ({col: deck}, piers, info)."""
    pts = chain(OVAL)
    bounds = way_bounds(OVAL)
    # where each bridge must clear: the top of what passes under, from the plan or the model
    req = []
    for w, a, b in bounds:
        if w not in OVAL_BRIDGES:
            continue
        under = 0
        for lat, lon in BY_ID[w]["points"]:
            x, z = xz(lat, lon)
            for dx in range(-9, 10):
                for dz in range(-9, 10):
                    c = (math.floor(x) + dx, math.floor(z) + dz)
                    under = max(under, surf[c][0] if c in lap_track else model_top(c))
        req.append((a - 12, b + 12, under + CLEAR, w))

    def heights(raw):
        own = smooth(raw, 60, False)
        out = []
        for k, (x, z) in enumerate(RS[0]):
            s = k * STEP
            h = own[k]
            # the two ends meet the main straight: take the lap's height there
            lh, dist = near_lap_h(x, z)
            w = min(1.0, max(0.0, (dist - 10) / 40))
            h = lh * (1 - w) + h * w
            for a, b, top, _ in req:
                gap = max(a - s, s - b, 0)
                h = max(h, top - gap / RAMP)
            out.append(h)
        out = smooth(out, 10, False)
        for k in range(len(out)):        # the decks themselves stay at their clearance
            s = k * STEP
            for a, b, top, _ in req:
                if a <= s <= b:
                    out[k] = max(out[k], top)
        return out

    RS = [resample(pts, False)]
    O = Line(pts, closed=False, h_half=60, h_override=heights)
    m = len(O.pts)
    OVAL_PTS[:] = [(O.s[i], O.pts[i], O.h[i]) for i in range(0, m, 20)]
    ks = smooth(O.k, 60, False)
    bank = smooth([min(1.0, abs(v) * 330) for v in ks], 40, False)
    bank = [0.0 if b < 0.12 else min(1.0, (b - 0.12) / 0.8) for b in bank]
    on_bridge = [any(a <= O.s[i] <= b for a, b, _, _ in req) for i in range(m)]
    om = nearest_map(O, OVAL_W / 2 + 2)
    half = OVAL_W / 2
    oval, piers = {}, {}
    taken = set()
    over_lap = 0
    for col, (i, d) in om.items():
        if abs(d) > half + 0.25 or col in buildings:
            continue
        ld = lapmap.get(col)
        core = (col in surf and surf[col][1] in CORE) or (ld is not None and abs(ld[1]) < HW[ld[0]] + 3)
        lt = core or (col in lap_track and on_bridge[i])
        if col in lap_track and not lt:
            taken.add(col)
        outer = 1 if ks[i] < 0 else -1          # right-hand curves: the outer edge is on the left
        u = min(OVAL_W, max(0.0, d * outer + half))
        rel = u / OVAL_W
        e = bank[i] * BANK_H * rel ** BANK_N
        yf = O.h[i] + e
        y0 = math.floor(yf)
        slab = yf - y0 >= 0.5
        s = O.s[i]
        if lt:
            ytrack = surf[col][0] if col in surf else round(L.h[ld[0]])
            if y0 - ytrack < CLEAR - 1:
                taken.discard(col)
                continue        # the lap wins where they meet
        full, sl = bank_block(col[0], col[1], rel, s, bank[i] < 0.05)
        rail = (bank[i] > 0.25 and u >= OVAL_W - 1) or (on_bridge[i] and (u >= OVAL_W - 1 or u <= 1))
        o = {"y": y0, "top": full, "slab": sl if slab else None, "rail": rail,
             "pillar": (s % 8 < 0.75) and (u >= OVAL_W - 1.2 or abs(u - OVAL_W * 0.55) < 0.6 or u <= 1),
             "beam": u >= OVAL_W - 1.2 or s % 8 < 0.75}
        if lt:
            o["over"] = True
            o["pillar"] = False
            over_lap += 1
        oval[col] = o
    # the over-lap columns go straight into the structures, on air
    for col, o in oval.items():
        if not o.get("over"):
            continue
        x, z = col
        above[(x, o["y"], z)] = o["top"]
        above[(x, o["y"] - 1, z)] = "smooth_stone"
        if o["slab"]:
            above[(x, o["y"] + 1, z)] = o["slab"]
        if o["rail"]:
            above[(x, o["y"] + 1, z)] = "light_gray_concrete"
            above[(x, o["y"] + 2, z)] = "iron_bars"
    info = {"length": round(O.length), "bridges": [(w, round(a), round(b), t) for a, b, t, w in req],
            "max_bank": max(bank), "over_lap_columns": over_lap,
            "deck_y": (min(o["y"] for o in oval.values()), max(o["y"] for o in oval.values()))}
    return oval, piers, info, taken


def build_footbridges(surf, lap_track, above, piers, oval):
    """Steel footbridges over the back straight: a deck 3 wide 5 blocks over the track, stairs
    down at each end (1 up for 1 across, continued past the mapped steps to the ground)."""
    info = []
    for wid, steps, covered in FOOTBRIDGES:
        cells = geo.line(FRAME, BY_ID[wid]["points"])
        under = max((surf[c][0] for c in cells for c in [c] if c in surf), default=None)
        if under is None:
            continue
        Y = under + 6        # deck block; air under it from under+1 to under+5
        # the direction along the bridge
        (ax, az), (bx, bz) = cells[0], cells[-1]
        along = (1, 0) if abs(bx - ax) >= abs(bz - az) else (0, 1)
        across = (along[1], along[0])
        sgn = 1 if (bx - ax if along[0] else bz - az) >= 0 else -1
        deck = set()
        for c in cells:
            for o in (-1, 0, 1):
                deck.add((c[0] + across[0] * o, c[1] + across[1] * o))
        # stairs: from each end outward, one down per block, until the ground is reached
        stairs = {}
        span_ends = []
        for end, dirn in ((cells[0], -sgn), (cells[-1], sgn)):
            y = Y
            k = 0
            last = end
            while True:
                k += 1
                c = (end[0] + along[0] * dirn * k, end[1] + along[1] * dirn * k)
                row = [(c[0] + across[0] * o, c[1] + across[1] * o) for o in (-2, -1, 0, 1, 2)]
                if any(r in lap_track for r in row) and k < 30:
                    for r in row[1:4]:
                        deck.add(r)       # the span goes on, level, until it is past the run-off
                    cells.append(c) if dirn == sgn else cells.insert(0, c)
                    last = c
                    continue
                if y == Y:
                    span_ends.append(last)
                y -= 1
                g = surf[c][0] if c in surf else model_top(c)
                face = {(1, 0): "east", (-1, 0): "west", (0, 1): "south", (0, -1): "north"}[
                    (-along[0] * dirn, -along[1] * dirn)]
                for o in (-1, 0, 1):
                    cc = (c[0] + across[0] * o, c[1] + across[1] * o)
                    stairs[cc] = (y, face)
                if y <= g or k > 16:
                    break
        for (x, z) in deck:
            above[(x, Y, z)] = "polished_andesite"
            edge = (x - cells[0][0]) * across[0] + (z - cells[0][1]) * across[1]
        # rails or glass walls along both long sides
        for c in cells:
            for o in (-2, 2):
                x, z = c[0] + across[0] * o, c[1] + across[1] * o
                above[(x, Y, z)] = "light_gray_concrete"
                if covered:   # 5 of air inside, to ride across (rage-monza, clearance pass)
                    for k in (1, 2, 3, 4, 5):
                        above[(x, Y + k, z)] = "light_gray_stained_glass_pane" if k < 5 else "light_gray_concrete"
                else:
                    above[(x, Y + 1, z)] = "iron_bars"
            if covered:
                for o in (-1, 0, 1):
                    for k in (1, 2, 3, 4, 5):
                        above.setdefault((c[0] + across[0] * o, Y + k, c[1] + across[1] * o), "air")
                    above[(c[0] + across[0] * o, Y + 6, c[1] + across[1] * o)] = "light_gray_concrete"
                above[(c[0] + across[0] * -2, Y + 6, c[1] + across[1] * -2)] = "smooth_stone_slab"
                above[(c[0] + across[0] * 2, Y + 6, c[1] + across[1] * 2)] = "smooth_stone_slab"
        for (x, z), (y, face) in stairs.items():
            above[(x, y + 1, z)] = f"polished_andesite_stairs[facing={face}]"
            above[(x, y, z)] = "polished_andesite"
            for k in (2, 3, 4):
                if (x, y + k, z) not in above:
                    above[(x, y + k, z)] = "air"
            piers[(x, z)] = (y - 1, "stone_bricks")
        for c, (y, face) in stairs.items():
            pass
        # towers: the two ends of the span stand on piers to the ground
        for end in span_ends:
            for o in (-2, -1, 0, 1, 2):
                c = (end[0] + across[0] * o, end[1] + across[1] * o)
                if c not in lap_track:
                    piers[c] = (Y - 1, "light_gray_concrete")
        info.append((wid, Y, under, len(stairs)))
    # the path beside the banking over the lap: a walkway at the banking's inner-edge height
    cells = geo.line(FRAME, BY_ID[SIDE_PATH]["points"])
    for c in cells:
        near = [oval[(c[0] + a, c[1] + b)]["y"] for a in range(-6, 7) for b in range(-6, 7)
                if (c[0] + a, c[1] + b) in oval and oval[(c[0] + a, c[1] + b)].get("over")]
        if not near or c in oval:
            continue
        Y = min(near)
        for a in (-1, 0, 1):
            for b in (-1, 0, 1):
                cc = (c[0] + a, c[1] + b)
                if cc in oval:
                    continue
                above[(cc[0], Y, cc[1])] = "polished_andesite"
                above[(cc[0], Y - 1, cc[1])] = "smooth_stone"
                if cc not in lap_track:
                    piers[cc] = (Y - 2, "andesite")
    return info


def _under(t):
    return t.get("tunnel") in ("yes", "culvert") or (t.get("layer", "0").lstrip("-").isdigit()
                                                     and int(t.get("layer", "0")) < 0)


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


def tunnels(surf, solid, oval, tops):
    """Walkable tunnels where the map has them under the lap, the pit lane or the oval: 5 of
    air (a rider on a horse), lit, walled and roofed, with open ramps to grade."""
    carve = {}
    built = []
    top = lambda c: tops.get(c, model_top(c))
    hard = {c for c in solid if surf[c][1] != GRASS} | {c for c, o in oval.items()
                                                         if not o.get("over") and o["y"] - 3 - model_top(c) < LIFT_AIR}
    for wid in TUNNELS:
        f = BY_ID[wid]
        if f["points"][0] == f["points"][-1] or f["tags"].get("area") == "yes":
            continue
        foot = f["tags"].get("highway") in ("footway", "path", "steps", "cycleway")
        H, half = (TUNNEL_AIR, 1) if foot else (TUNNEL_AIR, 2)
        pts = f["points"]
        a, b = xz(*pts[0]), xz(*pts[1])
        c2, d2 = xz(*pts[-2]), xz(*pts[-1])

        def ext(p, q, m):
            L_ = math.hypot(q[0] - p[0], q[1] - p[1]) or 1
            return (q[0] + (q[0] - p[0]) / L_ * m, q[1] + (q[1] - p[1]) / L_ * m)
        start = latlon(*ext(b, a, 20))
        end = latlon(*ext(c2, d2, 20))
        cells = four_connected(geo.line(FRAME, [start] + pts + [end]))

        def across(k):
            x, z = cells[k]
            dx = (cells[k + 1][0] - x) if k + 1 < len(cells) else (x - cells[k - 1][0])
            ax, az = (0, 1) if dx else (1, 0)
            return [(x + ax * o, z + az * o) for o in range(-half - 1, half + 2)]
        under = [k for k in range(len(cells)) if any(c in hard for c in across(k))]
        if not under:
            continue
        k1, k2 = min(under), max(under)
        Tt = min(top(c) for k in range(k1, k2 + 1) for c in across(k))
        floor = Tt - 2 - H
        floors = {k: floor for k in range(k1, k2 + 1)}
        for direction, rng in ((-1, range(k1 - 1, -1, -1)), (1, range(k2 + 1, len(cells)))):
            steps = 0
            for k in rng:
                steps += 1
                fl = floor + steps // 3
                if fl >= top(cells[k]):
                    break
                floors[k] = fl
        for k, fl in floors.items():
            x, z = cells[k]
            if k + 1 < len(cells):
                dx = cells[k + 1][0] - x
            else:
                dx = x - cells[k - 1][0]
            ax, az = (0, 1) if dx else (1, 0)
            covered = k1 <= k <= k2
            g_line = top((x, z))
            for o in range(-half - 1, half + 2):
                c = (x + ax * o, z + az * o)
                g = max(top(c), g_line)
                if abs(o) == half + 1:
                    yt = (Tt - 1) if covered else g
                    for y in range(fl, yt + 1):
                        if carve.get((c[0], y, c[1])) != "air":
                            carve[(c[0], y, c[1])] = "stone_bricks"
                    continue
                carve[(c[0], fl, c[1])] = "polished_andesite" if foot else "gray_concrete"
                carve[(c[0], fl - 1, c[1])] = "stone"
                ceiling = fl + H
                for y in range(fl + 1, ceiling + 1):
                    carve[(c[0], y, c[1])] = "air"
                if covered:
                    carve[(c[0], ceiling + 1, c[1])] = "sea_lantern" if o == 0 and k % 6 == 0 else "stone_bricks"
                else:
                    for y in range(ceiling + 1, g + 2):
                        carve[(c[0], y, c[1])] = "air"
        built.append((wid, floor, Tt))
    for (x, y, z), b in list(carve.items()):
        col = (x, z)
        if col in hard and y >= top(col) - (1 if b == "air" else 0):
            del carve[(x, y, z)]
    for (x, y, z), b in list(carve.items()):
        col = (x, z)
        if b == "air" and col in hard and y == top(col) - 2:
            carve[(x, y + 1, z)] = "stone_bricks"
    print("tunnels", built)
    return carve


def check(p):
    """Room to ride under: for every structure column over a surface, the air under it."""
    bad = []
    for (x, y, z), b in p.above.items():
        c = (x, z)
        if b == "air" or c not in p.surf:
            continue
        ys = p.surf[c][0]
        if y - ys - 1 in (1, 2, 3) and not any((x, yy, z) in p.above and p.above[(x, yy, z)] != "air"
                                               for yy in range(ys + 1, y)):
            if b not in ("iron_bars", "light_gray_concrete", "black_wool", "red_wool", "white_wool",
                         "blue_wool", "andesite_wall", "orange_concrete", "white_concrete") \
                    and not b.endswith("stairs]") and "stairs" not in b:
                bad.append((x, y, z, b, ys))
    return bad


def load(rebuild=False):
    if CACHE.exists() and not rebuild:
        return pickle.loads(CACHE.read_bytes())
    p = build_plan()
    CACHE.write_bytes(pickle.dumps(p))
    return p


if __name__ == "__main__":
    import plan as _plan
    p = _plan.load(rebuild=True)
    bad = check(p)
    print("low structures over a surface:", len(bad), bad[:10])
