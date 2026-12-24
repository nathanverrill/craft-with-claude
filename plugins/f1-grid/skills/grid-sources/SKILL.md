---
name: grid-sources
description: Name the sources of what was said or made about Formula 1 drivers and teams. Use when work follows the driver and team reference agents, when a claim must be traced to the interview, article or video minute it came from, or when a credits list is needed for such work.
research: docs/grid/README.md
---

# Naming the sources behind drivers and teams

Each driver's and team's facts are in this plugin's `data/<slug>.json`. Every fact has an id, such as
`driving-2`, a mark for how sure it is, and its sources, each with its link, date and licence. A fact from a
video also gives the minute.

```
python3 <this skill's folder>/scripts/ref.py list
python3 <this skill's folder>/scripts/ref.py facts norris --topic driving
python3 <this skill's folder>/scripts/ref.py cite norris driving-1 setup-2 --format credits
python3 <this skill's folder>/scripts/ref.py ledger ledger.json
```

## How sure a fact is

| Mark | Means |
|---|---|
| `firm` | the person or team says it about themselves, or two publishers agree |
| `single` | one other source |
| `disputed` | sources disagree: give each side and who holds it |
| `inferred` | a reading of the facts, not a report |

`firm` is not the same as measured. A driver's account of their own driving is firm as what they say; the lap
data may show something else, and the fact says so where it is known.

## Keep a ledger while making, not after

One line for each part, with the facts it follows and what was your own choice:

```json
{"subject": "norris", "parts": [
  {"part": "How he takes the slow corner", "facts": ["driving-1"]},
  {"part": "The line through the last chicane", "facts": [], "own": "worked out from his general style"}]}
```

- `ledger` refuses a part with neither a fact nor a stated choice, and a fact that does not exist. It cannot
  tell whether a fact fits: read it and check.
- Put ideas from an interview in your own words, with the video and minute. The words belong to whoever made it.
- Contracts, posts, results and car behaviour change. Give the date with the fact, and look for something newer
  when the answer matters.

## Changing a fact

Edit the data file with the new source and the day it was read, then run `check` and `render`. The agent, the
reference skill and the page in `docs/grid/` are written from it and never edited by hand. Leave out private
life, health and rumour, including rumours that are only being denied.
