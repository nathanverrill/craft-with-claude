# Autódromo Hermanos Rodríguez

> Craft with Claude · © 2026 Nathan Verrill · [github.com/nathanverrill/craft-with-claude](https://github.com/nathanverrill/craft-with-claude) · MIT License · Not affiliated with, endorsed by or supported by Anthropic, Microsoft or Mojang.

What the `mexico-city` reference agent (plugin `circuits`) is built on: 73 facts (35 firm, 18 single, 2 disputed, 18 inferred), as of December 2026. Not affiliated with or endorsed by the circuit, its owners, the FIA or Formula 1.

Written from `plugins/circuits/data/mexico-city.json` by `ref.py render`. Edit that file, not this page.

A flat, high-altitude lap of 4.304 km and 17 corners in a public sports park in eastern Mexico City, rebuilt by Tilke in 2015 over a 1959 circuit. It ends by running through a stadium, now Estadio GNP Seguros. Two thirds of the asphalt was renewed in 2026; the first sector is still to be done.

## What makes it itself

- **identity-1** The lap is 4.304 km with 17 corners, the third shortest on the 2026 calendar. [GP-NAMES, MERC, PF1; firm]
- **identity-2** It is driven clockwise, with 10 corners to the right and 7 to the left. The count agrees with the map. [WIKI-ES, OSM; single]
- **identity-3** It stands in a public park, the Ciudad Deportiva Magdalena Mixhuca, in the living city, and is used by the public between events. [TILKE-F1, PF1; firm]
- **identity-4** No other lap on the calendar runs through a stadium: near its end the track threads between the stands of the former Foro Sol. [TILKE-F1, RCI; firm]

## The lap

- **layout-1** Lap order: main straight; T1-3 Moisés Solana complex; Recta Jim Clark, the back straight; T4-5; T6 Recorte Rebaque; T7-11 esses; short straight; T12 Adrián Fernández; T13-16 stadium; T17 Nigel Mansell, back on to the straight. [GP-NAMES, PF1; firm]
- **layout-2** On the map the main straight heads about 98 degrees, just south of east. The back straight heads south-west, the esses climb north then west, and the stadium is at the north-west end. [OSM; inferred]
- **layout-3** Mapped lengths: Turn 17 exit to Turn 1, 1,260 m; Turn 3 to 4, 650 m; Turn 6 to 7, 275 m; Turn 11 to 12, about 335 m. *Lap assembled from nine mapped ways, 4,312 m in all.* [OSM; inferred]
- **layout-4** Published main straight lengths: “more than a kilometre” (the organiser), 1.2 km and 1.3 km (Wikipedia, English and Spanish). [GP-NAMES, WIKI-EN, WIKI-ES; disputed]

## Corners

- **corners-1** T1 is a right of nearly 90 degrees, made deeper and tighter in 2015. T2 is a left, not quite as sharp, and T3 a right that mirrors it. [TILKE-F1, PF1; firm]
- **corners-2** Turns 1 to 3 are the Moisés Solana complex, after the Mexican driver and pelota player. The old first corner had a spiral of tightening radius. [GP-NAMES; firm]
- **corners-3** Mapped turns: T1 86 degrees right at 40 m average radius, T2 71 left at 36 m, T3 72 right at 44 m, all within about 200 m of track. [OSM; inferred]
- **corners-4** The straight from Turn 3 to Turn 4 is the Recta Jim Clark, for the first winner here. [GP-NAMES; firm]
- **corners-5** T4-5 is a left then a right. Turn 4 was called “la presidencial” because President López Mateos was said to keep a private garage of cars there. [GP-NAMES, PF1; firm]
- **corners-6** T6, the Recorte Rebaque, is a tight double-apex right named after Héctor Alonso Rebaque. The old hairpin carried on outward from about here, in a long U. [GP-NAMES, PF1; firm]
- **corners-7** Mapped turns: T4 95 degrees left at 36 m average radius, T5 113 right at 30 m, T6 132 right at 35 m. [OSM; inferred]
- **corners-8** T7 to T11 are the esses: left, right, left, right, left. Their 2015 line is almost a mirror image of the old one, because the circuit owns only a narrow strip of land there. [TILKE-F1, PF1; firm]
- **corners-9** Mapped esses: T7 65 degrees left at 53 m average radius, T8 38 right at 105 m, T9 61 left at 99 m, T10 67 right at 64 m, T11 46 left at 86 m. [OSM; inferred]
- **corners-10** T12 is a tight right of about 90 degrees with little run-off ahead, turning off the old line into the stadium. It is named after Adrián Fernández. [GP-NAMES, PF1, TILKE-F1; firm]
- **corners-11** T13 is a very tight left that almost doubles back, the slowest part of the lap. T14 is a right, T15 a slight left between the stands, T16 a fairly tight right out on to the old Peraltada. [PF1, TILKE-F1; firm]
- **corners-12** Mapped stadium turns: T12 78 degrees right at 37 m average radius, T13 132 left at 28 m, T14 79 right at 36 m, T15 19 left, T16 68 right at 34 m. [OSM; inferred]
- **corners-13** T17 is the second half of the old Peraltada, a flat-out right on to the main straight, named after Nigel Mansell in 2015 for his pass on Gerhard Berger in 1990. [GP-NAMES, PF1, MERC; firm]
- **corners-14** On the map the arc from Turn 16 to the straight is about 195 m long with an average radius near 100 m, turning 113 degrees. [OSM; inferred]

## Heights and slopes

- **elevation-1** The circuit is at more than 2,200 m above sea level, the highest in Formula 1. Wikipedia gives 2,238 m. [F1-GUIDE, WIKI-EN; single]
- **elevation-2** The ground is an old lake bed and practically flat. Coarse terrain data wavers between 2,230 and 2,250 m along the lap, most of it noise from stands and trees; draw it level. *No surveyed profile was found.* [TERRAIN, XATAKA; inferred]
- **elevation-3** Peraltada banking by the organiser: 13 degrees, cut to 8.5 for 1986. Wikipedia: 15, then 9, then 3 since 1992. Xataka: 15, 13, then 3, and none at all since 2015. *For today’s Turn 17 use none to 3 degrees.* [GP-NAMES, WIKI-ES, XATAKA; disputed]

## Start, grid and pit lane

- **start-pits-1** Pits and paddock are on the right of the main straight as cars drive, inside the lap. The main stands face them from the left. [OSM, GP-TICKETS; inferred]
- **start-pits-2** The start straight was moved 15 m to the right in 2015, so the existing Turn 17 grandstand would see it better. [TILKE-F1; firm]
- **start-pits-3** The mapped pit lane is about 795 m long, leaving on the right just as Turn 17 opens out and rejoining on the right of the straight, well before Turn 1 (ways 638504647 and 772763791). [OSM; inferred]
- **start-pits-4** In 2015 a paddock tunnel was built under the track. [TILKE-F1; firm]

## Surface and width

- **surface-1** Two thirds of the lap was resurfaced in 2026 at a cost of about 200 million pesos. Rain stopped the rest, which is still to be done. (December 2026) [CLARO-2026, AUTOMOTO-2026; firm]
- **surface-2** New asphalt in 2026 runs from Turn 7 to Turn 16 and from Turn 16 to Turn 1. The first sector, from Turn 1 to about Turn 7, keeps the older surface. (October 2026) [AUTOMOTO-2026; single]
- **surface-3** The 2026 layer is 6.5 cm thick, with Tilke advising and the FIA supervising. Expect a clean dark surface against an older, paler one in the first sector. *The colour contrast is our expectation, not sourced.* [SOPITAS-2026, AUTOCOSMOS-2026, AP-2026; firm]
- **surface-4** The whole lap had been resurfaced in 2015. [TILKE-F1, RCI; firm]

## Kerbs and lines

- **kerbs-1** Kerbs, called lavaderos or pianos in Mexico, were to be maintained in the 2026 works. Whether they were repaired or replaced is not said. (2026) [AUTOCOSMOS-2026; single]
- **kerbs-2** Kerb use matters early in the lap: taking too much upsets the car. [F1-GUIDE; single]

## Run-off and barriers

- **runoff-1** Turn 12 has a rather short run-off straight ahead. [PF1; single]
- **runoff-2** At the second-to-last right in the stadium the wall is very close. [F1-GUIDE; single]
- **runoff-3** Several corners were tightened in 2015 to make room for run-off. [TILKE-F1, WIKI-ES; single]
- **runoff-4** The Peraltada was dropped because there was no room to widen its run-off: Epp says the FIA would not have allowed it at 320 km/h. [TILKE-F1, RCI; firm]

## Pit building, paddock and other buildings

- **buildings-1** The pit building, paddock, media centre and medical centre were all new in 2015. The old pits were pulled down from August 2014. [TILKE-F1, RCI; firm]
- **buildings-2** On the map the paddock building is three storeys and about 303 by 40 m, tagged a pale “seashell” colour with a reddish roof (way 377679570). *The colours are a mapper’s choice of names.* [OSM; inferred]
- **buildings-3** The front and fittings of the pit building, which holds the Paddock Club, were due for improvement in 2026, along with new asphalt in the paddock. (2026) [SOPITAS-2026, AUTOCOSMOS-2026; firm]
- **buildings-4** The medical centre is mapped inside the lap on the approach to Turn 12, two storeys, about 26 by 17 m (way 377679579). [OSM; inferred]

## Grandstands and spectators

- **stands-1** Grandstands 1 and 2 (green zone) face the pits and grid; the top of 1 has private roofed boxes. Stand 2A (orange) is halfway down the main straight, 3A just before Turn 1. (organiser’s ticket page, read December 2026) [GP-TICKETS; firm]
- **stands-2** Stands 4, 5 and 5A (blue) surround Turns 1 to 3, with 5 facing them head on. Stands 6, 6A and 6B line the back straight. (organiser’s ticket page, read December 2026) [GP-TICKETS; firm]
- **stands-3** Stand 7 looks on the braking zone for Turn 4. Stands 8, 10, 11 and 12 look on Turns 4 to 8, the last three facing the back straight head on. Stand 9 looks towards the stadium entry. (organiser’s ticket page, read December 2026) [GP-TICKETS; firm]
- **stands-4** Stands 14 and 15 are in the stadium, 14 on the south side and 15 on the north. (organiser’s ticket page, read December 2026) *The page names Grada 14 Sur and Grada 15 Norte.* [GP-TICKETS; firm]
- **stands-5** Tilke set a bank of grandstands where the old circuit ran at Turn 4, meant to join into one enclosed stand. (2015) [TILKE-F1; firm]
- **stands-6** Mapped stands left of the main straight: 177 by 17 m (way 377679571), 90 by 17 m (way 377679572) and 54 by 12 m (way 736211980). [OSM; inferred]

## Landmarks

- **landmarks-1** The stadium opened as a concert ground on 10 November 1993, soon became the Foro Sol, and has been Estadio GNP Seguros since its rebuilding from February to August 2024. [FINANCIERO-2024, POLLSTAR-2024, CHILANGO-2024; firm]
- **landmarks-2** The stadium holds up to 65,000 for concerts. For the race its section was planned for about 30,000. [POLLSTAR-2024, CHILANGO-2024, TILKE-F1; firm]
- **landmarks-3** Architect Pepe Moyao designed the stadium and its 2024 renewal. It gained about 13,000 square metres of roof with arms that reach round the crowd, plus a mezzanine. [POLLSTAR-2024; single]
- **landmarks-4** The stadium’s new roof is orange and wide, and gathers rainwater. Every place now has a seat, and there are new panoramic lifts. *The orange, the seats and the lifts are from El Universal, not Pollstar.* [UNIVERSAL-2024, POLLSTAR-2024; single]
- **landmarks-5** Mapped stadium: about 270 by 250 m overall (way 1315412542), with two big stands, 147 by 76 m each, one either side of the track (ways 377679562 and 1315400018). [OSM; inferred]
- **landmarks-6** The podium ceremony is held in the stadium, on a stage set up in front of the crowd, and the three cars park there. [UNIVERSAL-2024, MERC, RCI; firm]
- **landmarks-7** The Palacio de los Deportes, with its big copper dome, stands just outside the lap beyond Turn 17, about 290 m from the track (relation 20951534). It serves as a fan zone on race days. *The copper is from the next fact.* [OSM, GP-TICKETS; firm]
- **landmarks-8** Its dome spans 120 m: a grid of square cushions, each a hyperbolic paraboloid of aluminium tube under copper-clad plywood, on large steel arches. Architects: Félix Candela, Enrique Castañeda and Antonio Peyri, 1966-68. [WIKI-PALACIO, WIKI-PALACIO-ES; single]
- **landmarks-9** Estadio Alfredo Harp Helú, the baseball ground inside the lap by Turns 1 to 3, opened on 23 March 2019 with 20,062 seats. [WIKI-HARP, WIKI-EN, OSM; single]
- **landmarks-10** The baseball ground’s architects are Francisco González Pulido (FGP Atelier) and Alonso de Garay (Taller ADG). Its roof is known as the trident. [ARCHDAILY-HARP, WIKI-HARP, OSM; single]
- **landmarks-11** The baseball roof measures about 215 by 170 m on the map and stands as near as 100 m to the right of the main straight (way 828705077). [OSM; inferred]
- **landmarks-12** Other mapped neighbours, left of the lap: the domed velodrome near Turn 11, 120 by 74 m (way 377679564), the round-roofed fencing hall and the 1964 Palillo stadium beside the main straight. [OSM; inferred]
- **landmarks-13** Five footbridges cross the track on the map: two over the main straight, two over the back straight, one near Turn 17. *Ways 736211972, 736211974, 736211970, 736211978 and 54241135.* [OSM; inferred]

## Land, water and planting

- **landscape-1** The site was marsh and pools left from Lake Texcoco, and the subsoil had to be strengthened heavily before the track was laid. [XATAKA; single]
- **landscape-2** The park is full of trees: the map marks 1,604 single trees in the area, 79 of them within 60 m of the lap. *Mapping is incomplete, so the real number is higher.* [OSM; inferred]

## Lighting

- **lighting-1** The 2024 stadium work added LED lighting inside and round it. No source describes floodlights along the lap. [POLLSTAR-2024; single]

## Who made it, and its history

- **history-1** The circuit follows the 1955 thesis of civil engineer Óscar Fernández at the UNAM. Gilberto Valenzuela, head of the city’s works, had it built, and Fernández had no official part. [XATAKA, GP-NAMES; firm]
- **history-2** It was built in 1959 as a 5 km lap, opened on 20 December, and was then called Magdalena Mixhuca. [RCI, GP-NAMES; firm]
- **history-3** Architect Manuel Medina rebuilt it for 1986: hairpin dropped, middle curves cut and the Peraltada flattened. [GP-NAMES, XATAKA; firm]
- **history-4** Christian Epp led the 2015 rebuilding for Tilke, which changed about half of the layout. [TILKE-F1, GP-NAMES; firm]

## Changes, by year

- **changes-1** 2002: a first route through the Foro Sol, by D3 Motorsport Development, for Champ Car. 2006: a chicane and the full Peraltada instead. 2015: today’s stadium route. [RCI; single]
- **changes-2** The organiser says the unfinished part of the resurfacing must still be completed, with no date. More toilets, shade and comfort for visitors are under study for 2027. (planned) [CLARO-2026; single]
- **changes-3** A one-mile oval uses the main straight and a flat bend from its middle to the back straight. Formula E uses its own shorter layouts, so not every paved branch belongs to the Formula 1 lap. [WIKI-EN, WIKI-ES; single]

## On race days only

- **raceday-1** Zones are named by colour on tickets: green, orange, blue, pink, yellow, grey and brown. (organiser’s ticket page, read December 2026) [GP-TICKETS; firm]

## Not found

- Track width at any point.
- Kerb colours, shapes and paint at each corner.
- Type and colour of run-off at each corner (asphalt, grass or gravel).
- Height of the pit building, its garage count and outside materials after the 2026 work.
- Height of the stadium, its stands and roof.
- Seat count of each grandstand, and which are permanent.
- Position of the start line and the distance to Turn 1 from an official source.
- A surveyed height profile of the lap.
- The FIA circuit map for 2026.

## Found, not read

- ESPN Deportes on the 2026 resurfacing (empty reply).
- Pirelli’s 2026 preview (address not found); read through Automoto.it.
- Tilke’s project page (address not found).
- Obras on the 2015 works and on the baseball stadium (address not found).
- Searches for the pit building, grandstand map and dome could not be run: the shared search budget was used up.

## Sources

- **GP-NAMES** Mexico City Grand Prix (CIE), "Autódromo Hermanos Rodríguez, pieza clave en los 60 años de la Formula 1 en México", https://mexicogp.mx/wp-content/uploads/files_mf/1664897614221003NombredelascurvasyrectasAHR.pdf (read 2026-12-23; all rights reserved; facts only)
- **GP-TICKETS** Mexico City Grand Prix (CIE), "Boletos generales", https://mexicogp.mx/boletos-generales/ (read 2026-12-23; all rights reserved; facts only)
- **TILKE-F1** Formula 1, "Mexico uncovered: the inside story of Mexico City’s F1 return, interview with Christian Epp of Tilke", https://www.formula1.com/en/latest/features/2015/4/mexico-uncovered--the-inside-story-of-mexico-city-s-f1-return.html (read 2026-12-23; all rights reserved; facts only)
- **F1-GUIDE** Formula 1, "Circuit guide: Autodromo Hermanos Rodriguez", https://www.formula1.com/en/latest/article/circuit-guide-everything-you-need-to-know-about-the-autodromo-hermanos-rodriguez.4D4Jzu2UDBia3HHmFa50zv (read 2026-12-23; all rights reserved; facts only)
- **MERC** Mercedes-AMG Petronas F1, "Mexico City Grand Prix 2026", https://www.mercedesamgf1.com/races/mexico-city-grand-prix-2026 (read 2026-12-23; all rights reserved; facts only)
- **PF1** PlanetF1, "Autódromo Hermanos Rodríguez", https://www.planetf1.com/tracks/autodromo-hermanos-rodriguez (read 2026-12-23; all rights reserved; facts only)
- **RCI** RacingCircuits.info, "Mexico City", https://www.racingcircuits.info/north-america/mexico/mexico-city.html (read 2026-12-23; all rights reserved; facts only)
- **XATAKA** Xataka México, "La historia de la tesis de 1955 que inspiró el autódromo Hermanos Rodríguez", https://www.xataka.com.mx/especiales/historia-tesis-1955-que-inspiro-autodromo-hermanos-rodriguez-primera-unica-pista-formula-1-mexico (read 2026-12-23; all rights reserved; facts only)
- **AUTOMOTO-2026** Automoto.it, "Aria rarefatta e un asfalto mai visto", https://www.automoto.it/formula1/f1-gp-messico-2026-pirelli-anteprima-mescole-asfalto.html (read 2026-12-23; all rights reserved; facts only)
- **CLARO-2026** Claro Sports, "El GP de México prepara mejoras para 2027 tras invertir 200 millones de pesos", https://www.clarosports.com/motor/formula-1/el-gp-de-mexico-escucha-a-los-aficionados-y-prepara-mejoras-para-2027-tras-invertir-200-millones-de-pesos/ (read 2026-12-23; all rights reserved; facts only)
- **SOPITAS-2026** Sopitas, "Más de 200 millones de pesos para remodelar el Hermanos Rodríguez", https://www.sopitas.com/desde-el-paddock/autodromo-hermanos-rodriguez-f1-remodelacion-gp-mexico/amp/ (read 2026-12-23; all rights reserved; facts only)
- **AUTOCOSMOS-2026** Autocosmos, "El Autódromo Hermanos Rodríguez tendrá remodelaciones", https://noticias.autocosmos.com.mx/2026/05/12/gran-premio-de-mexico-2026-el-autodromo-hermanos-rodriguez-tendra-remodelaciones (read 2026-12-23; all rights reserved; facts only)
- **AP-2026** Associated Press, via WTOP, "Mexico City’s F1 track to get $12M upgrade", https://wtop.com/sports/2026/05/mexico-citys-f1-track-to-get-12m-upgrade/ (read 2026-12-23; all rights reserved; facts only)
- **UNIVERSAL-2024** El Universal, "GP de México: conoce las remodelaciones que le hicieron al estadio", https://www.eluniversal.com.mx/deportes/gp-de-mexico-conoce-las-remodelaciones-que-le-hicieron-al-estadio/ (read 2026-12-23; all rights reserved; facts only)
- **POLLSTAR-2024** Pollstar, "Foro Sol upgrades, becomes Estadio GNP Seguros", https://news.pollstar.com/2024/08/15/foro-sol-upgrades-to-estadio-gnp-seguros/ (read 2026-12-23; all rights reserved; facts only)
- **CHILANGO-2024** Chilango, "Así luce por dentro el nuevo Estadio GNP", https://www.chilango.com/noticias/inauguran-el-estadio-gnp-antes-foro-sol-asi-luce-remodelado-fotos/ (read 2026-12-23; all rights reserved; facts only)
- **FINANCIERO-2024** El Financiero, "Hola, Estadio GNP; adiós Foro Sol", https://www.elfinanciero.com.mx/entretenimiento/2024/06/19/estadio-gnp-seguros-que-cambios-hay-en-el-renovado-foro-sol/ (read 2026-12-23; all rights reserved; facts only)
- **ARCHDAILY-HARP** ArchDaily, "“Diablos Rojos” Alfredo Harp Helú Stadium", https://www.archdaily.com/920011/alfredo-harp-helu-stadium-fgp-atelier (read 2026-12-23; all rights reserved; facts only)
- **WIKI-ES** Wikipedia, "Autódromo Hermanos Rodríguez", https://es.wikipedia.org/wiki/Aut%C3%B3dromo_Hermanos_Rodr%C3%ADguez (read 2026-12-23; CC BY-SA 4.0)
- **WIKI-EN** Wikipedia, "Autódromo Hermanos Rodríguez", https://en.wikipedia.org/wiki/Aut%C3%B3dromo_Hermanos_Rodr%C3%ADguez (read 2026-12-23; CC BY-SA 4.0)
- **WIKI-PALACIO** Wikipedia, "Palacio de los Deportes", https://en.wikipedia.org/wiki/Palacio_de_los_Deportes (read 2026-12-23; CC BY-SA 4.0)
- **WIKI-PALACIO-ES** Wikipedia, "Palacio de los Deportes (México)", https://es.wikipedia.org/wiki/Palacio_de_los_Deportes_(M%C3%A9xico) (read 2026-12-23; CC BY-SA 4.0)
- **WIKI-HARP** Wikipedia, "Estadio Alfredo Harp Helú", https://en.wikipedia.org/wiki/Estadio_Alfredo_Harp_Hel%C3%BA (read 2026-12-23; CC BY-SA 4.0)
- **OSM** © OpenStreetMap contributors, "OpenStreetMap map data", https://www.openstreetmap.org/ (data fetched 2026-12-12; ODbL 1.0)
- **TERRAIN** Terrain: Tilezen joerd sources via AWS Open Data, "Terrain tiles", https://registry.opendata.aws/terrain-tiles/ (data fetched 2026-12-12; per contributing source)
