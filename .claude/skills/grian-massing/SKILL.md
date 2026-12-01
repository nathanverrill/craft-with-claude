---
name: grian-massing
description: Use when planning or generating a building's overall shape and roof in Grian's style - the floor plan, extensions and bays, storey heights, balconies, towers through roofs, the build's scale, large-build skeletons, and any roof (A-frame, bell, mansard, gambrel, hip, Japanese, flat with balustrade) with its overhang. Also for fixing a build that is "just a box".
---

# Shape, scale and roofs

Source: `docs/builders/grian.md` (LVB9n5FbPKI, HUzggMjVze8,
TRVIFdGT1eY, lTqGQ7S3a0c, WM3gvdO1C-s, SVuEhVijYOo, _vbNeYh3C54,
kUlJBRceh-8).

Shape is what people see first. A good shape looks right in plain
blocks; a box never does, however detailed.

## Plan and height

- Start with a main rectangle and add smaller rectangles to its faces.
  One added rectangle in the middle of a long face makes three narrow
  faces whose roofs meet lower and sit better.
- Knock out a corner (for a balcony or a porch); slice a whole chunk
  off flat for a balcony with a door and a slab canopy.
- Curves only small; big curves are hard to roof.
- Give parts different heights: some stop at the first floor with their
  own roof, some go on up. A secondary mass sits one block or half a
  block below the primary so it does not compete.
- Walls 5-7 blocks per storey (never under 3 inside).
- A tower may continue through a roof.
- Raise the build 1-3 blocks so ground can be shaped under it.
- Jutting parts must look supported: a frame or brace under every
  overhanging storey. Nothing floats.
- Modern: one thick right-angled white mass, a wood support material
  and a colour splash, each overlapping the others rather than meeting
  edge to edge.

## Scale

- Small scale: one block is one thing (a pane is the window, a fence is
  the fence). Functional and quick. Large scale: things built from
  blocks (each brick a terracotta block, a chair players cannot use).
  Richer, slower, not functional.
- Pick one and hold it across the project. A window of a different
  scale from its neighbours stands out.
- Some styles need size: a small castle looks puny; build big or build
  a rustic house.

## Large builds: skeleton in stages

Mark extents (a cross and a height pole), then the footprint and wall
line, then terrain, then a coloured-wool skeleton of the largest shapes
only; fill with primary blocks (a block per part); repeat skeleton and
fill at medium scale, then small. Check the scale at each stage from far
off.

## Roofs

Every build gets a roof matched to its style. Catalogue (step profiles
are horizontal step → rise):

| Roof | Profile |
|---|---|
| A-frame | one stair per step to the ridge; slab on a one-wide ridge |
| Bell (rustic) | stair, block, stair, block |
| Slab (desert, modern) | half a block per step |
| Steep (church) | stair, then 2-3 blocks per step |
| Mansard | rises 2, 2, then 1 (3, 3, ... at larger scale); corner blocks knocked out, a block added mid-face |
| Inverse mansard | 1, 1, then 2, 2; eave two slabs out |
| Irimoya (Japanese) | slab, slab, slab, then stairs; corners jut and lift, fences at corners |
| Gambrel (barn) | stair, block, stair, block, then slabs to the ridge |
| Jerkinhead | gable with the top clipped inward by a stair diagonal |
| Hip and valley | stairs on all four sides to a pyramid; start one block past the wall |
| Skillion / lean-to | one slab slope; only on narrow masses |
| Flat + balustrade | layered edge one out, a gap or colour band, a stair-on-stair balustrade 2-3 tall |
| Rustic messy | full blocks, slabs and stairs mixed, uneven but balanced |

- Overhang one block past the wall (two on big roofs), in a different
  block from the roof body. Build the overhang ring first, then fill.
- Highlight: raise the edge one more block in a contrasting colour;
  upside-down stairs under it.
- One roof colour per build.
- Full blocks instead of stairs are a cheaper, heavier look.
- Dormers break a large roof face; a chimney adds height. Place both
  where they balance the build.

## In generator code

- Represent the plan as a list of boxes `(x0, z0, x1, z1, wall_top)`,
  each with its own roof type. Build walls per box, then roofs per box,
  taking the higher roof block where two overlap so valleys form
  naturally.
- A roof is a heightfield over the box grown by the overhang (1 or 2).
  Gable: height from distance to the nearer long edge; hip: from
  distance to the nearest edge of any side. Map distance through the
  roof's profile (a list of rises per step, in half blocks) to a height
  in half blocks.
- Turn half-block heights into blocks: full blocks up to `h // 2`; an
  odd remainder is a bottom slab; where the downhill neighbour is
  exactly one full block lower, use a stair facing downhill instead of
  the slab or full block, per the profile. Upside-down stairs on the
  overhang's underside.
- Overhang ring = the outermost one or two cells of the grown box; give
  it its own block list.
- Assert the bare shape before detailing: no box face longer than a
  named constant without an extension or bay, and at least two distinct
  wall tops. Keep those limits as constants a review can turn.
- Large builds: generate the skeleton pass as its own function file so
  it can be placed, judged and cleared before the fill pass.
