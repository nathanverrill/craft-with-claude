---
# Provenance, kept out of what the model reads: A study of Deepak Shenoy's published work, not his own words beyond the short quotes, and not endorsed by him.
name: shenoy-scale
description: Use when choosing the scale of a LEGO model of a real building, landmark or skyscraper, measuring the real thing, setting floor heights in plates and window spacing in studs, or checking whether a model's proportions and counts are right.
research:
  - docs/lego/shenoy.md
---

# Choosing the scale and measuring

Scale is the first decision and the most important one. Make it before
any part is placed, write it down, and do not change it halfway.

## Units

- A stud is 8 mm across. A plate is 3.2 mm tall. A brick is 3 plates,
  9.6 mm.
- A 1 x 1 brick is 6:5, taller than wide: 3 plates up, 2.5 plates
  across. So 2 studs across = 5 plates up. Every sideways (SNOT) part
  and every round shape depends on this.
- Minifig scale is about 1/40. Landmark and skyscraper models in this
  manner run from about 1/150 to 1/360; about 1/200 is the usual
  starting point.

## Measure first

Do not eyeball. For each real building, write down before designing:

- Footprint, each section's width and depth, in metres or feet.
- Heights: overall, to each setback, to the roof, to the spire tip.
- Floor count of each section, and the floor height (older towers
  about 12 ft, 3.66 m, a floor).
- On each face, the windows: how many, how they group into bays or
  banks, and how wide the gaps are compared with a window.

Take them from the brief, from published dimensions or drawings, or
from a photo by ratio: with one known dimension, the others follow from
the pixel counts. Name where each figure came from. A figure you
estimate is a working value; say so in the report.

## The rule

Choose the smallest scale that still shows the right number of floors
and the right windows on every face. Smaller means fewer parts and a
model someone can build; any smaller and the counts are lost.

## The method, step by step

1. **Start from the largest section** (the main tower), not the whole
   building.
2. **Windows to studs.** Give each window one stud. Count the long
   face in window widths, gaps included where a gap is as wide as a
   window, and that is its width in studs. (Empire State Building main
   tower: 30 studs by 22.)
3. **Scale from the studs.** Scale = real width / (studs x 0.8 cm).
   Check it against the other face; the two should agree within a few
   percent. (184 ft = 5608 cm over 30 x 0.8 = 24 cm gives 1/230; the
   22-stud face agrees.)
4. **Height.** Real height / scale, in cm, then / 0.32 for plates.
   (1454 ft at 1/230 is about 76 in.)
5. **Floor height in plates.** Floor height / scale / 0.32 cm, rounded
   to whole plates. (12 ft at 1/230 = 1.59 cm = 5 plates; at 1/156,
   7 plates.)
6. **Gaps that fall between studs.** A gap 1.5 window widths wide must
   become 1 or 2 studs. Pick the one that keeps the face's total width
   closer, and accept it: perfect is not to be the enemy of good.
7. **When parts force a different floor height, keep the height and
   change the count.** If the window and corner details need 6 plates
   a floor instead of 5, the section's height stays true and its floor
   count drops in proportion: 42 floors x 5/6 = 35. A model that keeps
   the count and grows a sixth taller looks wrong. Say in the report
   which section lost floors and why.
8. **Apply the same scale to every other section**, setback and spire.
9. **Estimate the parts** before building (below). If it is over the
   budget, go one step smaller: the next stud count down that still
   keeps a stud a window, or, as a last resort, one stud a window bank
   instead of a window, and say that the window count was given up.

## Worked figures from his models

| model | scale | floor height |
|---|---|---|
| Empire State Building, Chrysler Building | 1/230 | 5 plates (6 in the main tower, with fewer floors) |
| American International Building | 1/192 | |
| Rockefeller Center | 1/180 | |
| Hearst Tower | 1/156 | 7 plates |
| first Empire State model (one stud a bank) | 1/360 | |

Piece counts climb fast with scale: about 20,000 parts for a 6-ft
Empire State Building at 1/230; a half-size one's outer shell alone
was near 10,000.

## Parts budget

Working values, not his: a model for someone to buy and build is
hundreds to a few thousand parts. At skyscraper scales that means a
small building, or one tower of a group, or a smaller scale than his.
Hollow walls two studs thick (`shenoy-walls`) are the usual cost; a
solid fill is not.

## Checks

- Studs across each face = window count (and pier count) of the real
  face.
- Scale from width and from depth agree.
- Floor count per section matches, or the change is stated with its
  reason.
- Overall height in cm matches real height / scale, within a plate or
  two per section.
- Set the rendered model beside a photograph of the real building at
  the same angle. That comparison is the test of accuracy.
