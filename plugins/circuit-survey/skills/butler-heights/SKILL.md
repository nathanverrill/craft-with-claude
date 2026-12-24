---
name: butler-heights
description: Heights of what stands on the ground, from laser scan points or surface and ground rasters - buildings by outline (which percentile, from which ground), grandstands, canopies, walls, barriers, bridges and trees - with a script for buildings, and checking scan heights against surveyed points, flight strips or known sizes. Use when building, roof, stand, wall or tree heights are taken from LiDAR or a DSM and DTM, or when scan heights must be proved.
research: docs/circuit-survey/butler.md
---

# Heights of standing things

Butler's own demonstration is the short form: pick the window, read the points,
compute height above ground, take the building's top. The percentiles are from the
Dutch national 3D building model (Peters, Dukai and others). `gis-heights` holds
the basics: which surface, which height system.

## Buildings

```sh
$PY <butler-surface folder>/scripts/surface.py buildings OUTLINES.gpkg SCAN.copc.laz SCAN.copc.laz OUT.gpkg
$PY <butler-surface folder>/scripts/surface.py buildings OUTLINES.gpkg DSM.tif DTM.tif OUT.gpkg
```

From points it uses class 6 for roofs (`--classes`) and class 2 for ground. The outline
is drawn in by 1 m; the ground is a ring 0.5 to 4 m outside, clear of other buildings.

**Which number is "the height"?** Say which you give:

| Wanted | Take |
|---|---|
| One block of the right bulk | 70th percentile of roof points (the Dutch model's choice) |
| Flat roof level | the median, if `roof_p90 - roof_p50` is small |
| Ridge | 90th percentile, or the top once masts are ruled out |
| Highest thing | the maximum, after looking at what it is |
| Eaves | the lower edge of the roof's own points; not a percentile of the whole |

**From which ground?** The script counts from `ground_low`, the 5th percentile
round the building, as the Dutch model does. On a slope that is the downhill side, and the
same roof is lower from uphill: it gives `ground_mid` and `ground_high` too. Keep
the roof's level above sea level as the main fact; the height follows.

- **Stepped or mixed buildings** (`pitched or stepped roof`): split the outline where the
  roof jumps. The Dutch model keeps parts apart when they differ by 3 m or more.
- **Outlines:** ground outlines and roofs differ by the overhang, and maps can be off a metre or
  more. Lay them over the height raster first and shift if all are off one way.
- `under 2 m tall` or `few roof points` mostly means built or demolished since
  the flight, or an outline in the wrong place.
- Glass, water and very dark roofs return little: gaps are not courtyards.

## Grandstands, canopies, walls

- **Open stand:** a sloping plane, not a roof. Fit front row and back row
  separately; give both heights and the depth. Seats and people add up to 1.5 m.
- **Covered stand:** the scan sees the canopy. The seating beneath shows only at
  the open side. Give the canopy; mark the rest inferred.
- **Temporary stands, barriers and tyres** are there on the flight date only.
- **Walls and barriers:** 0.3 m wide is one point or none across at 8/m². Take the
  highest points within 0.5 m of a mapped line, along 5 to 10 m, less the ground on
  *each* side (retaining walls have two answers). Expect it low rather than high.
  Fences and catch nets barely show.

## Trees

Highest points in a patch less the ground there: tops are missed between pulses,
so heights come out somewhat low, more so with sparse scans. Winter scans show
trunks and good ground; summer ones show crowns and poor ground. To count trees, find
peaks of the canopy with a window about as wide as a crown; crowns that touch
merge, so give a count as a range. PDAL has a tree-separating filter after Li
and others (`filters.litree`).

## Proving heights

1. **Surveyed points** on hard, open, level ground, in an even patch at least five
   point spacings wide. Compare each with a surface through the scan points round
   it, not with the nearest point. Thirty or more for a tested accuracy
   (`gis-check`); fewer is an indication.
2. Report **mean difference** (a shift: height system, geoid, survey epoch) and
   **spread** (noise) apart. A constant decimetre or a constant of tens of metres is a
   height system, not a scan error.
3. **Strip against strip** over the same road: tells relative agreement, and catches a
   tilt. It cannot catch an error both strips share.
4. **Known sizes:** a sports pitch or still water is level; a bridge has a
   posted clearance; a container is 2.6 m.
5. **Raster against points:** in the trial here, roofs from the maker's surface raster matched
   the points within 0.4 to 0.5 m for nine buildings in ten, but the ground beside buildings differed by up
   to several metres on a steep site. Ground filled between buildings is a guess: use points there.

A difference between scan and check under the two accuracies combined proves
nothing either way.
