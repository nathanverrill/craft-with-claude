---
name: schaefer-telemetry
description: How to use FastF1's speed, throttle, brake, gear and position samples without spoiling them - two streams with two clocks, units, sample rates, merging and interpolation, the Source column, distance by adding up speed, comparing laps, corner markers and map rotation, and what positions can and cannot show. Use when slicing, joining, resampling, plotting or comparing telemetry, drawing a circuit from positions, moving a car along a track, or explaining why two laps do not line up.
research: docs/open-data/schaefer.md
---

# Telemetry

## Two streams

| | Car data | Position data |
|---|---|---|
| Get | `get_car_data()` | `get_pos_data()` |
| Holds | `Speed` km/h, `RPM`, `nGear`, `Throttle` %, `Brake` yes or no, `DRS` | `X`, `Y`, `Z`, `Status` |
| A sample | about each 240 ms | about each 220 ms |
| Travelled between, at 300 km/h | 20 m | 18 m |

- `X`, `Y`, `Z` are **tenths of a metre** from 2020 on. For 2018 and 2019 the code's
  notes promise no unit: find it from a known length.
- The zero point is unknown and is not a GPS place. He knows of no table of origins.
- `Throttle` 104 means no value. `Brake` is never a pressure. `DRS` is gone from the feed
  in 2026, and the code then writes 0: it does not mean "shut".
- Rows filled for a car with missing data are zeros. Speed 0 or place 0, 0 in the
  middle of a lap is a hole, not a stop.
- Speeds with the car in the garage occur, when the engine is run through the gears.

## What positions can show

He calls them normalised: every car is set on much the same line, close to a racing
line. So they show progress round the lap. They do **not** show a driver's line,
a run wide, the track's edge or width, or who was inside.

There is no reference line for the track in the data. People draw one from a single
good lap; that is a sketch, with equal scales on both axes, never a survey.

## His two rules

1. **Do not calculate on interpolated values.** More rows are not more data.
2. **Do not calculate on values got by adding up,** such as distance. Errors pile up,
   and one bad sample spoils all that follow.

Sometimes there is no other way. Then say so, and test the result.

**Order of work:**

1. Take each stream raw for the lap, with one more sample at each end
   (`pad=1, pad_side='both'`).
2. Do the calculation on that stream, on its own clock.
3. Merge the **results**: `merge_channels`.
4. Cut to the lap last: `slice_by_lap(lap, interpolate_edges=True)`.

`lap.telemetry` and `get_telemetry()` merge first. That is for pictures.

## Merging

- Default frequency `'original'` keeps the rows of both streams and fills each one's
  missing values. A whole number in Hz makes a new even clock on which nearly all
  is invented; it does not raise the measuring rate.
- Straight lines fill speed, revs and throttle; a curve fills X, Y, Z and distance; the last
  value is held for gear, brake and DRS. A curve can swing out over a hole.
- `Source` is `car`, `pos` or made up. A `car` row has true speed and a filled place;
  a `pos` row the other way about. Filter by it to get true values back. The
  documents call the third kind `interpolated`, the code writes `interpolation`: test for
  "not car and not pos".
- Never resample twice. Never merge two drivers.
- Files saved before 3.5.2 filled values by row and not by time: prefer newer.

## Distance

`add_distance()` multiplies each speed by the time since the last sample and adds up. So:

- one lap at a time, never a stint or race;
- two drivers' distances at the same corner differ, from error and from true path;
- for corner work, use the nearest **position** to a known point instead;
- if laps must share an axis, scale each to its own full length
  (`add_relative_distance`) and say so. That spreads the error, it does not remove it.

`utils.delta_time` was removed in 3.9.0 because its results were inaccurate. For the
time between two laps, use the sectors, which are exact. Draw a running gap only as an
illustration, and check that its end equals the difference of the lap times.

`add_driver_ahead()` finds the car physically ahead, lapped cars included; weak in
the pit lane and on the main straight. Not race order.

## How far out laps are

His own note in `load()`: expect about 10 m either way when laying one lap's telemetry
over another's. Causes: samples 200 ms apart, stamps that may be made by the server,
cars' clocks not in step. He tried to line telemetry up by finish line speed and
by place; neither gave one clear answer. So:

- a braking point "5 m later" on one lap is not a finding;
- look for the same difference over many laps, and larger than 10 to 20 m (our rule);
- a rolling average hides a short throttle lift, which one raw sample may show;
- in late 2025 a user showed sector ends some 30 m apart between qualifying and the
  race at Las Vegas 2024; no cause had been given when read. Compare within a session.

## Corners and rotation

- `get_circuit_info()`: corners, marshal lights, marshal sectors (X, Y, number,
  letter, angle) and `rotation` in degrees. From MultiViewer, **placed by hand**: he
  says good enough for drawing, not highly accurate.
- `Distance` there is taken from the nearest position sample on the fastest lap, so
  it is coarse by a sample. `Angle` is only where to put the label.
- `rotation` turns the picture to match the official map. Turn points, corners
  and label offsets by the same angle. It is not a bearing to north.

## Moving a car on a real map

Match the positions to the surveyed centre line by turn and shift, keep the scale
at a tenth of a metre, turn each sample into progress along that line, and move the
car by progress. Check at the finish line and two sectors. (Our practice, not his.)

## Report

Session, driver, laps; stream used and whether merged; samples in the part that matters;
the test done; the likely error in metres and seconds.
