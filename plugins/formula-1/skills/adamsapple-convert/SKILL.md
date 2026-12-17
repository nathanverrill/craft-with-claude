---
name: adamsapple-convert
description: Use when a race track or other place is turned from data into blocks in AdamsApple's way - a 3D model of a game, sim-racing or real track (.glb or .gltf) brought in with `bridge import`, or a real circuit taken from open map and elevation data - and then cropped, squared to the grid, sized by measuring one known straight, rescaled, split into pieces when large, and its palette cleaned.
research:
  - docs/builders/adamsapple.md
---

# Converting a track the AdamsApple way

Converted data is the foundation, never the finish. The order is always:
source, crop, square, first pass at a guessed size, measure, rescale,
clean the palette, then build the track on it (`adamsapple-build`).

## 1. Choose the source

| The request | Source | Tool |
|---|---|---|
| A real circuit or road ("the real Spa", "Mount Haruna") | open map and elevation data | `bridge geo` with the person's go (`real-world-data`, `real-terrain`); a Formula 1 circuit follows `f1-circuit-from-map` and `docs/circuit-build-plan.md` |
| A track from a game or sim, or any 3D model | a `.glb` or `.gltf` the person supplies | `bridge import` |
| A circuit someone already built | their `.nbt` or the world box | `bridge put`, `bridge cube` |

- Never fetch or download a model or data without the person's go, and
  take a model only from a file they give you. Say that a game's track
  belongs to its maker.
- A Formula 1 circuit's track strip is laid by `track_paint.py` from its
  track model. Convert and design around it; never place blocks inside
  the strip yourself.

## 2. Crop before converting

Keep only the track and what the race sees: drop the skybox, far terrain,
roads the race does not use, invisible walls and checkpoint boxes. If the
model still carries them, ask the person to crop it, or import it and
write the build's grid only for the box round the track. Every block
outside the track costs time and can fail the conversion.

## 3. Square the main straight with the grid

Turn the model about the vertical so the start-finish straight runs along
x or z. `bridge import` squares a model with the blocks by default
(`--turn auto`); when the straight still runs at an angle, give
`--turn <degrees>` and import again. A straight on the grid reads clean;
one on a diagonal is a staircase.

## 4. First pass at a guessed size, named with its size

- A model whose units are metres (sim tracks, scans, real data) goes in at
  `--scale 1`.
- Otherwise guess: `bridge import <file> --size N`, where N is the longest
  side in blocks. Judge N from something whose size you know (a straight,
  a building, a tall tree).
- Name every pass with its size: `--name <track>-<N>` (`kart-beach-400`),
  so the scale of each saved build is known later.
- Place it away from other builds at a clear spot:
  `bridge put app/builds/<name>.nbt --at X Y Z --facing F --say "..."`.

## 5. Measure one straight and rescale

1. Pick a straight you know the real length of (from the map data, the
   official track facts, or the game). It must run along a grid axis: a
   diagonal counts more blocks than metres.
2. Count it in the placed build (cells along the axis in the saved grid,
   or `bridge column` at both ends).
3. Factor = real length / counted length. New size = old size × factor.
   (Worked: 500 m over 200 blocks is 2.5; 454 m over 358 blocks is 1.27.)
4. Import again at the new size, `undo` the first pass, put the second,
   and measure the same straight again. Within about 1% is done.
5. On a straight that climbs, the map's length is the flat distance:
   measure the flat run in blocks, not the slope.
6. A size that drives better may win over exact scale; say so when you
   keep one.

## 6. Split what is too big

Work in tiles of about 128 × 128 blocks (as `f1-circuit-from-map` does).
Write each tile as its own grid or put, at its own `--at`, so the land
grows tile by tile and no single put is huge. After joining, walk every
seam: stitched terrain leaves spikes and steps. Smooth them in the next
pass.

## 7. Clean the palette by area

A converter picks blocks by colour, not sense. After each import:

- Swap odd picks for plain ones over the whole track area: glass,
  ores, sculk and wool on the ground become concrete, stone, grass or
  leaves as the place really is. Write the swaps as a grid of just those
  cells and put it; check with `bridge compare`.
- No dithering: one block per surface. A road is one block, a verge
  another.
- **Reserved track blocks.** `bridge import` can pick `white_concrete`,
  which is reserved for track paint (`app/generators/track_blocks.json`).
  Swap it for `white_terracotta`, `calcite` or `quartz_block` anywhere off
  a track model's strip. `app/generators/block_census.py` finds any left.
- Remove anything that falls (sand, gravel, concrete powder) unless it
  stands on something solid.
- Do the last few by hand where a pattern is wanted.
