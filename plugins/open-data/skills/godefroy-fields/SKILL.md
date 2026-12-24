---
name: godefroy-fields
description: What each OpenF1 data set and field really means and how it is made - location, car_data, laps, segments, intervals, position, overtakes, pit, stints, race_control, session_result, starting_grid, championship, weather, team_radio - with units, gaps and known traps. Use when reading, joining or explaining OpenF1 rows, lining up positions with speed and laps, or replaying a lap.
---

# What the fields mean

From the OpenF1 documents, code and replies, read 23 December 2026; sources in
`docs/open-data/godefroy.md`.

## Where rows come from

1. **F1's live timing feed**, passed on nearly as sent: location, car data, race
   control, weather, gaps, radio.
2. **The same feed, put together by OpenF1:** laps, stints, positions, pit
   stops, overtakes. More can go wrong here, and more gets repaired later.
3. **The official Formula 1 website**, read after the session: `session_result`,
   `starting_grid`. So these can disagree with 1 and 2 after a penalty.

## Telemetry

| | |
|---|---|
| `location` x, y, z | tenths of a metre, as FastF1's documents say of the same feed; OpenF1's own give no unit. The zero point is arbitrary. **No sideways truth:** the documents say it lacks where across the track a car is. Good for progress round the lap |
| `speed` | km/h, whole numbers |
| `rpm`, `n_gear` | gear 0 is neutral |
| `throttle` | per cent |
| `brake` | 100 pressed, 0 not. Never a pressure |
| `drs` | 10, 12, 14 open; 8 may open in the zone; 0, 1 shut; the rest unknown even to the documents. Check what it means before using it for 2026 cars |

About 3.7 rows a second: at 300 km/h a car goes 22 m between rows. A braking
point read from them is good to some 20 m, no better.

**The streams are not in step.** Location, car data and laps are independent at
the source; that is why he has not put a lap number on car data. To join: use the
clock, interpolate one stream to the other's times, find the delay with `pair`
(`godefroy-ask`), and mark joined values as worked out. Never join by row number.

## Laps

- `lap_duration` and sectors come from official timing. A missing lap time may have
  been summed from the three sectors.
- `date_start` is **when the message came**, so approximate, as
  the documents say. For the length of a lap use `lap_duration`, never two starts.
- **Lap 1 of a race** starts from the grid. Its time was left empty on purpose in
  early versions; now it is worked out from the race start and the start of lap 2.
  Do not compare it with other laps.
- `is_pit_out_lap` true: leave out of pace work. The lap **into** the pits has no
  flag; find it from `pit`.
- `i1_speed`, `i2_speed`, `st_speed` are read at fixed points, and need not match
  the highest `car_data` speed, which has only 3.7 looks a second.
- `segments_sector_*`: 2048 yellow, 2049 green, 2051 purple, 2064 pit lane, 0 none.
  Not for races, and they do not always match television.
- A lap struck out later for track limits may still look valid (an open question in
  the tracker): look for the message in `race_control`.

## Race order and gaps

- `position` holds **changes only**. Carry the last one forward. A car that never
  changed place may, by a known fault, have no row at all: use the grid.
- `intervals`: about every 4 seconds, races only. Seconds as a number, or text such
  as `+1 LAP`; null for the leader. Test the type before adding.
- `overtakes`: any swap of places, pit stops and penalties included, and maybe not
  all of them. For a real pass, check that neither car was in the pits.

## Pits and tyres

- `lane_duration` is time in the pit lane; `stop_duration` is standing still. The
  second exists from the 2024 United States race, and since 2026 comes hours after
  the session. `pit_duration` is the old name of the first and is to go after 2026.
- `stints`: starts were reported one lap early at Melbourne, Montreal and Monaco
  2026, and `tyre_age_at_start` was corrected and all stints reloaded in October
  2026. An older copy differs.
- `compound` is soft, medium, hard: relative names. The maker's C-number is not given.

## Control, weather, radio, standings

- `race_control`: flags, safety car, notices, session started and finished. The
  `date_end` of a session is only the timetable: use the chequered flag. A red
  flag stops cars, so laps around it are not pace.
- `weather`: once a minute.
- `team_radio` was always a selection, and since 2026 is mostly absent. Never read
  silence as "nothing was said".
- Championship tables are in beta and change during a race. After penalties,
  prefer the official result.
- `country_code` of drivers is to be dropped after 2026.
