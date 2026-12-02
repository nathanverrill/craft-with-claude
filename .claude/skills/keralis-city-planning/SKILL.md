---
name: keralis-city-planning
description: Use when laying out a town, city district, suburb, hillside village or harbour quarter before building it - street grids and hierarchies, plot marking, height and density gradients, districts by function, skyline structures, terraced slopes, and keeping views open. Keralis's city-planning method, and how to express a plan as data in a generator.
---

# City planning

Source: `docs/builders/keralis.md` (s30rVgtECgU, oMEzxQs2Uro,
XrHmZtGU-ZQ, ZphGLVAkLHM, 5G_1eKp8dWY, fnPGTHl3msE, DYXUtR118FA,
9F0fazNPIZ8, d6oiFezFBpo).

## Budget the space first

- List the large pieces the district must hold before any housing:
  harbour, market, arena, temple, tower, depots. Place them, then let
  housing fill what is left. Housing blocks are large: 3x3 of his
  20-block modules with streets is about 60x63.
- Every machine, farm and store gets a building that looks like what it
  does (sawmill, fish market, office block). Build the building, then
  fit the machine inside.

## Grid, organic, or both

- A grid is fast and orderly; an organic plan looks grown. Take a grid
  and break it where the terrain, water or a landmark asks: bend a
  street around a hill, angle a block to face the harbour.
- Shapes follow infrastructure: a building beside a curved highway takes
  the curve; buildings on an aqueduct axis centre on its arches.
- A few diagonal or curved roads and a roundabout make a plan read as
  made by people. A few houses at 45 degrees, not many.

## Street hierarchy

| Level | Use |
|---|---|
| highway / main road | through traffic, widest, lit, may bridge or ramp |
| small road | house frontage, parking bays |
| alley / lane | between blocks, narrow, laundry overhead |
| passage | through a building, arched, into a courtyard |

Mark intersections with a distinct block while planning.

## Mark before you build

- A flat plan with a colour key (building, small road, main road,
  highway, water, rail), one block per lot.
- Plot outlines one block high, or coloured squares, on the real ground.
- Raise the street fronts of a whole street before finishing any one
  building.

## Heights and density

- **Low by the water, taller inland.** Step tower heights up away from
  the harbour or edge.
- **Never overtop the landmark.** A new tower stays below the building
  that should own the skyline.
- **Density rises along the route:** country houses, then a shopping
  street, then towers, then the civic building. A walk through the
  district should feel like arriving downtown.
- **One skyline structure** per district (an aqueduct, a tower, a temple
  on the ridge). Break its foot with planting so it does not meet the
  ground in a hard line.

## Slopes

- Each house sits a little higher than the one below so the roofs step;
  if two come out level, raise one by a half slab.
- Narrow lanes wind up between them toward the building at the top: a
  pilgrimage street.
- Mix roof types (a flat roof among pitched) for variety; same wall
  texture as the neighbour, with one variation.

## Views

- Plan what each street ends on before building it.
- After each building, fly out: did it block a view (the marina) or
  uncover something ugly? Hide ugly things by building in front of them;
  then check what the new build exposes.

## In generator code

- Hold the plan as data: a list of plots, each `{x, z, w, d, kind,
  height, facing, module}`, and a list of street segments with a level
  from the table above. Draw the street ground, then the plots, then the
  details, in that order, each from the same data.
- Generate the grid, then perturb it: a seeded offset per block row
  (small, smooth, not per-plot random), and explicit overrides where
  terrain or a landmark bends a street.
- Height by rule: `height = base + k * distance_from_edge`, capped below
  the landmark's height, plus a small seeded jitter in whole storeys.
- On a slope, read the surface height at each plot's door from the
  survey and set the floor there; if a neighbour's floor is equal, add
  a half slab.
- Keep a keep-out mask for the streets themselves so no module or tree
  is placed on them.
