---
name: scar-terraform
description: Use when building or reshaping large landforms in Scar's style - custom mountains, cliff faces, peaks, volcanoes, cliffs wrapped around a plaza, waterfalls, riverbanks, lagoon and sea floors - or when shading terrain for contrast. Scar's top-down shaping, natural-line rules, histogram value shading, atmospheric perspective and wet-to-dry bank gradients, with block palettes.
---

# Mountains, cliffs and water edges

Source: `docs/builders/scar.md` (SlFH-UYTsXg, YTUwquhASsw,
LNNLv67ZYm8, haCEOeLA66E, ajR2kX8n3xs, 88ODAMKW4K4, bT2cmunUDgA,
fGY2g0jMsVo, yVAunglEXmA).

## Shaping

- **Outline first.** Ring the focal build with a guide wall (an oblong,
  never a straight run), then grow the landform out from it so the build
  is integrated, not floating (YTUwquhASsw).
- **Top down.** Set the summit height as a platform, then work the
  slopes down. Widen the top edges so a build on the summit is not on a
  pedestal (SlFH-UYTsXg).
- **Every face different.** A drop-off, then a smooth roll, then a
  gradual slope; never the same line twice along an edge. One side
  steep with rock, the back tapering straight down. A tip or peninsula
  slightly higher so the form reads from above (SlFH-UYTsXg).
- **Dirt over stone.** At the lip, dirt overhangs as eroding soil; behind
  it a stone layer that arches in and back out into dirt, so the
  underlayer shows (SlFH-UYTsXg). Grass only on top: replace grass that
  hangs below the lip with coarse dirt (SlFH-UYTsXg).
- **Natural order.** Dirt clings where it can; water carves stone at the
  foot (LNNLv67ZYm8). Cliffs can wrap a round plaza with a meandering
  stair up the face and lagoons at the foot (LNNLv67ZYm8).
- **Placement.** A volcano or peak goes where its neighbours do not
  dwarf it; leave room under it for later cliffs and tucked-in
  buildings (yVAunglEXmA).

## Value

- **Histogram rule** (haCEOeLA66E): darkest shadows at the base, then
  lighter shadows, midtones, and the top highlight on the focal build.
  Palette used: blackstone (deepest) → mud → mushroom stem → wool,
  diorite, smooth stone → quartz (highlight).
- **Atmospheric perspective** (ajR2kX8n3xs): darker grays low, lighter
  grays high so peaks fade into air and read taller; greens and browns
  low for contrast; calcite, snow and diorite near the top.
- **Damp cliffs** (88ODAMKW4K4): mossy cobblestone, cyan terracotta [?],
  dark gray concrete; light gray concrete and wool highlights. Extra
  moss low where water gathers and around waterfalls.
- **Green peaks** (bT2cmunUDgA): deepslate and tuff in the shadows,
  stone and mud midtones, green and lime terracotta, green concrete and
  moss in several shades above.
- **Volcano** (yVAunglEXmA): stone, terracotta, basalt.

## Water

- **Bank step-down**: replace sand and dirt with a stepped gradient of
  deepslate and mud into the deep part, not plain black (bT2cmunUDgA).
- **Wet to dry**: mud at the water → packed mud → coarse dirt inland
  and uphill; granite in the bank wall (fGY2g0jMsVo).
- **Lagoon floors**: smooth off the edges where sand drops away, carry
  sand into the bottom, darken the deepest part; seagrass, dripstone
  pointing up, sunken dead logs (88ODAMKW4K4).
- **Waterfalls**: break the fall into steps so it tumbles; moss heavy
  around it (88ODAMKW4K4).
- A stream around a raised landform ties it to the surrounding ground
  (SlFH-UYTsXg).

## In generator code

- Build a heightmap from the outline outward: distance from the guide
  ring sets base height, plus low-frequency noise per face, plus a
  per-side profile (steep, roll, taper) chosen from a short list so
  neighbouring segments never share a profile.
- The value index is a function of height above the base and distance
  to the focal build: `idx = f(height_frac) + g(1 - dist_to_focal)` plus
  smooth noise, clamped into the palette list. That puts the brightest
  blocks at the top nearest the focal build.
- Overhang lips: at cells where the surface slope exceeds a threshold,
  place dirt one or two cells proud of the stone behind it; set the cell
  under a lip to coarse dirt, never grass.
- Bank gradient: index by distance to the nearest water cell (BFS over
  the surveyed water mask), wet blocks at 0.
