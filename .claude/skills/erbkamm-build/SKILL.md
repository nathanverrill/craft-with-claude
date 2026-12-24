---
name: erbkamm-build
description: Louis Erbkamm's map-to-Minecraft technique. Use whenever a real town, district or landscape is built from OpenStreetMap data - choosing the area and scale, auditing what is mapped, the order of layers and which wins a column, repeatable guesses for missing tags, joining split outlines, splitting a big area into tiles, checking the result and crediting the data.
research:
  - docs/builders/erbkamm.md
---

# Building a real place by rules

The method of the Arnis generator, carried out with this project's tools.
Fetching, the go, `Frame` and credit are in `real-world-data`; tags to outlines in
`osm-structures`. This skill adds the decisions between them.

| Part | Skill |
|---|---|
| heights, water levels, land cover, trees | `erbkamm-ground` |
| roads, streets, rails, bridges, tunnels, barriers, street furniture | `erbkamm-ways` |
| heights, roofs, walls, parts, interiors, landmarks | `erbkamm-buildings` |

## The five rules

1. **One rule per kind of thing.** Fix a rule, not a block. If one bench is
   wrong, all are.
2. **The map wins.** A mapped tag always beats a guess, and added detail never
   contradicts it.
3. **First claim keeps the column.** Specific things claim before broad ones, so
   a meadow fills in around the car park inside it.
4. **Guess the same way every time.** A choice depends only on the object's map
   id (or the block's position) and what is being chosen. Never on a clock, an
   unseeded random number or the order of work.
5. **Unmapped means absent** for anything with a place of its own: streets,
   buildings, water, landmarks, named things. Do not invent them; say what is missing.
   Small repeated furniture (lamps, street trees, fences) may be guessed by rule, if
   the brief wants a lived-in street, and is reported as guessed.

## Area and scale

- Start small: a few blocks of streets that hold a bit of everything (buildings,
  water, a bridge, a slope). His own test place was Germany's smallest town.
- **1 block = 1 m.** Buildings and roads stop making sense below about 0.3
  blocks a metre (a road becomes a line, a house a pillar): build land only.
  `Frame`'s `scale` is the other way round, metres a block: 0.3 blocks a metre
  is `scale=3.3`.
- **Distortion.** `Frame` uses one east-west factor for the whole area, so it is
  true along `lat0`; put `lat0` in the middle. At 50 degrees, 2.5 km north or
  south of it, east-west lengths are about 0.05% off, 1 m in 2.5 km. For
  places that must join later, keep one `Frame` for all of them.
- **Directions.** East is +x, north is -z. Turning a city so its streets follow
  the blocks gives straighter fronts (Arnis offers it, off by default). `Frame`
  does not turn; keep true north here unless the brief asks otherwise.
- Take the data wider than the build, by at least the widest object: what
  crosses the edge is cut at the edge, not dropped.

## Order of work

1. **Audit** the file:
   `python3 .claude/skills/erbkamm-build/scripts/map_plan.py audit app/out/geo/<name>.osm.json`.
   It gives the share of buildings with a height, roof and colour, of roads with
   a width, and outlines that do not close.
2. **Decide the guesses** for each gap and write them down.
3. **Ground** heights, then water levels (`erbkamm-ground`).
4. **Claims.** `claims(features, frame, box)` gives every column of a tile to one
   object: buildings, roads, railways, water, then ground areas smallest first.
   Bridges and tunnels claim no ground. A column nobody claims is land cover.
   The script draws tracks 3 wide; widen a ballast bed over free ground later. It does
   not know pavements, kerbs or traffic islands: work those out from the space between
   the fronts (`erbkamm-ways`) and add them yourself. A land-use outline often runs
   across the street: roads win.
5. **Lay ground, roads and water** from the claims, once per column.
6. **Buildings,** parts before outlines (`erbkamm-buildings`).
7. **Bridges and tunnels,** once the levels they cross are fixed.
8. **Barriers, trees, street furniture,** each asking the claims first: no
   trunk or fence in a road, no crown in a wall.
9. **What stands on roofs** last: masts, chimneys, plant.

`bridge put` overwrites what is there, where Arnis leaves it. So work the claims out
first and write each column once; if you put layers separately, put them in the
reverse of the claim order, broad land first.

## Script

In a generator with `app/` and the script's folder on the path:

```python
import map_plan as m
outer, holes, loose = m.rings_of(relation)   # split boundaries joined, blank roles worked out
area = m.cells(frame, feature, box)          # holes out, cut to the tile
road = m.ribbon(frame, way, m.road_width(way["tags"])[0], box)
n, source = m.storeys(building, features)    # mapped | height | around | guess
pick = m.rng(building["id"], "roof")         # seeded for this object and purpose
```

- `bridge.geo.footprint` takes one outer ring and does not join pieces: use
  `cells` for relations. A piece in `loose` never closed: look at it, do not fill it.
- Do not mix `Frame.block` or `line` with `footprint` or `cells`: their z
  differs by one block. Use `xz`, `cells` and `ribbon` together.
- `geo osm` does not ask for lamps, crossings, signals, squares, power, historic,
  tourism or airport features. Absent from the file is not absent from
  the map; ask for them through `bridge.geo.features(bbox, kinds=...)` with the go.

## Big areas

- Tiles as in `real-world-data`. Plan the whole area once (storeys, bridge
  heights, water levels, road heights), save it, and let each tile only read it.
  Two tiles that each decide for themselves disagree at the seam.
- An object crossing a seam is worked out whole and cut twice. Give each tile a
  margin of data, 64 blocks in Arnis.
- Look things up in a table built once, never by searching all objects for each
  block. One slow lookup per lamp slows a whole city.

## Check, then say what is missing

- [ ] `bridge compare` clean on every tile; seams walked.
- [ ] Ten objects picked by id, spread over kinds: place, size and height against
      the map, with `bridge column`.
- [ ] The view from above beside the drawn map or a photograph: anything
      turned, shifted or mirrored?
- [ ] No tree, post or fence in a road; no building over a road except a mapped
      passage; no roof poking through a taller neighbour.
- [ ] Water level, contained, below its banks. Bridges clear what they cross.
- [ ] Nothing famous came out as a plain box (`erbkamm-buildings`).
- [ ] World rules: `WORLD_CONFIG.md`, and `app/generators/floating.py`.
- [ ] A list of what a visitor would miss (a bench, a height, a whole street),
      told to the user as things anyone can add on openstreetmap.org. New data
      needs a new fetch: the bridge keeps the old one.

**Credit** in the reply: "Map data © OpenStreetMap contributors (ODbL)", the
height source, and every other source used, each with its own terms.

## Where this world's rules win

| Arnis does | Here |
|---|---|
| Readable signs as maps in item frames, photo walls, moving cars | No entities, no datapacks. Lettering in blocks where the real place has it |
| `white_concrete` road lines | Kept for race tracks. Use `smooth_quartz` or `calcite` |
| Concrete powder as asphalt | It falls when unsupported and sets beside water. Use `gray_concrete` |
| Raises the build height for mountains | Fixed at 319: see `erbkamm-ground` |
| Fills to bedrock on request | Surface and what holds it up only |
