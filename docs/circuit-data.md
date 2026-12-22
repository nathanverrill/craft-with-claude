# Circuit data: what is used, where it comes from, how to get it

> Craft with Claude · © 2026 Nathan Verrill · github.com/nathanverrill/craft-with-claude · MIT License · Not affiliated with, endorsed by or supported by Anthropic, Microsoft or Mojang.

This is stage 1, **Acquire**, of `circuit-build-process.md`. It covers every input a real circuit is
built from, using Monaco at 1 block = 0.5 m (`monaco05`, world-v11) as the worked example. The
build turns this data into a world, and nothing else goes in.

## The rules

- **Best source first.** National LiDAR and official footprints before global defaults.
- **Temporary street layouts.** Off-season aerial photos can't settle them; use race-week evidence (dated race-week imagery, an official map, F1 positions).

- **Fetch only with the person's go.** Every fetch command needs `--online` (or a script that is run
  on purpose). Without it, the bridge reads only its cache and contacts nothing.
- **Fetch once, keep it, credit it.** Raw data goes into the **private** data repo, never into this
  public repo or a world release. Each file has a catalogue row with its licence, credit, checksum
  and the command that gets it again.
- **Open data and plain reference only.** That rules out Google Maps or its 3D view, ripped game or
  sim models, other servers' builds, and anything that needs someone's permission.
- **Some data is non-commercial.** OpenF1 is CC BY-NC-SA 4.0, and MultiViewer is unofficial with no
  licence. That is why the data repo stays private.
- **Credit sits beside every use.** Each write names its sources (`--sources`, or `sources=[...]` in
  a generator), so every block's credit tag says what data it came from.

## Where the data lives

| Place | What it holds | In git? |
| --- | --- | --- |
| `nathanverrill/craft-with-claude-data` (private), checked out at `app/data/` | the raw inputs as fetched, plus `LOOKUP.md` and `catalogue.sqlite`/`.csv` (one row per file) | its own private repo; gitignored here |
| `app/out/geo/`, `app/out/openf1/`, `app/out/sources/` | the working copies the scripts read, and the fetch cache | no (gitignored) |
| `app/out/circuit/<slug>/` | data derived from them: the height rasters, the strip mask, `playback.json` | no: rebuilt by script |
| `app/generators/circuits/<slug>/` | the circuit's own decisions: `frame.json`, `track.json`, `track_config.json`, `styles.json`, `raceday.json`, landmarks | yes |

`app/data/LOOKUP.md` is the full index across every circuit. This page explains the sources and gives
the path for one circuit. To find any single file:

```
PYTHONPATH=app python3 app/generators/data_repo.py lookup <circuit|source|file>
```

## The sources

| Source | What it gives | Licence, credit | Kept in the data repo |
| --- | --- | --- | --- |
| **IGN LiDAR HD**, ground (MNT) and surface (MNS), 50 cm grid | the height of every block of ground, road, roof and tree; surface minus ground is each building's real shape | Etalab Open Licence 2.0, "IGN LiDAR HD" | `circuits/monaco05/ign_ground.json`, `ign_surface.json` |
| **IGN aerial photos**, zoom 19 (about 0.22 m a pixel) | kerbs, paint, barriers, run-off, tunnel mouths, roof colours; looked at and measured, never pasted | Etalab Open Licence 2.0, "© IGN-F / Géoportail" | `tiles/ign/`, with the tile index in `circuits/monaco05/pictures/` |
| **OpenStreetMap** via Overpass | building footprints and names, the lap's roads, tunnels, piers, marinas, parks, trees | ODbL 1.0, "© OpenStreetMap contributors" | `circuits/monaco/osm.json` |
| **MultiViewer** circuit data (F1 live timing, unofficial) | F1's own lap trace: route, direction and start line, plus the numbered corners | no stated licence; private use; "api.multiviewer.app" | `circuits/monaco/multiviewer.json` |
| **OpenF1** historical timing | car positions and car data (speed, throttle, brake, gear) about 4 times a second, laps and sector times; the 2026 qualifying pole lap (session 11295, car 12, Antonelli, 72.051 s) | CC BY-NC-SA 4.0, "openf1.org"; F1 owns the underlying data | `openf1/` (each file is named after its query) |
| **FIA event notes** | the circuit map and the pit lane drawing | © FOWC / FIA; reference only, never published | `circuits/monaco/fia/` |
| **Official facts** (FIA, F1) | lap 3.337 km, 19 corners, the direction | cited | in code: `centre.py` `--official-m` |
| **bacinger/f1-circuits** | an independent outline, used only as a check | MIT, Tomislav Bacinger | `shared/bacinger/` |
| Terrarium elevation (Tilezen, AWS Open Data) | coarse ground height where no national LiDAR exists (other circuits) | per contributing source (SRTM, national DEMs) | `circuits/<slug>/terrain.json` |
| TUMFTM racetrack-database | track widths and racing lines (Monaco isn't covered) | LGPL-3.0, TUM | `shared/tumftm/` |

**Not kept, by their terms:**
- Esri World Imagery tiles: their terms allow looking and tracing, not copies. Keep the measurements instead.
- Drawn OpenStreetMap tiles: the tile policy forbids bulk copies.
- The raw HTTP cache in `app/out/geo/<hash>`: it duplicates the parsed files.

Each of these still has a catalogue row with the command that gets it again.

Rule of thumb for which source decides what:
- F1 (MultiViewer) decides the route and the start.
- OpenStreetMap gives the road's position on the ground.
- LiDAR gives every height.
- Photos settle the details the map leaves out.
- OpenF1 gives the timing, and checks positions without ever shaping the track: its positions run
  up to 18 m off the road in the tunnel.

## Getting it on a new computer (no fetching)

All of Monaco's data is already in the private repo, so a working copy needs only a clone:

```
git clone --filter=blob:none --sparse https://github.com/nathanverrill/craft-with-claude-data app/data
git -C app/data sparse-checkout set circuits/monaco circuits/monaco05 openf1 tiles/ign
```

The sparse checkout keeps it small: about 110 MB for Monaco, most of it the two LiDAR files. Add
other circuits' folders to `sparse-checkout set` as needed.

Then put the working copies where the scripts look:

```
mkdir -p app/out/geo app/out/openf1
cp app/data/circuits/monaco/osm.json            app/out/geo/monaco.osm.json
cp app/data/circuits/monaco05/ign_ground.json   app/out/geo/monaco.ign_ground.json
cp app/data/circuits/monaco05/ign_surface.json  app/out/geo/monaco.ign_surface.json
cp app/data/openf1/*.json                        app/out/openf1/
```

A released world doesn't need any of this to play: `docs/runbook.md`, "A released world on another
computer", covers that. The data is only needed to build or rebuild.

## Fetching it fresh (only with the person's go)

Monaco's box is south 43.729667, west 7.417478, north 43.743807, east 7.434094 (from `frame.json`).

```
# OpenStreetMap: footprints, roads, tunnels, marinas
python3 -m bridge geo osm --bbox 43.729667 7.417478 43.743807 7.434094 --name monaco --online

# IGN LiDAR HD, ground and surface at 0.5 m (France and Monaco only)
python3 -m bridge geo ign --bbox 43.729667 7.417478 43.743807 7.434094 --scale 0.5 --name monaco --online

# IGN aerial photos at zoom 19 (--path limits it to tiles along the lap)
python3 -m bridge geo pictures --source ign --zoom 19 --bbox 43.729667 7.417478 43.743807 7.434094 --name monaco05 --online

# F1's lap trace and corners (all circuits at once)
PYTHONPATH=app python3 app/generators/fetch_sources.py multiviewer

# OpenF1: a session, then the laps and car data for it (spaced 2.1 s apart, the free tier's limit)
python3 app/generators/openf1.py fetch-race 2026 "Monte Carlo"
python3 app/generators/openf1.py frame-laps <session_key>
python3 app/generators/openf1.py car-laps <session_key>
```

`python3 -m bridge geo sources` lists every picture source and its terms. Outside France and Monaco,
use the country's national LiDAR where it is open (`best-data-sources`): USGS 3DEP in the US, PDOK
in the Netherlands, GSI in Japan. Fall back to `geo terrain` only where nothing better exists.

After fetching, add the files to the private repo:

```
PYTHONPATH=app python3 app/generators/data_repo.py sync
git -C app/data add -A && git -C app/data commit -m "Sync reference data" && git -C app/data push
```

Every file must stay under GitHub's 100 MB limit, so clip LiDAR to the circuit's world box first.

## From data to build inputs

These are derived by script and never edited by hand. Each runs from the repo root with `PYTHONPATH=app`:

| Step | Command | Makes |
| --- | --- | --- |
| Frame and height rasters | `frame.py monaco05 --bbox 43.729667 7.417478 43.743807 7.434094 --scale 0.5 --centre 3000 0 --sea-y -16 --scan monaco` | `frame.json`; `out/circuit/monaco05/ground.f32` and `surface.f32` (one float a block) |
| F1 registration | `f1fit.py monaco05 --multiviewer <file> --osm app/out/geo/monaco.osm.json` | the `f1` transform in `frame.json` |
| Centre line | `centre.py monaco05 --multiviewer <file> --osm app/out/geo/monaco.osm.json --official-m 3337` | `track.json` centre, checked to within 0.5 % of 3.337 km |
| Road heights, racing line | `strip.py monaco05 heights`, then `racing` | `track.json` `y_m` and `racing` |
| Lap replay | `playback.py monaco05 build --car app/data/openf1/pole_car_data_*.json --loc app/data/openf1/pole_location_*.json --laps app/data/openf1/laps_session_key-11295.json --driver 12` | `out/circuit/monaco05/playback.json` (1442 rows, 72.051 s) |

All the scripts are in `app/generators/circuit/`.

The frame fixes the alignment: block (x, z) is LiDAR column x − 1664, row z + 1574, and
y = −16 + metres above sea ÷ 0.5. Every later stage reads the data through this frame. None of them
reads it any other way.

## Credits line

For a page, a release note or a credits board:

> Map data © OpenStreetMap contributors (ODbL). Elevation and aerial photos: IGN LiDAR HD and
> IGN-F / Géoportail (Etalab Open Licence 2.0). Timing: openf1.org (CC BY-NC-SA 4.0). Circuit data:
> api.multiviewer.app. Outline check: bacinger/f1-circuits (MIT).
