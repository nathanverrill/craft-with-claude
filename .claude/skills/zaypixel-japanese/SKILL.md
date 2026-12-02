---
name: zaypixel-japanese
description: Use when building or generating a Japanese-style house, veranda, gate or torii in Zaypixel's style - white plaster walls between red or dark pillars, raised floors and verandas, shoji screens from banners or trapdoors, banner lattice panels, deepslate-tile or dark-prismarine roofs with kicked-up eaves and rafter tails, round windows, and the red gate and lamp kit.
---

# Japanese houses, gates and torii

Source: `docs/builders/zaypixel.md` (oq8x9km8wRA, b9I_SGcpkts,
2tw68Loxudg). Read from video frames; identifications marked [?] in
the catalog are uncertain.

## Two palettes

| Part | A: plaster and red (oq8x9km8wRA) | B: sandstone and teal (b9I_SGcpkts) |
|---|---|---|
| Base | cobblestone, 2-3 high | dark oak log stilts on chiseled stone bricks |
| Pillars | stripped mangrove log (red) | stripped dark oak log |
| Walls | mushroom stem | smooth sandstone, dark oak planks low |
| Floor | spruce planks, slab edge | spruce planks, dark oak slab |
| Screens | brown banners on spruce trapdoors | acacia trapdoors open in a grid, orange stained glass behind |
| Roof | deepslate tiles, tile stairs and slabs | dark prismarine stairs and slabs, dark oak verge and ridge |
| Courtyard | gravel, stone, tuff, mossy cobblestone | podzol paths, rock garden in water |

Both use spruce as the warm wood and keep the walls a single flat
block: the pillars and screens are the pattern.

## Structure

1. Raise the floor one to two blocks on a plinth or stilts.
2. Run the floor two rows past the walls and finish the edge with
   slabs: that strip is the veranda (engawa). Steps from spruce stairs,
   posts under the veranda from dark oak logs.
3. Pillars at every corner and both sides of each opening, full height,
   in the accent wood. Walls fill between, flat.
4. Openings are wide: whole bays of sliding screens rather than small
   windows.
5. Two storeys take a second, smaller core with its own roof and a
   lower skirt roof around the ground floor.

## Screens and lattice

- **Banner shoji.** Brown banner + white paly + brown fess: a paper
  screen with wooden bars. Hang on spruce trapdoors (closed, upright)
  to make sliding doors and window screens.
- **Banner lattice.** Black banner + light gray paly + black field
  masoned + white bordure indented + black bordure + black fess: a dark
  fretwork panel for parapets and gate posts.
- **Trapdoor shoji.** Acacia trapdoors flipped open against a dark wall
  in a 2-wide grid; orange stained glass behind if light should come
  through.
- **Round window.** A circle cut through a plaster wall with stairs
  around its rim.

## Roof

1. Edges first: verge stairs up both gable ends, eave line along the
   bottom, a ridge beam. Darker than the surface (dark oak on teal,
   deepslate tile on itself with a beam under).
2. Fill the surface in stairs, slabs on the shallow rows.
3. Kick each eave corner up one block.
4. A row of dark blocks one apart under each eave as rafter tails
   (dark oak fence or trapdoor [?]).
5. A horizontal dark beam across each gable.

## Gate, torii, lamps

- **House gate.** Two red pillars about 5 tall on red bases, a short
  tiled roof over them, lattice banners on the posts; a low plaster
  wall on a cobblestone base runs off each side with dark oak fence
  infill.
- **Torii over a path.** Red nether brick wall posts on dark prismarine
  bases, a red nether brick lintel of stairs and slabs, a dark
  prismarine slab band under it, lanterns hanging from the lintel.
- **Path lamp.** A redstone lamp boxed in spruce trapdoors on a dark
  oak log, a redstone torch under it to keep it lit.
- **Paved path.** Sunk one block, stone bricks with chiseled stone
  bricks and cobblestone set in, bamboo crowding the edges.

## In generator code

- Hold the house as a list of bays: each bay is `(width, kind)` with
  kind in `wall`, `screen`, `window`, `open`. Place a pillar at every
  bay boundary, then fill each bay by kind; this keeps pillars regular
  without hand-placing them.
- Veranda: `floor_box = plan.expand(2)`; the outermost ring is slabs
  (`type=bottom` or `top` to match the floor height).
- Roof: compute the verge and eave cells first and write them with the
  edge block; only then fill the surface, skipping cells already set.
  Kick-up: at each eave corner add one stair a block higher, facing out.
- Banners need block entity data for their patterns; write them with
  `setblock ... [rotation=N]{patterns:[...]}` (or the wall banner with
  `facing`) and check the pattern syntax for the server version.
  Banners on trapdoors are wall banners on a trapdoor's face: place the
  trapdoor first.
