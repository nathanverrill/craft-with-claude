---
name: rage-build
description: Use whenever a working industrial build - a factory, production line, power plant, oil rig, Create village, train line, or a vehicle that moves (plane, airship, mech) - is designed, generated or reviewed in RagePlaysGames' style, or when an industrial or vehicle look must be built from vanilla blocks without the Create mod. The RagePlaysGames method end to end - working first, machines on show, one system at a time, measured - and a review pass. Load the topic skill for the part being built.
---

# Building the RagePlaysGames way

Techniques studied from RagePlaysGames (YouTube @rageplaysgames), a Create
mod creator, read from auto-captions of 14 videos. The full catalog, with
each technique's source video and which mod it needs, is
`docs/builders/rage.md`. This skill is the process; the topic skills hold
the detail:

| Part of the build | Skill |
|---|---|
| factories, production chains, power, villages, trains, pollution | `rage-factories` |
| planes, airships, mechs, big ships: physics, lift, balance, controls | `rage-vehicles` |
| the same look and order of work in a world without Create | `rage-vanilla` |

## First: which world is it?

Before anything, find out whether the target world runs Create, and which
addons. Check the server's mod list, not memory. If it does not, or if any
player joins on a vanilla or Bedrock client, nothing from Create can be
placed: use `rage-vanilla` for everything and treat the other two skills
as reference for how a real machine is laid out. Never place a modded
block id in a vanilla world.

## The order of work

1. **Say what it does and how you will know it works.** A throughput
   (items a minute), a flight (takes off, holds height, lands), a walk.
   Name the reference for a vehicle and its real dimensions.
2. **Test the key part alone** - one cannon, one balloon, one module -
   before building around it.
3. **Site and shell.** Clear, level and shape the land; dig or build the
   shell; light it against spawns before any machine goes in.
4. **Power first,** built and tested on its own.
5. **One system at a time,** tested after each: for a line, follow the
   material from input to storage (storage end placed first, for
   spacing); for a vehicle, physics, lift, balance, thrust, gear, weapons,
   controls - riskiest last.
6. **Crude, then clean.** Hook it up roughly and prove it; then case it,
   straighten belts and pipes, hide the drive under the floor.
7. **Measure** over a fixed time; if a line is slow, enlarge the input
   stage. Copy a proven module rather than growing one giant line. Add a
   master switch before the first full run.
8. **Show the machine.** Power source on the outside (wheel, windmill,
   stack); open ceilings, glass where the process is worth seeing, bare
   machine floors; one cozy room with a readout.
9. **Detail pass across the whole site last:** small buildings, paths,
   trees, the scar the works leaves in the land.
10. **Review** (below).

## Review

- Does it do the job, and was that measured, not assumed?
- Can you see what it is from outside: a stack, a wheel, a derrick, a
  plume? Does the inside show the process in the order it runs?
- Are belts and pipes straight, level and evenly fed? Does every machine
  in a row run?
- Is anything dangerous (crushing wheels, lava, fire, a moving part) out
  of a walkway and unable to trap a player?
- For a vehicle: does it match its reference at a glance, is the centre of
  lift over the centre of mass, does it survive its own weight after the
  look pass?
- Does it rely on a mod, addon, shader or resource pack the world lacks?
- Is the frame rate cost acceptable (crushing-wheel fields, big physics
  ships, shields and pollution all lag)?

Patterns for writing builds as seeded generators are in `mc-generator`.
