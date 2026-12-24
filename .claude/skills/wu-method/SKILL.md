---
name: wu-method
description: Qiusheng Wu's imagery-to-vector technique, the order of work for turning aerial or satellite pictures and other data into GeoJSON - deciding whether to take existing footprints, trace by eye, prompt a segmentation model (SAM, samgeo) or train one, and what each can and cannot do. Use whenever buildings, roads, water, trees, fields, kerbs or other areas must be extracted, digitised, traced or segmented from a photograph, map tile, screenshot or GeoTIFF.
research: docs/specialists/wu.md
---

# From a picture to map data

Lines marked **(practice)** are general working practice, not taken from him.

## What the technique holds to

- **The result matters, not the machinery.** Take the shortest route to a layer
  someone can use, then improve what is wrong with it.
- **Look first.** Size, bands, pixel size, coordinate system, extent and a
  preview of the picture and of every layer, before any processing.
- **Raster, then vector, then clean.** The first outline is always jagged. That
  is normal; cleaning is its own step.
- **Several sources beat one.** A height layer removes false buildings that no
  tuning of the picture will.
- **Geometry is a filter.** Area and elongation find mistakes quickly.
- **No outline method works everywhere.** Run two and compare them.
- **A person judges.** Know enough to see when a result makes no sense.

## Order of work

1. **Say the target:** the classes, the smallest one, the date, the edge
   accuracy needed, and rules for doubtful cases: roof or foot? Is a lean-to a
   building? Does a road include its verge? **(practice)**
2. **Look at the picture and at what exists** (`wu-imagery`).
3. **Choose the way** (table below).
4. **Do one small piece,** mixed and typical, and look at it over the picture.
5. **Do the rest** with the same settings.
6. **Clean** (`wu-vectors`).
7. **Check, score, report** (`wu-check`). If poor, change one setting at a time:
   threshold first, then size filter, then outline method, then the way itself.

## Choosing the way

| Way | When | Needs | Watch for |
|---|---|---|---|
| **Take an existing layer** | someone has mapped it: official footprints, Overture, OpenStreetMap, Microsoft's | the right to fetch and use it | date (new districts are missing), shift against your picture, false extras |
| **Existing layer, corrected by eye** | mostly there: a few added, gone or moved | you, looking | keep each feature's origin |
| **Trace by eye** | tens to a few hundred features; small, partly hidden or unusual things; kerbs, tracks, edges that need meaning | **no GPU, no model** | tiredness and drift: check pieces against each other |
| **Colour, index or height threshold** | one class stands out: water in near infrared, things above 2 m | GDAL or rasterio, no GPU | shadow passes for water, trees for roofs |
| **Prompt a model** (SAM through samgeo) | many distinct things, no training data | PyTorch, weights, in practice a GPU | names with no look of their own; touching things merge |
| **Ready-trained model** | a common class in imagery like that it was trained on | as above | it was trained on some country and pixel size: test first |
| **Train one** | thousands, one repeated class, fine accuracy | labels covering the variety, a GPU | labels take most of the time |

Start at the top. Mixing is normal: existing buildings, a height layer to
confirm them, new ones by eye.

## Prompts, if a model is available

- **A word** suits things with a look of their own: "car", "building", "tree".
  It fails for things defined by meaning: ask for an empty parking space and
  you get the car park.
- **Points:** many points in one prompt mean *one* object. To get one object for
  each point, use the batch mode. A background point says "not this".
- **A box** suits large, plain shapes. In SAM 3 one box can find everything
  similar; in older versions it means only that object.
- **Existing data makes prompts:** centres or boxes of known footprints.
- In the test he co-wrote (first SAM, zero-shot), overlap with the truth (IoU):

| Target, pixel | Box | Point | Text |
|---|---|---|---|
| House, 0.04 m | **0.86** | 0.55 | 0.80 |
| Building, 0.09 m | **0.54** | 0.53 | 0.51 |
| Tree, 0.20 m | 0.52 | **0.85** | 0.82 |
| Lake, 0.45 m | 0.40 | **0.95** | 0.87 |
| Several classes, 0.50 m satellite | 0.15 | **0.38** | 0.34 |

So match the prompt to the thing, and do not expect much of half-metre satellite
imagery. SAM also tended to take in the shadow beside small objects. These are
one study's figures for an early model; newer ones differ.

## Thresholds

- **Too much found:** raise the confidence, raise the smallest size.
- **Things missed:** lower the confidence; then remove the extras by size,
  shape or height.
- Start at 0.5 and look. Keep the confidence as an attribute, so the choice can
  be changed later without running it all again.

## Training, in short

Labels must cover the variety of the place, dense and sparse, old and new. Tiles
must be several times the size of the thing, so the model sees its surroundings.
Keep test areas apart on the ground: neighbouring tiles share roads, light and
roofs, and a random split flatters the score. Give one-line labels (roads) a
width. Use the version with the best validation score, not the last.
