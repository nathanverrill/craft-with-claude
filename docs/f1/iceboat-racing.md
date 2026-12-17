# What makes a Minecraft ice-boat circuit raceable

> Craft with Claude · © 2026 Nathan Verrill · github.com/nathanverrill/craft-with-claude · MIT License · Not affiliated with, endorsed by or supported by Anthropic, Microsoft or Mojang.

Studied from eight videos by three boat-racing channels (Bluleader64, Makkuusen, AdamsApples),
plus one contrasting build (blockyduckbuilds). Read from their auto-captions on 2026-12-16; the
Makkuusen video VYEl9_aOPFI has no speech and was read from its description only. Nothing is
taken from a video not in the table. Captions hold what is said, not what is shown, so what a
build looks like on screen is not known here. Paraphrased; no passages kept.

Each item says **said** (the creator states it) or **inferred** (read from what was shown or
done). Items marked **engine** are not from the videos: they are how Minecraft itself works and
are listed so a builder knows what the videos took for granted. Check them on the server before
relying on them. The videos give almost no numbers (widths, heights, lengths); where the skill
gives a size, it is a working size and says so.

## Sources

| Id | Channel | Title | Published | Used for |
|---|---|---|---|---|
| GeSTrqM5GUU | Bluleader64 | How to Start Minecraft Boat Racing! | 2024-04-18 | how racers learn; leagues; mod pack |
| J04PGj_I6W4 | Bluleader64 | Minecraft Boat Racing Server Guide, Frosthex | 2024-11-25 | track list, vote races, pit stop counts, mod |
| pgW4DJnirb4 | Bluleader64 | A Beginners Pit Strategy Guide | 2026-01-24 | pit delta, what pits do |
| tAe7tpx3p-I | Bluleader64 | Become a PRO in Minecraft Boat Racing! | 2024-09-13 | practice, lines, pit-stop input |
| X80T1IU6XdI | Bluleader64 | Join the LARGEST Minecraft Boat Racing League! | 2025-06-14 | FC2 format, pit garages, elevation mod |
| lj6OyxhVY7Y | Makkuusen | Premier Ice Explanation | 2024-03-15 | league format, track choice |
| v6x-2rUWh0Q | Makkuusen | Premier Ice Explanation Blitz Round | 2024-03-15 | same, short |
| VYEl9_aOPFI | Makkuusen | Track Exploration, first 10 minutes on a new track | 2022-08-29 | description only: three-lap learning |
| ByZcY6JlwM4 | AdamsApples | How to Drift in Minecraft | 2021-07-17 | racing line, apex, angle, bumping lag |
| LlzW-lBKEZU | AdamsApples | F1 Cancelled Spa, so we did it in Minecraft | 2021-09-01 | pit stops in a race; F1-textured boats |
| 3ht1rvXKQjM | AdamsApples | The Minecraft F1 Boat Race of Silverstone | 2021-07-21 | ice over a ready track, timing, water elevators, slow-down pads |
| 9kanV2SAGyo | AdamsApples | The RIGGED Minecraft F1 Boat Race of Monaco | 2021-05-26 | reworking a borrowed track; overtaking |
| pn-gRr92ARQ | AdamsApples | The F1 French GP but in Minecraft | 2021-06-23 | ice on a 1:1 map terrain; painted run-off; hazards; timing |
| KiDy2nLcf_A | blockyduckbuilds | Building A Formula 1 Racetrack In Minecraft! | 2024-04-30 | contrast: a stone track for looking at, not racing |

Not read: the other AdamsApples videos on the channel (map conversion, Mount Akina) belong to
another research file.

## 1. The surface

- **Ice is the surface, and it is what makes it a boat track.** Silverstone was an existing
  track build to which they only had to "ice over" the surface (3ht1rvXKQjM 0:24 to 0:41, said).
  The French circuit was laid on map terrain and "slapping ice down" was the easy part
  (pn-gRr92ARQ 0:39 to 0:56, said). Racers are on ice, on low friction, and follow turns only
  by sliding (ByZcY6JlwM4 1:06, said).
- **A track that is stone is for looking at.** blockyduckbuilds paves the circuit with stone
  and builds a town, stands and parked cars round it; nobody races it, and it has no pit
  mechanics (KiDy2nLcf_A 0:50 to 1:06 and 7:07, said; boats not mentioned, inferred).
  Everything beside the track in that video (town, stands, hotel, marina) is scenery that
  carries over; only the surface differs.
- **engine: which ice.** Plain ice melts to water beside a bright light block and where a
  neighbour is a light source; packed ice and blue ice do not melt. Blue ice is the most
  slippery. A boat's grip is set by the block it is on, so one track must use one kind of ice
  along its whole racing width, or the boat's feel changes at the seam.
- **Run-off is not ice.** On the French circuit the painted run-off (blue and red stripes) took
  the most time and was laid by a tool, not by hand (pn-gRr92ARQ 0:56 to 1:13, said). Drivers
  who go "deep into the concrete" are punished (pn-gRr92ARQ 9:42, said); on the drift guide the
  grass is where a boat goes when the line is wrong (ByZcY6JlwM4 1:31, said). So the edge of
  the ice is the track limit; what is outside it is not slippery and slows a boat.
- **Break and rebuild during a race.** The French race used toggled blocks (a "cheese grater"
  that lets racers fall under the track, ice that pops up and down at the last turns, a button
  panel of hazards), all run from command blocks (pn-gRr92ARQ 1:20, 10:28, 11:10, said). These
  are event tricks, not part of what makes a circuit raceable.

## 2. Width and corners

- **No video gives a width.** The tracks race 20 to 50 boats (X80T1IU6XdI 0:00 and 4:36; LlzW-lBKEZU
  0:32), and bumping is the main hazard (GeSTrqM5GUU 1:22; X80T1IU6XdI 4:36; all said), so a
  lane has to leave room to be passed. Silverstone and Monaco copies carry the real width, which
  at one block a metre is 10 to 25 blocks; see `docs/circuit-build-plan.md`. *Working size.*
- **A corner is a line, not a shape.** The fastest way round a 90 degree turn is wide in, apex,
  wide out; the inside line loses speed and runs into the grass (ByZcY6JlwM4 1:13 to 1:54,
  said). A turn can have several apexes (2:03). So a corner needs room on the outside to swing
  wide, and the edge must be clean at the apex.
- **The angle of the boat sets the turn.** A small kink needs a small angle, a hairpin a deep
  angle held by a "reverse entry" (ByZcY6JlwM4 3:00 to 3:49, said). A flat-out straight at 100
  km/h means a boat may have to stop an angle change quickly, so a corner after a long straight
  needs a long run to the braking markers (2:51, said).
- **Braking markers beside the track tell the driver when to turn in** (ByZcY6JlwM4 2:51, said).
- **A chained sequence is where the line gets odd.** Where the best line to the next corner
  asks for a turn the other way, drivers spin the boat through 360 degrees to lose speed and
  get round (ByZcY6JlwM4 3:57 to 4:23, said). The Monaco copy was "pretty easy" to overtake
  because the track was too forgiving, unlike the real street circuit (9kanV2SAGyo 1:06, said).
- **Double apexes, S sections and a chicane make the technical parts** the commentators watch
  (3ht1rvXKQjM 7:03 and 9:03; LlzW-lBKEZU 6:28; said). A track of only gentle bends is easy
  (GeSTrqM5GUU 0:17 to 0:25: the server marks easy tracks for beginners and keeps the F1 ones for
  later, said; J04PGj_I6W4 0:42 to 0:57, said).
- **Walls and block stops** are lines drivers use: "wall taps" and "block stops" are named
  lingo (tAe7tpx3p-I 4:53, said), and a first lap looks for shortcuts, block stops and wall taps
  (VYEl9_aOPFI description, said). A barrier is therefore also a racing surface: keep it
  straight and one block thick wherever the real wall is.
- **Bumping the back of a boat stops you dead,** because the other boat is seen a moment behind
  where it really is (ByZcY6JlwM4 4:23 to 4:54, said). Stands, gantries or posts must never
  sit on the racing line, where a boat can be stopped against them.

## 3. Pit lane and pit mechanics

- **Pitting does nothing to the boat.** There is no tyre wear or fuel; the only rule is that a
  race requires a number of stops (pgW4DJnirb4 0:26 to 0:41, said). Races here ask for two
  (X80T1IU6XdI 3:32; J04PGj_I6W4 1:52, "the amount of pit stops needed" is set when the vote
  race starts; French GP 3:01 says three is allowed; all said).
- **A pit lane is a slow road beside the track.** Its cost, the pit delta, is the time lost by
  going down it instead of round (pgW4DJnirb4 1:07 to 1:25, said, 30 seconds in their example).
  The lane's length and speed are therefore what the strategy is made from, and a lane that is
  too quick is a free overtake. At Silverstone a slow-down pad was added at the last minute
  because the pit lane was thought to be faster than the main road (3ht1rvXKQjM 3:23 to 3:30,
  said). The same video shows the owner adjusting it live, so the pit lane's speed is something
  the track needs a way to set, not a lucky property of the layout.
- **Two kinds of stop exist.** Some leagues just drive through the lane; others require a "pig
  stop" minigame (pgW4DJnirb4 3:45, said). Premier Ice is drive-through only: no pit boxes, and
  the maker says a pit-stop game does not measure boat-racing skill (lj6OyxhVY7Y 3:57 to 4:30,
  said).
- **FC2 mechanics: garage, yellow glass, minigame.** The driver enters the lane, finds a garage,
  runs over yellow glass blocks and completes the minigame, then exits; no stop is allowed on the
  last lap (X80T1IU6XdI 3:39 to 3:57, said). A minigame uses the drop key instead of a click so a
  high ping does not trip it (pgW4DJnirb4 4:01; tAe7tpx3p-I 5:02; said). The plugin that runs
  the minigame is server software; the yellow glass and the garages are ordinary blocks.
- **Where the pit lane sits.** In every shown race the lane runs beside the main straight and
  joins the track at both ends (LlzW-lBKEZU 4:37 to 7:48 and 3ht1rvXKQjM 2:36 to 3:15, pit
  stops shown during live commentary; inferred). On the Premier Ice scheme, where a stop is a
  drive-through, the entry and exit need only be clear.
- **Do not make the lane faster than the track.** Back-markers in the pit lane also cause
  trouble (3ht1rvXKQjM 3:55, said), so the lane is wide enough to pass a slow boat.

## 4. Timing and checkpoints

- **A circuit needs a timer.** Silverstone was iced and given "a timing machine" (3ht1rvXKQjM
  0:33, said). The French GP had its own timing with trouble (pn-gRr92ARQ 11:36, said), and a
  lap counter that missed laps in Monaco (9kanV2SAGyo 5:39 and LlzW-lBKEZU 10:00; said).
- **The dedicated server keeps the times.** Frosthex shows checkpoint times, the fastest lap on
  a track, and a practice session's average and best laps by command (J04PGj_I6W4 1:14 to
  1:37, said). It resets a driver to the start with an item and offers "lonely" mode so other
  boats vanish in qualifying (same 1:06 and 1:37; Premier Ice 2:28, said).
- **A track must say where it starts and where its checkpoints are,** because the server uses
  them; where on the surface the lines go is a plugin setting, not a block (inferred). Keep the
  start line, finish line and the pit-lane entry and exit as measured, labelled positions of
  the track model, as `docs/circuit-build-plan.md` already does. The checkpoint blocks
  themselves, if any, are for whoever wires up a server, not for a build.

## 5. Elevation: vanilla and the mod

- **Said: a mod is needed for elevation.** Some FC2 tracks have elevation changes and need the
  mod Open Boat Utils to go up blocks (X80T1IU6XdI 1:37, said). Frosthex says you do not need
  it to drive most tracks, but turning it on opens special ones (J04PGj_I6W4 2:21 to 2:35,
  said). The mod pack called "Iceboat Racing" bundles it with a camera mod, a chunk-keeping mod
  and analytics (X80T1IU6XdI 1:46 to 2:35; GeSTrqM5GUU 0:49, said).
- **Said: a water elevator is the vanilla answer.** The Silverstone copy had "water elevators"
  that boats pass up (3ht1rvXKQjM 2:29, said), so a height change can be built without the mod.
  How they are made is not said.
- **Inferred and engine:** a boat on ice does not climb a full block step without the mod, so
  without it a track is flat on its racing surface, or climbs by water (kept in a closed
  channel, since fluid sources must be contained). A slope in steps of one block each needs
  the mod; a ramp of half blocks (slabs) may be climbable but is not shown in any video.
- **Premier Ice will use 3D tracks without major elevation** (lj6OyxhVY7Y 9:34; v6x-2rUWh0Q
  2:01; said).
- **Bedrock:** none of the videos covers Bedrock; every racer is on Java with mods (J04PGj_I6W4
  0:18, "Java 1.20 and up"; X80T1IU6XdI 0:42, "1.21 and up"; said). A mod cannot run on a Bedrock
  phone, so an elevation that needs Open Boat Utils is not raceable for Bedrock players here.

## 6. Leagues and formats

| League | Format | Source |
|---|---|---|
| FC2 | follows the real F1 calendar on the real tracks, Sunday afternoon; about 7 minutes of qualifying alone on the track with live times, then a race of about 30 minutes with two stops; up to 50 drivers; top 40 score; teams of at least three, introduced in 2025 | X80T1IU6XdI 0:00 to 4:13; J04PGj_I6W4 3:12 |
| FC1 | the closed top league on the same calendar | J04PGj_I6W4 2:57 |
| wib BRS | community-made tracks, "chaos", open to pros | J04PGj_I6W4 3:29; GeSTrqM5GUU 1:52 |
| Premier Ice | seasons named for the northern hemisphere's (Spring 2024); six races, two Mulligans (best four count); standard timed qualifying with "lonely" on; qualifying splits drivers into races A, B, C run in reverse; one points table, race B scores below race A; teams of up to three, best two score; drive-through pits; tracks announced a week ahead and chosen to be fresh, not overused | lj6OyxhVY7Y 0:49 to 9:49; v6x-2rUWh0Q 0:09 to 2:18 |
| Vote races | on the server: pick a track, laps and number of stops, others vote | J04PGj_I6W4 1:44 to 2:14 |

Said by all of them: leagues expect a track their drivers know a week before the race
(X80T1IU6XdI 4:21; lj6OyxhVY7Y 9:49), and the "easy" and "hard" split of tracks is a filter
(J04PGj_I6W4 0:42). A circuit built here is therefore for a calendar: it should be the real
track, with the real corners, because the real corners are what FC2 drives (X80T1IU6XdI 0:49).

## 7. How racers learn a track

- **Three laps.** First lap: learn the track, find lines, look for shortcuts, block stops and
  wall taps. Second: try those lines and shortcuts. Third: clean up and set a solid time
  (VYEl9_aOPFI description, said). A track must be readable on one lap, so braking markers and
  clean edges matter more than trick geometry.
- **Practise the whole lap, not turn one** (tAe7tpx3p-I 2:42, said), in 30 to 45 minute blocks
  (GeSTrqM5GUU 2:21; tAe7tpx3p-I 0:34; said; they differ).
- **Watch fast drivers' lines** (GeSTrqM5GUU 1:06; tAe7tpx3p-I 1:52; said) and follow faster
  racers to learn their movements (tAe7tpx3p-I 1:05, said).
- **Rocket model.** Treat the forward key as the only throttle and brake; a boat's speed,
  braking and turn all come from it (tAe7tpx3p-I 0:17, said).
- **Outside line in a crowd.** Taking the outside avoids the traffic that goes to the inside
  (tAe7tpx3p-I 3:00, said), so the outside of every first corner needs to be wide enough to use.
- **Camera mod.** A camera that follows the boat's motion, not its nose, makes corners easier
  to see (GeSTrqM5GUU 0:49; tAe7tpx3p-I 1:37; X80T1IU6XdI 2:16; said). A track's stands and
  walls must not block that view.
- **Textures.** For their F1 races AdamsApples retextured boats to look like F1 cars
  (LlzW-lBKEZU 0:15, said): a resource pack, not a build. Boats are entities; this world does not
  place them (`WORLD_CONFIG.md`), so players bring their own.

## What this means here (inferred, to be checked)

The circuit plan lays asphalt in `smooth_basalt`. Nothing on that surface is slippery, so such a
track is a drivable replica, not a boat circuit. A boat-raceable variant needs the racing
surface in ice, changed in `app/generators/track_blocks.json` by whoever wants it and painted
again; see the skill `iceboat-circuit` for what to check.
