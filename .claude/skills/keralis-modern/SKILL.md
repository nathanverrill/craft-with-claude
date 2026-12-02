---
name: keralis-modern
description: Use when building or generating modern houses, villas, row houses, apartment blocks, office towers or skyscrapers. Keralis's counted box-then-shape method, storey heights, thick ceilings, cores and lift shafts, facade rhythm, overhangs, fins, pools and his modern palettes, plus how to express the shaping steps in a generator.
---

# Modern houses, apartments and towers

Source: `docs/builders/keralis.md` (w7sOds6xs7Q, sG4LAx3Efg4,
Sb5BR99CkPU, 8bOkn0iaXZ8, ZphGLVAkLHM, 5G_1eKp8dWY, 6FEOauZuM6M).

## Box, then shape

1. Count the footprint and build a plain box (his concept house: about
   7 by 11, 10 high, inside a 24x24 lot).
2. Extend parts of it: one side out by 6, the other by 10; push a ledge
   out by one; take a protrusion away.
3. Cut windows (3 high), then add stairs and slabs for shape.
4. Step outside and look after every move. Symmetry is optional.
5. Side walls stay plain: less is more.

## Dimensions he uses

| Element | Size |
|---|---|
| storey, floor to ceiling (modern) | 4 |
| inner walls | 5, one lower than the outside wall |
| floor between storeys | 2 thick, lights hidden in it |
| upper floor overhang | 2 |
| roof outline | 2 out from the wall, 4 over a terrace |
| window | 3 high; lower one by a block for a gap below it outside |
| lift shaft | 2x2 with a wall up the middle of the building |
| balcony | about 6 deep, partition between flats |
| row house | 24x13 footprint, 12 high |

## Facade

- Mix window sizes (two wide by three, three wide, one open window).
- Step some columns out by one; flush columns look flat.
- Space windows so an inner partition can meet the facade between two.
- Vertical fins of open trapdoors up a corner for depth.
- Glass: two colours mixed in a pane field; a coloured lower row with
  clear glass above.
- Black glass reads well with shaders and too dark without: use clear
  or light gray where most players will not have shaders.

## Apartments and towers

- Entrance first: columns, a tall glazed door, a short platform, stairs
  up and down.
- Core before facade: stairs and lift shaft fix every floor line, then
  the facade is planned around them.
- Keep blocks small (five to seven flats) unless the city around them is
  dense.
- One wing lower, with a roof pool or terrace on it.
- Towers are floor after floor of the same module; stop with a
  penthouse, sky bar or helipad, and keep the height below the
  district's landmark.
- To convert a building's use, change its face (residential to office:
  glazing, a raised glazed garden floor).
- A blank side wall can take a large picture.

## Ground and water

- Foundation by digging: mark every wall and window line one block down
  in a contrasting block before raising walls.
- Grass roof edged in stone slabs.
- Narrow pool with a jacuzzi, lined light blue and white; hide it from
  the street. An aquarium under the stairs.
- Lawn, one tree, bushes round the lot edge.

## Palettes

| Build | Palette |
|---|---|
| Villa | smooth quartz blocks, slabs, stairs; light gray concrete powder; stripped oak log frames; black stained glass; oak plank floors |
| Row house | gray terracotta walls; birch fronts and floors; smooth stone garage; chiseled quartz bathroom; granite and polished granite kitchen; quartz stairs; spruce balconies with light gray glass pane rails; stone slab wall caps; cobblestone-wall chimneys |
| Apartment | stone brick columns; quartz and quartz stairs; blue and clear glass panes; birch floors; dark oak between storeys |
| Office tower | glass with cyan terracotta |

## In generator code

- Express the box-then-shape steps as operations on a voxel mask, in
  order: `box(...)`, `extend(face, depth, span)`, `carve(...)`,
  `ledge(face, y, depth=1)`; then derive walls, floors and roof from the
  final mask. Each step is a line in the generator, so a review can
  read the design like his narration.
- Generate storeys from a floor-line list computed from the core:
  `floors = [ground + i * (storey + slab) for i in range(n)]` with
  `storey = 4`, `slab = 2`; windows, balconies and lights all read from
  that list, so they stay aligned.
- Window rhythm as a pattern string per bay (`"W2 W3 P W2 O"` for
  two-wide, three-wide, pier, two-wide, open) stepped across the facade,
  with a seeded choice between a few patterns per storey band, not per
  window.
- Column stepping: a per-column flag from a fixed pattern (every second
  or third column out by one), not random.
- Hidden lights go in the 2-thick floor on a regular grid, under a
  non-solid cover block.
