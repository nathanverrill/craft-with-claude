---
name: butler-ground
description: Sorting a laser scan into ground and everything else, and making height rasters from it - removing noise, choosing and setting a ground filter (SMRF, PMF, cloth simulation), height above ground, cell size and min, mean, max or idw, filled gaps, bridges, tunnels and overhangs, and breaklines at walls and kerbs. Use when a point cloud has no ground class, when its classes look wrong, or when a DTM, DSM or height-above-ground raster is made or doubted.
research: docs/circuit-survey/butler.md
---

# Ground from points

Whose method is whose: the noise and ground order below is from PDAL's tutorial
by Brad Chambers and the PDAL workshop. SMRF is by Pingel, Clarke and McBride
(2013), PMF by Keqi Zhang and others (2003), cloth simulation (CSF) by Wuming Zhang
and others (2016), low-point removal (ELM) by Chen and others (2012). Butler leads
the software that carries them.

## First, do you need to?

If the maker classified the ground, look at it before replacing it: a shaded
picture of class 2 only, and three cross-sections (a flat road, a wall or bank, a
bridge). National programmes check theirs. Replace it only where it fails, and
keep the maker's class in a second column.

## The order

1. **Units.** Metres in x, y and z, or every setting below is wrong.
2. **Low noise first.** A few points far under the ground pull a
   lowest-point filter down with them. ELM: in each 10 m cell a lowest point more
   than 1 m under the next is noise. Then the statistical outlier filter: 8
   neighbours and 3 deviations is the workshop's setting. Both mark class 7, they do
   not delete. Then a plain height limit for anything absurd that is left.
3. **Last returns only,** noise left out (`where`). A last return is not
   always ground: roofs and thick hedges give last returns too.
4. **Ground filter.**
5. **Look** from above and from the side. Noise below the surface shows only from
   the side.
6. **Change one setting, compare, keep the settings.**

## Which filter

| Filter | Idea | Settings that matter | Watch for |
|---|---|---|---|
| **SMRF** (start here) | opens the lowest-point surface with a growing window, then compares points with it | `window` 18 m: at least the narrower side of the largest building. `slope` 0.15: raise for steep land. `threshold` 0.5 m. `scalar` 1.25. `cell` 1 m | large halls and stands stay in as ground if the window is small; hilltops and banks go if it is too large |
| **PMF** | the older form of the idea | window 33 m, slope 1.0, distance 0.15 to 2.5 m | PDAL's own page advises SMRF in most cases |
| **CSF** | drops a stiff cloth on the upside-down scan | `rigidness` low for steep land, high for flat (default 3) **(practice)**; `resolution` 1 m; `threshold` 0.5 m | few settings to guess; cuts sharp edges, rides over deep narrow ditches |

(Numbers are PDAL's defaults, read December 2026; the window advice and the "watch for" column are general practice.)

- For a banked or embanked track: a 0.32 bank (18 degrees) is steeper than SMRF's
  default slope. Raise `slope` past the steepest bank and check the
  bank survived. **(our reasoning)**
- A **0.5 m threshold lets kerbs, low walls and parked wheels into the ground.** That is
  right for a terrain map and wrong for a road profile: take the road from ground
  points inside its own edges, then fit robustly (`butler-surface`).
- Compare two filters where it matters. Where they disagree is where to look.

## Height above ground

`height = z - ground under the point`. PDAL offers the nearest ground points
weighted by distance (`hag_nn`), a triangle through them (`hag_delaunay`, better
on slopes) or a ground raster (`hag_dem`). A wide roof has no ground
beneath: its height above ground there is guessed from the edges. `hag_delaunay`
gives 0 to points outside all the ground when extrapolation is off: do not
read that as "on the ground".

## Rasters

- **Cell:** no finer than lets most cells hold a few points. For ground at 8/m²
  that is 0.5 to 1 m. Always make a **count** band: it shows where
  heights are measured and where they are filled.
- **Which value:**

| Use | For |
|---|---|
| mean, or idw | ground and road |
| max, from first returns | tops: roofs, trees (keeps every stray point) |
| a high percentile | roofs without masts and birds |
| min | finding gaps under things; never the ground itself, it follows noise |
| stdev | finding edges, cars, and wrong ground |

- PDAL's raster writer counts points within a radius of 1.4 cells by default, so
  neighbouring cells share points: smoother, and less detailed than it looks.
  `binmode` uses each cell's own points and allows percentiles. It does not make a triangulated surface.
- Leave gaps empty first. Fill in a second file, and carry a "filled" mask.

## Bridges, tunnels, overhangs

A raster holds one height for each place. A track that crosses itself, a
footbridge or a stand's roof breaks that.

- Terrain models usually have **bridge decks removed**: the US specification demands
  it. A road over a bridge read from one dips into the river.
- Take the deck from its own points: class 17, or unclassified points within the
  deck's outline and height band. Take the road beneath from ground points at each side;
  under the deck itself the scan has few or none, so mark it filled.
- Measure upper and lower roads as **two separate runs with two separate sets of
  points**.
- Tunnels are not in an airborne scan. Levels come from the mouths, or a survey.
- Clearance = lowest deck point - road below, from points, never rasters. Scans
  from above seldom see a deck's underside: say it is the top less a thickness.

## Edges

A ground raster rounds off the top of a wall, a bank's foot, a pit wall: the
step spreads over a cell or two. A **breakline** is a line drawn along that edge
that the surface may not smooth across. Draw it from a photograph or a mapped
edge, give it heights from points on *each side separately* (within about 0.5 m,
never across), and build the surface by triangles with the line in it. Without
breaklines, stay 0.5 to 1 m in from every edge when measuring.
