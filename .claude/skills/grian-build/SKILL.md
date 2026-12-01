---
name: grian-build
description: Use whenever a house, street, village, bridge or other surface building is designed, generated, improved or reviewed in Grian's style. The Grian method end to end - shape first, then roof, palette, restrained detail, the transition into the ground around it, interiors last - and a review pass. Load the topic skill for the part being built.
---

# Building the Grian way

Techniques studied from Grian (YouTube @Grian, the Hermitcraft builder,
mostly the Build School series). The full catalog with source videos is
`docs/builders/grian.md`. This skill is the process; the topic skills
hold the detail:

| Part of the build | Skill |
|---|---|
| floor plan, extensions, heights, scale, roofs, overhangs | `grian-massing` |
| frames, wall depth, windows, pillars, trim, interiors, light | `grian-detail` |
| gradients, colour by part, style palettes | `grian-palette` |
| ground, hills, cliffs, trees, paths, bridges, biome fit, ruins | `grian-surroundings` |

## The order of work

1. **Style and scale.** Name the style (rustic, suburban, modern,
   Japanese, castle, desert ...) and the scale (small and functional,
   or large and textured). Both decide every later choice; keep them
   consistent across the whole project. For an unfamiliar style, find
   reference images first.
2. **Shape.** Draw a floor plan that is not a rectangle: a main mass
   with smaller rectangles on its faces, a corner knocked out, parts of
   different heights. Frame and shape go together: corner posts and
   floor beams outside the wall line. Judge the bare shape before
   anything else; a box cannot be rescued with detail.
3. **Roof.** Choose a roof that suits the style and the span, with an
   overhang ring in a contrasting block. Build the overhang first.
4. **Palette.** Choose by colour and texture, not block name. A block
   per part so parts separate; a gradient dark at the base to light at
   the top on large walls.
5. **Detail.** Segment walls into panels, give each two depths, put
   windows in with frames, sills and shutters. Fill hard corners; leave
   the rest plain. Do not over-detail.
6. **Transition.** Tie the build to its ground: foundations, a path
   from the door, garden or farm or patio, a custom tree, plants put
   back, a setting prop that confirms the style.
7. **Interior** (if the build is entered): clean, frame odd spaces,
   interior walls, then furniture and hidden light.
8. **Review.** Step far back. Check: is the shape interesting without
   detail; does every roof have an overhang; does anything jut out
   without a brace; are any walls flat or single-block; is any wall
   over-detailed; is the scale consistent (window sizes match); is any
   water flowing that should be still; does the build look pasted onto
   the ground? Swap what looks wrong and look again.

Patterns for writing builds as seeded generators are in `mc-generator`.
