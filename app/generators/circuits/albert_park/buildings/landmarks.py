"""Albert Park landmarks (grian): what the map leaves out, and the lettering.

Unmapped, placed from the photos (Imagery © Esri, Maxar, Earthstar Geographics) and from
knowledge of race week (logged in f1_issues.md as placed, not measured):
  - the paddock behind the pit building: team units in a row 6 to 24 m behind its back
    wall (the photos show a bare strip with trucks there, then trees and an oval);
  - the race-week grandstands (temporary scaffold stands, not mapped): the Fangio stand
    opposite the pits, the Brabham stand on the run to turn 1, stands after turn 3,
    at turns 4 and 5 by MSAC, at the north end (Clark), on Lakeside Drive (Waite) and
    on the approach to the last corners. Each is a band along the lap, set back from
    the lap's centre line, clear of the lake, the park roads and every building.
The pit building is mapped as the sports pavilions on Aughtie Drive (it is used all year
for indoor sport): its pieces are joined into one, and its roof carries MELBOURNE in
blue letters, as the photos show, reading from the straight.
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

PADDOCK_D = (6.0, 24.0)   # metres behind the pit building's back wall
UNITS = 6
# (name, s0, s1 metres along the lap from the start of the pit straight, d0, d1 metres off
#  the lap's centre line, + right of travel (the inside of this clockwise lap), seat)
STANDS = [
    ("Fangio stand", 230, 560, -46, -20, "polished_deepslate_stairs"),
    ("Brabham stand", 800, 925, -48, -22, "dark_prismarine_stairs"),
    ("Hill stand", 1190, 1320, -42, -20, "stone_brick_stairs"),
    ("Lauda stand", 1480, 1620, 20, 42, "dark_prismarine_stairs"),
    ("Clark stand", 2300, 2420, -42, -20, "polished_deepslate_stairs"),
    ("Waite stand", 2680, 2790, -42, -20, "dark_prismarine_stairs"),
    ("Moss stand", 3420, 3560, -40, -20, "stone_brick_stairs"),
    ("Prost stand", 5060, 5200, -40, -20, "polished_deepslate_stairs"),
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
    # the paddock: team units in a row behind the pit building
    sp = P.STRAIGHT_POLY
    s0, s1 = P.PIT_SPAN
    xs = [p[0] for p in sp]
    zs = [p[1] for p in sp]
    d0, d1 = P.PIT_BACK + P.blocks(PADDOCK_D[0]), P.PIT_BACK + P.blocks(PADDOCK_D[1])
    band = {}
    for x in range(int(min(xs) - d1 - 2), int(max(xs) + d1 + 2)):
        for z in range(int(min(zs) - d1 - 2), int(max(zs) + d1 + 2)):
            s, d = P.along(sp, x + .5, z + .5)
            if s0 + P.blocks(8) <= s <= s1 - P.blocks(8) and d0 <= d <= d1:
                band[x, z] = s
    ok = _clear_of(set(band), taken)
    band = {c: s for c, s in band.items() if c in ok}
    if band:
        a0, a1 = min(band.values()), max(band.values())
        gap = P.blocks(6.0)
        unit = (a1 - a0 - gap * (UNITS - 1)) / UNITS
        (ax, az), (bx, bz) = sp[0], sp[-1]
        L = math.hypot(bx - ax, bz - az)
        front = ((bz - az) / L, -(bx - ax) / L)  # toward the pit building (left of travel... its back)
        for k in range(UNITS):
            a = a0 + k * (unit + gap)
            cs = {c for c, s in band.items() if a <= s < a + unit}
            if len(cs) < 40:
                continue
            b = P._synthetic(-7300 - k, "paddock unit", cs, "team")
            b.teams = (TEAMS[(2 * k) % len(TEAMS)], TEAMS[min(2 * k + 1, len(TEAMS) - 1)])
            b.front = front
            out.append(b)
            taken |= cs
    # the race-week grandstands
    for k, (name, s0, s1, d0, d1, seat) in enumerate(STANDS):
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
