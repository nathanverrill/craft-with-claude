# Tracks as data: research on Alexander Heilmeier's method

> Craft with Claude · © 2026 Nathan Verrill · [github.com/nathanverrill/craft-with-claude](https://github.com/nathanverrill/craft-with-claude) · MIT License · Not affiliated with, endorsed by or supported by Anthropic, Microsoft or Mojang.

What the `heilmeier` agent and its skills (`heilmeier-method`, `heilmeier-check`,
`heilmeier-lap`) are built on. Read 23 December 2026. Not affiliated with or
endorsed by Alexander Heilmeier or the Technical University of Munich (TUM).

Marks: a code in bold is a source below. Pages of **D** are the printed ones.
**[measured]** was run here on their files. **[inferred]** is our reading.
**[practice]** is general practice, not his.

## Who, and who did what

Heilmeier wrote his dissertation at TUM's Chair of Automotive Technology under Markus
Lienkamp, on simulating circuit races to judge race strategy. **[D]** The track work
is its first step: a racing line is needed for a lap time, and a lap time for a race.

| Part | By |
|---|---|
| Least-curvature line by sliding points on normals | F. Braghin and others, first; extended by Heilmeier with Alexander Wischnewski **[D p. 32]** |
| Speed profile solver, trajectory software | Heilmeier **[D p. 32; P1]** |
| Control of the car, much of the reformulated sum | Wischnewski **[P1]** |
| Middle line from a laser-made map of the track | Leonhard Hermansdorfer **[P1]** |
| Overall system, mapping software | Johannes Betz **[P1]** |
| Conception and revision | Lienkamp and Boris Lohmann **[P1]** |
| Minimum time line, spline smoothing | Fabian Christ **[P1; C1; R3]** |
| Widths from satellite pictures | Andressa de Paula Suiti, thesis work **[R1; D p. 29]** |
| First version of the lap time simulation | Maximilian Geisslinger **[D p. 64]** |
| Repeated solving, in code | Heilmeier and Marvin Ochsenius **[C2]** |
| Powertrain in the minimum time line | Thomas Herrmann and others **[R3]** |

A Tobias Betz was suggested as a co-author; the name is not in what we read.

## How the track database was made

- Lines: OpenStreetMap points, smoothed, so no longer exactly mid-track; quality
  varies by place and the user should check it. **[R1]**
- Known causes of error: many points were recorded while driving normally, not on
  the centre; some recordings were too sparse for corners. **[D p. 30]**
- Widths: a satellite picture at each centre point, edges found by image methods
  (Hough transform, boundary detection). Much of the program handles places with no
  answer: trees, merging tracks. **[D p. 29-30]**
- Temporary city courses are left out. **[D p. 29]** 25 tracks. **[D p. 30]**
- The import tool turns GPS to UTM metres **[C3]**, stretches the line but not the
  widths to a stored length, warns above 2%, then smooths. **[C4]**
- That the database files went through this tool is **[inferred]**, and well
  supported **[measured]**: the 24 raw lines, stretched to the stored length, lie
  a median of 0.15 to 0.36 m from the database lines, at most 0.7 to 1.5 m; the
  database lengths fall 0.7 to 7.4 m short of the stored lengths, 25 of 25.
- Stretch needed **[measured]**: median 0.18%; 21 of 24 under 0.4%; Oschersleben 0.6%,
  Moscow 1.2%, Norisring 2.7%. This raw agreement is real evidence for the shape and
  scale of OpenStreetMap's lines. The length of the finished files is not.
- Raw widths are equal right and left in all 24 **[measured]**. Whether the line was
  moved to the middle, or the width only halved, was not found.
- Kerbs: exact widths including kerbs were not known. **[P2]**

## Representing and smoothing

- `x, y, right, left`, normals to the right of travel, points unclosed. **[R1, R3]**
- A reference line may have unequal widths; it need not be the middle. **[P1]**
- Four steps: fill in to small steps, spline fit, correct the widths by the shift,
  interpolate to the working step. **[P1]** Steps 1 and 3 m in one tool, 2 and 5 m in
  the other; smoothing number 10 and 40, a range of 1 to 100 to be tried. **[C4, C5]**
- That number is the limit on a sum of squares **[inferred from SciPy's splprep]**: 10
  over a 2.4 km lap at 1 m is an average miss of about 6 cm.
- Crossing normals: a small radius with a large width. Cured by smoothing more, which
  moves the line inside the bend. **[P1]** The code looks 10 points each way and stops
  the run if it finds one. **[C6]**
- Curvature from first and second derivatives; it decides the speed profile, so it must
  be smooth. **[P2]**

## Racing line

- The least-curvature line is not the least-time line but near it in corners. On the
  Berlin track: shortest 101.74 s, least curvature 86.13 s, least time 84.90 s. **[P1]**
- On straights and power-limited exits the fastest line is shorter. **[P1; D p. 149-150]**
- Three improvements: the full curvature term, limits on curvature, solving again
  round the last answer with first steps cut to a third and two thirds. **[P1]** Gain
  4.4% on the Upper Heyford test track. **[P1]**
- In F1 he plans with a 1.5 m wide car, to allow for kerbs. **[D p. 149]**

## Speed and lap time

- Forward and backward passes under limits that vary with speed. **[P1]**
- Shanghai 2017: 91.506 s against 91.678 s **[P2]**; in the dissertation, with the
  measured widths, 92.142 s, sector one 0.382 s out. **[D p. 151]** Budapest, Monza and
  Spielberg within 1.5 s, with downforce adjusted and, at a wet Monza, grip. **[P2]**
- Where corner speeds were wrong he puts it down to the track and the line, and to
  the driver's use of kerbs. **[D p. 152]**

## Measured cars

- OpenF1: approximate location, about 3.7 a second, lacking sideways placement, origin
  arbitrary. **[O1]** FastF1: X, Y, Z in 1/10 m; merged data partly interpolated **[O2]**;
  4 to 5 Hz, somewhat jittery, use the raw samples. **[O3]**
- None of this is Heilmeier's. He took real speeds from onboard video. **[P2]**
- Advice on fitting traces and what a fit hides: **[practice]**.

## Official length

The FIA uses a centre line measurement. The Red Bull Ring went from 4.318 to
4.326 km after a scan in 2025 with no works. **[N1]** Its circuit maps give a "circuit
centreline length", as seen in a search result only.

## The script and its trials

`centreline.py`, written new; no TUM code in it. Eleven tests pass on shapes with
known answers. **[measured]**

- Racing line, 1.5 m car, 5 m steps, against 18 published lines: median distance 0.09
  to 0.16 m, 95% within 1.7 m, worst 4.3 m.
- On a circle it picks the inside, where the outside is right. The missing term was
  tried: it then ran wide round hairpins, with more total curvature than the published
  lines on many tracks. Left out, and stated as a limit.
- Speed: grip chosen so that 16 dry pole laps of 2017 **[O4]** came out right on average:
  +0.3%, spread 1.4%, from -1.8 to +3.5%. Set on Shanghai alone, the other 15: +1.7%,
  spread 1.4%.
- Faults put in on purpose: the table in `heilmeier-lap`. A layout 30 m out of place
  keeps its lap time. This is the main finding: lap time is a weak test of a layout.

It differs from `circuit_check.py` in `circuit-review`, which judges a design (corners,
straights, passing places, FIA figures) and drives the middle line; this one judges the
data and finds a line.

## Not found, not read

- Suiti's thesis: no public copy, so the true error of the widths is **unknown**. No
  accuracy figure for the database was found from its makers.
- No talk by Heilmeier was found. Machine captions of an ICRA 2021 talk by Lienkamp
  exist, but are too garbled to use. Nothing here rests on them.
- The papers were read as reprinted in the dissertation. Christ's paper: only its
  module's readme. The race strategy chapters: not used.
- No track was compared with a survey here. The accuracy of any database line on the
  ground is untested.
- The agent has not been run on a real job.

## Sources

- **D** A. M. Heilmeier, *Simulation of Circuit Races for the Objective Evaluation of Race Strategy Decisions*, dissertation, TUM, 2022. [PDF](https://mediatum.ub.tum.de/doc/1647512/1647512.pdf).
- **P1** Heilmeier, Wischnewski, Hermansdorfer, Betz, Lienkamp, Lohmann, Minimum curvature trajectory planning and control for an autonomous race car, *Vehicle System Dynamics*, 2020, [doi](https://doi.org/10.1080/00423114.2019.1631455); accepted text in **D** from p. 34.
- **P2** Heilmeier, Geisslinger, Betz, A Quasi-Steady-State Lap Time Simulation for Electrified Race Cars, 2019, [doi](https://doi.org/10.1109/ever.2019.8813646); in **D** from p. 66.
- **R1** [racetrack-database](https://github.com/TUMFTM/racetrack-database) readme and all 25 tracks; LGPL-3.0; last change 2021. **R2** [laptime-simulation](https://github.com/TUMFTM/laptime-simulation) readme and 24 raw tracks. **R3** [global_racetrajectory_optimization](https://github.com/TUMFTM/global_racetrajectory_optimization) readmes.
- Code, read and not run: **C1** `spline_approximation.py`, **C2** `iqp_handler.py`, **C6** `check_normals_crossing.py` in [trajectory_planning_helpers](https://github.com/TUMFTM/trajectory_planning_helpers); **C3** `import_geojson_gps_centerline.py`, **C4** `main_opt_raceline.py` in **R2**; **C5** `racecar.ini` in **R3**.
- **O1** [OpenF1 documents](https://openf1.org/docs/), Location. **O2** [FastF1, Telemetry](https://docs.fastf1.dev/core.html). **O3** [FastF1, accurate calculations](https://docs.fastf1.dev/howto_accurate_calculations.html). **O4** 2017 qualifying from [Jolpica](https://api.jolpi.ca/ergast/f1/2017/qualifying/1.json).
- **N1** Jon Noble, [How unchanged Red Bull Ring has actually become longer](https://www.the-race.com/formula-1/how-unchanged-red-bull-ring-has-actually-become-longer/), The Race, 27 June 2025.
