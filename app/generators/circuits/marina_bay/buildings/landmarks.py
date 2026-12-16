"""Marina Bay's set pieces (keralis): Marina Bay Sands and its SkyPark, the
ArtScience Museum's lotus, the Esplanade's domes, the Singapore Flyer, the
Gardens' two glass domes, the pit building, the paddock and the grandstands,
and the extra pieces on the Civic District (the Supreme Court's dome, City
Hall's colonnade, Victoria's clock tower). Each is a plan.Building of its own
kind built into a gen.Out, so tile.py cuts and puts it like any other.

Shapes from the map and the aerial photos; what is guessed is logged in
app/builds/f1_issues.md. Lighting follows mead's LIGHTING.md.
"""
import math
import random

from . import gen
from . import plan as P

N4 = gen.N4
DIRS = gen.DIRS
KINDS = ("skypark", "artscience", "esplanade", "flyer", "pits", "stand", "unit", "gardendome", "mbs",
         "supertree", "skyway", "viaduct", "ouelink")


def _synthetic(fid, name, cells, kind, lo=0.0, hi=10.0):
    f = {"kind": "way", "id": fid, "tags": {"name": name}}
    return P.Building(f, cells, kind, lo, hi, "landmark")


def _foot():
    s = set()
    for b in P.load():
        s |= b.cells
    return s


# -- Marina Bay Sands ---------------------------------------------------------------------

def mbs_extra(b, o):
    """The towers: a dark glass body; on the bay (west) faces a lit slot every 4th column
    full height (light blue glass over sea lantern); other windows 1 in 4 lit in clusters."""
    cells = set(o.hy)
    bnd = gen.boundary(cells)
    rng = random.Random(b.id)
    for (x, y, z), blk in list(o.blocks.items()):
        if (x, z) not in bnd:
            continue
        nx, nz = bnd[x, z]
        base, top = o.hy[x, z]
        if y <= base + 6 or y >= top - 1:
            continue
        if nx < 0 and abs(nx) >= abs(nz):  # the bay face
            if z % 4 == 0:
                o.blocks[x, y, z] = "light_blue_stained_glass"
                if (x + 1, z) in cells:
                    o.blocks[x + 1, y, z] = "sea_lantern"
                continue
        if blk.endswith("stained_glass"):
            o.blocks[x, y, z] = "gray_stained_glass"
            ix, iz = x - (1 if nx > 0 else -1 if nx < 0 else 0), z - (1 if nz > 0 else -1 if nz < 0 else 0)
            if (ix, iz) in cells and (ix, iz) not in bnd:
                cl = ((y // 4) * 7 + (x + z) // 3 + b.id) % 4 == 0
                o.blocks[ix, y, iz] = "pearlescent_froglight" if cl else gen.DARK_BACK


def _tower_cells():
    s = set()
    for b in P.load():
        if b.kind == "mbs":
            s |= b.cells
    return s


def build_skypark(b, g):
    """The SkyPark across the three tower tops: a white hull, a deck of trees and the
    pool, the whole rim one line of sea lantern, the cantilever's soffit lit cyan."""
    o = gen.Out()
    o.style = "skypark"
    cells = set(b.cells)
    towers = _tower_cells()
    base = g + round(P.blocks(193))  # the towers' roof
    hull = 6
    deck = base + hull + 1
    o.H = deck + 6 - g
    bnd = gen.boundary(cells)
    dep = gen.depth(cells)
    zs = [c[1] for c in cells]
    zmid = (min(zs) + max(zs)) / 2
    for (x, z) in cells:
        o.hy[x, z] = (base, deck)
        over = (x, z) in towers
        if (x, z) in bnd:
            for y in range(base + 1, deck):
                o.set(x, y, z, "white_concrete")
            o.set(x, deck - 1, z, "sea_lantern")  # the rim: one continuous line
            o.set(x, deck, z, "smooth_quartz")
            o.set(x, deck + 1, z, "glass_pane")  # the glass balustrade
        else:
            o.set(x, base + 1, z, "smooth_quartz" if over else "white_concrete")
            o.set(x, deck, z, "smooth_stone" if dep[x, z] > 3 else "smooth_quartz")
        if not over and (x, z) not in bnd and (x * 3 + z) % 4 == 0 and x % 2 == 0:
            # under the cantilever: the soffit's cyan accent, lit from inside
            o.set(x, base + 1, z, "cyan_stained_glass")
            o.set(x, base + 2, z, "sea_lantern")
    # the infinity pool along the west edge over the southern half (the 2026-12-12 photos show it there)
    pool = {(x, z) for (x, z) in cells if z > zmid - 15 and 2 <= dep[x, z] <= 9 and
            all((x - k, z) in cells for k in range(1, 3)) and
            min(dep.get((x - k, z), 0) for k in range(1, 3)) >= 1 and
            not any((x - k, z) in cells and dep.get((x - k, z), 0) > dep[x, z] for k in (1,)) and
            x < min(c[0] for c in cells if c[1] == z) + 12}
    pool = {c for c in pool if all((c[0] + dx, c[1] + dz) in cells for dx, dz in N4)}
    for (x, z) in pool:
        o.set(x, deck, z, "water")
        o.set(x, deck - 1, z, "light_blue_concrete")
    for (x, z) in pool:  # contain it: every non-pool neighbour is solid deck or rim
        for dx, dz in N4:
            n = (x + dx, z + dz)
            if n not in pool:
                o.set(n[0], deck, n[1], "light_blue_stained_glass" if n in bnd else "smooth_quartz")
    # gardens: offset groups of palms and bushes down the middle, pavilions with dark roofs
    rng = random.Random(116800998)
    inner = sorted(c for c in cells if dep[c] >= 5 and c not in pool)
    rng.shuffle(inner)
    used = set()
    for (x, z) in inner[: len(inner) // 10]:
        if any((x + dx, z + dz) in used for dx in range(-4, 5) for dz in range(-4, 5)):
            continue
        used.add((x, z))
        r = rng.random()
        if r < 0.55:  # a palm: a thin trunk, a crown of leaves
            h = rng.choice((3, 4, 5))
            for y in range(deck + 1, deck + 1 + h):
                o.set(x, y, z, "jungle_log[axis=y]")
            for dx in (-1, 0, 1):
                for dz in (-1, 0, 1):
                    if abs(dx) + abs(dz) < 2:
                        o.set(x + dx, deck + 1 + h, z + dz, "jungle_leaves[persistent=true]")
            for dx, dz in N4:
                o.set(x + 2 * dx, deck + h, z + 2 * dz, "jungle_leaves[persistent=true]")
        elif r < 0.85:
            for dx in (0, 1):
                for dz in (0, 1):
                    o.set(x + dx, deck + 1, z + dz, "azalea_leaves[persistent=true]")
            o.set(x, deck + 2, z, "flowering_azalea_leaves[persistent=true]")
        else:  # a pavilion: slender posts, a flat roof
            for dx in range(-2, 3):
                for dz in range(-2, 3):
                    if (x + dx, z + dz) in cells and (x + dx, z + dz) not in pool:
                        o.set(x + dx, deck + 4, z + dz, "smooth_quartz_slab[type=bottom]")
                        if abs(dx) == 2 and abs(dz) == 2:
                            for y in range(deck + 1, deck + 4):
                                o.set(x + dx, y, z + dz, "white_concrete_wall" if False else "quartz_pillar")
            o.set(x, deck + 3, z, "pearlescent_froglight")
    return o


def build_mbs(b, g):
    o = gen.build(b, g)
    if o is not None:
        mbs_extra(b, o)
    return o


# -- ArtScience Museum ----------------------------------------------------------------------

def build_artscience(b, g):
    """The lotus: a round stem out of the water carrying a bowl, ten petals rising from it
    to tips of different heights, each tip one sea lantern under cyan glass."""
    o = gen.Out()
    o.style = "lotus"
    cells = set(b.cells)
    cx = sum(c[0] for c in cells) / len(cells)
    cz = sum(c[1] for c in cells) / len(cells)
    stem_r = P.blocks(9)
    bowl_y = g + round(P.blocks(14))
    tips = [60, 52, 45, 38, 33, 30, 34, 41, 48, 56]  # metres; the tallest finger toward the bay (west)
    o.H = round(P.blocks(max(tips)))
    for (x, z) in cells:
        o.hy[x, z] = (g, g + 2)
    # stem and bowl
    for x in range(int(cx - 22), int(cx + 23)):
        for z in range(int(cz - 22), int(cz + 23)):
            r = math.hypot(x + 0.5 - cx, z + 0.5 - cz)
            if r <= stem_r:
                for y in range(g + 1, bowl_y):
                    edge = r > stem_r - 1.2
                    o.set(x, y, z, "white_concrete" if edge else "smooth_quartz")
                o.cols[x, z] = (g, gen.PLINTH)
            if r <= P.blocks(20):
                yb = bowl_y + round((r / P.blocks(20)) ** 2 * P.blocks(6))
                o.set(x, yb, z, "white_concrete")
                if r <= P.blocks(19):
                    o.set(x, yb + 1, z, "smooth_quartz" if r > P.blocks(4) else "glass")
    # petals
    n = len(tips)
    for i, tip in enumerate(tips):
        th = math.pi + 2 * math.pi * i / n  # i = 0 points west
        ux, uz = math.cos(th), math.sin(th)
        # length: to the footprint's edge in that direction
        R = 0.0
        while (math.floor(cx + ux * (R + 1)), math.floor(cz + uz * (R + 1))) in cells and R < 60:
            R += 1
        R = max(R, P.blocks(18))
        px, pz = -uz, ux
        ytip = g + round(P.blocks(tip))
        y0 = bowl_y + 2
        w0 = P.blocks(7.5)
        steps = int(R * 3)
        for s in range(steps + 1):
            r = P.blocks(6) + (R - P.blocks(6)) * s / steps
            f = (r - P.blocks(6)) / max(1.0, R - P.blocks(6))
            yc = y0 + (ytip - y0) * f ** 1.6
            w = w0 * math.sin(math.pi * min(0.999, 0.15 + 0.85 * f)) * (1 - 0.6 * f) + 0.6
            k = -w
            while k <= w:
                x = cx + ux * r + px * k
                z = cz + uz * r + pz * k
                y = round(yc + 0.08 * k * k)  # cupped
                o.set(math.floor(x), y, math.floor(z), "white_concrete")
                o.set(math.floor(x), y - 1, math.floor(z), "smooth_quartz")
                k += 0.5
        tx, tz = math.floor(cx + ux * R), math.floor(cz + uz * R)
        o.set(tx, ytip, tz, "sea_lantern")
        o.set(tx, ytip + 1, tz, "cyan_stained_glass")
    return o


# -- the Esplanade ------------------------------------------------------------------------

def _dome(b, g, height, shell, spike, glow, rib=None, ground_glass=True):
    o = gen.Out()
    cells = {c for c in b.cells if c not in P.keepout()}
    dep = gen.depth(set(b.cells))
    D = max(dep.values())
    top = {}
    for c in cells:
        f = min(1.0, (dep[c] - 0.5) / D)
        top[c] = g + max(2, round(P.blocks(height) * math.sqrt(max(0.0, 1 - (1 - f) ** 2))))
    o.H = round(P.blocks(height))
    for (x, z), yt in top.items():
        o.hy[x, z] = (g, yt)
        o.cols[x, z] = (g, gen.PLINTH)
        low = min(top.get((x + dx, z + dz), g) for dx, dz in N4)
        for y in range(min(low, yt - 1), yt + 1):
            blk = shell
            if rib and ((x % 6 == 0) or (z % 6 == 0)):
                blk = rib
            o.set(x, y, z, blk)
        if spike and (x + 2 * z) % 3 == 0 and yt > g + 3:
            o.set(x, yt + 1, z, spike)
            if glow:
                o.set(x, yt - 1, z, glow[(x + z) % len(glow)])
        if ground_glass and dep.get((x, z), 1) == 1:
            for y in range(g + 1, min(yt, g + 5)):
                o.set(x, y, z, "glass" if (x + z) % 4 else gen.PLINTH)
    return o


def build_esplanade(b, g):
    """The two spiky domes: a dark shell of grey terracotta, aluminium shades (iron bars)
    standing off it, gold glowing through from ochre froglight and shroomlight beneath."""
    o = _dome(b, g, 35, "gray_terracotta", "iron_bars", ("ochre_froglight", "shroomlight"))
    o.style = "esplanade"
    return o


def build_gardendome(b, g):
    """Flower Dome (38 m) and Cloud Forest (58 m): glass shells on white ribs; the Cloud
    Forest's planted mountain inside."""
    h = 58 if "Cloud" in b.name else 38
    o = _dome(b, g, h, "glass", None, None, rib="white_concrete", ground_glass=False)
    o.style = "gardendome"
    if h == 58:
        cx = sum(c[0] for c in b.cells) / len(b.cells)
        cz = sum(c[1] for c in b.cells) / len(b.cells)
        for x in range(int(cx - 16), int(cx + 17)):
            for z in range(int(cz - 16), int(cz + 17)):
                r = math.hypot(x - cx, z - cz)
                if r <= 15:
                    ht = round(P.blocks(42) * (1 - r / 15) ** 0.8)
                    for y in range(g + 1, g + ht + 1):
                        o.set(x, y, z, "mossy_cobblestone" if (x + y + z) % 3 else "moss_block")
                    if 13 <= r <= 15 or (x + z) % 5 == 0:
                        o.set(x, g + ht + 1, z, "jungle_leaves[persistent=true]")
    return o


# -- the Singapore Flyer ----------------------------------------------------------------------

def flyer_frame():
    """The wheel's plane from the map's rim parts: the line through the end parts."""
    ends = [P.BY_ID[("way", 492119925)], P.BY_ID[("way", 492119974)]]
    pts = []
    for f in ends:
        xs = [P._xz(*p) for p in f["points"]]
        pts.append((sum(a for a, _ in xs) / len(xs), sum(b for _, b in xs) / len(xs)))
    (x1, z1), (x2, z2) = pts
    L = math.hypot(x2 - x1, z2 - z1)
    return ((x1 + x2) / 2, (z1 + z2) / 2), ((x2 - x1) / L, (z2 - z1) / L)


def build_flyer(b, g):
    """150 m wheel, 165 m to the top: the ring one unbroken line of sea lantern front and
    back, a cyan band near the top, dark iron spokes, 28 capsules with lit floors, the
    A-frame legs on one side, lit from their feet."""
    o = gen.Out()
    o.style = "flyer"
    (cx, cz), (ux, uz) = flyer_frame()
    nx, nz = -uz, ux  # across the wheel
    R = P.blocks(75)
    hub_y = g + round(P.blocks(90))
    o.H = round(P.blocks(165))

    def put(a, y, w, blk):  # a along the wheel, w across it
        x = math.floor(cx + ux * a + nx * w)
        z = math.floor(cz + uz * a + nz * w)
        o.set(x, round(y), z, blk)
        o.hy.setdefault((x, z), (g, round(y)))

    steps = int(2 * math.pi * R * 3)
    for s in range(steps):
        th = 2 * math.pi * s / steps
        top_band = abs(((th - math.pi / 2 + math.pi) % (2 * math.pi)) - math.pi) < math.pi / 6
        for dr in (-1.5, -0.5, 0.5):
            a = (R + dr) * math.cos(th)
            y = hub_y + (R + dr) * math.sin(th)
            for w in (-1.5, -0.5, 0.5, 1.5):
                face = abs(w) == 1.5
                if face and dr == 0.5:
                    put(a, y, w, "cyan_stained_glass" if top_band and False else "sea_lantern")
                elif face:
                    put(a, y, w, "white_concrete")
                else:
                    put(a, y, w, "light_gray_concrete" if dr != 0.5 else
                        ("cyan_stained_glass" if top_band else "white_concrete"))
        if top_band:  # the cyan band: glass over lamps on the outer face
            a = (R + 1.5) * math.cos(th)
            y = hub_y + (R + 1.5) * math.sin(th)
            for w in (-0.5, 0.5):
                put(a, y, w, "cyan_stained_glass")
            put(R * math.cos(th), hub_y + R * math.sin(th), 0, "sea_lantern")
    # spokes and hub
    for i in range(32):
        th = 2 * math.pi * i / 32
        for s in range(int(R * 2)):
            r = s / 2
            if r < 4:
                continue
            put(r * math.cos(th), hub_y + r * math.sin(th), (1.5 if i % 2 else -1.5) * (1 - r / R) + (-0.5 if i % 2 else 0.5),
                "iron_bars")
    for w in range(-4, 5):
        for a in range(-4, 5):
            for dy in range(-4, 5):
                if a * a + dy * dy <= 16:
                    put(a, hub_y + dy, w * 0.9, "light_gray_concrete" if abs(w) < 4 else "smooth_quartz")
    # capsules: on the outside of the rim, glass, a lit floor
    for i in range(28):
        th = 2 * math.pi * (i + 0.5) / 28
        a0 = (R + 4) * math.cos(th)
        y0 = hub_y + (R + 4) * math.sin(th)
        for da in (-2, -1, 0, 1):
            for w in (-1, 0, 1):
                put(a0 + da, y0 - 1, w, "pearlescent_froglight" if (da, w) == (0, 0) else "smooth_quartz")
                for dy in (0, 1):
                    put(a0 + da, y0 + dy, w, "glass")
                put(a0 + da, y0 + 2, w, "white_concrete")
        for k in range(1, 3):  # the capsule's arm to the rim
            put((R + 4 - k) * math.cos(th), hub_y + (R + 4 - k) * math.sin(th), 0, "iron_bars")
    # the legs: two raking pairs on one side of the wheel, from the hub to the ground
    for side in (-1, 1):
        fa, fw = side * P.blocks(30), P.blocks(14)
        n = int(hub_y - g)
        for s in range(n + 1):
            f = s / n
            a = fa * (1 - f)
            w = 2.5 + (fw - 2.5) * (1 - f)
            y = g + 1 + (hub_y - g - 1) * f
            for da in (-1, 0, 1):
                for dw in (-1, 0, 1):
                    put(a + da * 0.7, y, w + dw * 0.7, "white_concrete")
        for da in (-1, 1):
            put(fa + da * 2, g + 1, fw, "sea_lantern")
    return o


# -- race pieces --------------------------------------------------------------------------

def build_pits(b, g):
    """The pit building: two storeys, garages below facing the pit lane (rage fits the
    front), the Paddock Club's glazed floor above, solar panels on a green roof."""
    o = gen.build(b, g)
    if o is None:
        return None
    cells = set(o.hy)
    bnd = gen.boundary(cells)
    for (x, z), (base, top) in list(o.hy.items()):
        if (x, z) not in bnd:
            o.set(x, top, z, "green_terracotta" if (x + z) % 5 else "daylight_detector")
            continue
        for y in range(base + 1, top + 1):
            k = y - base - 1
            o.set(x, y, z, "white_concrete" if k in (0, 5, 6, 7, 8) or k >= 13 else
                  "light_gray_concrete" if k < 5 else "light_blue_stained_glass")
        o.set(x, top + 1, z, "white_concrete")
        # the front canopy over the garage apron on the pit-lane (east) side, its underside one
        # continuous line of sea lantern: the brightest place on the lap (LIGHTING.md)
        nx, nz = bnd[x, z]
        if nx > 0:
            cy = base + 6
            for d in (1, 2, 3):
                o.set(x + d, cy, z, "white_concrete" if d < 3 else "smooth_quartz_slab[type=bottom]")
                o.hy.setdefault((x + d, z), (base, cy))
            o.set(x + 1, cy - 1 if False else cy, z, "sea_lantern")
            o.set(x + 2, cy, z, "sea_lantern")
    o.style = "pits"
    return o


def _lap_side(k0, k1, anchor):
    """Dense lap points k0..k1 with the unit normal pointing toward anchor."""
    line = P.LAP_LINE
    out = []
    for k in range(k0, k1):
        a, c = line[(k - 3) % len(line)], line[(k + 3) % len(line)]
        tx, tz = c[0] - a[0], c[1] - a[1]
        L = math.hypot(tx, tz) or 1
        nx, nz = -tz / L, tx / L
        x, z = line[k % len(line)]
        if (anchor[0] - x) * nx + (anchor[1] - z) * nz < 0:
            nx, nz = -nx, -nz
        out.append((x, z, nx, nz))
    return out


def _nearest(x, z):
    line = P.LAP_LINE
    return min(range(len(line)), key=lambda k: (line[k][0] - x) ** 2 + (line[k][1] - z) ** 2)


STANDS = [  # (name, anchor point on the stand's side, half length m, start m from line, depth m, roof)
    ("Pit Grandstand", (41835, 21260), 150, 11, 22, True),
    ("Padang Grandstand", (40540, 21470), 90, 11, 16, True),
    ("Bay Grandstand", (41100, 21520), 70, 11, 18, False),
    ("Turn 1 Grandstand", (41690, 21600), 45, 11, 14, False),
    ("Esplanade Waterfront Stand", (40880, 21600), 40, 11, 12, False),
]


def stand_cells(anchor, half, d0, depth):
    k = _nearest(*anchor)
    n = int(P.blocks(half) * 2)  # dense points are about half a metre apart
    pts = _lap_side(k - n, k + n, anchor)
    keep = P.tight_keepout()
    foot = _foot()
    dist = {}
    for (x, z, nx, nz) in pts:
        for s in range(int(P.blocks(d0) * 2), int(P.blocks(d0 + depth) * 2)):
            d = s / 2
            c = (math.floor(x + nx * d), math.floor(z + nz * d))
            if c in keep or c in foot or not P.in_box(*c):
                continue
            if c not in dist or d < dist[c][0]:
                dist[c] = (d, nx, nz)
    # nothing nearer the lap than d0 at any point of the line
    near = _near_band(P.blocks(d0) - 1)
    return {c: v for c, v in dist.items() if c not in near}


_BANDS = {}


def _near_band(r):
    if r not in _BANDS:
        _BANDS[r] = P._band(P.LAP_LINE, r)
    return _BANDS[r]


def build_stand(b, g):
    """Temporary race grandstand: stepped rows facing the track on a scaffold, a
    glass rail at the front, a white roof over the back rows on the main stands."""
    o = gen.Out()
    o.style = "stand"
    cells = b.cells_d
    d0 = b.d0
    rise = 0.6
    hmax = 0
    for (x, z), (d, nx, nz) in cells.items():
        h = 1 + round((d - d0) * rise)
        hmax = max(hmax, h)
        yt = g + h
        o.hy[x, z] = (g, yt)
        away = (round(nx), 0) if abs(nx) >= abs(nz) else (0, round(nz))
        away = (int(math.copysign(1, nx)), 0) if abs(nx) >= abs(nz) else (0, int(math.copysign(1, nz)))
        row = int((d - d0) / 1.0)
        mat = "quartz_stairs" if row % 4 else "cyan_terracotta"
        if mat == "cyan_terracotta":
            o.set(x, yt, z, "cyan_terracotta")
        else:
            o.set(x, yt, z, f"quartz_stairs[facing={DIRS[away]},half=bottom]")
        o.set(x, yt - 1, z, "light_gray_concrete")
        if (x % 4 == 0 and z % 4 == 0) or d < d0 + 1:
            for y in range(g + 1, yt - 1):
                o.set(x, y, z, "iron_bars" if d >= d0 + 1 else "light_gray_concrete")
        if d < d0 + 1:
            o.set(x, yt + 1, z, "glass_pane")
        if d > d0 + b.depth - 1.5:
            for y in range(yt + 1, yt + 3):
                o.set(x, y, z, "light_gray_concrete")
        o.cols[x, z] = (g, gen.PLINTH)
    if b.roof:
        ry = g + hmax + 5
        for (x, z), (d, nx, nz) in cells.items():
            if d > d0 + b.depth * 0.45:
                o.set(x, ry, z, "white_concrete")
                if (x + z) % 6 == 0:
                    o.set(x, ry - 1, z, "sea_lantern")
                if d > d0 + b.depth - 1.5 and (x + z) % 8 == 0:
                    yt = o.hy[x, z][1]
                    for y in range(yt + 1, ry):
                        o.set(x, y, z, "light_gray_concrete")
    o.H = hmax + 6
    return o


def paddock_units():
    """Team hospitality in the paddock: a row of two-storey units on the free ground
    west of the pit building, between it and the Flyer."""
    pit = [b for b in P.load() if b.kind == "pits"]
    if not pit:
        return []
    x0 = pit[0].bbox[0]
    foot = _foot()
    keep = P.keepout()
    out = []
    roads = P.road_cells()
    fid = 900000100
    for i in range(10):
        z0 = 21150 + i * 26
        cells = {(x, z) for x in range(x0 - 26, x0 - 12) for z in range(z0, z0 + 16)}
        if cells & foot or cells & keep or len(cells & roads) > 10:
            continue
        b = _synthetic(fid + i, f"Paddock unit {i + 1}", cells, "unit", 0, 8)
        out.append(b)
    return out


TEAMS = ["orange_concrete", "red_concrete", "blue_concrete", "cyan_concrete", "green_concrete",
         "white_concrete", "light_blue_concrete", "black_concrete", "pink_concrete", "lime_concrete"]


def build_unit(b, g):
    o = gen.Out()
    o.style = "unit"
    cells = b.cells
    bnd = gen.boundary(cells)
    colour = TEAMS[b.id % len(TEAMS)]
    top = g + 8
    for (x, z) in cells:
        o.hy[x, z] = (g, top)
        o.cols[x, z] = (g, gen.PLINTH)
        if (x, z) in bnd:
            for y in range(g + 1, top + 1):
                k = y - g - 1
                o.set(x, y, z, colour if k in (0, 3, 7) else "glass" if k in (1, 2, 4, 5) else "white_concrete")
                if k == 5 and (x + z) % 3 == 0:
                    pass
        else:
            o.set(x, top, z, "smooth_stone")
            if (x + z) % 4 == 0:
                o.set(x, g + 4, z, "pearlescent_froglight")
            else:
                o.set(x, g + 4, z, "white_concrete")
        if (x, z) in bnd:
            o.set(x, top + 1, z, "white_concrete")
    return o


# -- extras on the Civic District ---------------------------------------------------------------

def supremecourt_extra(b, o):
    """The Old Supreme Court's green copper dome on its drum (the map's 36 m part)."""
    if b.id != 334127038:
        return
    cells = set(o.hy)
    cx = sum(c[0] for c in cells) / len(cells)
    cz = sum(c[1] for c in cells) / len(cells)
    base, top = next(iter(o.hy.values()))
    for x in range(int(cx - 11), int(cx + 12)):
        for z in range(int(cz - 11), int(cz + 12)):
            r = math.hypot(x + 0.5 - cx, z + 0.5 - cz)
            if r <= 9:
                h = round(math.sqrt(max(0, 81 - r * r)))
                o.set(x, top + h, z, "waxed_oxidized_copper")
                if h > 0:
                    o.set(x, top + h - 1, z, "waxed_oxidized_copper")
            if r <= 2:
                for y in range(top + 9, top + 13):
                    o.set(x, y, z, "smooth_quartz" if y < top + 12 else "waxed_oxidized_cut_copper")
    o.set(math.floor(cx), top + 13, math.floor(cz), "lantern")


def cityhall_extra(b, o):
    """City Hall's colonnade: full-height Corinthian columns on the Padang (east) front,
    each with a warm froglight at its foot."""
    cells = set(o.hy)
    bnd = gen.boundary(cells)
    for (x, z), (nx, nz) in bnd.items():
        if nx > 0 and abs(nx) >= abs(nz) and z % 3 == 0 and gen.outside_ok(x + 2, z):
            base, top = o.hy[x, z]
            for y in range(base + 1, top - 1):
                o.set(x + 2, y, z, "quartz_pillar")
            o.set(x + 2, top - 1, z, "chiseled_quartz_block")
            o.set(x + 2, top, z, "smooth_quartz")
            o.set(x + 1, top, z, "smooth_quartz")
            o.set(x + 3, base, z, "ochre_froglight")
            o.set(x + 3, base + 1, z, "smooth_sandstone_slab[type=bottom]")


def victoria_extra(b, o):
    """The clock tower between the Victoria Theatre and the Concert Hall (about 54 m)."""
    cells = set(o.hy)
    cx = round(sum(c[0] for c in cells) / len(cells))
    cz = round(sum(c[1] for c in cells) / len(cells))
    base, top = o.hy.get((cx, cz), next(iter(o.hy.values())))
    tt = base + round(P.blocks(46))
    for x in range(cx - 3, cx + 4):
        for z in range(cz - 3, cz + 4):
            edge = abs(x - cx) == 3 or abs(z - cz) == 3
            for y in range(top, tt + 1):
                if edge:
                    corner = abs(x - cx) == 3 and abs(z - cz) == 3
                    o.set(x, y, z, "smooth_quartz" if corner or (y - top) % 6 == 0 else "white_concrete")
            # the clock faces: a round dial high on each side
            if edge and tt - 8 <= tt - 6:
                pass
            h = 3 - max(abs(x - cx), abs(z - cz))
            for k in range(0, 4):
                if max(abs(x - cx), abs(z - cz)) <= 3 - k:
                    o.set(x, tt + 1 + k, z, "red_nether_bricks" if k < 3 else "red_nether_brick_slab[type=bottom]")
    for (dx, dz) in N4:  # four dials, light behind
        for a in (-1, 0, 1):
            for yy in (-1, 0, 1):
                x = cx + dx * 3 + (a if dz else 0)
                z = cz + dz * 3 + (a if dx else 0)
                o.set(x, tt - 6 + yy, z, "white_concrete" if (a, yy) != (0, 0) else "black_concrete")
        o.set(cx + dx * 2, tt - 6, cz + dz * 2, "shroomlight")


def fullerton_extra(b, o):
    """The Fullerton's Doric colonnade on its river and bay fronts: columns stand out one
    from the wall every 3, warm at their feet."""
    cells = set(o.hy)
    bnd = gen.boundary(cells)
    for (x, z), (nx, nz) in bnd.items():
        if abs(nx) + abs(nz) != 1:
            continue
        t = z if nx else x
        fx, fz = x + nx, z + nz
        if t % 3 == 0 and gen.outside_ok(fx, fz):
            base, top = o.hy[x, z]
            for y in range(base + 5, top - 2):
                o.set(fx, y, fz, "quartz_pillar")
            o.set(fx, top - 2, fz, "smooth_sandstone")


# -- what tile.py asks for --------------------------------------------------------------------

def load():
    out = []
    for i, (name, anchor, half, d0, depth, roof) in enumerate(STANDS):
        cd = stand_cells(anchor, half, d0, depth)
        if len(cd) < 20:
            continue
        b = _synthetic(900000001 + i, name, set(cd), "stand", 0, 12)
        b.cells_d, b.d0, b.depth, b.roof = cd, P.blocks(d0), P.blocks(depth), roof
        out.append(b)
    fl = [b for b in P.load() if b.key == ("way", 51761904)]
    if fl:
        out.append(_synthetic(900000050, "Singapore Flyer wheel", set(fl[0].cells), "flyer", 0, 165))
    out += paddock_units()
    out += _trees() + _skyway() + viaducts()
    return out





# == the careful pass: Marina Bay Sands' towers ==============================================

def _axes(cells):
    """The footprint's two side directions (it is a turned rectangle); s runs along the side
    nearest the line across the SkyPark (east-south-east), the legs split along it."""
    sk = [P._xz(*p) for p in P.BY_ID[("way", 116800998)]["points"]]
    # the SkyPark's long direction from its farthest pair of corners
    a, b = max(((p, q) for p in sk for q in sk), key=lambda pq: (pq[0][0] - pq[1][0]) ** 2 + (pq[0][1] - pq[1][1]) ** 2)
    ax, az = b[0] - a[0], b[1] - a[1]
    L = math.hypot(ax, az)
    ax, az = ax / L, az / L
    ux, uz = -az, ax  # across the SkyPark
    if ux < 0:
        ux, uz = -ux, -uz  # pointing east
    return (ux, uz), (ax, az)


def build_mbs(b, g):
    """A tower of Marina Bay Sands: 55 storeys, 193 m. Two legs: the west leg straight,
    the east leg curving in from a wide foot to lean on it, the two joined from about the
    23rd floor; the lobby atrium between them glazed. Dark glass body; on the bay (west)
    faces a lit slot every 4th column full height; other windows 1 in 4 lit in clusters."""
    keep = P.keepout()
    cells = {c for c in b.cells if c not in keep}
    if len(cells) < 20:
        return None
    o = gen.Out()
    o.style = "mbs"
    (ux, uz), (vx, vz) = _axes(cells)
    s = {c: (c[0] + 0.5) * ux + (c[1] + 0.5) * uz for c in cells}
    s0 = min(s.values())
    L = max(s.values()) - s0
    top = P.top_y(g, b.hi)
    H = top - g
    hj = round(H * 0.42)  # where the legs join (about level 23 of 55)
    Wl, We, Ltop = 0.40 * L, 0.30 * L, 0.64 * L
    o.H = H

    def section(h):
        if h >= hj:
            return {c for c in cells if s[c] - s0 <= Ltop}
        e = Ltop + (L - Ltop) * (1 - h / hj) ** 2  # the east leg's outer face, curving in
        return {c for c in cells if s[c] - s0 <= Wl or e - We <= s[c] - s0 <= e}

    secs = {h: section(h) for h in range(0, H + 1)}
    gapcells = {c for c in cells if c not in secs[0]}
    for c in cells:
        o.hy[c] = (g, top)
    for c in secs[0]:
        o.cols[c] = (g, gen.PLINTH)
    rng = random.Random(b.id)
    for h in range(1, H + 1):
        y = g + h
        sec = secs[h]
        below, above = secs[h - 1], secs.get(h + 1, set())
        for (x, z) in sec:
            out_dirs = [(dx, dz) for dx, dz in N4 if (x + dx, z + dz) not in sec]
            shell = bool(out_dirs)
            if h == H:
                o.set(x, y, z, "smooth_stone" if not shell else "white_concrete")
                continue
            if not shell:
                if (x, z) not in above or (x, z) not in below:
                    o.set(x, y, z, "light_gray_concrete")  # a ledge of the curving leg
                continue
            nx = sum(d[0] for d in out_dirs)
            nz = sum(d[1] for d in out_dirs)
            bay = nx < 0 and abs(nx) >= abs(nz)
            t = z if abs(nx) >= abs(nz) else x
            k = h - 1
            if k < 6:
                blk = "glass" if t % 4 else "white_concrete"
            elif h >= H - 2:
                blk = "white_concrete"
            elif bay and t % 4 == 0:
                blk = "light_blue_stained_glass"
            elif t % 4 == 0:
                blk = "white_concrete"
            elif k % 4 == 0:
                blk = "light_gray_concrete"
            else:
                blk = "gray_stained_glass"
            o.set(x, y, z, blk)
            ix, iz = x - (1 if nx > 0 else -1 if nx < 0 else 0), z - (1 if nz > 0 else -1 if nz < 0 else 0)
            if (ix, iz) in sec and all((ix + dx, iz + dz) in sec for dx, dz in N4):
                if blk == "light_blue_stained_glass":
                    o.set(ix, y, iz, "sea_lantern")
                elif blk.endswith("glass"):
                    lit = ((k // 4) * 7 + t // 3 + b.id) % 4 == 0 if k >= 6 else True
                    o.set(ix, y, iz, "pearlescent_froglight" if lit else gen.DARK_BACK)
        # the atrium between the legs, glazed on its two open sides, lit warm at its floor
        if h < hj:
            for (x, z) in gapcells:
                if (x, z) in sec:
                    continue
                if any((x + dx, z + dz) not in cells for dx, dz in N4):
                    o.set(x, y, z, "glass" if h % 6 else "white_concrete")
                elif h == 1 and (x + z) % 5 == 0:
                    o.set(x, g, z, "ochre_froglight")
    return o


# == the Supertree Grove ======================================================================

CANOPY_COLOURS = ["purple_stained_glass", "blue_stained_glass", "light_blue_stained_glass", "cyan_stained_glass",
                  "lime_stained_glass", "light_blue_stained_glass", "blue_stained_glass"]
CANOPY_LIGHTS = ["sea_lantern", "pearlescent_froglight", "verdant_froglight"]


# Smaller Supertrees outside the main grove, from the photos: the cluster at The Canopy by
# the domes (positions moved 5 m west for the photo's lean; 25 m and the canopy size guessed
# from the discs in the photo)
SMALL_TREES = [(41940, 22252, 25.0, 5.5, 2.2), (41971, 22258, 25.0, 5.5, 2.2), (41953, 22284, 25.0, 5.5, 2.2)]


def _trees():
    out = []
    trees = [(x, z, H, min(P.blocks(12.0), max(P.blocks(7.0), rtop * 1.05)), rbase)
             for (x, z, H, rtop, rbase) in P.supertrees()]  # canopy radii measured on the photos: 7 to 12 m
    trees += [(x, z, H, P.blocks(r), P.blocks(rb)) for (x, z, H, r, rb) in SMALL_TREES]
    for k, (x, z, H, R, rbase) in enumerate(trees):
        cells = {(math.floor(x + dx), math.floor(z + dz)) for dx in range(-16, 17) for dz in range(-16, 17)
                 if dx * dx + dz * dz <= R * R}
        b = _synthetic(900000200 + k, f"Supertree {k + 1}", cells, "supertree", 0, H)
        b.tx, b.tz, b.R, b.rbase = x, z, R, max(P.blocks(2.5), min(P.blocks(4.5), rbase))
        out.append(b)
    return out


def build_supertree(b, g):
    """A Supertree: a tapering trunk of steel lattice clad in planting panels, flaring at
    the top into a wide, shallow, open canopy of radiating struts (an umbrella blown
    inside out), its rim a ring of coloured glass over light; the tallest carries a bistro."""
    o = gen.Out()
    o.style = "supertree"
    cx, cz, R, H = b.tx, b.tz, b.R, round(P.blocks(b.hi))
    o.H = H
    yc = g + round(H * 0.72)  # where the canopy starts to flare
    yt = g + H
    rng = random.Random(b.id)
    rb, rt = b.rbase, P.blocks(1.6)
    clad = ["green_terracotta", "moss_block", "jungle_leaves[persistent=true]", "azalea_leaves[persistent=true]",
            "green_terracotta", "flowering_azalea_leaves[persistent=true]", "moss_block", "oak_leaves[persistent=true]"]
    for x in range(math.floor(cx - R - 2), math.floor(cx + R + 3)):
        for z in range(math.floor(cz - R - 2), math.floor(cz + R + 3)):
            o.hy[x, z] = (g, yt)
    # the trunk
    for y in range(g + 1, yc + 1):
        f = (y - g) / (yc - g)
        r = rt + (rb - rt) * (1 - f) ** 1.5 + (1.2 if y - g <= 2 else 0)  # a flared foot
        ang_n = max(8, int(2 * math.pi * r * 1.5))
        for a in range(ang_n):
            th = 2 * math.pi * a / ang_n
            x, z = math.floor(cx + r * math.cos(th)), math.floor(cz + r * math.sin(th))
            rib = (a * 8 // ang_n + (y - g) // 3) % 4 == 0  # the steel lattice spiralling up
            o.set(x, y, z, "polished_blackstone" if rib else clad[rng.randrange(len(clad))])
        for x in range(math.floor(cx - 1), math.floor(cx + 1) + 1):  # the concrete core
            for z in range(math.floor(cz - 1), math.floor(cz + 1) + 1):
                if (x + 0.5 - cx) ** 2 + (z + 0.5 - cz) ** 2 <= 1.6:
                    o.set(x, y, z, "gray_concrete")
                    if y - g <= 2:
                        o.cols[x, z] = (g, gen.PLINTH)
        if y - g == 1:  # uplight at the foot
            for th in (0, math.pi / 2, math.pi, 3 * math.pi / 2):
                o.set(math.floor(cx + (r + 1) * math.cos(th)), g, math.floor(cz + (r + 1) * math.sin(th)),
                      "verdant_froglight")
    # the canopy: radiating struts, two lattice rings, the rim of coloured glass over light
    n = 16
    off = rng.randrange(len(CANOPY_COLOURS))
    for i in range(n):
        th = 2 * math.pi * i / n
        steps = int(R * 3)
        for s_ in range(steps + 1):
            r = rt + (R - rt) * s_ / steps
            f = (r - rt) / (R - rt)
            y = round(yc + (yt - yc) * f ** 0.8)
            o.set(math.floor(cx + r * math.cos(th)), y, math.floor(cz + r * math.sin(th)), "polished_blackstone")
    for ring, frac in (("iron_bars", 0.45), ("iron_bars", 0.72), ("rim", 1.0)):
        r = rt + (R - rt) * frac
        y = round(yc + (yt - yc) * frac ** 0.8)
        m = int(2 * math.pi * r * 2)
        for a in range(m):
            th = 2 * math.pi * a / m
            x, z = math.floor(cx + r * math.cos(th)), math.floor(cz + r * math.sin(th))
            if ring == "rim":
                col = CANOPY_COLOURS[(off + a * len(CANOPY_COLOURS) // m) % len(CANOPY_COLOURS)]
                o.set(x, y, z, col)
                o.set(x, y - 1, z, CANOPY_LIGHTS[(a // 3) % 3] if a % 2 == 0 else "polished_blackstone")
            else:
                o.set(x, y, z, ring)
    # planting spilling over the canopy's inner ring
    for a in range(24):
        th = 2 * math.pi * a / 24
        r = rt + (R - rt) * 0.3
        y = round(yc + (yt - yc) * 0.3 ** 0.8)
        o.set(math.floor(cx + r * math.cos(th)), y, math.floor(cz + r * math.sin(th)), "jungle_leaves[persistent=true]")
    if b.hi >= 48:  # the bistro on the tallest: a glazed drum in the canopy
        for x in range(math.floor(cx - 6), math.floor(cx + 7)):
            for z in range(math.floor(cz - 6), math.floor(cz + 7)):
                r = math.hypot(x + 0.5 - cx, z + 0.5 - cz)
                if r <= 5.5:
                    o.set(x, yt - 4, z, "smooth_stone" if r < 4.6 else "polished_blackstone")
                    o.set(x, yt, z, "polished_blackstone_slab[type=bottom]")
                    if r >= 4.6:
                        for y in range(yt - 3, yt):
                            o.set(x, y, z, "glass")
                    elif (x + z) % 3 == 0:
                        o.set(x, yt - 1, z, "ochre_froglight")
    return o


def _skyway():
    f = P.BY_ID.get(("way", 687915906))
    if not f:
        return []
    line = P._dense(f["points"], False)
    cells = P._band(line, P.blocks(1.6))
    b = _synthetic(900000250, "OCBC Skyway", cells, "skyway", 21.5, 22)
    b.line = line
    return [b]


def build_skyway(b, g):
    """The OCBC Skyway: a curved metal-grid walkway 22 m up between the tallest trees,
    glass rails, lit from below in cool light; nothing under it but the garden."""
    o = gen.Out()
    o.style = "skyway"
    y = g + round(P.blocks(22))
    inner = P._band(b.line, P.blocks(1.1))
    for (x, z) in b.cells:
        o.hy[x, z] = (g, y + 1)
        if (x, z) in inner:
            o.set(x, y, z, "iron_trapdoor[facing=north,half=top,open=false]" if (x + z) % 2 else "smooth_stone_slab[type=top]")
            if (x * 3 + z) % 7 == 0:
                o.set(x, y - 1, z, "sea_lantern")
        else:
            o.set(x, y, z, "polished_blackstone_slab[type=top]")
            o.set(x, y + 1, z, "glass_pane")
    return o


# == viaducts and footbridges over the lap ======================================================

ROAD_BRIDGE = ("motorway", "motorway_link", "trunk", "trunk_link", "primary", "primary_link", "secondary")


def _ground_pts():
    pts = set()
    for f in P.OSM:
        t = f["tags"]
        if f["kind"] == "way" and "highway" in t and t.get("bridge") in (None, "no") and f.get("points"):
            for p in f["points"]:
                pts.add((round(p[0], 6), round(p[1], 6)))
    return pts


WATER_BRIDGES = ("Helix", "Jubilee", "Bayfront", "Cavenagh", "Elgin", "Coleman")
NOT_MINE = ("Esplanade", "Anderson")  # the lap's own bridges (rage and synn0)
SHEARES_PEAK = (42150, 29.0, 450)  # x of the channel's middle, deck metres there, half length of the hump (guessed)


# room to ride under (WORLD_CONFIG.md: 5 blocks of air; finishing pass, rage-marina_bay). The deck
# block is at g + h and the slab under it at g + h - 1, so the air over a surface at y s is
# g + h - s - 2: 5 over the race surface (y g) needs h 7, over the pavements and paths (g + 1) h 8.
DECK_LOW = 8.0     # m, a layer-1 viaduct or footbridge without min_height (was 6.5: 3 to 4 of air)
DECK_HIGH = 15.0   # m, layer 2 and up: 5 of air over a layer-1 deck at DECK_LOW (was 13.0)
STUB = 30          # points (15 m): a stub this short over a deck within STACK_AIR joins it instead
LAP_DECK = 7.0     # m, at least this over the lap's band (was 6.0)
CROSS_DECK = 8.0   # m, at least this over a ground way crossing under a ramp (None: off)
STACK_AIR = 7      # m between two decks one over the other (5 of air over the lower deck)


def _ground_way_cells():
    """{(x, z): set of OSM node points} for every street, path and footway on the ground (not a
    bridge, not a tunnel), drawn at its width plus its pavements."""
    out = {}
    for f in P.OSM:
        t = f["tags"]
        hw = t.get("highway")
        if f["kind"] != "way" or not hw or not f.get("points") or t.get("bridge") not in (None, "no") \
                or t.get("tunnel") not in (None, "no") or (P.num(t.get("layer")) or 0) > 0:
            continue
        if hw in ("footway", "path", "cycleway", "pedestrian", "steps", "corridor", "elevator"):
            r = 2.5
        else:
            r = ((P.num(t.get("lanes")) or 2) * 3.5) / 2 + 3.0
        ends = {(round(f["points"][0][0], 6), round(f["points"][0][1], 6)),
                (round(f["points"][-1][0], 6), round(f["points"][-1][1], 6))}
        for c in P._band(P._dense(f["points"], False), P.blocks(r)):
            out.setdefault(c, set()).update(ends)
    return out


def _stack(vs):
    """Where two decks overlap and one runs less than STACK_AIR over the other, lift the
    upper one; then ease every ramp into its lifts at the grade."""
    own = {}
    for n, b in enumerate(vs):
        if b.water and not STUB:
            continue
        half = P.blocks(b.width / 2)
        for k, (x, z) in enumerate(b.line):
            if k % 2:
                continue
            for c in P._band([(x, z)], half):
                own.setdefault(c, []).append((n, k))
    for _ in range(3):
        for c, lst in own.items():
            if len(lst) < 2:
                continue
            for n1, k1 in lst:
                for n2, k2 in lst:
                    if n1 == n2 or vs[n1].water:
                        continue
                    h1, h2 = vs[n1].hs[k1], vs[n2].hs[k2]
                    if STUB and len(vs[n1].line) < STUB and h2 + 0.5 < h1 < h2 + STACK_AIR:
                        vs[n1].hs = [h2] * len(vs[n1].hs)  # a short link onto that deck: at its level
                        continue
                    if h2 + 0.5 < h1 < h2 + STACK_AIR and _crossing(vs[n1], k1, vs[n2], k2):
                        vs[n1].hs[k1] = h2 + STACK_AIR
                        if k1 + 1 < len(vs[n1].hs):
                            vs[n1].hs[k1 + 1] = max(vs[n1].hs[k1 + 1], h2 + STACK_AIR)
        for b in vs:
            _ease(b.hs, b.dist, b.ends)


def _heading(b, k):
    a, c = b.line[max(0, k - 4)], b.line[min(len(b.line) - 1, k + 4)]
    L = math.hypot(c[0] - a[0], c[1] - a[1]) or 1.0
    return (c[0] - a[0]) / L, (c[1] - a[1]) / L


def _crossing(b1, k1, b2, k2):
    """One deck passes over the other (more than 30 degrees apart), not a slip road
    running alongside and overlapping its edge."""
    (ax, az), (bx, bz) = _heading(b1, k1), _heading(b2, k2)
    return abs(ax * bx + az * bz) < math.cos(math.radians(30))


MAX_GRADE = 0.25   # a lift near a grounded end may steepen its ramp to this, never step off it


def _ease(hs, dist, ends=(False, False)):
    for _ in range(2):  # ramps into any lift: never steeper than the grade
        for k in range(1, len(hs)):
            hs[k] = max(hs[k], hs[k - 1] - SCALE_GRADE * (dist[k] - dist[k - 1]))
        for k in range(len(hs) - 2, -1, -1):
            hs[k] = max(hs[k], hs[k + 1] - SCALE_GRADE * (dist[k + 1] - dist[k]))
    for k in range(len(hs)):  # a grounded end stays on the ground
        if ends[0]:
            hs[k] = min(hs[k], dist[k] * MAX_GRADE)
        if ends[1]:
            hs[k] = min(hs[k], (dist[-1] - dist[k]) * MAX_GRADE)


def viaducts():
    """Every bridge in the area that is not the lap's own: the East Coast Parkway and
    Benjamin Sheares viaducts (the bridge's hump over the Marina Channel), Sheares Avenue
    and the links, the footbridges over the lap, and the bay and river bridges (the Helix,
    Jubilee, Bayfront, Cavenagh, Elgin, Coleman) at their banks' level."""
    import json as _json
    lap_ids = set(_json.load(open(P.APP / "out/geo/marina_bay.lap.json")))
    band = P._band(P.LAP_LINE, P.blocks(12))
    gp = _ground_pts()
    gways = _ground_way_cells() if CROSS_DECK else {}
    out = []
    for f in P.OSM:
        t = f["tags"]
        if f["kind"] != "way" or t.get("bridge") in (None, "no") or not f.get("points") or f["id"] in lap_ids:
            continue
        name = (t.get("bridge:name") or "") + " " + (t.get("name") or "")
        if any(k in name for k in NOT_MINE):
            continue
        hw = t.get("highway")
        foot = hw in ("footway", "pedestrian", "path", "cycleway", "steps")
        if not (hw in ROAD_BRIDGE or foot):
            continue
        water = next((k for k in WATER_BRIDGES if k in name), None)
        line = P._dense(f["points"], False)
        if len(line) < 4:
            continue
        on_lap = sum(1 for x, z in line if (math.floor(x), math.floor(z)) in band)
        if foot and not water and (on_lap == 0 or on_lap > 0.6 * len(line) or len(line) < 10):
            continue  # a footbridge of ours crosses the lap; the lap's own walkways are not ours
        dist = [0.0]
        for (x1, z1), (x2, z2) in zip(line, line[1:]):
            dist.append(dist[-1] + math.hypot(x2 - x1, z2 - z1))
        Ltot = dist[-1] or 1.0
        layer = P.num(t.get("layer")) or 1
        deck = P.num(t.get("min_height")) or (DECK_LOW if layer <= 1 else DECK_HIGH)
        ownpts = {(round(p_[0], 6), round(p_[1], 6)) for p_ in f["points"]}
        ends = [(round(f["points"][0][0], 6), round(f["points"][0][1], 6)) in gp,
                (round(f["points"][-1][0], 6), round(f["points"][-1][1], 6)) in gp]
        hump = "Sheares" in name and hw == "motorway"
        capends = tuple(ends) if (CROSS_DECK and not water and not hump) else (False, False)
        hs = []
        for k, (x, z) in enumerate(line):
            fr = dist[k] / Ltot
            if water == "Jubilee":
                h = 1.0 + 2.5 * math.sin(math.pi * fr)  # a humpback
            elif water:
                h = 1.0  # at the banks' level, over the water
            elif "Sheares" in name and hw == "motorway":
                px, ph, half = SHEARES_PEAK
                h = max(deck, ph - (ph - deck) * min(1.0, abs(x - px) / half))
            else:
                h = deck
                if ends[0]:
                    h = min(h, dist[k] * SCALE_GRADE)
                if ends[1]:
                    h = min(h, (Ltot - dist[k]) * SCALE_GRADE)
            if (math.floor(x), math.floor(z)) in band:
                h = max(h, LAP_DECK)  # 5 blocks of air over the race surface at least
            if gways and not water and h > 0.5 and CROSS_DECK and h < CROSS_DECK:
                # a street or path crossing under the ramp (not the bridge's own road going on)
                for c in P._band([(x, z)], P.blocks(width_m(t, foot) / 2)):
                    e = gways.get(c)
                    if e and not (e & ownpts):
                        h = CROSS_DECK
                        break
            hs.append(h)
        _ease(hs, dist, capends)
        width = width_m(t, foot, water)
        cells = P._band(line, P.blocks(width / 2))
        if not any(P.in_box(*c) for c in cells):
            continue
        label = (t.get("bridge:name") or t.get("name") or ("Footbridge" if foot else "Viaduct"))
        b = _synthetic(f["id"], label, cells, "viaduct", 0, max(hs) + 2)
        b.line, b.hs, b.width, b.foot, b.water = line, hs, width, foot, water
        b.dist, b.ends = dist, capends
        out.append(b)
    if STACK_AIR:
        _stack(out)
    oue = P.BY_ID.get(("way", 407951337))
    if oue:
        cells = {c for c in P._cells(oue) if P.in_box(*c)}
        if cells:
            out.append(_synthetic(407951337, "OUE Link", cells, "ouelink", 10, 15))
    return out


SCALE_GRADE = 0.06  # ramps at 6 %


def width_m(t, foot, water=None):
    lanes = P.num(t.get("lanes")) or (2 if (t.get("highway") or "").endswith("link") else 3)
    return P.num(t.get("width")) or (9.5 if water == "Cavenagh" else 6.0 if water == "Helix" else
                                     5.0 if foot else lanes * 3.5 + 2.0)


def build_viaduct(b, g):
    """A deck: asphalt (or paving for a footbridge) on a two-block slab, parapets with a
    lamp in them every 12 m (cool on the parkway and in Marina Centre, warm on the old
    river bridges), lamp posts on the road bridges, piers every 30 m off the lap and never
    in the water; the bay and river bridges keep their own character (the Helix's tube,
    Cavenagh's suspension frames, Elgin and Coleman's lamps)."""
    o = gen.Out()
    o.style = "viaduct"
    o.piers = set()
    half = P.blocks(b.width / 2)
    near = {}
    for k in range(0, len(b.line), 2):
        x, z = b.line[k]
        h = b.hs[k]
        for dx in range(-int(half) - 1, int(half) + 2):
            for dz in range(-int(half) - 1, int(half) + 2):
                c = (math.floor(x) + dx, math.floor(z) + dz)
                d = (c[0] + 0.5 - x) ** 2 + (c[1] + 0.5 - z) ** 2
                if d <= half * half and (c not in near or d < near[c][0]):
                    near[c] = (d, h, k)
    keep = P.tight_keepout()
    warm = b.water in ("Jubilee", "Cavenagh", "Elgin", "Coleman")
    lamp = "shroomlight" if warm else "sea_lantern"
    surf = "smooth_stone" if b.foot else "gray_concrete"
    rail = "glass_pane" if b.foot and not warm else "smooth_sandstone" if warm else "light_gray_concrete"
    for (x, z), (d, h, k) in near.items():
        y = g + round(P.blocks(h))
        o.hy[x, z] = (g, y + 1)
        edge = d > (half - 1) ** 2
        if h < 0.5:
            o.set(x, y, z, surf)
            continue
        o.set(x, y, z, surf if not edge else ("smooth_sandstone" if warm else "light_gray_concrete"))
        o.set(x, y - 1, z, "light_gray_concrete" if not warm else "smooth_sandstone")
        if edge:
            o.set(x, y + 1, z, rail)
            if k % 24 == 0:
                o.set(x, y + 1, z, lamp)
            post = (k % 60 == 0 and not b.foot) or (warm and k % 20 == 0)
            if post and (x + z) % 2 == 0 and b.water != "Helix":
                ph = 3 if warm else 6
                for yy in range(y + 2, y + 2 + ph):
                    o.set(x, yy, z, "polished_deepslate_wall")
                if warm:
                    o.set(x, y + 2 + ph, z, "lantern")
                else:
                    o.set(x, y + 2 + ph, z, "sea_lantern")
                    o.set(x, y + 3 + ph, z, "end_rod[facing=up]")
        if not b.water and k % 60 < 4 and d <= (half - 1.5) ** 2 and d >= 1.0 and (x, z) not in keep and h >= 3:
            for yy in range(g + 1, y - 1):
                o.set(x, yy, z, "light_gray_concrete")
            o.cols[x, z] = (g, "light_gray_concrete")
            o.piers.add((x, z))
    if b.water == "Helix":
        _helix(b, g, o)
    if b.water == "Cavenagh":
        _suspension(b, g, o)
    return o


def _helix(b, g, o):
    """The Helix: two steel helices half a turn apart,
    round the walkway, tied by rings; the rings lit, cyan glass at their crowns."""
    line, hs = b.line, b.hs
    R = P.blocks(5.2)
    pitch = P.blocks(14.0)
    dist = 0.0
    for k in range(1, len(line)):
        (x1, z1), (x2, z2) = line[k - 1], line[k]
        L = math.hypot(x2 - x1, z2 - z1)
        if L == 0:
            continue
        dist += L
        tx, tz = (x2 - x1) / L, (z2 - z1) / L
        nx, nz = -tz, tx
        yc = g + round(P.blocks(hs[k])) + P.blocks(3.5)  # the tube's axis, above the deck
        for strand in (0, math.pi):
            for sub in range(3):
                th = 2 * math.pi * (dist + sub / 3.0) / pitch + strand
                x = x2 + nx * R * math.cos(th)
                z = z2 + nz * R * math.cos(th)
                y = yc + R * math.sin(th)
                o.set(math.floor(x), round(y), math.floor(z), "smooth_quartz" if strand == 0 else "white_concrete")
                o.hy.setdefault((math.floor(x), math.floor(z)), (g, round(y)))
        if k % 16 == 0:  # a ring every 8 m
            for a in range(40):
                th = 2 * math.pi * a / 40
                x = x2 + nx * (R - 0.6) * math.cos(th)
                z = z2 + nz * (R - 0.6) * math.cos(th)
                y = yc + (R - 0.6) * math.sin(th)
                if y < yc - P.blocks(3.0):
                    continue  # the ring stops at the deck
                blk = "iron_bars"
                if a % 10 == 0:
                    blk = "pearlescent_froglight"
                if 8 <= a <= 12:
                    blk = "cyan_stained_glass" if a != 10 else "sea_lantern"
                o.set(math.floor(x), round(y), math.floor(z), blk)


def _suspension(b, g, o):
    """Cavenagh Bridge: a white frame at each end, hangers down to the deck along both sides."""
    line, hs = b.line, b.hs
    half = P.blocks(b.width / 2)
    n = len(line)
    for k0 in (int(n * 0.12), int(n * 0.88)):
        (x1, z1), (x2, z2) = line[max(0, k0 - 1)], line[min(n - 1, k0 + 1)]
        L = math.hypot(x2 - x1, z2 - z1) or 1
        nx, nz = -(z2 - z1) / L, (x2 - x1) / L
        x, z = line[k0]
        y0 = g + round(P.blocks(hs[k0]))
        for side in (-1, 1):
            px, pz = math.floor(x + nx * side * half), math.floor(z + nz * side * half)
            for y in range(y0 + 1, y0 + 9):
                o.set(px, y, pz, "white_concrete")
            o.set(px, y0 + 9, pz, "lantern")
        for s_ in range(int(half * 2) + 1):
            o.set(math.floor(x + nx * (s_ - half)), y0 + 8, math.floor(z + nz * (s_ - half)), "white_concrete")
    k1, k2 = int(n * 0.12), int(n * 0.88)
    for k in range(k1, k2, 4):
        f = (k - k1) / max(1, k2 - k1)
        sag = 7 * (1 - 4 * (f - 0.5) ** 2)  # the chain sags toward the middle
        (x1, z1), (x2, z2) = line[max(0, k - 1)], line[min(n - 1, k + 1)]
        L = math.hypot(x2 - x1, z2 - z1) or 1
        nx, nz = -(z2 - z1) / L, (x2 - x1) / L
        x, z = line[k]
        y0 = g + round(P.blocks(hs[k]))
        for side in (-1, 1):
            px, pz = math.floor(x + nx * side * half), math.floor(z + nz * side * half)
            top = y0 + 8 - round(sag)
            for y in range(y0 + 2, top + 1):
                o.set(px, y, pz, "iron_bars" if y < top else "white_concrete")


def build_ouelink(b, g):
    """OUE Link: a glazed bridge over Collyer Quay, 10 to 15 m up, lit cool inside."""
    o = gen.Out()
    o.style = "ouelink"
    bnd = gen.boundary(b.cells)
    y0, y1 = g + round(P.blocks(10)), g + round(P.blocks(15))
    for (x, z) in b.cells:
        o.hy[x, z] = (g, y1)
        o.set(x, y0, z, "light_gray_concrete")
        o.set(x, y1, z, "white_concrete")
        if (x, z) in bnd:
            for y in range(y0 + 1, y1):
                o.set(x, y, z, "light_blue_stained_glass" if (x + z) % 5 else "white_concrete")
        elif (x + z) % 4 == 0:
            o.set(x, y1 - 1, z, "pearlescent_froglight")
    return o

EXTRA = {"supremecourt": supremecourt_extra, "cityhall": cityhall_extra, "victoria": victoria_extra,
         "fullerton": fullerton_extra}
BUILD = {"skypark": build_skypark, "mbs": build_mbs, "artscience": build_artscience, "esplanade": build_esplanade,
         "gardendome": build_gardendome, "flyer": build_flyer, "pits": build_pits, "stand": build_stand,
         "unit": build_unit, "supertree": build_supertree,
         "skyway": build_skyway, "viaduct": build_viaduct, "ouelink": build_ouelink}
