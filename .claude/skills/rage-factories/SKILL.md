---
name: rage-factories
description: Use when designing, building or reviewing a working Create mod factory, production chain, power plant, Create village, oil rig or train line in RagePlaysGames' style - cobblestone generators, crushing-wheel fields, bulk washing and blasting, pressing, steam and water power, burner refuelling, measured throughput, factory buildings that show their machines, smokestacks, and pollution venting. Needs Create in the world; for a vanilla world use rage-vanilla.
---

# Factories and production lines

Sources are in `docs/builders/rage.md` (each technique with its video id).
Base Create unless an addon is named.

## Laying out a line

- Gather and craft the parts first; upgrade the machines that make parts
  (link mechanical crafters, gear up the ore line) before mass-producing.
- Site "not too close, not too far" from base. Clear (a drill gantry
  sweeping layer by layer for a big site), level, reshape the land, then
  the shell, lit, before machines.
- Power first. Then place the storage end, then space the line back from
  it, then follow the material: generator, crushing, washing, sorting,
  pressing, storage. Test each stage.
- Measure over a fixed time (about 100 ingots a minute from his iron
  line); a display board on the vault reads it. Low output: enlarge the
  input stage.
- Scale by identical modules, each with its own generator and boiler, all
  on one master switch: a lever on a named redstone-link frequency,
  matching links on a clutch per module.

## Proven modules

- **Cobblestone generator on a gantry:** vaults at the bottom, andesite
  funnels, trapdoors that break the cobble, pumps holding a little lava,
  one bucket per tank, carriage moving side to side, glued.
- **Crushing wheels:** pairs two across, five or six deep; chutes from a
  vault set flush with the wall, fans lifting items; one belt with a run of
  brass tunnels splits evenly. Half speed is enough for iron; 256 for the
  big gold modules (72 wheels each) costs power and frames. Keep them out
  of walkways: they kill.
- **Bulk washing:** items on the floor carried by water to one point, a fan
  across them through trapdoors; a fan reaches 19 blocks at 256 RPM, so
  fans from both ends cover a 19-wide floor.
- **Sorting:** brass funnel filtered to the product; smart chute filtered
  to flint into a lava channel. Lift by fan, carry by belt.
- **Pressing:** back belt into basins through brass funnels, presses
  above, front belt to the vault, a trapdoor over the belt; filter ingots
  and blocks so basins don't craft iron trapdoors.
- **Gold:** cobble → gravel → sand → clay (washed) → clay blocks (pressed)
  → terracotta (bulk-blasted on a slow belt) → a barrel releasing full
  stacks → red sand → gold nuggets (washed); weighted ejectors tuned to
  one central pile.
- **Food and trade:** windmill-driven bread line run slow so one washer
  and one cooker keep pace; a trading stall of two depots, a smart
  observer, a locked barrel and two mechanical arms.

## Power

- Water wheels and windmills early; a rotation speed controller inside
  the building; large cog to small doubles a pump's speed.
- Steam: blaze burners under tanks with engines on the sides, water pumped
  from a river; leave room to grow the boiler. Refuel loop: dripstone
  lava into cauldrons, pump to a spout over a depot, a brass funnel that
  admits only empty buckets, one arm serving every burner.
- Tune speed by trial (32 reversed beat 40; 67 beat 64 and 96 for the
  crafters). Use encased chain drives rather than chains of gearboxes.

## The building

- Walls of polished granite with brick and granite accents (or the
  reverse) under a deepslate roof; stone below and spruce above for a
  house; andesite and grey cast iron for machinery and pipes.
- Smokestacks that really vent; unwanted exhaust out a small chimney
  behind. Windmills and water wheels on the outside, even where a wheel
  only reads (two big wheels under a pond on the forge).
- Inside: open ceiling over the machines, exposed cogs, extra tanks to
  show the liquid, lava behind fans, glass (copycat panels) round the
  generator; drive shafts under the floor; belts straight, level, never
  across the middle of a floor; every machine in a row running; brass
  funnels on the front of every basin.
- A cozy upper room with lighting other than torches and a readout.
- Oil rig: flare stack, derrick over the well, tanks, a crane, catwalks
  and railings over the water, metal recoloured as salt-rusted, vines as
  seaweed. The rig is built round the pipe, which is found first.

## Villages

Tear down, flatten, centre first (a fountain whose wheels power the
stalls), then one building per job in the largest space left; slopes
become fields; small houses each with a visible power source; the
whole-site detail pass last. Each building: outline, vanilla texture
pass, then machines.

## Trains

Click a track end to preview and lay curves; slopes build themselves on
girders. A named station, bogeys from train casing, the whole body glued
(unglued parts stay behind), a looping schedule given to a seated
conductor. Steam look: wide base, flywheels as wheels, chutes as stacks,
grey glass cab.

## Steel, oil and pollution (addons)

Steel and oil match Create: The Factory Must Grow (he never names it):
vent coke ovens or they choke; hollow 3x3 blast furnace with reinforced
corners; oil found by a surface scanner at 64 RPM and piped up from
bedrock; distillation on fireboxes; cold-start the engine by hand.
Pollution of the Realms makes exhaust visible: vent through stacks and
roof holes so it gathers as a cloud above the works; an optical sensor at
range 5 can open vents automatically. Pipe brackets keep parallel lines
apart.
