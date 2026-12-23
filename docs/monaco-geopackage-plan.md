# Monaco circuit GeoPackage: plan

> Craft with Claude · © 2026 Nathan Verrill · github.com/nathanverrill/craft-with-claude · MIT License · Not affiliated with, endorsed by or supported by Anthropic, Microsoft or Mojang.

Written 22 December 2026. **Status, same day:** approved; the pilot (Tabac to Anthony Noghès with
the pit lane, and the tunnel) is built and waiting for visual review in QGIS. Code and how to run
it: `mvp/geopackage/README.md`. What changed from this plan while doing it:

- **The Monaco government's services state their own terms:** "réservé uniquement à une utilisation
  par les services du Gouvernement Princier de Monaco et aux applications associées". Nathan chose
  to use them for private, non-commercial research only. That is not a licence, so nothing taken or
  derived from them may be published or passed on.
- **IGN's LiDAR over Monaco was flown from 13 May 2021,** a week before that year's race, with the
  circuit set up. Its classified point cloud (about 30 points a square metre) shows the barriers,
  and its return strength shows painted kerbs. It replaced hand tracing from race-week photographs
  as the source for race-only edges, so Esri Wayback was not needed for the pilot and was not fetched.
- **The FIA drawing is a simplified ribbon:** registered, its edges sit a middle 2.4 m from the
  measured ones. It names and places things; it is not edge evidence.
- **The survey map against the scan:** no shift found (under 5 cm) between the map's walls and
  kerbs and what stands in the point cloud; point by point, a middle 0.3 m apart. The forecast of
  0.1 to 0.3 m is neither confirmed nor refuted by that: see `report.md`.

The original plan follows.

## Goal

One file, `monaco_2026.gpkg`, that holds the Circuit de Monaco as measured geography: the racing
surface with its left and right edges, the centre line with distance and height, the pit lane, the
tunnel, kerbs, barriers, timing lines and corners, plus the buildings and sea around it. Every
feature says where it came from and how it was established. It opens in QGIS as it is.

Fresh start: no code from `app/generators/` or `mvp/` is used. No race telemetry shapes anything.

## What was checked while planning

- **OpenStreetMap, live.** Relation 148194 (version 61, 21 August 2026) has 41 route ways, one
  pit-lane way and a start-finish node. Inside the circuit box there are 10 `highway=raceway` ways
  and 2 guard-rail ways, and **no** race-surface polygons and **no** racing kerbs. So
  OpenStreetMap says which roads and which way round, and gives buildings and coast. It does not
  give track edges.
- **The FIA 2026 circuit map already on disk** (`app/out/sources/fia/monaco_2026.pdf`) is a vector
  drawing (about 67,000 drawn segments), not a picture. It states: centre line 3.337 km; sectors
  1.051, 1.419 and 0.867 km; intermediate 1 at 60 m before turn 5; intermediate 2 at 70 m before
  turn 13; speed trap 190 m before turn 10; 19 corners; marshal posts and light panels. A second
  page draws the pit lane with both safety car lines, the fast lane and the garages.
- **The Monaco government's own map services** (new find; public, no login). All in the official
  grid, RGF93 CC44 (EPSG:3944):
  - a topographic vector map with layers named *Routes (Emprises de circulations)* (carriageway
    areas, drivable and not), *Topographie principauté* (survey lines, split into open-air and
    **underground**), *Routes - Tunnels et ponts*, *Bâtiments Monaco* and *Terre et mer*;
  - aerial photographs from 2009, 2015, 2019 and 2020, served down to 2.6 cm a pixel (the true
    resolution of the photographs is still to be confirmed).
  - Marked "© Gouvernement Princier de Monaco", export switched off, no open licence stated.
- **Tools here:** GDAL 3.12 is installed (it reads and writes GeoPackage). QGIS and the Python
  geometry libraries are not.

## Which source decides what

| Feature | Decided by | Checked against |
|---|---|---|
| Which roads, direction, start | OpenStreetMap relation 148194 | FIA map |
| Road edges (kerbs, walls) | Monaco government topographic map | IGN and government photographs |
| Race-only edges (barriers across junctions, the chicane, the pit wall) | Photographs taken with the race set up, traced by hand | FIA drawing once registered |
| Tunnel plan | Government underground survey lines | OpenStreetMap tunnel ways |
| Heights, gradient, crossfall | IGN LiDAR HD, 0.5 m ground model | IGN surface model; the point cloud only where the two disagree |
| Pit lane, safety car lines | FIA pit drawing, registered, plus race-week photographs | OpenStreetMap pit way |
| Start, timing lines, corners, marshal posts, light panels | FIA map (its stated distances first, its drawing second) | Sector lengths |
| Kerbs | Race-week photographs (painted kerbs show) | FIA event notes |
| Buildings, sea, other roads | OpenStreetMap; government map where better | |

If the government map is not to be used, road edges fall back to tracing IGN's 20 cm photographs
with the LiDAR as a guide. That works, and is coarser (see "Expected accuracy").

## The file

Grid: **EPSG:3944** (RGF93 CC44), the grid Monaco's government uses: metres, known to QGIS. Heights
are metres above sea on the French datum the LiDAR uses (NGF-IGN69). This grid shrinks distances
by about 7 cm in every kilometre here, so **lengths are measured on the ellipsoid, not from grid
coordinates**, and both flat and 3D lap lengths are reported.

| Layer | Shape | Holds |
|---|---|---|
| `track_surface` | polygon | the racing surface between its edges |
| `track_edges` | 3D lines | left and right edge, in pieces, each with its source |
| `centreline` | 3D line with distance | midway between the edges, from the start line, clockwise |
| `stations` | points every metre | distance, height, gradient, crossfall, left and right width, covered or not |
| `pit_lane` | polygon and centre line | with entry and exit distance on the lap |
| `lines` | lines | start, control line, intermediates, speed trap, safety car lines, pit speed limit |
| `points` | points | corners 1 to 19, marshal posts, light panels |
| `kerbs` | polygons | where they can be seen and measured |
| `barriers` | lines | type where known |
| `covered` | polygons | the tunnel and other roofed stretches |
| `road_surface` | polygons | the full carriageway, for comparison with the racing surface |
| `buildings`, `water`, `roads` | | surroundings |
| `sources` | table | each source: address, date fetched, date of the data, licence, credit, checksum |

Every feature carries `source` (a row in `sources`), `source_id`, `evidence` (**surveyed**,
**mapped**, **measured from a photograph**, **taken from a drawing**, **inferred**) and
`layout_year`. Nothing is filled in to look complete: what cannot be established is left out and
listed in the report.

Layout year: **2026** (the FIA map on disk). Differences from 2025, the year of the replayed race,
are noted from the 2025 event notes, not silently merged.

## Steps

Scripts live in a new folder `mvp/geopackage/` (three small ones: `fetch.py`, `build.py`,
`check.py`); raw files and the result go under `mvp/data/geopackage/`, which is already ignored by
git.

1. **Set up.** A Python environment with GeoPandas (which brings Shapely and pyproj), Rasterio and
   PyMuPDF. QGIS for looking and tracing.
2. **Fetch**, each source once, kept exactly as received, one row each in `sources`:
   - OpenStreetMap: one Overpass query for the box, with relations, versions and dates kept;
   - Monaco government: the topographic vector tiles and the 2019 and 2020 photographs, only for a
     strip about 150 m either side of the route;
   - IGN: the 0.5 m ground and surface models as GeoTIFF, and the 20 cm photographs;
   - FIA: the 2026 map from disk; the 2025 map and event notes;
   - race-week photographs: dated Esri Wayback captures from May or June, after looking up which
     dates exist.
3. **Check the sources agree on position** before combining them: about ten points that show in
   all of them (kerb corners, wall ends). Report the offsets. Nothing is shifted to fit without it
   being said.
4. **Pilot on the hardest stretch first:** Tabac to Anthony Noghès with the pit lane (race-only
   edges everywhere), plus the tunnel. Steps 5 to 9 on that stretch, opened in QGIS over the
   photographs, looked at together, corrected. Only then the whole lap.
5. **Route.** Put the relation's ways in running order as one closed loop. Used only to pick out
   the right roads.
6. **Road surface and raw edges.** Take the carriageway polygons the route runs through; their
   two sides are the first left and right edges.
7. **Racing edges.** Where the race is narrower than the road, trace the barrier line from
   race-week photographs in QGIS. Register the FIA drawing first (pull the vector lines out, fit a
   shift, a turn and one scale on about ten points, hold five back, report the misfit): under about
   1 m it is edge evidence too, otherwise it only names and places things.
8. **Centre line and stations.** Midway between the edges, a point every metre from the start
   line.
9. **Heights.** Read the ground model at each station on the centre line and both edges. Under
   the tunnel and other roofs the scan cannot see the road: heights there are carried between the
   open ends and marked inferred.
10. **Pit lane, lines, points, kerbs, barriers,** from the sources in the table above.
11. **Surroundings,** clipped to the strip.
12. **Write the GeoPackage** with a saved QGIS style, so it opens ready to read.
13. **Check and report** (below).

## Checks

- Lap length against 3,337 m, and the three sectors against 1,051, 1,419 and 867 m. Aim: within
  10 m on the lap.
- Edge agreement: distance between the edges used and the same edges measured independently on
  photographs at about 30 held-back spots: median, 95th percentile, worst, and where.
- No building inside the racing surface except where it is roofed; each such case listed with its
  OpenStreetMap id.
- Shapes are valid and closed, edges do not cross, width never jumps between neighbouring stations.
- Every feature has a source and an evidence class; the report lists what is missing.

**Expected accuracy** (a forecast from the sources' nature, not a measurement): permanent edges
from the government map about 0.1 to 0.3 m; race-only edges traced from photographs 0.3 to 0.5 m;
heights 0.1 to 0.2 m in the open and unknown under roofs. Without the government map, edges are
more like 0.5 to 1.5 m.

## Rights

The result mixes sources with different terms, so it stays on this computer unless an open-only
copy is exported (the `source` column makes that one filter):

- OpenStreetMap: ODbL, credit and share-alike;
- IGN: Etalab Open Licence 2.0, credit;
- Monaco government services: public to view, no licence to reuse found;
- FIA drawings: © FIA and Formula One, reference only;
- Esri Wayback: provider terms, for looking and measuring, not for redistribution.

## Decisions for Nathan

1. **Use the Monaco government map and photographs?** Recommended: yes, for this private file,
   tagged so they can be filtered out. It is the one source that has surveyed road edges and the
   tunnel.
2. **Go-ahead to fetch** from OpenStreetMap (Overpass), IGN, the FIA documents page and Esri
   Wayback.
3. **Install QGIS** and the Python libraries.

## Not in this plan

Minecraft, LEGO, race replay, other circuits, and any request to the FIA, the Automobile Club or a
survey company.
