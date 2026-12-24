# Mercedes

> Craft with Claude · © 2026 Nathan Verrill · [github.com/nathanverrill/craft-with-claude](https://github.com/nathanverrill/craft-with-claude) · MIT License · Not affiliated with, endorsed by or supported by Anthropic, Microsoft or Mojang.

What the `mercedes` reference agent (plugin `f1-grid`) is built on: 61 facts (46 firm, 13 single, 2 disputed, 0 inferred), as of December 2026. Not affiliated with or endorsed by Mercedes, its owners, the FIA or Formula 1.

Written from `plugins/f1-grid/data/mercedes.json` by `ref.py render`. Edit that file, not this page.

The works Mercedes team, champion of 2026 in both titles, with cars from Brackley and engines from Brixworth. It won by preparing the new energy rules early and arriving at the weight limit, then lost most of its lead when a big October update narrowed the car's window. Two home-grown drivers are free to race. Toto Wolff leads; James Allison is responsible for the car.

## Who

- **identity-1** Full name Mercedes-AMG PETRONAS Formula One Team: a works team with its cars made in Brackley and its power units in Brixworth, both in England. The 2026 car is the W17. [F1-TEAM, TEAM-BRACKLEY, TEAM-BRIXWORTH, TEAM-CAR; firm]
- **identity-2** World champions in both titles in 2026. It is the ninth constructors' title, level with Williams, and the first since 2021. [TEAM-TITLES, F1-TEAM, F1-ORDER; firm]
- **identity-3** Mercedes-Benz, INEOS and Toto Wolff each hold an equal share. George Kurtz of CrowdStrike bought a small part of Wolff's holding in 2025. [TEAM-WOLFF, TEAM-PARTNERS; firm]

## People and who does what

- **people-1** Toto Wolff is Team Principal and CEO, in the team since 2013. Bradley Lord is his Deputy Team Principal and also leads communications and the young driver programme. [TEAM-PEOPLE, TEAM-WOLFF, TEAM-LORD; firm]
- **people-2** James Allison is Technical Director, his second time in the job: from 2017, then again from April 2023 after a spell as Chief Technical Officer. [TEAM-ALLISON, TEAM-PEOPLE; firm]
- **people-3** Rob Thomas became Managing Director in 2026, after years as Chief Operating Officer. He chairs the management committee. [TEAM-THOMAS, TEAM-PEOPLE; firm]
- **people-4** Hywel Thomas is Managing Director of the engine company, Mercedes-AMG High Performance Powertrains. Do not mix him up with Rob Thomas. [TEAM-CAR, BTG-HPP at 5:05; firm]
- **people-5** Andrew Shovlin is trackside engineering director. Simone Resta is deputy technical director. Riccardo Musconi heads virtual world simulation. [RACE-EARLY, F1-ROOKIE; firm]
- **people-6** Anthony Davidson works for the team in the simulator and hosts its radio show. Fred Vesti is third driver: first practice sessions and the young driver test. [RADIO-13 at 0:51, TEAM-TEST, F1-TEAM; firm]

## How they work and design

- **approach-1** Wolff says they did not change the people after the failure of 2022. They regrouped, lost few, brought some back, and kept the core. [RADIO-13 at 5:49; firm]
- **approach-2** In a factory meeting about two thirds of the room had never won a title before 2026, by Wolff's account. [RADIO-13 at 4:17; firm]
- **approach-3** The two drivers may race each other, also for the title. Wolff wants titles won without constant team orders, and steps in only when the cars are at risk. [RADIO-13 at 12:30, TEAM-QATAR; firm]
- **approach-4** Only the race engineers talk to the drivers; Wolff, Shovlin and Allison pass messages through them. In Qatar 2026 Wolff broke that rule to stop a fight for the lead. [RADIO-13 at 13:57; firm]
- **approach-5** Allison describes how a complaint becomes a design aim: what set-up and steering wheel cannot cure, track after track, shows what the car is and what to change in it. [RADIO-12 at 22:33; firm]
- **approach-6** Brackley and Brixworth share one aim, says Wolff. Each has given up something of its own to help the other half of the car. [RADIO-13 at 26:06; firm]
- **approach-7** They distrust their own good results. After winning Qatar easily, Wolff's first question was why, so that it could be repeated. [TEAM-QATAR, RACE-MACARENA; firm]

## The car

- **car-1** Allison's reasons for the fast start in 2026: better preparation, a better grip on energy management, and probably the only car already at the minimum weight. [RADIO-12 at 36:34; firm]
- **car-2** The 2026 rules it was drawn for: wheelbase 200 mm shorter, 100 mm narrower, about 30 kg lighter, and wings that move front and rear. [TEAM-CAR; firm]
- **car-3** Mark Hughes gives the W17 great traction, competitive downforce and a decent balance window. Ferrari had more downforce, he says, but a weaker engine. [MS-HUGHES; single]
- **car-4** The main update came at Sepang in October 2026, with a new front wing following in the United States. It added downforce and made the car harder to drive. [RADIO-12 at 37:45, PF-SPEC; firm]
- **car-5** Allison had expected that update to give a comfortable two tenths over the rivals. It lost time in places nobody foresaw, and they were caught. [RADIO-12 at 37:45; firm]
- **car-6** Its best ground is smooth asphalt with many fast corners and little braking and turning together: Qatar. Slow corners were the weakness all year, in Wolff's words. [RACE-MACARENA, TEAM-PREVIEW; firm]
- **car-7** In Abu Dhabi the cars were split to test an idea from the wind tunnel: Russell had the full new package, Antonelli the new floor with the older sidepods and engine cover. [F1-GOTAWAY, RACE-MACARENA, PF-SPEC; firm]
- **car-8** The rotating "Macarena" rear wing ran only in Abu Dhabi's first practice, with Vesti. Allison says they had expected a ban, and calls it a prototype for 2027. [RACE-WING, RACE-MACARENA; single]
- **car-9** For Monaco, where the moving wings were not used, they filled the space of the rear wing's actuator with stacks of small wings. A guest on F1 TV put the gain at 30 to 35 kg at top speed. [TECH at 10:35; single]
- **car-10** F1 TV's review counts Mercedes, with McLaren, among the teams that never settled on one sidepod shape in 2026. [TECH at 21:58; single]

## Power unit and suppliers

- **power-1** The 2026 power unit has no MGU-H, and its MGU-K gives 350 kW where the old one gave 120. It runs on sustainable fuel from PETRONAS. [TEAM-CAR; firm]
- **power-2** Four teams use it: Mercedes, McLaren, Williams and Alpine. Hywel Thomas says the customers' units are identical. [BTG-HPP at 5:05, PF-V8; firm]
- **power-3** Wolff says they will supply fewer teams in the next cycle. For Melbourne they had to build 16 engines, which fixes the design early. [BTG-HPP at 33:37; firm]
- **power-4** They ran the whole car with its engine on a dyno before the season. Wolff thinks that is why they arrived at the first race better calibrated than the rest. [RADIO-13 at 24:21; firm]
- **power-5** The compression ratio: rivals said the engine met the 16:1 limit when cold and went above it when hot. It was legal under the test then used. [RACE-HOTTEST, RACE-AUDI, WIKI-W17; single]
- **power-6** What that was worth is disputed. Mercedes says 1 to 2 bhp; rivals said up to 13; Audi's Mattia Binotto says about 5 kW, or 0.15 seconds a lap. [RACE-AUDI, RACE-HOTTEST; disputed]
- **power-7** From June 2026 the ratio is checked hot, at 130 degrees, as well as cold, and from 2027 only hot. The team had said the new check would change nothing for it. [RACE-HOTTEST, RACE-AUDI; single]

## Race operations

- **operations-1** Starts were a weakness early in 2026. Antonelli says the team had a bad record at them when he faced a second standing start in Monaco. [BTG at 11:08; firm]
- **operations-2** Abu Dhabi 2026: they stopped Antonelli early to cover Verstappen, held him for Hadjar's car in the pit lane, and lost the lead. Lord says one stop looked better afterwards. [F1-GOTAWAY, WINDSOR at 25:02; firm]
- **operations-3** Qatar 2026: three seconds was the limit they set themselves to pull debris out of Russell's floor at his last stop. It would not come out. [RACE-DAMAGE, TEAM-QATAR; firm]
- **operations-4** In Monaco the team cost Russell a drive-through penalty, on top of his own time penalty. He finished 12th. [WIKI-RUSSELL; single]
- **operations-5** They changed the energy software after Las Vegas, where Antonelli's tactical lift had set off heavy harvesting and left him without battery on the straight. [RACE-OVER; single]
- **operations-6** About 8% of the people travel to races, says Allison. The rest work from the factory. [RADIO-12 at 3:34; firm]

## Factory and tools

- **base-1** Brackley has the wind tunnel, dynos and a driver-in-the-loop simulator on 60,000 square metres, about 70 miles north-west of London. [TEAM-BRACKLEY; firm]
- **base-2** How many people: the site pages say over 950 in Brackley and over 700 in Brixworth. Allison says about 2,000 in all, Wolff said 2,500 in late 2025. [TEAM-BRACKLEY, TEAM-BRIXWORTH, RADIO-12 at 3:34, BTG-HPP at 8:16; disputed]
- **base-3** Brixworth grew out of Ilmor, founded in 1984, and has made every Mercedes Formula 1 engine since 1995. The site covers 75,000 square metres. [TEAM-BRIXWORTH; firm]
- **base-4** The simulator works during race weekends as well. At Monaco in 2026 it turned a slow Friday car into the pole car overnight, by Antonelli's account. [BTG at 10:12; firm]

## Colours and livery

- **livery-1** Silver and black, with zebra stripes on the sidepods that form the AMG letters, and Microsoft on the airbox where the 2025 car had red INEOS. [WIKI-W17; single]
- **livery-2** At Sepang in 2026 PETRONAS blue took the place of silver for one race, for the title sponsor's home country. [WIKI-W17; single]
- **livery-3** PETRONAS has been title and technical partner since 2010. Microsoft and CrowdStrike are among the partners, and adidas makes the team clothing. [TEAM-PARTNERS, TEAM-RUSSELL; firm]

## Drivers

- **drivers-1** George Russell, 63, and Kimi Antonelli, 12. Both came through the team's own junior programme, and both are named for 2027. [RADIO-12 at 26:56, F1-NUMBERS, WIKI-RUSSELL; firm]
- **drivers-2** Peter Bonnington is Antonelli's race engineer, as he was Hamilton's, and is also head of race engineering. [BTG at 22:24, RACE-MEXICO, WIKI-BONO; firm]
- **drivers-3** The two want different things from one car: Antonelli makes his time on the way in, Russell on the way out. An unstable or narrow car hurts Russell first. [RADIO-12 at 31:09, RACE-RUBBISH; firm]

## The 2026 season

- **season-1** 2026 in figures: 736 points, 13 wins in 23 races, 13 poles, 27 podiums, four sprint wins. Antonelli won ten, Russell three. [F1-TEAM, F1-ORDER, F1-ANTONELLI; firm]
- **season-2** They won the first six races, sealed the drivers' title in Mexico and the constructors' in São Paulo. [PF-2027, TEAM-PREVIEW-LV, TEAM-TITLES; firm]
- **season-3** The lead shrank: before Qatar they had won one of the last six races, while Red Bull with Verstappen came up. [RACE-EARLY, PF-2027, F1-ORDER; firm]
- **season-4** Qatar was the fourth one-two of the year and the first since Monza. [TEAM-QATAR; firm]

## History

- **history-1** The modern team began in 2010, when Mercedes returned with its own works team in Brackley. It won eight constructors' titles in a row, 2014 to 2021. [TEAM-BRACKLEY, F1-TEAM, TEAM-TITLES; firm]
- **history-2** From 2022 to 2025 the ground-effect cars never worked as they hoped. Those years brought wins but no title. [TEAM-TITLES, MS-HUGHES; firm]

## 2027 and after

- **next-1** For 2027 the engine gives a larger share of the power, 58 to 42 against electric, and Lord warns against assuming the order of 2026 will carry over. [PF-2027, AS-THEORY; firm]
- **next-2** Allison expects the 2027 rules to take away more than a bit of downforce. Curing the behaviour of the last update is his stated winter task. [RADIO-12 at 38:48; firm]
- **next-3** Davidson has driven the 2027 engine rules in the simulator and likes them: the car keeps accelerating to the braking zone, and feels more like traditional driving. [RADIO-13 at 27:07; firm]

## Criticism and other views

- **views-1** Gary Anderson's criticism: updates came slowly, and when they came they put the car on a knife-edge, so Mercedes stood still while others moved. [RACE-GARY; single]
- **views-2** RaceFans reads the same slowness as a choice: with such a lead they could save budget and look ahead to 2027. [RF-RANK; single]
- **views-3** Peter Windsor calls the Abu Dhabi strategy a big mistake: with the better car they should have made one stop and not reacted to Verstappen. [WINDSOR at 25:02; single]

## Not found

- Russell's race engineer and the sporting director in late 2026: Wikipedia lists names among the staff without a role, and no readable page of the team gives them.
- Pit stop times: Formula1.com's fastest pit stop pages did not open, so there is no average or best for 2026.
- The chief aerodynamicist, the car design director and the head of strategy from a source better than Wikipedia.
- One official figure for the number of staff.
- The real reason for the slow-corner weakness after Sepang: the team only says it has a theory from the wind tunnel.

## Found, not read

- mercedes-amg.com page on the W17: access denied.
- The team's launch article of January 2026 and Formula1.com's fastest pit stop pages: not found.
- A search would have been needed for pit stop figures, Russell's race engineer and the current department heads; the shared search limit was used up after three searches for the three Mercedes subjects.

## Sources

- **BTG** FORMULA 1 (YouTube), "Kimi Antonelli: 'Winning Is The Best Feeling', F1 Beyond The Grid Podcast", https://www.youtube.com/watch?v=qh_ThKx5EZE (captions read 2026-12-23; © the video's maker; ideas and times only)
- **RADIO-12** Mercedes-AMG PETRONAS F1 Team (YouTube), "The Making of World Champions, Nu Silver Arrows Radio Show, episode 12", https://www.youtube.com/watch?v=nxq-aSJgAGw (captions read 2026-12-23; © the video's maker; ideas and times only)
- **RADIO-13** Mercedes-AMG PETRONAS F1 Team (YouTube), "Toto Wolff: A Season to Remember, Nu Silver Arrows Radio Show, Episode 13", https://www.youtube.com/watch?v=ahhF9a9qmNQ (captions read 2026-12-23; © the video's maker; ideas and times only)
- **BTG-HPP** FORMULA 1 (YouTube), "Toto Wolff & Hywel Thomas: Racing Towards 2026 | F1 Beyond The Grid Podcast", https://www.youtube.com/watch?v=FcgIbAWdp5c (captions read 2026-12-23; © the video's maker; ideas and times only)
- **TECH** FORMULA 1 (YouTube), "The BIGGEST Technical Updates Of The 2026 Season! | F1 TV Tech Talk", https://www.youtube.com/watch?v=hhaY9jBFkWI (captions read 2026-12-23; © the video's maker; ideas and times only)
- **WINDSOR** Peter Windsor (YouTube), "2026 F1 Abu Dhabi GP - full analysis with Peter Windsor", https://www.youtube.com/watch?v=A4IQ_Loarq4 (captions read 2026-12-23; © the video's maker; ideas and times only)
- **RACE-RUBBISH** The Race, "The brutal Mercedes contrasts behind Russell's 'rubbish' pace", https://www.the-race.com/formula-1/the-brutal-mercedes-contrasts-behind-russells-rubbish-pace/ (read 2026-12-23; all rights reserved; facts only)
- **RACE-AUDI** The Race, "Audi to exploit F1's forgotten tech trick for 2027", https://www.the-race.com/formula-1/audi-to-exploit-f1-forgotten-tech-trick-for-2027/ (read 2026-12-23; all rights reserved; facts only)
- **RACE-HOTTEST** The Race, "F1 moves to ban engine tricks and brings new test forward", https://www.the-race.com/formula-1/f1-2026-engine-rule-tightening-to-happen-six-races-earlier/ (read 2026-12-23; all rights reserved; facts only)
- **RACE-WING** The Race, "Gary Anderson's verdict on Mercedes flip-flop wing", https://www.the-race.com/formula-1/mercedes-revolving-rear-wing-f1-gary-anderson-verdict/ (read 2026-12-23; all rights reserved; facts only)
- **RACE-MACARENA** The Race, "Mercedes to debut 'Macarena' wing in Abu Dhabi", https://www.the-race.com/formula-1/mercedes-to-debut-macarena-wing-in-abu-dhabi-as-part-of-2027-experiment/ (read 2026-12-23; all rights reserved; facts only)
- **RACE-DAMAGE** The Race, "What Qatar damage cost Russell and Verstappen", https://www.the-race.com/formula-1/what-qatar-damage-cost-russell-and-verstappen/ (read 2026-12-23; all rights reserved; facts only)
- **RACE-OVER** The Race, "'I was overconfident' - Antonelli battling post-title hangover", https://www.the-race.com/formula-1/i-was-overconfident-antonelli-battling-post-title-hangover/ (read 2026-12-23; all rights reserved; facts only)
- **RACE-EARLY** The Race, "Mercedes' early advantage is even scarier than it looks", https://www.the-race.com/formula-1/mercedes-early-qatar-advantage-is-even-scarier-than-it-looks/ (read 2026-12-23; all rights reserved; facts only)
- **RACE-GARY** The Race, "Gary Anderson's team-by-team F1 2026 review", https://www.the-race.com/formula-1/gary-andersons-team-by-team-f1-2026-review/ (read 2026-12-23; all rights reserved; facts only)
- **RACE-MEXICO** The Race, "Two ways Antonelli is unexpectedly struggling in Mexico", https://www.the-race.com/formula-1/two-ways-antonelli-is-unexpectedly-struggling-in-mexico/ (read 2026-12-23; all rights reserved; facts only)
- **AS-THEORY** Autosport, "Russell's theory on his big hope for F1 2027 – and Antonelli's reply", https://www.autosport.com/f1/news/russells-theory-on-his-big-hope-for-f1-2027-and-antonellis-reply/10858274/ (read 2026-12-23; all rights reserved; facts only)
- **PF-SPEC** PlanetF1, "Mercedes reveals significant reason for Abu Dhabi GP spec shift", https://www.planetf1.com/news/mercedes-significant-reason-abu-dhabi-gp-spec-shift (read 2026-12-23; all rights reserved; facts only)
- **PF-2027** PlanetF1, "Why Mercedes’ title-winning advantage could vanish under F1 2027 rules", https://www.planetf1.com/news/mercedes-f1-2027-advantage-rules (read 2026-12-23; all rights reserved; facts only)
- **MS-HUGHES** Motor Sport Magazine, "'Nobody expected this!' How Kimi Antonelli ruthlessly conquered F1 in 2026", https://www.motorsportmagazine.com/archive/article/january-2027/48/antonellis-feel-for-the-2026-mercedes-gave-him-an-edge-over-russell/ (read 2026-12-23; all rights reserved; facts only)
- **F1-TEAM** Formula1.com, "Mercedes – F1 Racing Team – Russell, Antonelli", https://www.formula1.com/en/teams/mercedes (read 2026-12-23; all rights reserved; facts only)
- **F1-ANTONELLI** Formula1.com, "Kimi Antonelli - F1 Driver for Mercedes", https://www.formula1.com/en/drivers/kimi-antonelli (read 2026-12-23; all rights reserved; facts only)
- **F1-ROOKIE** Formula1.com, "How Antonelli turned rookie tears into an F1 world title – and what his success means to Italy", https://www.formula1.com/en/latest/article/how-antonelli-turned-rookie-tears-into-an-f1-world-title-and-what-his-success-means-to-italy.aOqbneq3JQei9dTG7xXDH (read 2026-12-23; all rights reserved; facts only)
- **F1-NUMBERS** Formula1.com, "Why each F1 driver chose their racing number", https://www.formula1.com/en/latest/article/why-each-f1-driver-chose-their-racing-number.7msNT4IyCBFVPHE8VnTRj2 (read 2026-12-23; all rights reserved; facts only)
- **F1-GOTAWAY** Formula1.com, "'One that got away' – Mercedes reflect on missing out on victory in 2026 Formula 1 Abu Dhabi Grand Prix", https://www.formula1.com/en/latest/article/one-that-got-away-mercedes-reflect-on-missing-out-on-victory-in-abu-dhabi-grand-prix.MFcIS1ua9SmysbrD63h5W (read 2026-12-23; all rights reserved; facts only)
- **TEAM-PEOPLE** Mercedes-AMG PETRONAS F1 Team, "The Mercedes-AMG PETRONAS F1 Team", https://www.mercedesamgf1.com/team (read 2026-12-23; all rights reserved; facts only)
- **TEAM-QATAR** Mercedes-AMG PETRONAS F1 Team, "2026 Qatar Grand Prix - Race Report: One-Two Finish Completes Dominant Weekend in Qatar", https://www.mercedesamgf1.com/reports/race-report-one-two-finish-completes-dominant-weekend-in-qatar (read 2026-12-23; all rights reserved; facts only)
- **TEAM-TEST** Mercedes-AMG PETRONAS F1 Team, "Curtain Comes Down on 2026 Season as Post-Season Test Concludes in Abu Dhabi", https://www.mercedesamgf1.com/news/curtain-comes-down-on-2026-season-as-post-season-test-concludes-in-abu-dhabi (read 2026-12-23; all rights reserved; facts only)
- **TEAM-CAR** Mercedes-AMG PETRONAS F1 Team, "Explore the Mercedes-AMG F1 W17", https://www.mercedesamgf1.com/car/2026 (read 2026-12-23; all rights reserved; facts only)
- **TEAM-RUSSELL** Mercedes-AMG PETRONAS F1 Team, "George Russell - Driver", https://www.mercedesamgf1.com/drivers/driver/george-russell (read 2026-12-23; all rights reserved; facts only)
- **TEAM-PARTNERS** Mercedes-AMG PETRONAS F1 Team, "Our Partners", https://www.mercedesamgf1.com/partners (read 2026-12-23; all rights reserved; facts only)
- **TEAM-TITLES** Mercedes-AMG PETRONAS F1 Team, "Mercedes-AMG PETRONAS F1 Team Celebrates World Championships at Brackley and Brixworth", https://www.mercedesamgf1.com/news/team-celebrates-world-championships-at-brackley-and-brixworth (read 2026-12-23; all rights reserved; facts only)
- **TEAM-PREVIEW** Mercedes-AMG PETRONAS F1 Team, "Still More To Learn - Toto's Abu Dhabi GP Preview", https://www.mercedesamgf1.com/news/still-more-to-learn-totos-abu-dhabi-gp-preview (read 2026-12-23; all rights reserved; facts only)
- **TEAM-BRACKLEY** Mercedes-AMG PETRONAS F1 Team, "Brackley Headquarters", https://www.mercedesamgf1.com/team/location/brackley (read 2026-12-23; all rights reserved; facts only)
- **TEAM-BRIXWORTH** Mercedes-AMG PETRONAS F1 Team, "Brixworth Headquarters", https://www.mercedesamgf1.com/team/location/brixworth (read 2026-12-23; all rights reserved; facts only)
- **TEAM-ALLISON** Mercedes-AMG PETRONAS F1 Team, "James Allison", https://www.mercedesamgf1.com/team/person/james-allison (read 2026-12-23; all rights reserved; facts only)
- **TEAM-LORD** Mercedes-AMG PETRONAS F1 Team, "Bradley Lord", https://www.mercedesamgf1.com/team/person/bradley-lord (read 2026-12-23; all rights reserved; facts only)
- **TEAM-THOMAS** Mercedes-AMG PETRONAS F1 Team, "Rob Thomas", https://www.mercedesamgf1.com/team/person/rob-thomas (read 2026-12-23; all rights reserved; facts only)
- **TEAM-WOLFF** Mercedes-AMG PETRONAS F1 Team, "Toto Wolff - Management Team", https://www.mercedesamgf1.com/team/person/toto-wolff (read 2026-12-23; all rights reserved; facts only)
- **RF-RANK** RaceFans, "The Formula 1 cars of 2026 ranked from slowest to fastest – RaceFans", https://www.racefans.net/2026/12/23/the-formula-1-cars-of-2026-ranked-from-slowest-to-fastest/ (read 2026-12-23; all rights reserved; facts only)
- **PF-V8** PlanetF1, "McLaren F1 V8 boost as Mercedes responds to Zak Brown comment", https://www.planetf1.com/news/mclaren-mercedes-f1-v8-bradley-lord (read 2026-12-23; all rights reserved; facts only)
- **F1-ORDER** Formula1.com, "IN NUMBERS: How the pecking order changed throughout 2026", https://www.formula1.com/en/latest/article/in-numbers-how-the-pecking-order-changed-throughout-2026.4fnxM1Val3mqI2T9sOUMDf (read 2026-12-23; all rights reserved; facts only)
- **TEAM-PREVIEW-LV** Mercedes-AMG PETRONAS F1 Team, "The Final Races Give Us More Opportunities to Learn and Improve - Toto’s Las Vegas GP Preview", https://www.mercedesamgf1.com/news/the-final-races-give-us-more-opportunities-to-learn-and-improve-totos-las-vegas-gp-preview (read 2026-12-23; all rights reserved; facts only)
- **WIKI-BONO** Wikipedia, "Peter Bonnington", https://en.wikipedia.org/wiki/Peter_Bonnington (read 2026-12-23; CC BY-SA 4.0)
- **WIKI-RUSSELL** Wikipedia, "George Russell (racing driver)", https://en.wikipedia.org/wiki/George_Russell_(racing_driver) (read 2026-12-23; CC BY-SA 4.0)
- **WIKI-W17** Wikipedia, "Mercedes W17", https://en.wikipedia.org/wiki/Mercedes_W17 (read 2026-12-23; CC BY-SA 4.0)
