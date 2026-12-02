---
name: synn0-terrain
description: Use when terraforming or texturing ground in Minecraft - cliffs, rock faces, boulders, shorelines, pond and canal edges, sea and lagoon floors, stone blotches, cave walls. synn0's terrain and rock techniques with exact block palettes.
---

# Terrain and rock

Source: `docs/builders/synn0.md` (p_BpR4JFk38, iGqPnNdDAiQ,
56UPKxl9uzc, aC6yDoVmaUI, Nu-gKbHxtaA, 6YOcn98AuTg).

Terrain comes before buildings. Clear what does not belong (out-of-place
icebergs, stray pillars, floating junk), then shape, then texture.

## Cliffs and rock faces

- **Dirt into stone**: splotches of dripstone block and any coral block
  where soil meets rock, with dripstone running down the face.
- **Highlights** where light hits: diorite, light gray concrete. If too
  strong, fall back to plain stone.
- **Shadows** in recesses and under overhangs: tuff; the base shaded
  with cobbled deepslate.
- A full cliff palette, dark to light: cobbled deepslate, tuff,
  andesite, stone, mossy cobblestone, light gray wool (sparingly), with
  tuff walls, mossy cobblestone walls and stairs to break the edge, and
  pale hanging moss as foliage.
- **Blotches** inside stone: pale oak wood, soul sand, tuff, iron ore.
- Half the time on a cliff is refinement: step back, look, swap.

## Boulders and rock specks

- Large rocks jutting from cliff edges stop terrain feeling empty.
- Light falls from above: clay and dried coral plants on top, then
  andesite, then coral blocks, then stone underneath.
- Spiky diagonal formations: stairs and slabs, diorite highlights.
- Scattered rocks in a plain: a few, sparse, never a pattern.

## Shorelines and water edges

- Pebbles: stone buttons. Rock specks: andesite walls poking up along
  the whole shore.
- Pond and canal edges: no rail; overgrow with bushes and grass.
- Shore-to-sea floor gradient: coarse dirt → packed mud → stripped
  jungle / oak / birch → sand.
- A marsh sits at a height between beach and open water (see
  `synn0-nature` for the marsh kit).

## In generator code

- Choose the palette index from exposure (height on the face, distance
  from an overhang, distance from a light shaft) plus smooth noise.
- Blotches: threshold a low-frequency noise field, then pick from a
  short blotch list; never sprinkle single blocks uniformly.
- Survey the real surface first and build to it; record keep-out boxes
  for routes, stairs and canals so terraforming never blocks a way.
