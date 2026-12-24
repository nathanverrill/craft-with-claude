# Measuring from one photograph: research on Per Gantelius's camera matching

> Craft with Claude · © 2026 Nathan Verrill · [github.com/nathanverrill/craft-with-claude](https://github.com/nathanverrill/craft-with-claude) · MIT License · Not affiliated with, endorsed by or supported by Anthropic, Microsoft or Mojang.

What the `gantelius` agent and its skills (`gantelius-match`, `gantelius-photos`,
`gantelius-measure`) are built on. Read 23 December 2026. Not affiliated with or
endorsed by Per Gantelius; built from what he has published.

Marks: a code in bold is a source below. **[inferred]** is our reading.
**[practice]** is general practice, not his. **[measured]** was run here.

## Who, and whose method it is

Software developer in Stockholm, with a degree in engineering physics, who
worked in sound and mobile games before freelancing. **[A, I]** He wrote BLAM, a Blender add-on (January 2012 **[B2]**),
to find the camera for a photograph taken with a borrowed lens **[I]**, and announced fSpy in November
2018 as a stand-alone successor, retiring BLAM. **[B3]** The code was last pushed in December 2022
and he said in 2024 there was no roadmap to speak of. **[F6, I]** Both are GPL; no code of
his is copied here.

He does not claim the geometry. Three layers, kept apart:

| Part | Made by |
| --- | --- |
| Focal length and rotation from two vanishing points | Guillou, Meneveaux, Maisel, Bouatouch (2000), named in BLAM's readme and by section in fSpy's code **[B1, F4]** |
| Turning it into a tool people can use: which lines, one, two or three points, lens centre, reference distance, 3D guides, what fails and why | Gantelius **[F1 to F5, B1 to B3]** |
| Heights from a known height, with an error range | Criminisi, Reid, Zisserman and colleagues (1998, 1999) **[C1, C2]**. fSpy has no such tool: its one measuring aid is the reference distance |

BLAM also rebuilt box-shaped geometry, extending a method of Tan, Sullivan and Baker. **[B1]** Not used here.

## What he says about working

- Two lines give one vanishing point; the larger the angle between them, the better. **[F1]**
  BLAM's guide says the same as a difference in slope. **[G]**
- More lines are not better: two that fit well beat many that fit less, and a
  poor one added to good ones always harms. **[G]**
- Directions must be at right angles to each other in the world. **[F1]**
- A real rectangle's four corners serve as both pairs of lines; this can be turned off to move each
  pair separately. **[F2]**
- The lens centre is usually the middle, but not after an uneven crop. Then set it, or find it from a third
  vanishing point. **[F2, G]** With an uneven crop, two points are not enough. **[Q1]**
- One vanishing point needs the focal length and a line giving the
  horizon's tilt. **[F2]** Sensor size matters only then. **[Q2]**
- Scale: a known length along an axis; his example is a 20 cm wall tile. **[F2]**
- Check by dragging the origin and its axes round the picture, or with the box guide. **[F2]**
- The example came out at 26 mm for a 24 mm lens, "fairly close"; causes named: lens distortion and angles not quite 90 degrees. **[F2]**
- What fails: fisheye, perspective control, orthographic renders, stitched panoramas **[F1]**; near-parallel
  lines, warping **[G]**. Distorted pictures must be undistorted first, or a loss accepted. **[G]**
- Difficult old building photographs: he got decent results with three points rather than two. **[Q3]**
- Of a building photograph that would not fit: aiming more carefully got closer, and
  he suspected cropping or straightening because the uprights were all practically vertical in it. He adds that he cannot stress enough that some
  pictures will not work. **[B2, post 62]**

## What his code does

- Focal length: drop a perpendicular from the lens centre onto the line through the two vanishing points; the
  product of the two parts less the square of the distance is the focal length squared. If that is
  not above zero there is no answer. **[F4]**
- Rotation: the rays to the two points, and their cross product. **[F4]**
- With one point: the second is worked out on the horizon from the focal length. **[F4]**
- With three: the lens centre is the point where the triangle's altitudes meet. **[F4]**
- Warns of near-parallel lines when the cosine between them is over 0.99995, about 0.6
  degrees. **[F4]** Our script warns below 3 degrees, on the largest angle in a bundle **[measured choice]**.
- Scale: moves the camera until the two handles are the stated distance apart. **[F4]**

## Heights (Criminisi and others)

- Needed: the ground's vanishing line, the upright vanishing point, one reference height. No camera data.
  **[C1, C2]** The foot on the ground must be seen. **[C2]**
- The camera's own height comes out too. **[C1, C2]**
- Their results: a man of 190 cm measured 190.6, plus or minus 4.1 cm (three standard
  deviations) with one reference height and 2.9 with three **[C1, fig. 9]**; a man of 180 cm at 178.6 to 178.8, leaning
  slightly **[C1, C2]**. Two views of one scene agreed within half a centimetre. **[C2]** These are small rooms and streets
  with careful line fitting: our distances are longer, so expect less.
- Lens distortion was removed first, from the images of straight lines, by Devernay and Faugeras's method. **[C2]**
- They used worked-out error propagation, tested by random trials. **[C1]** The script uses random trials only.

## The script, and what the trials showed [measured]

`photo_measure.py` was written from the published geometry. Test file beside it: 13 tests, all passing.

**Made-up views.** With exact clicks all sizes return to the millimetre for one, two and three vanishing points, an oblique drone
view, an uneven crop with three points, raised levels, and map points at two focal lengths. With clicks moved by the stated amount, the 95% ranges held
the truth 93% of the time (240 cases). The table in `gantelius-measure` is from these views with 2-pixel clicks.

**Real photographs, lens known.** Three pictures in fSpy's own test folder carry their camera data
and Gantelius's own lines. Our script on his x and y lines, clicks 3 pixels:

| Camera | True focal length, px | Found | 95% range |
| --- | --- | --- | --- |
| Canon 60D, 24 mm, stairs | 5579 | 5646 | 5422 to 5898 |
| iPhone 6s, 4.15 mm, flats | 3486 | 3422 | 3256 to 3650 |
| Canon 5D, 16 mm, Grande Arche | 1952 | 1949 | 1903 to 1996 |

**Real photograph, size known.** The third shows the Grande Arche at La Défense, by Wikipedia about 110 m wide, high and deep.
Edges traced here by eye; width given as 110 m, plus or minus 2. Height 112 m (105 to 121), depth 113 m (109 to 118), camera
1.6 m above the ground, which is where a person holds one. The foot of the corner is
hidden behind a sign and was judged. "About 110" is itself loose, so this shows agreement to a few per cent, no
finer; one photograph, one tracer.

**What it also showed.** An unnoticed crop spoils ground widths and leaves heights alone. A long lens leaves its own
focal length unknown (a range of 8 to 1) and still measures heights. A bend of 5% at the corner changed sizes near the middle by under 1%.

## Limits, and what was not found

- Guillou's paper is behind a paywall: only its abstract was read. The method is known from fSpy's
  code, which cites its sections 3.2 and 3.3.
- Gantelius's two BLAM videos and his users' fSpy tutorials were not watched; no captions were available. The later
  journal version of Criminisi's paper and his thesis could not be opened.
- He writes about matching for 3D work, not surveying. Using it to measure circuits is our step, as are all advice
  on broadcast frames, drones, street imagery and choosing pictures **[practice]**.
- No trial yet on a circuit, a broadcast frame or a drone still, nor against a tape measure or survey.
- The lens model has one bend term. Fisheye and moustache distortion are beyond it. Refraction, rolling shutter
  and slopes are not modelled.

## Sources

| Code | Source |
| --- | --- |
| A | Per Gantelius, about page: https://perarnia.com/about/ (his former site stuffmatic.com now leads there) |
| I | Interview, 80 Level, 17 April 2024: https://80.lv/articles/improving-blender-workflows-with-still-image-camera-matching-app |
| F1 | fSpy, the basics: https://fspy.io/basics/ |
| F2 | fSpy, tutorial: https://fspy.io/tutorial/ |
| F3 | fSpy readme and project file format: https://github.com/stuffmatic/fSpy |
| F4 | fSpy source, `src/gui/solver/solver.ts`, develop branch |
| F5 | fSpy importer for Blender: https://github.com/stuffmatic/fSpy-Blender |
| F6 | fSpy repository record (last push 8 December 2022), and `test_data` for the three photographs |
| B1 | BLAM readme: https://github.com/stuffmatic/blam |
| B2 | BLAM thread, Blender Artists, from 22 January 2012: https://blenderartists.org/t/addon-camera-matching-add-on-for-modeling-based-on-photographs/530494 |
| B3 | fSpy announcement, 2 November 2018: https://blenderartists.org/t/retiring-blam-and-announcing-fspy-a-stand-alone-camera-matching-app |
| G | BLAM user's guide: https://github.com/stuffmatic/blam/wiki/User%27s-guide (read from the Internet Archive) |
| Q1 | His answer, fSpy issue 24, 2 April 2020 |
| Q2 | His answer, fSpy issue 50, 15 April 2020 |
| Q3 | His answer, fSpy issue 58, 17 September 2020 |
| P1 | Guillou, Meneveaux, Maisel, Bouatouch, "Using vanishing points for camera calibration and coarse 3D reconstruction from a single image", The Visual Computer 16, 2000: https://doi.org/10.1007/PL00013394 (abstract) |
| C1 | Criminisi, Reid, Zisserman, "Single View Metrology", ICCV 1999: https://www.graphics.pku.edu.cn/docs/Criminisi99singleViewMetrology.pdf |
| C2 | Criminisi, Zisserman, Van Gool, Bramble, Compton, "A new approach to obtain height measurements from video", SPIE 3576, 1998: https://www.microsoft.com/en-us/research/wp-content/uploads/1999/01/Criminisi_spie1998.pdf |
| W | Grande Arche, size: https://en.wikipedia.org/wiki/Grande_Arche |
