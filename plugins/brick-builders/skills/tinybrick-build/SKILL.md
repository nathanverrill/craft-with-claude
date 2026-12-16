---
# Provenance, kept out of what the model reads: A study of the published videos of the YouTube channel Tiny Brick City; not written by its creator, not speaking for them, and not affiliated with or endorsed by them or the LEGO Group.
name: tinybrick-build
description: Tiny Brick City's microscale reduction technique. Use whenever a big LEGO model, a minifigure-scale or Modular building, a landmark or a real building is shrunk to microscale or to a small fixed footprint (an 8 x 8 plate or any plot the request gives), whenever a LEGO model must come down to a practical part count, or when deciding which features survive a change of scale and saying what was dropped.
research:
  - docs/lego/tinybrick.md
---

# Shrinking a building to a small footprint

The model is made of real parts, placed by stud across and plate up, in
the brick file described in `brick-model`. A stud is 8 mm, a plate
3.2 mm, a brick 3 plates.

The footprint is the rule and the budget. Choose it first (8 x 8 studs
unless the request gives another) and do not let the building creep past
it. Fewer studs means fewer parts; the part count follows from the
footprint, not the other way round. You cannot keep every detail. Keep
enough that the building is recognised in one picture, render each kept
feature in the fewest parts that read, and say what went. The illusion
from a normal viewing distance is enough; the simplest version that
works is usually the right one at this scale.

## Order of work

1. **Know the original.** Read what you are given: the set, the Minecraft
   build (`bridge cube`, a grid or `.nbt`), photographs or a description
   of the real building. Note its footprint, height, floor count and its
   big masses (a centre block that projects, a tower, a dome).
2. **Fix the plot and the budget** with `tinybrick-microscale`: the
   footprint in studs, the height in plates, the reduction factor, the
   floor count you can afford, and a part budget. Say them.
3. **Decide what is out at once.** No interior: the inside is solid or
   hollow structure. No working mechanisms (revolving doors, opening
   roofs). Nothing printed unless asked.
4. **List the defining features** and rank them: what makes this
   building itself and not its neighbour (the projecting centre, the
   green roof, the pillars, the one great window, the statues, the sign).
   Usually five to eight. Expect to keep two or three whole.
5. **Block out the masses** in plain bricks and plates of the main
   colour, just to get size and proportion right: footprint, height,
   the projecting and set-back blocks, the roof line. It will look
   awful. Write it and check it with `python3 -m bridge lego <file>`.
6. **Make the front stand out of the flat**: piers or pillars half a
   stud forward, the centre block forward, windows set back, one floor
   line. A first micro version is always too flat.
7. **Solve the hard features one at a time**, each as a few lines tried
   on its own before it joins the model: the windows, the door, the
   roof, the crown or dome (`tinybrick-microscale`). If a feature will
   not fit its space, it goes; note it.
8. **Bring it together.** Sides and back plain where the building will
   stand against another; finished where it will be seen.
9. **Check against the original side by side** (the `bridge lego`
   pictures against the original's picture or description). If the big
   shape is wrong (a section that projects in the original sits back in
   yours), fix that before any detail: one change to the mass does more
   than ten details.
10. **Count and cut.** Read the part count. Over budget: cut the
    lowest-ranked feature first, then replace runs of small parts with
    long ones, then hollow the core. Never cut the top-ranked feature to
    save parts.
11. **Fit it beside its neighbours** if there are any (`tinybrick-fit`).
12. **Report**: the footprint, height, factor and part count; the
    feature list marked kept, rendered by a stand-in, or dropped, with a
    few words why each dropped one went.

## Rules of reduction

- **Volume, not height.** A landmark that looks too small beside its
  neighbours gets a bigger plot (two plots, or double the footprint),
  not a taller tower: added height makes it read as a different kind of
  building.
- **Proportion with the neighbours beats a literal copy.** Drop a
  repeated floor rather than stand twice as tall as the street. Keep the
  floor count only when the building's character is its height.
- **A footprint is not stretched for one building.** If a design cannot
  shrink to the plot because something inside it has a fixed size (a
  vehicle bay, a stair), keep the larger plot and say so rather than
  break the thing it is for.
- **Big simple masses shrink well; odd angles and many small details do
  not.** When the original is all small details, choose the two that
  carry it and let the rest go.
- **An oversized feature is allowed** when it tells what the building is
  (the sign, the eye-catcher over the door). Size beats colour: the
  right-sized stand-in in the wrong colour reads better than the right
  colour at the wrong size.
- **Make an error look intended.** A row of extra plate lines becomes a
  masonry texture band; a gap at the back of an old roof can stay.
- **Finish rather than refine forever.** When the recognisable features
  are in and the count is in budget, stop.

## Colour

- One main wall colour, one frame or trim colour, and touches of a third
  (white or gold) so the walls do not read flat. A plain building may be
  almost all one colour.
- A colour the parts do not come in is swapped for the nearest made
  colour, and the swap is said. Make up a lost colour with a small accent
  next to it rather than a large patch in the wrong one.
- Hidden inner parts in one cheap common colour (working value: Light
  Bluish Gray or Black); check none shows in the pictures.

## Topic skills

| skill | load it for |
|---|---|
| `tinybrick-microscale` | the plot, height, factor and part budget; how each feature is rendered at micro: walls, depth, piers, windows, doors, roofs and domes, signs, statues and ornament, texture, people, lamps, trees and cars |
| `tinybrick-fit` | fitting a shrunk building beside others: matching heights and floor counts, backs and sides, districts and background buildings, shared street furniture, modules that join underneath |

## Review checklist

Go through it in order, from the `bridge lego` report and pictures.

1. **Plot.** Does the building stay inside the stated footprint? Is the
   footprint, height, factor and part count stated?
2. **Recognised in one picture?** Put the front picture beside the
   original. Would someone name it? If not, which ranked feature is
   missing or too small?
3. **Big shape.** Do the projecting and set-back masses match the
   original's, in the same order? Roof line and silhouette right?
4. **Depth.** At least two planes on the front (piers or a centre block
   forward, windows back). No front that is one flat wall.
5. **Features.** Each one kept is in the fewest parts that read; each
   one dropped is listed with its reason. No feature kept at a size that
   takes over the facade (a rose window that fills the gable).
6. **Proportion.** Height against neighbours or the stated ratio; floor
   count consistent with the city or set it joins.
7. **Parts.** Within budget; long parts where a run of small ones would
   do; spans across joints, not two small parts side by side; hidden
   parts in the cheap colour; every part made in its colour.
8. **Holds together.** One piece, no overlaps, no loose parts (micro
   designs are mostly solid inside: use that).
9. **The one change** that would most improve the likeness, and what it
   would cost in parts.
