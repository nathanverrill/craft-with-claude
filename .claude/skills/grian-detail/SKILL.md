---
name: grian-detail
description: Use when detailing or generating a building's walls and openings in Grian's style - timber frames, wall depth, protrusions, foundation and storey bands, windows (sills, shutters, hoods, planters), doors and arches, pillars, chimneys, restraint against over-detailing - and interiors and lighting (layout order, platforms, fireplaces, hidden light).
---

# Frames, walls, windows, interiors

Source: `docs/builders/grian.md` (TRVIFdGT1eY, HUzggMjVze8,
SqhRYSgNMVs, LVB9n5FbPKI, a7rbMZWrHsM, mbKy2C7Qa6U, _vbNeYh3C54,
2cKFre8I7Z8, GXUEFBqr3Og, SVuEhVijYOo).

## Frame and depth

- Corner posts one block diagonally out from each wall corner; beams at
  every floor line; the wall infill sits inside the frame, one back.
- Never a flat single-block wall. Depth comes from: the setback behind
  the frame, panes instead of glass blocks, a one-block protrusion of
  the upper storey with braces under it, a shape cut in the wall with a
  colour block behind it.
- Segment large walls into small panels with posts and beams, then
  give every panel the same simple treatment (a window, a couple of
  fences or stairs beside it).
- Flat walls can carry texture instead of depth: mixed sandstone
  types, gravel or andesite mixed into stone, stairs set into a rustic
  wall.
- A centred bay or square protrusion gives a facade a focal point and
  a place for the door.
- Foundation course under every build (cobblestone under rustic, a
  matching block elsewhere); a separator band between storeys on a big
  blank wall.

## Restraint

- Fill the hard corners; leave space for windows. Do not fill wall
  panels with slab, stair and wall spam: it hides the shape.
- Trapdoors over slabs on wood (thinner). Hoppers read as beams; iron
  bars and cobblestone walls on gray palettes.
- Stairs under overhangs and slabs under the frame tie roof and wall
  together.

## Windows

- Opening plus detail, in the build's palette. Smaller windows take
  better detail.
- Panes in the wall plane; a stair above and below a pane or bars
  meets its thin edge.
- Shutters: trapdoors either side. Hood: upside-down stairs or a slab
  and stair canopy. Sill: slab or stair.
- Small window kit: sill, fence gate, trapdoor above.
- Offset window: glass one back, the sill and surround built into the
  wall face.
- Desert: open holes framed with stairs, no glass.
- Planters: grass blocks behind trapdoors with flowers and a fern;
  flower pots on sills.
- Large windows: an overhang above; panes mixed into wall blocks.

## Doors, arches, pillars, chimneys

- Door arch: stairs with blocks either side, slabs under the beam; a
  long beam curved with logs and slabs.
- Pillars: detail top and base, plain tall shaft; base and top matched
  exactly; on round pillars shave one more layer for an extra step.
  Square pillars need more: an extension mid-face, a colour panel.
  Tie pillars into arches.
- Chimney: tall, stair-detailed, placed to balance the build. Smoke as
  cobwebs or stained glass white to dark gray.

## Interiors

- Order: clean (fill holes, flatten, a proper floor) → frame odd
  spaces with logs → interior walls one block thick → furniture.
- Small builds: platforms above and below floor level, ladders instead
  of stairs, a basement room; odd leftover spaces become fireplaces.
- Large builds: an open staircase visible from the entrance; a
  fireplace against a wall as the room's anchor; furniture against
  walls and into nooks, the centre open.
- Match inside to outside; where they conflict, the inside gives way.
- Blank walls: shelves, paintings, stairs for depth. Blank floors:
  carpet, stairs set in.

## Light

- Hide sources: glowstone under carpet (green carpet among leaves reads
  as moss; gray carpet on stone in caves), glowstone behind a painting.
- Visible sources earn a fixture: torches on posts or in a holder,
  lanterns hung on bars in tall rooms (they also pull the eye down),
  a chandelier of a light core wrapped in white glass panes, wide at
  the top and narrowing down, a lamp post of a wall block and a lamp.
- Fire as feature light: a netherrack brazier on a stone pillar or a
  real fireplace, enclosed against spread.

## In generator code

- Generate the frame as its own pass from the box list (posts at each
  box corner offset diagonally outward, beams at each floor Y), then
  the infill one cell inward.
- Per wall cell, store a depth offset (-1 recessed, 0 wall, +1 frame or
  protrusion); generate windows by panel, not by cell, so every panel
  gets one deliberate treatment chosen from a short seeded list.
- Restraint as numbers: a cap on trim pieces per panel and a minimum
  plain area per wall, as named constants.
- Interiors: generate the clean pass and the walls before any
  furniture; place furniture only on cells marked against a wall or in
  a nook.
