---
name: zaypixel-garden
description: Use when finishing or generating the ground around a small house in Zaypixel's style - paths (forest dirt, paved Japanese, brick, desert), path lamps, flower beds and window boxes, fences, ponds with waterfalls, rock gardens in shallow water, bushes and hedges - and the decorative interior (beams, hung and floor lamps, shelves, rugs, banner furniture).
---

# Paths, gardens and interiors

Source: `docs/builders/zaypixel.md` (2tw68Loxudg, oq8x9km8wRA,
b9I_SGcpkts, WFTQwTj0DCI, YMWB_lZEx5E). Read from video frames.

The house is regular; the garden is not. Zaypixel's rule on screen is
that the garden is asymmetrical and organic.

## Paths

1. **Mark the line first** with a shovel (grass path), curving, wider
   at the door, narrower away from it.
2. Choose the path by setting:

| Path | Surface | Edge | Extras |
|---|---|---|---|
| Forest | coarse dirt, podzol, grass block mixed | cobblestone and mossy cobblestone blocks and slabs | sweet berry bushes, lanterns on the edge blocks |
| Japanese | stone bricks with chiseled stone bricks and cobblestone, sunk one block | grass bank | trapdoor-boxed lamps on dark oak logs, torii, bamboo |
| Brick | bricks with a few stone bricks set in | brick wall posts and spruce fences, broken low brick walls | rose bushes |
| Desert | terracotta-toned coarse strip | broken sandstone walls | a lone tree |
| Cottage | podzol, coarse dirt, packed mud | none; grass meets it raggedly | flower beds either side |

3. **Light the path last**, lanterns on posts or edge blocks.

## Beds, fences, water

- **Flower beds** against the house: coarse dirt or podzol, edged with
  slabs (granite, stone brick), flowers in clumps of one colour.
- **Window boxes:** a slab or trapdoor under the window with flowers
  or moss and azalea.
- **Fences** in short runs with zigzag corners round farm plots, not a
  closed rectangle.
- **Pond with a waterfall:** stone and stone stairs stepping down, a
  mossy cobblestone rim, lily pads, seagrass, kelp, fish.
- **Rock garden in water:** stone, cobblestone, mossy cobblestone and
  andesite blocks and walls of mixed heights standing in a one-deep
  pond, with lily pads and sea pickles between.
- Hedges of leaves along a front, bushes at the corners; leave grass
  and tall grass round everything.

## Interiors (decorative first)

- Beams across the ceiling in a darker wood.
- **Hung lamp:** a froglight on a chain with its faces covered by
  signs carrying text.
- **Floor lamp:** stacked froglights on a bamboo stem.
- Floating shelves of trapdoors with pots and candles; a rug of carpet
  under each seating group; furniture from stairs and slabs with
  banners as cushions and cabinet fronts.
- Props such as armor stands, item frames and paintings are entities.

## In generator code

- Path line: sample a seeded spline (or a polyline with smoothed
  offsets) from the door outward; the width at distance `d` is
  `w0 - k*d` with a floor of 1, plus ±1 smooth noise at the edge.
- Path surface: Zaypixel mixes the earth blocks at random, but they
  are close in value, so speckle hides. In code, pick each cell from a
  smooth noise field banded into the three blocks, so patches are 1 to
  3 blocks across; keep pure random only for blocks of equal value.
- Edge blocks: walk the path's boundary cells, place an edge block at
  a capped fraction of them, and mix slabs and full blocks by noise.
- Clumped flowers: choose clump centres with a seeded RNG and a
  minimum spacing, give each clump one flower type, and fill a small
  disc round the centre at a set density.
- Water must be source blocks where it should be still: set
  `water[level=0]` and check no edge leaves it flowing.
- Lamps: cap the count in a constant and place at a steady spacing
  along the path, alternating sides.
