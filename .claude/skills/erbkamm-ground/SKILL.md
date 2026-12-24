---
name: erbkamm-ground
description: Use when the land under a map-based build is made in Louis Erbkamm's manner - cleaning measured heights, fitting relief into the world's height, one level per lake and falling rivers, shorelines, what the ground is made of from map areas and satellite land cover, beaches, rock on slopes, snow, and trees at their real places and heights.
research:
  - docs/builders/erbkamm.md
---

# Ground, water and land cover

Read `real-terrain` first: fetching, smoothing between samples, y values,
surface blocks and edges are there. This adds what Arnis learned about
heights that look right on a laptop and terrible in blocks, where every metre shows.

## Clean the heights, in this order

1. **Throw out impossible values** (below -500 m, above 9000 m) by a fixed range.
   Do not trim by percentile: that shaves off real peaks and islands.
2. **Spikes and pits.** Compare each sample with the median of its 5 x 5
   neighbourhood. Replace it only if it is both far off (about 6 m at 1 m
   samples) and far off compared with how rough the land around it is. Cliffs stay.
3. **Holes:** fill from neighbours.
4. **Water** (below), so it is flat before anything is built beside it.
5. **Towns:** smooth built-up land broadly (Arnis: Gaussian, 30 m). Overpasses,
   decks and cut-off buildings leave bumps there. **Leave open country alone:**
   smoothing everything was the early method and it wears mountains down.
6. **Banks:** ease land within 25 m of the water down toward its level. Leave
   anything more than 15 m above the water: that is a real cliff.
7. **Summits:** coarse data flattens a sharp peak. Where `natural=peak` has an
   `ele` clearly above the data, lift the top to it and fade the lift out.

Use the finest official ground model going (`real-world-data`). Ground, not
surface: a surface model has roofs and treetops in it.

## Fit it into the world

- Same metres up as across. Real relief usually fits.
- Work out first: highest ground + tallest building or tree on it. Arnis keeps
  the top 15 blocks free over the land and reserves more for a tall landmark.
- **Too much relief:** Arnis squeezes the land evenly until it fits. Here raise
  `vscale` for the ground only, keep buildings and trees at true height, and say
  by how much. One factor for the whole area, or tiles will not meet.
- **A building too tall** is cut flat, never squeezed (`WORLD_CONFIG.md`).
- Do not exaggerate hills unless asked.

## Water

- **Which source says where:** the map's outline wins over satellite cover, at
  the map's precision. Near the shore, land with a mapped road, rail or building
  on it is land, even where a 10 m satellite cell says water.
- **Lakes:** one level for the whole lake. Take it from the low side of the shore
  heights, not the mean, or the water stands above its bank.
- **Rivers:** level across, falling along, never climbing. Smooth along the
  course. Split at a weir, dam or fall and level each side on its own.
- **The sea** has no area on the map, only `natural=coastline`, with the water on
  its right-hand side as drawn. Arnis takes it from land cover. Here use the
  heights (y 62) and a photograph.
- **Depth:** a sandy shelf at the edge, deeper with distance from shore; Arnis
  stops at 6 in rivers and lakes and 10 in open water. Bed of `gravel`,
  `clay` and `sand`, with `seagrass` in the shallows. Working depth for small
  water: 1 to 3.
- **Satellite traps:** a dark patch of "water" on a steep slope is shadow; a
  bridge cuts a river in two. Remove the first, repair the second.
- Source blocks only, contained on every side and below.

## What the ground is made of

Three sources, in this order:

1. **A mapped area** (`landuse`, `natural`, `leisure`), smallest first.
2. **Land cover** where the map is silent. Arnis reads ESA WorldCover, 10 m cells
   in eleven classes. The bridge does not fetch it: use it only if the file is
   already there, else judge from a photograph (`aerial-reference`).
3. **Climate:** a Mediterranean hill, a boreal forest and a desert are not the
   same green.

| Cover | Blocks |
|---|---|
| Grass, meadow | `grass_block`, scattered `short_grass`, few flowers |
| Tree cover | `grass_block` with `podzol` and `coarse_dirt`, then trees |
| Cropland | One crop per field, rows along its long side: `farmland` with `wheat`, `carrots` or `potatoes`; grass verges |
| Built-up, unclaimed | Paving beside streets with buildings; grass gardens behind houses |
| Bare | `stone`, `gravel`, `coarse_dirt`; within 50 m of water it is beach: `sand` over `sandstone` |
| Wetland | `mud`, `moss_block`, small pools, `sugar_cane` at the water |
| Snow and ice | `snow_block`, `packed_ice` |

- `landuse=residential` and `commercial` paint **nothing**: they say what a
  place is for, not what covers it. Likewise `natural=peninsula`, `valley` and
  other names of landforms.
- **Cell edges:** a 10 m cell drawn as blocks is a staircase. Trace the outline,
  straighten it, draw it again. Let the borders of soft covers wander.
- `farmland` needs water within 4 blocks or it dries, and is trampled. For fields
  only seen from afar use `grass_block` and `coarse_dirt` stripes.

## Slopes and snow

- From about 27 degrees, rock instead of grass: `stone`, `andesite`, `tuff`,
  `deepslate` in bands, not speckle; `gravel` fans at the foot.
- Fill each column down to its lowest neighbour so a cliff shows no holes; no
  deeper (a user's early Arnis world had its hills hanging in the air).
- The snow line follows latitude: about 3000 m in the Alps, 4500 m at the
  equator. Shaded hollows keep snow longer; steep sunny ridges lose it.

## Trees

- A mapped tree stands where it is mapped, with its `height`, `species` and
  `leaf_type`. If its trunk falls in a road, move it aside a few blocks.
- In woods, set spacing and height from a photograph or from surface height
  minus ground height; below 3 m it is a bush.
- Species that grow there. No palms by default.
- Crowns clear a road by 5 blocks (this world's riding height) and keep off
  walls and roofs. Leaves persistent.
- The seed is the tree's id or its column. Shape them with `scar-trees`.
