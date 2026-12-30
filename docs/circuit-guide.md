# Making a circuit's map and checking it with a race

> Craft with Claude · © 2026 Nathan Verrill · github.com/nathanverrill/craft-with-claude · MIT License · Not affiliated with, endorsed by or supported by Anthropic, Microsoft or Mojang.

How to go from nothing to `circuit.geojson` with a real race driving on it. Suzuka is the worked example (tag
`suzuka-baseline-2`) and Silverstone the second (`silverstone-baseline`): when a format is unclear, look at their files. The reasons and the order of circuits are in
`circuit-geojson-plan.md`. Correct this guide whenever a circuit shows it to be wrong.

**What is automatic and what is not.** Fetching, aligning, measuring white lines, building and checking are scripts.
Choosing sources, tracing, placing facts and judging what a picture shows are done by eye, for every circuit.

## The files

| File | Written by | In git |
|---|---|---|
| `mvp/geopackage/circuits/<slug>.toml` | hand: the settings and sources | yes |
| `mvp/geopackage/notes/<slug>.json` | hand: names, facts, wording, spans | yes |
| `mvp/data/circuits/<slug>/trace.json` | hand: everything drawn from pictures | no: back it up, it cannot be fetched again |
| `mvp/data/geopackage/<slug>/` | scripts: `raw/`, `derived/`, `sources.csv` | no |
| `mvp/data/circuits/<slug>/` | scripts: the maps, reports, replay | no |

The slug is the one in `plugins/circuits/data/`, with `_` for `-` (`istanbul_park`). Set up Python once as in
`mvp/geopackage/README.md`.

## The steps

Run in `mvp/geopackage`, with `PY=.venv/bin/python` and `C=circuits/<slug>.toml`.

1. **Settings.** Copy `suzuka.toml` and change every line (table below). Get the go for any new service first.
2. **Fetch:** `$PY fetch.py $C`. Each file is kept as received; nothing is fetched twice.
3. **Align:** `$PY align.py $C`. Prints how far the two photographs differ and what is left after correction.
   Suzuka: 2.3 m before, 0.5 m (middle) after. Much more left over means different dates, a steep site or a bad source.
4. **Lap:** `$PY lap.py $C`. Must say `closes: True`, near the official length, corners in order. Read every fork it prints.
5. **Straighten and measure:** `$PY strips.py $C`, then `$PY edges.py $C`. Now metre `s` and `offset` exist.
6. **Look and trace** with `look.py` (next section). Write `trace.json` and `notes/<slug>.json`.
7. **Build:** `$PY circuit_geojson.py $C`. Read `report.md`. It writes nothing if a source id is unknown.
   Then read the timing marks off the FIA's map with `$PY fia_map.py $C` ("The FIA circuit map" below), put them in the
   notes and build again.
8. **Draw and look:** `$PY draw.py $C OUT.png [west south east north] --scale 3`. Look at the whole lap, in pieces.
9. **Race:** the session number is `session_key` in
   `https://api.openf1.org/v1/sessions?year=2025&session_name=Race`. From `mvp/`, `python3 acquire/openf1.py <session>`, then
   `geopackage/.venv/bin/python replay/on_map.py <session> <slug>`. Read `replay.md`, open `replay.html`.
10. **Independent look** by an agent that did not trace (`circuit-survey:circuit-inspector`), given the files and not
    the conclusions. It found 17 faults at Suzuka, and at Silverstone a barrier that had been moved. Fix, rebuild, and check that only what was meant to change did.
11. **Nathan's review,** then freeze it (next section).

## Freezing a circuit

1. **Build it again and compare.** Take checksums of `mvp/data/circuits/<slug>/`, run steps 7 and 9, and compare. Every file must be
   identical, for this circuit and every one already frozen. Check that the files' times are new: a command that failed also
   leaves them identical.
2. **Zip,** from `mvp/data`: `zip -r -X baselines/<slug>-baseline.zip circuits/<slug> geopackage/<slug> raw/openf1/<session>`, then
   `unzip -tq` it. About 1 GB.
3. **Commit, then tag** `<slug>-baseline`, with the SHA-256 of the maps, trace, sources, replay, race file and zip in the message.
   A later correction gets a new tag, `-2`; a tag is never moved.
4. **Upload** the zip as a release of the same name in the private worlds repository, never in this public one, and compare the
   checksum GitHub shows with your own.
5. Add it to the table at the top of `circuit-geojson-plan.md`.

## Coordinates for tracing

- `s`: metres along the reference line from the start of `lap_first_way`. It is **not** lap distance, which starts at the
  finish line (Suzuka: lap = s − 159). A shape that runs over the end of the line just carries on counting (5807, 5847, ...).
- `offset`: metres to the right of that line in the direction of travel; left is negative.
- **Two frames.** What is read in the newer picture (`picture`) is moved to the better-placed one (`position_from`) by the
  builder. What is read in the better-placed one is not moved. Mixing them up puts things metres out. The tables say which.

## Looking

```
$PY look.py $C --check                                          where to look first
$PY look.py $C OUT.png gsi_photo,2260,2460,-9,9,8 esri,2260,2460,-9,9,8
```

`SOURCE,S0,S1,O0,O1,ZOOM`. **On the inside of a tight bend the strip folds over itself** and shows the same ground twice, or
smears. Look from above there instead (`look.py $C OUT.png --above SOURCE,X0,Y0,X1,Y1,ZOOM`) and trace in grid metres. At
Silverstone one gravel bed was first traced twice, from two sides of The Loop. Use ±9 m to judge an edge, ±45 m or more for barriers and run-off: some walls stand 60 m out.

- **An edge is right** when its ticks lie on the painted line in the best-placed picture. Fix it by hand when they do not:
  under bridges, tree shadow, painted run-off beside the line, pit exits, anywhere the line stops.
- **Narrow is not wrong.** Look at every stretch under 10 m in both pictures and record the finding in `width_review`. Never widen
  to match a tagged or published width.
- **When the two pictures disagree** (`--check`), one is measured wrong there. The builder's move is then wrong too, so
  read barriers in the best-placed picture and give them its name as a fourth entry. At Suzuka a wall was 3 m out for this.
  Look at each side before moving anything: the other side was nearly right.
- **Never state that a stretch was looked at until it was.** `report.md` says NOT REVIEWED where `width_review` is silent.
- **Cloud** in the newer picture: list the stretches in `hidden`. The older picture is used there, and those features carry its date.
- **New paint.** `look.py --check` lists where the two pictures disagree. At Luffield the newer one had a new painted strip inside
  the white line, and the edge finder had taken it for the edge.
- **Haze is not cloud.** Raise the contrast before using the older picture. A wall moved in 2023 was visible through haze at
  Silverstone, and the old one had been drawn.
- **A fact that disagrees with the picture** goes in `not_established` with both figures, not on the feature.
- **Pit lane:** trace it from `look.py $C OUT.png --pit SOURCE`, which pulls it straight. Traced from a wide view at Silverstone, it
  was 2 m off the painted lines, and the map's line was blamed for it.
- **Names say inside or outside.** On a left-hander the right side is the outside. Check each against the corner's direction.
- **Bridges and tunnels.** A ground scan sees only one of two roads. Give `crossover` and `passes_under` spans, and heights are
  carried across and marked inferred. Forgetting them showed as an 18% gradient.
- **The pit entry and exit** are easy to leave unpaved. The report's "mapped pit lane with no surface under it" must be 0. More than 0 has meant a fault in the traced lane, not in the map.

## The FIA circuit map

The FIA publishes a "Circuit Map, Pit Lane Drawing..." document for each race. Ours are in `app/out/sources/fia/<slug>_<year>.pdf`:
20 for 2026 and Jeddah for 2025. Bahrain, Istanbul Park and Portimão have none. All 21 are the same kind of line drawing, checked
on Silverstone and Suzuka only.

| Page | Use it for | Not for |
|---|---|---|
| 2, circuit map | **where the marks are**: finish line, sectors, speed trap, overtake and straight mode points. An independent check of the lap | start line, corner points, light panels, marshal posts: symbols beside the track |
| 2, printed distances | sector lengths, lap length, what each mark is | placing a mark by "x m after T5" (see below) |
| 3, pit lane | names and order of the lines, garages by team, photographs of the lines | shape or distances: it is a sketch |
| 4, emergency exits (not Montreal or Jeddah) | which side each exit is on | not tried yet |

```
$PY fia_map.py $C [page]          needs a built circuit.geojson; prints, changes nothing
```

It fits the drawn track to the measured lap with one shift, turn and scale (the maps are often turned: Suzuka's by 19 degrees), then
prints the lap metre of every line drawn across the track, by colour.

1. **Is the fit good?** 0.5 m (middle) at Silverstone, 0.2 m at Suzuka. Several metres means a wrong page, another layout, or a fault in the lap.
2. **Do the known marks land?** Black must give the finish line near 0 and both sector ends near the printed lengths. They were within 3 m.
3. **Name the rest** by looking at the page. Black: finish, S1, S2, speed trap. Green: overtake detection, then activation. Red and blue:
   straight mode at normal and low grip; a mark with a zone name is a start, one without is an end. A zone can end with no mark. A
   negative metre is before the finish line: add the lap length.
4. **Write them** in `lines` as `{"at": metre, "within": 5}`, evidence "taken from a drawing". Sector ends keep the printed length.

**Do not place a mark from a corner.** "140 m before T15" counts from the FIA's own corner point, which is not the sharpest spot of the
bend that we mark. Lines placed that way were up to 73 m out at Silverstone and 168 m at Suzuka. The printed text can also
disagree with the drawing: Silverstone's says S2 is 50 m after T14 and the drawing shows about 95. The drawing agreed with the sector lengths.

**The start line** is not on it. Use the paint if a photograph shows it. If not:

- laps x lap length, less the published race distance, is how far it lies past the finish line (Silverstone: 134 m);
- the front grid box ends 2 to 3 m behind it; boxes are 8 m apart;
- in the race data, the pole car stands 2.7 m past the line. That was measured at Suzuka, where the line is visible, and held at Silverstone.

**Licence:** the FIA's and Formula One's, all rights reserved. Private use here; permission is needed before any release.

## `circuits/<slug>.toml`

| Key | Meaning |
|---|---|
| `id`, `name`, `layout_year`, `direction` | |
| `official_length_m`, `official_corners`, `sector_lengths_m` | what the checks compare with |
| `crs` | the national metre grid for the place |
| `vertical_datum`, `height_accuracy` | what heights are measured from and how good; say what is not known |
| `bbox` | west, south, east, north |
| `lap_first_way`, `not_lap_ways` | OpenStreetMap way the lap starts in; ways the chain must not take |
| `pit_lane_ways` | OpenStreetMap ways of the pit lane, in order |
| `position_from` | the better-placed picture |
| `[[source]]` | `id`, `kind`, its address (`url`, with `zoom` for tiles; `path` for a file already here), `data_date`, `licence`, `credit`, `terms`; `heights` for a height source (`"gsi"` or `"terrarium"` tiles, or `"metres"`), `tile_size` if not 256; `short` for the replay page |

Kinds: `overpass`, `xyz` (picture or height tiles; `{q}` in the address for Bing), `wcs` (a height grid; also `layer`, `crs`), `wms`, `arcgis_tiles`, `ign_lidar_hd`, `http`, `file`. The first
picture is the one traced. **Two pictures are needed.** Of the newest and the best placed, trace the newest. Check the date
of each at the track itself, not on the service's front page.

## `trace.json`

A point is `[s, offset]`, or `[x, y]` in grid metres (`runoff`, `barriers` and `pit_lane_area` only; not moved). Frame N: newer picture. Frame B: best-placed picture. Frame E: follows the measured edge, so no frame.

| Key | Entry | Frame |
|---|---|---|
| `about` | free words on how it was traced | |
| `picture`, `picture_date`, `position_from` | names of the two pictures, date of the newer | |
| `position_date`, `hidden` | date of the best-placed picture; `[[s0, s1], ...]` where cloud covers the newer one | |
| `misread` | `[[s0, s1], ...]` where the edge in the newer picture was found on some other line, so its shift there is not used | |
| `stands` | `[name, points, note, {extra}]` for stands the map lacks; `{"status": "race weekend", "season": 2025}` if put up for one race | newer |
| `finish_s`, `start_s` | whole metres of the finish and start lines | B |
| `edge_fixes` | `{"left": [[points], ...], "right": ...}`; replaces the measured edge from first to last point | B |
| `kerbs` | `[side, s0, s1, width]`, and a fifth entry for the colours | E |
| `beside` | `[surface, colour, side, s0, s1, width]`: strips against the white line | E |
| `kerb_lines` | `[name, points]`: kerbs that are not at the edge | N |
| `runoff` | `[surface, name, points]`; a fourth entry `"open"` if the points are already a closed shape | N |
| `barriers` | `[kind, side, points]`; a fourth entry naming the best-placed picture if read there | N, or B |
| `pit_lane_area` | points round it, entry to exit | N |
| `features` | `[kind, name, points, note]`: gantries | B |
| `markings` | `[name, points, note]`; "Probably" in the note marks it as inferred | B |
| `landmarks` | `[name, s, offset, note]` | B |

## `notes/<slug>.json`

| Key | Meaning |
|---|---|
| `corners` | per number: `name`, `direction`, `facts`; `names`, and `radius` if one is printed; `span` `[s0, s1]` to search for the sharpest spot, where the map does not number the corners |
| `stands` | `way/<id>` of stands the map has only as buildings |
| `apex` | per number: `[s, why]`, where the sharpest spot is not the numbered corner |
| `place` | which fact goes on which feature: a layer, `way/<id>`, `stand:<name>`, `runoff:<name>` or a timing kind |
| `names`, `say`, `landmarks`, `temporary` | by `way/<id>`: name, extra sentence, shown as a landmark, race weekend only |
| `lines` | `[kind, name, {"at": lap m, "within": m}, note, evidence, [sources]]`; `{"corner": n, "by": m}` only where there is no FIA map |
| `crossover`, `passes_under` | spans in `s` where the lap goes over or under itself, and over other ways |
| `text` | sentences true of this circuit only: `left_edge`, `right_edge`, `kerb_lines`, `pit_lane_area`, `crossover`, `marshal_light` |
| `event_season`, `sector_source`, `source_dates` | season and source of race weekend items; dates of sources that have their own |
| `caveat` | `from`, `to` (lap m), `text`: for example relaid after the picture was taken |
| `width_review`, `not_established`, `cite_only` | findings by lap metre; what is not known; facts cited but not quoted |

Facts come from `plugins/circuits/data/`. Attach each one or let the report list it as not placed. A fact that the measurement
contradicts is not attached; it goes in `not_established`.

## Reading the race check

F1's positions are laid on the map with one shift, turn and scale. No car is snapped to the track.

| Look at | Suzuka | A worry when |
|---|---|---|
| on neither track nor pit lane | 0 of 379,219 | a run of positions in one place: look there first |
| from the centre line | middle 1.0 m, 95% within 3.3 | much more **and** not a racing line |
| outside the white lines | nowhere | the places have no kerb |
| moved off by 5 m | drops to 81% | it hardly drops: the check cannot fail, so it proves nothing |
| finish and sector lines, one clock offset removed | within 2 m | one line is off and the others are not |

**Racing line or fault?** At Silverstone the cars are a middle 3.2 m from the centre line and 3% are just outside the white lines,
yet the map is right: they go wide, tight, wide at every corner on the correct side, no shift would improve the fit, and they run
wide only at kerbs. A fault would push cars to one side of the compass, or show where there is no kerb.

**What it cannot show:** track width, cars running wide, pit boxes, or errors under about 2 m. F1's positions keep all cars on
nearly one path. In tunnels they can be far out (Monaco: 16 m), and at Las Vegas and Casino Square they are locally wrong. So
a mismatch is a reason to look at the photograph, never a reason to move the map to the cars.

Data starts in 2023. Istanbul Park has none until it races again. A layout changed since the race cannot be compared there.

## Not solved yet

- **Street circuits.** `lap.py` follows only ways tagged as raceway. Albert Park has none and Montreal two.
- **No painted edge.** `edges.py` looks for a white line beside dark road. Between walls it may find the wall, or nothing.
- **One picture only.** The scripts compare two and stop without a second.
- **Heights:** read as Japan's tiles (`gsi`), metre grids from a WCS (`metres`), and `terrarium` tiles. For most countries
  start with Mapterhorn (`tiles.mapterhorn.com`, `tile_size = 512`): it republishes national laser scans as plain tiles, and
  `download.mapterhorn.com/attribution.json` names each. England's own service refused every request. **Shade the grid and look:**
  banks and walls show in a real scan. The AWS terrain tiles named England's scan at Silverstone, but gave a blurred 30 m model,
  up to 3.3 m away from the scan on the lap.
- **Light panels** need a `frame.json` in `app/generators/circuits/`.
- **Banking** needs a fine laser scan. Suzuka's 5 m grid could not show it.
