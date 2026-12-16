"""Baku's set pieces (keralis, with Mythical Sausage's wall technique for the Old City).

Each is a plan.Building of its own kind built here into a gen.Out, so tile.py cuts and
puts it like any other. Kinds built whole here are in KINDS; `<kind>_extra(b, o)` adds
to a building gen.py made (domes, minarets, towers).

The Old City walls (sausage-facades, castle wall): weathered stone mixed by height
(rougher and darker low, smoother high), a corbel course of upside-down stairs under
the walk, merlons two on one off, arrow slits, round towers every 30 m standing out
from the wall, the Gosha Gala double gates with pointed arches 5 clear. Only the north
wall is on the map; the rest is traced from the photos along Kichik Gala street (see
plan.py and app/builds/f1_issues.md).
"""
import math
import random

from . import gen
from . import plan as P

N4 = gen.N4
DIRS = gen.DIRS
KINDS = ("citywall", "palacewall", "maiden", "pits", "carpet", "stand", "fountain", "flame", "crescent")

WALL_H = {"north": 8, "west": 8, "south": 6}
TOWER_H = 10
TOWER_R = 4.2
GATE_H = 11
MERLON = (2, 1)  # two on, one off


def _synthetic(fid, name, cells, kind, tags=None):
    f = {"kind": "way", "id": fid, "tags": dict(tags or {}, name=name)}
    return P.Building(f, cells, kind)


def _h(x, y, z):
    return ((x * 73856093) ^ (y * 19349663) ^ (z * 83492791)) & 0xFF


def stone(x, y, z, k, top):
    """sausage: weathered stone, rougher and darker low, smoother high."""
    h = _h(x, y, z)
    if k <= 1:
        return "andesite" if h < 30 else "cut_sandstone" if h < 90 else "sandstone"
    if k <= 3:
        return "cut_sandstone" if h < 50 else "sandstone" if h < 210 else "smooth_sandstone"
    if y >= top - 1:
        return "smooth_sandstone" if h < 150 else "cut_sandstone"
    return "sandstone" if h < 140 else "smooth_sandstone" if h < 225 else "cut_sandstone"


# -- the Old City walls ------------------------------------------------------------------------

_WALL = {}


def _arc(pts):
    s, out = 0.0, [0.0]
    for (x1, z1), (x2, z2) in zip(pts, pts[1:]):
        s += math.hypot(x2 - x1, z2 - z1)
        out.append(s)
    return out


def wall_plan():
    """{cell: (role, ground y, top y, outward offset, arc s, section)}, the tower list and
    the gate box, computed once."""
    if _WALL:
        return _WALL["cells"], _WALL["towers"], _WALL["gate"]
    line = P.dense_xz(P.WALL_LINE)
    s_line = _arc(line)
    n_north = len(P.dense_xz(P.NORTH_WALL))
    n_west = n_north + len(P.dense_xz(P.WEST_WALL))
    cx, cz = 22440.0, 5390.0
    tight = P.tight_keepout()
    cells = {}
    best = {}
    for i, (x, z) in enumerate(line):
        for dx in range(-3, 4):
            for dz in range(-3, 4):
                c = (math.floor(x) + dx, math.floor(z) + dz)
                d2 = (c[0] + 0.5 - x) ** 2 + (c[1] + 0.5 - z) ** 2
                if d2 <= 1.7 ** 2 and (c not in best or d2 < best[c][0]):
                    best[c] = (d2, i)
    for c, (d2, i) in best.items():
        if c in tight or not P.in_box(*c):
            continue
        x, z = line[i]
        a = line[max(0, i - 2)]
        b = line[min(len(line) - 1, i + 2)]
        tx, tz = b[0] - a[0], b[1] - a[1]
        nrm = math.hypot(tx, tz) or 1
        nx, nz = -tz / nrm, tx / nrm
        if (x + nx - cx) ** 2 + (z + nz - cz) ** 2 < (x - cx) ** 2 + (z - cz) ** 2:
            nx, nz = -nx, -nz
        off = (c[0] + 0.5 - x) * nx + (c[1] + 0.5 - z) * nz
        sec = "north" if i < n_north else "west" if i < n_west else "south"
        g = P.ground_y(*c)
        cells[c] = ["wall", g, g + WALL_H[sec], off, s_line[i], sec, (nx, nz)]
    # towers: the north ones from the map, then every 30 m along the west and south
    towers = [(x, z) for x, z in P.NORTH_TOWERS]
    last = -99.0
    for i in range(n_north, len(line)):
        if s_line[i] - last < 30 or i + 8 >= len(line):
            continue
        x, z = line[i]
        if any(math.hypot(x - tx, z - tz) < 24 for tx, tz in towers):
            continue
        a = line[max(0, i - 2)]
        b = line[min(len(line) - 1, i + 2)]
        tx, tz = b[0] - a[0], b[1] - a[1]
        nrm = math.hypot(tx, tz) or 1
        nx, nz = -tz / nrm, tx / nrm
        if (x + nx - cx) ** 2 + (z + nz - cz) ** 2 < (x - cx) ** 2 + (z - cz) ** 2:
            nx, nz = -nx, -nz
        towers.append((x + nx * 2.0, z + nz * 2.0))
        last = s_line[i]
    for (tx, tz) in towers:
        tg = P.ground_y(math.floor(tx), math.floor(tz))
        r = math.ceil(TOWER_R) + 1
        for dx in range(-r, r + 1):
            for dz in range(-r, r + 1):
                c = (math.floor(tx) + dx, math.floor(tz) + dz)
                d = math.hypot(c[0] + 0.5 - tx, c[1] + 0.5 - tz)
                if d > TOWER_R or c in tight or not P.in_box(*c):
                    continue
                ang = math.atan2(c[1] + 0.5 - tz, c[0] + 0.5 - tx)
                g = P.ground_y(*c)
                cells[c] = ["tower", g, max(tg, g) + TOWER_H, d - TOWER_R, ang * TOWER_R, "tower", (tx, tz)]
    # Gosha Gala, the double gates: a gatehouse over the wall, two openings 4 wide
    gx, gz = P.GOSHA
    gg = P.ground_y(gx, gz)
    gate = {"x": (gx - 10, gx + 10), "z": (gz - 4, gz + 4), "open": [(gx - 6, gx - 3), (gx + 3, gx + 6)],
            "g": gg}
    for x in range(gx - 10, gx + 11):
        for z in range(gz - 4, gz + 5):
            c = (x, z)
            if c in tight:
                continue
            g = P.ground_y(*c)
            prev = cells.get(c)
            off = (gz - 4) - z + 0.5  # the outer face is the north (low z) side
            cells[c] = ["gate", g, gg + GATE_H, off, float(x), "gate", prev[6] if prev else (0, -1)]
    _WALL.update(cells=cells, towers=towers, gate=gate)
    return cells, towers, gate


def wall_cells():
    return set(wall_plan()[0])


def build_citywall(b):
    cells, towers, gate = wall_plan()
    out = gen.Out()
    out.style = "wall"
    out.H = WALL_H["north"]
    mine = b.cells
    for c in mine:
        role, g, top, off, s, sec, extra = cells[c]
        x, z = c
        out.hy[c] = (g, top)
        out.cols[c] = (g, "cut_sandstone")
        for y in range(g - 1, top + 1):
            out.set(x, y, z, stone(x, y, z, y - g, top))
        if role == "wall":
            outer = off > 0.55
            inner = off < -0.55
            out.set(x, top, z, "smooth_sandstone")  # the wall walk
            if outer:
                on = int(s) % sum(MERLON) < MERLON[0]
                if on:
                    out.set(x, top + 1, z, "cut_sandstone")
                    out.set(x, top + 2, z, "sandstone_slab[type=bottom]")
                # arrow slits: a dark notch two high in the outer face every 7
                if int(s) % 7 == 3 and top - g >= 7:
                    out.set(x, g + 4, z, "air")
                    out.set(x, g + 5, z, "air")
                # corbel course under the walk: upside-down stairs outside, every other block
                nx, nz = extra
                ox, oz = (round(nx), 0) if abs(nx) >= abs(nz) else (0, round(nz))
                fx, fz = x + ox, z + oz
                if (fx, fz) not in cells and (ox or oz) and int(s) % 2 == 0 and gen.outside_ok(fx, fz):
                    if top - 1 >= P.ground_y(fx, fz) + gen.RIDE + 1:  # rage-baku: 5 of air
                        out.set(fx, top - 1, fz, f"sandstone_stairs[facing={DIRS[(-ox, -oz)]},half=top]", True)
            elif inner:
                out.set(x, top + 1, z, "cut_sandstone_slab[type=bottom]")
        elif role == "tower":
            out.set(x, top, z, "smooth_sandstone")
            if off > -1.1:  # the ring: merlons
                if int((s + 10) / 1.3) % 3 != 2:
                    out.set(x, top + 1, z, "cut_sandstone")
                    out.set(x, top + 2, z, "sandstone_slab[type=bottom]")
                if int((s + 10) / 1.3) % 6 == 1 and top - g >= 8:  # a slit high in the drum
                    out.set(x, top - 4, z, "air")
                    out.set(x, top - 3, z, "air")
            # a band of cut stone two below the top all round the drum
            if off > -1.1:
                out.set(x, top - 2, z, "cut_sandstone")
        else:  # the gatehouse
            gg = gate["g"]
            out.set(x, top, z, "smooth_sandstone")
            edge = x in gate["x"] or z in gate["z"]
            if edge:
                on = (x + z) % 3 != 2
                if on:
                    out.set(x, top + 1, z, "cut_sandstone")
                    out.set(x, top + 2, z, "sandstone_slab[type=bottom]")
            for a, bx in gate["open"]:
                if a <= x <= bx:
                    for y in range(g + 1, gg + 6):  # 5 clear above the gate floor (rule: 4+)
                        out.set(x, y, z, "air")
                    if x == a:
                        out.set(x, gg + 6, z, "sandstone_stairs[facing=west,half=top]")
                    elif x == bx:
                        out.set(x, gg + 6, z, "sandstone_stairs[facing=east,half=top]")
                    else:
                        out.set(x, gg + 6, z, "air")
                    if z == gate["z"][0]:  # the carved hood over the outer face
                        out.set(x, gg + 7, z, "chiseled_sandstone")
                        out.set(x, gg + 8, z, "cut_sandstone")
                elif (x == a - 1 or x == bx + 1) and z == gate["z"][0]:
                    for y in range(gg + 1, gg + 8):
                        out.set(x, y, z, "chiseled_sandstone" if y in (gg + 3, gg + 7) else "cut_sandstone")
            # lanterns on the outer face either side of the gates
            if z == gate["z"][0] and x in (gate["open"][0][0] - 2, gate["open"][1][1] + 2):
                fz = z - 1
                if gen.outside_ok(x, fz) and (x, fz) not in cells:
                    out.set(x, gg + 6, fz, "lantern[hanging=false]", True)
    return out


def _wall_segments():
    """The wall cut into pieces about 40 m long, so each settles on its own ground."""
    cells, towers, gate = wall_plan()
    groups = {}
    for c, v in cells.items():
        key = ("gate", 0) if v[0] == "gate" else ("t", towers.index(v[6])) if v[0] == "tower" else ("w", int(v[4] // 40))
        groups.setdefault(key, set()).add(c)
    out = []
    for n, (key, cs) in enumerate(sorted(groups.items())):
        if len(cs) >= 4:
            out.append(_synthetic(910000000 + n, "Old City wall", cs, "citywall"))
    return out


# -- the Shirvanshahs' enclosure and Murad's Gate ------------------------------------------------

MURAD = (22355, 5398)


def palace_wall_cells():
    f = P.BY_ID[("way", 299450006)]
    line = P.dense(f["points"])
    keep = P.tight_keepout()
    cells = set()
    for x, z in line:
        for dx in (-1, 0, 1):
            for dz in (-1, 0, 1):
                c = (math.floor(x) + dx, math.floor(z) + dz)
                if (c[0] + 0.5 - x) ** 2 + (c[1] + 0.5 - z) ** 2 <= 0.75 ** 2 and c not in keep:
                    cells.add(c)
    return cells


def build_palacewall(b):
    out = gen.Out()
    out.style = "wall"
    out.H = 6
    mx, mz = MURAD
    mg = P.ground_y(mx, mz)
    for (x, z) in b.cells:
        g = P.ground_y(x, z)
        top = g + 6
        near_gate = abs(x - mx) <= 3 and abs(z - mz) <= 3
        if near_gate:
            top = mg + 9
        out.hy[x, z] = (g, top)
        out.cols[x, z] = (g, "cut_sandstone")
        for y in range(g - 1, top + 1):
            out.set(x, y, z, stone(x, y, z, y - g, top))
        if (x * 3 + z * 5) % 3 != 2:
            out.set(x, top + 1, z, "cut_sandstone")
        # Murad's Gate: a portal 3 wide and 5 clear, carved frame
        if near_gate and abs(z - mz) <= 1 and abs(x - mx) <= 1:
            for y in range(g + 1, mg + 6):
                out.set(x, y, z, "air")
        elif near_gate and abs(z - mz) == 2 and abs(x - mx) <= 1:
            for y in range(mg + 1, mg + 9):
                out.set(x, y, z, "chiseled_sandstone" if y >= mg + 6 else "cut_sandstone")
    return out


# -- the Maiden Tower ---------------------------------------------------------------------------

def build_maiden(b):
    """Qiz Qalasi: 29.5 m (the map), a round tower about 16.5 m across with its buttress to
    the east; masonry in horizontal courses, slit windows, a flat roof behind a low parapet."""
    out = gen.Out()
    out.style = "maiden"
    part = P.BY_ID[("way", 418164347)]
    pc = gen.boundary(P.cells_of(part))
    tx = sum(c[0] for c in pc) / len(pc) + 0.5
    tz = sum(c[1] for c in pc) / len(pc) + 0.5
    cells = set(b.cells) | P.cells_of(part)
    cells = {c for c in cells if c not in P.tight_keepout()}
    Hb = round(P.blocks(29.5))
    g0 = min(P.ground_y(*c) for c in cells)
    top = g0 + Hb
    bnd = gen.boundary(cells)
    dep = gen.depth(cells)
    out.H = 29.5
    for (x, z) in cells:
        g = P.ground_y(x, z)
        out.hy[x, z] = (g, top)
        out.cols[x, z] = (g, "cut_sandstone")
        r = math.hypot(x + 0.5 - tx, z + 0.5 - tz)
        butt = r > 8.6  # the buttress
        shell = dep[x, z] <= 2
        for y in range(g - 1, top + 1):
            k = y - g0
            if not shell and y < top and y > g0 + 1:
                if (k % 5) == 0:
                    out.set(x, y, z, "smooth_sandstone")  # a floor every five
                continue
            if k % 3 == 0:
                blk = "cut_sandstone"
            elif butt and k % 3 == 1:
                blk = "sandstone"  # the buttress's ribbed courses
            else:
                blk = "smooth_sandstone" if _h(x, y, z) < 150 else "sandstone"
            if k < 2:
                blk = "sandstone" if _h(x, y, z) < 180 else "andesite"
            out.set(x, y, z, blk)
        if (x, z) in bnd:
            out.set(x, top + 1, z, "cut_sandstone")
            if (x + z) % 2 == 0:
                out.set(x, top + 2, z, "sandstone_slab[type=bottom]")
        else:
            out.set(x, top, z, "smooth_sandstone")
    # slit windows on the round part (not the buttress), staggered up the tower
    for (x, z) in bnd:
        r = math.hypot(x + 0.5 - tx, z + 0.5 - tz)
        if r > 8.6:
            continue
        ang = math.atan2(z + 0.5 - tz, x + 0.5 - tx)
        sector = int((ang + math.pi) / (2 * math.pi) * 8)
        if (x * 7 + z * 3) % 3 != 0:
            continue
        for lvl in range(2):
            y = g0 + 7 + sector % 3 * 3 + lvl * 10
            if y + 1 < top - 2:
                out.set(x, y, z, "air")
                out.set(x, y + 1, z, "air")
    # the door: on the west, an arched opening 2 wide
    west = sorted((c for c in bnd if c[0] < tx - 6 and abs(c[1] + 0.5 - tz) <= 1.5), key=lambda c: c[0])
    for (x, z) in west[:2]:
        g = P.ground_y(x, z)
        for y in range(g + 1, g + 4):
            out.set(x, y, z, "air")
        out.set(x + 1, g + 1, z, "air")
        out.set(x + 1, g + 2, z, "air")
        out.set(x, g + 4, z, "chiseled_sandstone")
    return out


# -- domes and minarets ---------------------------------------------------------------------------

def _dome(out, cx, cz, base, R, block, cap="lightning_rod", inside=None):
    for dx in range(-R, R + 1):
        for dz in range(-R, R + 1):
            c = (cx + dx, cz + dz)
            if inside is not None and c not in inside:
                continue
            d2 = dx * dx + dz * dz
            if d2 > R * R + R:
                continue
            hgt = int(math.sqrt(max(0.0, R * R + R - d2)))
            for y in range(base + 1, base + hgt + 1):
                out.set(c[0], y, c[1], block)
    out.set(cx, base + R + 1, cz, block)
    if cap:
        out.set(cx, base + R + 2, cz, cap)


def _deepest(o, cells):
    d = gen.depth(cells)
    return max(d, key=lambda c: (d[c], -abs(c[0] * 3 + c[1]) % 7)), d


def _minaret(out, x, z, g, height, body="smooth_sandstone", band="cut_sandstone"):
    """A round shaft (a plus of five), a balcony of slabs on stair corbels at three quarters,
    a lantern stage and a cone."""
    shaft = [(0, 0), (1, 0), (-1, 0), (0, 1), (0, -1)]
    bal = round(height * 0.75)
    for y in range(g + 1, g + height + 1):
        k = y - g
        for dx, dz in shaft:
            out.set(x + dx, y, z + dz, band if k % 6 == 0 else body)
    for dx in range(-2, 3):
        for dz in range(-2, 3):
            if (dx, dz) in shaft or abs(dx) + abs(dz) > 3:
                continue
            out.set(x + dx, g + bal, z + dz, "smooth_sandstone_slab[type=top]")
            out.set(x + dx, g + bal + 1, z + dz, "iron_bars")
    for d, f in (((2, 0), "west"), ((-2, 0), "east"), ((0, 2), "north"), ((0, -2), "south")):
        out.set(x + d[0], g + bal - 1, z + d[1], f"sandstone_stairs[facing={f},half=top]")
    out.set(x, g + height + 1, z, "smooth_sandstone")
    out.set(x, g + height + 2, z, "sandstone_wall")
    out.set(x, g + height + 3, z, "lightning_rod")


MINARET_M = {299418024: 26.0, 299450765: 22.0, 174900792: 20.0, 299418023: 12.0, 1325630834: 12.0}
DOME_BLOCK = {174900792: "deepslate_tiles"}


def mosque_extra(b, o):
    cells = set(o.hy)
    if len(cells) < 12:
        return
    c, d = _deepest(o, cells)
    R = max(2, min(d[c] - 1, 7))
    top = o.hy[c][1]
    _dome(o, c[0], c[1], top, R, DOME_BLOCK.get(b.id, "smooth_sandstone"), inside=cells)
    # the minaret on the corner farthest from the dome
    bnd = gen.boundary(cells)
    m = max(bnd, key=lambda e: (e[0] - c[0]) ** 2 + (e[1] - c[1]) ** 2)
    g = o.hy[m][0]
    _minaret(o, m[0], m[1], g, round(P.blocks(MINARET_M.get(b.id, 14.0))))


def tomb_extra(b, o):
    cells = set(o.hy)
    c, d = _deepest(o, cells)
    top = max(r for _, r in o.hy.values())
    if len(cells) < 30:  # the round mausoleum of Seyid Yahya Bakuvi: a stone cone
        for k in range(0, 6):
            for (x, z) in cells:
                if d.get((x, z), 0) > k // 2:
                    o.set(x, top + 1 + k, z, "smooth_sandstone" if k < 5 else "cut_sandstone")
        o.set(c[0], top + 7, c[1], "sandstone_wall")
    else:
        _dome(o, c[0], c[1], top, max(2, min(d[c] - 1, 5)), "smooth_sandstone", inside=cells)


def divankhana_extra(b, o):
    tomb_extra(b, o)


# -- the Philharmonic, the Government House -------------------------------------------------------

def _rotunda(o, cx, cz, top, R, wall, trim, dome):
    for dx in range(-R, R + 1):
        for dz in range(-R, R + 1):
            d2 = dx * dx + dz * dz
            if d2 > R * R + 1:
                continue
            ring = d2 >= (R - 1) * (R - 1)
            for dy in range(1, 7):
                if ring:
                    win = (dx == 0 or dz == 0 or abs(dx) == abs(dz)) and dy in (2, 3, 4)
                    o.set(cx + dx, top + dy, cz + dz, gen.GLASS if win else (trim if dy in (1, 6) else wall))
                elif dy == 6:
                    o.set(cx + dx, top + dy, cz + dz, trim)
    _dome(o, cx, cz, top + 6, R, dome)


def philharmonic_extra(b, o):
    """Two domed rotundas on the corners facing the street (the hall was built in 1912 after
    the Monte Carlo casino)."""
    cells = set(o.hy)
    bnd = gen.boundary(cells)
    cor = gen.corners(cells, bnd) or set(bnd)
    lap = P.LAP_LINE[::20]

    def dl(c):
        return min((c[0] - x) ** 2 + (c[1] - z) ** 2 for x, z in lap)
    ranked = sorted(cor, key=dl)
    picks = []
    for c in ranked:
        if all(math.hypot(c[0] - p[0], c[1] - p[1]) > 20 for p in picks):
            picks.append(c)
        if len(picks) == 2:
            break
    ctr = (sum(c[0] for c in cells) / len(cells), sum(c[1] for c in cells) / len(cells))
    for c in picks:
        ix = 1 if ctr[0] > c[0] else -1
        iz = 1 if ctr[1] > c[1] else -1
        cx, cz = c[0] + 3 * ix, c[1] + 3 * iz
        top = o.hy.get((cx, cz), o.hy[c])[1]
        _rotunda(o, cx, cz, top, 3, "smooth_sandstone", "smooth_quartz", "waxed_weathered_cut_copper")


def govhouse_extra(b, o):
    """The central tower over the main front (facing the square and the sea): three tiers
    stepping in, tall windows, a spire (heights guessed: f1_issues.md)."""
    cells = set(o.hy)
    bnd = gen.boundary(cells)
    target = (23990, 4640)
    front = min(bnd, key=lambda c: (c[0] - target[0]) ** 2 + (c[1] - target[1]) ** 2)
    ctr = (sum(c[0] for c in cells) / len(cells), sum(c[1] for c in cells) / len(cells))
    vx, vz = ctr[0] - front[0], ctr[1] - front[1]
    n = math.hypot(vx, vz) or 1
    cx, cz = round(front[0] + vx / n * 9), round(front[1] + vz / n * 9)
    top = o.hy.get((cx, cz), (0, max(r for _, r in o.hy.values())))[1]
    y = top
    for half, rise in ((7, 10), (5, 8), (3, 6)):
        for dx in range(-half, half + 1):
            for dz in range(-half, half + 1):
                edge = abs(dx) == half or abs(dz) == half
                for dy in range(1, rise + 1):
                    if edge:
                        t = dx if abs(dz) == half else dz
                        win = t % 3 == 0 and abs(t) < half and 2 <= dy <= rise - 2
                        o.set(cx + dx, y + dy, cz + dz, gen.GLASS if win else
                              ("cut_sandstone" if abs(dx) == abs(dz) else "smooth_sandstone"))
                    elif dy == rise:
                        o.set(cx + dx, y + dy, cz + dz, "smooth_sandstone")
                if edge and (dx + dz) % 2 == 0:
                    o.set(cx + dx, y + rise + 1, cz + dz, "sandstone_slab[type=bottom]")
        y += rise
    for dy in range(1, 9):
        o.set(cx, y + dy, cz, "cut_sandstone" if dy < 4 else "sandstone_wall" if dy < 7 else "lightning_rod")


def glasstower_extra(b, o):
    """A lit crown on the tall glass towers."""
    cells = set(o.hy)
    bnd = gen.boundary(cells)
    for (x, z) in bnd:
        top = o.hy[x, z][1]
        if top + 3 <= P.TOP_Y:
            o.set(x, top + 2, z, "sea_lantern" if (x + z) % 3 == 0 else "glass")
            o.set(x, top + 3, z, "smooth_quartz_slab[type=bottom]")


# -- the Carpet Museum ----------------------------------------------------------------------------

CARPET = ["red_terracotta", "brown_terracotta", "orange_terracotta", "yellow_terracotta", "white_terracotta",
          "red_terracotta", "black_terracotta"]


def build_carpet(b):
    """A rolled carpet: low walls, then a curved shell rising over the footprint's spine,
    its face woven in bands and lozenges of terracotta."""
    out = gen.Out()
    out.style = "carpet"
    cells = {c for c in b.cells if c not in P.keepout()}
    if len(cells) < 4:
        return None
    dep = gen.depth(cells)
    D = max(dep.values())
    g0 = min(P.ground_y(*c) for c in cells)
    wall_top = g0 + 6
    R = min(D, 14)
    out.H = 6 + R
    for (x, z) in cells:
        g = P.ground_y(x, z)
        u = min(1.0, (dep[x, z] - 1) / max(1, D - 1))
        rise = round(R * math.sqrt(max(0.0, 1 - (1 - u) ** 2)))
        top = wall_top + rise
        out.hy[x, z] = (g, top)
        out.cols[x, z] = (g, "polished_andesite")
        band = ((x - z) // 3) % len(CARPET)
        loz = (abs((x + z) % 12 - 6) + abs((x - z) % 12 - 6)) in (5, 6)
        blk = "white_terracotta" if loz else CARPET[band]
        out.set(x, top, z, blk)
        lowest = min([top] + [out.hy[n][1] for n in ((x + 1, z), (x - 1, z), (x, z + 1), (x, z - 1)) if n in out.hy])
        if dep[x, z] == 1:
            for y in range(g - 1, top):
                k = y - g0
                out.set(x, y, z, "glass" if 1 <= k <= 4 and (x + z) % 4 else "polished_andesite" if k < 1 else blk)
        else:
            for y in range(max(wall_top, lowest - 1), top):
                out.set(x, y, z, blk)
    return out


# -- the pits -------------------------------------------------------------------------------------

TEAMS = ["orange_concrete", "red_concrete", "blue_concrete", "cyan_concrete", "green_concrete",
         "light_blue_concrete", "white_concrete", "gray_concrete", "black_concrete", "lime_concrete", "pink_concrete"]


def build_pits(b):
    """The pit building on Azadliq Square: garages open to the pit lane, six high, team
    colours on the back walls, a glazed upper floor and a roof terrace. Its outline on the
    map (a carport) runs under the pit lane: the lane and its apron are left clear."""
    out = gen.Out()
    out.style = "pits"
    pit_band = P.band(P.PIT_LINE, P.blocks(P.PIT_HALF + 1.0))
    cells = {c for c in b.cells if c not in P.keepout() and c not in pit_band}
    if len(cells) < 4:
        return None
    bnd = gen.boundary(cells)
    dep = gen.depth(cells)
    g0 = max(P.ground_y(*c) for c in cells)
    top = g0 + 11
    out.H = 11
    lane = P.band(P.PIT_LINE, P.blocks(P.PIT_HALF + 3.0))
    open_face = {c for c in bnd if any((c[0] + dx, c[1] + dz) in lane for dx, dz in N4)}
    for (x, z) in cells:
        g = P.ground_y(x, z)
        out.hy[x, z] = (g, top)
        out.cols[x, z] = (g, "polished_andesite")
        out.set(x, g0, z, "smooth_stone")  # the garage floor, level
        for y in range(g, g0):
            out.set(x, y, z, "smooth_stone")
        if (x, z) in bnd:
            t = x if abs(bnd[x, z][1]) >= abs(bnd[x, z][0]) else z
            for y in range(g0 + 1, top + 1):
                k = y - g0
                if (x, z) in open_face:
                    if k <= 6:
                        blk = "white_concrete" if t % 7 == 0 else "air"  # garage bays between piers
                    elif k == 7:
                        blk = "light_gray_concrete"
                    elif k < 11:
                        blk = "white_concrete" if t % 7 == 0 else "light_blue_stained_glass"
                    else:
                        blk = "white_concrete"
                else:
                    blk = "light_gray_concrete" if k <= 7 else ("white_concrete" if k in (8, 11) or t % 5 == 0
                                                               else "light_gray_stained_glass")
                out.set(x, y, z, blk)
            out.set(x, top + 1, z, "glass_pane")
        else:
            out.set(x, top, z, "smooth_stone")
            out.set(x, g0 + 7, z, "light_gray_concrete")  # the upper floor
            if dep[x, z] == 8:  # the back wall of the garages, in team colours
                for y in range(g0 + 1, g0 + 7):
                    out.set(x, y, z, TEAMS[(x // 23) % len(TEAMS)])
            elif dep[x, z] < 8:
                if (x + z) % 9 == 0:
                    out.set(x, g0 + 6, z, "sea_lantern")  # lights in the garage ceiling
            if dep[x, z] > 8:
                pass
    return out


# -- grandstands ----------------------------------------------------------------------------------

# (lap points from, to, side): side +1 is the sea side (right of travel on the straight)
STANDS = [
    ("Main grandstand", (23900, 4705), (24100, 4620), "sea"),  # across from the pits (photos: seats here)
    ("Seafront grandstand", (22800, 5225), (22950, 5115), "sea"),
    ("Turn 1 grandstand", (24178, 4625), (24215, 4560), "out"),
]


def _nearest(line, p):
    return min(range(len(line)), key=lambda i: (line[i][0] - p[0]) ** 2 + (line[i][1] - p[1]) ** 2)


def stand_cells(spec):
    """Cells of a stand: from 5 m off the track's edge, 16 m deep, between two lap points.
    -> {cell: row} (row 0 nearest the track)."""
    name, a, bpt, side = spec
    line = P.LAP_LINE
    i0, i1 = sorted((_nearest(line, a), _nearest(line, bpt)))
    keep = P.keepout()
    foot = gen.ALL_FOOT
    sea = (22900, 6000)
    out = {}
    for i in range(i0, i1, 2):
        x, z = line[i]
        p, q = line[max(0, i - 4)], line[min(len(line) - 1, i + 4)]
        tx, tz = q[0] - p[0], q[1] - p[1]
        n = math.hypot(tx, tz) or 1
        nx, nz = -tz / n, tx / n
        if side == "sea":
            if (x + nx - sea[0]) ** 2 + (z + nz - sea[1]) ** 2 > (x - sea[0]) ** 2 + (z - sea[1]) ** 2:
                nx, nz = -nx, -nz
        else:  # the outside of turn 1: away from the Government House
            if (x + nx - 23950) ** 2 + (z + nz - 4530) ** 2 < (x - 23950) ** 2 + (z - 4530) ** 2:
                nx, nz = -nx, -nz
        for k in range(0, 34):
            d = 12.0 + k * 0.5
            c = (math.floor(x + nx * d), math.floor(z + nz * d))
            if c in keep or c in foot or not P.in_box(*c):
                continue
            row = int((d - 12.0) / 1.0)
            if row > 15:
                continue
            if c not in out or row < out[c][0]:
                out[c] = (row, (nx, nz))
    return out


def build_stand(b):
    cells = stand_cells(b.spec)
    out = gen.Out()
    out.style = "stand"
    if len(cells) < 8:
        return None
    g0 = max(P.ground_y(*c) for c in cells)
    out.H = 12
    for (x, z), (row, (nx, nz)) in cells.items():
        g = P.ground_y(x, z)
        deck = g0 + 1 + row // 2 * 1 + row // 2  # one block up every row pair... a 1:1 rise per two rows
        deck = g0 + 1 + row
        away = DIRS[(round(nx), 0)] if abs(nx) >= abs(nz) else DIRS[(0, round(nz))]
        out.hy[x, z] = (g, deck + (5 if row >= 14 else 1))
        out.cols[x, z] = (g, "light_gray_concrete")
        # the frame: posts every fourth row and column, the deck on top
        post = (x + z) % 4 == 0 or row in (0, 15)
        for y in range(g, deck):
            if post or row >= 15:
                out.set(x, y, z, "light_gray_concrete")
        if row < 15:
            out.set(x, deck, z, "light_gray_concrete")
            seat = ["blue_concrete", "white_concrete", "light_blue_concrete"][(x // 9 + z // 9) % 3]
            if row % 1 == 0:
                out.set(x, deck + 1, z, f"{'quartz_stairs' if seat == 'white_concrete' else 'prismarine_brick_stairs'}"
                                        f"[facing={away},half=bottom]")
        else:  # the back wall and the roof over the top rows
            for y in range(deck, deck + 6):
                out.set(x, y, z, "white_concrete")
    # the roof: a slab sheet over the back eight rows, on the back wall and posts at row 7
    for (x, z), (row, n) in cells.items():
        if row >= 7:
            out.set(x, g0 + 1 + 15 + 5, z, "white_concrete" if row == 15 else "smooth_quartz_slab[type=bottom]")
        if row == 7 and (x + z) % 6 == 0:
            for y in range(g0 + 1 + row + 2, g0 + 1 + 15 + 5):
                out.set(x, y, z, "iron_bars")
    return out


# -- fountains ------------------------------------------------------------------------------------

def fountain_specs():
    out = []
    for f in P.OSM:
        if f["tags"].get("amenity") != "fountain" or not f.get("points"):
            continue
        if f["kind"] == "node":
            x, z = P.FRAME.block(*f["points"][0])
            r = 4 if 22500 <= x <= 22720 and 4690 <= z <= 4950 else 2  # Fountains Square's are big
            cells = {(x + dx, z + dz) for dx in range(-r - 1, r + 2) for dz in range(-r - 1, r + 2)
                     if dx * dx + dz * dz <= (r + 1) * (r + 1)}
        else:
            cells = P.cells_of(f)
            if len(cells) < 4:
                continue
        cells = {c for c in cells if P.in_box(*c)}
        if len(cells) >= 4:
            out.append((f["id"], cells))
    return out


def build_fountain(b):
    out = gen.Out()
    out.style = "fountain"
    cells = {c for c in b.cells if c not in P.keepout() and c not in gen.ALL_FOOT}
    if len(cells) < 4:
        return None
    bnd = gen.boundary(cells)
    g0 = min(P.ground_y(*c) for c in cells)
    out.H = 2
    ctr, d = _deepest(out, cells)
    for (x, z) in cells:
        g = P.ground_y(x, z)
        out.hy[x, z] = (g, g0 + 1)
        out.cols[x, z] = (g, "smooth_stone")
        for y in range(g0 + 2, g + 1):
            out.set(x, y, z, "air")  # a level basin on a slope
        if (x, z) in bnd:
            out.set(x, g0, z, "polished_andesite")
            out.set(x, g0 + 1, z, "smooth_stone_slab[type=bottom]")
        else:
            out.set(x, g0 - 1, z, "smooth_stone")
            out.set(x, g0, z, "water")
            out.set(x, g0 + 1, z, "air")
    if d[ctr] >= 3:
        out.set(ctr[0], g0, ctr[1], "smooth_quartz")
        out.set(ctr[0], g0 + 1, ctr[1], "smooth_quartz")
        out.set(ctr[0], g0 + 2, ctr[1], "quartz_pillar")
        out.set(ctr[0], g0 + 3, ctr[1], "sea_lantern")
    return out


# -- the Flame Towers and the Crescent Hotel -----------------------------------------------------

FLAME_GLASS = ["red_stained_glass", "orange_stained_glass", "orange_stained_glass", "yellow_stained_glass",
               "orange_stained_glass", "red_stained_glass"]
FLAME_LIGHT = ["shroomlight", "shroomlight", "glowstone"]
CUT = []  # (name, real top y, built top y): recorded in f1_issues.md


def _axis(cells):
    """The footprint's long axis: (centre, unit vector, half length)."""
    n = len(cells)
    mx = sum(c[0] for c in cells) / n
    mz = sum(c[1] for c in cells) / n
    sxx = sum((c[0] - mx) ** 2 for c in cells) / n
    szz = sum((c[1] - mz) ** 2 for c in cells) / n
    sxz = sum((c[0] - mx) * (c[1] - mz) for c in cells) / n
    a = 0.5 * math.atan2(2 * sxz, sxx - szz)
    ux, uz = math.cos(a), math.sin(a)
    half = max(abs((c[0] - mx) * ux + (c[1] - mz) * uz) for c in cells)
    return (mx, mz), (ux, uz), half


def build_flame(b):
    """A Flame Tower: a glass shell that tapers to a leaning tip (each tower's plan is a curved
    blade; the floors shrink toward the point), its skin an LED screen of flames at night: warm
    glass in tongues climbing the tower over lights. Tops above y 316 are cut to a walkable roof."""
    out = gen.Out()
    out.style = "flame"
    cells = {c for c in b.cells if c not in P.keepout()}
    if len(cells) < 8:
        return None
    H = round(P.blocks(b.height_m or 165.0))
    g0 = min(P.ground_y(*c) for c in cells)
    (mx, mz), (ux, uz), half = _axis(cells)
    dep = gen.depth(cells)
    D = max(dep.values())
    # the tip leans to the end of the long axis away from the bay (the flames rise from the hill)
    sgn = 1 if (mx + ux - 22600) ** 2 + (mz + uz - 6400) ** 2 > (mx - 22600) ** 2 + (mz - 6400) ** 2 else -1
    tops = {}
    for (x, z) in cells:
        u = sgn * ((x - mx) * ux + (z - mz) * uz) / (half or 1)  # -1 .. 1, 1 at the tip end
        d = dep[x, z] / D
        f = min(1.0, 0.32 + 0.38 * (u + 1) / 2 + 0.55 * d ** 0.6)
        tops[x, z] = g0 + round(H * f)
    real_top = max(tops.values())
    cap = P.TOP_Y
    if real_top > cap:
        CUT.append((b.name, real_top, cap))
    out.H = b.height_m or 165.0
    occ = {}
    for c, t in tops.items():
        occ[c] = min(t, cap)
    for (x, z), top in occ.items():
        g = P.ground_y(x, z)
        out.hy[x, z] = (g, top)
        out.cols[x, z] = (g, "polished_andesite")
        ang = math.atan2(z - mz, x - mx)
        for y in range(g - 1, top + 1):
            # is this cell on the skin at height y? (outside it at y is air or the neighbour lower)
            skin = any(occ.get((x + dx, z + dz), -999) < y for dx, dz in N4)
            k = y - g0
            if y <= g0 + 1:
                out.set(x, y, z, "polished_andesite")
            elif skin:
                if k < 7:
                    out.set(x, y, z, "glass" if (x + z) % 4 else "light_gray_concrete")
                elif k % 4 == 0:
                    out.set(x, y, z, "gray_stained_glass")  # the floor lines
                else:
                    w = (y + 9 * math.sin(ang * 3 + y / 23.0)) / 7.0
                    out.set(x, y, z, FLAME_GLASS[int(w) % len(FLAME_GLASS)])
            elif any(occ.get((x + dx, z + dz), -999) < y for dx in (-2, -1, 0, 1, 2) for dz in (-2, -1, 0, 1, 2)
                     if abs(dx) + abs(dz) <= 2) and k >= 7:
                out.set(x, y, z, FLAME_LIGHT[(x + y + z) % 3] if k % 4 else "light_gray_concrete")
            elif k % 4 == 0 and y < top:
                out.set(x, y, z, "light_gray_concrete")  # floors inside
        if top == cap and tops[x, z] > cap:
            out.set(x, top, z, "smooth_stone")  # the cut: a walkable roof at y 316
        if top + 1 <= cap and tops[x, z] <= cap:
            pass
    # an entrance on the uphill side: a glazed door 5 clear
    bnd = gen.boundary(cells)
    door = min(bnd, key=lambda c: -((c[0] - mx) * -ux + (c[1] - mz) * -uz) * sgn)
    g = P.ground_y(*door)
    for y in range(g + 1, g + 6):
        out.set(door[0], y, door[1], "glass_pane" if y > g + 2 else "air")
    return out


def build_crescent(b):
    """The Crescent Hotel, the half moon: a 166 m crescent standing in the bay, its horns up.
    The top follows the inner arc of the moon along the plan's long axis: the horns at full
    height, the middle about 40 % (guessed from photos of the design). Glass with white floor
    slabs, a lit band at each floor line."""
    out = gen.Out()
    out.style = "crescent"
    cells = {c for c in b.cells if c not in P.keepout()}
    if len(cells) < 8:
        return None
    Hr = P.blocks(b.height_m or 166.0)
    g0 = min(P.ground_y(*c) for c in cells)
    (mx, mz), (ux, uz), half = _axis(cells)
    lo = 0.40
    occ = {}
    for (x, z) in cells:
        u = ((x - mx) * ux + (z - mz) * uz) / (half or 1)
        u = max(-1.0, min(1.0, u))
        f = lo + (1 - lo) * (1 - math.sqrt(max(0.0, 1 - u * u)))
        t = g0 + round(Hr * f)
        if t > P.TOP_Y:
            CUT.append((b.name, t, P.TOP_Y))
            t = P.TOP_Y
        occ[x, z] = t
    out.H = b.height_m or 166.0
    for (x, z), top in occ.items():
        g = P.ground_y(x, z)
        out.hy[x, z] = (g, top)
        out.cols[x, z] = (g, "polished_andesite")
        for y in range(g - 1, top + 1):
            skin = any(occ.get((x + dx, z + dz), -999) < y for dx, dz in N4)
            k = y - g0
            if y <= g0:
                out.set(x, y, z, "polished_andesite")
            elif y == top:
                out.set(x, y, z, "white_concrete" if skin else "smooth_stone")
            elif skin:
                if k % 4 == 0:
                    out.set(x, y, z, "white_concrete")
                elif k < 6 and (x + z) % 5 == 0:
                    out.set(x, y, z, "air" if k <= 4 else "white_concrete")
                else:
                    out.set(x, y, z, "light_blue_stained_glass" if (x * 3 + z + k // 4) % 7 else "glass")
            elif k % 4 == 0 and any(occ.get((x + dx, z + dz), -999) < y for dx in (-1, 0, 1) for dz in (-1, 0, 1)):
                out.set(x, y, z, "sea_lantern" if (x + z) % 3 == 0 else "white_concrete")
            elif k % 4 == 0:
                out.set(x, y, z, "light_gray_concrete")
        if top + 1 <= P.TOP_Y:
            out.set(x, top + 1, z, "glass_pane" if any(occ.get((x + dx, z + dz), -999) < top
                                                      for dx, dz in N4) else "air")
    return out


# -- loading ---------------------------------------------------------------------------------------

_LOADED = []


def load():
    """The synthetic pieces; and every map building gives up the wall's cells (the wall wins)."""
    if _LOADED:
        return _LOADED
    walls = _wall_segments()
    wc = wall_cells()
    pw = palace_wall_cells() - wc
    for b in P.load():
        if b.kind not in KINDS:
            b.cells = b.cells - wc - pw
    out = list(walls)
    if len(pw) >= 4:
        out.append(_synthetic(920000001, "Shirvanshahs' palace wall", pw, "palacewall"))
    for n, spec in enumerate(STANDS):
        cells = stand_cells(spec)
        if len(cells) >= 8:
            s = _synthetic(930000000 + n, spec[0], set(cells), "stand")
            s.spec = spec
            out.append(s)
    for fid, cells in fountain_specs():
        out.append(_synthetic(940000000 + fid % 10000000, "Fountain", cells, "fountain"))
    _LOADED.extend(out)
    return out
