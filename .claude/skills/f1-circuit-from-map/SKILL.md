---
name: f1-circuit-from-map
description: Use when a real Formula 1 circuit is recreated in the world in detail (Spa, Monaco, Silverstone, Suzuka, Monza, Interlagos, Marina Bay, Zandvoort and the rest) - the track at real size on its real ground, with its pit building, grandstands, bridges and the landmarks that make it recognisable.
---

# A real Formula 1 circuit

The goal is that someone who knows the circuit recognises it at once: the lap's
shape, its climbs and drops, and the landmarks along it. Read `real-world-data`,
`real-terrain` and `osm-structures` first: they cover the go, the fetching, the
`Frame`, the ground and the buildings. This skill is the order of work and what
matters for a circuit. The current process is `docs/circuit-build-process.md`
and the data and its sources are in `docs/circuit-data.md`; where they differ
from this skill, they win.

## Before building

1. **The go.** Ask once whether you may fetch this circuit from OpenStreetMap
   and the terrain tiles, unless the request already says to use real map data.
   Name the circuit in the question.
2. **Find it.** Run `bridge geo find "<circuit name>" --online`. Take the
   circuit's own box, not the town's. Widen it by 300 to 500 m, so the
   grandstands, paddock, car parks and the land around them are inside.
3. **Fetch** `geo osm` and `geo terrain --scale 4` for the box, with the same
   `--name`.
4. **Read the lap.**
   - Every `highway=raceway` way in the data, with its `name` and other tags
     (pit lane, alternative layouts, karting, and the old circuit at Spa or
     Monza).
   - Chain the ways of the current Formula 1 layout into one closed loop.
   - Its length should be the published lap length within about 2%. If it is
     not, a way is missing or a wrong one is included.
   - Ask the `formula-1:f1` agent for the published length and the corner
     names.
5. **Size it.**
   - Use real scale, 1 block = 1 m. A 4 to 7 km lap fits in a box of about 1.5
     to 2.5 km.
   - Check the height range: base at the lowest ground (about y 64), with the
     highest ground plus the tallest building under y 300. Spa's rise of about
     100 m fits.
   - Choose an empty part of the world for the box (`bridge list`, `column`).

## Order of work

Work in tiles of about 128 × 128 blocks. Each tile is its own cube with its own
passes, so the circuit grows across the world while it is built.

1. **Ground** (`real-terrain`): real heights with smooth slopes. At Spa, Eau
   Rouge, Raidillon and the run down to Les Combes are the circuit, so check
   their heights against the data.
2. **The track:**
   - The racing surface, 12 to 15 m wide or the `width` tag, held level across
     its width.
   - Red and white kerbs on the inside and outside of each corner's apex and
     exit.
   - The white edge lines, the start and finish line, and the grid boxes. The
     grid is staggered at 8 m per slot (ask `formula-1:f1`).
   - The pit lane and its entry and exit lines.
3. **Run-off and barriers:**
   - Asphalt run-off (with coloured bands where the circuit has them) and
     gravel traps on the outside of fast corners.
   - Tyre walls and armco or concrete walls.
   - Catch fencing on posts.
   - The map seldom has these. Use photographs and knowledge, corner by
     corner.
4. **The pit and paddock:**
   - The pit building's footprint and height from the map. Garages open onto
     the pit lane, with the race control and podium where they really are.
   - The paddock behind, with team buildings and motorhomes as plain volumes.
5. **Grandstands:**
   - Footprints, heights and roofs from the map (`building=grandstand`, or
     `min_height` for roofs).
   - Seats rising in rows, with the roof's shape and colour from photographs.
6. **Landmarks.** These make it recognisable, so give each one a pass of its
   own and its own photographs:
   - **Spa:** Eau Rouge and Raidillon with the Raidillon grandstand, the
     Bus Stop, La Source hairpin, and the forest all around.
   - **Monaco:** the harbour with its yachts, the tunnel under the Fairmont,
     Casino Square and the casino's façade, Sainte Dévote and the swimming
     pool.
   - **Silverstone:** the Wing pit building, Copse, Maggotts and Becketts,
     and the old airfield runways.
   - **Suzuka:** the figure-of-eight crossover bridge, the Ferris wheel, and
     the S-curves.
   - **Monza:** the old banking, the Parabolica, and the royal park's trees.
   - **Interlagos:** the Senna S, and the bowl with grandstands on the bank.
   - **Marina Bay:** the Singapore Flyer, the Marina Bay Sands towers, and the
     night lights.
   - **Zandvoort:** the banked Hugenholtz and Arie Luyendyk corners, and the
     dunes.
   - Build each from its map footprint and height, then shape it from
     photographs. A landmark's photographs are a reference for its form and
     colour, not something to copy as a picture.
7. **Surroundings:** trees (`natural=tree` and `wood`), lakes and rivers,
   roads to the circuit, car parks, and the town's edge where it shows from
   the track. Keep them simpler the further they are from the track.
8. **Lights and life:** floodlights for a night race, marshal posts with
   their light panels, and the start gantry over the grid (ask
   `formula-1:f1`). Team colours and sponsors only through the team agents
   (`formula-1:mclaren`, `formula-1:williams`).

## Checks

- **The lap:** walk or fly it with `bridge go` at a few corners. Each corner
  should sit where the map puts it, and its height should match `real-terrain`.
- **The whole:**
  - From the air (an elevation picture from the grid), the lap's outline
    should match the map's.
  - The `formula-1:f1` agent reviews the grid, pit lane, start lights and
    marshal posts.
  - `world-check` reviews the rules (fluids, what stands on what).
  - **Room to ride under:** the start gantry, every bridge, footbridge and
    tunnel over the lap, the pit lane or a road clears a rider on a horse:
    at least 5 blocks of air, or the real height if more (`bridge column`
    under each one).
  - **No beacons left:** `bridge beacons X1 Z1 X2 Z2 --clear` over the
    circuit's world box once the last tile is in.
- **Reply:** the lap length in blocks against the published length, the
  landmarks built, what was guessed, and the attribution line from
  `real-world-data`.
