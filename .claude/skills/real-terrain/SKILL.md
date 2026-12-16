---
name: real-terrain
description: Use when the ground of a real place has to be built - hills, valleys, slopes, cuttings, banks and shorelines from real elevation data (`bridge geo terrain`), for a circuit, a town or a landscape.
---

# Real ground from terrain heights

First read `real-world-data`: it covers the go, the `Frame` and scale.

## Getting the heights

```
python3 -m bridge geo terrain --bbox S W N E --scale 4 --name spa [--online]
```

- `heights[row][col]` is metres above sea level. Rows run north to south and
  columns west to east, one sample every `scale` metres, at the sample's
  centre.
- **The detail is coarser than a block.** The tiles are about 30 m per sample
  in much of the world, and finer in places (the US, much of Europe). A
  `--scale` of 2 to 5 m is plenty. Then smooth between samples: take each
  block's height from the four nearest samples, weighted by distance
  (bilinear). Never use the nearest sample alone, because it leaves 4-block
  terraces.
- **Cities are flat-topped.** The data is ground with buildings mostly taken
  out. Where it shows bumps under large buildings, flatten under the
  building's footprint to the lowest ground around it.

## Into blocks

- **Heights to y:** `y = frame.y(h)`, with `base` set to the area's lowest
  ground (or the sea, `base=0`, at a coast). With real scale (`vscale = 1`) a
  100 m hill is 100 blocks, so check that the highest ground plus the tallest
  building stays under y 300.
- **What the ground is made of**, from the map (`osm-structures`):
  - `landuse=grass`, `meadow` and `farmland`: grass block over dirt.
  - `natural=wood` and `landuse=forest`: grass and podzol, with trees.
  - `natural=bare_rock` and `scree`: stone, andesite and gravel.
  - `natural=sand` and `beach`: sand over sandstone.
  - Paved areas: the road's own blocks.
  - Anything else: grass.
  - At least 3 blocks under the surface are dirt, then stone. Sand needs
    sandstone under it.
- **Slopes:** a steep cutting or embankment along a road follows the road's
  own height. Hold the road level across its width, then let the ground meet
  it with a slope of one block up for each block across. Leave no vertical
  walls, unless the real place has a retaining wall.
- **Water:** rivers (`waterway=river`, `stream`) and lakes (`natural=water`)
  sit 1 to 2 blocks below the ground beside them. Fill to one level per lake,
  and step down along a river. Contain every source (`WORLD_CONFIG.md`).
  At the sea, the level is y 62.
- **Edges:** fade the real ground back to the world's own ground over 16 to
  32 blocks at the area's border, so it doesn't end in a cliff.

## Passes

Ground goes first, tile by tile, filled from 4 blocks below the surface up to
the surface: the surface block, then a filler beneath. Nothing deeper: no fill
to bedrock and no filling under hollow ground (see `WORLD_CONFIG.md`, "Write
only the surface and what holds it up"). Every later pass (roads,
buildings) builds on it. Check each tile with `compare`, and run `column` across
a few spots to confirm the heights match the data.
