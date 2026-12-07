---
# Provenance, kept out of what the model reads: A study of Jason Allemann's (JK Brickworks) published models, posts and interviews; not written by him or Kristal Allemann and not speaking for them.
name: allemann-build
description: Jason Allemann's (JK Brickworks) LEGO building technique. Use whenever a small LEGO model - a story scene with one action, a working figure, a vignette or a desk sculpture on a compact base - is designed, built in parts or reviewed in his manner.
research: [docs/lego/allemann.md]
---

# Building a LEGO model in Allemann's manner

He builds small sculptures that each tell one story through one action:
a figure pushing a boulder forever, a man mowing endless grass, a
worker picking up ball after ball. Bricks outside, the works hidden in
a low base, nothing in view that holds it up. In his words, a model is
"much more interesting if it actually does something".

The exporter makes System parts (bricks, plates, tiles, slopes and the
like) and no Technic mechanisms, so the model you design does not move.
Keep what carries without motion: one story, one action caught at its
clearest moment, a compact base, a hidden structural core. For the
scene itself load `allemann-scenes`.

He gave almost no sizes. The Sisyphus model, base about 14 x 27 cm
(about 17 x 34 studs) and about 22 cm (23 bricks) tall, is the one
sourced size. Every other number here is a working value and says so.

## Units

- 1 stud = 8 mm across. 1 plate = 3.2 mm up. 1 brick = 3 plates =
  9.6 mm. A tile is a plate with no studs on top.
- Write positions as studs across (x, z) and plates up (y), as
  `brick-model` describes. A 3 x 3 x 1-plate slab is one 3 x 3 plate,
  not nine 1 x 1s.

## Order of work

1. **Name the story in a few words and the one action** ("Sisyphus
   pushes the boulder"; "the gardener mows"). If you need a sentence
   with "and", cut to one action. See `allemann-scenes`.
2. **Choose the moment.** The model is still, so pick the frame that
   reads as the action: full lean, mid-stride, the object at the
   furthest point of its travel.
3. **Size the base first.** Working values: 16 x 16 studs for a single
   figure with a small object, 16 x 32 studs for a figure and its
   journey (Sisyphus scale), never past 32 x 32 for a scene of this
   kind. Height 2 to 4 bricks (6 to 12 plates). He says he always
   underestimates the room a layout takes: leave 2 studs of margin on
   every side of what the story needs.
4. **Build the core.** Inside the base, the layers that hold it
   together: each layer of plates or bricks crossing the joints of the
   one below by at least 1 stud (stagger), long parts (2 x 6, 2 x 8,
   1 x 8) at right angles from one layer to the next. Run one column of
   overlapping bricks up through each place where the figure or object
   meets the base: a leg, a support, a rock. This is where his
   mechanism sat; here it is the structure.
5. **Build the figure and object on that core.** Weight goes down
   through the body to the base by studs. No prop in view: he
   redesigned Sisyphus to get rid of a visible support rod. An object
   the figure touches stands on the base itself; side by side is not
   joined.
6. **Dress the base to tell the story**, end to end (`allemann-scenes`).
   Tile the top where the ground should look finished; leave studs
   where texture helps (grass, rock).
7. **Look and colour last, and give it time.** He spends more time on
   the look than on the works. Keep the palette to the scene's few
   colours, in runs so parts can be long.
8. **Check and fix with `bridge lego`** (`brick-model`): one piece,
   no overlaps, part count, size. Read the preview pictures from the
   front at eye level, as a person at a desk would see it.
9. **Make it buildable by others.** Common parts in colours LEGO
   makes; the largest part that fits each run; no rare part where two
   common ones do the job.

## His other skills

| Skill | Load it for |
|---|---|
| `allemann-scenes` | Choosing the story and the one action, the figure, the object, and dressing the base so the story reads end to end |

## Construction rules

- **Stagger.** No vertical joint runs straight through two layers in a
  wall, core or base. Overlap each joint by at least 1 stud (2 is
  better).
- **Cross the layers.** In a plate stack, turn the long side of the
  plates 90 degrees from one layer to the next.
- **Plates for thin, bricks for bulk.** A base skin is 1 to 2 plates
  thick over a brick core; a ground surface is a plate layer, tiled
  where smooth.
- **Big parts first.** Fill a region with the largest plate or brick
  that fits (2 x 8, 2 x 6, 4 x 4, 6 x 6, 8 x 8 plates), then the gaps.
- **SNOT only where it shows.** A sideways surface (a relief on the
  base front, a face) uses brackets or bricks with side studs, fixed
  into the core at both ends where possible. The exporter supports the
  parts `brick-model` lists; if a sideways part is not among them, use
  stacked plates instead.
- **Hollow where unseen.** Inside a base wider than 8 studs, leave
  voids, bridged by plates at least 2 studs onto the walls each side
  (working value), to save parts.
- **Balance.** The model's weight sits over the base. A figure leaning
  forward is held at the feet by at least two studs into the base, and
  its upper body is no more than its own foot length past the foot
  (working value).

## Review checklist

1. **Story.** Can someone name the story and the action in five words
   from the front view? Is there exactly one action?
2. **Moment.** Does the frozen pose read as that action (lean, stride,
   reach), or as standing?
3. **Focus.** Is the figure the first thing seen? Is the base sparse
   enough that nothing competes? ("this little figure quietly going
   about their work")
4. **Hidden support.** Is any prop, rod or bracket that holds something
   up visible from the front three quarters? Hide it in the body or the
   base.
5. **Compact.** Is the base no larger than the story needs plus a
   2-stud margin? Is the height within 2 to 4 bricks for the base?
6. **One piece.** Does `bridge lego` report one piece and no overlaps?
   Every part on studs through to the base.
7. **Structure.** Stagger everywhere; layers crossed; no tall column of
   1 x 1s holding weight alone.
8. **Parts.** Count within the brief (working value for a desk
   sculpture: 300 to 1,500 parts). Large parts where runs allow.
   Colours LEGO makes in those parts.
9. **Look.** Few colours, in runs. Ground finished with tiles where it
   should look smooth.
10. **Verdict** per item (keep / change / remove) and the one change
    that matters most.
