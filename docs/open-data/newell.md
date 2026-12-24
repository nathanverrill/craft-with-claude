# The Formula One results record: research on Chris Newell's Ergast and its successor

> Craft with Claude · © 2026 Nathan Verrill · [github.com/nathanverrill/craft-with-claude](https://github.com/nathanverrill/craft-with-claude) · MIT License · Not affiliated with, endorsed by or supported by Anthropic, Microsoft or Mojang.

What the `newell` agent and its skills (`newell-ask`, `newell-fields`, `newell-trust`)
are built on. Read 23 December 2026; Ergast's pages as kept by the Internet Archive.
Not affiliated with or endorsed by Chris Newell, Ergast, Jolpica-F1, the FIA or
Formula 1.

A code in bold is a source below. **[counted]** was counted by us in Jolpica's own
free dump of 7 December 2026. **[ours]** is our rule or general practice, not theirs.

## Who made what

- **Chris Newell** wrote and ran the Ergast Developer API and its database. His name
  stands as author on the user guide **[G]**; he answers as "Admin", signed Chris **[Q, B]**;
  the runtime is on GitHub under `jcnewell`, Apache 2.0, since May 2017. **[N]**
- **Jolpica-F1** is other people's work: owner `jolpica` (657 of its counted commits),
  collaborators `harningle`, who writes the reader of FIA documents
  ([fia-doc](https://github.com/harningle/fia-doc)), and `chrisfree`; further commits
  by `theOehrly`, `MattMaginniss` and others. Only published handles are used. **[J]**

## How Newell compiled it

- History from Wikipedia and outside contributors, recent years from public
  sources, through his own page for pasting, importing, checking and editing.
  **[Q, 10 June 2021; 4 March 2023]** The cost was the time to collate and check.
  **[Q, 15 June 2019]**
- Recent years checked by hand on entry; the bulk of history imported by program,
  with faults. **[B, 30 June 2014]**
- He left out what had no source he trusted: tyres, safety cars. **[Q, 29 April 2021,
  31 July 2023]** Nor would he edit pit stops by hand, for fear of new errors. **[B, 28
  March 2016]**
- Lap times of 1996 to 2010 came from one contributor. **[N, 14 April 2016]**
- Pit stop time is time in the lane, as the FIA publishes it. **[Q, 24 July 2023]**
- A circuit's features cannot change with time in the database. **[Q, 8 May 2023]**
- Qualifying from 1994, fully only from 2003; no source for the earlier.
  **[B, 2 May 2018, 14 January 2019; D]**
- Points: "top 11" had stopped after 1981; corrected for 1981 to 1991. **[B, 11 November 2011]**
- The grid stays open where a car drops out; 0 is the pit lane. **[B, 27 March 2017; G]**
- Why he stopped: harder to keep up after a server upgrade, and not free on race
  weekends; no legal trouble. **[Q, 28 November 2023]**
- Load: 4 requests a second, 200 an hour; no loops without an end. **[T]** Down for
  hours on 7 April 2024 through one polling app. Page limit cut from 1,000 to 100 in
  September 2024. **[N]**

## What Jolpica changed

- Same addresses, JSON only, no `N`, no grid 0, season needed for standings, sprint
  qualifying sessions renamed, five plain status words from 2025. **[E]**
- Source is the FIA's PDF documents alone, by program. **[184, 163]** Earlier it was
  loaded from Ergast's database images. **[91]** It stays independent of f1db. **[100]**
- The maintainer on old status words: inconsistent, "Brakes" could be either of two
  things. **[184]**
- Coverage: laps 1996, best qualifying times 1994, all qualifying laps 2023. **[247]**
  Scheduled laps for all races, reliable from 2000. **[399]**
- Pit lane starts: a mark of their own from 2024 in dump and newer addresses, settled on
  23 December 2026. **[465]** Two days earlier the code was changed but the data was not:
  this area is moving.
- No speed for the fastest lap in their reader. **[163]** In the dump the last is 2024. **[counted]**
- 500 requests an hour, 4 a second, own user agent. **[L, U, 386]** Dumps free after 14
  days. **[P]** Keeping a copy in a non-commercial project is allowed, passing the data
  on is not. **[457]**
- Error reports used: lap after retirement [417, 420, open], two drivers' laps exchanged
  [416, closed], constructor wrong for a few races of the 1960s [408, a user's report].

## Counted in the dump [counted]

- 1,173 rounds, 1950 to 2026, one cancelled; 78 circuits, 214 constructors.
- Races with qualifying rows: 1994: 15; 1995: 17; 1996: 7; 1997: 10; 1998: 7; 1999: 3; 2000: 4;
  2001: 1; 2002: 2; 2003 on: all.
- Fastest-lap rank: 11 races of 1958, 9 of 1959, then all from 2004.
- Pit stops 2011 on; practice results 2025 on; sprint 2021 on; race start time 2005 on.
- Places shared by two or more rows in every year from 1950 to 1958, then a few to 1964.
- 136 different status words kept from all years.
- Points in fractions: 12.5 for the 2021 Belgian win, 4.5 in Spain 1975.
- `nurburgring`: 41 races, 1951 to 2020, under one id.
- Championship rules in the tables: all scores count from 1991, best eleven in 1981-1990.

## The script

`plugins/open-data/skills/newell-ask/scripts/check_results.py` checks saved pages. Seven tests
on made-up races: missing page, page saved twice, lap after retiring, shared place,
empty reply. On two live replies it saw that 100 of 1,206 lap rows had come though
1,000 were asked for, and named the shared places of the 1956 Argentine race. **[ours]**

## Not found, not tried

- No interview or talk by Newell. Which contributor gave the lap times is not named.
- Nobody gives an error rate, and we did not check the record against the FIA's.
- Ergast's last CSV files could not be fetched from the archive.
- Its comment pages were read through his replies, not every question.
- About ten live requests and one dump were used. The "alpha" addresses were not tried.
- Length from speed times time is our idea and untested here. **[ours]**
- The agent has not yet been used on a real job.

## Sources

- **G** [Database user guide](http://web.archive.org/web/20241227174847/http://ergast.com/docs/f1db_user_guide.txt), Chris Newell, 31 January 2021.
- **D** [API pages](https://web.archive.org/web/2024/http://ergast.com/mrd/): results, qualifying, laps. **T** [Terms](https://web.archive.org/web/2024/http://ergast.com/mrd/terms/). **I** [Database images](https://web.archive.org/web/2024/http://ergast.com/mrd/db/): CC BY-NC-SA 3.0.
- **N** [News](https://web.archive.org/web/2024/http://ergast.com/mrd/news/). **Q** [Questions and answers](https://web.archive.org/web/2024/http://ergast.com/mrd/faq/), all pages. **B** [Bug reports](https://web.archive.org/web/2024/http://ergast.com/mrd/bugs/), pages 1 to 7 and the last.
- **J** [Jolpica-F1](https://github.com/jolpica/jolpica-f1), [terms](https://github.com/jolpica/jolpica-f1/blob/main/TERMS.md) (5 December 2026): CC BY-NC-SA 4.0. **E** [Differences to Ergast](https://github.com/jolpica/jolpica-f1/blob/main/docs/ergast_differences.md). **L** [Limits](https://github.com/jolpica/jolpica-f1/blob/main/docs/rate_limits.md). **U** [Documents](https://github.com/jolpica/jolpica-f1/blob/main/docs/README.md). **P** [Dumps](https://github.com/jolpica/jolpica-f1/blob/main/docs/database_dumps.md).
- Maintainers' replies and posts: [91](https://github.com/jolpica/jolpica-f1/discussions/91), [100](https://github.com/jolpica/jolpica-f1/discussions/100), [163](https://github.com/jolpica/jolpica-f1/discussions/163), [184](https://github.com/jolpica/jolpica-f1/discussions/184), [247](https://github.com/jolpica/jolpica-f1/discussions/247), [386](https://github.com/jolpica/jolpica-f1/discussions/386), [399](https://github.com/jolpica/jolpica-f1/discussions/399), [457](https://github.com/jolpica/jolpica-f1/discussions/457), [465](https://github.com/jolpica/jolpica-f1/issues/465). Reports: [408](https://github.com/jolpica/jolpica-f1/discussions/408), [416](https://github.com/jolpica/jolpica-f1/issues/416), [417](https://github.com/jolpica/jolpica-f1/issues/417), [420](https://github.com/jolpica/jolpica-f1/issues/420).
