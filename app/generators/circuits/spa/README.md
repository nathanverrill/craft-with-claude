# Spa-Francorchamps, real size: shared notes for every builder

Read these skills: `real-world-data`, `real-terrain`, `osm-structures` and `f1-circuit-from-map`. Map data is © OpenStreetMap contributors (ODbL); terrain is from the Tilezen joerd sources.

The person gave the go for Spa, and everything is already fetched:

- `app/out/geo/spa.osm.json`: 2,010 map features (`features`: `kind`, `id`, `tags`, `points` or `rings` and `roles`).
- `app/out/geo/spa.terrain.json`: ground heights every 8 m. Use `bridge.geo.ground_at(grid, lat, lon)` for smooth values.
- `app/out/geo/spa.lap.json`: the 30 way ids of the Formula 1 lap, in order from La Source. They chain to a closed loop of 7,003 m (the published lap is 7.004 km).

Never fetch more: there is no go for anything else.

## The frame (app/builds/spa/frame.json)

```python
import json
from bridge import geo
F = json.load(open("builds/spa/frame.json"))  # run from app/
frame = geo.Frame(F["lat0"], F["lon0"], F["scale"], F["x0"], F["z0"], F["y0"], F["base"])
```

- 1 block = 1 m at real height: 342 m above sea level is y 64, so the track runs from about y 86 to y 193.
- East is +x and north is −z.
- The area (`area`, S W N E in degrees) is the lap's box plus 300 m on each side. In the world (`world_box`) that is x 1664..3535, z −1334..1335.
- Within `blend` (200) m of the area's edge, the real ground eases down (smoothstep) to the world's own ground. Outside the area, nothing is touched.
- The start of La Source, at the end of the pit straight, is at about 2236 154 −1004.

## Tiles

Tiles are 128 × 128 blocks, aligned to the world box's north-west corner (x 1664, z −1334). Tile (i, j) covers x 1664 + 128i .. +127 and z −1334 + 128j .. +127. Each tile is its own cube and its own passes, and its builder uses `--say "Spa: <pass> tile i,j"`.

The land here was never generated before Spa. Before reading or building a tile, have its chunks generated: `forceload add` the tile, wait until `execute if loaded` passes, `forceload remove` it, then `save-all flush`. Then read it with `bridge cube` (it reads the saved world). Any natural ground above the real surface must be cleared (air) within the area.

## Who does what (stay in your own zone)

| Builder | Zone | Writes when a tile is done |
|---|---|---|
| scar | The ground everywhere in the area: real terrain shell, water, land cover, trees. Keep trees and plants out of the track corridor (25 m either side of any `highway=raceway`) and out of every building footprint. | `app/builds/spa/ground_done.json`, a list of [i, j] |
| rage | The track corridor: racing surface, kerbs, run-off, gravel, barriers, catch fencing, the pit lane and its walls, the grid, start and finish line, start gantry, marshal posts, and the bridges over the track. Corridor ground is reshaped to hold the track level across its width. | `app/builds/spa/track_done.json` |
| keralis | Every building from the map (`building=*`, `building:part=*`): the pit building, paddock, grandstands (Raidillon, La Source, Blanchimont and the rest), and the town's edge in the area. Building ground is levelled under each footprint. | `app/builds/spa/buildings_done.json` |

rage and keralis start a tile only when it is in `ground_done.json`. Poll that file, and wait a minute between checks. Take tiles along the lap first: La Source, Eau Rouge and Raidillon, then Kemmel, then on round.

## Status

`python3 -m bridge status agent <name> "<three words at most>"` as you go, and `status agent <name>` with no text at the end. Never run `status done`.
