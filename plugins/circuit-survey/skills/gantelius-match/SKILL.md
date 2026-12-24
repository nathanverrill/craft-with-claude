---
name: gantelius-match
description: Per Gantelius's still-image camera matching, as in fSpy and BLAM - choosing edges that are parallel in the real world, placing control lines, one, two and three vanishing points, the principal point, focal length and field of view, axes, the 3D origin, setting scale with a reference distance, and checking the match. Use when finding the camera behind a photograph, matching a 3D camera to a picture, using fSpy, or when a match looks wrong.
research: docs/circuit-survey/gantelius.md
---

# Matching the camera

A photograph is what a pinhole sees. Edges that are parallel in the world run to
one point in the picture, their vanishing point. Two such points for directions
at right angles are enough for the lens and the way the camera looked. One known
size then gives distance and scale.

Items marked **(practice)** are general practice, not Gantelius's advice.

## 1. Choose the edges

- Pick three directions at right angles: along a building (x), across it (y), up (z).
  Everything in one bundle must be truly parallel.
- **Two edges placed exactly beat many placed roughly.** Adding a poor line to good
  ones always hurts.
- **Make the two lines of a bundle meet at as large an angle as you can.** One
  high on the wall and one at its foot, not two neighbouring courses. Lines almost parallel
  in the picture give a vanishing point that flies about.
- Use long, hard, straight edges: roof lines, window rows, slab joints,
  barrier tops, garage door heads. **(practice)**
- Check they are what you think. Seemingly right angles may not be. Roads climb, curve and widen;
  stands rake; cornices slope for rain; masts lean; fences follow the ground. **(practice)**
- Lines need not lie on the thing you measure. Another building helps
  only if it has the same directions.
- Enlarge until you can set each end within a pixel. Click both ends far apart, on the
  same side of the edge.

## 2. Choose the case

| What the picture shows | Use | You must supply |
| --- | --- | --- |
| Two directions at right angles, both converging | two points; the usual case | nothing; the centre of the picture is taken as the lens centre |
| Three directions, all converging clearly (looking up or down) | three points | nothing; it also finds the lens centre, so it can handle a crop |
| Only one direction converges (straight down a road, or square to a wall) | one point | the focal length *and* sensor size, and which way is level |
| Nothing converges (long lens, far away) | no lens can be found | known ground points and a known lens, or height by a known height beside it |

- **Two points from one rectangle:** its four corners do both at once. Quick, but
  short sides fix the points badly.
- **Straight down the track is the weak case.** The one vanishing point is good,
  everything else rests on the lens you typed in. If a gantry, a pit wall face or
  a cross-line gives a second direction, use it.
- With two points sensor size does not matter to the shape of the view; it is only needed to name the
  focal length in millimetres.

## 3. The lens centre (principal point)

Where a line straight through the lens meets the picture. Usually the middle.
Not the middle after an uneven crop, and then two points are not enough.

- Known: set it. Unknown: find it from the third vanishing point.
- **Test it.** With three directions, the lens centre found should fall near the
  middle. Far away means a crop, a straightened picture, or badly placed
  uprights. If uprights hardly converge the test says nothing.
- When looking level, uprights stay parallel by nature. When a picture clearly
  looks up at a building and its uprights are still parallel, it has been
  straightened: see `gantelius-photos`.

## 4. Axes, origin, scale

- Say which vanishing point is which axis and which way is up. Programs differ; only
  the hand-over needs it.
- The origin is a point of your choosing: a corner you can find again on a map, on the ground.
- **Scale comes from one known length** laid along an axis, starting where that thing
  really stands. fSpy draws two handles on an axis line for it. Until a length is
  given, all distances are only proportions.
- Choose a reference that is large in the picture, near the thing wanted, standing on the same ground, with a
  source for its size. An error of 5% in it is 5% in everything. **(practice)**

## 5. Check the match

1. Slide the axes or a box to other places in the picture, near and far. They must
   follow the edges there, not only where the lines were drawn.
2. Lay a metre grid on the ground: do the squares stay square on paving, does it lie
   on the road?
3. Compare the focal length with the picture's own data, if it has any. In his tutorial example 26 mm was found for a
   24 mm lens, called fairly close; he names lens distortion and not-quite-right angles as causes.
4. Foretell a second known size.

## When it is wrong

| You see | Look for |
| --- | --- |
| No answer: "invalid vanishing points" | directions not at right angles, or two bundles swapped |
| Focal length jumps when a click moves a pixel | near-parallel lines: take wider ones, or type the lens in |
| Upright axis leans although the rest fits | uneven crop, or near-parallel upright lines; use three points |
| Good in the middle, off at the rim | lens distortion |
| Never fits, whichever lines you take | the picture was straightened, stitched or warped: change picture |

He is blunt about the last one: knowing the limits saves hours spent on
impossible images. Aim more carefully once; then change the picture.

## Handing a camera to a 3D program

Picture size, field of view, position, rotation, and the principal point unless
it is the middle. fSpy's Blender importer sets these itself, and its project
file is an open format (a short header, JSON, the image). Other programs need
the same values typed in with the viewport set to the picture's proportions.
