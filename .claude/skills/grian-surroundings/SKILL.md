---
name: grian-surroundings
description: Use when shaping or generating the ground around a build in Grian's style - hand-made hills and cliffs, ponds and waterfalls, blending worked ground into natural terrain, rocks, custom oak/pine/birch trees, paths and streets, bridges, gardens and patios, fitting a build to its biome, and turning a build into a ruin.
---

# Ground, trees, paths, bridges

Source: `docs/builders/grian.md` (ZG88g1Gbc20, 4vCYV-aqG7Q,
TRVIFdGT1eY, AfxKpCvZRh8, 9rZ9X_xf1Og, eTzaV3-QwA0, _vbNeYh3C54,
HUzggMjVze8).

A build that sticks out of flat ground looks pasted in. Every build
gets a transition: a path from the door, a garden or farm or patio,
plants replaced, a custom tree.

## Terraforming order

1. Prep: tidy and roughly flatten.
2. Visualise: decide hill, cliff, water.
3. Wire-frame: dirt cross-sections of each hill, no two sides alike.
4. Connect layer by layer.
5. Decorate: path, rocks, trees, plants.

- Hills: each layer larger than the one above. No more than three,
  possibly four, straight diagonal steps running; break them with one
  or two flat steps. Pair a steep side with a gentle side of low hills
  1-4 high spread wide.
- Cliffs: draw the edge line first, then fill. The face rises straight,
  then overhangs. Nooks and holes, but sealed from the hollow inside.
  Andesite mixed into stone; cobblestone and mossy cobblestone near
  water. A plateau top gets several layers of dirt, not one.
- Water: in an existing dip; a waterfall off the cliff. Still source
  blocks only; never leave flowing water by mistake.
- Blend the worked edge into natural terrain so the boundary is hard to
  find.
- Rocks: cobblestone with its stairs and slabs, soul sand round the
  base; sunk into the slope, not sitting on it. Single slabs as stones.
- Plants in patches with tall grass; never everywhere.

## Biome fit and ruins

- Plains: flowers, a custom tree, log piles.
- Swamp: darker blocks, vines and leaves over the build, rocks, a dark
  dirt path.
- Snow: snow layers piled against walls, icicles, chimney smoke.
- Ruin: break holes and drop the broken blocks on the ground, stairs of
  the wall block in the breaks as cracks, vines in the cracks, leaves
  over all.

## Trees

- Custom beats vanilla next to a build. Branches first; they decide the
  tree. Several variants at different heights; never one tree repeated.
- Oak: thick base, taller than vanilla, branches filling the space
  round the top with air between trunk and tips; leaves on the tips;
  outer leaves touch only diagonally; a second leaf type mixed in
  subtly; all-bark wood blocks for the trunk.
- Pine: tall trunk, flared base rising unevenly; branches pointing
  down, long at the bottom, shorter up, none at the top; leaves draped
  over; gaps where the trunk shows.
- Birch: branches up and diagonally out; a wispy leaf ball; a few
  branches underneath to round it.
- Small oak: fences and slabs as branches, going up as well as out.

## Paths and streets

- Country: grass to path blocks with grass left in at random and a few
  off the line; coarse dirt, gravel, cobblestone mixed; wood slabs set
  in. Uneven log-and-fence edging with slabs.
- Street: sunk one layer, stair kerbs, a slab of another block between;
  full-block gutters; wall-block lamp posts.
- Curves: inner edge first, outer at a measured constant width.
- Slopes: slabs, no jumps. Avoid diagonal paths (spiky).
- Repeated patterned paths: one profile, repeated.

## Bridges

- Ends at the same Y; mirror from the centre.
- Small: two log rails, slabs stepping down to the middle in two
  colours, fences above.
- Arched: an even arch smoothed with slabs, a lipped deck; always
  detail the underside (a matching arch below, V-shaped log braces, a
  post at the crown).
- Large stone: frame one back and fill; thicken the main arch with
  stairs and slabs; small arches either side to break the face; a
  recessed course with trim and a colour band; pointed shapes along the
  parapet; gates at the ends.

## Extras

Patio or deck round half the build, a pergola (log posts with slats),
a pool, climbing plants (mixed leaves and vines), a false lawn of green
blocks. Signs work as slats.

## In generator code

- Hills: build from a target outline per layer, each layer an inset of
  the one below by a seeded amount; after generating, scan each radial
  line and break any run of more than `MAX_DIAGONAL = 3` one-up
  one-out steps with a flat step.
- Blend: weight the generated height against the surveyed natural
  height with a falloff from the worked area's edge, so the seam
  disappears.
- Rocks: place the rock's base below the surveyed surface (sink depth
  as a constant) and ring it with the dark base block.
- Trees: a seeded function per species that grows branches first
  (lists of segments), then places leaves at branch tips, rejecting an
  outer leaf with a face-neighbour leaf; derive each tree's seed from
  its position so no two match. Mix the second leaf type at a low named
  rate.
- Paths: build from a centreline; sample the inner edge and offset by
  the width along the normal for curves; on slopes, half-step heights
  become slabs.
- Water: place source blocks only, then confirm none is left flowing.
- Survey the real ground first and keep clear of routes.
