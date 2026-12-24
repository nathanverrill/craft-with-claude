---
name: godefroy-ask
description: Gets Formula 1 data from OpenF1 with few, small, polite requests, and checks the saved copy - finding the meeting and session keys, filters, time windows, limits, caching, empty and error replies, live against historical data. Use when anything is to be fetched from api.openf1.org or when saved OpenF1 files must be checked for gaps, missing laps or a delay between positions and speeds. Carries a tested script.
---

# Asking OpenF1

Facts from Bruno Godefroy's site, documents, code and replies, read 23 December
2026. Sources: the research page `docs/open-data/godefroy.md`.

## What it costs

| | Free | Sponsor (paid) |
|---|---|---|
| Seasons | 2023 onwards | same, and live sessions |
| Limit | 3 requests a second **and** 30 a minute | 6 a second, 60 a minute |
| Login | none | a token that lasts an hour |

- 30 a minute is the one that bites: leave 2 seconds or more between requests.
- Use a plain User-Agent with no personal details. On `429`, wait and slow down.
- **Save every reply** and never ask twice for a finished session, unless the
  copy is found faulty: he often repairs and reloads old sessions, so an old
  copy can hold a fault the service no longer has. Note the date fetched.

## The order

1. **Session:** `sessions?year=2025&circuit_short_name=Monza&session_name=Race`.
   Keep `session_key` and `meeting_key`. They are F1's own numbers, with no pattern.
2. **Drivers:** `drivers?session_key=...` gives number, name, team and colour for
   that session. Numbers change hands: never carry them from another year.
3. **Laps:** `laps?session_key=...` once for everyone. Choose laps here.
4. **Windows:** positions and car data only for the chosen driver and time:

```
location?session_key=K&driver_number=N&date>=START&date<=END
car_data?session_key=K&driver_number=N&date>=START&date<=END
```

START is the lap's `date_start`; END adds `lap_duration`. Take 2 seconds more at
each end and trim after, since the start is approximate.

One lap is about 300 rows of each. A whole race of positions for one car is
tens of thousands; for all cars it is refused as too much at once.

## Filters

- Any field that is not a list: `=`, `>=`, `<=`, `>`, `<`. The same field given
  twice means either: `driver_number=4&driver_number=81`.
- Write `>` as `%3E`, `<` as `%3C`, and `+` in a time zone as `%2B`, if your tool
  does not. Many "it returns nothing" reports were this.
- `limit` is not a parameter, and the error it gives misleads (his reply). Expect
  the same of `sort` and `page`: the documents name none.
- `session_key=latest` moves. Do not use it in anything to be repeated.
- `csv=true` gives a table for a spreadsheet.

## Reading the reply

- Rows come as a list. **An object with `detail` is not data.** "No results
  found" arrives as a 404: the question had no rows, or was put wrongly.
- Reasons for an honest empty reply: gaps and overtakes exist only for races;
  the starting grid hangs on the **qualifying** session's key; standings hang on
  race sessions; team radio has nearly stopped since 2026.
- Times are UTC. A television picture runs seconds behind them.

## Check the copy

```sh
S=<this skill's folder>/scripts/check_openf1.py
python3 $S laps laps.json                 # missing laps, null starts, sector sums
python3 $S stream location.json car.json  # rate, longest gap, repeats, no position
python3 $S pair location.json car.json    # same car and lap: units and delay
```

Look closer, or ask again once, when (working limits of ours, not his):

- rows come at well under the documented 3.7 a second, or a gap inside a lap lasts
  over a second and a half;
- any lap is missing, or its three sectors do not add up to its time;
- two lap starts and the lap time between them disagree by more than 0.3 s;
- positions do not come out near 10 units a metre against the car's own speed;
- `pair` leaves more than some 10 m over, or says its answer is at the end of its
  search. It needs a lap with real braking.

If a second copy is no better, use another source.

Never fill a gap in silence. Mark filled rows, or leave them out.
