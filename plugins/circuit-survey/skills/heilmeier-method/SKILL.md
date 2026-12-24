---
name: heilmeier-method
description: Alexander Heilmeier's way of describing a race track as data - a centre or reference line with a width right and left along its normals - and the order of work to make one from OpenStreetMap lines, traced edges or the TUM racetrack-database. Use when a circuit's centre line or track widths are made, smoothed, closed, resampled, converted or taken from a track database, or when someone asks how accurate such a line is.
research: docs/circuit-survey/heilmeier.md
---

# A race track as a line and two widths

Each row is `x, y, width right, width left`: metres, driving order, right before
left. The edges are the point plus and minus its normal times the width. The
**reference line** need not be the middle: only the two edges are real.
Rules marked (practice) are general practice, not his.

## Order of work

1. **Grid.** Convert to a metre grid for the place (the UTM zone, or the national
   grid, which is better for building). Keep the offset, so the line can go back
   on the globe. Never keep only a line "starting at 0, 0" (practice).
2. **Route.** Pick the pieces that make one lap. Map exports mix in pit lanes and
   other layouts. Pieces may run backwards: turn them, then check direction.
   Name the start point and turn the list so that it is row one.
3. **Length before anything else.** Measure the closed length and compare it with
   the official one. Write the raw difference down. See "Scaling".
4. **Widths** (below), measured from this line, on this line's normals.
5. **Smooth** (below), then points at equal steps. He uses 5 m for whole circuits,
   3 m for a tight street track. To build from, resample to 1 m last (practice).
6. **Check** with `heilmeier-check`. Crossed cross-sections or kinks: go back to 5.
7. **Look** at the curvature along the lap, then at the edges over a photograph.

## Where a line comes from, and what it is worth

| Source | What it gives | What is wrong with it |
|---|---|---|
| OpenStreetMap raceway | route, a line near the middle | partly recorded from cars driving, not on the centre; some corners have too few points |
| Two traced or surveyed edges | the real thing: take the middle of them | only as good as the photograph and what hides the edge |
| TUM racetrack-database | 25 tracks, line and both widths, every 5 m | see below |
| Car positions | the route and direction | where cars drove, never the edge |

If you have both edges, use them and work the middle out. Do not start from
someone's centre line and guess outward (practice).

## The racetrack-database: read before use

- Centre lines are OpenStreetMap points, smoothed. Its readme warns that they are
  no longer exactly mid-track, that quality varies by place, and to check it is
  enough for the use.
- Widths came from satellite pictures by an image program (Andressa de Paula
  Suiti's thesis work): edges found at each centre point, filled in where trees hid
  them or tracks merged. The file does not say which. In the raw files a run of
  repeated widths gives some away: 88% of Melbourne, 59% of the Norisring.
- **The line was taken as the middle.** In every raw file the two widths are equal,
  so any sideways error of the line is in both edges.
- **Kerbs are not in it.** He says the widths including kerbs were not known.
- **Its length proves nothing.** The published tool stretches the line to the
  official length, then smooths, and leaves the widths alone. All 25 files fit that.
- **The raw lines are public** (24 of them, `opt_raceline/input/tracks` in the
  laptime-simulation repository). Use those to judge. Before stretching, 21 were
  within 0.4% of the official length; the Norisring was 2.6% short, Moscow 1.2%.
  The smoothing then moved the line 0.7 to 1.5 m at its worst place on each track.
  Raw points lie up to 942 m apart on straights.
- No heights, no camber, no coordinates on the globe. Fit it to the map with
  `gis` before use, turning and shifting only, and report how far off it sits.
- Temporary street circuits (Monaco, Singapore) are not included: the ordinary
  road lines do not match the course. Last changed in 2021; circuits have been
  altered since.
- One track has a single assumed width all round (Indianapolis, 15.3 m).

Good for: a first shape, a racing line, a check on your own widths. Not for:
placing an edge, a kerb or a wall. No accuracy is stated by its makers.

## Widths

- Measure across the normal, edge of asphalt to edge of asphalt. Say what you took
  as the edge: the outside of the white line, or the asphalt. They differ, and
  the width in the rules is not always the width you see (practice).
- Measure where it changes: straight, braking point, apex, exit, where a pit lane
  or another layout joins. Join in between only where both ends look alike.
- Where the track merges with a pit exit or run-off no edge exists. Carry the
  width across from both sides and mark it assumed.

## Smoothing without cutting corners

Noise in the points becomes false bends, and curvature shows noise far more
than position does. But every smoother pulls a line to the inside of a bend.

1. Fill in to 1 or 2 m steps with straight pieces, so points weigh alike.
2. Fit one closed cubic spline that may miss the points by a little (his
   smoothing step, written by Fabian Christ). Closed means start and finish share
   heading and curvature; smoothing an open list leaves a kink at the line.
3. **Correct the widths** by how far the line moved, each side, so edges stay put.
4. Resample at equal steps along the smoothed curve.

`centreline.py smooth --rms 0.1` does all four, and reports the greatest move and
the change in length and tightest radius. How much:

- Allow no more than the noise in the source. Start at 0.1 m for traced edges and
  0.3 m for map lines (practice). Compare the moves with your target.
- His number `s` is a **sum** of squares over all points, so the same `s` is
  rougher on a short lap. The script takes the average miss in metres.
- An average hides the corners. On two real tracks an average miss of 1 m moved
  the worst corner 2.8 m and 4.5 m. Read "most", not "median".
- A corner that needs more smoothing than the rest has bad points. Redraw it.

He smooths harder when cross-sections cross, letting the line move inside the bend.
That suits a racing line. To build from, keep the edges and choose a reference line
nearer the inside edge, or store the edges themselves (practice).

## Scaling

Do not stretch a line to fit the official length unless the job is a lap time. A
difference has a cause: wrong projection, cut corners, another layout, an older
length, or height. Official length is on the centre line and can itself change:
the Red Bull Ring was rescanned in 2025 and found 8 m longer (4.326 for 4.318 km)
with no building work. In the published tool a stretch above 2% raises a warning;
that is far too loose for building.

If you must scale, record the factor, and never report the length as a check.
