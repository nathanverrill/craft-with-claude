---
name: pearl-shape
description: Use when massing or blocking out a Minecraft structure in PearlescentMoon's style, or when transforming existing or vanilla-looking houses - placeholder blockouts by role, diagonal wings, height variation, balanced asymmetry, mixing cylinders, domes and boxes, roof shapes, and keeping a building's silhouette while restyling it.
---

# Shape, massing and roofs

Source: `docs/builders/pearl.md` (5-Y0FC0e3Vk, zAuC6f1Lpzk, W9DWtG5GM6k,
r2NS8gq1ZO4, bzNl9ZDJzvE, 1kVWsUO5Rg4, 9uK93Cq7_FU, YQhdrYXLShQ,
bIVr4bLx35Q, 16P8LewURmU, twMnCOG7oFA, _xpvOE7Tl9M).

## Blockout

- One placeholder per role. Pearl's code: stone for the shaped ground,
  lapis for structure, iron for roof and for pieces to be split off the
  body, diamond for balconies or plot bounds, emerald for foliage tufts,
  gold for a foundation; or wool colours by role (yellow timber, orange
  stone, blue roof, green entrances).
- The blockout decides the style: a flattened form asks for flat-topped
  trees and low surroundings; a round tower asks for round canopies.
  Match shapes to shapes in the environment.
- Fix composition in the blockout. Changes after detail are expensive.

## Massing rules

- **Diagonals.** A diagonal wing keeps every normal rule (overhangs
  follow the wall, gables rise as usual) but each rising piece steps
  along the diagonal. One diagonal piece per build is often enough; a
  whole diagonal building can get busy.
- **Height.** Stack small pieces on top of the base shape, add a small
  tower, vary heights along a row. Slope streets and roads gently.
- **Balanced asymmetry.** When one side is heavy, add a smaller tower or
  wing on the other, never a mirror copy. Bump small pieces out of a
  wall rather than keeping walls flush with corner posts.
- **Mixed shapes.** Cylinders among boxes, a dome flanked by
  rectangular wings. Repeating one shape makes every part look the same
  and makes places harder to tell apart.
- **Weight.** A foundation wider than the body; a stone base and a dark
  bottom line under a top-heavy upper storey. Air left in tower supports
  adds height without bulk.
- **Scale between parts.** If one part dwarfs another, add levels to the
  small one.
- **Blank walls.** Break them with shape (a dormer, an extra roof, a new
  segment, a balcony), not only with stairs and slabs. Split one huge
  window into several.
- **Off-axis.** Set some pieces at an angle (sails, a crane, a wing) so
  the build is not all 90 degrees.

## Roofs

- Contrast the roof with the walls so they read separately; avoid a
  stone roof over a stone base.
- A-frame with a slab flick at the gable end; steep and shallow A-frames
  mixed in one group; Nordic A-frames running down to the ground.
- Cylinders take a wizard-hat cone; domes sit on evenly spaced pillars
  with small inclined pieces on top; onion domes on round bases.
- East Asian roofs: slabs on the shallow lower slope, stairs higher to a
  point, a curve at the eaves, one ornament exaggerated.
- Vary roof lines on one building (a curved triangle under a sharp one,
  an upside-down U over a door, an upturned corner over a window).
- Glass and skylights for an airy greenhouse; slab "corrugated" roofs;
  blocks with interesting bottom faces as roof texture.

## Transforming an existing build

1. Extend the footprint in placeholders to add height and depth.
2. Keep one recognisable original trait (the roof form, an L-plan, a
   material) so the origin still shows.
3. Declutter: remove noisy detail and noisy colour first; keep the
   shape if it works; smooth wonky parts by converting them to one
   placeholder block and reshaping.
4. Carry one theme across every building in the group, then add one
   landmark so the group has a hierarchy.

## In generator code

- **Roles, then palette.** Build cells as `(x, y, z) -> role` (`"wall"`,
  `"roof"`, `"trim"`, `"foundation"`, `"balcony"`) and resolve roles to
  blocks at emit time. A `BLOCKOUT = True` run maps roles to Pearl's
  placeholder blocks, so the massing can be reviewed in game before the
  palette run; the two runs must differ only in block names.
- **Diagonal walls.** Walk the wall with a unit step of `(1, 1)` or
  `(1, -1)` in x/z; for each wall cell, the overhang cell is the wall
  cell plus the outward normal (one of the two orthogonal neighbours),
  and the gable height is a function of the distance along the
  perpendicular axis, exactly as on a straight wall.
- **Round forms from a radius profile.** Describe a tower, dome or onion
  as `r(y)` and fill each layer as a disc of that radius; the
  wizard-hat roof is `r(y)` shrinking to 0 with a slight concave curve,
  the onion is a bulge then a taper. Use the same profile function for
  every tower in a group and vary only its parameters.
- **Asymmetry as data.** Describe secondary pieces (wing, small tower,
  bump) as a list of offsets from the main mass with their own sizes;
  assert that no secondary piece mirrors another across the main axis.
- **Keep a transformed build's silhouette.** When restyling a surveyed
  existing building, copy its occupied-cell set first and only add to
  it, then assert the original outline is still a subset.
