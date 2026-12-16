# Albert Park, real size: shared notes for every builder

Read these skills: `real-world-data`, `real-terrain`, `osm-structures`, `aerial-reference` and `f1-circuit-from-map`, and `WORLD_CONFIG.md`. Map data is © OpenStreetMap contributors (ODbL); the terrain is from the Tilezen joerd sources via AWS Open Data; the aerial photos are Imagery © Esri, Maxar, Earthstar Geographics and the GIS user community (a guide to look at, never put in the world as a picture).

The person gave the go for the Albert Park Circuit, and everything is already fetched:

- `app/out/geo/albert_park.osm.json`: 17,005 map features, well tagged (names, heights for the St Kilda Road towers, sports grounds, the lake and islands).
- `app/out/geo/albert_park.terrain.json`: ground heights every 4 m (about 0 to 17 m along the lap; the source includes some tree tops and has spikes, one at −305 m, so smooth it). Use `bridge.geo.ground_at` for smooth values, and clamp the spikes.
- `app/out/geo/albert_park.lap.json`: the circuit is not drawn on the map (it is a temporary track on the park's roads). The lap was chained from 30 park road ways in race order: Aughtie Drive (the pit straight past the pit building, then north past MSAC and Lakeside Stadium), Albert Road Drive across the north, Lakeside Drive down the east side by the golf course, and Ross Gregory Drive back across the south to Aughtie Drive. 5,261 m against 5.278 km published (−0.3%). Clockwise. `albert_park.lap_points.json` holds it in race order from the start of the pit straight. It was checked against an aerial overview; where the track leaves the road (kerbs, run-off, the pit lane), believe the photos.
- `app/out/geo/albert_park.esri.z18.json`: 123 aerial photos at about 0.47 m a pixel along the lap with 80 m either side, enough for the pit building and pit lane. Find them with `bridge.geo.picture_at(index, x=X, z=Z)` and look with the Read tool. (`albert_park_overview.esri.z16.json` is a coarse overview of the whole park.)

Never fetch more: there is no go for anything else.

## The frame (app/builds/albert_park/frame.json)

```python
import json
from bridge import geo
F = json.load(open("builds/albert_park/frame.json"))  # run from app/
frame = geo.Frame(F["lat0"], F["lon0"], F["scale"], F["x0"], F["z0"], F["y0"], F["base"])
```

- `scale` is 1.0, so 1 block = 1 m. Write every generator in metres through the frame (`frame.block`, `frame.y`, and widths, heights, offsets and spacing as metres times `F["scale"]`), never assuming 1 block = 1 m. A later world can then rebuild the circuit bigger by changing `scale`.
- **Every circuit in this world shares one sea level and one height rule:** the sea is y 62, and y = 63 + f(base) + (h − base), with f(a) = 120·(1 − e^(−a/800)). Base 0 m (sea level), so y = 63 + metres; the park is about y 63 to 80. Port Phillip Bay in the area's south-west corner is sea at y 62. Albert Park Lake is a lake with its own surface (about 1 to 2 m above sea level, so about y 64 to 65): not sea.
- East is +x and north is −z.
- The area is the lap's box plus 300 m on each side: in the world, x 56250..58303, z 33750..36129. That is the AUS plot.
- Within 200 m of the area's edge, the real ground eases to the world's own ground. Outside the area, nothing is touched.
- The start of the main straight is at about 57588 69 35633.

## Tiles

Tiles are 128 × 128 blocks from the world box's north-west corner (x 56250, z 33750): tile (i, j) covers x 56250 + 128i .. +127 and z 33750 + 128j .. +127, with i 0..16 and j 0..18. Put each with `--say "Albert Park: <pass> tile i,j"`.

The land was never generated. Before reading a tile:
1. `forceload add` it.
2. Wait until `execute if loaded` passes.
3. `forceload remove` it.
4. `save-all flush`.
5. `bridge cube`.

Clear natural ground above the real surface within the area.

## Landmarks

- **Albert Park Lake** (OSM 346429, x 56643..57961 z 34132..35744), with Gunn Island and its small islands; the lap runs round it.
- **The pit straight and pit building** on Aughtie Drive at the south-west of the lake (from about x 57588 z 35633, heading north-west). There is no pit lane or pit building on the map: take both from the photos (the long white pit building, the garages, the pit lane between them and the straight).
- **Melbourne Sports and Aquatic Centre** (OSM 15867023, x 56335..56634 z 34389..34865) and **Lakeside Stadium** (OSM 15400771, x 56705..56936 z 34162..34426) along the west and north-west of the lap.
- **The golf course** (OSM 15865886, x 57167..57893 z 33905..35283) inside the east side of the lap along Lakeside Drive.
- **The St Kilda Road towers** along the east edge (up to 86 m: OSM 270556303 at x 58230..58270 z 35910..35950; Kingstoun 77.8 m at x 57942..57980 z 34356..34398). They are the skyline seen across the lake. The Melbourne city centre's skyline is about 2.5 km north, outside the area: not built.
- **Grandstands:** temporary for race week and not on the map. Place them from the photos and from knowledge (the main straight, T1 to T3, the Lauda and Clark corners, and along the lake on the back of the lap), or ask `formula-1:f1`.
- **The trees:** the park's avenues of old trees along the roads and round the lake.

## Who does what

| Builder | Zone | Done list |
|---|---|---|
| scar | Ground everywhere: the terrain shell, the lake (its own surface, not sea) and islands, the bay shore in the south-west, the golf course, the sports fields, and the park's old trees and avenues. Keep plants out of the track corridor (20 m either side of the lap) and off building footprints. | `ground_done.json` |
| rage | The track corridor: the surface, kerbs, the run-off and gravel, the concrete walls and fencing, the pit lane and grid, gantry and marshal posts. The track is mostly the park roads: use the aerial photos for where kerbs and run-off really are. | `track_done.json` |
| grian | Every building and the landmarks: the pit building and paddock, the race-week grandstands, MSAC and Lakeside Stadium, the boathouses and pavilions by the lake, and the St Kilda Road towers along the east edge. | `buildings_done.json` |

Each done list starts as `[]`. Add a tile's `[i, j]` when your pass on it is in. rage and grian start a tile only once it is in `ground_done.json` (poll it, a minute between checks). Take tiles along the lap first, from the main straight.

## Rules for everyone

- **Room to ride under.** Anything over the lap, a road or a path (the start gantry, footbridges, bridges, tunnels, underpasses, a podium over the pit lane) clears a rider on a horse: at least 4 blocks of air, or the real height if more (`WORLD_CONFIG.md`, "Room to ride under"). Check with `bridge column` under each one.
- **No beacons left:** when your tiles are done, run `python3 -m bridge beacons X1 Z1 X2 Z2 --clear` over them.
- **Stay in your area:** keep inside the world box (x 56250..58303, z 33750..36129). The other circuits are elsewhere: touch nothing outside this area.
- **Plans can be rebuilt bigger:** every generator works in metres through `geo.Frame` and `F["scale"]` (see the frame above).
- Anything that goes wrong or is guessed: append `- **Albert Park:** ...` to `app/builds/f1_issues.md` and carry on.

## Status

`python3 -m bridge status agent <name> "<three words at most>"` as you go, and `status agent <name>` with no text at the end. Never run `status done`.


## Corrected stretches (2026-12-15)

The track plan splices corrected stretches into the map's lap (`bridge/reroute.py`): the stretch past the old turns 9-10, where the race runs through the car park east of Aughtie Drive (the map's lap follows Aughtie Drive). Confirmed by the 2026 and 2025 cars and by a race-setup aerial photo from March 2022.

The corrected points are the median path of the cars' fastest laps from OpenF1 (CC BY-NC-SA 4.0), so they are kept out of this repo, in gitignored `app/builds/albert_park/reroute.json`. Without that file the plan builds the map's original route. To recreate it (with the laps cached by openf1.py frame-laps with the sessions in `frame.json` `f1_frame.fitted_from_sessions`):

```
PYTHONPATH=app python3 app/generators/openf1_reroute.py albert_park 1851
```

then rebuild the plan, and to change a world already built, `openf1_reroute.py merge albert_park` and `restore albert_park` (see the script's notes) and the tiles `merge` lists.
