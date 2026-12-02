---
name: bdubs-build
description: Use whenever a Minecraft build is designed, generated, textured, landscaped or reviewed in BdoubleO100's style - weathered, heavily textured, lived-in buildings set into worked terrain, with gardens and interiors that show what each place is for. BdoubleO100's order of work end to end, plus the table of his topic skills. Load the topic skill for the part being built.
---

# Building the BdoubleO100 way

Techniques studied from BdoubleO100 ("Bdubs", YouTube @bdoubleo). The
full catalog with source videos is `docs/builders/bdubs.md`. This skill
is the process; the topic skills hold the detail:

| Part of the build | Skill |
|---|---|
| wall texture, weathering, grime, roofs, facades, windows | `bdubs-texture` |
| mountains, cliffs, rock palettes, rope bridges | `bdubs-terrain` |
| trees, gardens, flower beds, paths, fields, the beautification pass, composition | `bdubs-landscape` |
| room layout, walls and ceilings, stairs, decorating, form over function | `bdubs-interiors` |

## The order of work

1. **Purpose.** Say what the building is for and who works there. Its
   trade decides what it stores and shows (`bdubs-interiors`). Plan the
   ugly, efficient machinery out of sight from the start.
2. **Ground and views.** Settle the terrain before the building: the
   approach path, the picture frames along it, where the eye rests. Keep
   sharp ground edges as cliffs and steps instead of smoothing them
   (`bdubs-landscape`, `bdubs-terrain`).
3. **Shape.** Block out the mass with the 3x5 rule (columns about 1x7).
   Break the box: divide the floors with a band, add an L or a small
   jut-out, a chimney. In a village, one theme with variations on one
   simple shape.
4. **Facade first.** Set the front in place; leave the back until the
   interior layout is known.
5. **Paint.** Choose a main block with neighbours on both sides in
   colour. Shade by value: dark under eaves and at the base, lighter
   where the light falls. Scale the contrast to the viewing distance
   (`bdubs-texture`).
6. **Weather it.** Add variation with a reason: drip streaks under
   ledges, grime at the foot, moss where it is damp, old repairs where
   the wall failed (`bdubs-texture`).
7. **Set it in.** A tree next to the building, barrels and goods
   outside, a garden pass with bone meal, bushes and stones
   (`bdubs-landscape`).
8. **Interior.** Divide into rooms, double the walls, texture the
   ceilings, storage in every room (`bdubs-interiors`).
9. **Review.** Walk past it as ordinary traffic does, then look from
   far away. Check for gray blobs, uniform areas larger than 3x3,
   noise without a reason, and a build that looks dropped on the
   ground. Live with it for a while and change what still bothers you.

Patterns for writing builds as seeded generators are in `mc-generator`.
