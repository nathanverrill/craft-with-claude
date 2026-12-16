# Istanbul Park, real size: shared notes for every builder

> Craft with Claude · © 2026 Nathan Verrill · github.com/nathanverrill/craft-with-claude · MIT License · Not affiliated with, endorsed by or supported by Anthropic, Microsoft or Mojang.

Read these skills: `real-world-data`, `real-terrain`, `osm-structures`, `aerial-reference` and `f1-circuit-from-map`. Map data is © OpenStreetMap contributors (ODbL); the terrain is from the Tilezen joerd sources (AWS Open Data); the aerial photos are Imagery © Esri, Maxar, Earthstar Geographics and the GIS user community (Esri allows them as a reference for tracing: look at them, never put them in the world as a picture or publish them).

The person gave the go for Istanbul Park, and everything is already fetched:

- `app/out/geo/istanbul_park.osm.json`: 439 map features. Overpass could not be reached, so this came from the OpenStreetMap API's own `map` call in pieces, then the same filter (same format). The map is thin here: 72 buildings, 4 with a height (the two 37 m towers among them); most stands are untagged `leisure=bleachers` outlines.
- `app/out/geo/istanbul_park.terrain.json`: ground heights every 4 m over a box a little wider than the area (104 to 173 m above sea level; the lap itself runs 108 to 151 m in the area). Use `bridge.geo.ground_at` for smooth values.
- `app/out/geo/istanbul_park.lap.json`: the 1 way ids of the Formula 1 lap, in order from the start of the main straight (out of the last corner, turn 14). They make a closed loop of 5,351 m (the published lap is 5.338 km). 0.2% long. The lap is one closed way (179048507); its points in `lap_points.json` are turned to start on the main straight. The pit lane is way 295742111 (910 m); the short-run link (498098083) and the drift pad (498098084) are not the lap. The circuit runs anticlockwise. `istanbul_park.lap_points.json` is the same loop as [lat, lon] points.
- `app/out/geo/istanbul_park.esri.z18.json`: 103 aerial photos at about 0.45 m a pixel along the lap and pit lane. Find them with `bridge.geo.picture_at(index, x=X, z=Z)` and look with the Read tool.

Never fetch more: there is no go for anything else.

## The frame (app/builds/istanbul_park/frame.json)

```python
import json
from bridge import geo
F = json.load(open("builds/istanbul_park/frame.json"))  # run from app/
frame = geo.Frame(F["lat0"], F["lon0"], F["scale"], F["x0"], F["z0"], F["y0"], F["base"])
x, z = frame.block(lat, lon)
y = frame.y(geo.ground_at(terrain, lat, lon))
```

- 1 block = 1 m (`scale` 1.0). Write every generator in metres through the frame (`frame.block`, `F["scale"]`), never assuming 1 block = 1 m: widths, heights, offsets and spacing are metres times the scale, so a later world can rebuild the circuit bigger by changing `scale`.
- **Every circuit in this world shares one sea level and one height rule:** the sea is y 62, and y = 63 + f(base) + (h − base), with f(a) = 120·(1 − e^(−a/800)). Here base is 103 m (the lowest ground in the area), f = 14, so y = 77 + (metres − 103). The lap runs y 82 (the bottom of turn 9, x 16837 z 7922) to y 125 (the top of turn 3, x 17294 z 8544); the tallest structure (the 37 m towers) tops out near y 140, far under y 300.
- East is +x and north is −z.
- The area is the lap's box plus 300 m on each side: in the world, x 15749..17822, z 7456..9341. That is the TUR plot.
- Within 200 m of the area's edge, the real ground eases to the world's own ground. Outside the area, nothing is touched.
- The start of the main straight is at about 16363 102 8998.

## Tiles

Tiles are 128 × 128 blocks from the world box's north-west corner (x 15749, z 7456): tile (i, j) covers x 15749 + 128i .. +127 and z 7456 + 128j .. +127, so i runs 0..16 and j 0..14. Use `--say "Istanbul Park: <pass> tile i,j"`.

The land was never generated. Before reading a tile:
1. `forceload add` it.
2. Wait until `execute if loaded` passes.
3. `forceload remove` it.
4. `save-all flush`.
5. `bridge cube`.

Clear natural ground above the real surface within the area.

## Landmarks

- **Turn 8:** the long four-apex left, about 640 m of continuous turning from about 2.8 km to 3.4 km into the lap: apexes near x 17397 z 8042, x 17494 z 7990, x 17522 z 7906 and x 17408 z 7761, all at about y 114. The circuit's most famous corner: its long, even radius and the stands on its outside (bleachers 1505764616 to 1505764618, x 17366..17530 z 8098..8239, and 1505764627, x 17467..17561 z 7665..7742) are what to get right.
- **Turn 1:** the downhill left at the end of the main straight (x 16820 y 103 z 8897), dropping into the turn 2 right (x 16808 y 92 z 8713); a famous plunge, so check the drop against the terrain.
- **The pit building and its towers:** OSM 295742112 (İstanbul Park), x 16317..16708 z 8806..8976, with two 37 m tall towers (building parts 1505790332 at x 16334..16371 z 8935..8971 and 1505790333 at x 16671..16708 z 8868..8907) at its two ends. Their shape and the bridge or roof between them come from the photos.
- **The main grandstand:** OSM 316361269, x 16340..16733 z 8953..9063, along the main straight opposite the pits, with its large roof (take the shape from the photos); a separate roof (316361271) at x 16747..16852 z 8926..8980.
- **Other stands:** bleachers at the last corners (x 16022..16344 z 8751..9104), at turn 1 to 3 (x 16736..16935 z 8485..8906), at turns 9 and 10 (x 16722..16920 z 7817..8086) and at turn 8 (above).
- **Around:** dry hills of rough grass and scrub; the Göçbeyli Bulvarı road past the north-east, the village streets and houses of Akfırat at the west (x 15934..16512 z 7558..8263), and an animal shelter's buildings at the south-west (x 16432..16710 z 7453..7608).

## Who does what

| Builder | Zone | Done list |
|---|---|---|
| synn0 | Ground everywhere: the dry rolling hills of grass and scrub, the cut banks around the lap, the dips and crests of turns 1, 3 and 9 checked against the terrain, and the trees and planting round the paddock and village. Keep plants out of the track corridor (25 m either side of any `highway=raceway`) and off building footprints. | `ground_done.json` |
| rage | The track corridor: surface, kerbs, the wide asphalt run-off with its coloured bands, gravel, barriers, catch fencing, the pit lane and pit wall, grid, start gantry, marshal posts, and any tunnels or bridges at the lap. Use the aerial photos corner by corner, turn 8 first after the straight. | `track_done.json` |
| zonex | Every building and the landmarks: the pit building with its two 37 m towers, the main grandstand and its roof, the stands at turn 1 and turn 8, the paddock buildings, and the village houses and shelter buildings at the area's west. | `buildings_done.json` |

The track and buildings builders start a tile only once it is in `ground_done.json` (poll it, a minute between checks). Take tiles along the lap first, from the main straight. Each done list starts as `[]`; add `[i, j]` when a tile's pass is in and checked with `compare`.

## Rules

- **Room to ride under:** anything over the lap, a road or a path (the gantry, footbridges, bridges, tunnels, underpasses, a podium over the pit lane) clears a rider on a horse: at least 4 blocks of air, or the real height if more (WORLD_CONFIG.md). Check with `bridge column` under it.
- **No beacons left:** when done, run `python3 -m bridge beacons X1 Z1 X2 Z2 --clear` over your tiles.
- **Stay in your area:** keep inside the world box, and touch no other circuit.
- **Plans can be rebuilt bigger:** write every generator in metres through `geo.Frame` (`frame.block`, `frame.y`, `frame.blocks` / `F["scale"]`), never assuming 1 block = 1 m.

## Status

`python3 -m bridge status agent <name> "<three words at most>"` as you go, and `status agent <name>` with no text at the end. Never run `status done`.
