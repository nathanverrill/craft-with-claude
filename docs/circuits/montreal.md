# Circuit Gilles-Villeneuve

> Craft with Claude · © 2026 Nathan Verrill · [github.com/nathanverrill/craft-with-claude](https://github.com/nathanverrill/craft-with-claude) · MIT License · Not affiliated with, endorsed by or supported by Anthropic, Microsoft or Mojang.

What the `montreal` reference agent (plugin `circuits`) is built on: 80 facts (28 firm, 30 single, 2 disputed, 20 inferred), as of December 2026. Not affiliated with or endorsed by the circuit, its owners, the FIA or Formula 1.

Written from `plugins/circuits/data/montreal.json` by `ref.py render`. Edit that file, not this page.

A flat, fast loop of park roads on a man-made island in the St Lawrence, 4.361 km with 14 corners, home of the Canadian Grand Prix since 1978. The layout has been the same since 2002. A timber-roofed paddock building of 2019 stands between the pit straight and the 1976 rowing basin; the asphalt was renewed from 2023.

## What makes it itself

- **identity-1** The lap is 4.361 km on its centre line, with 14 numbered corners. [FIA-MAP-2026, F1-GUIDE; firm]
- **identity-2** It is driven clockwise. *The map direction agrees.* [WIKI-FR; single]
- **identity-3** The circuit runs on the park roads of Île Notre-Dame, a man-made island in the St Lawrence made for Expo 67. It feels like a street circuit in a park, with walls close and trees overhanging. [F1-GUIDE, F1-RACE, RCI; firm]
- **identity-4** Between races it is a public park road for cyclists, skaters, runners and slow cars. In 2024 the park shut it to traffic for training on Wednesday and Thursday evenings from 19 June. [PARC-2024; firm]

## The lap

- **layout-1** Lap order: pit straight; T1-2 Senna S; T3-4 chicane; T5 fast right; T6-7 chicane; under the Concorde bridges; T8-9 chicane; T10 hairpin; T11-12 gentle bends on the long straight; T13-14 final chicane. [FIA-MAP-2026, F1-GUIDE, SKY, OSM; firm]
- **layout-2** The lap is a long thin loop. The pit straight heads about 169 degrees (just east of south), the western side runs back north, and the hairpin is at the north end. Measured on the map. [OSM; inferred]
- **layout-3** Mapped lengths between corners: Turn 14 to 1, 630 m; 2 to 3, 275 m; 4 to 5, 150 m; 5 to 6, 125 m; 7 to 8, 555 m; 9 to 10, 540 m; 10 to 13, about 1,100 m. Measured on the map, way 136717490. [OSM; inferred]
- **layout-4** Timing sectors are 1.092, 1.396 and 1.873 km. The first ends 150 m before Turn 6, the second 190 m before Turn 10. The speed trap is 250 m before Turn 13. (May 2026) [FIA-MAP-2026; firm]

## Corners

- **corners-1** T1-2, the Senna S: a left that tightens at once into a very long right-hand hairpin. Drivers call it tricky, reached at high speed on a slight right-hand bend. [F1-GUIDE, SKY, WIKI-EN; firm]
- **corners-2** Plan of the Senna S on the map: left through about 72 degrees at roughly 45 m average radius, then right through about 171 degrees at roughly 47 m, 26 m at its tightest. [OSM; inferred]
- **corners-3** T3-4 is a right-left chicane with walls near the exit. Mapped turns: right 64 degrees, left 56, average radii about 45 and 56 m. [OSM, SKY; inferred]
- **corners-4** T5 is a flat-out right taken tight to the inside all the way round. On the map it turns about 56 degrees at an average 140 m radius. [SKY, OSM; inferred]
- **corners-5** T6-7 is a left-right chicane, with a small bump on the way into 6 and a wall on the outside of 7. [SKY; single]
- **corners-6** Mapped shape of T6-7: left about 105 degrees at 44 m average radius, then right about 95 degrees at 88 m, opening on to the straight. [OSM; inferred]
- **corners-7** T8-9 is a right-left chicane just after the Concorde bridges. Wikipedia calls Turn 8 the Pont de la Concorde corner. Mapped turns: right 70 degrees, left 67. [OSM, WIKI-EN, SKY; inferred]
- **corners-8** T10, the hairpin or L’Épingle, is a very tight right through about 180 degrees. The map gives 188 degrees over 120 m of track, average radius 38 m, about 17 m at the tightest. [OSM, WIKI-EN; inferred]
- **corners-9** T10 is the slowest corner, about 45 mph (72 km/h) at the apex. *A figure from the early 2010s cars.* [SKY; single]
- **corners-10** T11 and T12 are only slight bends on the run back from the hairpin. The first turns about 22 degrees left on the map; treat the whole stretch as the longest straight. [OSM, FIA-MAP-2026; inferred]
- **corners-11** T13-14, the final chicane, is a right then a left on to the pit straight. Each turns about 64 degrees within about 35 m of track on the map, almost symmetrical. [OSM, SKY; inferred]
- **corners-12** The start straight ends the lap opposite the pits. Its slight right-hand kink before Turn 1 has no number. [SKY; single]

## Heights and slopes

- **elevation-1** The lap is flat. Coarse terrain data puts almost all of it at 9 to 10 m above sea level, with no slope worth modelling. Read from a 30 m source, so good to a few metres. [TERRAIN, OSM; inferred]
- **elevation-2** The one real dip is made by people: about 400 m of track by Turns 8 and 9 was dug lower to pass under the Concorde bridge. *PlanetF1, quoting the race director in 2023, places it between Turns 7 and 8.* [EXP, EXP-NEWS; firm]

## Start, grid and pit lane

- **start-pits-1** Pits, paddock building and pit lane are on the left of the pit straight as cars drive, on the east side between the track and the rowing basin. The main stands and hospitality face them from the right. [OSM, CISC, GPD; inferred]
- **start-pits-2** The pit lane is mapped as 826 m long, leaving on the left just after the final chicane and rejoining on the left near Turn 2. Way 413000959, measured on the map. [OSM; inferred]
- **start-pits-3** Cars entering the pits miss the final chicane, and the exit joins at Turn 2, so they also miss Turn 1. [MERC; single]
- **start-pits-4** Mercedes gives the pit lane as 405 m. That is likely the speed-limited part only, since the mapped road from entry to exit is 826 m. [MERC, OSM; disputed]
- **start-pits-5** “Salut Gilles” is painted on the track ahead of the grid, in memory of Gilles Villeneuve. *RacingCircuits.info says it dates from the 1982 renaming.* [RCI, WIKI-FR; single]
- **start-pits-6** “Salut Guy 10” was added to the same place after the hockey player Guy Lafleur died in 2022. (2022) *Not confirmed as still painted.* [WIKI-FR; single]
- **start-pits-7** The original pits of 1978 were just after the hairpin, at the north end, with temporary structures. New pits were built after the final chicane during the 1987 break. [RCI, WIKI-EN, PARC-2017; firm]

## Surface and width

- **surface-1** The circuit was repaved under EXP’s supervision from 2023, with an asphalt mix developed for this track, underground retention basins and drainage channels at key places. [EXP, EXP-NEWS; firm]
- **surface-2** More corrective resurfacing was done from 29 April to 17 May 2024. (2024) [PARC-2024; firm]
- **surface-3** The map tags the roadway 8 m wide, which is the marked public road, not a surveyed racing width. No published race width was found. [OSM; inferred]

## Kerbs and lines

- **kerbs-1** All kerbs were replaced for the 2023 race with new ones to the same specification. (2023) *The article quotes the FIA race director’s notes.* [PF1; single]
- **kerbs-2** Since then kerbs have been replaced in spots round the track, with FIA-certified experts. [EXP; firm]
- **kerbs-3** The inside kerb at Turn 8 is gentle in its first half, then too harsh to ride. The inside kerbs at Turns 13 and 14 are big enough to launch a car. *Written before the 2023 kerb replacement.* [SKY; single]
- **kerbs-4** Turns 9 and 14 have an orange apex kerb. Cars that miss either corner must stay left of an orange block or bollard and rejoin at the far end of the asphalt run-off. (2023) [PF1; single]
- **kerbs-5** White edge lines were moved to 1.8 m from the left wall between Turns 2 and 3 and between 7 and 8 in 2023. In 2025 lines at Turns 4, 8 and 14 were realigned. [PF1, GPF-2025; firm]

## Run-off and barriers

- **runoff-1** Walls round the lap were realigned to a guaranteed height of 1.0 m in 2023. (2023) [PF1; single]
- **runoff-2** The debris fence on the left after Turn 11 was raised to 3.5 m in 2023. (2023) [PF1; single]
- **runoff-3** Behind the kerbs at Turns 1, 3 and 6 grass was replaced with concrete in 2023, and the Turn 8 run-off was rebuilt in asphalt and grass. (2023) [PF1; single]
- **runoff-4** In 2017 most guard rails and some 5,000 tyres were to give way to red-and-white TecPro plastic barriers, and a steel-and-foam SAFER barrier replaced the rails at Turn 5. (2017) *Only the TecPro part has a second source.* [MSCOM-2017, WIKI-EN; single]
- **runoff-5** The FIA asked in 2017 for gravel traps to become asphalt. (2017) [MSCOM-2017; single]
- **runoff-6** A gravel trap still separates Grandstand 15 from the hairpin, by a current ticket guide; RacingCircuits.info says the hairpin’s gravel became tarmac run-off in 2002. Check a photograph. [GPD, RCI; disputed]
- **runoff-7** The concrete wall at Turn 10 was extended for 2025, and the run-off at the Turn 8-9 apex regraded. (2025) [GPF-2025; single]
- **runoff-8** In 2019 the opening on the drivers’ right after Turn 10 was made much wider and longer. (2019) [GPF-2019; single]

## Pit building, paddock and other buildings

- **buildings-1** The paddock building opened on 15 May 2019. Les architectes FABG designed it, led by Éric Gauthier, with CIMA+ as engineer and Groupe Geyser as contractor. [PARC-2019, FABG, CISC; firm]
- **buildings-2** It has three storeys and more than 21,500 square metres, over 300 m long, split into four structurally separate lengths by sliding joints. [CISC, PARC-2019; firm]
- **buildings-3** On the map the paddock building measures about 330 by 27 m (way 42229671). [OSM; inferred]
- **buildings-4** Ground floor: garages for up to 13 teams with movable partitions, each with two openings to the pit lane and a service door behind. Above: loges, race control spread over two floors, podium and media rooms. [FABG, PARC-2019, PARC-2017; firm]
- **buildings-5** The roof is a wooden structure of glued beams and cross-laminated panels, 1,425 cubic metres of northern Québec timber. Its geometry comes from the Y figure of the Expo 67 logo. [FABG, PARC-2019; firm]
- **buildings-6** Looking up, the roof is a grid of triangles, compared with the Biosphère and the Canada Pavilion. Its upper face is white mineral granules, with 64 square metres of solar panels. [CONSTR, FABG, PARC-2019; firm]
- **buildings-7** The lounges have no outside walls and no air conditioning: they are open covered terraces on the second and third floors, with seating for 5,000. Finishes are plain precast concrete, steel, curtain wall and wood. [FABG, PARC-2019; firm]
- **buildings-8** A panoramic glass lift stands at the east entrance, and a goods lift big enough for a car at the far south end. [FABG, PARC-2019; firm]
- **buildings-9** In 2026 the Elite hospitality suite by the paddock entrance was rebuilt as a two-storey structure with glass walls, looking on to the start line. (May 2026) [NOOVO-2026; single]

## Grandstands and spectators

- **stands-1** Grandstand 1 is on the pit straight facing the garages. Grandstands 11 and 12 are outside the Senna S. The Platine stand is inside it and is the only roofed stand. (2027 ticket plan) *Only Grandstands 1 and 12 are in both sources.* [GPD, F1EXP; single]
- **stands-2** At the hairpin: Grandstand 15 faces it head on, 21 is at the entry, 34 in the middle, and the Lance Stroll stand (formerly 24) very close to the track at the exit. (2027 ticket plan) [GPD, F1EXP; single]
- **stands-3** The Family stand (formerly 33) is outside Turn 6. Grandstand 31 is outside Turns 8 and 9, set well back. Grandstand 46 is on the straight after the hairpin. (2027 ticket plan) [GPD, F1EXP; single]
- **stands-4** Mapped stands near the hairpin measure about 113 by 24 m (way 1243714697) and 104 by 19 m (way 1243714696). One by Turn 2 is 89 by 25 m (way 1243714699). [OSM; inferred]

## Landmarks

- **landmarks-1** The Wall of Champions is the barrier on the outside, the right, at the exit of Turn 14. It is named after Damon Hill, Michael Schumacher and Jacques Villeneuve all hit it in 1999. [F1-GUIDE, MERC, OSM; firm]
- **landmarks-2** The wall long carried “Bienvenue au Québec” (Welcome to Quebec). Wikipedia says later race weekends carry “Bonjour Québec” tourism advertising instead. *What it carried in 2026 was not found.* [WIKI-EN; single]
- **landmarks-3** The mapped wall is about 76 m long (way 166808419). A change of its angle was announced for 2017, and concrete replaced an older guard rail there in 2019. [OSM, MSCOM-2017, GPF-2019; single]
- **landmarks-4** The Casino is on the right of the long straight after the hairpin: the French and Québec pavilions of Expo 67, joined by a bridge. It opened in 1993 and took in the Québec building in 1996. [IMTL, WIKI-CASINO, OSM; firm]
- **landmarks-5** Casino footprints on the map: the former French pavilion about 165 by 124 m (way 26698931), the Québec one about 113 by 49 m (way 439917766). The main building has six floors. *Which outline is which pavilion is our reading.* [OSM, WIKI-CASINO; inferred]
- **landmarks-6** The Québec Pavilion was a plain glass box whose walls mirrored the day and glowed at night, on four steel towers. Architects: Papineau Gérin-Lajoie Le Blanc and Luc Durand. *Describes it in 1967; the casino has since changed it.* [WIKI-QUEBEC; single]
- **landmarks-7** The Biosphère, the American pavilion of 1967 by Buckminster Fuller, stands across the channel about 290 m from the hairpin. It is an open steel lattice sphere: its clear acrylic skin burned off in 1976. *The fire and the lattice are from Wikipedia only.* [WIKI-BIO, MERC, OSM, RCI; single]
- **landmarks-8** The Biosphère is 76 m across and 62 m high, a double-layer dome with struts between the two skins. [WIKI-BIO, OSM; single]
- **landmarks-9** The Canada Pavilion of Expo 67 survives inside the lap, right of the track just after Turn 7, about 83 by 77 m on the map (way 46866695). The park’s administration uses it. [OSM, WIKI-ISLAND; single]
- **landmarks-10** Road bridges, Pont de la Concorde and Pont des Îles, cross the track between Turns 7 and 8. Clearance under the Concorde was raised to at least 4.0 m in 2023. [PF1, EXP, OSM; firm]

## Land, water and planting

- **landscape-1** The Olympic Basin, the 1976 rowing course, lies along the whole eastern side, from the hairpin to past the pits. The city gives its length as 2.2 km. [MEM, WIKI-EN; firm]
- **landscape-2** The basin’s straight-sided water measures about 2,182 by 113 m on the map (way 129924946), about 45 to 55 m left of the racing line for much of the way. [OSM; inferred]
- **landscape-3** Inside the southern half of the lap is the Lac des régates, with the Plage Jean-Doré beach beside it. Canals and lagoons run through the gardens farther north. [OSM; inferred]
- **landscape-4** The island was built in ten months from 15 million tons of rock, some of it from digging the metro. The Floralies gardens of 1980 cover over 25 hectares. [WIKI-ISLAND; single]
- **landscape-5** The paddock terraces look one way over the beach, the Casino and downtown with Mount Royal, and the other way over the basin and the ships in the Seaway. [FABG; firm]

## Lighting

- **lighting-1** No source describes race floodlights. The map marks the road as lit, which is ordinary park lighting, and the 2026 race started in the afternoon, at 16:00 local time. *The Formula 1 page lists 20:00 UTC.* [OSM, F1-RACE; inferred]

## Who made it, and its history

- **history-1** Roger Peart, a civil engineer, inspected the island in November 1977 and drew the circuit. It opened in October 1978. [POLE, RCI; firm]
- **history-2** It was the Île Notre-Dame circuit until 1982, when it was renamed for Gilles Villeneuve after his death at Zolder. [F1-GUIDE, RCI; firm]

## Changes, by year

- **changes-1** 1994-95: a temporary chicane before the Casino curves. 1996: chicane and Casino curves removed, making the long straight from the hairpin. 2002: pit exit changed, Turn 1 run-off enlarged, hairpin moved back towards Turns 8-9. [RCI, WIKI-EN; single]
- **changes-2** 2023: repaving begins, track lowered under the bridge, all kerbs new, walls and lines realigned. 2024: corrective resurfacing. 2025: drains at Turns 2, 8, 10 and 13, wall extended at Turn 10. *The FIA map for 2026 shows the same length and corners. No list of 2026 changes was found.* [EXP, PF1, PARC-2024, GPF-2025; firm]

## On race days only

- **raceday-1** For the race a stage platform of about 80,000 square feet (7,400 square metres) was built by the Jean-Doré beach in 2026, for concerts. (2026) [NOOVO-2026; single]
- **raceday-2** Champions Club Blanc is a two-level hospitality stand over the entry to the final chicane. Champions Club Rouge is right beside the track just after Turn 14. [F1EXP, GPD; firm]

## Not found

- Racing width of the track, corner by corner.
- Kerb colours and profiles at each corner, apart from the orange apex kerbs at Turns 9 and 14.
- What was painted or advertised on the Wall of Champions in 2026.
- Height of the paddock building and its floor heights.
- Seat counts, heights and structure of each grandstand.
- Height and span of the bridges over the track.
- A list of changes made for the 2026 race, or planned for 2027.
- Width and surface colour of run-off at each corner.
- Present outside materials and colours of the two casino pavilions.

## Found, not read

- parcjeandrapeau.com pages on the circuit and the Olympic Basin (refused, 403).
- racer.com on the 2017 paddock design (refused, 429).
- redbull.com track guide (refused, 403).
- f1-fansite.com circuit page (refused, 403).
- FIA race director’s event notes for 2026 (address not found).
- Espace pour la vie page on the Biosphère (refused, 403).

## Sources

- **FIA-MAP-2026** FIA, "2026 Canadian Grand Prix circuit map V2", https://www.fia.com/system/files/decision-document/2026_canadian_grand_prix_-_competition_notes_-_circuit_map_v2.pdf (read 2026-12-23; all rights reserved; facts only)
- **F1-GUIDE** Formula 1, "Circuit guide: Circuit Gilles Villeneuve", https://www.formula1.com/en/latest/article/circuit-guide-everything-you-need-to-know-about-the-circuit-gilles-villeneuve.5RUqO9YE80jmCiuODWNX9g (read 2026-12-23; all rights reserved; facts only)
- **F1-RACE** Formula 1, "Canadian Grand Prix 2026", https://www.formula1.com/en/racing/2026/canada (read 2026-12-23; all rights reserved; facts only)
- **PARC-2019** Société du parc Jean-Drapeau, "Inauguration of the new paddocks at Circuit Gilles-Villeneuve", https://www.parcjeandrapeau.com/files/publications/communique_paddocks_an_final_erratum.pdf (read 2026-12-23; all rights reserved; facts only)
- **PARC-2017** Société du parc Jean-Drapeau, "Renovation of Circuit Gilles-Villeneuve paddocks", https://www.parcjeandrapeau.com/files/publications/communique_en_final.pdf (read 2026-12-23; all rights reserved; facts only)
- **PARC-2024** Société du parc Jean-Drapeau, "Temporary closure of Circuit Gilles-Villeneuve", https://www.parcjeandrapeau.com/files/publications/temporary_closure_of_circuit_gilles_villeneuve.pdf (read 2026-12-23; all rights reserved; facts only)
- **FABG** Les architectes FABG, via v2com, "Canada F1 Grand Prix New Paddock, press kit", https://www.v2com-newswire.com/en/newsroom/categories/institutional-architecture/press-kits/567-12/canada-f1-grand-prix-new-paddock (read 2026-12-23; all rights reserved; facts only)
- **CISC** Canadian Institute of Steel Construction, "Canadian Formula 1 Grand Prix Infrastructure Refurbishment", https://cisc-icca.ca/?p=41180 (read 2026-12-23; all rights reserved; facts only)
- **CONSTR** Construction Canada, "A $48-million renovation planned for Montréal’s famed F1 circuit", https://www.constructioncanada.net/a-48-million-renovation-planned-for-montreals-famed-f1-circuit/ (read 2026-12-23; all rights reserved; facts only)
- **EXP** EXP, "Resurfacing of Circuit Gilles-Villeneuve racetrack", https://www.exp.com/experience/resurfacing-of-circuit-gilles-villeneuve-formula-1-racetrack/ (read 2026-12-23; all rights reserved; facts only)
- **EXP-NEWS** EXP, "Modernizing racetracks: EXP updates infrastructure", https://www.exp.com/news/on-track-at-circuit-gilles-villeneuve/ (read 2026-12-23; all rights reserved; facts only)
- **PF1** PlanetF1, "FIA reveal 13 track changes made for Canadian Grand Prix weekend", https://www.planetf1.com/news/fia-reveal-13-track-changes-canadian-grand-prix (read 2026-12-23; all rights reserved; facts only)
- **GPF-2025** GPFans, "Official FIA announcement confirms multiple changes at Canadian Grand Prix", https://www.gpfans.com/en/f1-news/1052845/official-fia-announcement-confirms-multiple-changes-at-f1-canadian-grand-prix/ (read 2026-12-23; all rights reserved; facts only)
- **GPF-2019** GPFans, "Canadian Grand Prix track changes to boost overtaking?", https://www.gpfans.com/en/f1-news/40494/canadian-grand-prix-track-changes-to-boost-overtaking (read 2026-12-23; all rights reserved; facts only)
- **MSCOM-2017** Motorsport.com, "Montreal circuit undergoes changes for Canadian GP", https://www.motorsport.com/f1/news/montreal-circuit-undergoes-changes-for-canadian-gp-896188/896188/ (read 2026-12-23; all rights reserved; facts only)
- **SKY** Sky Sports, "Anthony Davidson’s lap of the Circuit Gilles Villeneuve", https://www.skysports.com/f1/news/22058/8748679/anthony-davidsons-lap-of-the-circuit-gilles-villeneuve (read 2026-12-23; all rights reserved; facts only)
- **RCI** RacingCircuits.info, "Circuit Gilles Villeneuve", https://www.racingcircuits.info/north-america/canada/circuit-gilles-villeneuve,-montreal.html (read 2026-12-23; all rights reserved; facts only)
- **GPD** GP Destinations, "Tickets for the 2027 Canadian Grand Prix", https://gpdestinations.com/tickets-canadian-f1-grand-prix/ (read 2026-12-23; all rights reserved; facts only)
- **F1EXP** F1 Experiences, "Où regarder l’action lors du Grand Prix du Canada", https://f1experiences.com/fr/blog/where-to-watch-the-action-at-the-canadian-gp (read 2026-12-23; all rights reserved; facts only)
- **NOOVO-2026** Noovo Info, "Les nouveautés et les améliorations du Grand Prix du Canada 2026", https://www.noovo.info/regions/grand-montreal/article/les-nouveautes-et-les-ameliorations-du-grand-prix-du-canada-2026-devoiles/ (read 2026-12-23; all rights reserved; facts only)
- **POLE** Pole-Position Magazine, "Décès de Roger Peart, le concepteur du circuit Gilles-Villeneuve", https://www.poleposition.ca/actualite/2023/02/20/deces-de-roger-peart-le-concepteur-du-circuit-gilles-villeneuve-a-montreal/ (read 2026-12-23; all rights reserved; facts only)
- **MERC** Mercedes-AMG Petronas F1, "Everything you need to know about the 2026 Canadian Grand Prix", https://www.mercedesamgf1.com/races/canadian-grand-prix-2026 (read 2026-12-23; all rights reserved; facts only)
- **MEM** Centre des mémoires montréalaises, Ville de Montréal, "Le legs des Jeux olympiques de Montréal", https://ville.montreal.qc.ca/memoiresdesmontrealais/le-legs-des-jeux-olympiques-de-montreal (read 2026-12-23; all rights reserved; facts only)
- **IMTL** IMTL, Images Montréal, "Montréal Casino", https://imtl.org/montreal/building/casino_montreal.php (read 2026-12-23; all rights reserved; facts only)
- **WIKI-EN** Wikipedia, "Circuit Gilles Villeneuve", https://en.wikipedia.org/wiki/Circuit_Gilles_Villeneuve (read 2026-12-23; CC BY-SA 4.0)
- **WIKI-FR** Wikipedia, "Circuit Gilles-Villeneuve", https://fr.wikipedia.org/wiki/Circuit_Gilles-Villeneuve (read 2026-12-23; CC BY-SA 4.0)
- **WIKI-BIO** Wikipedia, "Montreal Biosphere", https://en.wikipedia.org/wiki/Montreal_Biosphere (read 2026-12-23; CC BY-SA 4.0)
- **WIKI-CASINO** Wikipedia, "Montreal Casino", https://en.wikipedia.org/wiki/Montreal_Casino (read 2026-12-23; CC BY-SA 4.0)
- **WIKI-QUEBEC** Wikipedia, "Québec Pavilion", https://www.wikipedia.com/wiki/Quebec_Pavilion (read 2026-12-23; CC BY-SA 4.0)
- **WIKI-ISLAND** Wikipedia, "Notre Dame Island", https://en.wikipedia.org/wiki/Notre_Dame_Island (read 2026-12-23; CC BY-SA 4.0)
- **OSM** © OpenStreetMap contributors, "OpenStreetMap map data", https://www.openstreetmap.org/ (data fetched 2026-12-12; ODbL 1.0)
- **TERRAIN** Terrain: Tilezen joerd sources via AWS Open Data, "Terrain tiles", https://registry.opendata.aws/terrain-tiles/ (data fetched 2026-12-12; per contributing source)
