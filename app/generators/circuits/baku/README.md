# Baku City Circuit, real size: shared notes for every builder

> Craft with Claude · © 2026 Nathan Verrill · github.com/nathanverrill/craft-with-claude · MIT License · Not affiliated with, endorsed by or supported by Anthropic, Microsoft or Mojang.

Read these skills: `real-world-data`, `real-terrain`, `osm-structures`, `aerial-reference` and `f1-circuit-from-map`. Map data is © OpenStreetMap contributors (ODbL); the terrain is from the Tilezen joerd sources (AWS Open Data); the aerial photos are Imagery © Esri, Maxar, Earthstar Geographics and the GIS user community (Esri allows them as a reference for tracing: look at them, never put them in the world as a picture or publish them).

The person gave the go for Baku City Circuit, and everything is already fetched:

- `app/out/geo/baku.osm.json`: 10,394 map features. Overpass could not be reached, so this came from the OpenStreetMap API's own `map` call in pieces, then the same filter (same format) plus `historic` and `wall` features. The map is rich here: 1,288 buildings in the area, 587 with a height or levels.
- `app/out/geo/baku.terrain.json`: ground heights every 4 m over a box a little wider than the area (the Caspian at −28 to −27 m, up to 76 m on the hill west of the Old City; four samples read −287 to −351 m (bad data in the sea: treat them as −28 m) in the area). Use `bridge.geo.ground_at` for smooth values.
- `app/out/geo/baku.lap.json`: the 50 way ids of the Formula 1 lap, in order from the exit of turn 16 onto Neftchilar Avenue, the start of the 2.2 km flat-out run along the seafront. They make a closed loop of 5,975 m (the published lap is 6.003 km). 0.5% short. A street circuit: the lap is ordinary streets (Neftchilar Avenue's two carriageways, Pushkin, Khagani, Bulbul, Zarifa Aliyeva, Istiglaliyyat and Niyazi streets, the castle section by the Old City) plus short `highway=raceway` links, all from the circuit's own route relation 11266687 (`type=circuit`), whose 43 main members are listed against the race direction and leave seven gaps; the gaps are filled by the relation's seven extra raceway members. The pit lane is way 1513267145 (738 m). The start line (node 13826310746) and finish line (node 13826310747) are different: see the frame. `baku.lap_points.json` is the same loop as [lat, lon] points.
- `app/out/geo/baku.esri.z18.json`: 119 aerial photos at about 0.46 m a pixel along the lap and pit lane. Find them with `bridge.geo.picture_at(index, x=X, z=Z)` and look with the Read tool.

Never fetch more: there is no go for anything else.

## The frame (app/builds/baku/frame.json)

```python
import json
from bridge import geo
F = json.load(open("builds/baku/frame.json"))  # run from app/
frame = geo.Frame(F["lat0"], F["lon0"], F["scale"], F["x0"], F["z0"], F["y0"], F["base"])
x, z = frame.block(lat, lon)
y = frame.y(geo.ground_at(terrain, lat, lon))
```

- 1 block = 1 m (`scale` 1.0). Write every generator in metres through the frame (`frame.block`, `F["scale"]`), never assuming 1 block = 1 m: widths, heights, offsets and spacing are metres times the scale, so a later world can rebuild the circuit bigger by changing `scale`.
- **Every circuit in this world shares one sea level and one height rule:** the sea is y 62, and y = 63 + f(base) + (h − base), with f(a) = 120·(1 − e^(−a/800)). Here base is −28 m, the surface of the Caspian (the lowest ground in the area), f(−28) = −4, so y = 59 + (metres + 28).
- **The Caspian against the world's sea:** water sits one block under ground at its level, as the world's sea (y 62) sits under ground at 0 m (y 63). So the Caspian's top water block is **y 58, 4 blocks below the world's sea at y 62**. The seafront boulevard and the main straight (about −26 to −25 m) are y 61 to 62, level with the world's sea; the lap runs y 61 (the seafront) to y 101 (the top of the climb, turns 13 and 14), and the highest ground is y 163.
- Use the coastline ways (1528410534, 287035247; the Caspian is relation 3987743) for the shore, not the terrain: the terrain reads −27 to −28 m on the low boulevard as well as on the water.
- **At the area's edge** the bay (the south and east of the area) is open to the world. Inside the 200 m blend, hold the Caspian at y 58 behind a low rim of land or a breakwater at y 63 or more wherever the edge crosses water, so it never meets world water at y 62 (water flows down into it otherwise). Contain every source.
- Highest ground plus the tallest building: Crescent City Tower 1 (210 m in the map) stands on ground at y 64, top about y 274, under y 300.
- East is +x and north is −z.
- The area is the lap's box plus 300 m on each side: in the world, x 21807..24464, z 3976..6089. That is the AZE plot.
- Within 200 m of the area's edge, the real ground eases to the world's own ground. Outside the area, nothing is touched.
- The start of the main straight is at about 22489 68 5699.

- The start line is at about 23972 66 4670 and the finish line at about 23870 68 4714 (`start_line` and `finish_line` in the frame): Baku's finish line is before the start line, on the run to turn 1.

## Tiles

Tiles are 128 × 128 blocks from the world box's north-west corner (x 21807, z 3976): tile (i, j) covers x 21807 + 128i .. +127 and z 3976 + 128j .. +127, so i runs 0..20 and j 0..16. Use `--say "Baku City Circuit: <pass> tile i,j"`.

The land was never generated. Before reading a tile:
1. `forceload add` it.
2. Wait until `execute if loaded` passes.
3. `forceload remove` it.
4. `save-all flush`.
5. `bridge cube`.

Clear natural ground above the real surface within the area.

## Landmarks

- **The seafront straight:** Neftchilar Avenue's sea-side carriageway, from turn 16 (x 22434 y 68 z 5787) east past the boulevard, the Fountains Square end and the Government House to turn 1 at Azneft Square (x 24164 y 69 z 4582): about 2.2 km flat out, with the kinks of turns 17 to 20 (x 22698 z 5448, x 22739 z 5305).
- **The castle section:** the narrow climb past the Old City walls, about 4.4 to 4.7 km into the lap (turns 9 to 12): x 22538..22650 y 76..81 z 5050..5100, beside the Gosha Gala double gates (x 22563 z 5096) and the Baku Khans' palace (x 22574..22650 z 5097..5212). The track is at its narrowest here (about 7.6 m, guessed from published accounts): keep the walls hard against it. **The walls themselves are not on the map** (only the Shirvanshahs' palace wall, 299450006): trace them from the photos.
- **The Old City (İçərişəhər):** the Maiden Tower (Qız Qalası, x 22632..22659 z 5379..5395, the tower part 418164347 is 29.5 m), the Palace of the Shirvanshahs on the hill (x 22236..22356 z 5341..5425, ground y 96), the caravanserais (x 22582..22659 z 5279..5463), mosques and stone houses inside the walls.
- **The climb and the drop:** after the castle section the lap climbs to its top (turns 13 and 14, x 22108..22170 y 99..101 z 5196..5395) past the Philharmonic (x 22131..22211 z 5567..5658) and its garden, then drops through turn 15 (x 22122 y 92 z 5634) to turn 16 on the seafront.
- **Azadliq Square, the pits and the Government House:** the pit lane x 23578..24156 z 4480..4838 and the pit building (822375068, x 23872..24132 z 4555..4688); the Government House (Hökumət Evi, 10 storeys, x 23890..24012 z 4484..4587) behind turn 1.
- **The city streets of turns 2 to 8:** Pushkin, Khagani, Bulbul and Zarifa Aliyeva streets (x 22700..24100 z 4280..5300): building-lined, so the track has walls and fences on both sides, no run-off except at the corners' escape roads.
- **The boulevard and the bay:** the Seaside National Park (249016043) along the whole shore, Little Venice's canals (x 22476..22560 z 5860..6032), the Carpet Museum (x 22438..22565 z 6056..6118), the piers, and the Fountains Square (x 22500..22716 z 4761..4946).
- **Towers:** Crescent City Tower 1 (x 24391 z 4574, 210 m) and the Crescent Hotel (x 24458 z 4761, 166 m) at the area's east edge, JW Marriott (84 m) and Hilton (75 m). The Flame Towers stand just outside the area's south-west corner (about x 21719 z 6134), so they are not in the plan.

## Who does what

| Builder | Zone | Done list |
|---|---|---|
| synn0 | Ground everywhere: the bay and its shore from the coastline (water at y 58, held by a rim at the area's edge), the boulevard's gardens, palms and canals, the parks and squares, the hill west of the Old City, and the street trees. Keep plants out of the track corridor (15 m either side of the lap's streets here: a street circuit) and off building footprints. | `ground_done.json` |
| rage | The track corridor: the street surface held level across, kerbs, concrete walls and catch fencing along every street (no gravel), the escape roads, the pit lane and pit wall, grid, start gantry, marshal posts, and the narrow castle section against the walls. Use the aerial photos corner by corner. | `track_done.json` |
| keralis | Every building and the landmarks: the city blocks along the lap's streets, the Government House, the pit building, the Fountains Square, the towers at the east; the Old City inside its walls, with **sausage** (`sausage-facades`) brought in for the Old City walls, the Gosha Gala gates and the Maiden Tower. | `buildings_done.json` |

The track and buildings builders start a tile only once it is in `ground_done.json` (poll it, a minute between checks). Take tiles along the lap first, from the main straight. Each done list starts as `[]`; add `[i, j]` when a tile's pass is in and checked with `compare`.

## Rules

- **Room to ride under:** anything over the lap, a road or a path (the gantry, footbridges, bridges, tunnels, underpasses, a podium over the pit lane) clears a rider on a horse: at least 4 blocks of air, or the real height if more (WORLD_CONFIG.md). Check with `bridge column` under it.
- **No beacons left:** when done, run `python3 -m bridge beacons X1 Z1 X2 Z2 --clear` over your tiles.
- **Stay in your area:** keep inside the world box, and touch no other circuit.
- **Plans can be rebuilt bigger:** write every generator in metres through `geo.Frame` (`frame.block`, `frame.y`, `frame.blocks` / `F["scale"]`), never assuming 1 block = 1 m.

## Status

`python3 -m bridge status agent <name> "<three words at most>"` as you go, and `status agent <name>` with no text at the end. Never run `status done`.

## Area widened for the landmarks (2026-12-12)

The person names the Old City (castle), the Crescent Hotel ("half moon") and the Flame Towers as iconic and wanted. The Flame Towers stood about 65 m outside the old box's south-west corner, and the Crescent Hotel sat 6 m inside its east edge (in the blend band), with the rest of the Crescent development outside. The world box is now x 21423..24850, z 3976..6450 (`frame.json`; the old box is kept as `world_box_before`). The fetched map and terrain data already cover it. The north-west corner moved exactly 3 tiles (384 blocks) west, so every old tile is the same 128 × 128 block of the world, now numbered i+3, j. Done lists and any cached tile numbers must have 3 added to i; the new tiles are the three new columns on the west (i 0-2) and the new columns on the east, and the rows added on the south.
