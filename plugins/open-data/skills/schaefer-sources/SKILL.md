---
name: schaefer-sources
description: Where FastF1's data comes from, which seasons each kind covers, what needs a Formula 1 login since October 2026, how loading, caching and request limits work, and who owns the data. Use before writing or running FastF1 code, when a session will not load, when a 401, 403 or rate limit error appears, when choosing between FastF1 and another source, or before sharing FastF1 data.
research: docs/open-data/schaefer.md
---

# Sources, access and manners

As of FastF1 3.10.0 (28 November 2026). Check the installed version's documents.

## Four sources behind one package

| Source | Gives | Seasons | Login |
|---|---|---|---|
| Formula 1 live timing archive | laps, sectors, tyres, car and position data, weather, flags, race control | 2018 on | **yes, since October 2026** |
| Jolpica (follows Ergast) | results, standings, lap 1 times for races | 1950 on, by kind | no |
| MultiViewer | corner numbers, marshal lights and sectors, map rotation | by circuit and year | none of its own, but see below |
| FastF1's own schedule | events and session times | 2018 on; test events 2020 on | no |

- Before 2018 there is no lap telemetry at all. The schedule then comes from
  Jolpica, and session times other than the race's are assumed.
- FastF1 mixes sources and repairs: it lines up lap times between cars, works out
  a missing sector, marks deleted laps from race control, fills repeated speed
  trap values. So its tables are not the feed as sent, and leaving parts out of
  `load()` can switch repairs off.
- `get_circuit_info()` starts from the loaded session, so in practice it needs the
  live timing too. Distances for corners need telemetry as well.

## The login

- Since mid-October 2026 the archive answers only to an F1TV Access account or
  higher, **for old seasons too**. Versions before 3.9.0 cannot load it at all.
- 3.9.0 and later sign in by password (environment variables or a prompt) or through a
  browser add-on. The token lasts about four days and is kept on the computer.
  The person does this, never an agent.
- Formula 1 also blocks data centre addresses: cloud notebooks and build servers
  may get a 403 with a good login. The maintainer cannot change that. Load at home,
  once, and work from the cache.
- Saved caches remain readable, but `Cache.offline_mode` still depends on having
  loaded that session before.

## Loading well

1. Name year, event and session exactly. Names are matched loosely; a warning or
   `FuzzyMatchError` means look again. Print the event found.
2. `session.load()` with everything gives the best repair. Leave `telemetry` out for
   lap work: it is by far the largest part. Keep `messages` on, or deleted laps are unknown.
3. Load each session once, in a loop that can stop and go on, and save what you need.
   A session is some 50 to 100 MB.
4. Data usually appears 30 to 120 minutes after a session.
5. Read the warnings. They name cars with incomplete data and laps that failed.

**Cache.** Two layers: replies as received (refreshed after about 12 hours) and
parsed tables. Set a lasting place with `Cache.configure(cache_dir=...)`; the older
`enable_cache` is deprecated. Never switch it off. A changed parser version
makes the second layer anew.

**Limits built in.** Four requests a second to any service; 200 an hour to
Jolpica; 500 an hour to anything else. Short waits are made for you; the hourly
limit raises `RateLimitExceededError`. His note in the code asks people to mend
their program and not the limit, since whole projects have been blocked before.

## When it fails

| Sign | Likely | Do |
|---|---|---|
| 401, or every session empty | old version, or no login | version 3.9.0 or later; the person signs in |
| 403 on a server, fine at home | blocked address | load at home |
| `None of ['Date']` when merging | one stream missing | `get_car_data()` alone; position is gone |
| One car wrong | feed or parser | compare with F1's app; look at the tracker |
| Positions stop for all | the feed itself (Monaco 2026 race) | nothing brings them back |
| Rate limit | uncached loop | wait, cache, ask less |

**Live.** The recorder saves the stream for loading later; it does not serve live
displays. It needs the login, may drop after two hours, and a recording must
not share a cache folder with archive data of the same session.

## Sharing and credit

- The **code** is MIT. The **data** is not FastF1's to license: Formula 1's terms
  apply. The maintainer treats bulk redistribution as not allowed, and has declined
  to host old data for that reason. He gives no legal advice, nor do you.
- Formula 1's terms were changed in 2025 against data mining and the training of
  AI. For any commercial, training or public data use: a person reads the terms.
- Safer to share: the method, a chart, a few figures, code that loads its own data.
- Credit line: "Timing: Formula 1 live timing, loaded with FastF1 <version>
  (Philipp Schaefer and contributors), unofficial." Add Jolpica for results and
  MultiViewer for corners.

## Another source instead

- Results and standings only: Jolpica directly. No login.
- Seasons from 2023 as plain rows: OpenF1. It reads the same feed, so it is **not a
  second opinion**, and its licence differs.
- Lap times to settle an argument: the FIA's timing documents.
- Where the track lies: a survey or map, never this.
