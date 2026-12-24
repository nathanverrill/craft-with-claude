# Imagery to vector: research on Qiusheng Wu's technique

> Craft with Claude · © 2026 Nathan Verrill · [github.com/nathanverrill/craft-with-claude](https://github.com/nathanverrill/craft-with-claude) · MIT License · Not affiliated with, endorsed by or supported by Anthropic, Microsoft or Mojang.

What the `wu` agent and its skills (`wu-method`, `wu-imagery`, `wu-vectors`,
`wu-check`) are built on. Read 23 December 2026. Not affiliated with or endorsed
by Qiusheng Wu; built from what he has published.

Marks: a code in bold is a source below, with the minute for a video (captions are
machine-made and stamped about once a minute, so the words fall within the minute
after). **[inferred]** is our reading of his material. **[practice]** is general
practice, not his. **[measured]** was run here.

## Who

Associate professor of geography and sustainability at the University of
Tennessee, Knoxville; author of geemap, leafmap, segment-geospatial (samgeo) and
geoai. His research is on surface water and wetlands. **[K]** As a student and
research assistant he mapped land cover from Landsat by hand, 2006 to 2008.
**[N]** His stated aim is to lower the barrier to using this data. **[N, Q]**

## What he holds to

- The user wants the layer, not the model's workings; shorten the way to it, then
  ask whether the result is good enough. **[V8 at 25:22, 26:31]**
- People stay in the loop to validate; you need enough grounding to see that a
  result makes no sense. **[V8 at 9:27]**
- Use whatever tool gets the work done. **[V8 at 35:14, 38:26]**
- A general model is a generalist; for fine buildings where accuracy matters,
  train one for the job. **[V8 at 48:24]** Most models handle overhead imagery poorly
  unless adapted. **[V8 at 1:01:04]**
- Results "not perfect" are said so, on screen, in nearly every lesson, with the
  cause: borders, shadows, little training. **[V3 at 20:59; V7 at 1:35:39]**

## Looking and preparing

- Metadata of picture and vectors first: bands, range, pixel, extent, coordinate
  system. In his sample the two differ (UTM and EPSG:4326). **[V6 at 4:15, 8:29]**
- Vectors come from Overture; begin with a small box. Of 627 buildings
  137 carried a height. **[V5 at 7:35, 8:39]** Overture misses new districts. **[V3 at 2:00]**
- Tile size: at least four to five times the thing, so the pattern is seen; a
  number divisible by 16; people use 256 or 512. **[V7 at 54:31]**
- Overlap: 128 pixels on 1024 by default in samgeo; 128 to 256 for fewer seams, 64
  for speed. **[S2]** Its code halves the overlap between neighbours and lets each
  tile's core win **[S3]**; geoai blends with weights falling to the rim. **[G5]**
- samgeo leaves the picture in its own coordinate system; convert afterwards.
  **[S4]**
- Two seasons help tell fields apart. **[V4 at 5:19]**
- Labels should cover dense and sparse areas and different building types.
  **[V7 at 1:47:27]** Making labels is the longest part. **[V4 at 25:10]** Lines
  such as roads need a buffer as labels. **[V7 at 1:40:01]**

## Heights with pictures

- Height above ground is surface minus ground; where there is none there should be
  no building, which removes false ones. **[V3 at 1:04, 6:10]** Parking lots and
  shadows were the mistakes it cured. **[V7 at 1:43:50]**
- He names the weak points himself: a 2 m height layer resampled to 0.6 m, decimals
  forced to whole numbers, two different dates. **[V3 at 15:40, 16:41]** A later
  notebook keeps decimals. **[G9]**
- The same idea in his research: classify aerial pictures for possible water, then
  refine with hollows from LiDAR; 26 watersheds, 16,576 km². **[P1, abstract]**
  In the later notebook, on ground not used for training, terrain bands and a
  hollow test, with a changed loss, raised wetland IoU for 2015 from 68.2% to 75.2%
  and cut false error from 14.7% to 3.5%. In the year it was trained on the gain was
  small, 88.0% to 88.2%. Several things changed at once. **[G9]**

## Prompted segmentation

- SAM without training; text prompts have limits and need tuning. **[S1]**
- "Car" works; "empty parking space" returns the lot, since an empty stall has
  no look of its own; use a trained model there. **[G6]**
- Several points in one prompt are one object; batch gives one each; one box in SAM
  3 finds similar things; buildings good, trees less so. A point may catch only a
  part of a roof. **[V2 at 12:47, 14:45, 16:54, 17:46, 18:49]**
- Box, point and text compared on eleven sets, 0.01 to 0.50 m: the table in
  `wu-method` is from **[P2, table 2]**. Its text says boxes suit large plain
  shapes; small things were outlined too large, with shadow; text was weakest
  at coarse resolution. First SAM, zero-shot. Its lead author is Lucas Prado Osco.
  The single-class building figures are close together, so "box" wins narrowly.

## Masks to outlines

- Raise confidence against false finds, lower it against missed ones; 0.5 to
  start. **[V1 at 5:29; V4 at 13:45]** 100 pixels as the smallest building in 0.6 m
  imagery **[V1 at 8:36]**, then 40 to 50 m². **[V3 at 18:58]**
- Close gaps with a 3 x 3 kernel, label pieces, drop by area, trace, simplify.
  **[G4]**
- Elongation: a water body near 14 to 1 was thrown out as wrong. **[V7 at 1:35:39,
  1:36:31]** The book's notebook keeps those under 10. **[B2]**
- Touching fields need instance masks, or they become one. **[V4 at 2:05, 18:58]**
  Clean at 100 pixels for objects and holes; aim for neighbours with no gap; do not
  simplify in the first conversion. **[V4 at 18:58, 20:07, 21:08]** Touching buildings
  merged in the LiDAR lesson. **[V3 at 23:10, 24:14]**
- An outline laid on another provider's basemap sits off; on its own picture
  it fits. **[V1 at 11:48, 12:48]**

## Squaring

- Plain point reduction does not work well for buildings, least of all those turned
  from north. **[V0 at 6:20]** Three methods compared: angle snapping good on
  north-aligned ones; the hybrid turns many into plain rectangles; the adaptive one
  best kept shapes. It asks a building to fill 90% of its rectangle. **[V0 at 8:25,
  10:38, 11:42, 12:43, 16:45]** No one method suits all; combine. **[V1 at 15:09]**
- `regularize` wraps `buildingregulariser` by Nick Wright (DPIRD), as his code
  says. **[G2]** That package advises simplifying by 2 to 3 pixels, allows 45°
  walls and circles, and can align with neighbours; it credits
  RS-building-regularization. **[D1]**
- `orthogonalize` now keeps an outline unless the fit is valid, similar in area and
  clear of its neighbours; it uses the least-squares idea in M. Sester (2000).
  **[G3]** Our keep-the-original rule follows the same thought **[inferred]**; our
  code, and its IoU limit of 0.85, are our own.
- Smoothing is `smoothify`, mask cleaning is MultiClean (both DPIRD); road networks,
  `neatnet` by Fleischmann and others. **[G7, G8, D2]**

## Checking

- Pixel scores can look good while buildings are merged or split, so he adds
  one-to-one matching at IoU 0.5, precision, recall, F1, splits, merges and the
  largest edge distance, in a projected system. **[G1]** `score` in our script
  uses the same measures, written new, and adds shift, lines and extra/missed lists.
- Random splits flatter; block the ground and leave a buffer. **[G1, G10]**
- For scale, Microsoft's US footprints report 98.5% precision, 92.4% recall and mean
  IoU 0.86 on its own test set. **[D3]**

## GeoJSON

From RFC 7946 **[R1]**: longitude then latitude, 3.1.1; closed rings, right-hand
rule, parsers should not reject the old order, 3.1.6; cutting at the antimeridian,
3.1.9; digits are not certainty, 3.1.10; WGS 84 only, ellipsoid height, no other
system without prior arrangement, 4; bbox, 5; six decimals about 10 cm, 11.2.

- GDAL writes the 2008 form unless `RFC7946=YES`. **[R2]** GeoPandas here wrote metres
  and a `crs` member by default, and a correct file with the option. **[measured]**
- His mine notebook converts to EPSG:4326 at the end for this reason and keeps UTM
  for areas; several others save GeoJSON in the picture's own system. **[G11]**
- The seventh decimal is 11 mm north, 8 mm east at 45°. **[measured]**

## Tracing by eye

He covers drawing and editing labels only as tools **[G12]** and made his solar
panel labels by hand **[V7 at 1:52:23]**. The tracing method in `wu-imagery` is
therefore **not his**: it comes from the OpenStreetMap wiki **[O1, O2]** (shift, align
on the ground, trace the roof then move to the foot, the false gable corner,
the shadow's false edge) and from practice. The same goes for control points,
pixels per object, skeleton centre lines and the attribute list. **[practice]**

## The script

`wu-check/scripts/outline.py`, nine tests in `test_outline.py`, passing in this
repo's mapping environment; the app's own environment lacks the libraries.
`gis-check` already covers coordinate systems and shifts by shared id; this adds
pixels to GeoJSON, masks, overlay, RFC 7946 faults and scoring without ids. On a
drawn test picture, an L-shaped house with noise came back at IoU 0.967 and was
read correctly from the `ruler` picture. **[measured]** It has not been
tried on a real photograph, and the agent has not been run on a real job.

## Not found, not read

- The book's sample holds only the contents and preface; the public repository has
  the chapters' code and headings, not their text. So his advice on label quality and
  choosing models is known only from code and videos.
- P1: abstract only (the full text pages refused). P2: preprint, not the journal copy.
- Nothing by him on building lean, licences for tracing, or screenshots was found.
- His SciPy talk, podcasts other than V8, and most of about 200 notebooks: not read.
- The packages were read, not installed or run. They change often.

## Sources

Wu's:

- **P1** Wu and others (2019), Integrating LiDAR data and multi-temporal aerial imagery to map wetland inundation dynamics, [doi 10.1016/j.rse.2019.04.015](https://doi.org/10.1016/j.rse.2019.04.015), abstract at [PubMed](https://pubmed.ncbi.nlm.nih.gov/33776151/).
- **P2** Osco, Wu and others (2023), The Segment Anything Model for remote sensing applications: from zero to one shot, [arXiv 2306.16623](https://arxiv.org/abs/2306.16623).
- **P3** Wu (2026), GeoAI, [doi 10.21105/joss.09605](https://doi.org/10.21105/joss.09605). Whole.
- **K** *GeoAI with Python* (2026), free sample: preface, about the author. [book.opengeoai.org](https://book.opengeoai.org). **B2** its [repository](https://github.com/giswqs/GeoAI-Book), `semantic-segmentation.md`, `instance-segmentation.md`, `sam-geospatial.md`, `training-data.md`.
- **S1** samgeo [paper](https://github.com/opengeos/segment-geospatial/blob/main/paper/paper.md), with Osco. **S2** its `sam3_tiled_segmentation` notebook. **S3** `samgeo3.py`, tile merging. **S4** its [FAQ](https://github.com/opengeos/segment-geospatial/blob/main/docs/faq.md).
- [geoai](https://github.com/opengeos/geoai): **G1** `accuracy_assessment` notebook and `utils/metrics.py`; **G2** `utils/geometry.py`; **G3** `docs/orthogonalization.md`; **G4** `extract.py`; **G5** `smooth_inference` notebook; **G6** `parking_spot_sam3`; **G7** `clean_segmentation_results`, `smooth_vector`; **G8** `networks.py`; **G9** `wetland_dynamics_lidar`; **G10** `spatial_split_and_dataset_audit`; **G11** `mining_footprint_mapping`; **G12** `create_vector`, `edit_vector`.
- **N** [NASA Landsat interview](https://science.nasa.gov/missions/landsat/meet-qiusheng-wu-geospatial-community-contributor/), 2022. **Q** [Cloud-Native Geo interview](https://cloudnativegeo.org/blog/2024/03/qa-with-qiusheng-wu-on-open-source-tools-youtube-success-and-cloud-native-geo-innovation/), 2024.

Videos (youtu.be/id), from captions:

| | Id | Video | Read |
|---|---|---|---|
| **V0** | I8p2fQAzqLs | GeoAI 6, footprint regularization | whole |
| **V1** | inmWF_q5AzM | GeoAI 5, footprint extraction | whole |
| **V2** | oPZc7BvDsHE | SamGeo plugin for QGIS | whole |
| **V3** | BvKHkSm1SDk | GeoAI 23, imagery with LiDAR | whole |
| **V4** | BT_Uyme_voc | Field boundaries | whole |
| **V5** | 5qfZe_fITcM | GeoAI 2, imagery and footprints | whole |
| **V6** | GohxJQMTdWo | GeoAI 3, metadata and clipping | whole |
| **V7** | jdK-cleFUkc | GeoAI workshop | searched, about ten passages |
| **V8** | BdOW8vkBSLA | The NDS Show, interview | whole |
| | VIl29Rca6zE, 23Su8J6R4Cw, 6lfV81v71gs | Beginner lesson, tree crowns, Overture in QGIS | searched; nothing beyond the above |

Others:

- **D1** [Building Regulariser](https://github.com/DPIRD-DMA/Building-Regulariser). **D2** [neatnet](https://github.com/uscuni/neatnet). **D3** [US Building Footprints](https://github.com/microsoft/USBuildingFootprints).
- **R1** [RFC 7946](https://www.rfc-editor.org/rfc/rfc7946). **R2** [GDAL GeoJSON driver](https://gdal.org/en/stable/drivers/vector/geojson.html).
- **O1** OpenStreetMap wiki, [Using aerial imagery](https://wiki.openstreetmap.org/wiki/Using_aerial_imagery). **O2** [Roof modelling](https://wiki.openstreetmap.org/wiki/Roof_modelling).

## Tried on a real photograph

23 December 2026. The agent traced the buildings in a 140 x 140 m aerial
photograph of a steep, dense town (IGN France, 0.2 m pixels) by eye, without
being told that outlines existed. It made 30 roofs. Against the 30 OpenStreetMap
buildings of that square, 23 matched at an overlap (IoU) of 0.5, so 77%
precision and recall, with a mean overlap of 0.67 where they matched. Seen over
the photograph its outlines sit closer to the roofs than the map's do: the map
holds ground outlines, joins some neighbours and includes covered ground. So the
score compares two views of a building; it is not an error against a survey. The trial led to
the rules on terraces and touching roofs (general practice, not his), and to the
script's `--light` option and overlap note.
