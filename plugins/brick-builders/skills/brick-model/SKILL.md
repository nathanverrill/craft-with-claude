---
name: brick-model
description: Use whenever a LEGO model is designed, written down, checked or improved - the brick file, its parts and colours, and `bridge lego`. Only for requests that ask for LEGO; a build in the Minecraft world uses mc-generator.
---

# A LEGO model, written in real parts

A LEGO build is designed in real parts and written as a brick file
(`.brick`). `python3 -m bridge lego <file.brick>` checks it and writes the
model for BrickLink Studio and LeoCAD, a BrickLink wanted list, a parts list
and pictures. No game is involved: the model is the build.

Choose parts as a LEGO builder would: a 3 x 3 x 1 slab is one 3 x 3 plate; a
wall 10 long is a 1 x 10 brick, not ten 1 x 1s. Fewer, larger parts are
cheaper, stronger and easier to build.

## Units

- x across (to the right), z away from the viewer, both in **studs** (8 mm).
- y up, in **plates** (3.2 mm). A brick is 3 plates (9.6 mm). Five plates are
  as high as two studs are wide (16 mm).
- The viewer stands at the front, on the -z side. A part's x, z is the low
  corner of its footprint; its y is the plate its bottom sits on. Start the
  model at 0 0 0.
- x and z may be half studs (`2.5`) where a part sits on a jumper's single
  centre stud, or on studs that reach under it from offset parts below. y is
  always whole plates.

## The file

```
# name: Stone tower
fill plate Dark Bluish Gray 0 0 0 7 7          # an 8 x 8 base: one 8 x 8 plate
fill brick Light Bluish Gray 0 1 0 7 0 4       # front wall, 8 long, 4 bricks high
part slope 45 2x2 Red 0 13 0 front             # one part, its sloped face to the front
part tile 2x2 White 2 13 2                     # a smooth top
```

- `part <part> <colour> <x> <y> <z> [turn]`. The part is its number (`3001`)
  or name (`brick 2x4`, `plate 3x3`, `tile 1x2`, `slope 45 2x2`,
  `slope 30 1x2x2/3`, `brick 1x1 round`). `turn` says where a slope's face or
  a side stud points: `front` (the default), `right`, `back`, `left`. A long
  part lies along x; turned `left` or `right` it lies along z. A slope's
  sloped face points the way `turn` says and its high edge is opposite; the
  45-degree slopes keep one row of studs along that high edge. The 30-degree
  slopes are one stud deep: `slope 30 1x2` lies 2 studs along x with its face
  to the front unless turned.
- `fill <brick|plate|tile> <colour> <x1> <y> <z1> <x2> <z2> [layers]` covers
  the studs x1..x2 by z1..z2, at plate y, with the fewest parts of that kind,
  `layers` deep. Each layer starts from the other end, so the joints overlap
  and the layers bind. Use it for walls, floors and solid masses; use `part`
  for every part chosen by eye.
- `section <name>` starts a part of the model built to lift off (a tower's
  upper stage, a roof, a modular building's floor): the parts after it rest
  on what is under them, on tiles or studs, and are not reported as loose for
  that. Within a section, parts must still hold by studs.
- `extra <number> <colour> <count>  # what it is` lists a part the bridge cannot
  place or check (wheels, tyres, axles, pins, a minifigure, a steering wheel,
  printed or special parts) by its BrickLink number: it goes on the parts list
  and the wanted list, not in the model file or the pictures. Use real,
  checked numbers, and say in the comment what the part is and where it goes.
- `#` starts a comment. One `# name:` line names the model.

## Where it came from

A model studied from something in the world says so in comment lines at the
top, so the credit runs from the person who directed it to everyone whose
work it shows:

```
# source: box 2165 63 10847 2292 163 10974     # or: build #12 (several: build #12, #13), or: file app/builds/x.nbt
# world: world-v10
# directed by: Nathan Verrill
# designed by: kobe (Rok Žgalin Kobe's technique)
# built by: scar, rage, keralis, grian         # who made the source: `bridge whomade` on it
```

`designed by` is the LEGO agent that designed the model in parts, by its
name; every part is credited to it. A part line may end with its own credit,
`# credit: scar 4 studs, rage 2 studs`, which wins over the designer's. The
check refuses a `source:` it cannot read. A converted model
(`bridge lego --box`, `--build`, a grid or `.nbt`) is written with these lines
and a credit on every part, worked out from who placed each block; a
`--budget` shrink is recorded as `# shrink:`.

## Parts the bridge knows

| Kind | Sizes (studs) | Height | Studs on top |
| --- | --- | --- | --- |
| brick | 1 x 1, 2, 3, 4, 6, 8, 10, 12, 16; 2 x 2, 3, 4, 6, 8, 10 | 3 plates | all |
| plate | 1 x 1, 2, 3, 4, 6, 8; 2 x 2, 3, 4, 6, 8; 3 x 3; 4 x 4, 6, 8, 10, 12; 6 x 6, 8, 10, 12, 16; 8 x 8, 16 | 1 | all |
| tile (smooth plate) | 1 x 1, 2, 3, 4, 6, 8; 2 x 2, 4 | 1 | none |
| slope 45 | 2 x 1, 2 x 2, 2 x 3, 2 x 4 (2 deep, the width across) | 3 | the high row at the back only |
| slope 30 | 1 x 1 x 2/3 (54200), 1 x 2 x 2/3 (85984) | 2 | none |
| brick 1 x 1 round (3062b), plate 1 x 1 round (4073) | 1 x 1 | 3, 1 | all |
| jumper plate 1 x 2 (3794b), 2 x 2 (87580) | 1 x 2, 2 x 2 | 1 | one, in the centre: what stands on it can sit half a stud over |
| brick 1 x 1 with stud on 1 side (87087) | 1 x 1 | 3 | all; the side stud points where `turn` says |

Other parts (brackets, hinges, arches, windows, round and curved parts) are
not in the catalogue: build the shape from these, or note the part for the
person building the real model.

## Colours

The colours are LEGO's own, by their BrickLink names: Black, White, Light
Bluish Gray, Dark Bluish Gray, Red, Dark Red, Blue, Dark Blue, Medium Blue,
Medium Azure, Yellow, Bright Light Yellow, Bright Light Orange, Orange, Dark
Orange, Green, Dark Green, Bright Green, Lime, Sand Green, Olive Green, Tan,
Dark Tan, Reddish Brown, Dark Brown, Medium Nougat, Nougat, Bright Pink, Dark
Pink, Magenta, Medium Lavender, Dark Turquoise, Sand Blue; and Trans-Clear,
Trans-Light Blue, Trans-Red, Trans-Yellow, Trans-Orange, Trans-Green. Not every
part is made in every colour; the common greys, black, white, tan, reddish
brown and red are the safest for large counts.

## Half-stud steps

A jumper's one stud sits in its middle, so a part on a 1 x 2 jumper (along x)
can start half a stud over, at x + 0.5. Use them to centre an odd width over
an even one and to taper in half-stud steps (10, 9, 8, 7 studs wide) instead
of whole ones. A part half a stud over must sit on jumpers only: a plain stud
under it lands against its walls, and the checker reports that as a clash. A
stud holds a part where the part can take it: in one of its sockets, in the
tube between four (parts 2 wide or more both ways), or between two along a
1-wide part.

## What holds a model together

A part is held only by studs: its bottom on the studs of a part below, or
parts above pressing onto its studs. Parts side by side are not joined.

- Every part must connect, through studs, to the rest. Tiles and the face of
  a slope have no studs: nothing holds on top of them.
- Overlap joints from layer to layer (a running bond); `fill` does it.
  Cross plates over joints in a floor or roof.
- An overhang holds only where the part above reaches back over something solid.
- Hide what cannot be seen: hollow inside, the inside walls in any colour.
- A section that lifts off rests on its seam; mark it with `section`.

## Check and fix

```sh
python3 -m bridge lego app/builds/lego/<name>.brick
```

It prints the part count, lots, colours and size in studs, plates and
centimetres, who made the parts (also written to `app/out/<name>.credits.json`
and as a `0 // credit:` line before each part in the `.ldr`), lists every overlap and every part that is not held to the main
piece (with its line), and fails on unknown parts, colours or overlaps. Then
read the pictures it writes, `app/out/<name>.front.png`, `.side.png` and
`.top.png` (a stud 10 pixels wide, a plate 4 high, half studs drawn, slopes
with their faces cut away), to see the model. Fix
until it is one piece with no overlaps. Keep brick files in
`app/builds/lego/`.

A Minecraft build can be turned into a brick file to start from
(`bridge lego <grid or .nbt>`, `--build "#N"`, `--box`), but it makes a part per
block's worth of studs; a model designed in parts is better.
