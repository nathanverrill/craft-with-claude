---
name: schonberger-scale
description: Giving a photogrammetry model, phone scan or any unscaled mesh its true size, direction and position from measured distances, control points or geotags, checking it with points kept back, cleaning it, and handing over a mesh or a table of measured sizes with an honest error. Use after a reconstruction, when a 3D model's scale is unknown or doubtful, when placing a model on a map, or when asked how accurate a model is.
research: docs/circuit-survey/schonberger.md
---

# True size, true place, honest error

Lines marked **(practice)** are general practice, not from his material.

A reconstruction comes with no size, no north and no up. Seven numbers are
missing: one scale, three turns, three shifts. They all come from outside.

## What to use, best first (practice)

1. **Surveyed points** on the thing: total station, or satellite receiver with
   corrections. Centimetres.
2. **Corners read from a laser survey or a good official map.** Take their stated
   error. Ground points only: a map may draw the roof edge, not the wall.
3. **Measured lengths**: a tape, a known door or barrier, a published span. Scale only.
4. **Geotags.** An ordinary phone is some metres out, and worse in height. Good for
   north and rough place; poor for scale. Over a 50 m shoot, 3 m is 6%.
5. **Published heights**: check to what (roof, mast, sea level) and by whom.

Choose long over short: 1 cm wrong on 1 m is 1%, on 20 m it is 0.05%. Use
lengths in different directions, one of them upright: unequal scales show a bent
model. **Never take a size from the item you will later measure.**

## Points

- At least **3, not on one line**. That gives no check. **Use 6 or more**, spread
  round the outside and at different heights, sharp in 3 or more pictures.
- Keep 2 or more out of the fit altogether, far from the others.

```sh
PY=<python with numpy and Pillow>; S=<schonberger-photos>/scripts/photoset.py
$PY $S fit points.csv --out place.json     # name,mx,my,mz,x,y,z : model and real, metres in a flat grid
$PY $S fit lengths.csv                     # name,model,real     : scale from distances
```

`fit` finds one scale, turn and shift, never a stretch. It prints each miss, and the
miss when that point is **left out**, which is the honest one, and writes a 4 by 4
matrix from model to real. It refuses points on one line.

Read the result:

- one point far worse than the rest: misread or mislabelled. Check it against a
  picture; do not only delete it;
- misses growing outward from the middle: the model is bent. No fit cures that.
  Go back to the pictures, or place parts separately and say so;
- distances disagree by over 1%: a wrong length or a bent model. Find out which.

Real points must be in a **metre grid** with heights in one named system, not in
degrees. Large numbers lose decimals in mesh files: subtract a round local origin and
write it down.

In COLMAP, `model_aligner` does the same from **camera positions** (three or more;
geotags or a file), and throws out odd ones by the error you allow. It does not use
points on the building; use `fit` for those. Geotags can also hold the shape while it is
being solved (`Mapper.use_prior_position`). `model_orientation_aligner` finds up and
the main wall direction from straight lines, with no place or scale.

## Clean, then measure

1. Cut away everything not asked for: ground far off, sky-coloured shreds, people.
2. Remove pieces that float free and small.
3. **Keep holes open**, or fill them and colour or list the filled parts as invented.
4. Do not smooth before measuring. Smoothing rounds corners and shrinks small parts.
5. For a wall, fit a plane to many points and measure between planes, not between two
   clicked points. Mesh edges are rounded: a corner is where two planes meet.
6. Then reduce the number of faces, on a copy, and check the main sizes again.

## State the error

Give one figure for each kind, and never add decimals to look sure:

- **size error**: from lengths kept out of the fit;
- **place error**: from points left out, plus the error of the points themselves;
- **missing**: which sides, roofs and parts no picture saw.

If nothing was kept back: "scale from one length, unchecked". If there was no
length: "shape only, no scale". Do not turn pixels into centimetres for the reader.

## Hand over

```text
Thing, place, date of the pictures (not of the work):
Pictures: number, camera, maker, licence; placed N of N
Program, version, settings file:
Sparse: mean reprojection error (px), mean track length, points
Scale and place from: ...    Checked with: ...
Size error: ...   Place error: ...   Grid, heights, local origin: ...
Sizes measured: name, metres, plus or minus, how measured
Not seen or invented: ...
Counted against a photograph: bays, floors, arches
Files: mesh (GLB or PLY, metres, which way is up), points, matrix, picture list
```

If only sizes were wanted, stop at the table: a list of twelve sound sizes is
more use than a heavy mesh with holes.
