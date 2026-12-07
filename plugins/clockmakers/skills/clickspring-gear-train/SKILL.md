---
# Provenance, kept out of what the model reads: A study of Chris Budiselic's (Clickspring) published work; not his own instruction, and he is not affiliated with or endorsing this project.
name: clickspring-gear-train
description: Use when designing or checking a visible gear train in Clickspring's manner - which wheels and pinions mesh, tooth counts and ratios that give real time from an escapement, wheel crossings, frames and pillars, and the sizes at build scale that make gears read as gears.
research:
  - docs/clockmakers/clickspring.md
---

# Designing a visible gear train in Clickspring's manner

Direction for the whole look is in `clickspring-principles`.

Said in his work: the parts, their names and jobs, a 290-tooth great
wheel, a centre arbor turning once an hour, motion work reducing by 12,
a pendulum of about one second per swing, recoil pallets, spoke counts
of 4, 5, 6 and 8, tapered spokes, and the Antikythera counts 20/95,
14/96, 52/52. Everything else here (the example counts, every size at
build scale) is a working value from ordinary clock arithmetic, not his
figures. A block is 1 m.

## Names

- **Wheel**: 20 or more teeth. **Pinion**: fewer than 20, called
  leaves. Wheels are crossed-out brass; pinions are solid steel.
- **Arbor**: the shaft. Each arbor of the going train carries one wheel
  and one pinion. The wheel of one arbor drives the pinion of the next.
- **Going train**, from power to escapement: great wheel (on the
  mainspring barrel) -> centre pinion; centre wheel -> third pinion;
  third wheel -> fourth pinion (if used); last wheel -> escape pinion;
  escape wheel -> pallets -> crutch -> pendulum.
- **Motion work**, in front of the front plate, behind the dial: the
  centre arbor's hourly turn reduced by 12 for the hour hand.
- **Ratchet, click and clickspring** on the barrel arbor hold the wind;
  **stopwork** (two small wheels on the great wheel) limits it.

## The arithmetic of real time

- A meshing pair's ratio is driver teeth / driven leaves. The driven
  arbor turns that many times for each turn of the driver.
- The **centre arbor turns once an hour** (said): the minute hand sits
  on it.
- With a **seconds pendulum** (one second per swing, as on his clock)
  and a recoil or anchor escapement, the escape wheel moves one tooth
  for every two swings. A **30-tooth escape wheel** then turns once a
  minute and can carry a seconds hand.
- So the product of the ratios from the centre arbor to the escape
  arbor must be **60**.
- Hours per turn of the barrel = great wheel teeth / centre pinion
  leaves.
- Motion work: two pairs whose ratios multiply to **12**.

Worked examples (working values, not his clock's counts):

| train | pairs | product |
|---|---|---|
| full-size clock, two stages | centre 64 / third pinion 8; third 60 / escape pinion 8 | 8 x 7.5 = 60 |
| build-scale display, three stages | centre 24 / 6; third 24 / 6; fourth 30 / escape pinion 8 | 4 x 4 x 3.75 = 60 |
| great wheel | 48 / centre pinion 8 | 6 hours per barrel turn |
| motion work, full size | cannon pinion 12 / minute wheel 36; minute pinion 10 / hour wheel 40 | 3 x 4 = 12 |
| motion work, build scale | 6 / 18; 6 / 24 | 3 x 4 = 12 |

The Antikythera day-pointer train he co-proposed (said): a fixed 20
meshing with 95; 14 on the 95's arbor meshing with 96; two 52s that
only idle and reverse. Ratio 95 x 96 / (95 x 96 + 20 x 14) = 9120 /
9400 = (19/235) x 12: twelve lunations per turn. Idlers of equal count
change direction without changing the ratio.

## Sizes at build scale (working values)

A tooth must be at least one block with a one-block gap beside it to
read, so the pitch along the circle is 2 blocks. Then pitch radius
r = teeth / 3.14.

| teeth | pitch radius | across the tips |
|---|---|---|
| 6 (pinion) | 1.9 m | about 6 m |
| 8 (pinion) | 2.5 m | about 7 m |
| 18 | 5.7 m | about 13 m |
| 24 | 7.6 m | about 17 m |
| 30 | 9.5 m | about 21 m |
| 36 | 11.5 m | about 25 m |
| 48 | 15.3 m | about 33 m |
| 64 | 20.4 m | about 43 m |

- Teeth stand 1 block proud of the pitch circle and the gaps go 1
  block in. On wheels over 40 teeth, teeth 2 blocks deep read better.
- Pinions under 6 leaves do not read as pinions. Use 6 or 8.
- Wheels over about 64 teeth do not fit a build. His 290-tooth great
  wheel cannot be shown tooth for tooth; show a great wheel of 40 to 64
  and keep its ratio true to the pinion it drives.
- Centre distance between two meshing arbors = r1 + r2, rounded to the
  block. Teeth of one sit in the gaps of the other; check one tooth
  sits fully in a gap on the line between the centres.
- The display train above, with a 48-tooth great wheel, has centre
  distances of about 18, 9.5, 9.5 and 12 m from barrel to escape
  wheel; zigzagged upward it needs a frame about 40 to 50 m tall and
  35 m wide. For a smaller build, scale every wheel together or show
  fewer stages; never shrink one wheel alone.
- The pendulum hangs about as long as the frame is tall (inferred from
  his clock's look), its bob a contoured lens 1/5 to 1/4 of the frame
  width.

## Layers in depth

The train is three-dimensional: wheels on different arbors overlap in
front view but sit at different depths.

- Front plate and back plate 1 block thick each, 5 to 9 blocks apart.
- Each arbor is a 1-block steel rod from plate to plate, with a round
  boss 3 blocks across on each plate where it pivots.
- A wheel and the pinion it drives share one depth layer. A wheel and
  the pinion on its own arbor sit in adjacent layers.
- Lay the train out as a staircase in depth as well as in height:
  great wheel at the back, escape wheel toward the front, so a viewer
  sees each wheel's crossing without one hiding the next (working
  value).
- Motion work and dial in front of the front plate, 2 to 4 blocks out
  on three dial pillars.

## Wheel crossings

- Spoke counts: 4, 5, 6 or 8 (said, "the traditional" numbers). Use 4
  on wheels under about 8 m radius, 5 or 6 on middle wheels, 8 on the
  great wheel (his crossed-out wheel has 8). Vary the count between
  wheels of one train.
- Straight spokes that taper: widest at the boss, narrower at the rim
  (said that width is set at both; direction is a working value). At
  build scale 3 blocks wide at the boss, 1 to 2 at the rim.
- Rim (the band that carries the teeth): 1 to 2 blocks deep inside the
  tooth roots, about 1/8 of the radius.
- Central boss: a solid disc about 1/4 of the wheel's diameter.
- All spokes of one wheel identical and evenly spaced.
- The openings between spokes are the largest areas of the wheel: the
  wheel should read mostly as air.

## Escapement and pendulum

- Escape wheel: the smallest crossed-out wheel, teeth pointed and
  raked, with a larger pitch than the train wheels (his needed its own
  cutter).
- Pallets: an anchor-shaped steel piece across the top of the escape
  wheel, its two arms spanning a quarter to a third of the escape
  wheel's circumference (working value).
- Crutch: a thin rod from the pallet arbor down to the pendulum rod.
- Suspension and regulator above the pallet arbor on the frame
  centreline; a knurled thumbwheel on the regulator.

## Frames and pillars

- Two plates of one outline: a Y or a scrolled frame, bars 1/15 to
  1/10 of the frame height wide, round bosses at every pivot and
  pillar, open everywhere else.
- Three turned pillars between the plates, all identical: a central
  groove, tapers both ways, curved ends.
- Four legs, identical, contoured, on a dark wood plinth with brass
  feet.

## What must be visible

- Every wheel and pinion of the going train, each crossing readable.
- At least one meshing pair seen edge-on, teeth interleaved.
- The escape wheel and pallets, and the pendulum below.
- The barrel and great wheel, and the click on its ratchet.
- The chapter ring as an open ring, the train behind it seen through
  the centre.

## What to avoid

- Gears that mesh with nothing, or pairs at the wrong distance.
- A ratio claimed in a brief or sign that the shown counts do not give.
- Solid disc wheels.
- One spoke count on every wheel.
- Pinions drawn as small spoked wheels.
- Every wheel at one depth, flattened into a relief.
