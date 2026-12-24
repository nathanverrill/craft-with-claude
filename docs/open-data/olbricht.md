# OpenStreetMap through Overpass: research on Roland Olbricht's API

> Craft with Claude · © 2026 Nathan Verrill · [github.com/nathanverrill/craft-with-claude](https://github.com/nathanverrill/craft-with-claude) · MIT License · Not affiliated with, endorsed by or supported by Anthropic, Microsoft or Mojang.

What the `olbricht` agent and its skills (`olbricht-ask`, `olbricht-tags`,
`olbricht-trust`) are built on. Read 23 December 2026. Not affiliated with or endorsed by
Roland Olbricht, FOSSGIS or OpenStreetMap.

A code in bold is a source below. **[measured]** was run here. **[ours]** is our own
rule or general practice, not his.

## Who made what

- Steve Coast founded OpenStreetMap in 2004. **[H]** Its contributors made the data.
- Roland Olbricht (GitHub and OpenStreetMap name `drolbr`) develops and maintains
  the Overpass API and wrote its manual and blog. **[W1] [G]** He dates the project from 2009. **[M-area]**
- Martin Raifer made overpass turbo. **[M-turbo]** FOSSGIS e.V., a German association,
  runs overpass-api.de with volunteers and gifts. **[P]** Taginfo, osmium
  and Nominatim are the tools he sends people to.
- The wiki's tag pages are by many hands.

## What he holds to

- **Show the data as it is.** Then a badly mapped thing can be shown to be so,
  and good mapping can be proved. Every other form of the data loses something. **[M-assert]**
- **No tag is special**, and nothing is rewritten on the way out. **[M-assert]**
- **Fast where things lie close together**; elsewhere another tool is better, and the
  manual names it. **[M-assert]**
- **Last for decades:** changes come slowly. **[M-assert]**
- **One step after another:** a query is a small program, not a sentence. **[M-runtime]**
- **Fair to the many:** first small requests go ahead of heavy use. **[M-commons]**
- **Strange data is a clue.** Deleting it hides that something is missing. **[B-dark]**
  A diagnostic hit begins an inquiry. **[M-misc]**

## Queries

- Data model, no area type, no layers or categories; a coordinate is a better anchor than an
  object number. **[M-model]**
- Ways in four levels of geometry; `>>` strongly discouraged, shown by a corner of
  Greenwich that fetched most of London. **[M-geom]**
- Boxes; cropped output gives one point beyond the edge, then nothing. **[M-bbox] [M-out]**
- Areas from relations are made in the background, hours later, and an old one stays when
  the border breaks; closed ways count directly since 0.7.57. Never work out area numbers
  yourself. **[M-area] [B-areas]**
- Things only on the border of an area are left out on purpose. **[I-669] [I-702]**
- `around` is not meant for more than 10 km; he suspects the server then switches to
  searching the tag worldwide and runs out of memory. **[F-around]**
- Numbers as text and how they mislead **[B-num]**; semicolon lists **[B-comp] [M-lrs]**;
  no reading inside a loop **[B-slice]**; box for the whole query **[B-bbox]**.

## Past dates

- `[date:]`, `[diff:]`, `[adiff:]`, `timeline`, `retro`, `compare`. 147,447,805 of
  916,422,831 ways, over 15%, had a version with more than one shape on 26 January 2023.
  Relations have the opposite trouble: many versions, few that matter. **[M-museum]**
- An added `[date:]` can exhaust memory on a small query (reported July 2025; he wrote that a
  fix was in the branch for the next release). Weak tag filters are the cause of high estimates:
  memory is guessed before reading. **[I-755]**
- Removed-for-legal-reasons data may survive in old copies, since removals are not passed
  on. **[I-729]**

## Limits and errors

- Slots, cooling time, 15 seconds in the queue, 429 and 504, half of what is free, 180 s and
  512 MiB: **[M-commons]**. Its guide of 10,000 requests and 1 GB a day is older than
  the operators' terms, which count: **[P]**, and the wiki's note that sites and apps are
  strongly discouraged **[W1]**. The manual's server names may be out of date.
- An error after sending has begun can only go in the reply's text. **[I-94]** His JSON
  writer puts the remark after the objects. **[C]** CSV shows none. **[W2]**
- He advises a proper User-Agent or a referrer. **[I-681]** Overuse is usually a faulty program,
  not a person. **[I-657]** Cloud providers were blocked for a time from October 2025. **[F-cloud]**

## The public server as seen [measured]

A few small, spaced requests to overpass-api.de, 23 December 2026.

- curl's own User-Agent was refused with 406; one naming an application got 200.
- A full server gave 502 as a plain page, which a program expecting JSON must not store.
- A query that ran out of time gave status **200**, no objects and a `remark`. A query
  with a mistake gave 400 and a page naming the line.
- Most replies named `overpass-rust 0.3.6` as the program, one `Overpass API 0.7.62.11`.
  We found no announcement. `overpass-rust` is a separate project by others that says it
  gives the same answers with listed exceptions. **[R]**
- With a past `[date:]`, that program's reply still carried the present
  `timestamp_osm_base`.

`check_reply.py` is ours. Its nine tests run on made-up replies with one known fault
each, among them the ring closed by two nodes at one place, his own case **[F-ring]**.

## Tags of racing circuits

Definitions **[W3-W8]**; counts **[T]**, 22 and 23 December 2026. No tag for a pit lane is settled.
Relations of `type=circuit` are a proposal, with 228 uses. The guard rail page
contradicts itself about sides, as we read it. **[W6]**

## Licence

**[L1]** credit; **[L2]** produced works; **[L3]** what is substantial; **[L4]** data side by side;
**[L5]** questions and answers. Where a game world, 3D model or vector file falls is not
said there; the skill gives the guideline's own test and says it is open.

## Not found, or not read

- Manual chapters on counting, regional extracts, osmium and Nominatim are placeholders.
- His talk "Overpass API since 10 years" (State of the Map 2021) **[V]**: abstract only, no
  captions were collected. Slides from 2011 not read.
- Some issue replies could not be fetched (GitHub's hourly limit): 77, 346, 482, 673, 718.
- No figure for the accuracy of raceways in OpenStreetMap, and no study of their completeness.
- How far back past dates go was not checked. OpenHistoricalMap has its own Overpass server for vanished things. **[W1]**

## Sources

All read 23 December 2026.

- **[M-...]** Manual, `https://dev.overpass-api.de/overpass-doc/en/`: [assert](https://dev.overpass-api.de/overpass-doc/en/preface/assertions.html),
  [commons](https://dev.overpass-api.de/overpass-doc/en/preface/commons.html), [model](https://dev.overpass-api.de/overpass-doc/en/preface/osm_data_model.html),
  [runtime](https://dev.overpass-api.de/overpass-doc/en/preface/design.html), [geom](https://dev.overpass-api.de/overpass-doc/en/full_data/osm_types.html),
  [bbox](https://dev.overpass-api.de/overpass-doc/en/full_data/bbox.html), [area](https://dev.overpass-api.de/overpass-doc/en/full_data/area.html),
  [polygon and around](https://dev.overpass-api.de/overpass-doc/en/full_data/polygon.html), [out](https://dev.overpass-api.de/overpass-doc/en/targets/formats.html),
  [turbo](https://dev.overpass-api.de/overpass-doc/en/targets/turbo.html), [per tag](https://dev.overpass-api.de/overpass-doc/en/criteria/per_tag.html),
  [misc](https://dev.overpass-api.de/overpass-doc/en/criteria/misc_criteria.html), [lrs](https://dev.overpass-api.de/overpass-doc/en/criteria/lrs.html),
  [museum](https://dev.overpass-api.de/overpass-doc/en/analysis/museum.html)
- **[B-...]** Blog, `https://dev.overpass-api.de/blog/`: [dark](https://dev.overpass-api.de/blog/dark_pois.html) (2017), [num](https://dev.overpass-api.de/blog/numbers.html) (2017, 2019),
  [bbox](https://dev.overpass-api.de/blog/bounding_boxes.html) (2017), [slice](https://dev.overpass-api.de/blog/sliced_time_and_space.html) (2018),
  [comp](https://dev.overpass-api.de/blog/compound_values.html) (2018), [areas](https://dev.overpass-api.de/blog/way_based_areas.html)
- **[G]** [github.com/drolbr/Overpass-API](https://github.com/drolbr/Overpass-API); **[C]** its `src/overpass_api/output_formats/output_json.cc`;
  **[I-n]** his replies in issue n: [94](https://github.com/drolbr/Overpass-API/issues/94) (2014), [657](https://github.com/drolbr/Overpass-API/issues/657) (2022),
  [669](https://github.com/drolbr/Overpass-API/issues/669) (2022), [681](https://github.com/drolbr/Overpass-API/issues/681) (2023), [702](https://github.com/drolbr/Overpass-API/issues/702) (2023, 2024),
  [729](https://github.com/drolbr/Overpass-API/issues/729) (2024), [755](https://github.com/drolbr/Overpass-API/issues/755) (2025)
- **[F-...]** His posts on community.openstreetmap.org: [around](https://community.openstreetmap.org/t/125307/10) (February 2025),
  [cloud](https://community.openstreetmap.org/t/136817) (October 2025), [ring](https://community.openstreetmap.org/t/124841/17) (January 2025, in German)
- **[P]** [Terms of the FOSSGIS servers](https://www.fossgis.de/arbeitsgruppen/osm-server/nutzungsbedingungen/)
- **[W...]** wiki.openstreetmap.org: **1** [Overpass API](https://wiki.openstreetmap.org/wiki/Overpass_API), **2** [Overpass QL](https://wiki.openstreetmap.org/wiki/Overpass_API/Overpass_QL),
  **3** [highway=raceway](https://wiki.openstreetmap.org/wiki/Tag:highway%3Draceway), **4** [sport=motor](https://wiki.openstreetmap.org/wiki/Tag:sport%3Dmotor), **5** [leisure=track](https://wiki.openstreetmap.org/wiki/Tag:leisure%3Dtrack),
  **6** [barrier=guard_rail](https://wiki.openstreetmap.org/wiki/Tag:barrier%3Dguard_rail), **7** [barrier=tyres](https://wiki.openstreetmap.org/wiki/Tag:barrier%3Dtyres), **8** [building=grandstand](https://wiki.openstreetmap.org/wiki/Tag:building%3Dgrandstand);
  also [multipolygon](https://wiki.openstreetmap.org/wiki/Relation:multipolygon), [layer](https://wiki.openstreetmap.org/wiki/Key:layer), [oneway](https://wiki.openstreetmap.org/wiki/Key:oneway), [lifecycle prefix](https://wiki.openstreetmap.org/wiki/Lifecycle_prefix),
  [completeness](https://wiki.openstreetmap.org/wiki/Completeness), [node](https://wiki.openstreetmap.org/wiki/Node); **[H]** [history](https://wiki.openstreetmap.org/wiki/History_of_OpenStreetMap)
- **[T]** [taginfo.openstreetmap.org](https://taginfo.openstreetmap.org/); **[R]** [overpass-rust](https://github.com/cdutsov/overpass-rust); **[V]** [talk page](https://2021.stateofthemap.org/sessions/FV8QGF)
- **[L...]** osmfoundation.org: **1** [Attribution](https://osmfoundation.org/wiki/Licence/Attribution_Guidelines), **2** [Produced work](https://osmfoundation.org/wiki/Licence/Community_Guidelines/Produced_Work_-_Guideline),
  **3** [Substantial](https://osmfoundation.org/wiki/Licence/Community_Guidelines/Substantial_-_Guideline), **4** [Collective database](https://osmfoundation.org/wiki/Licence/Community_Guidelines/Collective_Database_Guideline_Guideline),
  **5** [Legal FAQ](https://osmfoundation.org/wiki/Licence/Licence_and_Legal_FAQ)

Data in the examples: © OpenStreetMap contributors, ODbL, [openstreetmap.org/copyright](https://www.openstreetmap.org/copyright).
