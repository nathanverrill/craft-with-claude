# Real LEGO models from builds

> Craft with Claude · © 2026 Nathan Verrill · [github.com/nathanverrill/craft-with-claude](https://github.com/nathanverrill/craft-with-claude) · MIT License · Not affiliated with, endorsed by or supported by Anthropic, Microsoft or Mojang. LEGO is a trademark of the LEGO Group, which does not sponsor, authorize or endorse this project.

## What changed

- `bridge lego` turns a grid, a `.nbt`, a box of the world or a build from the list into an LDraw
  model (`.ldr`), a BrickLink wanted list and a parts list (`app/bridge/lego.py`).
- Two scales: a block as a 1 x 1 brick, or as 2 x 2 studs and a brick plus two plates (a 16 mm cube).
- Layers merge into the largest of 11 bricks or 11 plates (1 x 1 to 2 x 8), crossing direction
  every layer, on a base of plates; it reports how many separate pieces the model falls into.
- Colours: 33 solid and 6 transparent LEGO colours, the nearest by perceived colour.

## Sources

- Part numbers: the LDraw parts library (each part file's own name line). Plate 1 x 2 is `3023`
  (the LDraw file now points to `3023b`).
- Units and axes: the LDraw file format (stud 20 LDU, brick 24, plate 8, -y up); the long side
  of 3001 and 3010 lies along x, read from their part files.
- Colour codes: LDraw's LDConfig (code and RGB) and BrickLink's colour guide (id). The BrickLink
  ids of the transparent colours were read from a summary of that page, not its text.

## Verified (2026-12-07)

- 299 tests pass, including every stud of a random layer covered once in its own colour.
- The Buddha and Williams car from world-v9 export as 463 parts in 16 colours (brick scale,
  12 x 18 x 19 cm), and 20 separate pieces (the floating scarf and leaves among them).

## Not yet verified

- The `.ldr` has not been opened in BrickLink Studio or LeoCAD, and a wanted list has not been
  uploaded to BrickLink.
- Leaving out hidden cells (`--hollow`) can leave a roof with nothing under it, so it is off by default.
