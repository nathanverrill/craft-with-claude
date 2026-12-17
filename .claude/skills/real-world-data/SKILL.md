---
name: real-world-data
description: Use when a build should match a real place - its layout, buildings, roads, water, trees or the shape of its ground - from OpenStreetMap and open terrain data (a real circuit, a city block, a landmark and its setting). Covers asking for the go, fetching with `bridge geo`, putting latitude and longitude into the world, scale, and attribution.
---

# Real places from open map data

`python3 -m bridge geo` gets three things about a real place and keeps them in
`app/out/geo/`. Every fetch is kept, so a place is fetched once.

| Command | Source | What you get |
|---|---|---|
| `geo find "<place>"` | Nominatim (OpenStreetMap search) | points and bounding boxes `[south, west, north, east]` for the name |
| `geo osm --bbox S W N E --name N` | Overpass API (OpenStreetMap data) | `N.osm.json`: every building, building part, road, railway, raceway, waterway, natural feature, land use, barrier and tree in the box, with tags and outlines |
| `geo terrain --bbox S W N E --scale M --name N` | Terrain tiles (Tilezen, AWS Open Data) | `N.terrain.json`: ground height in metres above sea level every `M` metres, rows north to south |

`--at LAT LON --size METRES` can stand in for `--bbox`.

## Choose the best source first

Before building a real place, check what data exists for it and use the most
authoritative source that is also efficient: official, measured, openly
licensed, and served whole (a tile or grid service fetched once and kept)
rather than guessed piece by piece. The defaults above are the fallback, not
the first choice.

- **Heights:** a national laser scan (LiDAR) beats global terrain tiles. Monaco
  and France use IGN LiDAR HD (`geo.ign_heights`, 50 cm): its "surface" layer
  minus its "ground" layer gives every building's and tree's real height in one
  pass, with no per-building guessing. Candidates to check elsewhere include
  USGS 3DEP (United States), the Environment Agency's national LiDAR (England),
  AHN (Netherlands), swisstopo swissALTI3D (Switzerland), GSI elevation
  (Japan) and Spain's PNOA LiDAR; confirm each one's coverage, resolution and
  licence before use.
- **Buildings:** official footprints with heights (a national cadastre or
  building register) beat outlines with guessed heights; OpenStreetMap is the
  fallback, and a laser-scan surface can supply the heights it lacks.
- **Detail:** aerial photographs (`bridge geo pictures`) settle kerbs, paint,
  roof colours and tree lines.
- **Efficiency:** one grid or tile request over the whole area, cached in
  `app/out/geo/`, and a script that turns it into blocks. Never an agent
  sampling heights or tracing outlines by hand.
- **Asking and credit:** each new source is a new service, so it needs the
  person's go like any fetch (below), and its licence and credit line go in
  the reply and the build's credit (as `IGN_CREDIT` does).
- **Not these:** Google Maps' 3D view captured with a graphics debugger,
  models ripped from games, and other people's builds or track mods without
  their permission and licence. `docs/circuit-build-plan.md` ("Sources seen in
  Minecraft F1 videos") lists what the circuit-building creators use and what
  replaces each here.

## The go comes first

This project contacts nothing but Anthropic unless the person says yes. So:

- **Without `--online` nothing is fetched**, and the command stops with "Not
  fetched". Add `--online` only once the person has agreed to contacting
  OpenStreetMap and the terrain tiles for this place.
- **Asking:** say in one question which services and which place, for example:
  "May I fetch Spa-Francorchamps from OpenStreetMap and the open terrain tiles?"
  A request that already says to use real map data ("from OpenStreetMap", "with
  the real terrain") is the go for that place.
- **A builder agent never asks and never adds `--online` itself.** It fetches
  only when its brief says the go was given, and for which place. Otherwise it
  works from files already in `app/out/geo/`.
- **What is sent:** only the place name or the box, with a generic user agent.
  Never the person's name, address, email or project.
- **Being polite:** Nominatim allows at most one request a second, and the
  bridge waits for that. Don't loop `geo find` over many names. Split a very
  large area (over about 5 km) into a few boxes for Overpass.

## Into the world: `Frame`

In a generator (Python, with `app/` on the path), import from `bridge.geo`:
`Frame`, `footprint`, `line`, `height` and `metres`.

```python
from bridge.geo import Frame, footprint, line, height
f = Frame(lat0, lon0, scale=1.0, x0=X, z0=Z, y0=64, base=lowest_ground_m)
x, z = f.block(lat, lon)        # east is +x, north is -z
y = f.y(metres_above_sea)       # base lands on y0
cells = footprint(f, outline)   # world columns inside an outline of [lat, lon]
road = line(f, points)          # world columns along a path, in order
```

- **Scale:** 1 block = `scale` metres. Use 1.0 (real size) whenever it fits:
  real places read right only at real size. Go coarser only for areas bigger
  than about 8 km across.
- **Height:** the world's blocks run from y −64 to 319, which is 383 m.
  - Pick `base` (usually the lowest ground in the area) so the land sits near
    y 64. That leaves room for hills, and for buildings on top.
  - `vscale` defaults to `scale`. Keep it, unless the ground's rise plus the
    tallest building won't fit.
- **The place in the world:** choose `x0, z0` on open land or sea, away from
  other builds (`bridge list`). Survey it with `bridge column` or
  `bridge cube`, as for any build.

## Building it

Work as for any designed build: a cube, a sketch first, passes, `put`, and
`compare`. A real place is big, so:

- **Build in tiles** of about 64 to 128 blocks a side. Each tile is its own
  cube and its own passes, in this order:
  1. Ground (`real-terrain`).
  2. Water.
  3. Roads and tracks.
  4. Buildings (`osm-structures`).
  5. Trees and details.
- **Fill in from the map.** Draw an outline from the data, not by eye. Then
  add what the map lacks (facades, roofs, colours) from photographs and
  knowledge.
- **Mark guesses.** OpenStreetMap is uneven: some buildings have heights,
  levels, roof shapes and colours, and many have only an outline. When a value
  is guessed, say so in your reply.

## Attribution

Map data is © OpenStreetMap contributors (ODbL), and the terrain is from the
Tilezen joerd sources. Say this in the reply for any build made from them. The
build's credit book can carry it too, since the bridge writes that book.
Written text in the world is otherwise not allowed (`WORLD_CONFIG.md`).

## Related skills

- `real-terrain`: shaping the ground from the terrain heights.
- `osm-structures`: buildings, roads, water and trees from the map's tags.
- `f1-circuit-from-map`: a real Formula 1 circuit end to end.
