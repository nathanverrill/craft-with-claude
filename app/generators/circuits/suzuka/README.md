# Suzuka, real size: shared notes for every builder

Read these skills: `real-world-data`, `real-terrain`, `osm-structures`, `aerial-reference` and `f1-circuit-from-map`. Map data is © OpenStreetMap contributors (ODbL); the terrain is from the Tilezen joerd sources; the aerial photos are © Geospatial Information Authority of Japan (国土地理院).

The person gave the go for Suzuka, and everything is already fetched:

- `app/out/geo/suzuka.osm.json`: 2,166 map features.
- `app/out/geo/suzuka.terrain.json`: ground heights every 8 m (−6 to 76 m above sea level). Use `bridge.geo.ground_at` for smooth values.
- `app/out/geo/suzuka.lap.json`: the 40 way ids of the Formula 1 lap, in order from the main straight. They make a closed loop of 5,813 m (the published lap is 5.807 km), and include the crossover bridge (ways 183391630 and 175231434, `layer=1`) where the lap passes over itself at the figure of eight.
- `app/out/geo/suzuka.gsi.z18.json`: 85 aerial photos at about 0.5 m a pixel along the lap and pit lane. Find them with `bridge.geo.picture_at(index, x=X, z=Z)` and look with the Read tool.

Never fetch more: there is no go for anything else.

## The frame (app/builds/suzuka/frame.json)

```python
import json
from bridge import geo
F = json.load(open("builds/suzuka/frame.json"))  # run from app/
frame = geo.Frame(F["lat0"], F["lon0"], F["scale"], F["x0"], F["z0"], F["y0"], F["base"])
```

- 1 block = 1 m.
- **Every circuit in this world shares one sea level and one height rule:** the sea is y 62. Suzuka's base is sea level, so y = 63 + metres above sea.
- East is +x and north is −z.
- The area is the lap's box plus 300 m on each side: in the world, x 44737..47300, z 5435..7084. That is the JPN plot.
- Within 200 m of the area's edge, the real ground eases to the world's own ground. Outside the area, nothing is touched.
- A marker plate floats at y 312 over the plot's centre. Leave it.
- The start of the main straight is at about 46444 108 6005.

## Tiles

Tiles are 128 × 128 blocks from the world box's north-west corner (x 44737, z 5435): tile (i, j) covers x 44737 + 128i .. +127 and z 5435 + 128j .. +127. Use `--say "Suzuka: <pass> tile i,j"`.

The land was never generated. Before reading a tile:
1. `forceload add` it.
2. Wait until `execute if loaded` passes.
3. `forceload remove` it.
4. `save-all flush`.
5. `bridge cube`.

Clear natural ground above the real surface within the area.

## Who does what

| Builder | Zone | Done list |
|---|---|---|
| synn0 | Ground everywhere: terrain shell, water (ponds, streams, the irrigation channels), land cover, and the trees and planted slopes that frame the circuit. Keep plants out of the track corridor (25 m either side of any `highway=raceway`) and off building footprints. | `ground_done.json` |
| rage | The track corridor: surface, kerbs, run-off, gravel, barriers, fencing, pit lane, grid, gantry, marshal posts, the crossover bridge (the lap passes over itself at 130R's approach: build a real bridge with the lower track under it), tunnels and culverts. Use the aerial photos for kerbs and run-off. | `track_done.json` |
| zonex | Every building and the landmarks: the pit building and paddock, the grandstands (the big main straight stand and the stands on the hill at the S Curves and Degner), the Mobility Resort amusement park with its big Ferris wheel by the circuit, and the hotel and other buildings on the map. | `buildings_done.json` |

rage and zonex start a tile only once it is in `ground_done.json` (poll it, a minute between checks). Take tiles along the lap first, from the main straight.

Spa is being finished elsewhere by other builders; don't touch anything outside this area.

## Status

`python3 -m bridge status agent <name> "<three words at most>"` as you go, and `status agent <name>` with no text at the end. Never run `status done`.
