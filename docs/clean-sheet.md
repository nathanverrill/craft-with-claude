# Clean sheet: real places, real events

> Craft with Claude · © 2026 Nathan Verrill · github.com/nathanverrill/craft-with-claude · MIT License · Not affiliated with, endorsed by or supported by Anthropic, Microsoft or Mojang.

A minimum viable product, not production code. Every piece is the simplest thing that works, and
it gets replaced when it doesn't. The old code is reference: we lift a function only when it is
needed, and never carry its structure over.

## Architecture

A new folder of its own, with five parts. Each part is a few scripts, and the parts talk only
through plain files.

```
acquire/    fetch scripts           -> data/raw/<source>/... as fetched, plus data/sources.csv
place/      raw -> the place        -> data/place/<name>/  (metres, no platform)
replay/     raw -> what happened    -> data/event/<name>/  (metres and seconds, no platform)
build/      place -> a platform     -> minecraft/, lego/   (agents design; scripts place)
playback/   event -> a platform     -> minecraft/, lego/
```

Acquire, place and replay never mention Minecraft, LEGO or F1 cars by name.

## The three files that matter

- **The place** (`data/place/<name>/`):
  - `origin.json`: the latitude/longitude of the origin; east, north and up are in metres from it.
  - `ground.f32` and `surface.f32`, with `grid.json` giving their cell size and corner.
  - `route.csv`: distance s, then east, north and up, plus the left and right widths.
  - `features.geojson`: buildings, roads, trees and water, in local metres.
- **The event** (`data/event/<name>/`):
  - `movers.csv`: id, name, team, colour.
  - `tracks/<id>.csv`: time t, then east, north and up, heading, and a `src` column that is
    measured, interpolated or inferred.
  - `event.json`: start time, length, what is missing, and the sources.
- **The placement**, one per platform: `minecraft/placement.json` (scale, x0, z0, y0) or the LEGO
  equivalent. This is the only place where scale exists.

## Worth bringing forward, and why

| From the old project | Why it earns a place |
| --- | --- |
| Raw data in the private data repo (IGN LiDAR, OpenStreetMap, MultiViewer, OpenF1) and its catalogue rows | already fetched, licensed and credited; refetching wastes time and goodwill |
| The IGN and Overpass fetch code in `bridge/geo.py`, and `openf1.py` | proven against those services' quirks and rate limits |
| `circuit/matching.py` (a guide trace walked onto OpenStreetMap roads) | the one piece that reliably got the route right; Monaco's length came within 0.5 % |
| The similarity fit in `circuit/f1fit.py` | turns F1's coordinates into a place in a few lines; residuals of about 1–2 m |
| The distance-pinning in `circuit/playback.py` (speed integrated, pinned to the sector times) | gives the real timing; positions alone are too coarse |
| The datapack plus spectator replay idea (`playback.py play`) | the only replay approach that is server-timed and offline; its jump about once a second is still unsolved |
| `monaco05/track_config.json` widths and kerbs, `styles.json`, landmark generators | design decisions already made by agents; reusable as inputs |
| Agents and skills (`.claude/agents`, `plugins/`) | they are the people and techniques; Claude Code stays the harness |
| The LEGO browser viewer (`flythrough_lego_view.py`) | already plays a lap through bricks; it only needs another input |

Everything else stays behind:
- the construction sequence;
- the repair and clean-up scripts;
- block-based coordinates;
- the old one-metre world's F1 alignment;
- the bridge's build machinery (it can stay as the Minecraft writer until a reason appears to change it).

## First proof

1. **Monaco as a place**, from the data already kept.
2. **The 2025 Monaco race as an event.** This needs the full race fetched from OpenF1, which needs
   your go.
3. **Play it back in the Minecraft world that's already built** (world-v11), through a placement
   file. No rebuild: this proves replay separately from building.
4. **The same event in the LEGO viewer**, over the route and ground.

Each step is done when it is seen working, not when it has tests. Tests come after a step is
accepted.
