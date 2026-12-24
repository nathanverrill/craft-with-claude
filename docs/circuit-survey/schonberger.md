# Models from many photographs: research on Johannes L. Schönberger's technique

> Craft with Claude · © 2026 Nathan Verrill · [github.com/nathanverrill/craft-with-claude](https://github.com/nathanverrill/craft-with-claude) · MIT License · Not affiliated with, endorsed by or supported by Anthropic, Microsoft or Mojang.

What the `schonberger` agent and its skills (`schonberger-method`,
`schonberger-photos`, `schonberger-reconstruct`, `schonberger-scale`) are built on.
Read 23 December 2026. Not affiliated with or endorsed by Johannes L. Schönberger,
the COLMAP project, ETH Zurich or his employers.

A code in bold is a source below. **[inferred]** is our reading. **[practice]** is
general practice, not his. **[measured]** was run here.

## Who, and is the method readable?

Engineer and researcher; PhD at ETH Zürich, with part of the doctoral work at UNC Chapel Hill; six
years at Microsoft's mixed reality lab. He developed COLMAP, and received the
PAMI Mark Everingham Prize for it in 2020 and the ETH Medal for the thesis. **[H, T]**
The method is fully readable at first hand: papers, thesis, code and guide.
COLMAP is now the work of many contributors, so its guide is the project's
advice, not always his own words. **[D]**

Credit to others: multi-view stereo here builds on Enliang Zheng's joint view
selection and depth **[P2]**; Poisson surfaces are Kazhdan's, SIFT is Lowe's **[D1]**.
Jan-Michael Frahm is co-author of both main papers and Marc Pollefeys of the second;
they supervised the thesis. **[P1, P2, T]**

## What he holds to

- Real scenes are recovered only with outside assumptions: the same pictures fit a tiny
  near object and a large far one. **[T, pdf p. 18]** The result has free scale,
  direction and place. **[T, pdf p. 47]**
- The thesis is limited to rigid scenes and perspective cameras. **[T, pdf p. 20]** Textureless,
  reflective and repetitive objects are named as failures that need more than
  geometry; dynamic scenes as future work. **[T, pdf p. 257]**
- Every claim is tested on data with known answers; experiments are called the core
  of the thesis. **[T, pdf p. 255]**
- Placing cameras and finding points depend on each other, so each step must be made
  as complete and as accurate as it can be. **[P1, section 3]**

## Sparse reconstruction

- A chosen first pair; a bad one may never be recovered; a well-connected start is
  sturdier. **[P1, 2.2]** Pairs are labelled general, turning or flat, and the start is
  never taken from a turning pair. Watermarks, timestamps and frames that falsely link
  pictures are detected at the borders. **[P1, 4.1]**
- Next picture: many visible points, evenly spread, scored on a pyramid of grids. **[P1, 4.2]**
- Triangulation by sampling, so that wrong matches in a chain are thrown out. **[P1, 4.3]**
- Refine, re-triangulate, filter, and repeat: the second round improves results most.
  **[P1, 4.4]**
- Defaults: first pair 100 matches, 16 degrees, forward part of movement at most 0.95;
  new picture at least 30 agreeing points; filter at 4 pixels and 1.5 degrees; video setting
  halves the starting angle. **[C]**
- Automatic mode matches all pairs under 200 pictures, a vocabulary tree above, and
  sequence for video. **[C]**

## Pictures

- Good texture, similar light, high overlap (each thing in three pictures or more),
  different viewpoints with a few steps between, not turning on the spot; more is not always
  better; lower the frame rate of video. **[D1]**
- Matching times, kinds of matching, sharing intrinsics. **[D1]** Camera models. **[D2]**
  SIFT against learned features, masks, georeferencing, meshing, memory. **[D3]**
- Apple's guide for its own tool: 70% overlap or more, under 50% may fail; constant
  settings; no thin, shiny or clear things; size only with depth data. **[A]**

## Dense reconstruction

- For each pixel, other views are weighed by angle, resolution and slant, and depth and
  surface direction are kept where views agree. **[P2, 4.2, 4.5]**
- COLMAP struggled with weakly textured surfaces and thin structures; a program that
  filled them also invented some. **[P3, 5.2]**
- The FAQ still says dense needs CUDA; release 4.2.0 (31 August 2026) added supported AMD cards
  through a separate build. No Apple route was found. **[D3, D4]**

## Accuracy figures used

| Figure | Source |
|---|---|
| At 2 cm, accuracy / completeness: DSLR 91.7 / 56.2; mobile rig 69.5 / 41.2; outdoor 80.9 / 53.1 | **[P3, table 3]** |
| Fountain 0.827 and Herzjesu 0.691 of pixels within 2 cm; 0.975 and 0.931 within 10 cm | **[P2, table 1]** |
| Quad (6,514 pictures): cameras 0.85 m out; other systems 0.89 to 1.16 m | **[P1, 5]** |
| Same set in 2017 with SIFT: mean 1.54 m, median 0.79 m | **[P4, table 3]** |

The first two were given true camera positions. No published test of a racing circuit or a
grandstand was found. "Decimetres to a metre" for collected photographs is **[inferred]**
from the Quad figures, which are camera positions, not walls.

## Newer work

GLOMAP: **[N1]**, now part of COLMAP since 4.0.0 **[D4]**; its authors name symmetrical
structures as a failure. hloc **[N2]**. 3D Gaussian Splatting **[N3]**. 2D Gaussian
Splatting, whose abstract says the 3D kind does not represent surfaces accurately **[N4]**.
Doppelgangers **[N5]**. In 2017 advanced hand-made features were on par with or better than
learned ones in reconstruction. **[P4, conclusion]** That is old; COLMAP's guide now
recommends learned ones for hard cases. **[D3]**

## Tried here

**[measured]** `photoset.py`, 23 December 2026:

- Ten tests with known answers pass: picture shifts, blurred frames, a planted logo, a
  scale and turn with one bad point, `plan` sums, planted private data removed with every
  pixel unchanged.
- Real pictures: the first 12 of COLMAP's South Building set, with its published
  reconstruction as the answer (the shift of shared 3D points). Overlap agreed to 1.0
  point on average and 3.0 at worst over 11 pairs. Focal length from EXIF 2,485 pixels, solved
  2,560: 3% apart. The view angle between neighbours was 2.7 to 6.0 degrees. The
  published model has 128 of 128 pictures, 61,514 points, error 0.50 pixels, track 5.3.
- `strip` on two of those pictures left every pixel the same.
- The trial was neighbours from a slow walk. Overlap for wide steps, strong depth or
  real race video was not tried. `mask` was tried only on made pictures.
- Apple's `PhotogrammetrySession.isSupported` answered true on this computer (Apple M1 Pro,
  32 GB). No model was made with it. COLMAP, pycolmap and Blender are not
  installed; `ffmpeg` is. No reconstruction was run.

## Limits and what was not found

- No talk or interview of his with readable captions was found, so no minute is cited.
- The slides of his 2017 tutorial did not open as text here.
- "Good" and "worry" values in `schonberger-reconstruct` are **[practice]**; he publishes no
  such pass marks.
- The FAQ and the code disagree on which way Poisson trimming works. The code discards
  surface below the value, so a higher value cuts more; the skill follows the code. **[C]**
- Pictures' rights: Commons' table is a volunteers' summary, and does not speak of 3D models.
  **[R]** Not legal advice.
- Prices and licences of other makers' programs were not checked.

## Sources

All read 23 December 2026.

| Code | Source |
|---|---|
| P1 | Schönberger, Frahm, *Structure-from-Motion Revisited*, CVPR 2016, https://demuc.de/papers/schoenberger2016sfm.pdf |
| P2 | Schönberger, Zheng, Frahm, Pollefeys, *Pixelwise View Selection for Unstructured Multi-View Stereo*, ECCV 2016, https://demuc.de/papers/schoenberger2016mvs.pdf |
| P3 | Schöps, Schönberger and others, *A Multi-View Stereo Benchmark*, CVPR 2017, https://www.eth3d.net/data/schoeps2017cvpr.pdf |
| P4 | Schönberger, Hardmeier, Sattler, Pollefeys, *Comparative Evaluation of Hand-Crafted and Learned Local Features*, CVPR 2017, https://demuc.de/papers/schoenberger2017comparative.pdf |
| T | Schönberger, *Robust Methods for Accurate and Efficient 3D Modeling from Unstructured Imagery*, ETH Zürich 2018, https://doi.org/10.3929/ethz-b-000295763 (parts I, II opening, 9.4, VI read; the rest searched) |
| H | His page, https://demuc.de/ |
| D | COLMAP guide, https://colmap.github.io/ : D1 tutorial.html, D2 cameras.html, D3 faq.html, D4 changelog.html, also install.html, license.html |
| C | COLMAP code, main branch, https://github.com/colmap/colmap : `incremental_mapper.h`, `incremental_pipeline.h`, `pairing.h`, `fusion.h`, `meshing.h`, `option_manager.cc`, `automatic_reconstruction.cc` |
| S | South Building pictures and model (C. Zach), https://colmap.github.io/datasets.html ; only 12 pictures and the text model were fetched, and none is kept here |
| A | Apple, *Capturing photographs for RealityKit Object Capture*, https://developer.apple.com/documentation/realitykit/capturing-photographs-for-realitykit-object-capture |
| N1 | Pan, Baráth, Pollefeys, Schönberger, *Global Structure-from-Motion Revisited*, ECCV 2024, https://arxiv.org/abs/2407.20219 ; https://github.com/colmap/glomap |
| N2 | hloc, https://github.com/cvg/Hierarchical-Localization |
| N3 | Kerbl and others, 2023, https://github.com/graphdeco-inria/gaussian-splatting (README and LICENSE.md) |
| N4 | Huang and others, 2024, https://arxiv.org/abs/2403.17888 (abstract) |
| N5 | Cai and others, 2023, https://arxiv.org/abs/2309.02420 (search summary) |
| R | https://commons.wikimedia.org/wiki/Commons:Freedom_of_panorama |

`fit` uses the closed form published by S. Umeyama in 1991; package versions and size were
read from PyPI and Homebrew's public listings.
