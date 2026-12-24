# Circuit outlines: research on Tomislav Bacinger's f1-circuits

> Craft with Claude · © 2026 Nathan Verrill · [github.com/nathanverrill/craft-with-claude](https://github.com/nathanverrill/craft-with-claude) · MIT License · Not affiliated with, endorsed by or supported by Anthropic, Microsoft or Mojang.

What the `bacinger` agent and its skill `bacinger-outlines` are built on. Read 23 December
2026, repository at commit fda4a2f (23 November 2026). Not affiliated with or
endorsed by Tomislav Bacinger or Formula 1.

A code in bold is a source below. **[measured]** was worked out by us from his published
files. **[ours]** is our reading or general practice.

One skill, not three: his own words on the method are few, but first hand and clear.

## How he works

- Draws in QGIS; likes the plain outline, so no pit lanes. **[5]** Turned down
  corner numbers: hard to keep once a track or one point moves. **[2]**
- Began in April 2019 from a Google My Maps map, credited as the first source. **[R, H]**
- Jeddah, 2021: stretched the announced picture over the city, traced it, saw that
  some parts did not follow roads, and accepted that for the time. **[J]** Redone in
  March 2023 from new satellite pictures. **[H]**
- Las Vegas, 2022: from Wikipedia's route, pictures and announcements; mended in
  2025. **[V]** The mend came from Finn Lawrence (start area, corner angles, the
  southbound side of the Boulevard, from OpenStreetMap and Google Earth); Bacinger
  then did the part round the Sphere with OpenStreetMap streets. **[6]**
- Miami came from OpenStreetMap through the user `eribradl`. **[1]**
- Baku's direction was turned round in July 2025, also Lawrence's change. **[6, H]**
- Melbourne's 2022 layout was added in September 2023 after a report. **[3]**
- Heights: a Formula 1 article for the start line, else official sites, Wikipedia or the
  nearby city. **[R]**

## The files [measured]

- 40 circuits, each one closed line; the combined file holds the same lines and fields.
- 81 to 203 points, up to six decimals (0.1 m as written); median side 12 to 38 m.
- Length on the ellipsoid against the `length` field: within 0.5% for 33 of 40; more
  than 1% off: Estoril -4.2, Indianapolis -2.6, Jacarepaguá -1.4, Magny-Cours +1.1.
  The likely cause is a present-day line beside a Grand Prix length. **[ours]**
- Direction by signed area against Wikipedia's list **[W]**: Marina Bay and Paul Ricard
  run the wrong way round. Suzuka crosses itself, so has no such direction.
- The Nürburgring file has one point twice.
- The points file is up to about 770 m from the middle of the outline (Jeddah).
- Heights against a public terrain model (Mapzen through Open Topo Data) at the first
  point: 21 of 40 within 15 m; far off are Kyalami (1,753 m against 1,466), Watkins
  Glen (331, 480), Portimão (44, 98), Estoril (80, 133). Wikipedia gives 1,753 m for
  Johannesburg. The model has faults of its own.

## The script

`plugins/open-data/skills/bacinger-outlines/scripts/check_outline.py`: eight tests on made-up
shapes, among them a box of known length at the equator and at 60 degrees north, one
backwards, one open, a figure of eight. On his files it gives the lengths above,
which agree with the pyproj library to a metre. The 0.5% limit is ours. **[ours]**

## Not found, not tried

- No statement of accuracy, and none for which part of the road the line follows.
- No source or date per circuit; whether the first point is the start line.
- Its place on the ground was not judged here: compare with a survey or photograph.
- Whether the lines traced over Google's pictures raise a question of rights: he
  releases them under MIT; we add no legal opinion.
- The agent has not yet been used on a real job.

## Sources

- **R** [Repository and readme](https://github.com/bacinger/f1-circuits), [MIT licence](https://github.com/bacinger/f1-circuits/blob/master/LICENSE.md). **H** [Commit history](https://github.com/bacinger/f1-circuits/commits/master).
- Replies and changes: [1](https://github.com/bacinger/f1-circuits/pull/1), [2](https://github.com/bacinger/f1-circuits/issues/2), [3](https://github.com/bacinger/f1-circuits/issues/3), [5](https://github.com/bacinger/f1-circuits/issues/5), [6](https://github.com/bacinger/f1-circuits/pull/6).
- **J** [F1 Jeddah Street Circuit in Vector GeoJSON Format](https://hicsuntdra.co/blog/f1-jeddah-street-circuit-in-vector-geojson-format/), his blog, 20 March 2021. **V** [Mapping the Formula 1 Las Vegas Grand Prix](https://hicsuntdra.co/blog/las-vegas-street-circuit-layout-in-vector-geojson/), 22 September 2022, updated August 2025.
- **W** [List of Formula One circuits](https://en.wikipedia.org/wiki/List_of_Formula_One_circuits), Wikipedia, for direction only.
