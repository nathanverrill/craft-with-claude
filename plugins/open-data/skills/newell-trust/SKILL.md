---
name: newell-trust
description: Judging Formula One results data - how the Ergast record was compiled and where Jolpica-F1 now takes it from, known kinds of error, checks against the FIA's documents, what results prove about a circuit or season, and licence and credit for each project. Use before publishing a figure, record or ranking, when two sources disagree, or when race data is offered as evidence about a track.
research: docs/open-data/newell.md
---

# How far to trust it

## Where each part came from

| Part | Source, by the makers' account | Weight |
|---|---|---|
| Older seasons | Wikipedia, contributors, bulk import | Good, with scattered slips |
| Ergast's own years | Public sources, checked by hand on entry | Better |
| 2025 on | FIA PDF documents, read by a program | Official figures; the reading can fail |
| Status before 2025 | Collected words | Weak on cause |

Newell promised no accuracy and said so in his terms. He said the bulk
of the historical data was imported by program and had faults, while recent years
were checked as they were entered. Jolpica began as a copy of Ergast's data, so
**the two agreeing on an old race proves nothing**. So does Wikipedia agreeing, for
a figure that may have come from it.

## Kinds of error seen

- Rows moved to the wrong driver: two team mates' laps exchanged for several races
  of 2001 (repaired in December 2026); a lap or three after a man had retired.
- One car's constructor wrong in a few races of the 1960s, reported by a user.
- Names, nationalities, car numbers, codes and spaces at the end of an id. Session times that were
  not updated.
- Points rules: "best eleven" was not applied after 1981 until a user noticed.
- A race's data incomplete for hours or days after an import failed.
- Penalties given later, or a result changed on appeal, arrive late.

Check by structure first: laps in `laps` against laps in `results`; one position per
lap; points by rule; standings against the sum. Then look at the issue tracker, then
at the FIA's document for that race. Before the FIA's documents went online use a
published yearbook or a contemporary report.

## What results can prove

**About a season**: who entered, started, finished and scored, in the terms of its
stewards. Before giving a record ("most wins", "first since") say whether the
Indianapolis 500, shared wins, sprints and cancelled races count.

**About a circuit**:

- That a championship race was held there, in which year, how many laps, and how
  fast the best laps were.
- *Perhaps* that the layout changed: a jump in lap time or in the number of laps
  between two years. A new rule, rain or tyres do that too. Look for the cause in a
  source on the circuit.
- An average speed and a lap time multiply to a length: `km/h x seconds / 3600`. That
  returns the length somebody used for the speed, not a measurement. It is
  useful to tell which length a year was run on. **(our own method)**
- Laps times length is not the race distance to the metre: start and finish
  line may lie apart.

**Not**: the shape, the width, the position, the height, the direction, the number of
corners, where the pit lane runs, or how hard passing is. Few changes of
place between lap ends does not say that nobody tried.

**About a driver**: a result is car, team, weather and luck together. A lone figure is
no judgement. Say what was compared and how many races it rests on.

## Licence and credit

| | Data | Code | Credit |
|---|---|---|---|
| Ergast, by Chris Newell | CC BY-NC-SA 3.0 | Apache 2.0 | "Ergast", linked to http://ergast.com/mrd |
| Jolpica-F1, by its volunteers | CC BY-NC-SA 4.0 | Apache 2.0 | "Data provided by Jolpica API", linked to github.com/jolpica/jolpica-f1 |

- Newell called credit optional; the licence he chose asks for it. Give it.
- Jolpica's terms forbid resale, and its maintainer allows a kept copy inside a
  non-commercial project as long as the data is not passed on. Results you work
  out: credit them in the same line. For anything paid for, write to them first.
- Neither has a tie to the FIA or Formula 1. Names and logos are not theirs to give.
- Credit people by the names they use in public: Chris Newell for Ergast; for
  Jolpica the maintainer `jolpica`, `harningle`, who wrote the reader of FIA
  documents, and `chrisfree`, with the others in its contributor list.

## Use something else for

Car data, tyres, weather, sectors: a timing service (from 2018 or 2023). Safety cars
and incidents: race control messages or the FIA's documents. Layouts and lengths by
year: the circuit's own history. Another open
record of old races to compare with: f1db, which Jolpica says it is independent of.
