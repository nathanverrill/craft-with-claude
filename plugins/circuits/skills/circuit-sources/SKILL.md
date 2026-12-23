---
name: circuit-sources
description: Name the sources of what was made. Use when a real racing circuit is drawn, modelled or built from the circuit reference agents, when a part must be traced back to where its facts came from, or when a credits list is needed for such work.
research: docs/specialists/circuit-design.md
---

# Naming the sources of what is built

Each circuit's facts are in this plugin's `data/<slug>.json`. Every fact has an id, such as `kerbs-2`, a mark
for how sure it is, and the sources it came from, each with its link, date read, licence and credit.

```
python3 <this skill's folder>/scripts/circuit_ref.py list
python3 <this skill's folder>/scripts/circuit_ref.py facts monza --topic kerbs
python3 <this skill's folder>/scripts/circuit_ref.py cite monza kerbs-2 layout-1 --format credits
python3 <this skill's folder>/scripts/circuit_ref.py ledger ledger.json
```

## Keep a ledger while making, not after

Write one line for each part as it is made: the facts it follows, and what was your own choice.

```json
{"circuit": "monza", "parts": [
  {"part": "Main straight", "facts": ["layout-2", "surface-1"]},
  {"part": "Hedge by the paddock", "facts": [], "own": "position guessed from the map's outline"}]}
```

- A part with no fact must say what was chosen. `ledger` refuses it otherwise, and refuses a fact that does
  not exist. It cannot tell whether a fact fits the part: read the fact and check.
- Name a fact only if the part really follows it. A source list with things that were not used is wrong too.
- `disputed` and `inferred` facts keep that word wherever the source list is shown.
- `--format credits` gives the list to publish. Licences travel with it: a credit such as
  "© OpenStreetMap contributors" is a condition of using the data, not a courtesy.
- `cite ... --format args` gives each source as one short quoted string, for a tool that records a build's sources.

## Changing a fact

Edit the data file, with the new source, the day it was read and its licence. Then run `check` and `render`:
the agent, the reference skill and the page in `docs/circuits/` are written from it and never edited by hand.
