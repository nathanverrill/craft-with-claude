---
name: footman-method
description: The order of work for rebuilding a real racing circuit from references, after Andy Footman's Q3D Studios - gathering and dating scans, drawings, photographs and onboard video, what to build first, what to model and what to fake, what to automate, and keeping versions by season. Use when starting, planning or updating a model of an existing circuit.
research: docs/circuit-survey/footman.md
---

# Rebuilding a real circuit

Marks: **[Q]** Q3D Studios. **[O]** another track maker, named in the research
page. **[P]** general practice, not from either.

## The aim

One circuit as it stood at one date. **[Q]** Not a prettier one, not several
seasons mixed. The test is a driver who knows the place and notices a missing
bump.

## 1. Gather and date the references

Make a table first: what, source, date it was captured (not published), which
layout, what it can settle, how far out it may be, licence.

| Reference | Settles | Does not settle |
|---|---|---|
| Point cloud from a car on the track | surface, kerbs, line paint, barrier faces, positions | ground behind barriers, roofs, a strip hidden by the vehicle, things changed since |
| Point cloud from a drone or aircraft | roofs, wider ground, trees | the vertical faces and small steps of kerbs |
| Circuit or FIA drawings | a change not yet scanned, names, widths | what was really built |
| Aerial photograph | plan positions, paint, materials | heights, camber |
| Photographs on foot | shapes, materials, wear, kerb profile | position, unless something in view is measured |
| Onboard video | what the driver sees and in what order | sizes, slopes: lenses hide gradients |

- Aim for two clouds, one from a car and one from above. **[O]** Data gets
  noisier away from the scanner's path. **[O]**
- On foot, photograph continuously round the lap, square-on to anything that
  will be modelled, plus kerbs, grass, the backs of things and what no press
  picture shows. **[O]** Put something of known size in some of them. **[P]**
- Look for resurfacing, moved barriers and changed corners between the
  reference dates. Streets are resurfaced often; barriers move every year. **[Q]**
- No scan? Say so early. Drawings and photographs can place things, but
  proportions then rest on the artist's eye. **[O]**

## 2. Build in this order

1. **Split the data.** Five or six zones round the lap, and classes: ground,
   barriers, vegetation, buildings. **[Q]**
2. **Ground surface**, cleaned, holes filled, carried on behind the barriers.
   Every later thing is dropped onto it. **[Q]** `footman-surface`
3. **White lines**, both sides, unbroken, then the pit lines. **[Q]**
4. **Track** between the lines. **[Q]**
5. **Barriers** and fences by type. **[Q]**
6. **Kerbs**, then **run-off** filling what is left between white line and
   barrier, then gravel and grass cut into it. **[Q]** `footman-edges`
7. **Get it driven** while it is still plain. **[O]** Fixing the road later moves
   everything standing on it.
8. **Buildings and structures**, the big landmarks first. **[O]**
9. **Dressing**: signs, advertising, tyre marks, trees, people.

Q3D's talks give white lines, track, barriers, run-off; kerbs must exist before
the run-off can fit round them. Other studios put barriers after kerbs and
run-off. Either works if barrier lines are drawn before the run-off is filled. **[P]**

Do one corner through every step first, with its kerb, run-off and barrier.

## 3. Model or fake

Ask what the driver sees from the track, going the right way, at speed.

| Always real | Can be simplified | Can be left out |
|---|---|---|
| surface, camber, bumps that rise above the noise | buildings beyond the first row | backs of buildings never seen **[Q]** |
| white lines, kerbs, track limits | distant trees and hills | interiors |
| run-off and gravel edges, barrier faces | crowds, parked cars | the famous landmark no driver sees **[O]** |
| boards, marks and objects used for braking or turn-in | wear and dirt, from scan intensity or paint | |

- Drivers look far ahead, so a skyline object at the end of a straight can
  matter more than a near one. **[Q]**
- If people can walk or look anywhere, the backs matter again. Decide by use.
- Vary placed units slightly: gaps, angles, dirt. A forklift put them there. **[Q]**
  Only where the true positions are unknown or do not matter. **[P]**
- List everything faked. A fake nobody recorded is later taken for a fact. **[P]**

## 4. Automate what repeats

- Before writing a tool, compare: a ten-minute job done once stays by hand. **[Q]**
  White lines, on every circuit, were worth a week of work. **[Q]**
- Get a few golden lines right (white lines, barrier faces) and derive the rest.
  Q3D gets about nine tenths of the geometry from them. **[Q]**
- Use the sport's rules: a line always surrounds the track, barriers have known
  types. **[Q]**
- Try on a small piece, then a zone, then the lap. **[Q]**
- Small steps that hand on to each other, not one tool that does all. **[Q]**
- A tool whose every result needs checking has not saved much. **[Q]**

## 5. Versions by season

- Name each version by circuit, layout, season and as-of date. Never edit last
  year's in place. **[P]**
- Keep each line with its source and capture date, so a new scan replaces only
  what it covers. **[P]**
- Carry hand-made settings (a kerb's height, a gap's size) to the new season by
  where the thing is, never by its number in a list: a new scan renumbers
  everything. **[Q]** List what found no partner; those are the changes. **[P]**
- If only a drawing exists for a rebuilt corner, build from it, mark it
  provisional, and replace it when a scan comes. **[Q]** does the first.
- Older layouts change the buildings and trackside too, which is most of the
  work. **[O]**
