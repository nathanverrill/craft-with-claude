# Circuit inspection: research

> Craft with Claude · © 2026 Nathan Verrill · [github.com/nathanverrill/craft-with-claude](https://github.com/nathanverrill/craft-with-claude) · MIT License · Not affiliated with, endorsed by or supported by Anthropic, Microsoft or Mojang.

What the `circuit-inspector` agent and its skills (`inspector-method`,
`inspector-measure`, `inspector-report`) are built on. Read 23 December 2026. A
role, not a person. It is not an FIA inspection and says nothing about whether
a real circuit is safe.

Each finding is marked **[source]**, **[measured]** when found by running it
here, or **[working]** when it is practice we chose.

## How a real circuit is inspected

- The drawings come first. A dossier holds the layout, plans of pits and
  buildings, the centre line's height profile, and cross-sections at the start
  line, main corners, narrowest and widest points and bridges. It is the
  reference for each inspection. **[F1 supplement 1, F2 supplement 1]**
- The inspector must have been able to study it before the visit. There is at
  least one preliminary and one final inspection. **[F3 articles 3.4, 4.4.3]**
- Only the report sent by the commission's secretary is valid. The national
  body then has six weeks to comment (three in 2016); the commission's president
  settles what stays in dispute. **[F3 and F1, articles 4.5, 5.1]** Hence the maker's right to answer.
- Approval covers only the layout inspected, in the same state as the plan the
  FIA holds, for at most three years. **[F3 article 5]**
- The inspector's part is first to see that the plan was followed, and a visit
  is always needed, because reality differs from the computer. **[V1 at 2:06,
  2:47]** Street circuits are checked piece by piece as they go up, and finally
  on the day before the first running. **[V1 at 5:07, 5:30]**
- Length is measured on the centre line between the white lines, best on site
  as the mean of the two edges. The official figure combines plan and height
  profile, to 1 m. **[F3 article 8]** So 1 m, not 0.5%, is the real standard;
  the wider tolerance here is a working value for blocks.
- Planning figures: 12 m wide for a new permanent track, 15 m at the grid, 8 m
  of grid for each Formula 1 car. **[F3 article 7]** They are for new circuits,
  so an old circuit that differs is not wrong, and a build of it should differ
  too.

## Accuracy and checkpoints

- NSSDA: at least 20 well-spread points, tested against an independent source
  of higher accuracy. With 20, one may miss the limit at 95%. **[N1 section
  3.2.2]** ASPRS (edition 2) raised it to 30, wants checkpoints at least twice
  as accurate as the thing tested, and a special statement when there are
  fewer. **[A1 sections 7.13, 7.14]**
- Checkpoints must not have been used in making the product, and any error over
  three times the target needs a cause. **[A1 appendix C]**
- Both are for map data in general; using them along a lap is ours. **[working]**
- Blocked samples: when data have structure in space, tests on randomly chosen
  points underestimate error, and whole blocks should be held back instead.
  **[R1, abstract only]** So neighbouring stations are not independent looks.
- As-built surveys agree an accuracy that suits the use before measuring, and
  accuracy beyond need is waste. **[U1]** The USIBD's own document was not read.

## Classes: right surface, wrong surface

- A sound check picks places by chance, labels them from a better source, and
  lays the two in an error matrix. Strata make sure rare classes are met.
  **[O1]** User's accuracy is the share of what was mapped that is right;
  producer's, the share of what is there that was mapped. **[O1]** The script
  names them in plain words.
- Two raters: some agreement is luck, which kappa allows for. Below 0.60 is
  inadequate by one reviewer's reading; give percent agreement as well.
  **[K1]** Kappa's own assumptions are argued about in the same paper.

## Deciding near a limit

- Accepting whatever measures inside the limit can be wrong up to half the time
  at the limit itself. Moving the acceptance limit in by the measurement's
  uncertainty (a guard band) lowers the risk of passing a bad item. **[J1
  sections 8.2, 8.3]** The script's three verdicts apply it to both sides, so
  that a build is not failed on a rough measurement either. **[working]**

## Lists of faults

- Snagging: inspect once the maker calls an area finished; list defects and
  omissions; send a report. Large jobs are done in sections. Two sets of eyes
  are better than one, and the same scratch matters more in one place than in
  another. **[B1, B2]** No official scale of severity was found, so the three
  levels are ours. **[working]**
- Independence: ISO/IEC 17020, for bodies that inspect, separates those fully
  independent of what they inspect from the rest. **[I1, search summary only]**

## The script, and what its trial showed

`inspect_circuit.py` reads a circuit's facts, proposes measurable items with
tolerances, and judges measured values. It also measures stored track models.

**Known answers.** 13 tests pass: a round lap of known size, with faults planted
(1% too large, reversed, 9 m wide instead of 12), and an error matrix worked by
hand. In a copy of Bahrain's real model, 2% too large and a mirrored lap both
failed as they should; 0.3% too large came out `unclear`, which is right for
that tolerance. **[measured]**

**Two circuits, from their committed `track_model.json`.** These files record an
earlier reading of the built world. The world itself was not opened. **[measured]**

| | Bahrain | Baku |
|---|---|---|
| Lap length, official and found | 5,412 m; 5,426.7 m: pass | 6,003 m; 6,015.2 m: pass |
| Direction | clockwise: pass | anticlockwise: pass |
| Corners | 15, 9 right and 6 left: pass | 20; a script finds 26 bends: not checkable this way |
| Height range | 17 m; 23 m: **fail**, one source | 35 to 40 m; 38.8 m: agrees, same kind of source |
| Steepest | 3.6% up, 5.6% down; 5.0 and 6.0: unclear | 12% on the cobbles; 12.2% up: pass, place not confirmed |
| Width | 14 to 22 m; least 10.6 m on the start straight: unclear | not checkable: painted edges at 16% of stations |

- Bahrain's height fault very likely comes from the terrain data, not the
  builder: the reference already notes that coarse data gives 22 m.
- Bahrain's greatest width reads exactly 20.0 m, the search limit in
  `track_model.py`, so the published 22 m could not be tested.
- Not measured: kerbs, surfaces, pits, garages, buildings, landmarks, run-off,
  lighting, straights and corner radii, on either circuit.

**Reading the facts.** Run over all 25 circuit files, it proposed items for
each. Reading that list found wrong ones (a garage count taken from "Formula 1
garages", altitudes taken for height range); the ones that followed a pattern
were corrected, others remain. No error rate was worked out. Someone must read
the list, which is why the skill says so first.

## Limits, and what was not found

- The FIA file link for the 2025 edition of Appendix O was dead. The 2016, 2019
  and 2023 editions were read; articles may have changed since.
- The FIA's form for an inspection report, its tolerances between plan and
  track, and its drawing standard were not found in public.
- Olofsson and others' 2014 paper could not be opened; its first author's later
  chapter was read and repeats the advice. USIBD's specification and ISO/IEC
  17020 were not read.
- Tolerances for a block world have no outside source. Only the half-block
  edge rule follows from arithmetic.
- Nobody has yet used this agent for a full inspection. One partial trial, 23
  December 2026, from Spa's saved grids and not the world: 1 pass, 1 fail, 4
  unclear, 12 same source, 29 unmeasured or unconfirmed. The most useful finds
  (a roof missing from the Endurance stand, one width all round, gravel at the
  chicane) came from reading facts and photographs, not from the script. The
  list of facts to check by eye, the severity of height range, the flat lap
  length and the steps for a circuit without a track model were mended after
  it; the trial was not repeated.

## Sources

All read 23 December 2026.

- **F1** FIA, Appendix O, published 18 October 2016.
  https://www.fia.com/file/49598/download
- **F2** FIA, Appendix O 2019, published 18 December 2018.
  https://www.fia.com/file/76375/download
- **F3** FIA, Appendix O, published 31 August 2023.
  https://www.fia.com/sites/default/files/appendix_o_2023_published_31.08.2023.pdf
- **V1** FIA (its own channel), "Inside FIA Circuit Homologation: From
  Blueprints to Race-Ready", with Eduardo Freitas and a colleague, Benoit.
  Captions read. https://www.youtube.com/watch?v=YjeBisJDhNQ
- **A1** ASPRS Positional Accuracy Standards for Digital Geospatial Data,
  edition 2, version 2 (2024).
  https://cnig.gouv.fr/IMG/pdf/251007_gt_cnig_quadogeo_251007_2024_asprs_positional_accuracy_standards_edition2_version2.pdf
- **N1** FGDC-STD-007.3-1998, National Standard for Spatial Data Accuracy, in a
  copy at Purdue University. https://engineering.purdue.edu/~bethel/chapter3.pdf
- **J1** JCGM 106:2012, The role of measurement uncertainty in conformity
  assessment. https://www.bipm.org/documents/20126/2071204/JCGM_106_2012_E.pdf
- **O1** P. Olofsson, chapter on accuracy and area estimation, NASA.
  https://ntrs.nasa.gov/api/citations/20250004331/downloads/Olofsson_CRS_2nd_ed.pdf
- **K1** M. McHugh, "Interrater reliability: the kappa statistic", 2012.
  https://www.ncbi.nlm.nih.gov/pmc/articles/PMC3900052/
- **R1** D. Roberts and others, cross-validation for data with structure,
  Ecography 2017, abstract. https://doi.org/10.1111/ecog.02881
- **U1** J. Russo, on the USIBD Level of Accuracy specification, Structure
  magazine, 30 April 2025.
  https://www.structuremag.org/article/leveraging-the-usibds-updated-loa-specification-to-enhance-structural-engineering-projects/
- **B1**, **B2** Designing Buildings, "Snagging" and "Snagging report" (quoting
  BSRIA BG 78/2021). https://www.designingbuildings.co.uk/wiki/Snagging and
  https://www.designingbuildings.co.uk/wiki/Snagging_report
- **I1** ISO/IEC 17020, page and search summary only.
  https://www.iso.org/standard/17020
