Craft with Claude · © 2026 Nathan Verrill · github.com/nathanverrill/craft-with-claude · MIT License · Not affiliated with, endorsed by or supported by Anthropic, Microsoft or Mojang. Not a LEGO product.

# Monaco from the helicopter: a modular LEGO set

The view is `app/out/monaco_heli_4.png`: the helicopter over the sea south-east of the Fairmont,
looking north-west. The Grand Hotel (Fairmont) hairpin is in the middle, the descent from
Mirabeau comes down to it, the wooded hill stands behind, the hotel blocks and the tall tower are on the right,
and Portier and the track run down to the tunnel.

Designed by kobe (Rok Žgalin Kobe's technique). Ground, sea and woods use Wayne R. Tyler's
`tyler-places` and `tyler-terrain` (a plate for each contour, hollow platforms, groves as canopy).
Source: world-v10, Monaco (1 block = 1 m), read with `bridge column`.

## The grid

- Scale 1:250, as the existing hairpin set: 1 stud = 2 m, 1 plate = 0.8 m. One scale throughout.
- **Frame: the hairpin set's own.** The viewer stands at Portier looking south. x runs to the right
  (west), z away (south), and y is in plates from the table. Every section is placed by its
  front-left corner in hairpin-set studs.
- Footprints are multiples of 16 studs. The one exception is the middle row: it is 40 deep,
  because the hairpin set (built first) is 48 x 40. Sections in that row take its 40.
- Heights: a cell's surface part sits at plate y = s, so its top is at s + 1. Terrain is hollow:
  brick courses at y 2, 5, 8 ..., a deck plate on the top course, and plates up to the surface.
  Every section has two crossed base layers at y 0 and 1.

```
            x: 0        16        32        48        64        80
   z -32    .   T (opt) .    A: Mirabeau (front part)         .
   z   0    H: hairpin set (existing, 48 x 40)  |  A: wooded hill (leg)
   z  40    B: Fairmont + tunnel |  (W: terraces, later)
   z  72
```

| section | file | hairpin-set box (studs) | world box (x y z .. x y z) | covers | PARTS | status |
|---|---|---|---|---|---|---|
| H | `monaco_hairpin_kobe.brick` | x 0..47, z 0..39 | 2165 63 10847 .. 2292 163 10974 (compressed) | the hairpin, the Mirabeau Bas ramp, Portier, the tunnel mouth under the hotel | 1,500 (1,450 built) | existing, unchanged |
| A | `monaco_mirabeau_kobe.brick` | an L: x 32..79 z -32..-1, plus x 48..79 z 0..39 | 2140 63 10840 .. 2232 163 10995 | the top of the descent, the Mirabeau bend, the forecourt and white block, the wooded hill and the cream block in it | 1,400 (1,425 built) | built |
| B | `monaco_tunnel_kobe.brick` | x 0..31, z 40..71 | 2232 63 10958 .. 2330 163 11040 | the rest of the Fairmont over the tunnel (the oval light well on its roof, planted balconies), the tunnel bore, the quay and sea, the terraces south-west of the tip | 1,000 (996 built) | built |
| T | (later) | x 16..31, z -32..-1 | 2200 63 10815 .. 2225 170 10875 | the tall tower north-east of Mirabeau, about 100 m (125 plates, 40 cm) | about 800 | **optional backdrop** |
| W | (later) | x 32..47, z 40..71 | 2190 63 10975 .. 2232 120 11010 | the terraced gardens and wood below the hairpin tip | about 1,000 | optional |
| C | (later) | x 48..63, z -64..-33 | north of 10840 | the climb toward the Casino; the track arrives from A's front edge | about 1,200 | later |

### The existing set sets the plan

The hairpin set **already holds Portier and the tunnel mouth**. They are compressed: the ramp leg
comes down to the "Portier apex" at (25, 6), runs a short straight along z 6, and turns into the
tunnel under the hotel at x 10..13. Section B therefore does not repeat them. It carries on behind
the hairpin set: the tunnel and the Fairmont's seaward wing, which make the foreground of the
helicopter view (the big roof with the lit oval). A true-size Portier, with the 75 m straight to
the mouth, would need the hairpin set's front-left rebuilt. That is noted as a possible change,
not done.

In the world the tunnel's north portal is at x 2290..2305, z 10959 and the Fairmont stands on it,
from z 10960 southward. Mirabeau Haute is the bend at x 2175..2210, z 10870..10900, and the
hairpin tip is at x 2241, z 10977. The descent there drops about 2 m from Mirabeau to the hairpin
set's edge and about 5 m more to the tip.

## The seams

A track that crosses a seam does so at a fixed stud position, square to the edge: **4 studs of
asphalt** (Dark Bluish Gray tiles) with **one stud each side**. Where the hairpin set has armco,
that stud is a verge with a Light Bluish Gray armco tile on it; in the tunnel it is the black
tunnel wall. Red-and-white kerbs start inside a section and never sit on a seam.

### Height ledger (top of the surface, in plates; the seam cells are equal on both sides)

| seam | span (hairpin-set studs) | top | what meets |
|---|---|---|---|
| H front / A | x 32..33 | 13 | island garden, armco tile at x 33 (top 14) |
| H front / A | **x 34..37** | **13** | **track** (the descent) |
| H front / A | x 38 | 13 (+1 armco tile) | verge |
| H front / A | x 39..47 | 13 | garden |
| H front / T | x 16..28 | 3 | Portier forecourt and promenade (T steps up from here) |
| H front / T | x 29..31 | 13 | terrace (its Tan/Dark Tan face shows until T is built) |
| H right / A leg | z 0..39 (H x 47 / A local x 16) | 13 | garden, all along |
| H back / B | x 0..4 | 3 | sea (Blue tiles at y 2) |
| H back / B | x 5 | 3 | quay |
| H back / B | x 6..23 | 45 roof | Fairmont: podium to 11, eight storeys of 4 plates, roof tiles at 44 |
| H back / B | **x 10..13** | **3**, inside the tunnel | **track**, black walls x 9 and 14, y 2..10 |
| H back / B | x 24..31 | 13 | terrace |
| A front edge / C | x 45..48 (A local 13..16) | **15** | **track** leaving toward the Casino, verges x 44 and 49 |
| A left edge / T | z -32..-1 | 13 (z -10..-1), 14 (z -21..-11), 15 (z -32..-22) | paving beside the track |
| B back edge / later | x 10..13 | 3, inside the tunnel | **track**, black walls x 9 and 14 |
| B right / W | z 40..71 | 13 (z 40..56), 16 (z 57..61), 19 (z 62..71) | terraces |

### Joints

The joints work like LEGO Modular Buildings. Along each seam, two or more 1 x 2 Technic bricks with
a hole (3700) sit in the lowest wall course (y 2 to 5) on both sides, facing each other, and a
friction pin (2780) goes through each pair. Each new section lists its half as `extra` lines. The
**hairpin set needs the matching 3700s** swapped for the plain bricks of its terrace wall (front
edge at x 32 and 40, right edge at z 8 and 30) and at the back edge for its tunnel walls (x 9 and 14) and its terrace wall (x 26 and 30).
That change is in its parts list, not its shape. It is not yet made in `monaco_hairpin_kobe.brick`.

## Budgets and ledger

| section | budget | built | lots | colours | largest units |
|---|---|---|---|---|---|
| H | 1,500 | 1,450 | 106 | 12 | the hotel's storeys (8), the terrace |
| A | 1,400 (1,260..1,540) | 1,425 | 110 | 11 | hollow terrain 673, the white block 181, the woods 223 (42 clumps of 5), the surface 148, the cream block 96 |
| B | 1,000 (900..1,100) | 996 | 111 | 12 | the Fairmont about 450 (podium, 8 storeys, planted balconies), the roof with its light well about 110, the terrain and gardens about 160, the sandstone block 71 |
| T | about 800 | | | | the tower: a storey ring of about 20 parts, times 30 |

A full set of H, A and B is 3,871 parts on about 0.7 m x 0.9 m. With T and W it is about 5,700.

## Ranked features (kobe-landmarks)

1. The signature features: the hairpin's 180-degree turn and its two legs, the white Fairmont over
   the dark tunnel, and the descent from Mirabeau coming down past the wooded hill.
2. The supporting features: the red-and-white kerbs at the bends, the armco, the oval light well
   on the Fairmont's roof, the planted balconies, the sea and quay, and the white and cream
   blocks.
3. The optional features: the tall tower (T), the cars, the lamps, the yachts, and the plant room
   on the roof.

Left out: people (at 1:250 a minifigure would be a giant), the grandstands and fences (they date
the place), and the inside of the tunnel (it is dark, and the black walls show that).
