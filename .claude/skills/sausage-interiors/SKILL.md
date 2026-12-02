---
name: sausage-interiors
description: Use when furnishing, decorating or generating the inside of any room in Mythical Sausage's style - seats, couches, tables, beds, shelves, kitchens, bathrooms, libraries, workshops, wallpaper on double-thick walls, room dividers, rugs, indoor and hanging planters. Furniture made from blocks used against their purpose.
---

# Interiors and furniture

Source: `docs/builders/sausage.md` (TDD6-oin84k, wlIluLJmn_k,
2zm7eKlK5bw, oUHPny1wJjQ, fq79bUXR5no, 1R6zyIN_rzo).

The idea: furniture is everyday blocks used against their purpose, and
one swapped block makes a new piece. Mix variants in a room.

## Seats

- An unlit campfire is the cushion. Back: a trapdoor (or a sign).
  Arms: trapdoors (or signs). Raise on trapdoors for a high chair.
- Couch: campfires in a row or an L, trapdoors under for height and
  behind for the back.
- Snow layers as cushions; banners on trapdoors behind as soft backs.
- Anvils for a heavy Nordic or dwarven seat. A throne is a built-up
  campfire seat.
- Mix trapdoor woods (spruce and oak read best) between legs and arms.

## Tables, beds, storage

- Table: barrels as legs, trapdoors round, pressure plates as plates,
  cakes and sea pickles (candles) on top. Dining table: four of one
  block with a light under glass in the centre.
- Desk with storage over it, doubling as a bunk. Loft bed on barrels
  over a desk, trapdoor ladder.
- Bed canopy of looms, slabs, trapdoors and stairs; barrel nightstands.
- Shelves: upside-down stairs, slabs, fence posts, full blocks;
  bookshelves mixed with sideways looms (empty shelves) and barrels.
- Closet: two barrels, slabs, trapdoors, a door.
- Junk (barrels, chests) under the stairwell.

## Kitchen and bathroom

- Stove: a campfire two blocks under a smoker or blast furnace.
- Cabinets: trapdoor sides, a barrel on top. Grill: unlit campfires.
- Vegetables on the counter: farmland with carrots or potatoes, on
  every other counter block.
- Sink: waterlogged stairs turned round, a tripwire hook tap; or a
  cauldron with a lever over it.
- Floors: a checkerboard of two polished stones, or two woods.
- Bathroom: quartz with snow layers, wool, stacked banners as towels,
  a button-released shower.

## Walls, floors, dividers

- **Double-thick walls** so the inside carries its own wallpaper:
  sideways looms as a baseboard, a stair course, planks, then
  terracotta; or stripes of two stripped woods under a lining.
- **Rugs:** carpet over lecterns gives a raised edge; wool one lower
  where carpet will not sit; dead coral blocks as a shaggy rug
  (waterlogged under trapdoors to keep the colour).
- **Dividers that keep the sightline:** fences and gates to the
  ceiling, bamboo, sugar cane in waterlogged slabs, stacked trapdoors,
  leaf blocks, a broken library (looms, bookshelves, barrels, pots).
- Dress a painting with buttons round it.
- A fish tank: fences, barrels, looms with buttons, coral and sea
  pickles inside.

## Plants indoors

- Composter planter: fill almost to the top, a leaf block on it.
- Potted tree: a flower pot with a dead bush, cactus, fern or bamboo,
  a leaf block on top; fences branching to more leaves for a bigger
  plant.
- Raised beds on scaffolding; a note block as a wicker basket; a
  cauldron, hopper or anvil holding up a bush.
- Hanging planter: a trapdoor-ringed grass block under upside-down
  stairs, a hopper with an iron bar below, a berry bush or jungle
  sapling hanging from it.
- Sea pickles on a leaf block read as fruit.

## In generator code

- Write each kit piece as a small function returning cells relative to
  an anchor and a facing: `campfire_seat(back="trapdoor", arms=None)`.
  A room picks pieces from a named list with a seeded RNG and rejects a
  repeat of the previous piece, so variety is built in.
- States carry the trick: `campfire[lit=false]`;
  `composter[level=7]` (8 is the bone-meal state);
  `loom[facing=...]` turned so the side faces the room;
  `oak_stairs[half=top]` for shelves and trims; `waterlogged=true` on
  stairs, slabs and trapdoors for sinks and coral rugs.
- Place supports before what sits on them, and hanging pieces from the
  ceiling down (see `mc-generator`).
- Item frames, paintings and armor stands are entities: summon them
  and keep the count in a constant.
- Blank signs serve as arms or slats.
- The piston bar stool depends on redstone; leave it out of
  generators.
