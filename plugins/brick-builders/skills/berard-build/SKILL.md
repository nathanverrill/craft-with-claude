---
# Provenance, kept out of what the model reads: A study of Jamie Berard's published interviews and of reviews of the LEGO Modular Buildings; not written by him, not affiliated with or endorsed by him or the LEGO Group.
name: berard-build
description: Jamie Berard's Modular Building technique. Use whenever a minifigure-scale LEGO street building, shop, cafe, hotel, corner building or row of town buildings is designed, built in parts or reviewed in the manner of the LEGO Modular Buildings.
research:
  - docs/lego/berard.md
---

# Designing a Modular street building in LEGO

A building in this manner is one plot of an imaginary street in the first
half of the twentieth century: a 32 x 32 stud plot, three storeys of rooms
a minifigure can use, each floor a different tenant, a facade in an
old-world style that differs from its neighbours but shares their colours
and level of detail. It is designed directly in real parts.

Units: studs across (x, z), plates up (y). A brick is 3 plates. A
minifigure is about 4 bricks (12 plates) tall. Sizes marked "working" are
not given by any source; they are chosen to match the published sets.
Only the 32 x 32 plot is a published standard.

## Other skills

| Skill | Load it for |
| --- | --- |
| `berard-modular` | The plot, the sidewalk, storey heights, floors that lift off, side connections, corner and middle buildings, the facade, fitting the street |
| `berard-interiors` | The story pitch, tenants, room sizes, reach, furniture in parts, story prompts |
| `brick-model` | The brick file, the `bridge lego` check, what holds together |

## Order of work

1. **Pitch.** Say the building in one line: either a story ("a dentist
   above a candy shop") or a style with one key room (a streamline diner
   with a boxing gym upstairs). Start from whichever the request or brief
   gives.
2. **Period and style.** Pick a style from the first half of the
   twentieth century (Tudor, Victorian, Parisian, Art Deco, streamline
   moderne, an American firehouse). If neighbours exist, take a different
   style but keep their colour family, a cornice within about 1 to 2
   bricks of theirs (working) and the same depth of detail.
3. **Tenants.** One tenant per floor, ground floor public (shop, cafe,
   bar, garage), upper floors work or homes, the roof a terrace or
   attic. Give each figure a place: a counter, a desk, a bed, a stage.
4. **Plot and shell** (`berard-modular`). The 32 x 32 baseplate, the
   sidewalk, the ground-floor walls with their door and window frames.
   Each floor is its own section of the file, built on its own plates.
5. **Facade.** One strong entry (a corner door, an awning, a marquee),
   windows in frames set back half a stud or a stud, a cornice and sills
   standing proud, texture from SNOT and tiles.
6. **Interiors** (`berard-interiors`). Rooms at minifigure size, a stair
   between floors, furniture built from small parts, the back open where
   a hand must reach in.
7. **Roof and story prompts.** A roof terrace, attic or sign; one or two
   small hidden stories, and one prompt that points to a neighbour.
8. **Check and fix** (`brick-model`). Run `python3 -m bridge lego` on the
   file after each floor: fix overlaps, join every loose piece, read the
   previews, keep the part count in the low thousands.

Pace the work as his builds are paced: a fiddly section (a corner door, a
bay, a sideways cornice) followed by a calm repeated one (a run of
staggered wall, a row of identical windows). Work floor by floor, ground
first, the way the sets' bags go.

## Rules that hold throughout

- **Stagger.** Every course of wall overlaps the joints of the course
  below by at least one stud; corners interleave. A wall of stacked
  1 x 1 bricks or aligned joints falls apart.
- **Longest part that fits.** A run of wall is 1 x 4, 1 x 6 and 1 x 8
  bricks, not 1 x 1s; a floor is large plates crossing the joints of the
  layer below. Use fills where the file allows and let the bridge merge
  them.
- **Texture from technique, not speckle.** Old-world detail comes from
  masonry profile bricks, tiles laid in courses with a gap of studs for
  mortar lines, headlight bricks and brackets carrying sideways tiles,
  arches and grille tiles, not from mixing colours brick by brick.
- **Tile what is finished.** Sidewalk, floors, sills, cornice tops and
  roof edges are tiled; studs are left only where something attaches or
  the next floor grips.
- **Everything holds.** Every part is clutched on studs or a SNOT
  connection through to the baseplate; an overhang is held by a plate
  that reaches back over the wall.
- **Real colours.** Use colours the parts are made in: reddish brown,
  dark red, sand green, dark tan, tan, dark bluish grey, light bluish
  grey, white, bright light yellow, medium azure, dark orange, and the
  like. Three to four colours on a facade.
- Name nothing after a real business or person; the street is imaginary.

## Review checklist

1. **One line.** Can the building be said in one line (a story or a
   style with a key room)? Does every floor serve it?
2. **Street.** Is it a different style from its neighbours, in their
   colour family, at about their height? Would it look as if it had
   always stood there?
3. **Plot.** 32 x 32 studs (or two halves of 16 x 32, or a wider
   exception chosen on purpose)? Sidewalk in front, tiled? Side walls
   flat and full, with connection points for neighbours?
4. **Floors.** Each floor a separate section that sits on the one below
   and lifts off? Storey heights as in `berard-modular`?
5. **Rooms.** Can a figure stand in every room and can a hand reach it?
   Is any room too small to use, or shut away with no way in?
6. **Facade.** One strong entry? Windows set back? Cornice, sills and
   pilasters proud? Texture from technique, colour in runs? Detail at the
   level of the neighbours, not a bare box and not cluttered?
7. **Structure.** Joints staggered? Long parts where they fit? Nothing
   held only side by side?
8. **Story.** Does each figure have a place? Is there at least one small
   hidden story and one link to the street?
9. **Pace.** Do hard sections alternate with calm ones?
10. **Model.** `bridge lego`: no overlaps, one piece per floor, part
    count in the low thousands, about 25.6 cm square and 30 to 38 cm
    tall?
