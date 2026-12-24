# What stands beside the track: research

> Craft with Claude · © 2026 Nathan Verrill · [github.com/nathanverrill/craft-with-claude](https://github.com/nathanverrill/craft-with-claude) · MIT License · Not affiliated with, endorsed by or supported by Anthropic, Microsoft or Mojang.

What the `trackside` agent and its skills (`trackside-surface`,
`trackside-barriers`, `trackside-equipment`, `trackside-identify`) are built on.
A body of knowledge, not a person. All sources read 23 December 2026. Not
affiliated with the FIA, the FIM, any maker or any circuit.

## How firm it is

- **Strongest:** FIA and FIM rule texts and drawing standards, read in full text,
  and race directors' notes, read directly. They say what is asked for and what
  was changed.
- **Good:** the TecPro maker's booklet of 2011, with its drawings. Newer block
  versions were approved in 2018; whether the sizes changed was not found.
- **Weaker:** SAFER sizes and the guardrail profile came only from text shown by a
  search; Whiting's kerb figures, post spacing and resin gravel came from press
  pages read through a page reader. Marked below.
- **Own work:** the recognition clues and the "when no document says" table in
  `trackside-identify` are our reading. One aerial trial was done. No onboard or
  TV clue was tested.

## The trial

Open Austrian aerial photograph (basemap.at, "bmaporthofoto30cm", zoom 19, 0.203 m
a pixel at that latitude), last two corners of the Red Bull Ring. Two known sizes:

| Thing | Known | Measured |
| --- | --- | --- |
| Grid boxes in one column | 16 m (8 m a car, two columns) [O 7.7] | 15.8 m and 16.0 m |
| Kerb at the exit of T10 | 2.0 m [RBR], plus the white line | about 2.6 m, half-brightness edges at three places |
| Gravel strip, T9 and T10 exits | 2.5 m from June 2024 [AUT24] | not there: green painted verge |

Learned: long distances are good to about 2%; a narrow bright strip came out
about 0.4 m, two pixels, too wide. One pair of paint colours was 4.9 m long,
though FIM kerb pieces are 0.8 m. The layer gives no flight date for the picture,
so the missing strip shows either an older picture or a strip taken out.

## Findings that surprised

- The FIA's published plans name kerbs by type 1 to 4, unchanged from 2012 to
  2024, while a circuit's own plan already uses a type 5.
- The 80 cm by 12 cm kerb (type 4) is the back one; the kerb in front is 5 cm high.
- A kerb narrower than a car, then gravel, is the present aim. White lines are
  painted **on** the kerb to get there.
- The published edge line is a minimum of 10 cm, not a set width.
- 3.5 m fence height is from the ground and includes the leaning top.
- Artificial grass and sausage kerbs are being taken out; rail is giving way to
  wall and fence.

## Not found

- FIA's internal guide for circuit construction, with kerb, rail and wall drawings.
  It is given on request [3501 3.3, 3.4]. So: guardrail post spacing and exact
  height, wall thickness, FIA gravel depth and stone, exact kerb sections and
  widths by type.
- TEC4++ layout; size and weight of fence blocks; light panel sizes; distance
  board sizes; crane and recovery positions.
- Mesh opening of debris fences. The fence maker's site refused to be read.
- A rule on kerb colours.
- Date each kerb type came in.

## Sources

FIA and FIM documents:

- **DRAW24** "List of Requirements for the Circuit Drawing", release 5, 2024. https://www.fia.com/sites/default/files/list_of_requirements_for_the_circuit_drawing_2024.pdf
- **DRAW12** The same, 18 December 2012. https://www.fia.com/sites/default/files/regulation/file/List%20of%20Requirements%20for%20the%20Circuit%20Drawing%20-%20published%20on%2018.12.2012_0.pdf
- **O** Appendix O to the International Sporting Code, 2026, published 3 November 2026. https://www.fia.com/system/files/documents/appendix_o_2026_published_03112026_3.pdf
- **H** Appendix H, 2026, published 19 October 2026. https://www.fia.com/system/files/documents/appendix_h_2026_published_19102026.pdf
- **3501** FIA Standard 3501-2017, safety barriers. https://www.fia.com/file/69427/download
- **TL71** FIA Technical List 71, approved safety barriers, 9 August 2018. https://www.fia.com/sites/default/files/technical_list_ndeg71_-_safety_barriers_homologated_manufacturers_1.pdf
- **3502** FIA Standard 3502-2018, debris fences. https://www.fia.com/sites/default/files/fia_standard_3502-2018_debris_fences.pdf
- **3504** FIA Standard 3504-2019, light panels. https://www.fia.com/sites/default/files/fia_standard_3504-2019_light_panels_en_v2.pdf
- **8861** FIA Standard 8861-2000, inserts for tyre barriers. https://www.fia.com/sites/default/files/regulation/file/8_FIA_Stand_8861_2000_tyre_barrier.pdf
- **B41** FIA Safety Bulletin 41, tyre barriers. https://autourheilu.fi/site/assets/files/49408/fia_safety_bulletin_41.pdf
- **GRASS11** FIA guidelines on artificial grass, draft, 2011. https://www.fia.com/sites/default/files/regulation/file/Guidelines_Artif%20Grass_DRAFT_2011.pdf
- **TIME** FIA timing system guidelines, version 2. https://www.fia.com/sites/default/files/fia_timing_system_guidelines_v2.pdf
- **FIM** FIM Standards for Circuits 2024 (motorcycles), update of 27 December 2023. https://www.motorsport-total.com/styles/mst/reglement/motorrad/FIM_Standards_for_Circuits_2024.pdf
- **RBR** FIA, interview with race director Niels Wittich on the Red Bull Ring, June 2024. https://www.fia.com/news/f1-ringing-changes-how-fia-finding-limit-red-bull-ring-thanks-key-circuit-updates
- **GOLD** FIA, "Gold Standards". https://www.fia.com/news/auto-gold-standards
- **DSG26** 2026 F1 driving standards guidelines, copy held by a news site. https://www.autoracing1.com/wp-content/uploads/pdfs/2026/2026_f1_driving_standards_guidelines.pdf
- **HOM** FIA video on circuit homologation, street circuits from 4:47. https://www.youtube.com/watch?v=YjeBisJDhNQ

Race director's notes, FIA. 2019 to 2024 are at
`https://www.fia.com/sites/default/files/decision-document/` and later ones at
`https://www.fia.com/system/files/decision-document/`:

- 2019 Russia **RUS19**, Mexico **MEX19**, United States **USA19**; 2023 Saudi
  Arabia **SAU23**; 2024 China **CHN24**, Miami **MIA24**, Canada **CAN24**,
  Austria **AUT24**, Britain **GBR24**, Hungary **HUN24**, Belgium **BEL24**,
  Italy **ITA24**, Azerbaijan **AZE24**, Singapore **SIN24**, United States
  **US24**; 2025 Monaco **MON25**, Spain **ESP25**, Britain **GBR25**, Singapore
  **SIN25**, Las Vegas **LV25**, Abu Dhabi **ABU25**; 2026 Miami **MIA26**, Austria
  **AUT26**, Britain **GBR26**, Belgium **BEL26**. File names follow
  `2024 Austrian Grand Prix - Race Director's Event Notes.pdf` and
  `2026_austrian_grand_prix_-_race_directors_competition_notes.pdf`.

Makers, circuits and press:

- **TEC** TecPro booklet, 2011, blocks on page 8, layouts on page 11, FIA note of 13 September 2006 reprinted inside. https://www.kartcom.com/wp-content/uploads/2019/04/BookletTecproF12013.pdf
- **BAL** Balaton Park general layout plan. https://app-cdn.sportity.com/81f14d71-0f13-4332-9409-dd38ce20b386/ec0cff57-5d9a-468a-9edc-6cf7d0374787_Balaton%20Park%20Circuit%20General%20Layout%20(2).pdf
- **CW14** Autosport, "F1 track limits solutions being explored by the FIA", quoting Charlie Whiting. https://www.autosport.com/f1/news/f1-track-limits-solutions-being-explored-by-the-fia-4998515/4998515/
- **GEO22** Autosport, new debris fence approved, March 2022. https://www.autosport.com/f1/news/fia-approves-new-debris-fence-system-for-grade-1-circuits/8630978/
- **ZAN22** Autosport, Zandvoort's resin gravel. https://www.autosport.com/f1/news/exclusive-zandvoort-trials-fake-gravel-trap-solution-for-f1s-dutch-gp/10361014/
- **MCO14** Formula1.com, making Monaco race ready, 2014. https://www.formula1.com/en/latest/features/2014/5/Monte-Carlos-miracle---making-Monaco-race-ready.html
- **SAFER** Midwest Roadside Safety Facility page. **Search text only**; the page no longer opens. https://mwrsf.unl.edu/safer.html
- **RAIL** A road barrier seller's listing, 311 mm rail. **Search text only.** https://getbarricades.com/?p=22452

Aerial picture for the trial: basemap.at, data source: basemap.at, CC BY 4.0. No
picture is kept here.
