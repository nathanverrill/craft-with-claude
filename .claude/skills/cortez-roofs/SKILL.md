---
name: cortez-roofs
description: Use when designing or generating a roof in Cortezerino's style - the eave bracket ring of upside-down stairs and slabs, deepslate tile roofs laid as alternating block/slab rings with stair and slab faces, ribbed roof planes, gable ends with bargeboards, ridges with finials, upturned corners, hipped cobblestone roofs, multi-tier pagoda roofs that narrow per tier, and small gate roofs.
---

# Roofs built as rings

Source: `docs/builders/cortez.md` (ya6emfwlBuc, f199QaITMOQ,
_us0mO5VE-E, IETys3CGljs, mkc1iRBKpgM, B0co1AH-QU8).

Every roof is a series of courses, each one ring all the way round
the building, stepped in and up from the last. Build the support ring
first.

## The order

1. **Eave bracket ring.** Upside-down stairs against each post, slabs
   between, then a ring of trapdoors under the edge. At corners: two
   fences, upside-down stairs on them, a trapdoor between, a plank and
   a slab out on the diagonal.
2. **First course.** Alternating ring: a tile block every second cell
   with tile slabs between; a brick stair in front of each block and a
   brick slab in front of each slab; three brick slabs round each
   corner. Or polished deepslate slabs alternating with tile slabs.
3. **Rising slab rings.** Two or three rings of tile slabs, each half
   a block higher and one in.
4. **Plane.** Fill each face with repeating columns: three (or four)
   tile blocks, then the same number of tile stairs, so the surface
   reads as ribbed tile.
5. **Corners.** Lift each corner: slabs set out on the diagonal and a
   block above, or two right-way stairs, one on the diagonal, bricks
   and a brick slab.
6. **Ridge and gables** (below).
7. **Eave light strip** on the trapdoors if the build uses one.

## Palette

| Part | Blocks |
|---|---|
| Courses and plane | deepslate tiles, tile slabs, tile stairs |
| Edge faces | deepslate brick stairs and slabs; polished deepslate slabs |
| Corner lift and ridge cap | stone brick slabs and stairs, cracked deepslate bricks |
| Bracket ring | spruce or dark oak upside-down stairs, slabs, trapdoors |
| Ridge | polished basalt laid sideways; polished deepslate walls as finials |
| Hidden spacers | stone |

Variants: a different deepslate (bricks or polished) per house; a
cobblestone and acacia roof on a shrine; a blackstone and prismarine
pagoda.

## Gables

- Dark oak planks across the wall top; stone built up the diagonal
  from both sides to meet; a plank at the peak with upside-down stairs;
  deepslate brick stairs as the bargeboard; tile blocks and slabs on
  the outer face; a slab at the foot.
- Fill options: white with a log band; a log cross with trapdoors and
  fences; chiseled bookshelves.

## Ridge

- Stone alternating with cracked deepslate bricks along the top,
  upside-down tile stairs over the stone, trapdoors over the cracked
  bricks; polished basalt laid along the ridge; at each end a polished
  deepslate slab, brick slabs and polished deepslate walls.
- Or tile blocks along a dark oak ridge beam capped with stone brick
  slabs, stone brick stair courses down each gable.

## Hipped shrine roof

- Ring beams of acacia logs, cobblestone at corners with upside-down
  cobble stairs and slabs; the hips are cobble stairs alternating
  upside-down and right-way up, rising to a point; faces filled with
  acacia wood against the upside-down stairs; a cross of slabs at the
  top.

## Pagoda tiers

- One section repeated, each two blocks narrower; a roof on each.
- The same corner kit at every corner of every tier (20 corners on
  five tiers): stone and prismarine stacked, blackstone family slabs
  and stairs, dark prismarine slabs.
- Edges between corners: slabs, then upside-down stairs, then slabs,
  with the middle run shortening per tier (5-7-5, 5-5-5, 4-5-4, 4-3-4,
  3-3-3); a sloped run of slabs above stepping down to the corners so
  the eave sags in the middle and lifts at the ends.
- Plane: a block every second cell with a brick between, slab columns
  of each in front.
- Frieze under each roof: glazed terracotta in a pattern that
  shortens per tier, over a beam of stripped stems.
- Cap with stairs to a point and a spire (cauldron, hoppers, a wall,
  iron bars).

## In generator code

- Grow the footprint by the overhang and compute rings by distance to
  the edge: ring `r` sits at height `base + rise[r]` (a list in half
  blocks, the roof's profile) and is the set of cells at Chebyshev
  distance `r` from the grown edge.
- Alternation on a ring: walk the ring in perimeter order from a
  corner and use `i % 2` for block versus slab. This is a regular
  pattern on purpose (tile ends), unlike a gradient. Restart the
  count at each corner so corners are symmetric.
- Face cells: the cell outside each ring cell gets the matching stair
  or slab (stair before a block, slab before a slab), `facing` away
  from the building.
- Ribbed plane: column index along the face, `(c // n) % 2` with
  `n = 3` or `4`, picks block or stair.
- Corner lift: add `+1` half-block to the last `k` cells before each
  corner (k = 2-3) and place the diagonal slab at the corner cell.
- Pagoda: one function `tier(cx, cz, half_width, y)` called with
  `half_width` dropping by one each tier (two blocks narrower), and an
  edge-run table per tier rather than a formula.
- Under every course, place the stone spacers first; assert none is
  visible from outside.
