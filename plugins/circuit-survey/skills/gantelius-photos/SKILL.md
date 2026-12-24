---
name: gantelius-photos
description: Judging whether a photograph can be measured, and what must be known about it first - crops, wide and zoomed lenses, broadcast frames, phone pictures, lens distortion, straightened buildings, stitched panoramas, street-level imagery, drone stills, old prints - and choosing the best picture for a given height or width. Use before measuring anything from a photograph, when collecting reference pictures of a place, or when measurements from pictures disagree.
research: docs/circuit-survey/gantelius.md
---

# Which photographs can be measured

Camera matching assumes one shot through a plain lens: straight edges stay straight.
Per Gantelius's own list of what fails is marked **[G]**; the rest is general
practice, or was tried with the script in `gantelius-measure` **[tried]**.

## Good pictures

- **The whole frame, as it left the camera**, at full size, with its data (camera, lens, date).
- A corner of a building in view, so two level directions converge **[G: two right-angled directions]**.
- The foot of the thing to be measured is visible, on ground you can judge.
- Something of known size near it, standing on the same ground.
- Thing wanted at least 100 pixels tall or wide: with 2-pixel clicks that is already
  2 to 3% before anything else goes wrong.
- Camera well above the ground (a stand, a bridge, a low drone) for widths on
  the ground. From eye height far ground is squeezed towards the horizon:
  a pixel there is metres.
- Taken in the year you want. Date it by what is in it: sponsors, cars,
  barriers, unfinished buildings.

## Pictures to refuse or repair

| Picture | What goes wrong | What to do |
| --- | --- | --- |
| Uneven crop **[G]** | lens centre is not the middle; focal length and ground distances wrong | third vanishing point, or find the uncropped original. Heights from a known height still hold if horizon and uprights come from lines |
| Even crop, resized | nothing, but the lens in the file's data no longer fits | two vanishing points, no typed lens |
| Straightened building ("perspective control", shift lens) **[G]** | uprights made parallel by hand | avoid. Height against a known height on the same upright plane may survive |
| Fisheye, action camera, dash camera **[G]** | edges bow | undistort with the camera's own profile first, or refuse |
| Mildly wide lens, phone at 0.5x | small bow, worst at the rim | click long edges at 4 or more points and let the script fit the bend; measure near the middle |
| Stitched panorama **[G]** | many lens centres in one picture | refuse. Use a single source frame |
| 360-degree street imagery | the round picture itself has no vanishing points | a flat view cut from it by its viewer is a true pinhole view and works, except where stitched seams cross it. Check the terms of use |
| Long lens, broadcast zoom | edges stay parallel, focal length cannot be found | do not trust any lens found; use heights against a known height, or map points. See below |
| Drawn or rendered without perspective **[G]** | no vanishing points | it is a scale drawing: measure it directly |
| Screen photograph, scan of a page | a second camera on top of the first | rectify the page first, or refuse |
| Heavy phone processing, video stabilising | each frame cropped and warped | prefer a still; test with known sizes |

## Zoomed and broadcast frames

- The frame is not cropped on purpose, but graphics, replays and picture-in-picture effects may
  shift or squeeze it. Take a clean full frame and check its shape is 16:9.
- The lens changes from moment to moment: each frame is its own camera.
- Cameras are high and far away, so perspective is flat. **[tried]** With a 6000-pixel
  focal length (18 degrees across) and 2-pixel clicks, the focal length found ranged from
  3000 to 24000 pixels, yet a 2.5 m fence still came out 2.35 to 2.66 m, because heights by a
  known height do not use the lens.
- Moving cars blur and interlacing shifts edges: use still scenery and a still camera.
- A known car length is a poor scale: the car is rarely square to anything. If used,
  give it a wide doubt.

## Drone stills

- **Slanting views are best**: roofs, feet and ground all show.
- **Straight down shows no heights** beyond a lean at the rim, and its level lines hardly converge.
- The drone's stated height is above its take-off point, not above the thing measured,
  and may be metres out. Use a known length on the ground, and compare.
- **[tried]** From 50 m up, looking 35 degrees down at a 20 x 12 m building with
  lines of 20 m and less, the set-up was refused by its own warnings: lines too close to parallel.
  From above, use long lines (whole streets, whole buildings) or map points.

## Old photographs

Often cropped by the printer and taken with a shifted view camera. He got decent
results from such pictures by using three vanishing points instead of two **[G]**. Film shrinks, scans tilt:
check with a building that still stands.

## Choosing pictures for one thing

1. Height of something: look from far enough that its top is not steeply overhead, with its foot in sight.
2. Width of a road or kerb: look *across* or down on it, never along it at eye height.
3. Take at least two pictures from places well apart, by different people if possible. Two frames of
   the same clip share the same faults.
4. Write down for each: file, size in pixels, whose, licence, date, cropped or
   not and how you know, lens if known.
