---
name: pearl-build
description: Use when building, generating, transforming, decorating or reviewing in Minecraft in PearlescentMoon's style - organic, whimsical builds with mixed shapes, diagonals, custom trees, statues and lush gardens, or a makeover of existing houses. Pearl's order of work end to end - research, placeholder blockout, base coat, detail, terrain and setting, then knowing when to stop. Load the topic skills it names for the part being built.
---

# Building the Pearl way

Techniques studied from PearlescentMoon (YouTube @PearlescentMoon). The
full catalog with source videos is `docs/builders/pearl.md`. This skill
is the process; the topic skills hold the detail:

| Part of the build | Skill |
|---|---|
| placeholder blockout, diagonals, height, mixed shapes, roofs, makeovers of existing builds | `pearl-shape` |
| palette gradients, colour groups, texture, the trim and prop kit, when to stop | `pearl-detail` |
| creatures, figures and statues: spine, bulk, refine, pose, shading | `pearl-organics` |
| terrain, overhangs, framed views, paths, custom trees, gardens | `pearl-landscape` |

## The order of work

1. **Research and spin.** Find references (traditional architecture of a
   place, concept art, real photos of the subject). Decide which one
   feature to exaggerate and what personal touch to add (lanterns,
   plants, a curled roof hook). Inspired by, never a replica.
2. **Ground first, roughly.** Shape the plot in stone (a slope, a
   street, a dune) so the build has something to sit on. A build on a
   flat plate looks lost.
3. **Placeholder blockout.** Block the composition in placeholder
   blocks, one block per role (structure, roof, balconies, foundation,
   foliage tufts). Add diagonals, height variation and a second, smaller
   piece so it reads as a scene. Fix composition here, before any
   detail exists (`pearl-shape`).
4. **Base coat.** Replace each placeholder role with its palette,
   chosen from the references and graded dark to light (`pearl-detail`).
5. **Detail.** Roof linings, railings, lamps, chimneys with smoke,
   balconies on blank faces, windows with overhangs (`pearl-detail`).
6. **Terrain and setting.** Finish the land so the build belongs to it:
   paths that curve, grass mixed with a second shade, custom trees with
   a leaf gradient, gardens at every door (`pearl-landscape`).
7. **Look from outside, then stop.** View it from a distance and from
   the main approach; rotate or reshape what reads badly. A detail is
   done once it has made its purpose known; detail density should match
   across a room or facade.

For a figure or creature the order is the same with step 3 replaced by
`pearl-organics` (sketch build, spine, bulk, refine, pose).

## Rules of thumb that cut across the topics

- Shape defines the build; palette cannot save a bad shape.
- No mirror symmetry: balance a heavy side with a smaller piece.
- A colour used once is trapped: repeat it somewhere else.
- Different elements get different blocks (walls versus balconies).
- When in doubt, add greenery.
- Keep a library of reusable assets (trees, lamp posts, stalls) and
  reuse them; in code, these are functions.

Patterns for writing builds as seeded generators are in `mc-generator`.
