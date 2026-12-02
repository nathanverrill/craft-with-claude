---
name: zaypixel-cottage
description: Use when building or generating a cozy cottage, cabin or small two-storey house in Zaypixel's style - log frame with a beam at a set height, stone plinth, pale or stripped-log walls, stepped gables, stepped roofs with moss creeping from the ridge, brick chimneys, arched window heads, shutters, window boxes and flower gable windows.
---

# Cottages and cabins

Source: `docs/builders/zaypixel.md` (WFTQwTj0DCI, YMWB_lZEx5E,
-xgXcRp_tTo, M2YhHihq3b8). Read from video frames; [?] in the catalog
marks uncertain blocks, [pack] marks looks that depend on Zaypixel's
shader or resource packs.

## Palettes

| Cottage | Frame | Walls | Roof | Accent |
|---|---|---|---|---|
| Pale timber (WFTQwTj0DCI) | stripped spruce log, 6 tall | pale oak planks on stone bricks + mossy stone bricks | light blue terracotta, spruce stair verge, moss block ridge | weathered copper trapdoor shutters, flower gable window |
| Rustic cabin (YMWB_lZEx5E) | oak log corners | stripped oak log, 5 tall, on mossy cobblestone + tuff | green wool + moss block, dark oak stair verge, moss carpet ridge | brick chimney, leaves over the door |
| Cherry on stone (-xgXcRp_tTo) | stripped spruce log, 4 tall per storey | stone bricks + mossy stone bricks below, stripped cherry log above | cherry stairs, stone brick edge [?] | moss planters under windows |
| Olive (M2YhHihq3b8) | pale log [?] with ladders as texture | lime terracotta on cobblestone + mossy cobblestone | brick stairs, mossy stone brick edge [?] | oak leaf hedges |

The rule across all four: a warm wood frame, a calm wall block, a roof
of a different hue from the walls, and one accent.

## Frame and walls

1. Stone plinth one to two high, mossy at the corners.
2. Log columns at corners and every three to four blocks, to the set
   height; a beam ties them at the top.
3. Walls fill between, flat. On a log cabin, turn a few patches of the
   wall logs on their side so the grain runs across; keep them as
   patches, not a pattern.
4. A two-storey house changes material at the floor line: stone below,
   light wood above, the floor a plank layer, a balcony in slabs.

## Gables and roof

1. Build each gable end as stacked blocks narrowing in steps.
2. Lay the verge in stairs (spruce or dark oak) up both edges, with a
   one-block overhang at the eave.
3. Fill the roof in stepped rows of full blocks or stairs, a block in
   and a block up per row.
4. **Moss from the ridge.** The top one or two rows are moss block (or
   green wool), and moss reaches down into the roof in irregular
   tongues; moss carpet along the ridge.
5. Fill any holes the roof leaves inside the upper room with the roof
   block.

## Openings and details

- **Arched window heads.** Stairs and slabs in the frame wood, stepped
  over each window into a rounded head.
- **Shutters** of weathered copper trapdoors beside the window; a slab
  window box under it with flowers.
- **Flower gable window.** A small cross of pink and lime glass around
  a yellow glazed terracotta centre high in the gable.
- **Chimney.** Bricks up a gable end, three wide at the foot narrowing
  to one, a trapdoor collar and a campfire on top for smoke.
- **Over the door.** Leaves draped over the entrance, with resin clumps
  or berries in them [pack].

## In generator code

- Columns from the plan legend: for each wall segment of length `L`,
  place columns at both ends and every `step` (3 or 4) in between, then
  nudge the interior ones to land beside door gaps.
- Stepped gable: for row `r` above the eave, the gable width is
  `w - 2*r` (or `w - 2*(r//k)` for a steeper roof); stop at 1.
- Moss tongues: for each roof cell, `moss = row >= top_rows or
  noise(x, z) > threshold(row)`, where `threshold` rises with distance
  from the ridge, so moss thins downward in splotches. Use smooth noise
  from `mc-generator`, not per-cell random.
- Log patches: choose a few rectangles of 2x2 to 3x2 per wall with a
  seeded RNG and set `axis=x` or `axis=z` inside them; cap the count
  in a constant.
- Roof gap fill: after placing the roof, find air cells inside the
  footprint whose up-neighbour is a roof stair and fill them with the
  roof block.
- Pale oak and resin clump are newer blocks.
