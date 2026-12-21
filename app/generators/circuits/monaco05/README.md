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

11. **The harbours** (`sea.py`, `ground.py --harbour`, 2.0 M cells, 2026-12-17). The scan's bare
   ground kept tightly moored boats as land, so the ground pass had laid 267,073 columns of paving
   islands (with air under them) in Port Hercule and Fontvieille. Inside OpenStreetMap's marinas the
   sea is now flooded out from the water the scan sees, held back by the coastline, piers (widened to
   2 m), buildings and roads; flooded cells whose ground stands 0.3 to 3 m over the sea are boats, and
   are sea again.
12. **Trees** (`trees.py`, 3.1 M cells). Canopy is the scan's surface over its ground (2 to 25 m)
   away from buildings, the track, the sea and the moored boats; patches thinner than 2 m (eaves,
   towers and terraces the footprints miss) and smaller than 2 m² are left out, and so is any canopy
   within 2 m of a building's roof height near it. Every canopy cell is leaves from the crown's
   underside (0.45 of its height) up to the scan's canopy top, so crowns keep their real outlines;
   under 3.5 m it is a bush from the ground. Trunks stand at canopy peaks (4,326); a peak 6 to 22 m
   tall with at most 20 m² of crown near its top, standing apart, is a palm (1,951), built as a
   leaning trunk with arching fronds instead of the scan's blob. Leaf kinds (oak, dark oak, jungle,
   azalea, spruce) are spread over the crowns from their trunks: the scan does not tell species.
13. **Boats** (`boats.py`, 488 k cells). The sea's surface standing 1 m or more over the water is a
   boat (319, 6 to 2,500 m²), as moored when the scan was flown; boats touching in the scan are cut
   apart at narrow joins. Each is a hull from 1 m under the water to its low deck (portholes in the
   top course), a teak deck, and superstructure decks stepped to the scan's heights with window
   bands every 2.5 m; spikes 3 m over their neighbours are masts.
14. **Landmarks.** The Casino and the Salle Garnier by agent **grian** (see its own section below).
   The other eight landmarks are plain shells from the scan in their district's style
   (`buildings.py --landmarks Casino`, 483 k cells) until their builders make them.
15. **The real pit lane** (`strip.py`, `restrip.py`, 2026-12-17). Three critics reviewed the circuit
   from aerial renders (`app/out/circuit/monaco05/reviews/`): **f1** (4/10 for accuracy),
   **adamsapple** (7/10) and **alpine1** (5.5/10). Two of the three put the pit lane where it really is:
   on the quay, along OpenStreetMap's *Voie des stands* and *Sortie des stands*. The lane now follows
   those ways (blended into the track over 25 m), with a fast lane, a dashed divider, an inner lane,
   11 painted boxes, a pit wall and entry/exit lines. The grid has 22 slots with a yellow front line
   and white sides. `restrip.py` gave the columns the old parallel lane no longer needs back to the
   boulevard (ground, buildings, trees: 10,330 columns) and cleared buildings out of the columns the
   new lane takes (14,048). Kerbs and a TecPro barrier were added at T13–T16, the hairpin and T19.
16. **Race-day kit** (`raceday.py`, `raceday.json`, 248 k cells). alpine1 saw that the scan was flown
   with the race-time stands up, so the scan's structures at the five stand sites are taken down and
   rebuilt as grandstands (seating rows, frames, roofs, red and white sections). Also: 11 team garages
   on the pit lane (team colours, doors, hospitality glass, lit booms), pit-wall stands, the start
   gantry with its five light columns, the pit-exit lights, marshal posts behind the barriers (11 of 20
   fit; the rest have no room) and three footbridges. Nothing goes into the strip or its air. Over the
   road, only spans go in (gantry beam, footbridge decks, booms, pit-wall stands), and the write first
   clears 30 m over the open road of anything else (`--clear-over-strip 30`; 11.6 M cells all told).
17. **Trees, not buildings** (`vegetation.py`, `regreen.py`, 679 k cells). A row of dense plane trees
   is as smooth in the scan as a roof, so step 10 had raised some as scan-only buildings (Boulevard
   Albert 1er beside the pit straight was a 300 m terracotta wall). The IGN photos now settle it:
   a scan-only building leaves out every cell the photo shows as vegetation (green, or IGN's dark,
   blue-grey canopy). `regreen.py` cleared those columns (46,714) and gave them their ground and trees.
18. **The outside sea** (`ground.py --outside-sea`, 41.3 M cells). The sea now runs on past the
   scan's box instead of stopping at a wall, so a view out to sea has a horizon.
19. **The Nouvelle chicane** (`strip.py`: `escape_roads`, `sausages`). The escape road now runs straight
   on from the braking zone on the approach heading for 95 m, from 5 m left to 4 m right of that
   line, leaving out what the scan shows as buildings, and meets the track again after T11 (adamsapple
   F5). The old curving run-off was given back (`restrip.py`). Raised yellow sausage kerbs, 0.5 m, stand
   behind both apex kerbs, which are now 1.5 m wide (adamsapple F4). The inside of the chicane has no barrier (`"kind": "open"`, stations
   2074–2152): kerb, then run-off that runs into the escape road (`"join": "right"`).
20. **The tunnel** (`tunnel.py`, 9,157 cells). Every wall column the strip plans is dressed.
   - **The outer (sea-side) wall:** where the world just outside is open from 1.5 to 5.5 m over the
     road, for runs of at least 10 m (165 m in all, s 1507–1825), it becomes a colonnade of openings
     with views out: a 1 m parapet, pillars every 7 m and a beam under the roof.
   - **The inner wall:** a continuous run of framed advertising hoardings (generic colours, no brands),
     6 m panels from 1.5 to 3.5 m, lit from above.
   - **Lamps** stand on the outer wall where there are no openings.

   `checks.py` reads the dressed cells from `tunnel_cells.json`.
21. **Cliff faces** (`skirt.py`, 993 k cells). Beside the road the ground pass's shells stopped high on
   the banks the road is cut into, leaving open faces (and, from above, a view into the void). Within
   30 blocks of the strip's edge, but not within 40 of the tunnel, banks standing over the road are filled
   with stone down to the road's foundations. Only air is filled.
22. **Playback** (`playback.py`). The 2026 pole lap is turned into a 20-a-second path on the built
   circuit: Antonelli, lap 27, 72.051 s.
   - **Timing:** distance comes from the speed, pinned to the sector lines (s 1058 and 2470) at the
     real sector times.
   - **Line:** the sideways line comes from OpenF1's positions, inside the edges less half the car,
     and follows the racing line in the tunnel.
   - **`check`:** a 2 m car with its eye at 0.9 m meets no block, no ceiling under 2.5 m and no
     off-road cell over the whole lap.
   - **`play`:** moves a spectator player every tick, with speed, gear, throttle, brake and the lap
     time on the action bar. A 15 s test held real time (300 ticks in 15.01 s, one late). It needs a
     player online to be seen.
23. **The landmarks** (`landmarks/*.py`, one generator each, from `landmark_scan.py`'s scan, outline,
   track columns and photos). Built by builder agents in their creators' techniques and placed with
   `bridge put`: the Fairmont over the tunnel with the hairpin frontage (Keralis), the Swimming Pool
   (Keralis), the Hotel de Paris (Keralis), the Chapelle Sainte-Dévote (Rizzial), the Prince's Palace
   (zOnex), the Oceanographic Museum (BdoubleO100), the Yacht Club (Grian with Keralis's modern skill),
   beside the Casino (Grian). Each had a second pass on its builder's own list of fixes. No landmark
   uses a track block.
24. **The town brought up to fwhip's review** (`docs/reviews/monaco05_fwhip.md`, 6/10). `rework.py`
   writes only what a changed pass changes, and only where the world still holds the old design (so
   landmarks, kit and trees laid since are left): `ground.py` (grass only where the photos are green,
   paving in mixed patches, patched rock faces, a broken-up sea floor) and `buildings.py` (one roof a
   building, lift housings, AC units and planters on flat roofs, a plinth, the wall changing every
   24 to 36 blocks at a pier, balconies, windows on inner steps, slivers left out, a Tower style over
   30 m, warmer palettes). `streetlife.py` adds lamps, planters, awnings, café terraces and flags.
25. **Race day, more** (`raceday.py`, `ads.py`). Cars in the garages (two a garage where it is deep
   enough), a timing tower by the start with the qualifying order from OpenF1, the stand by the pool
   lowered under the diving tower and open at the back (`--only` rebuilds one part, `--previous`
   clears what the old design had), and generic boards on every barrier outside the tunnel (dressing
   checked like the tunnel's: `ads_cells.json`).
26. **Views opened** (`viewline.py`). Trees between an eye and a landmark's facing sides are taken out,
   with any leaves cut off from their logs: Turn 1 to the Chapelle Sainte-Dévote, the harbour to the
   Palace ramparts.

The world was backed up first (`app/backups/world-v11-20261216-215033.tar.gz`; before steps 11 to
14, `app/backups/world-v11-20261217-132608.tar.gz`; before the last race-day write,
`app/backups/world-v11-20261217-142858.tar.gz`, and one before each pass in between). The passes went in
with the server stopped. Each pass is one entry in the build list, with its credit, skills and
sources logged.

## Checks (`checks.py`, 10 of 13 pass on 2026-12-21)

`PYTHONPATH=app python3 app/generators/circuit/checks.py monaco05` (about 4 minutes; `--no-floating`
skips the floating scan, and that check then reads as not run). The last seven lines are the
complaints critics kept repeating, read from the saved world by `circuit/review_figures.py` (figures in
`app/out/circuit/monaco05/review_figures.json`), with their settings in `checks.json` here.

| Check | Result |
|---|---|
| Lap length within 0.5% of 3,337 m | 3,322 m, −0.43% |
| Road within 1 block of the scan (open stations) | 99.8% |
| Strip in the world as planned (sampled) | 451,043 of 451,043 |
| Reserved track blocks off the track (sampled beside it) | 0 |
| At least 5 blocks of air over the road (sampled) | 0 short |
| Corners within 10 m of MultiViewer's | 19 of 19 |
| Nothing floats in the frame | 0 groups |
| No full-block step in the pit lane's surface (lane columns found by their chiseled tuff) | 0 steps over 12,438 columns |
| Nothing 1–6 m over the fast lane | **fail:** 7 blocks of the start gantry (black concrete) at s 0 |
| Footbridges: 5 blocks of air and stairs at both ends | **fail:** the bridge at s 2298 has no stairs on its left |
| Every marshal post outside the tunnel standing | 25 of 25 |
| Hotel de Paris, Casino and Fairmont roofs without contour rings (ripple ≤ 0.05) | 0.014, 0.017, 0.018 |
| No rock stubs in open water | **fail:** 154 stubs (874 columns), mostly off Larvotto south of the box `fixes/rock_stubs.py` cleared |

The three failures are fixed in their generators (the race-day kit, the sea pass), not in the world
(`docs/review-loop-plan.md` step 4).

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
- **The pit lane** follows OpenStreetMap's pit ways between s 2952–3295 and 155–246, and a band
  parallel to the track elsewhere. Garage depth is cut short where the track runs close behind
  (Piscine–Rascasse), to at least 4 m.
- **Braking markers** come from speed integrated over time and scaled to the lap, good to
  about ±15 m.
- **Not drawn:** sector boards, the timing tower, TV cranes and advertising boards outside the tunnel.
  There is no DRS in 2026.
- **Race-day kit** is from knowledge and the critics' kit list, placed by the track's stations: the
  stands' seat counts, the garages' team order and the footbridges' exact spots are not measured.
  9 of 20 marshal posts were left out for want of room behind the barrier.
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
- **Trees** are the scan's canopy: species are not known (leaf kinds are spread by trunk), palms are
  told only by shape, and canopy within 2 m of a building or over the track is left out. Some
  street-side tree crowns are therefore clipped, and some building parts the map misses may still
  stand as foliage.
- **Boats** are those moored on the day of the scan, shaped from its heights; yachts moored side by
  side may still be one hull where the scan shows no gap. The sea under them is invented, as above.
- **The harbour fix** relies on OpenStreetMap's marina outlines; a false island outside a marina
  would remain.

**Buildings**
- **Interiors:** they are shells with no floors or rooms inside.
- **One window rhythm per district.** Monte-Carlo's Belle Époque buildings and its glass towers
  share one rhythm (Keralis suggests a tower style for roofs over 30 m).
- **Balconies** are in the style config but not yet placed by the script.
- **Scan-only buildings** (444) may include large walls, sheds or other structures that are not
  buildings. Their outlines are the scan's, so their walls are rougher than mapped buildings'.
- **The 3 x 3 roof median** removes antennas and masts along with real small features.
- **Eight landmarks are plain shells** until their builders make them: Hôtel de Paris, Fairmont,
  Sainte-Dévote chapel, Prince's Palace, Oceanographic Museum, Yacht Club, Stade Nautique
  Rainier III (its diving tower). The Casino is built in detail; grian's second pass squared its plan,
  gave every block of it one cornice with a balustrade, and dressed the facades in regular bays.

**Process**
- **No undo.** Each pass is one build-list entry without an undo snapshot (tens of millions of
  cells). The backup above is the undo.
- **The checks sample** (every 3rd strip cell; clearance and stray blocks on samples), so a
  rare fault can slip through.
- **The old F1 line overlay fails.** `app/generators/f1_reference.py monaco` stops with an error:
  it needs lap files from the earlier real-size build that are no longer there.
- **Plan steps still to do:** seven landmarks in detail, gardens (flower beds), cars, the pole-lap
  playback, the telemetry checks, and the four reviews (adamsapple-review, alpine1, fwhip, world-check).
