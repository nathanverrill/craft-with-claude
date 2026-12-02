---
name: bdubs-terrain
description: Use when shaping or texturing large terrain in Minecraft - custom mountains, cliffs, rock faces, cave walls, boulders, mountain tops, a way up to a high place, or a rope bridge across a gap. BdoubleO100's wireframe-first method, rock palettes, blob texturing and scale rules, with how to express them in generator code.
---

# Mountains, cliffs and rope bridges

Source: `docs/builders/bdubs.md` (CtLcJyTb9RE, yFmDbTe-b7I,
UTo4mXS4l-w, a35MlV6m1s8, EHRCJM3hiZI).

## Shape

- **Wireframe first.** Mark the peak height and the full extent before
  filling, and compare it with a known landform to judge the work.
  Then a skeleton outline; fill last.
- **Rock pieces, not spheres.** Sphere brushes make a rounded,
  clay-moulded slope. Build the face from rock-shaped pieces stamped
  along the outline.
- A cliff can be ground pushed up and out on one side. Leave a crack or
  ravine; the hollow inside can hold machinery that cannot be made
  pretty.
- **Opposites meet**: put the mountain against a flat field. Two
  mountains can frame an opening onto a far view.
- **Scale against trees.** If a normal tree makes the mountain look
  small, enlarge the mountain; do not shrink the trees.
- Give a visible way up to anything high: a path, a stair, a tower on
  the slope. The eye looks for a route.
- A good cliff makes you want to climb it.

## Palettes (brightest to darkest)

| Use | Palette | Video |
|---|---|---|
| Gray mountain, vertical streaks | light gray wool, andesite, cobblestone, stone, mossy cobblestone, tuff, acacia log in cracks; terracotta browns and greens mixed in | CtLcJyTb9RE |
| Rocky mountain | highlights stone + andesite (clay for the hottest); mid tuff, deepslate, cyan terracotta, smooth basalt; shadows mud; deepest blackstone | yFmDbTe-b7I |

- **Blobs, not noise.** Variation comes in blobs that look caused
  (strata, a slip, a wet seam), never per-block scatter.
- The off-colour blocks (wool, terracotta) are for faces seen from a
  distance. Where people walk close, use more natural stone and less
  terracotta.
- The darkest block (acacia log, blackstone) goes in cracks and under
  overhangs as shadow.

## Top cover

- Moss over the top, grass mixed into the interior so it is not
  uniform, a green edge. Bone meal breaks it up.
- On grass, bone meal then pull the flowers, leaving a few chosen ones.
- Dead-looking trees with roots at the foot suit bare rock.

## Rope bridges

- Sag from circle steps: runs like 5, 3, 2, 2, 1, 1 from each anchor;
  a longer first run pulls it tighter.
- Smooth the stair-step joins with signs or trapdoors.
- Rickety: missing planks, fences to step round, broken rope ends
  hanging. Smooth from far away, rough up close, and always crossable.

## In generator code

- **Heightmap wireframe.** Define the mountain as a few control ridges
  (peak, shoulders, end points) and interpolate a heightmap; write the
  outline columns first as a reviewable preview function before the
  fill.
- **Stamp pieces.** Keep a small library of rock pieces (voxel sets
  3 to 8 blocks across, angular, a few sizes). Along the outline and
  over the face, stamp seeded pieces with random rotation and mirroring
  instead of union-of-spheres, so the face breaks into slabs and ledges.
- **Palette index from causes.** `v = k_h*height_norm +
  k_exp*sky_exposure - k_cav*concavity + blob(x, y, z)`, then index the
  bright-to-dark list. Concavity (cells with many solid neighbours
  above or beside) takes the dark end.
- **Streaks.** Low-frequency noise in x and z with a long y wavelength
  makes vertical bands; threshold a second field for the earth-tone
  terracotta blobs.
- **Close-range mask.** Within N blocks of a path or viewpoint, remap
  wool and terracotta to their nearest stone. Keep N in a constant.
- **Hollow.** Fill only a shell a few blocks thick when the inside is
  never seen; leave the hollow for machinery or caves.
- **Rope sag.** Build the curve from the run list (each run one block
  lower than the last), mirror it from both anchors, and place stairs or trapdoors at each step-down.
