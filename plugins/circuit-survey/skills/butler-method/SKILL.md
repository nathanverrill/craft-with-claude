---
name: butler-method
description: Howard Butler's point cloud technique, the order of work for any laser scan (LiDAR) task - turning a question into the scan it needs, finding and judging a scan (density, flight date, quality level, vertical accuracy, classes, height system), reading only a window or a coarse level from a COPC or EPT file, and writing the work as a repeatable pipeline. Use first whenever a point cloud, .las, .laz or .copc.laz file is found, chosen, opened or processed.
research: docs/circuit-survey/butler.md
---

# Working from a laser scan

Butler's points are marked (B); the rest is the source named, or general
practice where none is.

## What he holds to

- **Read far more often than written, and mostly searched.** Arrange the work so
  you touch a small part. (B)
- **"Fluffy".** Losing one point in a million changes nothing, so thin freely
  for overviews. (B) The limit is ours: do not thin before fitting a road
  surface, where the count of points is what buys accuracy.
- **Window and resolution** are the two questions to ask of any big scan. (B)
- **A pipeline is the record.** Read, filter, write, in order, in a file: it says
  what was done, and can be rerun with one thing changed. (B, with others)
- **What it is and where it is travel together.** Prefer a format that carries
  the coordinate system. (B)
- **Look first.** Seeing the data was long the hardest part; do it now it is
  easy. (B)

## 1. From question to scan

| Question | Needs, at least |
|---|---|
| Ground level, long gradient over 10 m or more | airborne, 2 points/m² on the ground |
| Crossfall or banking of a 10 m road to about 0.5% | airborne, 8 or more ground points/m², smooth tarmac, whole width seen |
| Crossfall to 0.2%, the usual road-survey standard | vehicle or tripod scanner, checked on site |
| Roof and stand heights to a few decimetres | airborne, 4 or more points/m² |
| Kerb profiles, bumps, joints | vehicle or tripod scanner; airborne will not do |

(Working values, from the trials on the research page and the studies there.)

## 2. Find it

Look for the national mapping or elevation agency's own points, then the region
or city, then research archives. Ask for the **points**, not only the ground
raster made from them. The United States' 3DEP scans are public both as EPT and
as COPC; Butler's company worked on both. Read the licence and the credit line.

## 3. Judge it, before any measuring

```sh
$PY <butler-surface folder>/scripts/surface.py look SCAN.copc.laz --box XMIN YMIN XMAX YMAX
```

`$PY` is a Python with numpy, Shapely, GeoPandas, rasterio, and laspy for scans.

- **Density on the thing itself.** An average over the tile includes strip
  overlaps and several returns from one tree. Count ground points on the road.
  Spacing is about 1 / square root of the density: 2/m² is 0.7 m, 8 is 0.35,
  20 is 0.22. You need several points across the smallest thing.
- **Flight date** from the GPS time of the points, not the file's date, which
  can be years later. Set it against the last resurfacing or rebuilding, and
  against events: race week has stands, barriers and cars that are gone in winter.
- **Accuracy, two kinds.** *Absolute*: is the height right? *Relative*: do
  neighbours and flight strips agree? Slopes need relative, levels need
  absolute. The US specification, as an example of what makers promise:

| Level | Points/m² | Absolute, RMSE, open ground | Between strips, RMS | Within a strip, smooth surface |
|---|---|---|---|---|
| QL0 | 8 | 5 cm | 4 cm | 3 cm |
| QL1 | 8 | 10 cm | 8 cm | 6 cm |
| QL2 | 2 | 10 cm | 8 cm | 6 cm |
| QL3 | 0.5 | 20 cm | 16 cm | 12 cm |

  (version 1.3, 2018; pulses, which is fewer than returns)
- **Classes.** Which exist, and who made them. Every maker adds its own: read
  its document for codes above 18.
- **Height system.** Often absent from the file: `look` says so. Get it from the
  maker's document, and read `gis-heights`. Is Z in metres, or feet?
- **Kind.** Points from matched photographs are not laser points: they do not
  see ground through leaves, and are weak in shadow and on bare tarmac.

## 4. Read only the piece

- **COPC** (`.copc.laz`): one ordinary LAZ file with an index inside, sorted as an
  octree. Any LAZ reader can read all of it; one that knows COPC fetches a window
  or a coarse level alone, over the web too if the server allows range requests.
- **EPT**: the same tree as very many small files round an `ept.json`. Good where
  it sits in the cloud, bad to copy.
- **Plain LAZ**: no index. The whole file is read. Convert once if used often.
- Saving is only for partial reads. If you need every point, COPC gains nothing. (B)
- Coarse first: with a resolution of 1 to 2 m, make a height or intensity picture
  and check it is the right place and complete. Then full detail in the corridor.
- **A coarse level is a thinned sample.** Never measure crossfall from it.
- PDAL: `readers.copc` or `readers.ept` with `bounds` or `polygon`, and
  `resolution`. Give bounds in the scan's own coordinate system. laspy reads COPC
  windows too, and is what the script uses.
- Add a margin of 20 m or more round the window when classifying ground:
  the filters need to see past a building's far side.

## 5. Write it as steps

With PDAL, a JSON pipeline file; without, one script. Either way keep: input
name, window, each step with **every setting written out, defaults too**, the
software version, output. Change one thing at a time and keep both results.
Reproject first if the units are not metres in all three directions, because
the filters' settings are in the data's units.

## 6. Stop conditions

- No coordinate or height system can be established: relative shapes only.
- The scan is older than the thing.
- The whole width of the road is not seen (trees, a bridge, parked cars).
- Two strips disagree by more than the answer needs.
