---
name: rizzial-houses
description: Use when laying out and raising the body of a house or small building in Rizzial's style - footprints and dimensions, log frame posts, wall infill, stone bases and raised foundations, stepped massing of several sections, round and stilted footprints, and Rizzial's material palettes.
---

# Footprints, frames and walls

Source: `docs/builders/rizzial.md` (8mi5VDf0VEg, 9GQvtEUjqdM,
BaoILd2nWIA, QHbBtvNJ26M, RYWb4wGTwAk, aA33H11Ie9A, wWib9PajBUU,
PlswnbZebPU, qrJUQ49KpGI, ttBHDany_4A, CjONvAMazBo, IUVJVz3oWlU,
HMajlfGdy74, cBUifVdb89g).

## Footprint and massing

- Decide the footprint in exact numbers first and mark it: corner posts
  only, or a ring of the base block. Measure everything else from the
  posts.
- Join two or three sections of different heights (for example 7, 4
  and 3 tall), or a tall house beside a lower garage or wing. The
  sections share walls and their roofs merge.
- Two halves joined by a raised walkway over a garden, the walkway
  starting one block down diagonally from the upper corners.
- Round footprint: from a square ring, move the three blocks at each
  corner in by one.
- On stilts: two rows of log columns 9 apart, spaced 3 apart in each
  row; a platform at the fourth block up of upside-down stairs edged
  and planks filled; the space underneath used (crops, a path).

## Frame

- Log posts at every corner, usually one block taller than the plank
  wall so the roof sits on them.
- Intermediate posts every 3 blocks along long walls, 5 at a doorway;
  a horizontal log beam across the top of the posts.
- Posts that stick out past the wall face, log ends pushed out through
  the eave; a button on each protruding end.
- Two-block columns of fences on top of posts to carry a roof that
  floats above the wall line.

## Walls and bases

- Cobblestone or stone brick base 1 to 4 blocks high, planks above.
- Raised foundation (stone bricks 3 high or stone 4 high) with a plank
  floor across the top: the space inside is a basement or garage, with
  its own small windows and leaves along its foot.
- Plank infill in a different wood from the posts: spruce with oak
  posts, birch with dark oak, spruce with oak wood columns.
- Gable ends rise above the wall in steps (5 planks, then 3, then 1)
  to meet the roof.
- Stone infill between timber posts: cobblestone mixed with cracked
  stone bricks; plain stone bricks mixed with cobble and stone.
- A light upper storey (gray or white wool, diorite or quartz) over a
  stone ground storey.
- Indent a wall panel one block between two columns, upside-down
  stairs in its top corners.
- Desert walls: columns of sandstone - three smooth sandstone -
  sandstone, chiseled sandstone at corners and parapet centres.

## Palettes

| Build | Base | Frame | Walls | Roof |
|---|---|---|---|---|
| Starter | grass floor to oak planks | oak logs | spruce planks | oak stairs, cobble ridge |
| Cottage | cobblestone | dark oak logs | birch planks | dark oak |
| Cosy | cobblestone, 4 high | spruce logs | dark oak planks | dark oak, spruce trim |
| Raised | oak log stilts | oak logs | spruce planks | birch, spruce trim |
| Basement | stone bricks, 3 high | oak wood | spruce planks | spruce frame, oak fill |
| Medieval | none | spruce logs | cobble + cracked stone bricks | stone brick frame, spruce fill |
| Stable | spruce logs | spruce logs | stone bricks, gray wool above | spruce, stone brick trim |
| Suburban | stone, 4 high | none | light blue or gray concrete | stone brick, quartz trim |
| Desert | sandstone | smooth sandstone columns | sandstone | flat, smooth sandstone |

All of these are long-standing blocks.

## In generator code

- Write the footprint as data: a list of sections, each
  `(x0, z0, w, d, wall_h, post_h)`, so massing can be reviewed and
  changed in one place. Derive post positions from the section and a
  `POST_SPACING` constant rather than listing them.
- `ring(x0, z0, w, d, y0, h, block)` places only the perimeter; the
  floor and ceiling are separate fills. Posts overwrite the ring at
  their columns after it is placed.
- Horizontal logs need `axis=x` or `axis=z` to run along the beam;
  vertical posts are `axis=y`.
- Order of emission matches the order of work: base, posts, infill,
  floors, then openings cut out of the walls later (write openings as
  air or the door/pane block over the infill, so a wall can be
  regenerated without losing them).
- Rizzial's builds are symmetrical and exact: no noise in the body.
  Texture comes from the material pairing, not from random mixing. For
  stone infill mixes, pick per block from a short list with a seeded RNG
  and a fixed ratio, and keep it to the infill only.
