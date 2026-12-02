---
name: cortez-japanese
description: Use when building or generating the body of a Japanese-style house or hall in Cortezerino's style - the pad and light-ring footing, patterned and half-slab floors, stripped dark oak frame over white concrete infill, trapdoor shoji and lattice windows, verandas with fence and trapdoor rails, hanging and hidden lanterns, low interiors - and when one stock house must become a street of variants.
---

# Japanese house kit

Source: `docs/builders/cortez.md` (ya6emfwlBuc, f199QaITMOQ,
_us0mO5VE-E, tgcAIIq2GsU).

## Palette by part

| Part | Blocks |
|---|---|
| Footing | stone (filler) with sea lanterns in the ring; coarse dirt pad |
| Floor | oak planks with stripped oak or spruce logs mixed in; or stripped bamboo, beehives with stripped oak, stripped birch in patterns |
| Upper floor | spruce or oak slabs (half-slab floor) |
| Ceiling below | birch slabs or birch planks |
| Posts and beams | stripped dark oak; spruce logs for a smaller house |
| Lower wall | spruce planks with the odd spruce trapdoor; or polished basalt |
| Upper wall | white concrete; snow blocks for a pale alternative |
| Windows | jungle trapdoors (shoji); dark oak trapdoors over brown carpet (lattice) |
| Shutters, trim | spruce trapdoors; dark oak slabs, stairs and trapdoors |
| Veranda | spruce planks, slabs, stairs, fences, fence gates, trapdoors; andesite walls as post bases |
| Roof | deepslate tiles family (see `cortez-roofs`) |

Dark to light runs bottom to top: stone or basalt, dark oak, spruce,
white.

## Footing and floor

1. Pad: dig the rectangle, fill with coarse dirt, knock out three cells
   each way at every corner and refill; swap rooted dirt and grass into
   the edge in a few places.
2. Light-ring footing: on each side, stone at the corners and
   alternate runs of sea lanterns and single stones; inside, a trapdoor
   flicked up on every lantern so light leaks out at floor level.
3. Fill the floor core with stone, then the visible floor in planks
   with logs mixed in at random, or one of the patterned floors.
4. Upper floors as half slabs; raise upper-floor furniture on snow
   layers to the slab height.

## Frame and infill

- Posts at corners and either side of each opening, 6-8 tall (up to
  12 on a two-storey hall), a stone in the post line where the roof
  will cover it. Beams all round at each floor line and wall top.
- Lower infill timber (4-6 planks, one trapdoor mixed in), dark beam,
  then white above. A two-storey wall repeats beam + two white rows.
- Variant split: white over a short basalt base; basalt three high,
  a separator of dark oak trapdoors between upside-down stairs, then
  white; or basalt all the way with trapdoors under the eave stairs.
- Arch: three posts, a hidden lantern, five stone across faced with
  upside-down stairs both sides, a trapdoor between, trapdoors over
  the lantern.

## Openings

- Shoji: shift-place jungle trapdoors in the opening and flick them
  down; spruce trapdoor shutters on the planks each side.
- Lattice: brown carpet, dark oak trapdoors on it, a second row
  shift-placed above.
- Frame: slab sill, right-way-up stairs with trapdoors either side,
  slab and two upside-down stairs above.
- Awning: two fence gates and a row of put-out campfires above.
- Doors: set the handle side with a temporary block; trapdoor header
  above, trapdoors inside.

## Verandas

- Plank ring, slabs on top, fence posts in a fence / gate / fence
  rhythm, two trapdoors on each post. Turn a few trapdoors at random
  so the run is not perfect.
- Or andesite wall bases with four fences, tied back to the house with
  two fence gates, a run of fence gates along the eave line, lanterns
  under the corners.
- Three options per base: full wood ring; small front deck with a
  leaf hedge round the rest; stone apron with tall flowers and
  trapdoor planter fronts.

## Lanterns and hidden light

- Lanterns on fences under every corner and along the eaves; add a
  chain for a longer drop.
- Corner lantern: hopper, chain, two shroomlights, jungle trapdoors
  open round them.
- Eave strip: froglights shift-placed on top of the eave trapdoors, or
  sea lanterns behind fence gates at the wall top.
- Every light source inside a wall, floor or eave is covered by a
  trapdoor, carpet or plank face.

## Interiors

- Low table of polished deepslate slabs round polished blackstone,
  carpet over hidden lights as cushions; cake cushions with a stair
  backrest.
- Beds on smooth quartz; stairs with trapdoor stringers over a stone
  core.
- Kitchen: waterlogged upside-down stairs as a sink, cauldron and
  tripwire-hook tap, smoker, barrels, a planter boxed in trapdoors.
- The armor-stand sword stand (pushed into place by pistons),
  paintings and item frames are entities.

## Stock houses and variants

- Build one base design; vary each copy on independent axes: veranda,
  wall split, floor, gable fill, roof block (deepslate tiles, bricks,
  polished), lanterns on or off, bushes or flowers, length and width.
  Three options on four axes is 81 houses.
- Leave out the upper floor on houses that only fill a street.

## In generator code

- Model the house as a parameter dict:
  `{"length", "width", "veranda", "wall_split", "floor", "gable",
  "roof_block", "lanterns", "planting"}`. A street generator draws each
  house's choices with a seeded RNG and rejects a draw that matches a
  neighbour on more than two axes.
- Build visibility first: a cell is visible if any face touches air
  that a player can reach. Write filler (stone) for every hidden cell
  and the real block only for visible ones.
- Hidden lights: place the light block, then assert each one has every
  air-facing side covered by a trapdoor, carpet, fence gate or plank.
- Wonky trapdoors: pick a seeded fraction (about 1 in 6) of veranda
  trapdoors and give them a different `facing`; never alternate by
  index.
- Write trapdoor states in full (`facing`, `half`, `open`), and door
  `hinge`, since the tutorial's temporary-block tricks set these by
  placement.
