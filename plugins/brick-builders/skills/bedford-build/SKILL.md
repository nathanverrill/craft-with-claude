---
# Provenance, kept out of what the model reads: A study of Allan Bedford's published book (The Unofficial LEGO Builder's Guide); not written by him and not speaking for him.
name: bedford-build
description: Allan Bedford's LEGO building technique. Use whenever an original LEGO model is designed, planned, built in parts or reviewed from fundamentals - outline, features, details; a chosen scale; plates and bricks planned on a design grid; overlapping bonds - for any subject, at microscale, minifig, miniland or jumbo scale, or as a sculpture or mosaic.
research:
  - docs/lego/bedford.md
---

# Building a LEGO model from fundamentals

The model is made of real parts, placed by stud across and plate up, in
the brick file described in `brick-model`. A stud is 8 mm; a plate 3.2
mm; a brick is three plates, 9.6 mm. A 1x1 brick is 5 wide to 6 tall.

The aim is the feeling of the real thing, not a replica: the
recognisable shape with as few parts as possible. A model that holds
together, made of parts that exist, beats a detailed one that falls
apart.

## Order of work

1. **Limit the scope.** Say in one line what the model is and what it is
   not (the tower, not the city block). Pick a subject that reads by its
   shape.
2. **Pick the scale** with `bedford-scales`: it fixes how many studs and
   plates the subject gets. Write the factor and the overall size in
   studs and plates before placing a part.
3. **Sketch the edges.** Plan the outline on the design grid (one row a
   plate, three rows a brick, one column a stud): front and side
   silhouettes only, no detail. If it is too big, too small or the
   profile is wrong, sketch again; a second or third sketch is normal.
4. **Find a 1x1.** Find a part of the outline that is one stud by one
   brick and size everything else from it. Decide which areas are
   bricks (bulk) and which plates (steps of a third, fine profile).
5. **Identify the features.** Add the major shapes and patterns that
   make the subject itself: an entrance, a setback, a vertical channel,
   a roofline. Note which parts sit further back; depth is part of the
   sketch.
6. **Work from the bottom up.** Lay the base, then the walls in
   overlapping courses (`bedford-strength`), floor by floor. Put each
   layer of the file in order, bottom first. A sculpture is the
   exception: shape the identifying feature (a head) first and finish
   the foundation under it last, checking that what is above still has
   studs to sit on.
7. **Discover the details.** Choose only the few details critical to
   the overall feel. Suggest the rest by colour or depth: a window as a
   darker plate or a part set back a plate's depth, a door as a patch of
   another colour. Leave out sills, statues and signs that no part is
   small enough to make.
8. **Choose colours.** Two or three that read at a glance (his tower was
   light and dark grey). Keep each colour in runs long enough to make
   long parts.
9. **Check from the side and the top.** Read the preview pictures that
   `python3 -m bridge lego` writes. Compare the silhouette with the
   subject from the front, side and top.
10. **List what it uses.** The parts list is the Bill of Materials:
    read it for parts that are rare or not made in the colour, and
    substitute (another part of the same size, two plates for a brick
    edge, another colour that reads the same).
11. **If something is wrong, redesign.** Take the section out and build
    it again; keep a mistake that turned out better.

## His other skills

| Skill | Use it for |
| --- | --- |
| `bedford-scales` | Choosing a scale and working in it: minifig, miniland, microscale, jumbo; the design grid; microscale stand-ins; mosaics |
| `bedford-strength` | Bonds (stack, overlap, stagger), walls, corners, round walls, bracing with beams and columns, facades, submodels |

## Review checklist

Run it after each `bridge lego` check and before reporting.

1. **Feeling.** From the preview, is the subject recognisable by its
   silhouette alone? If it needs its details to be read, the shape is
   wrong.
2. **Scale.** Is one scale held throughout? Do doors, windows, people
   and vehicles agree with it? Is the size in studs and plates what was
   planned?
3. **Proportion.** Measure the subject's main ratios (height to width,
   tower to base) against the model's in plates and studs (3 plates =
   1 brick; 5 plates = 2 studs).
4. **Holds together.** One piece, no loose parts. No wall whose joints
   line up from course to course. Long spans braced; tall walls tied to
   a column or a cross wall.
5. **Parts.** Plates where a third of a brick matters, bricks for bulk,
   the longest part that fits. No part that does not exist in that size
   or colour.
6. **Details.** Only the few that carry the feel. Each suggested by the
   simplest means (colour, a plate's setback, one stand-in part).
7. **Colour.** Few colours, in runs; the same colour for the same
   material everywhere.
8. **Repetition.** Repeated features (windows, columns, floors) the same
   size and spacing.
9. **Size.** Part count reasonable for the subject: hundreds for a
   microscale model, low thousands for a large one; 5,000 is the top of
   what a person builds by hand.
