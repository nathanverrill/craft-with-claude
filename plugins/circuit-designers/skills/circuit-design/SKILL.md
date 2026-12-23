---
name: circuit-design
description: How to design a racing circuit or a new section of one - the brief, reading the site, placing the pits, drawing and linking corners, passing places, elevation, banking and camber, width, run-off, surface, drainage, spectators, cost and the order of work. Use whenever a race track, street circuit, club or track-day circuit, or a change to a corner has to be drawn or engineered.
research: docs/specialists/circuit-design.md
---

# Designing a circuit

A corner has no value alone. It is worth what the straight before it, the
corner after it and the ground under it make of it. Every designer studied
rejects collecting famous corners and joining them up: a copied corner loses
what made it work.

## Order of work

1. **The brief.** Which vehicles, at what level, how many days a year for what
   use? Racing is seldom the business: most days are track days, tests and
   events. Ask whether the client needs the top grade. A circuit shaped for the
   fastest cars feels dull in slower ones, and costs more.
2. **The site.** Visit, or study survey, photographs and terrain. Write down
   the boundary, slope, soil, water table, wind, noise neighbours, roads,
   power and what is already built. These set the envelope; they do not pick
   the answer.
3. **The start line and pits first.** The paddock, pit building and access need
   the largest flat area and fix where the lap begins.
4. **Many loose sketches, then few.** Thick pencil over the map. Published
   counts: about 75 layouts considered and 36 simulated for Miami, 31 for Las
   Vegas, 20 or more versions of one corner at Spa. Keep three that differ in
   kind, not in detail: a rough plan and a paragraph each is enough to choose.
5. **Draw in three dimensions from the start.** Plan, height and crossfall
   together. A change to help passing also moves run-off, drainage, earth and
   cost.
6. **Simulate, drive, change, repeat.** Speed profile, then a car following
   another, then drivers in a simulator. Ask several drivers: two will give two
   answers.
7. **Safety study,** then detail: kerbs, barriers, drains, surface.
8. **Stay through construction.** A few centimetres of crossfall, a moved kerb
   or another asphalt can undo the intent. Check the built levels.

## Drawing it

Write the lap as straights and arcs and let the script close it:

```
python3 <this skill's folder>/scripts/circuit_draw.py lap.txt track.csv --svg plan.svg
```

`--help` gives the format: `S 610`, `R 60 95 T1`, widths, heights at chosen
points, circles to keep out of, and `*` on the two straights it may stretch.
It reports the ground covered; compare that yourself with the boundary, with
room outside each corner for run-off. Then run `circuit_check.py` on the CSV
and **look at the plan**. The CSV has no crossfall: give that corner by corner
in the design.

## Making a lap that races

- **The basic passing place:** a corner that lets a follower stay close and
  leave fast, a long straight, then heavy braking into a slow, wide corner.
  Extending the straight can matter more than the corner: the Hungaroring
  gained its passing place when its main straight grew by 200 m, and one
  designer's "near misses" are places 50 m too short.
- **Give the attacked driver a bad choice.** Room for two lines on the way in
  means defending costs exit speed. Then place the next straight or corner so
  that the slower exit can be punished: a second bite.
- **Keep the field together early.** A quick chicane just after the start
  strings cars out. A slow, wide first corner, then another slow one, closes
  them up like an accordion.
- **Mistake generators.** Put a place that looks harmless but upsets traction,
  rotation or braking (a crest after the apex, a tightening radius, an apex
  hidden until late) where the cost comes later, on the next straight. Do it
  in a few places: on the edge everywhere, drivers simply back off.
- **Ask the car for opposites.** Fast corners that want a stiff, low car and
  slow, bumpy or steep ones that want a soft one. Teams then differ, and
  difference makes passing.
- **Linked corners** where greed in the first costs time in all the rest reward
  patience. They thrill drivers and rarely allow passing, so give them a
  purpose: they should lead somewhere that does.
- **Avoid** runs of slow 90-degree corners, a slow chicane just before the
  hairpin that begins a long straight, and long corners with one narrow line.
- Rules change what passing needs. Movable wings, tow and tyre behaviour differ
  by season, so test against the current car, not the one a famous corner was
  designed for.

## Using the ground

- Look for the hill first. Crest a corner over it; put a compression in the
  dip. Lay the track as a ribbon on the land and move as little earth as you
  can. Suzuka's crossover came from doing exactly that.
- Height hides and reveals. A blind apex is a test when the speed and run-off
  allow it, and a danger when a stopped car may be behind it. Say which.
- Crests take grip away with the square of speed, so the same crest that is fun
  in a road car is not allowed for the fastest cars. It can force a slow corner
  before it, as under Miami's bridges.
- **Banking** adds grip on more than one line if it grows towards the outside
  (progressive banking); a uniform bank mostly raises speed. A banked corner on
  its own can be dull: work on how the car arrives, the change of crossfall on
  entry, and the braking place after it. The run-off must suit the bank too.
- Camber can also be a trap: easing it at the exit, while it still falls to the
  inside, punishes the car that defended.
- **Slopes.** For scale: Bugesera's plan has 10% to 15%, and Bilster Berg, not
  an F1 circuit, 21% and 26%. Uphill shortens braking and makes a brave corner
  safer; downhill does the reverse, about 0.1 g for each 10%. Working limits,
  ours: no more than 5% down into the heaviest braking, and no crest that
  lifts a car by more than about 0.3 g where it brakes, turns or runs flat
  out. The checker prints that figure as a minus.

## Planning figures

From the FIA's Appendix O (2026 text), for new permanent circuits. Existing and
street circuits can be allowed less; check the current edition.

| Thing | Figure |
| --- | --- |
| Lap length | at least 3.5 km for an F1 race; advised not over 7 km |
| Straight | 2 km at most |
| Width | 12 m; 15 m on the grid and to the exit of the first corner |
| Change of width | no faster than 1 m in 20 m |
| Start line to first corner | preferably 250 m; a corner here turns 45 degrees or more with a radius under 300 m |
| Grid | 8 m a car in F1, 6 m otherwise; gradient 2% at most |
| Crossfall on straights | 1.5% to 3% |
| Banking in corners | 10% (5.7 degrees) at most, except in special cases; adverse camber not normally accepted |
| Verge | 1 m to 5 m, level with the track |
| Run-off | mostly outside corners, typically 30 m to 100 m; slope up 25% at most (not gravel), down 3% at most |
| Pit lane | at least 12 m wide, beside the start straight, entry and exit off the racing line |

Percent is not degrees: 10% is 5.7 degrees, 18 degrees is 32%.

Licence grades follow weight for power: grade 1 under 1 kg/hp, grade 2 from 1
to 2, grade 3 from 2 to 3, grade 4 above 3.

## Safety as part of the drawing

- Start from the speed at each point and where a car goes when it lets go:
  usually a straight line off the racing line at the point control is lost.
  Most critical cases start under braking, not at the apex. Plan for the odd
  ones too: a car that spins and rolls back, a pit exit, a crest.
- To reserve land before any simulation: distance = speed squared / (2 x
  deceleration), in m/s, along that straight line, less the track it crosses
  first. At 200 km/h it is 157 m at 1 g and 225 m at 0.7 g. That often exceeds
  the typical 30 m to 100 m, which is why barriers, slower approaches and the
  FIA's own analysis exist. Treat it as a comparison, not a size to build.
- If it cannot stop in time, in order: more run-off, a slower approach or
  corner, then an energy-absorbing barrier. A smooth continuous wall suits a
  shallow angle; a steep angle needs a barrier that absorbs energy. Think hard
  about where that barrier **ends**: Miami's crashes in 2022 were just past it.
- **Asphalt run-off** stops a spinning car in about a third less distance than
  gravel and spares track-day cars. **Gravel** punishes running wide but a fast
  car can skip across it. Mixed answers put gravel or grass where running wide
  would gain time, and asphalt where cars arrive out of control.
- **Bikes** need different things: gravel, wide level verges before corners and
  no barrier within reach. A good bike circuit is not automatically a good car
  circuit. Settle early which one gives way.
- Access roads, marshal posts, recovery and medical routes are drawn with the
  track. Bridges and tunnels shape the layout, so place them early.

## Surface and water

- Grip comes from stone, binder, texture, laying and weather together, not from
  a recipe. Start with local stone and climate, test, then lay a trial strip.
- A new surface is slippery and dirty off the line, which stops passing. Plan
  time and vacuum cleaning before the first race.
- Joints, plant distance, temperature and steady paving decide smoothness.
  Steep hills and cold weather make all of it harder.
- Follow the water over the whole surface. Puddles form where crossfall changes
  sign, at the foot of a slope and behind kerbs. Silverstone lost a race to
  water standing on a new surface in 2018.

## Street circuits

- Try to avoid a grid of 90-degree corners: look for waterfronts, parks, car
  parks and curving roads. Count every public road used: each brings its own
  authorities, and Madrid's designer cut them by more than half.
- Slow the cars **before** the narrow part. Baku put a sharp corner ahead of a
  street 7.5 m wide.
- Manholes, bumps, tram lines, trees, hotel doors and the days needed to build
  and clear are design matters.

## Track days and club use

If most days are for ordinary drivers, design for them as hard as for the race:

- One or two links that split the lap into loops that can run at once, each with
  its own pit exit. Decide them with the main lap, not after.
- Corners that read clearly, room to recover on asphalt, and no wall near where
  a novice will leave. Check the lap with `circuit_check.py --car road`: a
  corner flat out in a road car has no job on those days.
- Noise, a skid or handling area, workshops and a small paddock matter more
  than grandstands.

## People and money

- Bring the slow part of the lap to the crowd and let stands see several
  corners. A compact lap frees land and shortens walks.
- Bringing roads, power and drainage to a site can be a third of the cost, so
  share it with other uses. Design stages that work if the next is never built.

## Handing over a design

1. The idea in two sentences, and who it is for.
2. The lap in order: each corner's direction, angle, radius, entry and least
   speed, height and crossfall, and **its job**. Drop any corner with no job.
3. A centreline file (`x,y,z,width`, metres, driving order) and a plan.
4. The `circuit_check.py` result, with every LOOK answered.
5. Passing places and why each should work; what could stop it.
6. What was rejected and why.
7. What is assumed, and the survey, simulation or test that would settle it.
