# Map-to-Minecraft technique - studied from Louis Erbkamm

> Craft with Claude · © 2026 Nathan Verrill · [github.com/nathanverrill/craft-with-claude](https://github.com/nathanverrill/craft-with-claude) · MIT License · Not affiliated with, endorsed by or supported by Anthropic, Microsoft or Mojang.

What the `erbkamm` agent and its skills (`erbkamm-build`, `erbkamm-ground`,
`erbkamm-ways`, `erbkamm-buildings`) are built on. Read 23 December 2026. Louis
Erbkamm is a software developer in Germany who started Arnis in 2022 and is its
sole maintainer. Arnis turns OpenStreetMap and other open data into Minecraft
worlds. This is a study of published words and open-source work (Apache-2.0). It is
not affiliated with or endorsed by him or the project, and nobody speaks as
him. No code was copied and Arnis was not run.

## What kind of source this is

Each item is marked:

- **[said]** his own published words: an interview, a film, an issue comment, a
  post he signed.
- **[design]** how Arnis works, from its wiki, source or a pull request opened from his
  account. It is his project's design; one line may be a contributor's.
- **[others]** made by a contributor, or by another project.
- **[press]** a journalist's or a user's description.
- **[ours]** this project's inference, working value or measurement.

Limits:

- He has published little about taste. Nearly everything here is design read
  from documents and code, not advice he gives to builders.
- Arnis moves fast (3.5.0 in November, 3.6.0 on 21 December 2026). The source was read on
  its main branch that day; figures will drift. The wiki lags behind it: it says water is at
  most 6 deep and stations are not built, while the source allows 10 in open
  water and 3.5.0 added stations. The source is followed.
- He uses GitHub Copilot in maintenance (S1, V1), so a code comment is not taken as his words.
- The code was read in parts, not whole: `buildings.rs` alone is 1.6 MB.

## How he works

- The first prototype took about two weeks on a break from school, in Python and on OpenStreetMap
  only. **[said, reported in S1]** The test place was Arnis, Germany's
  smallest town: small, yet with buildings, streets and water. **[said, S1]**
- The method in one line: ask OpenStreetMap for everything in the area, look up
  each element's coordinates and type, and filter by that. **[said, V1 at 0:00]**
- What is not mapped cannot be placed; structures too detailed for the map come
  from 3D models. **[press, S1]** He asks people to pick a place they know, look for what
  is missing and map it, or report a bug. **[said, S1]**
- The trash bin: he noticed on walks that his worlds had none; the community
  settled on a block. **[press, S1]** The source uses a cauldron. **[design, C]**
- One wrong calculation in street lights can slow a whole city. **[said, S1]**
- For elevation he wanted data that was free, preferably without a key, covered
  the US and Europe, and was ground level with trees and buildings removed. **[said, I66]**
- Large choices are opened for discussion first: the move from Python, and
  elevation. **[said, I42, I325]**
- Contributors are told: stay deterministic, use shared lookups, mind memory,
  test a tag in several countries, take on a tag only if it is used at least 1,000 times. **[design, W-Contributing]**

## Area, scale, projection

- Default: north-west corner at 0,0, east +x, south +z, size measured by
  the haversine formula at the mean latitude, points placed by linear interpolation. **[design, W-Coordinates]**
- One World, for areas that must join: one Web Mercator frame true at its
  origin's latitude, drifting about 2% per 100 km at mid-latitudes. **[design, W-Coordinates]**
- Scale 1.0 is a block a metre; below 0.3 objects are skipped. **[design, W-Coordinates]**
- Turning a world so most walls follow the grid is opt-in and only done when it gains
  enough: a Milan district went from 4% to 78% of wall length on the grid. **[design, PR 1560]**
- `Frame` in this project is the same kind of projection. At 50 degrees, 2.5 km from
  `lat0`, east-west is off by 0.047%, 1.2 m in 2.5 km (sphere). **[ours, computed]**

## Order and who wins

- Sort order: entrances, buildings, highways, waterways, water, barriers, the
  rest, rooftop masts and chimneys, then land use. Among ground-filling areas the smallest goes first. **[design, W-Elements, C]**
- A block is placed only where there is nothing yet, so order decides. **[design, W-Editor]**
- Random choices are seeded from the element id or coordinates, so
  two tiles build the same object alike. **[design, W-Elements, C]**
- Tiles are 512 x 512 with a 64-block margin; very large areas are cut into cells. **[design, W-Workflow]** The
  cells come from Teddy563's Meld. **[others, W-Advanced]**
- Areas split over several open ways are joined into rings; blank roles are worked out
  from the shapes; ways are cut to the area. **[design, W-Workflow]**
- The claim map in `map_plan.py`, with water areas ahead of other areas and bridges left out,
  is our adaptation, because `bridge put` overwrites. **[ours]**

## Ground

- March 2026: eight steps with Gaussian smoothing everywhere and percentile clamping. **[said, S2]**
  December 2026: a fixed valid range because statistics flatten real islands and peaks, a
  5 x 5 median repair, smoothing only in built-up land. **[design, W-Ground]** We follow the later one and
  teach the change. **[ours]**
- Median repair: at least 6 m off and 3 times the local spread; built-up smoothing 30 m;
  banks eased within 25 m and up to 15 m. **[design, C]**
- Relief that does not fit is squeezed evenly; 15 blocks kept free on top. **[design, W-Ground]**
- Land cover is ESA WorldCover 2021, 10 m, eleven classes; the map's
  water and land correct it near shores; the sea comes from it and not from coastlines. **[design, W-Data, W-Ground]**
- Rock from about 27 degrees; snow line about 3000 m in the Alps, 4500 m at the equator; beach
  within 50 m of water. **[design, W-Ground]**
- Water depth: 6 for rivers, 10 for open water. **[design, C]**
- `landuse=residential` paints nothing. **[design, W-Elements]**
- Trees from a canopy height map, 3 m and up; a mapped `height` wins. **[design, W-Data, W-Ground]**
- Elevation began with scd31's branch, which he finished and merged. **[said, I66]** Farmland parcels: Teddy563
  (PR 1264). Much of the land use table: BOBJOEx11g (PRs 859, 860). Crowns kept out of buildings: xCipHanD (PR 861). **[others, R]**

## Ways

- Lane 3.25 m, 3.5 on fast roads; class defaults; parked cars 2.25; cycle lane 1.5;
  waterway widths; lamps every 25; car park bays 4 x 8 with a 5 aisle; tunnel roof 5; bridge headroom 6 road, 5 path, 8 rail, 4 river, 2 stream,
  6 deck; ramps 6 or 3 cells per block. **[design, C]**
- The bridge figures count to the deck, so 6 leaves 5 clear. The rise to 6 for
  paths and used river banks comes from `WORLD_CONFIG.md`. **[ours]**
- Barriers along a road move off it, across it they open. **[design, PR 1404]**
- Sleepers by distance along the track: by world x, north-south tracks got all or none. **[design, PR 1016]** Using
  the same rule for dashes, lamps and piers is **[ours]**.
- Town streets a block below the pavement. **[design, PR 1566]**
- Traffic lights and park benches: luigi052005 (PRs 901, 910, 920). Rail slopes and layers:
  wabalabudabdab (PR 807). **[others, R]**
- Block choices keep Arnis's idea but not always its blocks: concrete powder, white
  concrete, redstone lamps and item frames are replaced. **[ours]**

## Buildings

- Map tags override any inferred style, and new detail is added only where the map is silent. **[design, PR 1395]**
- Storeys: 3 blocks for homes, 4 otherwise, plus 2. Untagged: at least three like
  buildings within 70 or 150 m, else a weighted pick by type and floor area. **[design, C]** Our script uses
  shorter lists of its own. **[ours]**
- Parts replace an outline from half coverage. **[design, C, W-Workflow]** Notre-Dame's 83 plain parts became
  flats with balconies until parts took their building's type. **[design, PR 1559]**
- Roofs by region, age and type; an inferred rise stops at 9 (14 under a nave). **[design, W-Elements, C]**
- Palettes held together over a district. **[design, PR 1395]**
- Interiors are off by default. **[design, W-Settings]**
- Landmarks: 3D models by `3dmr` tag, then a Wikidata index of about 150, then generic models. **[design, W-Elements]**

## What results looked like to users

All **[press]**, older versions, from captions; the pictures were not seen.

- Eiffel Tower as a large brown box with rooms, then a sandstone one, the tower inside it (V2 at 6:25 to 8:18).
  Amsterdam read well from above (V2 at 4:21).
- Buildings of different heights but very plain; where the map had only a road, only a road (V3 at 1:06, 4:35).
- With the first elevation, hills came at last, but the land was a skin in the air
  and a tree stood in a road (V4 at 2:01, 3:03).
- V5 shows only how to run it.

## Other makers

- **Build the Earth** (Terra++) needs one map of the whole planet, so it uses a changed
  Airocean projection: almost no shape distortion, some area distortion, north
  not always up. **[others, T]** For one town a local flat frame is simpler and truer. **[ours]**
- **IGN's Minecraft à la carte** builds from the national survey, by default 2.5 x 2.5 km. **[others, N]** The
  lesson: official data first where it exists, which `real-world-data` already says. **[ours]**
- **FME:** its tutorial page refused us, so nothing is taken from it.

## Measured here

Local files only, with `map_plan.py audit`:

| Area | Buildings with height or levels | Roof shape | Roads with width |
|---|---|---|---|
| Las Vegas | 249 of 1107 | 38 | 0 of 5715 |
| Interlagos | 7991 of 8273 | 3 | 0 of 1083 |
| Baku | 1156 of 2074 | 17 | 11 of 4305 |

`bridge.geo.Frame.block` (and `line`) give z one block further south than
`footprint` for the same point, except exactly on a block edge. Found by comparing them; the
skill tells the agent not to mix them.

## Not found

- Any talk or long interview about method. The film is under two minutes.
- His reasons for particular widths, palettes or odds beyond what comments and pull requests say.
- How well Arnis's guessed heights match real ones; nobody seems to have published a measurement.
- The skills have not yet been tried on a build in the game.

## Sources

| Key | Source |
|---|---|
| S1 | GitHub Blog, Alex Perrault, 3 Nov 2026: <https://github.blog/open-source/maintainers/arnis-turns-any-place-on-earth-into-a-minecraft-world> |
| S2 | AWS Public Sector Blog, Louis Erbkamm and Cristian Chicas, 3 Mar 2026: <https://aws.amazon.com/blogs/publicsector/building-realistic-minecraft-worlds-with-open-data-on-aws-how-arnis-uses-elevation-datasets-at-scale/> |
| V1 | GitHub, "How Arnis turns any place on Earth into a Minecraft world", captions: <https://youtu.be/kyWeV-o1hDE> |
| V2-V5 | Users' walkthroughs, captions: `Ujy37wk_EcE`, `h85keRaJkQc`, `J6Cy6zZzC8k`, `Gjd1vVdE8t8` (`youtu.be/<id>`) |
| W-* | Arnis wiki: Element-Processors, Coordinate-System, Ground-Generation, Data-Sources, WorldEditor-System, Codebase-Architecture-&-Workflow, Contributing, Generation-Settings, Advanced-Features, One-World, FAQ: <https://github.com/louis-e/arnis/wiki> |
| C | Arnis source, main branch: `osm_parser.rs`, `deterministic_rng.rs`, `water_depth.rs`, `elevation/`, and in `element_processing/`: `buildings.rs`, `buildings/levels_around.rs`, `road_width.rs`, `highways.rs`, `bridges.rs`, `bridge_styles.rs`, `barriers.rs`, `railways.rs`, `waterways.rs`, `parking_lots.rs`, `amenities.rs`: <https://github.com/louis-e/arnis> |
| I42, I66, I325 | Issues in the same repository, his comments |
| PR n | Pull requests 1016, 1395, 1404, 1559, 1560, 1566 there |
| R | Release notes 2.5.1 to 3.6.0 there, which name who made what |
| T | Terra++ wiki, Map Projections: <https://github.com/BuildTheEarth/terraplusplus/wiki/Map-Projections> |
| N | IGN, Minecraft à la carte: <https://minecraft.ign.fr/> |

Also read, nothing further taken: the readme, press kit, OpenStreetMap wiki page and Hackaday, 30 Dec 2024. The
press kit says no AI is involved in the generation, only fixed translation of map data.
Map data is © OpenStreetMap contributors, under the ODbL.

## Tried on a real place

23 December 2026. From OpenStreetMap data only, the agent made a 96 x 96 m tile of
Bridport and Montague Streets in Albert Park, Melbourne, as a grid file, and looked
at it in drawn pictures. It was not placed in the world. Outlines, storeys, streets
and two tram tracks came from the map; roofs, walls, kerbs, awnings, trees and lamps
were guessed by rule. It read as an old shopping street. What failed led to rules marked
as ours: measuring the space between the fronts, trams set in a street, slanting
paint, which side is the front. Map data © OpenStreetMap contributors (ODbL).
