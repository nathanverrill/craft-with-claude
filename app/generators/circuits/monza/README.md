# Monza, real size: shared notes for every builder

Read these skills: `real-world-data`, `real-terrain`, `osm-structures`, `aerial-reference` and `f1-circuit-from-map`. Map data is © OpenStreetMap contributors (ODbL); the terrain is from the Tilezen joerd sources via AWS Open Data; the aerial photos are Imagery © Esri, Maxar, Earthstar Geographics and the GIS user community (a guide to look at only: never put into the world or published as a picture).

The person gave the go for Monza, and everything is already fetched:

- `app/out/geo/monza.osm.json`: 2,385 map features, all tagged (305 named, 61 with a height or level count). 43 `building=grandstand` (no heights: take them from the photos), 502 single trees, 43 `landuse=forest`, the Lambro river, the park roads and the farms (cascine) inside the park.
- `app/out/geo/monza.terrain.json`: ground heights every 4 m (164 to 208 m above sea level). Use `bridge.geo.ground_at` for smooth values. The park is gently tilted, higher to the north.
- `app/out/geo/monza.lap.json`: the 20 way ids of the Formula 1 lap, in order from the main straight (Rettifilo di partenza, run north). They make a closed loop of 5,801 m (the published lap is 5.793 km, +0.13%). `app/out/geo/monza.lap_points.json` has its 294 points.
- `app/out/geo/monza.esri.z18.json`: 133 aerial photos at about 0.4 m a pixel along the lap and the pit lane (`monza.photo_path.json`). Find them with `bridge.geo.picture_at(index, x=X, z=Z)` and look with the Read tool. The banking and the paddock away from the track are not covered: use the map data and knowledge.
- (`monza_wide.terrain.json`, `monza_raceways.json` and `monza_probe` are leftovers of fetching; ignore them.)

Never fetch more: there is no go for anything else.

## The lap, the old banking and the corners

The lap runs clockwise: north up the main straight (x about 3548..3636, z 6288 → 5369), the Variante del Rettifilo (first chicane, z about 5350), Curva Biassono (Curva Grande) curving east, the Variante della Roggia (x 4365..4407, z 4700), Lesmo 1 and Lesmo 2 (x 4680..4800, z 4600..4940), the Serraglio back straight south-west, **under the old banking** (lap way 1443867793, `covered=yes`, x 4198..4217 z 5326..5342), the Variante Ascari (x 3877..3949, z 5620..5760), the long back straight south, and the Curva Alboreto (Parabolica, x 3548..3776, z 6288..6695) back onto the main straight.

Lap way ids, in order: 19842206, 179968242, 179968264, 179968220, 179968262, 179968245, 179968263, 179968229, 179968251, 179968230, 179968252, 179968228, 1443867792, 1443867793, 179968254, 179968226, 179968249, 179968239, 179968257, 179968234.

Not on the lap but in the data: the pit lane 38168747 (x 3544..3598, z 6536 → 5796, west of the main straight), the motorcycle chicane 38168756 and 179968267 (leave as plain asphalt), the junior link 34404709 and the Ex Circuito Pirelli 193475050, 231262585, 1443867790, 1443867791, 1443867792 (old test roads, `historic=ruins`).

**The old high-speed oval (anello alta velocità), a landmark to build though not raced:** it shares the main straight, then
- Sopraelevata Nord (north banking): 1313097098, 19982933, 725687995 (bridge, `layer=1`, over the Pirelli road at x 3910..3943 z 5221..5225), 725687994, 34404729 (bridge, `layer=1`, **over the Formula 1 lap** at x 4199..4213 z 5322..5338), 34404730;
- the back straight: 231256008 (x 4282 z 5612 → x 4162 z 6639);
- Sopraelevata Sud (south banking): 231256009, 34404638 (bridge, `layer=1`, over a park road at x 3780..3823 z 6981..6984), 19983025, 1313098146, 1313098145, rejoining near the pit lane's south end.

The banking is steep concrete (about 80% at the top), on concrete supports, weathered and closed to racing: grey and mossy, with crash rails along its top edge.

## The frame (app/builds/monza/frame.json)

```python
import json
from bridge import geo
F = json.load(open("builds/monza/frame.json"))  # run from app/
frame = geo.Frame(F["lat0"], F["lon0"], F["scale"], F["x0"], F["z0"], F["y0"], F["base"])
```

- 1 block = 1 m.
- **Every circuit in this world shares one sea level and one height rule:** the sea is y 62, and y = 63 + f(base) + (h − base) with f(a) = 120·(1 − e^(−a/800)). Monza's base is 164 m (the lowest ground in the area), f = 22, so **y = 85 + (metres − 164)**. Ground runs from y 85 to y 129; the lap from about y 100 to y 118.
- East is +x and north is −z.
- The area is the lap's and the banking's box plus 300 m on each side: in the world, x 3223..5100, z 4303..7284. That is the ITA plot (centre x 4162 z 5793).
- Within 200 m of the area's edge, the real ground eases to the world's own ground. Outside the area, nothing is touched.
- A marker plate floats at y 312 over the plot's centre. Leave it.
- The start of the main straight (the Parabolica's exit) is at about 3548 104 6288.

## Tiles

Tiles are 128 × 128 blocks from the world box's north-west corner (x 3223, z 4303): tile (i, j) covers x 3223 + 128i .. +127 and z 4303 + 128j .. +127, i 0..14 and j 0..23 (the last column is 86 wide, the last row 38 deep). Use `--say "Monza: <pass> tile i,j"`.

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
| bdubs | Ground everywhere: the terrain shell, then the royal park (Parco di Monza): its tall old woods (oak, hornbeam, plane, with clearings), the lawns and meadows, the Lambro river along the east side (x about 4700..5100) with its weirs and the Roggia Molinara channels, the park roads and paths, the farms (cascine) and the villa gardens at the edge. Weathered, textured and lived-in. Keep plants out of the track corridor (25 m either side of any `highway=raceway`, the banking included) and off building footprints. | `ground_done.json` |
| rage | The track corridor: surface, kerbs, run-off, gravel, barriers, fencing, pit lane, grid, start gantry, marshal posts; the old banking's steep concrete curves on their supports and its back straight; every bridge and underpass. The lap passes **under** the north banking (x 4198..4217 z 5326..5342), and tunnels carry the paddock roads and footways under the main straight, the pit lane, the Parabolica and the south banking (ways 34404647, 38168647, 42834274, 1357168028, 231258063, 1312085747, 1417742279, 34404660; every `tunnel=yes` or `layer=-1` way in the data is one): build them as real tunnels with the track over them. Footbridges cross the lap at 194458112 (x 3800..3832 z 6312) and 194458113 (x 3831..3862 z 6020). Use the aerial photos for kerbs and run-off. | `track_done.json` |
| keralis | Buildings and landmarks: the pit building (Palazzina Box, 34404652) with the podium (Podio, 219396377) out over the pit lane and its footbridge (219396384), the paddock and Hospitality Building (194458105), the medical centre, the main grandstand (Tribuna Centrale, 193647796) and every other grandstand (Laterale, Parabolica, Ascari, Roggia, Seconda Variante, Alta Velocità and the rest), the old timing towers (Torre Nord 2396630508, Torre Sud 2396630532), the farms and park buildings inside the box (Cascina Costa Alta and Bassa, the Molini di San Giorgio, Villa Segramora, the Serraglio dei cervi). The Villa Reale and Villa Mirabello lie outside the box: leave them. | `buildings_done.json` |

rage and keralis start a tile only once it is in `ground_done.json` (poll it, a minute between checks). Take tiles along the lap first, from the main straight. Add each finished tile to your done list as `[i, j]`.

## Rules for everyone

- **Room to ride under.** Anything over the lap, a road or a path (the start gantry, the podium over the pit lane, footbridges, the banking's bridges and underpasses, every tunnel) clears a rider on a horse: at least 4 blocks of air, or the real height if more (`WORLD_CONFIG.md`, "Room to ride under"). Check with `bridge column` under each one.
- **Beacons:** when your tiles are done, run `python3 -m bridge beacons X1 Z1 X2 Z2 --clear` over them.
- Keep inside the world box (x 3223..5100, z 4303..7284). Spa, Suzuka and the other circuits are elsewhere: don't touch anything outside this area.
- Anything that goes wrong or is guessed: append `- **Monza:** ...` to `app/builds/f1_issues.md` and carry on.

## Status

`python3 -m bridge status agent <name> "<three words at most>"` as you go, and `status agent <name>` with no text at the end. Never run `status done`.
