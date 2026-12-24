# Red Bull Ring

> Craft with Claude · © 2026 Nathan Verrill · [github.com/nathanverrill/craft-with-claude](https://github.com/nathanverrill/craft-with-claude) · MIT License · Not affiliated with, endorsed by or supported by Anthropic, Microsoft or Mojang.

What the `red-bull-ring` reference agent (plugin `circuits`) is built on: 78 facts (53 firm, 5 single, 1 disputed, 19 inferred), as of December 2026. Not affiliated with or endorsed by the circuit, its owners, the FIA or Formula 1.

Written from `plugins/circuits/data/red-bull-ring.json` by `ref.py render`. Edit that file, not this page.

A 4.326 km clockwise circuit of ten turns on an Alpine hillside, with 65 m between its lowest and highest points. Hermann Tilke cut it from the longer Österreichring of 1969 for 1996, and it was rebuilt and reopened in 2011. A 17 m steel bull stands in the middle. The pit building was lengthened for 2026, and corner names have changed with sponsors.

## What makes it itself

- **identity-1** The Formula 1 lap is 4.326 km, driven clockwise, with 10 turns. The Grand Prix is 71 laps. (2026) *The mapped centre line is 4.300 km.* [RBR-F1, F1-2026, RBR-TICKETS; firm]
- **identity-2** Older pages print 4.318 km. The track did not change: the length is now measured along the centre line and not the racing line. (2024) [RBR-F1, WIKI-DE; firm]
- **identity-3** It lies on a hillside at Spielberg in Styria, above the Mur valley, near the town and air base of Zeltweg. [RBR-HISTORY, TILKE, RCI; firm]
- **identity-4** The three names mark three circuits: Österreichring from 1969, the shortened A1-Ring from 1996, and the Red Bull Ring since 15 May 2011. [RBR-HISTORY, RCI, MSM-2025; firm]
- **identity-5** The 2027 Grand Prix is on 9 to 11 July. The Formula 1 contract runs to 2041. (2027) [RBR-TICKETS, RBR-HISTORY, AMS-2025; firm]

## The lap

- **layout-1** Named turns on the circuit's 2026 page: T1 Niki Lauda, T2 Münzer, T3 Interwetten, T4 Rauch, T7 Graz, T9 Jochen Rindt. T5, T6, T8 and T10 carry only numbers. (2026) [RBR-F1; firm]
- **layout-2** The map still shows older sponsor names: Remus for T3, Schlossgold for T4, Rauch for T6, Würth for T7 and Red Bull Mobile for T10. *Older pictures and guides use these too. Rauch has moved from T6 to T4.* [OSM; inferred]
- **layout-3** Seven turns go right and three left. The lefts are T2, T6 and T7. *Which turns are the lefts is read from the map.* [TILKE, RBR-MOTO, OSM; firm]
- **layout-4** The lap is three climbs and falls on one slope: up from T1 to T3, across and down to T4, back along the hillside, then down through T9 and T10 to the start. [OSM, TERRAIN; inferred]
- **layout-5** Compass directions, measured on the map: start straight 255 degrees, climb from T1 324 to 335, T3 to T4 81 to 101, after T5 279, T6 to T7 152, T8 to T9 89, T9 to T10 164. [OSM; inferred]
- **layout-6** Mapped distances from the exit of T10: T1 0.63 km, T3 1.57, T4 2.39, T6 2.90, T7 3.21, T8 about 3.40, T9 3.96, T10 4.20. [OSM; inferred]
- **layout-7** The start straight is 626 m long. On the map the climb from T1 to T3 is about 880 m and the run from T3 to T4 about 740 m. *The 626 m is the circuit's; the other two are map measurements.* [RBR-F1, RBR-PITS, OSM; firm]
- **layout-8** Motorcycles use a right-left chicane at T2, which cars do not. It makes their lap 30 m longer, 4.348 km. Tilke drew it and it opened in August 2022. [RBR-MOTO, RBR-HISTORY, SW-CHICANE, RCI; firm]
- **layout-9** A shorter South Track, about half the length, branches off the lap after T6 on the map. *The point where it branches is read from the map (way 84416610).* [RBR-TRACKS, OSM; firm]

## Corners

- **corners-1** T1, Niki Lauda: a right-hander of about 33 m mapped radius at the end of the start straight, turning uphill. Named after the three-time champion in 2019. *Radius measured on the map.* [RBR-F1, RCI; firm]
- **corners-2** T2, Münzer: a very fast left bend on the steepest part of the climb. For cars it is a slight kink, taken flat out. [RBR-F1, OSM; firm]
- **corners-3** T3, Interwetten: the slowest corner, a right-hand hairpin at the top of the hill. Mapped radius about 23 m; the lap turns through about 125 degrees. *Radius and angle measured on the map.* [RBR-F1, OSM; firm]
- **corners-4** T4, Rauch: a right-hander at the bottom of a downhill straight. The road falls away to the outside. Mapped radius about 41 m. *Radius measured on the map.* [RBR-F1, RBR-MOTO; firm]
- **corners-5** T5: an easy, long right of about 210 m mapped radius that sets up the two left-handers. *Radius measured on the map.* [RBR-F1, OSM; firm]
- **corners-6** T6: a left of about 81 m mapped radius, with the road falling. Drivers see the apex late and turn in almost blind. *Radius measured on the map.* [RBR-F1, OSM; firm]
- **corners-7** T7, Graz: the second left, mapped radius about 79 m. The road drops into a dip and then climbs again. *Radius measured on the map.* [RBR-F1, OSM; firm]
- **corners-8** T8: a gentle right, a few hundred metres in radius on the map, taken on the way up to the last straight before T9. [OSM; inferred]
- **corners-9** T9, Jochen Rindt: a fast right-hander of about 73 m mapped radius where the road starts to fall, with a nearly blind exit. *Radius from the map; the fall from terrain data.* [RBR-F1, TERRAIN; firm]
- **corners-10** T10: a right-hander of about 91 m mapped radius that drops onto the start straight. [OSM, TERRAIN; inferred]

## Heights and slopes

- **elevation-1** The height difference round the lap is 65 m. Terrain data gives 64 m, from about 677 m on the start straight to 741 m just after T3. [RBR-F1, TERRAIN; firm]
- **elevation-2** The steepest climb is 12 per cent, on the way up through T2 to T3. The steepest descent is 9.3 per cent. *The circuit places the 12 per cent at T2; terrain data has it nearer T3.* [RBR-F1, RBR-TRACKS, WIKI-DE; firm]
- **elevation-3** Heights read from terrain data: T1 about 690 m, T3 740, T4 712, T6 709, T7 690, before T9 701, T10 682. *Coarse data, good to a few metres.* [TERRAIN; inferred]
- **elevation-4** The start straight is not level. It dips slightly in the middle and rises about 10 m towards T1. [TERRAIN; inferred]
- **elevation-5** Slopes surround the track on three sides and serve as natural stands, so much of the lap can be seen from one place. [RBR-F1, WIKI-DE; firm]

## Start, grid and pit lane

- **start-pits-1** The pit building is on the right of the start straight, inside the lap. It had 30 garages; four more were added for 2026. (2026) [RBR-HISTORY, RBR-PITS, AMS-2025, OSM; firm]
- **start-pits-2** Garages have 97 or 115 m2 of floor and are 4.2 m high. (2024) *The size of the four new ones was not found.* [RBR-BROCHURE, RBR-PITS; firm]
- **start-pits-3** The 2026 extension runs east, over the site of the old medical centre. That centre was rebuilt further east with its own helicopter pad. (2026) [MB-2026, LEADERS-2025, AMS-2025; firm]
- **start-pits-4** The mapped outline of the pit building is 305 m long and 27 m deep. *The map may still show it as it was before the 2026 extension.* [OSM; inferred]
- **start-pits-5** Upstairs are a media lounge of 347 m2, four lounges of 187 m2 each, a restaurant with a terrace, the drivers' briefing room and the podium. A large roof terrace looks over the track. (2024) [RBR-BROCHURE, RBR-PITS; firm]
- **start-pits-6** The pit lane is about 1.0 km long on the map, all on the right of the start straight. [OSM; inferred]
- **start-pits-7** The panels with the car numbers are on the right-hand side of the grid. Gates in the pit wall are beside the start line and grid position 12. (2025) [FIA-2025; firm]

## Surface and width

- **surface-1** The whole track was resurfaced between November 2015 and April 2016. [RBR-HISTORY; firm]
- **surface-2** The stretch from T2 to the exit of T3 was resurfaced for 2025, so it is newer than the rest. (2025) [FIA-2025; firm]

## Kerbs and lines

- **kerbs-1** In 2024 the white line on the left at T1 and T3 was moved closer to the yellow sausage kerb behind it. (2024) [FIA-2024; firm]
- **kerbs-2** At the exits of T1, T3, T4, T6 and T8 and the entry of T7 a blue line runs behind the white edge line, painted for 2025. (2025) [FIA-2025; firm]

## Run-off and barriers

- **runoff-1** A gravel strip 2.5 m wide lies directly behind the kerb at the exits of T9 and T10, on the left, since 2024. (2024) [FIA-2024; firm]
- **runoff-2** White lines were moved in 2024 so little asphalt is left before the gravel: 1.5 m at T9 and T10 on the left, 1.8 m at T4 on the left and T6 on the right. (2024) [FIA-2024; firm]
- **runoff-3** The largest mapped gravel beds are round T4 and T5 (about 14,500 m2), T6 (8,900), T7 (7,100) and the outside of T8 (8,500). [OSM; inferred]
- **runoff-4** Smaller mapped gravel beds lie along the climb, at the motorcycle chicane, and before T3 on both sides. [OSM; inferred]
- **runoff-5** The verge behind the kerb on the right at T8 was taken away in 2024. (2024) [FIA-2024; firm]

## Pit building, paddock and other buildings

- **buildings-1** The Red Bull Wing stands beside the start straight as the gateway to the ring. Its form is taken from the rear wing of a racing car. [RBR-HISTORY, RBR-BROCHURE, VOEST; firm]
- **buildings-2** The Wing used about 900 tonnes of steel and has much glass. A drawing of 2014 marks it 92, 27 and 20 m, which we read as length, depth and height. *The 900 t has two sources. The three sizes come from the drawing alone, and which is which is our reading.* [VOEST, RBR-BROCHURE; firm]
- **buildings-3** The Wing's top floor, the third above ground, is one row of rooms 90.5 m long and 10 to 22 m deep, with ceilings of 4 to 4.6 m. The ground floor holds the welcome centre, café and shop. [RBR-BROCHURE, RBR-HISTORY; firm]
- **buildings-4** In 2014 the Wing was called the voestalpine wing and housed the Formula 1 media centre for 500 people. (2014) [VOEST; single]
- **buildings-5** The Schönberghof hotel stands above the track, on the slope north of the T3 to T4 straight, about 190 m from it on the map. It reopened in 2026 enlarged, with 50 rooms and a sky bar. (2026) *Rooms from MeinBezirk alone; distance from the map.* [MB-2026, RBR-HISTORY, AMS-2025, OSM; firm]
- **buildings-6** A separate Car Park building, with a terrace, stands north-east of the paddock and holds the driving-school cars. (2024) [RBR-BROCHURE; firm]
- **buildings-7** The pit buildings stand on large piled foundations because the slope is unstable. [AUTOREVUE; single]

## Grandstands and spectators

- **stands-1** The Start-Ziel stand faces the pits on the left of the start straight. It is roofed, has sectors up to Q, and its mapped outline is 418 m long and up to 37 m deep. (2027) *Size from the map; the outline may take in the Red Bull Wing.* [RBR-TICKETS, OSM; firm]
- **stands-2** The Red Bull stand, in sectors A to N, lies along the left of the climb after T1. The map has two blocks, about 238 and 194 m long. (2027) *Lengths and side read from the map.* [RBR-TICKETS, SW-CHICANE, OSM; firm]
- **stands-3** The Steiermark stand is on the outside of T1, mapped at about 105 by 26 m. (2027) [OSM, RBR-TICKETS; inferred]
- **stands-4** Tickets for 2027 also name stands T3, T9 and T10. The map has matching blocks outside those turns: 89 by 52 m, 59 by 27 m and 140 by 27 m. (2027) *The map calls them Tribüne 13, Ost and T10.* [RBR-TICKETS, OSM; inferred]
- **stands-5** A Nord stand at T4, mapped at 144 by 40 m, and a Mitte stand inside the loop after T7, 121 by 43 m, also face the track. *The brochure names them; places and sizes are from the map.* [RBR-BROCHURE, OSM; firm]
- **stands-6** Of the stands on sale for 2027, only the Start-Ziel stand is marked as covered. (2027) [RBR-TICKETS; firm]

## Landmarks

- **landmarks-1** The Bull of Spielberg, a steel bull with an arch, stands in the middle of the ring. The whole sculpture is 17.2 m high. [RBR-HISTORY, SW-BULL; firm]
- **landmarks-2** The bull itself is 14.6 m high. Its skin is rust-coloured weathering steel, welded from triangular plates over a black steel frame shaped like a skeleton. *The 14.6 m is from Speedweek and Wikipedia.* [SW-BULL, MB-BULL, WIKI-DE; firm]
- **landmarks-3** The bull's horns are cast aluminium covered in gold leaf and span 7 m from tip to tip. The arch is made of 83 cast aluminium pieces. [SW-BULL; single]
- **landmarks-4** The number of steel plates in the bull is given as about 1,700 and as 1,228. [SW-BULL, MB-BULL; disputed]
- **landmarks-5** The artists Clemens Neugebauer and Martin Kölldorfer designed the bull. The firm Sachan of St. Lorenzen im Mürztal built it, and it was unveiled in 2012. [SW-BULL, MB-BULL; firm]
- **landmarks-6** The bull and its frame weigh 68 tonnes. The footing holds 950 tonnes of concrete with 44 tonnes of steel. [RBR-HISTORY, SW-BULL; firm]

## Land, water and planting

- **landscape-1** Meadow and grass cover most of the slope. Forest closes in on the hillside, with mapped woods near the climb, beside T4 and before T9. [OSM; inferred]
- **landscape-2** Two streams, the Spielbergbach and the Schönbergbach, cross under the track in pipes. Small ponds are mapped beside the climb. [OSM; inferred]
- **landscape-3** Farms stand close outside the track, west of the climb, with cowsheds and stables on the map. [OSM; inferred]
- **landscape-4** Roads pass under the track at the start straight, on the climb, between T7 and T9, and at T9. *Mapped tunnels 118320673, 380480377, 118196515 and 380480405.* [OSM; inferred]

## Who made it, and its history

- **history-1** The Österreichring opened on 26 July 1969, replacing races on the Zeltweg airfield. It was 5.9 km of fast, sweeping corners. *Other reports give 27 July for the opening weekend.* [OEAMTC, MSM-2025, RBR-HISTORY, RCI; firm]
- **history-2** A motor club from nearby Knittelfeld led by Willy Löwinger pushed the 1969 project through, ahead of a rival plan from Salzburg. [OEAMTC; single]
- **history-3** After a fatal crash in 1975 the first corner, Hella-Licht, was tightened in 1976 and made a chicane in 1977. [RCI, MSM-2025; firm]
- **history-4** For 1996 Hermann Tilke cut the lap to 4.3 km. He left out the western loop and put tight corners at today's T1, T3 and T4. New pits and stands were built. *Motor Sport and the circuit give the shortening; Tilke's name is from racingcircuits.info.* [RCI, MSM-2025, RBR-HISTORY; firm]
- **history-5** Pieces of the old western loop survive. The map shows two unused lengths outside the lap west of T1, about 180 and 210 m long. [OSM, RCI; inferred]

## Changes, by year

- **changes-1** In 2004 the pit buildings and main stand were pulled down and a trench was cut through the start straight. The plans were then refused, and the track lay unusable. [RCI, RBR-HISTORY, WIKI-DE; firm]
- **changes-2** The rebuilt circuit opened in May 2011 with new pits, stands and the Wing, and the 1996 lap unchanged. Tilke's firm led the work. [TILKE, RBR-HISTORY, RCI; firm]
- **changes-3** For 2026 the pit building was lengthened for an eleventh team, at a reported 13 million euros. A tent village by the Steiermark stand became a large timber hut. (2026) *The timber hut is from MeinBezirk alone.* [AMS-2025, LEADERS-2025, MB-2026; firm]
- **changes-4** Planned for July 2027: a roofed, fully glazed storey about 250 m long on top of the pit building, in place of the event tents. (2026) *Not confirmed as built. The article passes on a Kleine Zeitung report.* [LEADERS-2026; single]

## On race days only

- **raceday-1** For 2027 numbered seats are sold in the Start-Ziel, Steiermark, Red Bull, T3, T9 and T10 stands, with video screens in view. General admission is on the grass slopes. (2027) *The use of the slopes is from Wikipedia.* [RBR-TICKETS, WIKI-DE; firm]

## Not found

- Exact position of the bull inside the lap, and the span of its arch.
- Which side and where along the start straight the Red Bull Wing stands, on a map that names it; its architect.
- Architect, height, facade and new total length of the pit building after the 2026 extension.
- Track width, camber and a surveyed height profile.
- Kerb colours corner by corner, and kerb heights.
- Seats, height and builder of each stand.
- Pole position side, start line position in metres, pit lane width and pit wall height.
- Barrier type by corner, and depth and stone of the gravel beds.
- Who designed the Österreichring of 1969.
- Track changes made for the 2026 Grand Prix, and whether the glazed roof storey planned for 2027 has been started.

## Found, not read

- FIA event notes for 2020 to 2023 and the FIA's 2026 media kit: the FIA site limited requests, so they were not read.
- The Styrian government's project description of Spielberg: the file no longer opens.
- Der Standard on the 2004 demolition: consent wall.
- The map pictures inside the FIA notes and the circuit's brochure were not read.
- Two planned web searches were not possible, because the shared search limit was reached.

## Sources

- **RBR-F1** Red Bull Ring (Projekt Spielberg), "Formula 1 circuit 2026: facts and corners", https://www.redbullring.com/en/events-tickets/formula-1/formula-1-circuit/ (read 2026-12-23; all rights reserved; facts only)
- **RBR-MOTO** Red Bull Ring (Projekt Spielberg), "MotoGP circuit: facts and corners", https://www.redbullring.com/en/events-tickets/moto-gp/motogp-circuit/ (read 2026-12-23; all rights reserved; facts only)
- **RBR-HISTORY** Red Bull Ring (Projekt Spielberg), "History of the Red Bull Ring", https://www.redbullring.com/en/history/ (read 2026-12-23; all rights reserved; facts only)
- **RBR-TRACKS** Red Bull Ring (Projekt Spielberg), "Tracks at the Red Bull Ring", https://www.redbullring.com/en/experiences/tracks/ (read 2026-12-23; all rights reserved; facts only)
- **RBR-PITS** Red Bull Ring (Projekt Spielberg), "Pit building", https://www.redbullring.com/en/location/boxengebaude (read 2026-12-23; all rights reserved; facts only)
- **RBR-BROCHURE** Red Bull Ring (Projekt Spielberg), "Meetings and events brochure, May 2024", https://www.redbullring.com/en/wp-content/uploads/sites/1/2024/05/Meetings-Incentives-Conventions-Events-B2B-Business-Red-Bull-Ring-Spielberg-Broschuere-240523.pdf (read 2026-12-23; all rights reserved; facts only)
- **RBR-TICKETS** Red Bull Ring (Projekt Spielberg), "Austrian Grand Prix 2027 tickets", https://tickets.redbullring.com/en/f1/f1-grand-prix-oesterreich-2027/tickets.html (read 2026-12-23; all rights reserved; facts only)
- **FIA-2024** FIA, "2024 Austrian Grand Prix, Race Director's Event Notes", https://www.fia.com/sites/default/files/decision-document/2024%20Austrian%20Grand%20Prix%20-%20Race%20Director's%20Event%20Notes.pdf (read 2026-12-23; all rights reserved; facts only)
- **FIA-2025** FIA, "2025 Austrian Grand Prix, Race Director's Event Notes", https://www.fia.com/system/files/decision-document/2025_austrian_grand_prix_-_race_directors_event_notes_.pdf (read 2026-12-23; all rights reserved; facts only)
- **TILKE** Tilke Engineers and Architects, "Red Bull Ring, project page", https://www.tilke.de/projects/red-bull-ring/ (read 2026-12-23; all rights reserved; facts only)
- **VOEST** voestalpine (then name sponsor of the building), "Infographic: the voestalpine wing, 2014", https://voestalpine.com/group/static/sites/group/.downloads/de/presse/2014-04-10-infografik-voestalpine-wing.PDF (read 2026-12-23; all rights reserved; facts only)
- **AMS-2025** auto motor und sport, "Umbau am Red Bull Ring: neue Garagen", https://www.auto-motor-und-sport.de/formel-1/umbau-red-bull-ring-spielberg-boxengebaeude/ (read 2026-12-23; all rights reserved; facts only)
- **MB-2026** MeinBezirk, "Der Hausherr macht seinen Red Bull Ring zukunftsfit", https://www.meinbezirk.at/murtal/c-lokales/der-hausherr-macht-seinen-red-bull-ring-zukunftsfit_a8749647 (read 2026-12-23; all rights reserved; facts only)
- **LEADERS-2025** Leadersnet (after Kleine Zeitung), "Weitere 13 Millionen Euro in den Red Bull Ring", https://www.leadersnet.at/news/91711,mark-mateschitz-investiert-weitere-13-millionen-euro-in-den-red.html (read 2026-12-23; all rights reserved; facts only)
- **LEADERS-2026** Leadersnet (after Kleine Zeitung), "Weitere 25 Millionen Euro in Spielberg", https://www.leadersnet.at/news/104274,mark-mateschitz-investiert-weitere-25-millionen-euro-in.html (read 2026-12-23; all rights reserved; facts only)
- **SW-BULL** Speedweek, "Der Stier von Spielberg", https://www.speedweek.com/formel1/news/58524/Oesterreich-GP-Der-Stier-von-Spielberg.html (read 2026-12-23; all rights reserved; facts only)
- **MB-BULL** MeinBezirk, "Kränkung für den Stier-Erbauer", https://www.meinbezirk.at/bruck-an-der-mur/c-lokales/kraenkung-fuer-den-stier-erbauer_a695192 (read 2026-12-23; all rights reserved; facts only)
- **SW-CHICANE** Speedweek, "Spielberg: Neue Schikane wartet auf ersten Einsatz", https://www.speedweek.com/a/motogp/spielberg-neue-schikane-wartet-auf-ersten-einsatz (read 2026-12-23; all rights reserved; facts only)
- **RCI** RacingCircuits.info, "Red Bull Ring", https://www.racingcircuits.info/europe/austria/red-bull-ring-a-1-ring-osterrichring.html (read 2026-12-23; all rights reserved; facts only)
- **MSM-2025** Motor Sport Magazine, "Consigned to history: the Österreichring", https://www.motorsportmagazine.com/archive/article/november-2025/21/consigned-to-history-the-fearsomely-fast-osterreichring (read 2026-12-23; all rights reserved; facts only)
- **OEAMTC** ÖAMTC, "50 Jahre Österreichring", https://www.oeamtc.at/autotouring/motorsport/50-jahre-oesterreichring-32477134 (read 2026-12-23; all rights reserved; facts only)
- **AUTOREVUE** autorevue, "Red Bull Ring", https://autorevue.at/sport/red-bull-ring (read 2026-12-23; all rights reserved; facts only)
- **F1-2026** Formula 1, "Austrian Grand Prix 2026, circuit page", https://www.formula1.com/en/racing/2026/austria/circuit (read 2026-12-23; all rights reserved; facts only)
- **WIKI-DE** Wikipedia (German), "Red Bull Ring", https://de.wikipedia.org/wiki/Red_Bull_Ring (read 2026-12-23; CC BY-SA 4.0)
- **OSM** © OpenStreetMap contributors, "OpenStreetMap map data around Spielberg", https://www.openstreetmap.org/ (data fetched 2026-12-12; ODbL 1.0)
- **TERRAIN** Terrain: Tilezen joerd sources via AWS Open Data, "Terrain heights around Spielberg, 30 m source", https://registry.opendata.aws/terrain-tiles/ (data fetched 2026-12-12; per contributing source)
