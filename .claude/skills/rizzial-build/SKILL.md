---
name: rizzial-build
description: Use whenever a house, cottage, farmhouse, stable, shop, small civic building or village-scale street is built, generated, remodelled or reviewed in Rizzial's style. The Rizzial method end to end - a dimensioned footprint, frame, walls, roof, openings, porch, plants, interior - and the topic skills that hold the detail for each part.
---

# Building the Rizzial way

Techniques studied from Rizzial (YouTube @Rizzial). The full catalog with
source videos is `docs/builders/rizzial.md`. Rizzial builds houses as
recipes: exact sizes, cheap blocks, a fixed order of work, and one
feature that gives each house its character. This skill is the process;
the topic skills hold the detail:

| Part of the build | Skill |
|---|---|
| footprint, frame posts, walls, foundations, massing, palettes | `rizzial-houses` |
| gables, hips, slab roofs, trim, overhangs, dormers, chimneys | `rizzial-roofs` |
| windows, shutters, sills, doors, porches, balconies, stairs, flower beds, bushes, farms, paths | `rizzial-details` |
| upgrading an existing building, interiors | `rizzial-remodel` |

## The order of work

1. **Purpose and feature.** Say what the building is for and the one
   feature that names it: a lookout tower, a roof porch, a raised
   platform, a basement, a bridge between two halves. Everything else
   stays plain so that feature reads.
2. **Footprint.** Fix the dimensions (for example 9x8, 11x5, 7x7) and
   mark the corners with log posts or a ring of the base block before
   anything else. Plan two or three sections of different heights
   rather than one box.
3. **Frame and walls.** Corner posts one block taller than the wall,
   extra posts at regular spacing, a stone base, plank infill of a
   contrasting wood. Count the wall height.
4. **Roof.** Build the end profile once as a one-block frame, then
   extend it across. Add trim of a second material with upside-down
   stairs under the eave, and an overhang.
5. **Openings.** Doors centred in a bay, windows two in from the
   corners or centred, each with shutters or a sill.
6. **Porch and access.** Porch border of upside-down stairs and
   fences, steps, balconies, ladders.
7. **Plants and ground.** Leaves between posts at ground level, flower
   beds under windows, a garden plot, a path, a little bone-meal
   grass.
8. **Interior.** Floors, ceiling beams, ladders or stairs between
   levels, then furniture suited to the building's purpose
   (`rizzial-remodel`).
9. **Review.** Walk round it: does every wall have a post rhythm, a
   window with a frame, and plants at its foot? Is the roof edge
   thick? Is the feature the first thing you see? Is any wall still
   one flat material?

Patterns for writing builds as seeded generators are in `mc-generator`.
