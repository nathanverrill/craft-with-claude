"""Circuit Gilles Villeneuve landmarks (grian): what the map leaves out.

Unmapped, placed from the photos (Imagery © Esri, Maxar, Earthstar Geographics) and from
knowledge of race week (logged in f1_issues.md as placed, not measured):
  - the paddock behind the pit building: team hospitality units in a row between its back
    wall and the rowing basin (the photos show white-roofed units set square to the
    building with gaps between, on a strip about 12 to 20 m wide);
  - the race grandstands: Grandstand 1 (the covered "Or" stand opposite the pits, the
    photos show its corrugated roof), 11 and 12 outside the Senna S, 15 on its exit, 21 at
    turns 3 and 4, 31 and 34 at turns 6 to 8 by the Canada pavilion, 46 and 47 on the
    approach to the hairpin. Each is a band along the lap, set back from its centre line,
    clear of the water, the roads and every building.
"""
import math

from . import plan as P

TEAMS = [("McLaren", "orange_concrete", "gray_concrete", "orange_stained_glass"),
         ("Mercedes", "light_gray_concrete", "black_concrete", "cyan_stained_glass"),
         ("Red Bull", "blue_terracotta", "red_concrete", "yellow_stained_glass"),
         ("Ferrari", "red_concrete", "white_concrete", "yellow_stained_glass"),
         ("Williams", "blue_concrete", "white_concrete", "light_blue_stained_glass"),
         ("Racing Bulls", "white_concrete", "blue_concrete", "blue_stained_glass"),
         ("Aston Martin", "green_concrete", "lime_concrete", "lime_stained_glass"),
         ("Haas", "white_concrete", "black_concrete", "red_stained_glass"),
         ("Audi", "gray_concrete", "red_concrete", "red_stained_glass"),
         ("Alpine", "light_blue_concrete", "pink_concrete", "pink_stained_glass"),
         ("Cadillac", "black_concrete", "white_concrete", "light_gray_stained_glass")]

PADDOCK_D = (1.0, 20.0)   # metres behind the pit building's back wall
UNIT_W = 11.0             # metres along the building
UNIT_GAP = 5.0
# (name, s0, s1 metres along the lap from its start at the pit entry, d0, d1 metres off the
#  lap's centre line, + right of travel, seat, covered)
STANDS = [
    ("Grandstand 1 (Or)", 190, 480, 13, 42, "polished_deepslate_stairs", True),
    ("Grandstand 11", 790, 860, -42, -14, "dark_prismarine_stairs", False),
    ("Grandstand 12", 870, 950, -42, -14, "stone_brick_stairs", False),
    ("Grandstand 15", 940, 1030, 14, 38, "polished_deepslate_stairs", False),
    ("Grandstand 21", 1150, 1250, -40, -14, "dark_prismarine_stairs", False),
    ("Grandstand 31", 1580, 1700, 14, 38, "stone_brick_stairs", False),
    ("Grandstand 34", 1880, 1990, 14, 36, "dark_prismarine_stairs", False),
    ("Grandstand 46", 3030, 3110, -40, -14, "polished_deepslate_stairs", False),
    ("Grandstand 47", 3240, 3330, 14, 38, "stone_brick_stairs", False),
]


def M(m):
    v = round(P.blocks(m))
    return v if v else (1 if m > 0 else -1 if m < 0 else 0)


def _clear_of(cells, taken):
    keep = P.keepout()
    wet = P.water()
    roads = set()
    for c in P.CAR_ROADS:
        if c in cells or any((c[0] + dx, c[1] + dz) in cells for dx in (-3, 0, 3) for dz in (-3, 0, 3)):
            roads |= {(c[0] + dx, c[1] + dz) for dx in range(-3, 4) for dz in range(-3, 4)}
    return {c for c in cells if c not in keep and c not in taken and c not in wet and c not in roads
            and P.in_box(*c)}


def _lap_band(s0, s1, d0, d1):
    part = P.lap_part(s0 - 30, s1 + 30)
    if len(part) < 2:
        return {}
    xs = [p[0] for p in part]
    zs = [p[1] for p in part]
    pad = max(abs(d0), abs(d1)) + 2
    out = {}
    L = s1 - s0
    for x in range(int(min(xs) - pad), int(max(xs) + pad) + 1):
        for z in range(int(min(zs) - pad), int(max(zs) + pad) + 1):
            s, d = P.along(part, x + .5, z + .5)
            if P.blocks(30) <= s <= P.blocks(30 + L) and P.blocks(d0) <= d <= P.blocks(d1):
                out[x, z] = s
    return out


def unmapped(taken):
    out = []
    # the paddock: team units in a row behind the pit building, square to it
    side, front, back, (s0, s1) = P._pit_side()
    sp = P.STRAIGHT_POLY
    xs = [p[0] for p in sp]
    zs = [p[1] for p in sp]
    d0, d1 = back + P.blocks(PADDOCK_D[0]), back + P.blocks(PADDOCK_D[1])
    band = {}
    for x in range(int(min(xs) - d1 - 2), int(max(xs) + d1 + 2)):
        for z in range(int(min(zs) - d1 - 2), int(max(zs) + d1 + 2)):
            s, d = P.along(sp, x + .5, z + .5)
            if s0 + P.blocks(4) <= s <= s1 - P.blocks(4) and d0 <= d * side <= d1:
                band[x, z] = s
    ok = _clear_of(set(band), taken)
    wet = P.water()
    # a metre's walk kept along the basin's edge
    band = {c: s for c, s in band.items() if c in ok and not any((c[0] + dx, c[1] + dz) in wet
                                                                    for dx in (-1, 0, 1) for dz in (-1, 0, 1))}
    if band:
        a0, a1 = min(band.values()), max(band.values())
        unit, gap = P.blocks(UNIT_W), P.blocks(UNIT_GAP)
        n = int((a1 - a0 + gap) // (unit + gap))
        a0 += (a1 - a0 - (n * unit + (n - 1) * gap)) / 2
        (ax, az), (bx, bz) = sp[0], sp[-1]
        L = math.hypot(bx - ax, bz - az)
        tx, tz = (bx - ax) / L, (bz - az) / L
        front_dir = (tz * side, -tx * side)  # toward the pit building
        k = 0
        for q in range(n):
            a = a0 + q * (unit + gap)
            cs = {c for c, s in band.items() if a <= s < a + unit}
            if len(cs) < 30:
                continue
            b = P._synthetic(-7300 - q, "team unit", cs, "team")
            b.teams = (TEAMS[k % len(TEAMS)], TEAMS[(k + 1) % len(TEAMS)])
            k += 2
            b.front = front_dir
            out.append(b)
            taken |= cs
    # the race-week grandstands
    for k, (name, s0, s1, d0, d1, seat, covered) in enumerate(STANDS):
        band = _lap_band(s0, s1, d0, d1)
        cs = _clear_of(set(band), taken)
        # the biggest connected piece only (a road or a building may split the band)
        pieces = []
        left = set(cs)
        while left:
            c = left.pop()
            comp, todo = {c}, [c]
            while todo:
                x, z = todo.pop()
                for q in ((x + 1, z), (x - 1, z), (x, z + 1), (x, z - 1)):
                    if q in left:
                        left.discard(q)
                        comp.add(q)
                        todo.append(q)
            pieces.append(comp)
        if not pieces:
            continue
        cs = max(pieces, key=len)
        if len(cs) < 150:
            print(f"{name}: too little room ({len(cs)} cells): left out", flush=True)
            continue
        b = P._synthetic(-7100 - k, name + " (race week)", cs, "tempstand")
        b.seat = seat
        b.covered = covered
        # it faces the lap: the nearest lap point to its middle
        (tx, tz), _ = P.nearest(P.LAP_CELLS, *b.centre)
        b.target = (tx, tz)
        out.append(b)
        taken |= cs
    return out


# -- MELBOURNE on the pit roof -------------------------------------------------------------------

FONT = {
    "M": ["10001", "11011", "10101", "10101", "10001", "10001", "10001"],
    "E": ["11111", "10000", "10000", "11110", "10000", "10000", "11111"],
    "L": ["10000", "10000", "10000", "10000", "10000", "10000", "11111"],
    "B": ["11110", "10001", "10001", "11110", "10001", "10001", "11110"],
    "O": ["01110", "10001", "10001", "10001", "10001", "10001", "01110"],
    "U": ["10001", "10001", "10001", "10001", "10001", "10001", "01110"],
    "R": ["11110", "10001", "10001", "11110", "10100", "10010", "10001"],
    "N": ["10001", "11001", "10101", "10011", "10001", "10001", "10001"],
}


def lettering(text, roof_cells, read_dir, up_dir, k=None):
    """{cell} of the roof that are inside a letter: the text centred on the roof cells,
    reading along read_dir with the letters' tops toward up_dir, each font pixel k blocks."""
    rx, rz = read_dir
    ux, uz = up_dir
    us = {c: c[0] * rx + c[1] * rz for c in roof_cells}
    vs = {c: c[0] * ux + c[1] * uz for c in roof_cells}
    u0, u1 = min(us.values()), max(us.values())
    v0, v1 = min(vs.values()), max(vs.values())
    n = len(text)
    if k is None:
        k = max(1, min(int((u1 - u0 - 8) / (n * 6 - 1)), int((v1 - v0 - 4) / 7)))
    width = (n * 6 - 1) * k
    ustart = (u0 + u1) / 2 - width / 2
    vtop = (v0 + v1) / 2 + 3.5 * k
    hit = set()
    for c in roof_cells:
        pu = (us[c] - ustart) / k
        pv = (vtop - vs[c]) / k
        if pu < 0 or pv < 0:
            continue
        li, col = divmod(int(pu), 6)
        row = int(pv)
        if li >= n or col >= 5 or row >= 7:
            continue
        g = FONT.get(text[li])
        if g and g[row][col] == "1":
            hit.add(c)
    return hit, k
