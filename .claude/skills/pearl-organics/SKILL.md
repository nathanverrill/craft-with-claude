---
name: pearl-organics
description: Use when building or generating a creature, figure, statue or other organic sculpture in Minecraft (a dragon, an animal, a fish in a fountain, a giant tree creature, a mythic figure) in PearlescentMoon's style - sketch build, spine line, rough bulk, refinement, asymmetric mid-motion poses, follow-through tails, fins and wing webbing, spheres, glass softening and shading by light.
---

# Organics and statues

Source: `docs/builders/pearl.md` (HqJURo1hDfc, dgW8_wfzm7M, bzNl9ZDJzvE,
dI5gYxVJlus, r2NS8gq1ZO4, 16P8LewURmU, gUuA0xMFxiM).

Pearl started as an organics builder; this is the core of the style.

## Process

1. **Sketch build.** Make a small version first and use it as the
   reference for the large one.
2. **Spine.** Lay a line for the flow of the body (or wireframe the
   whole pose) before any volume.
3. **Rough bulk.** Throw volume along the spine quickly, without
   refining; let the first instinct place it.
4. **Refine.** Step back (or watch from a second camera), smooth the
   angles until the form is coherent, and fix proportions. Heads are
   usually too short at first; move them up. Limbs often need
   lengthening.
5. **Pose check.** Is it static? Raise a leg, lift a paw, tilt the head,
   bend one arm more than the other. Mid-motion beats symmetry.
6. **Base colours, then ground, then texture.** Paint colour groups,
   place the terrain so the pose has something to stand on, then shade.
   Rotate the whole piece if the pose reads better from the main view.

Use a placeholder block (lapis) over hollows while reshaping; dark
blocks hide the shape.

## Form

- **Follow-through**: a tail trails where the body was and shows the
  motion; curve it, never straight.
- **Fins and hair**: long, thin curving lines that follow the body, then
  layers flowing out from each fin's centre for volume, like strands.
- **Wings**: webbing curves as if catching wind; spread wings read
  majestic.
- **Spheres** for round bodies (chicken, pufferfish, egg, guardian):
  build one quarter of the top half, repeat it round, flip it for the
  bottom.
- **Small scale**: blocks used for what they look like - dragon heads
  turned inwards as toes, end rods as fangs, dripstone as teeth, black
  concrete in holes for darkness, campfire smoke from nostrils. A tiny
  statue's face is hard; keep it simple.
- A statue need not look like heavy carved stone: a pose gives it
  character.
- Give it context: a branch, rocks, seaweed, a ground plate that suits
  the creature.

## Colour

- Shade from the light: dark in crevices and undersides, light where the
  sun falls; a contrasting underbelly; darker tips on wings.
- Stained glass on edges softens fur, feathers, fins and eyes.
- Bridge two hues with an in-between block (prismarine between blue and
  green).
- Repeat an accent colour in a second place on the figure.
- No percentage-random fills: they read as noise, not form.

## In generator code

- **Spine as a curve.** Define the spine as a list of control points and
  sample a smooth curve (Catmull-Rom or a quadratic Bezier) at about one
  point per block. Give each sample a radius from a profile (thick chest,
  narrow waist, tapering tail), and fill every cell within that radius
  of the curve. Limbs, neck and tail are further curves branching from
  spine samples.
- **Pose by parameters.** Keep joint angles in named constants; set left
  and right limbs to different angles, and assert they differ, so a
  rerun cannot quietly become symmetric.
- **Follow-through.** Bend the tail's control points opposite to the
  direction of motion, increasing with distance from the body.
- **Fins and webbing.** Sweep thin (radius 0 to 1) curves from the body
  outward, then add shorter strands fanning from each fin's root; for a
  wing, offset the membrane cells along the wing normal by a small
  parabola so it bows.
- **Shading.** For each surface cell, estimate the outward normal from
  the occupied neighbours and take its dot product with a fixed sun
  direction (from above and one side); combine with an occlusion term
  (solid cells within 2 blocks) and map to the group's dark-to-light
  list. Put glass variants on cells whose normal points away from the
  body's centre at fins and fur edges.
- **Refine pass.** After filling, remove isolated single cells and fill
  single-cell pits (cells with five or six solid face-neighbours), which
  is what Pearl's hand smoothing does.
- Render the figure from the main viewpoint and from the side before
  emitting.
