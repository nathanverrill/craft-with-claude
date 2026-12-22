# How a circuit should be built

> Craft with Claude · © 2026 Nathan Verrill · [github.com/nathanverrill/craft-with-claude](https://github.com/nathanverrill/craft-with-claude) · MIT License · Not affiliated with, endorsed by or supported by Anthropic, Microsoft or Mojang.

The process for every circuit, set by Nathan on 2026-12-21. The appendix maps today's scripts onto it.

The world is the output of the process, not a source of information for subsequent steps. All decisions about what belongs where are made before construction begins.

Agents design. Scripts construct. Tests verify. This is the preferred architecture; use another approach where it is clearly better.

## 1. Acquire the data

Download and retain the source data once.

- OpenStreetMap: roads, building footprints, parks, coastline and infrastructure.
- LiDAR: ground elevation, roof heights, canopy heights and unmapped features.
- Aerial photography: feature identification and architectural references.
- MultiViewer: circuit route and corner locations.
- OpenF1: independent validation and lap replay.
- FIA and circuit operators: circuit dimensions, features and race-day infrastructure.

Record each source's date, resolution, licence and provenance.

Nothing needs to be downloaded again unless the source data is deliberately updated.

## 2. Establish the circuit

Create a common coordinate system in real-world metres.

- Establish the geographic boundaries.
- Determine the circuit centreline.
- Establish track widths, elevation, kerbs, barriers, runoffs and pit lanes.
- Define tunnels, bridges and track clearance volumes.
- Align telemetry to the geographic coordinate system.
- Validate circuit geometry against independent data.

Keep all measurements in metres until the final conversion to Minecraft blocks. The circuit should not depend on Minecraft's scale or coordinate system.

## 3. Identify everything that exists

Process the source data into a catalogue of geographic features.

- Terrain.
- Water.
- Roads.
- Buildings.
- Landmarks.
- Trees and vegetation.
- Boats.
- Race-day infrastructure.
- Street furniture.

Use OpenStreetMap for known footprints and LiDAR for heights and discovering additional features. Use aerial photography where classification is uncertain.

Each feature gets an identifier, geometry, height, type and source.

At this point, nothing has been built.

## 4. Plan the entire circuit

Resolve the spatial relationships between every feature.

- Reserve the track and its required clearance.
- Reserve landmark plots.
- Reserve race-day infrastructure.
- Resolve overlapping building footprints.
- Identify where trees, boats and street furniture belong.
- Determine where terrain must support structures.
- Identify legitimate vertical overlaps, including tunnels and bridges.

Use one authoritative spatial plan. Ordinary objects can be assigned horizontal footprints; vertically overlapping objects also receive height ranges.

Resolve all conflicts here, not during construction.

A building that conflicts with the track is redesigned, relocated or excluded before it is generated. It is never cut apart afterwards.

## 5. Design

Agents make decisions that require architectural or artistic judgment.

- Design individual landmarks.
- Establish district architectural styles.
- Design recognisable streetscapes.
- Select materials, colours, windows, roofs and architectural details.
- Design race-day infrastructure where source information is incomplete.
- Establish viewpoints and visual priorities.

Agent outputs are reusable designs and configurations, not edits to a live world.

Every design must respect the spatial envelope allocated to it.

## 6. Generate complete objects

Each building is a closed whole object, never cut in place by another feature; saves are per landmark and per district, not per building.

Deterministic scripts generate everything from the approved plan and designs.

| Generator | Output |
| --- | --- |
| Terrain | Ground surfaces and supporting material |
| Water | Sea, harbours and waterways |
| Circuit | Track, kerbs, barriers, runoffs and pit lane |
| Buildings | Complete ordinary buildings |
| Landmarks | Individually designed structures |
| Infrastructure | Grandstands, garages, gantries and bridges |
| Vegetation | Trees, parks and landscaping |
| Boats | Complete vessels |
| Street life | Lamps, terraces, signs and awnings |

Each generator:

- Reads the spatial plan and its relevant inputs.
- Produces complete objects.
- Respects its allocated space.
- Uses Bedrock-compatible materials.
- Does not read or modify the Minecraft world.
- Does not need to know what another generator has already produced.

The generators can run independently and, where useful, in parallel.

## 7. Validate before construction

Check every generated object against the rules.

- It fits within its allocated space.
- It stands on an appropriate supporting surface.
- It does not obstruct the track.
- It respects reserved clearance volumes.
- Its walls and roof are complete where required.
- Its materials are compatible with Bedrock.
- It does not conflict with another object.

Check the spatial plan and generated objects together.

Failures are corrected in the plan, design or generator. They are never repaired by editing the world.

## 8. Compose the world

One compositor assembles the validated objects into a new, empty world.

The compositor handles:

- Conversion from real-world metres to Minecraft blocks.
- Chunk allocation.
- Placement of terrain and complete objects.
- Writing world files.
- District-level NBT exports.
- Landmark-level NBT exports.
- Build manifests and attribution records.

The compositor does not make design decisions or resolve spatial conflicts.

It simply constructs what has already been planned and verified.

## 9. Validate the completed world

Run automated checks against the actual generated world.

- Floating blocks.
- Unsupported structures.
- Incomplete buildings.
- Track obstructions.
- Insufficient clearance.
- Unexpected overlaps.
- Circuit dimensions.
- Terrain agreement.
- Independent telemetry alignment.
- Landmark placement.
- Bedrock compatibility where testable.
- Lap replay continuity and smoothness.

Produce a repeatable validation report.

A failed build does not replace the previous successful release.

## 10. Release

Publish the validated artifacts to the private worlds repository.

Retain:

- Source data versions.
- Circuit configuration.
- Spatial plan.
- Agent designs.
- Generator versions.
- Validation results.
- Attribution.
- World files.
- NBT exports.
- Replay data.

The same inputs and versions should reproduce the same world geometry.

## The entire process

| Stage | What it produces |
| --- | --- |
| **Acquire** | Real-world evidence |
| **Establish** | Coordinate system and circuit geometry |
| **Identify** | Geographic features |
| **Plan** | Spatial ownership and constraints |
| **Design** | Agent expertise and architectural judgment |
| **Generate** | Complete, deterministic objects |
| **Validate** | Object integrity and spatial compatibility |
| **Compose** | Minecraft world and NBT artifacts |
| **Verify** | World integrity, fidelity and replay |
| **Release** | Reproducible, documented world |

## What disappears from the current process

- Resetting old building columns.
- Restoring terrain after buildings are removed.
- Restoring water and boats.
- Cutting buildings after construction.
- Clearing track obstructions created by other generators.
- Removing floating blocks as a routine construction step.
- Maintaining separate, competing ownership masks.
- Depending on the order in which overlapping scripts edit the world.
- Writing corrective scripts to repair earlier scripts.
- Patching the live world.

Floating blocks, collisions and incomplete structures become **test failures rather than cleanup operations**.

## The fundamental principle

The process should resemble a compiler:

**Real-world data + architectural designs + construction rules → validated world.**

Monaco, Silverstone and Suzuka should use the same process. What changes is the source data, circuit configuration, architectural designs and local environment, not the construction architecture.

Preserve the existing working generators wherever possible. The improvement is primarily to their inputs, outputs and responsibilities, not a wholesale rewrite of proven construction logic.

---

## Appendix: today's scripts against this process (Monaco, 2026-12-21)

Scripts are in `app/generators/circuit/` unless named otherwise.

| Stage | Today | What changes |
| --- | --- | --- |
| 1 Acquire | Private data repo at `app/data` (`data_repo.py`: catalogue, licences, how each was fetched) | Keep. Add the FIA and operator documents per circuit. |
| 2 Establish | `frame.py`, `f1fit.py`, `matching.py`, `centre.py`, `racing.py`, `strip.py heights`; `track.json`, `track_config.json` | Keep. Store geometry in metres; `frame.json` becomes only the compositor's metres-to-blocks conversion. |
| 3 Identify | Spread across scripts: footprints and scan-only buildings (`buildings.py`), canopy (`trees.py`), boats (`boats.py`), false land (`sea.py`), green mask (`vegetation.py`) | New: one feature catalogue (id, geometry, height, type, source), written once. The scripts above read it instead of each re-deriving features. |
| 4 Plan | Ownership decided in five places: `strip_mask.json`, the kit's keep boxes, landmark footprints (`town.py`), the sea mask (`ground.py`), the green mask | New: one spatial plan. Every column has one owner, with height ranges for tunnels and bridges. Replaces all five. |
| 5 Design | `styles.json` (keralis), `landmarks/*.py` (builder agents), `raceday.json`, `track_config.json` | Keep. Each design gets its envelope from the plan. |
| 6 Generate | `ground.py`, `strip.py`, `town.py` / `buildings.py`, `landmarks/*.py`, `raceday.py`, `trees.py`, `boats.py`, `streetlife.py`, `ads.py`, `tunnel.py`, `skirt.py` | Keep the construction logic. Each returns objects from the plan instead of writing the world. Stop reading the world: `raceday.py`, `streetlife.py`, `tunnel.py`, `skirt.py` and the palace generator do today. |
| 7 Validate objects | `town.py`'s per-building check only | Generalise it to every generator's objects: envelope, support, track clearance, closed walls, Bedrock blocks, no overlaps. |
| 8 Compose | None: each generator writes the world itself (`write_pass`), in an order that matters | New: one compositor writes validated objects into an empty world, plus district and landmark NBTs and the manifest and credits. |
| 9 Verify | `checks.py`, `validate.py`, `floating.py`, `playback.py check` | Keep, run together as one report. `floating.py --fix` becomes check-only. Add replay smoothness. |
| 10 Release | `bridge release` to the private worlds repo | Keep. Add the plan, the designs, the generator versions and the report to what is retained. |

### Dropped (patching, not building)

`rework.py`, `regreen.py`, `restrip.py`, `seaclean.py`, `viewline.py` (view corridors become a plan rule), `floating.py --fix`, `circuits/monaco05/fixes/`, `town.py`'s reset and sea/boat restore, and the race-day kit's `--clear-over-strip`.
