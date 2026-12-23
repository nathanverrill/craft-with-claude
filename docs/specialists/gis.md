# GIS and mapping: research

> Craft with Claude · © 2026 Nathan Verrill · [github.com/nathanverrill/craft-with-claude](https://github.com/nathanverrill/craft-with-claude) · MIT License · Not affiliated with, endorsed by or supported by Anthropic, Microsoft or Mojang.

What the `gis` agent and its skills (`gis-method`, `gis-check`, `gis-heights`)
are built on. Read 23 December 2026. A body of knowledge, not a person.

Each finding is marked **[source]**, or **[measured]** when it was found by
running it here, or **[working]** when it is practice we chose.

## What goes wrong when an AI agent does GIS

- Failures are mostly in the plan, not in the single call. Of 1,381 wrong runs:
  a needed operation missing 28.3%, right operations in the wrong order 18.4%,
  a similar-sounding wrong tool 13.4%, the file never written 9.9%, a wrong
  parameter 7.8%. **[B1]**
- Success is lowest where the data has faults: 0.152 on tasks with broken
  shapes, 0.220 with misaligned coordinate systems, 0.241 with nodata. **[B1]**
- Other habits: using a centroid where the whole shape was needed, trusting
  remembered names over the values in the data, answering from partial data, and
  changing the question into one that can be solved. **[B2]**
- Narrower tools and a person to settle vague wording help. **[B2]**
- A teacher who uses Claude Code for GIS puts most of the time into validating
  results rather than reading code: plan first, one step at a time, have each
  layer's projection reported, load the result in a GIS and look. **[C1, V2 at
  1:11, 2:54, 6:24]**

These shape `gis-method` (operations and their order before code) and
`gis-check` (a second way, counts, a look at the picture, reopen the file).

## Coordinate systems

- EPSG:4326 is a family of WGS 84 frames, with a stated accuracy of 2 m.
  Centimetre GNSS is in its correction service's frame. Do not convert accurate
  data to WGS 84 just to store it. Datum shifts, not projections, are where the
  error comes in. **[V1 at 7:20, 14:53, 16:00, 20:13]**
- PROJ keeps the axis order of the authority, so EPSG:4326 is latitude first;
  EPSG codes and WKT are preferred to PROJ strings, which lose information.
  **[P1, P2]**
- Every projection distorts something; choose by place and purpose. **[Q1]**
- A label (`set_crs`) and a conversion (`to_crs`) are different acts. **[S1]**
- Metres per degree fixed at 111,320 against the true ellipsoid, for each km:
  at latitude 43.7, +1.92 m north, -1.60 m east; at 50.4, +0.74, -1.99; at
  34.8, +3.45, -1.09.
  **[measured]**
- Web Mercator lengths: 1.41 times too long at 45 degrees, by 1/cos(latitude).
  **[measured]**

## Heights

- Sea level height is ellipsoid height less the geoid height. **[V4 at 1:01]**
- PROJ does this with grid files. **[P3]** The Python here lacks the French one,
  and then skips the shift with only a warning. QGIS's own folder has it; with
  that added, a shift of 48.88 m was applied at the test site. **[measured]**
- LiDAR to ground model: clean noise, classify ground, fill between ground
  points, make the raster. The lowest-point rule fails on slopes; cloth
  simulation is now common. In open ground DSM and DTM agree. **[V3 at 5:22,
  21:05, 23:18, 25:27]** SMRF is PDAL's morphological filter. **[P4]**
- Building height as a high percentile inside the outline, drawn in by 1 m.
  **[working]**

## Accuracy

From the ASPRS standard, Edition 2, Version 2 (2024) **[A1]**: RMSE is the
measure; at least 30 checkpoints; a mean error over 25% of the target RMSE is
to be investigated (7.2); an error over 3 times the target RMSE is a blunder,
never dropped without explanation (7.2); height accuracy in open and vegetated
ground is reported apart (7.4); the checkpoints' own error counts (7.12).

## Shapes

Overlaps, gaps and unclosed outlines make measurements wrong, and most formats
do not prevent them. Snapping distances are in map units. **[Q2]** Repair can
change a shape's type and area; joins multiply rows. **[S1]**

## Existing agents, skills and tools looked at

None was installed or copied. What each taught:

| What | Licence | Verdict |
|---|---|---|
| [K-Dense `geopandas` skill](https://github.com/K-Dense-AI/scientific-agent-skills) **[S1]** | MIT | The best one read: gates before trusting a result. Its idea of small checking scripts is used here; ours is written new. |
| K-Dense `geomaster` | MIT | Files listed and fetched, not studied: broad (remote sensing, eight languages), more than is needed here. |
| [isaaccorley/geospatial-skills](https://github.com/isaaccorley/geospatial-skills), `gdal` **[S2]** | Apache 2.0 | Short and good: inspect, write new, use the check that fits the operation. |
| [znlgis/opengis-skills](https://github.com/znlgis/opengis-skills) | MIT | A large set, one skill for each library. Listed, not studied. |
| [QGIS MCP servers](https://github.com/jjsantos01/qgis_mcp) | not checked | Drive an open QGIS window. Search results only. Not needed: QGIS's own command line runs its algorithms. |

## Making the agent

From Anthropic's guidance **[G1, G2]**: write tests before instructions; leave
out what the model already knows; say in the description what it does and when;
one level of files; put checks in scripts; an agent does one job.

**What the tests showed (23 December 2026).** A small made-up site
with known answers and six planted faults: a building stored twice, a crossed
outline, a survey with the wrong coordinate label, undeclared nodata, GPS
heights above the ellipsoid, and a 0.12 m height bias. One run each, so an
indication only.

| | Building area (true 597.7 m²) | Height accuracy (bias of 0.12 m) |
|---|---|---|
| Opus 5.6, no skills (first version of the data) | 597.7 | found the offset and the French height grid by itself |
| Haiku, no skills | 595.2: crossed outline repaired the wrong way | **0.03 m, wrong:** it fitted the height shift to the same points and hid the bias |
| Haiku, with the skills | 597.7 | 0.15 m, nearly all bias; "an indication only" with 14 points |

All three found the wrong label, the duplicate and the nodata. So a strong
model needs little general teaching: the skills were cut to order of work,
checks and facts about the tools. The test site's own height shift was set
wrongly at first (49.5 m; it is 48.88 m) and corrected after the first run.

On real data (a boundary and its buildings) the instructions gave a sound review and
two gaps, since filled: `building:part` pieces inflate counts, and repeated
points and specks were not reported. The agent file itself, started by name,
has not been tested: the runs read it as instructions.

## Sources

Read:

- **B1** GISAgentBench, [arXiv 2608.01645](https://arxiv.org/abs/2608.01645): sections 1 and 3.5, table 9.
- **B2** GeoBenchX, [arXiv 2503.18129](https://arxiv.org/abs/2503.18129): section 6.
- **C1** Spatial Thoughts, [Agentic Coding for Geospatial](https://courses.spatialthoughts.com/agentic-coding-geospatial.html), course notes, by search for the parts on checking and skills.
- **Q1, Q2** QGIS, A Gentle Introduction to GIS: [coordinate systems](https://docs.qgis.org/latest/en/docs/gentle_gis_introduction/coordinate_reference_systems.html) (in extracts), [topology](https://docs.qgis.org/latest/en/docs/gentle_gis_introduction/topology.html).
- **P1** [PROJ FAQ](https://proj.org/en/stable/faq.html). **P2** [pyproj gotchas](https://pyproj4.github.io/pyproj/stable/gotchas.html). **P3** [PROJ vgridshift](https://proj.org/en/stable/operations/transformations/vgridshift.html) (in extracts). **P4** [PDAL SMRF](https://pdal.io/en/stable/stages/filters.smrf.html) (in extracts).
- **A1** ASPRS Positional Accuracy Standards, [Edition 2, Version 2](https://cnig.gouv.fr/IMG/pdf/251007_gt_cnig_quadogeo_251007_2024_asprs_positional_accuracy_standards_edition2_version2.pdf): the summary of changes and sections 7.2 to 7.5.
- **S1** K-Dense `geopandas` SKILL.md. **S2** isaaccorley `gdal` SKILL.md.
- **G1** [Skill authoring best practices](https://platform.claude.com/docs/en/agents-and-tools/agent-skills/best-practices). **G2** [Subagents](https://code.claude.com/docs/en/sub-agents).

Videos read, from their transcripts:

| Id | Video | Read |
|---|---|---|
| **V1** M2ck3cAGvhg | FOSS4G Europe 2024, "WGS 84: I don't know, I don't care", Javier Jimenez Shaw | whole |
| **V2** tfSCoHd8g2g | Spatial Thoughts, Agentic Coding for Geospatial (full course) | the passages on planning, checking and projections |
| **V3** CrMdPj_v1eM | IIT Roorkee, Lecture 13, Creation of DTM from drone LiDAR | nearly whole (to 29:39) |
| **V4** -K2-qSMqxFo | Bad Elf, Elevation Datums for Orthometric Heights | whole |
| MIT OCW | [Introduction to GIS, Part III: Projection](https://www.ocw.mit.edu/courses/introduction-to-r-and-gis-fall-2023/1hDpVB4SAP_-DKOGyjywDMGkxBskcnptx_transcript.pdf), Helena Vallicrosa | whole; nothing beyond the above |

Found, not read: Spatial Thoughts' GDAL course, GeoAnalystBench (arXiv
2509.05881; skimmed only), the USGS Lidar Base Specification (refused), the W3C
Spatial Data on the Web practices (skimmed).
