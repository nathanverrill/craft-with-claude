---
name: sausage-facades
description: Use when building or generating the outside of a building or a defensive wall in Mythical Sausage's style - counted timber-frame houses, stone churches, mine entrances, cliff houses, palisades and village walls, step-pattern roofs, recessed windows with surrounds, shutters, flower boxes and eave trim.
---

# Facades, walls, roofs and windows

Source: `docs/builders/sausage.md` (S9RWxWDEwmw, p8-NPgNvZX8,
ABqXpewIIxg, 1R6zyIN_rzo, hHiG7M7DMww, 1k9FL1gt6_8, oUHPny1wJjQ,
2zm7eKlK5bw).

## Timber-frame house (the counted method)

- Posts (stripped spruce) every fourth block, eight high per floor;
  porch posts four high. A log cross beam along the top of each run.
- Plinth: two courses of brick with granite mixed in, upside-down
  stairs on the third course.
- Infill oak planks; texture with stripped oak afterwards.
- Windows two high: a stair below, an upside-down stair above.
- Under every beam: upside-down stairs every other block, slabs in the
  gaps below them.
- Porch: stairs facing down every other block with slabs between,
  fence posts with an unlit campfire on top as a rail cap, trapdoors on
  the outer edge, fence gates between posts, a fence-and-gate line under
  the porch roof for lanterns.
- Upper floor: outer posts up four, inner up five; repeat the lower
  windows above.
- Dormers: knock out three, two logs, an upside-down stair, a stair, a
  slab.
- Last pass: barrels plug the beam ends, spruce trapdoors beside every
  window.

## Roofs

- Step pattern: upside-down stair, forward stair, repeated to the
  ridge; an upside-down stair plus a stair at the top; a contrasting
  wood (spruce) filling behind; slabs and trapdoors along the eave.
- Where a smaller roof meets a bigger one, recess it by one and hide
  the overlap with a full block.
- An outside lean-to roof of double slabs.
- Mossy, overgrown roof: berry bushes, azaleas and grass on top; bamboo
  stairs as thatch.

## Stone building (the church)

- Pilasters of a polished block at every corner and every fourth block,
  one proud of the wall.
- Wireframe the walls first, then fill. Windows two high, every other
  bay, with trapdoor shutters; lighter glass in the middle row, darker
  top and bottom.
- Plinth: a stair on each pilaster, upside-down stairs between.
  Cornice: a polished cap per pilaster, a block down, a stair,
  upside-down stairs every other block, slabs in the gaps.
- Gables recessed by one, Tudor infill: logs every other block, a
  darker plank between.
- Tower: a 7x7 box, alternate blocks as crenellation, slab rings, a
  belfry with stair corbels and a parapet of walls, fences and iron bars.
- Weather the stone: sprinkle plain stone into stone bricks, cobble and
  mossy toward the bottom, smoother toward the top.

## Small set pieces

- **Mine entrance** (five-wide cut in a slope): cobble frame textured
  with stone, dark trim round the opening, spruce posts six high with a
  beam and pop-out logs, stairs facing down against the posts as
  brackets, an arch of stairs and double slabs on top, the back wall
  alternating two stripped woods, lanterns at the corners, buttons on
  log ends.
- **Round cliff window:** barrels set sideways on the circle's centre
  line, stripped logs, stairs, slabs and trapdoors wrapped into a
  circle; lanterns hung from fences under the barrels.

## Walls and palisades

- Organic stone wall following the ground: smooth stone, cobble,
  andesite and their stairs and slabs mixed; berry bushes and mossy
  patches along it; the top broken with slabs and stairs.
- Palisade: four log types mixed with an occasional plank; stone or
  wood buttresses; barrels and lanterns behind.
- Castle wall: four stone-brick variants with smooth stone; buttresses;
  arrow slits with shutters; an upside-down stair corbel ring at the
  walk.
- Nordic wall: spiky posts every three blocks, the wall line rising and
  falling with each post's height, one wood at posts and another
  between.
- Desert, Asian, Mediterranean and pirate variants and their palettes:
  see the catalog.
- Lantern pop-out: a fence out of the wall, a trapdoor on top, a
  lantern hung under.

## Windows

- Recess by one. Two-wide gets a small arch of upside-down stairs,
  three-wide a bigger one; trapdoors round the border.
- Shutters both sides; an awning of a campfire block or trapdoors, or
  fences and gates with carpet on top.
- Flower box: a trapdoor under the sill holding leaves or a flower,
  stairs at the ends to hide the dirt; mix trapdoor woods.
- Variants (bay, hobbit-hole round, porthole, Victorian, Mediterranean,
  tall trapdoor, castle with iron bars and arrow slits): see the
  catalog.

## In generator code

- Keep the counts as constants (`POST_SPACING = 4`, `FLOOR_H = 8`,
  `PORCH_H = 4`) and derive every position from them; a review can turn
  a count without rereading the build.
- Build one half as a list of cells and mirror it across the centre
  line; then apply a per-house variation (one side bay, one window
  style) so houses from the same generator differ.
- "Every other block" trims are `i % 2` along the run; stairs under a
  beam are `half=top` facing out; the slabs between are `type=top` or
  `bottom` as the gap needs.
- The texture pass is a separate step after the plain walls: replace a
  fraction of wall cells chosen by smooth noise and biased by height
  (rougher low, smoother high), not uniform random.
- Recesses: carve the window cell one in from the wall plane, then
  place the surround in the wall plane around it.
- Unlit campfires are `campfire[lit=false]`; trapdoor shutters are
  `open=true` facing away from the glass.
- Blank signs work as trim.
