"""Monaco's set pieces (keralis): the race-week buildings, the pool, the yachts, and
the extra pieces on the named landmarks. Each is a plan.Building of its own kind,
built here into a gen.Out, so tile.py cuts and puts it like any other.

Read from the photos (IGN, about 0.43 m a pixel) and the map; what is guessed is
in app/builds/f1_issues.md.
"""
import math
import random

from . import gen
from . import plan as P

N4 = gen.N4
DIRS = gen.DIRS

POOL = 167625723
SPORTS = 197170037
DIVING = 952067351
HARBOUR = 2221179
TEAMS = ["blue_concrete", "red_concrete", "cyan_concrete", "orange_concrete", "green_concrete",
         "light_blue_concrete", "white_concrete", "gray_concrete", "black_concrete", "lime_concrete",
         "pink_concrete"]  # back walls of the eleven garages' blocks (team colours, no names)


def _synthetic(fid, name, cells, kind):
    f = {"kind": "way", "id": fid, "tags": {"name": name}}
    return P.Building(f, cells, kind)


def _foot():
    s = set()
    for b in P.load():
        if b.kind not in KINDS:
            s |= b.cells
    return s


def dist_to(line, x, z):
    best, bi = 1e18, 0
    for i, (lx, lz) in enumerate(line):
        d = (lx - x) ** 2 + (lz - z) ** 2
        if d < best:
            best, bi = d, i
    return math.sqrt(best), bi


def land(x, z):
    """Dry ground: the photo where it covers (the water is dark; the paddock and the quays
    at about 1 m read as water in the scan), else the scan (sea at or under about 1.3 m)."""
    c = P.photo_rgb(x, z)
    if c:
        lum = 0.3 * c[0] + 0.59 * c[1] + 0.11 * c[2]
        if lum < 95:
            return False
        if lum > 215:  # a white hull, or a white roof: the scan decides
            g = P._sample(P.GROUND, x, z)
            return g is not None and g > 1.3
        return True
    g = P._sample(P.GROUND, x, z)
    return g is not None and g > 1.3


# -- where the pieces go --------------------------------------------------------------------

def tight_keepout():
    """rage's planned corridor itself (surface, kerbs, verges, barriers, pit apron), and a
    5 m band round the lap and pit-lane lines: for the race-week pieces that stand right
    against the barriers."""
    surf, _ = P.rage()
    return set(surf) | P._band(P.LAP_LINE, P.blocks(5.0)) | P._band(P.PIT_LINE, P.PIT_RADIUS)


def pit_cells():
    """The pit building: the strip on the harbour side of the pit lane, between it and the
    Piscine-Rascasse run, where the photos show the garages' long white roofs."""
    keep = tight_keepout()
    foot = _foot()
    pit = P._way_line(850261588)
    out = set()
    for x in range(1600, 1730):
        for z in range(11660, 11850):
            if (x, z) in keep or (x, z) in foot:
                continue
            d, i = dist_to(pit[::2], x + 0.5, z + 0.5)
            if d > P.PIT_RADIUS + P.blocks(16):
                continue
            i *= 2
            a, b = pit[max(0, i - 2)], pit[min(len(pit) - 1, i + 2)]
            cross = (b[0] - a[0]) * (z + 0.5 - a[1]) - (b[1] - a[1]) * (x + 0.5 - a[0])
            # the harbour side of the lane: east of it as it runs south
            if cross * (1 if b[1] > a[1] else -1) < 0:
                out.add((x, z))
    out |= quay_pit_cells(pit)
    out = {c for c in out if sum((c[0] + dx, c[1] + dz) in out for dx in (-1, 0, 1) for dz in (-1, 0, 1)) >= 6}
    # the strip in its pieces along the lane: every piece big enough for garages
    return _pieces(out, 40)


def _pieces(cells, n):
    out, seen = set(), set()
    for c in cells:
        if c in seen:
            continue
        comp, stack = set(), [c]
        while stack:
            q = stack.pop()
            if q in comp or q not in cells:
                continue
            comp.add(q)
            stack += [(q[0] + dx, q[1] + dz) for dx, dz in N4]
        seen |= comp
        if len(comp) >= n:
            out |= comp
    return out


def _side(line, i, x, z):
    a, b = line[max(0, i - 2)], line[min(len(line) - 1, i + 2)]
    cross = (b[0] - a[0]) * (z + 0.5 - a[1]) - (b[1] - a[1]) * (x + 0.5 - a[0])
    return cross * (1 if b[1] > a[1] else -1) < 0  # the harbour side of the lane


def quay_pit_cells(pit):
    """Since scar paved the paddock quay (y 64): free quay cells on the harbour side of the
    pit lane, nearer the lane than the lap, within 16 m of the lane's edge."""
    try:
        from . import paddock_map as M
        fr, _ = M.free()
    except Exception as e:
        print("no paddock survey:", e)
        return set()
    lap = P.LAP_LINE[::4]
    out = set()
    for (x, z) in fr:
        if not 11555 <= z <= 11850:
            continue
        dp, i = dist_to(pit[::2], x + 0.5, z + 0.5)
        dl, _ = dist_to(lap, x + 0.5, z + 0.5)
        if dp < dl and dp < P.PIT_RADIUS + P.blocks(16) and _side(pit, i * 2, x, z):
            out.add((x, z))
    return out


def paddock_cells(pitc):
    """The quay beyond the Piscine-Rascasse run, to the marina's edge: free cells, cut into
    team units 10 x 14 with 3-block lanes between them (keralis-modular: one unit, repeated)."""
    try:
        from . import paddock_map as M
        fr, _ = M.free()
    except Exception:
        return []
    pit = P._way_line(850261588)[::2]
    lap = P.LAP_LINE[::4]
    pad = set()
    for (x, z) in fr:
        if not (1655 <= x <= 1690 and 11610 <= z <= 11800) or (x, z) in pitc:
            continue
        if dist_to(lap, x + 0.5, z + 0.5)[0] < dist_to(pit, x + 0.5, z + 0.5)[0]:
            pad.add((x, z))
    units = []
    used = set()
    for z0 in range(11590, 11800, 17):
        for x0 in range(1655, 1705, 13):
            rect = {(x, z) for x in range(x0, x0 + 10) for z in range(z0, z0 + 14)}
            cs = (rect & pad) - used
            if len(cs) < 0.6 * len(rect):
                continue
            cs = _biggest(cs)
            if len(cs) >= 50:
                units.append(cs)
                used |= cs
    return units


def _biggest(cells):
    seen, best = set(), set()
    for c in cells:
        if c in seen:
            continue
        comp, stack = set(), [c]
        while stack:
            p = stack.pop()
            if p in comp or p not in cells:
                continue
            comp.add(p)
            stack += [(p[0] + dx, p[1] + dz) for dx, dz in N4]
        seen |= comp
        if len(comp) > len(best):
            best = comp
    return best


def stand_cells(box):
    keep = P.keepout()
    foot = _foot()
    pool = P._cells(P.BY_ID[("way", SPORTS)])
    x0, z0, x1, z1 = box
    return _biggest({(x, z) for x in range(x0, x1 + 1) for z in range(z0, z1 + 1)
                     if (x, z) not in keep and (x, z) not in foot and (x, z) not in pool and land(x, z)})


# Grandstands seen in the photos as long white temporary structures (race-week, unmapped):
# T, between the pit lane and the pool, facing the pits and the main straight.
STANDS = [("Tribune T", (1598, 11590, 1626, 11668), "west")]


PADDOCK = (1655, 11640, 1760, 11815)  # the quay between the Piscine-Rascasse run and the harbour


def paddock_units():
    """The paddock's temporary team buildings: the white roofs in the photos on the quay,
    each cluster a unit of its own."""
    keep = P.keepout()
    foot = _foot()
    x0, z0, x1, z1 = PADDOCK
    white = set()
    for x in range(x0, x1 + 1):
        for z in range(z0, z1 + 1):
            if (x, z) in keep or (x, z) in foot:
                continue
            c = P.photo_rgb(x, z)
            if c and min(c) > 205:
                white.add((x, z))
    grown = {(x + dx, z + dz) for (x, z) in white for dx in (-1, 0, 1) for dz in (-1, 0, 1)}
    closed = {c for c in grown if all((c[0] + dx, c[1] + dz) in grown for dx in (-1, 0, 1) for dz in (-1, 0, 1))}
    closed = {c for c in closed if c not in keep and c not in foot}
    units, seen = [], set()
    for c in closed:
        if c in seen:
            continue
        comp, stack = set(), [c]
        while stack:
            q = stack.pop()
            if q in comp or q not in closed:
                continue
            comp.add(q)
            stack += [(q[0] + dx, q[1] + dz) for dx, dz in N4]
        seen |= comp
        if len(comp) < 40:
            continue
        ring = {(q[0] + dx, q[1] + dz) for q in comp for dx in (-3, 0, 3) for dz in (-3, 0, 3)} - comp
        dark = 0
        for q in ring:
            pc = P.photo_rgb(*q)
            if pc and 0.3 * pc[0] + 0.59 * pc[1] + 0.11 * pc[2] < 95:
                dark += 1
        if dark < 0.08 * len(ring):  # boats are white too, but sit in dark water
            units.append(comp)
    return units


def load():
    out = []
    pc = pit_cells()
    if pc:
        out.append(_synthetic(-5001, "pit building", pc, "pits"))
    for k, u in enumerate(paddock_cells(pc)):
        b = _synthetic(-5300 - k, "paddock unit", u, "unit")
        out.append(b)
    for k, (name, box, facing) in enumerate(STANDS):
        cs = stand_cells(box)
        if len(cs) > 40:
            b = _synthetic(-5100 - k, name, cs, "stand")
            b.facing = facing
            out.append(b)
    sc = P._cells(P.BY_ID[("way", SPORTS)])
    out.append(_synthetic(-5200, "Stade Nautique Rainier III", sc - P.keepout(), "pool"))
    out += yachts()
    return out


# -- the yachts --------------------------------------------------------------------------------

HULLS = ["white_concrete"] * 6 + ["blue_concrete", "light_gray_concrete", "black_concrete"]


def water_cells():
    """The harbour's open water: inside Port Hercule, not a pier, a quay or a building,
    reading as water in the scan."""
    hb = P._cells(P.BY_ID[("relation", HARBOUR)])
    piers = set()
    for f in P.OSM:
        if f["tags"].get("man_made") in ("pier", "breakwater", "quay") and f["kind"] in ("way", "relation"):
            piers |= P._cells(f)
            if f["kind"] == "way" and f.get("points") and f["points"][0] != f["points"][-1]:
                for x, z in P._dense(f["points"], False):
                    for dx in (-1, 0, 1):
                        for dz in (-1, 0, 1):
                            piers.add((math.floor(x) + dx, math.floor(z) + dz))
    foot = _foot()
    keep = P.keepout()
    return {c for c in hb if c not in piers and c not in foot and c not in keep and not land(*c)}, piers


def yachts():
    """Moored stern-to along every pier and quay edge, as Monaco moors them: a row of
    hulls at right angles to the edge, longer where the water is wider, a mega-yacht
    or two where there is room."""
    water, piers = water_cells()
    rng = random.Random(1929)
    taken = set()
    out = []
    edges = []
    for (x, z) in water:
        for dx, dz in N4:
            nb = (x - dx, z - dz)
            if nb not in water and (nb in piers or land(*nb)):
                edges.append((x, z, dx, dz))  # (dx, dz) points away from the edge into the water
    edges.sort(key=lambda e: (e[2], e[3], e[0] if e[2] == 0 else e[1], e[1] if e[2] == 0 else e[0]))
    for (x, z, dx, dz) in edges:
        if (x, z) in taken:
            continue
        avail = 0
        while avail < 90 and (x + dx * avail, z + dz * avail) in water and \
                (x + dx * avail, z + dz * avail) not in taken:
            avail += 1
        if avail < 10:
            continue
        L = int(min(avail * 0.42, 48) * rng.uniform(0.6, 1.0))
        if L < 8:
            continue
        B = max(3, round(L / 4.2))
        sx, sz = -dz, dx  # across the hull
        cells = {}
        ok = True
        for u in range(1, L + 1):
            half = B / 2 if u < 0.62 * L else max(0.6, B / 2 * (L - u) / (0.38 * L))
            for v in range(-B // 2, B - B // 2):
                if abs(v + 0.5) > half + 0.01:
                    continue
                c = (x + dx * u + sx * v, z + dz * u + sz * v)
                if c not in water or c in taken:
                    ok = False
                    break
                cells[c] = (u, v + 0.5, half)
            if not ok:
                break
        if not ok or len(cells) < 20:
            continue
        for c in cells:
            taken.add(c)
            for ax, az in N4:
                taken.add((c[0] + ax, c[1] + az))  # a block of water between hulls
        b = _synthetic(-6000 - len(out), "yacht", set(cells), "yacht")
        b.hull = (x, z, dx, dz, L, B, cells, rng.choice(HULLS), rng.random())
        out.append(b)
    return out


def build_yacht(b):
    x, z, dx, dz, L, B, cells, hull, r = b.hull
    o = gen.Out()
    o.style, o.H, o.over = "yacht", 4, set()
    o.hy = {c: (62, 63) for c in cells}
    big = L >= 28
    for c, (u, v, half) in cells.items():
        cx, cz = c
        edge = abs(v) > half - 1
        o.set(cx, 61, cz, hull)
        o.set(cx, 62, cz, hull if edge or u <= 1 else "white_concrete")
        if edge or u <= 1:
            o.set(cx, 63, cz, hull if hull != "white_concrete" else "white_concrete")
        else:
            o.set(cx, 63, cz, "stripped_birch_wood" if u < 4 else "smooth_quartz")
        # the superstructure: set back from the sides and the bow, a deck higher on the big ones
        if 0.18 * L < u < 0.7 * L and abs(v) <= half - 1.5:
            band = abs(v) > half - 2.5 or u < 0.18 * L + 1.5
            o.set(cx, 64, cz, "gray_stained_glass" if band else "white_concrete")
            o.set(cx, 65, cz, "white_concrete")
            if big and 0.25 * L < u < 0.6 * L and abs(v) <= half - 2:
                band2 = abs(v) > half - 3 or u < 0.25 * L + 1.5
                o.set(cx, 66, cz, "gray_stained_glass" if band2 else "white_concrete")
                o.set(cx, 67, cz, "smooth_quartz_slab[type=bottom]")
            else:
                o.set(cx, 66, cz, "smooth_quartz_slab[type=bottom]" if not big else "air")
    if big:  # a mast on the upper deck
        u = int(0.45 * L)
        mx, mz = x + dx * u, z + dz * u
        if (mx, mz) in cells:
            for y in (68, 69, 70):
                o.set(mx, y, mz, "iron_bars")
    return o


# -- the pit building ----------------------------------------------------------------------------

def build_pits(b):
    """Garages on the ground floor open onto the pit lane (5 blocks of air: a rider fits),
    team back walls in team colours (no names), hospitality behind glass above, a roof
    terrace with a glass rail."""
    o = gen.Out()
    cells = b.cells
    bnd = gen.boundary(cells)
    surf, _ = P.rage()
    keep = P._band(P.PIT_LINE, P.PIT_RADIUS + 1.5) | {c for c, v in surf.items() if v[1] == 6}
    keep -= cells
    pit = P._way_line(850261588)
    o.style, o.over = "pits", set()
    o.hy = {}
    g0 = min(P.ground_y(*c) for c in cells)
    for (x, z) in cells:
        g = P.ground_y(x, z)
        o.hy[x, z] = (g, g + 11)
    for (x, z) in cells:
        g = P.ground_y(x, z)
        top = g + 11
        o.cols[x, z] = (g, "smooth_stone")
        lane = (x, z) in bnd and any((x + dx, z + dz) in keep for dx, dz in N4)
        _, i = dist_to(pit[::3], x + 0.5, z + 0.5)
        s = i * 3 / 2  # metres along the lane
        if (x, z) in bnd:
            for y in range(g, top + 1):
                k = y - g
                if lane:
                    if k == 0:
                        blk = "smooth_stone"
                    elif k <= 5:
                        blk = "light_gray_concrete" if int(s) % 6 == 0 else "air"  # garage door openings
                    elif k == 6:
                        blk = "white_concrete"
                    elif k <= 9:
                        blk = "light_blue_stained_glass" if int(s) % 4 else "white_concrete"
                    elif k == 10:
                        blk = "white_concrete"
                    else:
                        blk = "glass_pane"
                else:
                    blk = "white_concrete" if k not in (7, 8) or (x + z) % 4 == 0 else "light_gray_stained_glass"
                    if k == 11:
                        blk = "glass_pane"
                o.set(x, y, z, blk)
        else:
            o.set(x, g, z, "polished_andesite")
            for y in range(g + 1, g + 6):
                o.set(x, y, z, "air")
            o.set(x, g + 6, z, "white_concrete")  # the floor of the hospitality level
            for y in range(g + 7, g + 10):
                o.set(x, y, z, "air")
            o.set(x, g + 10, z, "smooth_stone")  # the roof terrace
            o.set(x, g + 11, z, "air")
    # back walls: team colours, eight cells in from the lane
    lane_cells = [c for c in bnd if any((c[0] + dx, c[1] + dz) in keep for dx, dz in N4)]
    ls = set(lane_cells)
    for (x, z) in lane_cells:
        nx, nz = bnd[x, z]
        ix, iz = (1 if nx < 0 else -1 if nx > 0 else 0), (1 if nz < 0 else -1 if nz > 0 else 0)
        _, i = dist_to(pit[::3], x + 0.5, z + 0.5)
        team = TEAMS[int(i * 3 / 2 / 16) % len(TEAMS)]
        for depth in range(1, 9):
            c = (x + ix * depth, z + iz * depth)
            if c not in cells or c in bnd:
                break
            g = P.ground_y(*c)
            if depth == 8:
                for y in range(g + 1, g + 6):
                    o.set(c[0], y, c[1], team)
            elif depth == 1:
                o.set(c[0], g, c[1], "light_gray_concrete")
            else:
                o.set(c[0], g, c[1], "polished_andesite" if depth % 3 else team)
    # roof units
    rng = random.Random(5001)
    inner = [c for c in cells if c not in bnd]
    rng.shuffle(inner)
    for (x, z) in inner[: max(1, len(inner) // 120)]:
        g = P.ground_y(x, z)
        o.set(x, g + 11, z, "light_gray_concrete")
    o.H = 11
    return o


# -- grandstands --------------------------------------------------------------------------------

def build_stand(b):
    """Temporary steel stand: rows rising one block every two away from the track, blue
    seats (stairs, backs to the next row), white walkways, a front parapet, blue side
    walls, scaffolding legs under the rake every few blocks."""
    o = gen.Out()
    cells = b.cells
    o.style, o.over = "stand", set()
    fx, fz = {"west": (-1, 0), "east": (1, 0), "north": (0, -1), "south": (0, 1)}[b.facing]
    p0 = min(-(c[0] * fx + c[1] * fz) for c in cells)
    o.hy = {}
    g0 = max(P.ground_y(*c) for c in cells)
    for (x, z) in cells:
        d = -(x * fx + z * fz) - p0  # rows back from the front edge
        row = d // 2
        seat_y = g0 + 2 + row
        o.hy[x, z] = (P.ground_y(x, z), seat_y + 1)
        side = any((x + dx, z + dz) not in cells for dx, dz in ((fz, fx), (-fz, -fx)))
        back = (x - fx, z - fz) not in cells
        g = P.ground_y(x, z)
        o.cols[x, z] = (g, "light_gray_concrete")
        if d == 0:
            for y in range(g + 1, g0 + 3):
                o.set(x, y, z, "white_concrete")
            o.set(x, g0 + 3, z, "glass_pane")
            continue
        if side or back:
            for y in range(g + 1, seat_y + 3):
                o.set(x, y, z, "blue_concrete")
            continue
        if d % 2 == 1:
            o.set(x, seat_y, z, f"dark_prismarine_stairs[facing={DIRS[(-fx, -fz)]},half=bottom]")
        else:
            o.set(x, seat_y, z, "smooth_quartz_slab[type=top]" if row else "white_concrete")
        if (x + z) % 4 == 0:
            for y in range(g + 1, seat_y):
                o.set(x, y, z, "scaffolding")
        else:
            for y in range(g + 1, seat_y):
                o.set(x, y, z, "air")
    o.H = max(r - g for g, r in o.hy.values())
    return o


# -- the swimming-pool complex ------------------------------------------------------------------

def build_pool(b):
    """The Stade Nautique Rainier III: a 50 m basin lined white and blue with lane lines,
    the deck round it with loungers, the pavilion at its north end with a roof terrace
    under parasols, the diving tower at the south end."""
    o = gen.Out()
    o.style, o.over = "pool", set()
    pool = P._cells(P.BY_ID[("way", POOL)])
    dive = P._cells(P.BY_ID[("way", DIVING)])
    keep = P.keepout()
    cells = b.cells
    pz0 = min(c[1] for c in pool)
    o.hy = {}
    deck = {c: P.ground_y(*c) for c in cells}
    dy = sorted(deck.values())[len(deck) // 2]  # one deck level
    pb = gen.boundary(pool)
    xs = sorted({c[0] for c in pool})
    rng = random.Random(5200)
    for (x, z) in cells:
        o.hy[x, z] = (dy, dy + 1)
        o.cols[x, z] = (dy, "stone")
        if (x, z) in pool:
            if (x, z) in pb:
                for y in range(dy - 4, dy):
                    o.set(x, y, z, "white_concrete")
                o.set(x, dy, z, "smooth_quartz")
            else:
                lane = (x - xs[0]) % 3 == 1
                o.set(x, dy - 4, z, "blue_concrete" if lane else "light_blue_concrete")
                for y in range(dy - 3, dy + 1):
                    o.set(x, y, z, "water")
            continue
        if (x, z) in dive:
            continue
        o.set(x, dy, z, "smooth_stone")
        if z < pz0 - 2:  # the pavilion
            continue
        if any((x + dx, z + dz) in pb for dx in (-2, 2) for dz in (0,)) and rng.random() < 0.35:
            o.set(x, dy + 1, z, "white_carpet")  # loungers along the basin's long sides
    # the pavilion: a white one-storey block with glazing to the pool and a parasol terrace on top
    pav = {c for c in cells if c[1] < pz0 - 2 and c not in pool}
    pav = _biggest(pav)
    pbnd = gen.boundary(pav)
    for (x, z) in pav:
        if (x, z) in pbnd:
            for y in range(dy + 1, dy + 6):
                o.set(x, y, z, "light_blue_stained_glass" if 1 < y - dy < 5 and (x + z) % 3 else "white_concrete")
            o.set(x, dy + 6, z, "glass_pane")
        else:
            for y in range(dy + 1, dy + 5):
                o.set(x, y, z, "air")
            o.set(x, dy + 5, z, "smooth_quartz")
            if x % 5 == 0 and z % 5 == 0:  # parasols
                o.set(x, dy + 6, z, "oak_fence")
                o.set(x, dy + 7, z, "oak_fence")
                o.set(x, dy + 8, z, "white_carpet" if (x + z) % 10 else "red_carpet")
        o.hy[x, z] = (dy, dy + 8)
    # the diving tower: a concrete column with platforms at 5 and 10 m over the deck
    if dive:
        for (x, z) in dive:
            o.hy[x, z] = (dy, dy + 11)
            for y in range(dy + 1, dy + 11):
                o.set(x, y, z, "white_concrete" if (x, z) in gen.boundary(dive) and y % 5 else "air")
            o.set(x, dy + 5, z, "smooth_quartz_slab[type=top]")
            o.set(x, dy + 10, z, "smooth_quartz_slab[type=top]")
    o.H = 8
    return o


# -- pieces added to named landmarks --------------------------------------------------------------

SQUARE = (2032, 11040)  # the round garden of Casino Square in the photo (tile 136480_95583)


def casino_extra(b, o):
    """The Casino's Beaux-Arts front toward the square: two corner towers with copper
    caps standing above the roof at the ends of its front facing the lap (it runs on
    the diagonal), and a tall arched entrance in the middle (6 blocks of air)."""
    cells = set(o.hy)
    bnd = gen.boundary(cells)
    line = P.LAP_LINE[::4]
    sm = {}
    for (x, z) in bnd:  # outward direction, smoothed along the outline
        sx = sz = 0
        for dx in range(-3, 4):
            for dz in range(-3, 4):
                if (x + dx, z + dz) in bnd:
                    sx += bnd[x + dx, z + dz][0]
                    sz += bnd[x + dx, z + dz][1]
        L_ = math.hypot(sx, sz) or 1
        sm[x, z] = (sx / L_, sz / L_)
    front = set()
    for c, (nx, nz) in sm.items():
        lx, lz = SQUARE  # the front faces the square's round garden (photo)
        if math.hypot(lx - c[0], lz - c[1]) > 110:
            continue
        vx, vz = lx - c[0], lz - c[1]
        vl = math.hypot(vx, vz) or 1
        if (nx * vx + nz * vz) / vl > 0.75:
            front.add(c)
    run = _biggest_8(front)
    if len(run) < 15:
        print("casino: no front found")
        return
    # its two ends: the pair of cells farthest apart
    pts = list(run)
    a = max(pts, key=lambda c: c[0] + c[1])
    bb = max(pts, key=lambda c: (c[0] - a[0]) ** 2 + (c[1] - a[1]) ** 2)
    a = max(pts, key=lambda c: (c[0] - bb[0]) ** 2 + (c[1] - bb[1]) ** 2)
    top = max(o.hy[c][1] for c in run)
    for end in (a, bb):
        nx, nz = sm[end]
        ix, iz = -nx, -nz  # inward
        cx, cz = end[0] + ix * 2.5, end[1] + iz * 2.5
        # pull the tower back along the front toward the middle a little
        mx, mz = (a[0] + bb[0]) / 2, (a[1] + bb[1]) / 2
        ml = math.hypot(mx - cx, mz - cz) or 1
        cx, cz = cx + (mx - cx) / ml * 2, cz + (mz - cz) / ml * 2
        tw = [(round(cx) + i, round(cz) + j) for i in range(-2, 3) for j in range(-2, 3)]
        tw = [c for c in tw if c in cells]
        if len(tw) < 12:
            continue
        tb = gen.boundary(set(tw))
        for c in tw:
            for y in range(o.hy[c][1], top + 9):
                if c in tb:
                    blk = "smooth_quartz" if (y - top) % 4 == 0 else "smooth_sandstone"
                    if top + 3 <= y <= top + 5 and (c[0] + c[1]) % 2:
                        blk = "glass_pane"
                else:
                    blk = "air" if y > o.hy[c][1] else o.blocks.get((c[0], y, c[1]), "smooth_sandstone")
                o.set(c[0], y, c[1], blk)
        tx = sum(c[0] for c in tw) / len(tw)
        tz = sum(c[1] for c in tw) / len(tw)
        for c in tw:
            k = max(abs(c[0] - tx), abs(c[1] - tz))
            for y in range(top + 9, top + 9 + max(1, int(3 - k))):
                o.set(c[0], y, c[1], "waxed_weathered_cut_copper")
        o.set(round(tx), top + 12, round(tz), "lightning_rod")
    # the entrance: the front's middle cell and its neighbours along the front
    mx, mz = (a[0] + bb[0]) / 2, (a[1] + bb[1]) / 2
    mid = min(run, key=lambda c: (c[0] - mx) ** 2 + (c[1] - mz) ** 2)
    for c in run:
        d = math.hypot(c[0] - mid[0], c[1] - mid[1])
        if d > 3.2:
            continue
        g = o.hy[c][0]
        clear = 6 if d <= 1.5 else 5
        for y in range(g + 1, g + 1 + clear):
            o.set(c[0], y, c[1], "air")
        o.set(c[0], g + 1 + clear, c[1], "chiseled_quartz_block" if d <= 1.5 else "smooth_quartz")
        for y in range(g + 2 + clear, g + 10):
            o.set(c[0], y, c[1], "smooth_quartz" if y % 3 else "glass_pane")
    print(f"casino: front of {len(run)} cells, towers at {a} and {bb}, entrance at {mid}")


def _biggest_8(cells):
    seen, best = set(), set()
    for c in cells:
        if c in seen:
            continue
        comp, stack = set(), [c]
        while stack:
            p = stack.pop()
            if p in comp or p not in cells:
                continue
            comp.add(p)
            stack += [(p[0] + dx, p[1] + dz) for dx in (-1, 0, 1) for dz in (-1, 0, 1)]
        seen |= comp
        if len(comp) > len(best):
            best = comp
    return best


def chapel_extra(b, o):
    """Sainte Devote: a small bell gable over the end toward the corner."""
    cells = set(o.hy)
    end = min(cells, key=lambda c: c[0])
    x, z = end
    tw = [(x + i, z + j) for i in range(3) for j in range(-1, 2) if (x + i, z + j) in cells]
    if not tw:
        return
    top = max(o.hy[c][1] for c in cells)
    for c in tw:
        for y in range(o.hy[c][1], top + 5):
            o.set(c[0], y, c[1], "white_terracotta")
        o.set(c[0], top + 5, c[1], "granite_slab[type=bottom]")
    mx, mz = tw[len(tw) // 2]
    o.set(mx, top + 2, mz, "bell[attachment=ceiling,facing=north]")


def palace_extra(b, o):
    """The Prince's Palace: crenellations along every flat roof edge."""
    cells = set(o.hy)
    bnd = gen.boundary(cells)
    for (x, z) in bnd:
        if (x + z) % 2 == 0:
            o.set(x, o.hy[x, z][1] + 2, z, "smooth_sandstone")


KINDS = ("pits", "stand", "pool", "yacht", "unit")


def build_unit(b):
    """A team hospitality unit: two white storeys on a plinth, glazed below with a door
    gap, a team-colour band at the upper floor, glass above, a roof terrace with a glass
    rail and parasols. One unit, repeated and recoloured down the quay."""
    o = gen.Out()
    o.style, o.over, o.hy = "unit", set(), {}
    cells = b.cells
    bnd = gen.boundary(cells)
    team = TEAMS[(-b.id) % len(TEAMS)]
    fl = max(P.ground_y(*c) for c in cells)
    try:
        from . import paddock_map as M
        top = M.read()
        fl = max(top[c][0] for c in cells if c in top)
    except Exception:
        pass
    rng = random.Random(b.id)
    for (x, z) in cells:
        o.hy[x, z] = (fl, fl + 10)
        o.cols[x, z] = (fl + 1, "smooth_stone")
        if (x, z) in bnd:
            for k in range(0, 10):
                y = fl + k
                if k == 0:
                    blk = "smooth_stone"
                elif k <= 3:
                    blk = "light_gray_stained_glass" if (x + z) % 5 else "white_concrete"
                elif k == 4:
                    blk = team
                elif k <= 7:
                    blk = "glass" if (x + z) % 4 else "white_concrete"
                elif k == 8:
                    blk = "white_concrete"
                else:
                    blk = "glass_pane"
                o.set(x, y, z, blk)
        else:
            o.set(x, fl, z, "smooth_stone")
            for k in range(1, 8):
                o.set(x, fl + k, z, "air" if k != 4 else "white_concrete")
            o.set(x, fl + 8, z, "smooth_quartz")
            o.set(x, fl + 9, z, "air")
            if x % 4 == 0 and z % 5 == 0:
                o.set(x, fl + 9, z, "oak_fence")
                o.set(x, fl + 10, z, "white_carpet" if rng.random() < 0.7 else f"{team.split('_concrete')[0]}_carpet")
    # a door on the side toward the lap: 2 blocks of air in the glazing
    side = sorted(bnd, key=lambda c: c[0])[: max(1, len(bnd) // 8)]
    if side:
        x, z = side[len(side) // 2]
        o.set(x, fl + 1, z, "air")
        o.set(x, fl + 2, z, "air")
    o.H = 10
    return o
