---
name: godefroy-trust
description: Judges what OpenF1 data can prove and how to report it - levels of trust, finding whether a fault lies in the feed, the service or the question, second sources, credit and licence. Use before publishing or building on OpenF1 figures, when two sources disagree, when rows are missing, when car positions are laid on a track map, or when a replay must be true to the race.
---

# How far to trust it

Bruno Godefroy keeps the service raw on purpose: he turned down adding
comparisons and derived figures. Judging is left to the user. This page is that
part. Where a rule is ours and not his, it says so.

## Four levels (ours)

| Level | Examples | Say |
|---|---|---|
| Official time | lap and sector times, results after the stewards | "was" |
| Feed, as sent | speed, gear, flags, weather, gaps | "was, to about ..." |
| Put together by OpenF1 | lap starts, stints, positions, overtakes, pit laps | "OpenF1 has" and check one by hand |
| Worked out by you | joined speed and place, braking points, passes | say how, and how far out it may be |

## Find where a fault lies

1. **The question.** Encoded signs? Right session type? A word that is no field?
2. **Your copy.** Run the checks in `godefroy-ask`. Is it older than a repair? Ask
   once more for that one session.
3. **The processing.** Laps of one car odd while others are fine; numbers jump;
   two laps' values in one. A gap in the feed at the change of a lap did this at
   Mexico City 2026: one lap vanished and the one before it took its values.
4. **The feed.** Every car stops at the same moment. In Monaco 2026 the
   positions stopped during the race at the source. Nothing can restore it.
5. **Known reports.** Read the project's issues before calling it new. If it is
   new, write it up (session, driver, lap, expected against found, a second source)
   and leave the posting to a person.

## A second source

- Lap and sector times: the FIA's timing documents. He used them himself to check
  a repair.
- Results, grid, points: the FIA or the official site, after any penalties.
- Two programs that read the same F1 feed are **not** two sources.

## Car positions and a circuit

- They show the way round, which roads were used, and where along the lap a car
  was. They do not show the edge, the width, the kerb, the racing line or who was
  on the inside: the documents say sideways place is lacking.
- Many cars and laps do not mend that, since they share it.
- To lay them on a map: tenths of a metre, one turn and one shift, mirrored if the map's
  axis runs the other way. Do not stretch: if a scale other than 0.1 is needed,
  something else is wrong. Then report what is left over by place, not one mean.
- Tunnels, tall buildings and places where the layout changed need a look of their
  own. Where the positions and a survey disagree, keep the survey.
- Heights (`z`) follow the hills in broad shape. Do not take camber or bumps from them.

## Replays

- Move a car by progress along your own centre line, timed by the data. Do not
  draw raw points: they step 20 m at speed.
- Between rows a straight line in time is enough. Over a gap longer than a second,
  slow the claim: show it, but mark it filled.
- Keep one clock for all cars. A shift of 0.2 s is 17 m at 300 km/h, which can turn
  the order of two cars round: take order from `position` and `intervals`, never
  from two interpolated places.

## Licence and credit

- Code and data are offered under CC BY-NC-SA 4.0: credit, no commercial use,
  same licence for what is adapted from it. For other uses his site asks people to
  get in touch.
- OpenF1 is unofficial. Formula 1's marks and timing data belong to their owners,
  whatever licence a third party puts on a copy. Say this beside the credit.
- A line that serves: "Timing: OpenF1 (openf1.org), unofficial, CC BY-NC-SA 4.0.
  Fetched <date>, session <key>." Add what was filled or worked out.

## Report

What was asked; session, cars, laps; date fetched; what was missing; level of
trust for each figure; the second source, or "none"; the credit.
