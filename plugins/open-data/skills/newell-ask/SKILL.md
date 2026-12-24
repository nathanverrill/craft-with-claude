---
name: newell-ask
description: Asking for Formula One results politely - Jolpica-F1 addresses in the old Ergast form, filters, paging, limits, the required user agent, database dumps, and a script that checks saved replies are complete. Use when fetching or planning to fetch results, qualifying, laps, pit stops or standings, when old ergast.com code must be moved, on a 429, 403 or empty reply, or when saved result files must be checked.
research: docs/open-data/newell.md
---

# Ask once, keep the answer

Ergast ended with the 2024 season. Its place is taken by Jolpica-F1:
`https://api.jolpi.ca/ergast/f1/...` takes the same paths and answers in JSON. Read
the project's [documents](https://github.com/jolpica/jolpica-f1/tree/main/docs)
before relying on a number below; they were read on 23 December 2026.

## Request or dump

| Need | Take |
|---|---|
| One race, one driver's season | One or two requests |
| A race's laps | One paged set (often 1,000 rows or more, so ten pages and up) |
| Many seasons, statistics, anything historical | A database dump, once |
| The newest race on top of a dump | The dump, then requests for that race |

The maintainers strongly prefer a dump to page-by-page collection.
`https://api.jolpi.ca/data/dumps/download/` lists the CSV and SQL files with their
hash and date. The free one is 14 days behind, needs no login and is for
non-commercial use. The newest one needs a key and a paid tier. Address columns by
name: their order may change. Number codes (status, points rules) are explained
only in the project's model source.

## Addresses

- `/{season}/{round}/results/`, `qualifying`, `sprint`, `laps`, `pitstops`;
  `/{season}/races/`; `/{season}/driverstandings/`, `constructorstandings`;
  `/circuits/`, `/drivers/`, `/constructors/`, `/seasons/`, `/status/`.
- Filters go in front: `/2024/drivers/hamilton/results/`,
  `/2008/drivers/alonso/results/2/`. The last word decides what comes back.
- `laps` and `pitstops` need season and round. Standings need a season.
- `current`, `last` and `next` move when a race's results arrive, not at midnight.
  Never store a file under such a name: write down the season and round it held.
- End with `/` or `.json`. Options (`?limit=`) come after that.
- Of two filters of the same kind only the last counts (Ergast refused them).
- Laps of sprint races are not in the old-form address; a newer, still changing
  "alpha" address has them.

## Paging: the commonest mistake

- Default 30 rows, at most 100. Ask for 1,000 and you get 100, without a warning.
  Old code written for 1,000 loses data silently.
- `limit` counts **rows, not races**. A page of results ends in mid-race; the next
  goes on with the same race. In `laps`, one row is one driver's one lap. Join on
  season, round and lap before counting.
- `total` in the reply is the truth. Stop when `offset + limit` reaches it.

## Manners

- 4 requests a second and 500 an hour without a key; the project says this will go
  down. On a 429, wait as long as `Retry-After` says. Refusals can also come
  without that header: then stop and come back much later.
- A user agent of your own is required, `AppName/1.0`. Default ones such as those of
  Python or Node may be blocked. Put no person's details in it.
- Do not poll for results. They aim for the Monday after the race, often sooner.
  One app asking on a timer took Newell's server down for hours in April 2024.
- An error page in HTML instead of JSON is a guard in front of the service, or an
  outage. Read the project's issues; do not try to look like something else.

## Check what was saved

```
python3 plugins/open-data/skills/newell-ask/scripts/check_results.py results*.json laps*.json
```

Give it one race or season as saved pages. It reports pages missing from the
total, rows held twice, laps after a driver's last completed lap, laps missing, two
cars on one lap position, and shared finishing positions. A fault is
a place to look, not a proof. It uses no network. `scripts/test_check_results.py`
holds the trial on made-up races.

## Old code

Swap the host; ask for JSON, as there is no XML; page by 100; accept that grid 0 is
gone (`newell-fields`); from 2025 expect five plain status words. Sprint qualifying
sessions, which Ergast labelled second practice, now have their own names. The old
CSV tables and the new dump have different columns: do not mix them.
