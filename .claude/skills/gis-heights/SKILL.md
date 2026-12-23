---
name: gis-heights
description: Working with height data - LiDAR point clouds, terrain and surface models (DTM, DSM, DEM), building and tree heights, sea level against GPS (ellipsoid) heights, vertical datums and geoids, slopes, contours and profiles along a line. Use whenever a z value, elevation, ground level, clearance or building height is read, converted, combined or reported.
research: docs/specialists/gis.md
---

# Heights

## Above what?

Every height needs its zero named. There are two kinds:

- **Ellipsoid heights (h):** what GPS measures. Raw receiver output and EPSG:4979.
- **Sea level heights (H):** what maps and national terrain models use, in a
  national system (NGF-IGN69 EPSG:5720 in mainland France, NAVD88 EPSG:5703 in
  the United States).

`H = h - N`, where N is the geoid's height there: tens of metres in
many places, and it varies, so it comes from a grid file for the place.

- Write the CRS as a pair, `EPSG:2154+5720`. Run `convert` from `gis-check`
  to see the shift used. If the grid is missing PROJ skips the shift and
  returns the h unchanged. The script looks for the grid in QGIS too. If it is
  in neither, name the file, ask to fetch it (that is a download), and report
  no sea level heights from that source.
- A constant removed because "it is about right" hides a real bias. If no grid
  is to be had, the spread of the differences can still be reported (how well
  the shapes agree), never the accuracy.
- National systems differ from each other by decimetres. Chart datum (sea
  charts) is not land zero.

## Which surface?

| Name | Holds | Use for |
|---|---|---|
| DTM (France: MNT) | bare ground, gaps filled | ground level, slope, a road's height |
| DSM (France: MNS) | tops of everything | roofs, trees, sight lines |
| DSM - DTM | height above ground | building and tree heights |
| "DEM" | either: read the product's document | nothing until you know |

- Subtract only surfaces from the same survey, on the same grid and height
  system. Otherwise the difference includes the years between.
- A DTM under a building or bridge is interpolated, not measured. Bridges are
  usually cut out; tunnels are never there. Take the height of a road on or
  under a structure from its two ends or from classified points, and mark it
  inferred.
- A building's height: a high percentile (such as the 90th) of the surface
  inside the outline drawn in by about 1 m, less the ground just outside it.
  The maximum picks up masts and cranes. (The percentile and 1 m are working
  values: check them against a known building.)

## Point clouds

- Read the header first: CRS and height system, point count, density for each
  square metre, classes present, flight date.
- LAS classes: 2 ground, 3 to 5 vegetation, 6 building, 7 and 18 noise, 9
  water, 17 bridge deck. Use the producer's classes when they exist; national
  programmes check theirs.
- Without classes, the order is: remove noise, classify ground (cloth
  simulation or SMRF), look at the result, fill between ground points, then
  make the raster. The "lowest point nearby" shortcut fails on slopes.
- Low noise points under the ground ruin a ground model: remove them first.
- A cell should hold several points. A cell finer than the point spacing adds
  no detail, only interpolation.
- Moving things (cars, cranes, people, temporary barriers) are in the scan. The
  date says what was standing.
- Water returns are few: use a mapped water level.

## Reading heights along a line

Sample between cells (bilinear), not the nearest one, at a spacing near the
cell size. Leave out nodata and say how much of the line it was. A road
profile with jumps has met a wall, a bridge or a filled gap: smooth only after
finding which.
