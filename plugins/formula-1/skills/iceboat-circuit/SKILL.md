---
name: iceboat-circuit
description: Use only when the request asks for ice-boat racing - when a circuit, track or pit lane is built or checked so that players can race ice boats on it - the surface, width, corners, run-off, pit lane, timing marks and elevation - or when deciding whether a track here is raceable.
research:
  - docs/f1/iceboat-racing.md
---

# A circuit raceable in ice boats

Only when the person asks for ice-boat racing. It is never the default: circuits are built for
cars, as the real ones are, and nothing here changes a circuit that was not asked to be one.

Checkable rules for a builder or a script. Where a number is marked *working*, no video gives it
(the research says so) and it is a starting size. Rules from `WORLD_CONFIG.md` still win.

## Is it a boat circuit at all?

1. **The racing surface is ice, one kind along the whole width.** A track painted in track blocks
   (`smooth_basalt` asphalt, `app/generators/track_blocks.json`) is a drivable replica, not a
   boat track: boats do not slide on it. To make it raceable, set the racing surface to ice in that
   file and paint again; do not hand-place ice over track blocks. Check: every cell inside the
   track model's edges reads as the one ice block, no gaps and no second kind.
2. **Use `packed_ice` or `blue_ice`, not `ice`.** Plain `ice` melts to water beside light
   sources, and water spills. Fluid rule in `WORLD_CONFIG.md`: contain every source. Check: no
   `ice` block within reach of a light block, and no water on or beside the surface that is not in a
   closed channel.
3. **Outside the ice is not slippery.** Grass, sand, concrete and gravel run-off are the track
   limit and slow a boat. Keep run-off off the ice and make the edge clean.
4. **Do not give run-off, kerbs or paint to boats as surface.** Kerb, paint and racing-line
   blocks are track blocks: they go only where `track_paint.py` lays them. If the racing surface is
   ice, the paint goes on the ice's top layer as the track model says, or is left off; a decision,
   made once, for the circuit.

## Width and corners (research sections 2)

5. **Width:** the real circuit's width (10 to 25 blocks at 1 block = 1 m). A circuit with 50
   boats needs room to pass: never below 7 blocks (*working*, from `rwanda-circuit`).
6. **Room to swing wide.** At every corner the outside edge leaves at least one racing width of
   clear ground or run-off before a wall (*working*), and the apex edge is straight and clean.
7. **No obstacle on the line.** No post, pillar, gantry leg or stand edge on the racing line
   or against the outside of a first corner; a boat bumped from behind stops dead.
8. **Barriers are one block thick and straight** where the real wall is, because walls are used as
   racing lines (wall taps, block stops).
9. **Braking markers** beside the track before slow corners, as in the real circuit (board or
   stripe, from blocks).
10. **Overhead:** gantries, bridges and tunnels need 5 blocks of air as `WORLD_CONFIG.md` says, over
    the whole width; a boat's camera also needs the view clear.

## Pit lane (section 3)

11. A lane beside the main straight, joined to the track at both ends, at least 12 blocks wide
    (*working*, the circuit plan), with room to pass a slow boat.
12. **Its time must not beat the track.** The pit delta (pit lane time minus the normal lap
    section) is positive, 30 seconds in the video's example (pgW4DJnirb4 1:25). If a
    measured delta is zero or negative, slow the lane. Slow-down pads were the fix at Silverstone
    (3ht1rvXKQjM 3:30). The pad is a surface of a different block in the lane (for instance
    `soul_sand` or `honey_block` [engine, to check on the server]) so the lane's own boat speed is
    lower; check by driving.
13. **Garage openings** along the lane (5 blocks high at the doors); one
    `yellow_stained_glass` block on the lane floor in front of each garage, where a pit stop is
    run (X80T1IU6XdI 3:39). Yellow glass is an ordinary block on Bedrock. The stop game is server
    software and is not part of the build.
14. Lane entry and exit are marked in the track model, so a server can place its pit timing there.

## Timing and elevation (sections 4 and 5)

15. **A start line, a finish line and a few measured checkpoints** exist as positions in the track
    model, not as command blocks. A timing machine or checkpoint plugin is server software; the
    build only gives it a clear line across the full width.
16. **Elevation:** decide per circuit, in the model: **flat racing surface** (raceable in vanilla, for
    Java and Bedrock) or **steps of one block or more** (needs the mod Open Boat Utils, Java only;
    no Bedrock player can race it). A climb by water (a "water elevator") needs contained
    water; check every source. The default here is flat unless asked.

## Conflicts with this world

- **Track blocks.** `smooth_basalt` is not a boat surface (rule 1). An ice variant is a change to
  `track_blocks.json`, and nothing else may use ice on the surface.
- **Boats and timing are entities and plugins.** No boats, command blocks or plugin runtime in a
  build: supply the surface and geometry only.
- **Water elevators and any water** fall under the fluid rule; ice blocks must be the ones that
  do not melt.
- **Mods** are Java only; Apex serves Bedrock players, so mod-dependent elevation is a local
  option only.
