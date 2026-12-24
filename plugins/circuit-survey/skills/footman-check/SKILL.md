---
name: footman-check
description: Checking a rebuilt circuit is right to drive and to look at - matching photographs and onboard video corner by corner, braking markers and reference points, comments from drivers, comparing lap traces with the real car, known mistakes, and the report form. Use when reviewing a model of a real circuit or before calling one finished.
research: docs/circuit-survey/footman.md
---

# Is it the circuit?

Marks as in `footman-method`: **[Q]** Q3D Studios, **[O]** another track maker,
**[P]** general practice. Most of the matching steps here are general practice:
Q3D has not published how it does them.

Check in this order. Each step can hide faults in the next.

## 1. Against measurements

Lap length on the centre line against the published figure (and which line that
figure uses), width at ten places, highest and lowest point, both ends of the main
straight. Then sections with the script in `footman-surface`. **[P]**

## 2. Corner by corner against pictures

For every corner make one row, in lap order:

| Look at | Compare |
|---|---|
| Approach, 200 to 100 m before | skyline, what is at the end of the road, crest or dip |
| Braking zone | boards, marks, joints in the asphalt, shadows of trees or bridges |
| Turn-in | where the outside kerb begins, what stands beyond the apex |
| Apex | kerb kind, length, colours; does the road fall in or away |
| Exit | kerb length, run-off kinds, where the wall comes close |

How to match a view **[P]**:

1. Take the frame when something known is level with the car, such as a board.
2. Put the model's camera at the car's camera: place, height (about 1 m for a
   Formula 1 car's roll-hoop camera is a start, not a fact) and direction. Change
   the lens until two far objects sit as far apart as in the frame.
3. Compare order and overlap first (what hides what), then angles, then sizes.
   Overlaps do not depend on the lens.
4. Television and wide lenses flatten slopes. Never judge gradient from video;
   use the surface. Track walks and scans show gradients that pictures lose. **[O]**
5. One frame proves one spot. Use two at least 50 m apart per corner.

Check the dates: a kerb or barrier from another year is the usual reason for a
mismatch. State the frame's date and time in the lap.

## 3. What drivers steer by

- List them for each corner before dressing: distance boards, the start of a
  kerb, a gap in the wall, a joint or patch, a marshal post, a tree, a bridge.
- Any object may be somebody's braking point, however dull. **[O]** Place these by
  measurement, not by eye, and put the position's error in the list. **[P]**
- Put worn rubber in the braking zones; drivers use it to judge where to brake.
  **[Q]** Take its place from the scan or photograph. **[P]**
- Boards say a round number and may stand metres off it. Place the board where it
  is, not where its number says. **[P]**

## 4. Drivers

- Ask people who have driven the real one, soon after: Q3D's team gets corrections
  at the debrief, in the weeks after a race. **[Q]**
- Ask "where is it different?", corner by corner, before showing the reference.
  Write the place, the words and the car. **[P]**
- A correct plan is not the same as a corner that feels right; feel comments are
  worth having even when the scan agrees. **[O]**
- When a comment comes, clear the model first. If the kerb matches the scan of
  the right date, say so with the section drawn; the cause is then the tyre or car
  model. **[Q]** Never bend correct geometry to please one comment. **[P]**

## 5. Lap traces

Engineers compare the car's data on the track with the simulator's. **[Q]** With a
trace to hand **[P]**:

1. Line both up by distance round the lap, not time, and fix the start point.
2. Plot speed, brake, steering, height or vertical load.
3. Lowest speed in the wrong place: apex or radius. Right place, wrong speed:
   camber, grip or car. Braking early or late at one corner: a marker or crest.
4. A vertical spike in one trace only: a bump missing, moved or invented.
5. Position traces show the driven line, not the edges, and public ones may be
   metres out. They cannot prove a kerb, a wall or a width.

Without drivers or traces, write "not driven". Do not call it right to drive.

## Known mistakes

- A road made straight from raw scan points: rough, holed, heavy.
- Noise kept as bumps, or real bumps smoothed away with it.
- A stray spike left in the road where nobody looked. **[Q]**
- Kerbs with no lead-in; gaps between kerb, road and run-off.
- Scale slightly wrong: fine in a still picture, strange at speed. **[O]**
- Two seasons mixed. Old advertising on a new barrier.
- Landmarks polished while the surface is rough. **[O]**
- Every barrier perfectly straight and evenly spaced. **[Q]**
- "Accurate to the millimetre", when only the fit to the scan was tested.
- Refining past the point anyone would see. **[O]**

## Report

```
Circuit, layout, season, as-of date:
Verdict: right to look at / right to drive / not shown
Surface: source, date, stated accuracy; what is filled or guessed
Checked: measurements; N of M corners against pictures; drivers; traces
Wrong, worst first: corner, what, evidence, fix
Inferred or faked: list
Would change the answer: the reference still missing
```
