# Silverstone, real size: shared notes for every builder

Read these skills: `real-world-data`, `real-terrain`, `osm-structures`, `aerial-reference` and `f1-circuit-from-map`. Map data is © OpenStreetMap contributors (ODbL); the terrain is from the Tilezen joerd sources; the aerial photos are Imagery © Esri, Maxar, Earthstar Geographics and the GIS user community (Esri allows World Imagery as a reference for tracing: look at it as a guide, never put it in the world or publish it as a picture).

The person gave the go for Silverstone (OpenStreetMap, terrain tiles, Esri aerial photos). Fetched:

- `app/out/geo/silverstone.terrain.json`: ground heights every 4 m, 126 to 164 m above sea level. Use `bridge.geo.ground_at` for smooth values.
- `app/out/geo/silverstone.esri.z18.json`: aerial photos at about 0.37 m a pixel over the circuit's own box (the lap, pit lane, the Wing, the old pits and the infield). Find them with `bridge.geo.picture_at(index, x=X, z=Z)` and look with the Read tool.
- `app/out/geo/silverstone.osm.json`: 3,941 map features.
- `app/out/geo/silverstone.lap.json`: the way ids of the Formula 1 lap (the Arena Grand Prix layout, 5.891 km) in order from the start line on the Hamilton Straight, and `silverstone.lap_points.json` its centre line. 

Never fetch more: there is no go for anything else.

## Map data

- The map file came from the OpenStreetMap API's `/map` call, not Overpass (which was down; see its `source` key): 3,941 features, 92 raceway ways, 281 buildings. 166 features have names, but only 39 have a height or levels. The Wing is 30 m, and most grandstands have neither (`building:levels=0`), so take their heights from the photos and say they are guessed.
- **The lap** (`silverstone.lap.json`, 28 ways; `silverstone.lap_points.json`, 508 points) runs clockwise from the Hamilton Straight: Abbey, Farm Curve, Village, The Loop, Aintree, Wellington Straight, Brooklands, Luffield, Woodcote, the National Pit Straight, Copse, Maggotts, Becketts, Chapel, Hangar Straight, Stowe, Vale, Club. That is 5,887 m against the published 5.891 km. It leaves out the Stowe Circuit, the karting and motocross tracks and the National pit lane. The GP pit lane is way 227902927 ("International pit lane"), from x −3279 z −1321 to x −3006 z −2059 along the Wing.
- Several of the Abbey to The Loop ways are tagged `note=Estimate` in the map: check them against the photos.
- **Over and under the lap** (rage, each with rider clearance):
  - the start gantry (way 1412628539) at about x −3445 z −1821, with the footbridge beside it (1412628538);
  - a second gantry (1418514093) near Club's exit at x −3505 z −1619;
  - a service-road bridge and `man_made=bridge` (4851856 and 605922107) over Hangar Straight at about x −2845 z −1617;
  - the service bridge and two footbridges at about x −2980 z −2480, between Brooklands and Luffield;
  - the footway and service tunnels under Copse at about x −2758 z −2887.

## Landmarks (world x z)

- **The Wing** (pit and paddock building, 30 m): along the Hamilton Straight from x −3490 z −1680 to x −3280 z −1960. International Paddock stand at −3181 −1987.
- **Start line:** under the gantry at x −3442 z −1819 (y 102), between Club and Abbey.
- **Old pits / National Pit Straight:** between Woodcote and Copse, about x −3180 to −2760 z −2930, with the Woodcote, National Pit Straight, Stirling, Jim Clark and Copse A to D stands.
- **Copse** at about −2700 −2900, then **Maggotts, Becketts and Chapel** running east and south to about −2600 −1850, with the Becketts stand at −2527 −2189 and the Chapel stand at −2626 −1850.
- **Hangar Straight to Stowe**, then Vale and Club back to the Wing. The Hamilton Straight A stand is at −3539 −1783.
- **Silverstone Museum** (the Silverstone Experience, in the old WW2 hangar) at −3448 −2417. The Silverstone Experience Centre is at −2858 −1707. The Porsche Experience Centre is at −2798 −1491, and its track at −2358 −2064.
- **Grandstands in the Arena:** Abbey −3308 −2072, The View −3224 −2151, Farm Curve −2951 −2171, Village B −2875 −2231, Wellington −3039 −2579, Luffield −3488 −2578 and Luffield Corner −3408 −2448.
- **The old airfield runways:** concrete strips inside and beside the lap. They are only partly in the map (as service roads and landuse), so trace them from the photos.

## The frame (app/builds/silverstone/frame.json)

```python
import json
from bridge import geo
F = json.load(open("builds/silverstone/frame.json"))  # run from app/
frame = geo.Frame(F["lat0"], F["lon0"], F["scale"], F["x0"], F["z0"], F["y0"], F["base"])
```

- 1 block = 1 m. East is +x and north is −z.
- **Every circuit in this world shares one sea level and one height rule:** the sea is y 62, and y = 63 + f(base) + (h − base) with f(a) = 120·(1 − e^(−a/800)). Silverstone's base is 126 m (the lowest ground in the area), f = 17, so **y = 80 + (metres above sea − 126)**: the ground runs from y 80 to about y 118. `frame.y(metres)` does this.
- The area is the lap's box plus 300 m on each side: in the world, **x −3984..−2061, z −3487..−716**. That is the GBR plot (centre x −3022 z −2102). Spa (BEL) is 6 km to the east; nothing else is built near.
- Within 200 m of the area's edge, the real ground eases to the world's own ground. Outside the area, nothing is touched.
- A marker plate may float over the plot's centre. Leave it.
- The start line on the Hamilton Straight is at about x −3442, y 102, z −1819 (`main_straight_start`, under the start gantry).
- The tallest building is the Wing, 30 m, whose roof is at about y 135. No building reaches y 300, so none is cut. The rule stays: a building too tall for the world is cut to a flat, walkable roof at y 316 at most, never squashed, and every one cut is recorded with its real height. Never squash the map sideways.

## Tiles

Tiles are 128 × 128 blocks from the world box's north-west corner (x −3984, z −3487): tile (i, j) covers x −3984 + 128i .. +127 and z −3487 + 128j .. +127; i runs 0..15 and j 0..21 (the last column and row are partial). Use `--say "Silverstone: <pass> tile i,j"`.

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
| synn0 | Ground everywhere: the terrain shell of flat Northamptonshire and Buckinghamshire farmland (fields, hedgerows with hedgerow trees, field gates), the old airfield's concrete (the runway and perimeter-track remnants inside and beside the lap), woods and copses (Luffield Abbey and Whittlebury side), the lakes and ponds, the ground of the car parks and campsites. Keep plants out of the track corridor (25 m either side of any `highway=raceway`) and off building footprints. | `ground_done.json` |
| rage | The track corridor: surface (held level across its width), white lines, the start line and staggered grid on the Hamilton Straight, kerbs, the asphalt run-off with its coloured bands, gravel traps, tyre walls, armco and concrete walls, catch fencing, the pit lane (entry before Club, exit after Abbey) and its lines, the start gantry, marshal posts with light panels, and every bridge and tunnel (the bridges over the Hamilton Straight and the Wellington Straight, the pedestrian bridges, the tunnels under the lap). Use the aerial photos corner by corner: Abbey, Farm, Village, The Loop, Aintree, Wellington Straight, Brooklands, Luffield, Woodcote, Copse, Maggotts, Becketts, Chapel, Hangar Straight, Stowe, Vale, Club. | `track_done.json` |
| zonex | Every building and the landmarks: the Wing (the long pit and paddock building with its wing-shaped roof, between Club and Abbey), the paddock behind it, the old pits and International pit straight buildings between Woodcote and Copse with the BRDC clubhouse, the grandstands (the big ones at Copse, Becketts, Stowe, Club, Luffield and Village), the Silverstone Experience museum in the old WW2 hangar, the Porsche Experience and other buildings on the map, and the architectural decks of the bridges (rage builds the supports and clearance). | `buildings_done.json` |

rage and zonex start a tile only once it is in `ground_done.json` (poll it, a minute between checks). Take tiles along the lap first, from the Hamilton Straight.

## Rules

- **Room to ride under:** anything over the lap, the pit lane, a road or a path (the start gantry, the Hamilton Straight bridge, footbridges, tunnels and culverts) clears a rider on a horse: at least 4 blocks of air over the surface below, across the whole width used, or the real height if more (`WORLD_CONFIG.md`, "Room to ride under"). Check it with `bridge column` under each one, not by eye.
- **Beacons:** when your tiles are done, `python3 -m bridge beacons X1 Z1 X2 Z2 --clear` over them.
- **Plans can be rebuilt bigger:** write every generator in metres through `geo.Frame` (`frame.block`, `frame.y`, `frame.blocks`, `F["scale"]`), never assuming 1 block = 1 m.
- Keep inside the world box. Don't touch Spa, Suzuka or any other circuit.
- Anything wrong or guessed: one bullet in `app/builds/f1_issues.md` (`- **Silverstone:** ...`), then carry on.

## Status

`python3 -m bridge status agent <name> "<three words at most>"` as you go, and `status agent <name>` with no text at the end. Never run `status done`.
