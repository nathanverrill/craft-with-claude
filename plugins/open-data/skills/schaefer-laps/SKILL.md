---
name: schaefer-laps
description: What FastF1's lap table really says and how to pick laps from it - lap and sector times, session times, accurate, deleted and made-up laps, personal bests, tyres and stints, track status codes, position, pit laps - with a script that checks a saved lap table, the finish line and lap distances against themselves. Use when choosing laps to compare, working out pace or stints, explaining a missing or odd lap, or checking saved timing data before building on it.
research: docs/open-data/schaefer.md
---

# Laps

## What to trust

| | Trust |
|---|---|
| `LapTime`, `Sector1..3Time` | full, to the millisecond, **where measured**. A missing one may have been worked out from the others |
| `Time`, `LapStartTime`, `Sector*SessionTime`, pit times | worked out by FastF1; no proof to the millisecond |
| `TrackStatus`, session status | the feed's own clock, not corrected |
| `Position` | worked out from the order of crossing the line; empty outside races and sprints |
| rows with `FastF1Generated` | made up with little in them, so that a lap that ended in retirement exists |

**Four clocks.** `LapTime` is a length. `Time` in the lap table is the **moment the
lap ended**, in session time. `SessionTime` starts well before the session does.
`Date` is UTC, a fixed shift from session time (`t0_date`, known only once
telemetry is loaded). In telemetry, `Time` starts at zero again with each slice.

**How laps are lined up.** The feed stamps a crossing when the message goes out,
later than it happened and by a varying amount. FastF1 moves the stamps so that the
end of one lap and the next differ by the lap time. In races it also uses the
gaps to the leader to line up cars. The whole can still be off by one shift
nobody can measure. In practice and qualifying, cars are not lined up with each other,
so do not read gaps between them from session times.

## "Accurate" is about joining, not about timing

`IsAccurate` says the start and end of a lap fit its neighbours. A lap that is
marked inaccurate can have a perfect lap time. To pass:

- no pit entry or exit, not made up by FastF1;
- status only green or yellow (`1`, `2`, `12`, `21`);
- lap time and all three sectors there, adding up within 3 ms;
- the lap before was not a safety car lap;
- its end less the last lap's end is its lap time, within 3 ms.

The safety car test in the code looks for a status of exactly `4`. A lap before
with a mixed status, such as `14`, does not trip it (read from the code). For
careful pace work drop the lap after any safety car or virtual safety car too.

## Choosing

- **Telemetry comparison:** `pick_accurate()`, then look at what was dropped.
- **Fastest counted lap:** `pick_fastest()`. It takes only personal bests, so
  deleted laps stay out. It gives `None` if there is none: test for that.
- **Any fastest lap:** `pick_fastest(only_by_time=True)`, and say it may not have counted.
- **Pace:** drop pit, safety car, red flag and first laps; `pick_quicklaps()` keeps
  those within 107% of the best **in what you gave it**. Then compare like tyres
  and like fuel. Give middle and spread, not one lap.
- **Deleted laps:** `Deleted` and its reason come from reading race control
  messages. Without messages it is unknown, not "no".
- **Qualifying parts:** `split_qualifying_sessions()`; a part may be `None`.
- Use the plural pickers (`pick_drivers`, `pick_laps`); the single ones are deprecated.

**Track status** is a **set**, not an order: `1267` says these happened during the
lap. 1 clear, 2 yellow, 4 safety car, 5 red, 6 virtual safety car, 7 virtual ending.
For when and where, use the session's `track_status` or `add_track_status()` on telemetry.

**Tyres.** `Compound` is soft, medium or hard for that weekend, not C1 to C5.
`TyreLife` includes laps from other sessions. The feed counts every trip through the pit
lane as a stint and sends corrections late; several versions mended wrong tyres. If a
stint matters, check it against another record.

**Lap 1.** The feed gives no time for it. In a Grand Prix it comes from Jolpica; in a
sprint it may be missing. Its start is assumed to be the session's start.

**Speed traps** `SpeedI1`, `SpeedI2`, `SpeedFL`, `SpeedST`: repeated values are left out by the
feed and filled forward since 3.8.0, so an older save has more holes.

## Check a saved copy

```sh
PY=<python with numpy>; S=<this skill's folder>/scripts/check_saved.py
$PY $S laps     laps.csv                               # who passes, why the rest fail
$PY $S line     laps.csv pos.csv --driver 16           # is the finish line in one place?
$PY $S distance laps.csv car.csv --driver 16 --length 3337
```

It needs no FastF1 and no network: CSV or JSON with FastF1's column names. Save
the raw streams (`session.pos_data`, `session.car_data`), not merged telemetry.

- `line` is his own test: a finish line cannot move. A spread of many metres means
  the clocks or the laps are wrong. It also tries clock shifts. He tried this and
  got a range too wide to settle on one; so will you, mostly. Laps of nearly equal
  pace cannot show a shift at all. Do not correct a clock with it.
- `distance` shows the error of adding up speed. A steady offset is a length or
  speed scale; a single odd lap is a hole or a pit visit.
- What counts as good depends on circuit and year. No figure from real sessions
  has been measured with this script yet.

## Faults people make

- Taking `Time` in the lap table for a lap time.
- Dropping every lap with `IsAccurate` false from a lap time chart.
- Adding lap times to get race order while lap 1 or a red flag is missing.
- Comparing drivers by driver number typed as a number: they are text.
- Reading a yellow lap as slow everywhere. The code does not say where.
