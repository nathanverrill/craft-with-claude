---
name: synn0-nature
description: Use when placing or generating trees, bushes, flowers, fields, marsh, overgrowth or any planting in Minecraft, including cave gardens. synn0's custom trees, leaf rule, branch taper, muffled colour and marsh kit.
---

# Trees and plants

Source: `docs/builders/synn0.md` (qfN-6Xzxy7E, MauBauLq7GY,
ClkUenB1m0w, 56UPKxl9uzc, tBWxHZ5MfwU, QiHOgKpZ0AM, p_BpR4JFk38,
CxrBHVySi1o, bmgE9Bp7n6M).

## Custom trees

- **Leaf rule:** leaf blocks touch only diagonally, never face to face.
  The canopy stays airy and hollow, with light through it.
- **Layers:** base leaves first, then azalea leaves as a shading layer,
  patchwork. Darker leaves (spruce) inside the crown, lighter outside.
- **Branch taper:** thick = full log blocks; medium = stairs or slabs
  (walls for medium vertical limbs); thin = a slab tapering into
  trapdoors, then single unconnected fences. Few fences overall.
- **Diagonal limbs:** mud brick walls, made to join diagonally by a
  brown stained glass pane beside them.
- **Bushy tops:** moss blocks inside the canopy with short grass on top.
- **Realism:** a few dead branches; a hollow tree with low branches is
  the smallest that still reads as detailed.
- **Trunk value must differ from the leaves** (synn0 rejected spruce and
  dark oak under red leaves for being too close).
- **Tiny trees:** trapdoors in mixed orientations, fences, candles as
  sticks, a mob head to break the silhouette.
- **Reference:** photos where the branch structure shows; prototype in
  creative first.

## Placement

- "When in doubt, add a tree next to the building."
- Restraint: about three statement trees in an open field; a lone tree
  on a jutting peak; one in a path triangle.
- Mix species to break a monoculture. Low-detail trees on far cliffs.

## Muffled colour

- Bright flowers behind azalea leaves or grass so colour peeks, not
  shouts. Tube coral under azalea leaves reads as cornflower. Pink petals
  with small amethyst buds as low flowers. A lilac sunk one block reads
  short. A hidden red rose bush ties warm colours together.
- Flowers in same-colour patches, not confetti. Ferns as dark spots in
  grass. Lavender and pink complement washed greens.
- Fields: patches of dry bush and firefly bush so flat grass is not dull.

## Marsh and water plants

- Moss patches ringed by azalea leaves as algae.
- Seagrass; tall seagrass grown under two water blocks.
- Cattails: spruce fence topped with brown candles, two or three tall.
- Firefly bush muffled by short grass in front.
- Lily pads, big dripleaf, pink candles, petals for colour.
- Dead leaves edged with azalea leaves so they seem to float.

## Overgrowth where built meets natural

- Hillside gradient: spruce → birch → acacia → azalea leaves; dark oak
  and spruce trapdoors as exposed roots.
- Pale moss and wildflowers creeping over a path or bridge.
- Leaf litter edging; vines and glow berries from cave ceilings.

## Fakes

- Black candles floating in the air as birds (sparingly).
- Floating green candles as leaves blowing off in wind, on a windy edge.
- Copper golem statues under moss carpet as mushrooms (2026 block).

## In generator code

- Grow trees procedurally: a trunk spline that thins, limbs chosen from
  the taper table by radius, canopy cells accepted only if no
  face-neighbour is already a leaf.
- Seed per tree so each is stable across reruns; vary species and size
  from a short, named list.
