---
name: bdubs-texture
description: Use when texturing, weathering or detailing the outside of a Minecraft structure - stone and brick walls, timber and Tudor facades, roofs, chimneys, windows, grime, drip streaks, repairs, colour accents - or when a wall reads as a flat gray blob. BdoubleO100's blocks-as-paint method, with how to express it in generator code.
---

# Texture and weathering

Source: `docs/builders/bdubs.md` (EHRCJM3hiZI, X3gwVZto3cs,
7jT6ryCWGeo, uddG1B_iZEU, O8nGhvr2PXU, NcgfFEEZXNY).

Blocks are paint. Every variation must look caused: by shadow, by
water, by age, by a repair. Variation with no cause is noise.

## Choosing the paint

- Pick the main block for its neighbours: one with close shades on both
  sides. Birch planks run to stripped birch, birch log, then toward
  jungle; stone runs to andesite, light gray wool or concrete, cobble.
- Spruce stairs have few close neighbours (granite, jungle, dark oak):
  fine at distance, jarring up close. Prefer families with small steps
  where people stand close.
- Light gray wool and concrete warm gray stone; wool stairs and slabs
  (2026) bridge andesite and smooth stone.

## Value and shadow

- Dark course under the eaves: the upper storey reads as overhanging.
- Dark blocks at a roof edge: the roof reads brighter and nearer.
- Dark base: deepslate tiles, basalt, polished basalt, acacia log,
  grading up into the wall. It adds height.
- Darker block at a chimney top.

## Weathering with a cause

- **Drip streaks** under every ledge, sill and cornice: dark runs where
  water collects and falls.
- **Roof streaks** down the slope, light and dark, like real roofs.
- **Damp**: moss or grass on a roof where water would pool; mossy
  variants near the ground and next to plants. Moss on a wall needs
  plants, trees or rocks at its foot to explain it.
- **Failed patches and old repairs** (7jT6ryCWGeo): walls mostly stone
  brick, some cracked, mossy at the foot, a little plain stone. One
  patch where the wall gave way, in cobblestone and mossy cobblestone;
  another repaired in deepslate bricks or stone tiles; gravel on a
  chimney.
- **Stucco over brick**: knock holes in a plaster face to show brick
  behind.
- **Brick repair in progress**: stairs and loose bricks on scaffolding.

## Scale the contrast to distance

- Close shades on a large wall make a gray blob from far away. Push the
  highs and lows (lighter and darker bricks, cyan terracotta, light gray
  terracotta) until the brick texture reads at the distance the wall is
  seen from. Up close it will look harsh; that is acceptable on parts
  only seen from far away.
- Texture the faces people see most; the back gets less.
- One colour accent in a gray build (an orange streak, weathered copper
  with mossy stone bricks) does more than many.

## Facade kit

- Divide a tall mass with a timber band between floors.
- Tudor without recessing: dark vertical log strips in the light
  infill, close in colour to the frame. Signs for framing.
- Windows that aren't windows: chiseled bookshelves, looms, redstone
  lamps, composters as blinds, black blocks behind grates; trapdoors as
  shutters.
- Dormer vents: dark blocks set back, a cauldron in front.
- Dark fences on a wall's edge pull the corner in and darken it.
- Barrels, crates and goods outside say what the building holds.
- Buildings sit on rocks; rocks do not grow into buildings. Shape rocks
  so they seem to carry the build.
- Big chimneys suit anything.

## In generator code

- **Value field per face.** For each wall cell compute a darkness value
  from causes, then index a dark-to-light palette list:
  `d = base + k_eave*under_eave + k_foot*max(0, 1 - h/foot_h) +
  k_drip*drip(x, y, z) + blob(x, y, z)`. Clamp, then
  `palette[int(d * (len(palette) - 1))]`.
- **Drips.** For each ledge cell, walk down the face; darken with a
  falloff over a few blocks, and give each column its own length from a
  seeded hash so streaks are ragged, not a band.
- **Vertical streaks.** Use anisotropic noise: low frequency along the
  wall, a much longer wavelength in y, so patches run down the face.
- **Brick courses, not scatter.** Walk each course left to right in runs
  of 1 to 3 cells; pick the run's variant once; offset run starts on
  alternate courses. Bias the variant by the value field.
- **Patches.** Threshold a low-frequency noise field to choose one or
  two failure patches per wall; fill them from the repair palette, with
  a ragged edge (noise on the threshold).
- **Contrast knob.** Keep the palette spread as a named constant tied to
  the expected viewing distance, so a review can widen it for far walls
  and narrow it for close ones.
- **3x3 check.** After texturing, scan each face for 3x3 windows of one
  block and report them.
