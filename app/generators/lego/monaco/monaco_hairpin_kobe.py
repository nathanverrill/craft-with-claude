"""Generate app/generators/lego/monaco/monaco_hairpin_kobe.brick: the Fairmont hairpin and the
tunnel mouth under the Fairmont hotel, Monaco, as a ~1,500-piece set (Kobe's technique).

Frame: viewer at Portier looking south along the hotel. x right = west, z away = south.
Scale 1:250 (1 stud = 2 m, 1 plate = 0.8 m, a storey = 1 plate slab + 1 brick = 3.2 m)."""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))  # app/
from bridge.lego import merge  # noqa: E402

W, D = 48, 40                       # base, studs
LOW, TER = 2, 12                    # surface plate y: lower level, hairpin terrace
out: list[str] = []
counter = {"n": 0}


def emit(part, colour, x, y, z, dx, dz, kind):
    turn = "" if (dx, dz) == (part.wide, part.deep) else " left"
    out.append(f"part {part.number} {colour} {x} {y} {z}{turn}")


def place(cells, kind, colour, y, flip=False):
    for part, x, z, dx, dz in merge(set(cells), kind, reverse=flip, cross=flip):
        emit(part, colour, x, y, z, dx, dz, kind)


def facade(cellset, y, pattern_fn, flip):
    """place 1-wide wall cells coloured by pattern_fn(x, z) as runs of bricks"""
    groups = {}
    for c in cellset:
        groups.setdefault(pattern_fn(*c), []).append(c)
    for colour, cs in groups.items():
        place(cs, "brick", colour, y, flip=flip)


def p(line):
    out.append(line)


# ---------------------------------------------------------------- the plan
cells = [(x, z) for x in range(W) for z in range(D)]
C = (31.5, 31.0)                    # centre of the hairpin island tip
R = 4.5                             # centreline radius


def seg_dist(px, pz, a, b):
    ax, az = a
    bx, bz = b
    vx, vz = bx - ax, bz - az
    if vx * vx + vz * vz < 1e-9:
        return math.hypot(px - ax, pz - az)
    t = max(0, min(1, ((px - ax) * vx + (pz - az) * vz) / (vx * vx + vz * vz)))
    return math.hypot(px - ax - t * vx, pz - az - t * vz)


arc = [(C[0] + R * math.cos(t), C[1] + R * math.sin(t)) for t in [i * math.pi / 24 for i in range(25)]]
line = [(36, -1), (36, 31)] + arc + [(27, 31), (27, 8), (25, 6), (14, 6), (12, 8), (12, 41)]


def on_track(x, z):
    cx, cz = x + .5, z + .5
    return min(seg_dist(cx, cz, line[i], line[i + 1]) for i in range(len(line) - 1)) <= 2.0


HOTEL = {(x, z) for x in range(6, 24) for z in range(12, D)}
TUNNEL = {(x, z) for x in range(10, 14) for z in range(12, D)}
SEA = {(x, z) for x in range(0, 5) for z in range(D)}
track = {c for c in cells if on_track(*c) and c not in SEA and (c not in HOTEL or c in TUNNEL)}
ISLAND = {(x, z) for x in range(29, 34) for z in range(0, 31)
          if (z + .5) < C[1] or math.hypot(x + .5 - C[0], z + .5 - C[1]) < 2.5}
ISLAND -= track
APART = {(x, z) for x in range(41, 47) for z in range(22, 36)}      # Monte-Carlo apartment block
APART2 = {(x, z) for x in range(41, 47) for z in range(1, 13)}
LAMPS = [(39, 1), (39, 6), (39, 15), (39, 24), (39, 33), (5, 1), (5, 14), (5, 30), (24, 1)]


def height(x, z):
    """surface plate y of a cell"""
    if (x, z) in HOTEL:
        return None
    if x >= 29 or (x >= 24 and z >= 29):
        return TER
    if 24 <= x <= 28 and z >= 11:
        return LOW + max(0, min(10, (z - 9) // 2))
    return LOW


H = {c: height(*c) for c in cells}

# kerbs: track cells touching the island tip (apex), the hairpin exit outside, Portier apex
kerb = set()
for (x, z) in track:
    nb = [(x + 1, z), (x - 1, z), (x, z + 1), (x, z - 1)]
    if z >= 27 and any(n in ISLAND for n in nb):
        kerb.add((x, z))
    if x == 25 and 26 <= z <= 31:
        kerb.add((x, z))
    if math.hypot(x + .5 - 24.5, z + .5 - 8.5) <= 2.3 and any(n not in track and n not in HOTEL for n in nb):
        kerb.add((x, z))
    if x >= 34 and z >= 33 and any(n not in track for n in nb) and math.hypot(x + .5 - C[0], z + .5 - C[1]) > 5.5:
        kerb.add((x, z))      # outside kerb on the entry to the hairpin


def ang(c):
    return math.atan2(c[1] + .5 - C[1], c[0] + .5 - C[0])


# cars, nose to tail through the hairpin: (cells, colour)
CARS = [([(30, 36), (31, 36), (32, 36)], "Orange"), ([(36, 23), (36, 24), (36, 25)], "Dark Blue")]
carcells = {c for cs, _ in CARS for c in cs}

# armco: pavement cells beside the track
armco = set()
for (x, z) in cells:
    if (x, z) in track or (x, z) in HOTEL or (x, z) in SEA or (x, z) in APART or (x, z) in APART2:
        continue
    nb = [(x + 1, z), (x - 1, z), (x, z + 1), (x, z - 1)]
    if any(n in track and n not in kerb and n not in TUNNEL for n in nb):
        if (x, z) in ISLAND and z >= 27:
            continue
        armco.add((x, z))

# trees: (x, z, kind)
TREES = [(31, 4, "pine"), (31, 10, "palm"), (31, 16, "pine"), (31, 22, "palm"),
         (16, 9, "palm"), (20, 9, "palm"), (6, 3, "palm"), (8, 9, "palm"),
         (31, 7, "pine"), (31, 13, "palm"), (31, 19, "pine"), (18, 10, "pine"), (6, 10, "pine"),
         (44, 16, "pine"), (40, 19, "palm"), (46, 19, "palm"), (39, 10, "palm"),
         (40, 37, "pine"), (45, 38, "pine"), (39, 28, "palm")]
treecells = {(x, z) for x, z, _ in TREES}

GARDEN = set(ISLAND) | {(x, z) for x in range(39, W) for z in range(D) if (x, z) not in APART} \
    | {(x, z) for x in range(14, 24) for z in range(8, 12)} | {(x, z) for x in range(5, 10) for z in range(8, 12)}
GARDEN -= track | armco | APART2

# ---------------------------------------------------------------- pass 1: base
p("# name: Monaco: Fairmont hairpin and tunnel")
p("# Craft with Claude · © 2026 Nathan Verrill · github.com/nathanverrill/craft-with-claude · MIT License ·")
p("# Not affiliated with, endorsed by or supported by Anthropic, Microsoft or Mojang. Not a LEGO product.")
p("# source: box 2165 63 10847 2292 163 10974")
p("# world: world-v10")
p("# directed by: Nathan Verrill")
p("# designed by: kobe (Rok Žgalin Kobe's technique), from the Monaco hairpin section of the world")
p("# built by: scar, rage, keralis, grian (who made the source box, per `bridge whomade`)")
p("# budget: PARTS=1500  TOL=1350..1650  COLOURS<=12  SIZE=48 x 40 studs base")
p("# scale 1:250 (1 stud = 2 m, 1 plate = 0.8 m), set by the defining parts: a red/white kerb stripe")
p("#   is one 1x1 tile (2 m), the 8 m track is 4 studs, and one Fairmont storey (3.2 m) is the")
p("#   white balcony plate over a recessed black brick (4 plates). Distances along the legs shortened;")
p("#   the drop from hairpin to Portier is 10 plates (8 m), kept a little under the real fall.")
p("# Viewpoint: from Portier, looking south along the hotel. Sea to the left, hairpin back right.")
p("")
p("# --- pass 1: base, two crossed plate layers")
p(f"fill plate Dark Bluish Gray 0 0 0 {W-1} {D-1} 2")

# ---------------------------------------------------------------- pass 2: lower level
p("# --- pass 2: lower level: sea, quay, Portier, the road into the tunnel")
low = [c for c in cells if H[c] == LOW]
sea_patch = {(x, z) for x in (1, 2) for z in range(7, 13)} | {(x, z) for x in (2, 3) for z in range(24, 30)}
place([c for c in low if c in SEA and c not in sea_patch], "tile", "Blue", LOW)
place([c for c in sea_patch], "plate", "Blue", LOW)
place([c for c in low if c in track and c not in kerb and c not in carcells], "tile", "Dark Bluish Gray", LOW)
place([c for c in low if c in GARDEN and c not in track], "plate", "Green", LOW)
place([c for c in low if c not in SEA and c not in track and c not in GARDEN], "plate", "Tan", LOW)

# ---------------------------------------------------------------- pass 3: the hairpin terrace (hollow)
p("# --- pass 3: the hairpin terrace and the ramp down to Portier, hollow retaining walls")
raised = [c for c in cells if H[c] is not None and H[c] > LOW]
ter = {c for c in raised if H[c] == TER}
ramp = [c for c in raised if H[c] < TER]
edge = set()
for (x, z) in ter:
    for n in [(x + 1, z), (x - 1, z), (x, z + 1), (x, z - 1)]:
        if n not in ter:
            edge.add((x, z))
cols = set()
for x0 in range(31, W - 2, 6):
    for z0 in range(3, D - 2, 6):
        blk = {(x0, z0), (x0 + 1, z0), (x0, z0 + 1), (x0 + 1, z0 + 1)}
        if blk <= ter and not (blk & edge):
            cols |= blk
for k, y in enumerate((2, 5, 8)):
    vis = {c for c in edge if c[1] == 0 or c[0] == 29 or c[0] == W - 1 or c[1] == D - 1}
    facade(vis, y, lambda x, z, k=k: "Tan" if ((x + z + 2 * k) // 3) % 3 == 0 else "Dark Tan", k % 2 == 1)
    place(edge - vis, "brick", "Dark Tan", y, flip=k % 2 == 1)
    place(cols, "brick", "Dark Tan", y, flip=k % 2 == 1)
place(ter, "plate", "Dark Tan", TER - 1, flip=True)          # deck, crosses the wall joints
# the ramp: solid steps
steps = {}
for c in ramp:
    steps.setdefault(H[c], []).append(c)
for h, cs in sorted(steps.items()):
    y, k = LOW, 0
    while h - y >= 3:
        place(cs, "brick", "Dark Tan", y, flip=k % 2 == 1)
        y += 3
        k += 1
    while y < h:
        place(cs, "plate", "Dark Tan", y, flip=k % 2 == 1)
        y += 1
        k += 1
# surfaces of the raised part
for h in sorted({H[c] for c in raised}):
    lvl = [c for c in raised if H[c] == h]
    place([c for c in lvl if c in track and c not in kerb and c not in carcells], "tile", "Dark Bluish Gray", h)
    place([c for c in lvl if c in GARDEN and c not in track], "plate", "Green", h)
    place([c for c in lvl if c not in track and c not in GARDEN and c not in APART and c not in APART2], "plate", "Tan", h)

# ---------------------------------------------------------------- pass 4: kerbs, cars, armco
p("# --- pass 4: red-and-white kerbs (one 1x1 tile a stripe), two cars in the hairpin, armco")
for i, c in enumerate(sorted(kerb, key=lambda c: (round(ang(c), 2) if c[1] >= 26 else 9 + c[1] + c[0] / 100))):
    p(f"part tile 1x1 {'Red' if i % 2 == 0 else 'White'} {c[0]} {H[c]} {c[1]}")
for cs, colour in CARS:
    xs, zs = [c[0] for c in cs], [c[1] for c in cs]
    turn = "" if len(set(zs)) == 1 else " left"
    h = H[cs[0]]
    p(f"part plate 1x3 Dark Bluish Gray {min(xs)} {h} {min(zs)}{turn}")
    p(f"part tile 1x3 {colour} {min(xs)} {h + 1} {min(zs)}{turn}")
by_h = {}
for c in armco:
    if c in treecells:
        continue
    by_h.setdefault(H[c], []).append(c)
for h, cs in by_h.items():
    # 1-wide runs only
    rows = {}
    for x, z in cs:
        rows.setdefault(("z", z), []).append((x, z))
    used = set()
    for (_, z), rc in rows.items():
        run = sorted(rc)
        seq = []
        for c in run + [None]:
            if c and seq and c[0] == seq[-1][0] + 1:
                seq.append(c)
                continue
            if len(seq) >= 2:
                place(seq, "tile", "Light Bluish Gray", h + 1)
                used |= set(seq)
            seq = [c] if c else []
    rest = [c for c in cs if c not in used]
    cols_ = {}
    for x, z in rest:
        cols_.setdefault(x, []).append((x, z))
    for x, rc in cols_.items():
        run = sorted(rc, key=lambda c: c[1])
        seq = []
        for c in run + [None]:
            if c and seq and c[1] == seq[-1][1] + 1:
                seq.append(c)
                continue
            if seq:
                place(seq, "tile", "Light Bluish Gray", h + 1)
            seq = [c] if c else []

# ---------------------------------------------------------------- pass 5: the Fairmont
p("# --- pass 5: the Fairmont over the tunnel: podium with the tunnel mouth, then storeys of")
p("#     white balcony slab over a recessed black band, a white fin every fourth stud")
x0, x1, z0, z1 = 6, 23, 12, D - 1
DARK = {(x, 26) for x in range(10, 14)}
place(TUNNEL - DARK, "tile", "Dark Bluish Gray", LOW)
for k, y in enumerate((2, 5, 8)):
    place(DARK, "brick", "Black", y, flip=k % 2 == 1)      # the tunnel goes dark: seen from both mouths
ring = {(x, z) for (x, z) in HOTEL if x in (x0, x1) or z in (z0, z1)} - TUNNEL
twalls = {(x, z) for x in (9, 14) for z in range(z0, z1 + 1)}
pod = ring | twalls




def podium_colour(layer):
    def f(x, z):
        if (x, z) in twalls and not (x, z) in ring:
            return "Black"
        if layer == 2:
            return "White"
        if x in (x0, x1):
            return "White" if (z - z0) % 4 == 0 else "Black"
        if z in (z0, z1):
            return "White" if (x - x0) % 4 == 0 or x in (9, 14) else "Black"
        return "White"
    return f


for k, y in enumerate((2, 5, 8)):
    facade(pod, y, podium_colour(k), k % 2 == 1)
place(HOTEL, "plate", "White", 11)
STOREYS = 8
ix0, ix1, iz0, iz1 = x0 + 1, x1 - 1, z0 + 1, z1      # back end is a cut through the long hotel
band = {(x, z) for x in range(ix0, ix1 + 1) for z in range(iz0, iz1 + 1)
        if x in (ix0, ix1) or z in (iz0, iz1)}


def band_colour(x, z):
    if x in (ix0, ix1) and z in (iz0, iz1):
        return "White"
    if x in (ix0, ix1):
        return "White" if (z - iz0) % 4 == 0 else "Black"
    return "White" if (x - ix0) % 4 == 0 else "Black"


for s in range(STOREYS):
    yb = 12 + 4 * s
    facade(band, yb, band_colour, s % 2 == 1)
    slab = HOTEL if s < STOREYS - 1 else HOTEL
    place(slab, "plate", "White", yb + 3, flip=s % 2 == 0)
top = 12 + 4 * STOREYS                               # roof surface y
p("# --- pass 6: the roof: pool deck, plant room, the rest tiled")
pool = {(x, z) for x in range(9, 13) for z in range(15, 19)}
plant = {(x, z) for x in range(15, 21) for z in range(24, 32)}
deck = {(x, z) for x in range(8, 14) for z in range(14, 20)} - pool
place(pool, "tile", "Blue", top)
place(deck, "tile", "Tan", top)
pr = {(x, z) for (x, z) in plant if x in (15, 20) or z in (24, 31)}
place(pr, "brick", "Light Bluish Gray", top)
place(pr, "brick", "Light Bluish Gray", top + 3, flip=True)
place(plant, "plate", "Light Bluish Gray", top + 6)
place(plant, "tile", "Light Bluish Gray", top + 7, flip=True)
inside_plant = {c for c in plant if c not in pr}
place(set(HOTEL) - pool - deck - plant, "tile", "White", top)
# the unused plant interior: plates so the roof is covered under it (hidden)
place(inside_plant, "plate", "White", top)

# ---------------------------------------------------------------- pass 7: trees, yachts
p("# --- pass 7: setting: palms and umbrella pines, yachts in the harbour")
for x, z, kind in TREES:
    h = H[(x, z)]
    if kind == "palm":
        p(f"part brick 1x1 round Reddish Brown {x} {h + 1} {z}")
        p(f"part brick 1x1 round Reddish Brown {x} {h + 4} {z}")
        p(f"part jumper 2x2 Green {x - .5} {h + 7} {z - .5}")
        p(f"part plate 1x1 round Green {x} {h + 8} {z}")
    else:
        p(f"part brick 1x1 round Reddish Brown {x} {h + 1} {z}")
        p(f"part plate 2x2 Green {x - .5} {h + 4} {z - .5}")
        p(f"part jumper 2x2 Green {x - .5} {h + 5} {z - .5}")
for (bx, bz) in ((1, 7), (2, 24)):
    p(f"part plate 2x6 White {bx} {LOW + 1} {bz} left")
    p(f"part plate 1x3 White {bx} {LOW + 2} {bz + 1} left")
    p(f"part tile 1x2 Black {bx} {LOW + 3} {bz + 1} left")
    p(f"part tile 1x2 White {bx + 1} {LOW + 2} {bz + 1} left")

# ---------------------------------------------------------------- pass 8: Monte-Carlo apartments
p("# --- pass 8: a Monte-Carlo apartment block behind the hairpin, for scale")
ax0, ax1, az0, az1 = 41, 46, 22, 35
aring = {(x, z) for (x, z) in APART if x in (ax0, ax1) or z in (az0, az1)}


def apt_colour(x, z):
    if x in (ax0, ax1) and z in (az0, az1):
        return "Tan"
    if x in (ax0, ax1):
        return "Black" if (z - az0) % 3 == 1 else "Tan"
    return "Black" if (x - ax0) % 3 == 1 else "Tan"


for s in range(4):
    yb = TER + 4 * s
    facade(aring, yb, apt_colour, s % 2 == 1)
    place(APART, "plate", "White" if s == 3 else "Tan", yb + 3, flip=s % 2 == 0)
place(APART, "tile", "Dark Tan", TER + 16)

bx0, bx1, bz0, bz1 = 41, 46, 1, 12
bring = {(x, z) for (x, z) in APART2 if x in (bx0, bx1) or z in (bz0, bz1)}


def apt2_colour(x, z):
    if x in (bx0, bx1) and z in (bz0, bz1):
        return "White"
    if x in (bx0, bx1):
        return "Black" if (z - bz0) % 3 == 1 else "White"
    return "Black" if (x - bx0) % 2 == 1 else "White"


for s_ in range(5):
    yb = TER + 4 * s_
    facade(bring, yb, apt2_colour, s_ % 2 == 1)
    place(APART2, "plate", "Tan", yb + 3, flip=s_ % 2 == 0)
place(APART2, "tile", "Dark Tan", TER + 20)
p("# --- pass 9: street lamps")
for x, z in LAMPS:
    h = H[(x, z)]
    p(f"part brick 1x1 round Black {x} {h + 1} {z}")
    p(f"part brick 1x1 round Black {x} {h + 4} {z}")
    p(f"part plate 1x1 round White {x} {h + 7} {z}")

Path(str(Path(__file__).resolve().parent / "monaco_hairpin_kobe.brick")).write_text("\n".join(out) + "\n")
print(len([l for l in out if l.startswith("part")]), "part lines")
