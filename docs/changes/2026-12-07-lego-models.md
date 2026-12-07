# LEGO models, designed in real parts

> Craft with Claude · © 2026 Nathan Verrill · [github.com/nathanverrill/craft-with-claude](https://github.com/nathanverrill/craft-with-claude) · MIT License · Not affiliated with, endorsed by or supported by Anthropic, Microsoft or Mojang. LEGO is a trademark of the LEGO Group, which does not sponsor, authorize or endorse this project.

## What changed

- A LEGO model is its own build, designed in real parts with no Minecraft: a brick file
  (`.brick`) places parts (`part 3039 Red 0 13 0 front`) or fills floors and walls with the fewest
  parts (`fill plate White 0 0 0 7 7` is one 8 x 8 plate), in studs across and plates up.
- `bridge lego <file.brick>` checks it (parts and colours known, no overlaps, every part held by
  studs to the rest) and writes an LDraw model, a BrickLink wanted list, a parts list and front,
  side and top pictures (`app/bridge/lego.py`). It needs no server.
- The catalogue: bricks 1 x 1 to 2 x 10 and 1 x 16, plates 1 x 1 to 8 x 16, tiles, 45 and 30 degree
  slopes, round 1 x 1s, the jumper plate and a brick with a side stud, in 33 solid and 6
  transparent colours. Slopes carry studs only on their high row; tiles have none.
- `fill` starts each layer from the other end, so a wall's joints overlap and it holds as one piece.
- Turning a Minecraft build into a brick file stays as a starting point (`app/bridge/lego_convert.py`:
  a grid, a `.nbt`, `--build "#N"` or `--box`); it reads the world as last saved when the server is
  not running.
- A plugin, `brick-builders`, with seven LEGO builders, each from published sources in
  `docs/lego/`: Deepak Shenoy (real buildings), Nathan Sawaya (sculpture), Jamie Berard (modular
  street buildings), Paweł "Sariel" Kmieć (vehicles and machines, mechanism-led proportions),
  Jason Allemann (small story scenes), Allan Bedford (fundamentals, scales and strength) and Tom
  Alphin (architectural styles and parts). All load the shared skill `brick-model`.

## Sources

- Part numbers, sizes, slope directions and origins: the LDraw parts library's own files.
- Units and axes: the LDraw file format (stud 20 LDU, plate 8, brick 24, -y up).
- Colour codes: LDraw's LDConfig and BrickLink's colour guide (transparent colours' BrickLink ids
  from a summary of that page).

## Verified (2026-12-07)

- 302 tests pass: parts by name and number, a 3 x 3 slab as one plate, staggered walls holding as
  one piece, overlaps and loose parts found, studs only where a part has them, LDraw placement
  of turned bricks and slopes, the lists, and a Minecraft grid converted with no server.
- A hand-written tower (22 parts) checks as one piece and its pictures show it as written.

## Not yet verified

- No `.ldr` has been opened in BrickLink Studio or LeoCAD, and no wanted list uploaded.
- The tiles' heights other than 1 x 1 are the standard plate height; their LDraw subfiles were not read.
- Half-stud offsets (jumper plates) and side studs are placed but not modelled as connections.
- None of the seven agents has built a model yet. Their sources vary: Shenoy, Sawaya and Sariel
  have their own words in depth; Bedford rests on one sample chapter, his book's contents and
  reviews; Allemann on blog posts and three interviews; Alphin's parts and colours for six of
  his seven styles are working choices.
