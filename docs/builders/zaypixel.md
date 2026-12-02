# Build techniques - studied from Zaypixel

Notes from 7 tutorials by Zaypixel (YouTube
[@Zaypixel](https://www.youtube.com/@Zaypixel), 2.1M subscribers; the
Japanese House that Lomby credits is theirs). Read on 2026-11-04 **from
video frames, not captions**: the tutorials have no narration, only
music, so the source is what is on screen. That is three kinds of
evidence, and each note says which:

- **List**: the materials screen at the start of each tutorial (block
  names and counts, copied as shown).
- **On-screen**: the short step captions and measurement overlays burned
  into the video (paraphrased here).
- **Inferred**: read from the picture. Block identifications from the
  picture alone are marked [?].

Frames were sampled every 12-34 s plus the first 80 s, so short steps
between samples are missing. Zaypixel plays Java (1.20.1 to 1.21.7 in
these videos) with the BSL shader, Vanilla Tweaks, Jerm's Better Leaves
and Crops 3D. The shader warms and saturates every colour (light blue
terracotta reads lavender, sandstone reads cream), and Better Leaves
makes leaf blocks look bushy; a look that depends on either is flagged
**[pack]**. Each technique carries its video id (`youtu.be/<id>`).

Videos read:

| id | title | date | Java |
|---|---|---|---|
| oq8x9km8wRA | How to build a Japanese House | 2023-10 | 1.20.1 |
| b9I_SGcpkts | How to Build a Japanese House | 2021-04 | - |
| WFTQwTj0DCI | How to Build the Coziest Survival Cottage | 2025-06 | 1.21.4 |
| -xgXcRp_tTo | How to build a Cherry Blossom Survival House | 2023-06 | - |
| YMWB_lZEx5E | How to Build a Cozy Rustic Cottage | 2025-09 | 1.21.7 |
| M2YhHihq3b8 | How to Build an Aesthetic Cottage | 2021-03 | - |
| 2tw68Loxudg | 5 Simple Path Designs | 2021-04 | - |

## Principles

- **Small, finished, complete.** Every video is one house of about 10
  to 20 blocks a side, taken from bare grass to furnished interior
  and garden. The finish (garden, path, lamps, flowers) gets as much
  screen time as the structure (all videos, inferred).
- **Show the material list first, then a plan.** Each tutorial opens on
  a counted material list ("the quantity of some materials may vary
  slightly"), then a top-down outline of the plan (on-screen, all).
- **Measure out loud.** Key lengths are overlaid as numbers: column
  heights (4, 5, 6), plan lengths (17, 4, 3), gable widths (7, 5),
  fence runs (5, 4) (on-screen, -xgXcRp_tTo, WFTQwTj0DCI,
  b9I_SGcpkts, YMWB_lZEx5E, oq8x9km8wRA).
- **Frame first, fill second.** Corner and mid-wall columns go up as
  logs, are tied by a beam at a set height, and walls fill between
  them; the structure always reads as posts plus panels (on-screen
  "connect the columns at the sixth block high", WFTQwTj0DCI; inferred,
  all houses).
- **Roof edges first.** The verge and eave line is laid in a darker
  stair before the roof surface is filled (on-screen "start with the
  edges", oq8x9km8wRA; inferred b9I_SGcpkts, WFTQwTj0DCI, YMWB_lZEx5E).
- **One accent colour against a calm body.** Red pillars on white
  plaster; a pink cherry upper floor on gray stone; teal shutters on a
  pale wall; a green moss roof on warm wood (inferred, all).
- **Gardens are asymmetrical and organic**; the house is regular, the
  garden is not (on-screen, oq8x9km8wRA).
- **Interiors are for looking at.** "More decorative than practical",
  adapt for survival (on-screen, oq8x9km8wRA).

## Plans and frames

- **Colour-coded layout.** The plan is marked on the grass with a
  legend: walls in one colour, columns in another, and gaps (doors) in
  a third. Columns sit at the corners and every three to four blocks
  along the wall (on-screen legend "walls / columns / gap",
  -xgXcRp_tTo).
- **Outline in the floor block.** A one-block outline of the floor plan
  in the floor's own wood, then filled; a part to stay lower is filled
  with slabs (on-screen "use slab to fill this part", b9I_SGcpkts).
  The plans are an L or a main block with a smaller wing: 17 long with
  3- and 4-block offsets in b9I_SGcpkts (on-screen).
- **Raised floor.** Japanese houses sit one to two blocks up on a
  foundation (cobblestone, oq8x9km8wRA) or on dark oak logs at the
  corners (b9I_SGcpkts). The floor runs two rows past the walls and
  ends in a row of slabs, making the veranda edge (on-screen,
  oq8x9km8wRA).
- **Column heights**: 4 for a cherry house's ground floor (-xgXcRp_tTo),
  5 for a cottage wall and a gate post (YMWB_lZEx5E, oq8x9km8wRA), 6
  for a two-storey cottage, beam at the sixth block (WFTQwTj0DCI)
  (on-screen).
- **Two storeys by material.** Ground floor stone (stone bricks, mossy
  stone bricks), upper floor a light material (stripped cherry log,
  pale oak planks) inside the same log frame; the floor between is a
  plank layer and the balcony uses slabs instead (on-screen "cover this
  area with planks to separate the floors", "use slab instead of
  planks on the balcony", -xgXcRp_tTo).
- **Stepped gables.** Gable ends are built as stacked blocks narrowing
  in steps (7 wide, then 5, then 3 in b9I_SGcpkts, on-screen widths);
  the roof stairs then cover the steps (inferred, all houses).

## Japanese house kit

### Palette A: white plaster and red pillars (oq8x9km8wRA)

From the list, largest counts first: spruce planks 330, mushroom stem
432, deepslate tile slab 263, spruce trapdoor 173, deepslate tile
stairs 149, deepslate tiles 135, spruce slab 117, stripped spruce log
86, stripped mangrove log 82, brown banner 76, tuff 74, gravel 65,
dark oak fence gate 64, dark oak trapdoor 63, dark oak fence 57, dead
brain coral block 56, stone 36, black banner 31, note block 22.

| Part | Blocks |
|---|---|
| Walls | mushroom stem (flat white plaster) |
| Pillars | stripped mangrove log (red), full height at every corner and opening |
| Foundation | cobblestone, two or three high; tuff and cobblestone wall base |
| Floor and veranda | spruce planks, spruce slab edge, spruce stairs as steps; dark oak log posts under the veranda |
| Roof | deepslate tiles, tile stairs and slabs; spruce or dark oak beams in the gable [?] |
| Screens and doors | brown banners on spruce trapdoors |
| Lattice panels | black banners on the parapet and beside the gate |
| Courtyard | gravel, stone, tuff, dead brain coral block [?], mossy cobblestone |

- **Shoji from banners.** A brown banner with a white paly and a brown
  fess reads as a paper screen with wooden bars; placed on spruce
  trapdoors it makes sliding doors and window screens (on-screen loom
  recipe, oq8x9km8wRA).
- **Ornamental lattice from banners.** A black banner with light gray
  paly, black field masoned, white bordure indented, black bordure and
  black fess gives a dark fretwork panel (on-screen loom recipe,
  oq8x9km8wRA). Used on the veranda parapet and on the gate posts.
- **Red pillar bases.** Each red pillar stands on a red patterned block
  under a dark band [?]; the inventory at that step held red banners,
  so it may be a banner pattern on a block (inferred, oq8x9km8wRA).
- **Rafter tails.** A row of dark blocks one apart under every eave,
  like rafter ends: dark oak fence or trapdoor [?] (inferred,
  oq8x9km8wRA).
- **Two-tier roof.** A main gable roof over the two-storey core and a
  lower skirt roof (hisashi) around the ground floor, both in
  deepslate tiles with the corners kicked up one block (inferred,
  oq8x9km8wRA).
- **Gate.** Two red pillars, 5 tall (on-screen), on red bases, under a
  short tiled roof; a low plaster wall on a cobblestone base runs off
  either side, with dark oak fence infill (on-screen measure 6 for the
  wall run; inferred layout, oq8x9km8wRA).
- **Pond and waterfall** in the courtyard: stone and stone stairs
  stepping down as a waterfall, a mossy cobblestone rim, lily pads,
  kelp and seagrass, cod and salmon (list; inferred, oq8x9km8wRA).

### Palette B: sandstone and teal roof (b9I_SGcpkts)

From the list: dark oak slab 172, smooth sandstone 133, spruce planks
158, stripped dark oak log 124, spruce trapdoor 121, dark prismarine
stairs 115, acacia trapdoor 94, dark oak planks 69, podzol 67, dark
prismarine slab 67, jungle leaves 64, seagrass 64, dark prismarine 40,
dark oak fence gate 40, orange stained glass 18, lime terracotta 15,
banner 14.

| Part | Blocks |
|---|---|
| Frame | stripped dark oak log corners and posts |
| Walls | smooth sandstone (plaster), dark oak planks low |
| Screens | acacia trapdoors set open in a grid, against dark wood |
| Roof | dark prismarine stairs and slabs, dark oak stair verge, dark oak ridge |
| Veranda posts | smooth sandstone on a dark oak log on chiseled stone bricks |
| Floor mats | lime terracotta [?] inside (tatami green) |

- **Shoji from trapdoors.** Acacia trapdoors, flipped open against a
  dark wall, make an orange lattice; with orange stained glass behind
  they glow (inferred, b9I_SGcpkts).
- **Round window.** A circle cut in the sandstone wall with stairs
  around its rim (inferred, b9I_SGcpkts).
- **Roof.** Dark oak stairs first along both verges and the ridge, the
  dark prismarine stair surface filled between, and the verges kicked
  up at the eave (inferred, b9I_SGcpkts).
- **Banners.** White banners with a red roundel and red indented
  borders at top and bottom hang from posts (inferred, b9I_SGcpkts).
- **Sunken hearth.** A one-deep pit in the floor lined with stone
  [?] (inferred, b9I_SGcpkts).
- **Site.** Built on a lakeshore in a bamboo jungle (on-screen "find a
  cool spot on the lakeshore"); the rock garden sits in shallow water
  beside it (inferred).

### Japanese path and gate (2tw68Loxudg)

- A path sunk one block below the grass, paved in stone bricks with
  chiseled stone bricks and cobblestone set in (list; inferred).
- **Lamps.** A redstone lamp boxed in spruce trapdoors on a dark oak
  log, lit from below by a redstone torch [pack: the lamp face reads
  as a paper lantern] (list; inferred).
- **Torii.** Red nether brick wall posts on dark prismarine bases, a
  red nether brick lintel of stairs and slabs, and a dark prismarine
  slab band under it; lanterns hang from the lintel (list; inferred).
- Bamboo and jungle leaves crowd the edges (list).

## Cottage kit

### Palette C: pale timber and lavender roof (WFTQwTj0DCI)

From the list: pale oak planks 558, spruce planks 364, light blue
terracotta 327, spruce stairs 233, stripped spruce log 175, moss block
142, spruce trapdoor 69, granite 66, stone bricks 66, mossy stone
bricks 35, bricks 35, moss carpet 35, coarse dirt 30, podzol 26,
weathered copper trapdoor 24, yellow glazed terracotta 20, pale oak
fence 19.

| Part | Blocks |
|---|---|
| Plinth | stone bricks and mossy stone bricks |
| Frame | stripped spruce logs, 6 tall, beam at the sixth block |
| Walls | pale oak planks |
| Roof | light blue terracotta in stepped rows [pack: reads lavender]; spruce stair verge; moss block on the top two rows |
| Shutters | weathered copper trapdoors |
| Chimney | bricks or granite [?] up the gable end |
| Gable window | pink and lime glass around a yellow glazed terracotta centre: a flower |

- **Moss creeping down the roof.** The top two rows are moss block, and
  moss reaches down into the terracotta in irregular tongues (inferred,
  WFTQwTj0DCI).
- **Arched window heads.** Spruce stairs and slabs stepped over each
  window to make a rounded head (inferred, WFTQwTj0DCI).
- **Roof gaps.** Where the roof stairs leave holes inside the upper
  floor, fill them with terracotta (on-screen, WFTQwTj0DCI).
- **Flower beds.** Coarse dirt or podzol beds against the wall, edged
  with granite slabs and stone bricks, holding sunflowers, lilacs and
  peonies; a slab window box under each window (inferred,
  WFTQwTj0DCI).

### Palette D: rustic log cabin with a moss roof (YMWB_lZEx5E)

From the list: dark oak stairs 93, stripped oak log 88, oak planks 50,
moss carpet 42, moss block 40, dark oak slab 33, oak log 30, coarse
dirt 29, green wool 25, oak fence 25, packed mud 19, spruce log 17,
tuff 14, oak leaves 14, resin clump 13, bricks 13, mossy cobblestone 11.

- **Wall texture.** Stripped oak log walls, 5 tall (on-screen), with
  patches of logs turned on their side so the grain runs across; oak
  log columns at the corners; a mossy cobblestone and tuff plinth
  (list; inferred).
- **Moss roof.** Dark oak stairs for the verge and eaves, the surface
  in green wool and moss block in stepped rows, moss carpet along the
  ridge (list; inferred).
- **Chimney.** Bricks, three wide at the foot and narrowing to one,
  topped with copper trapdoors [?] and a campfire (inferred).
- **Over the door.** Oak leaves draped over the entrance with resin
  clumps in them as berries [pack: Better Leaves] (list; inferred).
- **Garden.** Oak fence runs with zigzag corners (on-screen 5 and 4),
  farmland plots, a coarse dirt and packed mud path (inferred).

### Palette E: cherry upper floor on stone (-xgXcRp_tTo)

From the list: oak planks 139, stripped spruce log 137, stripped
cherry log 135, cherry slab 114, cherry planks 108, stone bricks 99,
stone brick slab 85, spruce trapdoor 68, mossy stone bricks 44, cherry
trapdoor 41.

- Ground floor stone bricks and mossy stone bricks between stripped
  spruce log columns 4 tall; upper floor stripped cherry log walls;
  windows recessed with cherry planks around them (list; on-screen;
  inferred).
- Roof in cherry stairs with a stone brick stair and slab edge (inferred
  [?]); a stone brick chimney with a campfire on top (inferred).
- Balcony on log posts, slab floor, a planter of moss and azalea on a
  trapdoor under the windows (inferred).

### Palette F: olive cottage (M2YhHihq3b8)

Lime terracotta walls (135 on the list) in a pale log frame [?], a
roof of brick stairs edged with mossy stone brick stairs [?], a
cobblestone and mossy cobblestone plinth, ladders up the columns as
texture, and oak leaf hedges along the front (list page 1 was not in
the sampled frames; inferred).

## Paths and gardens (2tw68Loxudg and the houses)

- **Mark first.** Mark the path's line with a shovel (grass path)
  before choosing blocks (on-screen, 2tw68Loxudg).
- **Forest path.** Coarse dirt, podzol and grass block placed at random
  along the marked line, edged with cobblestone and mossy cobblestone
  blocks and slabs, sweet berry bushes beside it (on-screen "randomly
  distributed"; inferred).
- **Light the path last.** Lanterns on the edging blocks (on-screen
  "and finally light up the pathway").
- **Brick path.** Bricks with a few stone bricks set in, brick wall
  posts with spruce fences, ruined low brick walls with rose bushes
  (inferred, 2tw68Loxudg).
- **Desert path.** A coarse, terracotta-toned strip lined with broken
  sandstone walls and a lone tree (inferred, 2tw68Loxudg).
- Paths widen at the door and narrow away from it; dirt paths
  (podzol, coarse dirt, packed mud) run to every house (inferred,
  b9I_SGcpkts, YMWB_lZEx5E, WFTQwTj0DCI).
- **Rock garden in water.** Stone, cobblestone, mossy cobblestone and
  andesite blocks and walls of different heights in a shallow pond,
  with lily pads, sea pickles, coral fans and fish (list; inferred,
  b9I_SGcpkts).
- Flowers in clumps of one colour, not mixed singly (inferred, all).

## Interiors (oq8x9km8wRA, b9I_SGcpkts, WFTQwTj0DCI)

- Ceiling beams of spruce or dark oak across a dark plank ceiling
  (inferred).
- **Paper lamps.** An ochre froglight hung on a chain with signs on its
  faces; the signs carry pasted text symbols to look like a lattice
  (on-screen "copy and paste these text symbols 4x into each sign",
  oq8x9km8wRA). This depends on text on signs.
- A floor lamp of stacked froglights on a bamboo stem (inferred).
- Sofas from quartz stairs and slabs with banners as cushions;
  cabinets and fridge doors from banners (on-screen "make 6 for the
  cabinets and 1 for each fridge door", oq8x9km8wRA).
- Floating shelves of spruce trapdoors with flower pots and candles;
  paintings and item frames on the walls (inferred).
- Tatami-green carpet or lime blocks, red carpet rugs (inferred,
  b9I_SGcpkts).
- Entities used: armor stands, item frames, paintings (lists).

## Tools

Java vanilla in survival-style builds; Replay Mod for cinematics; BSL
shader (Complementary in older videos [?]); Vanilla Tweaks, Jerm's
Better Leaves, Crops 3D, Better Cats. Scaffolding to reach high work.
Downloads are sold on Patreon. Zaypixel's descriptions note English is
not their first language.
