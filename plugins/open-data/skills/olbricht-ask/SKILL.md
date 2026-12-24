---
name: olbricht-ask
description: Writes Overpass queries that return the right OpenStreetMap objects, whole and at little cost - nodes, ways and relations, filters and sets, box against area against distance, how to get complete outlines, past dates and changes between dates, limits, refusals and other servers or extracts. Use when a query must be written, repaired or explained, when a reply lacks shapes, or when a server refuses, times out or runs out of memory.
research: docs/open-data/olbricht.md
---

# Asking Overpass

From Roland Olbricht's manual, blog and replies, read 23 December 2026. Lines
marked (ours) are our own rule.

## What is in there

- **Node:** a point, the only thing with a coordinate. **Way:** a list of node
  numbers. **Relation:** a list of members, each with a role.
- There is **no area type**. An area is a closed way or a set of ways in a
  relation, and only its tags say it is an area.
- A number alone is not unique; type and number together are.
- Moving a node changes the shape of a way but not the way's version number.

## A good first query

```
[out:json][timeout:60][bbox:SOUTH,WEST,NORTH,EAST];
(
  way[highway=raceway];
  nwr[building=grandstand];
);
out geom;
```

- Settings come first, in one line, with **one** semicolon after the last.
- Order in the box: south, west, north, east. (The old `bbox=` web parameter
  is west, south, east, north.)
- `[a][b]` means both. Round brackets with several statements mean either.
- Each statement puts its result in the unnamed set `_`, replacing what was
  there. Name one to keep it: `->.track`, then use `.track`.
- `nwr` asks for all three kinds. Leaving out relations loses every area with a
  hole in it; asking for them can bring in a bus route across a country.
- Put quotation marks round any key or value with more than letters, digits
  and `_`: `["addr:street"]`.
- `~"^(a|b)$"` matches whole values; without `^` and `$` it matches parts, so
  `~"1"` finds 10 and -1 too.
- Numbers in tags are text. Use `(if:number(t["width"])>10)`; "12 m" and "none"
  compared as text give wrong hits.

## Which way to say "here"

| Way | Good for | Mind |
|---|---|---|
| `[bbox:...]` | nearly everything; fastest | also finds ways that only cross it, but **not** the next piece of a road that lies outside |
| `(area)` after `area[name=...]` | a town or a park by its border | many places share a name; print the areas first. Things only touching the border are left out. An area made from a relation can be hours behind, and stays old if the border breaks |
| `(poly:"lat lon lat lon ...")` | an odd shape | no holes, except by his trick of a doubled corner |
| `(around:50)` or `(around:50,lat,lon,lat,lon)` | what stands near a thing or a line | metres; not meant for more than about 10 km; without a tag filter it brings in long routes |

Make the box a little larger than the thing, then test that lines join up
(`olbricht-trust`). A box slightly too tight
loses whole pieces of a road or track, and the reply gives no sign of it.

## Getting the shapes

| Output | Gives |
|---|---|
| `out geom;` | coordinates inside each way and relation member: the simplest whole answer |
| `out geom(S,W,N,E);` | the same, cropped: ways get holes and must not be measured |
| `out center;` | one point, the middle of the bounding box, which can lie outside the thing |
| `(._;>;); out;` | classic form for tools that want nodes listed separately |
| `out;` alone on ways | **node numbers only, no shape.** The commonest mistake |
| `out ids;`, `out tags;`, `out count;` | no geometry; good for a cheap look first |

- `>` fetches the nodes and ways a thing is made of, `<` what it belongs to.
  Avoid `>>`: relations of relations can pull in a whole city.
- For everything in a box with relations but not their far ends:
  `(node(BOX);way(BOX);); out geom qt; <; out qt;`
- `out meta` adds version and time, and in practice mappers' names. Ask for it
  when dates matter and strip the names (ours).

## Another date

- `[date:"2019-06-01T00:00:00Z"]` runs the query on the map as it stood. That is
  what mappers had drawn by then, not what stood on the ground.
- `[adiff:"FROM","TO"]` with `out geom meta;` lists what was made, changed or
  removed, and why it left the result. One output statement is best.
  `compare(delta:t["surface"]);` keeps only changes of that value.
- Compare by time, not by version: over 15% of ways had changed shape within one
  version when he counted in 2023.
- Slower and heavier than today's map; keep the box small. The reply may not say
  which date you asked for (ours): save the query beside it.

## Politeness and limits

The main server, overpass-api.de, is run by volunteers of FOSSGIS. **Its terms
(read December 2026) are stricter than the manual's older figures:** a
User-Agent naming your application, one connection for scripts, no mass
download, credit shown, little or no use inside websites and apps.
The manual's broad ceiling was 10,000 requests and 1 GB a day.

- Your address gets a few slots. A slot stays taken while the query runs and for
  a cooling time after, longer when the server is busy.
- `timeout` (default 180 s) and `maxsize` (default 512 MiB) are promises. A
  request is let in only if it asks for at most half of what is free, so **small
  promises get in sooner**. Do not raise them out of habit.
- Ask once for many things, not many times for one. Save every reply. Send
  `Accept-Encoding: gzip`; he puts the saving at about seven times.
- A query inside a loop reads the same data again and again: fetch first, then
  sort it out inside the loop or at home.

| Reply | Meaning | Do |
|---|---|---|
| 429 | your slots are used up | wait; read `/api/status` once |
| 504, or 502 | server full | double the wait each time |
| 406 | can come from a library's or tool's own User-Agent (ours) | name your application |
| 400 | the query has a mistake | read the line number |
| 200 with `remark` | **stopped part way**: out of time or memory | not an answer; ask for less |
| 200, empty | nothing there, or wrong tag, box or date | check with a wider question |

He chose the remark because a server that has begun sending cannot change its
status code any more. So the code alone never proves success. CSV output shows
no remark at all.

## When Overpass is the wrong tool

- **A region, or most objects in one:** a ready extract (Geofabrik and others),
  filtered with osmium. **Everything of a common tag worldwide:** the planet file;
  he puts the limit for a worldwide query at about 10,000 uses.
- **A place name or address:** Nominatim. **How often a tag is used:** taginfo.
- **An application with users:** your own server or a paid one. Other public
  servers are listed on the wiki with their own rules, dates and areas; many hold
  one country, or no past dates. Moving there to escape a limit is not a fix.
- **Try and look:** overpass turbo, by Martin Raifer. `{{bbox}}` and
  `{{geocodeArea:...}}` work only there; the server does not know them.
