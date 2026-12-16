---
# Provenance, kept out of what the model reads: A study of the published videos of the YouTube channel Tiny Brick City; not written by its creator, not speaking for them, and not affiliated with or endorsed by them or the LEGO Group.
name: tinybrick-microscale
description: Use when a LEGO building or big model is shrunk to microscale on a fixed footprint - choosing the plot, height, reduction factor and part budget - and when deciding how each feature is rendered at micro or dropped - walls and depth, pillars, windows, doors, roofs, step gables and domes, signs, statues and ornament, texture, and the people, lamps, trees and cars that set the scale.
research:
  - docs/lego/tinybrick.md
---

# Microscale on a fixed footprint

Units: studs across, plates up; a brick is 3 plates. **F** is the
footprint in studs (the plot is F x F, or F wide by D deep). The source
gives F = 8 as its standard and 16 x 16 for landmarks and squares; every
other number below is a working value, labelled so, chosen to fit those.

## The plot and the budget

| plot (F) | use | working height | working part budget |
|---|---|---|---|
| 6 x 6 | the smallest; buildings come out too similar and flat, little room for detail | 12-18 plates | 60-150 |
| 8 x 8 | the standard: one town building, a micro version of one Modular | 15-24 plates (a small church on 8 x 8 is 16) | 100-250 |
| 10 x 10, 12 x 12 | a wider plot some micro cities use; a building that holds something of fixed size (a vehicle bay) | 18-30 plates | 150-350 |
| 16 x 16 | a landmark or public space that must hold its own beside 8 x 8 houses: a church, a square | 24-40 plates | 300-700 |

- **Reduction factor.** From a model: factor = original width in studs
  / F (a 32-stud Modular to 8 is 4). Divide heights by the same factor,
  then round to whole floors. From a real building: scale = real width
  / (F x 8 mm) (a 20 m front on 8 studs is about 1:310). Say the factor
  or scale.
- **Floors.** Working floor height 4 to 6 plates: a 3-plate window
  course plus one or two plates of floor band. Three floors in the
  height of the street is usual; two reads as a smaller building, four
  as compressed (smaller windows). Round to the floor count the street
  already uses (`tinybrick-fit`).
- **Too tall for the plot**: if a building would stand twice the height
  of its neighbours, remove repeated floors, not the ground floor or the
  crown.
- **Too small beside its neighbours**: give it a bigger plot (double
  the footprint, all three dimensions doubled), not only more height.
  A design scaled up gets large flat walls: add depth and texture back.
- **Part budget.** Count with `python3 -m bridge lego`; the budget in
  the table is a working value for a solid micro building. Over budget:
  drop the lowest-ranked feature, merge small parts into long ones
  (`fill`), hollow the core. Under budget is fine.

## What goes at once

- **Interiors.** Micro buildings are structure inside; no rooms, no
  furniture, no hole under a dome to see into.
- **Mechanisms.** Revolving and hinged doors, opening roofs: an open
  doorway or a plain door instead.
- **Printed parts and lettering**, unless asked: a plain tile where the
  print would be.
- **Small repeated ornament** (statuettes, finials, carvings along a
  cornice): replace a row with two or three accents, or drop it.

## How each feature is rendered

Parts named are from the bridge's catalogue (`brick-model`). Parts the
real build would use but the catalogue lacks go in the file as `extra`
lines or in the report.

### Walls and depth

- A first micro facade is always flat. Give every front at least two
  planes: piers or a centre block forward, windows back.
- **Projecting centre.** If the original's centre bay projects, the whole
  bay projects in yours, top to bottom, one stud (or half a stud on
  jumpers). A part that projects in one storey and sits back in the next
  leaves stumps; avoid it.
- **One side forward.** A side or corner block one stud forward of the
  rest gives depth few micro buildings have.
- **Texture band.** The bottom course, or one floor, in a second shade
  of the wall colour or in short parts laid as masonry (1 x 1 and 1 x 2
  bricks, staggered). The same texture in two colours on two floors
  breaks the walls without making them busy. The real build may use
  masonry-profile bricks.

### Pillars and piers

- 1 x 1 round bricks stacked for round columns; 1 x 1 bricks for square
  piers. Set them half a stud forward on 1 x 2 jumper plates (they must
  stand on jumpers only) or a full stud forward on the base plate.
- A row of columns at micro: one column per two to three real ones
  (working), always an even rhythm and symmetrical about the door.
- Their tops end in the cornice plate; never leave a column ending in
  air.

### Windows

- One stud a window. A window is a 1 x 1 brick (3 plates) in Black,
  Trans-Clear or Trans-Light Blue set one stud back behind the wall's
  outer layer, or flush between piers that stand forward. A plate in the
  trim colour above as lintel, below as sill.
- A window too rare or too special to get: use the one common micro
  window for every opening of the building, not a mix.
- Shop fronts: a wide ground-floor opening of trans parts between two
  piers says "shop".
- **The great window.** Keep the one large window if it is a defining
  feature, with what frames it (bars, columns), even if the frame makes
  it look smaller: without it, something is missing.
- **Round and rose windows.** At micro a rose window takes over the
  facade. Keep it at most a quarter of the gable width (working), or use
  pointed or arched windows with a coloured part under them.
- Shutters, banners and balconies: a 1 x 1 plate or tile in a colour
  beside or below the window, only on the front.

### Doors and entrance

- An open doorway or a 1 x 2 brick set back in a door colour (Reddish
  Brown, Dark Brown). A door that will not fit its mechanism is left
  open.
- **Presence**: a wide entrance up two or three plate steps across the
  front, symmetrical facade, a tile "carpet" at the door. This makes an
  8 x 8 building of ordinary height read as important.

### Roofs, gables and domes

- **Pitched**: slope 45 2 x N along the ridge, or slope 30 (cheese)
  slopes for a low roof one stud deep.
- **Step gable**: the gable end built in courses that step in one stud
  a side every brick (or every 2 plates), with a 1 x 1 or 1 x 2 cap on
  each step.
- **Flat roof**: accurate for many apartment blocks but reads flat
  among pitched roofs: add a parapet brick, a roof box, a water tank or
  a fence.
- **Dome**: stacked rings narrowing (a 4 x 4 plate, a 2 x 2 plate, a
  1 x 1 round brick, a 1 x 1 round plate), or the real build's single
  dome part as an `extra`. A railing round it where the roof is wide
  enough.
- **A colour the roof needs and the parts lack** (sand green comes in
  few shapes): keep the colour on the main roof and build the fiddly
  bits in a common colour, or simplify the roof to the shapes that
  exist. A fragile roof is not acceptable for a model someone builds.
- **Spires and towers**: 1 x 1 round bricks stacked, a cone or a round
  plate at the top. A cross or clock carved in plates gives a flat
  tower depth.

### Signs and what the building is

- One element tells the use: a sign or emblem two to three studs wide
  (oversized is fine) above the door or on the front: a pretzel, an
  instrument, a currency sign, a cross. Make it a stand-out colour.
- Where a name would be printed, a plain tile in the sign colour.
- A building whose use cannot be shown at this scale (a library, an
  office) can stay anonymous.

### Statues, ornament and gold

- Size before colour. A statue or ornament the right size in the wrong
  colour beats the right colour too big or too small.
- A row of small ornaments: a few accents in the same colour along the
  roof line give the same feel.
- A small feature too fine to build (wings, carved figures): a stand-in
  part that has the same outline and also hides an awkward joint.
- Vary repeated decoration between floors (one motif on the first, a
  related one on the second) to avoid sameness.
- Gold is not in the bridge's colours: use Yellow or Bright Light Orange
  in the file and name gold for the real build.

### Life and scale references

These set the scale for anyone looking; size them together.

- **Person**: four 1 x 1 plates stacked: legs, torso, head (Tan or
  Nougat), and a 1 x 1 tile or round plate as hair or hat. Colour gives
  the character.
- **Lamp**: about twice a person (8 plates) and at least one floor: a
  1 x 1 round brick or plate stack, a plate at the top as the light, a
  round plate at the base. One design for the whole set.
- **Tree**: a 1 x 1 round trunk, jumper plates round a centre stud, 1 x 1
  plates on top, in greens (or autumn colours). Trees taller than a
  house do not work well at this scale.
- **Car**: about two people wide (2 studs) and 3 to 4 long; a 1 x 2
  jumper and a tile is too small. Slightly too big is better than too
  small.
- **Life on the building**: a flower box, laundry, a bench, a figure on
  a balcony, a white tile for an air-conditioning unit; one or two,
  never everywhere.

## Writing it

1. Base: one F x F plate (`fill plate`), or the structure starting at
   y 0 if the plot is joined underneath (`tinybrick-fit`).
2. The block-out: `fill brick` for each mass, the projecting ones one
   stud forward, to the full height. Check it.
3. Replace the front layer with piers, windows and texture, floor by
   floor; the core stays solid in the cheap colour.
4. Roof, crown, sign, statues: `part` lines.
5. Check with `bridge lego` after each pass: one piece, no overlaps,
   part count against the budget.
