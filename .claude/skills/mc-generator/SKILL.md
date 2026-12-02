---
name: mc-generator
description: Use whenever a Minecraft build is written down for the world.
---

# Writing a build as a cube of blocks

You get a brief and a cube: where it is, its size and what it holds now (a
grid from `bridge cube`: the land, an earlier build, a statue to repaint).
Decide what blocks the cube should hold and write them as a grid file,
usually by editing the one you were given. `bridge put` places it.
Follow the project's conventions (its `CLAUDE.md`, or your prompt) for file
names and the exact commands.

## The grid

```json
{"name": "Stone hut", "size": [5, 4, 5],
 "palette": {".": "air", "#": "cobblestone", "o": "oak_planks", "^": "oak_stairs[facing=south]"},
 "layers": [["#####", "#ooo#", "#ooo#", "#ooo#", "#####"],
            ["#####", "#...#", "#...#", "#...#", "##.##"]]}
```

- `size` is [width, height, depth]. `layers` go bottom up; each layer is rows
  from the near edge (where the player stands) away; each row is cells from
  the player's left to their right. The middle of each row is straight
  ahead of the cube's spot.
- A space leaves that cell as it is, so write only what changes; a short row
  or layer leaves the rest alone. `.` is air: it clears.
- Start from the current cube's grid: the ground, water, trees or the build
  to change are already in it. To repaint something, change its blocks and
  leave its shape.
- One character per block, up to about 90 kinds. Write block states in the
  palette (facing, half, axis, `persistent=true` on leaves).

## Patterns

- **Shape first.** Put the rough massing as the first grid, then a grid per
  pass (roofs or water, openings and detail, planting), each put as soon as
  it is written.
- **Gradients as ordered palettes.** Pick neighbouring blocks dark to light
  and change them with height, light and distance to an edge; uniform
  mixing of unrelated blocks reads as speckle.
- **Light from one side.** Lighter where the sun falls, darker in recesses.
- **Restraint.** A few statement pieces; keep the quiet parts quiet.
- **Small cubes.** A grid is one character a block: split a big build into
  several cubes rather than one huge file.

## Checks

- Read your grid back as the player would see it: the bottom layer on the
  ground, the near row in front.
- After putting it, survey or look again and fix what is plainly wrong.
