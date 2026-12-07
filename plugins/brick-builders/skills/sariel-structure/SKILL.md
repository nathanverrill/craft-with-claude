---
# Provenance, kept out of what the model reads: A study of Paweł "Sariel" Kmieć's published work (his book's chapter headings on building strong, his posts on models that sagged or broke, his gears tutorial) with general LEGO System practice; not written by him and not speaking for him.
name: sariel-structure
description: Use when the frame, chassis, walls, roof or overhangs of a LEGO model are planned, built or checked for strength in Sariel's manner - strength from how parts connect, pure system with no glue, weak links found and reinforced before the body goes on.
research:
  - docs/lego/sariel.md
---

# Structure: strength from how the parts connect

Units: studs across, plates up, a brick is 3 plates. The model is pure
system: no glue, no cut or modified parts, nothing held by friction
alone where a stud connection could hold it. Parts hold only where one
sits on another's studs; parts side by side are not joined. Sizes marked
"working value" are not from the sources.

## Why models fail

Name the failure before building against it:

- **Its own weight.** A long model bows in the middle; the end that
  carries the most mass sags. Fixing it later means a new chassis, so
  design the frame for the weight first.
- **A hurried frame.** A part with nothing proper under it breaks off.
- **Forces that push parts apart.** Anything that pushes along its own
  length (in his work a worm gear) needs a casing round it.
- **Weak pieces.** Some parts are simply weaker; choose the strongest
  that does the job.

## The frame comes first

- **Two rails the full length**, from front bumper to rear, under
  everything. Each rail is a laminate: at least two layers of plates (or
  a brick and a plate), the seams of one layer falling at the middle of
  the parts in the next. Use the longest plates the part library has, so
  each rail has few seams.
- **Rail depth grows with length** (working value): at least 2 plates
  for a model up to 24 studs long, a brick and a plate (4 plates) up to
  48, 6 plates or more beyond that.
- **Cross members** at each axle, at each end and at least every 8 studs
  between (working value): a plate or brick laid across both rails,
  sitting on their studs.
- **Axles tie in through the frame.** The axle brick runs under both
  rails; each rail sits on it. A wheel is joined to the model only
  through that axle brick.
- Check the frame alone with `bridge lego` before adding the body: one
  piece, no overlaps.

## Joints and bonds

- **Stagger every joint.** In a wall of bricks, the brick above covers
  each joint with at least 1 stud on each side, best by half its length.
  No vertical seam runs through more than 2 layers (working value).
- **Cross the plates.** In a stack of plates, lay each layer's long
  sides across the layer below. Two crossed plate layers make a stiff
  sheet; one layer of parallel plates splits along its seams.
- **Lock the corners.** At a wall corner, let one wall's end brick run
  past the corner in one layer and the other wall's in the next.
- **Two studs at least** for every part (working value); four or more
  for anything heavy (a cab, a boom, a turret). A part on one stud
  turns and pulls off.
- **Long runs in one part.** A long plate binds what is under it; a
  stack of 1 x 1s binds nothing beside it. Avoid columns of 1 x 1 bricks
  and walls striped in narrow vertical bands of separate parts; cap any
  such band with a full-width part above and below.

## Spans, roofs and overhangs

- **A roof over a hollow** spans wall to wall in single parts. Where the
  span is longer than the longest plate, lay two plate layers crosswise
  with offset seams, or put a rib down the middle on a bulkhead.
- **An overhang** (a bumper, a cab over the wheels, a load bed's rear)
  is held by a part that reaches back over support at least as far as
  it sticks out, never less than 2 studs (working value). A long
  overhang gets a plate layer over it as well, binding it to the body.
- **A bed or deck** sits on the frame, not on the body sides.

## Weak spots to look for

- A part touching only at its side: a loose piece.
- A heavy part high up or at one end.
- A long thin 1 x N plate taking a load across its narrow side.
- A seam running straight through a rail, a wall or a roof.
- An overhang or a span with nothing reaching back.
- A detail held by one stud.

## Even and odd

- Decide the width's parity first. An even width has a seam on the
  centre line; an odd width has a centre stud. Pick the one that centres
  the parts that must sit on the centre line (a 2-stud channel, a 1-stud
  ridge, a grille).
- The half stud is the smallest offset. Use offset parts (jumper plates)
  only if `brick-model` lists them; otherwise round to whole studs and
  say where.

## Studs up, and other parts

- Build studs up throughout unless `brick-model` lists bracket or
  side-stud parts; then a side panel may be fixed by them, with two
  brackets at least.
- Use tiles for finished tops only if `brick-model` lists them.
- Leave out what cannot be held by studs. Do not fake it.

## Checking

- `python3 -m bridge lego <file>` must report one piece and no overlaps.
  For each loose piece it reports, find what it should sit on and add a
  part that reaches into it, or remove it.
- Read the preview pictures: a sagging line or a gap at a seam shows
  where the frame is short.
