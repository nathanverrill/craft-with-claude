# Monaco at 1 block = 0.5 m: the plan

> Craft with Claude · © 2026 Nathan Verrill · [github.com/nathanverrill/craft-with-claude](https://github.com/nathanverrill/craft-with-claude) · MIT License · Not affiliated with, endorsed by or supported by Anthropic, Microsoft or Mojang.

The Circuit de Monaco built as accurately as the open data allows, at twice Minecraft's usual
resolution: 1 block = 0.5 m. A rebuild from scratch: the earlier real-size Monaco
(`app/generators/circuits/monaco/`), its generators, track model and notes are not reused; only
data already downloaded is. The general method is `circuit-build-plan.md`; this plan is where
Monaco differs from it.

Status: planned. Nothing fetched or built yet.

## The principle

AdamsApple's order of work (`docs/builders/adamsapple.md`, skills `adamsapple-build`,
`adamsapple-convert`, `adamsapple-review`) is the backbone:

1. Start from the real place at its real size.
2. Treat converted data as a foundation, never as the finish.
3. Check the scale by measuring one known straight before going on.
4. Change only what a driver needs changed.
5. Do anything repeated by script.
6. Finish cleanly, with trees where the reference has them.

Agents make design decisions; scripts lay every block that follows from data (`CLAUDE.md`:
agents design, scripts build). The circuit is built for cars, as the real one is; no ice racing.

## What the size means

| | 1 m a block | 0.5 m a block |
|---|---|---|
| Area (the lap plus 300 m around it, 1,337 × 1,575 m) | 1,337 × 1,575 blocks | 2,674 × 3,150 blocks: 4× the chunks |
| Blocks in buildings | | about 8× |
| Lap (official 3.337 km) | 3,337 blocks | 6,674 blocks, built within 0.5% |
| Track width (8 to 12 m; Monaco is narrow) | 8–12 blocks | 16–24 blocks: real kerbs, gutters and paint widths |
| Car (2 m × 5.6 m) | 2 × 6 blocks | 4 × 11 blocks, built with shape (`f1-car`) |
| Climb on the lap (harbour to Casino Square, about 42 m) | 42 blocks | 84 blocks |
| A floor of a building / a window bay | 3 / 3.5 blocks | about 6 / 7 blocks: facades with real detail |

**Height is the hard limit.** The world builds from y −64 to 320, which is 192 m at this scale.

- The sea goes at about y −16. That leaves room below for the sea floor (up to about 22 m deep)
  and 167 m above sea level.
- The whole lap fits, and so does the highest ground in the area (about 149 m).
- Only the few tallest towers in the north-west corner (roofs up to about 201 m) do not fit. The
  feasibility step decides whether to trim the area there or cap those towers.
- The build height is not raised: a datapack that raises it breaks Bedrock players and Apex.

## Where it goes

A new world of its own (`bridge world new vN --flat`). That keeps it apart from other circuits,
lets it have its own sea level, and keeps its chunk load and backups out of the main world.

## Sources

Only open data and plain reference: nothing that needs a third party's permission or a mod
author's terms (see "Sources seen in Minecraft F1 videos" in `circuit-build-plan.md`). Fetches
are made only with the person's go, cached, and credited.

| # | Source | Gives | Licence, credit |
|---|---|---|---|
| 1 | IGN LiDAR HD at its native 50 cm, "ground" and "surface" (`bridge geo ign --scale 0.5`) | one measured height per block: ground, road, and every roof, wall and tree. Surface minus ground is each building's real roof shape, cell by cell | Etalab Open Licence 2.0, "IGN LiDAR HD" |
| 2 | IGN aerial photos, zoom 19, about 0.3 m a pixel (`aerial-reference`) | kerbs, paint, run-off, barrier and fence lines, roof colours. Looked at, never pasted | Etalab Open Licence, "© IGN-F / Géoportail" |
| 3 | OpenStreetMap (already in the private data repo) | building footprints and names, the lap's roads, piers, tunnels, trees | ODbL, "© OpenStreetMap contributors" |
| 4 | MultiViewer (already kept) | corner numbers, start line, timing lines | F1 live-timing data via api.multiviewer.app |
| 5 | Official circuit facts (FIA, F1, Automobile Club de Monaco) | 3.337 km, 19 corners, direction, pit lane | reference, cited |
| 6 | 32Nova's Monaco lap video | what reads from the car, corner by corner | visual reference only, named in `track.json: sources` |

Not used: Google Maps' 3D view, ripped game models, sim-racing track mods, and Build the Earth or
other leagues' builds.

Every pass goes in with `--by`, `--skills` and `--sources`, so every block's credit tag names the
agent, its technique and the data behind it.

## Who does what

| Role | Who | Hands over |
|---|---|---|
| The track: conversion, scale, drivability, race furniture, pit lane | **adamsapple** | a track config (edges, kerbs, barriers, pit lane, markers); scripts lay it |
| District styles: Monte Carlo, La Condamine, Monaco-Ville on the Rock, Fontvieille | **keralis**, once per district | a style config; a script applies it to every footprint |
| Ground the scan does not settle: the Rock's cliffs, retaining walls, gardens, trees | **scar** | ground and planting passes |
| Landmarks: the Casino and Opéra, Hôtel de Paris, the Fairmont over the tunnel, Sainte Dévote chapel, the Prince's Palace, the Oceanographic Museum, the Yacht Club, the swimming pool | one builder each, chosen per building | landmark grids |
| Cars on the grid and in the garages | `f1-car` skill | car grids |
| Reviews | `adamsapple-review` (does it race, does it read as Monaco), **alpine1** (pit lane, paddock, routes), **fwhip** (one living town), **world-check** (the world's rules) | pass/fail lists |

Mechanical agent work (fixes, tile passes) runs on a cheaper model; design and review on the most
capable.

## Order of work

0. **Shared scripts first**, scale-aware from the start and tested, in `app/generators/circuit/`:
   frame, centre line, edges, strip painter, ground and sea, footprint extruder, and the checks.
   Nothing Monaco-only; the next circuit at any scale uses the same scripts.
1. **Fetch**, with the person's go: the IGN scan (ground and surface, 50 cm) and the IGN photos
   (zoom 19) over the area.
2. **Feasibility:** from the scan, the tallest roof within each distance of the lap. This fixes the
   area and the sea level. One line printed, detail in a file.
3. **New flat world** and the frame (`scale: 0.5`, sea at about y −16).
4. **Measure first:** the main straight (Boulevard Albert 1er) from the scan, against its real
   length. Correct the frame before going on.
5. **Centre line and edges every metre**, from OpenStreetMap's lap, the photos and the scan's
   kerb steps. adamsapple decides kerbs, barriers, debris fences, markers and the pit lane, as a
   config.
6. **Track strip by script:** asphalt, kerbs 2 blocks wide, paint, gutters, run-off, barriers, the
   pit lane, written offline with the server stopped (`bridge offline-put`). RCON is too slow at
   this size.
7. **The tunnel:** the road on a straight grade between the scanned ends (the scan sees the hotel,
   not the road inside it), with the real clearance, about 40 blocks, under the Fairmont.
8. **Ground and sea by script:** the terrain shell from the scan, the harbour basins, quays and
   piers at their scanned heights, contained water.
9. **Buildings by script:** every footprint raised to the scan's own roof shape, in its district's
   style.
10. **Landmarks** by their builders, in passes, each put as it is written and checked with
    `bridge compare`.
11. **Trees, gardens and cars.**
12. **Checks**, each printing one pass/fail line:
    - lap length within 0.5% of 3.337 km;
    - road width within 1 block of the photos at 95% of stations;
    - road height within 1 block of the scan;
    - roof tops within 1 block of the scan;
    - corners where MultiViewer puts them;
    - reserved track blocks only on the track;
    - clearance under the tunnel and every bridge.

    Then the four reviews; only real failures go back to an agent.

## Cost and risks

- **Agent spend** stays on the track design, about 4 district styles, 8 landmarks and the
  reviews. Everything else is scripts.
- **The heaviest step** is writing about 4× the chunks offline, and the buildings at about 8× the
  blocks.
- **Playing it:** fly-throughs load chunks twice as fast, and a view distance of 12 shows half as
  far in metres. It is heavier for Bedrock phones.
- **No deploy** unless asked.
