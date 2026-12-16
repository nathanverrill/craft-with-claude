"""Generate app/generators/lego/monaco/monaco_tunnel_kobe.brick: section B of the modular Monaco set
(monaco_modular_plan.md): the rest of the Fairmont over the tunnel, the tunnel bore with the
track, the seaward quay and the terraces south-west of the hairpin tip. It continues the
hairpin set behind its back edge (the hairpin set already holds Portier and the tunnel mouth,
compressed).

Frame: the hairpin set's own (x right = west, z away = south). Local origin = hairpin-set
stud (0, 40). Footprint 32 x 32. Seam: local z 0 / hairpin z 39 over x 0..31."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from monaco_kit import Model, terrain, palm, pine  # noqa: E402

W = D = 32
m = Model()
p = m.p
CELLS = {(x, z) for x in range(W) for z in range(D)}
SEA = {(x, z) for x in range(5) for z in range(D)}
HOTEL = {(x, z) for x in range(6, 24) for z in range(0, 22)}       # same x as the hairpin set's hotel
TUNNEL = {(x, z) for x in range(10, 14) for z in range(D)}         # track x 10..13 at y 2, both seams
TWALL = {(x, z) for x in (9, 14) for z in range(D)}
VILLA = {(x, z) for x in range(25, 31) for z in range(6, 16)}      # a sandstone block on the terrace
LOW, TER = 2, 12


def s_of(x, z):
    if (x, z) in SEA or (x, z) in TUNNEL:
        return LOW
    if x == 5:
        return LOW                         # the quay, as on the hairpin set
    if (x, z) in HOTEL or (x, z) in TWALL:
        return None                        # the hotel and the tunnel walls build themselves
    if x < 9 or (x < 24 and z >= 22):
        return TER if x >= 9 else LOW + 3  # tunnel roof garden; a low quay promenade by the sea
    if x >= 28 and z >= 22:
        return TER + 6                     # the terraces climb west, as south-west of the tip
    if x >= 26 and z >= 17 and (x, z) not in VILLA:
        return TER + 3
    return TER


S = {c: s_of(*c) for c in CELLS}
# the deck over the tunnel at z >= 22: its walls are the tunnel walls; the track stays at y 2
ROOF = {(x, z) for x in range(9, 15) for z in range(22, D)}

p("# name: Monaco modular, section B: the Fairmont and the tunnel")
p("# Craft with Claude · © 2026 Nathan Verrill · github.com/nathanverrill/craft-with-claude · MIT License ·")
p("# Not affiliated with, endorsed by or supported by Anthropic, Microsoft or Mojang. Not a LEGO product.")
p("# source: box 2232 63 10958 2330 163 11040")
p("# world: world-v10")
p("# directed by: Nathan Verrill")
p("# designed by: kobe (Rok Žgalin Kobe's technique); ground and sea by Wayne R. Tyler's technique")
p("#   (tyler-terrain: hollow platforms, water one plate below the quay)")
p("# budget: PARTS=1000  TOL=900..1100  COLOURS<=12  SIZE=32 x 32 studs")
p("# scale 1:250 as the hairpin set (1 stud = 2 m, 1 plate = 0.8 m). Plan: monaco_modular_plan.md.")
p("# Seam: the hairpin set's back edge. Track x 10..13 at y 2 inside the tunnel, black walls x 9, 14;")
p("#   hotel x 6..23, podium top 11, eight storeys of 4 plates, roof tiles at 44; terrace x 24..31 top 13.")
p("# The track leaves the back edge at the same x 10..13, y 2, for a later tunnel-exit section.")
p("")
p("# --- pass 1: base, two crossed plate layers")
m.place(CELLS, "plate", "Dark Bluish Gray", 0)
m.place(CELLS, "plate", "Dark Bluish Gray", 1, flip=True)

p("# --- pass 2: the sea and the quay")
sea_patch = {(x, z) for x in (1, 2) for z in range(10, 16)} | {(x, z) for x in (2, 3) for z in range(24, 30)}
m.place(SEA - sea_patch, "tile", "Blue", LOW)
m.place(sea_patch, "plate", "Blue", LOW)
quay = {c for c in CELLS if S[c] == LOW + 3}
m.place({(5, z) for z in range(D)}, "plate", "Tan", LOW)

p("# --- pass 3: the tunnel: track, black walls the full depth, roof deck where the hotel ends")
m.place(TUNNEL, "tile", "Dark Bluish Gray", LOW)
for k, y in enumerate((2, 5, 8)):
    m.place(TWALL, "brick", "Black", y, flip=k % 2 == 1)
m.place(ROOF, "plate", "Black", 11, flip=True)

p("# --- pass 4: the terrace west of the hotel and the garden over the tunnel (hollow)")
terr = {c: s for c, s in S.items() if s and s > LOW and c not in ROOF}
terrain(m, terr, lambda x, y, z: "Tan" if y % 9 == 5 else "Dark Tan",
        columns={(x, z) for (x, z) in terr if x % 6 in (2, 3) and z % 6 in (2, 3)})
# garden on the tunnel roof: plates at 12 over the black deck
TREES = [(16, 25), (20, 28), (17, 30), (27, 2), (25, 19), (29, 24), (25, 28), (7, 25), (7, 30), (29, 28), (30, 26),
         (28, 19), (30, 30), (21, 23), (15, 29)]
tc = {(x, z) for x, z, in TREES}
lvl = {c for c, s in terr.items() if s == TER} | ROOF
for s_ in (TER + 3, TER + 6):
    up = {c for c, s in terr.items() if s == s_}
    m.place({c for c in up if c[0] == 26 or c[1] == 17}, "plate", "Tan", s_)
    m.place({c for c in up if not (c[0] == 26 or c[1] == 17)}, "plate", "Green", s_, flip=True)
roads = {(x, z) for x in range(24, 32) for z in range(18, 22)} | {(24, z) for z in range(D)}
m.place({c for c in lvl if c not in VILLA and c in roads}, "plate", "Tan", TER)
m.place({c for c in lvl if c not in VILLA and c not in roads}, "plate", "Green", TER)
m.place(quay, "plate", "Tan", LOW + 3)

p("# --- pass 5: the Fairmont's south wing: podium, then storeys of white slab over a black band")
x0, x1, z0, z1 = 6, 23, 0, 21
ring = {(x, z) for (x, z) in HOTEL if x in (x0, x1) or z == z1} - TUNNEL
pod = ring | {(x, z) for (x, z) in TWALL if (x, z) in HOTEL}


def podium(layer):
    def f(x, z):
        if x in (9, 14) and z < z1:
            return "Black"
        if layer == 2:
            return "White"
        if x in (x0, x1):
            return "White" if (z + 3) % 4 == 0 else "Black"
        return "White" if (x - x0) % 4 == 0 else "Black"
    return f


for k, y in enumerate((2, 5, 8)):
    m.facade({c for c in pod if c not in TWALL}, y, podium(k), flip=k % 2 == 1)
# the tunnel's far portal in the podium's back face: a black lintel over the track
m.place({(x, z1) for x in range(10, 14)}, "brick", "Black", 8)
cols = {(x, z) for x in (17, 18) for z in (8, 9)}
for k, y in enumerate((2, 5, 8)):
    m.place(cols, "brick", "White", y, flip=k % 2 == 1)
m.place(HOTEL, "plate", "White", 11)
ix0, ix1, iz1 = 7, 22, 20
band = {(x, z) for x in range(ix0, ix1 + 1) for z in range(0, iz1 + 1) if x in (ix0, ix1) or z == iz1}


def band_colour(x, z):
    if x in (ix0, ix1) and z == iz1:
        return "White"
    if x in (ix0, ix1):
        return "White" if (z + 3) % 4 == 0 else "Black"
    return "White" if (x - ix0) % 4 == 0 else "Black"


for s in range(8):
    yb = 12 + 4 * s
    m.facade(band, yb, band_colour, flip=s % 2 == 1)
    m.place(HOTEL, "plate", "White", yb + 3, flip=s % 2 == 0)

# planted balconies: the slab's edge studs left by the inset band carry a green box every other stud
for s in range(7):
    yb = 12 + 4 * s
    boxes = [(x0, z) for z in range(0, 21, 2)] + [(x1, z) for z in range(1, 21, 2)] + \
            [(x, z1) for x in range(x0 + 1 + s % 2, x1, 3)]
    for x, z in boxes:
        p(f"part plate 1x1 round {'Green' if (x + z + s) % 3 else 'Bright Green'} {x} {yb + 4} {z}")

p("# --- pass 6: the roof: the oval light well (lit), grey rim, plant boxes, white tiles")
top = 44
well = {(x, z) for (x, z) in HOTEL if ((x + .5 - 15) / 5.2) ** 2 + ((z + .5 - 10) / 3.6) ** 2 <= 1}
rim = {(x, z) for (x, z) in HOTEL - well
       if any(((x + dx + .5 - 15) / 5.2) ** 2 + ((z + dz + .5 - 10) / 3.6) ** 2 <= 1
              for dx in (-1, 0, 1) for dz in (-1, 0, 1))}
vents = [(8, 2), (8, 18), (21, 2), (12, 19), (18, 1)]
m.place(well, "tile", "Trans-Yellow", top)
m.place(rim, "tile", "Light Bluish Gray", top)
for x, z in vents:
    p(f"part brick 1x1 round Dark Bluish Gray {x} {top} {z}")
    p(f"part plate 1x1 round Green {x} {top + 3} {z}")
plant = {(x, z) for x in range(17, 23) for z in range(15, 21)}
pr = {(x, z) for (x, z) in plant if x in (17, 22) or z in (15, 20)}
m.place(pr, "brick", "Light Bluish Gray", top)
m.place(pr, "brick", "Light Bluish Gray", top + 3, flip=True)
m.place(plant, "plate", "Light Bluish Gray", top + 6)
m.place(plant, "tile", "Light Bluish Gray", top + 7, flip=True)
m.place(plant - pr, "plate", "White", top)
m.place(HOTEL - well - rim - set(vents) - plant, "tile", "White", top)

p("# --- pass 7: a sandstone block on the terrace, three storeys")
vx0, vx1, vz0, vz1 = 25, 30, 6, 15
vring = {(x, z) for (x, z) in VILLA if x in (vx0, vx1) or z in (vz0, vz1)}


def villa(x, z):
    if x in (vx0, vx1) and z in (vz0, vz1):
        return "Tan"
    if x in (vx0, vx1):
        return "Dark Orange" if (z - vz0) % 3 == 1 else "Tan"
    return "Dark Orange" if (x - vx0) % 3 == 1 else "Tan"


for k in range(3):
    yb = TER + 4 * k
    m.facade(vring, yb - 0, villa, flip=k % 2 == 1)
    m.place(VILLA, "plate", "Tan", yb + 3, flip=k % 2 == 0)
m.place(VILLA, "tile", "Dark Tan", TER + 12)

p("# --- pass 8: palms and pines, lamps, a yacht off the quay")
for i, (x, z) in enumerate(TREES):
    s = S[(x, z)] if S[(x, z)] else TER
    (palm if i % 2 == 0 else pine)(m, x, z, s)
for x, z in [(6, 23), (6, 28)]:
    p(f"part brick 1x1 round Black {x} {LOW + 4} {z}")
    p(f"part plate 1x1 round White {x} {LOW + 7} {z}")
for x, z in [(24, 3), (24, 9), (24, 15), (24, 25), (24, 30)]:
    p(f"part brick 1x1 round Black {x} {TER + 1} {z}")
    p(f"part brick 1x1 round Black {x} {TER + 4} {z}")
    p(f"part plate 1x1 round White {x} {TER + 7} {z}")
for bx, bz in ((1, 10), (2, 24)):
  p(f"part plate 2x6 White {bx} {LOW + 1} {bz} left")
  p(f"part plate 1x3 White {bx} {LOW + 2} {bz + 1} left")
  p(f"part tile 1x2 Black {bx} {LOW + 3} {bz + 1} left")
  p(f"part tile 1x2 White {bx + 1} {LOW + 2} {bz + 1} left")

p("# --- pass 9: joints to the hairpin set (LEGO Modular Buildings style)")
p("extra 3700 Black 2  # Technic brick 1x2 with hole, in the tunnel walls at (9,5,0) and (14,5,0); pins into the hairpin set's tunnel walls")
p("extra 3700 Dark Tan 2  # Technic brick 1x2 with hole in the terrace wall at (26,5,0) and (30,5,0)")
p("extra 2780 Black 4  # Technic pin with friction, one per joint above")

m.write(str(Path(__file__).resolve().parent / "monaco_tunnel_kobe.brick"))
print(m.parts(), "parts")
