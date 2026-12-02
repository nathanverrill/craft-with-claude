---
name: pearl-detail
description: Use when choosing a palette, texturing walls and roofs, or adding trim and props to a Minecraft build in PearlescentMoon's style - gradients of similar shades, colour groups, repeating a colour so it is not trapped, separating elements by block, lectern railings, trapdoor and stair trim, roof spikes, campfire chimneys, see-through decks, and the rule for when a detail is done.
---

# Palette, texture and detail

Source: `docs/builders/pearl.md` (5-Y0FC0e3Vk, zAuC6f1Lpzk, dgW8_wfzm7M,
W9DWtG5GM6k, r2NS8gq1ZO4, bzNl9ZDJzvE, 1kVWsUO5Rg4, 9uK93Cq7_FU,
KWnPsLZ-By4, YQhdrYXLShQ, bIVr4bLx35Q, twMnCOG7oFA, 4_BlpCtMfbw,
_xpvOE7Tl9M, iHsv6950jYg). The catalog has a palette table per build
type.

## Palette

- Pick colours from the references, then gather many blocks of similar
  shades and grade between them. One block over a large area is flat;
  patches of a neighbouring shade read as rust, dust or wear.
- Simplify into colour groups first (walls, roof, trim, foundation; or
  body, head, belly on a creature), then shade within each group.
- Base coat with the middle or darkest colour of a group's gradient,
  then mark the dark areas, then lay any pattern.
- Dark where shadow sits (crevices, under eaves, lower walls exposed to
  weather), light where sun falls.
- A colour used once is trapped: repeat it in at least one other place.
- Different elements get different blocks: if walls and balconies share
  one, the eye has nowhere to go. Supporting elements (balconies,
  railings) stay quieter than walls and form.
- Swap noisy textures (cobblestone) for softer ones.
- A lighter or stone bottom edge reads as a foundation.
- Warm browns with whites and sandstone are Pearl's default; one
  saturated accent (green terracotta, prismarine, red nether brick) on a
  roof sets a building apart from its neighbours.

## Trim and props

- **Lectern railings**, facing inwards: thicker than fences, unconnected,
  evenly gapped. Pearl's signature for balconies and garden edges.
- Trapdoors as railings, shutters and window frames; a sign on a
  trapdoor's side as balcony fencing; trapdoors at the foot of pillars;
  barrels as horizontal beams; fence gates as roof brackets.
- Upside-down stairs as an open banister. Upright iron trapdoors as a
  slim fence line.
- **Roof spikes** on pinnacles: cauldron ringed with trapdoors, anvil,
  wall, fence, iron bars on top (thinnest last).
- **Smoke**: a campfire under a trapdoor-hidden chimney cell; campfires
  make a place feel lived in. Campfires bridged over a door as an awning.
- Fence and fence-gate windows where glass is out of period; trapdoor
  windows that read as an arch from afar.
- Chains under eaves as icicles. Smoker sides as a wood-and-stone texture.
  A loom on its side as a garage door.
- **See-through deck**: stairs placed backwards with trapdoors on their
  backs, so a walkway looks solid but shows the water below.
- Trapdoor footbridges; fence gates on side walls hang down and give a
  curve underneath.
- Glass as frozen falling water where real water will not behave.
- Gardens at doors and windows: composters as pots, flowers chosen to
  suit the building's colours.

## When to stop

- A detail is done once it has made its purpose known; more blocks after
  that are clutter.
- Keep detail density consistent across one room or facade; a single
  over-built prop next to plain surroundings looks wrong. Four different
  blocks in a 4x1 strip is too busy.
- Quiet parts stay quiet: a path or floor should not compete with the
  building (a darker, plainer path under a busy stone scene).

## In generator code

- **Gradient index from exposure.** For each surface cell compute a
  value (height on the wall, depth under an overhang, count of solid
  neighbours as a crevice measure, distance from the ground for
  weathering) and map it to an index in the group's ordered list, plus
  low-frequency noise. Never `random.choice` over the whole list.
- **Groups as separate lists.** Keep one ordered list per role
  (`WALL`, `ROOF`, `TRIM`, `BALCONY`); assert the lists for walls and
  balconies share no block.
- **No trapped colours.** After generation, count which elements use
  each accent block; assert every accent appears in at least two
  separate elements.
- **Busy check.** Slide a 4-block window along each facade row and
  column; flag any window with more than three distinct blocks, and cap
  props per facade in a named constant.
- **States matter for this kit.** Lecterns need `facing` towards the
  inside; backwards deck stairs need `facing` and `half`; trapdoors need
  `facing`, `half` and `open`; upright iron trapdoors are `open=true`.
  Campfires under chimneys should be `lit=true`, `signal_fire=false`.
