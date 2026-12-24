---
name: footman-surface
description: Making a clean drivable road surface from a laser scan, height raster or survey of a circuit - ground separation, holes, spikes, ground behind barriers, camber, crown, off-camber corners, and telling real bumps from scanner noise - with a script that reads cross sections. Use when a racing surface is built, or when a track's slopes, banking or bumps are taken from height data or checked.
research: docs/circuit-survey/footman.md
---

# The drivable surface

Marks as in `footman-method`: **[Q]** Q3D Studios, **[O]** another track maker,
**[P]** general practice.

## Why not drive on the raw scan?

A scan holds parked cars, people, gaps in the scanner's own shadow, stray
points and billions of points nobody can work with. **[Q]** So most makers lay their
own surface over it. (Engineering simulators can feed the tyre model the 1 cm data
itself, **[O]** but only from a survey-grade scan.) Two layers:

- **The ground (conform) surface:** cleaned scan, meshed. Nobody drives on it.
  It answers one question, the height here. **[Q]**
- **The road:** a tidy ribbon drawn in plan between the edges, then dropped onto
  the ground. Its rows run across the track, closer in bends. **[Q]** It gives clean
  edges, even spacing and a joint exactly at each white line.

"By hand" means a person decides where the edges are and what is real. The
heights still come from the data: never lift or smooth the road by eye to make it
look right. **[P]**

The picture and the physics may use different surfaces, but they must line up.
**[Q]** In Q3D's case they supply the slow shapes, and the team adds the fine
bumps. **[Q]**

## Making the ground

1. Split into zones; separate ground from the rest; filter noise. **[Q]**
2. Remove cars, people and equipment. A second pass, if there is one, may show
   the road beneath. **[P]**
3. Fill holes so the contours carry on through. **[Q]** Keep a mask of what was
   filled: it is inferred. **[P]** Over about half a road width, find a second
   source or say it is a guess. **[P, working value]**
4. Draw the slope of the last good ground outwards behind the barriers, so that
   barriers, fences and trees have something to stand on. **[Q]** Never report
   heights from it. **[P]**
5. Look with height exaggerated 20 times. **[Q]** Spikes, steps between passes and
   camber appear at once.
6. Cut out a spike and rebuild the inside from its rim. **[Q]** First ask whether
   it is real: a drain, a kerb end and a manhole are. **[P]**

## Reading camber, crown and bumps

| Shape | Size across or along | Where it is read |
|---|---|---|
| Grade, crests, dips | tens of metres along | the centre profile |
| Cross slope (camber, banking) | the road's width | a straight fit to each section |
| Crown | the road's width | how far the middle stands above the edges |
| Bumps, joints, patches | under about 5 m | what is left after the slow shapes |
| Grain and scanner noise | centimetres | never as single bumps |

- Name the sign: which side is higher, looking which way. Then say whether each
  corner is banked or off-camber.
- Streets have crowns, gutters and cross-overs where the lap changes side of the
  road. Do not flatten them to one slope. **[P]**
- Let cross slope change gradually between sections. A jump in one section is
  nearly always a spike, a kerb caught in the width, or a join in the data. **[P]**

### Bump or noise?

- Neighbouring points matter more than absolute position. 1 cm wrong over 100 m
  is 0.01% of grade; 1 cm wrong between two points a hand apart is a false bump.
  **[O]** Data noisier than the bump sought has no value for it. **[O]**
- For handling, one simulator maker asks for a point every 5 cm, precise to
  under 2 mm; for ride, every 1 cm and under 1 mm. **[O]**
- Measure the noise on a patch known to be flat and smooth. **[P]**
- Keep a bump if it stands clear of the noise **and** at least one is true: it is
  in two passes, it runs across the road like a joint, or drivers or onboard
  video show it at the same place. **[P]**
- Never invent bumps to add feel. If the data cannot show them, leave the road
  smooth and say so.

## What the source really gives

| Source | Expect | So |
|---|---|---|
| Survey-grade scan from a car | makers state 1 mm to 1 cm **[O, Q]** | shape, kerbs and bumps |
| Drone scan or photographs with ground control | a few cm **[P]** | shape and camber, large kerbs |
| National aerial LiDAR, 0.5 to 1 m cells | about 5 to 20 cm; read its own report **[P]** | grade, strong camber; no kerbs, no bumps |
| Aerial photograph, drawings without levels | nothing | say "height unknown" |

A 5 cm error between the two edges of a 12 m road is 0.4% of cross slope.

## The script

```sh
PY=<python with GeoPandas, rasterio>; S=plugins/circuit-survey/skills/footman-surface/scripts/track_sections.py
$PY $S GROUND.tif CENTRELINE.gpkg --width 11 --noise 0.02 --csv sections.csv --png sections.png
```

It reads a height raster in a metric grid (not points: grid them first) and
gives, every 5 m: height, grade, cross slope, crown, banked or off-camber, holes
and spikes. For the lap it says whether short bumps rise above the noise. It
changes nothing. `--png` needs matplotlib and draws sections at 20 times height.

- Keep `--width` inside the white lines, or kerbs read as crown and spikes.
- On made surfaces with random noise, cross slope came back within 0.04% (10 cm
  cells, 2 cm noise) and 0.25% (1 m cells, 5 cm noise), crown within 4 and 23 mm.
  Real scan errors run together over metres, so expect worse.
- A clean result shows the raster is tidy, not that it is true. For that, use
  checkpoints from something better.
