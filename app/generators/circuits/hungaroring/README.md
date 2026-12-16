# Hungaroring, real size: shared notes for every builder

> Craft with Claude · © 2026 Nathan Verrill · github.com/nathanverrill/craft-with-claude · MIT License · Not affiliated with, endorsed by or supported by Anthropic, Microsoft or Mojang.

Read these skills: `real-world-data`, `real-terrain`, `osm-structures`, `aerial-reference` and `f1-circuit-from-map`. Map data is © OpenStreetMap contributors (ODbL); the terrain is from the Tilezen joerd sources (AWS Open Data); the aerial photos are Imagery © Esri, Maxar, Earthstar Geographics and the GIS user community (Esri allows them as a reference for tracing: look at them, never put them in the world as a picture or publish them).

The person gave the go for Hungaroring, and everything is already fetched:

- `app/out/geo/hungaroring.osm.json`: 2,936 map features. Overpass could not be reached, so this came from the OpenStreetMap API's own `map` call in pieces, then the same filter (same format). Only 3 buildings have a height or levels tag: heights are guesses from photos and knowledge.
- `app/out/geo/hungaroring.terrain.json`: ground heights every 4 m over a box a little wider than the area (177 to 307 m above sea level; the lap itself runs 204 to 242 m in the area). Use `bridge.geo.ground_at` for smooth values.
- `app/out/geo/hungaroring.lap.json`: the 2 way ids of the Formula 1 lap, in order from the start of the main straight (out of turn 14). They make a closed loop of 4,372 m (the published lap is 4.381 km). 0.2% short. Way 1333262244 is the main straight to turn 1 (tagged `width` 15), way 231328650 the rest of the lap. The pit lane is way 231417580 (Bokszutca, 1,069 m); the karting tracks (231420545, 231430227) and the little loops at x 15100 z 1650 are not the lap. `hungaroring.lap_points.json` is the same loop as [lat, lon] points.
- `app/out/geo/hungaroring.esri.z18.json`: 99 aerial photos at about 0.4 m a pixel along the lap and pit lane. Find them with `bridge.geo.picture_at(index, x=X, z=Z)` and look with the Read tool.

Never fetch more: there is no go for anything else.

## The frame (app/builds/hungaroring/frame.json)

```python
import json
from bridge import geo
F = json.load(open("builds/hungaroring/frame.json"))  # run from app/
frame = geo.Frame(F["lat0"], F["lon0"], F["scale"], F["x0"], F["z0"], F["y0"], F["base"])
x, z = frame.block(lat, lon)
y = frame.y(geo.ground_at(terrain, lat, lon))
```

- 1 block = 1 m (`scale` 1.0). Write every generator in metres through the frame (`frame.block`, `F["scale"]`), never assuming 1 block = 1 m: widths, heights, offsets and spacing are metres times the scale, so a later world can rebuild the circuit bigger by changing `scale`.
- **Every circuit in this world shares one sea level and one height rule:** the sea is y 62, and y = 63 + f(base) + (h − base), with f(a) = 120·(1 − e^(−a/800)). Here base is 176 m (the lowest ground in the area), f = 24, so y = 87 + (metres − 176). The lap runs y 115 (the low end, near turns 5 and 6 at about x 15570 z 2290) to y 153 (the main straight's top); the highest ground in the area is y 218, far under y 300.
- East is +x and north is −z.
- The area is the lap's box plus 300 m on each side: in the world, x 14729..16402, z 1619..3428. That is the HUN plot.
- Within 200 m of the area's edge, the real ground eases to the world's own ground. Outside the area, nothing is touched.
- The start of the main straight is at about 15653 152 3112.

## Tiles

Tiles are 128 × 128 blocks from the world box's north-west corner (x 14729, z 1619): tile (i, j) covers x 14729 + 128i .. +127 and z 1619 + 128j .. +127, so i runs 0..13 and j 0..14. Use `--say "Hungaroring: <pass> tile i,j"`.

The land was never generated. Before reading a tile:
1. `forceload add` it.
2. Wait until `execute if loaded` passes.
3. `forceload remove` it.
4. `save-all flush`.
5. `bridge cube`.

Clear natural ground above the real surface within the area.

## Landmarks

- **The main straight, downhill to turn 1:** from x 15653 y 152 z 3112 north-west down to the turn 1 hairpin at about x 15040 y 140 z 2630, with the T1 stand (bleachers, x 15053 z 2674) on its outside.
- **The pit and paddock complex:** the main building over the pits, mapped as `building=grandstand` named Hungaroring (230979479), x 15273..15505 z 2839..3033, and the paddock building behind it (123905481, x 15289..15541 z 2781..2983); paddock car park 231305725. The pit lane runs beside the main straight. The building's current shape and roof come from the photos.
- **The main grandstands:** the stands facing the pits along the straight: Grid 1, 2 and 3, Podium, Club, Grand Prix 1 and 2, Apex 1 and 2 (bleachers, x 15534..15757 z 3061..3193), plus Pit Exit 1 and 2 (x 15134..15201 z 2752..2801).
- **The bowl:** the lap lies in a valley ringed by grass banks, so most of it can be seen from the hillsides: keep the banks open grass for spectators. The low end of the lap is near x 15570 z 2290; the far, northern part of the lap rises past the old chicane's stands (Chicane 1 to 3, x 15796..15892 z 1967..2052).
- **Inside the lap:** the Hungaroring Kart Center (track 231430227 and building 481768604, x 15570 z 2790), the Groupama driver-training ground (231414067, x 15822 z 2180) and the Silver 5 building (230979485, x 15972..16010 z 2887..2931).
- **Gates and floodlight masts:** the numbered gates (Főbejárat main entrance x 15059 z 2471; gates 2, 3, 6, 7, 7A, 8) and the masts and towers near the pits (x 15112..15477 z 3068..3281) are mapped as nodes.
- **Around:** Mogyoród's farmland, the RING kemping campsite (x 15512 z 2018), the industrial park and the Kerek-tó pond at the north-west (x 14973 z 1766).

## Who does what

| Builder | Zone | Done list |
|---|---|---|
| pearl | Ground everywhere: the bowl's grass banks for spectators, the dry meadows, fields and tree belts of the hills round the valley, the Kerek-tó pond and the campsite. Keep plants out of the track corridor (25 m either side of any `highway=raceway`) and off building footprints. | `ground_done.json` |
| rage | The track corridor: surface (15 m on the straight), kerbs, run-off, gravel, barriers, catch fencing, the pit lane and pit wall, grid, start gantry, marshal posts, and any tunnels under the lap. Use the aerial photos corner by corner. | `track_done.json` |
| keralis | Every building and the landmarks: the pit and paddock complex, the stands along the straight and at turn 1, the kart centre, the driver-training building, the gate buildings and the industrial park at the area's north-west. | `buildings_done.json` |

The track and buildings builders start a tile only once it is in `ground_done.json` (poll it, a minute between checks). Take tiles along the lap first, from the main straight. Each done list starts as `[]`; add `[i, j]` when a tile's pass is in and checked with `compare`.

## Rules

- **Room to ride under:** anything over the lap, a road or a path (the gantry, footbridges, bridges, tunnels, underpasses, a podium over the pit lane) clears a rider on a horse: at least 4 blocks of air, or the real height if more (WORLD_CONFIG.md). Check with `bridge column` under it.
- **No beacons left:** when done, run `python3 -m bridge beacons X1 Z1 X2 Z2 --clear` over your tiles.
- **Stay in your area:** keep inside the world box, and touch no other circuit.
- **Plans can be rebuilt bigger:** write every generator in metres through `geo.Frame` (`frame.block`, `frame.y`, `frame.blocks` / `F["scale"]`), never assuming 1 block = 1 m.

## Status

`python3 -m bridge status agent <name> "<three words at most>"` as you go, and `status agent <name>` with no text at the end. Never run `status done`.
