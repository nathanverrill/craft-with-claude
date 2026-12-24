---
name: heilmeier-lap
description: Finds a racing line and lap speed inside a circuit's edges and uses speeds, lap times and measured car positions (OpenF1, FastF1) to test a track layout, after Alexander Heilmeier's minimum-curvature and lap time work. Use when a racing line, braking points, corner speeds or a lap time are wanted from track data, when telemetry is laid over a track, or when someone says a layout is right because the lap time or the car trace fits.
research: docs/circuit-survey/heilmeier.md
---

# Racing line, speed, and what they prove

## Which line

| Line | Is | Use |
|---|---|---|
| shortest path | least distance | rarely: only cars limited by top speed |
| **minimum curvature** | the straightest way through: allows the most speed at a given sideways grip | the default; needs only the track and the car's width |
| minimum time | the truly fastest | needs a full car and tyre model; Fabian Christ's work |

His group's test on the Berlin street track gave 101.74, 86.13 and 84.90 s. The
minimum-curvature line was near the fastest one in corners. It differs where the
car is short of power rather than grip: on straights and long exits the fastest
line is shorter.

The idea is from F. Braghin and others. Slide each point along its normal, within
the width less half a car, until the summed squared curvature is least.
Heilmeier's group improved the sum and solved it again around each answer, since the
simple form is wrong once the line has turned away from the reference.

```sh
$PY <heilmeier-check>/scripts/centreline.py line TRACK.csv OUT.csv --car-width 2.0
```

OUT has the line, the room left each side, distance, curvature (+ left) and speed.

- **Car width.** He used 1.5 m for a 2 m car in F1, because drivers use the kerbs
  that the widths leave out: 25 cm over each edge. If your widths include kerbs, use
  the real width plus a margin.
- **Weak spot.** In a long steady bend (an oval, a wide 180) the script's sum hugs the
  inside, where a driver would run wide. Do not take an apex from it there.
- A real driver also sets up for the next straight, avoids bumps and uses camber.
  Never paint rubber or place a kerb from this line alone (practice).

## Speed

1. Cornering limit at every point: speed = square root of (sideways grip /
   curvature), grip growing with speed because of downforce. Cap at top speed.
2. Forward pass: no more acceleration than power, drag and the grip left over allow.
3. Backward pass: the same with braking. Keep the lower. Lap time is the sum.

The script's car is a point with seven numbers (`--lat --aero --brake --drive
--power --drag --top`). His simulation has four wheels, gears and a hybrid motor.

**What it gives.** With one setting for all tracks, 16 pole laps of 2017 came out with
a spread of 1.4%, the worst 3.5% slow. That setting was fitted to the same laps. Set
on Shanghai alone, the other 15 were on average 1.7% slow with the same spread. His
own model was about 0.5% slow at Shanghai, and within 1.5 s on three other tracks.

## What a lap time can prove

Measured with this script on Suzuka and Monza:

| Fault put into the track | Lap changed by |
|---|---|
| whole track moved 30 m | 0 |
| everything 1% too big | 0.5 s |
| 1 m wider everywhere | 0.6 to 0.9 s, as a small change of grip would |
| smoothed until a corner moved 8 m | 0.1 to 0.4 s |
| tightest corner replaced by a straight | 0.9 s at Suzuka, 4.9 s at Monza |

The model's own error is 1 to 3 s. So a lap time finds a **missing or invented slow
corner** and nothing finer. Never call a layout accurate because its lap time fits.
Grip is adjustable: with a free number, almost any track fits.

**Corner speeds are better.** One lowest speed gives one radius: radius = speed
squared / sideways acceleration. 100 km/h at 2.5 g is 31 m. The grip is uncertain by
perhaps a fifth, so the radius is too (practice). Compare corners with one another:
the one far off the others' grip is the one to redraw. Then ask first whether the
driver used the kerb, or was slowed by the next corner: he names both.

## Measured car positions

- Public F1 positions are x, y, z in tenths of a metre (FastF1's documents) on
  an origin that is not a known point. They come about 4 times a second, 22 m apart at
  300 km/h.
- **OpenF1's own page says the location lacks sideways detail:** it does not
  tell the left of the track from the right. So it cannot give an edge, a width or a
  racing line. Many laps averaged do not cure an error they share.
- FastF1 calls the data jittery and advises using raw samples: merged telemetry
  has filled-in positions, which look like data. Drop them (`Source` says which).
- They must be fitted to the map first (turn, shift, scale). **The fit hides exactly
  the errors of position and scale you want to find.** Fit on one lap, test with
  others, and give what is left over by corner.

Good for: the route, direction, which layout was used, the rough start point, a
missing chicane, a corner some 5 m or more out. Not for: edges, widths, kerbs, camber.
A car off the drawn track shows a wrong track, a wrong fit, or a car that ran wide:
look at whether other cars do it at that place. Cars inside the edges prove little: a
track drawn too wide passes best.

GPS from a car driven on the centre line on purpose is another matter: that is a
survey. Ask what receiver, and how it was corrected (`gis-method`).

## Order of trust for a layout

Surveyed edges, then edges traced on a good photograph, then official length and
corner count, then corner speeds, then car positions, then lap time.
