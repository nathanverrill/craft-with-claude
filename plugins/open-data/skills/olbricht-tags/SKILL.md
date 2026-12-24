---
name: olbricht-tags
description: Finds which OpenStreetMap tags describe a thing and how it is really mapped - wiki against actual use on taginfo, listing local tags with a query, areas and lines, multipolygons with outer and inner rings, bridges and layers, one-way direction, things planned, disused or gone. Holds one subject worked through, motor racing circuits (raceway, pit lane, kerbs, barriers, run-off, grandstands). Use when choosing tags for a query, reading tags in a reply, or explaining why something mapped was not found.
research: docs/open-data/olbricht.md
---

# Finding and reading tags

From Roland Olbricht's manual and blog, the OpenStreetMap wiki and taginfo, read
23 December 2026. (ours) marks our own rule.

## Two sources, and neither is the law

- **The wiki** describes what a tag is meant for. Olbricht warns that a page can show
  its author's wish more than real use.
- **Taginfo** counts what is there. A handful of uses is somebody's idea; tens of
  thousands is a custom. Look at what a tag is combined with, too.
- Anyone may invent a tag. The server treats none specially, and never
  corrects one.

Then ask the place itself. This lists every key in use there on the objects you
care about, with counts (`for (t["surface"])` does it for one key's values):

```
[out:json][timeout:30][bbox:S,W,N,E];
way[highway=raceway];
for (keys()) { make stat key=_.val,ways=count(ways); out; }
```

Work the other way round as well (his "dark" objects): ask for everything in a
small box **without** the common keys, `way[!building][!highway][!barrier]`, and
see what is left. It shows which of your assumptions the map does not share.
Untagged ways are often parts of a relation, not mistakes.

## Reading them right

- **Line or area?** A closed way with `highway` is a loop of road; with
  `building` or `landuse` it is an area. `area=yes` or `area=no` settles doubt.
- **Multipolygon:** ways with role `outer` join into closed rings, `inner` ones cut
  holes. One ring may be several ways, in any order and direction: join them by
  shared end nodes. Tags belong on the relation; an `inner` way with its own tags
  is a thing of its own (a lake in a wood).
- **Old style:** relation with only `type=multipolygon`, its meaning on the outer
  way. Read the outer way's tags then.
- **Several values** stand in one tag with semicolons, `sport=motor;karting`. An
  equals test misses them: `(if:lrs_in("motor",t["sport"]))`, with another filter
  beside it.
- **Direction:** a way has the order it was drawn in. `oneway=yes` means along
  that order, `oneway=-1` against it. Without a tag the order means nothing.
- **`layer`** only says which of two things is on top **where they cross**. It is
  no height and no storey, and does not show that something is underground.
  `bridge` and `tunnel` say what it is. Ways that cross with no shared node are not joined.
- **Not there, or not any more:** `proposed:`, `planned:`, `construction:`,
  `disused:`, `abandoned:`, `demolished:`, `removed:` and `razed:` before a key,
  or as a value: `highway=construction` with `construction=...`. A plain query
  misses the first kind; a query for `[highway]` includes the second.
- **Numbers** may carry units, commas or several values: "3.5 m", "11,7".
- **Names:** exact, with spelling and language. `old_name` keeps former ones.
  Similar tags are written differently by region; match more than one.
- One thing may be mapped twice: as a point and an outline, or as an outline and
  its parts. Do not count both.

## One subject worked through: a motor racing circuit

Counts are taginfo's for the whole world, 22 and 23 December 2026.

| Thing | Tag | Uses | Mind |
|---|---|---|---|
| Track | `highway=raceway` on a line | 46,873 | cars, bikes **and** karts, motocross, model cars: read `sport` |
| Kind of sport | `sport=motor`, `karting`, `motocross` | 85% of raceways have a `sport` | 15% have none, so do not demand it |
| Whole site | `leisure=sports_centre` or `stadium` with `sport` | | the name is often here, not on the track |
| Running, cycling, horse track | `leisure=track` | | by the wiki **not** for motor racing; ask anyway, mappers mix them |
| Track surface as a shape | `area:highway=raceway` | 240 | rare and disputed |
| Pit lane | no settled tag: `raceway=pitlane` (47), `raceway=pit_lane` (29), `service=pit_lane` (10) | | mostly a plain raceway called "Pit ..." in the local language |
| Start and finish | node `raceway=start-finish`, `start`, `finish` | 352, 151, 97 | rare |
| Gravel, run-off, posts | `raceway=gravel trap` (50), `runoff_area` (20), `marshal_post` (10) | | or `natural` and `landuse` shapes |
| Kerb | `barrier=kerb` | 3.3 million | nearly all are street kerbs |
| Rail, wall, fence | `barrier=guard_rail`, `wall`, `fence` | 241,902 rails | side convention below |
| Tyre wall | `barrier=tyres` | 852 | also `wall=tire_barrier`, `material=tyres`, `tyre`, `tire` |
| Grandstand | `building=grandstand` | 29,647 | open stands and banks: `leisure=bleachers` (63,109) |
| Street circuit | ordinary `highway` ways; sometimes a relation `type=circuit` | 228 | a proposal; without it the lap is not in the map |
| Old or closed track | `disused:highway=raceway`, `abandoned:highway=raceway` | 245, 241 | also as plain roads and tracks |

```
[out:json][timeout:60][bbox:S,W,N,E];
(
  way[highway=raceway];
  nwr["area:highway"=raceway];
  nwr[raceway];
  nwr[sport~"motor|karting"];
  way[~"^(disused|abandoned|proposed|construction):highway$"~"raceway"];
  nwr[building=grandstand]; nwr[leisure=bleachers];
  way[barrier];
);
out geom;
```

Reading the reply (ours):

- A lap is usually many ways, split where a name, surface or bridge changes.
  **Join by shared end nodes**, never by name or by the order in the reply.
- Take out the pit lane, short cuts and other layouts before adding up a lap. The
  pit lane may be known only by a name in the local language.
- The same round `width` on every piece is a typed-in figure, not a measurement.
- Kerbs, rails and stands depend on who maps there. None in the reply does not mean
  none on the ground.
- **Read `note`, `fixme` and `source`.** They can say which photograph a line was
  drawn from, and that it is out of place.
- Temporary stands are mostly not mapped, and should not be: the map holds what stays.

Guard rail sides: the wiki text says to draw it with the smooth, road side on
the **right**; its summary line can be read the other way. Check against a
photograph.
