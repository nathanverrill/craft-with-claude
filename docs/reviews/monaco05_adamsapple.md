# Monaco at 0.5 m: track review by AdamsApple

> Craft with Claude · © 2026 Nathan Verrill · github.com/nathanverrill/craft-with-claude · MIT License · Not affiliated with, endorsed by or supported by Anthropic, Microsoft or Mojang.

Reviewer: agent **adamsapple** (AdamsApple's track technique: `adamsapple-review`, `adamsapple-build`,
`adamsapple-convert`; research `docs/builders/adamsapple.md`). Read only; no blocks placed.
Evidence: `track_config.json`, `track.json`, `stations.csv`, OSM `monaco.osm.json`, IGN zoom-19 tiles
(stitched with the config drawn over them), world columns read with `bridge column` and the region
reader, one voxel render.

Pictures (aerial overlays: yellow = built centre line, cyan = built edges, magenta = built pit lane middle,
orange = OSM "Voie des stands"/"Sortie des stands", red = kerbs, green = run-off edge, blue = TecPro):
- `app/out/circuit/monaco05/reviews/adamsapple_aerial_pit.png` (start straight, pits, Noghès, Pool, Rascasse)
- `app/out/circuit/monaco05/reviews/adamsapple_1.png` (voxel render over the harbour side)

## Verdict

**7 / 10: it drives like Monaco, but the pits aren't where the pits are.**
The lap is in the right streets at the right size, narrow and walled the whole way, so passing is as hard
as it should be. The edges sit on the real kerbs in every photo I checked (Casino, Massenet, hairpin,
Tabac, Pool, Rascasse). What lets it down from a flythrough is everything a race weekend adds: the pit lane
is a copy of the track pushed sideways instead of the real lane in front of the garages, there are no
garages, no gantry, no grandstands, and the kerbs are all the same length and width everywhere.

## 1. Scale: pass

- The frame is the scan's own 0.5 m raster, so the scale is right by construction; no rescale to do.
- The lap measures 3,322.5 m flat and 3,325.4 m along the road, against the official 3,337 m (−0.43% / −0.35%),
  inside the 1% check. The pole lap sits a median 1.31 m from the centre line. Nothing is kept oversize.

## 2. The place: pass, with the pit lane as the exception

All 19 corners within 10 m of MultiViewer's; the overlays show the centre line on the real carriageway at
each famous corner. The parallel-band pit lane (below) is the one part that is not on its real ground.

## Findings, ranked by flythrough and accuracy

### F1. Pit lane is in the wrong place along the straight (high)
OSM maps the real lane as `Voie des stands` (way 850261588, 357 m, oneway) and `Sortie des stands`
(way 1388331347, 81 m). Measured against the built centre line (right of travel positive):

| Built pit lane | OSM Voie/Sortie des stands |
|---|---|
| entry taper from s 2935, full at s 2975, **follows the track round Anthony Noghès** at 11.5 m | leaves at **s 2952** (block 2548 969), between Rascasse and Noghès, and runs **straight north up the quay**: +13 m at s 2963, +30 m by block 2521 912 |
| lane 8–15 m right of the centre line (middle 11.5 m) along the whole straight | **+28 to +36 m** from s 3019 to s 3251 (blocks 2521 893 → 2339 479) |
| sits in the tree median / the boulevard's other carriageway | runs along the west faces of the **race-garage tents** visible in the IGN photo (white tents on the quay, s 3030–3290 and s 0–150) |
| exit parallel inside Sainte-Dévote, rejoining by s 260 | OSM ends the Voie at the track at s 8 (a junction simplification), then `Sortie des stands` runs inside Sainte-Dévote **+10 to +14 m** from s 155 and rejoins at **s 246** (block 2410 −63); this part matches the build well |

At s 3170 the world holds the built lane at 8–15 m, a fence at 16 m, roof overhangs at 18–20 m, a building at
22 m and a plain grey road at 24–30 m (block 2372..2387, 631..627), which is where the real lane is.
Headroom over the built lane is clear (5 m over all 17,844 lane columns), and it is drivable end to end.

Fix (outcome): the pit lane follows OSM's line where OSM has it, and stays parallel only where OSM
merges it into the track.
- s 2952 → s 3251: centre on `Voie des stands`, so the entry leaves the track before Noghès and goes
  straight up the quay, with Noghès's outside left as track barrier.
- s 3251 → s 3310: ease in from +26 m to the parallel offset (OSM's own convergence to s 8 is a junction, not the lane).
- s 3310 → s 155: parallel, middle about 11.5 m right (the current band; the photo shows nothing better).
- s 155 → s 246: centre on `Sortie des stands`, rejoining on Beau Rivage at s 246 with a 40 m blend.
- Garages on the harbour side of the lane, against it (F3).

`strip.py` can only offset from the track today (`pit.offset` × ramp). Suggested config, for a script
change that sweeps the lane along a polyline:

```json
"pit": {
  "path": [
    {"from": 2952, "to": 3251, "osm_way": 850261588, "name": "Voie des stands"},
    {"from": 3251, "to": 3310, "blend_to_offset": 6.0},
    {"from": 3310, "to": 155, "offset": 6.0},
    {"from": 155, "to": 246, "osm_way": 1388331347, "name": "Sortie des stands"}
  ],
  "width": 7.0, "working_lane": 4.0, "wall": "pit_wall",
  "speed_limit_kmh": 60,
  "why": "OSM ways 850261588 and 1388331347; IGN z19 photo shows race garages lining the Voie; Monaco pit limit 60 km/h (knowledge)"
}
```
The 4 m working lane (between the fast lane and the garages) and the 60 km/h limit are from knowledge.
The pit-entry and pit-exit lines (white lines where the lane leaves and rejoins) go at s 2952 and s 246.

### F2. Grid has 20 slots; the 2026 field is 22 cars (high for accuracy)
Eleven teams in 2026 (Cadillac joined). `lines.grid.slots` should be 22 at 8 m: the grid runs from s 3314
back to s 3146.
```json
"grid": {"first": 3314, "slots": 22, "spacing": 8, "stagger": true}
```
(stagger left/right from knowledge; confirm the strip already alternates.)

### F3. No garages or paddock (high for flythrough)
Source: the IGN zoom-19 photos were flown during race build-up; the white garage tents stand on the quay
along the Voie des stands. From the photo: s 3030 → s 3290 on the harbour side of the OSM lane (e.g. blocks
2470..2530, 830..990 near Noghès; 2380..2440, 630..760 at s 3150), and more tents at s 0 → s 150 east of the
tree line (blocks ~2300..2340, 250..−20).
Size: one row, 10 m deep, 6 m high (2 storeys), white with a grey roof; 11 bays of about 12 m (knowledge).
```json
"garages": {"from": 3030, "to": 3290, "side": "right", "against": "pit", "depth": 10.0, "height": 6.0,
            "bays": 11, "colour": "white", "why": "race tents in IGN z19 photo along OSM Voie des stands"}
```

### F4. Kerbs are one generic shape everywhere (medium)
Every kerb is 1 m wide, 27 m at the apex and 22 m at the exit. That reads as generated from above.
- **Swimming Pool (T13/T14, s 2502–2577; T15/T16, s 2671–2739):** the real ones are wide flat kerbs the
  drivers use fully; make them 2 m wide, apex 20 m.
- **Nouvelle chicane (T10/T11, s 2057–2162):** 1.5 m apex kerbs plus a raised yellow "sausage" row behind
  each apex (yellow_concrete in the reserved set, 0.5 m) (knowledge).
- **Fairmont hairpin (s 1228–1273):** the apex kerb wraps the island; 2 m on the inside, 40 m long.
- **Rascasse (s 2895–2925) and Noghès (s 2985–3005):** add the inside (right) apex kerb at Noghès (none in config); it ends where the pit entry leaves.
```json
{"from": 2502, "to": 2522, "side": "left", "width": 2.0, "corner": 13, "where": "apex"},
{"from": 2532, "to": 2552, "side": "right", "width": 2.0, "corner": 14, "where": "apex"},
{"from": 2984, "to": 3004, "side": "right", "width": 1.0, "corner": 19, "where": "apex"}
```

### F5. The Nouvelle chicane escape road bends with the chicane (medium)
The run-off (right, 12 m, s 2055–2100) is offset from the curving centre line, so it swings north towards
the gardens (overlay). In the world at s 2075–2095 it is asphalt out to 15–18 m with TecPro at the end.
The real escape road goes **straight on** from the braking zone on the approach heading (~258°) and rejoins
after the chicane. Fix: a straight band 10 m wide from s 2050 on the approach bearing for 70 m, rejoining
at s 2150, with TecPro across its far end.
```json
"escape_roads": [{"from": 2050, "rejoin": 2150, "heading": "approach", "width": 10.0, "length": 70.0,
                  "end_barrier": "tecpro", "why": "Nouvelle chicane, straight on (knowledge); photo shows car park, non-race day"}]
```
Sainte-Dévote's run-off (left, 8 m, s 160–215) has the same curve; the real one is a short straight run
towards the Sainte-Dévote chapel. Lower priority: it lands in the right place.

### F6. Start gantry and lights missing (high for flythrough)
Over the start line at s 0 (block 2271 345), spanning both barriers (~15 m), posts outside the barriers,
underside at least 6 m over the road (12 blocks; the 5-block rule is met), a lights panel of 5 columns of
red lights over the middle. Source: knowledge. A second, slimmer gantry at the finish if the FIA map
confirms the lines differ (README: not yet checked).
```json
"gantry": {"s": 0, "clear": 6.0, "span": "barriers", "lights": 5, "why": "knowledge"}
```

### F7. Grandstands missing (high for flythrough)
Positions where the IGN photo shows open paved quay beside the track (all sizes from the photo's open
area; names and seat counts from knowledge, to check against the FIA event map):
| Where | Side | Station | Size (L × D × H) |
|---|---|---|---|
| Tabac to the Pool, Quai Albert 1er | left (harbour) | s 2400–2500 | 90 × 15 × 10 m |
| Pool exit to Rascasse, the big quay | left (harbour) | s 2720–2860 | 130 × 20 × 12 m |
| Sainte-Dévote outside | left, behind the run-off | s 120–160 | 40 × 10 × 8 m |
| Start straight, opposite the pits (Prince's box in the middle) | left | s 3200–3300 | 100 × 8 × 8 m |
Each set back 3 m behind the debris fence, a roof on the larger ones.

### F8. Barriers: right kinds, a few missing (medium)
- Default armco + debris fence round the lap: right for Monaco.
- **Noghès (s 2980–3010, left/outside of this right-hander):** no TecPro; add it. The inside (right) is where the real pit entry peels off, so the inside barrier ends at s 2952 once F1 is done.
- **Massenet (s 735–775):** TecPro on the right, i.e. the outside of a long left: correct.
- **Tunnel (s 1493–1866):** concrete both sides; the sea side has openings in reality, fine as walls for now.
- **Pit-lane outer fence** at 16 m (s 3170) stands where the real lane is; it moves with F1.

### F9. Small finish and data issues (low)
- **Roofs with nothing under them** next to the built pit lane: block 2360 635 (smooth_stone, y 10–11) and
  2364 634 (terracotta, y 11–12), air down to y −6. Either a real canopy (OSM has `building=roof` near
  block 2237 417) that needs posts, or a scan roof spread past its walls. Check after F1 moves the lane.
- **`stations.csv` widths** are OSM defaults (4.5/5.25 m), not the built config widths (e.g. 7.0/5.5 at s 0).
  A reviewer reading the csv will misjudge widths: write the config's widths into it.
- **Braking boards** at Noghès (T19, onset s 2939 in the notes) are absent; add 50 m on the outside.

## What already works (keep)
- Widths sit on the photographed kerbs at Casino, Massenet, the hairpin (the +2 m shift was right), Tabac,
  the Pool and Rascasse.
- Hard to pass, as it should be: walls everywhere, no wide run-off except where Monaco has it.
- Climb and tunnel grade drive smoothly (steepest 11.8%, road level across).
- The pit lane is drivable and clear overhead, with its markers; only its line is wrong.

## Top five fixes
1. Pit lane on OSM's Voie des stands (s 2952–3251) and Sortie des stands (s 155–246), parallel only between.
2. Garages along the harbour side of that lane, s 3030–3290, from the photo's race tents.
3. Start gantry and lights at s 0, plus 22 grid slots (2026 field).
4. Grandstands on the quays at s 2400–2500 and s 2720–2860, Sainte-Dévote and opposite the pits.
5. Kerbs by corner: wide flat Pool kerbs, chicane sausages, the hairpin island kerb; the Nouvelle chicane
   escape road straight on.

## Round 2

Reviewer: agent **adamsapple** again, read only, on the world as of 2026-12-20 (after README steps 15–26 and
the landmark rounds 5–7). Evidence: `track_config.json`, `raceday.json`, `pit.json`, `track.json`,
`checks.json`; world columns read with `bridge column` (cross-sections every few metres, top-down maps);
the IGN z19 tiles on disk resampled to blocks with the track centre (yellow), the built pit centre (magenta)
and OSM's Voie/Sortie des stands (orange) drawn over them; the pole-lap `playback check` re-run on today's
world; three new renders.

Pictures:
- `app/out/render/aa2_pitentry.png` (Noghès and the pit entry from the south-east)
- `app/out/render/aa2_pitstraight.png` (the garages and the lane from the harbour side)
- `app/out/render/aa2_rightedge.png` (eye height on the grid at s 3200, looking right)
- `app/out/circuit/monaco05/reviews/adamsapple2_entry_world.png` / `_entry_photo.png` (pit entry, world top-down and photo, same box: blocks 2465..2575, 895..975)
- `app/out/circuit/monaco05/reviews/adamsapple2_pits_photo.png` (photo of blocks 2270..2470, 430..800 with the lines)

### Verdict

**7.5 / 10: the race weekend has arrived, but the start straight has lost its right-hand wall.**
Nearly every round-1 fix is in and measures right: the lane is on OSM's line, 11 garages with cars, a
22-car grid, the gantry, five stands, kerbs by corner, the chicane escape road straight on, and the pole
lap runs clean on the built road. What holds it back is what moving the lane left behind: from Noghès to
the grid the track's right edge has no barrier at all, and the first thing beside it is a three-storey
apartment block standing where the photo shows the race tents. Monaco is walls on both sides; this is
the one stretch where it isn't, and it is the stretch every camera sees.

### 1. Scale: pass (unchanged)
Lap 3,322 m flat, −0.43% of 3,337 m (`checks.json`); nothing rescaled since round 1.

### 2. The place: pass, pit question below
19 of 19 corners within 10 m. The built pit centre lies on OSM's Voie des stands from s 3003 to s 3251
(0–3 blocks off in the photo overlay), blends to the 12 m band by s 3300, and follows the Sortie des
stands from s 142 to s 247: round-1 F1 as written.

### What is now right (checked in the world)
| Round 1 | Now | Evidence |
|---|---|---|
| F1 pit lane on OSM's line | done | `pit.json` offsets +28..+35 m from s 3015 to 3240, as OSM; lane surface (basalt over tuff) at 24–33 m in cross-sections at s 3170 and 3200 |
| F2 22 grid slots | done | 22 yellow-fronted boxes at s 3146..3314 every 8 m, alternating sides (slot 13, s 3250, sits under a 5.5 m-clear span) |
| F3 garages | done, s 3160–3290 | garage rows behind the lane at 33–45 m (s 3170), cut to 6 m deep where the pool is behind (s 3260); team colours, booms, cars |
| F4 kerbs by corner | done | measured red-kerb widths: Pool T13 left 2.0 m, T14 right 2.0 m, hairpin island 2.0 m, Noghès right apex 1.0 m; chicane apexes 1.5 m with 0.5 m yellow sausages |
| F5 chicane escape road | done | top-down map: a straight asphalt band west from the braking zone, rejoining after T11, TecPro at its end; the old curving run-off given back |
| F6 gantry | done, at s 15 | beam at y 8–9 over road at −9: 8 m clear, the full width |
| F7 grandstands | 5 built (I asked for 4) | harbour stands Tabac–Piscine and Piscine–Rascasse, Piscine T15–16, Sainte-Dévote, Casino; rebuilt where the scan saw the race-time stands, which beats my knowledge |
| F8 TecPro at Noghès | done | `barriers`: left 2980–3010 |
| Drivable | still pass | `playback check` re-run today: 0 blocked stations, 0 ceilings under 2.5 m, 0 off the road over 6,958 cells; clearance check 0 low cells |

### What is still wrong, ranked by flythrough and accuracy

#### R1. No barrier on the right of the start straight, s 3005–3285 (high: safety, look, racing)
`barriers` still has `{"from": 2965, "to": 235, "side": "right", "kind": "none", "why": "pit wall stands
between track and pit lane"}`, written when the lane was the 12 m band. With the lane now 28–35 m away the
pit wall follows the lane, and the track itself has nothing. A wall scan (2 m of solid within 4.5–9.5 m
right, trees not counted) fails at 57 of 77 stations from s 2940 to 3320; the runs are s 3005–3030,
3040–3060, 3100–3110 and 3120–3285 (where it "passes", it is an earth bank or a building wall). At s 3200
the cross-section is: kerb line 5.5 m, one block of stone bricks at road level, paving, a planter, then a
building wall at 13.5 m (`aa2_rightedge.png`). A car that runs wide on the straight drives into the trees.
Fix: split the `none` entry so it covers only where the lane is beside the track:
```json
{"from": 2965, "to": 3005, "side": "right", "kind": "none", "why": "pit entry peels off"},
{"from": 3005, "to": 3290, "side": "right", "kind": "armco_fence", "gap": 0.5,
 "why": "lane is 28-35 m away on OSM's Voie; the track needs its own wall (adamsapple round 2)"},
{"from": 3290, "to": 235, "side": "right", "kind": "none", "why": "pit wall stands between track and pit lane"}
```
Gain: the straight is walled like every other metre of Monaco, and the grid reads as a grid.

#### R2. An apartment block stands between the track and the pit lane, on the race tents' footprint (high: flythrough)
The photo (`adamsapple2_pits_photo.png`) shows, from the track outwards: the plane trees, a grey strip,
long white **tents** (blocks ~2320..2375 × 480..600, and a bigger one at ~2423..2517 × 790..890 by Noghès),
then OSM's Voie along the tents' east face, then the pool. In the world the tents' footprint is a
scan building given a town facade: smooth-quartz walls, brick-red bays, windows and shutters, roof at
y 11–13 (9–10 m over the road) with an overhang left floating (round-1 F9: blocks 2360 635 and 2364 634,
roof at y 11–12 over 8.5 m of air, still there). From the grid it looks like a residential street, not a
paddock.
Fix: take those footprints out of `buildings.py` (they are race structures, like the stands raceday.py
already rebuilt) and have `raceday.py` put back what the photo shows: low white structures, 5 m high, flat
white roofs, no windows, open on the lane side; with R1's fence in front. Gain: the whole s 3030–3290
stretch reads as pit and paddock from the track, from the harbour and from the air.

#### R3. Which side of the tents is the lane? (high for accuracy; check before moving anything)
I said in round 1 the lane runs "along the west faces of the race-garage tents"; the overlay shows OSM's
Voie on their **east** faces, with the garages now built on the bare quay east of it. Garages open on the
lane and the pit wall stands between lane and track, so the photo fits two readings: (a) the tents are
paddock or hospitality and the garages are the permanent row on the pool side (the build now), or (b) the
tents are the garages, the race lane is the grey strip between the trees and the tents (about 12–18 m right
of the centre line, close to the old band), and OSM's Voie is the service road behind them. I cannot settle
it from the everyday photo and fetched nothing. Fix: check one race-day aerial or the FIA circuit map, then
keep (a) and do R1 and R2, or under (b) put the lane on the grey strip, the garages on the tent footprints
and the pit wall back at the track edge (which also covers R1). Gain: the one big part of the circuit
that is not yet sure of its ground becomes sure.

#### R4. Pit entry: a dead-end stub, and the pit-entry line is painted across it (medium)
Between s 2961 and 3000 the lane's stations come from projecting the track round Noghès, so `pit.json`
swings west to block 2484 944 and back east to 2521 908 (a loop in the magenta line). In the world that is
a paved stub about 25 × 15 m on the inside of Noghès, with ragged grey edges, off the lane's real path
north (`adamsapple2_entry_world.png`, `aa2_pitentry.png`). The s 2980 line ("pit entry: speed limit starts")
lies across the stub at x ≈ 2494, so a car on the lane never crosses it.
Fix: sweep the lane by arc length along OSM's way from where it leaves the track (block ~2533 965) instead
of by track station there; give the stub's cells back to the ground (`restrip.py`); paint the speed-limit
line across the lane where it turns north, near block 2522 930. Gain: a clean single-lane entry, and the
line where a driver meets it.

#### R5. Pit exit open to the track before Turn 1, s 145–185 (medium: racing)
From s 145 to 185 the exit lane's asphalt starts at the track's white line with no wall (cross-section at
s 170: track edge 5.5 m, lane 6–14 m, nothing standing); the wall comes back by s 195 at 8.5 m. A car can
use the exit lane to straight-line the braking zone for Sainte-Dévote. Fix: carry the pit wall (or a 1 m
concrete wall) along the exit lane's track side to ~s 230, opening only where the lane merges (s 230–247).
Gain: Turn 1 is braked for, not cut.

#### R6. Small finish and data items (low)
- **Gantry at s 15, start line at s 0, pole box at s 3314:** the lights hang 23 m ahead of pole. Put the
  gantry over the painted start line (or move the line to s 15 and the grid with it) so they agree.
- **No stand opposite the pits** (left of the straight). Only if a race-day source shows one there.
- **`stations.csv` widths** are still OSM defaults (4.5 m); write the config widths in (round-1 F9).
- **Wall gap at s 3295–3305**, where the lane's blend meets the band: covered if R1 runs to s 3290 and the
  band's pit wall starts there.

### Top fixes
1. R1: armco and fence on the track's right, s 3005–3290 (one config change, re-run the strip's barrier pass).
2. R2: the tent footprints rebuilt as low white paddock structures instead of a town block; floating roof gone.
3. R3: settle the lane's side of the tents from one race-day source before more pit work.
4. R4: pit entry swept along OSM by arc length; stub returned; speed-limit line on the lane.
5. R5: wall between the pit exit and Turn 1 to s 230.

With R1, R2 and R4 done (and R3 confirming the current side) I would score it 8.5–9.
