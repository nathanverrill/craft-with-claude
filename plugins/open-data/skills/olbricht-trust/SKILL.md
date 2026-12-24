---
name: olbricht-trust
description: Checks whether an Overpass reply is whole and how far OpenStreetMap can be believed at a place - remarks, data time, ways cut off or without shapes, rings that do not close, missing members, doubles, loose ends, signs of completeness and age, comparison with photographs; and explains the ODbL licence, credit, share-alike, finished works against databases. Use before using, measuring, publishing or combining OpenStreetMap data. Carries a tested script.
research: docs/open-data/olbricht.md
---

# Is it whole, is it true, may I use it

From Roland Olbricht's manual and replies, the OpenStreetMap wiki and the
OpenStreetMap Foundation's guidance, read 23 December 2026. (ours) marks our own
rule. Not legal advice.

## 1. Is the reply whole?

```
python3 plugins/open-data/skills/olbricht-trust/scripts/check_reply.py reply.json [--lines highway=raceway]
```

It needs the raw JSON reply, uses only Python itself and fetches nothing. It
reports the program that answered, the data's time and age, any `remark`,
ways without coordinates or cut at an output box, outlines and rings that do not
close, members not in the reply, objects or shapes that come twice, and mappers'
names. `--lines` lists where lines of one kind stop without meeting another.
Exit code 0 whole, 1 something to look at, 2 not a reply.

- **`remark` means stop.** The rest may look perfect and be half of it. In JSON
  it stands at the **end**, after the objects.
- **`timestamp_osm_base`** is how current the server's copy is. A few minutes is
  normal; hours mean a server fell behind. It is not the date anything was surveyed.
- **`generator`** names the program. One address can have several servers behind
  it, and not all need run Olbricht's program: `overpass-rust` is a separate one that
  aims at equal answers, with listed exceptions. Note it; if two replies differ,
  look there too.
- **Loose ends** show a box drawn too tight. A dead end in the middle is a gap in
  the map; one at the edge of the box is your question.
- **A ring can look closed and be open:** two nodes at the same coordinate. He
  traced one such border by looking up the exact numbers in the raw data. A relation
  can also break without a new version, because only its ways changed.
- A script cannot see what was never mapped. That is the next part.

## 2. Is the map right here?

Nobody promises completeness, and it changes from street to street. Signs, best
first:

1. **Compare with something else:** a dated photograph, an official register, a
   known total such as a published length. One sample square looked at closely is
   worth more than totals.
2. **Look at kinds, not everything:** roads may be complete where buildings are not.
   "Buildings mapped" says nothing about kerbs.
3. **Look at time.** `(if:timestamp()<"2015-01-01")` finds what nobody has touched.
   Old and right is possible; old beside much new building is not likely. A fresh
   date may be only a tidied tag: ask for the earlier version before calling it
   resurveyed.
4. **Look at patterns:** a sharp edge between detailed and empty squares is the
   edge of one person's work or of an import. No new objects may mean finished, or
   that the mapper moved away.
5. **Look at the change** between two dates (`olbricht-ask`), and the notes on
   objects.

An odd object starts an inquiry; it does not end one. Do not delete or skip
it silently: a strange tag is a clue that something is there.

Words to use (ours): *mapped* (someone drew it), *not mapped* (never "does not
exist"), *mapped and seen in a photograph of <date>*, *measured elsewhere*.
Coordinates carry seven decimals, about a centimetre; that is how they are stored,
**not** how well they were placed. OpenStreetMap states no accuracy.

## Usual mistakes

| Seen | Likely cause |
|---|---|
| Objects but no shapes | `out;` without `geom` or the nodes |
| Half a thing | box too tight, or cropped output |
| Lines with jumps | cropped output; nulls dropped from the list |
| Areas missing | only `way` asked for, not relations |
| Filled holes | `inner` rings ignored |
| Whole country in the reply | relations printed with full geometry |
| Building counted twice | outline and parts, or a point and an outline |
| Nothing found | spelling, a semicolon list, a prefix such as `disused:`, wrong order of latitude and longitude |
| Thing no longer there | nobody has removed it; compare a newer photograph |
| Different answer tomorrow | people mapped; or another server answered |

## 3. May I use it?

The data is under the **Open Database License (ODbL)**, for any purpose, paid or not:

- **Credit** wherever the public meets it: "© OpenStreetMap contributors" or
  "Map data from OpenStreetMap", with a link to openstreetmap.org/copyright, which
  names the licence. In print or film, write it out near the work or where credits
  are expected. Nobody should have to click to find it. The guideline spares
  still pictures of under 100 features or under 10,000 m².
- **A finished work** ("produced work": a picture, a printed map, a film) may
  carry any licence. If it is public, anyone who receives it may ask for the changed
  data behind it, or the way it was made. Unchanged data: point to openstreetmap.org.
- **A changed database** ("derivative database": corrected, extended or mixed data
  that others can use as data) must be offered under ODbL when made public.
- **The test between them:** is it published so that the data can be taken out
  again? Then it is a database, whatever it looks like. Files between the two
  (a game world, a 3D model, a vector file) are not settled by the guideline: decide
  by that test, say how you decided, and ask someone qualified if it matters.
- **Side by side** ("collective database"): other data stays under its own terms if,
  for one kind of thing in one region, all of it comes from OpenStreetMap or none of
  it. Filling gaps in one kind with the other's objects mixes them.
- **Private use** inside your own home or organisation triggers none of this.
- **Small takings:** under 100 features, taken once, is not "substantial"
  by the Foundation's guideline. Many small ones count as one large one.
- The other way round: never copy into OpenStreetMap from a source whose licence
  does not allow it.

Keep with every saved reply: the query, server, `generator`,
`timestamp_osm_base`, past date asked for, and the credit line.
