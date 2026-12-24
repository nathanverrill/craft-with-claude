---
name: wu-vectors
description: Turning masks and rough outlines into clean polygons and lines - thresholds, small pieces and holes, joining across tiles, separating touching buildings, squaring (regularising) building footprints, smoothing water, simplifying, centre lines from road areas, using height data and existing layers to confirm or remove shapes, and attributes and provenance. Use after a segmentation, a classification or a trace, or when footprints look jagged, wobbly, doubled, merged or full of specks.
research: docs/specialists/wu.md
---

# Cleaning masks and outlines

Work in a metre grid. A tolerance in degrees means a different distance north and
east. Lines marked **(practice)** are general working practice.

## Order

1. **Threshold** the probabilities, not a mask already cut to yes and no.
2. **Join the tiles** as one raster on one grid, then make shapes. Shapes made
   tile by tile must be stitched at every seam and appear twice in the overlap.
3. **Clean the mask:** close one-pixel gaps, remove specks, fill small holes.
4. **Make polygons,** with no simplification yet.
5. **Drop by size and shape,** then confirm with other layers.
6. **Square, smooth or simplify,** by class.
7. **Repair and check:** valid, no overlaps between neighbours, no doubles.
8. **Attributes,** then to longitude and latitude, once, at the end.

`outline.py mask` in `wu-check` does 1, 3 to 6 and 8 for one class without a
GPU. `gdal_sieve` removes specks, `gdal_polygonize` makes shapes,
`gdalbuildvrt` joins tiles that do not disagree.

## Sizes

- Start with **smallest area** = half the smallest real thing. He uses about
  100 pixels, and 40 to 50 m² for houses in 0.6 m imagery. Convert: pixels x
  pixel size². 100 pixels is 36 m² at 0.6 m but 1 hectare at 10 m.
- **Holes:** fill below the size of a roof light or a car; keep courtyards and
  islands. Decide it for each class.
- **Elongation** (long side over short side of the tightest rectangle): a "pond"
  at 14 to 1 is a shadow or a ditch. Look at the extremes before removing them.
- Count what each step removes. A step that removes a tenth needs a look.

## Touching things

A yes/no mask joins neighbours into one shape. Choose: instance masks, with one
number for each object, kept apart when making polygons; cutting along known parcel
or building lines; or by eye. Do not erode and regrow small houses: they vanish.
Clean the instance mask so neighbours share one edge with no gap between, and
make polygons without simplifying: simplify later, the shared edges together.

## Squaring buildings

The idea common to the tools: find the main direction of the walls, weighted by
length; turn walls close to it, or to its right angle, onto it; join walls in one
line; put corners back where walls meet.

- **First simplify** by about 1 to 3 pixels: enough to remove the stairs, less
  than the shortest wall you want to keep.
- **Refuse to square** when the shape changes too much. Compare the new and old
  outline (IoU 0.85 or more), and keep the old one if it fails.
- **Do not force rectangles.** The tightest rectangle suits a shape that fills at
  least about 90% of it. L and U plans lose their shape and gain area.
- **Buildings turned from north** are where simple methods fail. Judge there.
- Let round ones be circles, and allow 45° walls where the place has them.
- Terraces: square the row as one, or walls that are shared will come apart.
- Compare two methods over the picture, then choose one for the area.

Tools, and who made them: `buildingregulariser` (Nick Wright, DPIRD), which
geoai's `regularize` and samgeo wrap; geoai's `regularization`,
`adaptive_regularization` and `orthogonalize`. `outline.py --square` is a small
one of our own for when none is installed.

## Smooth and simplify

- **Water, woods, wetland:** smooth, do not square (`smoothify`, also DPIRD).
  Smoothing hides the jagged edge; it does not add accuracy.
- **Roads:** neither; use lines.
- Simplify by less than half the accuracy you will claim (practice).

## Lines from areas

1. **By eye** along the middle: best for a short network.
2. **From two edges:** points along one, nearest on the other, take the middle.
3. **From a mask:** thin it to a skeleton, cut spurs shorter than the road's
   width, join ends at junctions, smooth. Good for long, even roads; poor at
   wide junctions and car parks, which want a hand (practice).
4. **Width** = area / length for an even strip, checked in three places.

For a mapped network with two lines for one street, `neatnet` (Fleischmann and
others) reduces it to one; keep the original when direction or lanes matter.

## Other layers as witnesses

- **Height above ground** (surface minus ground): a building with no height is a
  car park or a shadow. Take the median inside the outline drawn in by a pixel;
  under about 2 m, look again. Trees have height too: they are rough, green, and
  let laser pulses through.
- **Existing footprints:** match by overlap. In both: keep the better outline.
  Only in yours: new, or false. Only in theirs: gone, hidden, or missed. Look at
  the two lists; they are where the errors are.
- **Terrain:** water lies level and low, and a wetland outside a hollow is
  doubtful.
- **Tables and PDFs:** join by an identifier, not by a name; count the rows that
  did not match.
- Before believing a difference, compare dates and measure the shift.

## Attributes

Give each feature: `id`; `class`; `source` (publisher, product); `image_date`;
`pixel_m`; `method` (`existing`, `traced`, `model: name and version`,
`threshold`); `confidence` if a model gave one; `seen` (`yes`, `partly`,
`inferred`); `edited` with why; `licence`. Measures carry their unit in the name:
`area_m2`, `width_m`, `height_m`. Shapes changed by squaring keep the raw file
beside them (practice).
