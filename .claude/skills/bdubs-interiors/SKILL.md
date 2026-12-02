---
name: bdubs-interiors
description: Use when laying out or decorating the inside of a Minecraft building - room division, double walls, ceilings, windows from inside, stairs between floors, storage, furniture, large halls - or when deciding how a workshop, farm or industrial building shows what it does. BdoubleO100's interior method and his form-over-function rule, with how to express them in generator code.
---

# Interiors and form over function

Source: `docs/builders/bdubs.md` (H-OGAQNBaMA, O8nGhvr2PXU,
Lf4qwj55gWg, 7jT6ryCWGeo, uddG1B_iZEU).

Every space has a purpose. Dividing the floor is what makes decorating
easy.

## Layout

- **Divide first**: entry, bedroom, table, kitchen, store. Even a small
  house gets three or four zones.
- **Double walls** where there is room: the inner layer is wallpaper or
  paint. Count the thickness when placing rooms, doors and stairs.
- **Windows after rooms**: lay out the interior, then cut the windows
  where the rooms want them. Double windows (trapdoor plus glass, or
  trapdoor plus fence) fog the view in and add depth outside.
- **Floors** at least 5 apart, leaving one layer for the floor above and
  one for the ceiling below.
- **Ceilings**: slab beams across, or a trimmed edge for a tray ceiling.
  A white ceiling makes a room feel taller and brighter.
- **Stairs**: decide where you arrive upstairs, then work down. Wrap a
  corner, use a spiral in a tight spot, or push the stair into an
  outside tower that also improves the exterior. Never leave a second
  floor with no real stair.
- Trapdoor walls where space is tight.

## Decorating

- **The 3x3 rule**: no area larger than about 3x3 of one unbroken
  texture. The allowance grows with the room; small rooms are packed,
  large ones can breathe.
- **Big halls**: raise the wainscot, checker the floor, add rugs, cut
  the hall into smaller rooms, and scale paintings to the wall.
- **Storage everywhere** in small amounts (barrels and chests in each
  room), never a wall of chests.
- **Look for second uses**: a banner as a towel, a lever as a cleaver,
  rails, cauldrons, the underside of a smithing table as a ceiling.
  Search the whole block list slowly.
- Small odd spaces (a closet under the stair, a 2x4 nook) make a
  building memorable.
- Corner fireplaces.

## Form over function

- Hide the efficient machine (basement, hollow hill, behind a wall).
  Where people walk, show a decorative version of the process: drying
  racks of trapdoors and bamboo for a bamboo farm, fake machines with
  gears in a works.
- **A trade house displays its goods**: planks, a ladder and a half-made
  door in a wood shop; a smoker and a meat store at the butcher; paper
  and sugar with the reed worker; flint and bows at the fletcher. Best
  of all is form and function together (a shovel station grinding
  gravel for flint).
- Make the thing in the building that deals in it.
- Industrial storage: tall shelves of barrels and chests, gangways,
  skylights; the building can stand on stilts over its machine.
- Goods outside and overhanging the street show what is inside.

## In generator code

- **Room split.** Divide the footprint with a seeded binary split,
  rejecting rooms under 3x3 inside; assign each room a purpose from the
  building's trade, then place furniture from that purpose's kit.
- **Wall layers.** Generate the shell and the inner wallpaper layer as
  separate passes; compute the interior box from the inner layer so
  rooms, doors and stairs never land inside the wall.
- **Stair from the top.** Choose the landing cell on the upper floor,
  then walk the stair down and around until it reaches the lower floor;
  fail the build if it cannot, rather than dropping the stair.
- **Ceiling pass.** Beams every N cells (N a constant) across the short
  span, or a one-block step-down trim round the edge.
- **3x3 audit.** After decorating, scan floor, walls and ceiling for
  3x3 windows of one block and report them for a review.
- **Kits as data.** Keep each trade's display kit (blocks, states,
  offsets) in a table, so a new trade is a new row, not new code.
