# Bahrain International Circuit (Sakhir), real size: shared notes for every builder

Read these skills: `real-world-data`, `real-terrain`, `osm-structures`, `aerial-reference` and `f1-circuit-from-map`. Map data is © OpenStreetMap contributors (ODbL); the terrain is from the Tilezen joerd sources; the aerial photos are Imagery © Esri, Maxar, Earthstar Geographics and the GIS user community (a guide to look at only: never put in the world as a picture, never published).

The person gave the go for Bahrain, and everything is already fetched:

- `app/out/geo/bahrain.osm.json`: 2,764 map features. Fetched from the OpenStreetMap API (`/map`) because Overpass was down: see the file's `source` key. The circuit is mapped in detail (27 raceway ways: the Grand Prix, Outer, Inner and Endurance layouts, the pit lane, drag strip and karting track) and the grandstands are named, but buildings carry no `height` (0 of 261) and only one has `building:levels`.
- `app/out/geo/bahrain.terrain.json`: ground heights every 4 m (-4 to 46 m above sea level; the lowest samples, a few metres below sea level, are desert hollows or data noise). Use `bridge.geo.ground_at` for smooth values.
- `app/out/geo/bahrain.lap.json`: the 3 way ids of the Formula 1 lap, in order from the main straight; `bahrain.lap_points.json` is the lap as one closed line of [lat, lon] points. The lap is the three `Grand Prix Circuit` ways 4818385, 881756729 and 881756728 (all `oneway=yes`, in race direction): a closed loop of 5,426 m against the published 5.412 km (+0.3%). It starts at the south end of the main straight and runs north to Turn 1. Leave out the Outer, Inner and Endurance links and the Paddock and Flat Oval layouts.
- `app/out/geo/bahrain.esri.z18.json`: 63 aerial photos at about 0.54 m a pixel along the lap and pit lane. Find them with `bridge.geo.picture_at(index, x=X, z=Z)` and look with the Read tool. 

Never fetch more: there is no go for anything else.

## The frame (app/builds/bahrain/frame.json)

```python
import json
from bridge import geo
F = json.load(open("builds/bahrain/frame.json"))  # run from app/
frame = geo.Frame(F["lat0"], F["lon0"], F["scale"], F["x0"], F["z0"], F["y0"], F["base"])
```

- 1 block = 1 m (`scale` 1.0). Write every generator in metres through the frame, so a later world can rebuild Bahrain bigger by changing `scale`.
- **Every circuit in this world shares one sea level and one height rule:** the sea is y 62, and y = 63 + f(base) + (h − base), f(a) = 120·(1 − e^(−a/800)). Bahrain's lowest ground is at sea level (samples down to −4 m are taken as 0), so base 0, f = 0 and y = 63 + metres. The ground runs from about y 63 to y 100 (Sakhir's low rise in the south-west of the area). No building has a mapped height: the Sakhir Tower (about 8 storeys, roughly 40 m, a guess from photos) is the tallest, which puts the top near y 145, far under the limit. Treat ground below sea level as dry desert floor, not water.
- East is +x and north is −z.
- The area is the lap's box plus 300 m on each side: in the world, x 21502..22911, z 10073..11878. That is the BHR plot.
- Within 200 m of the area's edge, the real ground eases to the world's own ground. Outside the area, nothing is touched.
- A marker plate floats at y 312 over the plot's centre. Leave it.
- The start of the main straight is at about 21808 72 11310.

## Tiles

Tiles are 128 × 128 blocks from the world box's north-west corner (x 21502, z 10073): tile (i, j) covers x 21502 + 128i .. +127 and z 10073 + 128j .. +127, i 0..11, j 0..14 (12 × 15 tiles). Use `--say "Bahrain: <pass> tile i,j"`.

The land was never generated. Before reading a tile:
1. `forceload add` it.
2. Wait until `execute if loaded` passes.
3. `forceload remove` it.
4. `save-all flush`.
5. `bridge cube`.

Clear natural ground above the real surface within the area.

## Landmarks

- **Turn 1**, the hairpin at the north end of the main straight: about x 21858 z 10373, with the **First Turn Grandstand** (271535967) at x 21803 z 10490.
- **The main straight and pit lane** (pit lane way 187123422, `oneway`, south to north): along x 21800-21830 from z 11300 to z 10560; start of the straight at about x 21808 y 72 z 11310.
- **Sakhir Tower** (187123438), the circuit's VIP tower with its tent-like canopy, at about x 21930 z 10534 between the pit lane and the paddock; height not on the map (guess about 40 m from photos).
- **Main Grandstand** (187123419) at x 21794 z 10876, facing the start and finish; the **Batelco** grandstand (187123414) at x 21964 z 10835.
- **University Grandstands 1-3** (271535984, 271535959, 271535961) around x 21988-22152 z 10345 at the north end; **Victory Grandstands 1-2** (271535964, 271535981) at x 22041 z 11530 and x 21887 z 11612 at the south.
- **The infield** and the run along the lap's long north side (back straight towards Turn 4) to the east tip at about x 22560 z 10560; desert sand, rock and the two small infield ponds on the map.
- **The drag strip** (271528378 and others), parallel to the main straight on its west, with its short tunnel (layer −1) at about x 21970 z 11515.
- **Service tunnels under the lap** at about x 21836 z 10614 and x 22125 z 10665 (`tunnel=yes`, layer −1).
- **Floodlights:** Bahrain is a night race, lit by tall floodlight masts around the lap (not on the map: place from photos).

## Who does what

| Builder | Zone | Done list |
|---|---|---|
| scar | Ground everywhere: the Sakhir desert (sand, sandstone, rock outcrops and the low ridge in the south-west), the irrigated green strips and palms around the paddock, and the infield ponds. Keep plants out of the track corridor (25 m either side of the lap) and off building footprints. | `ground_done.json` |
| rage | The track corridor: surface, red-and-white kerbs, the wide asphalt run-off, gravel, barriers and catch fencing, the floodlight masts, pit lane, grid and start gantry, marshal posts, and the service tunnels under the lap. Use the aerial photos for kerbs and run-off. | `track_done.json` |
| keralis | Every building and the landmarks: the Sakhir Tower, the pit building and paddock, the named grandstands (Main, Batelco, First Turn, University, Victory), the car parks and the other buildings on the map. | `buildings_done.json` |

rage and keralis start a tile only once it is in `ground_done.json` (poll it, a minute between checks). Take tiles along the lap first, from the main straight. Each done list starts as `[]`; add `[i, j]` when a tile's pass is finished.

## Rules

- **Room to ride under:** anything over the lap, a road or a path (the start gantry, footbridges, bridges, tunnels, underpasses, a podium over the pit lane) clears a rider on a horse: at least 4 blocks of air, or the real height if more (`WORLD_CONFIG.md`). Check with `bridge column` under each one. Two service tunnels pass under the lap (about x 21836 z 10614 and x 22125 z 10665), and one under the drag strip.
- **No beacons left:** when done, run `python3 -m bridge beacons X1 Z1 X2 Z2 --clear` over your tiles.
- **Stay in your area:** keep inside the world box (x 21502..22911, z 10073..11878), and touch no other circuit.
- **Plans can be rebuilt bigger:** write every generator in metres through `geo.Frame` (`frame.block`, `frame.y`, `frame.blocks` and `F["scale"]`), never assuming 1 block = 1 m. Widths, heights, offsets and spacing go as metres times the scale.
- Issues and guesses go in `app/builds/f1_issues.md` as `- **Bahrain:** ...`.

## Status

`python3 -m bridge status agent <name> "<three words at most>"` as you go, and `status agent <name>` with no text at the end. Never run `status done`.
