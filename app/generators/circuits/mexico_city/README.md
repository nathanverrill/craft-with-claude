# Autódromo Hermanos Rodríguez, real size: shared notes for every builder

Read these skills: `real-world-data`, `real-terrain`, `osm-structures`, `aerial-reference` and `f1-circuit-from-map`. Map data is © OpenStreetMap contributors (ODbL); the terrain is from the Tilezen joerd sources (via AWS Open Data); the aerial photos are Imagery © Esri, Maxar, Earthstar Geographics and the GIS user community (Esri World Imagery), a guide to look at only: never put one in the world as a picture or publish it.

The person gave the go for the Autódromo Hermanos Rodríguez, and everything is already fetched:

- `app/out/geo/mexico_city.osm.json`: 8,883 map features. It came from the OpenStreetMap API (`/map`), because Overpass was unreachable (the file's `source` key says so); same format. Of 4,374 buildings only 2 have a `height` and 98 `building:levels`; 1,604 single trees are mapped. Use photographs and knowledge for heights.
- `app/out/geo/mexico_city.terrain.json`: ground heights every 4 m. Use `bridge.geo.ground_at` for smooth values.
- `app/out/geo/mexico_city.lap.json`: the 9 way ids of the circuit relation 16251935 ("Mexican Grand Prix"), in order from the start line (relation node 13826403209). They make a closed loop of 4,317 m (the published lap is 4.304 km), and include the stadium section through the Foro Sol (ways 772755824, 823823141, 823823140, 772755821). The pit lane is ways 638504647 and 772763791. Formula E's variants (ways noted "Part of Formula E circuit") are left out.
- `app/out/geo/mexico_city.lap_points.json`: the lap's points in race order, from the start of the main straight.
- `app/out/geo/mexico_city.esri.z18.json`: 59 aerial photos at about 0.56 m a pixel along the lap and pit lane (`mexico_city.photo_path.json`). Find them with `bridge.geo.picture_at(index, x=X, z=Z)` and look with the Read tool.

Never fetch more: there is no go for anything else.

## The frame (app/builds/mexico_city/frame.json)

```python
import json
from bridge import geo
F = json.load(open("builds/mexico_city/frame.json"))  # run from app/
frame = geo.Frame(F["lat0"], F["lon0"], F["scale"], F["x0"], F["z0"], F["y0"], F["base"])
```

- 1 block = 1 m at `scale` 1.0. Write every generator in metres through the frame (`frame.block`, `frame.y`, sizes times `F["scale"]`), never assuming 1 block = 1 m, so a later world can rebuild the circuit bigger by changing `scale`.
- **Every circuit in this world shares one sea level and one height rule:** the sea is y 62, and y = 63 + f(base) + (h − base) with f(a) = 120·(1 − e^(−a/800)). Mexico City's base is 2,217 m (the lowest ground in the area), f(2217) = 112, so y = 175 + (metres − 2217). The ground runs y 175 to 220. **The lap is in fact nearly flat** (a dry lake bed), but the terrain tiles vary by some 30 m along it (y 180 to 211), most likely from the stands, trees and buildings in the source data. Smooth the ground under the lap and paddock to a gentle surface near y 190-195 rather than following every bump; the tallest building then stays far under y 300.
- East is +x and north is −z.
- The area is the lap's box plus 300 m on each side: in the world, x -37188..-35139, z 13657..15298. That is the MEX plot.
- Within 200 m of the area's edge, the real ground eases to the world's own ground. Outside the area, nothing is touched.
- A marker plate floats at y 312 over the plot's centre (-36163, 14477). Leave it.
- The start of the main straight is at about -36550 194 13988.
- The box is 2,050 × 1,642 blocks.

## Tiles

Tiles are 128 × 128 blocks from the world box's north-west corner (x -37188, z 13657): tile (i, j) covers x -37188 + 128i .. +127 and z 13657 + 128j .. +127 (17 tiles across by 13 down). Use `--say "Autódromo Hermanos Rodríguez: <pass> tile i,j"`.

The land was never generated. Before reading a tile:
1. `forceload add` it.
2. Wait until `execute if loaded` passes.
3. `forceload remove` it.
4. `save-all flush`.
5. `bridge cube`.

Clear natural ground above the real surface within the area.

## The lap and the landmarks

The lap runs clockwise from the start line on the main straight (x -36550 z 13988): the long straight east, turns 1-3 (the braking zone after the longest run to a corner in the calendar), the esses through the middle, the hairpin and the run back west, then the stadium section: the lap leaves the old Peraltada and runs through the Foro Sol's stands, then rejoins the main straight. Hold the track level across its width.

- **The Foro Sol stadium section:** now named Estadio GNP Seguros (way 1315412542), about x -36772 z 14115: the lap runs through the stadium bowl with the grandstands all round and the podium in the middle. Build the stands as a bowl round the track, from photos.
- **The pit building and paddock:** the Paddock building (way 377679570, 3 levels) about x -36568 z 14040; the pit lane (ways 638504647, 772763791) along the main straight, about x -36719 z 13998; grandstands opposite (ways 377679562, 377679571, 736211980).
- **The Peraltada:** the old banked final curve, about where the lap turns into the stadium; only its first part is used now.
- **The Ciudad Deportiva Magdalena Mixhuca:** the sports park the circuit sits in (way 346399050): the baseball stadium Estadio Alfredo Harp Helú (way 827822088, about x -35666 z 14264, with its named stands), the CNAR velodrome (way 377679564, about x -36356 z 14362), the Estadio Jesús Martínez "Palillo" (way 1197776848, about x -36671 z 13826), the gym and pitches, and the park's trees and ponds (e.g. water way 1164917104, about x -36054 z 15167).
- **The Palacio de los Deportes:** the copper-domed arena (relation 20951534) stands just west of the area's edge (about 80 m outside); leave it out or only show its dome edge in the blend.

## Who does what

| Builder | Zone | Done list |
|---|---|---|
| synn0 | Ground everywhere: the flat sports park, smoothed under the lap and paddock (see the height note), the ponds and canals, the park's many trees (1,604 mapped), lawns and car parks. Keep plants out of the track corridor (25 m either side of the lap) and off building footprints. | `ground_done.json` |
| rage | The track corridor: surface, kerbs, run-off, gravel, walls, catch fencing, the pit lane, grid, gantry, marshal posts, the stadium section's track inside the Foro Sol, footbridges and tunnels over and under the lap (4 blocks of air, or the real height). | `track_done.json` |
| zonex | Every building and the landmarks: the Foro Sol (Estadio GNP Seguros) bowl and its stands, the pit building and paddock, the grandstands, the baseball stadium, the velodrome and the other sports buildings. | `buildings_done.json` |

Ground goes first: the track and buildings builders start a tile only once it is in `ground_done.json` (poll it, a minute between checks). Take tiles along the lap first, from the main straight. Each done list starts as `[]`; add `[i, j]` when a tile is finished.

## Rules

- **Room to ride under:** anything over the lap, a road or a path (the gantry, footbridges, bridges, tunnels, underpasses, a podium over the pit lane) clears a rider on a horse: at least 4 blocks of air, or the real height if more (WORLD_CONFIG.md).
- **No beacons left:** when done, run `python3 -m bridge beacons X1 Z1 X2 Z2 --clear` over your tiles.
- **Stay in your area:** keep inside the world box, and touch no other circuit.
- **Plans can be rebuilt bigger:** write every generator in metres through `geo.Frame` (`frame.block`, `frame.y`, `F["scale"]`), never assuming 1 block = 1 m. Widths, heights, offsets and spacing go as metres times the scale.
- Issues go as bullets in `app/builds/f1_issues.md` (`- **Autódromo Hermanos Rodríguez:** ...`).

## Status

`python3 -m bridge status agent <name> "<three words at most>"` as you go, and `status agent <name>` with no text at the end. Never run `status done`.
