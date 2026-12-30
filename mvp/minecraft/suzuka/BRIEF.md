# Suzuka at half a metre a block: shared brief

The real Suzuka Circuit, 2025-26 layout, on a clear morning of the April race weekend, **cherry trees in full bloom**, stands empty, no cars on the
track. One block is half a metre: a door is 4 blocks, a storey 7 to 10, a seat row 1 or 2 deep. It is walked, driven and flown through, and seen from Bedrock as well as Java.

Nothing here touches a Minecraft world. Each builder writes one script `mvp/minecraft/suzuka/<layer>.py` that saves one or more layers
(`kit.Layer(name, owner)` … `.save()`); they are joined, checked and only then written into a new, empty world. Rerunning your script must give the same result (seed random numbers).

## Tools (run from `mvp/minecraft/`, always this Python: `../geopackage/.venv/bin/python -W ignore`)
- `kit.py`: read it first. `Site()` holds the plan as arrays (`top` ground block y, `cls` kind of ground, `own`, `lap`, `lat`, `canopy`, `rgb`), `cells(shape)`, `on_lap(lap, left)`;
  `features()` / `features(SURROUND)` give the maps already in block coordinates; `geom()`; `Layer.put/box/columns`; `text()` for lettering; `heights()`.
- `VOL=<you> … compose.py [layers…]` joins the ground and the named layers (all by default) into your own volume; about 25 s.
- `VOL=<you> … render.py out.png` with `--lap M`, `--look X Y Z --from X Y Z`, `--at … --yaw --pitch`, or `--map X0 Z0 X1 Z1`: a picture in seconds. **Look at your work with Read, compare it with photographs, fix it, look again.** Keep pictures in the scratch folder you are given.
- Fences, walls, panes and iron bars: write the plain name, they are joined afterwards. Leaves become persistent by themselves. Stairs, slabs, logs, doors need their states.

## Frame
x = 2 × metres past the finish line along the main straight (race direction +x), z = 2 × metres to the RIGHT of it (the pits are at +z, the main stand at −z), y = 2 × metres above sea level.
`top` is the y of the ground's top solid block, so things stand from `top + 1`. The track's surface at the finish line is y 76. True north is (dx −0.77, dz −0.64). World y runs to 316.

## Sources (all on this computer; nothing needs downloading)
- `data/circuits/suzuka/circuit.geojson` and `surroundings.geojson` (never change them); facts by id through the agent files of `circuits:suzuka` (`plugins/circuits/…suzuka…`).
- `data/heights/suzuka/HEIGHTS.md` and `heights.json`: building and stand heights, with how sure each is. Follow these over anything else.
- `data/heights/suzuka/photos/NN.jpg` with `credits.json` (titles): 82 real photographs. Pick by title, look at the ones that show your part.
- `data/heights/suzuka/noribento-suzuka-3d/data/*.ts`: a fan's very detailed description of the facilities (stands, pit building, barriers, kerbs, signs, trees, colours) as plain data: **read it, never run it**.
  Its `s` is our lap metres minus 240 (add 240, wrap at 5807); its lateral is + left like ours. Its heights lose to ours. `mvp/heights/ts_literals.py` reads its tables.
- `data/geopackage/suzuka/derived/esri.tif` (2025 aerial photograph; already on the grid as `site.rgb`: crop and look at it).

## Rules
- Ordinary blocks only, no entities, no command or structure blocks, nothing that only works with a mod. `WORLD_CONFIG.md` has the world's rules.
- **Nothing floats**: every part is joined face to face down to the ground. At least 5 clear blocks of air under anything over track, pit lane, road or path; 10 or more over the race track except where the real thing is lower.
- Track blocks are only for the race track: `smooth_basalt` asphalt, `polished_basalt` racing line, `white_concrete` paint, `nether_wart_block` kerb red, `lodestone` and `chiseled_tuff` buried markers. Everyone else uses other whites (quartz, calcite, white wool, white terracotta), greys and reds.
- **One owner a column.** `site.own`: 1 track (all between the barriers, and the barriers), 2 pit building, 3 stands, 4 buildings, 5 landmarks, 6 roads, 7 water, 0 free. Build only where you own; you may reach over another's column only high above it (a roof, a gantry beam). If you must take ground, say so in your answer.
- Ground changes (steps, terraces, footings) belong in your layer: carve with "air", fill with blocks. Meet the plan's `top` at your edge, with no cliff and no hole.
- Real words where the real thing has them (SUZUKA CIRCUIT, stand letters, corner names, sponsor boards seen in the photographs), as block lettering facing the right way round.
- Do not fake what nobody knows: choose the plain likely thing and list it as a guess.

## What the half-metre Monaco was criticised for: do not repeat
Garages too shallow for a car (11 blocks) · stands with several rows on one level, no way in or out, solid backs · bridges and towers with no stairs · fences closing the garages off from the pit lane · every kerb the same ·
flat blank roofs and walls, one repeated facade · speckled noise instead of clear patches · contour rings on roofs · gaps that show the void · copies side by side · steps in the pit lane.

## Who builds what
| Layer (script) | Who | What |
|---|---|---|
| `track` | adamsapple | road surface, lines, grid, kerbs, run-off, gravel, pit lane surface, barriers, debris fences, gantries, light panels, marshal posts, boards, kart track surface |
| `pits` | keralis | pit building, pit wall stands, team offices and paddock, centre house, control tower |
| `stands` | keralis (second) | all grandstands, V1/V2/VIP Suite |
| `landmarks`, `tunnels` | rage | Ferris wheel, Leader Tower, big screens, crossover bridge, ways under the track, footbridges |
| `buildings`, `roads` | erbkamm | the other 270 buildings, the park, roads, car parks, walls, fences, lamps |
| `land`, `trees` + `ground_palette.json` | scar | ground texture, woods, hedges, ponds, cherry trees, the outer slope |

## Your answer
A few lines: what you built, block count, what is a guess, what you would still improve, and anything another builder must know. No long report.
