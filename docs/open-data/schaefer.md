# FastF1 as its maintainer explains it: research on Philipp Schaefer's package

> Craft with Claude · © 2026 Nathan Verrill · [github.com/nathanverrill/craft-with-claude](https://github.com/nathanverrill/craft-with-claude) · MIT License · Not affiliated with, endorsed by or supported by Anthropic, Microsoft or Mojang.

What the `schaefer` agent and its skills (`schaefer-sources`, `schaefer-laps`,
`schaefer-telemetry`) are built on. Read 23 December 2026, at version 3.10.0.
Not affiliated with or endorsed by Philipp Schaefer, FastF1 or Formula 1.

A code in bold is a source below. **[code]** is our reading of the program.
**[practice]** is general practice or our own rule, not his.

## Who made what

- Philipp Schaefer is the name on the GitHub account `theOehrly`, and he calls himself
  the maintainer of FastF1. **[U] [SP]** Early on he was bringing in
  a newer version of an original code base, whose author is not named there. **[5]**
- Others whose work shows here: Casper-Guo (pickers, team names, preliminary
  results), d-tomasino (lap checks), ABhardwaj28 (tyre repair) and many more, named in
  the changelogs. **[C]**
- Timing: Formula 1. Results: Jolpica, after Ergast. Corners: MultiViewer. **[634] [M]**

## How he works, from what he writes

- **Never trust a result because it looks right.** Test it against a known time or
  a place that cannot move. **[A]** He has made fine plots that were wrong. **[5]**
- **Raw first, merge last; no sums on sums.** **[A]**
- **Lap and sector times are the one thing he trusts fully,** and everything else
  is adjusted to them. **[43] [T]**
- **Says what he does not know:** origin of coordinates **[436]**, how speed is
  measured **[491]**, the size of the constant shift **[43]**.
- **Finds whether the feed or the code is at fault** before anything else. **[928] [990]**
- **Asks for care with free services.** **[R]**

## Findings and where they come from

| Finding | Source |
|---|---|
| Timing and telemetry from 2018; results to 1950; ready in 30 to 120 minutes | **[I]** |
| Own schedule 2018 on, tests 2020 on, earlier session times assumed | **[E]** |
| Login needed since October 2026, all seasons; F1TV Access or higher | **[978] [L] [C39]** |
| Older versions load no sessions | **[780]** |
| Data centre addresses blocked before and after | **[988]** |
| Will not host old data: terms forbid it | **[978]** |
| Bulk or near-live redistribution: treat as not allowed; not legal advice | **[780]** |
| Limits: 4 a second; 200 an hour Jolpica; 500 an hour others | **[R]** |
| Cache of two layers, 12 hours, folders | **[R]** |
| Car data each 240 ms, positions each 220 ms, separate clocks | **[K] [43]** |
| X, Y, Z in tenths of a metre, from 2020 | **[K] [T2]** |
| Positions normalised to one line; no line study possible | **[116] [491] [356]** |
| No track boundary or reference line | **[157] [564]** |
| About ±10 m between overlaid laps | **[T2]** (`Session.load`) |
| Laps lined up between cars by gap to leader, races only; shift by the largest delay | **[K]** (`_align_laps`), **[491]** |
| Finish line speed and finish line place both tried for telemetry, neither settled it | **[43]** |
| Tests for `IsAccurate`, 3 ms, exact status `4` | **[T2]** (`_check_lap_accuracy`) |
| Track status of a lap is a set on purpose | **[990]** |
| Lap 1 time for races from Jolpica | **[T2]** |
| Upsampling is guesswork | **[258]** |
| Garage speeds counted as distance | **[192]** |
| `delta_time` removed as inaccurate | **[C39]** |
| Straight-line filling by time since 3.5.2; trap filling since 3.8.0 | **[C]** |
| DRS missing from the feed in 2026, 0 written | **[K]** |
| Corner data made by hand, not highly accurate | **[M]** |
| Offset between Las Vegas 2024 sessions, open | **[810]** (a user's finding) |
| Monaco 2026 race: positions largely missing at source | **[928]** |
| No AI-written issues, comments or whole changes | **[AI]** |

Metres between samples are speed times the sample time, worked out here.

## The script

`plugins/open-data/skills/schaefer-laps/scripts/check_saved.py` (numpy) puts his
tests to work on saved CSV or JSON, without the package. Eight tests, on made-up
laps of a 4,000 m circle with a fast and a slow half, sampled each 220 and 240 ms:

- Raw speeds added up give each lap within 6 m of 4,000.
- With true clocks the finish line spread is under 0.5 m. Positions stamped 0.5 s
  late are found within 0.06 s, but only as lap times differ by up to 40% and there is no noise.
- With 1 m of noise, offsets from -0.20 to +0.10 s are about as good as
  the best. With equal lap times a half second error does not show at all. This
  agrees with his report that the method gives a range and no answer.
- Each lap fault is named; holes, zeros and made-up rows are refused.

**Not tried on real sessions.** The package was not installed and nothing was
loaded from Formula 1. The script reads times summed by trapezium; FastF1 uses the later
speed of each pair, so small differences are to be expected.

## Limits, and what was not found

- No talk, paper or interview by him on accuracy was found. His own forum post on
  synchronising **(linked from [43])** refused our request and was not read.
- The documents' section on rate limits is still empty; figures are from the code.
- No unit for positions in 2018 and 2019 was found.
- GitHub's anonymous service ran out part way, so issues and discussions were read
  as web pages, a chosen two dozen and not all. Long threads may be cut short.
- Formula 1's terms were read only through **[780]**, not first hand.
- Version-bound facts will age. The login rules are two months old.
- The agent has not yet been used on a real job.

## Sources

All read 23 December 2026. Repository: [theOehrly/Fast-F1](https://github.com/theOehrly/Fast-F1), MIT.

- **U** [GitHub profile](https://github.com/theOehrly). **SP** [Sponsors page](https://github.com/sponsors/theOehrly).
- **A** [How to perform calculations accurately](https://github.com/theOehrly/Fast-F1/blob/main/docs/data_reference/howto_accurate_calculations.rst).
- **T** [Time explanation](https://github.com/theOehrly/Fast-F1/blob/main/docs/data_reference/time_explanation.rst).
- **I** [Data reference](https://github.com/theOehrly/Fast-F1/blob/main/docs/data_reference/index.rst). **E** [Events](https://github.com/theOehrly/Fast-F1/blob/main/docs/api_reference/events.rst).
- **L** [Accounts](https://github.com/theOehrly/Fast-F1/blob/main/docs/api_reference/accounts_auth.rst), [live recorder](https://github.com/theOehrly/Fast-F1/blob/main/docs/api_reference/livetiming.rst). Lap columns: [timing data](https://github.com/theOehrly/Fast-F1/blob/main/docs/api_reference/timing_data.rst).
- **T2** [core.py](https://github.com/theOehrly/Fast-F1/blob/main/fastf1/core.py). **K** [_api.py](https://github.com/theOehrly/Fast-F1/blob/main/fastf1/_api.py). **R** [req.py](https://github.com/theOehrly/Fast-F1/blob/main/fastf1/req.py). **M** [mvapi/data.py](https://github.com/theOehrly/Fast-F1/blob/main/fastf1/mvapi/data.py).
- **C** [Changelogs](https://github.com/theOehrly/Fast-F1/tree/main/docs/changelog). **C39** [3.9](https://github.com/theOehrly/Fast-F1/blob/main/docs/changelog/v3.9.x.rst). **AI** [AI policy](https://github.com/theOehrly/Fast-F1/blob/main/docs/contributing/ai_policy.rst).
- Issues with his replies: [5](https://github.com/theOehrly/Fast-F1/issues/5), [43](https://github.com/theOehrly/Fast-F1/issues/43), [928](https://github.com/theOehrly/Fast-F1/issues/928), [978](https://github.com/theOehrly/Fast-F1/issues/978), [988](https://github.com/theOehrly/Fast-F1/issues/988), [990](https://github.com/theOehrly/Fast-F1/issues/990).
- Discussions with his replies: [116](https://github.com/theOehrly/Fast-F1/discussions/116), [157](https://github.com/theOehrly/Fast-F1/discussions/157), [192](https://github.com/theOehrly/Fast-F1/discussions/192), [258](https://github.com/theOehrly/Fast-F1/discussions/258), [356](https://github.com/theOehrly/Fast-F1/discussions/356), [436](https://github.com/theOehrly/Fast-F1/discussions/436), [491](https://github.com/theOehrly/Fast-F1/discussions/491), [564](https://github.com/theOehrly/Fast-F1/discussions/564), [634](https://github.com/theOehrly/Fast-F1/discussions/634), [780](https://github.com/theOehrly/Fast-F1/discussions/780), [810](https://github.com/theOehrly/Fast-F1/discussions/810).
