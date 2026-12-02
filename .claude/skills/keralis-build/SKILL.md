---
name: keralis-build
description: Use whenever a town, city district, street, block of houses, row houses, apartment block, office tower, harbour front or modern house is planned, generated or reviewed in Keralis's style. The Keralis method end to end - plan the city and its spaces first, mark plots, raise facades, build modular units, fill the street with life, plant, then review from a distance - and the topic skills that hold the detail for each part.
---

# Building the Keralis way

Techniques studied from Keralis (YouTube @Keralis). The full catalog with
source videos is `docs/builders/keralis.md`. Keralis builds at city
scale: he plans where everything goes before he places a house, raises
the street fronts first, makes streets out of a few repeated units, and
then spends most of his time on what makes a street feel lived in. This
skill is the process; the topic skills hold the detail:

| Part of the build | Skill |
|---|---|
| layout, street hierarchy, plot marking, heights, districts, slopes, views | `keralis-city-planning` |
| corner and middle modules, courtyards, passages, row houses, copy and mirror | `keralis-modular` |
| storefronts, street furniture, lamps, laundry, rooftops, trees, harbours | `keralis-streetscape` |
| modern houses, apartment blocks, towers, counted dimensions, palettes | `keralis-modern` |

## The order of work

1. **Purpose and space budget.** Say what the district is for and list
   the big pieces it must hold (a market, a harbour, a temple, a tower,
   a farm hidden in a building). Measure them against the space: a city
   eats room faster than it looks. Give every resource or machine a
   building of its own.
2. **Plan the layout.** Pick grid, organic, or a grid that breaks where
   the ground asks. Draw the street hierarchy (main road, small roads,
   alleys, passages) and decide the height gradient and the density
   sequence along the main route. Say the one skyline structure and the
   one view each main street ends on.
3. **Mark the plots.** Outline every plot one block high (or with
   coloured squares) and mark intersections, before raising anything.
4. **Facades first.** Raise the street-facing fronts of the whole
   street, so it reads from the road, before any backs or interiors.
   Leave party walls blank.
5. **Units.** Build the corner and middle modules or the single house,
   then copy, mirror, rotate and recolour them into the street
   (`keralis-modular`); give any tall building its core (stairs, lift
   shaft, floor lines) before its facade (`keralis-modern`).
6. **Street life.** Ground-floor shops, street furniture, lamps,
   laundry across lanes, rooftop units, a crossing, a courtyard tree
   (`keralis-streetscape`).
7. **Green.** Bushes and trees everywhere the street allows, in offset
   groups, a tree framing the main view.
8. **Interiors last,** and only where someone can walk in. Simple is
   fine.
9. **Review.** Fly out and judge the skyline and the roofs from a
   distance. Has the new build blocked a view or uncovered something
   ugly? Does any building overtop the landmark next to it? Do the
   districts share one theme line? Is any street one house repeated in
   one colour? Then leave it and look again the next day.

Patterns for writing builds as seeded generators are in `mc-generator`.
