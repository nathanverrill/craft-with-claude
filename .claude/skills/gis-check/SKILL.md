---
name: gis-check
description: Checks geographic data and results - coordinate systems, wrong labels, invalid or duplicate shapes, undeclared nodata, missing transformation grids, shifts between two sources, positional accuracy (RMSE) - with a script, and gives the form for reporting an accuracy or a review. Use before relying on any map file, before reporting any area, distance, count or height taken from one, and when asked whether map data or a map-based result is right.
research: docs/specialists/gis.md
---

# Checking geographic data and results

## The script

It reads files and changes nothing. It needs GeoPandas, Shapely, pyproj and
rasterio: run it with a Python that has them.

```sh
PY=<python with those libraries>; S=.claude/skills/gis-check/scripts/gis_check.py
$PY $S look FILE [FILE ...]                       # CRS, extent, faults of each layer or raster
$PY $S convert EPSG:4979 EPSG:2154+5720 LON LAT   # which transformation, how good, which grid is missing
$PY $S shift A B --id COLUMN --crs EPSG:N         # how far B sits from A, by matching features
```

`FAULT` needs an answer before going on: fix it, or say why it does not
matter. A label can be wrong and still land in a believable place, which
`look` cannot see: use `shift`, or a picture.

## Before reporting a number

1. **A second way.** Get it by another route: another tool, a rough hand
   estimate, a published figure, or a few features measured one by one. Say
   which.
2. **Counts add up.** Features in, matched, dropped, repaired, out.
3. **It lands right.** Draw it over a photograph or base map and look at the
   picture at three places: both ends and the middle.
4. **Sensitive choices.** If a threshold or repair was chosen, run it both
   ways and give both numbers when they differ enough to matter.
5. **The file is there.** Reopen what was written: count, CRS, extent.

## Accuracy

- Accuracy needs checkpoints from a source clearly better than the thing
  tested and not used to make it.
- Report the count, mean, median, standard deviation and RMSE, for east, north
  and height. RMSE is about 0; the standard deviation is about the mean. A mean
  above a quarter of the target RMSE is a systematic shift: find its cause.
- An error over 3 times the target RMSE is a blunder. Find out why; never drop
  it silently.
- The ASPRS standard asks for at least 30 checkpoints. With fewer, say how
  many and call it an indication, not a tested accuracy.
- Heights in the open and under trees are reported apart.
- A result is no better than its worst input. Do not print more digits than
  the accuracy supports.
- Two sources agreeing shows consistency. It is accuracy only if one is known
  to be better.
- Never remove an offset and then report the accuracy as if it were not there.

## Reporting

```
Answer: the number, with its unit and a plus or minus, or "cannot be answered from this"
Made from: source, date, licence; the grid and height system used
Checked by: what was compared with what, and what it gave
Faults found: each fault in the data, what was done about it, and what it changes
Not known: what is assumed, inferred or untested
```

For a review of someone else's work, list the findings by how much they change
the answer, each with the place, the evidence and the fix. Separate "wrong"
from "not shown to be right".
