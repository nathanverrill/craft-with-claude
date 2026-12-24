---
name: erbkamm-ways
description: Use when roads, streets, crossings, paths, railways, waterways, bridges, tunnels, fences, walls, car parks and street furniture are made from OpenStreetMap lines and points in Louis Erbkamm's manner - widths by tag, lanes and class, paint that stops at junctions, pavements and kerbs, deck heights over what they cross, barriers kept off roads, lamps and benches.
research:
  - docs/builders/erbkamm.md
---

# Roads, rails, bridges and the street

Tags and outlines: `osm-structures`. Sizes below are in metres, so in blocks
at real size. Those marked * are Arnis's figures, chosen by its makers for how
they read in blocks; a mapped `width` or a photograph beats them.

## How wide

First that is known: `width` (kerb to kerb), then `lanes` x 3.25* (3.5* on
motorways and trunk roads), then the class. `road_width` in `map_plan.py` does this.

| `highway` | Width* | | `waterway` | Width* |
|---|---|---|---|---|
| `motorway`, `trunk` | 11 a carriageway | | `river` | 8 |
| `primary` | 8 | | `canal` | 6 |
| `secondary`, `tertiary` | 7, 6.5 | | `stream` | 3 |
| other roads | 5 | | `ditch`, `drain` | 1 |
| paths, footways, cycleways | 3 | | | |

- A two-way residential street with pavements is 6 to 7. Add 2.25* for each side
  with parallel parking, 1.5* for each cycle lane.
- A river with its outline mapped as an area takes that, not the line.
- An even width needs a side: keep the extra block on the same side throughout.
- Where a house stands closer than the width allows, the house wins and the
  road narrows.
- **In town, measure the space between the fronts first.** The line's width is only the
  lanes that move. An old shopping street can be 18 to 30 from front to front while the
  class says 6. Across that space go pavement, parking, lanes or tracks, parking,
  pavement. Take the kerb from mapped footways (`footway=sidewalk`), else 3 to 4 of
  pavement on each side. **[ours]**

## Surface and paint

| What | Blocks |
|---|---|
| Asphalt | `gray_concrete` with some `cyan_terracotta` |
| Footway, cycle path | `polished_andesite`, `light_gray_concrete`; `red_terracotta` where bike paths are red |
| Setts, cobbles | `cobbled_deepslate`, or `stone_bricks` over a whole square |
| Path, track | `dirt_path`, `coarse_dirt`, `gravel` |
| Pavement | `andesite`, `smooth_stone`; one mix for the town |

- `surface` beats the default. A road under construction is bare earth.
- **Paint** is `smooth_quartz` or `calcite`, yellow centre lines in North America.
  Lane lines only on roads of two or more lanes, none on setts or small streets.
- **Settle junctions before painting any road.** Lines stop short of the crossing
  road; stop lines and zebras go across. Paint only crossings the map says are painted.
- **Slanting paint clumps.** On a street that runs neither along x nor z, a painted
  line 1 wide becomes a staircase, and parking bays become a thicket. Paint long lines
  only, with no two touching; mark each bay by one block at its kerb end, or
  leave bays out. **[ours]**
- Count dashes along the road, never by x or z: by coordinates, one
  direction gets solid lines and the other none. The same goes for sleepers,
  lamps, posts and piers.

## Pavements

In town, streets lie one block below their pavements with a stair or slab edge*
(Arnis since December 2026). Only the street moves; doors and gardens stay at
ground height. Level it at crossings, driveways and bridge ramps. Skip it for
country roads and squares. A long diagonal kerb of stairs looks worse than none.

## Height along a road

- Level across its width at every step. Bring the ground to the road, not the
  road to each block of ground.
- Smooth the height along the centre line, so it climbs in long steps.
- Junctions take one height, settled first. Roads run into it.

## Bridges

1. **Group** what is one bridge: both carriageways, the path beside. One deck height.
2. **Height comes from what passes under,** not from `layer`, which only gives
   the order. Deck above the surface below, in blocks: road or path **6**, railway
   with wires **8***, river or canal 4*, stream 2*, another deck 6*.
   Six leaves the 5 clear blocks this world demands under anything ridden
   through; a towpath makes a river bridge 6 too.
3. **Ramps:** climb 1 in 6 or gentler for looks, 1 in 3 only when a road or track
   forces it. Two bridges close together share the high level between them.
4. **Form** from `bridge:structure` or `bridge`: beam (piers every 8 to 12*), arch
   (needs 8* of height to read), truss, suspension, cable-stayed, covered,
   boardwalk (posts every 4*). No tag: beam.
5. Piers stand clear of roads, tracks and channels, and reach the ground.

Tunnels: roof 5* above the road, at least 1 block of cover, ramps of 1 in 3 at the
portals, a light every 8*. Build bore and lining only. For riders make it
5 clear blocks: roof at 6. `tunnel=building_passage` cuts through the building instead.
In the circuit reservation nothing is built over or under the track.

## Railways

- `gravel` bed 5 wide, `oak_log` sleeper every 4*, `rail` on top. Rails climb only
  on straight track, one block at a time: plan the height before the curves.
- Parallel tracks share a bed. Main lines with `electrified` get masts.
- `subway` and `tunnel=yes` go below. `disused` keeps its bed; `abandoned` and
  `razed` get no rails.
- **Trams in a street** (`railway=tram`): no gravel and no sleepers. Set the track flush,
  a darker or lighter strip 3 wide in the road surface, traffic lanes beside it; `rail` on
  top only if it is to be ridden. Overhead wires are optional: poles on the pavement
  every 25 to 30, at least 6 up. The wire is `iron_chain`, never a string of fences. **[ours]**
- Platforms and halls come from their own outlines, beside the track.

## Barriers

| Mapped | Blocks |
|---|---|
| `wall` | `stone_brick_wall`, 2 high; `bricks` or `light_gray_concrete` by `material` |
| `fence` | `iron_bars`; wooden kinds `oak_fence`; 1 high, 2 for mesh and security |
| `hedge` | `oak_leaves[persistent=true]`, 2 |
| `retaining_wall`, `guard_rail` | 1 |
| `city_wall` | 3 at least, or its `height` |
| `bollard` | single wall posts with gaps |
| `kerb`, `ditch` | nothing raised |

`height` and `material` win. A road here may be wider than the real one, so
**check each barrier against the road beside it:** alongside, push it off on the side it
was mapped; across, open it; at a mapped gate, put a gate. A fence nobody can get
through is a mistake.

## Street furniture

- **Lamps:** mapped `street_lamp` points, else along `lit=yes` ways every 25*,
  alternating sides, off the road, never two within 3. A wall post 3 high with a
  `lantern` or `sea_lantern`. A `redstone_lamp` set lit without power can go out.
- **Benches** face the nearest road or path unless `direction` says otherwise.
- **Bins:** Minecraft has none; one agreed stand-in everywhere (Arnis: `cauldron`).
- **Car parks:** bays along the aisles or the long side, 4 x 8 with a 5 aisle* so
  a block car fits; real bays are nearer 2.5 x 5. Lines, a few lamps, a few cars.
- **Shelters, stops, fountains, playgrounds, pitches:** one good small model each,
  reused and turned. Pitch lines by sport.
- Give each point its own column from the claims; if a road has it, step aside.
