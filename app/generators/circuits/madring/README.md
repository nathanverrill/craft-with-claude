# Madring (Madrid), real size: shared notes for every builder

Read these skills: `real-world-data`, `real-terrain`, `osm-structures`, `aerial-reference` and `f1-circuit-from-map`. Map data is © OpenStreetMap contributors (ODbL); the terrain is from the Tilezen joerd sources; the aerial photos are Imagery © Esri, Maxar, Earthstar Geographics and the GIS user community (a guide to look at only: never put in the world as a picture, never published).

The person gave the go for Madring, and everything is already fetched:

- `app/out/geo/madring.osm.json`: 11,837 map features. Only part of the lap is mapped as raceway (the Valdebebas loop, a link north of IFEMA, the south-west corner, some pieces on the west streets and the pit lane, way 1552567031); buildings have names and `building:levels` (422 of 1,294) but almost no `height`.
- `app/out/geo/madring.terrain.json`: ground heights every 4 m (637 to 710 m above sea level). Use `bridge.geo.ground_at` for smooth values.
- `app/out/geo/madring.lap.json`: the 17 way ids of the Formula 1 lap, in order from the main straight; `madring.lap_points.json` is the lap as one closed line of [lat, lon] points. They make a closed loop of 5,458 m (the published lap is about 5.47 km). **Part of it is derived, not mapped:** the Valdebebas loop (1366550177), the link north of IFEMA (1366550176), the south-west corner (1366550171) and the west-side raceway pieces are mapped; the joins are real streets (Calle de Ribera del Sena, Calle de Francisco Umbral, the two one-way tunnels under the M-11, 34049751 and 827423914, and IFEMA's service roads 1552313288, 1366550173, 140749280 along the east side of the halls). The main straight is not on the map: it is drawn as a straight line about 10 to 15 m south of the mapped pit lane, from the south-east corner to the south-west corner. The lap runs clockwise as drawn (west along the main straight, north up the west side, round the Valdebebas loop, back south-east past the halls); the direction follows the one-way tunnels and is a guess to confirm with the `formula-1:f1` agent. Check the east side and the straight against the photos before laying track.
- `app/out/geo/madring.esri.z18.json`: 98 aerial photos at about 0.45 m a pixel along the lap and pit lane. Find them with `bridge.geo.picture_at(index, x=X, z=Z)` and look with the Read tool. The photos predate the circuit: the Valdebebas section shows as earthworks, and the IFEMA part shows the streets and car parks the track uses.

Never fetch more: there is no go for anything else.

## The frame (app/builds/madring/frame.json)

```python
import json
from bridge import geo
F = json.load(open("builds/madring/frame.json"))  # run from app/
frame = geo.Frame(F["lat0"], F["lon0"], F["scale"], F["x0"], F["z0"], F["y0"], F["base"])
```

- 1 block = 1 m (`scale` 1.0). Write every generator in metres through the frame, so a later world can rebuild Madring bigger by changing `scale`.
- **Every circuit in this world shares one sea level and one height rule:** the sea is y 62, and y = 63 + f(base) + (h − base), f(a) = 120·(1 − e^(−a/800)). Madring's lowest ground is 644 m, so f = 66 and y = 129 + (metres − 644). The ground runs from y 129 to about y 193; the tallest mapped building (12 storeys, about 36 m, guessed from levels) brings the top to about y 229.
- East is +x and north is −z.
- The area is the lap's box plus 300 m on each side: in the world, x -4805..-3074, z 8920..11339. That is the ESP plot.
- Within 200 m of the area's edge, the real ground eases to the world's own ground. Outside the area, nothing is touched.
- A marker plate floats at y 312 over the plot's centre. Leave it.
- The start of the main straight is at about -3386 164 10874.

## Tiles

Tiles are 128 × 128 blocks from the world box's north-west corner (x -4805, z 8920): tile (i, j) covers x -4805 + 128i .. +127 and z 8920 + 128j .. +127, i 0..13, j 0..18 (14 × 19 tiles). Use `--say "Madring: <pass> tile i,j"`.

The land was never generated. Before reading a tile:
1. `forceload add` it.
2. Wait until `execute if loaded` passes.
3. `forceload remove` it.
4. `save-all flush`.
5. `bridge cube`.

Clear natural ground above the real surface within the area.

## Landmarks

- **La Monumental**, the banked corner: the northern hairpin of the Valdebebas loop, around x -4367 z 9220 (y about 166). Its banking (published about 24%) is not in the map or the terrain: build it banked from photos and published figures, and say so. (Its exact position at the loop's tip is a guess.)
- **The Valdebebas loop** (way 1366550177, 2.19 km): the new permanent section north of the M-11, x -4500..-3950, z 9220..10150, on graded earth beside the Ciudad Real Madrid.
- **The two tunnels under the M-11 motorway:** west one (way 34049751, layer −1) at about x -4401 z 10137, east one (way 827423914) at about x -3994 z 10159. The lap runs under the motorway in both: keep the motorway deck over them with at least 4 blocks of air.
- **IFEMA Madrid** (Trade Fair Madrid, 34050269): the exhibition halls (Pabellón 3 to 14, building=public) fill the middle of the southern part, about x -4300..-3450, z 10300..10900; the North Convention Centre at x -3877 z 10314 and the Palacio Municipal de Congresos at x -3778 z 11291.
- **The pit lane** (way 1552567031): from x -3386 z 10760 (east end, where it turns north) west to x -4175 z 10964, along the south side of the halls. The pit building and paddock are not on the map: place them between the pit lane and the halls from the photos.
- **The main straight:** south of the pit lane, from about x -3386 y 164 z 10874 (the south-east corner) west to the south-west corner (way 1366550171) near x -4036 z 11013.
- **Estadio Alfredo Di Stéfano** and the **Ciudad Real Madrid** training ground (31738407) to the north-east, around x -3579 z 9626 and x -3160 z 9667: seen across the Valdebebas loop.
- **Bosque Metropolitano / Parque de Valdebebas** and the M-11 and M-40 motorways that frame the site; the Madrid-Barcelona railway runs along the west edge (x about -4650).

## Who does what

| Builder | Zone | Done list |
|---|---|---|
| bdubs | Ground everywhere: terrain shell, the graded Valdebebas earthworks, the parks and dry Madrid scrub, street trees and planted verges, and the motorway embankments. Keep plants out of the track corridor (25 m either side of the lap) and off building footprints. | `ground_done.json` |
| keralis | The track corridor: a street circuit on real streets, so the surface, kerbs, concrete walls and catch fencing, run-off, the banked La Monumental, the grid, pit lane and start gantry, marshal posts, the two tunnels under the M-11 and the street furniture moved aside for the race. Use the aerial photos for the street layout. | `track_done.json` |
| zonex | Every building and the landmarks: the IFEMA halls and convention centres, the pit building and paddock, the grandstands (none mapped: place from photos and published plans, and say so), the Alfredo Di Stéfano stadium, and the housing on the map. | `buildings_done.json` |

keralis and zonex start a tile only once it is in `ground_done.json` (poll it, a minute between checks). Take tiles along the lap first, from the main straight. Each done list starts as `[]`; add `[i, j]` when a tile's pass is finished.

## Rules

- **Room to ride under:** anything over the lap, a road or a path (the start gantry, footbridges, bridges, tunnels, underpasses, a podium over the pit lane) clears a rider on a horse: at least 4 blocks of air, or the real height if more (`WORLD_CONFIG.md`). Check with `bridge column` under each one. The lap goes under the M-11 twice (tunnels at about x -4401 z 10137 and x -3994 z 10159).
- **No beacons left:** when done, run `python3 -m bridge beacons X1 Z1 X2 Z2 --clear` over your tiles.
- **Stay in your area:** keep inside the world box (x -4805..-3074, z 8920..11339), and touch no other circuit.
- **Plans can be rebuilt bigger:** write every generator in metres through `geo.Frame` (`frame.block`, `frame.y`, `frame.blocks` and `F["scale"]`), never assuming 1 block = 1 m. Widths, heights, offsets and spacing go as metres times the scale.
- Issues and guesses go in `app/builds/f1_issues.md` as `- **Madring:** ...`.

## Status

`python3 -m bridge status agent <name> "<three words at most>"` as you go, and `status agent <name>` with no text at the end. Never run `status done`.
