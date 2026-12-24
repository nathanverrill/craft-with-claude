---
name: wu-imagery
description: Finding, judging and preparing aerial or satellite imagery for making map data, and tracing it by eye - pixel size against the size of the thing, date and season, building lean and shadow, shift between pictures, georeferencing a screenshot or scanned plan with control points, tiling and overlap, stacking height data. Use before tracing or segmenting any photograph, map tile, GeoTIFF, screenshot or PDF plan.
research: docs/specialists/wu.md
---

# The picture: judging, preparing, tracing

Lines marked **(practice)** are general working practice, not from Wu's material.

## Judge it before using it

1. **Metadata:** rows and columns, bands and their order, value range, pixel
   size, coordinate system, extent, nodata. `gdalinfo`, or `gis-check`'s `look`.
2. **Pixels across the smallest thing** (practice): under 2 to 3 pixels it
   cannot be mapped as a shape; 5 gives a rough shape; 10 or more gives corners.
   An edge is seldom traced better than one pixel.

| Pixel | Good for |
|---|---|
| 10 m (Sentinel-2) | lakes, large fields, forest, built-up areas |
| 0.5 to 1 m | houses, roads, single large trees |
| 0.2 to 0.3 m | building corners, lanes, cars, small trees |
| 0.05 to 0.1 m | kerbs, painted lines, walls |

   Web map tiles of 256 pixels: 156,543 m x cos(latitude) / 2^zoom. At 45°, zoom
   18 is 0.42 m and 19 is 0.21 m. A tile can be an enlarged coarser photograph,
   so judge by what can be told apart, not by the zoom.
3. **Date.** Write the date of the photograph, not of the download. Basemaps are
   patchworks of dates. Choose leaf-off for buildings under trees, low water or
   high water on purpose, and two dates where the season tells classes apart.
4. **Lean.** In ordinary aerial photographs tall things lean away from the point
   under the camera, and the direction can change at a seam. Only a true
   orthophoto shows roofs above their feet.
5. **Shift.** Sharp does not mean well placed. Compare with something surveyed,
   using marks **on the ground** (road corners, kerbs), never roofs or bridges.
   A layer made from one picture will sit off on another: overlay it on its own.
6. **Rights.** Whether you may trace and publish, not only view.

## Prepare it

- Work in the picture's own grid. A model or a trace works on pixels, so do not
  reproject first: each resampling blurs. Convert the vectors at the end.
- **Cut to the area plus a margin** of the largest thing, so nothing is cut.
- **Tiles for looking:** pieces where the thing is 30 pixels or more on screen
  (practice). **Tiles for a model:** 256, 512 or 1024 pixels (divisible by 16), at
  least 4 to 5 times the thing.
- **Overlap** more than the largest thing you must not split; 64 to 256 pixels
  is his usual range. Trust the middle of each tile, not its rim: with the
  overlap halved between neighbours, or probabilities blended before the
  threshold.
- **Band order:** many models take three 8-bit bands. Near infrared, red, green
  shows plants and water best.
- **Stacking heights** (surface minus ground) as one more band: same extent and
  grid, ideally the same date. Different dates put buildings in one and not the
  other. Height is best kept as decimals, scaled, not forced to 8 bits.

## A screenshot or a scanned plan

It has no position. Give it one with control points (practice):

1. Pick 6 or more sharp ground points (road corners, wall corners) spread to
   all four corners, whose longitude and latitude you can read from a source
   you trust. Three is the bare minimum and shows no error.
2. Save them as `[[col, row, lon, lat], ...]` and pass `--gcps` to `outline.py`
   (`wu-check`). It fits a shift, scale, turn and shear, and reports RMS and
   the worst point.
3. Recheck the worst point; do not just delete it. RMS much above 2 pixels means
   a bad point, a tilted photograph or a picture that needs more than a flat fit.
4. A PDF plan may hold real vectors: `pdftocairo -svg` or
   `ogr2ogr` on a GeoPDF beat tracing. Check the plan's own scale and grid.
5. Keep the points and the RMS in the record. The RMS is not the accuracy.

## Tracing by eye

No GPU, no model: the commands are in `wu-check`.

1. **`ruler`** cuts a piece, enlarges it and prints full-picture pixel numbers.
   Look at it. Use a box of about 100 to 200 pixels at zoom 4 to 6 for buildings.
2. **Read off corners,** in order, to about half a pixel, into the trace file.
   Few points: corners for buildings; on curves, where the line leaves the last
   straight by a pixel.
3. **Buildings:** trace the roof where it is sharpest. If the ground outline is
   wanted, move the whole shape to the foot by the lean seen at a visible wall
   corner; if roofs are wanted, leave it. Say which in the file. Do not stop
   at the shadow's edge. The ridge of a pitched roof can look like a corner in
   the gable wall; the wall is straight. Turn on `"square": true`.
   - **What counts,** settled before the first outline: roof terraces and pent
     roofs are part of the building; awnings, pergolas, pools and paved
     terraces on the ground are not. A low base wider than the tower on it is a
     second shape, or noted.
   - **One or two?** Touching roofs are two buildings when the ridge, the roof
     height or the material changes along a line that reaches both streets.
     Otherwise one, with `"doubt"` as an attribute.
4. **Roads and tracks:** trace the centre line, with `width_m` as an attribute
   measured in three places; or both edges when the width changes. Break lines
   at junctions, and make the ends share exactly the same position.
5. **Water:** the waterline on that date. **Trees:** a crown outline, or a point
   with `crown_m`. **Kerbs and paint:** lines, only if 2 pixels wide or more.
6. **Hidden parts:** carry the line through only when both sides show, and give
   it `"seen": "inferred"`.
7. **`draw`** the result over the same piece, look, correct, repeat. Then trace
   three features a second time without looking at the first: the difference is
   your own scatter, and belongs in the report.
