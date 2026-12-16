# Circuit of the Americas, real size: shared notes for every builder

Read these skills: `real-world-data`, `real-terrain`, `osm-structures`, `aerial-reference` and `f1-circuit-from-map`. Map data is © OpenStreetMap contributors (ODbL); the terrain is from the Tilezen joerd sources (via AWS Open Data); the aerial photos are Imagery © Esri, Maxar, Earthstar Geographics and the GIS user community (Esri World Imagery), a guide to look at only: never put one in the world as a picture or publish it.

The person gave the go for the Circuit of the Americas, and everything is already fetched:

- `app/out/geo/cota.osm.json`: 1,382 map features. It came from the OpenStreetMap API (`/map`), because Overpass was unreachable (the file's `source` key says so); same format. Of 421 buildings, 243 have a `height` (most are small); only 9 are named, and the main grandstand and pit building have no height. The observation tower is node 7911006730 (`height` 76.5).
- `app/out/geo/cota.terrain.json`: ground heights every 4 m. Use `bridge.geo.ground_at` for smooth values.
- `app/out/geo/cota.lap.json`: the 30 way ids of the Formula 1 lap, in order from the main straight (turn 20 to turn 1). They make a closed loop of 5,508 m (the published lap is 5.513 km). The short-course, karting, NASCAR and MotoGP long-lap ways are left out. The pit lane is way 514836373.
- `app/out/geo/cota.lap_points.json`: the lap's points in race order, from the start of the main straight.
- `app/out/geo/cota.esri.z18.json`: 77 aerial photos at about 0.5 m a pixel along the lap and pit lane (`cota.photo_path.json`, 60 m either side). Find them with `bridge.geo.picture_at(index, x=X, z=Z)` and look with the Read tool.

Never fetch more: there is no go for anything else.

## The frame (app/builds/cota/frame.json)

```python
import json
from bridge import geo
F = json.load(open("builds/cota/frame.json"))  # run from app/
frame = geo.Frame(F["lat0"], F["lon0"], F["scale"], F["x0"], F["z0"], F["y0"], F["base"])
```

- 1 block = 1 m at `scale` 1.0. Write every generator in metres through the frame (`frame.block`, `frame.y`, sizes times `F["scale"]`), never assuming 1 block = 1 m, so a later world can rebuild the circuit bigger by changing `scale`.
- **Every circuit in this world shares one sea level and one height rule:** the sea is y 62, and y = 63 + f(base) + (h − base) with f(a) = 120·(1 − e^(−a/800)). COTA's base is 143 m (the lowest ground in the area), f(143) = 20, so y = 83 + (metres − 143). The ground runs y 83 to 134; the lap from y 88 (the bottom of the main straight, by turn 20) to y 123 (turn 1). The observation tower tops out at about y 185.
- East is +x and north is −z.
- The area is the lap's box plus 300 m on each side: in the world, x -34834..-32407, z 8218..9863. That is the USA plot.
- Within 200 m of the area's edge, the real ground eases to the world's own ground. Outside the area, nothing is touched.
- A marker plate floats at y 312 over the plot's centre (-33620, 9040). Leave it.
- The start of the main straight is at about -34515 92 9100.
- The box is 2,428 × 1,646 blocks, long west to east.

## Tiles

Tiles are 128 × 128 blocks from the world box's north-west corner (x -34834, z 8218): tile (i, j) covers x -34834 + 128i .. +127 and z 8218 + 128j .. +127 (19 tiles across by 13 down). Use `--say "Circuit of the Americas: <pass> tile i,j"`.

The land was never generated. Before reading a tile:
1. `forceload add` it.
2. Wait until `execute if loaded` passes.
3. `forceload remove` it.
4. `save-all flush`.
5. `bridge cube`.

Clear natural ground above the real surface within the area.

## The lap and the landmarks

The lap runs anticlockwise. From the main straight (x -34274 z 9289, ground about y 92-96) it climbs steeply to turn 1, a tight left hairpin at the top of the hill (about y 121-123, x -33909 z 9548): about 30 blocks of climb in some 600 m, the circuit's signature. Then the fast esses (turns 3-6) run north-east, turns 7-10 to the far east, the turn 11 hairpin (x -32723 z 8536), the long back straight west (x -33207 z 8641), the stadium section (turns 12-15) past the amphitheatre and the observation tower, turns 16-18 (a long multi-apex right), and turns 19-20 back onto the main straight. Hold the track level across its width; let the ground meet it.

- **The climb to turn 1:** from the main straight's grid (x -34274 z 9289) up to turn 1's apex (x -33909 z 9548, about y 123). Check the heights against the terrain; the run-off at turn 1 is wide and painted (see the photos). A grandstand stands on the hill by turn 1 (way 460658890, about x -33929 z 9641, ground y 130).
- **The observation tower:** the 77 m red tower (node 7911006730, `height` 76.5) at about x -34000 z 9095, ground y 109, so its top is about y 185; a slim column with the canopy of red steel 'veils' sweeping down to the amphitheatre stage. Build it from its photographs.
- **The amphitheatre:** the Germania Insurance Amphitheater (way 847781223) at the tower's foot, about x -34036 z 9049, its lawn facing the stage.
- **The pit building, paddock and main grandstand:** pit garages (way 376713391) about x -34307 z 9206, pit lane (way 514836373), the Paddock (way 847737828) about x -34236 z 9173, and the main grandstand opposite (way 460658889) about x -34360 z 9255.
- **The stadium-section grandstands:** Turn 15 grandstands (way 460658892) about x -34000 z 8927 and more stands around turns 12-15 (ways 460658891, 998801547, 998801549, 1183793500, 460683347).
- **Ponds:** Jenkins and White Pond (way 121636698) north of the back straight, about x -33970 z 8398 (ground y 88), and smaller ponds in the infield and west of the paddock.

## Who does what

| Builder | Zone | Done list |
|---|---|---|
| bdubs | Ground everywhere: Texas grassland and scrub, the hill at turn 1, the ponds and their dam, live oaks and cedar along the edges, car parks. Keep plants out of the track corridor (25 m either side of the lap) and off building footprints. | `ground_done.json` |
| rage | The track corridor: surface, kerbs, the wide painted run-off (COTA's red, white and blue bands; check the photos), gravel, barriers, catch fencing, the pit lane, grid, gantry, marshal posts, and the footbridges over the lap (4 blocks of air under each, or the real height). | `track_done.json` |
| zonex | Every building and the landmarks: the observation tower and amphitheatre, the pit building and paddock, the main grandstand and the stadium-section stands, the media and medical buildings, the hill grandstand at turn 1. | `buildings_done.json` |

Ground goes first: the track and buildings builders start a tile only once it is in `ground_done.json` (poll it, a minute between checks). Take tiles along the lap first, from the main straight. Each done list starts as `[]`; add `[i, j]` when a tile is finished.

## Rules

- **Room to ride under:** anything over the lap, a road or a path (the gantry, footbridges, bridges, tunnels, underpasses, a podium over the pit lane) clears a rider on a horse: at least 4 blocks of air, or the real height if more (WORLD_CONFIG.md).
- **No beacons left:** when done, run `python3 -m bridge beacons X1 Z1 X2 Z2 --clear` over your tiles.
- **Stay in your area:** keep inside the world box, and touch no other circuit.
- **Plans can be rebuilt bigger:** write every generator in metres through `geo.Frame` (`frame.block`, `frame.y`, `F["scale"]`), never assuming 1 block = 1 m. Widths, heights, offsets and spacing go as metres times the scale.
- Issues go as bullets in `app/builds/f1_issues.md` (`- **Circuit of the Americas:** ...`).

## Status

`python3 -m bridge status agent <name> "<three words at most>"` as you go, and `status agent <name>` with no text at the end. Never run `status done`.
