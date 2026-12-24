---
name: inspector-measure
description: How to get each number from a racing circuit built in blocks, or from its plan, grid or track model, and what error is visible at that block size - lap length, width, heights, slopes, corners, kerbs, buildings, surfaces - with a script that turns a circuit's facts into a checklist with tolerances and turns measured values into a verdict table. Use when a built circuit is measured or its measurements are judged.
research: docs/circuit-survey/circuit-inspector.md
---

# Measuring a built circuit

## The script

Standard library only. It reads files and changes no build.

```sh
S=<this skill's folder>/scripts/inspect_circuit.py
python3 $S checklist <facts.json> --scale 1.0 --out check.json   # metres a block
python3 $S track <track_model.json or track.json> --scale 1.0    # length, direction, width, heights
python3 $S sample 5412 30 --seed 7                               # stations to visit
python3 $S agree pairs.csv                                       # columns built,reference
python3 $S report check.json measured.json                       # the table; --all for every row
```

- **Read every item it proposes.** It picks figures out of prose and gets some
  wrong. `confirm` marks likely history, plans and other layouts. Set each to
  `use` or `skip`, and correct the figure, meaning or tolerance in the file.
  Then work through `left_out`: every fact that gave no item. `by eye` ones
  (colours, roofs, surfaces, names, sides, order) are often where the faults
  are. At Spa a stand's missing roof was found this way, not by a number.
- `measured.json` is a list of `{"item", "value", "u", "how", "where"}`, or
  `{"item", "not_checkable": "why"}`. `u` is how far your own measurement may
  be out. Add `"same_source": true` where the build used the fact's source.
- **Verdicts:** `pass` only if the value and its error lie inside the
  tolerance; `fail` only if both lie outside; `unclear` between. `inferred` and
  `disputed` facts give `differs, fact not firm`, never `fail`.
- `track` uses one scale for length and height. For a model whose heights are
  scaled differently, correct them yourself. `track.json` heights (`y_m`) are
  already metres and are left alone.

## With no track model

`track` reads a stored model; some circuits have only grids or a plan.

1. Take the centre line from the plan's own line or lap file. Failing that,
   mark every road-surface column in the grids and thin the band to its middle.
2. At 30 stations (`sample`), step outwards square to the line until the edge
   line or another surface. That is the width; note which edge you met.
3. Heights are the top road block at each station. Smooth over 20 m or more
   before any slope.
4. For a roof, count seat columns with a solid block above. For a surface,
   count block kinds inside the area and compare with a dated photograph.

Sizes read from the plan show what was meant, not what stands. Say which you used.

## What a block can show

With a block of `s` metres, an edge lands up to `s`/2 from its true place, so
a width or a length between two edges can be out by `s` with no mistake made.
Below that there is no fault to find. The tolerance in the script is this,
plus the rounding in the published figure. Except for the edge rule, these are
**working values** chosen here: change them for the purpose.

| What | How | Tolerance at 1 m a block |
|---|---|---|
| Lap length | centre line between the edges, every 1 or 2 m, round to the control line | 0.5% (about 25 m) |
| Track width | square to the centre line, white line to white line | 1 m |
| Height range | highest less lowest road, height rule undone | 2 m |
| Slope | over 100 m; one block in 100 m is 1% | 1 percentage point |
| Straight | say which ends: apex to apex, or full throttle | 2%, at least 10 m |
| Corner radius | circle through the middle half of the corner | 15%, at least 3 m |
| Building | longest outside walls; ground to main roof | 2%, at least 2 m; height 1 m |
| Kerb width | count across | 1 m; under 2 blocks, not checkable |
| Counts, direction | count; follow the start arrows | none |

At half a metre a block most of these halve. A 1.6 m kerb is then checkable.

## Traps

- **Do not measure block to block.** Counting blocks along a diagonal edge
  overstates its length by up to 41% if steps are counted, and understates it
  if columns are. Use the centre line's coordinates.
- **3D length from whole-block heights is too long:** every step adds a small
  climb. At Bahrain it added 7 m. Use the flat length unless heights are smooth.
- **Width needs white lines.** With no painted edge you measure wall to wall
  or a search limit. Read how a model found its edges before quoting a width.
  In this project's `track_model.json` see `painted_edges`; a width of exactly
  20 m is the search's limit, not a finding.
- **Bends are not numbered corners.** A script finds 26 bends at Baku; the
  circuit numbers 20. Count on the plan.
- **The start line may split a straight** in a model that begins there.
- **Heights:** relief may be true while the whole circuit is moved up or down.
  Compare differences first, then the rule. Coarse terrain data can be off by
  more than the tolerance: a build faithful to it still differs from survey.
- **A shift hides or invents errors.** Lay the lap over the real line without
  moving it. If you then remove a shift, give both results.
- **A mean hides a bad place.** Give median, 95th percentile and worst, and
  say where the worst is.

## Reading blocks

- `python3 -m bridge column X Z [X Z ...]` lists what stands in a column, top
  down. Set `--bottom` and `--top` for deep or tall places. It first asks the
  running server to save, so it does contact it: get leave.
- `bridge cube --at X Y Z --size W H D --offline` writes a box as a grid; count
  in the file, not by eye. `bridge compare FILE --offline` shows where the
  world differs from what was meant.
- With `--offline` those two read the last save and send nothing. Say when the
  save was made.
- Surfaces: at each sampled station write what is built and what the dated
  photograph shows, then run `agree`. It gives, for each surface, the share of
  what was built that is right and the share of what is really there that was
  built. These are shares of the samples; with a sample taken by class, weight
  each class by its area before quoting one figure for the circuit.
