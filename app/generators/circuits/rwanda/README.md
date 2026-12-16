# Rwanda (Bugesera), real size: shared notes for every builder

> Craft with Claude · © 2026 Nathan Verrill · github.com/nathanverrill/craft-with-claude · MIT License · Not affiliated with, endorsed by or supported by Anthropic, Microsoft or Mojang.

Read these skills: `formula-1:rwanda-circuit`, `formula-1:rwanda-landscape`, `real-world-data`, `real-terrain`, `osm-structures`, `aerial-reference` and `f1-circuit-from-map`. Ask the `formula-1:rwanda` look designer for direction where the skills are not enough, and `formula-1:f1` for how the sport works (grid, gantry, pit lane, marshal posts).

**This circuit is a proposal.** It is not built, and its layout is not published. The land is real; the lap on it is our reading (below). Never present it as the released design.

## The look: a circuit under construction

The person asked for Rwanda to look like it is being built now. This is the look for every builder, over everything in the skills: build the finished design where a stretch is finished, and the works everywhere else.

- **Ground (synn0):** the real land, with the site cut out of it. Graded red-earth platforms (terracotta, red sand, coarse dirt, packed mud) for the paddock, stands and pit building; cut-and-fill slopes with raw benches 2 to 4 blocks high; haul roads of packed dirt and gravel looping between them and down to the works; spoil heaps; a construction compound of cabins and containers (plain coloured concrete boxes with doors and windows); a concrete batching plant (silos, a conveyor, a mixing tower: ask rage if you want help with the machine look); open drainage trenches and culvert pipes (concrete rings) lying beside them; erosion-control matting on fresh slopes (brown or green carpet on the slope's top faces, never on a vertical face). The lake, the marsh, the forest belts away from the cut, the farmland and the outer land stay natural, per `rwanda-landscape`.
- **Track (rage):** the lap at mixed stages around the loop. Some stretches finished asphalt with kerbs, white lines and the banded run-off; some fresh base course (gravel, coarse dirt, andesite); some only graded earth with survey stakes (fences or end rods) and string lines (tripwire between stakes, or a thin line of white carpet on the ground). Run-off and barriers partly installed, with stacks of barrier sections and tyre bundles waiting beside the gaps. No start lights yet: the gantry is a bare steel frame (iron bars, chains, grey concrete) with no lights. Parked machines built from blocks at the working front: excavators, dump trucks, a roller, a paver (yellow and black concrete or terracotta, black wool or coal blocks for tyres, iron for buckets). Suggested split: finished from the final curve through the main straight to T1 (the show piece), base course on the back straight and the esses, graded earth and stakes on the forest loop and over hill B; vary it as it reads best.
- **Buildings (zonex):** the pit building and grandstands as structures in progress: concrete frames with bare columns and slabs, the floors still open; steel roof trusses (iron bars, chains, light grey concrete) for the wave roofs, partly clad in white; the conical tower half-built inside scaffolding (scaffolding block, ladders, planks); a few tower cranes (tall, ordinary blocks: yellow concrete lattice mast, a jib and counterweight, a hook on chains), each under y 300; scaffolding, pallets (slabs), material stacks (bricks, pipes, rebar as iron bars, cement bags as white concrete powder). The round thatched pavilions: one group finished on its stone terraces as a show piece, the rest as rings of wall and bare roof frames.
- **Fences and signs:** site hoarding around the compound and works (plain panels of white or green concrete, or fence on posts). No written text anywhere (world rule): a sign is shapes and colours only.

## Sources and credits

Map data is © OpenStreetMap contributors (ODbL); the terrain is from the Tilezen joerd sources via AWS Open Data; the aerial photographs are Imagery © Esri, Maxar, Earthstar Geographics and the GIS user community (a guide to look at only: never put in the world as a picture or published). The circuit's description is from the published sources in `docs/designers/rwanda.md` (Wurz Design, Tilke and Dar; formula1.com, The Race, PlanetF1, Autosport, The New Times).

The person gave the go for Bugesera only. Everything is fetched; never fetch more.

## Files

- `app/out/geo/rwanda.terrain.json`: ground heights every 4 m over the area, 1,324 m (Lake Kidogo) to 1,436 m. Use `bridge.geo.ground_at` for smooth values. 42 void samples on the lake (values from −289 to 1,042 m) were replaced by the median of their neighbours; the file says so.
- `app/out/geo/rwanda.osm.json`: map features in the area, if the fetch finished (Overpass was unreachable while this was set up; see `app/builds/f1_issues.md`). Without it: buildings, roads and land cover come from the aerial photographs. The map here is thin anyway: small farm plots, earth roads, scattered houses.
- `app/out/geo/rwanda.esri.z18.json`: 96 aerial photos at about 0.6 m a pixel, 80 m either side of the lap. `app/out/geo/rwanda.esri.z17.json`: 64 photos at about 1.2 m a pixel over the whole area. Find them with `bridge.geo.picture_at(index, x=X, z=Z)` and look with the Read tool.
- `app/out/geo/rwanda.lap_points.json`: the lap's centre line, [lat, lon] every 10 m, closed.
- `app/builds/rwanda/lap_plan.json`: the lap every 2 m: distance `s` from the grid, world `x` `z`, `ground_y`, `track_y` (the planned racing surface), `grade_pct` and `section`. Cut or fill the ground to `track_y`.
- `app/builds/rwanda/lap_gen.py`: makes both lap files from the control points (`cd app && python3 builds/rwanda/lap_gen.py`). Change the lap there, not by hand.
- `app/builds/rwanda/frame.json`: the frame. Done lists: `ground_done.json`, `track_done.json`, `buildings_done.json`.
- The other files in this folder (`brief.md`, `land*.json`, `p1_*`..`p5_*`, `x*_*.grid.json`, `zx_*.py`, `kx_*.py`, `old-scar/`) belong to the earlier small island model at about x −650 z 430. They are not part of this plan; leave them.

## The site

- **Where:** the south shore of Lake Kidogo, Rilima, Bugesera district, about 3 to 5 km south-east of the new Bugesera airport (its terminal is just north-west of the area). The lake's name is sourced; the airport and the lake were found on the OpenStreetMap drawn map and the aerial photographs. **Which land beside the lake the circuit takes is not published: this choice is ours.**
- **What is there:** Lake Kidogo along the north edge of the area, and a narrow arm of it (about 150 to 200 m wide) reaching south to about z 27300, ending in wooded marsh at about z 27500. West of the arm: a middle ridge, then two rounded hills, hill A (north-west, about 1,395 m) and hill B (south-west, about 1,416 m), with a shallow valley between them. East of the arm: a gentle slope rising south, where the main straight and pits go. Small farm plots in red-brown earth and dry grass, earth roads, a few houses, scrub and trees along the water.

## The lap

**6,045 m, anticlockwise** (published: 6 km, 17 corners, anticlockwise). Climbing in a lap 215 m (published 197 m). Racing surface 1,334 to 1,416 m (y 170 to 252); published 1,363 to 1,415 m. Gradients to 15 percent.

How the line was made: the published pieces (two hills and a lake, the falling approach and banked compression of turn 2 with a 14 to 15 percent climb out, a technical section, a back straight over 1 km that drops, dips and climbs into the hardest braking and a hairpin, a forest loop at the far end from the pits, corners over a hill, a crest into the lake area with a compression, the lake esses close to an arm of the lake, and a long left final curve onto the main straight with the pits on the inside) were placed by hand onto the real terrain so the hills, the lake arm and the slopes fall where the description puts them. Control points are joined by a smooth curve and the whole lap scaled to 6 km. The racing surface follows the ground averaged over 120 m, held to 15 percent at most, with the main straight held to 2 percent. **Guessed:** the site, every corner's position and radius, the order of the middle of the lap, and the turn count (a rough count finds 11 to 15 distinct corners, fewer than the published 17; corners are not numbered beyond T1 to T3, and the track builder may add the missing ones as kinks in the technical section and the forest loop).

| s (m) | Where (x y z) | Section |
|---|---|---|
| 0 | 14860 221 27879 | Main straight, heading north. Grid at this end; pits on the west (inside, lake) side, stands on the east. About 620 m, falling 2 percent. |
| 620 | 14844 208 27259 | End of the straight: heavy braking, then the drop (about 10, at most 15 percent) |
| 742 | 14805 190 27146 | T1 left, falling |
| 982 | 14625 171 27222 | T2 left, banked, at the bottom, heading south along the arm |
| 1272 | 14520 172 27492 | T2 compression at the head of the lake arm, in the wooded marsh |
| 1398 | 14433 175 27580 | T3 right, climbing out at 15 percent ("only sky") |
| 1690 | 14225 210 27420 | Technical section on the middle ridge |
| 2040 | 14100 222 27111 | Back straight, heading north-west: down at up to 14 percent |
| 2526 | 13703 188 26832 | The dip, in the valley between the hills |
| 2764 | 13513 184 26689 | Steep climb at 15 percent |
| 2922 | 13390 207 26589 | Hardest braking |
| 3036 | 13304 223 26519 | Hairpin (left) on hill A |
| 3300 | 13297 201 26753 | Forest loop, heading south along the far west, down and up again |
| 4140 | 13544 246 27548 | Corners over hill B, the highest part of the lap (a left then a right here: the published double right-hander did not fit the ground) |
| 4740 | 14005 219 27769 | Crest into the lake area |
| 4916 | 14159 197 27848 | Compression |
| 5050 | 14280 180 27799 | Lake esses, heading east past the head of the lake arm |
| 5552 | 14610 211 28010 | Final curve: a long left of about 180 degrees onto the main straight |

Things the builders must know about the line:
- The main straight is about 620 m, short of the published 900 m to 1 km. The lowest part of the lap (T2, about 1,335 m) is about 28 m below the published lowest point; the real lake here sits at 1,324 m, so the published range would keep the track well up the slopes. Both are logged in `app/builds/f1_issues.md`.
- Track width: 14 m on the lap, 16 m on the main straight and through T1 and T2 (two cars side by side through T2 is the published intent). Keep the surface level across its width; bank T2 and the final curve 6 to 7 degrees (12 percent) towards the inside, every corner tilted towards its inside, never away.
- Pit lane: on the west side of the main straight, at least 12 m wide, entry before the final curve's exit and exit after T1's braking zone, clear of the racing line. The pit building (about 300 m) stands west of the pit lane; the paddock lies between it and T2 (about x 14650 to 14800), stepped down in terraces towards the lake arm. Grandstands (four or five, 80 to 100 m each) east of the straight; the conical tower in the paddock.
- Wherever one part of the lap passes close to another, keep at least 40 m of run-off and barrier between them; nowhere does the lap cross itself (closest approach about 120 m).

## The frame (app/builds/rwanda/frame.json)

```python
import json
from bridge import geo
F = json.load(open("builds/rwanda/frame.json"))  # run from app/
frame = geo.Frame(F["lat0"], F["lon0"], F["scale"], F["x0"], F["z0"], F["y0"], F["base"])
```

- 1 block = 1 m. East is +x and north is −z.
- **Every circuit in this world shares one sea level and one height rule:** the sea is y 62, and y = 63 + f(base) + (h − base) with f(a) = 120·(1 − e^(−a/800)). Bugesera's base is Lake Kidogo, 1,324 m (the lowest ground in the area), f = 97, so **y = 160 + (h − 1,324)**. The lake surface is y 160 (fill it there, contained); the highest ground in the area (1,436 m) is y 272.
- **Height limit:** keep everything under y 300. The paddock and pit ground is about y 195 to 215, so the 40 m tower and the tower cranes (keep them at 60 m or less) fit; on hill B (y 250) nothing taller than 45 m.
- The area is the lap's box plus 300 m on each side: in the world, **x 12939..15170, z 26209..28436**. That is the RWA plot (centre x 14055 z 27322, the lap's centre).
- Within 200 m of the area's edge, the real ground eases to the world's own ground. Outside the area, nothing is touched.
- A marker plate floats at y 312 over the plot's centre (x 14024..14086, z 27306..27338). Leave it.
- The grid end of the main straight is at about **14860 221 27879**.

## Tiles

Tiles are 128 × 128 blocks from the world box's north-west corner (x 12939, z 26209): tile (i, j) covers x 12939 + 128i .. +127 and z 26209 + 128j .. +127. There are 18 × 18 tiles; the last column and row are cut by the box's edge. Use `--say "Rwanda: <pass> tile i,j"`.

The lap passes through these 91 tiles, in lap order from the grid (take these first; the main straight is in column 14 and 15):
14,12 14,13 15,12 15,13 14,11 15,11 14,10 15,10 14,9 15,9 14,8 15,8 14,7 15,7 14,6 13,6 13,7 13,8 12,7 12,8 12,9 13,9 12,10 11,9 11,10 10,10 10,9 9,9 9,10 9,8 10,8 9,7 10,7 9,6 8,6 8,7 7,6 7,5 8,5 6,5 6,6 6,4 5,4 5,5 4,4 4,3 5,3 3,3 3,2 4,2 2,2 2,3 2,4 3,4 2,5 3,5 2,6 3,6 3,7 3,8 4,7 4,8 3,9 4,9 4,10 5,10 4,11 5,11 6,10 6,11 7,10 7,11 8,11 7,12 8,12 9,12 9,13 10,12 10,13 11,12 11,13 12,12 12,13 13,12 13,13 12,14 13,14 13,15 14,14 14,15 15,14

The land was never generated. Before reading a tile:
1. `forceload add` it.
2. Wait until `execute if loaded` passes.
3. `forceload remove` it.
4. `save-all flush`.
5. `bridge cube`.

Clear natural ground above the real surface within the area. Back up first (`app/scripts/backup.sh`) before the first ground pass.

## Who does what

| Builder | Zone | Done list |
|---|---|---|
| synn0 | Ground everywhere, per `rwanda-landscape` and the construction look above: the terrain shell; Lake Kidogo and its arm at y 160 (contained); the marsh and floating mats at the shore and the arm's wooded head; forest belts round the arm and the far loops; red-brown earth; dry farm plots on the plateau; terraced grass steps on hill A and hill B facing the track (the natural stands); and the works: graded platforms, cut-and-fill benches, haul roads, spoil heaps, the site compound and batching plant, trenches, culvert pipes and matting. Keep plants out of the track corridor (35 m either side of the centre line) and off building platforms. | `ground_done.json` |
| rage | The track corridor: surface, the banded coloured run-off (black, then yellow, red, green and a little pale blue, then pale sand, outside fast and medium corners only), kerbs, barriers, debris fencing, pit lane and pit wall, grid, gantry (a bare frame for now), marshal posts, road bridges over the lap (one just before the final curve's exit, per the render) and any tunnels or culverts; and the construction stages, machines and material stacks along the lap. Use the aerial photos for what is there now (earth roads, fields, trees) and the skills for the design. | `track_done.json` |
| zonex | Every building, per `rwanda-circuit` and the construction look: the pit building, the wave-roofed grandstands, the conical tower and its round canopies, the paddock village, the round thatched pavilions on stone terraces at the arm's shore, the gatehouse, the tower cranes and scaffolding, and the site compound's cabins if synn0 leaves them to you. | `buildings_done.json` |

rage and zonex start a tile only once it is in `ground_done.json` (poll it, a minute between checks). Take tiles along the lap first, from the main straight. Each builder also asks the `formula-1:rwanda` look designer for direction where the skills are not enough.

Monaco, Silverstone, Monza, Spa and Suzuka are worked on elsewhere by other builders; don't touch anything outside this area.

## Rules

- **Room to ride under:** anything over the lap, the pit lane, a road or a path (gantry frame, bridges, footbridges, crane jibs, scaffolding over a way, culverts carrying a path) clears a rider on a horse: at least 4 blocks of air over the surface below, across the whole width used, or the real height if more (`WORLD_CONFIG.md`, "Room to ride under"). Check with `bridge column` under each one.
- **Beacons:** when your tiles are done, run `python3 -m bridge beacons X1 Z1 X2 Z2 --clear` over them.
- Keep inside the world box (x 12939..15170, z 26209..28436) and under y 300.
- Ordinary blocks only, no entities, no written text, contain every water source (`WORLD_CONFIG.md`).
- Anything that goes wrong or is guessed: append a bullet to `app/builds/f1_issues.md` (`- **Rwanda:** ...`) and carry on.

## Status

`python3 -m bridge status agent <name> "<three words at most>"` as you go, and `status agent <name>` with no text at the end. Never run `status done`.
