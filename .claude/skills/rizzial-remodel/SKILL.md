---
name: rizzial-remodel
description: Use when upgrading an existing plain or default building rather than starting fresh (village houses, shops, a church, a library, a smithy, desert houses), or when fitting out an interior in Rizzial's style - stripping, adding columns and beams, deepening roofs, recessing walls, raised ceilings, shelves, counters, pews, stalls and lofts.
---

# Remodels and interiors

Source: `docs/builders/rizzial.md` (hNW-7LyMh0Q, k5IFYYK4V0U,
by_oGlqID_4, 9HDyDYxf084, cBUifVdb89g, NEf-q_RpGxs, CjONvAMazBo,
ttBHDany_4A, 8mi5VDf0VEg, QHbBtvNJ26M, PlswnbZebPU, IUVJVz3oWlU).

Rizzial's remodel series takes a flat default building and gives it
depth without demolishing it. Most of Rizzial's narrated interior
technique comes from the same series.

## The remodel order

1. **Survey and strip.** Note what the building is and which way it
   should face the street. Remove what makes it look flat or cheap:
   default lamp posts, boxed farms, bare porches, furniture in the way.
   Keep the core walls and anything other things depend on.
2. **Columns and beam.** Log columns at the corners and along each
   wall (about 5 tall), a log beam across the top, then re-wall between
   them in planks, keeping a bottom row of the old stone as the base.
3. **Roof.** Extend it: two blocks out at each end, stairs under the
   eaves, a new cross gable or doorway gable where a section meets.
4. **Depth in the walls.** Recess panels one block between columns,
   upside-down stairs in the top corners; extend porches two blocks and
   their overhang with them, supporting the corners with walls.
5. **Make the type readable.** A church gets a wide nave with sloped
   side walls (4, 5, 6 high stepping in), a rounded apse, coloured
   glass panes and a bell tower. A library gets a new entrance with its
   own gable and a raised ceiling. A smithy gets a forge on the porch.
   A desert shop keeps its flat roof and gets a wool awning.
6. **Small details.** Windows with shutters and sills, flower beds,
   steps of cobblestone stairs, a path that joins the road.
7. **Interior.** Raise the ceiling, then fit it out for the building's
   job.

## Interiors

- Raised ceiling: take out the top layer, then add a clerestory: high
  windows in groups of three, two up and three in from a corner.
- Library: bookshelves three high round the walls and filling up to
  the ceiling, slabs on the lower run as a walkway, ladders up, a desk
  of fences with carpet on top.
- Church: pews in two rows with a centre aisle and side aisles, an
  altar of upside-down quartz stairs with white carpet, redstone
  torches as candles, a chandelier of two fences and a block ringed
  with torches, a balcony from the upper floor two blocks out.
- Shop: a slab counter extended into an L with carpet on top; upside
  down stairs as a counter under a small window by the entrance.
- Smithy: a stone brick forge, anvils down one side, cauldrons and
  furnaces down the other, a stone wall flue.
- Stable: stalls off a 3-wide aisle, floors of planks and coarse dirt
  mixed at random, a log on each stall post to make 2-wide openings,
  trapdoors on the stall tops, two fence gates per stall, a cauldron
  trough, mounds of hay; the loft as hay storage.
- Houses: plank floor upstairs, cobblestone in the basement; a ceiling
  of upside-down stairs where planks overhang and logs as beams;
  ladders through a floor hole beside a door, trapdoors at the top.

Rizzial uses villagers and fire in some remodels (a villager kept behind
a counter by the raised ceiling, fire on netherrack in the forge).

## In generator code

- A remodel generator reads the existing building first: survey its
  footprint, floor and roof heights from a copy of the world into a
  site file, then build from those numbers. Never assume the default
  layout; buildings come in mirrored variants.
- Emit it as three passes: a strip pass (air over the parts removed),
  a structure pass (columns, beams, walls, roof), and a fit-out pass.
  Each pass is its own function so it can be re-run alone.
- Keep the old core in a keep list (blocks never overwritten) so the
  strip pass cannot remove a wall, stair or opening that something
  else uses.
- Random interior scatter (hay mounds, stall floors) uses a seeded RNG
  and a fixed count, so a re-run produces the same room.
