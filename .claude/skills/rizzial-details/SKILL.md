---
name: rizzial-details
description: Use when adding the outside detail to a house or small building in Rizzial's style - windows, shutters, sills, doors, garage doors, porches and railings, balconies, steps and ladders, leaf bushes, flower beds, farm plots and fences, paths, driveways, lamp posts and wells.
---

# Openings, porches and plants

Source: `docs/builders/rizzial.md` (8mi5VDf0VEg, 9GQvtEUjqdM,
BaoILd2nWIA, RYWb4wGTwAk, aA33H11Ie9A, wWib9PajBUU, PlswnbZebPU,
qrJUQ49KpGI, ttBHDany_4A, CjONvAMazBo, IUVJVz3oWlU, HMajlfGdy74,
hNW-7LyMh0Q, 9HDyDYxf084, cBUifVdb89g, NEf-q_RpGxs, F7CfRSljPMQ).

## Windows

- Glass panes (plain, white or light gray stained) centred in a wall
  or two in from each corner; 1x1, 2x2 or 2-tall.
- Shutters: trapdoors on the wall either side; a one-block window gets
  one trapdoor above it.
- Sill and lintel: upside-down stairs below, slabs above, fences at
  the ends, flower pots on the sill.
- On a plain stone wall, stairs above and below and fences either side
  make the window one framed unit.
- Fence windows: spruce fences in the opening instead of glass, for
  barns, stables and desert houses.
- Projecting window: take out two rows between columns and push out a
  block: solid block above, fences in the middle, upside-down stairs
  below.
- Ground-floor picture window: a 4x3 opening with concrete columns set
  a block in at its sides, white panes between.

## Doors

- Centred in a bay between two posts; slabs half a block above as a
  lintel; a two-wide pane above on tall walls.
- Double doors onto balconies and roof porches.
- Acacia doors read as screen doors.
- Garage door: a 5-wide opening 3 or 4 tall, lined with one more layer
  inside, filled with horizontal quartz pillars set back one block, a
  row of panes across it.
- Entrance room: a small porch box built out two blocks between posts,
  its own little gable, the stairs up inside it.

## Porches, balconies, access

- Porch edge: upside-down stairs round the border, fences on them,
  leaves between the posts below.
- Wraparound porch: stone floor a block up, quartz pillar columns, a
  stair and upside-down stair pair between columns as a balustrade,
  a slab roof stepping up to the wall.
- Railing variant: stone blocks over the columns, fences between,
  cobblestone walls up to the ceiling.
- Side balcony: two posts out two blocks, upside-down stairs between at
  the third block, plank floor, fence railing; a fence-and-carpet table
  with a stair chair.
- Roof porch reached by an outside ladder, fences round the hole.
- Corner staircases on all four corners of a raised house.
- Front steps: cobblestone stairs at the foot, stone brick stairs
  behind, a stone block set in the ground at the bottom, buttons on
  the posts beside the stairs.
- Stair walls cut to slope with the steps.

## Plants and ground

- Leaves between posts along the foot of every wall.
- Flower bed: three dirt or coarse dirt blocks under a window,
  trapdoors round them, flowers on top, optionally slabs under the dirt.
- Garden plot: water in the corners or centre, tilled ground, one crop,
  a lily pad over the water so it can be walked.
- Farm fence: a log, then three leaves with fences on top, a button on
  each log, repeated; bend it into curves.
- A leaf border topped with iron bars round a front garden.
- Raised curved bed of stone slab borders between a drive and steps.
- Roads: gravel mixed with cobblestone and stone, curved, with coarse
  dirt and tall grass at the edges. Driveways: a stone border, gray
  concrete inside.
- Bone meal round the finished build.

## Street furniture

- Lamp post: an oak log, four cobblestone walls up and one out, a light
  block hung under the end, buttons round the log.
- Well: a cobble body, slabs front and back, stairs at the sides with
  upside-down stairs on them, cobblestone wall posts, a small pointed
  plank-and-stair roof, a fence rope over a cauldron.

Armor-stand scarecrows and animals are entities.

## In generator code

- Write openings as a list per wall: `(wall, offset_from_corner,
  width, height, kind)`, then a `window()` helper that places the panes
  and its frame (shutters, sill, lintel) in one call. Centring rules
  (`(wall_len - width) // 2`) belong in the helper, so changing a wall
  length keeps the windows centred.
- Trapdoor shutters are open trapdoors; which side of its block an open
  trapdoor panel sits on depends on `facing`, and that is easy to get
  backwards. Place one in a test world, confirm the mapping, and keep it
  in the helper.
- Window panes and fences connect to neighbours only after a block
  update; when writing with `setblock`, give the connection properties
  explicitly or follow up with an update pass.
- Flower beds and leaf bushes go in after walls and porches so they sit
  against finished faces. Set leaves `persistent=true` so they do not
  decay away from logs.
- Curved farm fences: walk a path along a smooth curve (a few sine
  terms on the plot's outline), placing a log every fourth block and
  leaves between.
