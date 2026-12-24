# Baku City Circuit (Bakı Şəhər Halqası)

> Craft with Claude · © 2026 Nathan Verrill · [github.com/nathanverrill/craft-with-claude](https://github.com/nathanverrill/craft-with-claude) · MIT License · Not affiliated with, endorsed by or supported by Anthropic, Microsoft or Mojang.

What the `baku` reference agent (plugin `circuits`) is built on: 66 facts (31 firm, 17 single, 1 disputed, 17 inferred), as of December 2026. Not affiliated with or endorsed by the circuit, its owners, the FIA or Formula 1.

Written from `plugins/circuits/data/baku.json` by `ref.py render`. Edit that file, not this page.

A 6.003 km anticlockwise street circuit with 20 corners, raced since 2016. It joins wide avenues and a 2.2 km flat-out run beside the Caspian to a climb only 7.6 m wide under the old city walls. Everything is temporary: walls, stands and pit building are put up each year in front of Government House. No layout change is announced for 2027.

## What makes it itself

- **identity-1** The lap is 6.003 km with 20 corners. It holds an FIA Grade 1 licence, to 27 April 2029, with pole on the right. (November 2026) [BCC-DISCOVER, FIA-LIST, WILLIAMS; firm]
- **identity-2** It is a temporary street circuit, driven anticlockwise. Barriers, stands and the pit building go up and come down for each race. *The direction is read from the map and the corner order.* [TILKE-2016, BCC-2022, IDMAN-2026; firm]
- **identity-3** It has two opposite halves: wide avenues with 90-degree corners and a 2.2 km flat-out run by the sea, and a narrow climb beside the walls of the old city. [F1-GUIDE, RCI, WILLIAMS; firm]
- **identity-4** The city lies below sea level: large parts of it stand at about -28 m. The Caspian shore is beside the main straight. [WILLIAMS; single]

## The lap

- **layout-1** Lap by street: Neftchilar Avenue to T1, Pushkin Street to T2, Khagani Street to T3, Bulbul Avenue to T4, Zarifa Aliyeva Street to T5-T6, Neftchilar's landward side to T7, Aziz Aliyev Street, Istiglaliyyat Street, Niyazi Street, then T16. Read from the map. [OSM; inferred]
- **layout-2** Measured from the end of T16, the corners start at about: T1 2,040 m, T2 2,380, T3 3,250, T4 3,460, T5 3,790, T7 4,245, T8 4,460, T12 4,630, T13 5,015, T14 5,235, T15 5,470 and T16 5,820 m. *The mapped lap comes to 5.97 km, 0.6% short.* [OSM; inferred]
- **layout-3** The run from T16 to T1 is flat out for about 2.2 km, the longest on the 2026 calendar. T17 to T20 on it are only gentle kinks. [F1-GUIDE, MSWEEK, RCI; firm]
- **layout-4** From T6 to T7 the lap runs along Neftchilar Avenue the opposite way to the main straight, on the other carriageway. One concrete wall separates the two streams. *The street name is read from the map.* [SI-2024, BCC-TICKETS; firm]

## Corners

- **corners-1** T1, T2 and T3 are all left-handers of close to 90 degrees; T4 is a right of about 88 degrees. Measured on the map. [OSM; inferred]
- **corners-2** T1 is a heavy-braking left at the end of the main straight, close after the start line, with a run-off road ahead. [F1-GUIDE, FIA-2017; firm]
- **corners-3** T5 and T6 are a left-right pair of about 70 degrees each, taking the lap back to the seafront avenue. T7 is a tight right of about 108 degrees, turning uphill towards the old city. Measured on the map. [OSM; inferred]
- **corners-4** T8 is a left-hander that funnels the cars into the castle section, uphill beside the old city wall. The road is barely wider than two F1 cars. [SPEEDCAFE-2021, MSWEEK; firm]
- **corners-5** T8 to T12 is the castle section, round the Gosha Gala (double) gates. From T8 the road goes left, right, left, right, then a sharp left of about 90 degrees at T12. *Place from RaceFans; the bends are read from the map.* [RACEFANS-T9, OSM; single]
- **corners-6** T10 has the wall at its inside edge. RacingNews365 calls it a right-hander; counting the bends on the map from T8, it is a left of about 30 degrees. *Check against an onboard lap before building T9 to T11.* [RN365, OSM; disputed]
- **corners-7** T13 and T14 are open left kinks, about 40 and 20 degrees, on Istiglaliyyat Street. Measured on the map. [OSM; inferred]
- **corners-8** T15 is a blind downhill left. Cars brake while drifting right, and a run-off road lies straight ahead. *Downhill is read from the terrain data.* [F1-GUIDE, FIA-2017; firm]
- **corners-9** T16 is a left of close to 90 degrees that brings the lap down onto the seafront avenue. Measured on the map. [OSM; inferred]

## Heights and slopes

- **elevation-1** In coarse height data the seafront lies at about -26 to -20 m and the top of the lap, between T14 and T15, at about +14 m: some 35 to 40 m of difference. *30 m source data in a dense city; check before relying on it.* [TERRAIN; inferred]
- **elevation-2** Slopes in the two cobbled stretches reach 12%. *Said by the circuit's architect, Hermann Tilke.* [TILKE-2016; single]
- **elevation-3** The road climbs from T8 through the castle section and Istiglaliyyat Street, then falls from T14 through T15 to the sea. Read from the terrain data. [TERRAIN, OSM; inferred]

## Start, grid and pit lane

- **start-pits-1** The start line is beyond the finish line. The race is 306.049 km, 104 m less than 51 full laps, so the offset should be about 104 m. Worked out from the published figures. *51 laps is the standard race distance.* [BCC-DISCOVER; inferred]
- **start-pits-2** The pits lie on the left of the main straight, between the avenue and Government House. The mapped pit lane is 737 m long (way 1513267145). [OSM; inferred]
- **start-pits-3** The pit entry leaves the main straight at full speed and goes through a chicane before the speed-limit line. [REUTERS-2016, RCI; firm]
- **start-pits-4** At the pit exit the lane bends left beside T1. A painted red and white chevron and TecPro barriers separate it from the track. (2021) [FIA-2019, FIA-2021; firm]

## Surface and width

- **surface-1** The road is 7.6 m wide at its narrowest and 13 m at its widest. *Tilke gives the FIA's special minimum here as 7.5 m, where 12 m is normal. Early reports placed the narrowest point on Aziz Aliyev Street; F1 says T8-T9.* [RACEFANS-2016, F1-GUIDE, WILLIAMS; firm]
- **surface-2** About 700 m of the lap, in two stretches, is cobbled street. For the 2016 race the cobbles were lifted, stored and replaced with asphalt, to be relaid afterwards, and the architect said this would be done every year. (2016) *RacingNews365 says the cobbles are covered with asphalt for the race weekend.* [TILKE-2016; single]
- **surface-3** For 2016 the old road surface was removed and new asphalt laid, starting with a 5 cm bottom layer. (2016) [PITPASS; single]
- **surface-4** The stretch from the exit of T1 to the entry of T2 was resurfaced for 2019. (2019) [FIA-2019; firm]
- **surface-5** The asphalt is not very rough, so tyres are slow to warm. [F1-GUIDE; single]

## Kerbs and lines

- **kerbs-1** T8 has a flat painted kerb at the apex. The raised one was removed for 2021. (2021) [FIA-2021, SPEEDCAFE-2021; firm]
- **kerbs-2** Raised kerbs are few. In 2016 those at T6 and T12 were taken out and painted to look like kerbs; in 2017 those at the T1 exit, the T3 and T5 apexes and the pit exit went too. (2017) [REUTERS-2016, SPEEDCAFE-2016, FIA-2017; firm]
- **kerbs-3** The painted kerb at the exit of T12 was removed for 2021, and the raised kerb on the right before T15 for 2022. (2022) [FIA-2021, FIA-2022; firm]

## Run-off and barriers

- **runoff-1** Concrete walls with debris fences line the lap. There is no gravel; escape roads lie beyond T1, T2, T3, T4, T6, T7, T8, T12, T15 and T16. (2021) *'No gravel' is our reading of the notes and the map.* [FIA-2019, FIA-2021, BCC-2022; firm]
- **runoff-2** Along the old city wall, sheet metal stands in place of guardrail, to save a few centimetres of width. (2016) [TILKE-2016; single]
- **runoff-3** TecPro barriers stand at T1, T3, T5, T7, T8 and T15, and at the pit entry and exit. (2022) [FIA-2017, FIA-2021, FIA-2022; firm]
- **runoff-4** SAFER barriers line the outside of T13 and T19. Both were lengthened by 34 m for 2017. (2017) [FIA-2017; firm]
- **runoff-5** In 2017 the walls behind the run-off at T1, T2, T3, T5, T8 and T15 were moved back. (2017) [FIA-2017; firm]
- **runoff-6** The wall tops are painted fluorescent orange where drivers can climb out. Fluorescent orange panels 2 m long on the walls mark the places for removing cars. (2019) [FIA-2019, FIA-2018; firm]
- **runoff-7** About 60% of the concrete barriers were changed to a new system for 2025. (2025) [REPORT-2025; single]

## Pit building, paddock and other buildings

- **buildings-1** The paddock is set up every year on Neftchilar Avenue, in front of Government House, at Azadliq (Freedom) Square. (2026) [BCC-2025, IDMAN-2026, RCI; firm]
- **buildings-2** The first pit building, of 2016, was planned with two storeys, 309 m long and 21.4 m wide. (2016) *Not confirmed for later years. The map outlines a structure of 272 by 26 m (way 822375068).* [PITPASS; single]
- **buildings-3** Two more buildings were due inside the paddock for 2025: an administration building and one for Formula 1. (2025) [REPORT-2025; single]

## Grandstands and spectators

- **stands-1** The main stand, Absheron, stands opposite the pits in five blocks: A by the podium, B at the start and finish, C (upper and lower, roofed), D by the pit stops, and E at T1. (2027) [BCC-TICKETS; firm]
- **stands-2** Named stands for 2027 include Azneft A and B at T16, Icheri Sheher in the castle section beyond T8, Giz Galasi by the Maiden Tower, Sahil where both carriageways are in view, and Khazar and Bulvar on the seafront. (2027) [BCC-TICKETS; firm]
- **stands-3** The stands hold about 20,000, up from 18,000 in 2024, with two stands added for 2025. (2025) [REPORT-2025, TREND-2025; firm]
- **stands-4** Stands along the seafront are built in the National Seaside Park. (2022) [BCC-2022; firm]

## Landmarks

- **landmarks-1** Government House, behind the pits, was designed by Lev Rudnev, Vladimir Munts and K. Tkachenko and built from 1936 to 1952. It is mapped with ten storeys (way 152809510). [WIKI-GH, OSM; single]
- **landmarks-2** The Maiden Tower, 29.5 m high, is a round stone tower with a long buttress. Its walls are about 5 m thick at the base. *On the map it stands about 56 m to the left of the lap, early on the main straight (way 299418016).* [WIKI-TOWER; single]
- **landmarks-3** The Gosha Gala (double) gates in the old city wall stand on the drivers' left, about 10 m from the lap at the end of T11 (node 4827120023). Read from the map. [OSM; inferred]
- **landmarks-4** The Baku Khans' Palace is just behind the old wall on the left of the castle section, two storeys high (ways 809349515 and 809349516). Read from the map. [OSM; inferred]
- **landmarks-5** The old city walls date from the 12th century and are a UNESCO World Heritage site with the city inside them. [WILLIAMS; single]
- **landmarks-6** After the castle section the lap passes Nizami Garden on its right and Sabir Park on its left, then the Academy of Sciences, the city hall and, at T15, the State Philharmonic, all on its left. Read from the map. [OSM; inferred]
- **landmarks-7** The Palace of the Shirvanshahs stands about 120 m to the left of the lap near T14 (way 299450008). Read from the map. [OSM; inferred]
- **landmarks-8** The Flame Towers rise on the hill above the south-west end of the lap. The tallest is 182 m, and LED screens cover their fronts. HOK designed them. *The size and designer come from Wikipedia.* [WIKI-FLAME, RCI; single]
- **landmarks-9** On the seafront, the Hilton (25 storeys) and Park Inn (9) stand on the left just before the pits, and the Park Boulevard mall on the right. Read from the map. [OSM; inferred]
- **landmarks-10** The Crescent Hotel (mapped at 166 m) and Crescent City tower (210 m) stand about 210 to 240 m beyond T1, on the shore. Mapped heights. [OSM; inferred]

## Land, water and planting

- **landscape-1** The seaside park runs the whole length of the main straight on the drivers' right, between the avenue and the water, for about 2.4 km (way 249016043). Read from the map. [OSM; inferred]

## Who made it, and its history

- **history-1** Hermann Tilke designed the circuit. Of three routes studied, the longest was chosen, past the government quarter and the old city. [TILKE-2016, RCI; firm]
- **history-2** The first race was in June 2016, as the European Grand Prix. It has been the Azerbaijan Grand Prix since 2017. [RCI, F1-GUIDE; firm]
- **history-3** Two other Baku street circuits came before it: one round Government House in 2012, and a seafront one by the Crystal Hall in 2013 and 2014. Neither is this lap. [RCI; single]

## Changes, by year

- **changes-1** For 2021 the walls at the entries to T2, T3 and T4 were moved closer to the track edge, and the barrier at the pit exit was lengthened by about 20 m. (2021) [FIA-2021, SPEEDCAFE-2021; firm]
- **changes-2** For 2022 the pit entry and its TecPro were laid out anew, and the pit exit walls were lengthened by 8 m. (2022) [FIA-2022; firm]
- **changes-3** For 2024 walls were realigned at T1, T3-T4, T12-T13 and T15, new walls went in at the T16 run-off, T18-T19 and between the two carriageways, and small asphalt patches were laid between T2 and T3 and T7 and T8. (2024) [SI-2024; single]

## On race days only

- **raceday-1** There are two Straight Mode zones: T2 to T3, and from the exit of T19 to T1. (2026) [F1-GUIDE, PLANETF1; firm]
- **raceday-2** Overtake detection is just after T16 and activation at the entry of T17. (2026) [F1-GUIDE; single]
- **raceday-3** Concrete blocks are placed at night, starting where Khagani Street meets Bulbul Avenue (T3). In 2025 track building was planned to take six weeks instead of twelve. (2025) *The six weeks is from Report.az alone; the corner number is read from the map.* [BCC-2022, REPORT-2025; firm]

## Not found

- Kerb and wall colours corner by corner, and kerb sizes. Only which kerbs were removed or painted.
- Height, bays and materials of the pit building now in use, number of garages, and the podium's form.
- Height of the old city walls and the Gosha Gala gates beside the lap, and the size of the gate openings.
- Surveyed heights along the lap.
- Height and rows of each stand, and seats per stand.
- FIA event notes for 2023, 2025 and 2026, so later kerb and barrier changes may be missing.
- Exact limits of the two cobbled stretches.
- Width of each street section, apart from the 7.6 and 13 m extremes.
- The FIA's own figure for the start line offset.

## Found, not read

- https://www.autosport.com/f1/news/the-father-and-son-team-pushing-boundaries-with-f1s-newest-locations/10387313/ (refused)
- https://whc.unesco.org/en/list/958 (refused; the old city's heritage record)
- https://www.hok.com/projects/view/baku-flame-towers/ (refused; the towers' architect)
- https://motorsport.com/all/news/fia-clarifies-pit-entry-line-limits-for-f1-azerbaijan-gp/10319874/ (refused)

## Sources

- **BCC-DISCOVER** Baku City Circuit Operations Company, "Discover us: the lap in figures", https://www.bakucitycircuit.com/discover (read 2026-12-23; all rights reserved; facts only)
- **BCC-TICKETS** Baku City Circuit Operations Company, "Tickets: grandstands for 2027", https://www.bakucitycircuit.com/buy-now (read 2026-12-23; all rights reserved; facts only)
- **BCC-2025** Baku City Circuit Operations Company, "Paddock construction begins for the 2025 Grand Prix", https://bakucitycircuit.com/news/paddock-construction-begins-for-the-formula-1-qatar-airways-azerbaijan-grand-prix-2025 (read 2026-12-23; all rights reserved; facts only)
- **BCC-2022** Baku City Circuit Operations Company, "Construction work for the 2022 Grand Prix commences", https://bakucitycircuit.com/news/construction-work-for-the-formula-1-azerbaijan-grand-prix-2022-commences (read 2026-12-23; all rights reserved; facts only)
- **FIA-LIST** FIA, "List of FIA licensed circuits, 4 November 2026", https://www.fia.com/sites/default/files/circuits_fia20261104.pdf (read 2026-12-23; all rights reserved; facts only)
- **FIA-2017** FIA, "Event notes, 2017 Azerbaijan Grand Prix", https://www.fia.com/sites/default/files/22.06_-_event_notes.pdf (read 2026-12-23; all rights reserved; facts only)
- **FIA-2018** FIA, "Race director's note, 2018 Azerbaijan Grand Prix", https://www.fia.com/sites/default/files/2018_azerbaijan_grand_prix_2018_race_directors_note_-_doc_15.pdf (read 2026-12-23; all rights reserved; facts only)
- **FIA-2019** FIA, "Race director's event notes, 2019 Azerbaijan Grand Prix", https://www.fia.com/sites/default/files/decision-document/2019%20Azerbaijan%20Grand%20Prix%20-%20Race%20Directors'%20Event%20Notes%20Version%202.pdf (read 2026-12-23; all rights reserved; facts only)
- **FIA-2021** FIA, "Event notes, 2021 Azerbaijan Grand Prix", https://www.fia.com/sites/default/files/doc_4_-_2021_baku_event_-_event_notes_v2.pdf (read 2026-12-23; all rights reserved; facts only)
- **FIA-2022** FIA, "Race director's event notes, 2022 Azerbaijan Grand Prix", https://www.fia.com/sites/default/files/decision-document/2022%20Azerbaijan%20Grand%20Prix%20-%20Race%20Director's%20Event%20Notes%20V3.pdf (read 2026-12-23; all rights reserved; facts only)
- **TILKE-2016** Auto Bild, "Hermann Tilke interviewed on the Baku circuit, 2016", https://www.autobild.de/artikel/formel-1-hermann-tilke-im-interview-10455857.html (read 2026-12-23; all rights reserved; facts only)
- **F1-GUIDE** Formula 1, "Circuit guide: Baku City Circuit", https://www.formula1.com/en/latest/article/circuit-guide-everything-you-need-to-know-about-the-baku-city-circuit.320UGBNQu2ALdgAtax1gRn (read 2026-12-23; all rights reserved; facts only)
- **RCI** RacingCircuits.info, "Baku", https://www.racingcircuits.info/asia/azerbaijan/baku.html (read 2026-12-23; all rights reserved; facts only)
- **RACEFANS-2016** RaceFans, "Baku: slow lap, high top speed, and very narrow", https://www.racefans.net/?p=311744 (read 2026-12-23; all rights reserved; facts only)
- **RACEFANS-T9** RaceFans, "New pictures reveal Baku's incredibly tight turn nine, 2016", https://www.racefans.net/?p=321679 (read 2026-12-23; all rights reserved; facts only)
- **MSWEEK** Motorsport Week, "Whiting admits Baku's Turn 8 could be problematic but not unsafe", https://www.motorsportweek.com/?p=12082 (read 2026-12-23; all rights reserved; facts only)
- **PITPASS** Pitpass, "Preparations in Baku in full flow, 2016", https://www.pitpass.com/55543/Preparations-in-Baku-in-full-flow (read 2026-12-23; all rights reserved; facts only)
- **REPORT-2025** Report.az, "Construction work that began in March continues mainly on pit and team buildings, July 2025", https://report.az/en/formula-1/baku-city-circuit-construction-work-that-began-in-march-continues-mainly-on-pit-and-team-buildings (read 2026-12-23; all rights reserved; facts only)
- **TREND-2025** Trend, "Azerbaijan Grand Prix boosts grandstand capacity, 18 July 2025", https://www.trend.az/azerbaijan/society/4071375.html (read 2026-12-23; all rights reserved; facts only)
- **IDMAN-2026** Idman.Biz, "Baku begins construction of Formula 1 paddock, 2026", https://www.idman.biz/en/news/formula1/125734 (read 2026-12-23; all rights reserved; facts only)
- **SI-2024** Sports Illustrated, "FIA announces several last minute changes to Baku City Circuit", https://www.si.com/onsi/f1/news/fia-announces-several-last-minute-changes-to-baku-city-circuit-01j7kfxfq5mt (read 2026-12-23; all rights reserved; facts only)
- **SPEEDCAFE-2021** Speedcafe, "Ten track changes made to Baku street circuit", https://speedcafe.com/ten-track-changes-made-to-baku-street-circuit/ (read 2026-12-23; all rights reserved; facts only)
- **SPEEDCAFE-2016** Speedcafe, "Changes made to Baku street circuit", https://speedcafe.com/changes-made-to-baku-street-circuit/ (read 2026-12-23; all rights reserved; facts only)
- **REUTERS-2016** Reuters (on SBS News), "Baku F1 circuit makes changes to kerbs and pitlane", https://www.sbs.com.au/news/article/baku-f1-circuit-makes-changes-to-kerbs-and-pitlane/hohr8ooap (read 2026-12-23; all rights reserved; facts only)
- **RN365** RacingNews365, "The victims of Baku's infamous castle section", https://racingnews365.com/the-victims-of-bakus-infamous-castle-section (read 2026-12-23; all rights reserved; facts only)
- **WILLIAMS** Williams F1 Team, "In numbers: 10 Baku statistics, 2024", https://www.williamsf1.com/articles/8b010c93-e6aa-43ca-900c-3731d8740afe/in-numbers-10-baku-statistics (read 2026-12-23; all rights reserved; facts only)
- **PLANETF1** PlanetF1, "FIA makes key Baku decision, 2026", https://www.planetf1.com/news/fia-azerbaijan-grand-prix-2026-baku-active-aero (read 2026-12-23; all rights reserved; facts only)
- **WIKI-GH** Wikipedia, "Government House, Baku", https://en.wikipedia.org/wiki/Government_House,_Baku (read 2026-12-23; CC BY-SA 4.0)
- **WIKI-TOWER** Wikipedia, "Maiden Tower (Baku)", https://en.wikipedia.org/wiki/Maiden_Tower_(Baku) (read 2026-12-23; CC BY-SA 4.0)
- **WIKI-FLAME** Wikipedia, "Flame Towers", https://en.wikipedia.org/wiki/Flame_Towers (read 2026-12-23; CC BY-SA 4.0)
- **OSM** © OpenStreetMap contributors, "OpenStreetMap map data for the circuit's area", https://www.openstreetmap.org/ (data fetched 2026-12-12; ODbL 1.0)
- **TERRAIN** Terrain: Tilezen joerd sources via AWS Open Data, "Terrain tiles, about 30 m source data", https://registry.opendata.aws/terrain-tiles/ (data fetched 2026-12-12; per contributing source)
