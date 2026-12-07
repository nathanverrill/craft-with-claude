---
# Provenance, kept out of what the model reads: A study of Allan Bedford's published book (The Unofficial LEGO Builder's Guide); not written by him and not speaking for him.
name: bedford-strength
description: Use when making a LEGO model strong - choosing the bond for a wall (stack, overlap, stagger), joining walls at corners, building round walls from straight bricks, bracing tall or long parts with beams and columns, propping a facade, or building a part as a submodel - and when `bridge lego` reports loose pieces.
research:
  - docs/lego/bedford.md
---

# Building strong

Parts hold only where one sits on another's studs. Side by side is not
a joint. Every rule here makes the parts of one layer sit across the
joints of the layer below.

## Bonds

- **Stacking:** one part straight on another, joints in line. A wall
  stacked this way is a row of separate columns that part at the
  joints. Use it only where something else ties the columns (a long
  plate over the top, a cross wall) or for a single column.
- **Overlapping:** each course offset from the one below so every joint
  is covered by the middle of a part above, like a real brick wall. The
  default for every wall. Offset joints by at least one stud; half a
  part is best (a 1x4 over the joint of two 1x4s, moved 2 studs).
- **Staggering:** each course set back from the one below, making steps,
  a stepped roof, a curve or a sphere. Overlap the staggered courses as
  well; a set-back course must still reach over the joints below it.
- Use the longest part that fits. A 1x8 brick ties eight studs; eight 1x1s
  tie none. Change colour at the end of a part, not in the middle of a
  run, so colour does not cut a wall into 1x1 columns.
- Plates bind: a layer of long plates across a wall's top or between
  floors ties everything under it. A long plate under a course of bricks
  ties them at the bottom.

## Walls and corners

- Alternate the corner: in one course the front wall's brick runs to the
  corner, in the next the side wall's does, so each corner is tied both
  ways.
- Where a wall meets another in the middle, let alternate courses run
  into the cross wall.
- After a fill or a run of identical courses, check that the joints do
  not line up from course to course. If they do, start alternate
  courses with a shorter part (a 1x2 or 1x3) at the end so every joint
  moves.

## Round walls

- Build curves from straight bricks: short straight runs, each course
  turned or set a stud from the last. Short parts (1x2, 1x1 round) make a
  smoother curve; overlap across every joint as in a straight wall.
- Larger scale gives smoother curves.

## Bracing: beams and columns

Bracing is usually inside, unseen.

- **Beam:** a horizontal member across a span or along a wall, made of
  overlapped plates or bricks. A simple beam is one part; a composite
  beam is several parts overlapped so no joint in one layer is over a
  joint in the next. A beam whose joints line up breaks there.
- **Column:** a vertical member that carries beams and floors. Kinds:
  a simple post (a stack of single parts), a compound post, a chimney
  pattern, a keyhole pattern and a hybrid column. Their exact layouts
  are not known here; build a strong column as overlapped courses
  around a square, solid or hollow (working rule: a 2x2 or 4x4 square
  whose courses alternate direction, the joints of each course over
  the middle of the parts below). The
  taller the column and the more load, the more parts it needs and the
  stiffer it is against twisting (working rule: past about 10 bricks,
  use a hollow or compound column, not a simple post).
- Tie a column to the wall it stands against: courses of the wall run
  into the column on alternate layers.
- A tall thin wall or tower: put a cross wall, a column or a floor plate
  every 6 to 8 bricks of height (working value).

## Facades and overhangs

- A facade with nothing behind it needs props: short walls or buttresses
  at right angles behind it, tied into its courses, every 6 to 8 studs
  (working value), or a floor plate behind it on the base.
- An overhang (a roof edge, a balcony, a sloped roof's overhang) holds
  only if the parts above it reach back over the wall beneath. Lay a
  plate or brick over the joint between wall and overhang.

## Submodels

- Build a part that is joined in one place (a roof, a tower top, a
  vehicle on a base) as a submodel: its own strong unit, then attach it
  with as many studs as possible. A roof sits on a ring of plates that
  ties the walls' tops.

## When `bridge lego` reports more than one piece

1. Find each loose piece in the preview: it is a part or group that
   nothing above or below holds.
2. Give it a part above or below that reaches over to something held:
   a plate across the gap, a brick that overlaps the joint, a course
   offset by one stud.
3. Rerun the check until it reports one piece.
