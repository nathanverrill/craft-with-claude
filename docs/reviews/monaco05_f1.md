# f1: Formula 1 accuracy review, Monaco at 0.5 m (world-v11)

> Craft with Claude · © 2026 Nathan Verrill · github.com/nathanverrill/craft-with-claude · MIT License · Not affiliated with, endorsed by or supported by Anthropic, Microsoft or Mojang.

Reviewer: the `f1` agent (skills `f1-rules`, `f1-review`, `art-direction-brief`; record `docs/designers/f1.md`).
Season: **2026**, rules as read on 2026-12-02. Keys: `B` = 2026 F1 Sporting Regulations, `O`/`H` = ISC appendices,
`MS-`/`F1-` = explainers (full list in `plugins/formula-1/skills/f1-rules`). Marks: **sourced**, **derived**, **working**
(no source gives it), **not found**. Where a value below says "from knowledge", no file read here confirms it.

Checked: `track_config.json`, `strip.py` (how lines, grid and pit lane are drawn), `stations.csv`, `track.json`,
OSM ways "Voie des stands" / "Sortie des stands", IGN tile `272952_191178.jpg`, block columns across the
straight at z 380/500/650/760, the pit-side quay along s 2960–260, two renders (`f1_1.png`, `f1_2.png`).
Every position below is computed by a script and saved in **`app/out/circuit/monaco05/reviews/f1_kit.json`**
(stations, `d` in metres right (+) or left (−) of `track.json`'s centre line, and block `[x, y, z]`).

## Verdict

The road is in the right place and the start straight is good ground for a grid: 0.04% grade over the grid
(level within 2% [O 7.4]), straight within 12°, the pit lane on the harbour side behind a walled tree line,
entry after La Rascasse and exit inside Sainte-Dévote onto Beau Rivage, as OSM and the IGN photo show.
But today it does not read as a 2026 Grand Prix: the grid has 20 positions painted as plain white bars,
there is no gantry, no pit lane marking, no exit lights, no garages and no marshal posts, and a fence
closes the garage side of the pit lane.

**Accuracy score: 4 / 10** (track geometry 8, race-day kit 1). With the kit below applied, 8 is in reach.

## The moment the scene shows

**Sunday race morning, the grid laid out and empty, before the cars leave the pit lane.**
Everything below matches that moment:

- start gantry **dark**: no red, green or orange lamp lit (sourced sequence, `f1-rules` "Start gantry");
- pit exit light **red lit**, green off (pit exit closed; the state is working, the lights are sourced [B1.6.3]);
- marshal and grid light panels **dark**, no flags out;
- garages open, team colours inside, no crew in the pit lane [B1.6.2], nothing in the fast lane [B1.6.1];
- no cars and no people on the grid. If cars are added later, put 22 in the boxes (two per team, one livery)
  and move the gantry and lights to the state of the new moment.

Qualifying would also work, but it needs cars on track and in garages; the empty grid needs none.

## Findings, ranked for a flythrough and for accuracy

### Errors (differ from a source)

1. **Grid has 20 positions; a 2026 grid has 22** (11 teams [F1-teams]). Where: `lines.grid.slots`, s 3314 back to
   s 3162. Fix: 22 positions, pole at s 3314, the last at s 3146 (z ≈ 689). The 8 m spacing and the
   left/right alternation are right [B5.1.2] [O 7.7].
2. **Grid boxes are a white bar across half the road, with no side lines and no yellow front line.**
   (`strip.py` paints one white line from d = 1 m to the road edge per slot.) Fix: each box a **yellow** line
   across the front, 2.9 m wide, and **white** side lines about 6 m long running back from it, open at the back
   [MS-grid] [B5.11.1]; box width and length are working values. Column centres at d −3.85 (left, pole side)
   and +2.35 (right): 6.2 m apart, centred on the 12.5 m road (working).
3. **No start gantry.** Fix: a gantry over the track at **s 15** (10–25 m past the start line [H 2.5.6], a
   guide for F1), with **five** red light columns in a row [B5.7.2], lights facing the grid, black background
   [H 2.5.3], lowest lamp ≥ 4 m up [H 2.5.6]. Kit: `start_gantry`.
4. **A fence shuts the pit lane off from the garages.** At z 500 the column runs: lane (x 2306–2320), iron
   bars (x 2322), the pit building (x 2324+). Garages open onto the inner lane [B App. B1] [MS-garage].
   Fix: no outer wall or fence along the garage frontage, s 3045–3255 (`outer_wall_off` below).
5. **Pit lane has no fast lane / inner lane split, no entry or exit line, no exit lights.**
   Fix: fast lane ≤ 3.5 m next to the pit wall, inner lane at the garage side [B App. B1]; a white line
   across the fast lane at the entry (s 2980) and exit (s 150) [B App. B1], which are also where the 80 km/h
   limit starts and ends [B1.6.3]; red and green lights at the exit and a flashing blue light in the exit road
   [B1.6.3]. Kit: `pit_lane_change`, `pit_lines`, `pit_exit_lights`.
6. **No garages and no pit boxes; eleven of each are needed** (one per team, box in the inner lane in front of
   its garage [B1.6.1]). The scan already holds the race-time pit building: a 10 m-high shell on the quay
   from **s 3050 to s 3250** (200 m; white roofs behind the lane in IGN tile 272952_191178), but only about
   5 m deep and blank. Fix: eleven garages of 18.2 m frontage (two bays each, derived from the 200 m),
   12 m deep, 10 m high (depth working), doors on the inner lane; a pit box (3 × 7 m, working) and an
   overhead boom (stop lights and camera [B1.6.1] [F1-pit]) in front of each. Kit: `garages`.
7. **No marshal posts or light panels.** Posts must be ≤ 500 m apart, in sight, behind the barrier, each with a
   white "MP n" sign 0.4 × 0.3 m [H 2.4], each with a light panel [B1.8.4]. Fix: 20 posts (one outside every
   corner, working; plus the starter's post on the pit wall); largest gap 393 m. Kit: `marshal_posts`.
8. **`lines.drs` in the config names a DRS zone.** There is no DRS in 2026 [F1-2026]. Nothing is drawn, but
   the config would mislead the next script. Fix: drop it; if overtaking aids are shown, a solid **yellow**
   detection line across the track with a sign [B7.2.1] and an activation-zone sign where the straight begins
   [B7.1.1] (positions working). Kit: `overtake`.

### Differ from a rule the real place cannot meet (say so; do not rebuild the road)

9. **Pit lane 7 m wide; the minimum is 12 m [O 7.9].** The quay leaves 11 m from the track edge to the pit
   building, so 12 m cannot fit. Fix: widen to **9 m** (2.0–11.0 m beyond the right edge, `offset` 6.5): a
   3.5 m fast lane and a 5.5 m inner lane, which fits a 1.9 m car [C2.3.1] and a crew. State on any caption
   that Monaco's lane is narrower than the general minimum (Monaco's actual width: not found).
10. **Grid road 12.5 m wide; a grid should be ≥ 15 m [O 7.3]**, and **195 m from the start line to T1's apex;
    250 m is preferred [O 7.7].** Both are the real street; leave the road as it is.

### Unsourced (may be right; not confirmed)

11. **Sector lines at s 1056 and s 2470 are painted as full-width white lines**, the same as the start line. No
    source read says sector timing points are painted across the track. In a flythrough they read as more
    start/finish lines. Fix: no paint across the road there (keep them as data), or a 0.5 m mark at each edge
    only (working).
12. **Start line on the control line at s 0.** Monaco may have its start line apart from the finish line
    (config note); the real position was **not found** (the FIA's Monaco event documents were not read). Keep it,
    marked working, until those documents are checked.
13. **Pole on the left.** Fits "pole on the racing-line side into the first corner" [F1-start] (Sainte-Dévote turns
    right, so the line comes from the left); no rule fixes the side.
14. **OSM's "Voie des stands" runs 23–30 m right of the centre line along the straight; the built lane is at
    8–15 m.** The built position matches the dark carriageway between the plane trees and the white roofs in the
    IGN photo; OSM's line falls on those roofs. Keep the built lane; check against the FIA pit-lane drawing.

### Working values that differ (not errors)

- Pit wall 1.5 m + 2 m fence; the working wall is about 1 m with a fence above. Readable; leave it.

## The race-day kit (JSON for a script)

All of it is in `f1_kit.json`. The key parts, rounded:

**`track_config.json` → `lines`** (replaces `grid` and `drs`):
```json
"grid": {"first": 3314, "slots": 22, "spacing": 8, "pole_side": "left",
         "columns_d": {"left": -3.85, "right": 2.35},
         "box": {"width_m": 2.9, "side_len_m": 6.0, "line_m": 0.5,
                 "front": "yellow_concrete", "sides": "white_concrete", "open_back": true}},
"overtake": {"detection": {"s": 2950, "block": "yellow_concrete"}, "activation_sign": {"s": 3045, "side": "left"}},
"start": 0
```
Pole's front line centre `[2264, -9, 363]`; P2 `[2277, -8, 378]`; P22 (s 3146) `[2344, -9, 689]`.

**`track_config.json` → `pit`**:
```json
"pit": {"from": 2935, "to": 260, "side": "right", "offset": 6.5, "width": 9.0, "taper": 40, "wall": "pit_wall",
        "outer_wall_off": [{"from": 3045, "to": 3255, "why": "garage doors open onto the inner lane"}],
        "lanes": {"fast_m": 3.5, "fast_side": "pit wall", "divider": "white dashed 0.5 m, 1 m on 1 m off", "inner_m": 5.5},
        "lines": {"entry": 2980, "exit": 150, "sc1": 2935, "sc2": 255, "speed_kmh": 80}}
```
White lines across the fast lane at entry s 2980 and exit s 150 [B App. B1]; "80" boards 1 × 1 m beside them
(80 km/h sourced [B1.6.3], boards working); safety car lines 1 and 2 exist [B App. B1], positions working.

**New `race_day.json`** (new config for a race-day script):
```json
{"moment": "race morning, empty grid, before the cars leave the pits",
 "start_gantry": {"s": 15, "posts_xyz": [[2252, -9, 316], [2281, -9, 314]], "beam_underside_m": 5.0, "beam_depth_m": 1.0,
   "faces": "south, toward the grid",
   "lights": {"columns": 5, "column_w_m": 0.5, "column_h_m": 1.5, "gap_m": 0.5, "lowest_lamp_m": 4.5,
              "top_down": ["red", "red", "green"], "centre_d": -0.75, "background": "black_concrete",
              "state": "all off", "repeaters": "same five on the north face"}},
 "pit_exit_lights": {"s": 150, "xyz": [2307, -5, 52], "pole_h_m": 2.0, "top_down": ["red lit", "green off"],
   "lamp_m": 0.5, "background": "black_concrete", "faces": "north, cars leaving",
   "blue_light": {"s": 235, "what": "flashing blue, in the exit road"}},
 "garages": {"count": 11, "s_from": 3050, "s_to": 3250, "frontage_m": 18.2, "bays_per_team": 2,
   "depth_m": 12, "height_m": 10, "door_d": 16.5,
   "order_from_pit_entry": ["McLaren", "Mercedes", "Red Bull", "Ferrari", "Williams", "Racing Bulls",
                            "Aston Martin", "Haas", "Audi", "Alpine", "Cadillac"],
   "pit_box": {"d_mid": 13.75, "w_m": 3.0, "l_m": 7.0, "boom": true}},
 "pit_wall_stands": {"count": 11, "d": 6.5, "len_m": 6.0, "h_m": 3.0, "depth_m": 1.5, "seats": 6, "opposite": "own garage"},
 "marshal_posts": {"hut_m": [2.0, 1.5, 2.5], "sign_m": [0.4, 0.3], "panel_m": [1.0, 1.0], "panel_base_m": 2.0,
   "panel_state": "dark", "posts": "see f1_kit.json (20 posts, max gap 393 m)"},
 "grid_panels": {"count": 11, "one_per_row": true, "d": 6.5, "size_m": [1.0, 1.0]}}
```
Garage 1 (McLaren) door at s 3059 `[2437, -8, 831]` … garage 11 (Cadillac) at s 3241 `[2323, -9, 502]`.
Garage order: by the previous season's constructors' standings [MS-garage]; the 2025 order is from knowledge
and which end the champions take is not sourced, so champions nearest the entry is working.

**Marshal posts** (s = 30 m before each corner, on its outside, behind the barrier; `xyz` in the kit):
MP1 s165 L · MP2 s558 R · MP3 s723 R · MP4 s853 L · MP5 s1084 L · MP6 s1213 R · MP7 s1296 L · MP8 s1382 L ·
MP9 s1715 L (in the tunnel: a recess in the wall) · MP10 s2042 R · MP11 s2102 R · MP12 s2331 R · MP13 s2487 R ·
MP14 s2517 L · MP15 s2656 L · MP16 s2679 R · MP17 s2754 R · MP18 s2874 L · MP19 s2964 L · MP-start s3300 on the
pit wall (starter's post [B5.16.1]). Each: a sheltered hut 2 × 1.5 × 2.5 m (working), white sign "MP n"
0.4 × 0.3 m [H 2.4], a 1 m light panel on a black surround 2 m up facing oncoming cars (size working),
marshals not in yellow or red if people are added.

## Where this meets the look designers

Counts and places are above; the look of the gantry, garages and stands (sponsor colours, roof shapes) belongs to
the look designer and builders. When cars come: 22, two per team in one livery, number on the nose (no 17), one
yellow and one black roll-hoop camera per team, all four tyres one colour, white/yellow/red only in the dry.

## Credits

`f1` agent, about 33 tool calls; skills `f1-rules`, `f1-review` (`docs/designers/f1.md`: FIA 2026 regulations and
explainers). Data: OpenStreetMap contributors (ODbL), IGN aerial photos (© IGN-F / Géoportail, Etalab 2.0), IGN LiDAR HD
via the built world, MultiViewer corner numbering via `track.json`.

## Round 2 (2026-12-20, world-v11 after README steps 15–26)

Reviewer: the `f1` agent again (skills `f1-rules`, `f1-review`, `art-direction-brief`). Same season, keys and marks as round 1.

Checked, read only: `track_config.json` (`lines`, `pit`), `raceday.json`, `raceday.py`, `strip.py` (grid boxes, pit
paint), `pit.json`, `raceday_plan.json` / `raceday_write.json`, `checks.json`, `docs/f1/broadcast-cameras.md`; block columns
read from the saved world along both grid columns (s 3100–3318), across the start gantry (z 313–317), along the inner lane
at the box line and the garage fronts (s 3030–3300, every 3 m), inside the garages, across the strip between track and pit
wall (s 3120/3200/3260), around the pit exit (x 2300–2332, z 40–76), across the old sector stations, and at three marshal
posts. Renders made this round (Chunky, 32 spp, cameras in `app/out/render/f1r2_cameras.json`):
`f1r2_grid.png` (grid to gantry), `f1r2_garages.png` (inner lane, s 3295 looking back), `f1r2_boxes.png` (pit straight
from above), `f1r2_pitexit.png` (exit road at s 140). Also `m05_start_tower.png`.

### Verdict

Most of the race-day kit is now in, and the grid is right: 22 staggered positions, 8 m apart, yellow fronts and white sides,
in the right place. The new pit lane on the quay has a 3.5 m fast lane, a dashed divider, an inner lane, entry, exit and
safety car lines, no fence in front of the garages, 11 garages with two cars each in team colours, booms, and pit wall
stands. The moment holds together: race morning, empty grid, cars in their garages, gantry dark, pit exit red.

Four things still read wrong:
- the pit boxes are painted 110 m up the lane from the garages they belong to;
- five garage fronts carry the wrong teams;
- the gantry's five lights have run together into one bar;
- the pit exit lights are built inside a rock face.

Three marshal post gaps are longer than 500 m.

**Accuracy score: 6.5 / 10** (track geometry 8.5, race-day kit 5.5). Round 1 was 4 (8, 1). Fixes 1–4 below are mechanical
and would take it to about 8. Fix 5 as well takes it to 8.5.

### What is now right (checked in the world)

- **Grid: 22 positions** [F1-teams]. Yellow front lines are found at s 3313.8, 3306.0, 3298.0 … 3154.2, 3146.5: 11 left
  and 11 right, alternating, 8.0 m apart, pole alone on the left at s 3314 [B5.1.2] [O 7.7]. Every box has a yellow
  front and white side lines, open at the back [MS-grid] (`f1r2_grid.png`). *Sourced.*
- **Season and moment** stated in `raceday.json` `about`: race morning, empty grid, gantry dark, pit exit red, panels
  dark. The cars in the garages fit it (user's choice), and no people are on the grid. *Consistent.*
- **No DRS.** `lines.drs` is gone [F1-2026], and the sector stations (s 1056, 2470) are plain asphalt now (round 1
  items 8 and 11). *Sourced / done.*
- **Pit lane layout.** At s 3200 the world has, from the track: pit wall (2 m of smooth stone with a 2 m fence), fast
  lane 3.5 m (dark), a white dash at 1 m from the divider line, inner lane 5.5 m, then the garage door with no fence or
  wall (round 1 items 4–5) [B App. B1] [B1.6.1]. Full-width white lines at the safety car line 1 (s 2945), the
  entry (s 2980) and the exit (s 150) [B App. B1] [B1.6.3]. *Sourced; positions working.*
- **Pit lane 9 m.** This differs from the 12 m minimum [O 7.9] only because the quay does not allow 12 m. *Stated, as
  agreed in round 1.*
- **Garages: 11**, one per team, two bays, 8 m high, doors 4.5 m, team fascia, hospitality glass, pale floor, a
  lit boom out over the inner lane at each garage's centre (`f1r2_garages.png`) [B1.6.1] [F1-pit]. *Count sourced;
  sizes working.*
- **Cars: 22, two per team, one livery per team**, noses toward the lane, with no car or person in the lane [B1.6.1]
  [B1.6.2]. *Sourced.*
- **Start gantry** at s 15 over the track. Its lamps are 7 m up, with the underside at 6 m (≥ 4 m [H 2.5.6]), on a black
  background [H 2.5.3], red above green, all dark for the moment. *Sourced; see error 3 for how the lights read.*
- **Pit wall stands** on the pit wall opposite the garages, with glass toward the track. **Marshal posts:** 14
  built (MP1, 5–8, 10, 12–19). Each is a sheltered hut behind the barrier with a dark panel on a pole facing oncoming
  cars [B1.8.4]. I found MP1, MP12 and MP19 in the world.
- **Nouvelle chicane escape road** runs straight on from the braking zone and rejoins after T11. A
  real escape road there is right in kind; its size is working.

### Errors (differ from a source), ranked by what a viewer notices and what it gains

1. **Pit boxes are out of step with the garages.** The boxes are painted in the inner lane from s 3050 to 3250, 11 boxes
   18.2 m apart (`track_config.json` `pit.boxes`). The garages were moved to s 3160–3290, 11.8 m apart
   (`raceday.json` `garages`).
   - Boxes 1–6 (s 3050–3160) face open quay with no garage. In the world, the garage-front column is plain paving
     from s 3090 to 3156.
   - Garages 9–11 (Audi, Alpine, Cadillac, s 3254–3290) have no box.
   - The booms stand over the garage centres, not over the boxes.
   
   The rule is one box per team in the inner lane in front of its own garage [B1.6.1].
   **Fix:** paint the boxes where the garages are: `pit.boxes` = `{"from": 3160, "to": 3290, "count": 11, "w": 3.0, "l": 7.0}`
   (7 m fits in an 11.8 m frontage), then re-run the pit paint. Clear the old paint at s 3050–3160 back to asphalt, so the
   box centres fall under the booms.
2. **Five garage fronts carry the wrong teams.** Read along the front row (d 5.25 m from the lane centre, every 3 m):
   - s 3162–3195: McLaren, Mercedes, Red Bull — right.
   - s 3198–3213: Audi (light grey with a red band); should be Ferrari.
   - s 3216–3231: Alpine (light blue with a pink band); should be Williams and Racing Bulls.
   - s 3234–3246: Cadillac (white with a black band); should be Aston Martin and Haas.
   - s 3258–3288: Audi, Alpine and Cadillac again — right.
   
   These are the fronts of the garages from before the move (s 3050–3250, 18.2 m apart, whose last three were Audi,
   Alpine and Cadillac). They were not cleared, and they stand in front of the new garages. Inside, behind them, are
   the right cars, for example Aston Martin's green and lime at s 3240. So a viewer sees Audi, Alpine and Cadillac twice,
   and no Ferrari, Williams, Racing Bulls, Aston Martin or Haas. That differs from eleven teams in eleven garages
   [F1-teams] [MS-garage].
   **Fix:** clear the old design's front cells at s 3190–3252 (the `--previous` design from before commit e38fbfe), then
   rebuild `garages` and `cars` with `--only`.
3. **The start lights read as one bar, not five.** At z 315, x 2262–2271 is ten lamps in a row at y 5–6, with green glass
   in a row at y 4. There is no black between them. `raceday.py gantry` steps every 0.25 m, chooses lamp or black by
   `round(k) % 2`, and floors to blocks, so each black half-step is overwritten by the next lamp step on the same block. The
   rule is **five red lights in a row** [B5.7.2]. A five-light gantry has to show five lights you can count.
   **Fix:** decide lamp or black by whole block column (`floor`ed position, then `col % 2`). That gives five lamp columns
   1 block (0.5 m) wide with 1-block black gaps: 9 blocks, or 6.5 m with 2-wide columns and 1-wide gaps. Keep red above
   green, all dark.
4. **The pit exit lights cannot be seen.** They are at `[2325, 0..2, 57]` (pole, green terracotta off, lit red lamp,
   black cap). The block between them and the lane, x 2324, is solid stone from y −7 to y 5, and stone also stands over
   and around them. From the exit road they are inside the rock (`f1r2_pitexit.png` shows a plain stone wall). The rule
   is red and green lights at the exit, facing cars leaving [B1.6.3].
   **Fix:** put the pole on the pit lane's own edge, on the open side at s 145–150, where the lane meets the white
   exit line at x 2322–2323, z 54–57. Or cut the stone face back 1 block for 3 blocks around it, so the lamps face south
   down the lane. Also add the flashing blue light in the exit road at s 235 [B1.6.3]; it is not built.
5. **Marshal posts more than 500 m apart** [H 2.4]:
   - MP1 (s 165) to MP5 (s 1084): **919 m**, with nothing on Beau Rivage, Massenet or Casino. MP2–MP4 found no room.
   - MP8 (s 1382) to MP10 (s 2042): **660 m**, through the tunnel. MP9 is skipped by design.
   - MP19 (s 2964) to MP1 (s 165): **523 m**, because MP-start on the pit wall is not built.
   
   No post carries its white "MP n" sign [H 2.4].
   **Fix:**
   - Place MP3 (s 723) or MP4 (s 853) on whichever side has 1.5 m behind the barrier, or as a raised platform over the
     barrier line.
   - Place a post at the tunnel exit (s ≈ 1830, on the outer side at the end of the colonnade), and MP9 as a recess.
   - Place MP-start on the pit wall at s 3300 (the starter's post [B5.16.1]).
   - Put one white block ("MP n", 0.4 × 0.3 m, the sign itself working at this scale) on every hut's front.

### Unsourced (may be right; not confirmed)

6. **Paved strip between the track and the pit wall.** It is about 10–15 m wide at s 3120–3260, and a quay building
   stands in it at s 3120, d +16 m. It came with following OSM's *Voie des stands*. Monaco's real gap was **not found**
   (the FIA pit-lane drawing was not read), so check against it.
7. **Footbridge over the start straight at s 3300**, between P2 and P3. It is alpine1's crowd crossing and no source
   read places it. The lights stay in sight beneath it. From P22 the sight line to the lamps passes the bridge about 5 m
   up, under its 6.5 m clearance, and every row nearer the front clears it more easily. *Derived.*
8. **Timing tower** by the start, with the qualifying order from OpenF1 session 11295. No F1 source read here
   describes a position pylon, and the order was not checked against a result read here. A real position tower shows
   numbers or names; this one shows only team colours.
9. **Garage order** is still the 2025 constructors' order, champions nearest the entry (working, as in round 1).
10. **Broadcast cameras** (`cameras.json`, 29). They are data for replays and place nothing in the world, so they do
    not touch accuracy here. Their positions are marked by basis (5 reported, 17 on air, 7 inferred).
11. **Start line on the control line at s 0** is still working (round 1 item 12).

### Working values that differ (not errors), and limits of the scale

- **Cars:** 4 blocks wide (2.0 m) against ≤ 1.9 m [C2.3.1], and 5.5 m long. Readable; leave it.
- **No halo, no number and no roll-hoop camera colour on the cars.** At 0.5 m a block, a halo and a 0.16 m number
  [A2.4] cannot be drawn. One block can show the camera: make the `A` (airbox) block `yellow_concrete` on the second
  car of each team and black on the first [A2.3]. Then the two cars of a team can be told apart.
- **Not built:**
  - grid position numbers beside the boxes (working);
  - the 11 grid panels;
  - the orange lights on the gantry [B5.4.1];
  - the yellow detection line with its sign [B7.2.1].
  
  All are low priority for this moment.

### Ranked fixes (gain for the least work)

| # | Fix | Where | Gain |
|---|---|---|---|
| 1 | Paint the 11 boxes in front of the garages (`pit.boxes` 3160–3290), and clear the old ones | inner lane s 3050–3290 | +0.6 |
| 2 | Clear the old garage fronts, then rebuild garages and cars | s 3190–3252 | +0.5 |
| 3 | Five separate light columns on the gantry | s 15, `raceday.py gantry` | +0.4 |
| 4 | Pit exit lights out of the rock and facing the lane; add the blue light at s 235 | s 145–150, 235 | +0.3 |
| 5 | Marshal posts: Beau Rivage–Casino, tunnel exit, MP-start; MP signs | s 723/853, ~1830, 3300 | +0.4 |
| 6 | Yellow roll-hoop camera block on one car per team | garages | +0.1 |

With fixes 1–5 applied, this would score **8.5 / 10** (geometry 8.5, kit 8.5).

### Credits (round 2)

- `f1` agent: about 45 tool calls and 5 Chunky renders (one retried after a chunk-load error). Skills `f1-rules` and
  `f1-review` (`docs/designers/f1.md`: FIA 2026 regulations and explainers).
- Kit by `raceday.py` and `strip.py`, on the designs of the round-1 reviews: f1, alpine1, adamsapple.
- Data: OpenStreetMap contributors (ODbL), IGN aerial photos and LiDAR HD (© IGN-F / Géoportail, Etalab 2.0), OpenF1
  (the qualifying order), MultiViewer corner numbering.

## Round 3 (2026-12-20, world-v11 after the round-2 fixes)

Reviewer: the `f1` agent again (skills `f1-rules`, `f1-review`, `art-direction-brief`). Same season, keys and marks as
rounds 1–2, plus one new source:

- **[FIA-MON26]** FIA Formula 1 Race Director, 2026 Monaco Grand Prix, Document 7 (04 June 2026): Circuit Map (version 2,
  31.05.26), Pit Lane Drawing (V1, 04/06/2026), Emergency Exits Map and Red Zone. © Formula One World Championship Ltd /
  FIA, read as reference only (`app/out/sources/fia/monaco/`, kept out of the public repo and world releases).

Checked, read only: `track_config.json` (`pit`, `lines`), `raceday.json`, `raceday.py` (marshal posts, boards),
`pit.json`, `stations.csv`, `raceday_write.json`. Block columns were read from the saved world at these places:
- the inner lane and garage fronts, every 1 m from s 3030 to 3300 at seven offsets;
- a full cross-section from the track to the harbour at s 3200;
- the straight's right edge at s 3020, 3100, 3200 and 3280;
- the gantry at z 313–318;
- the pit exit lights, the blue light, and the line of sight to the exit lights from the exit line;
- the exit lane's track-side edge, s 150–230;
- a top-down scan of the pit entry at s 2981;
- the huts and boards of M2B, M4A, M9A, M9C, MP11, M21A and the starter's post.

Renders: `fix_boxes.png`, `fix_garages.png`, `fix_grid.png` and `fix_pitexit.png`, plus my own from
`app/out/render/f1r3_cameras.json`: `f1r3_gantry.png` (from pole), `f1r3_entry.png` (pit entry from above) and
`f1r3_exitlights.png` (exit lane at s 130). A fourth, `f1r3_exitline`, rendered blank (chunks not loaded). I deleted it and
checked the line of sight from block columns instead.

### Verdict

All eight round-2 fixes are in the world, and I checked each one. The race-day kit now reads right: the boxes are in front of
their garages, the teams are in the right order, the start lights are five lamps you can count, the pit exit lights are in
the open, and posts and boards run the whole lap.

The FIA's own pit-lane drawing, read for the first time this round, shows one large error the world has had since the pit
lane moved to the quay. **The garages are on the wrong side of the lane.** Their doors open toward the track, the pit wall
and team stands are on the harbour side, and the fast lane runs along the pit wall on that side.

The overtake detection and activation points are now sourced, and they are not built.

**Accuracy score: 7.5 / 10** (track geometry 7.5, race-day kit 8.0). Round 2 was 6.5 (8.5, 5.5).
- Kit rose by 2.5 because fixes 1–5 landed.
- Geometry fell by 1 because of the new source. The world did not get worse; it is now measured against the circuit's
  own drawing. Round 2 had already flagged the strip between the track and the pit wall as unchecked against that
  drawing (item 6).

### Round-2 fixes, checked in the world

1. **Pit boxes: done.** White box lines run in the inner lane from s 3163 to 3290, one under each garage, and the booms
   stand over them. From s 3030 to 3160 only the fast/inner divider dashes remain, so the old boxes are painted out.
   [B1.6.1] *Sourced.*
2. **Garage fronts: done, and in the FIA order.** Read every 1 m along the front row:
   - McLaren s 3161–73, Mercedes 3175–81, Red Bull 3185–93, Ferrari 3199–3204;
   - Williams 3210–16, Racing Bulls 3222–28, Aston Martin 3234–41, Haas 3244–52;
   - a plain gap at 3253–57;
   - Audi 3258–64, Alpine 3269–77, Cadillac 3281–88.

   This is the order of the [FIA-MON26] pit lane drawing, which numbers the garages from the entry: FIA 1A, FOM 1B,
   FIA 2, then McLaren 3 … Cadillac 13. So the garage order, working in rounds 1–2, is now *sourced*. No Audi, Alpine or
   Cadillac front appears twice any more.
3. **Start lights: done.** At z 315 there are lamps at x 2262, 2264, 2266, 2268 and 2270 (y 5–6), each over green glass
   at y 4, with black between them. `f1r3_gantry.png` shows five separate lamps from pole. [B5.7.2] *Sourced.*
4. **Pit exit lights: done.**
   - At `[2332, -4…3, 22]`: a 2 m pole, then green (off), red lamp and a black cap. They stand in the open, 0.5 m off
     the lane's edge, with the lamps 2.5–3 m above the lane.
   - The block columns from the exit line (s 150) to the lights are clear lane all the way.
   - The blue light is at `[2391, 6, -30]` on a 4.5 m pole.

   [B1.6.3] *Sourced; positions working.*
5. **Armco and fence on the straight's right: done.** At s 3020, 3100, 3200 and 3280 there is a 1 m barrier (painted
   concrete or stone-brick wall) with an iron-bar debris fence about 3 m tall, just beyond the white edge line.
6. **Pit entry and exit edge wall: done, except for the line.**
   - The lane follows the OSM way.
   - A 1 m wall in team/ad colours stands on the exit lane's track-side edge from s 150 to 230.
   - The s 2980 white line does **not** cross the whole lane; see error 3.
7. **Marshal posts: done.**
   - 22 FIA posts and the starter's post are built (`raceday_write.json`). The only post skipped is M9B in the tunnel,
     by design.
   - The longest gap is now M9A → M9C, 441 m (s 1466 → 1907). Every gap is ≤ 500 m. [H 2.4] *Sourced.*
   - Huts were found at all seven posts sampled. Boards (3 × 5 block digits on white) were found at M4A, M9C and MP11
     and on the starter's post.
8. **Paddock structures: done.** At s 3200, between the track barrier and the pit wall, there are flat white buildings
   (smooth quartz roof about 5.5 m up). The town block is gone. But see error 1: by [FIA-MON26], this strip is where the
   garages stand.

### What is still right

- Grid: 22 staggered positions, 8 m apart, yellow fronts and white sides (unchanged; seen in `fix_grid.png`).
- No DRS, and the moment holds together (race morning, empty grid, gantry dark, pit exit red, cars in garages).
- Fast lane 3.5 m with the dashed divider, inner lane 5.5 m, and an empty fast lane.
- Lap length: the world's centre line is about 3.33 km, against 3.337 km [FIA-MON26]. *Sourced, within 0.3 %.*

### Errors (differ from a source), ranked by what a viewer notices and what it gains

1. **The pit complex is mirrored across the lane.** [FIA-MON26] (pit lane drawing) places the F1 garages *between the start
   straight and the pit lane*, backing onto the straight. The lane runs on their far side. The drawing's own strip, from
   the garages out, is: garages → working lane with one box per team → fast lane. So the fast lane, and with it the pit
   wall and team stands, are on the harbour side.

   The world's cross-section at s 3200, from the track outward, is:
   - track and barrier;
   - 17 m of paddock structures;
   - pit wall and fence;
   - fast lane;
   - inner lane;
   - garages, with their doors facing the track and their backs to the harbour.

   Every part is there and in the right order relative to the others. The whole is mirrored. A viewer who knows Monaco
   sees it at once: the team stands should have the yachts behind them.

   **Fix (outcome):**
   - Put the eleven garages (12 m deep) in the strip between the straight's barrier and the lane, doors facing the lane.
     The strip is about 17 m at s 3200 and narrows toward s 3290, where the drawing's garage block also ends before the
     exit.
   - Put the inner lane and boxes along them, the fast lane on the harbour side, and the pit wall with the team stands
     on the harbour edge.
   - Move the paddock structures to where the garages stand now.
   - Keep the FIA order from the entry, with one empty garage between Haas and Aston Martin (error 5).
2. **No overtake detection or activation points.** For 2026, [FIA-MON26] gives the detection point 80 m after T16
   (s ≈ 2790) and activation 40 m after T18 (s ≈ 2940). Straight mode is "N/A" at Monaco. Neither is built.
   **Fix:** a solid yellow line across the track at s ≈ 2790 with its sign, and a sign at s ≈ 2940 where activation
   starts. [B7.2.1] [FIA-MON26]
3. **The pit entry line covers only part of the lane.** At s 2980–2981 the white line runs from the pit-wall edge to about
   the divider, roughly 4 m of the 9 m lane (`f1r3_entry.png`, top-down scan). The rule is a white line *across* the lane
   at the entry [B1.6.3].
   - **Fix:** carry it edge to edge.
   - The drawing also shows a **60 km/h sign and two pit entry status panels (FIA panels 17 and 18)** at the entry. I
     saw neither in the render.
4. **Some post boards do not carry the FIA name.** Seven posts that keep their round-1 numbers do not match
   [FIA-MON26]:

   | Post | Board shows | FIA name |
   |---|---|---|
   | MP1 | 1 | 1B |
   | MP8 | 8 | 8A |
   | MP11 | 11 | 11A |
   | MP12 | 12 | 12A |
   | MP13 | 13 | 13A |
   | MP15 | 15 | 15A |
   | MP19 | 19 | 19A |

   MP10's "10" is right for M10. The starter's post shows "S".

   The FIA map has 40 posts, and 23 are built. The start straight has M20A, M20B, M21B and M21C on its left, and only
   M21A and the starter's post are built there. Every gap is within the 500 m rule, so this differs from the circuit's
   map, not from the regulation.
   **Fix:** change the labels to the FIA names. Add M20B and M21B beside the control line where the strip allows, then
   the others in order of the longest gaps.
5. **The empty garage is in the wrong place.** The drawing has one unused (grey) garage between Haas (10) and Aston
   Martin (9). The world's gap is between Haas and Audi (s 3253–57). Small; fold it into fix 1.

### Unsourced (may be right; not confirmed)

6. **Starter's post** at s 3300, on the left. The hut sits beneath the solid stair of the s 3300 footbridge, and its board
   is wedged against the barrier. [FIA-MON26] draws no separate starter's post. At the control line it shows M21B on
   the left and FIA light panel 1. Consider relabelling it 21B, or moving it clear of the stair.
7. **Light panels.** [FIA-MON26] numbers its own FIA light panels (1–19 round the lap, and 17 and 18 at the pit entry), at
   places that are not always at a marshal post. The world puts one dark panel on each hut. That is fine for this moment;
   the positions are not the FIA's.
8. **The white rectangle at the pit entry mouth** (right of the lane, `f1r3_entry.png`) is not on the drawing.
9. Carried from round 2: the s 3300 footbridge, the timing tower, the broadcast cameras, and the start line on the
   control line. On the FIA map the start-line and control-line symbols sit together, and the two cannot be separated
   at the map's scale.

### Working values that differ (not errors)

- Pit exit lights at s 166, 16 m past the exit line, on the harbour side. The drawing's photo shows the light unit just
  past the exit line. Acceptable.
- FIA and FOM garages (1A, 1B, 2) are not built (stated). Pit lane 9 m against 12 m (stated, quay width).
- Cars: no halo, number or roll-hoop camera colour at 0.5 m a block (round 2); the yellow airbox block is still open.

### Ranked fixes (gain for the least work)

| # | Fix | Where | Gain |
|---|---|---|---|
| 1 | Mirror the pit complex: garages on the track side, fast lane, pit wall and stands on the harbour side; paddock to the harbour side; empty garage between Haas and Aston Martin | s 2980–3295 | +0.8 |
| 2 | Overtake detection line and sign; activation sign | s ≈ 2790, ≈ 2940 | +0.2 |
| 3 | Pit entry line across the full lane; 60 km/h sign; pit entry status panels | s 2980 | +0.1 |
| 4 | Post boards to the FIA names; M20B and M21B by the control line | 7 posts, s 3250–3320 | +0.2 |
| 5 | Yellow airbox block on one car per team | garages | +0.1 |

With fixes 1–4 applied, this would score **8.8 / 10** (geometry 8.8, kit 8.8).

### Credits (round 3)

- `f1` agent: about 40 tool calls and 4 Chunky renders (one blank, deleted). Skills `f1-rules` and `f1-review`
  (`docs/designers/f1.md`: FIA 2026 regulations and explainers).
- Kit by `raceday.py` and `strip.py`, on the designs of the round-1 and round-2 reviews: f1, alpine1, adamsapple.
- Sources: the FIA Race Director's 2026 Monaco event notes [FIA-MON26] (© F1/FIA, reference only), OpenStreetMap
  contributors (ODbL), IGN aerial photos and LiDAR HD (© IGN-F / Géoportail, Etalab 2.0), and MultiViewer corner numbering.

## Round 4 (2026-12-20, world-v11 after the round-3 fixes)

Reviewer: the `f1` agent again (skills `f1-rules`, `f1-review`, `art-direction-brief`). Same season, keys and marks as
rounds 1–3. [FIA-MON26] was re-read this round: page 3 (pit lane drawing and its photos) and the post names on the
circuit map.

Checked, read only: `track_config.json` (`pit`, `lines`, `overtake`), `raceday.json`, `raceday_plan.json`,
`raceday_write.json`, `pit.json` and `raceday.py` (signs, boards, cars). Block columns were read from the saved world at
these places:
- full cross-sections from the track to the harbour at s 3200, 3250, 3272 and 3300;
- the garage fronts every 4 m from s 3140 to 3296, and the harbour edge of the lane over the same stretch;
- a top-down scan of the lane surface at s 3190–3215, 2972–2992, 2994–3010, 3286–3302 and 0–14;
- everything over the lane between y −5 and 8, every 1 m from s 3146 to 3295;
- the straight's right edge, every 2 m from s 3260 to 3324 and from s 0 to 20;
- the start line and the gantry lamps at z 343–347;
- the detection line (a raw x/z grid), and the DET and ACT boards;
- the boards of M13A, M20B, M21A, M21B and the starter's post.

Renders: `mirror_lane.png`, `mirror_pitstraight.png`, `mirror_pitentry.png` and `mirror_footbridge.png`, plus my own
from `app/out/render/f1r4_cameras.json`: `f1r4_exit.png` (the pit lane from s 3325 toward the exit line) and
`f1r4_det.png` (a driver's view of the detection line from s 2765). Two more, `f1r4_pitwall` (the camera ended up just
above a paddock roof) and `f1r4_act` (aimed into the barrier), showed nothing useful, so I deleted them and used block
columns instead.

### Verdict

The big round-3 error is fixed. The pit complex now matches the FIA drawing:
- the garages stand between the straight's barrier and the lane, with their doors on the lane;
- they are in the FIA order, with the unused unit between Aston Martin and Haas;
- the boxes are on the garage half of the lane and the fast lane is on the harbour half;
- the pit wall and the eleven team stands are on the harbour edge, with the yachts behind them.

Detection, the pit entry and the post names are also done. What is left is smaller, and three items are new or newly
visible:
- the pit exit lights are now 158 m past the exit line;
- a second set of booms reaches over the fast lane from the pit wall;
- the activation board stands on a rooftop, where a driver cannot see it.

**Accuracy score: 8.5 / 10** (track geometry 8.8, race-day kit 8.3). Round 3 was 7.5 (7.5, 8.0).
- Geometry rose by 1.3, which is what round 3 forecast for the mirror (fix 1).
- Kit rose by only 0.3, against the 0.8 forecast. Fixes 2–4 landed, but the exit lights, the booms, one missing car and
  the ACT board took some of it back.

### Round-3 fixes, checked in the world

1. **The pit complex is mirrored: done.** Cross-section at s 3200, from the track out:
   - track (9 m) and a white edge line;
   - armco with a 3 m iron-bar fence;
   - a garage block 17 m deep with its roof about 8 m up, its back to the barrier and its front on the lane;
   - the lane (9 m): a 5.5 m working lane with the box lines, a dashed divider, then a 3.5 m fast lane;
   - the pit wall (a 1.5 m wall with a 2 m fence) carrying the team stand;
   - behind it, a paddock unit.

   Garage fronts, read from the entry:
   - FIA (s ≈ 3148), FOM (≈ 3160), FIA (≈ 3168);
   - McLaren (≈ 3176–80), Mercedes (≈ 3184–92), Red Bull (≈ 3196–3204), Ferrari (≈ 3208);
   - Williams (≈ 3220), Racing Bulls (≈ 3224–28), Aston Martin (≈ 3236–40);
   - the grey unused unit (≈ 3248–52);
   - Haas, Audi (≈ 3260–68), Alpine (≈ 3272–80), Cadillac (≈ 3284–88).

   That is the [FIA-MON26] drawing's 1A … 13 with the grey unit in its place, so the order is *sourced*. The stands on
   the wall follow the same order in team colours (McLaren s ≈ 3164 … Cadillac ≈ 3280).

   The box lines are 3 m across, on the garage side of the divider (s 3190–3215 scan). The fast lane is the 3.5 m next
   to the wall and has nothing on its surface [B App. B1] [B1.6.1]. The divider jogs 1.5 m sideways at s 3000–3003,
   where the mirror starts. That is acceptable.
2. **Overtake detection: done.**
   - A solid yellow line crosses the track edge to edge at s 2790 (raw x/z grid, x 2466–2485). [B7.2.1] [FIA-MON26]
     *Sourced.*
   - The yellow-on-black "DET" board stands on the left at s 2793, about 5 m above the track. `f1r4_det.png` shows it
     readable before the line.
   - The "ACT" board was built (`ACT@2940`). However, it stands on a rooftop south of the track, at x 2579–2581,
     z 990–997, y 12–16. That is about 15 m off the centre line and 10–12 m up. See error 2.
3. **Pit entry: done.**
   - The white line at s 2981 runs edge to edge across the 9 m lane (top-down scan). [B1.6.3] *Sourced.*
   - The 60 km/h roundel is at s 2984 (`mirror_pitentry.png`).
   - Panels 17 (inside the loop, s 2949) and 18 (outside, s 2988) are black with yellow numbers on 4 m poles. These are
     the drawing's "Pit Entry Status Panels" 17 and 18. *Sourced* [FIA-MON26].
   - The pit exit line is now at s 8 and also runs edge to edge.
4. **Post boards: done.**
   - 1B, 8A, 11A, 12A, 13A, 15A and 19A all match the [FIA-MON26] post names (M1B, M8A, M11A, M12A, M13A, M15A, M19A).
   - Boards are present at M20B (s 3280), M21B (s 8) and M21A (s 26), all on the left as on the map.
   - The starter's post is at s 3312, on the left, clear of the footbridge stair. I read only a partial board there.
   - 25 posts are built. Every gap is ≤ 500 m [H 2.4].
   - Housekeeping: in `raceday.json`, the `fia` field still says M13, M15 and M19 where the labels (correctly) say 13A,
     15A and 19A.
5. **Unused garage between Aston Martin and Haas: done** (folded into 1).

Also checked:
- **Armco and pit wall.** At s 3250 and 3290 the barrier is armco height with its fence. From s 3296 to 3324 it is a
  1.5 m wall with a 2 m fence. Between the track's white line and the lane's white line there are 3 blocks (1.5 m): the
  barrier and its footing. This matches the change list.
- **Gantry at s 0.** The black panel at z 345 spans x 2258–2275, with its underside 6 m above the track. It carries
  five red lamps at x 2265, 2267, 2269, 2271 and 2273, each over green glass, centred on the track. [B5.7.2] *Sourced.*

### What is still right

- Grid: 22 staggered positions, 8 m apart, yellow fronts and white sides. Pole is at s 3314, 23 m behind the line.
- No DRS anywhere. The moment holds together: race morning, empty grid, gantry dark, cars in garages.
- The start line at s 0 crosses the whole track. It is stepped across two rows because the track is a little off
  north–south.

### Errors (differ from a source), ranked by what a viewer notices and what it gains

1. **The pit exit lights are 158 m past the exit line.** The exit line moved to s 8 (per the drawing), but the red and
   green pair is still at s 166, `[2332, −4, 22]`. The drawing's "Pit Exit" photo shows the lights at the exit, on the
   left-hand wall. The rule puts them *at the pit exit* [B1.6.3]. In `f1r4_exit.png` the exit line has no light beside
   it.

   **Fix:** put the red and green pair at s 8–12 on the track-side pit wall, facing up the lane. That wall stands
   there, and the harbour side is a cut bank, so the lights need no ground there. Keep the blue light where it is.
2. **The ACT board cannot be seen from the track.** It is on a roof about 15 m off the line and 10–12 m up. From the
   approach at s 2915 the building is in the way. The sign belongs *beside the track where the zone starts* [B7.1.1].

   **Fix:** stand it on the barrier at s ≈ 2940, with its face 2–3 m above the track, on whichever side has room. Do the
   same for "DET" if it is ever moved; at present it can be read.
3. **One car short.** `raceday_write.json` reports 21 cars, and eleven teams need 22, two per garage [A2.3.2]. I did
   not find which garage is one car short.

   **Fix:** give the short garage its second car. If the garage is too shallow, move its pair 0.5 m toward the door.

### Unsourced (may be right; not confirmed)

4. **Booms over the fast lane.** There are two sets of booms 6 m up (y 5):
   - From the garage fronts, over the boxes (orange at McLaren, s 3180, and five more places). This is the boom
     [B1.6.1] describes.
   - From the pit wall stands, black or grey, across the whole 3.5 m fast lane to the divider, with lamps at the
     divider. They are at about s 3150, 3166, 3178, 3187, 3205, 3223, 3241, 3249, 3261 and 3273.

   No source puts equipment over the fast lane, and these lamps hang over the divider, not over a box. Viewers see them
   first in `mirror_lane.png`.

   **Fix (outcome):** cut the pit-wall booms back to the stand, so the fast lane is open to the sky. Make sure each of
   the eleven boxes has its own boom from its garage front.
5. **The s 3300 footbridge** (6.5 m clear) still spans both the straight and the pit lane at the control line, with a
   stair on the paddock side. It was carried from round 2, and the FIA map neither confirms nor rules it out. A second
   deck at s ≈ 3250 spans the track and ends against the back of the garage block (Haas/unused). It is not on the
   drawing. Which crossings exist is alpine1's call.
6. **Paddock units:** two units behind the pit wall at s ≈ 3196–3220 and 3228–3252 (three skipped for room). Their size
   is working, but their place now matches the drawing.
7. **Light panels:** unchanged from round 3. There is one dark panel per hut, plus FIA panels 17 and 18 at the entry.

### Working values that differ (not errors)

- **Gantry over the line.** It is now hung over the start line at s 0. The general code's guide [H 2.5.6] puts the lights
  10–25 m *after* the start line (it was at s 15 before). The FIA map draws the start and control lines together and
  gives no gantry position. It reads well; it is a guide, not an F1 article.
- Pit lane 9 m against 12 m [O 7.9] (stated, quay width). FIA and FOM units have no team colours, cars or boxes (as
  drawn).
- Cars: no halo, number or roll-hoop camera colour at 0.5 m a block (round 2). The yellow airbox block is still open.

### Ranked fixes (gain for the least work)

| # | Fix | Where | Gain |
|---|---|---|---|
| 1 | Red/green pit exit lights at the exit line, on the track-side pit wall | s 8–12 | +0.2 |
| 2 | Pit-wall booms cut back off the fast lane; one garage-side boom over each of the 11 boxes | s 3146–3290 | +0.2 |
| 3 | 22nd car; ACT board on the barrier at eye height | garages; s ≈ 2940 | +0.2 |
| 4 | Yellow airbox block on one car per team | garages | +0.1 |

With fixes 1–3 applied, this would score **9.0 / 10** (geometry 8.8, kit 9.2).

### Credits (round 4)

- `f1` agent: about 45 tool calls and 4 Chunky renders (two kept, two deleted as unhelpful). Skills `f1-rules` and
  `f1-review` (`docs/designers/f1.md`: FIA 2026 regulations and explainers).
- Kit by `raceday.py` and `strip.py`, on the designs of the round-1 to round-3 reviews: f1, alpine1, adamsapple.
- Sources: the FIA Race Director's 2026 Monaco event notes [FIA-MON26] (© F1/FIA, reference only), OpenStreetMap
  contributors (ODbL), IGN aerial photos and LiDAR HD (© IGN-F / Géoportail, Etalab 2.0), and MultiViewer corner numbering.

## Round 5 (2026-12-20, world-v11 after the round-4 fixes)

Reviewer: the `f1` agent again (skills `f1-rules`, `f1-review`, `art-direction-brief`). Same season, keys and marks as
rounds 1–4. [FIA-MON26] was used only for the post names and the pit exit photo already read in round 4.

Checked, read only: `raceday.json` (`pit_exit_lights`, `signs`, `cars`, `marshal_posts`), `raceday_write.json` and the
boom eraser in `raceday.py` (`old_row`). Block columns were read from the saved world (after `save-all flush`) at these
places:
- the pit wall across the exit at z 321–326 (x 2276–2292), the old light spot at s 166 and the blue light at s 235;
- everything over the lane between y 1 and 8, every 0.5 m from s 3140 to 3296, on both halves of the lane;
- full cross-sections at s 3205 and 3223, from the garage block to the pit wall;
- a top-down scan of the Alpine and Cadillac garages (s 3270–3296);
- the ACT board (x 2543–2556, z 972–991), the ground upstream of it, and a line-of-sight test from the track centre
  at s 2920–2945 to twelve points on its face;
- the road surface along the straight (z 344–440) and the lane (s 3280–3318).

Renders: `r5fix_exit.png`, `r5fix_grid.png` and `r5fix_harbourroof.png`, plus my own from
`app/out/render/f1r5_cameras.json`:
- `f1r5_exitlights.png`: the lane from s ≈ 3306 toward the exit;
- `f1r5_fastlane.png`: the fast lane from s 3146, looking toward the exit;
- `f1r5_act.png`: a driver's view out of Rascasse. The board does not show in it; the line-of-sight test says why.

### Verdict

Two of the three round-4 fixes are in the world:
- the pit exit lights are at the exit;
- the 22nd car is in its garage.

The third is half done. The ACT board is now beside the road at the right height, but the building line on its side
hides most of it until a car is 15 m away.

The boom fix is not in the world. The booms from the pit wall still reach over the fast lane, as they did in round 4.
The change list says "erased", but the eraser's own log reports only 7 cells cleared (`old_row_cleared.boom_cells`).

**Accuracy score: 8.8 / 10** (track geometry 8.9, race-day kit 8.7). Round 4 was 8.5 (8.8, 8.3).
- Kit rose by 0.4: the exit lights (+0.2), the 22nd car (+0.2), and the ACT board, which is visible but screened
  (+0.1). The two boxes that now have no boom take back 0.1. The fast-lane booms gain nothing, since they are unchanged.
- Geometry rose by 0.1. The straight is level at the line. The 0.5 m step at s 3293 is the only road fault I found
  on the straight and the lane.
- This is not 9.0. Round 4's forecast assumed the booms were fixed, and they are not.

### Round-4 fixes, checked in the world

1. **Pit exit lights: done.** At x 2282, z 324 (s 10, 2 m past the exit line at s 8), on the track-side pit wall:
   - the wall is 1.5 m (y −8 to −6), with a 2 m fence above it (y −5 to −2) and a 2 m pole (y −1 to 2);
   - on the pole, green at y 3, red at y 4 and a black cap at y 5. Red is above green [H 2.5.6];
   - there is a black screen at z 323, downstream, so the face points up the lane.

   In `f1r5_exitlights.png`, red over green is clear against the sky, under the start gantry, from 28 m up the lane.
   The old pair at s 166 (x 2332, z 22) is gone; only the path is left. The blue light at s 235 (x 2391, z −30) is in
   place. [B1.6.3] *Sourced.*

   The lamps are concrete, not lamps. Which light is lit, and when, is not something a still scene has to show.
2. **Booms over the fast lane: not done.** Over the harbour half of the lane (the fast lane, between the divider and
   the pit wall at 10 blocks from the centre), there are still booms at y 4–5 from the pit-wall stands. Each runs
   across the full 3.5 m and ends in redstone lamps over the divider. They are at:
   - s ≈ 3150, 3168 and 3187 (y 5);
   - s ≈ 3205 (light grey) and 3223 (light blue), seen in full in the cross-sections;
   - s ≈ 3241, 3249, 3261 and 3273 (y 4).

   That is nine, against round 4's ten; only the one at s ≈ 3178 has gone. `f1r5_fastlane.png` shows them plainly from
   the lane.

   On the garage half, booms come from the garage fronts at:
   - s ≈ 3180 McLaren (orange), 3190 Mercedes (black) and 3199 Red Bull (blue);
   - s ≈ 3228 Racing Bulls (white) and 3238 Aston Martin (green);
   - s ≈ 3257 Haas, 3266 Audi (grey), 3276 Alpine (light blue) and 3285 Cadillac.

   That is nine of eleven. **Ferrari (≈ 3208) and Williams (≈ 3220) have no boom** between y 1 and 8.

   Likely cause, for whoever fixes it: `old_row()` erases at the old row's evenly spaced team positions, only at
   `y + 12`, and skips columns of the strip mask. The booms that are left stand at the pit-wall stands' positions, not
   at the old row's positions.
3. **22 cars: done.** `raceday_write.json` reports 22. The top-down scan shows two car footprints in each of the Alpine
   and Cadillac garages, with Cadillac's pair slid toward the middle of the unit. [A2.3.2] *Sourced.*

   **ACT board: moved, but only partly readable.** It is a yellow-on-black board, x 2551–2553, z 981–991:
   - its bottom row is at y −3, 2.5 m over the road (y −8), and its top is at y 3;
   - it stands on a post just behind the left barrier at s ≈ 2952, at right angles to the road, facing the approach.
     That is the place and the way to face [B7.1.1].

   However, the board runs 0.5–5.5 m *away* from the track, behind the line of the building fronts on that side
   (x 2557, z ≥ 985; x 2563, z ≥ 979). From the track centre:
   - at s 2920–2935 (19–34 m out, just after the corner), 3 of 12 test points on its face can be seen;
   - at s 2940–2945 (11–15 m out), 6 of 12.

   In `f1r5_act.png` it does not show at all. That counts as an improvement on a rooftop, but not as a sign a driver
   reads on the way in.

   Housekeeping: `raceday.json` still says `"side": "right"` for ACT, but the board was built on the left (`ACT@2952l`).
   The `fia` ids now read M13A, M15A and M19A. Done.

Also checked:
- **The straight is level at the line.** The track centre reads y −9 from z 440 to 344, through s 3294–3322. The lane
  is at y −8 up to s 3293 and at y −9 from s 3294, a one-block (0.5 m) step across the lane. That is as stated.
- **The quay is clear.** In `r5fix_harbourroof.png` there is no old garage roof over the lane (log: 104 roof cells
  cleared).

### What is still right

- Pit complex in the FIA order and the mirror (round 4), the stands in team colours on the harbour wall, the boxes on the
  garage half, the entry and exit lines edge to edge, the 60 roundel, and panels 17/18.
- Grid: 22 staggered positions 8 m apart, yellow fronts and white sides. The gantry over s 0 has five reds over green.
  No DRS anywhere. Race morning, empty grid, cars in garages.
- Detection line at s 2790 with its DET board. 25 posts, each with an FIA name where the map gives one, and every gap
  ≤ 500 m.

### Errors (differ from a source), ranked by what a viewer notices and what it gains

None new. The exit-light error and the car count are closed.

### Unsourced (may be right; not confirmed)

1. **Booms over the fast lane** (round 4, item 4, still open). There are nine, at s ≈ 3150–3273, from the pit wall to
   the divider. No source puts equipment over the fast lane, and [B1.6.1] keeps it clear. Viewers see this first, in
   any shot along the lane.

   **Fix (outcome):** the fast lane is open to the sky between the divider and the pit wall from s 3146 to 3290.
   Nothing is left above y −6 between offsets +2 and +9 from the lane's centre. The stands keep their own roofs,
   1.5 m deep.
2. **Ferrari and Williams have no box boom.** Every other box has one from its garage front.

   **Fix:** a boom in team colour from each of those two garage fronts, out over its box, at the height of the others
   (y 5 at s < 3210, y 4 beyond).
3. **ACT board screened by buildings.**

   **Fix (outcome):** a driver leaving Rascasse can read the whole board from 30 m. Either:
   - turn it so it stands within 1.5 m of the barrier, with the letters stacked or the board narrower; or
   - hang it over the barrier on the track side.

   If the left side has no room, the right-hand (harbour) side at s 2940–2955 is open.
4. Footbridges at s 3250 and 3300, the paddock units, and one panel per hut: unchanged from round 4.

### Working values that differ (not errors)

- The lane has a 0.5 m step at s 3293/3294 (y −8 to y −9), 13 m before the control line. No rule covers it, but a real
  pit lane is smooth. Ramp it over 2–3 m.
- Gantry over s 0 rather than 10–25 m after it [H 2.5.6, a guide]. The lane is 9 m against 12 m [O 7.9]. Cars have
  no halo, number or camera colour at 0.5 m a block. All as in round 4.

### Ranked fixes (gain for the least work)

| # | Fix | Where | Gain |
|---|---|---|---|
| 1 | Clear the nine pit-wall booms off the fast lane (erase what is actually there, not the old row's positions) | s 3146–3290, offsets +2…+9, y 3–6 | +0.2 |
| 2 | Booms for Ferrari and Williams from their garage fronts | s ≈ 3208, 3220 | +0.1 |
| 3 | ACT board readable from 30 m (nearer the barrier, or narrower and stacked) | s ≈ 2950 | +0.1 |
| 4 | Ramp the 0.5 m lane step | s 3292–3295 | +0.05 |

With fixes 1–3 applied, this would score **9.1 / 10** (geometry 8.9, kit 9.3).

### Credits (round 5)

- `f1` agent: about 35 tool calls, about 2,600 block columns read through `bridge column` in a few batched calls, and
  4 Chunky renders, 3 of them kept (`f1r5_act` was rendered twice; the first run wrote no file). Skills `f1-rules` and
  `f1-review` (`docs/designers/f1.md`: FIA 2026 regulations and explainers).
- Kit by `raceday.py` and `strip.py`, on the designs of the round-1 to round-4 reviews: f1, alpine1, adamsapple.
- Sources: the FIA Race Director's 2026 Monaco event notes [FIA-MON26] (© F1/FIA, reference only), OpenStreetMap
  contributors (ODbL), IGN aerial photos and LiDAR HD (© IGN-F / Géoportail, Etalab 2.0), and MultiViewer corner
  numbering.

## Round 6 (2026-12-21, world-v11 after the round-5 fixes)

Reviewer: the `f1` agent again (skills `f1-rules`, `f1-review`, `art-direction-brief`). Same season, keys and marks as
rounds 1–5. [FIA-MON26] was not reopened; the post names, the pit drawing and the ACT position are as read before.

Checked, read only: `raceday.json` (`garages.old_row.lane_band`, `signs`), `track_config.json` (`pit.level`,
`pit.ramp_slabs`), `old_row()` in `raceday.py` and its log (`old_row_cleared`: 0 roof, 7 boom, 3,401 lane-band cells).
Block columns were read from the saved world (after `save-all flush`), with the lane's own centre line from `pit.json`:
- the fast lane, every 0.5 m from s 3140 to 3296 and every 0.25 m from 1.0 to 4.5 m off the lane centre, y −7 to 10
  (2,451 columns);
- the garage half, −4.5 to +1.0 m, y −5 to 9 (3,689 columns), and a 7 × 7 neighbourhood round every redstone lamp
  found, to tell a boom's end lamp from a loose one;
- full cross-sections at s 3180 and 3256;
- the ACT board and the ground round it (x 2560–2591, z 938–974, y −12 to 14);
- the lane surface across the steps at s 3219–3225 and 3291–3297, and the centre from s 3294 round to 75.

Renders: `r6fix_fastlane.png` and `r6fix_act.png`, plus my own from `app/out/render/f1r6_cameras.json`:
- `f1r6_act.png`: a driver's eye 1 m over the road about 21 m before the board;
- `f1r6_lanelamps.png`: from the working lane at s 3196, 4 m up, looking toward the exit.

### Verdict

All three round-5 fixes are in the world, and this time the fast lane really is clear. One thing the clear left behind:
- the lane band starts 0.75 m off the lane centre, so the inner ends of the old pit-wall booms were not touched;
- their redstone lamps now hang in the air over the divider, 6 m up, with nothing holding them.

The fixer's scan called two of them "divider lamps" at s 3208 and 3237. Those two are the end lamps of the Ferrari and
Aston Martin booms, and they are fine. The floating ones are elsewhere.

**Accuracy score: 8.9 / 10** (track geometry 8.9, race-day kit 8.9). Round 5 was 8.8 (8.9, 8.7).
- Kit rose by 0.2:
  - the fast lane is clear (+0.2);
  - Ferrari and Williams have their booms (+0.1);
  - the ACT board is on the barrier and in sight, and its letters are right, but at 0.5 m a pixel they read as stripes
    from 20 m (+0.05);
  - the seven loose lamps over the lane are a new artefact, seen in any lane shot (−0.15).
- Geometry: the steps are crossed on one row of slabs and the lane is level from s 3294 to 70. A single row is a
  0.25 m half-step, not the 2–3 m ramp asked for, so +0.03; it stays at 8.9.
- The two halves average 8.9. This is not 9.0: the loose lamps hold it back, and they are a few minutes' work.

### Round-5 fixes, checked in the world

1. **Fast lane open to the sky: done.** From 1.0 to 4.0 m off the lane centre (the divider to the wall's foot), there
   is nothing between y −6 and y 10 anywhere from s 3140 to 3296. Only the road (y −7 or −8), the dashed divider and the
   two slab rows at s 3222 are there.
   - At 4.25–4.5 m, the lane's last half-metre against the wall, the stands' end walls (y 4–5, s 3177–3197 and
     3254–3288) and roof edges (y 10, s 3254–3288) overhang by one block. That is the stand reaching its own wall, not
     equipment over the fast lane; leave it.
   - `r6fix_fastlane.png` and `f1r6_lanelamps.png` both show the open strip by the wall. [B1.6.1] *Sourced.*
2. **Ferrari and Williams booms: done.** Red at s 3208 and blue at s 3217–3218, both at y 5, from the garage front
   (o −4.5 and −4.25) to lamps at o −0.75 to 0. Williams starts one block short of the lintel; no one will see it.
   Eleven booms now, one per team, each in its team colour. *Working detail on a sourced item* [B1.6.1] [F1-pit].
3. **ACT board readable: mostly done.** The board is at x 2571–2572, z 947–949, on the right as `raceday.json` now says.
   - It is three blocks wide and 17 high, y −4 to 12, on a post at z 948. Its face points up the road toward Rascasse.
   - Read off the blocks, black on yellow from the driver's side, it spells A, C and T. Each letter is 3 × 5 cells with a
     yellow row between, so the text is right.
   - In `f1r6_act.png`, from about 21 m out, the whole board stands clear above the barrier against the sky. At 0.5 m a
     cell, a three-cell letter reads as a pattern of stripes. The "A" is the hardest to read. [B7.1.1] *Sourced: a sign
     where the zone starts; its size and lettering are not sourced.*
   - It stands on the paved nose between the track and the pit entry, about 2 m from where the lane's centre line
     starts. That is no rule of mine, but `alpine1` may want to look at a mast on the pit-entry nose.
4. **Lane steps (working value): done, as one row.** Polished blackstone slabs span the full width at s 3222 (y −7 over
   −8) and s 3293–3294 (y −8 over −9), and the centre has one at s 70. The lane is at y −9 from s 3294 to 70 and at
   y −8 from 71.

### What is still right

- Everything in round 5's list: the FIA garage order and the mirror, the boxes on the garage half, the entry and exit
  lines, the 60 roundel, panels 17/18 and the exit lights (red over green).
- Grid: 22 staggered positions 8 m apart. Five-red gantry. 22 cars in garages. No DRS. DET at s 2790. 25 posts with
  FIA names.

### Errors (differ from a source), ranked by what a viewer notices and what it gains

None.

### Unsourced (may be right; not confirmed)

1. **Loose lamps over the lane.** There are seven clusters, ten redstone lamps in all. None touches any other block,
   even at a corner. All are 0.25 m either side of the lane centre, inside the divider on the working-lane side:

   | s | Where | Blocks (x, y, z) |
   |---|---|---|
   | 3150 | FIA unit | 2392, 5, 666 |
   | 3168 | FIA/FOM | 2381, 5, 633 |
   | 3186.5 | between McLaren and Mercedes | 2371–2372, 5, 598 |
   | 3204.5 | between Red Bull and Ferrari | 2362, 5, 564 |
   | 3222.5 | between Williams and Racing Bulls | 2353–2354, 4, 531 |
   | 3241 | between Aston Martin and the unused unit | 2346–2347, 4, 498 |
   | 3260.5 | between Haas and Audi | 2331, 4, 461 |

   These are the old pit-wall booms' end lamps, at round 5's boom positions. `f1r6_lanelamps.png` shows two of them
   plainly against the sky. Nothing in a pit lane hangs unsupported over the cars.

   **Fix (outcome):** no block over the lane between y −6 and y 10 that is not part of a garage boom, a stand or a
   sign. The quick way is to widen `lane_band` to start at −0.5 m, or to clear any lamp with no solid neighbour. Keep
   the team booms' own end lamps at s 3179.5, 3189, 3199, 3208, 3217.5, 3227.5, 3237, 3256, 3266, 3275.5 and 3285.
2. **ACT lettering at block scale.** It is correct but hard to read from a driving distance.

   **Fix (outcome):** the letters read at 20 m. Either:
   - widen the board to five cells, so each letter is 5 × 7; or
   - drop the letters and show the zone's start as a plain sign with a coloured band.

   The sign's look is not sourced; only its place is.
3. Footbridges at s 3250 and 3300, the paddock units, and one panel per hut are unchanged from round 4.

### Working values that differ (not errors)

- Each lane step is crossed by a single slab row, a 0.25 m half-step, rather than a ramp. Smooth enough for a still
  scene.
- Gantry over s 0 rather than 10–25 m after it [H 2.5.6, a guide]. The lane is 9 m against 12 m [O 7.9]. Cars have no
  halo, number or camera colour at 0.5 m a block. All as in rounds 4–5.

### Ranked fixes (gain for the least work)

| # | Fix | Where | Gain |
|---|---|---|---|
| 1 | Clear the ten loose lamps over the divider; keep the eleven booms' own end lamps | s 3150–3261, o −0.25…+0.25, y 4–5 (table above) | +0.15 |
| 2 | ACT letters readable at 20 m (a 5-cell board, or a sign without letters) | x 2571, z 947–949 | +0.05 |
| 3 | Ramp the two lane steps over 2–3 m instead of one slab row | s 3220–3223, 3292–3295 | +0.05 |

With fix 1 alone this would score **9.0 / 10**. With 1–3, **9.1** (geometry 9.0, kit 9.1).

### Credits (round 6)

- `f1` agent: about 30 tool calls.
  - About 6,500 block columns read through `bridge column`, in batched calls from one scan script that follows the
    lane's centre line from `pit.json`.
  - 2 Chunky renders, `f1r6_act` and `f1r6_lanelamps`.
  - Skills `f1-rules` and `f1-review` (`docs/designers/f1.md`: FIA 2026 regulations and explainers).
- Kit by `raceday.py` and `strip.py`, on the designs of the round-1 to round-5 reviews: f1, alpine1, adamsapple.
- Sources: the FIA Race Director's 2026 Monaco event notes [FIA-MON26] (© F1/FIA, reference only), OpenStreetMap
  contributors (ODbL), IGN aerial photos and LiDAR HD (© IGN-F / Géoportail, Etalab 2.0), and MultiViewer corner
  numbering.

## Round 7 (2026-12-21, world-v11 after the round-6 fixes)

Reviewer: the `f1` agent again (skills `f1-rules`, `f1-review`, `art-direction-brief`). Same season, keys and marks as
rounds 1–6. [FIA-MON26] was not reopened.

Checked, read only, from the saved world (after `save-all flush`), with the lane's own centre line from `pit.json`:
- the ten loose lamps of round 6's table, one column each, y 2–7;
- the whole lane volume, y −5 to 14, offsets −8 to +8 m: s 2940–3145, 3130–3300 (−5 to +5 m) and 3300 round to 259,
  about 34,000 columns; every redstone lamp, and every block group that touches nothing else, even at a corner;
- the garage side before the garages, s 3030–3150, −22 to −5 m, y 0–16;
- the lane surface over its whole length, every 0.5 m along and 0.25 m across, for full-block steps;
- the ACT board and its post (x 2570–2573, z 946–950, y −14 to 13).

Renders: `r7fix_lanelamps.png`, `r7fix_act.png`, `r7fix_entryclimb.png`, and my own `f1r7_entrybooms.png` (camera in
`app/out/render/f1r7_cameras.json`): from the lane at s 3045, 2 m up, looking down the lane toward the garages.

### Verdict

The three round-6 fixes are in the world. But round 6 scanned the lane only from s 3140, and this round's wider scan
finds what lies before that:
- five floating, team-coloured pit booms with their lamps, at s 3059–3132;
- the frames they once hung from, on the garage side;
- pieces of a cleared building over the trees beyond.

These are the first thing a viewer sees when they drive into the pit lane (`f1r7_entrybooms.png`). They were there in
round 6, so round 6's 8.9 was a little generous. They are the same kind of artefact as the loose lamps, only larger.

**Accuracy score: 8.9 / 10** (track geometry 8.9, race-day kit 8.9). Round 6 was 8.9 (8.9, 8.9).
- Kit:
  - the loose lamps are gone (+0.15);
  - the ACT sign now reads as a sign, not as letters (+0.03);
  - the five floating booms, which this round is the first to see, cost −0.2;
  - net 8.88, so it stays at 8.9.
- Geometry: the lane steps are ramped from s 2940 round to 260 (+0.04). One full-block step is left at the exit merge,
  and two small ones elsewhere (below). 8.94, so 8.9.
- Not 9.0. With the five booms and their frames cleared, kit is 9.1 and the whole is **9.0**.

### Round-6 fixes, checked in the world

1. **Loose lamps over the divider: done.** All ten lamps of round 6's table are air, from y 2 to 7.
   - In the garage stretch, s 3140–3300, there are 31 redstone lamps over the lane. All of them belong to the eleven
     team booms, at s 3179.5, 3189, 3199, 3208, 3217.5, 3227.5, 3237, 3256, 3266, 3275.5 and 3285. Each touches its
     boom's concrete, at a face or, on the stepped diagonal booms (3208, 3266, 3285), at an edge.
   - The fast lane from 1.0 to 4.0 m is clear between y −5 and 10 from s 3140 to 3296. The only exception is the s 3300
     footbridge, as before.
   - The eight light-grey cells at y 4, 4.5 m off centre (s 3254.5–3283.5), are the stands' end walls at the wall's foot,
     as the fixer says. Leave them.
2. **ACT board: done, plain.**
   - There are three cells in plan, at (2571, 947), (2571, 948) and (2572, 949). The outer two are black from y −5 to 11.
     The middle one is black at y 11 and y −5, with yellow from y −4 to 10 between. The post below it is polished
     andesite from y −6 to −10.
   - So the yellow face is one cell (0.5 m) wide and 7.5 m tall, inside a black border. It is not the 3 × 17 face of
     yellow the fix note gives: in the world, the 3 × 17 is the whole board.
   - In `r7fix_act.png` it reads as a tall black mast with a yellow band. That is a plain sign where the zone starts,
     which is all [B7.1.1] asks. *Sourced as to place; its look is not sourced.*
3. **Lane ramps: mostly done.** Over the whole lane, the surface scan finds three full-block steps on road cells:
   - **s ≈ 255.8, exit merge (as the fixer says).** (2427–2428, −55) is white concrete at y 3, with its surface at 4.
     The cells beside it, (2428, −56) and (2429, −55), have their surface at 5.
   - **s 2948, pit entry (not in the fix note).** At (2552, 957) one white painted cell stands a full block proud
     (y −8) of the basalt at (2552, 956) (y −9).
   - **s 3296 (not in the fix note).** At (2293–2294, 399) two grey concrete cells stand at y −8 on a lane at y −9. They
     are at the foot of the s 3300 footbridge.

   The entry hump at s 2972–2980 is level. `r7fix_entryclimb.png` shows the slab rows.

### What is still right

Everything in round 6's list (I did not recheck it this round, beyond the lane):
- the FIA garage order and the mirror, and the boxes on the garage half;
- the entry and exit lines, the 60 roundel, panels 17/18 and the exit lights;
- the 22-car staggered grid, the five-red gantry and the 22 cars in garages;
- no DRS, DET at s 2790, and 25 FIA posts;
- eleven team booms, one per garage.

### Errors (differ from a source), ranked by what a viewer notices and what it gains

None.

### Unsourced (may be right; not confirmed)

1. **Five floating pit booms before the garages.** They are 5.5 m over the road, at y 5. Each runs from 0.5 m on the
   garage side of the lane centre to 4.5 m on the wall side, so across the whole fast lane. None touches anything.

   | s | Colour | Lamps | Blocks (x, z), y 5 |
   |---|---|---|---|
   | 3058.5–3059.5 | orange | 3 | 2461–2469, 810–815 |
   | 3077–3077.5 | black | 3 | 2443–2451, 780–784 |
   | 3095–3095.5 | blue | 3 | 2428–2437, 753–757 |
   | 3113.5–3114 | red | 4 | 2418–2427, 730–734 |
   | 3131.5–3132 | blue | 3 | 2405–2414, 699–703 |

   - With them are the frames they hung from: posts from y 5 to 11 and broken lintels at y 5 and y 11. They stand on the
     garage side 4.5–5 m off centre, from s 3056 to 3135, also touching nothing.
   - A boom belongs at a team's box, in front of its garage [B1.6.1] [F1-pit]. There is no garage at s 3050–3140, so
     these booms serve no box.
   - They are the same old-row artefact as round 6's lamps, from an earlier garage row that started near s 3050.
     `old_row.lane_band` runs from s 3140, so it never reached them.
   - **Fix (outcome):** nothing over the lane, and nothing on its garage side, between y −5 and 14 from s 3040 to 3140.
     The quick way is to start `lane_band` (and the old row's clear) at s 3040, with `o_from_m` at −5.5, or to clear
     every group of blocks that touches nothing.
2. **Building fragments over the trees on the garage side.**
   - They are at s 3072–3136, 7.75–16.75 m off the lane centre, from y 4 to 12.
   - There are about 20 small groups of yellow terracotta, smooth quartz, smooth stone and glass panes, with nothing
     under them down to y 1. They are probably what is left of the town block that the paddock replaced.
   - They are not mine to judge, but they show in `f1r7_entrybooms.png`. For `alpine1` or `adamsapple`.
3. ACT sign look, footbridges at s 3250 and 3300, the paddock units, and one panel per hut are unchanged.

### Working values that differ (not errors)

- One full-block step at the exit merge (s 255.8), one at the entry line (s 2948) and one at the footbridge foot
  (s 3296). Otherwise the lane is ramped in slabs.
- Gantry over s 0 rather than 10–25 m after it [H 2.5.6, a guide]. The lane is 9 m against 12 m [O 7.9]. Cars have no
  halo, number or camera colour at 0.5 m a block. All as in rounds 4–6.

### Ranked fixes (gain for the least work)

| # | Fix | Where | Gain |
|---|---|---|---|
| 1 | Clear the five booms and their frames | s 3040–3140, o −5.5…+5.25, y 4–12 (table above) | +0.2 |
| 2 | Slab the three remaining full-block steps | (2427–2428, −55); (2552, 957); (2293–2294, 399) | +0.02 |
| 3 | Clear the floating building fragments (for the look reviewers) | s 3072–3136, o −8…−17 | look, not accuracy |

With fix 1 this scores **9.0 / 10** (geometry 8.9, kit 9.1). With 1 and 2, 9.0 (9.0, 9.1).

### Credits (round 7)

- `f1` agent: about 25 tool calls.
  - About 54,000 block columns read through `bridge column`, in batched calls from one scan script that follows the
    lane's centre line from `pit.json`, with a connected-group check for floating blocks.
  - 1 Chunky render, `f1r7_entrybooms`.
  - Skills `f1-rules` and `f1-review` (`docs/designers/f1.md`: FIA 2026 regulations and explainers).
- Kit by `raceday.py` and `strip.py`, on the designs of the round-1 to round-6 reviews: f1, alpine1, adamsapple.
- Sources: the FIA Race Director's 2026 Monaco event notes [FIA-MON26] (© F1/FIA, reference only), OpenStreetMap
  contributors (ODbL), IGN aerial photos and LiDAR HD (© IGN-F / Géoportail, Etalab 2.0), and MultiViewer corner
  numbering.
