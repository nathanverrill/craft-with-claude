---
name: osm-structures
description: Use when buildings, roads, railways, raceways, bridges, barriers, water or trees of a real place are built from OpenStreetMap data (`bridge geo osm`) - reading the tags, turning outlines and heights into blocks, and filling what the map leaves out.
---

# Structures from OpenStreetMap

First read `real-world-data`: it covers the go, the `Frame` and scale.

```
python3 -m bridge geo osm --bbox S W N E --name spa [--online]
```

`app/out/geo/spa.osm.json` holds `features`. Each feature has:
- `kind` (`node`, `way` or `relation`), `id` and `tags`;
- either `points` (a list of [lat, lon]; a closed way's first and last point
  are the same),
- or `rings` with their `roles` (`outer` and `inner`), for a relation.

## Buildings

- **What counts:** a building is a feature with `building=*`. A part of one, at
  its own height (a tower, a stand's roof), has `building:part=*`. When parts
  exist, build the parts, not the outer outline's height.
- **Footprint:** `footprint(frame, points)` for a way. For a relation, use
  `footprint(frame, outer, holes=inner_rings)`.
- **Height:** `bottom, top = height(tags)` gives metres above the ground. It
  reads `height`, `min_height`, `building:levels` (3 m a storey),
  `building:min_level` and `roof:height`. Build from `frame.y(ground) + bottom`
  to `+ top`. `min_height` makes overhangs and raised parts, such as a
  grandstand roof on columns.
- **Roof:**
  - `roof:shape` is flat, gabled, hipped, pyramidal, skillion, dome or round.
  - `roof:direction` and `roof:orientation` say which way a roof runs.
  - Without a shape, use flat for big buildings and gabled for small houses.
- **Colours and materials:** `building:colour`, `roof:colour`,
  `building:material` and `roof:material`, as HTML colours or names. Map them
  to the nearest blocks: concrete and terracotta for paint and render, bricks,
  stone bricks for stone, glass for curtain walls, and copper or iron for
  metal roofs.
- **Kinds that matter for a track:**
  - `building=grandstand`, or `leisure=stadium` with stands;
  - `building=hangar`, `garages` and `commercial` for the pit and paddock
    buildings;
  - `man_made=tower` for timing and control towers;
  - `man_made=bridge` and `bridge=yes` on a way, for walkways and bridges over
    the track.
- **What the map lacks:** windows, facade rhythm, signage, canopies and
  colours. Add these from photographs (the person's own, or Wikimedia Commons
  with the go) and from what you know. Keep the footprint and height from the
  map.

## Roads, tracks and paths

- **Paths:** `line(frame, points)` gives the centre line as columns. Widen it
  to the road's width, at right angles to the line's direction.
- **Width:** `width=*` in metres when tagged. Otherwise use about 7 m for a
  main road (`primary`, `secondary`), 5 m for `residential` and `service`,
  2 m for a `footway`, and 12 to 15 m for a `highway=raceway` that hosts
  Formula 1. Cross-check the width against the outline of any `area:highway`.
- **Surface:** asphalt is gray or black concrete, with a slightly lighter
  centre or racing line; concrete is light gray concrete; cobbles are stone
  bricks or polished andesite; gravel is gravel.
- **Raceways:**
  - `highway=raceway` is a racing track.
  - Check every raceway's `name`, `raceway`, `area`, `layer`, `access` and
    `service` tags. They separate the main circuit from pit lanes, chicane
    variants and the outer loops of other layouts.
  - The whole venue is `leisure=sports_centre` or `leisure=stadium` with
    `sport=motor`. `leisure=track` is for running, cycling and horses.
  - Kerbs, run-off and gravel traps are seldom mapped. Draw them from
    knowledge and photographs: red and white kerbs, then asphalt run-off or
    gravel.
- **Layers and bridges:** `layer=1` or `bridge=yes` on a way lifts it over
  another, and `tunnel=yes` runs it under. Keep the road's height level along
  the bridge.

## Water, land, barriers and trees

- **Water:** `natural=water` (lakes and ponds) and `waterway=riverbank` areas
  fill with water. A `waterway=river`, `stream` or `canal` line widens to its
  `width`, or about 10 m for a river and 3 m for a stream.
- **Land:** `landuse=*` and `natural=*` areas set the ground's blocks (see
  `real-terrain`). `leisure=park` gets grass and paths, and `amenity=parking`
  gets asphalt with markings.
- **Barriers:**
  - `barrier=wall`: stone, or concrete walls along a street circuit.
  - `barrier=guard_rail`: iron bars or light gray walls.
  - `barrier=fence`: iron bars, or glass panes for catch fencing.
  - Each runs its line, 1 block wide.
- **Trees:** `node natural=tree` is one tree, with `height` and `leaf_type` if
  tagged. `natural=tree_row` is a line of trees, and `natural=wood` is a wood
  to fill at a believable spacing. Use the tree style of the region
  (`scar-trees`, `synn0-nature`).

## Order

1. Ground.
2. Water.
3. Roads and tracks.
4. Buildings, by footprint.
5. Building parts and roofs.
6. Barriers.
7. Trees.
8. Details from photographs.

Build tile by tile. After each tile, `compare`, then spot-check a few footprints
with `column` against the map.
