---
name: keralis-modular
description: Use when a street, city block or terrace is made of repeated buildings - modular corner and middle pieces, courtyard blocks with passages, row houses sharing party walls, copy-mirror-rotate layouts, recoloured repeats. Keralis's Lego-modular method and how to write it as reusable module functions in a generator.
---

# Modular blocks and row houses

Source: `docs/builders/keralis.md` (oMEzxQs2Uro, Sb5BR99CkPU,
sG4LAx3Efg4, q1l0b5VgHp0, s30rVgtECgU).

## The kit

- Design a few **corner pieces** and a few **middle pieces** that share
  a palette and a floor height, then make streets by copying, mirroring
  and rotating them. Think of modular toy-brick buildings.
- His Roman set: corner 20x23 (the extra depth carries an arched
  passage), middle 20x20. Pick sizes so pieces tile without gaps along
  a street and around a courtyard.
- Make each piece different in its openings (balcony, window rhythm,
  arch, shop front), not in its outline, so they still join.
- Roofs plain at first; texture them later (a little brick in the tile).

## Courtyard blocks

- Four or more pieces enclose a courtyard: one big tree or a fountain
  in the middle, small things around the edge.
- Arched passages run from the street into the courtyard and on to the
  next one. Because pieces face different ways, each courtyard comes out
  a little different.
- Faces that become party walls stay blank; courtyard backs get simple
  detail; street fronts get the most.

## Row houses

- Build one house completely (his: 24 long, 13 wide, 12 high, with
  garage, utility room, bathroom, stairs, kitchen and living room on the
  ground floor and bedrooms above).
- Copy it alongside so its end wall is the next house's wall.
- Recolour each copy's walls (yellow, blue, lime, red) and vary small
  things (balcony, chimney) so the row is not one house repeated.
- Copy a finished house and rotate it: the same design reads new with
  the sun on another face.

## Old-town variations

- Let buildings grow into each other: a wall knocked through, a narrow
  building between wide ones as the stair entrance to the flats above.
- Ground floor shops, homes above, on every piece that faces a street.

## In generator code

- One function per module: `corner_a(origin, rot, mirror, rng)`,
  `middle_b(...)`, each writing into a block buffer in local
  coordinates. A transform helper maps local `(x, y, z)` to world and
  also rewrites block states: stair and trapdoor `facing`, door `hinge`,
  and `shape` must turn with the rotation and flip with the mirror, or
  mirrored copies come out with stairs facing the wrong way.
- Lay modules from the plot list (see `keralis-city-planning`): each
  plot names a module, a rotation and a mirror flag.
- Recolour by palette substitution, not by editing the module: the
  module writes role names (`wall`, `trim`, `accent`) and a per-plot
  palette maps roles to blocks. Pick the palette from a list with a
  seeded RNG, never the same as the neighbour's.
- Party walls: write the shared wall once, from the plot that owns it,
  and skip it in the neighbour, so two modules never overwrite each
  other's wall with different blocks.
- Courtyard contents (tree, fountain) come from the block's centre after
  all four sides are placed; check the passage cells stay air.
