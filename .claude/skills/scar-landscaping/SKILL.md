---
name: scar-landscaping
description: Use when landscaping around buildings or across open ground in Scar's style - lawns, ground cover, paths and their edges, rocks, flower beds, hedges, fences, fountains, gardens, prairie, manicured-versus-wild zones, and changes of level. Scar's rules for breathing room, lowered lawns, buried rocks, subtle flowers and layering ground with depth.
---

# Landscaping and ground cover

Source: `docs/builders/scar.md` (U5XDgsiOVFM, ul4XgkUcjgA,
SlFH-UYTsXg, pIVakkWc4aM, 88ODAMKW4K4, dmPC0DtIycw).

Landscaping is what makes separate buildings feel like one place
(ul4XgkUcjgA).

## Layout

- **Placeholders first**: gray blocks for paths, green for planters,
  markers for trees, booths and gates, then walk it (pIVakkWc4aM).
- **Levels**: dips and raised pieces, steps between areas. Check the
  result really changes level: Scar once dug a site two blocks down for
  elevation changes, then built all of it at the new level
  (ul4XgkUcjgA).
- **Zones**: manicured inside a gate (lawn, hedges, lamps, benches),
  wild beyond it (ul4XgkUcjgA, dmPC0DtIycw).
- **Centrepieces**: a spoked fountain on a tight site looks goofy; offset
  it and let one path meander off. An even-width building forces a
  two-wide centred feature: plan for it (ul4XgkUcjgA).

## Ground

- **Not all green**: a base of dirt with some coarse dirt, then big
  bushy plants over it (U5XDgsiOVFM). For prairie, golden autumn tones
  in the ground cover (SlFH-UYTsXg).
- **Breathing room**: one block of plain ground between a path or fence
  and the planting (U5XDgsiOVFM).
- **Lower the lawn** one block below a stone path edge so the two do not
  merge into one connected texture (ul4XgkUcjgA).
- **Coarse dirt** here and there, a little at a time (SlFH-UYTsXg).

## Paths and edges

- Texture a stone-brick path with other blocks so no tile repeats
  across it; edge it with stairs and slabs alternating every two blocks
  (ul4XgkUcjgA).
- Dig paths and steps into the ground; stairs set in, not sat on
  (U5XDgsiOVFM).
- A low fence with a contrasting wood on top as an accent; gates across
  the front, posts along the sides, a step down in height at the
  transition (U5XDgsiOVFM).

## Rocks, plants, walls

- **Rocks three quarters buried**: cobblestone stairs dug into soil;
  small rocks of andesite, cobblestone and smooth stone; big rocks with
  light and dark blocks mixed for shading (SlFH-UYTsXg, U5XDgsiOVFM,
  88ODAMKW4K4).
- **Flowers subtle**: few varieties (white with some purple behind),
  few blocks (U5XDgsiOVFM).
- **Plants on structure**: leaves on the sides of a timber build break a
  run of one wood colour; a tree or carved hedge softens a plain wall
  (SlFH-UYTsXg, U5XDgsiOVFM).
- **Shrubs**: custom shrubs in a colour distinct from the main hedge,
  with a light hidden underneath (U5XDgsiOVFM).

## In generator code

- Keep a path mask and a fence mask; a "breathing" ring of plain ground
  is every cell at Chebyshev distance 1 from either mask, and planting
  starts at distance 2.
- Lawn height = path edge height - 1 where a lawn cell touches a path
  cell.
- Rocks: choose a small 3D blob, sink it so about 75% of its cells are
  below the surveyed surface, keep only the exposed cells plus a ring of
  stairs at the soil line, shade the top cells lighter.
- Flowers: one or two species per bed, a count cap per bed in a named
  constant, placed in a clump from smooth noise, not scattered.
- Ground cover mix (dirt, coarse dirt, grass, bushes) by smooth noise
  thresholds so patches are splotches.
- Elevation check: assert that adjacent zones meant to differ in height
  do differ, so a dig-down never ends flat.
