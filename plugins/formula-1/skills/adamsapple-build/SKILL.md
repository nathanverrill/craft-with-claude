---
name: adamsapple-build
description: AdamsApple's track-building technique. Use whenever a race track, circuit or mountain pass (or, when asked, an ice-boat course) is built, converted, finished or reviewed in AdamsApple's style - a real or game track at one to one, made drivable, with its lines, guardrails, run-off, pit lane and trees.
research:
  - docs/builders/adamsapple.md
---

# Building a track the AdamsApple way

A track is a real place first and a race second: start from real data at
one to one, then change what a driver needs changed, and finish it
cleanly. The skills:

| Part of the work | Skill |
|---|---|
| source, crop, square, size, measure, rescale, split, palette | `adamsapple-convert` |
| an ice-boat course, only when the request asks for one | `iceboat-circuit` |
| a Formula 1 car in blocks | `f1-car` |
| a real F1 circuit's stages and track model | `f1-circuit-from-map` |
| checking that it races | `adamsapple-review` |

## The order of work

1. **The real place.** Name the track, its real counterpart and its
   length. Get the ground from real data (`real-terrain`) or the model
   (`adamsapple-convert`). Take a backup first if the land is reshaped.
2. **Convert and check the scale** (`adamsapple-convert`): crop, square
   the main straight, first pass, measure one straight, rescale.
3. **The road, end to end.** On an F1 circuit the strip is the script's
   (`track_paint.py`). Elsewhere, lay the surface, the edge lines and the
   guardrails following the road from start to finish in one direction.
   Ice only when an ice-boat course was asked for (`iceboat-circuit`).
4. **Make it drivable.** Ease bends and slants that no car could follow;
   level the road across its width; no drops that leave a car in the air.
   Keep the corners' character: a hard corner stays hard.
5. **Smooth the land to the road.** No steps or cliffs at the verge; the
   ground meets the road edge level, then rises or falls away.
6. **The race furniture**: braking markers before each heavy corner, the
   start line and grid, the pit lane as a working lane with entry and
   exit (every race passes through it), a timing line marked in blocks.
7. **Run-off and paint**, by script where it repeats (stripes, bands,
   kerbs): write a generator, never place a stripe by hand.
8. **Trees and setting**, placed where the reference has them, one by one
   near the track, simpler further away.
9. **Review** with `adamsapple-review`, and fix before reporting.

Write each pass as a grid (`mc-generator`) and put it as soon as it is
written, so the track grows while you work. Ordinary blocks only: no
command-block timers, datapacks, boats, resource packs or hazards that
need redstone (`WORLD_CONFIG.md`). A timer or a hazard is noted as a
suggestion for the person, not built.
