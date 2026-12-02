---
name: mc-generator
description: Use whenever a Minecraft build is planned or written down for the world.
---

# Writing builds as scenes

A build is written as a **scene definition**, never as code. The scene says
what goes where; the project's engine (`python3 -m bridge scene`) turns it
into blocks with tested parts and refuses it if any water would escape.
Follow the project's own conventions (its `CLAUDE.md`, or what the prompt
says) for the site file and where the scene lives.

## The workflow

1. Read the site file from the survey and look at its two pictures.
2. Start from the closest example scene in `app/generators/scenes/` and
   list the steps with `python3 -m bridge scene --ops`.
3. Write the scene as JSON, one pass at a time: shape first (land or
   massing), then water and the big forms, then detail, then planting.
4. After each pass: `bridge scene <file> --site <site> --dry-run`, then the
   same without `--dry-run` (add `--say "<the request>"`). The pass rises
   in the world in a few seconds.
5. If the build needs something no step does, use `boxes` (the same lines
   as `bridge spec`) for it and say in your reply which step is missing.
   Do not write Python.

## Patterns, as settings

- **Seed** every scene (`"seed": n`) so a rerun is identical.
- **Gradients as ordered palettes.** Palettes run dark to light; touches mix
  two neighbours. Uniform mixing of unrelated blocks reads as speckle.
- **Strokes.** A stroke of [3, 1] lays horizontal touches (water, sand); [1, 3]
  upright ones (reflections of trees); [2, 2] blotches.
- **Restraint as numbers.** Counts (willows, pad groups, clumps, shrubs) are
  settings; keep them modest and say why if you raise them.
- **Light from one side.** Give trees a `sun` direction so their lit side is
  lighter; keep shadows coloured, not grey.
- **Block states explicit** in `boxes` lines: facing, half, axis, waterlogged.

## Checks

- Look at the survey pictures before and after.
- The engine checks water; you check the look: silhouette, palette, and that
  nothing outside the box or behind the player changed.
