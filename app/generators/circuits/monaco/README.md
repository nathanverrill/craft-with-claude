# Monaco, real size: shared notes for every builder

Read these skills: `real-world-data`, `real-terrain`, `osm-structures`, `aerial-reference` and `f1-circuit-from-map`. Map data is © OpenStreetMap contributors (ODbL); the terrain is from the Tilezen joerd sources; the laser-scan heights are IGN LiDAR HD (Etalab Open Licence 2.0); the aerial photos are © IGN-F / Géoportail (Etalab Open Licence).

The person gave the go for Monaco, and everything is already fetched:

- `app/out/geo/monaco.osm.json`: 14,233 map features, all with tags, over a box a little wider than the area (S 43.723, W 7.405, N 43.752, E 7.442). Inside the area: 1,421 buildings and 39 building parts; only 409 have a height or levels, so take heights from the laser scan (below).
- `app/out/geo/monaco.terrain.json`: ground heights every 4 m (−4 to 234 m). Coarse; use it only as a fallback.
- `app/out/geo/monaco.ign_ground.json` and `monaco.ign_surface.json`: laser-scan heights every 1 m over the area (1337 × 1575 samples, rows north to south). `ground` is bare ground, `surface` is the top of everything (roofs, trees, bridges, the Fairmont over the tunnel). **Surface minus ground is each building's or tree's real height, cell by cell, including its roof shape.** Read them like a terrain grid (`bridge.geo.ground_at` works on them). `None` means no data, almost always sea. Ground values below −1 m are scan noise over water: treat as sea. The wider `monaco_wide.ign_*.json` cover the OSM box.
- `app/out/geo/monaco.lap.json`: the 39 way ids of the Formula 1 lap, in order from the start of the main straight (Boulevard Albert 1er, by Anthony Noghès). Most of the lap is ordinary streets; only 593 m is tagged `highway=raceway`. Three ways are used only in part (35092475 Avenue Princesse Alice, 809470168 the Casino Square loop, 485746484 Quai des États-Unis), so build from the points file, not whole ways.
- `app/out/geo/monaco.lap_points.json`: the lap's centre line, 406 points [lat, lon] in race order, a closed loop of 3,320 m (published 3.337 km, −0.5%).
- `app/out/geo/monaco.ign.z18.json`: aerial photos at about 0.43 m a pixel along the lap and pit lane. Find them with `bridge.geo.picture_at(index, x=X, z=Z)` and look with the Read tool.

Never fetch more: there is no go for anything else.

## The frame (app/builds/monaco/frame.json)

```python
import json
from bridge import geo
F = json.load(open("builds/monaco/frame.json"))  # run from app/
frame = geo.Frame(F["lat0"], F["lon0"], F["scale"], F["x0"], F["z0"], F["y0"], F["base"])
```

- 1 block = 1 m.
- **Every circuit in this world shares one sea level and one height rule:** the sea is y 62. Monaco's base is sea level, so y = 63 + metres above sea.
- East is +x and north is −z.
- The area is the lap's box plus 300 m on each side: in the world, x 1264..2601, z 10578..12153. That is the MON plot.
- Height range: the lap runs from y 64 (the harbour front) to y 105 (Casino Square). Inside the area, away from the 200 m edge band, the highest roof is y 264 and the highest ground y 212. Only the north-west corner, inside the edge band, reaches above y 300 (roofs up to 246 m, so y 309): there, ease down as below and drop anything that would top y 300.
- Within 200 m of the area's edge, the real ground eases to the world's own ground. The world here is ocean (sea floor about y 44), so on the landward north and west edges ease the hills down into the sea at no steeper than one block up per block across, like a headland, never a wall. Outside the area, nothing is touched.
- A marker plate floats at y 312 over the plot's centre (x 1933, z 11365). Leave it.
- The start of the main straight is at about 1642 67 11797.

## The sea and the harbour

About a third of the area is sea. It must be real sea at y 62:

- Sea is everything seaward of the `natural=coastline` ways (land on their left) plus the basins of Port Hercule (relation 2221179, `leisure=marina`, x 1618..2418, z 11277..11809) and the part of Fontvieille's port that falls inside the south-west corner. Check against the laser scan: sea cells have no data or a surface at or below 0.8 m.
- Water from y 62 down. The scan cannot see under water, so depths are a guess: the harbour basin floor at y 52 (10 m), the open sea deepening one block for every four out from the shore, to at most y 40 (and meeting the world's own sea floor at the edge). Sand and gravel floor, stone under it.
- Quays, piers (`man_made=pier`, 29 of them) and breakwaters stand exactly where the map and photos put them, their tops at the scan's surface height (most quays y 64 to 65), with vertical stone faces into the water. Every water source contained (`WORLD_CONFIG.md`).

## Tiles

Tiles are 128 × 128 blocks from the world box's north-west corner (x 1264, z 10578): tile (i, j) covers x 1264 + 128i .. +127 and z 10578 + 128j .. +127, for i 0..10 and j 0..12. Use `--say "Monaco: <pass> tile i,j"`.

The land was never generated. Before reading a tile:
1. `forceload add` it.
2. Wait until `execute if loaded` passes.
3. `forceload remove` it.
4. `save-all flush`.
5. `bridge cube`.

Clear natural ground and water above the real surface within the area.

## Landmarks (world blocks)

| What | Where (x, z) | Notes |
|---|---|---|
| Pit lane (`Voie des stands`, way 850261588) | x 1567..1706, z 11530..11850 | on the harbour side of Boulevard Albert 1er; pit exit way 1388331347 joins at Sainte Dévote |
| Sainte Dévote corner and chapel (way 94399398) | chapel x 1526..1557, z 11266..11292 | chapel in the valley below the bridge, west of the corner |
| Casino and Opéra (way 161769674, tagged 2 levels: use the scan) | x 2093..2217, z 10998..11150 | Casino Square, lap at y about 105 |
| Hôtel de Paris, Café de Paris, Hôtel Hermitage | around Casino Square | not named on the map: find them by the scan and the photos |
| Fairmont hotel (relation 2093796, tagged 3 levels: use the scan) | x 2202..2321, z 10959..11157 | the lap's tunnel (way 4230891) runs through it from Portier (2298, 10962) to the exit (2114, 11247) |
| Stade Nautique Rainier III, the swimming pool (way 197170037) | x 1606..1656, z 11556..11651 | the lap's Piscine section wraps it |
| Yacht Club de Monaco (relation 8269572) | x 2023..2189, z 11258..11313 | on the north quay, by Tabac |
| Port Hercule | x 1618..2418, z 11277..11809 | yachts along the quays |
| Palais princier on the Rock (relation 393226) | x 1420..1539, z 11907..12040 | inside the area, south-west |
| Musée Océanographique (way 23715051) | x 1867..1958, z 12003..12081 | on the Rock's sea cliff |

## The tunnel and room to ride under

- **The tunnel road follows a straight grade**, not the scan: inside the tunnel the "ground" values are the building's interior, not the road. Interpolate the road height along the tunnel between its ends (scan ground at Portier about 8 m and at the exit about 12 m; check both ends in the scan) and keep it smooth into the chicane.
- **Room to ride under (`WORLD_CONFIG.md`):** the tunnel, every bridge and footbridge over the lap, the pit lane or any road, and anything else built over a road, leave at least 4 blocks of air above the road across its whole width, or the real height if more. The Fairmont's roof over the tunnel is at about 33 m (y 96) in the scan, some 20 m above the road; build the tunnel roof at least 6 blocks over the road and the hotel's floors above it. Check with `bridge column` under each one.
- The other tunnels in the area (the Rocher tunnels under the Rock, Tunnel Rainier III, Boulevard Louis II beyond Portier) are under the scan's ground: build them only where they open to the surface, with the same clearance.

## Who does what

| Builder | Zone | Done list |
|---|---|---|
| scar | Ground everywhere: the terrain shell from `ign_ground` (cliffs, the Rock, the terraces and retaining walls of the hillside, the ravine at Sainte Dévote), the sea and the harbour water and its floor, the quays' ground, gardens (the Casino gardens, the Rock's gardens, Jardins de la Petite Afrique) and trees (`natural=tree` nodes and where the scan shows a tree: surface above ground with no building footprint). Keep plants off the track corridor (15 m either side of the lap and the pit lane) and off building footprints. | `ground_done.json` |
| rage | The track corridor: racing surface (the lap's points, 8 to 12 m wide, the width of the street in the photos), kerbs, white lines, the armco and debris fencing that line both sides of almost the whole lap, tyre barriers at Sainte Dévote, Mirabeau, the hairpin, the chicane, Rascasse and Anthony Noghès, the pit lane and pit wall, the grid on Boulevard Albert 1er (staggered, 8 m a slot), the start gantry, marshal posts, the tunnel's road and lighting (and its roof, with the clearance above), and the harbour chicane. Use the aerial photos corner by corner. | `track_done.json` |
| keralis | Every building and landmark: the dense city from the OSM footprints with heights and roof shapes from `ign_surface − ign_ground` (most buildings have no height tag), Casino Square with the Casino's façade, the Hôtel de Paris and the Café de Paris, the Fairmont over the tunnel, the swimming pool complex, the Sainte Dévote chapel, the Yacht Club, the yachts moored in Port Hercule, the race-week grandstands (temporary, so not on the map: place them from the photos, along the harbour and at the pool), the pit building and paddock, the palace on the Rock. | `buildings_done.json` |

rage and keralis start a tile only once it is in `ground_done.json` (poll it, a minute between checks). Take tiles along the lap first, from the main straight. A tile that is all sea is done when its water is in.

When your last tile is in, clear status beacons over your tiles: `python3 -m bridge beacons X1 Z1 X2 Z2 --clear`.

Keep inside the world box. Spa and Suzuka are finished elsewhere; don't touch anything outside this area.

## Status

`python3 -m bridge status agent <name> "<three words at most>"` as you go, and `status agent <name>` with no text at the end. Never run `status done`.

Issues and guesses go in `app/builds/f1_issues.md` as `- **Monaco:** ...`.
