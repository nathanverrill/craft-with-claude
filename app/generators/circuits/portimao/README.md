# Algarve International Circuit, real size: shared notes for every builder

> Craft with Claude · © 2026 Nathan Verrill · github.com/nathanverrill/craft-with-claude · MIT License · Not affiliated with, endorsed by or supported by Anthropic, Microsoft or Mojang.

Read these skills: `real-world-data`, `real-terrain`, `osm-structures`, `aerial-reference` and `f1-circuit-from-map`. Map data is © OpenStreetMap contributors (ODbL); the terrain is from the Tilezen joerd sources (AWS Open Data); the aerial photos are Imagery © Esri, Maxar, Earthstar Geographics and the GIS user community (Esri allows them as a reference for tracing: look at them, never put them in the world as a picture or publish them).

The person gave the go for Algarve International Circuit, and everything is already fetched:

- `app/out/geo/portimao.osm.json`: 1,062 map features. Overpass could not be reached, so this came from the OpenStreetMap API's own `map` call in pieces, then the same filter (same format). Only 1 building has a height or levels tag (Torre VIP, 5 storeys).
- `app/out/geo/portimao.terrain.json`: ground heights every 4 m over a box a little wider than the area (82 to 143 m above sea level; the lap itself runs 94 to 126 m in the area). Use `bridge.geo.ground_at` for smooth values.
- `app/out/geo/portimao.lap.json`: the 34 way ids of the Formula 1 lap, in order from the start of the main straight (out of Curva Galp, turn 15), running north. They make a closed loop of 4,653 m (the published lap is 4.653 km). Exact. The map has two versions of several corners (turns 1 to 3, 6, 7 to 9, 13 and 15): the `access=permissive` ways (39218663, 39218671, 39218672, 39218673, 363133191, 511858146, 511858147) are the shorter variants and are not in the lap; the full Formula 1 layout without them closes at exactly 4,653 m. The map's raceways carry `width` 14 (18 on the main straight). The pit lane is way 157790380 (1,225 m, `width` 5), with its entry 511859459. The karting track at the area's west is not the lap. `portimao.lap_points.json` is the same loop as [lat, lon] points.
- `app/out/geo/portimao.esri.z18.json`: 66 aerial photos at about 0.48 m a pixel along the lap and pit lane. Find them with `bridge.geo.picture_at(index, x=X, z=Z)` and look with the Read tool.

Never fetch more: there is no go for anything else.

## The frame (app/builds/portimao/frame.json)

```python
import json
from bridge import geo
F = json.load(open("builds/portimao/frame.json"))  # run from app/
frame = geo.Frame(F["lat0"], F["lon0"], F["scale"], F["x0"], F["z0"], F["y0"], F["base"])
x, z = frame.block(lat, lon)
y = frame.y(geo.ground_at(terrain, lat, lon))
```

- 1 block = 1 m (`scale` 1.0). Write every generator in metres through the frame (`frame.block`, `F["scale"]`), never assuming 1 block = 1 m: widths, heights, offsets and spacing are metres times the scale, so a later world can rebuild the circuit bigger by changing `scale`.
- **Every circuit in this world shares one sea level and one height rule:** the sea is y 62, and y = 63 + f(base) + (h − base), with f(a) = 120·(1 − e^(−a/800)). Here base is 82 m (the lowest ground in the area), f = 12, so y = 75 + (metres − 82). The lap runs y 87 (the bottom of the main straight) to y 119 (Curva Portimão, turn 11); the highest ground is y 136, far under y 300. The circuit is known as a rollercoaster: the crests and drops are the point, so check them against the terrain.
- East is +x and north is −z.
- The area is the lap's box plus 300 m on each side: in the world, x -9476..-8195, z 12723..14480. That is the POR plot.
- Within 200 m of the area's edge, the real ground eases to the world's own ground. Outside the area, nothing is touched.
- The start of the main straight is at about -8859 89 14141.

## Tiles

Tiles are 128 × 128 blocks from the world box's north-west corner (x -9476, z 12723): tile (i, j) covers x -9476 + 128i .. +127 and z 12723 + 128j .. +127, so i runs 0..10 and j 0..13. Use `--say "Algarve International Circuit: <pass> tile i,j"`.

The land was never generated. Before reading a tile:
1. `forceload add` it.
2. Wait until `execute if loaded` passes.
3. `forceload remove` it.
4. `save-all flush`.
5. `bridge cube`.

Clear natural ground above the real surface within the area.

## Landmarks

- **The main straight and turn 1:** north from Curva Galp (x -8766 y 96 z 14180) past the pits, over the crest, then down into the fast right of turn 1 (x -9176 y 92 z 13124) with the MEO and Millenium BCP stands (x -9246..-8977 z 12949..13388) on its outside.
- **Turns 3 to 5:** Curva Lagos (turn 4, x -8911..-8893 z 13052..13095) and the long run south to the turn 5 hairpin (x -8836 y 96 z 13712), beside the Torre VIP.
- **The Torre VIP:** the five-storey VIP tower (157736297, x -8881..-8834 z 13466..13513, ground y 110) inside the lap, over Curva da Torre VIP (turn 6).
- **The rollercoaster: turns 8 to 11:** Curva Samsung (turn 9, x -8824..-8774 z 13168..13192), the blind crest into Curva Craig Jones (turn 10, x -8732..-8672 y 104 z 13482..13558) and up to Curva Portimão (turn 11, x -8551..-8495 y 118 z 13619..13735), the lap's highest point, then the plunge to turn 12.
- **Curva Sagres and Curva Galp:** the long right of Sagres (turn 14, x -8599..-8512 z 13881..14007) and the downhill Galp (turn 15, x -8859..-8642 z 14136..14180) onto the straight, ringed by the Sagres, Solverde and Galp Energia stands (x -8886..-8421 z 13895..14269).
- **The pits and main grandstand:** the pit building (`Boxes`, 38167081, x -9065..-8942 z 13413..13770) between the pit lane (x -9155..-8601) and the paddock; the main grandstand (Bancada Principal, roof 38166697, x -9136..-9007 z 13425..13792) opposite; the paddock stand (x -8871..-8819 z 14039..14079) and the FIVE restaurant (x -9040..-9007 z 13796..13844).
- **Other stands:** Bancadas Portimão (F) at turn 11 (x -8638..-8411 z 13522..13657), Samsung (E) at turn 9 (x -8747..-8685 z 13132..13329), Lagos (D) (x -8980..-8833 z 12949..13026).
- **Around:** dry Algarve hills of scrub, cork and olive trees and stone pine; the solar farm at the north (Central Fotovoltaica, x -9111..-8702 z 12660..12966, partly outside the area) and the KIA unit at the west (x -9505..-9383 z 13575..13725).

## Who does what

| Builder | Zone | Done list |
|---|---|---|
| scar | Ground everywhere: the rolling dry hills, the cut banks along the crests and drops, the scrub, stone pines and olive and cork trees of the Algarve, and the streams. Keep plants out of the track corridor (25 m either side of any `highway=raceway`) and off building footprints. | `ground_done.json` |
| rage | The track corridor: surface (14 m, 18 m on the straight), the red-and-white kerbs and the wide striped asphalt run-off from the photos, gravel, barriers, catch fencing, the pit lane and pit wall, grid, start gantry, marshal posts, and any tunnels under the lap. Use the aerial photos corner by corner. | `track_done.json` |
| zonex | Every building and the landmarks: the pit building and paddock, the Torre VIP, the main grandstand and its roof, the lettered stands A to I round the lap, the restaurant and service buildings, and the KIA unit. | `buildings_done.json` |

The track and buildings builders start a tile only once it is in `ground_done.json` (poll it, a minute between checks). Take tiles along the lap first, from the main straight. Each done list starts as `[]`; add `[i, j]` when a tile's pass is in and checked with `compare`.

## Rules

- **Room to ride under:** anything over the lap, a road or a path (the gantry, footbridges, bridges, tunnels, underpasses, a podium over the pit lane) clears a rider on a horse: at least 4 blocks of air, or the real height if more (WORLD_CONFIG.md). Check with `bridge column` under it.
- **No beacons left:** when done, run `python3 -m bridge beacons X1 Z1 X2 Z2 --clear` over your tiles.
- **Stay in your area:** keep inside the world box, and touch no other circuit.
- **Plans can be rebuilt bigger:** write every generator in metres through `geo.Frame` (`frame.block`, `frame.y`, `frame.blocks` / `F["scale"]`), never assuming 1 block = 1 m.

## Status

`python3 -m bridge status agent <name> "<three words at most>"` as you go, and `status agent <name>` with no text at the end. Never run `status done`.
