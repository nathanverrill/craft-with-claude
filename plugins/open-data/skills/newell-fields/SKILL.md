---
name: newell-fields
description: What Formula One results data holds by year and what each field means - coverage of results, grids, qualifying, laps, pit stops, fastest laps and sprints, then position and positionText, grid and pit lane starts, points, status, times, car numbers, constructor names, circuit ids and coordinates. Use before counting, joining or charting Ergast or Jolpica-F1 data, or when a value looks wrong.
research: docs/open-data/newell.md
---

# What is held, and what it means

## Years covered

| Data | From | Mind |
|---|---|---|
| Race results, grid | 1950 | Indianapolis 500 counts in 1950 to 1960 |
| Qualifying | 1994, whole from 2003 | 1996 to 2002 is patchy; 2001 has one race |
| Race lap times | 1996 | None before; 1996 to 2010 came from one contributor |
| Fastest lap per driver | 2004 | A few races of 1958 and 1959 besides |
| Pit stops | 2011 | |
| Sprint results | 2021 | |
| Session start times | 2005 race, 2022 others | UTC |
| Practice, all qualifying laps | 2025, 2023 | In the dump or the newer addresses |
| Scheduled race laps | 1950 | Reliable from 2000, best effort before |

Not held: safety cars, tyres, weather, sector times, track length, corner count. The
two makers say why: no source they could trust, or none a machine could read.

An empty list means "not held" or "not yet in". It never means "none happened".

## Position

- `position`: a whole number for everyone, used for ordering.
- `positionText`: the real outcome. A number is classified; R retired, D
  disqualified, E excluded, W withdrawn, F failed to qualify. Ergast had N, not
  classified; Jolpica gives R.
- A car can retire and still be classified, having covered enough distance.
- **Shared drives**: until the 1960s drivers could take over a team mate's car. Each
  gets a row with the same position, and one driver may have two rows in a race.
  So the first three rows are not the podium, rows are not cars, and a
  key of race and driver is not unique. The 1956 Argentine winners are two rows.

## Grid

- Starting place after penalties, so often not the qualifying position. A gap left on
  the grid stays empty: the others do not move up.
- Ergast wrote `0` for a start from the pit lane. Jolpica numbers those cars on at
  the back, so grid 20 may be a pit lane start. From 2024 on, the dump and the newer
  addresses have a separate mark for it; the old-form address does not.

## Points

- As scored in that race under that year's rules, with fractions: a race cut short
  can pay half, shared drives and shared fastest laps split points. Keep decimals.
- **The sum of a driver's points is not his championship total** before 1991: only
  the best few results counted. Use the standings.
- Double points were paid once, at the last race of 2014. Sprint points stand in
  their own table.
- Standings after a round are totals so far. For a season, take the last round.

## Status

- Old seasons have more than a hundred different words: "Engine", "Gearbox",
  "Spun off", "+2 Laps". Not one system: Jolpica's maintainer calls them
  inconsistent and gives "Brakes" as one that could mean retired or never started.
- From 2025 only Finished, Lapped, Retired, Disqualified and the like. The FIA's
  documents say no more, so accidents and failures are not told apart.
- So a chart of causes of retirement must end with 2024, at the latest.

## Times

- Race time: the winner's is full ("1:27:36.635"), the others' a gap ("+24.400").
  Use `millis` for sums. Lapped cars have none.
- Lap time is text "1:43.762". Dates and times are UTC.
- `duration` of a pit stop is **time in the pit lane**, not the time standing still:
  about 20 s and more. A red flag gives one of many minutes ("40:55.302"). Drop these
  before an average.
- Average speed of the fastest lap is there from 2004 to 2024.

## Names and numbers

- Use ids (`max_verstappen`, `red_bull`), never names, to join.
- `permanentNumber` belongs to the driver now; `number` in a result is the one on
  that day. They differ for a champion with 1, before 2014, or after a change.
- A constructor is the maker of the car, with the engine in the name for some old
  ones ("Cooper-Climax", "Lotus-Ford") and not for others. There is no engine
  field. One team can have several ids through its life, and one name can cover
  different companies. Decide your own grouping and say so.
- Before the first race of a season drivers and teams cannot be joined in the old
  form: the link is made by a result.

## Circuits

- One id for one venue. **Layouts are not told apart**: `nurburgring` covers races
  from 1951 to 2020, on the mountain course and on the short one. Newell said the
  database had no way to hold a circuit that changes.
- Latitude and longitude are one point somewhere on the venue, about four decimals.
  Good for a pin on a world map. Not a start line.
- Altitude is one whole number of metres in the tables and the dump, not in the
  web reply. No length.
