# Yas Marina Circuit (Abu Dhabi), real size: shared notes for every builder

Read these skills: `real-world-data`, `real-terrain`, `osm-structures`, `aerial-reference` and `f1-circuit-from-map`. Map data is © OpenStreetMap contributors (ODbL); the terrain is from the Tilezen joerd sources; the aerial photos are Imagery © Esri, Maxar, Earthstar Geographics and the GIS user community (a guide to look at only: never put in the world as a picture, never published).

The person gave the go for Yas Marina, and everything is already fetched:

- `app/out/geo/yas_marina.osm.json`: 6,326 map features. Fetched from the OpenStreetMap API (`/map`) because Overpass was down: see the file's `source` key. Well tagged: the lap, pit lane and its exit tunnel, named grandstands, and 85 of 697 buildings with a `height` (the W Hotel 47 m, the Marina Wing 52 m, the North Grandstand 27 m). Ferrari World's roof is way 139010069 (no name in the data; `height` 40, `layer` 1, opened 2010).
- `app/out/geo/yas_marina.terrain.json`: ground heights every 4 m (-14 to 19 m above sea level; the lowest values are the marina and the channels). Use `bridge.geo.ground_at` for smooth values.
- `app/out/geo/yas_marina.lap.json`: the 6 way ids of the Formula 1 lap, in order from the main straight; `yas_marina.lap_points.json` is the lap as one closed line of [lat, lon] points. The lap is 6 ways (`oneway=yes`, in race direction; 1255169704 is the short `covered=yes` piece under the hotel, 188337196 a short piece on a bridge): a closed loop of 5,303 m against the published 5.281 km (+0.4%). It uses the 2021 layout (1469184731, the long sweep to the hairpin), not the old short link 188337195. It starts at the west end of the main straight and runs east past the pits to Turn 1. Left out: the alternative layouts (188337197, 244294666, 380408350, 168479614 and others) and the KartZone.
- `app/out/geo/yas_marina.esri.z18.json`: 65 aerial photos at about 0.54 m a pixel along the lap and pit lane. Find them with `bridge.geo.picture_at(index, x=X, z=Z)` and look with the Read tool. `app/out/geo/yas_marina_ferrari_world.esri.z17.json` adds 12 photos at zoom 17 over Ferrari World's roof.

Never fetch more: there is no go for anything else.

## The frame (app/builds/yas_marina/frame.json)

```python
import json
from bridge import geo
F = json.load(open("builds/yas_marina/frame.json"))  # run from app/
frame = geo.Frame(F["lat0"], F["lon0"], F["scale"], F["x0"], F["z0"], F["y0"], F["base"])
```

- 1 block = 1 m (`scale` 1.0). Write every generator in metres through the frame, so a later world can rebuild Yas Marina bigger by changing `scale`.
- **Every circuit in this world shares one sea level and one height rule:** the sea is y 62, and y = 63 + f(base) + (h − base), f(a) = 120·(1 − e^(−a/800)). Yas Marina's base is sea level (reclaimed land beside the marina and channels): base 0, f = 0 and y = 63 + metres; the marina and the sea channels are water at y 62. Land runs from y 63 to about y 81. The tallest building near the lap is the Marina Wing of the W Hotel (52 m, top about y 115); everything fits far under the limit. The area runs further north than the lap's box plus 300 m, to the edge of the fetched data (latitude 24.4877), so that Ferrari World is inside: its north edge is only about 100 m from the area's edge, in the 200 m blend band, where the ground is flat anyway.
- East is +x and north is −z.
- The area is the lap's box plus 300 m on each side: in the world, x 26237..27648, z 13144..16177. That is the ABU plot.
- Within 200 m of the area's edge, the real ground eases to the world's own ground. Outside the area, nothing is touched.
- A marker plate floats at y 312 over the plot's centre. Leave it.
- The start of the main straight is at about 26651 63 15164.

## Tiles

Tiles are 128 × 128 blocks from the world box's north-west corner (x 26237, z 13144): tile (i, j) covers x 26237 + 128i .. +127 and z 13144 + 128j .. +127, i 0..11, j 0..23 (12 × 24 tiles). Use `--say "Yas Marina: <pass> tile i,j"`.

The land was never generated. Before reading a tile:
1. `forceload add` it.
2. Wait until `execute if loaded` passes.
3. `forceload remove` it.
4. `save-all flush`.
5. `bridge cube`.

Clear natural ground above the real surface within the area.

## Landmarks

- **The W Abu Dhabi - Yas Island hotel straddling the track:** the main hotel (1228229328, 47 m, x 26893-27024, z 15386-15435) and the Marina Wing (520940413, 52 m, x 27055-27095, z 15323-15458) stand either side of the lap, joined above it; the lap passes under the link at x about 27030-27050, z 15383-15412 (way 1255169704, `covered=yes`). Clear a rider under the link: at least 4 blocks of air, or the real clearance from photos if more. The hotel's lit gridshell canopy over both wings is not on the map: shape it from photos.
- **Yas Marina** (2535742) east of the hotel, around x 27404 z 15453, with its yacht berths and the channel along the circuit's east side; water at y 62.
- **Ferrari World Abu Dhabi:** the big red roof (way 139010069, mapped 40 m, layer 1) north of the circuit, x 26774-27516, z 13237-14008, with the Flying Aces coaster (817603152) on its west side. The roof is red with the Ferrari shield in reality (the map's `roof:colour` white is wrong: check the photos).
- **The pits and the pit-exit tunnel:** the pit lane (176695254) runs beside the main straight, and its exit dives under the track in a tunnel (176695255, layer −1) at about x 27143-27215 z 15046-15103, coming up on the inside of Turn 2. Give the tunnel at least 4 blocks of air.
- **The main straight** from about x 26651 y 63 z 15164 east to Turn 1; the **Main Grandstand** (188731381) at x 26943 z 15085 and the **Media Center** (188732696) at x 26845 z 15297.
- **The north hairpin** (the lap's north tip, Turn 5 on the 2021 layout) at about x 26923 z 14152, with the **North Grandstand** (168411369, 27 m) at x 26927 z 14149 and Yas KartZone (21892814) beside it.
- **West Grandstand** (133907352) at x 26536 z 15282, **Marina Grandstand** (133907079) at x 26893 z 15717 and **South Grandstand** (133907081) at x 27225 z 15902 along the marina section; **Abu Dhabi Hill** (2870909) spectator bank at x 26930 z 14773.
- **Bridges over the lap:** a road bridge (133904804) and a footbridge (520933543) at about x 26657-26664 z 15447-15458, and the **Marina Walk Bridge** footbridge (188732722) at about x 26863 z 15359. The lap itself crosses a road on a short bridge (188337196) at about x 26658-26668 z 14863-14896.
- **The control towers** (188339057, 1473728615, 1473728616) at about x 27258-27276 z 14993-15143, by the pit exit.

## Who does what

| Builder | Zone | Done list |
|---|---|---|
| pearl | Ground everywhere: the reclaimed land and its lush landscaping, palms and lawns (the Palm Garden, the oases), the marina and sea channels at y 62 (contain every source), the beach edges. Keep plants out of the track corridor (25 m either side of the lap) and off building footprints. | `ground_done.json` |
| rage | The track corridor: surface, kerbs, run-off, barriers and catch fencing, the floodlight masts (a twilight race), the pit lane and its exit tunnel under the track, grid and start gantry, marshal posts, the lap's passage under the hotel link with rider clearance, and the bridges over the lap. | `track_done.json` |
| zonex | Every building and the landmarks: the W Hotel's two wings, the link over the track and the gridshell canopy, Ferrari World's red roof and coaster, the pit buildings, control towers and media centre, the named grandstands, Yas Marina's buildings and the hotels on the map. | `buildings_done.json` |

rage and zonex start a tile only once it is in `ground_done.json` (poll it, a minute between checks). Take tiles along the lap first, from the main straight. Each done list starts as `[]`; add `[i, j]` when a tile's pass is finished.

## Rules

- **Room to ride under:** anything over the lap, a road or a path (the start gantry, footbridges, bridges, tunnels, underpasses, a podium over the pit lane) clears a rider on a horse: at least 4 blocks of air, or the real height if more (`WORLD_CONFIG.md`). Check with `bridge column` under each one. At Yas: the hotel link over the lap (x about 27030-27050 z 15383-15412), the pit-exit tunnel under the track (x 27143-27215 z 15046-15103), and the bridges over the lap at x 26657-26664 z 15447-15458 and x 26863 z 15359.
- **No beacons left:** when done, run `python3 -m bridge beacons X1 Z1 X2 Z2 --clear` over your tiles.
- **Stay in your area:** keep inside the world box (x 26237..27648, z 13144..16177), and touch no other circuit.
- **Plans can be rebuilt bigger:** write every generator in metres through `geo.Frame` (`frame.block`, `frame.y`, `frame.blocks` and `F["scale"]`), never assuming 1 block = 1 m. Widths, heights, offsets and spacing go as metres times the scale.
- Issues and guesses go in `app/builds/f1_issues.md` as `- **Yas Marina:** ...`.

## Status

`python3 -m bridge status agent <name> "<three words at most>"` as you go, and `status agent <name>` with no text at the end. Never run `status done`.
