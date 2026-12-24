---
name: dees-judge
description: Judging a saved patch of heights before trusting it - pits, spikes, straight seams, enlarged blocks, the finest shape really present, the doubt on a slope over a distance, and a comparison with a better survey - with a script, and worked judgements of what 30 m terrain tiles can and cannot say about a road, a hill or a banked corner. Use on terrain tile heights, any DEM patch, or a claimed gradient or banking taken from one.
research: docs/open-data/dees.md
---

# Can these heights answer that?

```sh
PY=<python with numpy; rasterio only for GeoTIFF>
H=<this skill's folder>/scripts/heights.py
$PY $H tile LAT LON --zoom 15            # tile name, pixel size, header check to run
$PY $H look PATCH.json                   # or .npy with --cell, or a GeoTIFF in metres
$PY $H slope --over 100 --rmse 2.2 --cell 31
$PY $H compare PATCH.json SURVEY.json    # same place, better survey
$PY <this skill's folder>/scripts/test_heights.py
```

It reads files and never goes online. JSON: `bbox` [south, west, north, east], `size`,
`heights` in rows from the north, `scale` in metres.

## Reading `look`

- **SPIKES:** cells more than 10 m off the middle of their 7 x 7 neighbourhood. Look at each group: a
  pit by a harbour is a fault, a cliff is not. Report how many you replaced and with what.
  The middle value fixes single cells; a wide pit leaves its floor behind.
- **STRAIGHT STEP:** a jump over 0.5 m along one whole row or column, alone. It is a
  tile or source edge. Seams that cross only part of the patch are not found.
- **BLOCKS:** the patch was enlarged by repeating cells. Terrain Tiles enlarge
  smoothly, so no blocks proves nothing.
- **Finest shape:** the shortest bump-to-bump length above rounding. A source with
  cells of R metres cannot hold bumps closer than 2R. **Long** means a coarse source *or* smooth
  ground. **Short** means something is there, not that it is ground: radar noise, roofs, trees and
  enlarging ripple all count. So read it with the source header, never alone.

## Doubt on a slope

Two heights each off by `rmse`: about 95% doubt = `1.96 x 1.41 x rmse / distance`.
Under two source cells apart, no slope is measured at all.

| Distance | 31 m cells, 2.2 m rmse | 2 m laser cells, 0.15 m rmse (typical, check yours) |
|---|---|---|
| 12 m | not measured | ±3.5 points |
| 100 m | ±6 | ±0.4 |
| 500 m | ±1.2 | ±0.1 |
| 1 km | ±0.6 | ±0.04 |

This takes the two errors as unrelated. Neighbours share errors, so on open ground it is often better;
at a wood's edge, a cutting or a town it is worse. 2.2 m is EU-DEM's tested figure south of 60°
over all ground; under forest it was 4.5 m. SRTM's published 90% errors are
5.6 to 9 m by continent, which is roughly 3.4 to 5.5 m rmse.

The table is for ordinary country. In steep towns expect far worse, and compare with a survey if
there is one.

## Worked judgements, 30 m source (SRTM, EU-DEM)

**A road.** 8 m wide in a 31 m cell: the cell averages road, verge, trees and roofs.
It can give the climb from valley to pass (hundreds of metres long, tens of metres high). It cannot
give the road's own height, a crest, a dip, a cutting, a bank, a bridge or which way it drains. If the profile
along the road has 5 m bumps every 50 to 100 m, that is noise and treetops: do not build them, and do not just
smooth them and call it the road. Fit a long smooth line and mark it estimated.

**A hill.** 60 m high and 800 m across: yes. Position, shape and height within several metres; add the
trees if the top is wooded. Its steepest face will be too gentle. A 4 m mound 40 m
wide: no. A "hill" with the outline of a wood on the photograph is the wood.

**A banked corner.** 12 m wide at 10 degrees rises 2.1 m from edge to edge, inside
half a cell and within the error. The tiles cannot show it at any zoom. A tilt read there is the hillside or
the enlarging. Use a laser scan, a drawing, or a stated banking with its source.

**Two corners' height difference.** 40 m apart in height, 700 m apart on the ground:
yes, 40 m give or take about 6. A 3 m difference: no.

**With a 2 to 5 m laser source** (`uk_lidar`, `ned`): gradients, embankments and cuttings
are there; long banking hints only. Go to the original scan for crossfall: the tiles add resampling.

## Report

```
Question: ... over ... m, needed to within ...
Source here (header, zoom, date read): ...; ground year ...; ground or surface; zero ...
Found: pits / steps / finest shape
Answer: can / only roughly / cannot, with +- in metres and in slope points
Better source: name, cell, year, licence.  Credit: ...
```
