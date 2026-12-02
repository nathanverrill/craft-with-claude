---
name: pearl-landscape
description: Use when shaping terrain, paths, gardens or trees around a Minecraft build in PearlescentMoon's style - clearing to a clean canvas, flowing grass slopes with earthy steeps, overhangs and natural bridges, views framed by terrain, coarse-dirt path edges, second grass shades, custom trees with a leaf gradient, palm and spruce assets, and gardens at every door.
---

# Terrain, paths, trees and gardens

Source: `docs/builders/pearl.md` (5-Y0FC0e3Vk, zAuC6f1Lpzk, HqJURo1hDfc,
W9DWtG5GM6k, r2NS8gq1ZO4, 1kVWsUO5Rg4, 9uK93Cq7_FU, KWnPsLZ-By4,
YQhdrYXLShQ, bIVr4bLx35Q, 16P8LewURmU, -GQ57eeQevY, TOC1T69whW8,
4_BlpCtMfbw, _xpvOE7Tl9M).

## Terrain

- Clear the site to a clean canvas (vegetation, rocks, loose grass), and
  keep the cleared stone for custom rocks.
- Build terrain around the paths that already exist.
- Gentle slopes: grass sections that flow into one another. Steep faces:
  an earthy palette (terracotta, acacia wood, granite). Pearl keeps
  returning to oranges against greens.
- Overhangs, juts and natural terrain bridges give shape; grass lips
  that overlap an edge stop terrain reading as a blob. A shape seen only
  from one side is a pleasant surprise.
- Frame views: a hole in the terrain framing the next landmark; cliff
  walls that steer the eye; gaps between tree clumps that keep sightlines
  to the main buildings; a tree leaning towards a landmark.
- Melt builds into the land: extend a stone platform, add a foundation
  into the slope, pile snow or sand against walls.
- Spread materials: a few small ruin pieces away from a stone mass; a
  wood fence carrying timber through a stone scene.
- Everything reachable on foot, with paths between levels and several
  ways in and out of each building.

## Paths

- Curve paths and roads; straight ones are stale. A path cutting down a
  hill invites exploring.
- Edge a path with coarse dirt before the grass; step coarse dirt to sand
  with birch wood; match slabs to the path's colour.
- Stone for an established place, dirt for a rough one; dirt patches on
  stone paths show worn shortcuts.
- Keep paths quieter than the buildings beside them.

## Ground cover

- Mix green concrete powder into grass for a second shade; brown concrete
  powder into dirt paths; birch planks into sand for shading.
- Mix bushes, ferns and tall grass into crop fields so they are not flat
  blocks of crops.

## Trees

- Replace generated trees with custom ones; a custom tree makes a scene
  feel held rather than placed on the terrain.
- **Leaf gradient by height**: spruce leaves low, birch in the middle,
  oak or acacia (or jungle) at the top: darker below, brighter above.
- Jungle-style trees: curving, intertwining branches with small tufts on
  top. Add custom branches to an existing trunk.
- Keep a set of reusable trees per setting: small spruce-like village
  trees, palms (tall and fluffy for deserts), birches that look like real
  ones, leafless trees that curl over a figure.

## Gardens

- A garden at every building: leaf-block bushes, fences with leaves on
  top as small trees, flowers chosen to suit the building's colours,
  berries, ferns.
- Outline gardens with lectern or stone-wall edging.
- Plant roofs (moss with flowers) on garden or flower buildings.

## In generator code

- **Slope to palette.** From the surveyed or generated height map,
  compute slope per column (max height difference to the four
  neighbours). Below a threshold, grass with a second-shade mix chosen by
  smooth noise; above it, step through an ordered earthy list by slope
  and height.
- **Overhang lips.** At the top edge of a steep face, extend the grass
  layer one block outward over the face wherever smooth noise is above a
  threshold, so the lip is irregular. Concrete powder and sand fall:
  place them only on a solid cell.
- **Path edging.** Treat the path as a set of cells; the ring one cell
  outside it gets coarse dirt (where the neighbour is grass) or the
  intermediate block (where it is sand), never a uniform border.
- **Curved paths.** Generate the centreline as a smooth curve through
  waypoints, rasterise it, and widen it by a radius that varies slowly
  along its length.
- **Leaf gradient.** For each canopy cell, choose the leaf type from its
  height within the canopy (bottom third spruce, middle birch, top oak or
  acacia), with smooth noise moving the band edges a block or two. Set
  `persistent=true` on all placed leaves.
- **Tree library.** Write each custom tree as a seeded function
  `tree(x, y, z, rng, size)` returning cells; place them by a list of
  sites that respects the sightline gaps, and cap the count in a named
  constant.
- Keep the ways in and out walkable after any terrain change near
  them.
