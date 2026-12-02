---
name: zonex-build
description: Use whenever a large build is designed, generated or reviewed in zOnex's style - megabases, fortresses, towers and bridges, halls, ring cities, sewers, custom biomes and islands built as one planned project. zOnex's method end to end - one sentence for the look, three blocks with fixed roles, layout and wireframe before walls, broad shape before detail, strict symmetry, gradients and weathering last - and a review pass. Load the topic skill for the part being built.
---

# Building in zOnex's style

Source: `docs/builders/zonex.md` (all 13 videos, read from captions).
zOnex builds very large planned projects. Nothing is freestyled: the
whole thing is designed first, then placed exactly. He rarely states a
dimension, so sizes below marked "working" are ours, chosen to keep his
proportions at a scale a generator can place.

## Before any blocks

1. **One sentence for the look.** His are "a massive building with dark
   walls sharp white edges and plenty of red accents" and "white with
   black accents and decorated with lots of precious materials". Write
   one and hold every later choice to it.
2. **Three blocks with fixed roles:** a mass, an edge, an accent. The
   theme picks them, not taste. Everything else is texture or
   transition and comes later.
3. **One focal point.** A portal, a trophy, a central tower, a giant
   skeleton. Everything else is arranged around it and points at it.
4. **Symmetry.** Design one quarter (or one side) and rotate it. Any
   detail added in one place goes in every matching place.
5. **Reserve space** for what comes later: a margin round the building,
   room under a floor, plots for landmarks, headroom under the height
   limit.
6. **Scale by contrast.** Decide what small things will stand beside
   the big one. A mass alone in empty space reads small.

## Order of work

1. **Layout.** The plan as single-layer lines: every wall, room, street
   or zone. Walk it before going on.
2. **Frame.** Raise the corner points and join them into outlines.
   Build sloped lines from the top down so they land where intended.
   (`zonex-megastructure`)
3. **Fill.** Close each plane with one block. Block out circulation and
   rooms in placeholder blocks.
4. **Basics.** Thicken the outlines, add the secondary towers, cut the
   entrances. No colour yet.
5. **Gradient and edge lines.** (`zonex-surfaces`)
6. **Ornament in relief**, then second-colour details.
7. **Cracks and crumbling edges** last.
8. **Interiors** in their own order. (`zonex-interiors`)
9. **Surroundings:** small pieces first, the hero piece last, ground
   cover and plants after structures. (`zonex-landscape`, `zonex-city`)

Test one unit before repeating it: one tower, one column, one house,
one patch of street. Design a repeated element once and multiply it.

## Scaling down

His builds are hundreds of blocks across. At 40 to 120 blocks keep the
ratios, not the counts:

- Outlines 2 to 3 thick on a wall 15 or more wide; 1 thick on anything
  under about 9 wide (he rebuilt a small part whose edges were "a bit
  too thick"). Working values.
- Few big parts. Four corner towers and one to three between read
  better than many small ones.
- Tallest towers on the corners; the middle lower.
- Keep the accent to under about a tenth of the visible surface
  (inferred from his counts: 200k redstone on 2.5M blackstone).

## Review

Look from far, from near, from walking height, by day and by night.

- Does it match the one sentence?
- Does the eye go to the focal point?
- Is every detail repeated at every matching place? Is anything meant
  to be centred off by a block?
- Is any large surface one block, or flat? ("it really hurts my heart
  that nothing is really textured here")
- Is any transition between two colours a hard jump? Add a block
  between.
- Is anything empty: a long wall, a floor, the air round the mass?
- Is it too clean? Let peaks and pillar feet crumble.
- Does a symmetric front read as a face by accident?
- Is the way in level and direct, and is the most-used room the
  largest?
- Does it still look right without shaders?

Patterns for writing builds as seeded generators are in `mc-generator`.
