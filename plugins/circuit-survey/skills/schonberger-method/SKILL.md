---
name: schonberger-method
description: Johannes L. Schönberger's reconstruction technique - choosing between many-photo reconstruction, a single photograph, a laser scan, a height model or an existing 3D model for a building, landmark or piece of trackside, and the order of work from pictures to a measured model. Use first, before collecting pictures or installing anything, and when asked what accuracy photogrammetry can give, what hardware it needs, or whether Gaussian splatting or a learned method would be better.
research: docs/circuit-survey/schonberger.md
---

# Is it a job for many photographs?

Lines marked **(practice)** are general practice, not from his material.

## What the method assumes

- **The scene stands still.** His thesis is limited to rigid scenes.
- **Overlap from different places.** Each part in at least three pictures.
- **Surface with detail.** Textureless, reflective and repetitive things are
  what he names as still unsolved.
- **Size is not in the pictures.** A small near thing and a large far one look the
  same. Something measured must be added.

## Choose the route

| You have or need | Route |
|---|---|
| Height, width, number of floors of a plain building | Map data, a height model or **one photograph with a known length in the same plane** (practice). Quicker, and enough |
| Ground, kerbs, camber, long stretches of track | A laser survey. A road is flat, plain and seen at a low angle: the worst case for pictures |
| A scan or a model already exists, with rights | Use it. Check its scale with two known lengths |
| A shaped thing: a sculpted front, bridge, gantry, statue, rock face, odd roof | **Many photographs**, if you can walk or fly round it |
| Demolished or closed to you; many old photographs exist | Many photographs, but expect gaps and no even accuracy |
| Only onboard or broadcast video | Rarely a model. Good for counting, order and rough position |
| One picture only | Not this method. Learned single-picture depth guesses shape (practice): label it a guess |
| Glass front, mesh fence, wires, thin rails | Draw them from measures. Reconstruct the solid parts only |
| Something nice to fly round, no measures | Gaussian splatting, below |

Choose photographs only if all four are yes: it stands still; it has visible
detail; pictures go at least halfway round the wanted part in small steps; there is
one known distance, better three.

## Order of work

1. **Question and tolerance.** Smallest part, permitted error, wanted parts only.
2. **Pictures**: plan or judge them (`schonberger-photos`).
3. **Trial** of 20 to 40 pictures of the hardest part (practice). If it does not
   hold there, more pictures of the easy parts do not help.
4. **Sparse model**: features, matches, geometric check, first pair, grow, refine
   (`schonberger-reconstruct`). Judge it before going on.
5. **Scale and place** (`schonberger-scale`), then check on measures kept back.
6. **Dense model** only if surfaces are wanted. For a few sizes, clear points in
   the sparse model or marked corners are enough (practice).
7. **Clean, measure, hand over.** Holes named, invented parts marked.

## What accuracy to promise

These are published tests, not promises for your subject.

| Test | Result |
|---|---|
| Good camera (24 MP), **camera positions already known**, courtyard and room size, against a laser scan | 92% of COLMAP's points within 2 cm, but only 56% of the surface found |
| Low-resolution moving video rig, same test | 70% within 2 cm, 41% of the surface found |
| Two small sculpted fronts, 6 MP | 83% and 69% of pixels within 2 cm; 98% and 93% within 10 cm |
| 6,514 internet photographs of a campus | camera positions about 0.85 m out |

So: walls that were found are good to centimetres in a careful close shoot. Holes
are the usual fault, not wrong walls. From collected photographs of a landmark,
expect decimetres to a metre (inference), and say it is unproven until a kept-back
measure agrees. Your own scale error comes on top and grows with size: 1% is 30 cm on
a 30 m front. Long one-way strips bend; close the loop or tie both ends (practice).

**No accuracy at all** can be stated with no known distance, with one known
distance and nothing to check it, or when repeated parts may have been merged.

## Tools and hardware

Check first: `which colmap`, `python -c "import pycolmap"`, `which ffmpeg`.

- **COLMAP** (BSD licence; 4.2.1 in December 2026). Homebrew has it for macOS;
  the Python package `pycolmap` is about 20 MB for Apple chips and needs macOS 14.
  **Its sparse part runs on any computer. Its dense stereo needs an Nvidia
  card, or since 4.2 some AMD cards with a special build. On a Mac it gives cameras
  and points, not a surface.**
- **Apple Object Capture** is part of macOS 12 and later on supported Macs: photos in,
  textured model out, called from a few lines of Swift. Ask it with
  `import RealityKit; print(PhotogrammetrySession.isSupported)`. Apple describes it for
  objects; it accepts drone pictures; without depth data the size is arbitrary. It
  shows few of the numbers `schonberger-reconstruct` judges by, so check its
  result with known lengths.
- **OpenMVS, Meshroom, Metashape, RealityScan**: other makers' programs that go on to
  a surface (practice). Look up today's licence and hardware before naming one.
- **Time**: COLMAP's guide says matching every pair takes minutes for tens of
  pictures, hours for hundreds, days or weeks for thousands. Dense stereo is
  the slow part after that.

## Newer relatives, and whose they are

- **GLOMAP** (Pan, Baráth, Pollefeys, Schönberger, 2024): solves all cameras at once,
  10 to 100 times faster by its authors' account. Now inside COLMAP as `global_mapper`.
  Needs good focal lengths; symmetrical buildings can collapse it.
- **hloc** (Sarlin and others): finds likely pairs, matches with learned features
  (SuperPoint; SuperGlue, LightGlue), then lets COLMAP triangulate.
- **ALIKED, LoMa, LightGlue** can be chosen inside COLMAP: worth trying for little
  overlap, plain surfaces or changed light. His 2017 comparison found good
  hand-made features as good as the learned ones of that time; test, do not assume.
- **3D Gaussian Splatting** (Kerbl, Kopanas, Leimkühler, Drettakis, 2023): fine
  pictures from new viewpoints. It starts from COLMAP's cameras. Its surface is not
  a measurement; 2D Gaussian Splatting (Huang and others, 2024) was made to improve
  that. The original asks for an Nvidia card, 24 GB for full quality, and
  its licence is for research and evaluation, not commercial use.
- **Doppelgangers** (Cai and others, 2023): tells look-alike sides of a building apart.
