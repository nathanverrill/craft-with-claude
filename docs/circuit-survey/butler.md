# Laser scans to measured heights: research on Howard Butler's technique

> Craft with Claude · © 2026 Nathan Verrill · [github.com/nathanverrill/craft-with-claude](https://github.com/nathanverrill/craft-with-claude) · MIT License · Not affiliated with, endorsed by or supported by Anthropic, Microsoft or Mojang.

What the `butler` agent and its skills (`butler-method`, `butler-ground`,
`butler-surface`, `butler-heights`) are built on. Read 23 December 2026. Not
affiliated with or endorsed by Howard Butler or Hobu.

A code in bold is a source below, with the minute for a video (machine-made
captions). **[inferred]** is our reading. **[practice]** is general practice, not
his. **[measured]** was run here.

## Who

Founder and president of Hobu, Iowa City; leads PDAL and led the COPC format; on the
ASPRS LAS committee and the PROJ and GDAL steering committees; a GeoJSON
author. **[H, V1]** Before PDAL there was libLAS. **[P]** Received the 2023 Sol
Katz Award. **[H]**

## What is his, and what is not

- **His, first hand:** how to store, find, read and process large point clouds.
- **Shared:** the PDAL paper is with Bradley Chambers, Preston Hartzell and Craig
  Glennie. **[P]** The 2019 workshop book lists him with Pete Gadomski, Glennie,
  Michael Smith and Adam Steer. **[W1]** COPC is by Andrew Bell, Butler and Connor
  Manning; EPT and Entwine by Manning; LAZ by Martin Isenburg. **[C, A]**
- **Not his:** ground filters (named in `butler-ground`), the ground tutorial (Brad
  Chambers **[W2]**), roof percentiles **[B]**, and everything on roads. No word
  by him on crossfall, banking or tracks was found. `butler-surface` is ours, on
  the road studies.

## What he holds to

- Read many more times than written, mostly to search. **[V1 at 1:28; V2 at 3:21, 4:16]**
- "Fluffy": a point removed changes nothing that matters. **[V1 at 2:13; V2 at 4:33]**
- Most tasks do not need all the points. **[A]** The two things missing from open
  formats were choosing by place and by resolution. **[V2 at 7:29; V1 at 8:49]**
- An overview at 2 m of a 360 million point file needs about 1.7 million. **[V1 at 14:05; V3 at 17:52]**
- A pipeline is a record of what was done, a pattern to refill, and something
  a program can build. **[P, section 2.1]**
- An existing file must go on working in old software; opting in beats a hard
  break. **[A; V1 at 17:21; V2 at 41:09]** The cost is 20 to 30%
  **[V2 at 35:44]**, later 15 to 30% **[V3 at 23:04]**, more storage.
- No gain if you always read everything. **[V4 at 16:22]** The gain is the small window
  in someone else's archive. **[V4 at 17:40]**
- Many small files suit a cloud store; one file suits moving and a desk. **[V1 at 18:19;
  V5 at 14:37]**
- Seeing the data was the hardest part at first. **[V3 at 17:04]**
- Most people turn points into a raster as soon as they can. **[V3 at 20:58, 39:58]**
- Lasers do not pass through leaves; enough pulses find gaps. **[N, about 26:00]**
- Keep the coordinate system: a reason to prefer LAZ to PLY or OBJ. **[V3 at 44:03]** The
  height part must be described well. **[V4 at 14:49]**
- Tiles keep the way back to where data came from. **[V2 at 24:11]**
- His example: height above ground round a Chicago park, for building heights. **[V1 at
  16:29; V2 at 21:28; V5 at 13:03]**

## Processing facts

- Order: units, noise by ELM and outlier filters as class 7, ground with noise left
  out, last returns, then extract. **[W2]** Outliers with 8 neighbours and a multiplier of 3,
  plus a height range for what is left. **[W3]** Noise below the surface showed only
  from the side. **[W4]**
- Settings and defaults: **[D]**. The PMF page itself says SMRF does better.
- SMRF: mean kappa 85.4% with one setting, 90.02% tuned, on the ISPRS test set.
  **[S1, from a search summary]** CSF: mean total error 4.58% on the same kind of set.
  **[S2, abstract]** Neither set is roads.
- The raster writer's radius, `binmode`, percentiles and gap filling: **[D]**; no
  triangulated surface: **[W5]**, though `filters.delaunay` with `filters.faceraster` make one **[D]**.
- US levels, bridge removal, checkpoint patches five spacings wide: **[U, tables 1, 2, 4;
  DEM requirements; check points]**. Version 1.3 of 2018; later ones exist and could not
  be opened.
- Dutch model: 70th percentile for blocks, roof parts merged under 3 m, ground
  as 5th percentile within 4 m. **[B, 3.2, 3.3]**

## Roads

- Iowa, 2003: regression planes on airborne points against levelling, ten
  segments. Pavement gradient within 0.87%, cross slope off by 0.72 to 1.65%; judged
  not practical. **[R1, conclusions]**
- South Carolina: airborne cross slope from the two edges missed the wanted accuracy;
  a line fitted across did about as well as vehicle scanners, which met ±0.2%. Five test
  stations only. **[R2, abstract; R3, abstract]** Their airborne figures were not seen.
- California: tripod scanner within 0.2% of survey at 95%. **[R4]**
- Kerbs, bumps, tree height bias, wall widths, how weak returns behave, and what CSF's rigidness suits: **[practice]**.

## The script

`butler-surface/scripts/surface.py`, nine tests in `test_surface.py`, passing in this
repo's mapping environment. It uses no PDAL, which is not installed here. laspy is there
(2.7.0, with COPC reading) but not in the app's own environment.

**Known answers [measured].** On a made-up 12 m wide bend of 200 m radius,
bankings of 8, -3 and 32% with gradients of 5, -10 and 0% came back within 0.4 points at every
station more than 20 m from the ends, and one of 5% within 0.5 with parked cars in the points. With random noise only, the spread
of the crossfall error was 0.12% at 2 points/m² and 6 cm noise, 0.03% at 8 and 3 cm. The
stated doubt held the true value more than nine times in ten.

**A real scan [measured].** One square kilometre of IGN's LiDAR HD (France, open licence),
a steep, dense town, flown 2021, with twelve street lines from OpenStreetMap (© OpenStreetMap
contributors, ODbL), read 6 m wide:

- 232 stations: 103 good, 117 weak, 12 none. The usual doubt was 0.5%.
- The same stations measured from two different flight strips, 44 pairs: crossfall differed by 0.13% in the
  middle, 0.6% at the 95th percentile, within the joint doubt 95% of the time; heights by
  1.1 cm RMS; gradient by 0.06% in the middle.
- Points against the maker's 0.5 m ground raster, 69 stations: crossfall differed by 0.3% RMS,
  gradient by 0.08%, height by 2.4 cm.
- 248 building outlines: 242 measured. The 90th percentile stood a median 0.36 m over
  the 70th; the maximum 1.0 m over the 90th, 3.7 m for one in ten. Ground round a building
  varied by 6 m in the middle case, which is why it reports three ground heights.
- `look` found no height system in the file, a file date four years after the flight, and a header
  that names the wrong kind of GPS time.

Strips share one maker and one adjustment, so this shows agreement, **not accuracy
against the ground**. No surveyed road or building has been tried, nor a real banked
corner; a track with a published banking is the next test. The agent has not been run on a job.

## Not found, not read

- MapScaping's 2021 interview: no transcript found. The Points + Pixels page: summary only.
- The South Carolina dissertation and journal text, and the SMRF paper: refused or closed; abstracts or summaries only.
- Lidar Base Specification web pages: refused; the 2018 PDF was read by its tables and the parts used.
- PDAL's documentation was read, never run.

## Sources

Butler's, alone or with others:

- **P** Butler, Chambers, Hartzell, Glennie (2021), PDAL: An open source library for the processing and analysis of point clouds, *Computers & Geosciences*, [doi 10.1016/j.cageo.2020.104680](https://doi.org/10.1016/j.cageo.2020.104680), [open copy](https://par.nsf.gov/servlets/purl/10247698); sections 1 to 3.
- **A** Butler (2021), [Cloud Native Geospatial Lidar with the Cloud Optimized Point Cloud](https://lidarmag.com/2021/12/27/cloud-native-geospatial-lidar-with-the-cloud-optimized-point-cloud/), *LIDAR Magazine*.
- **C** [COPC specification 1.0](https://copc.io/). **H** [howardbutler.com](https://howardbutler.com) and [hobu.co](https://hobu.co/).
- **W1** [PDAL workshop book](https://pdal.s3.amazonaws.com/workshop/PDAL-workshop.pdf), 2019, title pages.
- **L** PDAL list: [COPC, August 2021](https://lists.osgeo.org/pipermail/pdal/2021-August/002457.html), [January 2022](https://lists.osgeo.org/pipermail/pdal/2022-January/002509.html).
- **N** [CppCast 337, transcript](https://podscripts.co/podcasts/cppcast/gdal-and-pdal), February 2022; searched, not read whole.

Talks (youtu.be/id), captions; Butler is the speaker in all, by his own or the host's introduction:

| | Id | Talk | Read |
|---|---|---|---|
| **V1** | GFqCiOLxVcU | FOSS4G 2022, Cloud Optimized Point Cloud | whole |
| **V2** | 6O3W1bFZ-aI | Data Guild, on COPC, 2022 | whole |
| **V3** | xJabqDBMm-A | ESIP Cloud Computing Cluster, September 2023 | whole |
| **V4** | 4cB4mJjrkZU | CNG 2025, Data Gravity and Point Clouds | whole |
| **V5** | rWkKKZYN86A | COPC overview, 2022; his part ends at about 20:20 | whole |

PDAL project and others:

- **W2** [Ground filter tutorial](https://pdal.org/en/stable/tutorial/ground-filters.html), Brad Chambers. **W3** workshop: [denoising](https://github.com/PDAL/PDAL/blob/master/doc/workshop/manipulation/denoising/denoising.md). **W4** [ground](https://github.com/PDAL/PDAL/blob/master/doc/workshop/manipulation/ground/ground.md). **W5** [DTM](https://github.com/PDAL/PDAL/blob/master/doc/workshop/generation/dtm/dtm.md).
- **D** PDAL [stage pages](https://pdal.org/en/stable/stages/stages.html): smrf, pmf, csf, elm, outlier, hag_nn, hag_delaunay, hag_dem, litree, delaunay, faceraster, readers.copc, readers.ept, writers.gdal.
- **S1** Pingel, Clarke, McBride (2013), [doi 10.1016/j.isprsjprs.2012.12.002](https://doi.org/10.1016/j.isprsjprs.2012.12.002). **S2** Zhang and others (2016), cloth simulation, [doi 10.3390/rs8060501](https://doi.org/10.3390/rs8060501). **S3** Zhang and others (2003), PMF, [doi 10.1109/TGRS.2003.810682](https://doi.org/10.1109/TGRS.2003.810682); title only.
- **U** USGS [Lidar Base Specification 1.3](https://pubs.usgs.gov/tm/11b4/pdf/tm11-B4.pdf), 2018.
- **B** Automated 3D reconstruction of LoD2 and LoD1 models for all 10 million buildings of the Netherlands, [arXiv 2201.01191](https://arxiv.org/abs/2201.01191).
- **R1** [Grade and Cross Slope Estimation from LIDAR-based Surface Models](https://cwims.intrans.iastate.edu/wp-content/uploads/2018/03/LIDAR_Grade.pdf), Iowa State, October 2003. **R2** Shams Esfandabadi (2018), [dissertation, Clemson](https://open.clemson.edu/all_dissertations/2759). **R3** [Extracting Highway Cross Slopes From Airborne and Mobile LiDAR Point Clouds](https://doi.org/10.1177/03611981221106482), 2022. **R4** [Evaluation of Cost-effective Pavement Deformation Detection](https://rosap.ntl.bts.gov/view/dot/72380/dot_72380_DS1.pdf), Cal Poly, 2022.
