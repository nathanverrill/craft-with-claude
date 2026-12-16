# Lusail International Circuit, real size: shared notes for every builder

Read these skills: `real-world-data`, `real-terrain`, `osm-structures`, `aerial-reference` and `f1-circuit-from-map`. Map data is © OpenStreetMap contributors (ODbL); the terrain is from the Tilezen joerd sources; the aerial photos are Imagery © Esri, Maxar, Earthstar Geographics and the GIS user community (a guide to look at only: never put in the world as a picture, never published).

The person gave the go for Lusail, and everything is already fetched:

- `app/out/geo/lusail.osm.json`: 4,378 map features. Fetched from the OpenStreetMap API (`/map`) because Overpass was down: see the file's `source` key. The lap, the F1 pit entry (1037707300, modified for Formula 1) and the pit lane are mapped, with the karting track and MotoGP extras; the 260 buildings have **no** `height`, no `building:levels` and no names, so the pit building, grandstands and the circuit's other buildings must be sized from photos.
- `app/out/geo/lusail.terrain.json`: ground heights every 4 m (-2 to 24 m above sea level). Use `bridge.geo.ground_at` for smooth values.
- `app/out/geo/lusail.lap.json`: the 2 way ids of the Formula 1 lap, in order from the main straight; `lusail.lap_points.json` is the lap as one closed line of [lat, lon] points. The lap is two ways, 1553605580 (the last corner and the main straight, about 1.26 km) and 152483595 (the rest), both `oneway=yes` in race direction: a closed loop of 5,432 m against the published 5.419 km (+0.2%). It starts at the lap's south tip, the last corner's exit, and runs north-west up the main straight to Turn 1. Left out: the inner link ways 1316236347 and 1316236348 (another layout), the MotoGP long-lap penalty loop and pit entry, and the karting track.
- `app/out/geo/lusail.esri.z18.json`: 83 aerial photos at about 0.54 m a pixel along the lap and pit lane. Find them with `bridge.geo.picture_at(index, x=X, z=Z)` and look with the Read tool. 

Never fetch more: there is no go for anything else.

## The frame (app/builds/lusail/frame.json)

```python
import json
from bridge import geo
F = json.load(open("builds/lusail/frame.json"))  # run from app/
frame = geo.Frame(F["lat0"], F["lon0"], F["scale"], F["x0"], F["z0"], F["y0"], F["base"])
```

- 1 block = 1 m (`scale` 1.0). Write every generator in metres through the frame, so a later world can rebuild Lusail bigger by changing `scale`.
- **Every circuit in this world shares one sea level and one height rule:** the sea is y 62, and y = 63 + f(base) + (h − base), f(a) = 120·(1 − e^(−a/800)). Lusail's lowest ground is 3 m, so f = 0 and y = 63 + (metres − 3). The ground is nearly flat desert, y 63 to about 80. No building height is mapped; the tallest structures are the floodlight masts and the pit building with the main grandstand (guess from photos, well under the limit).
- East is +x and north is −z.
- The area is the lap's box plus 300 m on each side: in the world, x 22261..24116, z 18305..20384. That is the QAT plot.
- Within 200 m of the area's edge, the real ground eases to the world's own ground. Outside the area, nothing is touched.
- A marker plate floats at y 312 over the plot's centre. Leave it.
- The start of the main straight is at about 23139 72 20084.

## Tiles

Tiles are 128 × 128 blocks from the world box's north-west corner (x 22261, z 18305): tile (i, j) covers x 22261 + 128i .. +127 and z 18305 + 128j .. +127, i 0..14, j 0..16 (15 × 17 tiles). Use `--say "Lusail: <pass> tile i,j"`.

The land was never generated. Before reading a tile:
1. `forceload add` it.
2. Wait until `execute if loaded` passes.
3. `forceload remove` it.
4. `save-all flush`.
5. `bridge cube`.

Clear natural ground above the real surface within the area.

## Landmarks

- **The main straight** (about 1.07 km on the published layout): along the west side from the last corner at about x 23139 y 72 z 20084 north-west to Turn 1 at about x 22650 z 19260; the pit lane (196193732) runs beside it, from about x 23045 z 19968 to x 22620 z 19200, with the F1 pit entry (1037707300) leaving the lap before the last corner.
- **The pit building and main grandstand** between the pit lane and the paddock car parks, on the inside of the main straight around x 22800-23000 z 19400-19900 (outlines on the map, no names or heights: size them from photos).
- **The floodlights:** Lusail is a night race under one of the largest permanent floodlight systems in sport, masts all round the lap (not on the map: place from photos).
- **The northern esses and Turn 6-7 complex** at the lap's north tip, about x 23175 z 18605.
- **The fast sweepers on the east side** (Turns 12-14) around x 23500-23700 z 19300-19700, and the long right-hand Turn 16 leading to the last corner.
- **Lusail Sports Arena** (1033837734) at about x 24052 z 20238 in the south-east of the area, and the karting track (1316259420) inside the lap's east side.
- **Tunnels under the lap** (`tunnel=yes`, layer −1): roads at about x 23215 z 20010 and x 22757 z 19093, and a service road at about x 23139 z 18615.

## Who does what

| Builder | Zone | Done list |
|---|---|---|
| zonex | Ground everywhere: the flat Qatari desert as one designed custom biome (sand, sandstone, gravel and the irrigated grass verges and palms around the paddock and car parks). Keep plants out of the track corridor (25 m either side of the lap) and off building footprints. | `ground_done.json` |
| rage | The track corridor: surface, kerbs, the wide asphalt and green artificial-grass run-off, gravel, barriers and catch fencing, the floodlight masts, pit lane and F1 pit entry, grid and start gantry, marshal posts, and the three tunnels under the lap. Use the aerial photos for kerbs and run-off. | `track_done.json` |
| rizzial | Every building and the landmarks: the pit building and main grandstand, the paddock and team buildings, the other grandstands, the karting building and Lusail Sports Arena, all exactly dimensioned from the map outlines and photos. | `buildings_done.json` |

rage and rizzial start a tile only once it is in `ground_done.json` (poll it, a minute between checks). Take tiles along the lap first, from the main straight. Each done list starts as `[]`; add `[i, j]` when a tile's pass is finished.

## Rules

- **Room to ride under:** anything over the lap, a road or a path (the start gantry, footbridges, bridges, tunnels, underpasses, a podium over the pit lane) clears a rider on a horse: at least 4 blocks of air, or the real height if more (`WORLD_CONFIG.md`). Check with `bridge column` under each one. Three roads pass under the lap (about x 23215 z 20010, x 22757 z 19093 and x 23139 z 18615).
- **No beacons left:** when done, run `python3 -m bridge beacons X1 Z1 X2 Z2 --clear` over your tiles.
- **Stay in your area:** keep inside the world box (x 22261..24116, z 18305..20384), and touch no other circuit.
- **Plans can be rebuilt bigger:** write every generator in metres through `geo.Frame` (`frame.block`, `frame.y`, `frame.blocks` and `F["scale"]`), never assuming 1 block = 1 m. Widths, heights, offsets and spacing go as metres times the scale.
- Issues and guesses go in `app/builds/f1_issues.md` as `- **Lusail:** ...`.

## Status

`python3 -m bridge status agent <name> "<three words at most>"` as you go, and `status agent <name>` with no text at the end. Never run `status done`.
