# Annotated GeoJSON for the 24 circuits of 2027: plan

> Craft with Claude · © 2026 Nathan Verrill · github.com/nathanverrill/craft-with-claude · MIT License · Not affiliated with, endorsed by or supported by Anthropic, Microsoft or Mojang.

Written and approved 24 December 2026. **Status, 29 December 2026: 2 of 24 done and frozen.**

| Circuit | Tag | Race it was checked with |
|---|---|---|
| Suzuka, the baseline for the rest | `suzuka-baseline-2` (`suzuka-baseline` has older timing marks) | 2025, session 10006 |
| Silverstone | `silverstone-baseline` | 2025, session 9947 |

Each tag's message has the checksums. The frozen files are private: `mvp/data/baselines/<tag>.zip`, and a release of
the same name in the private worlds repository.

**Sources:** free ones only. This is a private proof of concept: the maps, and what is traced from
photographs, are not published. Each source's licence is recorded, and a release would first have to meet
or clear every one of them (see Rights).

## Goal

For each circuit, a map file that opens in QGIS, geojson.io or GitHub and shows the track, pit lane,
corners, kerbs, run-off, barriers, stands and landmarks. Click anything and it says what it is, where
that came from and how sure it is. It is geography only: no Minecraft coordinates, no race telemetry.

## The circuits

Albert Park, Bahrain, Baku, COTA, Hungaroring, Interlagos, Istanbul Park, Jeddah, Las Vegas, Lusail,
Madring, Marina Bay, Mexico City, Miami, Monaco, Montreal, Monza, Portimão, Red Bull Ring, Shanghai,
Silverstone, Spa, Suzuka, Yas Marina. (Bugesera is in our data but not on the calendar, so it is left out.)

## What we already have

| Have | Covers | Good for |
|---|---|---|
| `plugins/circuits/data/*.json` | all 24; 66 to 100 sourced facts each | the annotations: names, sizes, surfaces, changes |
| Saved OpenStreetMap (`app/out/geo/`) | all 24, uneven | lap route, buildings, water, some gravel and barriers |
| FIA circuit maps | 20 for 2026, Jeddah for 2025; none for Bahrain, Istanbul Park, Portimão | drawn to scale: exact timing marks, sector lengths, a check of the lap ([how](circuit-guide.md#the-fia-circuit-map)) |
| MultiViewer outlines and corners | 21; not Istanbul Park, Madring, Portimão | checking only |
| TUMFTM track widths | 14; Albert Park and Yas Marina are the old layouts | checking widths |
| bacinger outlines | all 24 | rough check only |
| `mvp/geopackage/` | Monaco pilot | the pipeline to extend: fetch, build, check, QGIS project |

**The gaps when this was written:**

- **Track edges and kerbs.** OpenStreetMap mostly has the track as a line. Only Suzuka (44 of 62
  raceway pieces) and Portimão (43 of 63) have many widths tagged. Edges and kerbs must be traced from
  aerial photographs. This is most of the work.
- **Heights.** Suzuka has Japan's 5 m laser grid and Silverstone England's 1 m one. The rest, outside Monaco, have only
  coarse worldwide tiles so far. Start with Mapterhorn ([how](circuit-guide.md#not-solved-yet)).
- **Thin places.** Istanbul Park has 439 mapped objects in all. Montreal has 2 raceway pieces and
  Albert Park has none, because their laps are mapped as ordinary roads.

## The files

```
mvp/data/circuits/<slug>/circuit.geojson        track and trackside
mvp/data/circuits/<slug>/surroundings.geojson   buildings, water, roads, trees
mvp/data/circuits/<slug>/sources.json           each source and fact: address, dates, licence, credit
mvp/data/circuits/<slug>/report.md              checks, and what could not be established
mvp/data/circuits/<slug>/trace.json             what was traced by eye
```

`mvp/data/` is not in git, so none of this is published. Slugs match the `circuits` plugin, so fact ids work directly. The working copy is a GeoPackage in a
local metre grid (not in git); GeoJSON is exported from it.

| Layer in `circuit.geojson` | Shape | Annotation |
|---|---|---|
| `circuit` | site outline | official length, direction, turns, dated layout changes, summary |
| `centreline` | line from the finish line, in race direction | measured and official length |
| `sector` | three pieces of the centre line | number, length |
| `station` | point every 10 m | distance, height, gradient, width left and right |
| `track_surface`, `track_edge` | area, lines | material, date laid |
| `corner` | point at the apex | number, name and earlier names, direction, radius, banking, a sentence about it |
| `pit_lane`, `pit_box_area` | line, areas | entry and exit distance, length |
| `timing_line` | line across the track | start, finish, sectors, speed trap |
| `kerb`, `runoff`, `barrier` | areas, lines | type and colour, and the corner it belongs to |
| `structure` | area | bridge, tunnel or gantry; level over or under the track |
| `stand`, `building`, `landmark` | areas | name, height, seats, a sentence about it |
| `marshal_post` | point | number |

Every feature also carries:

| Property | Meaning |
|---|---|
| `id`, `layer`, `name`, `note` | `note` is the plain sentence a person reads |
| `sources`, `facts` | source ids, and fact ids such as `corners-13` |
| `evidence` | surveyed, mapped, traced from a photograph, taken from a drawing, or inferred |
| `accuracy_m` | measured; empty if it was not measured |
| `as_of`, `status` | date of the evidence; permanent, race week or planned |

Files follow the GeoJSON standard (longitude first, no `crs`). Properties stay flat. Height above sea
level is a property, not a third coordinate, because the standard means something else by that.

**Which layout year.** The 2026 circuit as raced, plus published 2027 changes marked `planned`. For
Istanbul Park and Portimão, which had no 2026 race, it is the site as it stands. Nothing is drawn from
rumour: Madring's 2027 changes are confirmed but not shown, and Marina Bay's layout is not settled, so
those are notes until drawings appear.

## Who does what

Scripts do what follows from data. Agents look, judge and check.

| Step | Done by |
|---|---|
| 1. Settings: box, metre grid, lap ways, official figures | `gis`, one short file per circuit |
| 2. Fetch map, photographs, heights; record terms | existing `fetch.py`, extended; `olbricht` and `dees` for problems |
| 3. Lap line: chain the ways, set start and direction | script; `heilmeier` where it kinks or does not close |
| 4. Trace edges, kerbs, run-off, barriers | `wu`, over the photograph |
| 5. Say what each traced thing is | `trackside` |
| 6. Heights, gradient, banking | script; `butler` where there is a laser scan |
| 7. Attach facts to features | script matches by corner number and name; the circuit's own agent places the rest |
| 8. Export and check | script, with `wu-check` |
| 9. Independent review | `circuit-inspector`, who made none of it |

All of these agents are installed.

## Order

1. **Suzuka: done.** It is the best-documented lap, publishes its own radii and height profile, has
   the most mapped widths, and crosses over itself, which tests levels. Settle the layers and wording on it.
2. **Silverstone: done**, taken second at Nathan's choice. It showed the method works on another circuit with good data.
   **Every circuit stops for Nathan's review** before it is frozen and the next one starts.
3. **Two hard cases:** Baku (street circuit, no width data) and Istanbul Park (thin map, no FIA map
   here, being rebuilt). They show what the method gives where data is poor.
4. **The rest, in batches of three or four**, best data first:
   - Permanent: Spa, Monza, Red Bull Ring, Hungaroring, COTA, Interlagos, Mexico City,
     Shanghai, Bahrain, Portimão, Lusail, Yas Marina.
   - Street and park: Montreal, Albert Park, Miami, Jeddah, Las Vegas, Marina Bay.
   - Last: Monaco (its GeoPackage pilot is only part of the lap) and Madring (awaiting its 2027 layout).
5. **An index file**, `mvp/data/circuits/index.geojson`: one point per circuit with round, date and links.
   Dates come from Formula 1's own calendar, since other sites disagree on Istanbul's.

A circuit with poor data still ships, with fewer layers and a report that says so.

## Checks

Run by script on every circuit:

- The GeoJSON is valid; shapes are closed and do not cross themselves.
- Lap length is within 0.5% of official, or the report explains the difference. Known open case: Las
  Vegas, 62 m short in our earlier work.
- Corner count and numbering match the official ones; sectors add up to the lap.
- Edges never cross and width never jumps; the pit lane joins the lap at both ends; crossings have two levels.
- Every feature has a source and an evidence class; every fact id exists.
- Every fact is attached to a feature or listed as not placed.

Measured and reported, by eye or by the inspector:

- Edge accuracy at about 30 spots that were not used for tracing: middle, 95th percentile, worst.
- The centre line against MultiViewer, TUMFTM and bacinger. A disagreement is a place to look, not a
  reason to move the line.
- The whole lap drawn over the photograph and looked at.

## Rights

Nothing here is for distribution. Each source's licence, credit and terms are in `sources.json`, and
every feature names its sources. Before any release, these would have to be met or cleared:

| Source | What a release would need |
|---|---|
| OpenStreetMap | credit, and the same share-alike licence (ODbL) on the map data |
| Esri photographs, and shapes traced from them | Esri's permission |
| FIA drawings | the FIA's and Formula One's permission |
| MultiViewer, OpenF1 | permission; OpenF1 is non-commercial and share-alike |
| National map agencies (GSI, IGN and others) | credit; some, such as GSI, need an application for certain uses |
| Monaco government maps | permission: they are reserved for government use |

Still left out: anything that must be bought, or that sits behind a login.

## Risks

- **Photographs may be too coarse for kerbs.** The saved ones are about half a metre a pixel, so a kerb
  is a few pixels wide. Where they cannot be seen, they are left out.
- **Photographs may be out of date** after resurfacing or rebuilding. Every trace records its picture date.
- **Street circuits are only complete in race week.** Off-season pictures miss barriers and kerbs.
- **Open laser scans vary by country.** I expect good ones for the US, UK, Spain, Belgium, Austria,
  Canada, Australia and Japan, and little or none for the Gulf, Azerbaijan, China, Singapore and Turkey.
  This is from general knowledge; step 1 confirms it for each circuit.

## How Suzuka was made

The scripts are in `mvp/geopackage/` and know nothing about any one circuit:

`fetch.py` (sources) → `align.py` (moves the newer photograph onto the better-placed one) → `lap.py` (chains
the lap) → `strips.py` (the track straightened, one row a metre) → `edges.py` (white lines measured in two
photographs separately) → trace by eye on the strips → `circuit_geojson.py` (layers, facts, checks) →
`fia_map.py` (timing marks from the FIA's drawing) → `draw.py` (the result over the photograph).

**What Suzuka's review settled, for every circuit:**

- The `circuit` polygon only shows where the place is. It is never the construction reservation, which is
  separate work.
- `station` carries `level` (1 on a bridge over the track, else 0) and `height_evidence` (measured or inferred).
- `status` is `permanent`, `race weekend` or `year-specific`; the last two carry a `season` where it is known.
- The height zero, its accuracy and the inferred stretches are on the `circuit` feature and in `report.md`.
- Stretches under 10 m wide are listed in `report.md` and looked at by eye; widths are not changed to fit.
- Nothing is written if any source id is missing from `sources.json`.

**The replay check** is `mvp/replay/on_map.py <session> <slug>`. It lays a recorded race on the map with one shift,
turn and scale and snaps no car to the track, then writes the figures (`replay.md`) and a page to watch
(`replay.html`) with every map feature in it. Suzuka, 2025 race: all 379,219 positions are on the track or in the
pit lane, a middle 1.0 m from the centre line. It shows a map that is several metres wrong; it cannot show track
width, pit boxes or cars running wide, because F1's positions keep every car on nearly one path. Silverstone, 2025 race: a middle 3.2 m from the centre line; 3% of 357,341 positions are outside the white
lines, by 2.5 m at most, 93% of them at a kerb.

To make another, follow `docs/circuit-guide.md`.
