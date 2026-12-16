---
# Provenance, kept out of what the model reads: A study of Wayne R. Tyler's published talk, interviews and article about his microscale LEGO National Mall; not written by him, not speaking for him, and not affiliated with or endorsed by him or the LEGO Group.
name: tyler-build
description: Wayne R. Tyler's technique for a real place in LEGO at microscale. Use whenever a real site - a mall, park, campus, square, waterfront, monument grounds, a town centre, a stretch of city or a landscape with its buildings - is designed in LEGO with its ground, heights, roads, paths, trees, water, small buildings and optionally its lights, at a scale chosen from the piece budget; or when such a model is reviewed for accuracy of layout, scale, terrain and life.
research:
  - docs/lego/tyler.md
---

# A real place in LEGO at microscale

The model is made of real parts in the brick file described in
`brick-model`: x and z in studs (8 mm), y in plates (3.2 mm).

The subject is a **site**, not one building: the ground and its heights,
the roads, paths and grass, the trees, the water, every building on it,
the small things people know are there, and, if asked, the lights. It is
laid out from map and elevation data on the stud grid, so that someone
who knows the place recognises it, and someone who goes there afterwards
recognises it from the model. Accuracy where the data is; close enough,
by eye, where it is not. If it looks right it is right.

The scale is a variable. The person's piece budget sets it
(`tyler-places`); one scale holds for everything on the site.

## Order of work

1. **Read the request.** The place, its extent (a box, or what it must
   include), the piece budget (PARTS), and the date it shows (today
   unless the request says otherwise: a site changes, so fix one date).
   If no budget is given, choose one from `tyler-places` and say so.
   Lights only if asked.
2. **Get the data** (`tyler-places`): the box, what stands there (roads,
   paths, water, trees, buildings) and the ground heights, with the
   bridge's `geo` commands, and aerial pictures to look at. Fetching
   needs the person's go.
3. **Choose the scale from the budget** (`tyler-places`): a trial scale
   from what must read, a counted sample, the scale the budget allows.
   If the signature buildings cannot read at that scale, crop the site
   to a section rather than shrink past them, and say so.
4. **Fix the grid.** Round the site to whole base plates and fill the
   margin with road or sidewalk; square the site to the grid if it is
   only slightly turned. Write the scale variables at the top of the
   file.
5. **Grid the maps**: one cell per stud for height, surface (grass,
   path, road, water) and tree positions, every feature snapped to the
   nearest stud.
6. **Terrain first** (`tyler-terrain`): base, platforms by height band,
   edges filled to each contour, a hollow under it.
7. **Surface**: roads, paths, grass colours, water.
8. **Buildings, easiest first** (`tyler-places`): right-angled slab
   buildings before angled and curved ones; each as massing with its one
   characteristic, then the details round it that bring it to life.
9. **Trees and life**: trees on their studs; vehicles on the roads where
   the scale allows, in more than one kind.
10. **Lights**, only if asked: a light map, then the lights (`tyler-places`).
11. **Check after every pass** with `python3 -m bridge lego <file>`:
    one piece, no overlaps, the count against the budget. Read the top
    picture against the aerial: the site should match it.
12. **Review** with the checklist below and report.

## The rules that run through it

- **One scale, stated, everything on it.** Buildings, trees, roads and
  lamps sized together; the tree is the reference for anything small.
- **The stud is the resolution.** Nothing is drawn finer than a stud
  across or a plate up; data finer than that is not used.
- **Accurate placement, abstract objects.** Where something is comes
  from the data; what it looks like at this size is a choice for
  recognition.
- **The building is recognised; the place lives from what is round
  it.** Ramps, steps, benches, a fountain, a lodge, a statue that
  people know stand there.
- **Life is implied** by vehicles and lights, not by figures, below
  about 1:300.
- **Hollow where unseen.** Terrain is platforms over air, not solid
  stacks: cheaper, lighter, and room under for wiring.
- **Build in sections** that a person can carry and join: a site larger
  than about 48 x 48 studs is cut into base-plate sections, each its
  own `section` or its own file, joined on a straight seam.

## Topic skills

| skill | load it for |
|---|---|
| `tyler-places` | the data, the scale from the piece budget, the grid, roads, paths, trees, water, buildings as massing, vehicles, lights |
| `tyler-terrain` | heights to plates, terrain platforms and contour edges, the hollow under, slopes and steps, groundcover colour, rock, shores and water depth |
| `tinybrick-microscale` | rendering one building at micro: depth, windows, columns, roofs, domes, signs |
| `kobe-budget` | the ledger, what to cut first and landing on a piece count |

## Review checklist

Go through it in order on every model, from the `bridge lego` report,
its pictures and the aerial.

1. **Budget and scale.** Final count against PARTS; the scale (1:S),
   metres per stud and per plate stated; one scale throughout; any
   height exaggeration stated.
2. **Layout.** The top picture laid over the aerial: roads, paths,
   water and buildings where they are; trees on the nearest stud; any
   squaring of the site to the grid stated.
3. **Heights.** Each contour band where the data puts it; the high and
   low points right; no step taller than the data says.
4. **Recognition.** Each signature building reads by its one
   characteristic; the site as a whole reads even where one small
   building does not.
5. **Life round the buildings.** The details people know are there
   (an entrance stair, a ramp, a fountain, a memorial) are present or
   listed as left out.
6. **Life on the site.** Vehicles in more than one kind where the scale
   allows; nothing looks abandoned.
7. **Sizes together.** No tree, lamp or vehicle out of scale with the
   buildings (a minifigure-scale lamp at micro is a rocket next to a
   building).
8. **Structure.** One piece per section in the `bridge lego` report,
   no overlaps, terrain hollow where unseen, sections on straight
   seams.
9. **Date.** The site as on one date; anything from another date named.
10. **The one change** that would most improve the model for the same
    count, and the one cut to make if the budget fell by a fifth.
