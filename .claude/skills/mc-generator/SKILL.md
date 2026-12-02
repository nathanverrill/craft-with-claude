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
 "layers": [["CoCoCoCoCo", "CoOpOpOpCo", "CoOpOpOpCo", "CoOpOpOpCo", "CoCoCoCoCo"],
            ["CoCoCoCoCo", "Co......Co", "Co......Co", "Co......Co", "CoCo..CoCo"]]}
```

- Every block is a two-character code from the project's central list,
  the same in every grid: `St` stone, `Sa` sand, `Co` cobblestone, `Op` oak
  planks, `..` air, `~~` water. Your palette skill lists the codes for your
  style; `python3 -m bridge blocks <words>` finds any other
  (`bridge blocks spruce stairs south`). A block with settings no code has
  goes in the grid's own `"extra": {"!a": "oak_trapdoor[facing=east,half=top]"}`.
- `size` is [width, height, depth]. `layers` go bottom up; each layer is rows
  from the near edge (where the player stands) away; each row is codes from
  the player's left to their right. The middle code of each row is straight
  ahead of the cube's spot. Facings in block settings are world directions.
- Two spaces leave that cell as it is, so write only what changes; a short
  row or layer leaves the rest alone. `..` is air: it clears.
- Start from the current cube's grid: the ground, water, trees or the build
  to change are already in it. To repaint something, change its codes and
  leave its shape.

## Patterns

- **Shape first.** Put the rough massing as the first grid, then a grid per
  pass (roofs or water, openings and detail, planting), each put as soon as
  it is written.
- **Gradients as ordered palettes.** Pick neighbouring blocks dark to light
  and change them with height, light and distance to an edge; uniform
  mixing of unrelated blocks reads as speckle.
- **Light from one side.** Lighter where the sun falls, darker in recesses.
- **Restraint.** A few statement pieces; keep the quiet parts quiet.
- **Small cubes.** A grid is two characters a block: split a big build into
  several cubes rather than one huge file.

## Checks

- Read your grid back as the player would see it: the bottom layer on the
  ground, the near row in front.
- After putting it, survey or look again and fix what is plainly wrong.
