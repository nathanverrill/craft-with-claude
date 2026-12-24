# OpenF1 as its maker explains it: research on Bruno Godefroy's data service

> Craft with Claude · © 2026 Nathan Verrill · [github.com/nathanverrill/craft-with-claude](https://github.com/nathanverrill/craft-with-claude) · MIT License · Not affiliated with, endorsed by or supported by Anthropic, Microsoft or Mojang.

What the `godefroy` agent and its skills (`godefroy-ask`, `godefroy-fields`,
`godefroy-trust`) are built on. Read 23 December 2026. Not affiliated with or endorsed
by Bruno Godefroy, OpenF1 or Formula 1.

A code in bold is a source below. **[practice]** is general practice or our own rule, not his.

## Who made what

- Bruno Godefroy (GitHub `br-g`) made OpenF1 and runs it. The repository dates from
  September 2023; 147 of its counted commits are his. **[R]**
- Others improved it: Adriel Frederick (`adrielfrederick`: laps, stints, a tool that
  replays old sessions), Jeffrey Zhang (`JeffreyJPZ`: overtakes and much checking),
  `apach008`, `rjwhitmer`, `PrestonHager` and more. **[R] [D]**
- The timing itself is Formula 1's. The service is unofficial. **[D]** Circuit
  information it links to comes from MultiViewer. **[D]**

## How he works, from what he writes

- **Raw, not analysed.** He turned down charts, comparisons between seasons and other
  derived figures as outside its purpose. **[255] [241]**
- **Few, broad data sets.** He resists new narrow endpoints. **[504]**
- **Steady before new.** There is little room for new features. **[C]**
- **Look upstream first.** Replies say whether a fault is in the feed or in his
  processing: Monaco 2026 positions stopped at the source **[414]**; missing laps in
  Mexico City 2026 came from a gap at the change of a lap **[517]**.
- **Repair and reload.** Laps, stints and pit stops of old sessions have been worked
  out again several times. **[478] [483] [484]** Repairs of [517] were checked against
  the FIA's timing documents, and he says which values were inferred.

## What it holds

- 2023 onwards, free, no login; 3 requests a second and 30 a minute. Live data by
  subscription, 6 and 60. For learning, research and non-commercial use. **[S]**
- 18 kinds of data; fields as the documents define them. **[D]**
- Location: about 3.7 a second, approximate, no sideways placement, arbitrary zero. **[D]**
- Location, car data, lap times come from separate, unsynchronised streams. **[411]**
- The start of a lap is approximate. **[D] [236]** In the code it is the time of the
  message that raises the lap count. **[K]**
- Lap 1 of a race: once empty by design **[30]**; now inferred. **[K]**
- Overtakes include pit stops and penalties, and may be incomplete. **[D]**
- Results come from the official website. **[381] [407]** Starting grids hang on
  the qualifying session. **[525]**
- Initial positions sometimes go unrecorded. **[410]**
- Team radio is mostly missing since 2026. **[D] [392]**
- Too large a question is refused. **[190]** `<` and `>` may need encoding. **[232]**
- A session's `date_end` is the timetable's. **[211]**
- Television runs seconds behind. **[263]**

## The script

`plugins/open-data/skills/godefroy-ask/scripts/check_openf1.py` checks a saved reply
for gaps, repeats, missing laps and sectors that do not add up, and finds the unit
and delay between positions and speeds. Six tests, on made-up data with known answers
(ten units a metre; delays of 0, +0.4 and -0.3 s). It compares distances and not step
by step speeds, because the times of single positions jitter. The limits in
`godefroy-ask` are ours. **[practice]**

Position unit: OpenF1's documents give none. FastF1's documents state a tenth of a
metre for the same feed. **[F]**

## Not found, not tried

- No talk or interview by him was found, nor an account of how F1 finds car positions.
- No statement of accuracy for positions or speeds.
- The live service was not used; nothing was fetched from the data service for this page.
- Whether `drs` still carries meaning for 2026 cars.
- Discussions on GitHub were not read in full; replies on issues were.
- The agent has not yet been used on a real job.

## Sources

- **R** [Repository](https://github.com/br-g/openf1), its [readme](https://github.com/br-g/openf1/blob/main/README.md) and contributor list.
- **S** [openf1.org](https://openf1.org/): limits, price, purpose, licence (CC BY-NC-SA 4.0).
- **D** [Documents](https://openf1.org/docs/).
- **C** [Contributing guide](https://github.com/br-g/openf1/blob/main/CONTRIBUTING.md).
- **K** Code that makes each data set: [collections](https://github.com/br-g/openf1/tree/main/src/openf1/services/ingestor_livetiming/core/processing/collections); [query service](https://github.com/br-g/openf1/tree/main/src/openf1/services/query_api).
- **F** [FastF1, telemetry](https://docs.fastf1.dev/core.html): X, Y, Z in 1/10 m.
- Numbers are his replies on that issue or proposal: [30](https://github.com/br-g/openf1/issues/30), [190](https://github.com/br-g/openf1/issues/190), [211](https://github.com/br-g/openf1/issues/211), [232](https://github.com/br-g/openf1/issues/232), [236](https://github.com/br-g/openf1/issues/236), [241](https://github.com/br-g/openf1/issues/241), [255](https://github.com/br-g/openf1/issues/255), [263](https://github.com/br-g/openf1/issues/263), [381](https://github.com/br-g/openf1/issues/381), [392](https://github.com/br-g/openf1/issues/392), [407](https://github.com/br-g/openf1/issues/407), [410](https://github.com/br-g/openf1/issues/410), [411](https://github.com/br-g/openf1/issues/411), [414](https://github.com/br-g/openf1/issues/414), [478](https://github.com/br-g/openf1/issues/478), [483](https://github.com/br-g/openf1/issues/483), [484](https://github.com/br-g/openf1/issues/484), [504](https://github.com/br-g/openf1/issues/504), [517](https://github.com/br-g/openf1/issues/517), [525](https://github.com/br-g/openf1/issues/525).
