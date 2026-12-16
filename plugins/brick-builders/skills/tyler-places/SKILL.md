---
# Provenance, kept out of what the model reads: A study of Wayne R. Tyler's published talk, interviews and article about his microscale LEGO National Mall at about 1:300 and 1:3000; the scale ladder, part densities and the budget-to-scale method are working values, not his.
name: tyler-places
description: Use when a real site is laid out in LEGO at microscale - getting its footprint, roads, paths, water, trees and buildings from map and aerial data, choosing the scale from a piece budget (a few hundred to tens of thousands of parts), rounding it to base plates and the stud grid, rendering buildings as massing with one characteristic, placing trees and vehicles, and, if asked, planning street and building lights.
research:
  - docs/lego/tyler.md
---

# A real site at micro: data, scale from budget, what goes on it

Units: x across and z away from the viewer in studs (8 mm), y up in
plates (3.2 mm). **S** is the scale denominator (1:S).

```
metres per stud  = 0.008 x S        (1:300 -> 2.4 m, 1:1000 -> 8 m, 1:3000 -> 24 m)
metres per plate = 0.0032 x S       (1:300 -> about 1 m, 1:3000 -> about 10 m)
```

Write the variables at the top of the brick file and report against
them:

```
# budget: PARTS=<target>  SITE=<W m x D m>  SCALE=1:<S>  STUD=<m>  PLATE=<m>
#         BASE=<W x D studs>  FRONT=<side the viewer stands on>  DATE=<what year it shows>
#         HEIGHT_X=<vertical exaggeration, 1 if none>
```

## 1. The data

Fetching contacts outside services: only with the person's go, then
with `--online`. Files land in `app/out/geo/`.

```sh
python3 -m bridge geo find "<place>" --online                        # a point and a box
python3 -m bridge geo osm --bbox S W N E --name <n> --online          # buildings, roads, paths, water, trees
python3 -m bridge geo terrain --bbox S W N E --scale <m per stud> --name <n> --online   # ground heights, one per stud
```

- `geo terrain` writes `<n>.terrain.json`: `heights`, rows north to
  south, columns west to east, in metres. With `--scale` set to the
  metres per stud, each value is one stud cell.
- `geo osm` gives footprints, road and path lines, water areas and tree
  points (`real-world-data`, `osm-structures` explain the features).
- Aerial pictures (`geo pictures`, skill `aerial-reference`) are for
  looking: sidewalks, tree lines, building roofs and the details round
  them that the map leaves out.
- Building heights are rarely in the data. Estimate from a photograph
  against something of known size (a person about 1.8 m, a storey about
  3.5 m), and say it is an estimate.
- Measure the **two or three buildings that matter** carefully; the
  rest only need to be close.

## 2. The scale from the budget

Choose the scale; do not take it from a single building.

### The ladder (working values; 1:300 and 1:3000 are his two)

| scale | 1 stud | 1 plate | a building is | a tree | vehicles | a 20 m avenue |
|---|---|---|---|---|---|---|
| 1:300 | 2.4 m | about 1 m | a facade with bands of windows, its steps, ramps and entrance; a 30 m front is 12 studs | a 1 x 1 or 2 x 2 round stack, 2 to 4 plates | 1 x 2 or 1 x 3, in several kinds | 8 studs, with sidewalks |
| 1:1000 | 8 m | 3.2 m | massing and one characteristic; 3 to 10 studs across | one 1 x 1 round plate | dropped, or a few as colour | 2 to 3 studs |
| 1:3000 | 24 m | about 10 m | one brick is the whole height; the characteristic carries it; his were 38 and 59 parts | groups: one round plate a grove | none | a 1-stud tile line, main avenues only |

1:300 is slightly larger than Micropolis (about 1:285), so micro
buildings from other builders sit with it.

### Choosing S

1. **Site area**: A = W x D metres from the box.
2. **Trial scale** from the ladder: the largest scale at which the
   signature features would read (a 1-stud feature must be at least
   0.008 x S metres across).
3. **Count a sample.** Write a 16 x 16 stud patch typical of the site
   at the trial scale (terrain, surface, a few trees; no building) and
   count it with `python3 -m bridge lego`. Working densities if no
   sample yet: 1:300 with full groundcover, trees and vehicles 0.3 to
   0.5 parts per stud²; plain ground with roads and trees 0.12 to 0.2;
   large flat areas in big plates 0.03 to 0.06.
4. **Ledger** (as in `kobe-budget`):

   ```
   layer                 per          count       total
   base + terrain        stud²        <N>         ...
   surface (roads etc.)  stud²        <N>         ...
   water                 stud²        <N>         ...
   trees                 tree         <count>     ...
   buildings             building     <each>      ...
   vehicles, lamps       each         <count>     ...
   ```

   N, the stud area, is A / (0.008 x S)².
5. **Solve for S.** Ground layers scale with 1 / S²; buildings, trees
   and vehicles do not fall below a minimum each (a signature building
   about 20 to 60 parts at 1:3000, 100 to 300 at 1:300, working). So:

   ```
   S = S_trial x sqrt( ground_parts_at_trial / (PARTS - fixed_parts) )
   ```

   If PARTS - fixed_parts is small or negative, first group trees, drop
   vehicles and take buildings to their characteristic only; if that is
   still not enough, **crop the site** (he built the monument grounds
   as one section of fifteen) rather than shrink past the point where
   the signature buildings read. Say which was done.
6. **Round.** Choose a round S near the answer (300, 500, 750, 1000,
   1500, 2000, 3000), then round the site up to whole base-plate sizes
   (multiples of 8 or 16 studs) and fill the margin with road, sidewalk
   or plain ground.
7. **Heights.** Relief in plates = (highest - lowest metres) / (0.0032 x
   S). At 1:300 a plate is a metre and no exaggeration is needed. Below
   about 3 plates of relief the terrain reads as flat: exaggerate by
   HEIGHT_X (working 2 to 3) and state it, or leave it flat and say so.
   At 1:1000 and smaller, buildings may stand taller than true for feel
   (his American History Museum at 1:3000 is taller than the real one);
   state it.

Rough guide (working): a few hundred parts is one small site at
1:3000 or one city block at 1:1000; 1,500 to 4,000 is a park or square
with its buildings at 1:1000 to 1:500, or a single block at 1:300;
10,000 and up is a monument grounds or a campus at 1:300.

## 3. The grid

- **One cell per stud.** Lay the stud grid over each map: heights
  (`tyler-terrain`), surface (grass, path or sidewalk, road, water),
  tree and lamp positions, building footprints.
- **Snap to studs.** Each tree, lamp and building corner to the nearest
  stud; a footprint edge rounds to the stud that keeps the building's
  proportion (half studs on jumpers where an odd width must centre).
- **Square to the grid.** A site turned a few degrees off the grid is
  laid square ("how do you do one degree in Lego? you don't"); state
  it. A site whose main lines are well off any axis (working: more than
  10 degrees) is turned as a whole so its main axis runs along x, and
  the turn is stated.
- **Front**: the side the place is usually seen or photographed from.
  x runs left to right for that viewer.
- **Sections.** Over about 48 x 48 studs, cut into base-plate sections
  on straight seams that follow a road or path where possible; each
  section a `section` in the file or its own file.

## 4. Surface: roads, paths, grass

- Base colour is the commonest surface (usually Green for grass);
  roads Dark Bluish Gray or Light Bluish Gray, sidewalks and paths Tan
  or Light Bluish Gray, as the aerial shows.
- Roads and paths are tiles where nothing stands on them (`fill tile`),
  plates where cars, lamps or trees will stand.
- Width in studs = real width / metres per stud, at least 1; a road
  narrower than a stud at this scale is dropped unless it is a main
  route, which keeps 1 stud.
- Roads go in before buildings: adding them later moves everything.
- Tunnels, underpasses, a ramp down to a car park or delivery dock are
  details people know; keep them where the scale allows (1:300).

## 5. Buildings as massing

At micro a building is its mass and one characteristic. Use
`tinybrick-microscale` for how each feature is rendered.

1. **Footprint** from the map, in studs; **height** from the estimate,
   in plates, rounded to the floor rhythm (`tinybrick-microscale`) at
   1:300, to whole bricks or plates at 1:1000 and smaller.
2. **Find the one characteristic** that tells this building from any
   other of its shape and colour (a triangle plan, three glass bays,
   vertical panels, a dome, a taper), and lean into it. A building made
   only as small as possible is an anonymous box: make it slightly
   larger, then let the proportions drift towards the feel until the
   characteristic reads.
3. **Order by difficulty**: right-angled slab buildings first; angled
   plans next; curved last. Curves and odd angles are approximated in
   steps; say so. Two studs either way can make the difference between
   an easy build and a hard one: try a stud larger or smaller before
   a hard construction.
4. **Details round it**, at 1:300: the entrance stair, a ramp, a
   sunken court, benches, a fountain, an oculus, a kiosk, a memorial;
   small buildings people know are there (a lodge, an outdoor stage).
   At 1:3000 these go, except a monument or statue as one small part.
5. **Glass that matters** (a glass cube, a lit hall, a glass wall
   showing what is inside): trans-clear parts. Real trans-clear plates
   come in small sizes only (he found 1 x 2 the largest usable), so
   cross three layers for strength.
6. **Statues and small monuments**: one 1 x 1 round brick or plate in
   the statue's colour, or a short stack; size before colour.

## 6. Trees

- From the map's tree points or the aerial, one per stud cell where
  there is a tree, snapped; in a dense grove, every cell or every
  other cell, by what the aerial shows.
- Working builds: 1:300, a 1 x 1 round brick trunk in Reddish Brown
  with a 2 x 2 round plate or 1 x 1 round plates in greens on top (2 to
  4 parts); vary two or three designs and two greens. 1:1000, one 1 x 1
  round plate in Green or Dark Green. 1:3000, a grove is a few round
  plates. A 2 x 2 round plate is not in the bridge's catalogue: use a
  2 x 2 plate or a cluster of 1 x 1 rounds in the file and name the
  round part in the report.
- Trees are the size reference for lamps and vehicles.

## 7. Vehicles

- At 1:300, cars and vans as 1 x 2 tiles or plates, buses and trucks
  1 x 3 or 1 x 4, in the colours seen there (taxis, buses, police,
  delivery vans); then a second round of other kinds so the roads are
  not all one vehicle. On roads, in lanes, some at junctions.
- Smaller than 1:500 (working), vehicles go.

## 8. Lights (only if asked)

The bridge cannot place lights. Plan them as the real build would use
them and write them as comments and in the report.

1. **Light map**: each lamp's position from the aerial, snapped to a
   stud, written in the file as `# light <x> <z> <kind>`; a pool of
   light about 4 to 6 studs across at 1:300 (working); floodlights on a
   monument, security lights and building lights as their own kinds.
2. **Size the lamp with the trees.** A minifigure-scale lamp is far too
   large at micro. His lamp was a small LEGO lever (base and handle) as
   the post with the smallest LED and its wire along it under shrink
   wrap; the LED dimmed with a resistor because a full-power light at
   micro lights far too large an area.
3. **Leave the hollow under the terrain** (`tyler-terrain`) for wiring,
   and power each section separately with a connector at the seams.
4. **Look at it dark**: a dark area where the real place is lit (a
   flag ring, a plaza) is a missing light.
5. Lights are an extra cost and much work; say so when offering them.
   Third-party lights are not BrickLink parts: name them in the report,
   not as `extra` lines; a lever post is an `extra` once its BrickLink
   number has been checked.

## Checks

- The scale variables at the top; the ledger adds up to the reported
  count; the budget met by scale, cropping or cuts, and which.
- Top picture against the aerial: layout right within a stud.
- Each signature building reads by its characteristic; anything taller
  than true is stated.
- Trees, vehicles and lamps sized with each other and the buildings.
