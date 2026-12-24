# Open terrain tiles: research on how Ian Dees and others built them

> Craft with Claude · © 2026 Nathan Verrill · [github.com/nathanverrill/craft-with-claude](https://github.com/nathanverrill/craft-with-claude) · MIT License · Not affiliated with, endorsed by or supported by Anthropic, Microsoft or Mojang.

What the `dees` agent and its skills (`dees-method`, `dees-judge`) are built on.
Read 23 December 2026. Not affiliated with or endorsed by Ian Dees, Tilezen, Mapzen
or Amazon.

Marks: a code in bold is a source below. **[code]** is our reading of their code.
**[inferred]** is our conclusion. **[measured]** was run here.

## Why Dees, not Amos

Matt Amos has most commits in joerd (183; Kelso 73, Dees 43 **[J]**) and
explains his choices well. But joerd made version 1. The tiles served today
were made in autumn 2017 by another program, marblecutter, which Seth Fitzsimmons wrote
(776 commits, Dees 66 **[M]**). Kelso says so: joerd for version 1, marblecutter for the public version 2, a third version
at Snap that is not public **[J219]**. Amos wrote in 2019 that he had not used marblecutter himself **[J182]**.

Dees loaded the sources, ran the world build, set each source's zooms and order, recording the commands in
public issues **[J25, J162, J167, M17, M32]**, co-wrote the two posts on the build **[B1, B2]**, and
answers users to this day **[J219, J223, J228]**. That is the knowledge a user needs.

Credit: Amos for the first compositor, the terrarium, normal, GeoTIFF and skadi outputs, and the masking of water
in SRTM **[J33, J34, J42, J60]**; Fitzsimmons for marblecutter; Kelso for direction, source hunting and
checking the pictures; Kevin Kreiser, Rob Marianski and Mike Migurski also contributed.
One of Amos's products is still served: the `skadi/` files have dates of April 2016, while
`v2/skadi/` has September and November 2017 **[measured: headers of 3 and 2 files]**,
although the launch post says the plain path was updated **[B1]**.

## The build

- Convert each source to a cloud-ready GeoTIFF, outline where it has data, store the outline with its cell size,
  zooms and priority, then lay sources over each other for each tile. The whole world took under a week. **[B1, B2]**
- Order: priority, then rounded cell size, then nearest centre; stop when no hole is left. **[code: sources.py, mosaic.py, branch
  `tilezen`, December 2017]** Dees explains priority the same way. **[J167]** A name enters the header
  before its pixels are used, so a listed source may have given none. **[code]** (An earlier
  remark of July 2017 lists names from bottom to top **[M17]**; the final code and the tiles read here are best first.)
- Lanczos unless an environment setting says otherwise; then a cubic spline when enlarging, straight-line if the window has holes;
  outliers dropped only in windows with holes. **[code]** We cannot see the setting used in the final run.
- SRTM's cell was changed from 31 to 90 in the table, because equal values let SRTM and EU-DEM alternate from tile to tile. **[J167]**
- Kartverket was put above ArcticDEM, which was noisier and held ice. **[J167]** Great Lakes depths were switched
  off because their zero did not match. **[J23]** So lake floors are absent there.
- England is the 2 m ground model, with gaps where nothing was flown. **[J25]**
- GeoTIFFs are whole metres when pixels exceed 10 m. **[code; measured: a zoom 12 tile is Int16, a zoom 13 tile Float32]**
- Blending of edges was discussed and left undone. **[M33, M73]**
- The table of cells and zooms in the skill is counted from the published outline file (38,197 outlines). **[F, measured]**
  It differs a little from the zooms in the documentation **[D]**.

## Heights above what

Asked directly, Amos said nominal sea level with deviations by source **[J130]**; Kelso said sources are generally assumed to be in WGS84, or an attempt is made to shift them on loading, with no
full audit **[J205]**. We found no height conversion in marblecutter; joerd had one only for the Great Lakes **[code]**.
ArcticDEM is published above the ellipsoid **[A]**. Whether it was shifted before loading is not recorded where we looked.

## What the sources are

- **EU-DEM:** SRTM and ASTER merged, EVRS2000. Error 2.9 m rmse overall, 2.23 m south of 60° N, 5.19 m
  north. Mean error -0.5 m in general but +1.85 m in forest, where rmse is 4.5 m. **[E, tables 5, 7, 9]** The step at a wood's edge
  is therefore about 2 m on average **[inferred]**.
- **SRTM:** 90% height errors 5.6 to 9.0 m by continent. **[R]** Dees calls it noisy past zoom 13; towers show as bulges. **[J169]**
- **New Zealand 8 m:** drawn from 20 m contours; its maker says for visualisation only, 90% within 10 m. **[L]**
- **Copernicus DEM:** surface model, 2011 to 2015, EGM2008. **[C]**

## State of the project

Alive but not updated: no money for a new build. **[J219]** Dees pointed contributors to Mapterhorn in December 2025. **[J219]** In
October 2026 he confirmed commercial use, that the credit list is current and complete, and that the bucket should stay, and advised
against calling it directly from a product. **[J228]** The AWS entry still says bare earth and that data is added on feedback **[W]**: neither holds.

Open faults we could confirm **[measured]**: the 7 m block in Miami (tile 12/1135/1743 **[J227]**) names SRTM and ETOPO1 while the tile to its
west names US laser data. Kelso traced a family of such faults to reduced copies inside the source files, fixed in tests, never rebuilt. **[J192]**

## Trials of the script

- **Made-up hills** averaged to cells of 20, 32 and 60 m: finest shape came out between 1.5 and 3 cells each time and
  in the right order. Blocks, a spike, a straight step, rounding, a known shift and tilt, and the slope formula (against 100,000 random pairs) were all found. Nine tests pass.
- **Where it can mislead:** enlarging a coarse source can leave a ripple that reads as fine shape. Hence: header first. **[inferred]**

## Not found or not done

- Talks were not searched. SRTM's paper was read only through a search extract: the site refused. NASA's SRTM guide also refused, so
  EGM96 rests on the tile documentation **[D]**.
- INEGI, NRCan and Geoscience Australia product papers were not read; surface type for the first two is left open.
- Lidar slope figures in `dees-judge` assume 0.15 m rmse, a working value.

## Sources

- **J** https://github.com/tilezen/joerd: contributors, code and docs. **Jn** is issue n there: 23, 25, 33, 34, 42, 60, 130, 162, 167, 169, 182, 192, 205, 219, 223, 227, 228.
- **M** https://github.com/sethfitz/marblecutter (formerly mojodna), and marblecutter-tilezen. **Mn** is issue n: 17, 32, 33, 73.
- **D** joerd `docs/data-sources.md`, `formats.md`, `attribution.md`. **F** elevation-tiles-prod `docs/footprints.geojson.gz`, dated 6 November 2017.
- **B1** Dees and Fitzsimmons, https://mapzen.com/blog/terrain-tiles-v1.1, 4 December 2017. **B2** the same, https://mapzen.com/blog/terrain-tiles-on-aws-batch, 5 December 2017.
- **W** https://registry.opendata.aws/terrain-tiles. **A** https://pgc.umn.edu, guide to its elevation products.
- **E** DHI GRAS, EU-DEM Statistical Validation, August 2014, https://ec.europa.eu/eurostat. **R** Rodriguez, Morris and Belz, 2006, PE&RS 72(3), 249-260 (extract).
- **L** https://data.linz.govt.nz layer 51768. **C** https://dataspace.copernicus.eu, COP-DEM page. **O** https://ncei.noaa.gov, ETOPO 2022. **H** https://mapterhorn.com, data access and FAQ.
