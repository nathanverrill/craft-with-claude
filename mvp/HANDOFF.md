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
