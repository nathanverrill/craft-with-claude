# Marina Bay, real size: shared notes for every builder

Read these skills: `real-world-data`, `real-terrain`, `osm-structures`, `aerial-reference` and `f1-circuit-from-map`, and `WORLD_CONFIG.md`. Map data is © OpenStreetMap contributors (ODbL); the terrain is from the Tilezen joerd sources via AWS Open Data; the aerial photos are Imagery © Esri, Maxar, Earthstar Geographics and the GIS user community (a guide to look at, never put in the world as a picture).

The person gave the go for the Marina Bay Street Circuit, and everything is already fetched:

- `app/out/geo/marina_bay.osm.json`: 14,026 map features, well tagged (names, heights for most towers, `building:part`s).
- `app/out/geo/marina_bay.terrain.json`: ground heights every 4 m. **Do not trust them here:** they read −46 to 44 m along a flat lap and spike to −668 m. The source picks up towers and noise over the city. Marina Centre and the Marina Bay shore are reclaimed land about 3 to 5 m above sea level, and the Civic District is about 5 to 10 m. Model the ground as that (flat, with gentle rises, about y 66 to 73), not from the data, and record what you used.
- `app/out/geo/marina_bay.lap.json`: the lap's 105 OSM way ids in race order. It is a street circuit, and only the pit straight is mapped as `highway=raceway`, so the lap was chained from the streets: the pit straight by the Flyer (686335807), Republic Boulevard, Raffles Boulevard, Nicoll Highway, Stamford Road, St Andrew's Road, Connaught Drive, Fullerton Road over Anderson Bridge (mapped as a footway, 475215022, 480247943, 29377119), Esplanade Drive over the Esplanade Bridge, Raffles Avenue and the raceway link (303311924, 686335806) back to the pit straight. 5,042 m against 4.940 km published (+2.1%: dual carriageways and junction centre lines). Anticlockwise. `marina_bay.lap_points.json` holds it in race order from the start of the pit straight.
- `app/out/geo/marina_bay.esri.z18.json`: 58 aerial photos at about 0.6 m a pixel along the lap and the pit lane (`marina_bay.path.json`). Find them with `bridge.geo.picture_at(index, x=X, z=Z)` and look with the Read tool. Believe the photos over the chained centre line for where the track really runs at junctions.

Never fetch more: there is no go for anything else.

## The frame (app/builds/marina_bay/frame.json)

```python
import json
from bridge import geo
F = json.load(open("builds/marina_bay/frame.json"))  # run from app/
frame = geo.Frame(F["lat0"], F["lon0"], F["scale"], F["x0"], F["z0"], F["y0"], F["base"])
```

- `scale` is 1.0, so 1 block = 1 m. Write every generator in metres through the frame (`frame.block`, `frame.y`, and widths, heights, offsets and spacing as metres times `F["scale"]`), never assuming 1 block = 1 m. A later world can then rebuild the circuit bigger by changing `scale`.
- **Every circuit in this world shares one sea level and one height rule:** the sea is y 62, and y = 63 + f(base) + (h − base), with f(a) = 120·(1 − e^(−a/800)). Base 0 m (sea level), so y = 63 + metres. **The bay is sea: water at y 62**, with Marina Bay, the Singapore River mouth and the water off the Flyer and Gardens all at y 62.
- East is +x and north is −z.
- The area is the lap's box plus 300 m on each side: in the world, x 40059..42106, z 20578..22363. That is the SIN plot.
- Within 200 m of the area's edge, the real ground eases to the world's own ground. Outside the area, nothing is touched.
- The start of the main straight is at about 41626 66 21561.

## Tiles

Tiles are 128 × 128 blocks from the world box's north-west corner (x 40059, z 20578): tile (i, j) covers x 40059 + 128i .. +127 and z 20578 + 128j .. +127, with i 0..15 and j 0..13. Put each with `--say "Marina Bay: <pass> tile i,j"`.

The land was never generated. Before reading a tile:
1. `forceload add` it.
2. Wait until `execute if loaded` passes.
3. `forceload remove` it.
4. `save-all flush`.
5. `bridge cube`.

Clear natural ground above the real surface within the area.

## Landmarks

- **The pit straight and pit lane** run north beside the Singapore Flyer (OSM 686335807, x 41626..41806 z 20913..21566; pit lane OSM 100484287, x 41626..41793 z 20913..21561). The pit building lies between the two.
- **The Singapore Flyer** (OSM 51761904, x 41604..41727 z 21429..21533): the observation wheel, 165 m to its top (about y 230; the map has no height for it). Build it from photos, at its real size.
- **Marina Bay Sands:** the three hotel towers (193 m, top about y 260; Tower 1 x 41292..41369 z 22194..22272, Tower 2 x 41351..41423 z 22092..22169, Tower 3 x 41396..41441 z 22003..22061) carrying the SkyPark across their tops (OSM 116800998, 207 m to its top, x 41290..41450 z 21956..22275, with its cantilever to the north), and the Shoppes and the lotus-shaped ArtScience Museum along the water (OSM 2298319, x 40994..41380 z 21838..22327). The area was widened south to take them in.
- **Floodlights for the night race:** the lap is lit all the way round by lines of tall light poles on both sides (photos show their places). They are part of the track pass.
- **The Civic District:** the Padang beside St Andrew's Road, the Esplanade theatres (the two spiky domes by the Esplanade Bridge), the Fullerton Hotel and Anderson Bridge, the Merlion at the river mouth.
- **The Raffles Place towers** at the west edge (x 40160..40470 z 21890..22400): see "The towers too tall for the world" below.

## The towers too tall for the world

The world's top is y 319. With the ground at about y 67, a building taller than about 251 m does not fit. These are the towers in the map that do not fit, all at Raffles Place on the area's west edge:

- One Raffles Place Tower 1 (OSM part 325793773, 283 m, x 40296..40341 z 21988..22029): about y 350.
- An unnamed tower of parts 407705516..407705571 and 463857990..463857992 (263 to 283 m, x 40276..40323 z 22174..22220): about y 350.
- An unnamed tower of parts 335167786..335167826 and 1566728320..1566728335 (255 to 280 m, x 40198..40243 z 21897..21943): about y 347.
- An unnamed tower, OSM 1157548672 (280 m, x 40168..40226 z 22061..22136): about y 347.

**What to do now:** build these to **y 318 at most**, and leave their tops undecided. Write down each tower you cut, and at what height, in `buildings_done.json`'s notes or in `app/builds/f1_issues.md`. Whether they are capped there, or the world's height limit is raised by a datapack, is the person's decision. Never squash anything sideways to make room: x and z stay at the frame's scale. Everything else here fits: Marina Bay Sands is about y 260 and the Flyer about y 230.

## Who does what

| Builder | Zone | Done list |
|---|---|---|
| synn0 | Ground everywhere: the flat reclaimed ground (not the terrain file, see above), the bay and river at y 62, the waterfront promenades and bridges' ground, the Padang, street trees and the gardens. Keep plants out of the track corridor (15 m either side of the lap, the street circuit's walls) and off building footprints. | `ground_done.json` |
| rage | The track corridor: the street surface, white lines, concrete walls and debris fencing along the whole street circuit, run-off, the pit lane and pit building front, grid, gantry and marshal posts, and the floodlight poles all round the lap. Use the aerial photos at each junction. | `track_done.json` |
| keralis | Every building and the landmarks: the Marina Bay Sands towers and SkyPark, the Shoppes and the ArtScience Museum, the Singapore Flyer, the Esplanade, the Fullerton, the city blocks and towers round the lap. | `buildings_done.json` |

Each done list starts as `[]`. Add a tile's `[i, j]` when your pass on it is in. rage and keralis start a tile only once it is in `ground_done.json` (poll it, a minute between checks). Take tiles along the lap first, from the main straight.

## Rules for everyone

- **Room to ride under.** Anything over the lap, a road or a path (the start gantry, footbridges, bridges, tunnels, underpasses, a podium over the pit lane) clears a rider on a horse: at least 4 blocks of air, or the real height if more (`WORLD_CONFIG.md`, "Room to ride under"). Check with `bridge column` under each one.
- **No beacons left:** when your tiles are done, run `python3 -m bridge beacons X1 Z1 X2 Z2 --clear` over them.
- **Stay in your area:** keep inside the world box (x 40059..42106, z 20578..22363). The other circuits are elsewhere: touch nothing outside this area.
- **Plans can be rebuilt bigger:** every generator works in metres through `geo.Frame` and `F["scale"]` (see the frame above).
- Anything that goes wrong or is guessed: append `- **Marina Bay:** ...` to `app/builds/f1_issues.md` and carry on.

## Status

`python3 -m bridge status agent <name> "<three words at most>"` as you go, and `status agent <name>` with no text at the end. Never run `status done`.


## Towers too tall for the world (decided by the person, 2026-12-12)

The Raffles Place towers (280 to 283 m, about y 347 to 350) and any other building above the world's top are cut shorter. Never squash anything sideways. Each one's roof goes no higher than y 316: a flat roof a person can stand and walk around on, with air at y 317 and 318 and a parapet at most one block high. Keep the tower's real footprint and facade up to that roof, and record each cut tower and its real height in `app/builds/f1_issues.md`.

## Area extended south and east for Gardens by the Bay (2026-12-12)

The person says the Marina Bay Sands towers with the SkyPark across them and the Supertrees are critical. The Supertree Grove sat on the old box's south edge, in the 200 m blend, and the rest of Gardens by the Bay was outside. The world box now reaches to cover all of Gardens by the Bay (Bay South) with room for the blend beyond it (see `frame.json` `world_box`; `area` widened to S 1.2750, E 103.8740). Extra map data for the added strip: `app/out/geo/marina_bay_south.osm.json` (OpenStreetMap API; same format), listed in `frame.json` `extra_osm`. Read it together with `marina_bay.osm.json`. Tiles keep counting from the same north-west corner; the new tiles are the added rows and columns.


## Corrected stretches (2026-12-15)

The track plan splices corrected stretches into the map's lap (`bridge/reroute.py`): the turn 13 hairpin between Fullerton Road and Esplanade Drive (our lap 3440-3580 m) and the junction at 1763-2390 m, where the chained map roads made a boxy detour and a square corner. Confirmed by F1's positions, MultiViewer's outline, bacinger's outline and the FIA's official length (the lap went from 5042 m to 4914 m; FIA 4927 m).

The corrected points are the median path of the cars' fastest laps from OpenF1 (CC BY-NC-SA 4.0), so they are kept out of this repo, in gitignored `app/builds/marina_bay/reroute.json`. Without that file the plan builds the map's original route. To recreate it (with the laps cached by openf1.py frame-laps with the sessions in `frame.json` `f1_frame.fitted_from_sessions`):

```
PYTHONPATH=app python3 app/generators/openf1_reroute.py marina_bay 3500 --from 3440 --to 3580
PYTHONPATH=app python3 app/generators/openf1_reroute.py marina_bay 2160
```

then rebuild the plan, and to change a world already built, `openf1_reroute.py merge marina_bay` and `restore marina_bay` (see the script's notes) and the tiles `merge` lists.
