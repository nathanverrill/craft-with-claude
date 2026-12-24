---
name: inspector-method
description: The order of work for inspecting a built or half-built racing circuit, or its plan or map layer - staying independent of the maker, fixing the layout and season, where to look and how many places, and the order from scale and lap shape down to dressing. Use when a circuit must be checked against reality before it is shown, released or built further.
research: docs/circuit-survey/circuit-inspector.md
---

# Inspecting a circuit

An inspection compares a thing with a stated standard. The real one starts
from papers: the FIA's inspector studies the circuit's dossier first, then goes
to see whether what is there matches it. Do the same.

## Before looking

1. **The object.** Circuit, layout, year or race, metres a block, finished
   parts. An approval covers only the layout inspected, so name it.
2. **The standard.** Make the checklist from the facts (`inspector-measure`)
   and settle tolerances now. A tolerance changed after seeing the result
   can pass anything. If one must change, show both results.
3. **The sources.** List what the build was made from. A check against the
   same source shows it was copied well, not that it is true: record it as
   `same_source`. The best check is something the maker never used: a timing
   trace held back, an official length, a dated photograph.
4. **The papers.** Is there a plan, a scale, a north, a start line, a height
   rule? A missing one is itself a finding.

## Order

Stop and report if 1, 2 or 3 fails. Later numbers would be wrong with them.

| | Check | Look for |
|---|---|---|
| 1 | Place and scale | two far points against their true distance, both ways; north; not mirrored |
| 2 | Lap | direction, length, closed, right layout, shape laid over the real line |
| 3 | Version | does everything belong to the same year? An old chicane beside a new stand is a fault |
| 4 | Corners | count and side in order, then angle, radius and place; names on the right corners |
| 5 | Width | least, median, greatest, and the start straight |
| 6 | Heights | highest and lowest place, range, the famous slopes, crossings over and under |
| 7 | Surfaces and kerbs | asphalt, gravel, grass, paint in the right places; kerb colours |
| 8 | Pits and grid | side, length, garages, entry and exit, pole side, grid direction, start line |
| 9 | Buildings and landmarks | present, right side of the track, size, height, shape |
| 10 | Barriers and dressing | fences, stands, boards, lights, trees; race-day things only if a race day is shown |

For a half-built circuit, check only what is called finished, and look
hardest at what the next stage will cover up. Street circuits are really
inspected this way, part by part as they go up, then as a whole at the end.

## Where to look

Do not choose places by eye: attractive places get inspected, and dull ones
hide the faults. Use three sets and report them apart.

- **Every one** of the few things that make the place: start, each numbered
  corner, each landmark, each bridge and tunnel.
- **A fair sample** for things found all round the lap (width, edge, surface,
  height). `inspect_circuit.py sample LENGTH 30` gives even stations from a
  random start. Take 30 or more for a claim about position; under 20, call it
  an indication. Points along one lap are not independent of one another: 30
  neighbours in one corner count as one look, not 30.
- **Suspicious places**, chosen because something looked odd: joins between
  tiles or builders, tunnel mouths, pit entry, the edge of the work. Never mix
  these into the sample's average.

If a thing is rare (gravel, painted run-off), sample it by class, some points
in each, or a random sample will miss it.

## Staying independent

- Measure before reading the maker's own check results.
- Judge what is there, not how hard it was or who made it.
- For a judgement no number settles ("does the kerb pattern match?"), have a
  second look done without sight of the first, then compare with `agree`.
  Give the agreement and kappa together. Kappa under 0.6 means the question
  is too vague: rewrite the question before blaming the build.
- One model asked twice is not two inspectors: it repeats its own mistakes.
  A second look should use other evidence or another method.
- Test yourself on long inspections: have a known fault put in a copy of the
  plan. If you miss it, say so in the report.
- Reinspect after repairs: the repaired item, and whatever is next to it.
