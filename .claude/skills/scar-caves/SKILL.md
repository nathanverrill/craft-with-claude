---
name: scar-caves
description: Use when carving or decorating an underground room, cave, cavern, throne room or tunnel in Scar's style - turning a box room into a natural cave, detailing ceilings, stalactites and stalagmites, building a crystal cave, or a dark tunnel. Scar's push-and-pull carving, ceiling-first depth, erosion detail and stained-glass crystals.
---

# Caves and underground rooms

Source: `docs/builders/scar.md` (VNPYFyi15fU, Khf6OWHLY4E).

## Carving

- **Push and pull** (VNPYFyi15fU): from a box room, push into the walls
  and pull the ceiling down to make nooks, side caves and an arch or
  doorway that leads off. That first pass is the structure only.
- **Ceiling first**: put most of the depth into the ceiling; pillars
  read as holding up the roof (VNPYFyi15fU).
- **Story through stone**: a giant root threading through rock links the
  tree above to the cave below (VNPYFyi15fU). A ceiling with erosion,
  dripping water, vines and roots hanging (Khf6OWHLY4E).

## Detail pass

- Where rubble seems to run downhill, add cobblestone and a few stairs
  and tidy awkward corners (VNPYFyi15fU).
- Cobblestone walls on the tips of rock points as stalactites and
  stalagmites (VNPYFyi15fU).
- Andesite worked into corners as the rock piles rise; diorite and
  granite only sparingly (VNPYFyi15fU).
- Later touches: vines from high areas, a distant lava or water fall
  (VNPYFyi15fU).

## Crystal cave (VNPYFyi15fU)

- Stained glass panes as crystals hanging from ceiling and walls.
- About 60-70% white; blue, purple and green as single punches of
  colour. The less colour, the more each piece counts.
- Big crystals: build down from the ceiling by trial and error, then
  wrap rock around the root so they grow out of it.
- Light some from above: glowstone over the crystal with a carpet on top
  to hide it.

## Dark tunnel (VNPYFyi15fU)

Line it in coal block and other dark blocks so it reads as pure black
from a distance.

## In generator code

- Carve with a signed-distance field: start from the room box, add
  low-frequency noise to the distance, weighted so the ceiling gets more
  displacement than the walls and the floor least; a few spherical
  subtractions make side nooks.
- Tag cells by their surface normal: downward-facing ceiling tips get a
  cobblestone wall (stalactite) with a seeded chance; upward floor tips
  get one (stalagmite). Cap both in named constants.
- Crystals: a hanging run of panes from a ceiling cell, length from a
  short list; colour chosen white with probability 0.65, else from a
  two- or three-colour list; wrap the top cell's neighbours in stone.
  Put any light source above the crystal's root, covered.
- Keep pillars and the floor walkable.
