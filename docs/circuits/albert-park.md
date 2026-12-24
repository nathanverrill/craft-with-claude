# Albert Park Circuit

> Craft with Claude · © 2026 Nathan Verrill · [github.com/nathanverrill/craft-with-claude](https://github.com/nathanverrill/craft-with-claude) · MIT License · Not affiliated with, endorsed by or supported by Anthropic, Microsoft or Mojang.

What the `albert-park` reference agent (plugin `circuits`) is built on: 81 facts (40 firm, 27 single, 0 disputed, 14 inferred), as of December 2026. Not affiliated with or endorsed by the circuit, its owners, the FIA or Formula 1.

Written from `plugins/circuits/data/albert-park.json` by `ref.py render`. Edit that file, not this page.

A 5.278 km clockwise circuit on the roads round Albert Park Lake, 3 km south of central Melbourne, used by Formula 1 since 1996 and faster and wider since 2021. Almost everything but the asphalt is temporary. The 1995 pit building was demolished in 2026; its timber-framed replacement is under construction, with new garages due for the April 2027 race and completion before the 2028 one.

## What makes it itself

- **identity-1** The lap is 5.278 km with 14 corners. RacingCircuits.info rounds it to 5.280 km. [F1-GUIDE, HONDA; firm]
- **identity-2** It has had 14 corners since the 2021 works; before that it had 16. Old names and turn numbers above 8 do not match today's. [SC-TURNS, RCI; firm]
- **identity-3** A temporary parkland circuit: public park roads round Albert Park Lake, mainly Aughtie Drive and Lakeside Drive, joined by purpose-built pieces at the pits and the first and last corners. [F1-GUIDE, RCI; firm]
- **identity-4** It runs clockwise round the lake, so the water is on the drivers' right. The 1950s races ran the other way. [WIKI-CIRCUIT, LIGHTSOUT; single]

## The lap

- **layout-1** Roads in lap order: Aughtie Drive (main straight and T1-3), Albert Road Drive (north), Lakeside Drive (north-east and east), Ross Gregory Drive (south), then Aughtie Drive again. Read from the map, which draws the park roads, not the race track. [OSM; inferred]
- **layout-2** The main straight runs north-west at about 316 degrees, roughly 800 m from the last corner to T1. Measured on the map. [OSM; inferred]
- **layout-3** Mapped road distances: T1 to T3 about 700 m, T8 to T9 about 1,350 m, T10 to T11 about 700 m. Measured on the map, good to some tens of metres. [OSM; inferred]
- **layout-4** The run along Lakeside Drive became the longest near-straight of the lap when its chicane was removed. It curves with the lake shore rather than running dead straight. [RCI, SC-SURFACE; firm]

## Corners

- **corners-1** T1-2: a sharp right at the end of the main straight, straight into a sweeping left. [SI, AGPC-STANDS; firm]
- **corners-2** T3: heavy braking into a tight right, by one guide the busiest passing place of the lap. The inside was widened by up to 4 m and the camber changed in 2021. [SI, RCI; firm]
- **corners-3** T4 is a 90-degree left opened up from the exit of T3. T5 is a quick right. [SI; single]
- **corners-4** Between T3 and T5 the race track goes through a car park. The everyday road runs directly from T3 to T5 and misses T4; between T5 and T6 the race track is closed to ordinary traffic. [WIKI-CIRCUIT; single]
- **corners-5** T6 is a fast right whose inside was moved in by 7.5 m in 2021. Minimum speed was forecast to rise from about 149 to 219 km/h. [SC-LAYOUT, F1-2021; firm]
- **corners-6** T7 is the left kink that directly follows T6. It is still counted as a corner, by an FIA ruling in 2021. [SC-T6, RACE-T6, SC-TURNS; firm]
- **corners-7** T8 is a flat-out right-hand kink onto the long Lakeside Drive run. [SI; single]
- **corners-8** T9-10 is a very fast left-right sweep. These were T11 and T12 before 2021. [SI, PF1-MODES; firm]
- **corners-9** T11 (old T13) is a 90-degree right: Ross Gregory Drive was realigned and Lakeside Drive slightly extended to tighten it. The inside is 3 m wider and the camber was changed. [SC-LAYOUT, RCI; firm]
- **corners-10** T12 is a sweeping right, more open than T11. [SI, AGPC-STANDS; firm]
- **corners-11** T13 is a slow tight left, widened by 3.5 m on the drivers' right in 2021 with changed camber. [SI, RCI; firm]
- **corners-12** T14, the last corner, is a sweeping right onto the main straight. Pit entry is opposite the stands at T13 to T14. [SI, AGPC-STANDS; firm]
- **corners-13** Corner names exist but are rarely used; the last four are given as Ascari, Stewart, Senna and Prost. The main straight was named Walker Straight in 2018 after Ron Walker. *This source predates or ignores the renumbering; we could not match each name to a present turn.* [LIGHTSOUT; single]

## Heights and slopes

- **elevation-1** The lap is almost flat. [HONDA, RCI; firm]
- **elevation-2** Terrain data puts the ground along the lap mostly between about 4 and 14 m above sea level, but it includes tree tops and errors, so treat the lap as level at a few metres above the sea. *Coarse data; do not take local bumps from it.* [TERRAIN; inferred]

## Start, grid and pit lane

- **start-pits-1** Pit building and paddock are on the right of the main straight, on the lake side. The Fangio stand faces them from the left. The pit side is read from the map. [OSM; inferred]
- **start-pits-2** The pit lane was widened by 2 m in late 2020, by moving the pit wall towards the track. [SC-LAYOUT, RACE-2021; firm]
- **start-pits-3** The podium has moved: for 2027 it is opposite sections L and M of the Fangio stand. (for April 2027) [AGPC-FAQ; firm]
- **start-pits-4** A second pit lane with temporary garages was added in 2011 for the support races. It is separate from the Formula 1 pits. [RCI; single]

## Surface and width

- **surface-1** The entire lap was resurfaced between December 2021 and January 2022, for the first time since 1996. Nothing found says it has been relaid since. [SC-SURFACE, RCI; firm]
- **surface-2** Unlike most street tracks it is quite smooth, because the park roads were rebuilt for 1996. Formula 1's own guide nevertheless calls it bumpy. *F1-GUIDE says it can be quite a bumpy ride.* [WIKI-CIRCUIT; single]
- **surface-3** The track is relatively narrow. No width in metres was found. [HONDA; single]
- **surface-4** On Lakeside Drive the everyday road has double centre lines and a short traffic island about every 50 m. These belong to the public road, not to the race. *That the islands are taken out for the race is our assumption.* [WIKI-CIRCUIT; single]

## Kerbs and lines

- **kerbs-1** Since 2025 the whole exit kerb of T6, on into T7, is a negative kerb, one that dips below track level. It is about 90 m long. Before, some 50 m of it was a raised bevel. [SC-T6, RACE-T6, F1I-T6; firm]

## Run-off and barriers

- **runoff-1** At the T6 exit, on the drivers' left, a half-metre concrete strip lies behind the kerb and then gravel. Artificial turf and a strip of grass there were removed for 2025. From track edge to gravel is about 1.5 m. [SC-T6, RACE-T6; firm]
- **runoff-2** The tyre and TecPro barriers at the T6 exit were moved back 2 m, extended, and given a smoother taper for 2025. [SC-T6; single]
- **runoff-3** Trees stand close behind the fence at T6. They set the limit to how far the gravel could be enlarged. [SC-T6-TREES; single]
- **runoff-4** There is gravel outside T11 and T12. [SI; single]
- **runoff-5** Along Lakeside Drive concrete barriers are put up each year close to the track, because the lake shore leaves no room there for run-off. [WIKI-CIRCUIT; single]
- **runoff-6** Outside race time about 80% of the track edge has low chain-link park fencing. Race fences and barriers are put up only for the event. [WIKI-CIRCUIT; single]

## Pit building, paddock and other buildings

- **buildings-1** The pit building of 1995 no longer exists: demolition began in late March 2026, after that year's race, and was due to run to about late June. [AUSTAD-MAR, SC-DEMOLITION; firm]
- **buildings-2** The old pit building was about 244 by 34 m, two storeys, on the right of the main straight. The map still showed it as a row of 37 by 32 m blocks (ways 321789092, 321789093, 321789095, 321789097, 993669986). *Outline of a demolished building; use it only for years up to 2026.* [OSM; inferred]
- **buildings-3** The new pit building is under construction. New garages are meant to serve the April 2027 race with a mix of new, existing and temporary facilities; the full building is due before the 2028 race. (December 2026) [AUSTAD-DEC, PLANETF1; firm]
- **buildings-4** The new building will have 14 garages, 12 for teams and 2 for officials, plus race control, administration and media rooms. (planned, complete by 2028) [AUSTAD-DEC, PLANETF1; firm]
- **buildings-5** Visible so far: timber frame rising on concrete slabs, with the first stage of the timber roof in place. Finishes are green precast concrete panels, green-toned garage doors and exposed timber. (December 2026) *The source lists green precast panels and garage doors together; that the doors are green too is our reading.* [AUSTAD-DEC; single]
- **buildings-6** Timber structure: nearly 2,000 cubic metres, 2,150 beams and columns of plantation oak, and 344 prefabricated floor or roof cassettes, usually 12 by 2.3 m. [AUSTAD-DEC; single]
- **buildings-7** The design shows hospitality terraces framed in cross-laminated timber beams with full-height glass, looking over the track and the lake. (planned) [WOOD; single]
- **buildings-8** Outside race week the building will be a sports centre with seven indoor courts, two more than before, and club rooms for the sports fields around it. (planned) [AECOM, AUSTAD-DEC; firm]
- **buildings-9** Woods Bagot is the architect, Icon the head contractor and AECOM the engineer for all disciplines. The client is the state body Development Victoria. [AECOM, PLANETF1; firm]
- **buildings-10** For the new building 26 trees were removed, and 120 are to be planted round it and in the park. [PLANETF1; single]
- **buildings-11** A temporary hospitality building for about 2,500 guests stands in for the Paddock Club in 2027. The permanent one is to hold about 5,000. (for April 2027) [AUSTAD-DEC, PLANETF1; firm]

## Grandstands and spectators

- **stands-1** The pit building is the only permanent race building. All grandstands, footbridges, suites and track fences are temporary and rebuilt every year. [AUSTAD-VENUE, WIKI-CIRCUIT; single]
- **stands-2** Stand sizes, sections and sight lines may change from year to year, so any layout must name its year. [AGPC-FAQ; firm]
- **stands-3** 2023 stands, main straight and opening: Fangio facing the pits; Senna at the T14 exit; Moss before T1; Jones outside T1 and Brabham inside it; Hill outside T3; Ricciardo inside T3 to T4; Stewart at the T5 exit. (2023) [AGPC-STANDS; firm]
- **stands-4** 2023 stands, rest of the lap: Button outside T8; Clark just past T8; Vettel and Webber at T11, Webber on the inside; Lauda on the left at T12; Schumacher between T13 and T14; Prost at T14 opposite the pit entry. (2023) [AGPC-STANDS; firm]
- **stands-5** For 2027 the organiser's pages name at least the Fangio, Jones (T1), Piastri, Hill, Waite, Lauda and Schumacher (T13) stands. The full 2027 map was not yet published. (December 2026) [AGPC-ACCESS, AGPC-FAQ; firm]
- **stands-6** An 840-seat stand was added at T6 in 2025. [AUSTAD-2025; single]
- **stands-7** Daily capacity is set at about 130,000, with some 53,000 of those in grandstands. [AUSTAD-VENUE; single]
- **stands-8** Roofs: in 2023 the Senna and Ricciardo stands had some covered seats, and the Hill stand had no roof. (2023) [AGPC-STANDS; firm]
- **stands-9** Footbridges over the track are numbered up to at least Overpass 7. Overpass 1 has lifts; 4, 6 and 7 have none. (for April 2027) [AGPC-ACCESS; firm]

## Landmarks

- **landmarks-1** Melbourne Sports and Aquatic Centre stands left of the track between T2 and T3. Its main building is about 312 by 141 m and tagged 13 m high (way 154881920). [OSM; inferred]
- **landmarks-2** Lakeside Stadium lies on the right after T3, about 256 by 230 m overall (relation 15400771). Its two mapped stands are 96 by 25 m and 106 by 12 m, tagged 12 m high (ways 45381088, 154181818). [OSM; inferred]
- **landmarks-3** The city skyline is the backdrop seen across the park from much of the lap. [F1-GUIDE; single]
- **landmarks-4** A line of office and apartment towers along Queens Road and St Kilda Road stands east of Lakeside Drive, on the drivers' left, about 180 to 600 m away. Mapped heights reach about 77 to 85 m. *Tagged heights are often estimates.* [OSM; inferred]
- **landmarks-5** Powerhouse Function Centre is a lakeside building on the right between T10 and T11, about 77 by 35 m (way 26811587). [OSM; inferred]

## Land, water and planting

- **landscape-1** The park is 225 hectares, 3 km south of the city centre. The lake is artificial, made from a natural lagoon between 1873 and 1880, and about 1.8 km long. [WIKI-PARK; single]
- **landscape-2** Albert Park Lake is mapped at about 1,720 by 800 m overall (relation 346429), with a shoreline of about 6.6 km including islands. [OSM; inferred]
- **landscape-3** Gunn Island and Mud Island are artificial islands in the northern part of the lake. Black swans breed on them, and reed beds that clean storm water lie at both ends. [WIKI-PARK; single]
- **landscape-4** Mapped islands: Gunn Island about 166 by 72 m, Mud Island about 72 by 62 m. Measured on the map. [OSM; inferred]
- **landscape-5** The public golf course fills the ground left of Lakeside Drive, between the track and Queens Road, about 1,410 by 470 m (way 15865886). [OSM; inferred]
- **landscape-6** Open sports ovals lie on both sides of the main straight and on the south side, with no other large buildings there. The area has about 4,500 mapped trees, some 190 within 30 m of the lap. *Trees are only partly mapped; species are not given.* [OSM; inferred]
- **landscape-7** A path runs round the lake with nine picnic areas, and boats, sailing and rowing use the water. The view from the southern end looks back to the city. [PARKS; firm]

## Lighting

- **lighting-1** There has never been a night race. The latest starts were 17:00 in 2009 and 2010. No track floodlighting was found. [WIKI-CIRCUIT; single]

## Who made it, and its history

- **history-1** Racing ran on the park roads from 1953 to 1958 on a 5.027 km lap. The present circuit opened for the 1996 Grand Prix. [RCI, WIKI-CIRCUIT, LIGHTSOUT; single]
- **history-2** In 1996 much of the older road loop was reused, with a new main straight, permanent pits, and new first and last corners on open ground. [RCI, F1-GUIDE; firm]
- **history-3** The 2021-22 changes were designed by iEDM for the Australian Grand Prix Corporation, with Tilke, the FIA and Formula 1 consulted. Downer was the contractor. [IEDM, SC-SURFACE; firm]

## Changes, by year

- **changes-1** 2021: chicane at old T9-10 removed; T1 widened 2.5 m, T3 4 m, T6 7.5 m, old T13 3 m and old T15 3.5 m, all on the drivers' right; camber altered at T3, old T13 and old T15. [SC-LAYOUT, F1-2021; firm]
- **changes-2** 2022: first race on the new layout, with new asphalt and a 5.278 km lap of 14 corners. The version before was 5.303 km with 16. [SC-SURFACE, SC-TURNS, HONDA; firm]
- **changes-3** 2025: new kerb, gravel edge and barrier line at T6-7. The corner's line itself was not altered. [RACE-T6, SC-T6, F1I-T6; firm]
- **changes-4** 2026 to 2028: the pit building is demolished and replaced. [AUSTAD-MAR, AECOM; firm]

## On race days only

- **raceday-1** The 2027 race is on 1 to 4 April, with Australia's first Formula 1 Sprint. [AGPC-LOCAL, AUSTAD-DEC; firm]
- **raceday-2** Stands, overpasses and fences go up over about three months before the race and are gone within nine weeks after it. [WIKI-CIRCUIT; single]
- **raceday-3** In 2026 there were five Straight Mode zones: the main straight, T2 to 3, T5 to 6, T8 to 9 and T10 to 11. [F1-GUIDE, PF1-MODES, SC-MODE; firm]

## Not found

- Track width in metres.
- Height, length and roof shape of the new pit building.
- Exact state of the garages, pit wall and paddock for April 2027.
- Kerb colours, and kerb types at every corner except T6-7.
- Radii, camber angles and gradients.
- Which corner carries which name, apart from the last four in one source.
- The 2027 grandstand map, seat numbers per stand and stand colours.
- Barrier and debris fence heights and the number of concrete blocks.
- Exact positions of the footbridges over the track.
- Tree species along the lap.
- Depth and water level of the lake.

## Found, not read

- Development Victoria's project pages and fact sheets (403)
- sport.vic.gov.au and djsir.vic.gov.au pages on the project (403)
- Woods Bagot's project page (403)
- f1technical.net on 2026 changes (403)
- motorsport.com and autosport.com articles on the layout (403)
- The organiser's own circuit map, which was offline for updating
- The organiser's 2025 visitor map address served a web page, not the map

## Sources

- **AGPC-FAQ** Australian Grand Prix Corporation, "Ticketing questions, 2027 Australian Grand Prix", https://www.grandprix.com.au/en/tickets/faqs (read 2026-12-23; all rights reserved; facts only)
- **AGPC-ACCESS** Australian Grand Prix Corporation, "Accessible tickets, 2027 Australian Grand Prix", https://www.grandprix.com.au/en/tickets/accessibility (read 2026-12-23; all rights reserved; facts only)
- **AGPC-LOCAL** Australian Grand Prix Corporation, "Local resident and business information, 2027", https://www.grandprix.com.au/en/event/local-information (read 2026-12-23; all rights reserved; facts only)
- **AGPC-STANDS** Australian Grand Prix Corporation, "Grandstand information, 2023 (PDF)", https://media.ticketmaster.com/en-au/img/static/pdf/GP23_GrandstandInformation.pdf (read 2026-12-23; all rights reserved; facts only)
- **PARKS** Parks Victoria, "Albert Park", https://www.parks.vic.gov.au/places-to-see/parks/albert-park (read 2026-12-23; all rights reserved; facts only)
- **AECOM** AECOM, "AECOM to deliver upgrade to Albert Park", https://aecom.com/press-releases/aecom-to-deliver-upgrade-to-advance-albert-parks-future-as-iconic-f1-track-and-multi-use-community-sports-precinct/ (read 2026-12-23; all rights reserved; facts only)
- **IEDM** iEDM, "Albert Park, Formula 1 Australian Grand Prix circuit", https://iedm.com.au/projects/albert-park-f1-circuit (read 2026-12-23; all rights reserved; facts only)
- **AUSTAD-DEC** Austadiums, "Albert Park pit building takes shape ahead of 2027 Grand Prix", https://www.austadiums.com/news/1892/albert-park-pit-building-takes-shape-ahead-of-2027-f1-australian-grand-prix (read 2026-12-23; all rights reserved; facts only)
- **AUSTAD-MAR** Austadiums, "Demolition begins on Albert Park F1 pit building", https://www.austadiums.com/news/1700 (read 2026-12-23; all rights reserved; facts only)
- **AUSTAD-VENUE** Austadiums, "About Albert Park Circuit", https://www.austadiums.com/stadiums/stadiums.php?id=176 (read 2026-12-23; all rights reserved; facts only)
- **AUSTAD-2025** Austadiums, "Revamped precincts and increased capacity, 2025", https://www.austadiums.com/news/1508 (read 2026-12-23; all rights reserved; facts only)
- **SC-DEMOLITION** Speedcafe, "Albert Park pit building demolition set to begin", https://speedcafe.com/?p=1024354 (read 2026-12-23; all rights reserved; facts only)
- **SC-LAYOUT** Speedcafe, "Full details of Albert Park modifications revealed", https://speedcafe.com/full-details-of-albert-park-modifications-revealed/ (read 2026-12-23; all rights reserved; facts only)
- **SC-TURNS** Speedcafe, "FIA ratifies Australian GP corner changes", https://speedcafe.com/fia-ratifies-australian-gp-corner-changes/ (read 2026-12-23; all rights reserved; facts only)
- **SC-SURFACE** Speedcafe, "Albert Park resurfacing complete", https://speedcafe.com/albert-park-resurfacing-complete (read 2026-12-23; all rights reserved; facts only)
- **SC-T6** Speedcafe, "Australian GP confirms Albert Park changes at Turn 6", https://speedcafe.com/australian-gp-confirms-albert-park-changes-to-avoid-turn-6-crash-repeat/ (read 2026-12-23; all rights reserved; facts only)
- **SC-T6-TREES** Speedcafe, "Albert Park changes, Turn 6", https://speedcafe.com/albert-park-changes-turn-6-2025-australian-gp/ (read 2026-12-23; all rights reserved; facts only)
- **SC-MODE** Speedcafe, "Australian GP safety change reversed", https://speedcafe.com/f1-news-2026-australian-grand-prix-fia-backflips-straight-mode-decision-albert-park-controversy/ (read 2026-12-23; all rights reserved; facts only)
- **RACE-2021** The Race, "Australian GP revises circuit to boost overtaking", https://www.the-race.com/formula-1/australian-gp-revises-f1-circuit-to-boost-overtaking/ (read 2026-12-23; all rights reserved; facts only)
- **RACE-T6** The Race, "Two big track changes after Melbourne F1 crashes", https://the-race.com/formula-1/two-big-track-changes-melbourne-f1-crashes (read 2026-12-23; all rights reserved; facts only)
- **F1I-T6** F1i, "FIA confirms Albert Park safety changes", https://f1i.com/news/529981-fia-confirms-albert-park-safety-changes-ahead-of-2025-aussie-gp.html/amp (read 2026-12-23; all rights reserved; facts only)
- **F1-2021** Formula 1, "Revealed: the track tweaks for Albert Park", https://www.formula1.com/en/latest/article/revealed-the-track-tweaks-set-to-make-melbournes-albert-park-circuit-5.6usfQo5O6o4KsVi3WTAqFA (read 2026-12-23; all rights reserved; facts only)
- **F1-GUIDE** Formula 1, "Circuit guide: Albert Park, 2026", https://www.formula1.com/en/latest/article/circuit-guide-2026-australian-grand-prix-albert-park.19zPlhKhMbTaVNFIPKAAMa (read 2026-12-23; all rights reserved; facts only)
- **RCI** RacingCircuits.info, "Albert Park, Melbourne", https://www.racingcircuits.info/australasia/australia/albert-park,-melbourne.html (read 2026-12-23; all rights reserved; facts only)
- **SI** Sports Illustrated, "Albert Park track guide, 2026", https://www.si.com/onsi/f1/guides/f1-australian-grand-prix-albert-park-track-guide (read 2026-12-23; all rights reserved; facts only)
- **HONDA** Honda, "Australian Grand Prix 2026 preview", https://global.honda/en/F1/race/2026/Australia/preview/ (read 2026-12-23; all rights reserved; facts only)
- **PLANETF1** PlanetF1, "First glimpse of new Australian GP pit building", https://www.planetf1.com/news/first-glimpse-of-australian-gp-pit-building-upgrade-albert-park (read 2026-12-23; all rights reserved; facts only)
- **PF1-MODES** PlanetF1, "Australian GP track map with Straight Mode zones", https://www.planetf1.com/news/f1-2026-australian-grand-prix-straight-mode-zones-overtake-mode-albert-park (read 2026-12-23; all rights reserved; facts only)
- **WOOD** Wood Central, "Melbourne's new timber-waffle pit lane", https://woodcentral.com.au/melbournes-new-timberwaffle-pit-lane-locks-in-f1-for-next-decade/ (read 2026-12-23; all rights reserved; facts only)
- **LIGHTSOUT** Lights Out, "Albert Park ultimate track guide", https://lightsoutblog.com/albert-park-ultimate-track-guide (read 2026-12-23; all rights reserved; facts only)
- **WIKI-CIRCUIT** Wikipedia, "Albert Park Circuit", https://en.wikipedia.org/wiki/Albert_Park_Circuit (read 2026-12-23; CC BY-SA 4.0)
- **WIKI-PARK** Wikipedia, "Albert Park and Lake", https://en.wikipedia.org/wiki/Albert_Park_and_Lake (read 2026-12-23; CC BY-SA 4.0)
- **OSM** © OpenStreetMap contributors, "OpenStreetMap, Albert Park area", https://www.openstreetmap.org/ (data fetched 2026-12-12; ODbL 1.0)
- **TERRAIN** Terrain: Tilezen joerd sources via AWS Open Data, "Terrain tiles, Albert Park area", https://registry.opendata.aws/terrain-tiles/ (data fetched 2026-12-12; per contributing source)
