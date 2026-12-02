---
name: bdubs-landscape
description: Use when setting a Minecraft build into its surroundings or laying out how people move and look - custom trees, bushes, hedges, flower beds, gardens, fields, water features, paths, village layout, picture frames and sightlines, or the detail pass that makes bare ground look lush. BdoubleO100's beautification pass, tree rules and world-path composition, with how to express them in generator code.
---

# Trees, gardens, paths and views

Source: `docs/builders/bdubs.md` (Mb0FJyEq_9A, RyFPKz6_okE,
wYEb7FqqVcA, tLP65U2dIaE, s2xNK4RZut4, zxPf9Ah1row, 7jT6ryCWGeo,
NcgfFEEZXNY, CtLcJyTb9RE, yFmDbTe-b7I, uddG1B_iZEU).

The landscape sets a build off. If a build looks dropped on the ground,
put a tree next to it.

## Trees

- **Trunks are gray**, leaning brown: tuff with its walls, slabs and
  stairs; acacia wood; a little brown.
- **Branches near horizontal** are strong; at 45° they are weak. Mostly
  strong ones, one exception for interest. Branches split toward the
  tips and end in fences. Bend one to frame the building beside it.
- Scale by feel: from underneath it must feel tall.
- **Birch**: diorite walls for the trunk; oak leaves with birch leaves
  as the shadow tone, grass tufts for fluff, a fern; lean the shape to
  one side.
- **Giant tree**: azalea leaves; glow lichen under it if the shade gets
  too dark; smaller trees round it to tie it in.
- **Glass droop**: glass blocks then panes under the canopy edge soften
  the outline from far away. Apply to a whole group or to none.
- **Small trees**: three fences and a sparse leaf top; a log under a
  small flowering tree as a root; walls and slabs to thicken a trunk.
- **Arborvitae**: tall pointed spruce-leaf columns with birch leaves
  mixed in to break the repeat.
- Mix leaf types for different greens.

## The beautification pass

1. Bone meal the grass (lush places only; it is wrong in formal or
   modern settings).
2. Sheared leaves placed singly and sparsely as bushes.
3. A single cobblestone here and there on the surface as stones.
4. A few double tall grasses; mushrooms only where it is dark.
5. A small water feature: a fall into a pool that runs under the path.
6. Optional: buttons as pebbles. Leaves on grass as clover patches.

Stop when it feels lush. Take time looking at the spot from the path.

## Gardens and fields

- **Flower beds**: some grass and a leaf or two among the flowers; tier
  them down a slope behind retaining walls; half slabs to set a bed off
  from a stair.
- **Hedges**: trimmed squares and circles, pink petals at the foot.
- **Rocks**: stairs and blocks with a vine.
- **Colour fields**: one colour family (reds: tulips, poppies, rose
  bushes, deeper red leaves, orange to blend). Soften the edge where two
  strong complementary colours meet.
- **Rolling farmland**: fields outlined by leaf hedges and bushes,
  filled with grass or crops for their colour from far away; one or two
  accent fields; small trees for scale. Avoid very bright fills (dry
  grass, massed firefly bushes).
- Firefly bushes and other glinting plants singly, tucked away.
- An empty spot with no building idea gets trees.

## Paths and layout

- **Curve the path.** Straight is function; curved is form.
- **Picture frames** along every path: a V of hills, an arch, a cave
  mouth, a bridge between two buildings, a framed tree. The path points
  the eye into the frame. Clearing a hill to open a view is fine if a
  new frame closes it again.
- Mix far views with close detail (a low stone wall, a broken cart).
- **Leading lines**: a slope and a path in a contrasting colour both
  pointing at the landmark.
- **Rest for the eye**: plain buildings or quiet ground between busy
  ones. Tie a mixed district together with one repeated element.
- **Glimpses**: let the landmark show through gaps on the approach.
  Small houses near a big build give it scale.
- **Keep sharp edges** as cliffs, rocks and walls that force level
  changes and stairs. Build up and down, not only out.
- Spread buildings with wide roads so the place can grow.
- Small props spread through a village: a farm plot, hives, a fire
  pit, a statue, a pool.
- Judge everything from ordinary walking-by traffic, then from far away.
- Mock up a plain box at full size on a site to test the scale.

## In generator code

- **Branch angles.** Generate branches as (start, direction, length)
  with the elevation angle drawn mostly from 0° to 25° above horizontal;
  allow one branch per tree above 40° behind a named constant. Child
  branches start in the outer half of the parent and shorten by a fixed
  ratio; the last segment becomes fences.
- **Trunk palette by exposure.** Tuff on sunlit faces, acacia and the
  brown accent in shade; stairs and walls where the trunk tapers.
- **Two-tone canopy.** Fill leaf clusters, then give cells in the lower
  third of each cluster (or with no sky above) the shadow leaf; add
  grass or fern on top cells by a small seeded fraction.
- **Glass droop.** For canopy-edge cells with air below, add glass one
  below and a pane under that, on a seeded fraction, for every tree in
  the group or none.
- **Scatter with caps.** Bushes, stones, tall grass and mushrooms from a
  Poisson-disc sampler with per-kind caps per area in named constants;
  mushrooms only where the light estimate is low.
- **Flower-bed mix.** Fill beds from a weighted list (flowers mostly,
  grass a tenth, leaves a few) chosen per cell from smooth noise so
  colours clump.
- **Paths.** Route with a spline through waypoints placed at the
  picture-frame viewpoints; widen at the viewpoints; record each frame
  in the generator's header so a review can walk them.
