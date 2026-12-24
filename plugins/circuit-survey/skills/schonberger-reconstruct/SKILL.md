---
name: schonberger-reconstruct
description: Running and judging a structure-from-motion and multi-view-stereo reconstruction in COLMAP or a similar program - camera models and shared intrinsics, exhaustive, sequential, vocabulary-tree and spatial matching, geometric verification, the first pair, incremental mapping, bundle adjustment, registered images, track length and reprojection error, dense stereo, fusion and meshing, and what to change when it fails. Use when setting up a reconstruction, reading its statistics, or finding out why a model is broken, bent, doubled or full of holes.
research: docs/circuit-survey/schonberger.md
---

# From pictures to points to surface

Lines marked **(practice)** are general practice. Defaults were read in COLMAP's code
on 23 December 2026 and change: `colmap <command> -h` tells you.

## 1. Camera model

| Pictures | Model | Share? |
|---|---|---|
| One camera, one zoom | `SIMPLE_RADIAL`; `OPENCV` for a wide lens | **Yes: one camera for all** |
| Several cameras or zooms | same, one for each group (`look` lists groups) | within a group |
| Collected from the web | `SIMPLE_RADIAL` | no: each its own |
| Already straightened | `PINHOLE` | yes |
| Fisheye, over about 120 degrees | `SIMPLE_RADIAL_FISHEYE`, `OPENCV_FISHEYE` | yes |

- **The simplest that fits.** Focal length or distortion grossly wrong after a failed
  run: the model is too complex. Endless refining: too simple.
- Sharing makes the lens values more reliable, usually better than a test-chart
  calibration if there are enough pictures. Sizes must match.
- The picture centre stays fixed; free it only at the very end, if at all.

## 2. Features and matching

SIFT is the default and right with good overlap, texture and even light. ALIKED or
LoMa for little overlap, plain surfaces or changed light. Never mix kinds in one database.

| Set | Matching |
|---|---|
| Up to several hundred | **Exhaustive**: every pair, best result |
| Video or a walk in order | **Sequential** (10 neighbours, and doubling steps), names in order, **loop detection on** |
| Several thousand | **Vocabulary tree**: each with its look-alikes |
| Good positions known | **Spatial** |
| A few gaps left | **Transitive**, or your own list of pairs |

Kinds can be combined: a second run adds only new pairs. If pictures do not join,
the first remedy is more matching: exhaustive, guided, more neighbours.

**The geometric check** then keeps only matches that one camera movement can explain,
and labels each pair general, flat or turned-on-the-spot. It throws out random
mistakes. It cannot throw out a **consistent** one: the next identical bay fits
perfectly.

## 3. Growing the model

- **The first pair decides.** It may never recover from a bad one. COLMAP wants at least
  100 agreeing matches, 16 degrees between views (8 in its video setting) and not
  straight-ahead movement. Best from the most photographed part. If it will not start,
  choose the pair by hand: many matches and a clear sidestep.
- **Next picture:** the one that sees many known points *spread over* its frame, not
  only the most. A picture whose matches sit in one corner is badly placed.
- **Triangulate** from pictures with a real angle; **refine** everything together
  (bundle adjustment); **filter** points over 4 pixels out or under 1.5 degrees; pick
  up lost points again; repeat. His paper found that the second round helps most.
- **Incremental** is the sturdy default. **Global** for many pictures with good focal
  lengths. Hierarchical only for huge sets.
- Clear in the middle, bent at the ends: drift. Close the loop, add cross views, or
  use position priors.

## 4. Judge the sparse model

`colmap model_analyzer --path sparse/0`, then look at it from above and from each side.

| Number | Good (practice) | Worry |
|---|---|---|
| Pictures placed | over 90% of a planned shoot; web sets far fewer | several separate models |
| Mean reprojection error | 0.4 to 0.8 pixels | over 1; or low because little is left |
| Mean track length | 4 or more | under 3: hardly checked by a third view |
| Points in each picture | many hundreds, spread out | tens, or in one corner |
| Focal length | near the EXIF value | off by a fifth or more |

For comparison, COLMAP's own South Building: 128 of 128 placed, 0.50 pixels, track length
5.3, focal length 2,560 against 2,485 pixels worked out from EXIF.

**The numbers can all be good and the model wrong.** Reprojection error says that
the pictures agree with one another, not with the world. So also look:

- cameras stand where the photographer walked, none inside walls or in the sky;
- walls straight, corners square in plan, no second ghost wall beside the first;
- bays, floors and arches counted, and equal to a photograph;
- front and back are two places.

To test merged sides, match again without pairs between them, or run each side alone
and compare lengths.

## 5. Dense stereo and surface

Only with a sparse model that passed. Changing the sparse model means doing dense again.

1. `image_undistorter`, then `patch_match_stereo` (**needs the graphics card**, see
   `schonberger-method`), then `stereo_fusion`.
2. For each pixel it chooses other pictures with enough angle, similar resolution and a
   view that is not too slanted, and keeps depth only where several agree. So
   give it close pictures of similar scale, square-on enough.
3. Surface: **Poisson** is smooth but needs clean, closed points and *balloons over
   holes*. **Delaunay** stands mistakes better and is rougher. He suggests Delaunay to
   clean, then Poisson to smooth.

| Fault | Change |
|---|---|
| Noise and floating bits | raise `StereoFusion.min_num_pixels` (5; 15 for video) |
| Holes in plain walls | larger pictures, larger window, lower `filter_min_ncc`; else accept and mark |
| Poisson skirts and bubbles | raise `PoissonMeshing.trim` (surface below that value is cut away); trim the rest by hand |
| Out of memory | smaller `max_image_size`, fewer source pictures |

Thin things and plain surfaces were where COLMAP still fell short in the 2017 laser
test. Another program that filled them also invented structure. Prefer an honest hole.

## 6. When it fails

| Sign | Likely cause | Try |
|---|---|---|
| Will not start | turning on the spot, all forward, blur | hand-picked pair; better pictures |
| Two or more models | a gap at a corner or in distance | in-between pictures; exhaustive; `model_merger` if they share pictures |
| Building too short, sides folded | repeated parts | fewer wrong pairs, distinctive views, Doppelgangers |
| Bowl or banana shape | drift, wrong distortion, one-way strip | loop, shared simple camera, slanted views, known points |
| Points everywhere | cars, reflections, logos | masks |
| Fine near, blurred far | too little angle | pictures from further apart |

Keep the settings, version, picture list and `model_analyzer` text with the result.
