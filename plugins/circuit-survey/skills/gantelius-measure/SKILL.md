---
name: gantelius-measure
description: Taking real sizes from one photograph with a script - heights of buildings, stands, gantries, fences and lamp posts from a known height, widths of roads and kerbs on the ground, roof edges, positions and heights in map coordinates from known ground points or building footprints, the range of error from varied clicks, lens bend, and combining several photographs. Use when a height, width or position has to be read from a picture, or when someone's size taken from a photograph must be checked.
research: docs/circuit-survey/gantelius.md
---

# Measuring from a matched photograph

Finding the camera is in `gantelius-match`; whether the picture will do is in
`gantelius-photos`. Heights here follow Criminisi, Reid and Zisserman's single
view metrology, not fSpy, which has no such tool.

## The script

Needs numpy; `draw` needs Pillow. No network, no fSpy.

```sh
PY=<python with numpy>; S=plugins/circuit-survey/skills/gantelius-measure/scripts/photo_measure.py
$PY $S solve CASE.json --runs 400 --json OUT.json   # sizes, 95% ranges, checks, warnings
$PY $S draw CASE.json PHOTO.jpg OUT.png --grid 5    # lines, 5 m ground grid, the measured uprights: look at it
$PY $S combine A.json B.json                        # same names from several photographs: do they agree?
```

To read pixels, cut enlarged pieces with a pixel scale (`ruler` in `wu-check` does it).
Pixels are column, row from the top left of the full-size file.

```json
{"image": [4368, 2912], "click": 2,
 "lines": {"x": [[[1309,1017],[2603,120]], [[979,2726],[3200,2809]]],
           "y": [[[2614,109],[3165,1255]], [[3246,2628],[3617,2678]]],
           "z": [[[1309,1017],[1016,1900]], [[3165,1255],[3630,2717]]]},
 "known":   {"door": {"base": [2210,2650], "top": [2214,2480], "metres": 2.1, "pm": 0.05}},
 "measure": {"fence": {"base": [900,2700], "top": [905,2520]},
             "road":  {"a": [400,2850], "b": [1900,2860]}}}
```

| Key | Meaning |
| --- | --- |
| `lines` | `x`, `y`: level, at right angles to each other. `z`: upright. `h1` to `h3`: level in any other direction (they help the horizon only). A line may have more than two points |
| `known`, `measure` | `base` and `top` (upright), or `a` and `b` (two points on one level). `z`: height of that level above the ground used. `foot`: the ground right below `a`, when the level of `a`-`b` is unknown (a roof edge whose length a map gives) |
| `click`, `pm`, `z_pm` | doubt of a click in pixels (one standard deviation; also settable for each item), and of sizes and levels in metres (95%) |
| `focal_px`, `focal_35mm`, or `focal_mm` + `sensor_width_mm` | a known lens; leave out to find it. Not after a crop or digital zoom |
| `principal_point` | `"centre"`, `"three"` (from x, y and z), or a pixel |
| `horizon` | two points: a sea horizon, or which way is level when only one set converges |
| `camera_height` | instead of a known size |
| `k1`: `"fit"`, `straight` | lens bend found from long edges clicked at 3 or more points; `straight` adds edges used only for that |
| `control` | map points: see below. Replaces `x`, `y` and scale; `z` lines still help |

## Ways to measure

- **Height beside a known height.** The strongest use. Needs the horizon (two sets of level
  lines), the uprights and one known height on the same ground. **It needs no lens
  and no lens centre**, so it holds for crops and long lenses, if `z` lines are given.
- **Width on the ground.** Needs the lens and its centre. Always weaker than heights.
- **On another level.** Kerb top, stand roof, bridge deck: give `z`. Forgetting it is the
  commonest silent error: a point 1 m up, seen from a camera 6 m up, is
  placed as if a fifth further away.
- **Map points.** Four or more points whose east, north and height are known
  (footprint corners, kerb ends, paint):

```json
"control": [{"pixel": [812,1410], "map": [500012.3, 4800031.0, 2.0]}],
"map_pm": 0.5, "z_pm": 0.2,
"measure": {"stand": {"at": [500040.1, 4800012.7, 2.0], "top": [1500,640]},
            "gate":  {"point": [1320,1500], "z": 2.1}}
```

  `at` takes the foot from the map, so a height can be measured though a fence or crowd hides
  its foot. `point` gives a place in map coordinates. Six points spread over the picture, near and far,
  are worth far more than four in a clump. Read which point misses: it is
  often the wrong corner, a roof corner mapped instead of a foot, or an old map.
- **By hand, for one plane.** Four points on flat ground or one flat wall give a
  full rectification with no camera at all, only for that plane.

## What it gives

Trials with made-up views, 1920 x 1080, clicks 2 pixels out, 9 m building at 40 m
(95% ranges as a share of the size):

| Case | 2.5 m fence | 9 m wall | 8 m road width |
| --- | --- | --- | --- |
| Camera 6 m up, normal lens | 5% | 3% | 5% |
| Eye height, 1.7 m | 10% | 7% | 14% |
| Long lens from 170 m, 15 m up | 6% | 4% | 4 to 11% |
| Map points good to 0.3 m, normal lens | 5% | 4% | 5% |
| Map points good to 1 m, normal lens | 8% | 7% | 8% |

An unnoticed crop (a fifth of the width) left heights right and made the road 11% too wide, outside its own
range; the script warned. On a real photograph of a 110 m building the height came out 112 m (105 to 121).

- **It gives nothing useful** for kerb heights and paint in ordinary pictures (5 cm is
  a pixel or two), for gradients and camber, for anything whose foot you guess,
  or for far ground seen from eye height.
- For the real error allow more than the range when the scale is an assumed size.

## Traps

- Foot: the point straight below the top, on the ground, not the nearest visible
  bottom. For a roof edge that overhangs, the ground below the edge, not the wall.
- The ground must be level between the known thing and the wanted one, or give `z`.
  A 2% slope over 50 m is 1 m.
- Warnings are findings. "Focal lengths disagree", "lens centre 22% off", "leaning"
  each name a cause to look for.
- One known size cannot be tested. Give two: `CHECK` foretells each from the other.

## Several photographs

Make a case for each, independently, with the same names. `combine` weights them by their
ranges and says `DISAGREE` when they differ by more than those allow. Then find out why;
do not average it away. Photographs that share one assumed size share its error, so agreement does not test
that size.

## Report

```
Thing: what, where, as of (date of picture)
Size: value, 95% range, metres
Scale from: what, its size, its source (surveyed / published / assumed)
Pictures: how many, whose, licence, cropped or not
Checked by: second known size, second picture, the overlay looked at
Not covered: hidden foot, slope, lens, anything guessed
```

Round to the range: "about 12.4 m, 11.9 to 12.9", never 12.413 m.
