# How a circuit is built: the rules and the process

> Craft with Claude · © 2026 Nathan Verrill · [github.com/nathanverrill/craft-with-claude](https://github.com/nathanverrill/craft-with-claude) · MIT License · Not affiliated with, endorsed by or supported by Anthropic, Microsoft or Mojang.

Written 2026-12-21 from Monaco (`monaco05`, world `world-v11`, 1 block = 0.5 m), as it is actually done
today, so the process can be judged and simplified. Section 4 says where the complexity comes from.

## 1. The rules

From `WORLD_CONFIG.md`, `CLAUDE.md`, and decisions made in conversation.

| Rule | Where it comes from |
| --- | --- |
| Real place at real scale: map footprints (OpenStreetMap), laser-scan heights (IGN LiDAR), track from MultiViewer + OSM | the circuit plan |
| Never squash a map sideways; height problems are solved another way | Nathan |
| Surface only: the top and what holds it up, never deep fills | `WORLD_CONFIG.md` |
| Nothing floats | `WORLD_CONFIG.md` (`floating.py`) |
| Nothing in the track or its air; anything over the road leaves a mounted player 5+ blocks | `WORLD_CONFIG.md`, Nathan |
| Bedrock players must see it right (no Java-only blocks) | `WORLD_CONFIG.md` |
| Each ordinary building is one whole object: closed walls from the ground to the roof | Nathan, 2026-12-21 |
| Never cut a building in the world; settle conflicts in the plan, then draw it whole | Nathan, 2026-12-21 |
| Check every building before it is written | Nathan, 2026-12-21 |
| The world is the output of scripts from stored inputs; no hand patches | Nathan, 2026-12-21 |
| Save `.nbt` per landmark and per area (district), not per building | Nathan, 2026-12-21 |
| Agents design (landmarks, styles); scripts build everything that follows from data | `CLAUDE.md` |
| The lap replay must be smooth: it is the showcase | Nathan |
| Inputs never go in the public repo: they live in the private data repo (`app/data`) | `CLAUDE.md` |

## 2. The inputs

All in the private data repo, checked out at `app/data` (fetched once, never again):

- OpenStreetMap extract: roads, building footprints, coastline, parks.
- IGN LiDAR: bare ground and surface heights, 0.5 m (`ign_ground.json`, `ign_surface.json`).
- IGN aerial photos (zoom 19): only to tell trees from roofs, and for people to look at.
- MultiViewer track trace, OpenF1 pole lap (positions, speed, timing).

And in the main repo: `frame.json` (where the circuit sits), `track.json` (the centre line),
`track_config.json` (widths, kerbs, barriers), `styles.json` (district styles, landmark list),
`raceday.json` (stands, garages, gantry), `landmarks/*.py` (one generator per landmark).

## 3. The process as it stands

Each step is a script in `app/generators/circuit/`. Writes go into the world's files with the server
stopped, after a backup.

| # | Step | Script | Writes the world? |
| --- | --- | --- | --- |
| 1 | Scan rasters from the IGN files | `frame.py` | no |
| 2 | Track plan and the strip mask (the columns the track owns) | `strip.py plan` | no |
| 3 | Ground and sea for every column | `ground.py` | yes |
| 4 | The track strip: road, kerbs, barriers, run-off, pit lane | `strip.py write` | yes |
| 5 | Harbours (boats the scan called land turned back to sea) | `sea.py`, `ground.py --harbour` | yes |
| 6 | Trees from the scan's canopy | `trees.py` | yes |
| 7 | Boats from the scan's surface over water | `boats.py` | yes |
| 8 | Race-day kit: stands, garages, gantry, marshal posts, footbridges; clears 30 m over the road | `raceday.py` | yes |
| 9 | Tunnel dressing; cliff faces beside the road | `tunnel.py`, `skirt.py` | yes |
| 10 | Landmarks, each by a builder agent, placed with `bridge put` | `landmarks/*.py` | yes |
| 11 | Street life: lamps, awnings, terraces, flags; trackside boards | `streetlife.py`, `ads.py` | yes |
| 12 | View lines (trees cut between viewpoints and landmarks) | `viewline.py` | yes |
| 13 | **Town:** every ordinary building, whole (replaces `buildings.py`, `rework.py`, `regreen.py`, `restrip.py`'s building part) | `town.py` | yes |
| 14 | Clean-up: floating blocks, leftover status beacons | `floating.py --fix`, `bridge beacons --clear` | yes |
| 15 | Checks and validation against independent data | `checks.py`, `validate.py` | no |
| 16 | Lap replay | `playback.py build/check/play` | no (temporary datapack) |
| 17 | Release to the private worlds repo | `bridge release` | no |

### What `town.py` does, in order

1. Take every footprint (OSM buildings, then smooth scan patches the map lacks, minus photo-green).
2. Remove from each footprint the columns something else owns: the track, the race-day kit and its
   keep boxes, the landmarks plus 6 blocks, and the sea.
3. Drop slivers 2 cells wide or less; each remaining part of 24+ cells is a building.
4. Draw it with `buildings.py`'s design (district style, roof on at most 3 levels from the scan).
   Over the tunnel, columns with no room above the tunnel's roof leave the footprint and it is drawn
   again. Outer walls are carried down to the ground.
5. Check it: inside its footprint, not on the track, outer walls closed, standing on the ground.
   A failure is left out and listed (`out/circuit/<slug>/town_plan.json`).
6. Write: reset every old building column to air and lay the ground again; old building columns
   over the sea go back to water with their boats; then write every passing building.
7. Save one `.nbt` per district (`app/builds/<slug>/town/all-<district>.nbt`, `index.json`).

## 4. Why it is complicated

- **The world is edited in place by 15 writing steps that overlap.** Each later step clears or
  overwrites columns an earlier one wrote (step 8 clears 30 m over the road; 10, 11, 12 cut into
  trees and buildings). Every fix then has to know what every other step left behind. That is the
  root of the broken buildings and of most of `town.py`'s extra rules (the reset, the keep boxes,
  the sea and boat restore, the floating clean-up).
- **Ownership is decided in five places** (`strip_mask`, the kit's keep boxes, landmark footprints,
  the ground's sea mask, the green mask), each by its own script.
- **The scan is used for shape as well as height**, so scan noise (boats read as buildings, trees
  read as roofs, spikes, contour bands) needs a correction step each.

## 5. The simpler process this points to

1. **One ownership map, made first.** Every column gets exactly one owner from the inputs: track,
   sea, landmark, kit, building (with its id), park/tree, open ground. Every later step reads it;
   nothing decides ownership again.
2. **Each step writes only its own columns, once.** Ground under everything; then each owner's
   object whole: the track, each building, each landmark, the kit, trees, boats. No step clears
   another's columns, so there is nothing to reset, restore or clean up.
3. **Compose from nothing.** The circuit's box is written from the inputs into an empty world in one
   run; a change means rerunning the compose, not patching.
4. **Scan for heights only.** Shapes come from footprints and the ownership map; the scan gives
   heights (ground, roof levels, canopy tops).
5. **Checks gate the write.** Per object before writing (closed, grounded, in its columns), and the
   world after (floating, track clearance, replay path).
