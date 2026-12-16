# Circuit Gilles Villeneuve, real size: shared notes for every builder

Read these skills: `real-world-data`, `real-terrain`, `osm-structures`, `aerial-reference` and `f1-circuit-from-map`. Map data is © OpenStreetMap contributors (ODbL); the terrain is from the Tilezen joerd sources (via AWS Open Data); the aerial photos are Imagery © Esri, Maxar, Earthstar Geographics and the GIS user community (Esri World Imagery), a guide to look at only: never put one in the world as a picture or publish it.

The person gave the go for Montréal, and everything is already fetched:

- `app/out/geo/montreal.osm.json`: 5,900 map features (box 45.490..45.522 N, 73.538..73.514 W). Names are good; heights are thin: of 820 buildings only 3 have `height` and 75 `building:levels` (the Biosphère has 62 m). Use photographs and knowledge for the rest.
- `app/out/geo/montreal.terrain.json`: ground heights every 4 m (7 to 43 m above sea level). Use `bridge.geo.ground_at` for smooth values. Water shows as its surface: the river's main channel west of the islands about 7 m, the Seaway to the east about 14 m, the rowing basin about 10 m.
- `app/out/geo/montreal.lap.json`: the one closed way of the Formula 1 lap (136717490, `highway=raceway`, oneway, width 8). It makes a loop of 4,367 m (the published lap is 4.361 km). The pit lane is way 413000959 (827 m, oneway, north to south).
- `app/out/geo/montreal.lap_points.json`: the lap's points in race order, starting at the pit entry by the final chicane.
- `app/out/geo/montreal.esri.z18.json`: 96 aerial photos at about 0.42 m a pixel along the lap and pit lane (`montreal.photo_path.json`, 60 m either side), and `montreal_biosphere.esri.z18.json`: 9 more over the Biosphère. Find them with `bridge.geo.picture_at(index, x=X, z=Z)` and look with the Read tool.

Never fetch more: there is no go for anything else.

## The frame (app/builds/montreal/frame.json)

```python
import json
from bridge import geo
F = json.load(open("builds/montreal/frame.json"))  # run from app/
frame = geo.Frame(F["lat0"], F["lon0"], F["scale"], F["x0"], F["z0"], F["y0"], F["base"])
```

- 1 block = 1 m at `scale` 1.0. Write every generator in metres through the frame (`frame.block`, `frame.y`, sizes times `F["scale"]`), never assuming 1 block = 1 m, so a later world can rebuild the circuit bigger by changing `scale`.
- **Every circuit in this world shares one sea level and one height rule:** the sea is y 62, and y = 63 + f(base) + (h − base) with f(a) = 120·(1 − e^(−a/800)). Montréal's base is 7 m (the St Lawrence's surface in the channel west of the islands, the lowest ground in the area), f(7) = 1, so y = 64 + (metres − 7). **The river sits at y 64, two blocks above the world's sea (y 62):** the St Lawrence here is a river about 7 m above the sea, not the sea, so its water is held at y 64 within the area and eases to the world's own ground in the blend. The Seaway channel east of Notre-Dame is higher, about 14 m (y 71), behind its dyke; the rowing basin about y 66-67 (check the photos: it is held by its own banks). The island's ground is about y 66-67, and Île Sainte-Hélène's hill reaches about 43 m (y 100).
- East is +x and north is −z.
- The area is the lap's box plus 300 m on each side: in the world, x -26409..-24988, z 1327..3924. That is the CAN plot.
- Within 200 m of the area's edge, the real ground eases to the world's own ground. Outside the area, nothing is touched.
- A marker plate floats at y 312 over the plot's centre (-25698, 2625). Leave it.
- The start of the main straight is at about -25405 67 2841.
- The box is long north to south (1,422 × 2,598 blocks): the lap is a thin loop along Île Notre-Dame, and the area reaches north to take in the Biosphère on Île Sainte-Hélène.

## Tiles

Tiles are 128 × 128 blocks from the world box's north-west corner (x -26409, z 1327): tile (i, j) covers x -26409 + 128i .. +127 and z 1327 + 128j .. +127 (12 tiles across by 21 down). Use `--say "Circuit Gilles Villeneuve: <pass> tile i,j"`.

The land was never generated. Before reading a tile:
1. `forceload add` it.
2. Wait until `execute if loaded` passes.
3. `forceload remove` it.
4. `save-all flush`.
5. `bridge cube`.

Clear natural ground above the real surface within the area.

## The lap and the landmarks

The lap runs south down the pit straight (the pit lane is on the east side, by the rowing basin's south end), the Senna S at the south end, then north along the west side of the island past the Expo 67 pavilions to the hairpin (L'Épingle) at the north end, back south along the long Casino straight to the final chicane and the Wall of Champions, and onto the pit straight. The track is 8 m wide in the map; use the photos for the real width, kerbs and run-off. Nearly all of it is at ground y 66-67; the island is flat.

- **Île Notre-Dame and the St Lawrence:** the whole island is the circuit; water all round: the river's channel to the west (y 64), the Seaway to the east (about y 71). Lap north x -25717 z 1706, south x -25327 z 3624, west x -25910 z 2683, east x -25288 z 3593.
- **The Olympic rowing basin (Bassin olympique):** the long straight-sided water that runs north to south through the middle of the island, centre about x -25459 z 2368; the pit straight and paddock lie along its south end (check the photos for which side of each what stands).
- **The final chicane and the Wall of Champions:** the exit wall of the last chicane, the concrete wall with "Bienvenue au Québec" painted on it, about x -25432 z 2923 (OSM way 166808419); the main straight starts at about -25405 67 2841.
- **The pit lane and paddock:** pit lane (way 413000959) centre about x -25338 z 3309; the Paddocks building (way 42229671, a long hangar) about x -25325 z 3208.
- **The Senna S and the hairpin:** the Senna S (turns 1-2) at the south end near x -25327 z 3624; the hairpin (L'Épingle, turn 10) at the north end near x -25717 z 1706.
- **The Casino de Montréal:** the former French and Québec Expo 67 pavilions, about x -25589 z 2684, beside the back straight.
- **The Biosphère:** Buckminster Fuller's geodesic sphere (Expo 67's US pavilion), 62 m high in the map, on Île Sainte-Hélène at about x -26029 z 1726 (ground y 73), so its top is about y 135. Inside the area, about 120 m west of the lap's north end; build its lattice sphere with its own photographs.
- **Expo 67 pavilions and grandstands:** the Pavillon du Canada about x -25856 z 2891; the Pavillon des activités nautiques by the basin; a group of grandstand outlines on Île Sainte-Hélène around x -26234 z 2449 (the map's; check the photos before building them as circuit stands).

## Who does what

| Builder | Zone | Done list |
|---|---|---|
| scar | Ground everywhere: the island's flat ground, the river channel, the Seaway and its dyke, the rowing basin with straight banks, the lagoons and canals of Île Notre-Dame, the Île Sainte-Hélène hill and the parkland trees. Keep plants out of the track corridor (25 m either side of the lap) and off building footprints. | `ground_done.json` |
| rage | The track corridor: surface, kerbs, run-off, concrete walls (Montréal is lined with walls close to the track), catch fencing, the pit lane, grid, gantry, marshal posts, footbridges over the lap (4 blocks of air under each, or the real height), and the Wall of Champions. Use the aerial photos for kerbs and run-off. | `track_done.json` |
| grian | Every building and the landmarks: the pit building and paddock, the grandstands, the Expo 67 pavilions and the Casino, the rowing club and boathouses, and the Biosphère with its own photographs. | `buildings_done.json` |

rage and grian start a tile only once it is in `ground_done.json` (poll it, a minute between checks). Take tiles along the lap first, from the final chicane and the main straight. Each done list starts as `[]`; add `[i, j]` when a tile is finished.

## Rules

- **Room to ride under:** anything over the lap, a road or a path (the gantry, footbridges, bridges, tunnels, underpasses, a podium over the pit lane) clears a rider on a horse: at least 4 blocks of air, or the real height if more (WORLD_CONFIG.md).
- **No beacons left:** when done, run `python3 -m bridge beacons X1 Z1 X2 Z2 --clear` over your tiles.
- **Stay in your area:** keep inside the world box, and touch no other circuit.
- **Plans can be rebuilt bigger:** write every generator in metres through `geo.Frame` (`frame.block`, `frame.y`, `F["scale"]`), never assuming 1 block = 1 m. Widths, heights, offsets and spacing go as metres times the scale.
- Issues go as bullets in `app/builds/f1_issues.md` (`- **Circuit Gilles Villeneuve:** ...`).

## Status

`python3 -m bridge status agent <name> "<three words at most>"` as you go, and `status agent <name>` with no text at the end. Never run `status done`.
