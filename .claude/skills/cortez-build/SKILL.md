---
name: cortez-build
description: Use whenever a Japanese-style building, a set of stock houses with variants, a shrine, pagoda, castle compound or a small garden landscape is designed, generated or reviewed in Cortezerino's style. The Cortez method end to end - footprint and front first, hidden filler and hidden light, timber frame over white infill, ring-built roofs, verandas, then the garden or chunk build around it - and a review pass. Load the topic skill for the part being built.
---

# Building the Cortez way

Techniques studied from Cortezerino (YouTube @Cortezerino, narrated
block-for-block tutorials, mostly Japanese builds). The full catalog
with source videos is `docs/builders/cortez.md`. This skill is the
process; the topic skills hold the detail:

| Part of the build | Skill |
|---|---|
| footing, floors, timber frame, white infill, windows and screens, verandas, lanterns, stock houses and variants, interiors | `cortez-japanese` |
| eave brackets, alternating tile rings, gables, ridges, upturned corners, hipped and pagoda roofs | `cortez-roofs` |
| chunk builds, paths, ponds, planting, stone lanterns, bridges, torii, cherry trees | `cortez-gardens` |
| compounds, joining buildings, castle bases and walls, shrines and pagodas as whole builds | `cortez-compounds` |

## The order of work

1. **Footprint and front.** Mark the exact rectangle in a junk block,
   with the margin the roof or veranda needs beyond it (one block for a
   small overhang, four for wide eaves). Fix which side is the front;
   every later step is relative to it.
2. **Visible and hidden.** Decide which cells will never be seen and
   make them filler (stone or dirt). Plan the hidden lights now: in the
   footing ring, under carpet, behind trapdoors, at the eaves.
3. **Footing and floor.** A pad with softened corners or a light-ring
   footing; a patterned floor; half-slab upper floors.
4. **Frame.** Posts and beams in a dark wood all round, at each floor
   line and wall top. Frame first, infill after.
5. **Infill and openings.** Timber or stone low, white high; windows as
   trapdoor screens with frames and shutters; doors with headers.
6. **Roof.** Eave bracket ring first, then the roof courses as rings
   stepping in and up, then ridge, gable fill and corner upturns
   (`cortez-roofs`).
7. **Veranda and lanterns.** A slab or plank ring with a post rail;
   lanterns under every corner; an eave light strip.
8. **Ground.** Plant the corners and pad edge, lay a path from the
   door, and if there is room, a chunk-build garden beside it
   (`cortez-gardens`).
9. **Interior** if the build is entered: low furniture from slabs,
   carpet and trapdoors; light hidden behind it.
10. **Variants** when the build repeats: change two or more of veranda,
    wall colour split, floor, gable fill, roof block, lanterns, plants
    and length, so copies belong together without matching.
11. **Review.** Step back and check: does any light source show; is
    any filler visible; does every roof edge have its bracket ring and
    its alternating course; do corners lift; is any stone mix evenly
    sprinkled instead of clumped; does anything float with dirt
    showing under it; is any pond water above the rim or flowing; is
    every submerged stair waterlogged; do repeated houses differ in at
    least two choices? Fix and look again.

Counts in the catalog are a guide to the look, not a spec; a window
one block off does not matter, a roof without its bracket ring does.

General patterns for writing builds as seeded generators are in
`mc-generator`. Load it with this skill.
