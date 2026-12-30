"""The Circuit Wheel, the Leader Tower, the big screens and the crossover bridge."""
import os
import numpy as np
from rage import CLS, S, L, Layer, concrete, hash01, line, near_line, ring, text, tight, tube
from kit import DATA

A = Layer("landmarks", "rage")
put = lambda c, b: A.put(c[:, 0], c[:, 1], c[:, 2], b)

# ------------------------------------------------------------------ the crossover
# The West Straight (surface y 98) over the road from Degner to 110R (surface y 86).


def crossover():
    x, z = (v.ravel() for v in np.meshgrid(np.arange(-860, -660), np.arange(1190, 1380)))
    lap, up, uy = near_line(4840, 5010, x, z)
    _, lo, ly = near_line(2480, 2650, x, z)
    top = S.at("top", x, z).astype(int)
    a, N, F = np.abs(up), 30, 28                         # clear width of the lower road: N blocks to its right, F to its left
    W = 21                                               # half the deck, outside the edge barriers
    clear = (lo > -N) & (lo < F)
    deck = uy - 1                                        # the course under the surface
    span = (lap > 4880) & (lap < 4970)
    under = a <= W

    # embankments: solid under the approaches, one-in-one grass banks beside them
    want = np.where(under, deck, deck - np.rint((a - W) * 0.8).astype(int))
    e = ~clear & span & (want > top) & (a < W + 16)
    A.columns(x[e], z[e], np.minimum(top[e], ly[e]) - 1, want[e] - 1, "dirt")
    g = e & ~under
    A.put(x[g], want[g], z[g], "grass_block")
    u = e & under
    A.put(x[u], want[u], z[u], "smooth_stone")
    ground = np.where(e, want, top)
    # sides of the deck's own embankment, above the bank
    side = ~clear & span & (a > W - 1) & under
    A.put(x[side], uy[side], z[side], "smooth_stone")

    # the lower road's corridor, cut clean through
    cap = ly + np.maximum(0, np.rint((a - W - 14) * 0.6)).astype(int)
    c = clear & (a < W + 30) & (ground > cap)
    A.columns(x[c], z[c], cap[c] + 1, np.where(under[c], np.minimum(ground[c], deck[c]), ground[c]), "air")      # the upper road's surface is the track's
    flat = c & (cap == ly)
    A.put(x[flat], ly[flat], z[flat], np.where(np.abs(lo[flat]) < 11, "gray_concrete", "coarse_dirt"))
    s = c & ~flat
    A.put(x[s], cap[s], z[s], "grass_block")

    # abutments and wing walls: two blocks of concrete along both sides, as high as the ground behind
    wall = (((lo <= -N) & (lo > -N - 2.2)) | ((lo >= F) & (lo < F + 2.2))) & (a < W + 22)
    behind = np.where(under, deck, np.minimum(np.maximum(ground, ly) + 1, deck + 1))
    wall &= behind > cap + 1
    run = np.rint(up).astype(int)
    n = np.maximum(behind[wall] - ly[wall] + 3, 1)
    k = np.repeat(np.nonzero(wall)[0], n)
    y = ly[k] - 2 + np.arange(n.sum()) - np.repeat(np.cumsum(n) - n, n)
    A.put(x[k], y, z[k], concrete(run[k], y, np.where(under[k], 999, behind[k])))
    # bearing shelf: a dark line where the girders sit
    b = wall & under
    A.put(x[b], deck[b] - 1, z[b], "polished_deepslate")

    # the deck: one course thick, steel girders flush in it, so that ten blocks stay clear below
    d = clear & under
    lat = np.rint(up).astype(int)
    A.put(x[d], deck[d], z[d], np.where(lat[d] % 5 == 0, "green_terracotta", "smooth_stone"))
    # deep edge girders over the verge only would hang in the way: they stand up beside the deck instead
    f = (span | clear) & (a > W - 1) & (a <= W + 0.6) & (lap > 4890) & (lap < 4962)
    A.put(x[f], deck[f], z[f], "green_terracotta")
    A.put(x[f], uy[f], z[f], "light_gray_concrete")
    A.put(x[f], uy[f] + 1, z[f], "smooth_stone")
    # the deck beside the road: a paved strip, and a fence standing on the fascia
    v = (d | (under & span & ~clear)) & (a > 14.6) & (a <= W) & (lap > 4895) & (lap < 4955)
    A.put(x[v], uy[v], z[v], "smooth_stone")
    A.put(x[f], uy[f] + 2, z[f], "light_gray_concrete")
    p = f & (a > W - 0.9)
    A.columns(x[p], z[p], uy[p] + 3, uy[p] + 6, "iron_bars")
    # keep the lower road free of anything between its verges
    q = (a <= W + 3) & clear & (lap > 4880) & (lap < 4970)
    A.columns(x[q], z[q], ly[q] + 1, deck[q] - 1, "air")
    m = d & (np.abs(lo) < 26)
    print("crossover: clear blocks under the deck, lowest over the lower road:", int((deck[m] - 1 - ly[m]).min()))


# ------------------------------------------------------------------ the Circuit Wheel
def wheel():
    cx, cz, g = -142, -168, 95
    cy, R, P = g + 53, 42, 45.5                          # the axle, the rim, and the circle the cabins' middles run on
    red, white = "red_concrete", "smooth_quartz"

    # the ground it stands on: a level paved yard
    x, z = (v.ravel() for v in np.meshgrid(np.arange(cx - 34, cx + 35), np.arange(cz - 33, cz + 33)))
    r = np.maximum(np.abs(x - cx) - 26, 0) ** 2 + np.maximum(np.abs(z - cz) - 22, 0) ** 2 <= 8 ** 2
    x, z = x[r], z[r]
    top = S.at("top", x, z).astype(int)
    A.columns(x, z, np.minimum(top, g) - 1, g - 1, "stone")
    A.columns(x, z, g + 1, np.maximum(top, g) + 1, "air")
    edge = np.maximum(np.abs(x - cx) - 26, 0) ** 2 + np.maximum(np.abs(z - cz) - 22, 0) ** 2 > 7 ** 2
    A.put(x, g, z, np.where(edge, "smooth_stone", np.where((x - cx) % 8 == 0, "polished_andesite", "stone_bricks")))

    # spokes: 36 in all, 18 on each face in turn, so that every cabin has its own
    for i in range(36):
        t = 2 * np.pi * i / 36
        c, s = np.cos(t), np.sin(t)
        zf = cz + (3 if i % 2 else -3)
        put(line((cx + 3 * c, cy + 3 * s, zf), (cx + R * c, cy + R * s, zf)), "iron_bars")
    for zf in (cz - 3, cz + 3):
        for rr in (17, 30):
            q = ring(cx, cy, rr); put(np.c_[q, np.full(len(q), zf)], "iron_bars")
        q = ring(cx, cy, R); put(np.c_[q, np.full(len(q), zf)], white)
        # the hub's flange
        gx, gy = (v.ravel() for v in np.mgrid[-5:6, -5:6]); k = gx ** 2 + gy ** 2 <= 22
        A.put(cx + gx[k], cy + gy[k], zf, white)
    # ties across the rim, arms and cabins
    for i in range(36):
        t = 2 * np.pi * i / 36
        c, s = np.cos(t), np.sin(t)
        n = np.array([cx + R * c, cy + R * s]); m = np.rint([cx + P * c, cy + P * s]).astype(int)
        put(line((*n, cz - 3), (*n, cz + 3)), "iron_bars")
        for zf in (cz - 3, cz + 3):
            put(line((*n, zf), (*m, zf)), white)
        cabin(*m, cz, red if i % 2 else "white_wool")
    for zf in (cz - 3, cz + 3):
        q = ring(cx, cy, R); put(np.c_[q, np.full(len(q), zf)], white)

    # the axle and the legs: on each side two outer legs, one far out and one straight down, tied by two level frames
    put(tube((cx, cy, cz - 9), (cx, cy, cz + 9), 1.6), "light_gray_concrete")
    for q in (-1, 1):
        head = np.array([cx, cy, cz + q * 7.])
        feet = [np.array([cx - 27, g, cz + q * 13.]), np.array([cx, g, cz + q * 28.]), np.array([cx + 27, g, cz + q * 13.])]
        for h in (5, 21):
            f = (cy - h - g) / (cy - g)
            p = [head + (v - head) * f for v in feet]
            for a, b in zip(p, p[1:] + p[:1]):
                put(tube(a, b, 0.75), red)
        for v in feet:
            put(tube(head, v, 1.0), red)
            j = np.rint(v).astype(int); A.box(j[0] - 2, g - 1, j[2] - 2, j[0] + 2, g + 1, j[2] + 2, "light_gray_concrete")
        put(tube(head, (cx, g, cz + q * 7), 1.1), red)
        A.box(cx - 2, g - 1, cz + q * 7 - 1, cx + 2, g + 1, cz + q * 7 + 1, "light_gray_concrete")
        for v in feet:
            c = tube(head, v, 1.0); put(c[c[:, 1] >= g + 2], red)
        board(cx, cy, cz + q * 10, q)
    platform(cx, cz, g)


def cabin(x, y, z, colour):
    """Five blocks each way: a coloured floor and roof, glass between, a door on the boarding side."""
    k = [(i, j) for i in range(-2, 3) for j in range(-2, 3) if abs(i) + abs(j) < 4]
    i, j = (np.array(v) for v in zip(*k))
    A.put(x + i, y - 2, z + j, "red_concrete")
    A.put(x + i, y + 2, z + j, colour)
    e = (np.abs(i) == 2) | (np.abs(j) == 2)
    for h in (-1, 0, 1):
        A.put(x + i[e], y + h, z + j[e], "white_stained_glass" if h < 1 else "glass")
        A.put(x + i[~e], y + h, z + j[~e], "air")
    for a in (-1, 1):
        for b in (-2, 2):                                # four slim posts
            A.put(x + 2 * a, [y - 1, y, y + 1], z + b // 2, "white_wool")
    A.put([x - 1, x + 1], y - 1, z, ["spruce_stairs[facing=west,half=bottom]", "spruce_stairs[facing=east,half=bottom]"])
    # the arms on the wheel's two faces reach the cabin at its middle
    A.put(x, y, [z - 2, z + 2], "white_wool")


def board(cx, cy, z, q):
    """The red Coca-Cola board on the end of the axle, 17 blocks square."""
    A.box(cx - 8, cy - 8, z, cx + 8, cy + 8, z, "red_concrete")
    A.box(cx - 1, cy - 1, min(z, z - q * 3), cx + 1, cy + 1, max(z, z - q * 3), "light_gray_concrete")
    for a, b in ((cx - 8, cx + 8),):
        A.box(a, cy + 8, z, b, cy + 8, z, "white_wool"); A.box(a, cy - 8, z, b, cy - 8, z, "white_wool")
        A.box(a, cy - 8, z, a, cy + 8, z, "white_wool"); A.box(b, cy - 8, z, b, cy + 8, z, "white_wool")
    for row, (s, y) in enumerate((("COCA", cy + 6), ("COLA", cy - 1))):
        w = glyphs(s)
        r, c = np.nonzero(w)
        c = c - w.shape[1] // 2
        A.put(cx + q * c, y - r, z, "white_wool")


FONT = {"C": ("111", "100", "100", "100", "111"), "O": ("111", "101", "101", "101", "111"), "A": ("111", "101", "111", "101", "101"),
        "L": ("100", "100", "100", "100", "111")}


def glyphs(s):
    """Three by five letters; read by someone whose right hand is +column."""
    rows = ["0".join(FONT[c][i] for c in s) for i in range(5)]
    return np.array([[v == "1" for v in r] for r in rows])


def platform(cx, cz, g):
    d = g + 5                                            # level with the cabins' floors
    x0, x1, z0, z1 = cx - 17, cx + 17, cz - 14, cz - 4
    A.box(x0, g + 1, z0, x1, d - 1, z1, "smooth_stone")
    A.box(x0 + 1, g + 1, z0 + 1, x1 - 1, d - 2, z1 - 1, "stone")
    A.box(x0, d, z0, x1, d, z1, "stone_bricks")
    A.box(x0, d, z1, x1, d, z1, "yellow_terracotta")     # the line to stand behind
    A.box(cx - 9, d - 1, cz - 3, cx + 9, d - 1, cz + 3, "polished_andesite")      # the pit under the cabins
    for i in range(cx - 9, cx + 10, 6):
        A.box(i, g + 1, cz - 3, i, d - 2, cz + 3, "polished_andesite")
    # railings, open where one steps in
    A.box(x0, d + 1, z0, x1, d + 2, z0, "iron_bars")
    A.box(x0, d + 1, z1, cx - 5, d + 2, z1, "iron_bars"); A.box(cx + 5, d + 1, z1, x1, d + 2, z1, "iron_bars")
    # stairs up at one end and down at the other, 7 wide
    for q, xe in ((-1, x0), (1, x1)):
        for i in range(1, 6):
            y = d - i + 1
            x = xe + q * i
            A.box(x, g + 1, z0 + 2, x, y, z0 + 8, "smooth_stone")
            A.box(x, y, z0 + 2, x, y, z0 + 8, f"stone_brick_stairs[facing={'east' if q < 0 else 'west'},half=bottom]")
            A.box(x, y + 1, z0 + 2, x, y + 2, z0 + 2, "iron_bars"); A.box(x, y + 1, z0 + 8, x, y + 2, z0 + 8, "iron_bars")
        A.box(xe, d + 1, z0 + 9, xe, d + 2, z1, "iron_bars"); A.box(xe, d + 1, z0, xe, d + 2, z0 + 2, "iron_bars")
    # a roof over the waiting people, on posts
    for px in (x0 + 2, cx - 6, cx + 6, x1 - 2):
        for pz in (z0 + 1, z1 - 2):
            A.box(px, d + 1, pz, px, d + 7, pz, "white_wool")
    A.box(x0 + 1, d + 8, z0, x1 - 1, d + 8, z1 - 1, "brown_terracotta")
    A.box(x0 + 1, d + 8, z1 - 1, x1 - 1, d + 8, z1 - 1, "red_concrete")
    A.box(x0 + 1, d + 8, z0, x1 - 1, d + 8, z0, "red_concrete")
    for px in range(x0 + 5, x1, 8):
        A.put(px, d + 7, cz - 9, "sea_lantern")
    # the ticket office, beside the stair foot
    ox, oz = cx + 24, cz - 27
    A.box(ox, g + 1, oz, ox + 11, g + 7, oz + 9, "white_terracotta")
    A.box(ox + 1, g + 1, oz + 1, ox + 10, g + 6, oz + 8, "air")
    A.box(ox - 1, g + 8, oz - 1, ox + 12, g + 8, oz + 10, "brown_terracotta")
    A.box(ox - 1, g + 7, oz + 10, ox + 12, g + 7, oz + 10, "red_concrete"); A.box(ox - 1, g + 7, oz - 1, ox + 12, g + 7, oz - 1, "red_concrete")
    for w in (ox + 2, ox + 7):
        A.box(w, g + 3, oz + 9, w + 2, g + 5, oz + 9, "glass"); A.box(w, g + 2, oz + 9, w + 2, g + 2, oz + 9, "smooth_quartz")
    A.box(ox, g + 1, oz + 4, ox, g + 4, oz + 5, "air")
    A.put([ox + 3, ox + 8], g + 7, oz + 4, "sea_lantern")


# ------------------------------------------------------------------ the Leader Tower
def tower():
    x, z = 739, 18                                       # 9 m right of the centre line: as near the true 10.5 m as the pit exit lane leaves room
    g, k = int(S.at("top", x, z)), "black_concrete"
    A.box(x - 3, g, z - 1, x + 3, g + 1, z + 1, "light_gray_concrete")
    for a in (x - 2, x + 2):                             # the lattice: four legs, cross pieces, crossed bracing
        for b in (z - 1, z + 1): A.box(a, g + 2, b, a, g + 13, b, k)
    for h in range(0, 12):
        y = g + 2 + h
        i = [0, 1, 2, 3, 4, 3, 2, 1][h % 8] - 2
        for b in (z - 1, z + 1): A.put([i + x, x - i], y, b, "polished_blackstone"); A.put([i + x, x - i], y + 1, b, "polished_blackstone")
        if h % 4 == 0: A.box(x - 2, y, z - 1, x + 2, y, z - 1, k); A.box(x - 2, y, z + 1, x + 2, y, z + 1, k); A.box(x - 2, y, z, x - 2, y, z, k); A.box(x + 2, y, z, x + 2, y, z, k)
    b0, b1, top = g + 14, g + 44, g + 55                 # the dark body is over half the height, as in photographs 14 and 28
    A.box(x - 2, b0, z - 4, x + 2, b1, z + 4, k)
    A.box(x - 3, b1 + 1, z - 5, x + 3, top, z + 5, k)
    for q in (-1, 1):                                    # slots down the narrow sides
        for y in range(b0 + 2, b1 - 1, 4): A.box(x, y, z + 4 * q, x, y + 2, z + 4 * q, "gray_concrete")
        for y in range(b1 + 3, top - 1, 4): A.box(x, y, z + 5 * q, x, y + 2, z + 5 * q, "gray_concrete")
    for q in (-1, 1):                                    # the sponsor's panel: DENSO in red, over two lines, as the head is eleven blocks wide
        A.box(x + 3 * q, b1 + 1, z - 5, x + 3 * q, top, z + 5, "white_wool")
        for n, word in enumerate(("DEN", "SO")):
            rows = ["0".join(LETTER[c].split()[i] for c in word) for i in range(5)]
            for i, row in enumerate(rows):
                for j, v in enumerate(row):
                    if v == "1": A.put(x + 3 * q, top - 6 * n - i, z + q * (5 - 2 * n - j), "red_concrete")
    # to turn 1: SUZUKA, read downwards
    for n, ch in enumerate("SUZUKA"):
        for i, row in enumerate(TALL[ch].split()):
            for j, v in enumerate(row):
                if v == "1": A.put(x + 2, b1 - 4 - 4 * n - j, z - 3 + i, "white_wool")
    # to the grid: the places in white, narrow, and the 2026 car numbers in yellow against the right edge, as in photograph 28
    for i, s in enumerate(("1", "63", "3", "16", "81")):
        n = ["0".join(NARROW1 if c == "1" and len(s) > 1 else DIG[c][3 * r:3 * r + 3] for c in s) for r in range(5)]
        for r in range(5):
            for c, v in enumerate(PLACE[i].split()[r]):
                if v == "1": A.put(x - 2, b1 - 1 - 6 * i - r, z - 4 + c, "white_wool")
            for c, v in enumerate(n[r]):
                if v == "1": A.put(x - 2, b1 - 1 - 6 * i - r, z + 4 - len(n[r]) + 1 + c, "yellow_wool")


LETTER = {"D": "110 101 101 101 110", "E": "111 100 110 100 111", "N": "110 101 101 101 101", "S": "111 100 111 001 111", "O": "111 101 101 101 111"}
PLACE = ("01 11 01 01 01", "11 01 11 10 11", "11 01 11 01 11", "10 10 11 01 01", "11 10 11 01 11")
NARROW1 = "1"
TALL = {"S": "111 100 100 111 001 001 111", "U": "101 101 101 101 101 101 111", "Z": "111 001 001 010 100 100 111", "K": "101 101 110 100 110 101 101", "A": "111 101 101 111 101 101 101"}
DIG = {"0": "111101101101111", "1": "010110010010111", "2": "111001111100111", "3": "111001111001111", "4": "101101111001001", "5": "111100111001111", "6": "111100111101111", "7": "111001001001001", "8": "111101111101111", "9": "111101111001111",
       "F": "111100111100100", "L": "100100100100111", "A": "111101111101101", "P": "111101111100100", "S": "111100111001111"}


def digits(s):
    return ["0".join(DIG[c][3 * r:3 * r + 3] for c in s) for r in range(5)]


# ------------------------------------------------------------------ the big screens
def picture(kind, w, h):
    """What a screen shows, as rows of blocks from the top left."""
    im = np.full((h, w), "blue_concrete" if kind == "map" else "white_wool" if kind == "f1" else "black_concrete", dtype=object)
    if kind == "map":                                    # the lap itself
        x, z = L["x"], L["z"]
        s = min((w - 3) / np.ptp(x), (h - 3) / np.ptp(z))
        i, j = np.rint((z - z.min()) * s).astype(int), np.rint((x - x.min()) * s).astype(int)
        im[i + (h - i.max()) // 2, j + (w - j.max()) // 2] = "white_wool"
        im[i[0] + (h - i.max()) // 2, j[0] + (w - j.max()) // 2] = "red_wool"
    else:
        rows = [("F1", "red_wool")] if kind == "f1" else [("53", "yellow_wool"), ("LAPS", "white_wool")][: 1 if h < 10 else 2]
        r0 = (h - 5 * len(rows) - (len(rows) - 1)) // 2
        for n, (s, c) in enumerate(rows):
            d = digits(s); c0 = (w - len(d[0])) // 2
            for r, row in enumerate(d):
                for k, v in enumerate(row):
                    if v == "1" and 0 <= r0 + 6 * n + r < h: im[r0 + 6 * n + r, c0 + k] = c
    return im


def cabinet(c, y, z, kind, back=None):
    """A screen on the pit roof, facing the grandstand: 9.5 m wide, 7.9 m high and 3.6 m deep, measured from photograph 14."""
    A.box(c - 9, y, z, c + 9, y + 15, z + 6, "gray_concrete")
    for q in (-9, 9):                                    # hatches in the two ends
        for h in (2, 10): A.box(c + q, y + h, z + 2, c + q, y + h + 3, z + 3, "black_concrete")
    for zz, k, f in ((z, kind, -1), (z + 6, back, 1)):
        if not k: continue
        A.box(c - 9, y, zz, c + 9, y + 15, zz, "black_concrete")
        A.box(c - 8, y + 12, zz, c + 8, y + 14, zz, "light_gray_concrete")           # the plain panel over the picture
        im = picture(k, 17, 11)
        for i in range(11):
            for j in range(17): A.put(c + f * (j - 8), y + 11 - i, zz, str(im[i, j]))


def screen(cx, y, cz, face, w, h, kind, depth=2, back=None):
    """A dark box w wide and h high, its bottom at y, showing towards face: 'n' (-z), 's', 'w' (-x) or 'e'."""
    dx, dz = dict(n=(0, -1), s=(0, 1), w=(-1, 0), e=(1, 0))[face]
    rx, rz = {"n": (-1, 0), "s": (1, 0), "w": (0, 1), "e": (0, -1)}[face]
    W2, D = w // 2 + 1, depth
    for d in range(-D, 1):
        for q in range(-W2, W2 + 1): A.box(cx + rx * q + dx * d, y - 1, cz + rz * q + dz * d, cx + rx * q + dx * d, y + h, cz + rz * q + dz * d, "black_concrete")
    for f, k in ((1, kind), (-1, back)):
        if not k: continue
        im = picture(k, 2 * W2 - 1, h); d = 0 if f == 1 else -D
        for r in range(h):
            for c in range(2 * W2 - 1):
                q = (c - W2 + 1) * f
                A.put(cx + rx * q + dx * d, y + h - 1 - r, cz + rz * q + dz * d, str(im[r, c]))


def layer_top(name, x0, x1, z0, z1, default):
    import os
    from rage import DATA
    p = os.path.join(DATA, "layers", name + ".npz")
    if not os.path.exists(p): return default
    f = np.load(p); k = (f["x"] >= x0) & (f["x"] <= x1) & (f["z"] >= z0) & (f["z"] <= z1) & (f["palette"][f["b"]] != "air") & (f["palette"][f["b"]] != "iron_bars")
    return int(f["y"][k].max()) if k.any() else default


def screens():
    # three on the pit building's roof, on the steel tables the `pits` layer leaves for them; facing the grandstand
    for c, kind, back, d in ((170, "f1", None, 107), (350, "map", "map", 101), (526, "laps", None, 97)):
        y = layer_top("pits", c - 3, c + 3, 56, 62, d) + 1
        for a in (c - 7, c, c + 7): A.box(a, y, 55, a, y, 61, "polished_blackstone")
        cabinet(c, y + 1, 55, kind, back)
    # the small one at the back of the roof, facing the paddock
    x0, z0 = 362, 100
    for a in (x0 - 6, x0 + 6):
        r = layer_top("pits", a, a, z0, z0, 91); A.box(a, r + 1, z0, a, r + 5, z0, "polished_blackstone")
        screen_y = r + 5
    screen(x0, screen_y, z0, "s", 14, 8, "laps1", depth=1)
    # four beside the track, each a dark box on two square legs
    for name, lap, lat, kind in (("H", 2800, -50, "map"), ("P", 5220, 52, "f1"), ("esses", 1470, -30, "map"), ("T1", 710, -22, "f1")):
        x, z = (float(v) for v in S.on_lap(lap, lat)); tx, tz = (float(v) for v in S.on_lap(lap, 0))
        step = np.array([x - tx, z - tz]) / np.hypot(x - tx, z - tz)
        for _ in range(120):                             # outwards to the first free ground
            c = [(int(x) + i, int(z) + j) for i in range(-10, 11, 2) for j in range(-10, 11, 2)]
            if all(int(S.at("own", *q)) == 0 and int(S.at("cls", *q)) != CLS["path"] for q in c): break
            x, z = x + step[0], z + step[1]
        x, z = int(round(x)), int(round(z))
        dx, dz = tx - x, tz - z
        face = ("e" if dx > 0 else "w") if abs(dx) > abs(dz) else ("s" if dz > 0 else "n")
        rx, rz = (1, 0) if face in "ns" else (0, 1)
        nx, nz = (0, 1) if face in "ns" else (1, 0)
        g = [int(S.at("top", x + rx * q, z + rz * q)) for q in (-6, 6)]
        base = max(g) + 9
        for q, gg in zip((-6, 6), g):
            px, pz = x + rx * q, z + rz * q
            A.box(px - 1, gg - 1, pz - 1, px + 1, gg + 1, pz + 1, "light_gray_concrete")
            A.box(px, gg + 2, pz, px + nx, base + 6, pz + nz, "gray_concrete")
        f = {"n": (0, -1), "s": (0, 1), "w": (-1, 0), "e": (1, 0)}[face]
        screen(x + f[0], base, z + f[1], face, 16, 9, kind)
        print(f"screen {name}: x {x} z {z}, ground {g}, faces {face}")


# ------------------------------------------------------------------ footbridges
def bridge(name, a, b, half, y, d0, d1, kind, shift=0.):
    """A level deck at y from d0 to d1 along a-b, with ramps of half steps down to the ground at both ends."""
    a, b = np.array(a, float), np.array(b, float); n = np.hypot(*(b - a)); v = (b - a) / n
    r = 60
    x, z = (q.ravel() for q in np.meshgrid(np.arange(int(min(a[0], b[0])) - r, int(max(a[0], b[0])) + r), np.arange(int(min(a[1], b[1])) - r, int(max(a[1], b[1])) + r)))
    d = (x + .5 - a[0]) * v[0] + (z + .5 - a[1]) * v[1]; o = (x + .5 - a[0]) * v[1] - (z + .5 - a[1]) * v[0] - shift
    top = S.at("top", x, z).astype(int); road = kind == "road"
    ends = []
    k = (np.abs(o) <= half)
    for sgn, e in ((-1, d0), (1, d1)):                   # how far each flight has to run
        for s in range(0, 60):
            m = k & (np.abs((d - e) * sgn - s) < .8)
            if m.any() and y - s / 2 <= np.median(top[m]) + .25: break
        ends.append(s)
    out = np.maximum(np.maximum(d0 - d, d - d1), 0)
    run = np.where(d < d0, ends[0], ends[1])
    f2 = 2 * y - np.floor(out).astype(int)
    k &= (d > d0 - ends[0]) & (d < d1 + ends[1])
    yy, half_ = f2 // 2, f2 % 2 == 1
    floor, slab = ("cyan_terracotta", "cobbled_deepslate_slab") if road else ("smooth_stone", "smooth_stone_slab")
    flight = k & (out > 0); deck = k & (out <= 0); edge = np.abs(o) > half - 1
    A.columns(x[k], z[k], yy[k] + 1, yy[k] + 22, "air")
    A.columns(x[flight], z[flight], np.minimum(top[flight], yy[flight]) - 1, yy[flight], "light_gray_concrete")
    A.put(x[k], yy[k], z[k], floor)
    h = k & half_; A.put(x[h], yy[h] + 1, z[h], slab + "[type=bottom]")
    g = "dark_prismarine" if road else "green_terracotta"
    A.put(x[deck], y - 1, z[deck], np.where(edge[deck] | (np.rint(d[deck]) % 6 == 0), g, "smooth_stone"))
    e = k & edge
    if road:
        q = deck & edge; A.put(x[q], y - 2, z[q], g)
        A.put(x[e], yy[e], z[e], "light_gray_concrete"); A.put(x[e], yy[e] + 1, z[e], "light_gray_concrete"); A.columns(x[e], z[e], yy[e] + 2, yy[e] + 4, "iron_bars")
    else:
        A.columns(x[e], z[e], yy[e] + 1 + half_[e], yy[e] + 2 + half_[e], "iron_bars")
    for s in ((d0, d0 + 2.2), (d1 - 2.2, d1)):           # abutments
        q = deck & (d >= s[0]) & (d <= s[1]); A.columns(x[q], z[q], top[q] - 1, y - 2, "light_gray_concrete")
    mid = deck & (d > d0 + 2.2) & (d < d1 - 2.2)
    print(f"bridge {name}: deck y {y}, {d1 - d0:.0f} long, {2 * half - 2:.0f} wide between rails, flights {ends}, least clear below {int((y - (2 if road else 1) - 1 - top[mid]).min())} on the plan's ground")


def footbridges():
    bridge("Q2 north", (-624, 275), (-600, 285), 2.6, 122, 0, 24, "foot", .6)
    bridge("Q2 middle", (-586, 196), (-566, 206), 2.6, 123, 0, 22, "foot", .9)
    bridge("Q2 south", (-544, 122), (-524, 132), 2.6, 125, 0, 22, "foot")
    bridge("chicane service", (-662, 453), (-643, 422), 5, 111, 1, 49, "road")


def sweep(layer, x0, y0, z0, x1, y1, z1, kinds):
    """Take away what my bridges leave hanging of another layer: only the kinds named, only in the box."""
    p = os.path.join(DATA, "layers", layer + ".npz")
    if not os.path.exists(p): return
    f = np.load(p); x, y, z, n = f["x"], f["y"], f["z"], f["palette"][f["b"]]
    k = (x >= x0) & (x <= x1) & (y >= y0) & (y <= y1) & (z >= z0) & (z <= z1) & np.array([v.split("[")[0] in kinds for v in f["palette"]])[f["b"]]
    A.put(x[k], y[k], z[k], "air"); print(f"swept {k.sum()} blocks of {layer} at {x0, z0}")


def main():
    import tunnels
    tunnels.routes()
    tunnels.build(quiet=True)
    # the ways once more, over what the road and building layers have laid across them; not on the race track's own ground
    x, y, z, b, names = tunnels.T.cells()
    keep = tunnels.columns(); k = keep[z - S.z0, x - S.x0] & (S.at("own", x, z) != 1)
    A.put(x[k], y[k], z[k], np.array(names)[b[k]])
    crossover()
    wheel()
    tower()
    screens()
    footbridges()
    lamp = ("andesite_wall", "polished_andesite", "smooth_stone_slab", "smooth_stone", "sea_lantern", "polished_blackstone_wall")
    sweep("roads", -803, 99, 1299, -791, 125, 1311, lamp)            # a lamp post on the upper race road
    sweep("roads", -556, 128, 117, -547, 140, 127, lamp)
    sweep("stands", -604, 134, 239, -598, 137, 245, ("dark_prismarine",))
    A.save()


if __name__ == "__main__":
    main()
