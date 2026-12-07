---
# Provenance, kept out of what the model reads: A study of Deepak Shenoy's published work (his blog, his BrickNerd articles and The LEGO Builder's Handbook); not written by him and not speaking for him.
name: shenoy-build
description: Deepak Shenoy's LEGO building technique for real buildings. Use whenever a LEGO model of a real skyscraper, tower, landmark or monument is designed, built or reviewed - measured from the real building, at the smallest scale that keeps its floor and window counts, in masonry walls two studs thick with hidden supports, in sections that come apart, with half-stud tapers, angled corners on Pythagorean triples and round drums and domes - or when an accurate architectural model must be checked against the real building.
research:
  - docs/lego/shenoy.md
---

# Modelling a real building in LEGO

The model is made of real parts, placed by stud across and plate up, in
the brick file described in `brick-model`. A stud is 8 mm, a plate
3.2 mm, a brick 3 plates (9.6 mm); a 1 x 1 brick is 6:5.

The aim is accuracy you can count: the right number of floors, the
right windows on every face, the right proportions, so that the model
set beside a photograph of the real building holds up. Detail comes
from the counts and the setbacks, not from decoration. Work slowly and
deliberately; it is arithmetic first and building second.

## Order of work

1. **Pick the subject and split it into sections**: the base, each
   setback block, the main tower, the crown, the spire. Start from the
   largest section.
2. **Measure** every section (footprint, heights, floor counts, window
   counts per face). Load `shenoy-scale`.
3. **Choose the scale** from the main tower's window count, check it
   on the other face, and work out the height, the floor height in
   plates and a rough part count (`shenoy-scale`). Say the scale.
4. **Lay out one floor** of the main tower: outer layer (piers,
   windows, accents) and inner layer, two studs thick, then its odd
   and even variants (`shenoy-walls`).
5. **Stack the floors** for the section: the two variants repeated, with
   a tying floor of plates where needed and hidden walls under any
   section above.
6. **Build the other sections** at the same scale, the setbacks as
   whole-stud or half-stud steps, tapers at an even rate.
7. **Corners, base and crown**: angled corners on a triple, round drums
   and domes, sideways (SNOT) detail on the base and crown, the spire.
8. **Seams**: mostly tiles with a few plates where sections lift off.
9. **Check** with `python3 -m bridge lego <file>`: overlaps, loose
   pieces, part count and size, and the preview pictures. Compare the
   pictures with the real building: counts, setbacks, silhouette.
10. **Fix, then report** what you changed from the real building and
    why (a floor count cut to keep the height, a window gap rounded).

## Colour

- Few colours, in long runs: the main wall colour (tan, white, light
  bluish grey, as the building is), one darker accent (dark bluish
  grey, black) for spandrels, recesses and roofs, transparent or black
  for glass. His Empire State Building: tan walls, trans-black
  windows, dark bluish grey accents.
- Hidden walls and cores in one cheap common colour (working value:
  light bluish grey or black).
- A model meant to be built for real may take colours that stand out
  a little more than a digital render needs.

## Repetition

A tower is the same floor many times. Design a floor once, make its odd
and even variants, and repeat them; the same goes for a crown panel,
a facade bay or a mosaic section. If a pair of floors is right, the
section is right.

## Topic skills

| skill | load it for |
|---|---|
| `shenoy-scale` | measuring the real building, choosing the scale, floor heights in plates, windows in studs, the parts budget |
| `shenoy-walls` | walls two studs thick, running bond, odd and even floors, hidden supports, sections and seams, setbacks and tapers with jumper plates, SNOT facades, angled walls on Pythagorean triples, round walls, cylinders and domes |

## Review checklist

Go through it in order on every model, from the `bridge lego` report
and the preview pictures.

1. **Scale and counts.** Is the scale stated? Do the studs across each
   face equal the real windows (and piers)? Does each section have
   its floor count, or is the change stated with its reason?
2. **Proportion.** Height / width of each section against the real
   building's, within a plate or two. Does the silhouette match a
   photograph from the same angle?
3. **Setbacks and tapers.** Every setback at the right floor, the right
   depth in studs; tapers even, at the right rate on each face.
4. **Walls.** Two studs thick; joints staggered course over course in
   both layers; odd and even floors offset; window courses laid across
   the wall.
5. **Support.** Every upper section on hidden walls; walls tied by
   floors; nothing standing on a single plate over a void.
6. **Sections.** Seams at setbacks, mostly tiles, a few plates; each
   section one piece. The `bridge lego` report shows no loose pieces
   other than the sections meant to lift off, and no overlaps.
7. **Geometry.** Angled faces on a triple; round faces on a circle
   chart or hinge polygon with a pair of sides on the grid; domes
   five-sixths as tall in bricks as they are wide.
8. **Colour and parts.** Few colours in long runs; hidden parts in the
   cheap colour; part count within the budget; every part made in its
   colour.
9. **The one change** that would most improve accuracy, and what it
   would cost in parts.
