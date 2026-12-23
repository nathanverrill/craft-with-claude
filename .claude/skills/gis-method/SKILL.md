---
name: gis-method
description: The order of work for any geospatial task - finding and judging map data, coordinate systems, measuring, buffering, joining, overlaying, digitising from aerial photographs, converting between GeoPackage, GeoJSON, GeoTIFF and web services, and drawing maps. Use whenever latitude and longitude, a projection, a shapefile, a boundary, a footprint, OpenStreetMap, LiDAR, QGIS, GDAL, GeoPandas or "how big, how far, what overlaps" is part of the work, before writing the code.
research: docs/specialists/gis.md
---

# Method for geospatial work

Most wrong map answers come from a missing step or steps in the wrong order,
not from a failed command. A wrong answer looks as tidy as a right one. So
plan the operations first, look at the data before using it, and check the
answer a second way.

## Order of work

1. **Say the question as a measurement:** what is counted or measured, where,
   as of what date, and how accurate it must be to be useful (1 m? 10 cm?).
   If a word has two readings that change the number ("near", "along",
   "covers"), pick one and state it.
2. **Look at every file** with the script in `gis-check` (`look`). Then read
   the source's own document for its grid, height system, date and licence.
3. **Write the list of operations in order** before any code. Compare it with
   "Order that matters" below.
4. **Bring everything into one working grid** (below) and repair shapes.
5. **Do it,** keeping each intermediate layer that a check will need.
6. **Check** with `gis-check`, look at a picture, then report.

If the data cannot answer the question, say so and say what would. Do not
swap in an easier question, a nearby place or a remembered number.

## Coordinate systems

- **Label or convert, never mix them up.** `set_crs` (`gdal_edit -a_srs`,
  `ogr2ogr -a_srs`) says what the numbers already are. `to_crs`
  (`gdalwarp`, `-t_srs`) changes the numbers. A layer in the wrong place has
  a wrong label: correct the label from the source's document, then convert.
- **Never guess a missing CRS from the numbers alone.** Candidates from the
  document are tested by where they land against a layer you trust.
- **Working grid:** measure in the country's own metre grid for that place
  (the UTM zone if it has none). Never measure in degrees, and never in Web
  Mercator (EPSG:3857): its lengths are too long by 1/cos(latitude), 1.41
  times at 45 degrees. For large regions use an equal-area grid
  for areas and `pyproj.Geod` for long distances.
- **Axis order:** EPSG:4326 is officially latitude first; GeoJSON and most
  GIS code are longitude first. Always pass `always_xy=True` to pyproj, and
  print one converted point and say what stands there.
- **WGS 84 means "good to about 2 m".** EPSG:4326 is a family of frames, not
  one. Centimetre GNSS is in the frame of its correction service (ETRS89 in
  Europe): ask which. Keep the original coordinates and CRS; do not store
  accurate data as 4326.
- **Conversions can silently skip a shift.** Run `convert` in `gis-check` for
  any change of datum and for every change of heights. "Ballpark" or "accuracy
  unknown" means a shift was left out.
- **No hand-made projections.** Metres-per-degree constants are 1 to 3.5 m
  wrong per km. If existing code uses one, invert it with exactly the same
  constants to get real coordinates back, and do not measure in its frame.

## Order that matters

| Do this | before this | or else |
|---|---|---|
| fix the CRS label | converting | everything lands elsewhere |
| convert to one metre grid | buffer, distance, area, nearest | the unit is degrees |
| declare nodata | resample, average, slope | -9999 is averaged in |
| repair shapes | overlay, area | areas are wrong or features vanish |
| remove duplicates | count, sum | double counting |
| merge overlaps (`union_all`) | area covered | shared ground counted twice |
| resample or mosaic elevation | slope, aspect, contours | seams and false steps |
| select the area, with a margin | nearest, density, viewshed | edge features get false answers |

## Choosing the operation

- **Whole shape or its centre?** Use the shape for overlap, distance and
  averages (zonal statistics). A centroid can lie outside its own polygon.
- **`intersects` counts a touch;** `within` and `contains` depend on
  direction; `covers` includes the boundary. A spatial join gives one row for
  each match, so count unique ids after it, and compare with the count before.
- **`make_valid` can change what a shape is.** Compare area and type before
  and after. A self-crossing outline has lost information: it may be a mixed-up
  corner order, whose repaired area is too small. If another source has the
  shape, compare; say which was used.
- **Snapping and simplifying** take a tolerance in the grid's units, smaller
  than the source's accuracy. Simplify shared edges together
  (`shapely.coverage_simplify`), or gaps open between neighbours.
- **One thing may be many features.** OpenStreetMap stores a building's outline
  and its `building:part` pieces side by side: leave the parts out of counts.
- **Use the names in the data.** List a column's values before filtering on it.

## Choosing sources

Best first: official and measured, then openly licensed, then complete, then
recent. For each source write down: publisher, product and version, date of
the survey (not of the download), CRS and height system, resolution, stated
accuracy, licence and credit line. Resolution is not accuracy: a 20 cm
photograph can sit 1 m out of place. OpenStreetMap is good for what exists and
how it connects; its positions vary and it states no accuracy.

Tall things lean in ordinary aerial photographs: trace a building at its foot,
or use a true orthophoto. When two sources disagree, measure the shift before
moving anything, and leave the originals as they are.

## Drawing by looking

Boundaries that are a judgement (what belongs to a site, where one area ends)
are drawn by looking at the photograph and the map, not derived with buffers.
Look first, draw corner points, keep them as geographic data with who drew
them and why, and show them over the photograph. Computation then serves the
drawn line: valid, closed, no slivers, rounded where asked.

## Tools

- Use the libraries (GeoPandas, Shapely, pyproj, rasterio, laspy, QGIS), not
  your own geometry or projection code.
- Results go in GeoPackage and compressed GeoTIFF. GeoJSON is for exchange:
  longitude, latitude, WGS 84 only. Read shapefiles, do not write them.
- Write to a new file. Never overwrite a source.
- **National height and datum grids** come with QGIS (about 500 files), but
  Python does not see them on its own. `gis_check.py convert` finds them and
  prints the line to add, often saving a download.
- **QGIS without its window:** `qgis_process run <algorithm> -- KEY=value`. If it
  cannot find `proj.db` (seen on a Mac), set `PROJ_DATA` to the `proj` folder
  inside the QGIS app.

## Drawing a map

The photograph or base map under the data, faint; the subject on top; a scale
bar in metres; north if not up; a legend in plain words; credits and the date
of the data. One message a map. Open the picture and look at it before
showing it.
