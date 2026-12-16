# Jeddah Corniche Circuit, real size: shared notes for every builder

Read these skills: `real-world-data`, `real-terrain`, `osm-structures`, `aerial-reference` and `f1-circuit-from-map`. Map data is © OpenStreetMap contributors (ODbL); the terrain is from the Tilezen joerd sources; the aerial photos are Imagery © Esri, Maxar, Earthstar Geographics and the GIS user community (a guide to look at only: never put in the world as a picture, never published).

The person gave the go for Jeddah, and everything is already fetched:

- `app/out/geo/jeddah.osm.json`: 1,134 map features. Fetched from the OpenStreetMap API (`/map`) because Overpass was down: see the file's `source` key. The lap, pit lane and coastline are mapped; most of the lap is tagged `layer=-1` (a mapping quirk, not a tunnel). Buildings are thin: 195 outlines, 2 with a `height` (the Diamond Tower and the Sail Tower), and few names.
- `app/out/geo/jeddah.terrain.json`: ground heights every 4 m (-146 to 22 m above sea level; the lowest values are the Red Sea floor). Use `bridge.geo.ground_at` for smooth values.
- `app/out/geo/jeddah.lap.json`: the 9 way ids of the Formula 1 lap, in order from the main straight; `jeddah.lap_points.json` is the lap as one closed line of [lat, lon] points. The lap is 9 ways (all `oneway=yes`, in race direction), a closed loop of 6,196 m against the published 6.174 km (+0.4%). It starts at the south end of the pit straight and runs north. Left out: the Formula E shortcuts (1359884755, 1359884764, 1359884765, tagged `fixme=Formula E version`) and the WTCR spur (1359884763). Some lap ways carry `fixme=... v6 is some 234m too long`; the chained lap is within 0.4% of the published length, so it was used as mapped.
- `app/out/geo/jeddah.esri.z18.json`: 66 aerial photos at about 0.56 m a pixel along the lap and pit lane. Find them with `bridge.geo.picture_at(index, x=X, z=Z)` and look with the Read tool. 

Never fetch more: there is no go for anything else.

## The frame (app/builds/jeddah/frame.json)

```python
import json
from bridge import geo
F = json.load(open("builds/jeddah/frame.json"))  # run from app/
frame = geo.Frame(F["lat0"], F["lon0"], F["scale"], F["x0"], F["z0"], F["y0"], F["base"])
```

- 1 block = 1 m (`scale` 1.0). Write every generator in metres through the frame, so a later world can rebuild Jeddah bigger by changing `scale`.
- **Every circuit in this world shares one sea level and one height rule:** the sea is y 62, and y = 63 + f(base) + (h − base), f(a) = 120·(1 − e^(−a/800)). Jeddah's base is sea level: base 0, f = 0 and y = 63 + metres; the Red Sea and the lagoons are water at y 62. Land runs from y 63 to about y 85. **Two towers are too tall and are cut, never squashed:** the Diamond Tower (mapped 432 m, 93 levels; the photos show it unfinished, under construction) and the Sail Tower (264 m, 65 levels). Each is built at its real footprint up to a flat, walkable roof at y 316 at most, with air at y 317 and 318.
- East is +x and north is −z.
- The area is the lap's box plus 300 m on each side: in the world, x 16869..18058, z 15866..19219. That is the SAU plot.
- Within 200 m of the area's edge, the real ground eases to the world's own ground. Outside the area, nothing is touched.
- A marker plate floats at y 312 over the plot's centre. Leave it.
- The start of the main straight is at about 17705 71 18632.

## Tiles

Tiles are 128 × 128 blocks from the world box's north-west corner (x 16869, z 15866): tile (i, j) covers x 16869 + 128i .. +127 and z 15866 + 128j .. +127, i 0..9, j 0..26 (10 × 27 tiles). Use `--say "Jeddah: <pass> tile i,j"`.

The land was never generated. Before reading a tile:
1. `forceload add` it.
2. Wait until `execute if loaded` passes.
3. `forceload remove` it.
4. `save-all flush`.
5. `bridge cube`.

Clear natural ground above the real surface within the area.

## Landmarks

- **The pit straight and pit building:** the pit lane (1121870473, 1257884703, with a short pit-lane tunnel 1257884704) runs south to north on the east side, about x 17705 z 18632 to x 17433 z 17894; the start of the straight is at about x 17705 y 71 z 18632. A large unnamed building over the lap (1257884698) at about x 17433 z 17979 is the pit and paddock complex: check it in the photos.
- **The Red Sea shore and the Corniche:** the lap runs along the coast for its whole length (x about 17200-17750); the sea is y 62 west of the shoreline in the map.
- **The north hairpin** (the lap's north tip, around Turn 13 by the lagoon) at about x 17323 z 16166.
- **The final hairpin** (Turn 27) at the lap's south tip, about x 17719 z 18919, leading back onto the pit straight.
- **Footbridges over the lap** (`bridge=yes`, layer 1): 1485777385 at about x 17251-17331 z 17201 and 1485777389 at about x 17336-17405 z 16554; a service bridge (1213751284) at about x 17699 z 18605.
- **Diamond Tower** (1244131504), mapped 432 m, unfinished in the photos, at about x 17456 z 16535: cut at y 316 with a flat walkable roof.
- **Sail Tower** (1041158265, 264 m, with the Shang Palace and Waterfront Kitchen restaurants at its foot) at about x 17934 z 19194 near the south-east corner: cut at y 316 with a flat walkable roof.
- **The Jeddah EDITION** hotel (1258744123) at about x 17211 z 16129, beside the north end; the **Corniche Mosque** (608700976) at about x 17344 z 17970.

## Who does what

| Builder | Zone | Done list |
|---|---|---|
| synn0 | Ground everywhere: the Red Sea shore, beaches, lagoons and the sea at y 62 (contain every source), the Corniche's lawns, palms and promenades. Keep plants out of the track corridor (25 m either side of the lap) and off building footprints. | `ground_done.json` |
| rage | The track corridor: a fast street circuit with concrete walls and catch fencing on both sides, kerbs, run-off at the corners, the pit lane and its tunnel, grid and start gantry, marshal posts and floodlight masts (a night race), and the footbridges and service bridge over the lap. Use the aerial photos for walls and run-off. | `track_done.json` |
| grian | Every building and the landmarks: the pit and paddock complex, grandstands (not mapped: place from photos and say so), the Corniche Mosque, the hotel and restaurants along the shore, and the Diamond and Sail towers cut at y 316 with flat walkable roofs. | `buildings_done.json` |

rage and grian start a tile only once it is in `ground_done.json` (poll it, a minute between checks). Take tiles along the lap first, from the main straight. Each done list starts as `[]`; add `[i, j]` when a tile's pass is finished.

## Rules

- **Room to ride under:** anything over the lap, a road or a path (the start gantry, footbridges, bridges, tunnels, underpasses, a podium over the pit lane) clears a rider on a horse: at least 4 blocks of air, or the real height if more (`WORLD_CONFIG.md`). Check with `bridge column` under each one. Footbridges cross the lap at about x 17251-17331 z 17201 and x 17336-17405 z 16554, and a service bridge at about x 17699 z 18605: give each at least 4 blocks of air over the track.
- **No beacons left:** when done, run `python3 -m bridge beacons X1 Z1 X2 Z2 --clear` over your tiles.
- **Stay in your area:** keep inside the world box (x 16869..18058, z 15866..19219), and touch no other circuit.
- **Plans can be rebuilt bigger:** write every generator in metres through `geo.Frame` (`frame.block`, `frame.y`, `frame.blocks` and `F["scale"]`), never assuming 1 block = 1 m. Widths, heights, offsets and spacing go as metres times the scale.
- Issues and guesses go in `app/builds/f1_issues.md` as `- **Jeddah:** ...`.

## Status

`python3 -m bridge status agent <name> "<three words at most>"` as you go, and `status agent <name>` with no text at the end. Never run `status done`.
