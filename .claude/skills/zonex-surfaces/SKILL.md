---
name: zonex-surfaces
description: Use when choosing blocks for, texturing or generating any large surface in zOnex's style - the mass/edge/accent palette, parallel edge lines that step between colours, banded weighted gradients, panels with a glowing centre, cracked walls lit from behind, shading baked in by light direction, ores as texture, relief ornament, and weathering. Also for fixing a wall that reads as a flat or uniform dark mass.
---

# Palettes and large surfaces

Source: `docs/builders/zonex.md` (QeDLVQH1PdI, A6HheRSWdXA,
faHLMrqjgEs, YyjyX4u4-yM, YbLDZGAZ9Yc, Fkw71C0oRRc, PJH-ARQcED0). Where
the captions give the blocks but not their order, the order below is a
working one by brightness and says so.

## Palettes he used

| Look | Mass | Edge | Accent | Texture and transition |
|---|---|---|---|---|
| Villain's fortress | blackstone | smooth quartz + stairs | redstone block | calcite in the quartz; black glazed terracotta, gilded blackstone |
| Treasury | smooth quartz | deepslate tiles | gold, diamond block | calcite, diorite; obsidian ceiling |
| Nether citadel | blackstone, black wool | nether bricks (regular, cracked, chiseled, red) | raw gold block, gilded blackstone, gold block | red core, waxed copper, red and orange wool |
| Black desert | black wool, black concrete | coal block | deepslate coal ore | mud, blackstone, deepslate bricks and tiles |
| Bone | smooth quartz, bone block | chiseled quartz | coal ore beneath | mushroom stem, diorite, smooth stone |
| Sewer | deepslate below, stone above | deepslate tiles | waxed copper, copper bulb | dirt, dripstone, deepslate iron ore, smooth basalt, tuff |

Rules that recur:

- A one-colour surface is several blocks of that colour's family, never
  one block. White: smooth quartz, calcite, diorite, quartz bricks.
  Dark: blackstone and deepslate variants. Nether brick: all four
  variants together.
- Mix ores into rock and bone as flecks.
- A cheaper block that reads the same from far is fine: deepslate tiles
  for netherite, gray glazed terracotta for bedrock.
- Reject a block that is "too bright" or "too high contrast" for its
  neighbours.

## Edge lines

Between an edge and a panel of very different colour, lay parallel
lines one block wide that step from one to the other. His megabase,
outside in: smooth quartz with calcite, redstone block, black glazed
terracotta, gilded blackstone, blackstone. He added the middle two
because red straight to black was "a bit harsh". Detail lives at the
edges; the panel stays calm.

## Banded gradients

1. Order the blocks by brightness.
2. Work in bands across the direction of change (rows by height on a
   wall, rings from a centre on a panel).
3. Each band is a weighted mix of its own block and its neighbours'.
   His sewer row: "70% dripstone and 20% dirt", the rest the next
   block up.
4. If two neighbouring bands jump, add a block between. Two steps is
   not a gradient; he used 10 blocks on the Nether base and wanted
   more.
5. Use smooth noise to wobble the band edges, not per-block random.

Working gradients (order ours, blocks his):

- Black to red: coal block, black concrete, black wool, black glazed
  terracotta, blackstone, cracked nether bricks, nether bricks, red
  nether bricks, netherrack, crimson hyphae.
- Waterline up a dark wall: dirt, dripstone block, deepslate iron ore,
  smooth basalt, deepslate tiles.
- Stone darkening downward over four rows: stone, andesite, stone
  bricks, cracked stone bricks, tuff.
- Blue accent, dark to light: crying obsidian, blue concrete, lapis
  block, light blue concrete, packed ice, blue ice, diamond block.

## The panel with a glowing centre

Inside each frame: brightest and reddest on the centre line, darkest
against the outline. "what we want is the middle to be red and the
edges dark." Use a lit block down the core where the world's light
rules matter.

## The cracked wall lit from behind

1. Make the wall two or three blocks thick so there is depth.
2. Paint the face with a dark gradient.
3. Cut cracks through the face, even in spacing and varied in size,
   branching; working: a crack every 8 to 14 blocks, 1 to 2 wide.
4. Behind the cracks put a lit layer (magma, shroomlight, glowstone)
   with its own gradient, hotter toward the middle of each crack.
5. Shade the face by a light direction (below).
6. Close top and bottom with a plain dark ring one block proud.

Only the visible shell is placed; the wall is hollow.

## Baked shading

Pick a sun direction. For each surface cell take how much it faces the
sun and move it lighter or darker along the gradient. He does this for
whole islands ("where I am right now is the sun"), for dune crests
(coal on the shadow side, a lighter black on the lit side) and for
bones (coal ore on every underside). Do it before any detail.

## Breaking a "dark uniform mess"

In his order:

1. Gradient across each panel.
2. Ornament in the accent material, one block proud, spread evenly
   over the whole surface: curved lines against the straight frame.
3. Second-colour details (red, copper) in small amounts.
4. Cracks in the outlines.
5. Crumble: at peaks and pillar feet let the outline break into
   separate blocks that thin out over 3 to 6 blocks (working).

Prefer depth to noise: pillars at different projections, a second
layer, columns in front of a plain wall. Keep a wall plain if something
bigger will stand in front of it.

## Motifs carry across

Repeat the wall's cracks, the ornament and the pillar head on every
other part of the project (bridges, canyons, a hub) so separate
structures read as one.
