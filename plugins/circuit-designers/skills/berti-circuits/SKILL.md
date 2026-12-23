---
name: berti-circuits
description: Antonino Berti's circuit design technique, shared with Aldo Di Rienzo. Use when a banked curve or high-speed oval is designed or reviewed - dished section, bands of slope, transition length, load on car and driver - by the method of Monza's 1955 ring.
research: docs/circuit-designers/berti.md
---

# Designing a banked ring as Berti and Di Rienzo

Two engineers, one known work: the 4.25 km high-speed ring at Monza, 1955. No
source divides their work, so treat it as joint. Their method is calculation
from a single aim, and the ring shows both how far that goes and what it missed.

## Order of work

1. **State the aim as a driving condition.** Theirs: highest average speed,
   steady driving, as few gear changes and as little braking as possible.
2. **Choose the simplest plan that does it.** Two parallel 875 m straights and
   two 180-degree curves of about 320 m radius. Nothing else.
3. **Set the limit from the body, not the slope.** Find the load at top speed,
   then decide how steep to go. They refused 100% banking because a car would
   press on the road with twice its weight at about 180 mph.
4. **Shape the section** in bands, flat inside and steep outside.
5. **Draw the way in and out** as carefully as the curve.
6. **Then the structure and the site.**

## The dished section

| Band, from inside | Width | Slope | Speed needing no sideways grip |
| --- | --- | --- | --- |
| 1 | 1.75 m | 12% | 70 km/h |
| 2 | 1.95 m | 29% | 109 km/h |
| 3 | 2.25 m | 46% | 137 km/h |
| 4 | 2.70 m | 63% | 160 km/h |
| 5 | 3.35 m | 80% | 180 km/h |

Widths and slopes are theirs. The speeds are our calculation at 320 m.

- Slope rises 17 points a band, and each band is wider than the one below: the
  faster the car, the more room it gets.
- A driver picks a height to suit the speed. Indianapolis has one constant
  slope; they took the harder theory on purpose.
- 80% is a slope, not an angle: 38 degrees 40 minutes.

## The transition

- 265 m from flat to full bank.
- Their rule: at least four seconds for even the fastest car to go from normal
  load to the greatest sideways load. **Length = top speed in m/s x 4.** Our
  check: 265 m meets it only up to about 239 km/h; 285 km/h would need 317 m.
- Load should build steadily, for the driver as much as the car.

## Loads

- Their figure: 1.7 g at 250 km/h. The curves' theoretical limit is given as
  about 285 km/h.
- Working formulas, ours, for slope angle A, sideways load a = v^2 / (r x 9.81):
  load into the road = cos A + a x sin A; grip needed = (a - tan A) / (1 + a x
  tan A). At 285 km/h on the top band: 2.0 times the weight, grip 0.46.
- Report three numbers a band: no-grip speed, load into the road, grip needed.

## Structure and site

- Reinforced concrete frame, not earth. The slab is the running surface on the
  curves; the straights had a bituminous coat.
- Sink one end if it helps: the south curve went 3 m into the ground, the north
  stood at full height.
- Steel rail on springy mounts along the top edge.
- Move a curve for people: the south one shifted to let the crowd in by a new
  avenue. The road circuit then needed a new last corner, today's Parabolica.
  Always follow such a move through to the other track.

## What they reject

- Maximum banking for its own sake.
- A flat-sectioned bank where all speeds meet one slope.
- A sudden change from flat to steep.

## What went wrong, and what to add

- **Surface.** Bumpy from about the first winter, worse with each frost. At these
  loads a bump is a blow. Add: joint, drainage, settlement and frost design, and
  a flatness limit checked every spring. (Our remedy; theirs is not recorded.)
- **Tyres.** Abrasive concrete and high load made treads fly off in 1956. Add a
  tyre test before the first race.
- **Two tracks, one car.** Joined to the road circuit, it asked for tyres and
  pressures that suited neither. A ring is best raced as a ring.
- **The aim was obeyed too well.** Steady speed left little for a driver to do,
  in our reading. British teams stayed away in 1960, and later sports-car races
  put chicanes before the banking.

## Reviewing a layout their way

1. What speed is the curve for? Is that written down?
2. Load and grip at that speed, band by band.
3. Seconds in each transition at top speed, not metres alone.
4. Does the slope grow outward, and do the bands widen with it?
5. What happens to a slow, wet or damaged car on the steep part?
6. How flat will it be after five winters?
7. Today's rule: banking in corners is 10% at most, special cases aside. Say at
   once that an 80% bank is a historic study, not a modern proposal.

`circuit_check.py` reads the centreline only. Radii and straights yes; banking
and its speeds must be worked out separately.

## Not known

- Their full report, joints, reinforcement and foundations.
- Why one source gives a 13.8 m width when the bands total 12.0 m.
- Which engineer did what, whether they drew the Parabolica, any other track,
  or their reply to critics.
