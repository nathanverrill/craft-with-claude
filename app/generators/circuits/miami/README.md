# Miami International Autodrome, real size: shared notes for every builder

Read these skills: `real-world-data`, `real-terrain`, `osm-structures`, `aerial-reference` and `f1-circuit-from-map`. Map data is © OpenStreetMap contributors (ODbL); the terrain is from the Tilezen joerd sources (via AWS Open Data); the aerial photos are Imagery © Esri, Maxar, Earthstar Geographics and the GIS user community (Esri World Imagery), a guide to look at only: never put one in the world as a picture or publish it.

The person gave the go for the Miami International Autodrome, and everything is already fetched:

- `app/out/geo/miami.osm.json`: 4,045 map features. It came from the OpenStreetMap API (`/map`), because Overpass was unreachable (the file's `source` key says so); same format. Of 1,683 buildings, 1,646 have a `height` (mostly houses); only 7 are named. Hard Rock Stadium (way 171419981) is mapped as `leisure=stadium`; the tennis centre's courts and stands are mapped. The fake marina is not in the map.
- `app/out/geo/miami.terrain.json`: ground heights every 4 m. Use `bridge.geo.ground_at` for smooth values.
- `app/out/geo/miami.lap.json`: the 7 way ids of the Formula 1 lap, in order from the main straight. They make a closed loop of 5,416 m (the published lap is 5.412 km). Two short cut-throughs that share ends with lap ways (1485454063, 1485453201, other layouts) and the alternative 672 m back section (1233165737) are left out. The pit lane is way 1017340352.
- `app/out/geo/miami.lap_points.json`: the lap's points in race order, from the start of the main straight.
- `app/out/geo/miami.esri.z18.json`: 64 aerial photos at about 0.54 m a pixel along the lap and pit lane (`miami.photo_path.json`), and `miami_overview_z16.esri.z16.json`: 20 wider photos over the whole area. Find them with `bridge.geo.picture_at(index, x=X, z=Z)` and look with the Read tool.

Never fetch more: there is no go for anything else.

## The frame (app/builds/miami/frame.json)

```python
import json
from bridge import geo
F = json.load(open("builds/miami/frame.json"))  # run from app/
frame = geo.Frame(F["lat0"], F["lon0"], F["scale"], F["x0"], F["z0"], F["y0"], F["base"])
```

- 1 block = 1 m at `scale` 1.0. Write every generator in metres through the frame (`frame.block`, `frame.y`, sizes times `F["scale"]`), never assuming 1 block = 1 m, so a later world can rebuild the circuit bigger by changing `scale`.
- **Every circuit in this world shares one sea level and one height rule:** the sea is y 62, and y = 63 + f(base) + (h − base) with f(a) = 120·(1 − e^(−a/800)). Miami's base is sea level (0 m), f(0) = 0, so y = 63 + metres. The ground is nearly flat: the lap is at y 64-66. The terrain tiles dip to −1 m in water and rise to 24 m (y 87) in places (likely the stadium's bowl in the source data; flatten under the stadium's footprint). The tallest mapped building tops out at about y 78.
- East is +x and north is −z.
- The area is the lap's box plus 300 m on each side: in the world, x -29763..-27660, z 11894..13089. That is the MIA plot.
- Within 200 m of the area's edge, the real ground eases to the world's own ground. Outside the area, nothing is touched.
- A marker plate floats at y 312 over the plot's centre (-28711, 12491). Leave it.
- The start of the main straight is at about -28965 65 12232.
- The box is 2,104 × 1,196 blocks, long west to east.

## Tiles

Tiles are 128 × 128 blocks from the world box's north-west corner (x -29763, z 11894): tile (i, j) covers x -29763 + 128i .. +127 and z 11894 + 128j .. +127 (17 tiles across by 10 down). Use `--say "Miami International Autodrome: <pass> tile i,j"`.

The land was never generated. Before reading a tile:
1. `forceload add` it.
2. Wait until `execute if loaded` passes.
3. `forceload remove` it.
4. `save-all flush`.
5. `bridge cube`.

Clear natural ground above the real surface within the area.

## The lap and the landmarks

The lap runs round Hard Rock Stadium in its car parks: the main straight beside the pit lane on the stadium's north-west side (the lap starts about x -28965 z 12232), the long loop to the west and south (way 1017340351, x -29136 z 12655), the run east along the south side (the back straight past the stadium's south, way 1472684485, x -28075 z 12449), the tight section on the east (check the photos for where it passes under the road ramps), and back along the north. Flat everywhere.

- **Hard Rock Stadium:** way 171419981, about x -28849 z 12529: the football stadium with its canopy roof on four corner masts. The lap runs all round it.
- **The fake marina:** the MIA Marina: a deck with water painted on the ground and yachts standing on it, beside the track in the stadium grounds. It is not in the map: find it in the aerial photos (a pale blue patch at about x -28699 z 12248, near the pit lane's north end, is a candidate to check).
- **The tennis centre:** the Miami Open's courts and the Grandstand Stadium (way 1368495807, about x -29018 z 12771) and Butch Buchholz stadium court (way 1368495808), inside the lap's south-west loop.
- **The pit lane and paddock:** pit lane (way 1017340352) along the main straight, about x -28800 z 12367; the paddock and team buildings are temporary: use the photos.
- **The canal:** a canal runs along the north edge of the site (seen in the overview photos), with houses beyond it.

## Who does what

| Builder | Zone | Done list |
|---|---|---|
| pearl | Ground everywhere: the flat ground, the canal and the lakes, palms and lush planting, the lawns, the painted water of the fake marina. Keep plants out of the track corridor (25 m either side of the lap) and off building footprints. | `ground_done.json` |
| rage | The track corridor: surface, kerbs, run-off, concrete walls and catch fencing, the pit lane, grid, gantry, marshal posts, the overpass and bridges where the lap passes under roads (4 blocks of air, or the real height). | `track_done.json` |
| zonex | Every building and the landmarks: Hard Rock Stadium with its canopy, the tennis centre and its stands, the paddock, the yachts and deck of the fake marina, and the houses around. | `buildings_done.json` |

Ground goes first: the track and buildings builders start a tile only once it is in `ground_done.json` (poll it, a minute between checks). Take tiles along the lap first, from the main straight. Each done list starts as `[]`; add `[i, j]` when a tile is finished.

## Rules

- **Room to ride under:** anything over the lap, a road or a path (the gantry, footbridges, bridges, tunnels, underpasses, a podium over the pit lane) clears a rider on a horse: at least 4 blocks of air, or the real height if more (WORLD_CONFIG.md).
- **No beacons left:** when done, run `python3 -m bridge beacons X1 Z1 X2 Z2 --clear` over your tiles.
- **Stay in your area:** keep inside the world box, and touch no other circuit.
- **Plans can be rebuilt bigger:** write every generator in metres through `geo.Frame` (`frame.block`, `frame.y`, `F["scale"]`), never assuming 1 block = 1 m. Widths, heights, offsets and spacing go as metres times the scale.
- Issues go as bullets in `app/builds/f1_issues.md` (`- **Miami International Autodrome:** ...`).

## Status

`python3 -m bridge status agent <name> "<three words at most>"` as you go, and `status agent <name>` with no text at the end. Never run `status done`.
