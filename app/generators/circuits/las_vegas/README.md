# Las Vegas Strip Circuit, real size: shared notes for every builder

Read these skills: `real-world-data`, `real-terrain`, `osm-structures`, `aerial-reference` and `f1-circuit-from-map`. Map data is © OpenStreetMap contributors (ODbL); the terrain is from the Tilezen joerd sources (via AWS Open Data); the aerial photos are Imagery © Esri, Maxar, Earthstar Geographics and the GIS user community (Esri World Imagery), a guide to look at only: never put one in the world as a picture or publish it.

The person gave the go for the Las Vegas Strip Circuit, and everything is already fetched:

- `app/out/geo/las_vegas.osm.json`: 9,058 map features. It came from the OpenStreetMap API (`/map`), because Overpass was unreachable (the file's `source` key says so); same format. Of 1,107 buildings, 66 have a `height` and 222 `building:levels`: the big hotels mostly have heights (Wynn 187, Palazzo 196, Cosmopolitan 184, Venetian 145, Bellagio 120, Sphere 112, Eiffel Tower 165).
- `app/out/geo/las_vegas.terrain.json`: ground heights every 4 m. Use `bridge.geo.ground_at` for smooth values.
- `app/out/geo/las_vegas.lap.json`: the lap is mostly public streets, so the map has only the paddock part as `highway=raceway`. The lap was chained from the streets the race uses (`las_vegas.lap.json` lists the 62 ways passed through, some only in part): the paddock straight and turns 1-4 (raceway ways 1456078478, 1456078470, 1456078477, 1456078476, 1223479151, 1456078475), north on Koval Lane, east on Westchester Drive and round the Sphere's east side (service ways 1456078474, 1456078473, 1364789152, seen in the photos as the race road), west on Sands Avenue, south down Las Vegas Boulevard (the Strip), east on Harmon Avenue and back into the paddock. The loop is 6,140 m (the published lap is 6.201 km, 1% short: the street centre lines cut corners the race road takes wider). The pit lane is way 1223479152.
- `app/out/geo/las_vegas.lap_points.json`: the lap's points in race order, from the start of the main straight.
- `app/out/geo/las_vegas.esri.z18.json`: 109 aerial photos at about 0.5 m a pixel along the lap and pit lane (`las_vegas.photo_path.json`), and `las_vegas_sphere_z17.esri.z17.json`: 12 wider photos round the Sphere. Find them with `bridge.geo.picture_at(index, x=X, z=Z)` and look with the Read tool.

Never fetch more: there is no go for anything else.

## The frame (app/builds/las_vegas/frame.json)

```python
import json
from bridge import geo
F = json.load(open("builds/las_vegas/frame.json"))  # run from app/
frame = geo.Frame(F["lat0"], F["lon0"], F["scale"], F["x0"], F["z0"], F["y0"], F["base"])
```

- 1 block = 1 m at `scale` 1.0. Write every generator in metres through the frame (`frame.block`, `frame.y`, sizes times `F["scale"]`), never assuming 1 block = 1 m, so a later world can rebuild the circuit bigger by changing `scale`.
- **Every circuit in this world shares one sea level and one height rule:** the sea is y 62, and y = 63 + f(base) + (h − base) with f(a) = 120·(1 − e^(−a/800)). Las Vegas's base is 626 m (the lowest ground in the area), f(626) = 65, so y = 128 + (metres − 626). The ground runs y 128 to 154 (the Strip is higher on the west); the lap from y 132 to 148. **Seven towers are too tall for the world and are cut** (see below): their roofs go at y 316, flat and walkable, with air at y 317 and 318. Nothing is squashed sideways.
- East is +x and north is −z.
- The area is the lap's box plus 300 m on each side: in the world, x -39432..-37449, z 4195..6734. That is the LVG plot.
- Within 200 m of the area's edge, the real ground eases to the world's own ground. Outside the area, nothing is touched.
- A marker plate floats at y 312 over the plot's centre (-38440, 5464). Leave it.
- The start of the main straight is at about -38089 141 6434.
- The box is 1,984 × 2,540 blocks, long north to south. It reaches west past the lap's 300 m to take in the whole Bellagio.

**Towers cut to y 316** (real height from the map; cut height = 316 − the ground under it):

| Tower | OSM | Where | Real height | Built height | Roof |
|---|---|---|---|---|---|
| The Cosmopolitan, Chelsea Tower | way 27897905 | x -39217 z 6220 | 184 m | 167 | y 316 |
| The Cosmopolitan (Boulevard Tower) | way 134795273 | x -39007 z 6177 | 184 m | 168 | y 316 |
| Unnamed 183 m tower (probably Aria) | way 134930092 | x -39286 z 6514 | 183 m | 167 | y 316 |
| Palazzo Tower | way 30424125 | x -38443 z 4651 | 196 m | 181 | y 316 |
| Elara (and its part, way 1582512320) | relation 5342155 | x -38537 z 6347 | 183 m | 172 | y 316 |
| Unnamed 174 m part (probably Vdara) | way 52175577 | x -39366 z 6261 | 174 m | 166 | y 316 |
| Wynn Las Vegas | way 205501268 | x -38237 z 4362 | 187 m | 183 | y 316 |

Five more top out between y 300 and 316 and are built whole: the Waldorf Astoria (164 m, y 314), parts 134932949 (165 m, y 315) and 114703388 (155 m, y 303), way 134930090 (163 m, y 312), and the Eiffel Tower replica (165 m, y 310). Every other building fits.

## Tiles

Tiles are 128 × 128 blocks from the world box's north-west corner (x -39432, z 4195): tile (i, j) covers x -39432 + 128i .. +127 and z 4195 + 128j .. +127 (16 tiles across by 20 down). Use `--say "Las Vegas Strip Circuit: <pass> tile i,j"`.

The land was never generated. Before reading a tile:
1. `forceload add` it.
2. Wait until `execute if loaded` passes.
3. `forceload remove` it.
4. `save-all flush`.
5. `bridge cube`.

Clear natural ground above the real surface within the area.

## The lap and the landmarks

The lap runs anticlockwise. From the paddock straight (start about x -38089 z 6434, y 141) by the Grand Prix Plaza pit building, turns 1-4 swing round to Koval Lane, which runs north (x about -38098) to Westchester Drive; the lap turns east, sweeps round the Sphere's east side (x -37785 z 5111) and joins Sands Avenue westbound north of it, runs west on Sands to the Strip, turns south down Las Vegas Boulevard for the 1.9 km straight past the Venetian, Caesars Palace, the Bellagio fountains and Paris's Eiffel Tower, turns east on Harmon Avenue past the Cosmopolitan and back south-east into the paddock. The roads are wide boulevards: use the photos for the race road's width, the concrete walls and catch fencing that line it, and where it leaves the road's own lanes.

- **The Sphere:** way 976405284, `height` 112 m, about x -37927 z 4957 (ground y 134), so its top is about y 246: a 157 m wide sphere of LED panels, with the lap curving round its east side. Build it from its photographs.
- **The Strip:** Las Vegas Boulevard, the lap's long straight, lined with the hotels: the Wynn (x -38237 z 4362), the Palazzo and Venetian (Venetian tower x -38548 z 4927), Caesars Palace (x -39146 z 5474), the Horseshoe, the Bellagio (x -39219 z 5861) with its fountain lake on the Strip (Fountains of Bellagio, x -38988 z 5859), Paris with its Eiffel Tower (x -38832 z 5937) and the Cosmopolitan (x -39007 z 6177).
- **The pit building and paddock:** the Grand Prix Plaza (way 1198427833, 19.5 m, 4 levels) on the paddock straight, about x -37903 z 6207; the pit lane (way 1223479152) about x -37959 z 6302. The paddock site (way 233786564) is east of Koval Lane, between Harmon and Rochelle.
- **The cut towers:** see the table above: build each to its real footprint, with a flat walkable roof at y 316.

## Who does what

| Builder | Zone | Done list |
|---|---|---|
| bdubs | Ground everywhere: the flat desert city, the Bellagio fountain lake, the hotels' pools and gardens, the palms, the medians and car parks. Keep plants out of the track corridor (25 m either side of the lap) and off building footprints. | `ground_done.json` |
| rage | The track corridor: the race road over the streets, kerbs, the concrete walls and catch fencing that line it, run-off, the pit lane, grid, gantry, marshal posts, and every footbridge and overpass over the lap on the Strip (4 blocks of air under each, or the real height). | `track_done.json` |
| keralis | Every building and the landmarks: the Strip's hotels and towers (cut ones to the table), the Sphere, the pit building, the paddock, and the city around. | `buildings_done.json` |

Ground goes first: the track and buildings builders start a tile only once it is in `ground_done.json` (poll it, a minute between checks). Take tiles along the lap first, from the main straight. Each done list starts as `[]`; add `[i, j]` when a tile is finished.

## Rules

- **Room to ride under:** anything over the lap, a road or a path (the gantry, footbridges, bridges, tunnels, underpasses, a podium over the pit lane) clears a rider on a horse: at least 4 blocks of air, or the real height if more (WORLD_CONFIG.md).
- **No beacons left:** when done, run `python3 -m bridge beacons X1 Z1 X2 Z2 --clear` over your tiles.
- **Stay in your area:** keep inside the world box, and touch no other circuit.
- **Plans can be rebuilt bigger:** write every generator in metres through `geo.Frame` (`frame.block`, `frame.y`, `F["scale"]`), never assuming 1 block = 1 m. Widths, heights, offsets and spacing go as metres times the scale.
- Issues go as bullets in `app/builds/f1_issues.md` (`- **Las Vegas Strip Circuit:** ...`).

## Status

`python3 -m bridge status agent <name> "<three words at most>"` as you go, and `status agent <name>` with no text at the end. Never run `status done`.
