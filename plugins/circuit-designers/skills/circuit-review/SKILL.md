---
name: circuit-review
description: How to evaluate a racing circuit or a proposed layout and suggest changes - what each corner does, where cars can pass, safety, surface and drainage, spectators, and small changes with large effects - with a script that measures a centreline (corners, radii, straights, widths, gradients, rough speeds) and compares it with the FIA's planning figures. Use when asked whether a track is good, why a race there is dull, what to change, or to check a layout before it is shown or built.
research: docs/specialists/circuit-design.md
---

# Evaluating a circuit

Judge a circuit against what it is for and what it was allowed to be, then
against the racing it gives. Criticism of a finished corner is often about
land, a road or a rule the designer could not move.

## Order of work

1. **Purpose and limits.** Vehicles, use through the year, land, budget, what
   was already there. Use `circuit-atlas` for the known ones.
2. **Measure** with the script if there is a centreline.
3. **Walk the lap in order.** For each corner: what comes before, what the
   driver sees, the lines available, what a mistake costs and where, what comes
   next. Name its job. "None" is a finding.
4. **Follow two cars, not one.** Where does the follower lose touch? Where can
   they attack? What does defending cost? Where is the second chance?
5. **Look wider:** run-off and barriers, water, surface, bikes, access, views,
   noise, cost.
6. **Check against races.** Use several races and weather; the first race on
   new asphalt says little. Car rules, tyres and tow may explain more than the
   layout. If passing depended on an aid now gone, say so.
7. **Then opinion,** marked as opinion.

## Suggesting changes

Take the smallest change that works, and keep what people love. Try in order:

1. **Take away** a corner that spoils the run onto a straight (Abu Dhabi's
   chicane before the hairpin, Melbourne's old turns 9 and 10).
2. **Lengthen or move** a braking place, even by tens of metres.
3. **Widen or open an entry** so a late lunge is possible. Give the exit room
   too, or the hairpin blocks. Wurz's Monaco ideas are of this kind: move an
   apex two or three metres.
4. **Crossfall, kerbs and run-off.** Often cheaper than moving the track.
5. **Reprofile a corner** (width, radius, progressive banking).
6. **New section,** last.

For each, state: the fault, the change in metres, what it should do, what it
could spoil (the next corner may become flat out and stop being a corner), its
effect on run-off and drainage, a cost class, and how to test it. A change on a
loved corner needs a stronger case than anywhere else.

## The script

```
python3 <this skill's folder>/scripts/circuit_check.py track.csv [--start METRES] [--reverse] [--car f1|road] [--json]
```

The file has a header with `x,y` in metres in driving order, and optionally `z`
and `width` (or `w_right,w_left`). It prints every corner with its angle, least
radius, run in and rough speeds; the longest straight; height range and climb;
the lightness over crests; any crossing; the closest two parts of the lap; and each planning figure as `ok`,
`LOOK` or `not measured`.

What it is good for, and not:

- A `LOOK` is a question. Old and street circuits often go under 12 m.
- All `ok` is only a start: a dull or dangerous lap can pass every figure.
- Speeds come from a simple car on the **centreline**. Real cars cut the
  corners, so laps come out slow (Monza 93 s) and fast bends such as Suzuka's
  130R far too slow. Compare one layout with another; do not quote as fact.
- `passing candidate` means a long run in and a big drop to a slow corner. In
  tests it found Monza's chicanes, Bahrain's turns 1, 4 and 11, Shanghai's 1 and
  14, Interlagos's 1 and Austin's 12, and **missed** Montreal's hairpin,
  Austin's turn 1 and Suzuka's last chicane. It knows nothing about a following car, so argue the
  passing places yourself.
- Rough survey points make false radii and width changes. Look at the drawing.
- It does not know the site boundary or see steep braking, banking, drainage, run-off, barriers, sight lines or the pit
  lane. Check those by hand against `circuit-design`.

## Report

1. The verdict in two sentences.
2. What works, and why.
3. Faults in order of importance, each with place, cause and evidence.
4. Changes, smallest first, with the points above. Say which one you would do.
5. What was measured, what was read, what is judgement, what is not known.
