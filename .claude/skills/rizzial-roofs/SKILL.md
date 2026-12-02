---
name: rizzial-roofs
description: Use when building or generating roofs in Rizzial's style - stair gables, hip roofs, shallow slab roofs, round-house slab rings, two-material frame-and-fill roofs, trims with upside-down stairs under the eave, overhangs, dormers, ridge caps, flat desert roofs, chimneys and flagpoles.
---

# Roofs

Source: `docs/builders/rizzial.md` (8mi5VDf0VEg, 9GQvtEUjqdM,
BaoILd2nWIA, QHbBtvNJ26M, RYWb4wGTwAk, aA33H11Ie9A, wWib9PajBUU,
PlswnbZebPU, qrJUQ49KpGI, ttBHDany_4A, CjONvAMazBo, IUVJVz3oWlU,
HMajlfGdy74, 9HDyDYxf084, cBUifVdb89g).

## Shapes

- **Stair gable**: rows of stairs from the top of the corner posts,
  one row per block up, until the sides meet. Odd span: a one-block
  ridge of slabs. Two-block gap: slabs, often of a second material.
- **Frame, then fill**: build the end profile as a one-block-wide frame
  first (stairs, a plank where the top stairs meet, a slab on top),
  check it, then extend it across the building.
- **Shallow start**: on wide buildings, a first slope of slabs and
  blocks, then stairs to the ridge.
- **Slab roof** for low sections: slabs off the top edge of the posts
  stepping up to the middle half a block at a time.
- **Hip roof**: one ring of stairs round all four walls, then the next
  ring up, until it closes. Two hips that meet join at their top rows.
- **Round house**: two rings of slabs wrapping the wall top, a plank
  layer, an inset slab ring, a plank in each one-block indent.
- **Flat roof** for desert builds: fill to a flat top of smooth
  sandstone with a sandstone rim; spruce fences on the corners.
- **Cross gable**: a second gable facing front and back, its frame
  three blocks in from the end of the main roof, joined across the top
  with slabs and the gaps filled with stairs between the two frames.

## Edges and trim

- A trim row of a contrasting stair or slab along every roof edge,
  with upside-down stairs of the trim material underneath, so the
  edge is two blocks thick. Pairings: spruce on dark oak, spruce on
  birch, quartz on stone brick, stone brick on spruce.
- Overhang one block at the gable ends (two on a remodel); extend the
  top floor or ceiling one block past the wall so the eave has a base.
- Upside-down stairs under the eave along the side walls.
- Ridge cap of slabs of the trim material.
- A bland plank beam under the eave gets slabs on every other block.
- Fill the gable triangle with the wall material, or the base material
  on a two-material house (cobblestone and cracked stone bricks under a
  spruce roof).

## Dormers and roof windows

- Large dormer: take out a 3-wide run of roof stairs for two rows,
  build a small stepped wall of the house's wall block (3 tall at the
  sides, one taller in the middle), roof it with stairs and slabs
  running back into the main roof, trim its face, one pane at the
  centre. Add a layer behind it so no stair shows through.
- Tall feature dormer: run quartz pillar columns from the porch up to
  the dormer's eave, so the bay reads as one vertical element.
- Small dormers: in the second row of a gable, swap stairs for
  alternate planks with stairs on top, an upside-down stair between,
  slabs over, a pane under each.
- A single window in the gable triangle, with flower pots beside it.

## Chimneys and flagpoles

- Small chimney: replace a roof stair with two stone bricks and a stone
  wall on top, a few blocks from the end.
- Large chimney against the back wall: a 6x6 cobblestone wall, stairs
  stepping in from each side, a 2-wide stack 7 high, cobblestone walls
  on top.
- Smoke without fire: cobwebs above a stone wall flue.
- Flagpole: a cobblestone wall with fences above, a flag of coloured
  wool blocks off one side; on a ridge or a slab pyramid (5x5 then 3x3
  with one at the centre).
- Bell tower: a stone block and stair at each tip, joined at the top,
  upside-down stairs under, a bell on a fence, a plank cross on top.

## In generator code

- A gable is a loop over rows: for row `i` from 0, place stairs at
  `y = eave_y + i` on both sides, `x = x0 - overhang + i` and
  `x = x1 + overhang - i`, until the two meet. If the remaining gap is
  one block, place a slab; if zero, the last two stairs meet.
- Stair `facing` points toward the tall back of the stair, which is
  uphill on a roof: the west slope of a north-south ridge uses
  `facing=east`. Eave undersides use the same facing with `half=top`.
- Corners of a hip roof need `shape=outer_left` or `outer_right` (and
  `inner_*` where a wing meets the main roof). `setblock` keeps the
  state it is given, so set the shape explicitly at each corner.
- Write the frame profile as a short list of `(dx, dy, block_state)`
  and stamp it along the ridge axis; the trim and under-eave rows are
  the same profile offset outward and down by one.
- Dormers are cut after the main roof: clear their box, then place
  their own walls and mini-roof, then re-place any trim they broke.
