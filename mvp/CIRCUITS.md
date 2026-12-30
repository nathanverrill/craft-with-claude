# Building circuits: plan and data sources

Circuit-specific geometry. Session-specific observations. Circuit-independent reconstruction
algorithms. Platform-independent outputs.

The circuit is established from geographic and survey sources first, and never shaped by race
telemetry. Race data is registered to it afterwards, and the circuit constrains the reconstruction.

## 1. General plan

### What a circuit is (the place files, all in metres)

`data/place/<circuit>/`:

| File | Holds |
|---|---|
| `origin.json` | lat/lon origin, axes, datum, sources |
| `route.csv` | every metre round the lap: s, east, north, up, left and right boundary offsets, gradient, camber, level |
| `pit_route.csv` | the pit lane the same way, with entry and exit s on the circuit |
| `features.json` | timing lines (start/finish, sector 1 and 2), tunnels and covered sections, bridges and road levels, kerbs, barriers, run-off and gravel by s range and side |
| `ground.f32` + `grid.json` | ground heights around the circuit |
| `sources.json` | for each feature: source, licence, and confidence (surveyed, mapped, measured from photos, designed, unknown) |

### Order of work

1. **Frame.** Origin at the box centre, and local east/north metres. Elevation is in metres above sea, on the national datum.
2. **Route and direction.**
   - F1's lap trace (MultiViewer) decides which roads, which way, and where the lap starts.
   - It is map-matched onto OpenStreetMap's raceway and roads.
   - Check: length within 0.5 % of the official length.
3. **Boundaries.** Left and right edges, from the best available source, in this order:
   1. TUMFTM widths (extracted from satellite images; its centre lines are smoothed OpenStreetMap lines in a local metric frame, registered rigidly to the map);
   2. edges measured on aerial photos;
   3. OpenStreetMap `width`;
   4. a default, marked "designed".
4. **Elevation, gradient, camber.**
   - Height along the centreline and at both edges, sampled from the elevation model.
   - Gradient comes from the centreline heights, camber from the height difference across the track.
   - The confidence depends on the model's resolution.
5. **Levels.** OpenStreetMap's `bridge`, `tunnel` and `layer` tags, plus the elevation, give every stretch a level. A crossing (a figure of eight) becomes two levels at the same east/north, so matching uses height as well as position.
6. **Pit lane.**
   - The geometry comes from OpenStreetMap's pit raceway ways.
   - Gaps are filled from aerial photos or the FIA pit lane drawing, never from race telemetry.
   - Entry and exit are lines at the points where it leaves and joins the circuit.
   - Width comes from TUMFTM where it covers the pit lane, else from photos, else the FIA drawing.
7. **Timing lines.**
   - Start/finish is the start of F1's lap trace.
   - Sector lines come from the sector lengths in the FIA event notes (circuit map page), scaled to the route's length.
   - If only telemetry can place them, they are marked "estimated from timing". Telemetry timestamps run about 0.28 s early against official lap timing at Monaco, about 20 m at speed.
8. **Kerbs, barriers, run-off, gravel.**
   - OpenStreetMap `barrier`, `kerb` and `surface` tags.
   - Edges measured on aerial photos.
   - Existing designer configs where they exist, marked "measured from photos".
9. **Checks.**
   - Lap length.
   - Boundaries never cross.
   - The pit lane joins the circuit at both ends.
   - Every crossing has two levels.
   - Every feature names its source and confidence.

One builder, `place/build.py <circuit>`, does all of this from a small per-circuit file (`circuits/<circuit>.json`). That file holds only:
- the box;
- the source file names;
- the OpenStreetMap IDs to use or skip;
- manual measurements from photos, each with its photo tile.

No circuit gets its own code.

### The reservation: reserve first, build around it, resolve vertical exceptions later

Before anything is built round a circuit, the land for the circuit and what serves it on race weekend is reserved: whole streets, plazas it occupies, the entire pit complex, run-off and escape roads, quays. It is land, not the racing surface. Anything else that later overlaps it is cut off.

Who decides what: geographic facts come from source data; where to reserve is decided by looking (an agent or a person, over the aerial photograph); smooth, valid geometry and the conversion to blocks are software.

1. `place/reservation.py <circuit>` computes a start (the measured corridor out to its road's edge, the pit lane) and joins to it the areas drawn by eye, then rounds the outline. Metres, no platform.
2. `place/reservation_design.py <circuit> sheets|views|add|remove|list|drop|save` is the design tool: working sheets with a metre grid over the photograph, the pictures to show (photograph and map, translucent), areas added or taken out as corner points, and `save`, which keeps the result in the circuit's own folder.
3. `circuits/<circuit>/` (checked in, WGS84): `reservation.geojson` (one outline), `reservation_sections.geojson` (a feature a section, with its colour), `reservation_design.geojson` (what was drawn, by whom and why). Once approved, these are the design.
4. `playback/minecraft_reservation.py <circuit> <placement.json> preview|mask|write|picture` is the Minecraft adapter: a picture of the mask before anything is built, the mask stored with the bridge, the marker blocks, and a picture of the saved world checked against the mask.
5. Tunnels, bridges, gantries and buildings over the circuit are deferred to a clearance pass with height ranges.

### Reconstruction, the same for every circuit

1. **Register** OpenF1 positions to the circuit: one similarity fit per session, error measured, raw data kept.
2. **Classify each position** by route: circuit, pit or off. Use the boundaries, the level and the pit time windows.
3. **Hold it inside the boundaries**, unless speed and heading show a real excursion. Then it stays off, marked "off track".
4. **Covered sections** (any feature marked as having no satellite fix): carry the car through from entry to exit along the route, marked inferred.
5. **Smooth along the route** in time. Keep the sideways position, so racing lines and overtakes survive. Timing is kept: line crossings within about 0.1 s of raw.
6. **Status:** racing, pit, finished or retired, from laps, pits and classification. A retired car leaves when it stops or leaves the circuit.
7. **Output:** the platform-neutral package, positions relative to the installed routes plus the quality, route and status changes.

## 2. Data sources (general)

| Feature | First choice | Fallback | Licence |
|---|---|---|---|
| Route, direction, start | MultiViewer lap trace + OpenStreetMap roads | bacinger outline | private use; ODbL; MIT |
| Boundaries | TUMFTM widths (from satellite images, where it covers the circuit) or widths measured on photos | OSM `width` | LGPL-3.0; per photo source |
| Elevation | national laser survey: IGN LiDAR HD (France, Monaco), USGS 3DEP (US), PDOK AHN (NL), GSI 5 m (Japan) | Terrarium global tiles (30–90 m) | open, per country |
| Levels, tunnels, bridges | OSM `bridge`/`tunnel`/`layer` + elevation | photos | ODbL |
| Pit lane | OSM pit raceway | FIA pit lane drawing; aerial photos | ODbL; FIA reference only |
| Sector lines | FIA event notes: sector lengths | timing-derived, marked as an estimate | FIA reference only |
| Kerbs, barriers, run-off | OSM tags + aerial photos | designer configs | ODbL; per photo source |
| Race | OpenF1 (positions, laps, pits, classification) | none | CC BY-NC-SA 4.0 |

Aerial photos: IGN (France, Monaco), GSI seamless photos (Japan), USGS, PDOK, and Esri for looking only. They are used to measure, never copied into the place.

## 3. Monaco

**In hand** (private data repo `circuits/monaco`, `circuits/monaco05`):
- OpenStreetMap, including the pit ways 850261588 and 1388331347;
- MultiViewer (corners, marshal sectors, lap trace);
- IGN LiDAR HD ground and surface at 0.5 m;
- IGN photos at zoom 19 along the lap;
- the FIA 2026 pit lane maps PDF;
- OpenF1 2025 race (session 9979, Nathan's package);
- the track designer's measured widths, kerbs, barriers, run-off and tunnel (`monaco05/track_config.json`, from photos).

TUMFTM has no Monaco.

**Steps**
1. **Route, boundaries and features from the general builder:**
   - widths: the designer's photo measurements, marked "measured from photos";
   - elevation, gradient and camber: from the 0.5 m LiDAR, surveyed and high confidence;
   - the tunnel: marked as a covered section.
2. **Pit lane:** the two OSM ways. The unmapped 145 m beside the main straight is filled by a stated assumption: alongside the right track edge, marked "assumed (not mapped)". The telemetry median is gone. A measurement on the IGN photos can replace the assumption later (input data only).
3. **Sector lines:** FIA event notes sector lengths (1.051, 1.419, 0.867 km).
4. **Rebuild** the 2025 race against the new place and compare with the baseline (`mvp-replay-baseline`).

**Replaced:** `place/from_monaco05.py` and `place/pit_from_osm.py`, both Monaco-only.

## 4. Suzuka

**Superseded for geometry (29 December 2026).** Suzuka's surveyed map, with 5 m laser heights, kerbs, run-off and barriers, is
`suzuka-baseline-2` (`docs/circuit-geojson-plan.md`). Use it for any build. What follows is the earlier, coarser version.

**In hand** (private data repo, `circuits/suzuka` and `shared/`, not yet checked out here):
- OpenStreetMap;
- MultiViewer;
- TUMFTM `tracks/Suzuka.csv` (centreline with measured left and right widths) and `racelines/Suzuka.csv`.

**Corrected after checking what was already on disk:**
- Elevation: Terrarium tiles already cached (8 m samples). Used as is, marked coarse; camber recorded as missing. GSI 5 m not fetched.
- GSI aerial photos: already cached (85 tiles, zoom 18). Not needed for the build.
- FIA event notes (2026 Japanese GP) already in hand: sector lengths 2.184, 2.526, 1.097 km.
- Pit lane: OSM way 120917578 ("Pit Lane", width 8 m) joins the circuit at both ends.
- OpenF1 2025 race (session 10006): only five fastest laps were cached, so the full race was fetched in bulk (one request per driver, 640,980 positions, 5.5 MB).

**Originally listed as needed (superseded by the above):**

| Data | Source | Size (estimate) |
|---|---|---|
| Elevation | GSI 5 m DEM tiles (`cyberjapandata.gsi.go.jp`, dem5a; laser survey where covered, else 10 m) | a few MB for the circuit box |
| Aerial photos | GSI seamless photos at zoom 18–19, along the lap and pit lane (`bridge geo pictures --source gsi`) | tens of MB |
| Race | OpenF1, 2025 Japanese GP race: ~20 per-driver position requests plus ~10 shared | ~5–6 MB compressed |
| FIA | 2025/2026 Japanese GP event notes (circuit map, pit lane), if not already in the pit lane maps PDF | one PDF |

Fetching GSI elevation needs a small addition to the fetcher, beside `geo ign`. GSI photos are already supported.

**What Suzuka tests**
- **The crossing:** the figure-of-eight bridge (the back straight over the Degner–hairpin section) has two levels at one east/north. Matching must use height, or cars jump between the two roads.
- **Measured widths:** TUMFTM widths replace designer values. They come from satellite images, leave out kerbs and state no accuracy, so check them against edges traced on photos.
- **Coarser elevation:** 5 m against Monaco's 0.5 m, so camber has lower confidence.
- **No covered section:** the reconstruction must run without a tunnel.

**Steps**
1. Check out `circuits/suzuka` and `shared/tumftm` from the private data repo.
2. Fetch the GSI elevation and photos, and the OpenF1 race, after approval.
3. Write `circuits/suzuka.json`: the box, the source names, and any OSM IDs to skip.
4. Build the place with the general builder, then run the checks. They must find two levels at the crossing.
5. Register, reconstruct and package the race with the same code as Monaco.
6. Check: no car changes level at the crossing; lap timing within about 0.1 s of raw; jumps over 12 m in 0.1 s near zero.

## 5. Decisions needed

- Approval to fetch Suzuka's elevation, photos and 2025 race (section 4).
- Whether sector lines may be timing-derived, and marked so, where no FIA map shows them.

## 6. Result (2026-12-22)

Both circuits build and replay with identical code (`place/build.py`, `replay/race.py`, `replay/package.py`, `viewer.html`); only `circuits/<name>.json` and the source files differ.

| | Monaco | Suzuka |
|---|---|---|
| Length (official) | 3,317 m (3,337) | 5,803 m (5,807) |
| Centreline source | map-matched route, widths from photos | TUMFTM, rigid fit to OSM 0.89 m median |
| Elevation | IGN LiDAR 0.5 m, camber measured | Terrarium 8 m, camber missing |
| Covered / levels | tunnel s 1485-1858 | crossing: bridge s 4884-4919 over underpass s 2454-2697 |
| Pit lane | 582 m, OSM + assumed gap | 889 m, OSM |
| Race fit (median) | 1.5 m | 0.99 m |
| Racing jumps >12 m in 0.1 s | 7 | 2 |
| Line crossings vs raw (median) | -5 ms | -11 ms |
| End states vs classification | 18 finished, 2 retired: matches | 20 finished: matches |
| Replay package, 2 Hz | 0.73 MB gzip, p95 0.63 m | 0.64 MB gzip, p95 0.58 m |

Missing, represented as missing: kerbs, barriers, run-off (both); camber (Suzuka).
