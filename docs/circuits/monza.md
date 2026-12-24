# Autodromo Nazionale Monza

> Craft with Claude · © 2026 Nathan Verrill · [github.com/nathanverrill/craft-with-claude](https://github.com/nathanverrill/craft-with-claude) · MIT License · Not affiliated with, endorsed by or supported by Anthropic, Microsoft or Mojang.

What the `monza` reference agent (plugin `circuits`) is built on: 100 facts (58 firm, 21 single, 7 disputed, 14 inferred), as of December 2026. Not affiliated with or endorsed by the circuit, its owners, the FIA or Formula 1.

Written from `plugins/circuits/data/monza.json` by `ref.py render`. Edit that file, not this page.

A 5,793 m clockwise road circuit of 1922 in the walled royal park of Monza: long straights, three chicanes, the two Lesmos and the Parabolica, with a disused 1955 concrete banked ring crossing over the lap. Resurfaced in 2024. Closed to racing from the end of 2026 until July 2027 while the pit roof, media centre, race control and first-chicane stands are built.

## What makes it itself

- **identity-1** The road circuit is 5,793 m, driven clockwise, with 11 corners: 7 to the right and 4 to the left. (2026) [MONZA-CIRCUIT, MONZA-BROCHURE, F1-2026; firm]
- **identity-2** It lies wholly inside the walled Monza Park, among woods, and a disused banked oval of 1955 threads through it. The road lap passes under the oval's north curve. [MONZA-CIRCUIT, MONZA-PARK, F1-RACE; firm]

## The lap

- **layout-1** Lap order: start straight north; Variante del Rettifilo (T1-2); Curva Biassono (T3); Variante della Roggia (T4-5); Lesmo 1 (T6); Lesmo 2 (T7); Serraglio, not numbered; Variante Ascari (T8-10); back straight; Curva Alboreto, the Parabolica (T11). [MONZA-CIRCUIT, F1-GUIDE, F1-2026; firm]
- **layout-2** The start straight, from the end of the Parabolica to the first chicane, is 1,194.40 m by the circuit's own figure. Formula 1 rounds it to 1.1 km. [MONZA-CIRCUIT, F1-GUIDE; firm]
- **layout-3** The two long straights are nearly parallel: the start straight runs at about 5 degrees (just east of north) and the back straight at about 186 degrees. Measured on the map. [OSM; inferred]
- **layout-4** Mapped stretches between corners: first chicane to Biassono 290 m, Biassono to Roggia 365 m, Roggia to Lesmo 1 290 m, Lesmo 1 to Lesmo 2 225 m, Ascari exit to Alboreto 940 m. Measured on the map. *Lengths of ways 179968264, 179968262, 179968263, 179968251 and 179968257; the circuit's page gives a round 200 m for the two Lesmo gaps.* [OSM; inferred]
- **layout-5** From Lesmo 2 the track runs south-west on about 230 to 240 degrees for some 1,030 m to Ascari, bending slightly left at the Serraglio. Measured on the map. [OSM; inferred]
- **layout-6** The Junior track is 2,405 m: part of the start straight, a link road, the back straight and the Parabolica. The link leaves about 200 m after the pits and turns right, left, right to join just after Ascari. Out of use. [MONZA-CIRCUIT, FIA-KIT-2026; firm]

## Corners

- **corners-1** T1-2, Variante del Rettifilo (Prima Variante): a very tight 90-degree right, then an equally tight left. Cars brake from about 350-370 km/h to 70-80 km/h. [MONZA-CIRCUIT, F1-RACE; firm]
- **corners-2** Variante del Rettifilo is also called Variante Goodyear. [WIKI-IT; single]
- **corners-3** T3, Curva Biassono, is a long flat-out right-hander named after the nearby town. It was Curva Grande until 1972, and that name and Curvone are still heard. [MONZA-CIRCUIT, WIKI-IT; firm]
- **corners-4** Curva Biassono has two radii since the 1994-95 works: 290 m, then 395 m (before: 325 and 450 m). The circuit's page rounds this to about 300 m. *The history page gives the pairs without saying which comes first on the lap; the order here is the order printed.* [MONZA-HISTORY, MONZA-CIRCUIT; firm]
- **corners-5** T4-5, Variante della Roggia (Seconda Variante): a very narrow left-right, named after a small stream. Cars arrive at about 335 km/h and brake to 110-120 km/h. [MONZA-CIRCUIT; firm]
- **corners-6** T6, Lesmo 1: a right-hander of 75 m radius at about 180 km/h. It was Curva delle Querce (oaks) at first, then Curvetta di Lesmo from 1927, after the nearby village. [MONZA-CIRCUIT, MONZA-HISTORY; firm]
- **corners-7** T7, Lesmo 2: a tighter right-hander of 35 m radius at about 160 km/h, almost an elbow, among dense trees. In 1922 it was Curva dei 100 Metri, from 1927 Curva del Bosco dei Cervi, the deer wood. *The history page also says 36 m for the 1994 version; Wikipedia gives a higher speed, about 200 km/h.* [MONZA-CIRCUIT, MONZA-HISTORY; firm]
- **corners-8** Curva del Serraglio is a very slight left of more than 600 m radius, taken flat, named after the royal game enclosure beside it. The straight after it goes under the banked north curve. [MONZA-CIRCUIT; firm]
- **corners-9** T8-10, Variante Ascari: a quick left-right-left with fairly wide radii, about 200 km/h, reached at about 330 km/h and opening onto the back straight. [MONZA-CIRCUIT; firm]
- **corners-10** Ascari was first Curva del Platano or del Vialone, for the avenue it crossed. It took Alberto Ascari's name after his fatal crash there on 26 May 1955. [MONZA-CIRCUIT, RCI; firm]
- **corners-11** T11, Curva Alboreto, is one very long right-hander: tight at entry, about 180 km/h, with a radius that keeps opening to the exit, where cars drift out to the edge at full throttle. [MONZA-CIRCUIT, MONZA-ALBORETO; firm]
- **corners-12** The Parabolica was officially named Curva Alboreto on 11 September 2021, twenty years after Michele Alboreto's death. Both names are in use. [MONZA-ALBORETO, F1-2026; firm]
- **corners-13** Plan sizes fitted to the mapped centre line: Lesmo 1 radius 74 m, Lesmo 2 34 m, Serraglio about 660 m. They match the circuit's figures. The Alboreto arc is about 675 m long. *Ways 179968229, 179968230, 179968228 and 179968234.* [OSM, MONZA-CIRCUIT; inferred]

## Heights and slopes

- **elevation-1** Coarse terrain data puts the lap between about 178 and 197 m above sea level: lowest at Curva Alboreto, highest near Lesmo 1. Read from a 30 m source, so good to a few metres at best. [TERRAIN, OSM; inferred]
- **elevation-2** The lap is generally flat to the eye, with a gradual slope from Lesmo 2 to Ascari. The approach to Ascari is downhill, under the banking bridge. [WIKI-EN; single]
- **elevation-3** Since the 2024 works Lesmo 1 leans a little more into the corner so that rain drains, Curva Grande a little more again, and the Parabolica also looks slightly more banked. (August 2024) [SKY-2024; single]

## Start, grid and pit lane

- **start-pits-1** The finish line was moved back about 250 m in 1998 and now lies near the pit lane entrance. From pole to the braking point for Turn 1 is 476 m. (2026) [FIA-KIT-2026, F1-2026; firm]
- **start-pits-2** Finish and start lines are not the same: 53 laps of 5.793 km make 307.03 km, but the race is 306.72 km, so the grid's start line is about 310 m further along than the finish line. (2026) *Our subtraction; it assumes the race ends at the finish line, as Formula 1 races do.* [F1-GUIDE; inferred]
- **start-pits-3** Pits, paddock and pit building are on the right of the start straight as cars drive, inside the lap. The main grandstand faces them from the left. Read from the map. *Palazzina Box way 34404652, Tribuna Centrale way 193647796.* [OSM; inferred]
- **start-pits-4** The pit complex has 60 garages: 48 in the 1989-90 building and 12 more in a 50 m bay added in 2001-03. [MONZA-HISTORY; firm]
- **start-pits-5** The garage front lane was widened from 9 to 12 m, in three lanes, around 1979, and the pit lane by 4 m more in 2001-03. *No source gives today's total; 16 m would be our sum.* [MONZA-HISTORY, HERITAGE; firm]
- **start-pits-6** The pit wall was raised by 50 cm in 1994-95. [MONZA-HISTORY; firm]
- **start-pits-7** The mapped pit lane is about 740 m long. It leaves near the exit of Curva Alboreto and rejoins on the right of the start straight. Measured on the map, way 38168747. [OSM; inferred]
- **start-pits-8** The podium hangs over the pit wall and pit lane, joined to the first floor of the pit building by a footbridge. Measured on the map it is about 11 m across, near the south end (way 219396377). *The size and position are measured on the map.* [HERITAGE, MONZA-BROCHURE, OSM; firm]

## Surface and width

- **surface-1** Track width is 10 m at least and 12 m at most. [MONZA-CIRCUIT, MONZA-BROCHURE; firm]
- **surface-2** The whole lap and the pit lane were resurfaced between 8 January and 27 June 2024, with a flexible asphalt pavement laid to a set layer design. (2024) [MIT-2024, GIORNO-2023-12, ACI-OPENING, RCI; firm]
- **surface-3** The 2024 asphalt is a fairly smooth mix. New, it was completely black. No significant resurfacing has followed, up to the 2026 race. (September 2026) *Pirelli's preview quoted by Formula 1 for the mix; Sky for the colour.* [F1-2026, SKY-2024; single]
- **surface-4** At the first chicane the track was widened in 2024, with more room on the outside beyond the old white line, so two cars fit side by side. (2024) [ACI-2024, ACI-OPENING, SKY-2024; firm]

## Kerbs and lines

- **kerbs-1** All kerbs were demolished and rebuilt in 2024, in concrete, with new drainage. Those at Rettifilo, Roggia and Ascari became flatter. (2024) [GIORNO-2023-12, RCI, RACE-2024; firm]
- **kerbs-2** The kerbs at Turns 1, 4 and 8 were rebuilt again before the 2026 race. (September 2026) *Both probably rest on Pirelli's preview.* [F1-2026, RCI; firm]
- **kerbs-3** Kerbs of the 2024 works are in the three Italian colours; a tricolour kerb is reported on the exit of the first chicane. (August 2024) [MNL-2024, SKY-2024; firm]
- **kerbs-4** Before 2024 the Ascari kerbs had a drain that dipped about 10 cm and rose again, where cars hung an inside wheel. That dip is gone and the kerb is flat. (August 2024) *George Russell's description.* [RACE-2024; single]
- **kerbs-5** The Parabolica carries a painted number 27 in memory of Michele Alboreto. (August 2024) *The article does not say exactly where it is painted.* [SKY-2024; single]

## Run-off and barriers

- **runoff-1** Curva Alboreto has an asphalt run-off outside. About 35% of its gravel was replaced in 2014; it stayed asphalt through the 2024 works and was still so in 2026. (September 2026) [MSW-2014, SKY-2024, F1-2026; firm]
- **runoff-2** Narrow strips of gravel were added at the first and second chicanes in 2024. At the first, the strip lies inside the chicane to stop cars cutting it. (2024) [RACE-2024, RCI, MNL-2024; firm]
- **runoff-3** At Turn 5, the Roggia exit, a gravel area was replaced by asphalt run-off before the 2026 race. (September 2026) [F1-2026, RCI; firm]
- **runoff-4** Ascari keeps gravel outside for cars that arrive too fast, and at its exit. (2026) [F1-2026, SKY-2024; firm]
- **runoff-5** The map shows separate sand or gravel beds at Rettifilo, Biassono, Roggia, both Lesmos, Ascari and Alboreto, the largest at Biassono (about 11,400 square metres, way 231026021). Their outlines may be older than the 2024 and 2026 changes. [OSM; inferred]
- **runoff-6** In 1988-89 all catch fences were replaced by tyre barriers, and about 3,000 m of guard rail was made three rails high. *'Triplicazione' in the original; three rails is our reading.* [MONZA-HISTORY; firm]

## Pit building, paddock and other buildings

- **buildings-1** The pit building of 1989-90 was 196.30 m long, about 12.90 m wide and two storeys high, with a walkable roof. A 50 m bay was added in 2001-03. [MONZA-HISTORY, HERITAGE; firm]
- **buildings-2** Length of the pit building today: Il Giorno gives 240 m; the circuit's own figures add up to 246 m; the map outline measures about 230 m (way 34404652). Use 240 to 246 m. (2026) *Use 240 to 246 m.* [GIORNO-2026-02, MONZA-HISTORY, OSM; disputed]
- **buildings-3** The track side of the pit building is a wall entirely of glass that leans, to keep sun glare off the drivers, cut heat and give a view of the pit lane. It was meant to look light and high-tech. *The source does not say which way it leans.* [MONZA-HISTORY; firm]
- **buildings-4** The pits and services are credited to Valentino Benati and Angelo Cortesi. The heritage record names them without a date. [HERITAGE; single]
- **buildings-5** Pit building use to 2026: garages on the ground floor; hospitality, offices, race control and press room on the first; an open roof terrace above, tented over for the Grand Prix. (2026) [GIORNO-2026-02, GIORNO-2025-10, GIORNO-2026-03; single]
- **buildings-6** North of the pits stands a three-storey building of 2001-03 with hospitality, offices, data centre and catering. It is probably the mapped Hospitality Building, measured at about 90 by 29 m (way 194458105). *Matching the two is our reading; the size is measured.* [HERITAGE, OSM; firm]
- **buildings-7** The medical centre is mapped inside the lap near the south end of the paddock, about 38 by 15 m (way 194458108). [OSM; inferred]
- **buildings-8** Planned pit roof: a permanent, mostly glass storey of 5,021 square metres over the terrace, five large bays, a curved boomerang-shaped roof reaching towards the track, aluminium cladding, solar panels, straight rear wall. (under way, due July 2027) [GIORNO-2026-03, GIORNO-2026-06; single]
- **buildings-9** Planned media centre: 1,794 square metres, 400 desks, about 70 by 14 m on plan, sloping profile, joined by a bridge to the pit building. It replaces the disused management offices by the paddock. (under way, due July 2027) [ACI-2026, GIORNO-2026-03, GIORNO-2026-06, GIORNO-2025-10; firm]
- **buildings-10** Planned race control: beside the medical centre in the parc ferme area, control room below, glazed offices above facing the track. Size given as about 600 or as 846 square metres. (under way, due July 2027) *The smaller figure may be the footprint and the larger the floor area.* [GIORNO-2026-02, GIORNO-2026-06, FORTUNE; disputed]
- **buildings-11** Designers named for the three new buildings are Gau Arena (architect Simone De Feo) and Lombardi Ingegneria. (March 2026) *Fortune Italia credits the stands to Sportium, of Gruppo Progetto CMR.* [GIORNO-2026-03; single]

## Grandstands and spectators

- **stands-1** The circuit's own list numbers stands from the finish line: 5 Piscina, 6 Alta Velocità, 8 Prima Variante outside, 9 Seconda Variante, 12-15 Ascari, 18-20 Ascari exit, 21 Laterale Parabolica, 22-23 Parabolica, 26 Laterale Destra. *Undated page; race organisers add temporary stands.* [MONZA-CIRCUIT; firm]
- **stands-2** Permanent stands hold about 25,000 to 30,000. More than 80,000 further seats are temporary, put up for the Grand Prix and taken down. (September 2026) [GIORNO-2026-09; single]
- **stands-3** Mapped sizes on the left of the start straight: Tribuna Centrale about 67 by 24 m, Laterale Sinistra 74 by 22 m, Laterale Destra 220 by 25 m, Piscina 83 by 11 m. Measured on the map. *Ways 193647796, 193647795, 34404645, 231257063.* [OSM; inferred]
- **stands-4** The main grandstand dates from the 1938-39 rebuilding, in reinforced concrete, with a restaurant on the ground floor. One source gives it 2,000 seats when new. *The seat count is from one source and is for the original.* [HERITAGE, MONZA-HISTORY, RCI; firm]
- **stands-5** At the first chicane the old stands are of scaffold tube: 6,501 seats, reached by dirt paths. Their replacement holds 5,880, with toilets and step-free routes. Work was under way in mid 2026, due by July 2027. (2026) [GIORNO-2025-10, GIORNO-2026-02, GIORNO-2026-06, FORTUNE; firm]
- **stands-6** Stands 23A and 23B, inside the Parabolica, hold 2,395 and are to be rebuilt with roofs and 1,690 seats. In March 2026 only the first-chicane stands were authorised and funded. (2026) *The funding remark is from Il Giorno, 26 March 2026.* [GIORNO-2025-08, GIORNO-2026-02; single]
- **stands-7** Tribuna Garden, at the pit exit, dates from 1955, is 68.5 m long and has 833 seats. A second tier is proposed, for 1,337. (2026) [GIORNO-2026-02, GIORNO-2025-10; single]
- **stands-8** Since 2025 there are two new stands, at the Serraglio and at Lesmo, wider lawn terraces, half of them roofed, and a 1,500-seat hospitality area between Ascari exit and the Parabolica. (September 2025) *Same publisher; Quotidiano Nazionale calls these works temporary.* [QN-2025, GIORNO-2025-09; single]

## Landmarks

- **landmarks-1** The high-speed ring (Sopraelevata) of 1955 is 4,250 m: two straights of 875 m, one shared with the start straight, and two banked half-circle curves of about 320 m radius. *Pirelli's page says 857 m, probably a slip.* [MONZA-RING, MONZA-HISTORY, MOTORSPORT-1997; firm]
- **landmarks-2** Ring radii in more detail: 318 m for the north curve and 312 m for the south. Each curve is about 1,250 m long with its transitions. [FOSSATI, WIKI-IT; single]
- **landmarks-3** The banking is dished, not one flat slope: five bands, from the inside 1.75 m wide at 12%, 1.95 m at 29%, 2.25 m at 46%, 2.70 m at 63% and 3.35 m at 80%. *Motor Sport and Fossati give the same widths; the three middle slopes are from Fossati alone.* [MOTORSPORT-1997, FOSSATI, MONZA-HISTORY; firm]
- **landmarks-4** Steepest slope: 80% (38 degrees 40 minutes) in most sources, 82% in the circuit's 2023 brochure, which also gives the banking a rise of 6.2 m. [MONZA-RING, FOSSATI, MONZA-BROCHURE; disputed]
- **landmarks-5** Width of the banked surface: 12 m by Fossati, 13.8 m by Motor Sport. The five bands add up to 12 m, so use that. *Use 12 m.* [FOSSATI, MOTORSPORT-1997; disputed]
- **landmarks-6** The banked curves are reinforced concrete structures, not earth banks, and the bare concrete slab is the running surface. The ring's straights had a bituminous coat. [MONZA-HISTORY, FOSSATI; firm]
- **landmarks-7** The south curve is sunk 3 m into the ground; the north curve stands at full height above it. From flat to full bank takes 265 m. [MOTORSPORT-1997; single]
- **landmarks-8** A reinforced steel guard rail on springy supports runs along the top edge. In 1956 lamps 10 cm across were set flush in the surface at that edge. [FOSSATI; single]
- **landmarks-9** The lap goes under the north banking between the Serraglio and Ascari. The bridge crosses almost at right angles; the covered stretch of track is mapped as 24 m long (ways 34404729 and 1443867793). *Angle and length are measured on the map.* [MONZA-CIRCUIT, F1-RACE, OSM; firm]
- **landmarks-10** State of the banking: the circuit's 2026 text says it was recently restored so that visitors and cars can use it; the Automobile Club's commissioner called it crumbling in September 2025 and sought funds. (2025-26) *Show it old and worn, but whole.* [FIA-KIT-2026, GIORNO-2025-09; disputed]
- **landmarks-11** In 1955 two large towers with lit scoreboards went up either side of the main grandstand, and 14 steel signal turrets round the track, seven of them on the ring. By one account those had two levels on a concrete base. *The levels and base are from Fossati alone.* [MONZA-HISTORY, RCI, FOSSATI; firm]
- **landmarks-12** The map still has a Torre Nord and a Torre Sud left of the start straight, about 580 m apart (nodes 2396630508 and 2396630532). That they are the 1955 towers is our reading. [OSM, MONZA-HISTORY; inferred]
- **landmarks-13** The Serraglio dei Cervi, right of the track after the Serraglio kink, has a neo-Gothic gate by Luigi Canonica, finished in 1809: a pointed arch from the ground between two slender turrets. *The side is read from the map, way 193475026.* [WIKI-SERRAGLIO, OSM; single]
- **landmarks-14** Beside the Serraglio gate is the keepers' house: square, solid brick, hipped roof. House and barn are being restored as hospitality for 2027; the front was due to be done by the 2026 race. (July 2026) [WIKI-SERRAGLIO, GIORNO-2026-07, GIORNO-2025-10; single]
- **landmarks-15** An outdoor public swimming pool lies left of the start straight, behind the Piscina stand; the map draws it as 50 by 17 m (way 153772905). [RCI, OSM; firm]
- **landmarks-16** Two footbridges cross the back straight, about 675 m and 385 m before Curva Alboreto (ways 194458113, covered, in metal, and 194458112). Measured on the map. *Distances run to the start of the mapped corner.* [OSM; inferred]

## Land, water and planting

- **landscape-1** Monza Park was founded by decree on 14 September 1805 for Eugène de Beauharnais. It is one of Europe's largest walled parks, with 11 farmhouses, 3 mills and straight tree-lined avenues. [MONZA-PARK, WIKI-PARK; firm]
- **landscape-2** Park area: about 700 hectares by the circuit, 732 by Wikipedia. The original wall is about 14 km long. [MONZA-PARK, WIKI-PARK; disputed]
- **landscape-3** Typical trees are hornbeam, horse chestnut, tulip tree, planes, wild cherry and small-leaved lime, with hawthorn, cornelian cherry and spindle beneath. The Bosco Bello, in the north, is a remnant of old lowland forest. [WIKI-PARK; single]
- **landscape-4** A storm in July 2023 badly damaged the park's woods. Thousands of new trees are being planted with 3 million euros from the region. (2026) [FIA-KIT-2026; firm]

## Lighting

- **lighting-1** The start straight is mapped as unlit (way 19842206), and the race is run by day, at 15:00. No source describes floodlights along the lap. (2026) [OSM, MONZA-SPRINT; inferred]

## Who made it, and its history

- **history-1** Architect Alfredo Rosselli designed the 1922 circuit and Piero Puricelli's firm built it. Others credit the design to Puricelli. *The circuit and the heritage record name Rosselli.* [MONZA-HISTORY, HERITAGE, PIRELLI, RCI, FOSSATI; disputed]
- **history-2** Built from 15 May 1922 in 110 days by 3,500 workers and opened on 3 September 1922: a 5.5 km road course and a 4.5 km banked ring, 10 km together, crossing on two levels at the Serraglio. [MONZA-HISTORY, HERITAGE, FIA-KIT-2026; firm]
- **history-3** The first ring was demolished in the 1938 programme. The present banking is a new structure of 1955 by engineers Antonino Berti and Aldo Di Rienzo. [MONZA-HISTORY, RCI, FOSSATI, MOTORSPORT-1997; firm]
- **history-4** The Parabolica dates from 1955. It replaced two 90-degree bends of 60 m radius paved in porphyry cubes, used from 1948 to 1954. [MONZA-CIRCUIT, HERITAGE, MONZA-HISTORY; firm]
- **history-5** Formula 1 used the full 10 km course in 1955, 1956, 1960 and 1961 and never since. Sports cars raced on the banking until 1969, with fixed chicanes before each curve from 1966. [MONZA-HISTORY, RCI; firm]

## Changes, by year

- **changes-1** 1972: chicanes added on the start straight and at Ascari. 1974: Ascari rebuilt wider. 1976: a longer first chicane and a new one at Roggia, for a lap of 5,800 m. [MONZA-HISTORY, MONZA-CIRCUIT, RCI; firm]
- **changes-2** 1994-95: Curva Grande moved about 10 m inwards, Roggia about 50 m earlier, both Lesmos about 15 m inwards and tightened. The lap became 5,770 m. [MONZA-HISTORY, FIA-KIT-2026; firm]
- **changes-3** 2000: the first chicane changed from a left-right-left-right pair to the present right-left, and Roggia was lengthened by 10 m. The lap became 5,793 m. *The circuit's history calls the old one left-right-left; its track page says two lefts and two rights.* [MONZA-HISTORY, MONZA-CIRCUIT, FIA-KIT-2026; firm]
- **changes-4** 2009-10: a separate, shallower slip road was built at the first chicane for motorcycles, after a 2009 pile-up. Cars do not use it (mapped as way 38168756). [RCI, OSM; firm]
- **changes-5** 2024: a new underpass from Porta Vedano to the Parabolica, and three rebuilt wider: Santa Maria alle Selve and two under the back straight. Each has a raised path for walkers beside the road. (2024) [ACI-OPENING, ACI-2024, AUTOMOTO, MNL-2024, RCI; firm]
- **changes-6** No racing from the end of the 2026 season to July 2027, while the pit roof, media centre, race control, first-chicane stands and Serraglio are done. The 2027 Grand Prix will be the first with them. (December 2026) [ACI-2026, GIORNO-2026-06, RCI; firm]

## On race days only

- **raceday-1** The 2027 Italian Grand Prix is on 3-5 September: Sprint on Saturday at 12:30, Grand Prix on Sunday at 15:00. (2027) [MONZA-SPRINT, RCI; firm]
- **raceday-2** In 2026 there were four Straight Mode zones: start straight, Turns 3 to 4, 7 to 8 and 10 to 11. Overtake detection is just before Turn 11 and activation just after it. (2026) [F1-GUIDE; single]

## Not found

- Height of anything: main grandstand, pit building in metres, podium above the pit lane, timing towers, banking bridge and its clearance over the lap. Only storeys and the banking's 6.2 m rise were found.
- Kerb width, height, profile and exact colours at each corner. Only 'tricolour', 'flatter', and which corners were rebuilt in 2026.
- Width and exact place of the 2024 gravel strips, and the size of the Turn 5 asphalt of 2026.
- Track width corner by corner, cross slopes in per cent after 2024, and a surveyed height profile.
- Which side pole position is on, the surveyed places of the start and finish lines, and the start gantry's design.
- Today's pit lane width, pit wall height and garage door size.
- Type and height of barriers and fences at each corner (rail, tyres, TecPro) and their colours.
- Colours of stands, seats, roofs and pit building, and sponsor boards on the bridges.
- Sizes and clearances of the four underpasses, and the position of marshal posts and light panels.
- Shape and spacing of the ribs or pillars under the banking.
- Whether the 2026-27 works were on schedule in December 2026, and the look of the new first-chicane stands in dimensions.
- Who designed the 1938-39 main grandstand and the 2001-03 buildings.

## Found, not read

- Autosport, 'How the controversial kerb tweaks have really changed Monza' (2024), and its 2014 Parabolica article: refused automatic reading.
- Idealista, 'Nuove tribune per l'autodromo di Monza': refused automatic reading.
- HDmotori's 2024 article on the finished works: opened, but no article text could be read.
- The FIA media kit's maps are pictures; only its text was read.

## Sources

- **MONZA-CIRCUIT** Autodromo Nazionale Monza, "The layout of the Monza track", https://www.monzanet.it/en/circuit/ (read 2026-12-23; all rights reserved; facts only)
- **MONZA-HISTORY** Autodromo Nazionale Monza, "The history of the Monza racetrack", https://monzanet.it/en/history/ (read 2026-12-23; all rights reserved; facts only)
- **MONZA-RING** Autodromo Nazionale Monza, "The Monza flyover: route and history", https://www.monzanet.it/en/the-flyover-of-monza/ (read 2026-12-23; all rights reserved; facts only)
- **MONZA-ALBORETO** Autodromo Nazionale Monza, "Named after Michele Alboreto, the Parabolic curve", https://www.monzanet.it/en/?p=4323 (read 2026-12-23; all rights reserved; facts only)
- **MONZA-PARK** Autodromo Nazionale Monza, "Monza Park, the green heart of the circuit", https://www.monzanet.it/en/monza-park/ (read 2026-12-23; all rights reserved; facts only)
- **MONZA-SPRINT** Autodromo Nazionale Monza, "Formula 1: Sprint race on Saturday, September 4 2027", https://www.monzanet.it/en/formula-1-sprint-race-on-saturday-september-4-2027-at-1230-pm-the-grand-prix-will-start-at-300-pm/ (read 2026-12-23; all rights reserved; facts only)
- **MONZA-BROCHURE** Autodromo Nazionale Monza, "Monza Experience brochure, 2023", https://www.monzanet.it/wp-content/uploads/2023/05/2023_Brochure_Experience_Monza_compressed.pdf (read 2026-12-23; all rights reserved; facts only)
- **FIA-KIT-2026** FIA, "Media kit, 2026 Italian Grand Prix", https://www.fia.com/sites/default/files/media_kit_-_2026_italian_gp.pdf (read 2026-12-23; all rights reserved; facts only)
- **HERITAGE** Lombardia Beni Culturali (SIRBeC), "Autodromo di Monza - complesso, record MI100-04725", https://lombardiabeniculturali.it/architetture/schede-complete/MI100-04725 (read 2026-12-23; all rights reserved; facts only)
- **F1-2026** Formula 1, "Need to Know: 2026 Italian Grand Prix", https://formula1.com/en/latest/article/need-to-know-the-most-important-facts-stats-and-trivia-ahead-of-the-2026-italian-grand-prix.3R2slU8oSHdeOc5lidJDGy (read 2026-12-23; all rights reserved; facts only)
- **F1-GUIDE** Formula 1, "Circuit guide: Autodromo Nazionale Monza", https://www.formula1.com/en/latest/article/circuit-guide-everything-you-need-to-know-about-the-autodromo-nazionale-monza.51PKqBRlxNs0fzLWQzsnd0 (read 2026-12-23; all rights reserved; facts only)
- **F1-RACE** Formula 1, "Italian Grand Prix 2025, circuit page", https://www.formula1.com/en/racing/2025/italy (read 2026-12-23; all rights reserved; facts only)
- **RCI** RacingCircuits.info, "Monza", https://www.racingcircuits.info/europe/italy/monza.html (read 2026-12-23; all rights reserved; facts only)
- **ACI-2024** L'Automobile (Automobile Club d'Italia), "Monza rinasce più veloce che mai: riasfaltamento completato", https://www.lautomobile.aci.it/attualita/pista-monza-nuovo-asfalto/ (read 2026-12-23; all rights reserved; facts only)
- **ACI-OPENING** L'Automobile (Automobile Club d'Italia), "Autodromo di Monza, inaugurata la nuova pista", https://www.lautomobile.aci.it/attualita/autodromo-monza-inaugurata-nuova-pista/ (read 2026-12-23; all rights reserved; facts only)
- **ACI-2026** L'Automobile (Automobile Club d'Italia), "Al via la seconda fase dei lavori di ammodernamento", https://www.lautomobile.aci.it/attualita/autodromo-nazionale-monza-al-via-la-seconda-fase-dei-lavori-di-ammodernamento/ (read 2026-12-23; all rights reserved; facts only)
- **MIT-2024** Italian transport ministry (MIT), "Monza, via ai lavori per il circuito di Formula 1", https://mit.gov.it/node/19305 (read 2026-12-23; all rights reserved; facts only)
- **GIORNO-2023-12** Il Giorno, "Nuovo asfalto e sottopassi, ruspe in pista dall'8 gennaio", https://www.ilgiorno.it/monza-brianza/cronaca/parte-il-gran-premio-dei-lavori-nuovo-asfalto-e-sottopassi-ruspe-in-pista-dall8-gennaio-e9c5e0b8 (read 2026-12-23; all rights reserved; facts only)
- **GIORNO-2025-08** Il Giorno, "Il restyling da 77 milioni di euro", https://www.ilgiorno.it/monza-brianza/cronaca/il-restyling-da-77-milioni-5526dfb5 (read 2026-12-23; all rights reserved; facts only)
- **GIORNO-2025-09** Il Giorno, "Risorge l'Anello dell'Alta Velocità", https://www.ilgiorno.it/monza-brianza/cronaca/risorge-lanello-dellalta-velocita-un-e1c735de (read 2026-12-23; all rights reserved; facts only)
- **GIORNO-2025-10** Il Giorno, "Il masterplan del circuito", https://www.ilgiorno.it/monza-brianza/cronaca/il-masterplan-del-circuito-dalla-07190021 (read 2026-12-23; all rights reserved; facts only)
- **GIORNO-2026-02** Il Giorno, "Dalle nuove tribune alla terrazza vip, i 5 progetti", https://www.ilgiorno.it/monza-brianza/cronaca/autodromo-tribune-terrazza-vip-progetti-e9espxc5 (read 2026-12-23; all rights reserved; facts only)
- **GIORNO-2026-03** Il Giorno, "L'Autodromo del futuro: tre varianti urbanistiche", https://www.ilgiorno.it/monza-brianza/cronaca/lautodromo-del-futuro-tre-varianti-1f00bd5e (read 2026-12-23; all rights reserved; facts only)
- **GIORNO-2026-06** Il Giorno, "Dal Media Centre all'hospitality, scatta la fase 2", https://www.ilgiorno.it/monza-brianza/cronaca/la-rivoluzione-dellautodromo-dal-media-9158a015 (read 2026-12-23; all rights reserved; facts only)
- **GIORNO-2026-07** Il Giorno, "Dal Serraglio al debutto di Casa Monza", https://www.ilgiorno.it/monza-brianza/cronaca/il-tempio-della-velocita-si-0f5a3832 (read 2026-12-23; all rights reserved; facts only)
- **GIORNO-2026-09** Il Giorno, "Gli ultimi ritocchi all'Autodromo", https://www.ilgiorno.it/monza-brianza/cronaca/gran-premio-formula-uno-ubvkml3l (read 2026-12-23; all rights reserved; facts only)
- **QN-2025** Quotidiano Nazionale, "Una festa per gli occhi", https://www.quotidiano.net/speciali/sport/una-festa-per-gli-occhi-7a9ec649 (read 2026-12-23; all rights reserved; facts only)
- **FORTUNE** Fortune Italia, "2027 back to the future", https://www.fortuneita.com/2026/09/08/2027-back-to-the-future/ (read 2026-12-23; all rights reserved; facts only)
- **AUTOMOTO** Automoto.it, "Proseguono i lavori all'Autodromo di Monza", https://www.automoto.it/formula1/f1-proseguono-i-lavori-all-autodromo-di-monza-in-vista-del-gp-d-italia-2024.html (read 2026-12-23; all rights reserved; facts only)
- **MNL-2024** MotoriNoLimits, "Dopo i lavori, riapre ufficialmente l'Autodromo di Monza", https://motorinolimits.com/2024/08/05/dopo-i-lavori-riapre-ufficialmente-lautodromo-di-monza (read 2026-12-23; all rights reserved; facts only)
- **SKY-2024** Sky Sport Italia, "Il circuito di Monza in bici: tutte le novità", https://sport.sky.it/formula-1/2024/08/02/f1-monza-novita-pista-vanzini-video (read 2026-12-23; all rights reserved; facts only)
- **RACE-2024** The Race, "The unusual problem F1 drivers have with Monza track changes", https://www.the-race.com/formula-1/unusual-problem-f1-drivers-monza-track-changes/ (read 2026-12-23; all rights reserved; facts only)
- **MSW-2014** Motorsport Week, "FIA defends changes to Parabolica run-off", https://www.motorsportweek.com/2014/09/01/9286 (read 2026-12-23; all rights reserved; facts only)
- **MOTORSPORT-1997** Motor Sport Magazine, "The white elephant that was Italy's answer to Indianapolis", https://www.motorsportmagazine.com/archive/page/january-1997/52 (read 2026-12-23; all rights reserved; facts only)
- **FOSSATI** modelfoxbrianza.it (G. Fossati), "Curve sopraelevate: la storia", http://www.modelfoxbrianza.it/Sopraelevata.htm (read 2026-12-23; all rights reserved; facts only)
- **PIRELLI** Pirelli, "Monza racetrack, the temple of speed", https://pirelli.com/global/en-ww/race/monza-racetrack-the-temple-of-speed (read 2026-12-23; all rights reserved; facts only)
- **WIKI-IT** Wikipedia (Italian), "Autodromo nazionale di Monza", https://it.wikipedia.org/wiki/Autodromo_nazionale_di_Monza (read 2026-12-23; CC BY-SA 4.0)
- **WIKI-EN** Wikipedia (English), "Monza Circuit", https://en.wikipedia.org/wiki/Monza_Circuit (read 2026-12-23; CC BY-SA 4.0)
- **WIKI-PARK** Wikipedia (Italian), "Parco di Monza", https://it.wikipedia.org/wiki/Parco_di_Monza (read 2026-12-23; CC BY-SA 4.0)
- **WIKI-SERRAGLIO** Wikipedia (Italian), "Serraglio dei Cervi", https://it.wikipedia.org/wiki/Serraglio_dei_Cervi (read 2026-12-23; CC BY-SA 4.0)
- **OSM** © OpenStreetMap contributors, "OpenStreetMap map data around Monza", https://www.openstreetmap.org/ (data fetched 2026-12-12; ODbL 1.0)
- **TERRAIN** Terrain: Tilezen joerd sources via AWS Open Data, "Terrain heights around Monza, 30 m source", https://registry.opendata.aws/terrain-tiles/ (data fetched 2026-12-12; per contributing source)
