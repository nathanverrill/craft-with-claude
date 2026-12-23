# Handoff: circuit reservation for Monaco (branch `mvp`, 2026-12-23)

## Where it stands

- **The outline is approved.** Nathan approved Monaco's reserved land on 2026-12-23. It is committed and pushed in `mvp/circuits/monaco/`:
  - `reservation.geojson`: one outline, one piece, 86,787 m2;
  - `reservation_sections.geojson`: five sections, each with its colour: circuit 46,139 m2, pit lane 2,726, pit complex 19,398, run-off and escape roads 9,691, race-weekend ground 8,834;
  - `reservation_design.geojson`: the 15 areas drawn by eye over the aerial photograph, each with who drew it and why.
- **Nothing approved is built in Minecraft.** Nathan said not to build yet. Wait to be asked.
- **`world-v12` is stale.** It holds the half-metre landscape and marker blocks from an earlier, superseded outline. The mask the bridge holds for it (`app/builds/.worlds/world-v12/reservation.*`, not in git) is that old one too. The server was left stopped. `world-v11` (the earlier half-metre Monaco) is untouched.

## When Nathan says build

His instruction: generate in `world-v12` at 0.5 m a block, from the world's bottom to its top, the existing colours, glass round the combined outline only (none inside), straight from the committed polygon. "The approved polygon is the design. Do not reinterpret, buffer or smooth it during Minecraft generation." Then a top-down picture of the saved world.

1. **First, point the adapter at the committed polygon.** `mvp/playback/minecraft_reservation.py` (`polygons()`) still reads `mvp/data/place/<circuit>/reservation.geojson`, which `reservation.py` rewrites on every run. It must read `mvp/circuits/<circuit>/reservation_sections.geojson`. The two are equal today, but only the committed file is the design. Section names differ slightly: the committed file's property is `section`, the working file's is `class`.
2. Preview first and look at it: `... minecraft_reservation.py monaco mvp/data/platform/minecraft_v12.json preview`.
3. With the server stopped (`docker compose --project-directory app stop`): `mask`, then `write --server-stopped`, then the ground again so columns that left the old mask get their terrain back:
   `PYTHONPATH=app python3 app/generators/circuit/ground.py monaco05 write --osm monaco.osm.json --no-strip --server-stopped`.
4. `picture` draws the saved world from above and counts columns whose top block is not their marker. Then start the server.

Commands use `PY=mvp/geopackage/.venv/bin/python` (shapely, geopandas, rasterio, PIL) with `PYTHONPATH=app`. The fifth section, race-weekend ground, has no colour in Nathan's first scheme: the adapter uses lime concrete, and he has been told but has not confirmed it.

## What was built this session

| File | What it does |
|---|---|
| `mvp/place/reservation.py` | the geometry, in metres: measured corridor out to the road's edge, pit lane, drawn areas joined, outline rounded; lists mapped footprints that reach in |
| `mvp/place/reservation_design.py` | the design tool: gridded sheets and presentation views over the IGN photograph and the OpenStreetMap data, `add`/`remove`/`list`/`drop` drawn areas, `save` into the circuit's folder |
| `mvp/playback/minecraft_reservation.py` | the Minecraft adapter: `preview`, `mask`, `write`, `picture` |
| `app/bridge/reserved.py` + hooks | the mask in the bridge: every bridge write into a reserved column is refused whole (`bridge reserved`); tests in `app/tests/test_reserved.py` |
| `app/generators/circuit/ground.py` | `--no-strip`: ground everywhere, leaving reserved columns alone |
| `mvp/circuits/monaco.json` | `reservation`: roads, the chicane escape road, photo, map, views |

Also committed with this: the measured-corridor work from the session before (`mvp/geopackage/corridor.py`, `mvp/place/reference.py`, and the changes to `monaco.toml`, `overlay.py`, `race.py`), which the reservation's start depends on.

## What Nathan decided, and what he corrected

- **Agents design, scripts execute.** Where to reserve is decided by looking at the aerial photograph. Software makes the geometry valid and smooth and converts it to blocks. I lost most of the session computing the outline from the centre line; he stopped that. Do not add dimensional rules, stages or architecture he did not ask for.
- **Show before building.** A preview over real context (photograph and map, translucent), looked at first by whoever made it, before any world write.
- **The reservation is land, not track.** Whole streets, Casino Square, the Portier apron, the hairpin's interior, the entire pit block (swimming pool and garages included), escape roads, the tunnel whatever stands above it, and the waterfront from the Nouvelle Chicane to La Rascasse out to the quay's edge (no water, projecting piers or boats).
- **Not reserved:** the buildings and land between Avenue d'Ostende and Boulevard Louis II. Land is not reserved merely because it lies between two legs of the circuit.
- **The future rule for builders** is that anything overlapping the reservation is cut off, without exception. The bridge today refuses the whole write instead. He said not to change bridge enforcement, building generation or footprint handling in this phase; `WORLD_CONFIG.md` still describes the refusal.

## Things to know

- **The pit buildings stand on the harbour side of the pit lane** (seen on the photograph). The laser scan's tall "structure" between the pit lane and the start straight is the tree row. Reserving the whole pit block made the question moot.
- **Licence.** The circuit's road edges, and its edges in the tunnel, were measured against the Monaco government survey map, whose terms reserve it for government use. Nathan was told that the outline is partly derived from it and chose to commit and push it. The files say so in their header.
- **Known rough spots in the approved outline:** the edge along the north quay is slightly wavy where boats sit against the quay; the root of the cross pier by the pool sticks out about 10 m; the pit lane itself is still the assumed 9 m about the mapped line (inside the pit block, so it changes no boundary).
- **The quay's edge** comes from the laser scan's ground heights where they exist; the car park behind the rock breakwater south of Tabac has no ground value and was drawn by eye.
- **Every recorded car position** of the 2025 race (1.42 million) is inside the outline.
- **Not committed:** `app/generators/flythrough*.py` (from before this session, unrelated). Pictures are in `app/out/reservation/` (not in git).

---

# Handoff: clean-sheet race replay (branch `mvp`)

Guiding principle: as simple as possible. A minimum viable product, not production code. No LLM where a script will do.

## Where things are

- Plan: `docs/clean-sheet.md`. Rollback point for the old code: tag `pre-data-refactor`.
- `mvp/acquire/openf1.py <session>`: one request per driver, then about 10 shared requests. It writes `mvp/data/raw/openf1/<session>/race.json.gz`.
- `mvp/data/raw/openf1/9979/monaco-2025-race.json.gz`: Nathan's package (from `~/Craft_with_Claude_Monaco_2025_Offline_Replay.zip`). It holds all 20 cars and 719k positions, but no speed or throttle. Nothing needs downloading.
- `mvp/place/from_monaco05.py`: a one-off that writes `mvp/data/place/monaco/`. That's `route.csv` (s, east, north, up, left, right, all in metres), the ground and surface `.f32` files with `grid.json`, and `track_config.json`.
- `mvp/replay/race.py 9979 monaco`: fits F1's coordinates onto the route, then writes `mvp/data/event/9979/tracks/<driver>.csv` (t, east, north, up, heading, src) at 10 Hz.
  - Last fit: 0.0999 m a unit, rotation about 1.2°, median 1.49 m, p95 14.5 m.
  - It takes about 2 minutes, mostly the 72-angle rotation search. Pass `--init` with the known A and B (in `event.json`) to skip it.
- `mvp/data/platform/minecraft_v11.json`: the half-metre Monaco world (x 3000.448, z 0.065, y -16, scale 0.5).
- `mvp/playback/minecraft.py 9979 mvp/data/platform/minecraft_v11.json [--from T] [--seconds N] [--follow DRIVER]`:
  - It writes a datapack that moves every car every 4 ticks (teleport_duration 4), reloads, starts it and exits. Stop it with `function replay:end`.
  - Tested with one car: 20 s of race played in 20 s.
- `mvp/data/` is gitignored.

## Next

1. **Watch it.** With Nathan online, play part of the race following one car, for example from the start, 189 s after the session began: `--from 180 --seconds 120 --follow 4`. Then look at how smooth it is. The old jump about once a second is still unexplained.
2. **Play the whole race,** about 6,200 s, then check the pack's size and reload time.
3. **LEGO:** the same `tracks/*.csv` over `route.csv` and the ground, in the LEGO browser viewer (`app/generators/flythrough_lego_view.py` as a reference).
