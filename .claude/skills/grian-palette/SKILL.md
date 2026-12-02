---
name: grian-palette
description: Use when choosing or generating a build's blocks in Grian's style.
---

# Gradients, palette and style

Source: `docs/builders/grian.md` (_LrLLvxksVw, kUlJBRceh-8,
SVuEhVijYOo, LVB9n5FbPKI, HUzggMjVze8, _vbNeYh3C54).

## Choosing blocks

- Colour and texture only; the block's name or material does not
  matter (gravel, wool and mushroom blocks are colours).
- Give each part of a build its own block so the parts separate; the
  same block everywhere blends into one mass.
- A monochrome wall improves with a second tone that suits the style.
- Grays are the largest family: an all-gray build works through shade
  and texture variety.
- Busy textures fight a gradient; prefer calm textures in gradient
  bands.

## Gradients

1. Lay the gradient out as a reference row in front of the build, dark
   to light.
2. Dark at the bottom, light at the top: the eye goes up and the build
   looks taller.
3. Steps: about six on a mid-size house, three at least. Many steps are
   dramatic up close; few are subtle. Gradients read best from far off.
4. Each step spreads over about three layers: all of it on its own
   layer, a few into the next, very few into the third. Bands may be
   unequal (a creeping-moss band stays at the very bottom).
5. No patterns: alternating one-on one-off reads as teeth.
6. Step back, and swap or drop any block that looks wrong on the wall;
   push a hard band down if it climbs too high.

Worked example: moss block at the base → green concrete powder over
three layers → mossy cobblestone allowed to creep high like vines →
stone, with glow lichen over it.

Families Grian keeps: grays black to white, browns to sand cream,
blues to prismarine, greens, an orange (space-age builds), a dark red,
an orange to pink. A build uses six to ten blocks from a family at most.

## Style palettes

| Style | Palette and props |
|---|---|
| Modern | white concrete structure, wood support, a gray or orange splash, much glass; inside repeats the outside |
| Suburban | a colour per mass, one roof colour, two-block overhang; patio, garage |
| Rustic | oak log frame, spruce overhangs, cobblestone base, earthy infill; small windows |
| Japanese | wood lower, white upper infill, trapdoor screens, rotated logs as a floor pattern; rock garden |
| Castle | stone walls with mixed textures, wood living spaces on top; courtyard |
| Skyscraper | one key structural colour (quartz, andesite pillars); repeated floor pattern |
| Desert | sandstone types mixed flat; horizontal bands |
| Mock Tudor | dark wood frame over light wool infill |
| Large castle (kUlJBRceh-8) | brown mushroom block and smooth sandstone walls, gray concrete roofs |

- A setting prop confirms the style (a car, a cart, a rock garden);
  never one from another style.

## In generator code

- A gradient is an ordered list dark → light. Pick the index from the
  cell's height fraction on the face (0 at the base, 1 at the top),
  so lighter blocks sit higher.
- Spread each boundary over three layers with a seeded, smooth jitter:
  `idx = band(y + j)` where `j` comes from low-frequency value noise
  scaled to about 1.5 blocks, never from `y % 2` or `(x + y) % 2`
  (both make teeth).
- Unequal bands: store the band edges as a list of heights rather than
  dividing evenly, so one band can hug the base.
- One palette dict per part (`walls`, `frame`, `roof`, `overhang`,
  `trim`) and assert no two adjacent parts share a block.

## Grian's palette as block codes

Codes are the central ones in `app/bridge/blocks.json` (two characters,
the same in every grid; `python3 -m bridge blocks <words>` finds any other
block). Groups come from his videos above; the gray family is ordered
from vanilla's own shades, not read off his cheat sheet, which is only
shown on screen.

| Use | Blocks, dark to light where it matters |
| --- | --- |
| Stone house gradient (his worked example, bottom to top) | `Mb` moss block, `cT` green concrete powder, `TD` mossy cobblestone, `St` stone, `Gh` glow lichen on top |
| Rustic: oak, spruce, cobblestone, logs on every corner and floor line | `Co` cobblestone, `Op` oak planks, `Sp` spruce planks, `Ol` oak log (`AA` along x, `AB` along z), `Sl` spruce log (`AC` x, `AD` z), `YZ` stripped spruce log |
| Texture mixes: similar colours mixed in | `Sa` sand into `Sn` sandstone, `An` andesite or `Gr` gravel into `St` stone |
| Grays, the biggest family | `Bc` black concrete, `X4` polished blackstone, `De` deepslate, `SD` cobbled deepslate, `HY` gray concrete, `Sb` stone bricks, `An` andesite, `St` stone, `Xj` light gray concrete, `QV` polished diorite, `Wc` white concrete |
| Modern: white structure, wood support, one colour splash | `Wc` white concrete, `Sq` smooth quartz, `Op` oak planks, `Sp` spruce planks, `Gp` glass pane |
| Mock Tudor: dark frame over light infill | `Dl` dark oak log (`AG` x, `AH` z), `Do` dark oak planks, `Ww` white wool |
| Desert: horizontal detail | `Sn` sandstone, `Qw` smooth sandstone, `HN` cut sandstone, `Sa` sand, `K9` sandstone slab, `Ql` sandstone stairs |
| Windows and detail | `Gp` glass pane, `Ir` iron bars, `O2` cobblestone wall, `N9` spruce trapdoor, `Oo` oak trapdoor, `Ky` oak fence gate, `Fz` spruce fence, `Oa` oak slab (`AO` top half), `Uo` cobblestone stairs, `Ho` hopper as a beam, `Er` end rod, `Fe` fern |
| Spruce stairs by facing (world directions) | `JE` north, `JF` east, `JG` south, `JH` west; upside down: `JI` north, `JJ` east, `JK` south, `JL` west |

A build uses six to ten blocks from a row at most. Facings are world
directions (north, east, south, west), not the grid's left and right.
Blocks whose facing has no code (trapdoors, fence gates, doors) can be
written with their settings in the grid's own `"extra"`.
