# How to build an F1 circuit

> Craft with Claude · © 2026 Nathan Verrill · [github.com/nathanverrill/craft-with-claude](https://github.com/nathanverrill/craft-with-claude) · MIT License · Not affiliated with, endorsed by or supported by Anthropic, Microsoft or Mojang.

How to build a real Formula 1 circuit in a Minecraft world, from nothing: an empty world, a new
world, or a place in an existing one. It works the same for every circuit, and the same way each
time.

Status: the method, decided. Some stages already have code (marked **exists**); the others are to be
written as shared scripts in `app/generators/circuit/`, so no circuit needs its own track code.

## The idea in one paragraph

Each circuit has one **track model**, a file made from data before any block is placed:
- the centre line;
- the edges, kerbs, run-off and barriers;
- the pit lane, heights and racing line.

A script builds the track strip from barrier to barrier out of the model, in blocks kept for tracks
only. Everything else reads the same model: the ground and buildings around the track, the racing
line, replays and checks. The world is checked against the model, never the other way round. Nothing
ever reads the world to learn where the track is.

## Rules

1. **Data first, blocks second.**
   - The model lives in the repo: `app/generators/circuits/<slug>/track.json`.
   - A builder that wants to reach into the track strip adds to the model: a bridge over the track, or a grandstand roof.
2. **Scripts build, agents design.**
   - One shared script lays the track strip for every circuit.
   - Agents design only what needs taste: the pit building, grandstands, landmarks and planting, all outside the strip.
3. **One frame per circuit.**
   - Latitude and longitude, F1's units and blocks meet in `frame.json`. Every source goes through it.
   - **1 block = 1 m.** The frame's `scale` is still a setting, see [Scale](#scale).
4. **Use every source, credit every source.**
   - Each one is checked against the others before it is trusted.
   - Where two disagree by more than the threshold, the model records which it used and why.
   - Every source is named, with its licence, in `track.json: sources` and in the circuit's credits.
5. **Every stage ends in a check with a number.** People and agents see only the failures.
6. **Track blocks are for tracks only** (`app/generators/track_blocks.json`, the rule in
   `WORLD_CONFIG.md`). No other surface build uses them, so a track can be found, checked and
   replayed from its blocks alone.

## Track blocks

| Part | Block | Why |
|---|---|---|
| Asphalt | `smooth_basalt` | dark, flat, even grey |
| Racing line | `polished_basalt` | one shade off the asphalt: visible from above or close up, quiet on a fly-through; `"off"` lays asphalt |
| White paint (edge lines, start line, grid, pit lane line, white kerb stripes) | `white_concrete` | the flattest white; never forms naturally (`snow_block` does, on mountains) |
| Red kerb | `nether_wart_block` | red with grain, not used for building |
| Centre marker, buried one block under the centre every 10 m | `lodestone` | out of sight; marks the lap and its direction |
| Pit lane marker, buried | `chiseled_tuff` | out of sight |

Builders keep every other white: quartz, smooth quartz, calcite, white terracotta and white wool.
The ground generators use other dark greys for car parks and roads: `gray_concrete`,
`black_concrete`, `deepslate_tiles`, `polished_blackstone`.

## Sources

Fetch them only with the person's go (`CLAUDE.md`), cache them under `app/out/sources/`
(gitignored), and credit them as below.

| Source | Gives | Licence, credit | Used for |
|---|---|---|---|
| OpenStreetMap (`bridge geo osm`) | raceway and pit-lane lines, roads, buildings, barriers, grandstands, bridges, tunnels, trees | ODbL, "© OpenStreetMap contributors" | **where the track is** (it is georeferenced), the pit lane, every footprint round the track |
| TUMFTM racetrack-database | centre line with left and right width about every 5 m, minimum-curvature racing line (about 20 circuits) | LGPL-3.0, TUM Institute of Automotive Technology | **track width**; a racing line to check against |
| bacinger/f1-circuits | GeoJSON outline of every current circuit | MIT, Tomislav Bacinger | a second check on position; the outline where nothing else has one |
| MultiViewer (F1 live timing) | F1's lap trace; numbered corners with distance and position; marshal sectors; start line | F1 live-timing data via api.multiviewer.app | corner numbers, lap direction, start and timing lines |
| OpenF1 | car positions (about 4 a second) and car data (speed, throttle, brake, gear, DRS) for every lap since 2023 | CC BY-NC-SA 4.0, openf1.org | **replays** (timing); a check at corner apexes |
| FastF1 / Ergast archive | older laps, results, circuit corner data | MIT / CC BY | replays before 2023; checks |
| Elevation data (`bridge geo terrain`) | ground height | per dataset (SRTM, Copernicus DEM, national lidar where open) | track height and the ground |
| Aerial photos (`aerial-reference` skill) | kerbs, run-off type, gravel traps, paint, barrier lines | per provider; reference only, not copied | kerbs and run-off where OpenStreetMap is silent |
| Official circuit facts (FIA, F1, circuit websites) | official length, number of corners, direction, pit-lane speed and length | reference, cited | checks |

Nothing here is sold, so data marked non-commercial may be used for building and research. Its
credit is kept beside every use.

### Sources seen in Minecraft F1 videos

The circuit builders studied for the formula-1 plugin (`docs/builders/adamsapple.md`,
`docs/f1/iceboat-racing.md`, `docs/f1/f1-car.md`) use these. Each is keyed to video id and minute.
None goes in the table above without a licence that allows it and the person's go.

| Source | Seen in | Status here |
|---|---|---|
| Google Maps 3D view captured with RenderDoc into Blender | AdamsApples dOZrExpF_HE 0:07-0:47, WCrQ8-V6qkI 0:33 | **Not used.** Google's terms forbid extracting its map content. OpenStreetMap, open elevation and open aerial photos above cover the same ground. |
| Google Maps measure tool, to check a model's scale | dOZrExpF_HE 17:04, 20:35; UVkY9dn9LMc 16:08 | Done here from OpenStreetMap lengths and the official circuit length (checks). |
| Sim-racing track mods (Assetto Corsa, rFactor) from Race Department, which needs a login | UVkY9dn9LMc 2:32, WCrQ8-V6qkI 0:48 | **Approved (2026-12-16)** where the track author's terms allow reuse. Each download names the track, file and size first; the person signs in to Race Department themselves. Brought in through `bridge import`, with the author credited. The program trial workaround in UVkY9dn9LMc 5:21-6:34 is not used. |
| Game maps (a Mario Kart course) | WCrQ8-V6qkI 8:49 | **Not used:** someone else's game assets, and this project does not recreate existing games. |
| Build the Earth: real terrain at 1:1 | pn-gRr92ARQ 0:39, moPjqLGlNQ8 1:20 | Its terrain comes from open elevation data. `bridge geo terrain` gets the same from the source. |
| Build the Earth team builds, shared with permission (Silverstone from the UK team) | 3ht1rvXKQjM 0:24 | **Approved (2026-12-16)** once the builders have given permission. Their names go in the credits and `track.json: sources`. |
| Another league's circuit build, shared with permission (Monaco from the German boat racing championship) | 9kanV2SAGyo 0:32 | **Approved (2026-12-16)** on the same terms: the league's permission, then credit. |
| 32Nova's lap videos of nearly every circuit | channel (music only, no captions) | **Approved (2026-12-16)** as visual reference only (looked at, never copied), named in `track.json: sources`. |
| Frosthex's list of over 500 ice-boat tracks | Bluleader64 J04PGj_I6W4 0:34 | Reference for how raceable tracks are laid out. Nothing downloaded. |

What to watch for:
- OpenF1's positions are F1's reference path, not the road. They run up to 18 m off it (Monaco's tunnel). They give timing, and a check where fitted, never the track's shape.
- A source with no georeference (TUMFTM, MultiViewer) is fitted to OpenStreetMap through the frame before use.

## The stages

Each stage is a shared script run as `python3 app/generators/circuit/<stage>.py <slug>`. It writes its
part of `track.json` or a command file and prints one line; its detail goes to
`app/out/circuit/<slug>/`. A stage runs again only when its inputs change.

### 0. Place the circuit (once)

`frame.py <slug> --at X Z`: makes `frame.json`.
- The origin and rotation (north stays −z).
- `scale` (1.0).
- The height rule (the lowest ground in the area at y = 63, or sea level there).
- The world box with 300 m of margin round the track.

The circuit's box must be empty, or the person must agree to it being cleared. Take a world backup
first (`bridge world save`). **Exists in part**: each circuit's `frame.json`, and `bridge/f1frame.py`
for F1's units.

### 1. Fetch

`fetch.py <slug>`: all the sources above for the world box. **Exists in part**:
`generators/fetch_sources.py` (TUMFTM, bacinger, MultiViewer), `bridge geo osm`, `bridge geo terrain`.

### 2. Centre line → `track.json: centre`

1. Join OpenStreetMap's raceway ways into one closed loop in race direction. The direction and start
   line come from MultiViewer.
2. Street circuits are Monaco, Baku, Singapore, Las Vegas, Jeddah, Miami, Melbourne, Montreal and
   Madrid. There the raceway tag is often missing or broken. Instead, map-match F1's lap trace onto
   OpenStreetMap's drivable roads with a Viterbi walk: a road may not jump to another unless they meet.
   **Exists**: `track_model.py match`, which matched 100% on Bahrain, Baku, Melbourne and Austin.
3. Fit TUMFTM's centre line onto it (rotate, shift, scale near 1) to carry its widths across.
4. Smooth lightly; resample every 1 m; store x, z and distance along the lap.

**Check:**
- Length within 1% of the official length.
- Median distance to bacinger and to the fitted TUMFTM under 1.5 m; 95th percentile under 4 m.
- No self-crossing, except where the real track crosses itself on a bridge (Suzuka).

### 3. Cross-section → `track.json: left, right, kerbs, runoff, barriers, pit, lines`

- **Width:** TUMFTM's left and right where it has the circuit, else OpenStreetMap's `width`, else 12 m
  (the FIA minimum). Recorded with its source at every station.
- **Kerbs:**
  - The inside of every corner (MultiViewer's numbered corners, apex where curvature peaks), the outside at exits.
  - Length and side from aerial photos where available, else a pattern by corner speed.
  - Kerbs stripe red and white, 1 m by 1 m.
- **Run-off and barriers:**
  - Distance from each edge, from OpenStreetMap barriers (`barrier=wall|guard_rail|fence`, `raceway` area outlines) where tagged, else from aerial photos.
  - Else a default per kind of circuit: on street circuits, a wall at the edge; on permanent circuits, 10–20 m of asphalt or gravel, then a tyre wall and catch fencing.
- **Pit lane:**
  - OpenStreetMap's pit raceway (`service=pit_lane`, or a name with "pit" or "stands").
  - Its entry and exit join the track's edge. It is 12 m wide, with the garages' face along the pit building's footprint.
- **Lines:** the start line, the grid (slots 8 m apart, alternating sides), the timing lines and the pit lane's speed lines, from MultiViewer and F1's rules.

**Check:**
- Width between 10 and 25 m.
- Edges never cross.
- The pit lane never overlaps the track except where it joins.
- Every numbered corner has its kerb.

### 4. Heights → `track.json: y`

- Ground under the centre line from elevation data, through the frame's height rule.
- Smoothed along the lap (no step of more than 1 block in 4 m).
- Level across the track; one block of camber at most, where the real track has it.
- Bridges and tunnels from OpenStreetMap (`bridge`, `tunnel`, `layer`), with at least 5 blocks of air over every road (`WORLD_CONFIG.md`).

**Check:**
- Grade under 20% (Eau Rouge is about 18%).
- Total climb within 10% of the elevation data, and of the official figure where there is one.

### 5. Racing line → `track.json: racing`

- Minimum curvature inside the edges, less half a car (1.5 m).
- Solved by projected coordinate descent at spacings of 20, 10, 5, 2 and 1 m. **Exists**: `track_model.py racing_line`.

**Check:** median under 2.5 m from TUMFTM's racing line where it has the circuit, and close to OpenF1's fitted positions at corner apexes.

### 6. Lay the track strip → a command file, or tiles for `bridge offline-put` with the server stopped

The strip runs out to the barriers, plus 3 blocks. A script writes everything in it, in this order:

1. The ground under the strip to the track's height: cut and fill to 4 blocks down, stone under dirt.
2. Asphalt, then white edge lines (one block, the outermost block of the track), kerbs, the racing line, the start line and grid, and the pit lane with its line.
3. The buried markers.
4. Run-off: asphalt, gravel (`gravel`), grass (`grass_block`).
5. Barriers:
   - concrete wall: `smooth_stone`, 1 block thick, 1 high, with iron bars to 4 above;
   - Armco: `iron_bars` on `stone_brick_wall`;
   - tyre walls: `black_wool`;
   - catch fencing: `iron_bars` to 4 above.
6. Bridges over the track, and tunnels, at their clearance.

Nobody else places a block in the strip. **Exists in part**: `track_paint.py` writes the track blocks
inside a model's edges as `fill` runs.

**Check:** `bridge compare` the strip against the command file, every cell as written.

### 7. Around the track

After the strip, always outside it:

- **Ground:** from elevation data, surface only, blended into the strip's edge (`real-terrain` skill).
- **Plain buildings:** extruded from OpenStreetMap footprints and heights, one style per place (`osm-structures` skill).
- **Designed buildings:** by agents: the pit building and paddock, grandstands, landmarks (Monaco's casino and harbour, Suzuka's wheel, Marina Bay's skyline). Each agent gets a cube outside the strip and the strip's edge as a line it may not cross.
- **Planting:** trees and parks from OpenStreetMap.

**Check:** no block from this stage inside the strip, scripted.

### 8. Check the whole circuit → `app/out/circuit/<slug>/check.json`, one line printed

- The strip in the world matches the model cell for cell. The track blocks make this exact: `block_census.py` also finds any track block outside a strip.
- A camera riding the racing line, eye 2 m over the road, is never within 0.4 m of a block, including between frames. **Exists**: `f1_flythrough.verify`.
- 5 blocks of clearance over the track and the pit lane.
- The source checks from stages 2, 3 and 5, as numbers.

### 9. Replays

The camera rides the model's racing line. A real lap gives only the timing:
- the car's speed, summed over time, is distance;
- it is pinned to the line at the start, at every numbered corner (when F1's position trace passes it) and at the finish;
- the distance between pins is shared out in proportion.

The camera can't leave the track, because its path is the checked racing line. Onboard and chase
views, played from the computer at real speed or in the game as a datapack. **Exists**:
`f1_flythrough.py`.

Later: a driver's own line, offset from the racing line by that driver's fitted positions and kept
inside the edges; several cars at once.

## Files for each circuit

```
app/generators/circuits/<slug>/
  frame.json        where it is in the world, how sources become blocks
  track.json        the track model: centre, edges, kerbs, run-off, barriers, pit lane, lines, heights,
                    racing line, and the source of each, with the checks' numbers
  README.md         the brief, who designed which building, the credits
  buildings/        the designed buildings' generators (agents' work)
```

Building a circuit again, in this world or another, is stages 0–8 with the same files. Only `--at`
changes.

## Order for a new set of circuits

1. **One circuit end to end.** Choose a permanent, flat circuit with a clean raceway in OpenStreetMap and in TUMFTM (Bahrain). The person looks at it in the game.
2. **Monaco** next, as the test: street circuit, tunnel, island, harbour pit lane, steep climb. If the stages do Monaco with no rule written for it, they do the rest.
3. **The others**, in parallel where nothing contends, offline with the server stopped where that is faster. Agents only for the designed buildings.

## Scale

**1 block = 1 m.** This is Minecraft's own convention: a player is 1.8 blocks tall, a door 2. Every
height in OpenStreetMap, every building technique the agents practise and every clearance rule
(5 blocks to ride under) assumes it.

**What 1 block = 0.5 m would give.** Everything twice as long and wide, in blocks:

| | 1 m a block | 0.5 m a block |
|---|---|---|
| Track width (12–15 m) | 12–15 blocks | 24–30 blocks |
| Car (2 m × 5.6 m) | 2 × 6 blocks | 4 × 11 blocks: can be built with shape |
| Kerb (about 1 m wide) | 1 block: a stripe | 2 blocks: a real kerb with a rounded edge |
| Corners and chicanes | stepped edges on tight corners | half the stepping; tight corners read smoothly |
| Player | real size, 1.8 m | 0.9 m: the world feels twice as big as the player |
| Bahrain's area | 1.4 × 1.8 km of blocks | 2.8 × 3.6 km: 4 times the chunks, saves and backups |
| Buildings | as built | 8 times the blocks (volume) and the agents' time |
| Heights (Spa about 100 m of climb) | 100 blocks | 200 blocks; fits the build height (−64 to 320), but leaves less room on hilly circuits |
| Fly-through at 300 km/h | 83 blocks a second | 166 blocks a second: double the chunk loading that already drops frames at view distance 12 |
| What you see | view distance 12 = 190 m ahead | 95 m ahead: the circuit feels closer and narrower |
| Bedrock players | as now | heavier; long fly-throughs worse on phones |
| Clearance rule, doors, building techniques | as they are | all doubled, so agents work against their own techniques |

**Recommendation:** keep whole circuits at 1 m a block. Use 0.5 m, or finer, for **showpieces**, kept apart from the circuit:
- one famous corner (Eau Rouge and Raidillon, the Monaco hairpin, Suzuka's 130R);
- a pit garage with a car in it;
- the cars themselves.

There, the detail matters more than the size or the load. The stages don't care either way: `scale` in `frame.json` is a setting, so a showpiece is the same stages run with `scale: 2` in its own place.

The exception planned so far is a whole circuit at 0.5 m: Monaco, in its own world
(`monaco-circuit-plan.md`).
