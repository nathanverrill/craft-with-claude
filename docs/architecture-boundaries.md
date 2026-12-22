# Separating circuit data, race data, reconstruction and platforms

> Craft with Claude · © 2026 Nathan Verrill · github.com/nathanverrill/craft-with-claude · MIT License · Not affiliated with, endorsed by or supported by Anthropic, Microsoft or Mojang.

This is a recommendation, written before any implementation. The rollback point is the git tag
`pre-data-refactor` (commit 596c174, on `monaco-half-metre`).

**The test:** could we delete everything to do with Minecraft and still have a complete description
of Monaco and a race we can replay? **Today, no.** Below is where the two are mixed, and the smallest
set of changes that separates them.

## Where they are mixed today

1. **Positions are stored in Minecraft blocks.**
   - `generators/circuits/monaco05/track.json` stores the centre line as world block (x, z).
   - `frame.json` combines two different things:
     - where the place is: the latitude/longitude box and the LiDAR grid;
     - where Minecraft puts it: `x0`, `z0`, `sea_y`, the scale and the y rule.
   - The F1 registration (`f1fit.py`) maps F1's coordinates straight into blocks.
   - Changing Minecraft's scale therefore means redoing the geography.
   - The heights (`y_m`), the racing line offset and the track designer's widths and kerbs are
     already in metres.
2. **The height rasters are on the block grid.**
   - `out/circuit/<slug>/ground.f32` and `surface.f32` are written at one value per block.
   - At 0.5 m this happens to match the LiDAR's own grid, but the file doesn't say so. Its
     coordinates are blocks.
3. **Race reconstruction and Minecraft playback share one script.**
   - `playback.py` does both the reconstruction and the Minecraft side:
     - reconstruction: speed integrated into distance, pinned to the sector times, and the
       sideways offset;
     - Minecraft: the collision check against blocks, and the datapack.
   - Its output, `playback.json`, is in blocks at 20 rows a second.
   - It handles one car and one lap.
4. **The race data is the old fetch cache.**
   - `openf1.py` caches into `app/out/openf1/` under the query's name.
   - The private data repo has the 2026 pole lap and session lists only.
   - For the 2025 race (session 9979), one lap per car is cached for 20 cars. **The full race is
     not cached.**
5. **There are two F1 registration systems.** Both turn F1 positions into world blocks:
   - the older one-metre world: `openf1_align.py`, `bridge/f1frame.py`, `sim_pack.py`,
     `bridge/simtrack.py`, `f1_reference.py`, `track_model.py`, `flythrough.py`;
   - the half-metre circuit scripts: `circuit/f1fit.py`.

   `track_model.py` also takes "the world as built" as one of its sources, so the description of the
   place depends on the build.
6. **LEGO reads Minecraft.**
   - `bridge/lego_convert.py` and `flythrough_lego.py` turn Minecraft blocks into LEGO parts.
   - `flythrough_lego.py` traces sight lines through the Minecraft blocks.
   - So LEGO is a copy of Minecraft, not a second reading of the place.
7. **Construction reads and writes the world.** This is already covered in `circuit-build-process.md`
   (the patching scripts).

## What stays clean already

- **Fetching and provenance:**
  - `bridge/geo.py` (OpenStreetMap, LiDAR and photos, with an offline cache);
  - `openf1.py`, `fetch_sources.py`;
  - the private data repo, its catalogue and `data_repo.py`.
- **Geometry that is pure arithmetic:**
  - `matching.py` (map-matching onto OpenStreetMap roads);
  - the fitting in `f1fit.py`;
  - `racing.py`, `rasterize.py`;
  - the reconstruction maths in `playback.py` (`pin`, `interp_t`, the offset smoothing).
- **Design decisions in metres:** `track_config.json` (widths, kerbs, shifts by distance along the
  lap) and `styles.json`.
- **The agents, the attribution chain** (`--by`, `--skills`, `--sources`, credit tags) **and Claude
  Code as the harness.** None of these need to change.

## The smallest set of changes

Four layers. Code may only depend on layers above it in this list:

```
circuit data      place in metres: lat/lon origin, local east/north/up, rasters with georeference
race data         what happened: OpenF1 as fetched, normalised per session, coverage stated
reconstruction    trajectories in metres and seconds, every sample marked measured/interpolated/inferred
platforms         minecraft/ (blocks, NBT, datapack), lego/ (parts, viewer); the only code that knows scale
```

### 1. A local metric frame for each circuit

- Add `app/f1/circuit/` with `place.json` (call it the place frame):
  - an origin in latitude/longitude;
  - local east/north in metres (a flat projection is accurate to centimetres over a 2 km circuit);
  - the vertical datum.
- Turn the existing `track.json` centre line from blocks into metres. It's one conversion through
  today's `Frame`, and the result can be checked against the original.
- Rasters keep the LiDAR's own 0.5 m grid, with a small header (origin, cell size, datum) so they
  describe themselves.

### 2. Split `frame.json`

- What describes the place moves to `place.json`.
- What describes Minecraft stays: scale, `x0`/`z0`, `sea_y` and the y rule. Call it
  `minecraft/placement.json`.
- `common.Frame` becomes the two combined. The construction generators keep calling it as they do
  now, so none of them is rewritten.

### 3. The race package

`app/f1/race/` turns the OpenF1 files for one session into a self-describing package:
- drivers;
- laps and sectors;
- pit stops;
- race control;
- positions and car data per car;
- a coverage report: gaps, missing cars, and an explicit "complete: false" where it isn't complete.

It stays in OpenF1's own coordinates and time, with no circuit and no Minecraft. Raw files are kept
exactly as fetched, and the package is derived from them.

### 4. Reconstruction

`app/f1/reconstruct/` takes `playback.build`'s maths out and widens it to every car for the whole
session:
- **A registration for each session:** F1 coordinates → place metres. `f1fit`'s fit, run against
  the session's own positions.
- **The circuit is never moved to fit the data.**
- **The output is trajectories:** per car, time in seconds, east/north/up in metres, heading, and a
  flag for each sample saying where it came from (measured, interpolated, or inferred). Inferred
  covers, for example, the tunnel, where the positions have no satellite fix.
- **Checks:** distance from the road, sector-time error, and gaps.

### 5. The Minecraft adapter

- `generators/circuit/` *is* the Minecraft adapter. It stays where it is, with no wholesale move.
- **Playback reads trajectories.** `playback.py check/play` would read the trajectories plus the
  placement, so changing the scale only changes the adapter's output.
- **The full race is a new step for the datapack.** Today it is one car on one lap. Twenty cars for
  two hours at one function per tick is a lot of functions. Sending each car a waypoint every few
  ticks and letting `teleport_duration` glide between them is the likely answer, but it has to be
  measured first.

### 6. The LEGO adapter

- **It reads the place, not Minecraft.** The first proof is the track and ground only:
  - the centre line, widths and heights;
  - the LiDAR ground;
  - the same trajectories, in the existing LEGO viewer (`flythrough_lego_view.py`).
- **Buildings in LEGO come later.**

### 7. One import rule

- `app/f1/` may not import `bridge`, `generators`, or anything to do with Minecraft or LEGO.
- One small test checks this. It's the one test worth adding up front, because it is what keeps
  the layers apart.

## Retain, simplify, move, remove

| Code | What happens |
| --- | --- |
| `bridge/geo.py`, `openf1.py`, `fetch_sources.py`, `data_repo.py` | **retain**. These are the acquire stage |
| `circuit/matching.py`, `racing.py`, the fit in `f1fit.py` | **move** to `app/f1/` and work in metres instead of blocks |
| `circuit/centre.py` | **simplify**: writes the centre line in metres to the place |
| `playback.py` | **split**: `build` → `app/f1/reconstruct/`; `check`/`play` stay as the Minecraft adapter |
| `circuit/common.py` `Frame`, `Raster` | **split**: place (metres) plus placement (Minecraft) |
| construction generators (`ground`, `strip` write, `buildings`, `town`, `raceday`, `trees`, ...) | **retain** as the Minecraft adapter; they change only through the compiler process |
| `openf1_align.py`, `bridge/f1frame.py`, `sim_pack.py`, `bridge/simtrack.py`, `f1_reference.py`, `track_model.py` | **remove** once the reconstruction layer replaces them; they are the old one-metre world's duplicate registration |
| `flythrough.py`, `flythrough_lego*.py` (your untracked files) | **reference**: the LEGO viewer is reused, and sight-line tracing through blocks is not |
| patching scripts (`rework`, `regreen`, `restrip`, `seaclean`, `viewline`, ...) | **remove**, as already planned in `circuit-build-process.md` |

Nothing new is needed: no database, no server, no framework, and no library outside the standard
library. Files are JSON for small things and compressed CSV for the trajectories.

## Order of work (Monaco)

1. **Make a branch.** Create `data-first` from the tag. `monaco-half-metre` and world-v11 stay as
   they are.
2. **The place in metres.** Create `place.json`, convert the centre line, and put headers on the
   rasters. Check by converting back into blocks and comparing with today's `track.json`: the
   difference should be zero to rounding.
3. **The race package** for 2025 session 9979, from the full race. **This needs a fetch:**
   - positions and car data for 20 cars over about two hours;
   - OpenF1 allows 30 queries a minute, so a few hundred queries in time windows take roughly 10
     to 20 minutes;
   - the result is tens of MB raw.
4. **Reconstruction:**
   - Registration for the session, then trajectories for all cars.
   - Measure the accuracy, the package size, and the bandwidth (bytes per second for a live
     stream).
   - The import-rule test goes in here.
5. **Minecraft:** play the whole race offline from the trajectories. Measure tick time. This is also
   where the about-once-a-second jump has to be solved, since it is unresolved for the single lap.
6. **LEGO:** the track and ground from the place, with the same trajectories, in the browser viewer.
7. **Scale check:** rebuild only the Minecraft adapter's playback at a second scale, to show the
   place and the race don't change.

## Decisions for you

- **Fetch:** may I fetch the full 2025 Monaco race from OpenF1 (step 3)? Only one lap per car is
  cached today.
- **Home for the new layers:** `app/f1/` is the proposal. It's short, and it covers circuits and
  races together.
