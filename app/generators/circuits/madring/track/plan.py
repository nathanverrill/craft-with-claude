"""The plan of Madring's track corridor, column by column (keralis-madring).

A street circuit on real streets round IFEMA Madrid and the new Valdebebas section: the main
straight past the pit lane, the raceway corner in the south-west, Calle de Ribera del Sena north,
the first one-way tunnel under the M-11, Calle de Francisco Umbral, the Valdebebas loop with the
banked La Monumental at its north tip, the second tunnel back under the M-11, the link north of
IFEMA and the halls' service roads back to the straight.

The plan follows the city way: street hierarchy first (race road widths per street, centre shifts
measured against the pit lane), then the plots (race road, kerbs, verges, run-off, walls), then
the street fronts (concrete walls with debris fencing, retaining walls in the cuttings), then the
set pieces (La Monumental banked in half-block steps, the two tunnels with the motorway deck over
them, grid, gantry, pit lane and pit wall), then the street life moved aside for race weekend
(lamp posts, stacked bins, TecPro walls at street corners, marshal light panels).

Everything is in metres and turned into blocks through the frame (`m()`), so the plan holds at
any F["scale"]. Run from app/ with PYTHONPATH=.:builds/madring/track.
"""
import heapq
import math
import pickle
from pathlib import Path

from line import FRAME, OSM, SCALE, Line, chain, ground_m, lap_xz, m, smooth
from bridge import geo

HERE = Path(__file__).resolve().parent
CACHE = HERE / "plan.pickle"

KERB = 1.0          # m, kerb outside the white line at corners
VERGE = 1.0         # m, between the white line (or kerb) and the wall
REACH = 30          # m, columns looked at either side of the centre line
SLOPE = 4           # m, easing to the ground beyond the corridor
PIT_HALF = 6.0      # m, pit lane 12 m (fast lane and working lane)
LIFT = 3            # gantry lifted for riders (7 blocks of air under the light panel)
CORNER_R = 200      # m, a bend tighter than this gets kerbs

# Race road width (m, white line to white line) and the centre's shift off the lap line (m, + to
# the left of travel), by map s (the lap file's metres from the main straight's east end).
SEGMENTS = [(0, 565, 15, 4.5),        # main straight: shifted south, clear of the pit lane
            (565, 827, 15, 0.0),      # the mapped raceway corner in the south-west
            (827, 1271, 13, 0.0),     # Calle de Ribera del Sena (3 lanes)
            (1271, 1425, 13, 0.0),    # raceway link
            (1425, 1740, 12, 0.0),    # Ribera del Sena (2 lanes) and the jink to the tunnel
            (1740, 1860, 12, 0.0),    # tunnel 1 under the M-11 (one way)
            (1860, 2061, 12, 0.0),    # Calle de Francisco Umbral
            (2061, 4230, 15, 0.0),    # the Valdebebas loop, purpose built
            (4230, 4400, 12, 0.0),    # tunnel 2 under the M-11 (one way)
            (4400, 4678, 14, 0.0),    # the link north of IFEMA
            (4678, 5320, 12, 0.0),    # IFEMA's service roads east of the halls
            (5320, 5460, 14, 4.5)]    # down to the south-east corner, pit entry on the right
# Run-off (m of asphalt beyond the verge on the outside of a corner) by map s range
RUNOFF = [(565, 827, 8), (2061, 4230, 10)]
# La Monumental: the long banked right at the Valdebebas loop's north tip (map s), 24 % banking
MONUMENTAL = (2665, 3140)
BANK = 0.24
BANK_EASE = 40      # m, the banking grows from flat over this length at each end
# The two one-way tunnels under the M-11 (map s of the OSM tunnel ways)
TUNNELS = [(1769, 1838), (4249, 4376)]
TUNNEL_AIR = 5      # blocks of air over the tunnel road (rule: 4)
DECK = 2            # roof thickness: soffit, then the motorway's surface
RAMP = 85           # m, approach grade into the cutting at each end
START_LINE = 300    # m along the built lap (guessed: opposite the middle of the pit lane)
GANTRY = START_LINE + 10
GRID_FRONT = 3
POLE_SIDE = +1      # pole on the left (south, the inside of turn 1's left) - guessed
COL_OFFSET = 3.5
PIT_WAY = 1552567031

ASPHALT, LINE, RACING, DITHER, KERB_R, KERB_W, RUNOFF_A, VERGE_K, SIDEWALK, TUNNEL_FLOOR = range(10)
GRIDBOX = 100
SURF = {ASPHALT: "gray_concrete", LINE: "white_concrete", RACING: "black_concrete",
        KERB_R: "red_concrete", KERB_W: "white_concrete", RUNOFF_A: "gray_concrete",
        VERGE_K: "light_gray_concrete", SIDEWALK: "smooth_stone", GRIDBOX: "white_concrete",
        TUNNEL_FLOOR: "gray_concrete"}
# La Monumental's surface: a block and its slab, so the banking climbs in half-block steps
BANK_SURF = {ASPHALT: ("polished_andesite", "polished_andesite_slab"),
             RACING: ("polished_deepslate", "polished_deepslate_slab"),
             LINE: ("smooth_quartz", "smooth_quartz_slab"),
             KERB_W: ("smooth_quartz", "smooth_quartz_slab"),
             KERB_R: ("red_nether_bricks", "red_nether_brick_slab"),
             RUNOFF_A: ("polished_andesite", "polished_andesite_slab"),
             VERGE_K: ("smooth_stone", "smooth_stone_slab")}
RACE = (ASPHALT, RACING, DITHER, LINE, KERB_R, KERB_W, GRIDBOX, TUNNEL_FLOOR)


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


def smoothstep(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


def build_plan(verbose=True):
    L0 = Line(lap_xz(), closed=True)
    half = int(m(8) / (0.5 / SCALE))
    xs = smooth([p[0] for p in L0.pts], half, True)
    zs = smooth([p[1] for p in L0.pts], half, True)
    L = Line(list(zip(xs, zs))[::2], closed=True, h_half=60)
    ratio = L.length / L0.length
    S_MAP = lambda s: (s * ratio) % L.length          # map s -> built s
    n = len(L.pts)
    S = lambda s: L.at_s(s % L.length)

    def in_rng(s, a, b):
        return a <= s <= b if a <= b else (s >= a or s <= b)

    # heights: the smoothed ground, with each tunnel dug under the M-11 at deck level
    H = list(L.h)
    tunnels = []
    for a, b in TUNNELS:
        sa, sb = S_MAP(a), S_MAP(b)
        deck = round(max(H[i] for i in range(S(sa), S(sb) + 1)))
        road = deck - DECK - TUNNEL_AIR
        tunnels.append((sa, sb, road, deck))
        ramp = m(RAMP)
        for i in range(n):
            s = L.s[i]
            if sa <= s <= sb:
                w = 1.0
            elif sa - ramp < s < sa:
                w = smoothstep((s - (sa - ramp)) / ramp)
            elif sb < s < sb + ramp:
                w = smoothstep(((sb + ramp) - s) / ramp)
            else:
                continue
            H[i] = H[i] * (1 - w) + road * w
    T = lambda i: math.floor(H[i] + 0.5)

    def tunnel_at(s):
        for t in tunnels:
            if t[0] <= s <= t[1]:
                return t
        return None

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
    k = int(m(15) / (0.5 / SCALE))
    HW = smooth(hw_raw, k, True)
    SH = smooth(sh_raw, k, True)

    # banking factor along the lap (0 flat, 1 full) for La Monumental
    ma, mb = S_MAP(MONUMENTAL[0]), S_MAP(MONUMENTAL[1])
    ease = m(BANK_EASE)
    BF = []
    for i in range(n):
        s = L.s[i]
        BF.append(smoothstep(min((s - ma) / ease, (mb - s) / ease)) if ma <= s <= mb else 0.0)

    def bank_h(i, d):
        """Banked height in blocks (half-block steps) at signed offset d from the road centre.
        La Monumental turns right, so the outside (high side) is the left, +d."""
        if not BF[i]:
            return 0.0
        dd = max(-HW[i], min(HW[i] + m(KERB), d))
        h = BF[i] * BANK * (dd + HW[i])
        return math.floor(h * 2 + 0.5) / 2

    # corners: stretches tighter than CORNER_R, from the smoothed curvature
    kr = smooth(L.k, 20, True)
    corners = []
    i = 0
    tight = [abs(v) > 1 / m(CORNER_R) for v in kr]
    start = next(j for j in range(n) if not tight[j])
    j = 0
    while j < n:
        ii = (start + j) % n
        if tight[ii]:
            a = ii
            turn = 0.0
            while j < n and tight[(start + j) % n]:
                turn += L.k[(start + j) % n] * (0.5 / SCALE)
                j += 1
            b = (start + j - 1) % n
            sa, sb = L.s[a], L.s[b]
            if abs(math.degrees(turn)) >= 12:
                smid = (sa + (sb - sa) / 2) if sb >= sa else sa
                esc = 0
                for ra, rb, e in RUNOFF:
                    if in_rng(smid / ratio, ra, rb):
                        esc = e
                corners.append((f"C{len(corners) + 1}", sa, sb, "L" if turn > 0 else "R", esc,
                                round(math.degrees(turn))))
        j += 1

    def corner_at(s):
        for c in corners:
            a, b = c[1] - 5, c[2] + 15
            if (a <= s <= b) if c[1] <= c[2] else (s >= a or s <= b):
                return c
        return None

    P = Line(chain([PIT_WAY]), closed=False, h_override=lambda P_, raw: smooth(raw, 20, False))
    lapmap = nearest_map(L, m(REACH))
    pitmap = nearest_map(P, m(PIT_HALF + 4))
    buildings = polygon_cells(lambda t: ("building" in t or "building:part" in t
                                         or t.get("man_made") in ("tower", "mast"))
                              and t.get("building") not in ("roof",) and t.get("layer") not in ("1", "2"))
    water = polygon_cells(lambda t: t.get("leisure") == "swimming_pool" or t.get("natural") == "water"
                          or t.get("water"))
    if verbose:
        print(f"lap {L.length:.1f} m (map {L0.length:.1f}), {len(lapmap)} lap columns, {len(pitmap)} pit columns")
        for c in corners:
            print("  corner", c[0], round(c[1]), round(c[2]), c[3:])
        print("  tunnels (s in, s out, road y, deck y)", [(round(a), round(b), r, d) for a, b, r, d in tunnels])
        print("  La Monumental s", round(ma), round(mb))

    rl = [max(-m(4), min(m(4), 400 * v)) for v in kr]    # racing line, towards the inside

    # surf: col -> (y, kind, h) where h is the banking in blocks (0, 0.5, 1, ...) over y
    surf = {}
    flat = set()
    tunnel_cols = {}
    over_buildings = 0
    for col, (i, d0) in lapmap.items():
        d = d0 - SH[i]
        ad = abs(d)
        s = L.s[i]
        y = T(i)
        hw = HW[i]
        side = 1 if d > 0 else -1
        tun = tunnel_at(s)
        if tun:
            if ad < hw:
                kind = LINE if ad >= hw - m(0.5) else TUNNEL_FLOOR
                if kind == TUNNEL_FLOOR and abs(d - rl[i]) < m(0.8):
                    kind = RACING
                surf[col] = (y, kind, 0.0)
                flat.add(col)
                tunnel_cols[col] = (y, False, s, tun)
            elif ad < hw + m(1.0):
                surf[col] = (y, SIDEWALK, 0.0)     # the kerbed walkway at the wall's foot
                flat.add(col)
                tunnel_cols[col] = (y, False, s, tun)
            elif ad < hw + m(2.0):
                tunnel_cols[col] = (y, True, s, tun)   # the tunnel wall itself
            continue
        if ad < hw:
            if col in buildings:
                over_buildings += 1
            if ad >= hw - m(0.5):
                kind = LINE
            else:
                off = abs(d - rl[i])
                kind = RACING if off < m(0.8) else (DITHER if off < m(1.4) else ASPHALT)
            surf[col] = (y, kind, bank_h(i, d))
            flat.add(col)
            continue
        if col in buildings or col in water:
            continue
        c = corner_at(s)
        kerb, run = False, 0.0
        if c:
            name, a, b, turn, esc, _ = c
            inside = 1 if turn == "L" else -1
            ss = s if a <= b or s >= a else s + L.length
            if b < a:
                b += L.length
            if side == inside and a <= ss <= b:
                kerb = True
            if side == -inside and (a + b) / 2 <= ss <= b + 10:
                kerb = True
            if side == -inside and esc and a - 10 <= ss <= b + 15 and not BF[i]:
                run = m(esc)
        kw = m(KERB) if kerb else 0
        if ad < hw + kw:
            surf[col] = (y, KERB_R if int(s / 1.5) % 2 else KERB_W, bank_h(i, d))
            flat.add(col)
            continue
        if ad < hw + kw + m(VERGE) + run:
            surf[col] = (y, RUNOFF_A if run else VERGE_K, bank_h(i, d))
            flat.add(col)

    # pit lane: beside the straight on the right (north), behind the pit wall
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
            ti = bi[0]
            tx = L.pts[ti][0] + L.left(ti)[0] * SH[ti]
            tz = L.pts[ti][1] + L.left(ti)[1] * SH[ti]
            if math.hypot(tx - x, tz - z) > HW[ti] + m(PIT_HALF) - 0.5:
                track_side = 1 if (tx - x) * lx + (tz - z) * lz > 0 else -1
        y = round(P.h[j])
        ph = m(PIT_HALF)
        if not track_side:
            if abs(d) < ph and col not in surf:
                surf[col] = (y, ASPHALT, 0.0)
                flat.add(col)
            continue
        sd = d * track_side
        if ph <= sd < ph + 1:
            if col not in surf or surf[col][1] in (VERGE_K, RUNOFF_A):
                surf[col] = (y, VERGE_K, 0.0)
                flat.add(col)
                pitwall.add(col)
        elif -ph <= sd < ph:
            dash = int(P.s[j] / 3) % 2 == 0
            kind = LINE if (ph - m(7.0) <= sd < ph - m(6.4) and dash) else ASPHALT
            surf[col] = (y, kind, 0.0)
            flat.add(col)
        elif -ph - 1 <= sd < -ph and col not in surf:
            surf[col] = (y, LINE, 0.0)            # the garage-side line (the garages are zonex's)
            flat.add(col)
    sep = []
    for j, (x, z) in enumerate(P.pts):
        bi = lapmap.get((math.floor(x), math.floor(z)))
        sep.append(abs(bi[1] - SH[bi[0]]) if bi else 99)
    apart = [j for j, v in enumerate(sep) if v > m(7.5 + PIT_HALF + 1)]
    pit_lines = (apart[0] + 20, apart[-1] - 20) if apart else ()
    for j in pit_lines:
        x, z = P.pts[j]
        lx, lz = P.left(j)
        dd = -m(PIT_HALF)
        while dd < m(PIT_HALF):
            col = (math.floor(x + lx * dd), math.floor(z + lz * dd))
            if col in surf and surf[col][1] in (ASPHALT, LINE):
                surf[col] = (surf[col][0], LINE, 0.0)
            dd += 0.5

    above = {}

    def put(x, y, z, b):
        above[(x, y, z)] = b

    def top(col):
        y, _, h = surf[col]
        return y + math.ceil(h)       # the block that carries the surface (a slab when h is .5)

    # walls: precast concrete blocks with debris fencing on the outermost flat column. At the
    # outside of a street corner with no run-off, the blocks are TecPro (red and blue).
    barrier = {}
    for col in list(flat):
        if col in pitwall or col in tunnel_cols:
            continue
        y, kind, h = surf[col]
        if kind not in (RUNOFF_A, VERGE_K):
            continue
        x, z = col
        for nb in ((x + 1, z), (x - 1, z), (x, z + 1), (x, z - 1)):
            if nb not in flat and nb not in tunnel_cols:
                barrier[col] = True
                break
    tecpro = set()
    for col in barrier:
        i, d0 = lapmap.get(col, (None, 0))
        if i is None:
            continue
        c = corner_at(L.s[i])
        if c and not c[4] and not BF[i]:
            outside = -1 if c[3] == "L" else 1
            if (d0 - SH[i]) * outside > 0 and c[1] <= L.s[i] <= c[2] + 10:
                tecpro.add(col)
    for (x, z) in barrier:
        y, _, h = surf[(x, z)]
        b0 = y + math.ceil(h) + 1                            # on a slab the wall starts in the next cell
        if h % 1:
            put(x, y + math.ceil(h), z, "light_gray_concrete")   # fill the slab cell under the wall
        if (x, z) in tecpro:
            put(x, b0, z, "red_concrete" if (x + z) % 2 else "blue_concrete")
            put(x, b0 + 1, z, "blue_concrete" if (x + z) % 2 else "red_concrete")
            for kk in (2, 3):
                put(x, b0 + kk, z, "iron_bars")
            continue
        put(x, b0, z, "white_concrete" if ((x + z) // 4) % 2 else "light_gray_concrete")
        post = (x * 7 + z * 13) % 4 == 0
        for kk in (1, 2, 3):
            put(x, b0 + kk, z, "andesite_wall" if post else "iron_bars")
    for (x, z) in pitwall:
        y = surf[(x, z)][0]
        put(x, y + 1, z, "white_concrete")
        put(x, y + 2, z, "white_concrete")
        for kk in (3, 4):
            put(x, y + kk, z, "iron_bars")

    # the tunnels: concrete walls, a two-block roof (soffit, then the motorway's surface), rows of
    # lights in the soffit, a parapet over each portal for the motorway
    tunnel_pass = {}
    for col, (y, wall, s, (sa, sb, road, deck)) in tunnel_cols.items():
        x, z = col
        roof = road + TUNNEL_AIR + 1
        if wall:
            for yy in range(y + 1, roof):
                tunnel_pass[(x, yy, z)] = "smooth_stone" if yy > y + 1 else "light_gray_concrete"
        tunnel_pass[(x, roof, z)] = "smooth_stone"
        for yy in range(roof + 1, deck + 1):
            tunnel_pass[(x, yy, z)] = "gray_concrete"
        if s - sa < m(1.5) or sb - s < m(1.5):
            tunnel_pass[(x, deck + 1, z)] = "andesite_wall"
    for sa, sb, road, deck in tunnels:
        roof = road + TUNNEL_AIR + 1
        i = S(sa + m(3))
        while L.s[i] < sb - m(2):
            x, z = L.pts[i]
            lx, lz = L.left(i)
            for o in (-HW[i] + m(2), HW[i] - m(2)):
                tunnel_pass[(math.floor(x + lx * (o + SH[i])), roof, math.floor(z + lz * (o + SH[i])))] = "sea_lantern"
            i = (i + int(m(6) / (0.5 / SCALE))) % n
    above.update(tunnel_pass)

    # start line, grid
    for kk in range(0, 2):
        i = S(START_LINE + kk * 0.5)
        x, z = L.pts[i]
        lx, lz = L.left(i)
        dd = -HW[i] + 0.25
        while dd < HW[i]:
            col = (math.floor(x + lx * (dd + SH[i])), math.floor(z + lz * (dd + SH[i])))
            if col in surf:
                surf[col] = (surf[col][0], LINE, 0.0)
            dd += 0.25

    def stamp(s, d, kind):
        i = S(s)
        x, z = L.pts[i]
        lx, lz = L.left(i)
        col = (math.floor(x + lx * (d + SH[i])), math.floor(z + lz * (d + SH[i])))
        if col in surf and surf[col][1] in RACE:
            surf[col] = (surf[col][0], kind, 0.0)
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
        extra = int((nxt - s) // m(250))
        for e in range(1, extra + 1):
            filled.append(((s + (nxt - s) * e / (extra + 1)) % L.length, "L"))
    posts = []
    for s, turn in filled:
        if tunnel_at(s):
            continue
        i = S(s)
        side = -1 if turn == "L" else 1        # on the outside of the corner
        x, z = L.pts[i]
        lx, lz = L.left(i)
        dd = 0
        while dd < m(REACH):
            o = SH[i] + dd * side
            col = (math.floor(x + lx * o), math.floor(z + lz * o))
            if col in barrier and col not in tecpro:
                y, _, h = surf[col]
                b0 = y + math.ceil(h) + 1
                put(col[0], b0 + 4, col[1], "black_concrete")
                put(col[0], b0 + 3, col[1], "verdant_froglight")
                put(col[0], b0 + 2, col[1], "orange_concrete")
                put(col[0], b0 + 1, col[1], "orange_concrete")
                posts.append((round(s), col[0], y, col[1]))
                break
            if col not in flat:
                break
            dd += 0.5

    # slopes: from the flat corridor's edge to the ground, one up for one across. In a cutting
    # (ground more than a block above the corridor) the ground stays and the wall retains it.
    solid = set(flat) | set(tunnel_cols)
    edge_y = {c: (top(c) if c in surf else tunnel_cols[c][0]) for c in solid}
    dist = {c: 0.0 for c in solid}
    heap = [(0.0, c) for c in solid if c not in tunnel_cols]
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
        if nat > ye + 1:
            continue                                   # a cutting: leave the ground, the wall holds it
        tgt = max(min(nat, ye + math.floor(dv)), ye - math.floor(dv))
        if tgt != nat:
            slope[c] = tgt
    for c, y in slope.items():
        surf[c] = (y, SIDEWALK, 0.0)

    # street life moved aside for the race: lamp posts and stacked bins behind the walls on the
    # street stretches (not on the purpose-built Valdebebas loop), every ~36 m, alternating sides
    street = [(827, 2061), (4400, 5460), (0, 565)]
    lamps = []
    s = 0.0
    side = 1
    while s < L.length:
        sm = s / ratio
        if any(a <= sm < b for a, b in street) and not tunnel_at(s) and not corner_at(s):
            i = S(s)
            x, z = L.pts[i]
            lx, lz = L.left(i)
            o = HW[i] + m(VERGE) + m(2.5)
            for extra in (0, 1, 2):
                oo = SH[i] + side * (o + extra)
                col = (math.floor(x + lx * oo), math.floor(z + lz * oo))
                if col in flat or col in buildings or col in water or col in pitmap:
                    continue
                gy0 = surf[col][0] if col in surf else model_top(col)
                if abs(gy0 - T(i)) > 3:
                    break
                if int(s / m(24)) % 3 != 2:
                    for kk in (1, 2, 3, 4):
                        put(col[0], gy0 + kk, col[1], "andesite_wall")
                    put(col[0], gy0 + 5, col[1], "polished_andesite")
                    put(col[0], gy0 + 6, col[1], "lantern")
                    lamps.append(col)
                else:
                    put(col[0], gy0 + 1, col[1], "green_terracotta")       # bins pushed together
                    put(col[0], gy0 + 2, col[1], "dark_oak_trapdoor[half=bottom]")
                break
            side = -side
        s += m(24)

    # nothing on the race surface: drop structure there, except what is far enough above
    for (x, y, z), blk in list(above.items()):
        c = (x, z)
        if c in surf and surf[c][1] in RACE and y <= top(c) + 4 and (x, y, z) not in tunnel_pass:
            del above[(x, y, z)]

    plan = Plan()
    plan.surf = surf
    plan.above = above
    plan.slope = set(slope)
    plan.flat = solid
    plan.tunnel_cols = {c: v[:2] + (v[3][2], v[3][3]) for c, v in tunnel_cols.items()}
    plan.tunnels = tunnels
    plan.keep_clear = buildings
    plan.barrier = set(barrier)
    plan.pitwall = pitwall
    plan.lap_len = L.length
    plan.posts = posts
    plan.lamps = lamps
    plan.corners = corners
    plan.monumental = (ma, mb)
    plan.over_buildings = over_buildings
    plan.lap_pts = [(L.s[i], L.pts[i], H[i]) for i in range(0, n, 20)]
    plan.pit_pts = [(P.s[j], P.pts[j], P.h[j]) for j in range(0, len(P.pts), 20)]
    plan.gantry = (gx, gy, gz)
    if verbose:
        banked = sum(1 for v in surf.values() if v[2])
        print(f"{len(surf)} surface columns ({len(slope)} slope, {banked} banked), {len(above)} structure blocks, "
              f"{len(barrier)} wall ({len(tecpro)} TecPro), {len(pitwall)} pit wall, {len(posts)} light panels, "
              f"{len(lamps)} lamps, {len(tunnel_cols)} tunnel columns, race surface over building footprints {over_buildings}")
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
