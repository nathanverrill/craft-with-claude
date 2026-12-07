---
# Provenance, kept out of what the model reads: A study of Paweł "Sariel" Kmieć's scaling tutorial, model datasheets and interviews; not written by him and not speaking for him.
name: sariel-vehicles
description: Use when a LEGO vehicle or wheeled or tracked machine (truck, car, tank, bulldozer, crane carrier, armoured car) is scaled, laid out or checked in Sariel's manner - the scale from the wheel, every dimension calculated in studs and plates, width and axle layout set by what a working mechanism would need.
research:
  - docs/lego/sariel.md
---

# Vehicles: scale from the wheel, proportions from the mechanism

Units: 1 stud = 8 mm across. 1 plate = 3.2 mm up; a brick is 3 plates;
2.5 plates = 1 stud of height. Round lengths to whole studs and heights
to whole plates. "Working value" marks a size the sources do not give.

## 1. The subject

- Get one real dimension, preferably the overall length (the largest and
  most reliable), and a blueprint: three views at one size, outline only.
  Straight-on photos will do; avoid three-quarter views.
- Judge it by its **width** and by the **largest single thing inside**.
  Prefer a stocky subject; avoid one unusually long and narrow or with
  little room between the wheels.

## 2. The scale

- With a fixed scale (a competition's, or one the brief names), use it.
- Otherwise **the wheel sets the scale**. Choose the wheel first: if the
  part library in `brick-model` has wheels and tyres, take one and use its
  diameter in studs; if not, build the wheel (below) at a diameter you
  choose.
- Tyres that sit inside arches or bodywork look smaller than they are:
  make them 10 to 20 percent larger than the exact scale.
- As big as needed, not as big as possible. Pick the smallest wheel at
  which the subject's key feature still reads (working value: a wheel of
  at least 4 studs for a car, 6 for a truck).

## 3. Every dimension

- **Wheel as reference**: studs = (wheel studs / wheel diameter on the
  blueprint) x the blueprint measurement. Example: 8-stud wheel, 50 mm
  wheel on the paper: 0.16 studs per mm, so a 200 mm length is 32 studs.
- **Known scale**: studs = real mm / scale / 8. Example: 2.4 m wide at
  13:1 is 2400 / 13 / 8 = 23 studs.
- **Heights**: plates = real mm / scale / 3.2, or studs x 2.5.
- Make a table before placing any part: overall length, width, height;
  wheelbase and each axle's position from the front; track width; wheel
  diameter and width; frame top and bottom; cab, bonnet and bed heights;
  overhangs front and rear.
- Reference sizes from his models (length x width x height in studs):
  Pinzgauer 6x6 58 x 20 x 24; BTR-80 8x8 59 x 21 x 24; Tatra 813 8x8
  80 x 29 x 32; Ural 375D 6x6 86 x 30 x 32. Length runs about 2.8 to 3
  times the width in all four. Use them to sanity-check a truck.

## 4. Width and axles, as if it had to work

The model does not move, but lay it out so a working Technic chassis
could fit, and say when it could not.

- **A steered axle** needs at least 6 studs of structure between the
  wheels: 10 studs overall with 2-stud-wide wheels, 12 with 3-stud-wide.
- **A driven axle** needs 2 studs of chassis plus 3 to 4 for a
  differential, plus the wheels (1 stud for the drive without a
  differential).
- **Two wheels a side where the real truck has four**: LEGO wheels are
  wider for their size than real ones.
- **Tracked**: tracks are 3 or 5 studs wide; road wheels 3 or 4 studs;
  a large modern tank is at least 24 studs wide without skirts, 25 to 26
  with. A bulldozer's hull can be half its overall width (6 studs on his
  D9T). Thicken a track's look with plates along it.
- **Room for the drive**: keep a channel 2 studs wide down the middle
  under the floor from the front axle to the rear (working value), and a
  box low between the axles for motor and battery (a battery box is
  4 x 11 x 7 studs; the rechargeable one 4 x 5 x 8). Hollow now, it is
  where the weight would go.
- Where the drive needs room, move the body, not the axle: stretch the
  chassis, push the cab forward a stud or two, simplify the front. Name
  the change.

## 5. Weight and stance

- Heavy, wide parts low and between the axles; a load bed or flatbed
  lowers the centre of gravity. Do not leave the mass at one end: the
  axle under it is the one that sags.
- Ground clearance shows the subject's purpose. His off-road trucks
  keep about 3 studs (7 to 8 plates). Put the frame's underside at or
  above the hub line (working value), and the lowest point on the axle
  blocks, not between them.

## 6. Wheels and arches

- **Wheel arches larger than the real ones**: a LEGO steered wheel
  pivots about its side, not its centre. Working value: arch opening =
  wheel diameter + 2 studs on a steered axle, + 1 on a fixed one; arch
  top 2 plates above the tyre.
- **A built wheel** (no tyre part): a stepped disc of plates standing
  in the side view, the tyre in black, a 2-stud hub of light bluish grey
  at the middle. Wheel width 2 or 3 studs. Profiles, studs long per
  plate from the bottom (working values, from a circle at 2.5 plates a
  stud):
  - 4 studs: 2, 2, 4, 4, 4, 4, 4, 4, 2, 2 (10 plates)
  - 6 studs: 2, 4, 4, 6, 6, 6, 6, 6, 6, 6, 6, 6, 4, 4, 2 (15 plates)
  - 8 studs: 2, 4, 6, 6, 6, 8 x 10, 6, 6, 6, 4, 2 (20 plates)
- **The axle**: one brick across the full track at hub height (for a
  6-stud wheel, plates 6 to 8 counting from 0), from the outer face of
  one wheel to the outer face of the other, in the hub colour. It ties
  both wheels to the frame; see `sariel-structure`.

## 7. The look

- A visible frame line under the body; large arches; wide tyres.
- Dark colours look heavier and hide gaps. On light bluish grey every
  seam shows: line seams up on purpose or choose a darker grey.
- When a scaled size falls between two (a 1.5-stud barrel or pipe),
  choose the one that gives the right impression; thicker reads better
  than thinner.
- Details smaller than a stud are left out; round and irregular forms
  are stepped in whole studs and plates.
