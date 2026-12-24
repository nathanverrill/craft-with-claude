---
name: heilmeier-check
description: Checks a circuit's centre line and track widths with a script - does the lap close, length against the official figure, direction, tightest radius, kinks, corners with too few points, cross-sections that cross, sudden width changes - and smooths it or measures it against another line. Use on any centre line or x, y, width-right, width-left file before a track is built, drawn or simulated from it, and when asked whether a track line is any good.
research: docs/circuit-survey/heilmeier.md
---

# Checking a centre line and its widths

```sh
PY=<python with numpy and scipy>; S=<this skill>/scripts/centreline.py
$PY $S check  TRACK.csv --official 5807          # faults, notes; exit 1 on a fault
$PY $S smooth TRACK.csv OUT.csv --rms 0.1        # closed spline, widths corrected
$PY $S line   TRACK.csv OUT.csv                  # racing line and speeds: heilmeier-lap
$PY $S apart  LINE.csv OTHER.csv                 # how far OTHER's points lie from LINE
```

The file is `x, y, width right, width left` in metres, x east, y north, driving
order. **Right comes before left**: a swapped pair passes every check here and
moves the track sideways. Look at one asymmetric place to be sure. Data whose
second axis points south comes out with the wrong direction and swapped sides.

## What each finding means

| Finding | Likely cause | Do |
|---|---|---|
| length off by over 0.5% | wrong projection or scale, old layout, cut corners | find which; do not stretch |
| loop is open, or a long last piece noted | missing piece, or the last piece not joined | fetch the piece; never join over 20 m straight |
| points on top of each other | pieces joined with a shared point | drop one |
| doubles back | a piece reversed, or pieces out of order | turn it |
| kink: one point turns alone | bad join, a stray point, two sources meeting | redraw by the photograph |
| too few points in a corner | map drawn coarsely | trace the corner; smoothing invents its shape |
| line shakes | noise | `smooth`, smallest amount that works |
| cross-sections cross | inside width larger than the bend's radius, or noise | see below |
| width changes over 1 m in 5 m | pit exit or a wide corner, or a bad edge | look; many are real |
| width below zero | the line lies outside the track | re-centre between the edges |
| one width all round | assumed | say so |

**Crossed cross-sections.** The inside edge then runs backwards for a few metres, and
anything built by width comes out folded. It happens where a tight bend meets a
wide track. Real tight hairpins can do it with no error in the data. Move the
reference line inward and widen the other side, or use the edges as lines.

**Direction.** Most circuits run clockwise. Compare with the known one.

**Tightest radius** is measured on the line over 5 m steps, so under about 10 m it
is rough. The inside edge has that radius less the inside width.

## What it does not see

- **Position.** A track 30 m out of place, or turned, passes. So does the wrong
  year's layout, if the length suits.
- **Whether widths are true.** It sees jumps, not a steady metre too much.
- **Who scaled it.** A perfect length may have been forced (`heilmeier-method`).
- **Height.** Length here is flat. A slope adds little: 5% makes 1 m in 800.

So a clean result means "fit to use as geometry". For position, use points from a
better survey and the method in `gis-check`.

## Comparing two lines

`apart` gives the distance of each point of the second file from the first line.
Two centre lines both drawn from OpenStreetMap agree because they are one source.
Median tells how alike they are; "most" tells where to look. Compare edges as well:
a centre line can agree while both widths are wrong.

## Tried

- All 25 files of the TUM racetrack-database: no faults, width jumps noted on 17.
  They fall 1 to 7 m short of the lengths they had been scaled to.
- The 24 raw lines behind them: kinks on every one, crossed sections on 8, two
  loops open round a bend. The checks see what the smoothing was for.
- Built faults (open loop, moved point, swapped points, too-wide inside, noise)
  are each caught by `test_centreline.py`, eleven tests.
- `line` against the published racing lines of 17 tracks and Indianapolis: median
  0.09 to 0.16 m apart, 95% within 1.7 m, worst 4.3 m, at the
  tightest hairpin of Shanghai. That shows the method is the same, not that either is where cars go.

## Report

```
Answer: fit for what, not fit for what
Line from: source, date, licence; scaled or not, by how much; smoothed by how much (most, median)
Widths from: measured where, assumed where; edge meaning white line or asphalt
Length: raw, official, difference before scaling
Faults: place in metres from the start, cause, what was done
Position accuracy: checked against what, how many points; or "not tested"
```
