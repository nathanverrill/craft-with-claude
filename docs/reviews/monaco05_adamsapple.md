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

## Round 3

Reviewer: agent **adamsapple** again, read only, on world-v11 as of 2026-12-20 (after the strip rewrite and
the tunnel-dressing and ads passes). Evidence: `track_config.json`, `raceday.json`, `styles.json`, `pit.json`,
`playback_check.json` (0 blocked, 0 low, 0 off-road over 6,958 cells); world columns read with
`bridge column` (cross-sections every metre, a 1 m wall scan both sides of s 2940–240, top-down block maps);
the IGN z19 tiles resampled to blocks with the built centre (yellow), built pit centre (magenta) and OSM's
Voie/Sortie des stands (orange); four new renders. The round-2 question of the lane's side is now settled
by the FIA Formula 1 Race Director's 2026 Monaco Grand Prix event notes, Document 7 of 04 June 2026,
"Circuit Map, Pit Lane Drawing, Emergency Exits Map and Red Zone"
(`app/out/sources/fia/monaco/2026_circuit_pit_lane_maps.pdf`, © Formula One World Championship Ltd / FIA,
reference only), page 3 "Pit Lane - 2026 Monaco Grand Prix".

Pictures:
- `app/out/render/aa3_pitstraight.png` (the round-2 harbour-side camera, for comparison)
- `app/out/render/aa3_lane.png` (eye height in the lane at s 3280, looking back to the entry)
- `app/out/render/aa3_footbridge.png` (driver's eye at s 3020 towards the s 3040 footbridge)
- `app/out/render/aa3_pitentry.png` (the round-2 pit-entry camera)
- `app/out/circuit/monaco05/reviews/adamsapple3_pits_world.png` / `_pits_photo.png` (blocks 2270..2480 × 400..900)
- `app/out/circuit/monaco05/reviews/adamsapple3_garages_world.png` / `_garages_photo.png` (blocks 2290..2420 × 470..690)
- `app/out/circuit/monaco05/reviews/adamsapple3_entry_world.png` / `_entry_photo.png` (blocks 2465..2585 × 880..985)

### Verdict

**8.0 / 10: the straight is walled and the entry is clean, but the garages are on the wrong side of the lane.**
Every round-2 fix I could measure is in. The FIA drawing then answers my open question, and the answer is
neither reading I offered. From the track outwards it runs: the track, the **F1 garages** block, then the pit
lane, with the fast lane on the outside (harbour side). The built order is: the track, its new armco, the
plane trees, the new white paddock structures, a pit wall, the lane, and the **garages on the pool side**.
The lane itself is right, on OSM's Voie des stands. The garages face it from the wrong side. Everything else on
this stretch now reads as Monaco on race morning, so this is the one big inaccuracy left. It sits where
every camera looks.

### 1. Scale: pass (unchanged)
Lap 3,322 m flat, −0.43% of 3,337 m. The FIA map gives "circuit centreline length 3.337 km", the same
figure I measured against in rounds 1–2.

### 2. The place: pass; pit order fails (R1)
Corners unchanged (19 of 19 within 10 m). FIA's start and control lines sit together on the straight,
opposite the Piscine entry. The built s 0 (block 2271 345) is opposite T13/T14, which matches.

### What is now right (checked in the world)
| Round 2 | Now | Evidence |
|---|---|---|
| R1 track's right wall s 3005–3290 | done | `barriers`: `none` 2965–3005, `armco_fence` 3005–3290, `none` 3290–235. At s 3200: kerb line 5.5 m, a 1 m concrete base with fence to 3 m at 6 m (`aa3_lane.png`, `fix_grid.png`). 1 m wall scan, right side s 3005–3290: walled except one-station misses where a one-block wall runs diagonally, and under the s 3040 footbridge, where its piers stand in for the wall |
| R2 town block out, paddock in | done | scan ids 223/226/238/240/258 in `styles.json` paddock. At s 3200–3220: flat smooth-quartz roof at y 3 (about 5 m over the paving) from 14 to 21 m, no windows. The old floating roof at blocks 2360 635 / 2364 634 is now part of that paddock roof, with no town facade under it. From the harbour it reads as a white race arcade along the trees (`aa3_pitstraight.png`) |
| R3 which side of the tents | answered by FIA (see R1 below) | the lane on OSM's Voie is right. The garages belong on the track side of it |
| R4 pit entry | done | no paved stub inside Noghès: blocks 2465..2512 × 900..960 are paving and a grey pad, with no asphalt. The lane leaves after Rascasse, runs west at z 941–950, turns north at x 2516–2532 and follows the orange line north. A wall separates it from the inside of Noghès (blocks 2513..2531 × 950..960). FIA's order (pit entry after T18, Safety Car Line 1, the 60 board where the lane splits) holds. The speed-limit line is the exception (R3) |
| R5 pit-exit wall | done | 1 m wall (two ad-coloured concrete blocks) at 6 m right at s 170 and s 230, armco plus pit wall at 8 m at s 200. Scan s 140–240 walled at every station to s 232, open from s 233 where the lane merges |
| Boxes, garage order, lights, posts | done | 11 boxes s 3160–3290. Garage colours from the entry end: McLaren, Mercedes, Red Bull (blue at s ~3190), Ferrari (red at s ~3200) … Aston Martin (green at s ~3240) … Cadillac at the exit end: the FIA order. Gantry at s 15 with five lamp pairs (green glass under), 5.5 m clear. 24 marshal posts keyed to FIA post names |
| Drivable | still pass | `playback_check.json` 0/0/0 over 6,958 cells; `checks.py` 6/6 |

### What is still wrong, ranked by flythrough and accuracy

#### R1. The garages are on the wrong side of the pit lane (high: accuracy, the most-seen stretch)
FIA page 3 draws the pit lane leaving the track after T18 and running on the harbour side of the straight,
with the **F1 GARAGES block between the straight and the lane**. The lane rejoins beside the control
line, and the pit-exit warning arrows sit at the garages' exit end. The box table under the drawing lists
FAST LANE, then the boxes, then the garage row: fast lane outermost, boxes against the garages. The IGN photo
agrees. The long white tents (blocks ~2320..2374 × 470..590) stand between the trees and OSM's Voie, with the Voie
along or just inside their east edge (`adamsapple3_garages_photo.png`). The tents are the garages.
In the world (`adamsapple3_garages_world.png`, cross-section at s 3200): track edge 5.5 m, armco 6 m, paving
and trees 7–13 m, paddock roof 14–21 m, pit wall and fence 23 m, lane 24–33 m (basalt over tuff, on OSM),
**garages 34–45 m** under a light-grey roof at y 9, opening west onto the lane, then the pool deck.
Garages, boxes and fast lane are mirrored about the lane.
Fix: keep the lane where it is and mirror the pit dressing about it. Put the garage row on the paddock
footprint between the track wall and the lane (about 13–24 m right at s 3200, narrowing to 13–19 m at
s 3260). Make it 8–10 m deep where the room is short, back walls to the track, doors facing east onto the
lane. Paint the boxes on the lane's west half and the fast lane on its east half. Take the pit wall off the
garage side and keep the track's armco as the garages' back fence. On the pool side, give the quay back to
what the photo shows (pool deck, the dark block at ~2370..2400 × 540..590); the low white structures can go
there if the paddock should stay. While moving them, follow FIA's units from the entry end: FIA, FOM, FIA,
then McLaren … Aston Martin, one empty unit, then Haas … Cadillac (13 team and officials' units, not 11).
`raceday.json` garages `side`, `pit.lanes` (fast lane side) and `outer_wall_off` are the levers, plus the
paddock footprint. Gain: the pit complex matches the race director's own drawing, and from the grid the
wall beside you is the back of the garages, as on TV.

#### R2. Pit-wall gap where the lane meets the band, s 3295–3309 (medium: safety)
A 1 m scan on the right finds nothing standing between 4.5 and 10 m for 15 consecutive metres, s 3295–3309.
At s 3300 (under the s 3300 footbridge) the lane's asphalt runs from the track's white line at 6 m straight
into the lane at 7–13 m. This is round-2 R6's gap, still open: the armco stops at s 3290 and the band's pit
wall does not start until about s 3310. Fix: run the `armco_fence` entry to s 3310, or start the pit wall at
s 3290. Gain: no hole into the lane beside pole position.

#### R3. Pit-lane lines (medium: rules, low look)
- The **s 2980 "speed limit starts"** line is not in the world. Between blocks z 870 and 972 the only line
  across the lane is at x 2557 (track s ~2948), which is Safety Car Line 1 at s 2945. The direct
  OSM sweep for s 2952–3012 probably gives those cells an s that never lands within 0.25 m of 2980. Fix: paint it
  by the lane's own arc length, across the lane near block 2524 935, where the lane turns north and the
  FIA "60" board stands.
- **Pit exit at s 150:** FIA draws the pit-exit line (and the end-of-limit board) at the control line,
  about 30 m past the garages' exit end (the same 30 m the build has from s 3290 to s 0). The lane
  then runs on as the exit road to Safety Car Line 2. Fix: move "pit exit: speed limit ends" to about
  s 5–10. The f1 agent should decide whether the exit lights follow it. The drawing is schematic, so treat
  this as about ±10 m.

#### R4. Small finish and data items (low)
- **Gantry s 15, start line s 0, pole box s 3314** still disagree (round-2 R6). FIA's start and control
  lines coincide, so hang the lights over s 0.
- **Paddock roofs over the bank at s 3100** stand only 2–4.5 m over the rising ground (roof at y 4–6, ground
  −6 to −2). This is moot if R1 puts garages there; otherwise level the floor or lift the roof.
- **`stations.csv` widths** are still 4.5/4.5 m (e.g. s 0, s 3200). Write the config widths into it (rounds
  1–2).

### Top fixes
1. R1: mirror the pit dressing about the lane. Garages (with FIA/FOM units and the empty unit) between the
   track wall and the lane, doors east; boxes on the west half and fast lane on the east half; pit wall off
   the garage side.
2. R2: close the s 3295–3309 hole between the track and the lane.
3. R3: the 60 line painted on the lane at the Noghès turn, and the pit-exit line moved to the control line.

With R1 and R2 done I would score it 9.

## Round 4

Reviewer: agent **adamsapple** again, read only, on world-v11 as of 2026-12-20 (after the pit mirror, the
clearance floor and the lane lines). Evidence: `track_config.json`, `raceday.json` and `raceday_write.json`,
`checks.json` (6/6), `playback_check.json` (0 blocked, 0 low, 0 off-road over 6,958 cells); world columns read
with `bridge column`: cross-sections every 10 m and every metre at the lane merge, a 1 m wall scan right of
the track at s 2940–240 and on both lane edges at s 3000–3296, and top-down top and floor block maps of
blocks 2250..2600 × 250..1000; the f1 agent's four `mirror_*` renders and four of mine. Reference: FIA
2026 Monaco event notes, Document 7, page 3 "Pit Lane" (© F1/FIA, reference only), as in round 3.

Pictures:
- `app/out/circuit/monaco05/reviews/adamsapple4_garages_top.png` / `_garages_floor.png` (blocks 2265..2430 × 370..700, 3 px a block; top block, and the floor under roofs)
- `app/out/circuit/monaco05/reviews/adamsapple4_entry_floor.png` (blocks 2480..2600 × 840..1000), `adamsapple4_exit_floor.png` (blocks 2255..2330 × 290..360)
- `app/out/render/aa4_grid.png` (driver's eye at s 3260, looking up the straight)
- `app/out/render/aa4_boxes.png` (eye height in the lane at s 3150, looking north past the FIA units)
- `app/out/render/aa4_harbourroof.png` (over the harbour side at s 3150, looking WNW at the garage fronts)
- `app/out/render/aa4_quay.png` (from the pool towards the quay; cameras in `app/out/render/aa4_cameras.json`)

### Verdict

**8.6 / 10: the pits are now in the race director's order, but the old garage roof was left floating over the quay.**
All three round-3 fixes are in and measure right. From the grid, the wall on your right is now the back
of the garages, as on TV (`aa4_grid.png`). From the track outwards the order is track, armco, garages, then
the lane with boxes on its garage half and the fast lane outside, then the pit wall and stands. That is FIA's
page 3. I said I would score it 9 with fixes 1 and 2 done, and it would be 9 but for one leftover from the
move. The old harbour-side garage row lost its walls and kept its roof: a light-grey slab 8 m up and 12 m
deep, standing on nothing, along about 90 m of the quay. It is the largest floating thing on the circuit,
and it sits where every harbour camera looks. It is a mechanical clean-up, not a design question.

### 1. Scale: pass (unchanged)
Lap 3,322 m, −0.43% of FIA's 3.337 km centre line (`checks.json` length).

### 2. The place: pass; the pit order now passes
Corners 19 of 19 within 10 m. Cross-section at s 3200, from the track centre to the right: track edge
5.5 m, armco 6 m, **garages 7–23.5 m** (floor smooth stone at y −7, roof at y 9, 8 m), lane 24–33 m (OSM
centre kept), pit wall and stands at 33.5 m. At s 3270 the garages narrow to 7.5–15.5 m where the lane
bends in. That is FIA's order.

### What is now right (checked in the world)
| Round 3 | Now | Evidence |
|---|---|---|
| R1 mirror the pit dressing | done | floor map: 15 units s 3146–3290. From the entry: three plain units with no cars (FIA, FOM, FIA), then McLaren orange, Mercedes black, Red Bull blue, Ferrari red, Williams, Racing Bulls, Aston Martin green, one empty unit, Haas, Audi, Alpine, Cadillac. That is FIA's unit order. Doors open east onto the lane. Box outlines are on the lane's garage (west) half, with none before the FIA/FOM/unused units. The dashed divider crosses the lane over ~13 m at the north end (blocks z 393→420). Lane-edge scan s 3000–3296: the harbour edge is walled at all but 21 single metres (a one-block wall stepping diagonally), and the garage edge is open as intended. No leaves top a garage roof (0 of the garage-side roof columns). Two paddock units behind the pit wall (`raceday_write`: 703 cells, 3 skipped) |
| R2 hole at s 3295–3309 | done | armco to s 3296, then the pit wall (smooth stone 1.5 m with fence to 3.5 m over the track) at 6.5 m right, at every metre s 3296–3322 and on to s 11, including under the s 3300 footbridge. Track and lane are now apart at pole |
| R3 lane lines | done | s 2980 line drawn diagonally across the lane where it turns north (blocks ~2518..2532 × 938..948), with the 60 roundel (`mirror_pitentry.png`) and panels 17/18 (`signs`: 60@2984, 18@2988, 17@2949). The exit line is across the lane at block z 327, about 9 m past the start line (z 345) |
| R4 gantry | done | lamps at y 3–9 over the start line (block 2271 345), 6 m clear; old site at s 15 is air to the road |
| Drivable | still pass | playback 0/0/0; `checks.py` 6/6 |

### What is still wrong, ranked by flythrough and accuracy

#### R1. The old garage roof floats over the quay, s ~3194–3283 (high: a floating leftover where the harbour cameras look)
On the harbour side of the lane, 1,830 columns (blocks x 2322..2399, z 416..574) hold a light-grey concrete
roof at y 8–9 with 15 blocks of air under it, down to the quay at y −8. At s 3240 it runs from 34 to 44.5 m,
from the pit-wall stand's top to the pool's edge, with nothing standing under it. At s 3200 it covers 33.5–45.5 m,
and the two paddock units (roof y 3) stand under it. Same height, depth and colour as round 3's garage row (y 9, 12 m
from the lane edge). The mirror took that row's walls and doors and left its roof (top map: the grey band
east of the lane, x 2350..2400 × 470..575). Fix: air for every light-grey roof cell east of the lane between
the pit-wall stands' back and the pool, at s 3150–3290, where nothing stands under it. Then check that no
team-colour fascia is left on its lane edge. A column test is enough (solid at y ≥ 0 over ≥ 6 air), so this is a script and not an agent job.
Gain: the quay is open as in the IGN photo, and nothing hangs over the paddock.

#### R2. A one-block step across the grid, s 3297–3311 (medium: drivable, finish)
The whole width, track and lane, is at y −8 from s 3297 to s 3311 and at y −9 either side: a 0.5 m ledge up
and a 0.5 m ledge down, 14 m apart, under the s 3300 footbridge and right behind pole. Round 3 did not record it.
It may come with the new clearance floor (`pit.min_clear` s 3294–3322). Playback passes it, but a car on the
grid should not sit on a kerb-height plateau. Fix: keep the road at y −9 through s 3294–3322, or ramp it
with slabs at both ends. Check that the footbridge still has ≥ 5 m (its underside is at y 4: 6 m at −9).

#### R3. Small finish and data items (low)
- **Cars: 21 of 22** (`raceday_write`). One garage is a car short. The f1 agent should say whether that is deliberate.
- **Pit booms and stands on the diagonal**: booms read as floating sticks over the boxes from lane eye height
  (`mirror_lane.png`). The stands step blockily where the lane runs diagonal. Give each boom a visible hanger
  to the garage front.
- **Pit exit lights at s 166**, 158 m past the exit line at s 8, accepted for now (f1: a cut bank, no ground).
  FIA has them at the end of the pit exit. If a ledge can be cut at s 10–30, move them.
- **`stations.csv` widths** still 4.5/4.5 m (s 3200). Write the config widths into it (rounds 1–3).

### Top fixes
1. R1: clear the floating old-garage roof over the harbour quay (s ~3194–3283, 1,830 columns), by script.
2. R2: level the road through s 3294–3322 (or slab-ramp the one-block step) under the s 3300 footbridge.
3. R3: the 22nd car, hangers for the pit booms, and the station widths.

With R1 done I would score it 9, and 9.2 with R2.

## Round 5

Reviewer: agent **adamsapple** again, read only, on world-v11 as of 2026-12-20 (after the old-row clean-up, the
level road at the grid and the small items). Evidence: `track_config.json` (`level_road` s 3294–3322),
`raceday.json`, `raceday_plan.json` / `raceday_write.json` (old row: 2,089 roof and 143 boom cells cleared, a
rerun 104 + 7 more; 22 cars; exit lights at block 2282 3 324; signs incl. `board:ACT@2952l`); world columns read
with `bridge column`: a floating-top scan of blocks 2260..2460 × 300..700 (top solid block over ≥ 6 air), a
height map of track and lane at blocks 2258..2335 × 330..430, cross-sections at z 400 and z 560, and spot
columns at the footbridge, gantry, exit lights and the ACT board. Checks as reported by the f1 run (6/6,
playback 0/0/0, 583 tests); I did not rerun them.

Pictures:
- `app/out/render/r5fix_harbourroof.png` (same view as `aa4_harbourroof.png`), `app/out/render/r5fix_grid.png`
- `app/out/render/aa5_quay.png` (same camera as `aa4_quay.png`; cameras in `app/out/render/aa5_cameras.json`)
- `aa5_step.png` and `aa5_poolbank.png` are unusable (cameras landed against the lane surface and inside a
  building); the columns below are the evidence for those two places.

### Verdict

**9.1 / 10: the quay is open and the grid is level, but the step moved into the pit lane instead of going away.**
Fix 1 is complete. No light-grey slab is left over the harbour side: the scan finds light-grey concrete over
air only inside the 15 garage units (roofs at y 8–9 between the track and the lane, walled), and the quay
from the pool now reads as open ground up to the garage backs (`aa5_quay.png` against `aa4_quay.png`). That
earns the 9 I promised. Fix 2 is done where I asked for it: track and lane are at y −9 from s 3290 to the
line, and the footbridge has 6 m. But the half-metre ledge was not ramped. It was pushed north into the lane,
where it now crosses the whole lane on a diagonal and every car leaving its box drives over it. I give 0.1 of
the 0.2, not the whole.

### 1. Scale: pass (unchanged)
Lap 3,322 m, −0.43% of FIA's 3.337 km centre line.

### 2. The place: pass (unchanged)
Pit order still FIA's: track, armco, garages, lane with boxes on the garage half, fast lane, pit wall.

### What is now right (checked in the world)
| Round 4 | Now | Evidence |
|---|---|---|
| R1 old garage roof over the quay | done | Floating-top scan, blocks 2322..2410 × 416..574: no light-grey cell over air. Light-grey over air remains only in the 11 garage-roof components west of the lane (x 2293..2383, y 8–9), all walled units. The 54 unidentified grey cells (x ~2397–2416, z 556–572) are **stepped grey seating with red caps on the pool bank**: at z 560 the ground rises from y −1 (x 2398) to y 4 (x 2416) with grey and red concrete on andesite on stone. They stand on ground. The "air under" is the void below the world's 2–4-block crust, not air over a floor. One lip at block 2402 560 (grey at y 6 over 4 air to the ground at y 1) is a 2 m overhang, not a leftover. I did not check the 9 cells on Audi's stand top |
| R2 grid step s 3297–3311 | done on the track | Height map: every track cell from z 330 to 430 (s ~3270 to the line) is at y −9. Footbridge at s 3300 (block 2274 391): underside y 4 over road at −9, 12 blocks (6 m) clear |
| R3 cars | done | 22 (`raceday_write`) |
| R3 booms | done (removed, not hung) | 143 boom cells cleared. None show over the boxes in the harbour view |
| R3 exit lights | done | red/green pair at block 2282 y 3–4 z 324, on an andesite post over the pit wall at s 10, beside the exit line |
| ACT board | done | yellow board in black frame at blocks 2551 −3..3 981, on an andesite post behind it (2551 982). The barrier line stays continuous through 2551 980 |

### What is still wrong, ranked by flythrough and accuracy

#### R1. A one-block ledge diagonally across the pit lane at the Cadillac unit, s ≈ 3290 (medium: drivable, finish)
The lane is at y −8 south of a line from about block 2293 407 to 2310 397, and at y −9 north of it. That puts
a 0.5 m drop across the full lane width, running on a ~45° diagonal for about 10 m of lane (cross-section
at z 400: −9 at x 2293–2302, −8 at x 2303–2312). Cars travel north, so it is a drop and not a climb, and
playback passes it. But every car leaving the pits crosses it, one wheel first, at the end of the boxes. It is
the grid step moved, not removed. Fix: put the change square across the lane past the last box, as one row of
dark slabs (a ramp a block long, in a slab that reads as the basalt lane). Or carry `level_road`'s hold onto the lane's
own arc length so the lane steps where the garage floors end. Gain: the lane is one surface from the boxes to
the exit line.

#### R2. Data (low)
- **`stations.csv` widths** are still 4.5/4.5 m along the straight (s 3260–3320, s 0–20). Write the config
  widths into it (rounds 1–4).

### Top fixes
1. R1: ramp or square off the lane's one-block step at s ≈ 3290 (slab row across the lane past the last box).
2. R2: the station widths.

With R1 done I would score it 9.2.

## Round 6

Reviewer: agent **adamsapple** again, read only, on world-v11 as of 2026-12-21 (after the lane ramps, the lane hold
and the regenerated stations). Evidence: `track_config.json` (pit `level` s 3294–70, `ramp_slabs` s 3200–90),
`stations.csv` (regenerated 01:48), `raceday_plan.json` (`board:ACT@2938r`); world columns read with `bridge column`:
the lane's top surface across its full width (±4.5 m, every block) at every metre of `pit.json` from s 2940 to
s 260 (6,685 cells), dense top-block maps (23 × 23 blocks) around each ramp (s 3223, 3294, 71), the pit-entry climb
(blocks 2519..2551 × 934..966) and the exit road (blocks 2288..2316 × 96..124), and a scan of the ACT board. Checks as
reported by the fix run (6/6, playback 0/0/0, 583 tests); I did not rerun them. Surface height counts a slab as half a
block; a "step" is a full block (0.5 m) between two neighbouring cells of lane asphalt, paint or slab.

Pictures:
- `app/out/render/r6fix_fastlane.png`, `app/out/render/r6fix_act.png` (the fix run's)
- `app/out/render/aa6_entryclimb.png` (eye height in the lane at s 2945, looking west up the entry)
- `app/out/render/aa6_ramp3223.png` (lane at s 3215, looking north over the s 3223 ramp)
- `app/out/render/aa6_exit71.png` (lane at s 60, looking north over the s 71 ramp to the exit road; cameras in
  `app/out/render/aa6_cameras.json`)

### Verdict

**9.2 / 10: the lane from the boxes to the exit lights is one surface now, but the climb into the pit lane is still
four bare terraces, and I missed them in rounds 4 and 5.**
Round 5's fix is in and measures right. The step at the end of the boxes is now square across the lane on one row of
dark slabs, and so are the steps at s 3223 and s 71. From s 3295 to s 70 the lane is held at one height (top y −9).
At eye height the s 3223 ramp cannot be seen (`aa6_ramp3223.png`), which is how a ramp should look. The station widths
are written. That earns the 9.2 I promised. I do not go higher, because the same fault is still there, untreated,
where the cars come in. The lane climbs from the entry in three full-block terraces and then drops one, all outside
the ramp range (`aa6_entryclimb.png`). The exit road beyond s 90 has two more. They were in the world when I scored
rounds 4 and 5, and my cross-sections every 10 m missed them. So the 9.1 and 9.2 were both given with them in place,
and I do not take anything back for them now. But they are the next 0.1.

### 1. Scale: pass (unchanged)
Lap 3,322 m, −0.43% of FIA's 3.337 km centre line.

### 2. The place: pass (unchanged)

### What is now right (checked in the world)
| Round 5 | Now | Evidence |
|---|---|---|
| R1 lane step at s ≈ 3290 | done | The step is now at s 3294 and runs about 80° to the lane's edges, not 45°. Blocks ~2296 405 to 2308 394: one row of `polished_blackstone_slab` at y −8 on the low (y −9) side. Its centre is 3–4 blocks wide and reads as the lane |
| (also) s 3223 and s 71 | done | s 3223: slab row at y −7 on the y −8 side, blocks ~2347 533 to 2362 529 (about 15° off square, a stair of rounding). s 71: slab row at y −8 on the y −9 side, z 205/206, in two halves one block apart. The slab is visibly darker than the basalt at a low sun (`aa6_exit71.png`) and invisible at s 3223 |
| `level` s 3294–70 | done | Full-width profile: top y −9 at every metre s 3295–70, and y −8 from s 72 to 90. Before that, top y −7 from s 3195 to 3222 and y −8 from s 3224 to 3293. No other height change on the lane s 3195–90 |
| R2 `stations.csv` widths | done | 7.0 / 5.5 m at s 3250–3320 and s 0–20 (rounds 1–5 closed) |
| Booms off the fast lane | done | In `r6fix_fastlane.png` the booms keep to the garage half. Over the s 3223 ramp the green boom reaches about to the lane's centre line and no further (`aa6_ramp3223.png`) |
| ACT board | done | Black and yellow, blocks 2571..2572 × 947..949, y −4 to 10, on an andesite post at 2571 948. It is behind the right barrier at s 2938, facing the approach, with its bottom 5 blocks (2.5 m) over the road (top y −10). I measure 2.5 m, not the stated 3 m. Fine either way |

### What is still wrong, ranked by flythrough and accuracy

#### R1. The pit entry climbs in bare one-block terraces, s 2949–2980 (medium: drivable, finish)
From the turn-in at s 2940 the lane's top runs y −9, −8 (from s 2949), −7 (from s 2960) and −6 (from s 2972). It then
drops back to −7 at s 2980 and stays there to s 3222. Each change is a full block (0.5 m) across the whole width. The
−6 plateau is a hump about 8 m long (blocks ~2519..2533 × 940..957), and the s 2980 "60" line is painted on its low
side, one block below the lane it borders. Every car entering the pits climbs three kerb-height steps and drops off a
fourth (`aa6_entryclimb.png`: the terraces are the first thing seen from the turn-in). The cause is the same as the
fixed ones (heights rounded to blocks on a gentle slope, here 3.36 m rising) outside `ramp_slabs`' s 3200–90. Fix:
extend `level` over s 2972–2980 (it removes the hump), and `ramp_slabs` over the whole lane, s 2940–260. Gain: the lane
is one driven surface from entry to exit, as the real one is.

#### R2. Exit road steps, s ~100–135 (low-medium: drivable)
Past the ramp range the exit road changes height twice more. At blocks ~2293..2311 × 104..107 (s ~100–107) it rises from
top y −8 to −7 on a diagonal across the full width. At s ~135 (blocks ~2304..2311 × 83..85) it has a broken ridge.
There are single cells at s 113, 124, 172 and 250–256 as well. The fix is the same as R1: `ramp_slabs` to s 260.

#### R3. The slab rows stop at the paint (low: finish)
At all three ramps the slab row skips white line cells. Each skipped cell leaves a bare full-block step, 0.5 × 0.5 m.
I count 8: s 3223 at blocks 2345 533, 2346 533, 2356 531 and 2363 529; s 3294 at 2309 394 and 2295 406; s 71 at
2280 205 and 2298 206. The fix run's sample found 2 of them. These are the lane's edge lines plus one centre dash, so a
car on the line takes a wheel-sized notch. Fix: put a slab on a paint cell too, in a white slab (`smooth_quartz_slab`)
so the line stays unbroken.

### Top fixes
1. R1 + R2: `ramp_slabs` over the whole lane (s 2940–260) and `level` over s 2972–2980. This is the same script with a
   wider range, and no agent is needed.
2. R3: slab the paint cells at the ramps in a white slab.

With R1 and R2 done I would score it 9.3.

## Round 7

Reviewer: agent **adamsapple** again, read only, on world-v11 as of 2026-12-21 (after `level` s 2972–2980, `ramp_slabs`
over the whole lane and white slabs on paint). Evidence: `track_config.json` (pit `level` s 2972–2980 and s 3294–70,
`ramp_slabs` s 2940–260), `raceday.json` (ACT board); world columns read with `bridge column`: the lane's top surface at
every block across its full width (±4.5 m, sampled every 0.25 m across and ±0.25 m along each metre of `pit.json`) from
s 2940 to s 260 (21,912 cells), height maps of the entry crest (blocks 2515..2540 × 936..960), the turn-in (2540..2568 ×
944..962) and the exit merge (2418..2436 × −62..−48), the 8 round-6 notch cells, the track beside the merge (z −50..−54)
and the ACT board. Checks as reported by the fix run (6/6, playback 0/0/0, 583 tests); I did not rerun them. A slab
counts as half a block; a "step" is a full block (0.5 m) between neighbouring cells of asphalt, paint or slab.

Pictures:
- `app/out/render/r7fix_entryclimb.png`, `app/out/render/r7fix_lanelamps.png` (the fix run's)
- `app/out/render/aa7_entryclimb.png` (same camera as `aa6_entryclimb.png`; cameras in `app/out/render/aa7_cameras.json`)
- `aa7_merge255.png` is unusable (blank sky; nothing loaded at that spot). The columns are the evidence for the merge.

### Verdict

**9.3 / 10: the lane is one slab-ramped surface from turn-in to merge. One short crest is left at the top of the
entry.**
Round 6's fixes are in, and I measure them right. In my full-width sweep of the lane no cell of the lane's own surface
meets a neighbour a full block higher. Every block change from s 2940 to s 260 is crossed on a slab. That covers the
entry terraces, s 3223, s 3294, s 71 and the whole exit road from s 106 to s 256, about 20 rises in all. All 8 of my
notches are now white slabs. Fix 2 is done completely. Fix 1 is done except for one thing: the hump is shorter but still
there. The 8 m plateau and the bare drop at the 60 line are gone, and the 60 line now lies flush with the lane at top
y −7. But a crest of full y −6 blocks, 1–2 blocks wide, still runs diagonally across the full width just before the
`level` range (s ≈ 2969–2973), with a slab on each side. So the band is not "slabs on −7 cells" at its core. It is
drivable: a car goes up 0.25 m, up 0.25 m, down, down, over about 2.5 m. But it is a speed bump at the start of the pit
limiter that the real entry does not have. Fixes 1 and 2 were worth 0.1, and fix 3 is done in full as well, so the 9.3
stands. It is not more, because the crest is the part of fix 1 that `level` was meant to remove.

### 1. Scale: pass (unchanged)
Lap 3,322 m, −0.43% of FIA's 3.337 km centre line.

### 2. The place: pass (unchanged)

### What is now right (checked in the world)
| Round 6 | Now | Evidence |
|---|---|---|
| R1 entry terraces s 2949–2980 | done, but for the crest (below) | Surface profile: −8 to s 2946, then a slab row (`polished_blackstone_slab`, column x 2551, z 944–957), −7 from s 2949, a slab row, −6 from s 2958 to s 2968, the crest, and −6 from s 2975 to s 3222. The plateau at −5 from s 2972–2980 is gone. The 60 line (white band x ~2515–2528) sits at top y −7, level with the lane |
| R2 exit road steps s 100–256 | done | Every rise is slab-ramped: s 71, 107, 113, 123, 135, 148, 160, 172, 188, 213, 226, 235, 242, 249 and 255. Half-block changes only |
| R3 the 8 notches at the paint | done (8/8) | 2345 533, 2346 533, 2356 531, 2363 529: `smooth_quartz_slab` at y −7 on white concrete at −8. 2309 394, 2295 406, 2280 205, 2298 206: the same at y −8 on −9. The lines read unbroken |
| Lamps over the divider | done as far as seen | `r7fix_lanelamps.png`: lamps only at the boom tips over the garage half, none left over the dashed divider |
| ACT board | done (plain) | Blocks 2571..2572 × 947..949: a yellow field (2571 948, y −4..10) in a black frame (y −5..11), on an andesite post. No letters, as the user chose |
| `aa7_entryclimb.png` | reads as a ramp, not a wall | From the turn-in the climb shows as thin dark slab rows with the full step behind each, like the fixer's render. At 0.5 m a block, a 1.4 m rise cannot look smoother than this without a different technique. The crest shows as a separate raised band at the far end |

### On the fix run's sample
The fixer's sample (0.5 m across) found 2 full-block steps. My sweep, at every block across, finds 13 cell-pairs, and
none of them is in the lane's own surface. 4 are at s 255–256 (2427 −57/−56 and 2428 −55 under 2428/2429): the lane's
slab row stops where the track's surface takes over at the merge. 4 are at s 2947–2948 (2552..2554 × 956..958): the
same at the lane/track boundary in the entry taper. 3 are in the white boundary line at s 234, 242 and 248 (2387 −50,
2402 −52, 2415 −54): the track's own rises meet the lane line there. 2 are at s 160 and 172 (2310 31, 2314 7): the
track's edge line, outside the exit lane's concrete wall. The track strip's own height changes are bare full blocks.
At z −53, for example, the track steps up at x 2387 with no slab, while the lane's rises at 2416 and 2428 have one. That
belongs to the track strip and is outside this pit review. I did not hold it against the pit lane. It would only matter
if the whole circuit were slab-ramped one day.

### What is still wrong, ranked by flythrough and accuracy

#### R1. A 0.5 m crest across the pit entry at s ≈ 2969–2973 (low-medium: drivable, finish)
Blocks ~2516..2533 × 939..957, on a diagonal across the whole width: full `smooth_basalt` at y −6, 1–2 blocks wide (for
example 2531 943, 2532 943, 2528 953, 2527 953), with slabs at y −6 on −7 on each side. It is the start of round 6's
plateau. Its heights round up before s 2972, where `level` begins (pit.json's y_m peaks at 4.78 m at s 2971). Fix:
start the entry `level` at s 2966 (hold at the lowest, top y −7) so the crest and its two slab rows go. Gain: the lane
runs flat from s 2958 to the boxes, through the 60 line, as the real entry does.

### Top fixes
1. R1: widen the entry `level` to s 2966–2980. This is a config change for the same script, and no agent is needed.

With R1 done I would score it 9.4. That is as far as the pit lane goes. Anything above it lies in the circuit beyond the
lane.
