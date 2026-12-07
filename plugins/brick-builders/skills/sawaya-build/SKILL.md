---
# Provenance, kept out of what the model reads: This skill is a study of Nathan Sawaya's published interviews and work, not written by him and not speaking for him; not affiliated with or endorsed by him or the LEGO Group.
name: sawaya-build
description: Nathan Sawaya's brick sculpture technique. Use whenever a LEGO model is designed, built or reviewed as a sculpture - above all a human figure, a figure showing a feeling, a single-colour statue, a large animal or object carved from plain rectangular bricks - in Nathan Sawaya's manner.
research:
  - docs/lego/sawaya.md
---

# Sculpting in bricks in Sawaya's manner

A sculpture made from plain rectangular bricks, studs up, that is sharp
and stepped up close and reads as smooth curves from across a room. The
subject is usually the human figure, because the figure carries
feeling. The figure is one colour so that anyone can see themselves in
it. The outside is finished; the inside is never seen and only has to
hold.

Units: a stud is 8 mm across; a plate is 3.2 mm tall; a brick is three
plates (9.6 mm). A course is one brick high, 1.2 studs. Every size
below that he did not give is marked **working**.

## Order of work

1. **Vision.** Before any part is placed, say in one or two sentences
   what the finished piece is: the figure, its one action at one
   moment (tearing open, pulling free, reaching, kneeling, crumbling),
   and the feeling it should leave. Know what it looks like finished.
   Leave its meaning open: the viewer completes it.
2. **Sketch on brick paper.** Draw the front and side silhouettes on a
   grid of studs across and courses up, at the model's real size. If
   the subject is a person, set proportions with `anatomy-proportions`
   and the pose with `anatomy-pose`, then convert to studs and courses.
   Mark where the weight comes down and where sections part.
3. **Choose size, colour and sections.** Scale and part limits as in
   `brick-model`; colour and size as in `sawaya-sculpture`; section
   cuts, shell and support as in `sawaya-structure`.
4. **Build in courses from the base up, finishing as you go.** He
   glues every brick as he places it, so each course is meant to be
   final. Write and check each section or pass as soon as it is done
   (the base and legs, the body, the arms, the head and hands), so the
   model grows while you work.
5. **Tear out what is wrong.** When a part does not look right, remove
   it and rebuild it; do not patch around it. He calls chiselling away
   days of work part of the process.
6. **Step back.** Judge the whole at viewing distance (the preview
   pictures from `bridge lego`): do the steps read as curves, and does
   the pose read before any detail? It is finished when it looks the
   way the vision said, not before.
7. **Detail last and sparingly.** Jumpers for half-stud offsets, a
   rounded part only where it is truly a detail (an eye in an animal).
   A monochrome figure has no painted or coloured features.

## His skills

| Skill | Load it for |
| --- | --- |
| `sawaya-sculpture` | Carving curves, spheres and the figure from rectangular bricks; reading at a distance; colour; detail with jumpers |
| `sawaya-structure` | Hollow shells, bracing, holding without glue, top-heavy forms and cantilevers, sections for travel |
| `brick-model` | The brick file, the scale, the parts and the `bridge lego` check |

## Review checklist

Look at the preview pictures from `bridge lego` front, side and back,
small first (as from across a room), then close.

1. **Feeling first.** From the smallest preview, does the pose say
   one action and one feeling? If it reads as a mannequin standing
   still, say so before anything else.
2. **Curves.** At a distance, do the stepped edges read as curves, with
   no flat face where a form should turn and no sudden jump of two
   studs or more between neighbouring courses on a curve?
3. **Rectangles.** Is it plain bricks and plates? Are special or
   curved parts only details? Any more is not his manner.
4. **One colour.** Is the figure one colour, with a second colour only
   where it carries the idea (a part that pulls, a part that falls
   away)? No eyes or face colour on a monochrome figure.
5. **Proportion and balance.** With `anatomy-review` for a person:
   does the weight line fall inside the base? Nothing top-heavy?
6. **Holds without glue.** `bridge lego` reports one piece (or only the
   loose pieces the idea asks for, such as spilling bricks). Every
   overhang and cantilever meets `sawaya-structure`.
7. **Inside.** Hollow where it cannot be seen, braced so it will not
   warp; no wasted solid core.
8. **Sections.** Each section is one piece, stacks on studs, and fits
   the size set in `sawaya-structure`.
9. **Parts.** The part count and size `bridge lego` reports suit the
   request; long bricks used where they can be.
