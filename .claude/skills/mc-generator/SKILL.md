---
name: mc-generator
description: Use whenever a Minecraft build is written as code - a Python generator that emits setblock/fill commands for terrain, structures, trees, caves or decoration. Patterns that carry a builder's visual method into code (seeded RNG, survey first, gradients by value, smooth noise, restraint constants) and the checks to run on the output.
---

# Writing builds as generators

Follow the project's own conventions (its `CLAUDE.md`) for where
generators live, how the terrain is surveyed and how the output reaches
the world.

## Patterns

- **Seed every RNG** (`random.Random(<n>)`) so a rerun is identical and a
  review can compare runs.
- **Survey first.** Read real floor, ceiling and surface heights with
  the project's survey tool into a site file and build to the terrain,
  not over it. Keep explicit keep-out boxes for routes, stairs, water
  channels and anything that must stay reachable.
- **Gradients as ordered lists.** A palette is a list dark to light;
  pick the index from a value (height, distance to an edge, exposure to
  a light source) plus smooth noise, never `random.choice` over the whole
  list. Uniform random mixing reads as speckle ("block vomit").
- **Smooth noise, not white noise.** Sums of low-frequency sines or
  value noise give splotches; threshold a field for blotches.
- **Light from above.** Lighter blocks where sun or a light shaft falls,
  darker in recesses and under overhangs.
- **Leaf rule.** When placing canopy leaves, reject a cell whose six
  face-neighbours already hold a leaf, allowing diagonal contact; loosen
  by a stated fraction if the canopy reads too thin.
- **Restraint as numbers.** Cap counts (statement trees per field,
  boulders, props, specks) in named constants so a review can turn them.
- **Cells, then commands.** Build a dict of `(x, y, z) -> block` first,
  then emit. Emit in order: solids, carved air, fluids, then decoration
  bottom-up (wood, leaves, ground plants) and hanging decoration
  top-down, so nothing needs support it does not yet have.
- **Runs into fills.** Merge consecutive identical cells along one axis
  into `fill` commands; keep each command inside the loaded chunks.
- **Block states explicit.** Write facing, half, axis and waterlogged
  states; defaults rarely match what was intended.

## Checks on the output

- Render the output (top-down and side sections) and look at it.
- Assert the invariants the design depends on (an opening sits over its
  pool, a stair reaches the floor, a path never meets a wall).
- Count commands and cells changed; diff against the survey to confirm
  nothing outside the build box moved.
- Run the project's route and reachability checks if it has them.
