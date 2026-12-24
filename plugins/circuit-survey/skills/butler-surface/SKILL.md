---
name: butler-surface
description: Measuring a road or race track's surface from laser scan points or a ground raster - height, long gradient, crossfall, camber, crown and banking at stations along a centre line, each with a plus or minus - with a script that needs no PDAL, and what airborne, vehicle and tripod scans can and cannot resolve (kerbs, bumps). Use when a track's elevation profile, slope, banking or camber is wanted from LiDAR or a height model, or when a claimed one is checked.
research: docs/circuit-survey/butler.md
---

# The surface of a road

This is not Butler's own method: he makes the tools that bring the points. The
idea used, **fit a line or plane through all points on the road rather than
subtract its two edges**, is what the road studies on the research page found to
work for airborne scans (Shams and others).

## The script

```sh
PY=<python with numpy, shapely, geopandas, rasterio; laspy to read scans>
S=<this skill's folder>/scripts/surface.py
$PY $S look  SCAN.copc.laz --box XMIN YMIN XMAX YMAX
$PY $S road  LINE.gpkg SCAN.copc.laz OUT.csv --width 12 --step 10 --window 10
$PY $S road  LINE.gpkg GROUND.tif    OUT.gpkg --width 12          # a ground raster will do, less well
$PY <this skill's folder>/scripts/test_surface.py
```

From Python, with plain arrays: `road(line, xyz, width)`.

At each station it takes the ground points in a box `window` long and `width`
less 0.5 m a side, follows the bend, fits one tilted surface, drops
points far off it (cars, kerb tops), and gives:

| Column | Meaning |
|---|---|
| `z` | height at the line, in the scan's height system |
| `gradient_pct`, `gradient_pm` | climb in driving direction, and about 95% doubt |
| `rise_to_left_pct`, `crossfall_pm` | + when the left side is higher |
| `banking_pct`, `banking_deg` | + when the outside of the bend is higher; empty on straights |
| `left_half_pct`, `right_half_pct`, `shape` | each side fitted alone: flat across, crown or dished |
| `width_seen` | share of 1 m strips across the road that hold points |
| `rough_m` | scatter about the fit: tarmac should be 0.02 to 0.05 |
| `verdict`, `why` | good, weak, none |

## Before running

- **The line must be on the road's middle** and run in driving order. A line
  2 m off takes in kerb and verge. Lay it over a photograph or an intensity picture.
- **Width** is tarmac only. Too narrow is safe, too wide is not. Where width changes,
  run in pieces.
- **Points over raster.** A raster's cells are already smoothed, share points and
  may be filled, so its scatter looks better than it is.
- **Ground points only,** or the road's own class. Never a surface model.
- Split the line at bridges and crossings (`butler-ground`).
- **Window:** 10 m for general use; 5 m in tight or fast-changing bends with dense
  scans; 20 m for sparse ones. The answer is an average over the window: it blunts
  a short crest and a banking that changes quickly.

## How sure

The plus or minus joins the fit's own doubt, the scatter from slice to slice along the
window (neighbouring points share errors), and a **swing**: a tilt that more points
do not cure, 0.02 m from edge to edge unless `--swing` says otherwise. It
dominates on narrow roads: 0.02 m is 0.4% on a 5 m strip, 0.17% on 12 m. Set it from the
scan: compare two flight strips over the same road, or use the maker's figure.

What to expect across a 12 m track, tarmac, whole width seen (made-up surface with random noise only, so a best case):

| Ground points/m² | Noise 3 cm | 6 cm | 10 cm |
|---|---|---|---|
| 2 | ±0.2% | ±0.3% | ±0.5% |
| 8 | ±0.2% | ±0.2% | ±0.3% |
| 20 | ±0.2% | ±0.2% | ±0.2% |

On a real scan of steep town streets 6 m wide, 20 ground points/m², the usual figure was
±0.5%; about half the stations were `weak`. Against surveyed roads, others found: long
gradient within 0.9% but cross slope off by 0.7 to 1.65% from an early sparse scan's
surface; with a line fitted through modern airborne points, close to vehicle scanners,
which meet ±0.2%.

- Banking of 5% or more: airborne answers it. Which way a road drains at 1.5
  to 2.5%: usually. Whether it is 2.0 or 2.3%: no.
- A change between stations smaller than the plus or minus is not a change.

## What airborne does not give

| Wanted | Airborne | What does |
|---|---|---|
| Kerb height and profile (2.5 to 15 cm, under 2 m wide) | no: a few points, each a spot decimetres wide, noise like the kerb | tripod or vehicle scanner; the maker's drawing |
| Bumps, joints, ripples | no | vehicle scanner, profiler |
| Edge of tarmac | not from height; sometimes from intensity | photograph |
| Vertical curves at crests over 50 m or more | yes, smoothed | |
| Road under trees or a deck | parts | vehicle scanner |

## Reading the results

1. Plot height, gradient and crossfall against distance, with the plus or minus as a band.
2. Go to every `none` and `weak` on a photograph. Fill only by saying so.
3. **Closed lap:** the height at the end equals that at the start. A gap
   beyond a few centimetres is a wrong line, or a bridge.
4. **Add the gradients up:** they should give the climb. If not, a wall or deck got in.
5. Crossfall should turn over smoothly between bends of opposite hand. A lone jump is
   a car, a kerb or a gully.
6. Set it against a published gradient or banking, minding how those are given:
   percent or degrees (18 degrees is 32%), steepest point or average.
