# Suzuka: season compatibility

Reference season: **2026** (`reference_season` in `mvp/circuits/suzuka.json`). The map of the place is the best geographic data held, whatever its date; each feature carries its own source and date (`sources`, `as_of`). Race-specific features follow the FIA's 2026 Japanese Grand Prix document (2026-03-26). Written 2027-01-01.

## What predates the reference season, and what is missing for it

- **Geometry of the place** (track, kerbs, run-off, barriers, stands, buildings, and the proposed verges, roads and paved areas): traced from Esri imagery dated 2025-07-31, checked against an undated GSI photograph. Eight months older than the 2026 race. Not checked for changes made between the two.
- **Light panels:** 22, from 2025 timing data. **Gap:** the FIA 2026 map numbers 29; no source gives their 2026 positions.
- **Timing, sector, overtake and straight-mode lines:** 2026, from the FIA 2026 map.
- **Paddock uses:** 2026, from the FIA 2026 plans (`event_uses.geojson`).
- **The race replayed on the map:** 2025 (OpenF1 session 10006). **Gap:** the 2026 race (session 11253) is available from OpenF1 and has not been fetched.
- **Not mapped for any season:** marshal posts, barrier openings, garage bays, grid positions, pit-lane markings by name, temporary structures (`event_configuration_todo.md`).

## To review before replaying a race from another season

1. **Circuit layout, boundaries and resurfacing.** Compare that season's FIA map and imagery of about that date with the track, kerbs and run-off here. The car layout dates from 2003.
2. **Pit-lane configuration.** Entry, exit, lane width, speed-limit line and the Safety Car lines for that season.
3. **Timing and sector lines.** The lines here are 2026. Take that season's from its FIA map; do not reuse these.
4. **Overtaking and straight-mode zones, or historical DRS zones.** 2026 has overtake detection and activation and two straight-mode zones. Seasons up to 2025 had DRS zones instead, which are not mapped.
5. **Starting grid and garage assignments.** Not mapped; they come from that event's documents.
6. **Marshal posts and light panels.** The 22 panels here are 2025. Check count and numbering for the season wanted.
7. **Barriers, run-off and escape roads.** As photographed in July 2025. Check for changes (gravel to asphalt or back, moved walls) in the season wanted.
8. **Temporary infrastructure and paddock arrangements.** Paddock letters here are 2026. Temporary stands are not mapped.
9. **Session-specific telemetry registration and timing alignment.** Each session's recorded positions are laid on the map with their own shift, turn and scale (`mvp/replay/on_map.py`); redo it for every session and check pit stops against the pit lane.
