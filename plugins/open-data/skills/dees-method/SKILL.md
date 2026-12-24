---
name: dees-method
description: What the open Terrain Tiles on AWS (Mapzen/Tilezen, elevation-tiles-prod - terrarium, normal, GeoTIFF, skadi) are made of and how - which source wins at each place and zoom, how to look it up, how pixels are enlarged and blended, ground or treetops, mixed height zeros, seams, pits and flat seas, dates, limits, licence, the credit list, and what to use instead. Use whenever heights from these tiles are fetched, quoted, trusted, credited or found odd.
research: docs/open-data/dees.md
---

# What is in a terrain tile

A global set of height tiles, zoom 0 to 15, built from about 38,000 source files.
The public version was made in autumn 2017 and has not been renewed. There
are no usage limits and commercial use is fine, but its maintainer advises a product not to lean on the bucket directly.

| Format | Holds | Watch for |
|---|---|---|
| `terrarium/{z}/{x}/{y}.png` | metres: `R*256 + G + B/256 - 32768` | steps of 1/256 m: precision of the file, not of the ground |
| `geotiff/{z}/{x}/{y}.tif` | metres, 512 px, so pixels of zoom z+1 | whole metres while its pixels are over 10 m (z 12 and below); decimals above |
| `normal/{z}/{x}/{y}.png` | direction of the slope, for shading | its alpha is height in coarse classes: do not measure with it |
| `skadi/N50/N50E005.hgt.gz` | 1 degree, 1 arc second, whole metres | **the plain path is the 2016 build**; `v2/skadi/...` is 2017 |

Never resize or recompress a terrarium PNG as a picture: decode, then resample.

## Which source is it?

Ask the tile. A header request costs next to nothing (`tile` in `dees-judge` prints it):

```sh
curl -sI https://s3.amazonaws.com/elevation-tiles-prod/terrarium/15/X/Y.png | grep -i imagery-sources
```

The names come best first. The first fills all it can; later ones only fill its holes, and
one listed last may have given no pixel. So `uk_lidar, eudem` means laser scan
with European model in the gaps. Sources change with zoom: ask at the zoom you use.
Skadi's 2016 files carry no such header. Outlines of every source file:
`docs/footprints.geojson.gz` in the bucket (9 MB, one download).

How the winner is chosen: allowed at this zoom, then **priority** set by hand, then
**finest cell**, then nearest centre. The table is the published outline file:

| Source name | Where | Cell (m) | From zoom | Surface | Its zero |
|---|---|---|---|---|---|
| `ned_topobathy` (wins ties) | US coast, parts | 3 | 10 | ground and sea bed | US, NAVD88 |
| `kartverket` (wins ties) | Norway | 10 | 10 | ground | national |
| `uk_lidar` | England, about 70% | 2 | 12 | ground (DTM) | national |
| `ned` / `ned13` | United States | 3 / 10 | 11 / 10 | ground | US, NAVD88 |
| `pgdc_5m` (ArcticDEM) | north of 60°, and Alaska | 5 | 10 or 11 | **treetops, roofs, ice** | **ellipsoid** at its maker |
| `mx_lidar` | Mexico | 5 | 10 | see INEGI | national |
| `geoscience_au` | Australia, some coasts | 5 | 10 | ground | national |
| `nzlinz` | New Zealand | 8 | 10 | from 20 m contours | national |
| `austria` | Austria | 10 | 10 | ground | national |
| `nrcan_cdem` | Canada | 23 to 92 | 7 to 9 | see NRCan | national |
| `eudem` | Europe | 31 | 9 | **mixed, near treetops** | EVRS2000 |
| `srtm` | 60° N to 56° S | 31, entered as 90 | 7 | **treetops, roofs** | EGM96 |
| `gmted` | fills, polar land | 232 to 927 | 0 | averaged | mixed |
| `etopo1` | sea, last resort | 1,850 | 0 | sea bed, ice base | sea level |

SRTM was entered as 90 m on purpose so that EU-DEM beats it in Europe.
The outline file is of 6 November 2017 and some tiles are later: the header wins an argument.

**Heights are laid together much as they come.** We found no step in the code that turns one
country's zero into another's, and the makers say they never fully audited it. Asked, they
answered "WGS84" (which names no height zero) or nominal sea level. Between
national systems expect decimetres; for ArcticDEM possibly tens of metres, so check
it against a shoreline. Never quote a tile height as a surveyed level.

## How a pixel is made

1. Each source is turned into web Mercator at the next zoom finer than itself (Lanczos by default).
2. To go finer still, it is **enlarged with a smooth curve** (cubic spline); beside
   holes, with straight lines. So enlarged ground looks smooth and believable,
   with no blocks to warn you; a faint ripple at the old cell size may remain.
3. The best is laid down, holes filled from the next. **Edges are not blended.**
4. Pixels wildly off are dropped only where the source has holes nearby.

Pixel size on the ground is `156543 * cos(latitude) / 2^zoom`: 4.8 m at the equator,
3.1 m at 49° for zoom 15. If the source is 31 m, zoom 12 or 13 already holds all there is.

## Known faults, and what each looks like

| You see | Usual cause |
|---|---|
| Hill where a wood or tower block stands | SRTM or EU-DEM: radar saw the top |
| Straight-edged step on a tile edge | the next tile drew on another source: compare both headers |
| Step along a border or a ragged survey edge | two sources meeting; national data stops at the border |
| Heights of -300 m or 32,767 m, a pit or spike | holes smeared in enlarging; common beside harbours and rivers |
| Sea at exactly 0 at high zoom, deep at low zoom | the better source wrote 0 for water and covers the sea bed |
| Steps or halo along a coast, islands of blocks | 1.8 km sea data against fine land with another shoreline |
| Height jumps when you zoom in | another source takes over; some also have bad reduced copies |

Reported to the project and still open: do not assume a later fix.

## Dates

The tile's date is the build, not the ground. SRTM flew in February 2000; ETOPO1
is about 2009, GMTED 2010, EU-DEM 2012 (made of SRTM and ASTER), New Zealand 2012;
US names carry their survey year (`..._miamidadecoast_2008`). Anything built or dug since is missing.

## Licence and credit

The sources' terms apply, and the project says to check each. Credit the ones you used, found by
header, and keep the line with saved data. Wording from the project's list:

- **SRTM, GMTED2010, 3DEP:** courtesy of the U.S. Geological Survey. **ETOPO1:** U.S. National Oceanic and Atmospheric Administration.
- **EU-DEM:** Produced using Copernicus data and information funded by the European Union - EU-DEM layers.
- **England:** © Environment Agency copyright and/or database right 2015. All rights reserved.
- **Austria:** © offene Daten Österreichs - Digitales Geländemodell (DGM) Österreich. **Norway:** © Kartverket.
- **Canada:** Contains information licensed under the Open Government Licence - Canada.
- **Australia:** © Commonwealth of Australia (Geoscience Australia) 2017. **Mexico:** Source: INEGI, Continental relief, 2016.
- **New Zealand:** Copyright 2011 Crown copyright (c) Land Information New Zealand and the New Zealand Government. All rights reserved.
- **ArcticDEM:** DEM(s) were created from DigitalGlobe, Inc., imagery and funded under National Science Foundation awards 1043681, 1559691, and 1542736.

The AWS registry calls the set bare earth. For SRTM and EU-DEM areas that is wrong.

## What to use instead

1. **The national laser scan** (ground model, 0.5 to 2 m, date and zero stated): for anything the size of a road.
2. **Mapterhorn** (mapterhorn.com): the maintainer sends would-be contributors there now. Same
   terrarium formula, 512 px webp, one Copernicus base with national scans on top; its `attribution.json` names them.
3. **Copernicus DEM GLO-30:** newer (2011 to 2015), one method and one zero (EGM2008) worldwide, free with credit.
   Still a surface model: trees and roofs are in.
4. **ETOPO 2022** (15 arc seconds) for the sea; national charts close to shore.

These tiles remain right for a backdrop, shading, a horizon, or a hill's general shape.
