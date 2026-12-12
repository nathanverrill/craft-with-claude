---
name: aerial-reference
description: Use when a real place is built and the details the map data leaves out - kerbs, run-off, gravel traps, barriers, paint, roof colours, car parks, tree lines - should match what is really there, using aerial photographs (or the drawn OpenStreetMap map) fetched as tiles with `bridge geo pictures` and looked at as a guide.
---

# Aerial photographs as a guide

The map data (`osm-structures`) gives outlines and heights. Aerial photographs
show what the map leaves out:

- the red and white kerbs, and how long they run;
- asphalt run-off against gravel against grass;
- tyre walls, armco and fence lines;
- the colours of roofs and grandstand seats;
- paint on the track, car park layouts;
- where the trees stand.

Use them as a **guide you look at**. Never paste a photograph into the world
as a picture (a mural or pixel map), and never publish one.

First read `real-world-data`: it covers the go, the `Frame` and attribution.

## Sources

`python3 -m bridge geo sources` lists them with their terms.

| Source | Covers | Detail | Notes |
|---|---|---|---|
| `esri` | worldwide | zoom 18 to 19, about 0.3 to 0.6 m a pixel | Esri's World Imagery. Esri allows it as a reference for tracing OpenStreetMap, which is exactly this use. Credit "Imagery © Esri, Maxar, Earthstar Geographics" |
| `ign` | France (Paul Ricard, Magny-Cours) | zoom 19 | open licence, with credit |
| `pdok` | the Netherlands (Zandvoort) | zoom 19 | open data, with credit |
| `gsi` | Japan (Suzuka, Fuji) | zoom 18 | free, with credit |
| `usgs` | United States (Austin, Miami, Las Vegas) | zoom 16 | public domain, coarser |
| `s2` | worldwide | 10 m a pixel | too coarse for kerbs; only for land cover |
| `osm` | worldwide | drawn map | the map itself, not a photograph. Light use only: no bulk downloads, a few dozen tiles at most |

Prefer a country's own open aerial photographs where they exist, and `esri`
elsewhere. Some templates (`pdok`, `ign`) may change. If a fetch fails, say so,
and try `esri`.

## Fetching

The go comes first, as for any fetch. Name the source in the question, for
example: "May I fetch aerial photographs of Spa from Esri World Imagery?"

```
python3 -m bridge geo pictures --source esri --zoom 18 \
    --path app/out/geo/spa.lap_points.json --buffer 60 \
    --frame app/builds/spa/frame.json --name spa --online
```

- **`--path` and `--buffer`:** a JSON list of [lat, lon] points (the track's
  centre line). Only tiles within `--buffer` metres of it are fetched, which
  is far fewer than the whole box. `--bbox S W N E` covers a box instead, for
  the paddock or a landmark.
- **Zoom:** 18 is about 0.4 m a pixel at 50° north (one tile is about 100 m),
  plenty for kerbs. Zoom 17 is half the detail and a quarter of the tiles.
- **The cap:** a run never fetches more than 400 tiles. Tiles are kept in
  `app/out/geo/tiles/`, so nothing is fetched twice.
- **`--frame`:** gives each tile its world box. The index
  (`app/out/geo/spa.esri.z18.json`) lists each tile's file, its
  `[south, west, north, east]` and its `world` box `[west x, north z, east x,
  south z]`.

## Looking

- **Finding a tile:** `bridge.geo.picture_at(index, lat, lon)` or
  `picture_at(index, x=X, z=Z)` gives the tile files showing a spot. Open them
  with the Read tool to see them. North is up and east is right, the same as
  −z up and +x right in the world.
- **Measuring:** one pixel is `metres_per_pixel` (in the index), which at
  1 block = 1 m is that many blocks. A tile is 256 pixels. Count pixels to
  measure a kerb's length or a run-off's width, then place it in the world by
  the tile's world box.
- **Corner by corner on a circuit:** look at each corner's tiles, then write
  down:
  - each kerb's start and end along the track, and its side;
  - the run-off (asphalt, gravel or grass) and its width;
  - where the tyre walls and barriers stand;
  - any coloured asphalt bands.
  Then build to that list. Note where the picture disagrees with the map, and
  believe the picture: it is newer and shows more.
- **Limits:**
  - Photographs show surfaces, not heights. Heights come from `real-terrain`
    and `osm-structures`.
  - Trees hide what's under them.
  - A photograph can be a few years old, so recent changes to a circuit may
    not show.

## Credit

Give the source's credit line (in the index) in the reply, alongside the map
data's attribution.
