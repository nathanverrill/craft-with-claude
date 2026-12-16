# Interlagos, real size: shared notes for every builder

Read these skills: `real-world-data`, `real-terrain`, `osm-structures`, `aerial-reference` and `f1-circuit-from-map`. Map data is © OpenStreetMap contributors (ODbL); the terrain is from the Tilezen joerd sources (via AWS Open Data); the aerial photos are Imagery © Esri, Maxar, Earthstar Geographics and the GIS user community (Esri World Imagery), a guide to look at only: never put one in the world as a picture or publish it.

The person gave the go for Interlagos (Autódromo José Carlos Pace), and everything is already fetched:

- `app/out/geo/interlagos.osm.json`: 10,257 map features. It came from the OpenStreetMap API (`/map`), because Overpass was unreachable (the file's `source` key says so); same format. Heights are good: of 8,274 buildings, 7,987 have a `height` (the city around the circuit is densely mapped); 34 are named.
- `app/out/geo/interlagos.terrain.json`: ground heights every 4 m. Use `bridge.geo.ground_at` for smooth values.
- `app/out/geo/interlagos.lap.json`: the 25 way ids of the Formula 1 lap, in order from the main straight (the Arquibancadas curve, turn 15). They make a closed loop of 4,313 m (the published lap is 4.309 km). Corner names come from the map (`raceway:corner_number`). The pit lane is ways 33779109 and 542523199.
- `app/out/geo/interlagos.lap_points.json`: the lap's points in race order, from the start of the main straight.
- `app/out/geo/interlagos.esri.z18.json`: 51 aerial photos at about 0.55 m a pixel along the lap and pit lane (`interlagos.photo_path.json`). Find them with `bridge.geo.picture_at(index, x=X, z=Z)` and look with the Read tool.

Never fetch more: there is no go for anything else.

## The frame (app/builds/interlagos/frame.json)

```python
import json
from bridge import geo
F = json.load(open("builds/interlagos/frame.json"))  # run from app/
frame = geo.Frame(F["lat0"], F["lon0"], F["scale"], F["x0"], F["z0"], F["y0"], F["base"])
```

- 1 block = 1 m at `scale` 1.0. Write every generator in metres through the frame (`frame.block`, `frame.y`, sizes times `F["scale"]`), never assuming 1 block = 1 m, so a later world can rebuild the circuit bigger by changing `scale`.
- **Every circuit in this world shares one sea level and one height rule:** the sea is y 62, and y = 63 + f(base) + (h − base) with f(a) = 120·(1 − e^(−a/800)). Interlagos's base is 724 m (the lowest ground in the area), f(724) = 71, so y = 134 + (metres − 724). The ground runs y 134 to 209; the lap from y 154 (by the lake at Descida do Lago) to y 199 (the Senna S): some 45 blocks of fall and climb, the bowl. The tallest building (a 56 m block north of the circuit) tops out at about y 241.
- East is +x and north is −z.
- The area is the lap's box plus 300 m on each side: in the world, x -21072..-19805, z 32509..34160. That is the BRA plot.
- Within 200 m of the area's edge, the real ground eases to the world's own ground. Outside the area, nothing is touched.
- A marker plate floats at y 312 over the plot's centre (-20438, 33334). Leave it.
- The start of the main straight is at about -20748 196 33131.
- The box is 1,268 × 1,652 blocks, long north to south.

## Tiles

Tiles are 128 × 128 blocks from the world box's north-west corner (x -21072, z 32509): tile (i, j) covers x -21072 + 128i .. +127 and z 32509 + 128j .. +127 (10 tiles across by 13 down). Use `--say "Interlagos: <pass> tile i,j"`.

The land was never generated. Before reading a tile:
1. `forceload add` it.
2. Wait until `execute if loaded` passes.
3. `forceload remove` it.
4. `save-all flush`.
5. `bridge cube`.

Clear natural ground above the real surface within the area.

## The lap and the landmarks

The lap runs anticlockwise. From the main straight (Arquibancadas, x -20766 z 33274, about y 192) it drops into the Senna S (turns 1-2, x -20634 z 33828, y 197) at the south end, through Curva do Sol (x -20317 z 33799), down the Reta Oposta (x -20194 z 33478) to Descida do Lago (turns 4-5, by the lake, x -20123 z 33109, y 161), back through Ferradura (x -20566 z 33401), Laranjinha, Pinheirinho, Bico de Pato (x -20649 z 33017), Mergulho (x -20482 z 33059, y 167) and Junção, then the long climb up Subida dos Boxes (x -20672 z 32915) and Arquibancadas back to the straight. The whole lap sits in a bowl, with the infield lower than the main straight.

- **The bowl:** the main straight and pits on the high western side (y 190s), the infield dropping east to the lake (y 155-160); grandstands line the bank along the main straight (ways 138420844 'M', 138420848, 138550780 around x -20760 z 33300-33400).
- **The Senna S:** turns 1-2 (ways 131439569, 189535473, 807691487) at the south end, about x -20634 z 33828: a steep downhill left-right just after the start.
- **The lakes:** the infield lake (way 138417940, `natural=water`) by Descida do Lago and Junção, about x -20186 z 32928, ground about y 159. The city's big reservoirs (Guarapiranga and Billings) that give Interlagos ('between lakes') its name are outside the area; the Rio Grande runs east of it.
- **The pit building and paddock:** the pit lane (way 33779109) along the main straight on the west side, about x -20525 z 33601; the pit building between it and the paddock (see the photos).
- **The kart track:** the Kartódromo Internacional Ayrton Senna (way 1314540189) inside the circuit's south-east, by the second pit lane (way 542523199).
- **The city around:** dense São Paulo housing all round (heights in the map), Avenida Interlagos along the west side.

## Who does what

| Builder | Zone | Done list |
|---|---|---|
| scar | Ground everywhere: the bowl's banks and slopes, the infield lake, the grass banks under the grandstands, the trees, and the city's ground. Keep plants out of the track corridor (25 m either side of the lap) and off building footprints. | `ground_done.json` |
| bdubs | The track corridor: an old, much-repaired circuit: patched asphalt, kerbs, run-off, gravel, tyre walls and concrete walls, catch fencing, the pit lane, grid, gantry, marshal posts, and the tunnels and bridges over and under the lap (4 blocks of air, or the real height). | `track_done.json` |
| keralis | Every building: the pit building and paddock, the grandstands on the bank, the kart track's buildings, and the dense city around (8,000 buildings with real heights from the map). | `buildings_done.json` |

Ground goes first: the track and buildings builders start a tile only once it is in `ground_done.json` (poll it, a minute between checks). Take tiles along the lap first, from the main straight. Each done list starts as `[]`; add `[i, j]` when a tile is finished.

## Rules

- **Room to ride under:** anything over the lap, a road or a path (the gantry, footbridges, bridges, tunnels, underpasses, a podium over the pit lane) clears a rider on a horse: at least 4 blocks of air, or the real height if more (WORLD_CONFIG.md).
- **No beacons left:** when done, run `python3 -m bridge beacons X1 Z1 X2 Z2 --clear` over your tiles.
- **Stay in your area:** keep inside the world box, and touch no other circuit.
- **Plans can be rebuilt bigger:** write every generator in metres through `geo.Frame` (`frame.block`, `frame.y`, `F["scale"]`), never assuming 1 block = 1 m. Widths, heights, offsets and spacing go as metres times the scale.
- Issues go as bullets in `app/builds/f1_issues.md` (`- **Interlagos:** ...`).

## Status

`python3 -m bridge status agent <name> "<three words at most>"` as you go, and `status agent <name>` with no text at the end. Never run `status done`.
