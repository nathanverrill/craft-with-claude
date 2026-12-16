# Red Bull Ring, real size: shared notes for every builder

> Craft with Claude · © 2026 Nathan Verrill · github.com/nathanverrill/craft-with-claude · MIT License · Not affiliated with, endorsed by or supported by Anthropic, Microsoft or Mojang.

Read these skills: `real-world-data`, `real-terrain`, `osm-structures`, `aerial-reference` and `f1-circuit-from-map`. Map data is © OpenStreetMap contributors (ODbL); the terrain is from the Tilezen joerd sources (AWS Open Data); the aerial photos are Imagery © Esri, Maxar, Earthstar Geographics and the GIS user community (Esri allows them as a reference for tracing: look at them, never put them in the world as a picture or publish them).

The person gave the go for Red Bull Ring, and everything is already fetched:

- `app/out/geo/red_bull_ring.osm.json`: 2,062 map features. Overpass could not be reached, so this came from the OpenStreetMap API's own `map` call in pieces, then the same filter (same format). Only 1 building has a height or levels tag: heights are guesses from photos and knowledge.
- `app/out/geo/red_bull_ring.terrain.json`: ground heights every 4 m over a box a little wider than the area (669 to 858 m above sea level; the lap itself runs 678 to 741 m, a climb of 63 m in the area). Use `bridge.geo.ground_at` for smooth values.
- `app/out/geo/red_bull_ring.lap.json`: the 14 way ids of the Formula 1 lap, in order from the start of the main straight (out of Red Bull Mobile, turn 10). They make a closed loop of 4,305 m (the published lap is 4.318 km). 0.3% short; the MotoGP chicane (1077423714), the Südschleife (84416610), the long-lap penalty loop (823820476) and the old Österreichring pieces are not in it. The pit lane is way 289111668 (Boxenstraße, 1,000 m). `red_bull_ring.lap_points.json` is the same loop as [lat, lon] points.
- `app/out/geo/red_bull_ring.esri.z18.json`: 89 aerial photos at about 0.41 m a pixel along the lap and pit lane. Find them with `bridge.geo.picture_at(index, x=X, z=Z)` and look with the Read tool.

Never fetch more: there is no go for anything else.

## The frame (app/builds/red_bull_ring/frame.json)

```python
import json
from bridge import geo
F = json.load(open("builds/red_bull_ring/frame.json"))  # run from app/
frame = geo.Frame(F["lat0"], F["lon0"], F["scale"], F["x0"], F["z0"], F["y0"], F["base"])
x, z = frame.block(lat, lon)
y = frame.y(geo.ground_at(terrain, lat, lon))
```

- 1 block = 1 m (`scale` 1.0). Write every generator in metres through the frame (`frame.block`, `F["scale"]`), never assuming 1 block = 1 m: widths, heights, offsets and spacing are metres times the scale, so a later world can rebuild the circuit bigger by changing `scale`.
- **Every circuit in this world shares one sea level and one height rule:** the sea is y 62, and y = 63 + f(base) + (h − base), with f(a) = 120·(1 − e^(−a/800)). Here base is 669 m (the lowest ground in the area), f = 68, so y = 131 + (metres − 669). The lap runs y 140 (bottom of the main straight) to y 203 (Remus, turn 3). **Ground over y 300:** only the north-west corner of the area (x 8694..8878, z 2587..2639, at most 858 m = y 320), 337 m or more from the lap and inside the 200 m edge blend. Let the blend bring it down; where it still tops y 299, roll the hill over into a rounded top at y 299 there (never squeeze the map sideways).
- East is +x and north is −z.
- The area is the lap's box plus 300 m on each side: in the world, x 8686..10539, z 2586..3977. That is the AUT plot.
- Within 200 m of the area's edge, the real ground eases to the world's own ground. Outside the area, nothing is touched.
- The start of the main straight is at about 10122 142 3510.

## Tiles

Tiles are 128 × 128 blocks from the world box's north-west corner (x 8686, z 2586): tile (i, j) covers x 8686 + 128i .. +127 and z 2586 + 128j .. +127, so i runs 0..14 and j 0..10. Use `--say "Red Bull Ring: <pass> tile i,j"`.

The land was never generated. Before reading a tile:
1. `forceload add` it.
2. Wait until `execute if loaded` passes.
3. `forceload remove` it.
4. `save-all flush`.
5. `bridge cube`.

Clear natural ground above the real surface within the area.

## Landmarks

- **The climb to Remus (turns 1 to 3):** the main straight rises west to Niki Lauda Kurve (turn 1, x 9507 y 155 z 3673), then the long uphill to the Remus hairpin (turn 3, x 8992 y 200 z 2907), the top of the lap. The height is the circuit: check it against the terrain.
- **Schlossgold and Rauch (turns 4 and 5):** the downhill run from Remus east to Schlossgold (x 9776 y 174 z 2986), back west through Rauch (x 9365 y 169 z 3125).
- **Würth Kurve, Rindt, Red Bull Mobile (turns 6, 7/8 to 10):** Würth (x 9466 y 152 z 3353), the long right of Rindt (x 10170 y 159 z 3259) and the last corner, Red Bull Mobile (x 10205 y 144 z 3463), into the straight.
- **The pit building:** OSM `Box` (118364939), x 9673..9972 z 3507..3606, on the inside of the main straight; the pit lane runs x 9427..10200. Its curved, wing-like roof and glass front come from the photos.
- **Grandstands:** Start/Ziel Tribüne opposite the pits (x 9658..10065 z 3550..3674); Steiermark Tribüne at turn 1 (x 9462..9567 z 3687..3722); the two Red Bull Tribünen on the bank inside turns 1 to 3 (x 9175..9421 z 3255..3649); Tribüne Mitte (x 9422..9524 z 3178..3299); Tribüne Nord over Schlossgold (x 9874..9934 z 2887..3027); Tribüne Ost and T10 at Rindt and the last corner (x 10265..10293 z 3278..3489); Tribüne 13 at Remus (x 8949..9042 z 2760..2820). The bank stands are seats on the hillside, not tall structures.
- **The steel bull:** the big steel bull sculpture at the circuit is not on the map: find it in the photos (guessed to stand near the main straight or the turn 1 hillside) and build it from the photos at about 15 m (guess).
- **The old Österreichring:** two pieces of the old track are mapped (1409454488, 1409454489) at x 9148..9518 z 3675..3724, behind turn 1: keep them as old asphalt where they show.
- **The setting:** meadows and forest on the slopes of the Mur valley, with Spielberg's farms and the Spielbergbach and Schönbergbach streams through the area; the A/S36 Murtal motorway is just south of the box.

## Who does what

| Builder | Zone | Done list |
|---|---|---|
| bdubs | Ground everywhere: the hillside meadows and their mown banks, the forest edges and tree lines on the slopes, the streams (Spielbergbach, Schönbergbach) and the farms' land, all textured and lived-in. Keep plants out of the track corridor (25 m either side of any `highway=raceway`) and off building footprints. | `ground_done.json` |
| rage | The track corridor: surface, kerbs (the Red Bull Ring's red-and-white and the painted run-off bands from the photos), run-off, gravel, barriers, catch fencing, the pit lane and pit wall, grid, start gantry, marshal posts, and any bridges or tunnels under the lap. Use the aerial photos corner by corner. | `track_done.json` |
| grian | Every building and the landmarks: the pit building with its curved roof, the grandstands on the banks, the steel bull, the hospitality buildings, the farmhouses and barns of Spielberg in the area. | `buildings_done.json` |

The track and buildings builders start a tile only once it is in `ground_done.json` (poll it, a minute between checks). Take tiles along the lap first, from the main straight. Each done list starts as `[]`; add `[i, j]` when a tile's pass is in and checked with `compare`.

## Rules

- **Room to ride under:** anything over the lap, a road or a path (the gantry, footbridges, bridges, tunnels, underpasses, a podium over the pit lane) clears a rider on a horse: at least 4 blocks of air, or the real height if more (WORLD_CONFIG.md). Check with `bridge column` under it.
- **No beacons left:** when done, run `python3 -m bridge beacons X1 Z1 X2 Z2 --clear` over your tiles.
- **Stay in your area:** keep inside the world box, and touch no other circuit.
- **Plans can be rebuilt bigger:** write every generator in metres through `geo.Frame` (`frame.block`, `frame.y`, `frame.blocks` / `F["scale"]`), never assuming 1 block = 1 m.

## Status

`python3 -m bridge status agent <name> "<three words at most>"` as you go, and `status agent <name>` with no text at the end. Never run `status done`.
