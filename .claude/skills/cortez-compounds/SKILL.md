---
name: cortez-compounds
description: Use when laying out or generating a walled compound, estate or castle base in Cortezerino's style, joining two buildings into one, building a battered stone castle base and the walls over it, or building a shrine or pagoda as a whole structure - footprints marked as foundations, keep-out boxes, wall systems carried across joints, decks round a building, clumped stone mixes, and following the slope.
---

# Compounds, castles, shrines and pagodas

Source: `docs/builders/cortez.md` (B0co1AH-QU8, tgcAIIq2GsU,
dTCt4TzlRrM, mkc1iRBKpgM, IETys3CGljs).

## Laying out a compound

1. Mark the outer wall and every building's foundation first, as
   rectangles at exact size and gaps, each in its own marker block.
   Each building is then built on its foundation as a separate job.
2. Put the main building on the back wall, the gatehouse centred on
   the front, long halls down the sides ten or so blocks in, and a
   garden in the middle; gardens in chunk-sized slots between.
3. On a slope, flatten only where buildings need it; let the wall
   follow the ground near the back and keep the trees and hills there
   as a frame.
4. Link buildings with walkways (planks every few blocks filled with
   slabs), fence-and-gate rails with leaf bushes and lanterns in each
   bay, and bridges over long pond rectangles.

## Joining two buildings

- Mark a keep-out box for the volume the second building must leave
  empty, build around it, remove it.
- Break the overlapping wall and roof; carry the wall system across
  the joint course by course (footing, lower infill, trapdoors, white
  infill, beam, doors); patch the roof with the same alternating
  slabs; open the inside with a matching ceiling, footing and floor.
- Leave out any corner lantern that the joint would block.

## Decks round a building

- Three wide, planks with log-wood mixed in, a fence rail, trapdoors
  against it, a leaf hedge outside.
- An upside-down stair bracket under the deck edge every five slabs;
  corners on a plank with brackets either side.
- Under it, a trench of mixed stone, stone bricks and dead coral.

## Compound walls

- Courses bottom to top: two spruce, two dark oak, two white, a tile
  slab cap and a second slab course just below. Windows as trapdoors
  flicked up, every three blocks. Stripped posts at gate corners.

## Castle base

- Build the base as courses of stairs stepping back on the diagonal,
  each course one up and one in from the last, over a hidden dirt
  core; face it with stone, stone brick, andesite, cobblestone and
  mossy cobblestone stairs and blocks, the variants kept in clumps.
- Moss blocks, leaves and grass in the lowest courses at front and
  back; a wide stair up the front from mixed stone and andesite
  stairs.
- Extend the base down to meet falling ground rather than flattening.
- Over the base: posts six tall, sills of planks over upside-down
  stairs, basalt piers roughened with the odd plain basalt at the top,
  copper-grate windows behind fence mullions, two courses of calcite
  with slabs under them, wall-block post bases, a trapdoor-and-fence
  railing.
- A patterned floor: a contrasting stone set freehand into a log
  floor, all logs facing one way.

## Shrine

- Square pad, plinths at the corners, a floor ring with accent blocks
  three in from each corner, pale pillars (bone blocks capped with
  chiseled quartz), a timber skirt, hidden light in the steps and
  under the centre carpet, framed openings, a hipped roof
  (`cortez-roofs`).
- An altar of trapdoors with offerings told in blocks; banners either
  side.

## Pagoda

- Square stone base with an inner mixed ring, a perimeter rhythm of
  three logs and two stone, a central pillar the full height, a slab
  staircase round it timed backwards from the top door.
- One section built four times, two narrower each time; floors at a
  fixed course in each section; pale infill walls; balcony rails of a
  fence every second block with gates; lanterns from every tier
  corner; tier roofs per `cortez-roofs`.

## In generator code

- A compound is a list of named footprints `(name, x0, z0, x1, z1,
  floor_y)` plus a wall polygon; assert they do not overlap and that
  the gaps match the layout before any building is generated. Each
  building is its own generator called at its footprint.
- Keep-out boxes are explicit in code and asserted empty after the
  build.
- Battered base: course `k` is the footprint ring grown by
  `courses - k` at height `base + k`; the face cell of each course is
  a stair facing out.
- Clumped stone mix: thresholds over smooth noise choose the variant,
  so patches of stone brick sit among andesite; never uniform per-cell
  random.
- Following the slope: sample the surveyed surface under the wall line
  and run the wall's base course down to it; do not flatten outside
  the building footprints.
- Visible-cell test before writing: hidden core cells are dirt or
  stone filler.
- The altar's item frame is an entity; Cortez lights the castle's
  hidden core with torches to stop spawns.
