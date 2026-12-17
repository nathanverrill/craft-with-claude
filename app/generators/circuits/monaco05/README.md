# Monaco at 1 block = 0.5 m: sources, method and known issues

> Craft with Claude · © 2026 Nathan Verrill · github.com/nathanverrill/craft-with-claude · MIT License · Not affiliated with, endorsed by or supported by Anthropic, Microsoft or Mojang.

The Circuit de Monaco and its town, built on 2026-12-16 in world-v11 (the superflat world) by the
plan in `docs/monaco-circuit-plan.md`. Scale 0.5 m a block across and up. The area's centre is
at x 3000, z 0; the frame box is x 1664..4336, z −1574..1573. Sea level is y −16. Pole position is
at `tp @me 2272 -8 363`.

## Data sources

| Source | What it gave | Licence, credit | Where it is |
|---|---|---|---|
| **IGN LiDAR HD**, ground (MNT) and surface (MNS) on a 50 cm grid, fetched 2026-12-16 (a 50 cm grid is the sample spacing, not a stated 50 cm accuracy) | the height of every block of ground, road and roof; surface minus ground gives each roof's shape and finds buildings the map lacks | Etalab Open Licence 2.0, "IGN LiDAR HD" | `app/out/geo/monaco05.ign_{ground,surface}.json`, as rasters in `app/out/circuit/monaco05/*.f32` |
| **IGN aerial photos**, zoom 19 (about 0.22 m a pixel), 121 tiles along the lap, fetched 2026-12-16 | road widths, kerbs, barriers, run-off, tunnel mouths, roof colours; looked at, never pasted | Etalab Open Licence, "© IGN-F / Géoportail" | `app/out/geo/tiles/ign/19/`, index `monaco05.ign.z19.json` |
| **OpenStreetMap** (already kept) | the georeferenced road geometry (volunteer-mapped, not survey-grade) of the roads the lap runs on, their names, tunnel tags, widths and lanes; 677 building footprints in the area; parks, piers, pools, footways, roads | ODbL, "© OpenStreetMap contributors" | `app/out/geo/monaco.osm.json` |
| **MultiViewer** (F1 live timing, already kept) | F1's lap trace (which roads, which way, where the lap starts) and the 19 numbered corners | F1 live-timing data via api.multiviewer.app; private use | `app/out/sources/multiviewer/monaco.json` |
| **OpenF1** (already kept) | the 2026 qualifying pole lap (session 11295, car 12, 72.051 s): braking points, timing lines, slowest corners; the pole lap's positions are the independent check below. OpenF1 describes its location data as approximate, weakest across the track. None of it goes into the F1 registration | CC BY-NC-SA 4.0, "openf1.org"; non-commercial | `app/data/openf1/` |
| **Official facts** (FIA, F1) | lap 3.337 km, 19 corners, direction | cited | `centre.py: OFFICIAL_M` |
| **bacinger/f1-circuits** `mc-1929.geojson` | a check only: an outline hand-drawn in Google My Maps (its README), so independent of OpenStreetMap but not a survey | MIT, Tomislav Bacinger | `app/out/sources/bacinger/` |

Not used: TUMFTM's racetrack database (it has no Monaco), Google Maps or its 3D view, game or sim
models, other leagues' builds, FIA homologation drawings (not public). Not yet consulted: the FIA's
public Monaco event documents (circuit map, pit lane and race-director notes), worth checking for the
start line, pit lane and run-off.

## How the circuit was drawn

The scripts are shared and work at any scale (`app/generators/circuit/`, tests in
`app/tests/test_circuit_shared.py`). They are self-contained: they import only the bridge and each
other, and read no other circuit's files. Agents made the design choices; scripts placed every block.

1. **Frame** (`frame.py`). The world's blocks line up one to one with the scan's 50 cm raster:
   block (x, z) is scan column x − 1664, row z + 1574. Height is y = −16 + metres ÷ 0.5.
2. **Feasibility** (`feasibility.py`). The build limit, y 319, is 167.5 m above the sea. Within
   300 m of the lap the ground reaches 94 m and the roofs 125 m, so it fits. The box's corners
   rise to 234 m (the heights above Monte-Carlo), so the area is the lap plus 300 m
   (5.08 M columns) and the corners are left out, not capped.
3. **F1 registration** (`f1fit.py`). One similarity (scale, rotation, shift; F1's y flipped)
   places F1's coordinates in the frame. It is fitted from MultiViewer's 2022 lap trace to
   OpenStreetMap's drivable roads: a search over rotations, iterative closest points, then a
   pattern search on the mean distance to the roads. Result: 9.987 F1 units a metre, rotation
   −1.27°, the trace typically 1.41 m from a road, 5.46 m at the 95th percentile (all 683 points
   within 30 m). It is stored as `f1` in `frame.json`, and no OpenF1 data is used in it.
4. **Centre line** (`centre.py`, `matching.py`). MultiViewer's lap trace, placed by that
   registration, is map-matched onto OpenStreetMap's drivable roads with a Viterbi walk. The road may not jump between
   roads that don't meet. 100% of the lap matched. So F1 decides the route, its direction and its
   start (station 0 is where F1's trace starts, the finish line), and OpenStreetMap provides the
   georeferenced road geometry (not survey-grade). The line is resampled every metre (3,323 stations), with each metre's road name and
   tunnel tag.
5. **Track design** (agent **adamsapple**, the `adamsapple-build` and `adamsapple-convert`
   skills: 112k tokens, 44 tool calls, about 6 minutes). The track config
   (`track_config.json`) comes from the photos at 14 measured stations, the pole lap's telemetry
   and knowledge of the circuit:
   - **widths:** left/right from 4.0 m to 7.0 m;
   - **one shift:** +2 m at the Fairmont hairpin;
   - **kerbs:** 34 ranges, 1 m wide;
   - **barriers:** armco with debris fences by default, plus 15 changes, among them a "tecpro" kind on the outside of heavy corners;
   - **run-off:** three escape roads (Sainte-Dévote, Mirabeau Haute, the Nouvelle chicane);
   - **tunnel:** s 1493–1866, 7 m high;
   - **pit lane:** harbour side, s 2935 to s 260, its middle 6 m off the edge, 7 m wide, 40 m taper;
   - **lines:** a 20-slot grid 8 m apart from s 3314; timing lines at s 1056 and s 2470; 21 braking markers at 150/100/50 m before T1, T3, T5, T6, T8, T10, T12, T15 and T18.
6. **Heights** (`strip.py heights`). The road's height every metre is the median of the scan's
   ground at five points across it. The tunnel is on a straight grade between its scanned ends.
   The result is smoothed along the lap: 41.9 m of climb (1.1 to 43.1 m above the sea), steepest
   grade 11.8%.
7. **Racing line** (`strip.py racing`): minimum curvature inside the edges, less half a car.
8. **Track strip** (`strip.py write`, 3.09 M cells, written offline). It is swept every 0.25 m
   along and across, and each column goes to the sample nearest the centre line. It holds:
   - the asphalt, white edge lines, kerbs in 1 m red/white stripes, the racing line, start line, grid, timing lines and braking markers;
   - 1.5 m of fill under the road and 6 m of air over it;
   - barriers and fences;
   - the tunnel's walls, roof and lights every 6 m;
   - the pit lane with its wall;
   - buried lodestone markers every 10 m (chiseled tuff under the pit lane).

   It uses only the blocks reserved for tracks (`app/generators/track_blocks.json`).
9. **Ground and sea** (`ground.py`, 22.6 M cells). Every column gets the scan's ground as a shell:
   its top block, plus filler down to its lowest neighbour's top, at least two blocks. Top blocks
   by OpenStreetMap and the scan:
   - roads `gray_concrete`;
   - footways and squares `polished_andesite`;
   - parks, gardens and vegetation the scan shows `grass_block`;
   - faces steeper than 1.5 m a block `stone`;
   - piers `smooth_stone`.

   The sea is where the scan's ground is at or under 0.3 m. Swimming pools are 2 m basins. Outside
   the area, in the chunks it touches, the flat world's grass at y 0 meets it.
10. **Buildings** (`buildings.py`, 8.83 M cells). There are 1,121 buildings: 677 from
   OpenStreetMap footprints, and 444 more found in the scan alone (smooth roofs 3 m or more over
   the ground, at least 40 m², not over the sea). Each is a shell:
   - outer walls from the ground to the scan's roof, cell by cell, with a 3 x 3 median against spikes;
   - the roof, and faces where roof heights change;
   - windows in bays, a trim band at each floor, shopfronts between piers on the ground floor, shutters, parapets on flat roofs.

   The district styles (`styles.json`) are by agent **keralis** (the `keralis-build` skill: 85k
   tokens, 17 tool calls, about 3 minutes): Monte-Carlo 487, La Condamine 364, Monaco-Ville 236,
   Fontvieille 34. Nine landmark footprints are left empty for their own builders.

The world was backed up first (`app/backups/world-v11-20261216-215033.tar.gz`). The passes went in
with the server stopped. Each pass is one entry in the build list, with its credit, skills and
sources logged.

## Checks (`checks.py`, all pass)

| Check | Result |
|---|---|
| Lap length within 0.5% of 3,337 m | 3,322 m, −0.43% |
| Road within 1 block of the scan (open stations) | 99.8% |
| Strip in the world as planned (every 3rd cell) | 1,031,008 of 1,031,008 |
| Reserved track blocks off the track (sampled beside it) | 0 |
| At least 5 blocks of air over the road (sampled) | 0 short |
| Corners within 10 m of MultiViewer's | 19 of 19 (worst T4, 5.7 m) |

## Validation against independent data (`validate.py`)

`PYTHONPATH=app python3 app/generators/circuit/validate.py monaco05 --lap 'app/data/openf1/pole_location_*.json' --bacinger 'app/out/sources/bacinger/*/circuits/mc-1929.geojson'`.
These figures measure agreement between datasets, none of them survey-grade. They are not an
independently established absolute accuracy.

| Measure | Result |
|---|---|
| Lap length, flat / along the road in 3D | 3,322.5 m (−0.43%) / 3,325.4 m (−0.35%) of 3,337 m |
| F1 registration (MultiViewer's 2022 trace to the roads) | trace to roads median 1.41 m, 95th percentile 5.46 m |
| Pole lap used in the registration? | no: the registration uses no OpenF1 data at all |
| Pole-lap samples | 292: 272 outside the tunnel, 20 in it |
| Horizontal distance to the built centre line | median 1.31 m, 95th percentile 5.13 m, max 15.24 m (in the tunnel) |
| Inside the built edges | 275 of 292 (94.2%); outside the tunnel 264 of 272 (97.1%) |
| Inside or within 1 m of the edges | 283 of 292 (96.9%); outside the tunnel 269 of 272 (98.9%). The furthest is 2.20 m out at Portier (s 1369) |
| Vertical: telemetry height vs built road (outside the tunnel) | F1's heights sit on their own datum, 46.65 m from sea level; after removing that offset, median 0.09 m, 95th percentile 0.45 m |
| Built centre line vs bacinger's outline | median 0.35 m, 95th percentile 3.96 m, max 8.76 m |

Independence:
- **The pole lap** was not used in the registration, which uses no OpenF1 data. It still passes
  through that registration, and the registration's own error (the trace typically 1.41 m from a
  road) is about the same size as the pole lap's median distance from the centre line (1.31 m). So
  the horizontal figures cannot be blamed on the reconstruction alone: they bound the
  reconstruction and the registration together. The vertical figure only uses F1's height
  differences: its datum is removed as one offset.
- **The registration and the centre line share a source.** Both use OpenStreetMap's roads and
  MultiViewer's trace, so the pole lap and bacinger are the only independent checks.
- **bacinger** was drawn by hand on a web map, not from OpenStreetMap, so it is independent of the
  centre line's geometry. It is not a survey either. Its MIT licence covers the repository, but it
  was traced in Google My Maps, so its upstream terms are unclear. It is used only as a check and is
  kept out of anything generated.
- **MultiViewer's trace** chose the roads and also supplies the corner check. That check (19 of 19
  within 10 m) is therefore not independent.

Not measured yet:
- **Widths:** there is no independent per-corner measurement against the photos. The widths are
  AdamsApple's own photo measurements at 14 stations.
- **Lateral line:** OpenF1's lateral position is its weakest axis, so "inside the edges" tests the
  registration and the road together, not the driver's line.

## Fidelity, part by part

| Part | Evidence |
|---|---|
| Circuit geometry (route, centre line) | strong: OSM road geometry on F1's route; agrees with bacinger and the pole lap as above |
| Road elevation | measured outside the tunnel (the scan; the pole lap agrees to 0.1 m); graded inside it |
| Track width | partly measured: photos at 14 stations; four race layouts from knowledge |
| Surrounding buildings | scan heights on OSM or scan footprints; facades procedural |
| Kerb geometry | not established: placed by corner, 1 m wide, not measured |
| Barrier placement and type | not established: by knowledge, not surveyed race-day positions |
| Road camber | not established: every cross-section is level |
| Surface friction | not established (blocks) |
| Race-day infrastructure | not built |
| Vehicle dynamics | not validated |

## Known issues

**Track**
- **The lap is 12 m short** along the road in 3D (−0.35%; 15 m, −0.43%, measured flat). It follows
  OpenStreetMap's road centre lines, not the racing line or F1's measured line. This is within the
  plan's 0.5%.
- **The start line** is put at station 0, where F1's trace starts (the finish line). Monaco's
  real start line may sit a little apart from it.
- **Measured and not measured.** Widths were measured on the photos at 14 stations. At
  Sainte-Dévote, Casino Square, the Nouvelle chicane and the Swimming Pool, the everyday photos
  don't show the race layout, so those widths come from knowledge.
- **Off-centre road lines.** Except at the hairpin, an off-centre OpenStreetMap line is handled
  with unequal left/right widths rather than a shift. A wrong centre there shows as a lopsided road.
- **The tunnel:**
  - its road is a straight grade (the scan sees the hotel, not the road inside);
  - its 7 m height is from knowledge, not measurement;
  - OpenStreetMap's short tunnel at Portier (s 1390–1407) was dropped because the photos show open road;
  - pole-lap positions run up to 11 m outside the tunnel's edges: a suspected positioning error with no
    satellite signal, not established.
- **The pit lane** is a parallel band with smooth tapers, not OpenStreetMap's own pit road. Its
  entry and exit are approximate.
- **Braking markers** come from speed integrated over time and scaled to the lap, good to
  about ±15 m.
- **Not drawn:** sector boards, grandstands, gantries, race-day infrastructure. There is no DRS in
  2026; the config's `drs` entry is unused.
- **Steps:** the road climbs in whole 0.5 m blocks, with no slabs.
- **The racing line** reports a tightest radius of 3.5 m. The designer's own check puts the
  tightest spots at about 6 m (hairpin, chicane).
- **The built line came from the earlier fit.** The world was built from a centre line placed
  with the earlier real-size Monaco's F1 fit, before these scripts had their own. Rebuilt with
  the circuit's own registration (`centre.py --compare`), the line lands on it: median 0.22 m,
  95th percentile 0.31 m, max 2.85 m; length 3,323.8 m against 3,322.5 m; the start 0.25 m away;
  corners within 2 m. So `track.json` is kept as built. The pole lap has not been refitted to
  the built line (plan step 11a and the telemetry checks of step 12).

**Ground and sea**
- **The sea floor is invented.** The laser scan does not see under water, so the floor is 1.5 m
  deep at the shore and 0.12 m deeper per metre out, to at most 10 m. The real Port Hercule and
  the open sea are deeper.
- **The area's edge** is a cliff or a wall where it meets the flat world at y 0. The sea is held
  in there by a wall of ground down to the floor.
- **Where the scan has no data** (4% of the box, mostly open sea) the column is treated as sea.
- **Road surfaces** off the track are bands of OpenStreetMap lines at a width set by road type,
  not their real outlines.
- **Trees.** Vegetation is found in the scan but laid only as grass: no trees yet. Some rough
  roof edges may have been read as vegetation, and some trees over pavements as nothing.
- **Yachts** in the harbour are left out; boats would need a build of their own.

**Buildings**
- **Interiors:** they are shells with no floors or rooms inside.
- **One window rhythm per district.** Monte-Carlo's Belle Époque buildings and its glass towers
  share one rhythm (Keralis suggests a tower style for roofs over 30 m).
- **Balconies** are in the style config but not yet placed by the script.
- **Scan-only buildings** (444) may include large walls, sheds or other structures that are not
  buildings. Their outlines are the scan's, so their walls are rougher than mapped buildings'.
- **The 3 x 3 roof median** removes antennas and masts along with real small features.
- **The nine landmarks are empty footprints** until their builders make them: Casino and Opéra,
  Hôtel de Paris, Fairmont, Sainte-Dévote chapel, Prince's Palace, Oceanographic Museum, Yacht
  Club, Stade Nautique Rainier III (its diving tower).

**Process**
- **No undo.** Each pass is one build-list entry without an undo snapshot (tens of millions of
  cells). The backup above is the undo.
- **The checks sample** (every 3rd strip cell; clearance and stray blocks on samples), so a
  rare fault can slip through.
- **The old F1 line overlay fails.** `app/generators/f1_reference.py monaco` stops with an error:
  it needs lap files from the earlier real-size build that are no longer there.
- **Plan steps still to do:** landmarks, trees and gardens, cars, the pole-lap playback, the
  telemetry checks, and the four reviews (adamsapple-review, alpine1, fwhip, world-check).
