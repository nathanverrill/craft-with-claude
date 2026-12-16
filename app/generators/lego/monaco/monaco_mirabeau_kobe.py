"""Generate app/generators/lego/monaco/monaco_mirabeau_kobe.brick: section A of the modular Monaco set
(monaco_modular_plan.md): the top of the descent, the Mirabeau corner and the wooded hill
west of the hairpin. An L that wraps the hairpin set's front-right corner.

Frame: the hairpin set's own (viewer at Portier looking south; x right = west, z away = south).
Local origin = hairpin-set stud (32, -32). Front part x 0..47 z 0..31; leg x 16..47 z 32..71.
Seams: local z 31 / hairpin z 0 over local x 0..15; local x 15|16 / hairpin x 47 over z 32..71."""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from monaco_kit import Model, terrain, palm, pine, clump, NB  # noqa: E402

m = Model()
p = m.p
FRONT = {(x, z) for x in range(48) for z in range(32)}
LEG = {(x, z) for x in range(16, 48) for z in range(32, 72)}
CELLS = FRONT | LEG


def seg(px, pz, a, b):
    (ax, az), (bx, bz) = a, b
    vx, vz = bx - ax, bz - az
    t = max(0, min(1, ((px - ax) * vx + (pz - az) * vz) / (vx * vx + vz * vz)))
    return math.hypot(px - ax - t * vx, pz - az - t * vz)


# centre line: from the seam (hairpin x 34..37 = local 2..5) north, the Mirabeau bend to the
# right (west), then north again to leave the front edge at local x 13..16
LINE = [(4, 33), (4, 22), (5, 18.5), (7.5, 15.5), (11, 13), (14, 11), (15, 8), (15, -1)]


def on_track(x, z):
    return min(seg(x + .5, z + .5, LINE[i], LINE[i + 1]) for i in range(len(LINE) - 1)) <= 2.0


track = {c for c in FRONT if on_track(*c)}


def track_s(z):
    return 12 if z >= 22 else 13 if z >= 11 else 14


BEND = range(10, 22)
verge = {c for c in CELLS - track if any((c[0] + dx, c[1] + dz) in track for dx, dz in NB)}
kerb = {c for c in verge if c[1] in BEND}
verge2 = {c for c in CELLS - track - verge if c[1] in BEND and any((c[0] + dx, c[1] + dz) in kerb for dx, dz in NB)}
armco = (verge - kerb) | verge2


def left_of_track(x, z):
    xs = [c[0] for c in track if c[1] == z]
    return xs and x < min(xs)


def band(x):
    return 15 if x < 26 else 18 if x < 34 else 21 if x < 42 else 24


S = {}
for (x, z) in CELLS:
    if (x, z) in track:
        S[(x, z)] = track_s(z)
    elif left_of_track(x, z) or (x, z) in verge or (x, z) in verge2:
        S[(x, z)] = track_s(min(max(z, 0), 31))
    elif x <= 19 and z >= 26:
        S[(x, z)] = 12                       # flush with the hairpin set's terrace at both seams
    elif x < 20:
        S[(x, z)] = 15                       # the Mirabeau forecourt
    else:
        S[(x, z)] = band(x)
# the seam row with the hairpin set is exactly its level (top 13)
for x in range(16):
    S[(x, 31)] = 12
for z in range(32, 72):
    S[(16, z)] = 12

# buildings: (cells, floor s, storeys, wall colour, window colour, slab colour)
APT = {(x, z) for x in range(24, 32) for z in range(46, 58)}         # cream block in the woods
MIR = {(x, z) for x in range(27, 37) for z in range(3, 13)}           # white block on the forecourt
for c in APT:
    S[c] = 15
for c in MIR:
    S[c] = 18
BUILT = APT | MIR

CAR = [(14, 3), (14, 4), (14, 5)]

# trees
WOOD = []
for x0 in range(21, 47, 4):
    for z0 in range(1, 71, 4):
        fp = {(x0 - 1 + i, z0 - 1 + j) for i in range(4) for j in range(4)}
        if not fp <= CELLS or fp & (BUILT | track | verge | verge2):
            continue
        if len({S[c] for c in fp}) != 1 or S[(x0, z0)] < 18:
            continue
        if any((c[0] + dx, c[1] + dz) in BUILT for c in fp for dx, dz in NB):
            continue
        WOOD.append((x0, z0))
PALMS = [(9, 27), (13, 28), (18, 22), (18, 16), (21, 18), (23, 9), (18, 34), (18, 44), (18, 54), (18, 64),
         (22, 36), (22, 62), (1, 8), (1, 18)]
treecells = {(x, z) for x, z in PALMS} | set(WOOD)

p("# name: Monaco modular, section A: Mirabeau and the wooded hill")
p("# Craft with Claude · © 2026 Nathan Verrill · github.com/nathanverrill/craft-with-claude · MIT License ·")
p("# Not affiliated with, endorsed by or supported by Anthropic, Microsoft or Mojang. Not a LEGO product.")
p("# source: box 2140 63 10840 2232 163 10995")
p("# world: world-v10")
p("# directed by: Nathan Verrill")
p("# designed by: kobe (Rok Žgalin Kobe's technique); ground by Wayne R. Tyler's technique")
p("#   (tyler-places, tyler-terrain: one plate a contour, hollow platforms, groves as canopy)")
p("# budget: PARTS=1400  TOL=1260..1540  COLOURS<=12  SIZE=L of 48 x 32 + 32 x 40 studs")
p("# scale 1:250 as the hairpin set (1 stud = 2 m, 1 plate = 0.8 m). Plan: monaco_modular_plan.md.")
p("# Seams: hairpin set front edge (track x 2..5 here, top 13 plates) and its right edge (top 13).")
p("# Track leaves the front edge at x 13..16, top 15 plates, for a later Casino-side section.")
p("# Joints: Technic bricks 1x2 with hole and friction pins at the seams, listed as extras.")
p("")
p("# --- pass 1: base, two crossed plate layers")
m.place(CELLS, "plate", "Dark Bluish Gray", 0)
m.place(CELLS, "plate", "Dark Bluish Gray", 1, flip=True)
p("# --- pass 2: hollow terrain, a platform per contour band, retaining walls in two tans")
cols = {(x, z) for (x, z) in CELLS if (x % 8 in (3, 4) or x in (38, 39)) and z % 8 in (3, 4)}
terrain(m, S, lambda x, y, z: "Tan" if y % 9 == 5 else "Dark Tan", columns=cols)

p("# --- pass 3: surface: the descent and the Mirabeau bend, forecourt, gardens, woodland floor")
carcells = set(CAR)
by_s = {}
for c, s in S.items():
    if c in BUILT:
        continue
    by_s.setdefault(s, set()).add(c)
for s, cs in sorted(by_s.items()):
    m.place({c for c in cs if c in track and c not in carcells}, "tile", "Dark Bluish Gray", s)
    rest = cs - track - kerb
    garden = {c for c in rest if c[0] <= 19 and c[1] >= 26}
    paved = {c for c in rest if c[0] < 20 and c not in garden} | (armco & rest)
    m.place(paved, "plate", "Tan", s)
    m.place({c for c in rest - paved if s >= 18}, "plate", "Dark Green", s, flip=True)
    m.place({c for c in rest - paved if s < 18}, "plate", "Green", s)

p("# --- pass 4: kerbs through the bend (one 1x1 tile a stripe), armco, a car on the descent")
for i, c in enumerate(sorted(kerb, key=lambda c: (c[0] > 8, c[1], c[0]))):
    p(f"part tile 1x1 {'Red' if i % 2 == 0 else 'White'} {c[0]} {S[c]} {c[1]}")
for s in sorted({S[c] for c in armco}):
    run = {c for c in armco if S[c] == s and c not in treecells}
    # 1-wide runs along z (the descent) and along x
    m.place(run, "tile", "Light Bluish Gray", s + 1)
    m.place({c for c in kerb if S[c] == s and c in carcells}, "plate", "Dark Bluish Gray", s)
p(f"part plate 1x3 Dark Bluish Gray 14 {S[CAR[0]]} 3 left")
p(f"part tile 1x3 Red 14 {S[CAR[0]] + 1} 3 left")

p("# --- pass 5: the cream apartment block in the woods: four storeys, balconies to the hairpin")
x0, x1, z0, z1 = 24, 31, 46, 57
ring = {(x, z) for (x, z) in APT if x in (x0, x1) or z in (z0, z1)}


def apt(x, z):
    if x in (x0, x1) and z in (z0, z1):
        return "Tan"
    if x == x0:
        return "Black" if (z - z0) % 3 == 1 else "Tan"
    if z in (z0, z1):
        return "Black" if (x - x0) % 3 == 1 else "Tan"
    return "Tan"


for k in range(4):
    yb = 15 + 4 * k
    m.facade(ring, yb, apt, flip=k % 2 == 1)
    m.place(APT, "plate", "White", yb + 3, flip=k % 2 == 0)
m.place(APT, "tile", "Dark Tan", 31)

p("# --- pass 6: the white block on the Mirabeau forecourt: six storeys")
x0, x1, z0, z1 = 27, 36, 3, 12
ring2 = {(x, z) for (x, z) in MIR if x in (x0, x1) or z in (z0, z1)}


def mir(x, z):
    if x in (x0, x1) and z in (z0, z1):
        return "White"
    if x in (x0, x1):
        return "Black" if (z - z0) % 3 != 0 else "White"
    return "Black" if (x - x0) % 3 != 0 else "White"


for k in range(6):
    yb = 18 + 4 * k
    m.facade(ring2, yb, mir, flip=k % 2 == 1)
    m.place(MIR, "plate", "White", yb + 3, flip=k % 2 == 0)
m.place(MIR, "tile", "Light Bluish Gray", 42)

p("# --- pass 7: the wooded hill: clumps whose 4 x 4 canopies close into one wood; palms below")
for i, (x, z) in enumerate(WOOD):
    clump(m, x, z, S[(x, z)], top="Green" if i % 3 else "Olive Green", tall=(i % 4 == 1))
for x, z in PALMS:
    (palm if (x + z) % 2 else pine)(m, x, z, S[(x, z)])

p("# --- pass 8: joints to the hairpin set (LEGO Modular Buildings style)")
p("extra 3700 Dark Tan 4  # Technic brick 1x2 with hole: at local (0,2,31),(8,2,31) front seam, (16,2,40),(16,2,62) side seam; pins go through into the hairpin set's matching bricks")
p("extra 2780 Black 4  # Technic pin with friction, one per joint above")

m.write(str(Path(__file__).resolve().parent / "monaco_mirabeau_kobe.brick"))
print(m.parts(), "parts", len(WOOD), "clumps")
