---
name: wu-check
description: Writing correct GeoJSON (RFC 7946) and proving a traced or extracted layer is good - longitude first, WGS 84, closed rings and their direction, holes, the antimeridian, decimals, no crs member - with a script that turns pixel outlines or a mask into GeoJSON, draws it over the picture, checks the file and scores one layer against another (IoU, precision, recall, split and merged shapes, position). Use when making or fixing a GeoJSON file, georeferencing traced pixels, or when asked how accurate extracted footprints, roads or areas are.
research: docs/specialists/wu.md
---

# Correct GeoJSON, and honest numbers

## The script

It needs numpy, Shapely, pyproj, rasterio and Pillow, with no GPU and no model.
Run it with a Python that has them.

```sh
PY=<python with those libraries>; S=.claude/skills/wu-check/scripts/outline.py
$PY $S ruler IMAGE OUT.png --box COL ROW WIDTH HEIGHT --zoom 5 --light 2   # enlarged piece with pixel numbers to read off
$PY $S pixels TRACE.json OUT.geojson --image IMAGE               # traced corners -> GeoJSON; --gcps G for a screenshot
$PY $S mask MASK.tif OUT.geojson --threshold 0.5 --min-area 40 --fill-holes 5 --simplify 1 --square
$PY $S draw IMAGE LAYER.geojson OUT.png --box COL ROW WIDTH HEIGHT --zoom 4
$PY $S check FILE.geojson                                        # is it correct GeoJSON? which shapes overlap?
$PY $S score MADE.geojson TRUTH.geojson --iou 0.5 --near 2       # polygons by overlap, lines within 2 m
```

```json
{"properties": {"source": "...", "image_date": "2024-06", "method": "traced"},
 "features": [
  {"kind": "polygon", "pixels": [[100, 60], [180, 90], [160, 145], [80, 115]], "square": true, "properties": {"class": "building"}},
  {"kind": "line", "pixels": [[0, 250.5], [180, 230]], "properties": {"class": "road", "width_m": 6.5}}]}
```

`--light` opens up shadows, in `ruler` and `draw`. Pixels are column, row, from the top left corner of the whole picture. Areas and
lengths are in metres. `--square` leaves round and irregular shapes alone. `gis-check` looks
at coordinate systems and measures the shift between layers with shared ids.

## GeoJSON, from the standard

- **Longitude first, then latitude,** in decimal degrees, WGS 84. There is no
  other coordinate system, and **no `crs` member:** it was removed in 2016.
- **Rings close:** first and last position identical, four positions or more.
- **Direction:** outside ring anticlockwise, holes clockwise. Readers should
  accept the old way, but some fill the whole world instead. **(practice)**
- **One outside ring for each polygon,** then its holes. Two separate parts are
  a MultiPolygon.
- **Antimeridian:** cut a shape that crosses 180° into two parts.
- **Height** may be a third number: metres above the WGS 84 *ellipsoid*, not sea
  level. Put sea level or roof heights in a named property instead.
- **Decimals:** six is about 10 cm, seven about 1 cm. The number of digits says
  nothing about accuracy.
- **`bbox`,** if given: west, south, east, north.
- A Feature has `geometry` and `properties`, and may have an `id`. Properties
  are plain values; keep lists and nested objects out. **(practice)**
- A straight line in GeoJSON is straight in degrees, so long edges need points.

**Tools do not do this by themselves.** GDAL, and GeoPandas through it, writes the
2008 form unless told: `ogr2ogr -f GeoJSON out.geojson in.gpkg -lco RFC7946=YES`,
or `gdf.to_file(f, driver="GeoJSON", RFC7946="YES")`. The option converts to WGS 84,
turns the rings and writes seven decimals.

**Never measure in it.** Areas and lengths come from a metre grid; write them as
attributes. Keep the working copy as GeoPackage in that grid, and make GeoJSON
from it.

## Checking by looking

Draw the layer over **the picture it was made from**, then over a second
one. Look at the four corners, the middle, and the hardest place, enlarged. Ask:
does every thing have a shape, does every shape have a thing, do edges sit on
edges, and do all errors lean the same way? The same way everywhere is a shift:
measure it, find its cause.

## Checking by numbers

1. **Truth:** trace a few test areas carefully, picked before seeing the result
   and spread over easy and hard ground, by someone or something else, without
   the result showing. Aim for 50 shapes or more **(practice)**. An existing layer is a
   comparison, not the truth: it has its own date and errors.
2. **Object by object,** one made to one true, at IoU 0.5: **precision** (made
   that are real), **recall** (real that were found), **F1**. Overall area can
   look excellent while houses are merged or split, so give both, and count
   splits and merges.
3. **Position and edge:** median shift east and north, RMSE of centres, and the
   furthest gap between edges.
4. **Lines:** the share of made length within a stated distance of the truth,
   and the share of true length found.
5. **Read the lists** of extra and missed shapes and say what they are: shadow,
   trees, new building, wrong truth.

Small shapes score low from small errors: a 5 x 5 m shed one pixel (0.6 m) out in
both directions has IoU 0.63. Do not compare scores across sizes, places
or thresholds. A model's confidence is not accuracy, and a training score is not
a test score. Do not tune on the test areas.

## Report

```
Layer: what it is, how many, where, picture date and pixel size
Made by: existing / traced / model, with versions and settings
Correct GeoJSON: result of `check`
Score: precision, recall, F1 at IoU x, against what, how many, in which areas
Position: shift and RMSE in metres, against what; or "not tested"
Removed or changed: counts by step
Weak places: hidden, doubtful, inferred; what would settle them
Credit and licence: of every source
```

With nothing to compare against, say "traced from a 0.3 m picture, not checked
against a survey" and give your own scatter, not an accuracy.
