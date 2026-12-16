# Shanghai, real size: shared notes for every builder

Read these skills: `real-world-data`, `real-terrain`, `osm-structures`, `aerial-reference` and `f1-circuit-from-map`, and `WORLD_CONFIG.md`. Map data is © OpenStreetMap contributors (ODbL); the terrain is from the Tilezen joerd sources via AWS Open Data; the aerial photos are Imagery © Esri, Maxar, Earthstar Geographics and the GIS user community (a guide to look at, never put in the world as a picture).

The person gave the go for the Shanghai International Circuit, and everything is already fetched:

- `app/out/geo/shanghai.osm.json`: 1,142 map features, well tagged (names, heights, `min_height`, roof shapes and colours, `building:part` for the pit building, the grandstand and its wings).
- `app/out/geo/shanghai.terrain.json`: ground heights every 4 m (−4 to 14 m above sea level; the delta is flat, so the small dips are mostly canals and noise). Use `bridge.geo.ground_at` for smooth values.
- `app/out/geo/shanghai.lap.json`: the lap is one closed OSM way, 156328670 (`highway=raceway`), 5,465 m (the published lap is 5.451 km, +0.26%). `shanghai.lap_points.json` holds it in race order (clockwise), starting at the exit of T16, the start of the main straight.
- `app/out/geo/shanghai.esri.z18.json`: 68 aerial photos at about 0.5 m a pixel along the lap and the pit lane (`shanghai.path.json`). Find them with `bridge.geo.picture_at(index, x=X, z=Z)` and look with the Read tool.

Never fetch more: there is no go for anything else.

## The frame (app/builds/shanghai/frame.json)

```python
import json
from bridge import geo
F = json.load(open("builds/shanghai/frame.json"))  # run from app/
frame = geo.Frame(F["lat0"], F["lon0"], F["scale"], F["x0"], F["z0"], F["y0"], F["base"])
```

- `scale` is 1.0, so 1 block = 1 m. Write every generator in metres through the frame (`frame.block`, `frame.y`, and widths, heights, offsets and spacing as metres times `F["scale"]`), never assuming 1 block = 1 m. A later world can then rebuild the circuit bigger by changing `scale`.
- **Every circuit in this world shares one sea level and one height rule:** the sea is y 62, and y = 63 + f(base) + (h − base), with f(a) = 120·(1 − e^(−a/800)). Shanghai sits on the Yangtze delta, about 4 m above sea level. Base 0 m (sea level), so y = 63 + metres; the ground is about y 63 to 77.
- East is +x and north is −z.
- The area is the lap's box plus 300 m on each side: in the world, x 39886..41715, z 8386..10065. That is the CHN plot.
- Within 200 m of the area's edge, the real ground eases to the world's own ground. Outside the area, nothing is touched.
- The start of the main straight is at about 41152 66 9495.

## Tiles

Tiles are 128 × 128 blocks from the world box's north-west corner (x 39886, z 8386): tile (i, j) covers x 39886 + 128i .. +127 and z 8386 + 128j .. +127, with i 0..14 and j 0..13. Put each with `--say "Shanghai: <pass> tile i,j"`.

The land was never generated. Before reading a tile:
1. `forceload add` it.
2. Wait until `execute if loaded` passes.
3. `forceload remove` it.
4. `save-all flush`.
5. `bridge cube`.

Clear natural ground above the real surface within the area.

## Landmarks

- **The main straight and the pit building** (west from the T16 exit at about x 41152 z 9495): the straight runs west past the garages (OSM 156328694, 16 m, x 40569..40890 z 9501..9605) and the pit lane (OSM 107371138, x 40418..41125 z 9428..9670).
- **The main grandstand, section A** (OSM 107371135, 35 m, x 40533..40945 z 9482..9706), with its glass and grey `building:part`s (29.75 to 35 m, skillion roof pieces).
- **The two "wing" roofs over the straight** (`man_made=bridge`, layer 1): the west wing at x 40568..40573 z 9586..9593 (OSM 1275055572) and the east wing at x 40886..40890 z 9512..9519 (OSM 1275055573). They are the big curved roofs that bridge the straight from the grandstand to the pit and team buildings, each about 30 to 35 m up. Their outlines in the map are narrow: take the span and the wing shape from the aerial photos. The straight and the pit lane under them keep their real height of air, which is far more than 4 blocks.
- **The 上 shape:** the lap draws the character 上 ("shang", above). Keep it readable from the air: the long back straight on the diagonal (about 1.2 km, from the top of the lap down to the T14 hairpin), the T1 to T2 snail that tightens to the right, the T6 hairpin, and the T11 to T13 complex.
- **The grandstands:** H (OSM 1372223261, x 41264..41457 z 9484..9756) and K (OSM 1372223262, x 41158..41361 z 9560..9825) by the T14 hairpin, with white roof parts (19 and 23.5 m) and the cone-roofed towers (29 and 33 m); the B stands at T1 to T3 (B2: OSM 156341848, x 40213..40317 z 9722..9765); the hill stands by the T6 hairpin (OSM 156974483 and others, about x 40480..40680 z 8600..8840).
- **The paddock** north of the straight: the rows of one-storey glass team buildings (5.5 m, roof colour #B1B7CB) and their footbridges (`bridge=yes` footways, layer 1).
- **Water:** the canals and lakes around the circuit and the paddock gardens.

## Who does what

| Builder | Zone | Done list |
|---|---|---|
| pearl | Ground everywhere: the terrain shell, the canals, lakes and ponds round the circuit, the landscaped paddock gardens, trees and planted banks. Keep plants out of the track corridor (25 m either side of any `highway=raceway`) and off building footprints. | `ground_done.json` |
| rage | The track corridor: the surface, kerbs, the wide asphalt run-off and gravel, barriers, fencing, the pit lane, grid, gantry and marshal posts. Use the aerial photos for kerbs, run-off and paint, corner by corner. | `track_done.json` |
| zonex | Every building and the landmarks: the pit building and paddock, the main grandstand with its two wing roofs over the straight, the H, K, B and hill stands, the team buildings and their footbridges, and the other buildings on the map. | `buildings_done.json` |

Each done list starts as `[]`. Add a tile's `[i, j]` when your pass on it is in. rage and zonex start a tile only once it is in `ground_done.json` (poll it, a minute between checks). Take tiles along the lap first, from the main straight.

## Rules for everyone

- **Room to ride under.** Anything over the lap, a road or a path (the start gantry, footbridges, bridges, tunnels, underpasses, a podium over the pit lane) clears a rider on a horse: at least 4 blocks of air, or the real height if more (`WORLD_CONFIG.md`, "Room to ride under"). Check with `bridge column` under each one.
- **No beacons left:** when your tiles are done, run `python3 -m bridge beacons X1 Z1 X2 Z2 --clear` over them.
- **Stay in your area:** keep inside the world box (x 39886..41715, z 8386..10065). The other circuits are elsewhere: touch nothing outside this area.
- **Plans can be rebuilt bigger:** every generator works in metres through `geo.Frame` and `F["scale"]` (see the frame above).
- Anything that goes wrong or is guessed: append `- **Shanghai:** ...` to `app/builds/f1_issues.md` and carry on.

## Status

`python3 -m bridge status agent <name> "<three words at most>"` as you go, and `status agent <name>` with no text at the end. Never run `status done`.
