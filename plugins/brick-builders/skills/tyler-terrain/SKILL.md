---
# Provenance, kept out of what the model reads: Heights, platforms and the hollow under are from Wayne R. Tyler's talk and interviews about his microscale LEGO National Mall; rockwork, water depth, shores and layered groundcover are from Brick Sculpt's (Chris's) minifigure-scale landscape videos, adapted to microscale here. Not written by either, not speaking for them, not endorsed by them or the LEGO Group. Part counts and sizes are working values.
name: tyler-terrain
description: Use when the ground of a LEGO model has to be built - real terrain from elevation data turned into plates and contour steps, hollow terrain platforms, a crawl space for wiring or below-grade ramps, slopes and steps, grass and groundcover colour, rocks and cliffs, shores, beaches, rivers, pools and lakes with depth shown by colour under clear parts - at microscale or larger.
research:
  - docs/lego/tyler.md
---

# Ground in LEGO: heights, platforms, surface, rock and water

Units: x, z in studs, y in plates. The heights and platforms below are
Wayne R. Tyler's method; the rock, water and groundcover are Brick
Sculpt's, scaled down from minifigure scale (Brick Sculpt's plant and
tree builds are far too big for micro; its layering and colour carry).

## 1. Heights to a plate grid

1. Get a height per stud: `python3 -m bridge geo terrain --bbox S W N E
   --scale <metres per stud> --name <n> --online` (with the person's
   go) gives `heights`, rows north to south, columns west to east, in
   metres (`tyler-places` for metres per stud).
2. **Level of each cell** = round((h - lowest) / metres per plate x
   HEIGHT_X). One plate per contour: at 1:300 that is one plate per
   metre, which matches the data's useful detail; finer data is not
   used.
3. **Clean the grid** (working): take the median of each cell and its
   eight neighbours before rounding, and remove single-cell islands and
   pits, so the steps follow contour lines rather than noise.
4. **Water and below-grade cells** (a sunken court, a ramp down, a
   basin) take their own levels from the map, not the height data.
5. Check the high and low points and one known slope against the map
   or a photograph.

## 2. Building the heights: platforms, not stacks

1. **Base**: a layer of plates over the whole section at y 0, in any
   cheap colour (it is hidden), crossed at the seams.
2. **Bands**: group cells into large areas of similar level. Over each
   large area, a **platform**: a deck of plates at that level, held on
   columns of bricks (2 x 2 or 1 x 2; working spacing every 4 to 6
   studs, and under every deck seam) standing on the base. The space
   under is empty: fewer parts, less weight, room for wires.
3. **Edges to the contour**: where the real contour line wanders, extend
   the lower platform or fill the edge of the upper one with plates and
   bricks so the step follows the line; the step faces are the contour
   lines the person sees.
4. **Small relief** (up to about 3 plates): solid plate terraces are
   cheaper than columns; `fill plate` one rectangle per level, each
   level's plates overlapping the seams of the one below.
5. **Write it with few parts**: cover each level's area with the
   fewest rectangles (greedy, largest first) and one `fill` line each.
   A short script that reads the terrain file and writes the `fill`
   lines is fine for a large site; check the result with `bridge lego`.
6. **Smoothing a step** (optional, by look): a 30-degree slope (2
   plates) or 45-degree slope (3 plates) along a long even bank. At
   small scales curved and sloped parts look chunky; tiles laid over the
   change of height, or a plain step, read better.

### The crawl space

When the site needs it - lights and their wiring, a ramp down to a
dock or car park, a sunken stair, a basement court, an oculus seen
from above - raise the whole ground on columns so there is open space
under it: his was about an inch to an inch and a half, three bricks.
Ramps and stairs then go down into it. Without lights or below-grade
features, skip it and keep the parts.

## 3. Surface and groundcover

The top plate or tile of each cell carries the surface colour from the
surface map (`tyler-places`); everything under it may be any colour.

**Grass and planting, scaled from Brick Sculpt's layers** (working at
micro):

1. **Base colour**: the commonest ground, usually Green.
2. **Colour layer** where the real ground is not uniform: a few cells
   of the leaf colour in a second shade (Dark Green as shadow under
   trees and on north banks, Bright Green on sunny lawns), Dark Brown or
   Dark Tan for bare earth, Tan for sandy ground. Palettes: woodland
   Green, Dark Green, Dark Brown; beach Bright Green, Tan, Dark Tan; dry
   Olive Green, Dark Tan, Medium Nougat, Dark Bluish Gray.
3. **Raised tufts** (1:300 only): a 1 x 1 plate or round plate on a few
   cells, about one in three where the ground is wild, in the leaf
   colour, a brighter one in small clusters.
4. **A gradient**: plain mown grass by roads and buildings, then
   texture, then denser and darker towards woods.
5. **Cost**: every layer adds parts. Mown lawns, playing fields and
   formal grounds stay plain; spend texture on banks, woods and edges.
   At 1:1000 and smaller, plain colour areas only.

## 4. Rock and cliffs

- **Foundation, then dressing**: build the mass in hidden bricks (the
  job a large rock piece does at minifigure scale), then dress the face
  with slopes and 30-degree slopes in two greys (Dark Bluish Gray, Light
  Bluish Gray), a brown for earth, few studs showing.
- **Vary angles and sizes**: one kind of slope staggered over a whole
  cliff looks monotonous; mix 45- and 30-degree slopes and steps.
  Smaller rocks low, larger and chunkier up.
- **Flat rocks** in grass: a plate or two with slopes round them.
- Tie a tall face back to the mass behind it.
- At 1:1000 and smaller a cliff is the step face in grey; one or two
  slopes at its foot.

## 5. Water

- **Level**: the water surface sits at least one plate below the ground
  round it.
- **Depth by colour under clear**: the bottom layer graded from the
  edge out - Dark Tan at the shallow edge, then Blue, then Dark Blue
  (Black for very deep) - with Trans-Light Blue (or Trans-Clear) plates
  or tiles on top. A still, shallow formal pool reads best with one dark
  bottom colour (inferred: it reads as a reflection).
- **Real trans parts come small**: plan the trans layer in 1 x 1 to
  1 x 4 parts (working one part per about 2 studs of surface) and
  count it; if the budget cannot carry two layers, use opaque tiles in
  Medium Blue or Dark Blue and say so.
- **Waves** (sea or lake, 1:300): a few Trans-Clear and Trans-Light
  Blue 30-degree 1 x 1 slopes, more where waves break, few offshore.
- **Shores**: a beach runs smoothly under the water, Dark Tan (wet) by
  the water then Tan, never a step of sand above the water; a step or
  lip only where grass or a mud bank meets the water. A built edge
  (pool, basin, quay) is a coping of Light Bluish Gray tiles.
- **Jetties and stones** in the water: grey 1 x 2 and 1 x 1 slopes
  overlapped.
- **Streams**: a pebble mix of 1 x 1 plates and round plates (Medium
  Nougat, Dark Tan, Light Bluish Gray, Dark Bluish Gray, a little Dark
  Orange) under a trans layer; dry, trickle and full stream differ only
  in how much trans covers it.
- At 1:3000 water is flat tiles in one colour; only its outline is
  accurate.

## Checks

- Levels match the data: high point, low point and one known slope.
- Steps follow contour lines, no single-cell spikes or pits.
- Hollow under every platform larger than about 8 x 8 studs; columns
  under every deck seam; one piece in the `bridge lego` report.
- Surface colours match the aerial; texture only where the real ground
  has it, and its cost counted.
- Water below the ground round it; depth shown by colour; sand under
  the water, no sand ledge.
