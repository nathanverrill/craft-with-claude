"""Jeddah landmarks (grian): what the map leaves out, and the landmark generators.

Unmapped, placed from the photos (Imagery © Esri, Maxar, Earthstar Geographics):
  - the pit building, a band along the west side of the pit lane, 9 to 31 m off its
    centre line, from about z 18085 to z 18365 (pale roof in the photos);
  - the paddock behind it, 36 to 70 m off the pit lane: eleven team units (the
    photos show pale blocks with green roof courts, in a row with gaps);
  - a covered stand on the east side of the main straight north of the main
    grandstand, z 17910 to 18045 (seat rows and white roofs in the photos);
  - the Corniche Mosque (node 608700976, Abdel-Wahed El-Wakil) and the Al-Rahmah
    mosque (node 539501874) on piers in the sea: mapped as points only.

Landmark generators: hospitality bridges over the lap, the pit building (Bahrain's
kit) under a flat roof with an overhang, paddock units with roof gardens, mosques
(white render graded from sand at the base, pilasters one out, a dome on a drum,
a minaret, a riwaq toward the entrance, a mihrab bay toward Mecca, east), the
Jeddah EDITION (white frame, recessed balconies, stepped ends with timber pergolas),
the Diamond Tower (unfinished concrete frame, clad at the bottom) and the Sail
Tower (a sail in plan tapering upward, glass graded dark to light, white fins) on
its podium. Both towers stop at a flat walkable roof at y 316.
Everything in metres goes through P.blocks / the frame.
"""
import math
import random

from . import plan as P

N4 = [(0, -1), (0, 1), (1, 0), (-1, 0)]
TOP = P.TOP_Y


def M(m):
    """Metres as a whole number of blocks (at least 1)."""
    v = round(P.blocks(m))
    return v if v else (1 if m > 0 else -1 if m < 0 else 0)


# -- value noise for gradients (never y % 2) ---------------------------------------------

def _h(*a):
    v = 0
    for k in a:
        v = (v * 1000003 + int(k) * 7919 + 0x9E3779B1) & 0xFFFFFFFF
    v ^= v >> 15
    v = (v * 2246822519) & 0xFFFFFFFF
    v ^= v >> 13
    return (v & 0xFFFF) / 65535.0


def noise(x, z, scale=6.0, seed=0):
    """Smooth value noise in [0, 1] over the ground plane."""
    fx, fz = x / scale, z / scale
    ix, iz = math.floor(fx), math.floor(fz)
    tx, tz = fx - ix, fz - iz
    tx, tz = tx * tx * (3 - 2 * tx), tz * tz * (3 - 2 * tz)
    a, b = _h(ix, iz, seed), _h(ix + 1, iz, seed)
    c, d = _h(ix, iz + 1, seed), _h(ix + 1, iz + 1, seed)
    return (a + (b - a) * tx) * (1 - tz) + (c + (d - c) * tx) * tz


def graded(palette, frac, x, z, seed=0, spread=0.12):
    """The block of an ordered dark-to-light palette at a height fraction, the band
    edges spread with smooth noise over about three layers."""
    f = frac + (noise(x, z, 5.0, seed) - 0.5) * 2 * spread
    i = int(max(0.0, min(0.999, f)) * len(palette))
    return palette[i]


# -- unmapped buildings ------------------------------------------------------------------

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

PIT_S = (None, None)  # filled from the photos' z range below
PIT_Z = (18085, 18365)
PIT_D = (-31.0, -9.0)      # metres off the pit lane centre line (west is -)
PADDOCK_D = (-70.0, -36.0)
UNITS = 11
NORTH_STAND_Z = (17910, 18045)
NORTH_STAND_D = (13.0, 40.0)  # metres east of the main straight's centre line
CORNICHE = (17344, 17970)     # node 608700976
RAHMA = (17168, 16321)        # node 539501874, the dome's centre in the photos


def _band_along(poly, x0, z0, x1, z1, d0, d1, zr=None):
    out = {}
    for x in range(x0, x1 + 1):
        for z in range(z0, z1 + 1):
            if zr and not (zr[0] <= z <= zr[1]):
                continue
            s, d = P.along(poly, x + 0.5, z + 0.5)
            if P.blocks(d0) <= d <= P.blocks(d1):
                out[x, z] = s
    return out


def unmapped(taken):
    keep = P.keepout()
    out = []
    # the pit building and the paddock
    pts = [p for p in P.PIT_POLY]
    band = _band_along(pts, 17380, PIT_Z[0] - 10, 17700, PIT_Z[1] + 10, PADDOCK_D[0], PIT_D[1], PIT_Z)
    pitc = {c for c, s in band.items() if P.blocks(PIT_D[0]) <= P.along(pts, c[0] + .5, c[1] + .5)[1]}
    pitc = {c for c in pitc if c not in keep and c not in taken}
    if pitc:
        b = P._synthetic(-7001, "pit building", pitc, "pit")
        out.append(b)
    pad = {c: s for c, s in band.items() if P.along(pts, c[0] + .5, c[1] + .5)[1] <= P.blocks(PADDOCK_D[1])
           and c not in keep and c not in taken}
    if pad:
        s0, s1 = min(pad.values()), max(pad.values())
        gap = P.blocks(5.0)
        unit = (s1 - s0 - gap * (UNITS - 1)) / UNITS
        for k in range(UNITS):
            a = s0 + k * (unit + gap)
            cs = {c for c, s in pad.items() if a <= s < a + unit}
            if len(cs) < 20:
                continue
            b = P._synthetic(-7300 - k, "paddock unit", cs, "team")
            b.teams = (TEAMS[(2 * k) % len(TEAMS)], TEAMS[(2 * k + 1) % len(TEAMS)])
            # the paddock street lies toward the pit building: + d is to the right of travel
            (ax, az), (bx, bz) = pts[0], pts[-1]
            L = math.hypot(bx - ax, bz - az)
            b.front = (-(bz - az) / L, (bx - ax) / L)
            out.append(b)
    # the covered stand north of the main grandstand
    sp = P.STRAIGHT_POLY
    st = _band_along(sp, 17440, NORTH_STAND_Z[0], 17620, NORTH_STAND_Z[1], NORTH_STAND_D[0], NORTH_STAND_D[1])
    stc = {c for c in st if c not in keep and c not in taken}
    if len(stc) > 50:
        out.append(P._synthetic(-7101, "north stand (photos)", stc, "stand"))
    # the Corniche Mosque: its compound round the node, west of the lap
    cx, cz = CORNICHE
    hw, hd = M(17), M(19)
    cs = {(x, z) for x in range(cx - hw, cx + hw) for z in range(cz - hd, cz + hd)}
    cs = {c for c in cs if c not in keep and c not in taken}
    b = P._synthetic(-7201, "Corniche Mosque", cs, "corniche")
    b.node = CORNICHE
    out.append(b)
    # the Al-Rahmah mosque on piers in the sea
    rx, rz = RAHMA
    cs = set()

    def rect(x0, z0, x1, z1):
        for x in range(rx + M(x0), rx + M(x1)):
            for z in range(rz + M(z0), rz + M(z1)):
                cs.add((x, z))
    rect(-22, -24, 19, 18)    # the prayer hall under the dome (its mapped outline, 1258945369)
    rect(-22, -58, 40, -24)   # the courtyard under its sunshades, north of the hall
    rect(-46, -52, -38, 20)   # the long arm on the sea side
    rect(-46, -52, -22, -46)  # joining it to the courtyard
    rect(40, -38, 82, -30)    # the walkway to the shore
    cs = {c for c in cs if c not in keep and c not in taken and P.in_box(*c)}
    b = P._synthetic(-7202, "Al-Rahmah Mosque", cs, "rahma")
    b.node = RAHMA
    out.append(b)
    return out


# -- small helpers -------------------------------------------------------------------------

def palm(out, x, y, z, seed, h=None):
    """A date palm: a jungle-log trunk leaning a little, fronds of jungle leaves
    arching out and drooping at the tips (branches first, then leaves)."""
    rng = random.Random(seed)
    h = h or rng.randint(M(6), M(10))
    lx, lz = rng.choice([(0, 0), (1, 0), (0, 1), (-1, 0), (0, -1)])
    tx, tz = x, z
    for k in range(1, h + 1):
        if k == h // 2 and (lx or lz):
            tx, tz = tx + lx, tz + lz
        out.set(tx, y + k, tz, "jungle_log")
    top = y + h
    out.set(tx, top + 1, tz, "jungle_leaves[persistent=true]")
    for dx, dz in [(1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (-1, -1), (1, -1), (-1, 1)]:
        n = rng.randint(2, 3) if dx and dz else rng.randint(3, 4)
        for s in range(1, n + 1):
            yy = top + (1 if s == 1 else 0) - (1 if s == n else 0)
            out.set(tx + dx * s, yy, tz + dz * s, "jungle_leaves[persistent=true]")
    return top


def dome(out, cx, cz, yb, r, shell="white_concrete", cap="gold_block", inside_air=True, odd=False):
    """A hemisphere of radius r on yb (a shell), a finial on top. `odd` centres it on
    a block; otherwise on a block corner (cx, cz the cell west/north of the centre)."""
    ox = 0 if odd else 0.5
    R = r
    top = yb
    for dx in range(-r - 1, r + 2):
        for dz in range(-r - 1, r + 2):
            fx, fz = dx - ox + (0.5 if not odd else 0), dz - ox + (0.5 if not odd else 0)
            rr = math.hypot(fx, fz)
            if rr > R + 0.3:
                continue
            hh = math.sqrt(max(0.0, R * R - rr * rr))
            hin = math.sqrt(max(0.0, (R - 1.2) ** 2 - rr * rr)) if rr < R - 1.2 else -1
            for dy in range(0, int(hh) + 1):
                if dy > hin:
                    out.set(cx + dx, yb + dy, cz + dz, shell)
                    top = max(top, yb + dy)
                elif inside_air:
                    out.set(cx + dx, yb + dy, cz + dz, "air")
    out.set(cx, top + 1, cz, cap)
    out.set(cx, top + 2, cz, "lightning_rod[facing=up]")
    return top


def boundary(cells):
    out = {}
    for x, z in cells:
        nx = nz = 0
        hit = False
        for dx, dz in N4:
            if (x + dx, z + dz) not in cells:
                nx += dx
                nz += dz
                hit = True
        if hit:
            out[x, z] = (nx, nz)
    return out


def corners(cells, bnd):
    out = set()
    for (x, z) in bnd:
        outs = [(dx, dz) for dx, dz in N4 if (x + dx, z + dz) not in cells]
        if any(a[0] * b[0] + a[1] * b[1] == 0 for a in outs for b in outs if a != b):
            out.add((x, z))
    return out


def wall_t(b, x, z, n):
    """Position along a wall: u along the long axis for long faces, else v."""
    nx, nz = n
    u, v = b.uv(x, z)
    along_u = abs(nx * b.axis[1] - nz * b.axis[0]) > abs(nx * b.axis[0] + nz * b.axis[1])
    return round(u) if along_u else round(v)


# -- mosques ---------------------------------------------------------------------------------

MOSQUE_WALL = ["smooth_sandstone", "white_terracotta", "white_concrete", "white_concrete", "smooth_quartz"]


def mosque(out, b, cells, hall, y0, wall_h, dome_r, minaret, minaret_h, entrance="west", qibla="east",
           riwaq=3, seed=0, cols=True):
    """A mosque in white render: `hall` the prayer hall's cells (a rectangle), on a
    floor at y0. Walls graded sand at the base to white, pilasters one out every
    five, tall windows between, a parapet band; a drum and dome over the hall's
    middle; a riwaq (arcade) along the entrance side; a mihrab bay toward Mecca;
    a square minaret with a balcony and a lantern."""
    gx = {"east": (1, 0), "west": (-1, 0), "north": (0, -1), "south": (0, 1)}
    hb = boundary(hall)
    hc = corners(hall, hb)
    xs = [c[0] for c in hall]
    zs = [c[1] for c in hall]
    hx0, hx1, hz0, hz1 = min(xs), max(xs), min(zs), max(zs)
    for (x, z) in hall:
        if cols:
            out.col(x, z, y0, "smooth_sandstone")
        out.set(x, y0, z, "smooth_sandstone")
        if (x, z) in hb:
            n = hb[x, z]
            t = (z - hz0) if n[0] else (x - hx0)
            for k in range(1, wall_h + 1):
                blk = graded(MOSQUE_WALL[:4], k / wall_h, x, z, seed)
                if (x, z) not in hc and 2 <= k <= wall_h - 3 and t % 5 in (2, 3) and \
                        min(x - hx0, hx1 - x, z - hz0, hz1 - z) == 0:
                    blk = "glass" if k < wall_h - 3 else blk
                out.set(x, y0 + k, z, blk)
            out.set(x, y0 + wall_h + 1, z, "smooth_quartz")
            out.set(x, y0 + wall_h + 2, z, "smooth_quartz_slab[type=bottom]")
            # window heads: an upside-down stair either side reads as a pointed arch
            if (x, z) not in hc and t % 5 in (2, 3):
                ox, oz = (1 if n[0] > 0 else -1 if n[0] < 0 else 0), (1 if n[1] > 0 else -1 if n[1] < 0 else 0)
                f = {(1, 0): "west", (-1, 0): "east", (0, 1): "north", (0, -1): "south"}.get((ox, oz))
                if f:
                    out.set(x + ox, y0 + wall_h - 3, z + oz, f"smooth_quartz_slab[type=top]")
            # pilasters: one out, every five, with a base and a cap
            if t % 5 == 0 or (x, z) in hc:
                ox, oz = (1 if n[0] > 0 else -1 if n[0] < 0 else 0), (1 if n[1] > 0 else -1 if n[1] < 0 else 0)
                for (px, pz) in ([(x + ox, z)] if ox else []) + ([(x, z + oz)] if oz else []):
                    if (px, pz) in hall:
                        continue
                    if cols:
                        out.col(px, pz, y0, "smooth_sandstone")
                    out.set(px, y0, pz, "cut_sandstone")
                    out.set(px, y0 + 1, pz, "cut_sandstone")
                    for k in range(2, wall_h):
                        out.set(px, y0 + k, pz, "smooth_quartz")
                    out.set(px, y0 + wall_h, pz, "chiseled_quartz_block")
        else:
            out.set(x, y0, z, "smooth_sandstone")
            out.set(x, y0 + 1, z, "red_carpet")
            for k in range(2, wall_h + 1):
                out.set(x, y0 + k, z, "air")
            out.set(x, y0 + wall_h + 1, z, "smooth_quartz")
            out.set(x, y0 + wall_h + 2, z, "air")
    # the door, in the middle of the entrance side
    ex, ez = gx[entrance]
    mx, mz = (hx0 + hx1) // 2, (hz0 + hz1) // 2
    door = (hx0 if ex < 0 else hx1 if ex > 0 else mx, hz0 if ez < 0 else hz1 if ez > 0 else mz)
    for w in (-1, 0, 1):
        dx, dz = (0, w) if ex else (w, 0)
        for k in range(1, 5):
            out.set(door[0] + dx, y0 + k, door[1] + dz, "air")
    # riwaq: an arcade along the entrance side
    if riwaq:
        span = range(hz0, hz1 + 1) if ex else range(hx0, hx1 + 1)
        for d in range(1, riwaq + 1):
            for s in span:
                x, z = (door[0] + ex * d, s) if ex else (s, door[1] + ez * d)
                if (x, z) in hall:
                    continue
                if cols:
                    out.col(x, z, y0, "smooth_sandstone")
                out.set(x, y0, z, "smooth_sandstone")
                pier = (s - (hz0 if ex else hx0)) % 4 == 0 and d == riwaq
                end = s in (span[0], span[-1])
                for k in range(1, 6):
                    if pier or (end and d == riwaq):
                        blk = "smooth_quartz" if k < 5 else "chiseled_quartz_block"
                    elif k == 5:
                        blk = "white_concrete"
                    elif k == 4 and d == riwaq:
                        f = (s - (hz0 if ex else hx0)) % 4
                        sd = ("north" if f == 1 else "south") if ex else ("west" if f == 1 else "east")
                        blk = f"smooth_quartz_stairs[facing={sd},half=top]" if f in (1, 3) else "air"
                    else:
                        blk = "air"
                    out.set(x, y0 + k, z, blk)
                out.set(x, y0 + 6, z, "smooth_quartz_slab[type=bottom]")
    # mihrab: a bay on the qibla wall, with a stepped half-dome
    qx, qz = gx[qibla]
    mc = (hx1 + 1 if qx > 0 else hx0 - 1 if qx < 0 else mx, hz1 + 1 if qz > 0 else hz0 - 1 if qz < 0 else mz)
    for w in (-1, 0, 1):
        for d in (0, 1):
            x, z = (mc[0] + qx * d, mc[1] + w) if qx else (mc[0] + w, mc[1] + qz * d)
            if cols:
                out.col(x, z, y0, "smooth_sandstone")
            for k in range(0, wall_h - 1):
                out.set(x, y0 + k, z, graded(MOSQUE_WALL[:4], k / wall_h, x, z, seed))
            out.set(x, y0 + wall_h - 1, z, "smooth_quartz_slab[type=bottom]" if abs(w) == 1 or d == 1
                    else "smooth_quartz")
    # inside: the niche, a hanging lamp under the dome
    x, z = (mc[0] - qx, mc[1]) if qx else (mc[0], mc[1] - qz)
    for k in (1, 2, 3):
        out.set(x, y0 + k, z, "air")
    out.set(x, y0 + 1, z, "green_carpet")
    # drum and dome over the hall's middle
    r = dome_r
    yb = y0 + wall_h + 1
    dc = ((hx0 + hx1) // 2, (hz0 + hz1) // 2)
    for dx in range(-r - 1, r + 2):
        for dz in range(-r - 1, r + 2):
            rr = math.hypot(dx + 0.5, dz + 0.5) if False else math.hypot(dx, dz)
            if r - 1 <= rr <= r + 0.4:
                for k in range(1, 3):
                    win = k == 1 and (math.degrees(math.atan2(dz, dx)) % 30) < 8
                    out.set(dc[0] + dx, yb + k, dc[1] + dz, "glass" if win else "white_terracotta")
                out.set(dc[0] + dx, yb + 3, dc[1] + dz, "smooth_quartz")
            elif rr < r - 1:
                out.set(dc[0] + dx, yb, dc[1] + dz, "air")
                for k in range(1, 4):
                    out.set(dc[0] + dx, yb + k, dc[1] + dz, "air")
    dtop = dome(out, dc[0], dc[1], yb + 3, r, odd=True)
    lamp_y = yb - 1
    for y in range(lamp_y - 3, dtop):
        if (dc[0], y, dc[1]) not in out.blocks or out.blocks[dc[0], y, dc[1]] == "air":
            out.set(dc[0], y, dc[1], "chain[axis=y]")
    out.set(dc[0], lamp_y - 4, dc[1], "lantern[hanging=true]")
    # minaret
    if minaret:
        sx, sz = minaret
        bal = int(minaret_h * 0.78)
        for dx in (0, 1, 2):
            for dz in (0, 1, 2):
                x, z = sx + dx, sz + dz
                if cols:
                    out.col(x, z, y0, "smooth_sandstone")
                edge = dx != 1 or dz != 1
                for k in range(0, bal + 1):
                    if edge:
                        blk = graded(MOSQUE_WALL[:4], min(1.0, k / (bal * 0.6)), x, z, seed + 1)
                        if dx == 1 and dz != 1 and k % 6 == 3:
                            blk = "glass"
                    else:
                        blk = "ladder[facing=north]" if False else "air"
                    out.set(x, y0 + k, z, blk if k else "smooth_sandstone")
                # the lantern above the balcony: posts at the corners, open sides
                for k in range(bal + 1, bal + 4):
                    corner = dx != 1 and dz != 1
                    out.set(x, y0 + k, z, "smooth_quartz" if corner else "air")
                out.set(x, y0 + bal + 4, z, "smooth_quartz")
                out.set(x, y0 + bal + 5, z, "smooth_quartz_slab[type=bottom]" if edge else "smooth_quartz")
        out.set(sx + 1, y0 + bal + 6, sz + 1, "gold_block")
        out.set(sx + 1, y0 + bal + 7, sz + 1, "lightning_rod[facing=up]")
        # the balcony: a ring one out on upside-down stairs, a slab rail
        for dx in range(-1, 4):
            for dz in range(-1, 4):
                if 0 <= dx <= 2 and 0 <= dz <= 2:
                    continue
                x, z = sx + dx, sz + dz
                face = "south" if dz == -1 else "north" if dz == 3 else "east" if dx == -1 else "west"
                out.set(x, y0 + bal - 1, z, f"smooth_quartz_stairs[facing={face},half=top]")
                out.set(x, y0 + bal, z, "smooth_quartz")
                out.set(x, y0 + bal + 1, z, "smooth_quartz_slab[type=bottom]")
        out.set(sx + 1, y0 + bal + 1, sz + 1, "smooth_quartz")  # a floor in the lantern
        out.set(sx + 1, y0 + bal + 2, sz + 1, "lantern[hanging=false]")


def corniche_mosque(b, rng, ground):
    """The Corniche Mosque (El-Wakil): a compound on the shore with a low wall, a
    paved court with palms, a square hall facing Mecca with a dome and a minaret."""
    from .gen import Out
    out = Out()
    cells = b.cells
    y0 = max(ground(*c) for c in cells) if len(cells) < 4000 else P.SEA_Y + 2
    y0 = max(y0, P.SEA_Y + 2)
    cx, cz = b.node
    # the hall: 16 x 16, pulled west if the compound was cut back from the lap
    xs = [c[0] for c in cells]
    hx1 = min(cx + M(8), max(xs) - 4)
    hx0 = hx1 - M(16) + 1
    hall = {(x, z) for x in range(hx0, hx1 + 1) for z in range(cz - M(8), cz + M(8))} & cells
    bnd = boundary(cells)
    for (x, z) in cells:
        out.col(x, z, y0, "cut_sandstone" if (x, z) in bnd else "sandstone")
        out.set(x, y0, z, "smooth_sandstone" if (x * 3 + z) % 11 else "cut_sandstone")
        for k in range(1, 4):
            out.set(x, y0 + k, z, "air")
    for (x, z), n in bnd.items():  # a low wall with a cap; a gate on the land side
        gate = abs(z - cz) <= 2 and n[0] > 0
        if gate:
            continue
        out.set(x, y0 + 1, z, "smooth_sandstone")
        out.set(x, y0 + 2, z, "sandstone_wall" if (x + z) % 4 else "smooth_sandstone")
        if (x + z) % 4 == 0:
            out.set(x, y0 + 3, z, "lantern[hanging=false]")
    minaret = (hx0 - 4, cz - M(8) - 2)
    if minaret not in cells:
        minaret = (hx0, cz - M(8) - 4)
    mosque(out, b, cells, hall, y0, M(7), M(6), minaret, M(24), entrance="west", qibla="east", seed=b.id & 0xFF)
    # palms in planters across the court, each its own
    hz0 = min(z for _, z in hall)
    hz1 = max(z for _, z in hall)
    for k, (px, pz) in enumerate([(hx0 - 9, hz0 + 1), (hx0 - 9, hz1 - 1), (hx1 - 2, hz1 + 4), (hx0 + 2, hz1 + 4)]):
        if (px, pz) in cells and (px, pz) not in hall and all((px + dx, pz + dz) in cells for dx, dz in N4):
            out.set(px, y0, pz, "grass_block")
            for dx, dz in N4:
                out.set(px + dx, y0, pz + dz, "moss_block")
                out.set(px + dx, y0 + 1, pz + dz, "moss_carpet")
            palm(out, px, y0, pz, b.id + 31 * k)
    return out


def rahma(b, rng, ground):
    """Al-Rahmah mosque, 'the floating mosque': a white deck on piers over the sea;
    the hall under a large dome on a drum, a courtyard of white sunshades on posts
    behind an arcade, a long arcaded arm on the sea side, a walkway to the shore."""
    from .gen import Out
    out = Out()
    cells = b.cells
    deck = P.SEA_Y + 2
    rx, rz = b.node
    bnd = boundary(cells)
    for (x, z) in cells:
        g = P.terrain_m(x, z)
        land = g > 0.4
        if land:
            out.col(x, z, deck, "smooth_sandstone")
        out.set(x, deck, z, "smooth_sandstone" if (x, z) not in bnd else "smooth_quartz")
        for k in range(1, 4):
            out.set(x, deck + k, z, "air")
        if not land:
            # piers on a 6 grid down to the sea floor; a beam under the deck's edge
            if (x - rx) % M(6) == 0 and (z - rz) % M(6) == 0 or (x, z) in bnd and (x + z) % M(6) == 0:
                floor = P.FRAME.y(g)
                for y in range(max(floor, -50), deck):
                    out.set(x, y, z, "white_concrete" if y >= P.SEA_Y - 1 else "stone")
            elif (x, z) in bnd:
                out.set(x, deck - 1, z, "smooth_quartz_stairs[facing=%s,half=top]" % (
                    {(1, 0): "west", (-1, 0): "east", (0, 1): "north", (0, -1): "south"}.get(
                        (max(-1, min(1, bnd[x, z][0])), max(-1, min(1, bnd[x, z][1]))), "north")))
    # rails round the deck's edge
    for (x, z), n in bnd.items():
        out.set(x, deck + 1, z, "white_stained_glass_pane" if (x + z) % 5 else "smooth_quartz")
    hall = {(x, z) for x in range(rx - M(22), rx + M(19)) for z in range(rz - M(24) + 4, rz + M(18))} & cells
    minaret = (rx - M(22) + 1, rz - M(24) - 5)  # in the courtyard's corner by the hall
    mosque(out, b, cells, hall, deck, M(9), M(12), minaret if minaret in cells else None, M(30),
           entrance="north", qibla="east", riwaq=0, seed=7, cols=False)
    # piers under the hall and minaret too
    # the courtyard: an arcade round it, white sunshades on posts in a grid
    cx0, cx1, cz0, cz1 = rx - M(22), rx + M(40) - 1, rz - M(58), rz - M(24) - 1
    for x in range(cx0, cx1 + 1):
        for z in range(cz0, cz1 + 1):
            if (x, z) not in cells:
                continue
            edge = x in (cx0, cx1) or z == cz0
            if edge and (x, z) in bnd:
                post = (x - cx0) % 4 == 0 if z == cz0 else (z - cz0) % 4 == 0
                for k in range(1, 5):
                    out.set(x, deck + k, z, "smooth_quartz" if post or k == 4 else (
                        "smooth_quartz_stairs[facing=%s,half=top]" % ("east" if x == cx1 else "west" if x == cx0
                                                                      else "north") if k == 3 else "air"))
                out.set(x, deck + 5, z, "smooth_quartz_slab[type=bottom]")
    # sunshades: square umbrellas, 6 a side, on a 9 grid
    sp = M(9)
    for gx in range(cx0 + 5, cx1 - 3, sp):
        for gz in range(cz0 + 5, cz1 - 3, sp):
            if (gx, gz) not in cells:
                continue
            for k in range(1, 5):
                out.set(gx, deck + k, gz, "white_concrete" if k < 4 else "smooth_quartz")
            for dx in range(-3, 4):
                for dz in range(-3, 4):
                    r = max(abs(dx), abs(dz))
                    y = deck + 6 - (1 if r == 3 else 0)
                    blk = "white_wool" if r < 3 else "white_carpet"
                    if (gx + dx, gz + dz) in cells:
                        out.set(gx + dx, y, gz + dz, blk if r < 3 else "smooth_quartz_slab[type=bottom]")
            out.set(gx, deck + 5, gz, "white_concrete")
            out.set(gx, deck + 7, gz, "white_carpet")
    # the long arm: an arcade over the deck, roofed
    ax0, ax1 = rx - M(46), rx - M(38) - 1
    for x in range(ax0, ax1 + 1):
        for z in range(rz - M(52), rz + M(20)):
            if (x, z) not in cells:
                continue
            side = x in (ax0, ax1)
            post = side and (z - rz) % 4 == 0
            for k in range(1, 5):
                out.set(x, deck + k, z, "smooth_quartz" if post else (
                    "smooth_quartz_stairs[facing=%s,half=top]" % ("east" if x == ax0 else "west")
                    if side and k == 4 else "air"))
            out.set(x, deck + 5, z, "white_concrete" if not side else "smooth_quartz")
            if side:
                out.set(x, deck + 6, z, "smooth_quartz_slab[type=bottom]")
            elif (z - rz) % 8 == 2:
                out.set(x, deck + 4, z, "lantern[hanging=true]")
    return out


# -- hospitality bridges over the lap ----------------------------------------------------

def hosp_bridge(b, rng, ground):
    """A two-storey glass bridge over the lap: a white soffit HOSP_CLEAR over the
    track, a white frame (posts every 5, slab edges), glass between, a roof terrace
    with a rail, an overhang ring one out; carried on paired walls off the track."""
    from .gen import Out
    out = Out()
    cells = b.cells
    keep = P.keepout()
    rage = P.rage_surface()
    under = [rage[c][0] if c in rage else ground(*c) for c in cells if c in keep] or [ground(*c) for c in cells]
    deck = max(under) + 1 + M(P.HOSP_CLEAR)
    st = M(4.5)
    h = 2 * st
    bnd = boundary(cells)
    cor = corners(cells, bnd)
    for (x, z) in cells:
        out.extra[x, z] = deck
        u, _ = b.uv(x, z)
        pier = (x, z) not in keep and round(u) % M(10) in (0, 1)
        if pier:
            out.col(x, z, deck, "white_concrete")
        out.set(x, deck, z, "smooth_quartz" if (x, z) in bnd else "smooth_stone")
        if (x, z) in bnd:
            t = wall_t(b, x, z, bnd[x, z])
            for k in range(1, h + 1):
                post = (x, z) in cor or t % 5 == 0
                band = k % st == 0
                out.set(x, deck + k, z, "white_concrete" if post or band else (
                    "light_blue_stained_glass" if k % st == 1 else "glass"))
            out.set(x, deck + h + 1, z, "white_stained_glass_pane")
        else:
            for k in range(1, h + 1):
                out.set(x, deck + k, z, "smooth_stone" if k == st else "air")
            out.set(x, deck + h, z, "smooth_quartz")
            if (x * 7 + z * 3) % 23 == 0:
                out.set(x, deck + st, z, "sea_lantern")
                out.set(x, deck + h, z, "sea_lantern")
            out.set(x, deck + h + 1, z, "air")
    # the overhang ring one out at roof level, upside-down stairs under it
    for (x, z), (nx, nz) in bnd.items():
        for dx, dz in N4:
            q = (x + dx, z + dz)
            if q in cells or (dx and nx * dx <= 0) or (dz and nz * dz <= 0):
                continue
            out.extra[q] = min(out.extra.get(q, 10 ** 6), deck + h - 1)
            out.set(q[0], deck + h, q[1], "smooth_quartz_slab[type=top]")
            face = {(1, 0): "west", (-1, 0): "east", (0, 1): "north", (0, -1): "south"}[(dx, dz)]
            out.set(q[0], deck + h - 1, q[1], f"smooth_quartz_stairs[facing={face},half=top]")
    return out


# -- the Jeddah EDITION ----------------------------------------------------------------------

def edition(b, rng, ground, storeys_main=6, storey=None):
    """The Jeddah EDITION (storey count guessed): a long white block stepping down at
    both ends to roof terraces under timber pergolas; a white frame (posts every 4,
    slab edges) with each room's balcony recessed behind a glass rail; a glazed lobby
    on timber posts; an overhang ring at the top roof; palms on the terraces."""
    from .gen import Out
    out = Out()
    storey = storey or M(4)
    cells = b.cells
    us = [b.uv(*c)[0] for c in cells]
    umin, umax = min(us), max(us)
    L = umax - umin

    def st(c):
        f = (b.uv(*c)[0] - umin) / L
        return storeys_main if 0.22 <= f <= 0.8 else storeys_main - 2 if 0.1 <= f <= 0.9 else storeys_main - 4
    S = {c: st(c) for c in cells}
    from .gen import mode
    y0 = mode([ground(*c) for c in cells])
    bnd0 = boundary(cells)
    for c in cells:
        out.col(c[0], c[1], y0, "smooth_sandstone" if c in bnd0 else "stone")
        out.set(c[0], y0, c[1], "smooth_sandstone" if c in bnd0 else "polished_diorite")
    for s in range(1, storeys_main + 1):
        level = {c for c in cells if S[c] >= s}
        if not level:
            continue
        bnd = boundary(level)
        cor = corners(level, bnd)
        for (x, z) in level:
            yb = y0 + (s - 1) * storey
            if (x, z) in bnd:
                n = bnd[x, z]
                t = wall_t(b, x, z, n)
                post = (x, z) in cor or t % 4 == 0
                ox = 1 if n[0] > 0 else -1 if n[0] < 0 else 0
                oz = 1 if n[1] > 0 else -1 if n[1] < 0 else 0
                inner = (x - ox, z - oz)
                for k in range(1, storey + 1):
                    if k == storey:
                        blk = "smooth_quartz"
                    elif post:
                        blk = "stripped_spruce_log" if s == 1 else "white_concrete"
                    elif s == 1:
                        blk = "glass" if k < storey - 1 else "white_concrete"
                    else:
                        blk = "white_stained_glass_pane" if k == 1 else "air"
                        if inner in level and inner not in bnd:
                            out.set(inner[0], yb + k, inner[1], "glass" if k < storey - 1 else "white_concrete")
                    out.set(x, yb + k, z, blk)
            else:
                for k in range(1, storey + 1):
                    if (x, yb + k, z) in out.blocks and out.blocks[x, yb + k, z] != "air":
                        continue
                    out.set(x, yb + k, z, "smooth_stone" if k == storey else "air")
                if (x * 5 + z * 11) % 29 == 0:
                    out.set(x, yb + storey, z, "sea_lantern")
    # roofs: each column's top; a parapet where the roof meets the edge; pergolas on terraces
    for (x, z) in cells:
        top = y0 + S[x, z] * storey
        out.set(x, top, z, "smooth_quartz" if (x, z) in bnd0 else "smooth_sandstone")
        lower_n = [(dx, dz) for dx, dz in N4 if (x + dx, z + dz) not in cells]
        if lower_n:
            out.set(x, top + 1, z, "white_stained_glass_pane" if S[x, z] < storeys_main else "smooth_quartz_slab[type=bottom]")
        for k in range(1, 4):
            if (x, top + k, z) not in out.blocks:
                out.set(x, top + k, z, "air")
    # pergolas: stripped spruce posts on a 4 grid on the terraces, spruce slab slats
    for (x, z) in cells:
        if S[x, z] == storeys_main or (x, z) in bnd0:
            continue
        top = y0 + S[x, z] * storey
        u, v = b.uv(x, z)
        if any(S.get((x + dx, z + dz), 0) > S[x, z] for dx, dz in N4):
            continue  # against the taller wall: leave a walk
        if round(u) % 4 == 0 and round(v) % 4 == 0:
            for k in range(1, 4):
                out.set(x, top + k, z, "stripped_spruce_log")
        if round(u) % 2 == 0:
            out.set(x, top + 4, z, "spruce_slab[type=bottom]")
    # the top roof's overhang ring one out, upside-down stairs under it
    topcells = {c for c in cells if S[c] == storeys_main}
    tb = boundary(topcells)
    for (x, z), (nx, nz) in tb.items():
        for dx, dz in N4:
            q = (x + dx, z + dz)
            if q in topcells:
                continue
            y = y0 + storeys_main * storey
            if q in cells:
                continue
            out.set(q[0], y, q[1], "smooth_quartz_slab[type=top]")
            face = {(1, 0): "west", (-1, 0): "east", (0, 1): "north", (0, -1): "south"}[(dx, dz)]
            out.set(q[0], y - 1, q[1], f"smooth_quartz_stairs[facing={face},half=top]")
    # a few palms in planters on the lowest terraces
    low = sorted(c for c in cells if S[c] == storeys_main - 4 and c not in bnd0
                 and all((c[0] + dx, c[1] + dz) in cells for dx, dz in N4))
    for k, (x, z) in enumerate(low[3::max(1, len(low) // 4)][:4]):
        top = y0 + S[x, z] * storey
        out.set(x, top, z, "grass_block")
        palm(out, x, top, z, b.id + k, h=M(5))
    return out


# -- the towers ----------------------------------------------------------------------------

def diamond(b, rng, ground):
    """The Diamond Tower, unfinished (mapped 432 m, 93 levels; the photos show the
    frame going up): its real footprint, floor slabs every 4 m, perimeter columns,
    a concrete core; the lowest third clad in blue glass between white bands, the
    rest a bare concrete frame graded dark to light upward; cut at y 316 to a flat
    walkable roof (air above)."""
    from .gen import Out, mode, distance_from
    out = Out()
    cells = b.cells
    bnd = boundary(cells)
    cor = corners(cells, bnd)
    y0 = mode([ground(*c) for c in cells])
    d = distance_from(cells, set(bnd))
    maxd = max(d.values())
    core = {c for c, v in d.items() if v >= maxd - M(7)}
    corewall = boundary(core)
    st = M(4)
    top = TOP
    first = y0 + st + (top - y0) % st  # a tall lobby takes the remainder
    slabs = set(range(first, top + 1, st))
    clad = y0 + (top - y0) // 3
    frame = ["gray_concrete", "light_gray_concrete", "stone", "smooth_stone"]
    for (x, z) in cells:
        out.col(x, z, y0, "gray_concrete")
        out.set(x, y0, z, "polished_andesite")
        edge = (x, z) in bnd
        t = wall_t(b, x, z, bnd[x, z]) if edge else 0
        for y in range(y0 + 1, top + 1):
            frac = (y - y0) / (top - y0)
            if y == top:
                blk = "smooth_stone"
            elif y in slabs:
                blk = graded(frame, frac, x, z, 3) if edge else (
                    "sea_lantern" if (x * 7 + z * 13 + y) % 41 == 0 else "smooth_stone")
            elif edge:
                post = (x, z) in cor or t % M(4) == 0
                if post:
                    blk = "white_concrete" if y < clad else graded(frame, frac, x, z, 5)
                elif y < clad:
                    blk = "light_blue_stained_glass" if (y - first) % st else "white_concrete"
                elif y < first:
                    blk = "glass"
                else:
                    blk = "air"
            elif (x, z) in corewall:
                k = (y - first) % st
                door = k in (1, 2) and (x + z) % 9 == 0
                blk = "air" if door else "gray_concrete"
            else:
                blk = "air"
            out.set(x, y, z, blk)
    # the lobby: doors on the side nearest a road
    rp, _ = P.nearest(P.ROAD_CELLS, *b.centre)
    door = min((c for c in bnd if c not in cor), key=lambda c: (c[0] - rp[0]) ** 2 + (c[1] - rp[1]) ** 2)
    for dx in (-1, 0, 1):
        for dz in (-1, 0, 1):
            c = (door[0] + dx, door[1] + dz)
            if c in bnd:
                for y in (y0 + 1, y0 + 2, y0 + 3):
                    out.set(c[0], y, c[1], "air")
    return out


def sail(b, rng, ground):
    """The Sail Tower on its podium (the plot): the podium two storeys, glazed
    restaurant fronts (Shang Palace, Waterfront Kitchen) under a deep white canopy,
    a roof garden; the tower a sail in plan (a straight white spine, a glass belly)
    tapering upward, glass graded dark to light, white fins one out every six; cut at
    y 316 to a flat walkable roof. The tower's real plan is not mapped: guessed."""
    from .gen import Out, mode
    out = Out()
    cells = b.cells
    bnd = boundary(cells)
    cor = corners(cells, bnd)
    y0 = mode([ground(*c) for c in cells])
    st = M(5)
    ptop = y0 + 2 * st
    for (x, z) in cells:
        out.col(x, z, y0, "smooth_sandstone")
        out.set(x, y0, z, "smooth_sandstone" if (x, z) in bnd else "polished_diorite")
        if (x, z) in bnd:
            t = wall_t(b, x, z, bnd[x, z])
            for k in range(1, 2 * st + 1):
                post = (x, z) in cor or t % 6 == 0
                if k in (st, 2 * st):
                    blk = "white_concrete"
                elif post:
                    blk = "smooth_quartz"
                elif k <= st:
                    blk = "glass"
                else:
                    blk = "light_blue_stained_glass" if k == st + 1 else "glass"
                out.set(x, y0 + k, z, blk)
            out.set(x, ptop + 1, z, "white_stained_glass_pane")
        else:
            for k in range(1, 2 * st):
                out.set(x, y0 + k, z, "smooth_stone" if k == st else "air")
            out.set(x, ptop, z, "smooth_sandstone")
            if (x * 3 + z * 7) % 37 == 0:
                out.set(x, y0 + st, z, "sea_lantern")
    # the canopy one out round the ground floor
    for (x, z), (nx, nz) in bnd.items():
        for dx, dz in N4:
            q = (x + dx, z + dz)
            if q in cells or (dx and nx * dx <= 0) or (dz and nz * dz <= 0):
                continue
            for s in (1, 2):
                q2 = (x + dx * s, z + dz * s)
                if q2 not in cells:
                    out.set(q2[0], y0 + st, q2[1], "smooth_quartz_slab[type=top]")
    # the tower: a sail in plan, the spine along x at its south edge
    xs = [c[0] for c in cells]
    zs = [c[1] for c in cells]
    cx = round(sum(xs) / len(xs))
    spine_z = min(max(zs) - M(10), round(sum(zs) / len(zs)) + M(14))
    L0, D0 = M(28), M(26)
    real_top = y0 + M(264)
    glass = ["cyan_stained_glass", "light_blue_stained_glass", "light_blue_stained_glass", "glass"]
    prev = None
    tcells_by_y = {}
    for y in range(ptop + 1, TOP + 1):
        f = (y - ptop) / (real_top - ptop)
        half = L0 * (1 - 0.22 * f)
        depth = D0 * (1 - 0.55 * f)
        lvl = set()
        for x in range(cx - math.ceil(half), cx + math.ceil(half) + 1):
            uu = (x - cx) / half
            if abs(uu) > 1:
                continue
            dd = depth * (1 - uu * uu) ** 0.8
            for z in range(spine_z - math.ceil(dd), spine_z + 1):
                if (x, z) in cells:
                    lvl.add((x, z))
        tcells_by_y[y] = lvl
    for y, lvl in tcells_by_y.items():
        tb = boundary(lvl)
        slab = (y - ptop) % M(4) == 0 or y == TOP
        frac = (y - ptop) / (TOP - ptop)
        for (x, z) in lvl:
            if y == TOP:
                blk = "smooth_quartz"
            elif (x, z) in tb:
                spine = z >= spine_z - 1
                fin = (x - cx) % 6 == 0
                if spine:
                    blk = "white_concrete"
                elif slab:
                    blk = "white_concrete"
                else:
                    blk = graded(glass, frac, x, z, 11)
                if fin and not spine:
                    n = tb[x, z]
                    if n[1] < 0 and (x, z - 1) not in lvl:
                        out.set(x, y, z - 1, "smooth_quartz")
            elif slab:
                blk = "sea_lantern" if (x * 5 + z * 3 + y) % 31 == 0 else "smooth_stone"
            else:
                blk = "air"
            out.set(x, y, z, blk)
    return out
