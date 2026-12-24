---
name: bacinger-outlines
description: The f1-circuits GeoJSON outlines by Tomislav Bacinger - files, ids and fields, how the lines were drawn and mended, which layout they show, lengths, heights, direction, known faults, licence and credit, what they suit and what they do not - with a script that checks any circuit outline for closure, direction, length and long sides. Use when a Formula 1 circuit outline, track map or GeoJSON track line is to be found, drawn, compared, corrected or trusted.
research: docs/open-data/bacinger.md
---

# Circuit outlines

`https://github.com/bacinger/f1-circuits`. Facts below are from commit fda4a2f,
23 November 2026.

## What there is

| File | Holds |
|---|---|
| `circuits/<id>.geojson` | One circuit, one closed LineString, longitude first |
| `f1-circuits.geojson` | All 40 in one file, the same lines |
| `f1-locations.geojson`, `.json` | One rounded point (three decimals, about 100 m) per circuit, some for the map view, not the start |
| `championships/f1-locations-<year>.json` | Which circuits a season used, 2020 to 2026 |

Fields: `id`, `Location`, `Name`, `opened`, `firstgp`, `length` in metres, `altitude`
in metres. No width, no corners, no pit lane, no direction, no layout year, no date,
no source per circuit.

**The id is country and year of opening** (`gb-1948`), not of the layout. A circuit
that changes keeps its id and the file is overwritten. So:

- An old season's list points at **today's** line, not the one raced that year.
- Older lines are only in the repository's history. Look up the file's commits.
- `length` may be of another year than the line. Compare both with the length for
  the layout you want.

## How the lines came about

1. First set, 2019: a Google My Maps map of circuits, credited in the readme.
2. Redrawn and added by hand in QGIS, over satellite pictures, with OpenStreetMap
   streets for city circuits.
3. A circuit not yet built: an announced plan is stretched over the city until its
   streets match, then traced. He wrote that parts of the first Jeddah line did not
   follow real roads and that he took it as it was for the time being. Las Vegas
   came from Wikipedia's description, pictures and announcements.
4. Mended later: Jeddah in 2023 from new pictures, Las Vegas in 2025, Melbourne in 2023
   for the layout that had been raced since 2022, after a user pointed it out.

So the line is probably near the middle of the road, but nobody promises that it
is, nor states an accuracy. **(our reading)**

## How finely

- 81 to 203 points a circuit; half of the sides are shorter than about 12 to 38 m,
  while straights are single long sides. Corners are short chords: fine on a map,
  visibly broken when each metre counts.
- Smoothing for looks is fine; it moves the line at corners, so do not
  measure afterwards.

## Length, height, direction

- Drawn length is within 0.5% of the stated one for 33 of 40. Odd ones: Estoril is
  drawn 4.2% short, Indianapolis 2.6%, Jacarepaguá 1.4%; Magny-Cours is 1.1% long. A
  gap of that size means a different layout, or a corner cut: find out which.
- Height is one number: from a Formula 1 article for the start line, else from
  official sites, Wikipedia or **the nearest city**. Do not use it for ground level.
  Kyalami's 1,753 m is near Johannesburg's height, well above the track's; Bahrain's
  figure is below sea level, which a terrain model does not show.
- **Direction is not always the racing direction.** By the lie of the points, Marina
  Bay runs clockwise and Paul Ricard anti-clockwise; both are raced the other way.
  Baku had the same fault until a user turned it round in July 2025. Test every
  file before animating cars or numbering corners.
- A figure-of-eight has no such direction: follow known corners instead.
- The first point is not documented as the start line. Find the line elsewhere.

## Good for, bad for

| Good | Bad |
|---|---|
| World or country map, calendar, icon, poster | Edges, width, kerbs, run-off, pit lane |
| Finding the right area to ask better sources for | Placing anything on the ground unchecked |
| A first look at shape and rough length | Height, slope, camber |
| A starting line to correct over a photograph | Which layout ran in a past season |
| Comparing the outline of circuits side by side | Lap time, radius of a corner, overtaking |

For those take the circuit's or country's survey, aerial photographs, OpenStreetMap
with its own check, or a published track database with widths.
Agreement with OpenStreetMap is weak evidence of accuracy: he uses it too.

## The check

```
python3 plugins/open-data/skills/bacinger-outlines/scripts/check_outline.py FILE.geojson [--direction cw|ccw] [--length METRES]
```

For every line in the file: points, closed or not, length on the ellipsoid
against the stated one, direction of travel, crossings, longest side, repeated
points, and longitude and latitude exchanged. Give the racing direction and the
length of the layout you want from a source on the circuit. No network, no
libraries. `test_check_outline.py` beside it holds the trial on made-up
shapes with known answers.

Then look: lay the line over an aerial photograph and walk the corners. The
script cannot see a wrong layout of the right length.

## Licence and credit

MIT, © Tomislav Bacinger: use, change and sell, but **keep his notice** in
copies. Credit: "Circuit outlines: Tomislav Bacinger, f1-circuits (MIT)". He states
that the data is unofficial; Formula 1's names and marks are not covered. As
streets were drawn with OpenStreetMap data, for a published map add
"© OpenStreetMap contributors" to be safe. **(our advice, not his)**
