# Interlagos: riding clearance and edge tiles (bdubs-interlagos, finishing pass 2026-12-13)

Craft with Claude · © 2026 Nathan Verrill · github.com/nathanverrill/craft-with-claude · MIT License · Not affiliated with, endorsed by or supported by Anthropic, Microsoft or Mojang.

Finishing pass from `app/builds/f1_fix_brief.md`, offline (server stopped, `BRIDGE_OFFLINE=1`). Rule: 5 blocks
of air over anything a rider uses.

## Riding clearance

Scan before, with the improved checker (`bridge clearance -21072 32509 -19805 34160`): 29 spots (kept as
`app/out/clearance/interlagos_before.json`). None over the race surface: the lap and the pit lane were clear.
Scan after: **8 spots**, all judged not real (below).

### Fixed: 21 spots

| Spots | Kind | What it was | Fix |
|---|---|---|---|
| 11 | tunnel / bridge / gantry / opening | keralis's pit building: the white header over each garage door onto the pit lane at h 5, 4 of air over the garage floor (x -20686..-20620, z 33545..33800) | `buildings/gen.py` `pit()`: `GARAGE_AIR = 5`, the door runs up to the slab (h 6); credited bdubs-interlagos |
| 4 | tunnel / bridge | keralis's filling station roofs (the Shell on the north-west, the Ipiranga on the north edge, two unbranded): deck at y0 + 5, 4 of air | `buildings/gen.py` `fuel_canopy()`: `CANOPY_AIR = 5`, deck and fascia one higher, posts one longer (the docstring already promised 5) |
| 6 | gantry | scar's trees: dark oak branch logs 2-3 over paved yards (brown terracotta, andesite, smooth stone paving at x -20106 z 33780, -20442 z 33988, -20449 z 33988, -20075 z 33735, -20711 z 33897, -20475 z 33986) | one-off: the logs and leaves within 5 over the paving cut (77 cells in 4 tiles). Tree sites are global in the ground generator; a rule there for every branch over yard paving would have cut 2,886 limbs of the street trees, which the checker counts as canopy, so it was not made. A rebuild of the ground must run the trim again |

All put by `builds/interlagos/clearance_fix.py`: pit and canopies built with the old and the new values, only
the 2,982 cells that differ put (tiles 0,9 1,9 2,3 2,8 3,0 3,7 3,8 3,9 3,10); the tree trims read from the world.
Every patch compared clean. Patches in `app/out/interlagos_clearance/`. The building tile grids on disk are the
old ones: a rebuild from them must run `clearance_fix.py` after the buildings pass.

### Left as not real: 8 spots

- **5 spots in keralis's São Paulo houses** (8589309 at x -21031 z 33272; 619316167 at x -21065 z 33531;
  619083565, three spots, x -20463..-20447 z 32644..32649): the 2-high rooms under a 3 m storey's ceiling or a
  clay or fibre roof. The walls run diagonally, so the scan sees gaps a player cannot pass. Rooms, not ways.
- **1 marshal post** (bdubs's track, x -20714 z 33182, y 181): the inside of the 3x3 booth under its slab roof,
  2 high. A shelter for the marshals that nobody rides through.
- **2 spots under scar's trees in the woods** (x -20694 z 34071 on the south edge, x -20146 z 33541 by the
  infield): branches 2-3 over coarse dirt, rooted dirt and leaf litter, not a path. The paved cells at the
  second spot were trimmed.

## Edge tiles

The land outside was already generated (`generators/edge_rings.py`); nothing was force-loaded.
`builds/interlagos/edge_tiles.py check` stacked each edge tile's grids in build order (deep, ground, dams,
trunks, crowns, track, buildings, then this pass's clearance patches), compared the stack with the world, put the
diff within 16 blocks of the box edge and compared again.

- 42 edge tiles checked (columns i 0 and 9, rows j 0 and 12): 29 clean, 13 fixed (tile 0,0 in a first run), every after-compare clean,
  and nothing further in differed.
- 41,365 cells fixed (3,097 in a first run of tile 0,0), all on the west edge. Nearly all underground: andesite,
  diorite, tuff and granite blobs, gravel, dirt, clay and a few ores from the outside generation reaching into
  the fill (about 27 % below y 0, the rest at y 0-61, 32 cells at y 62 and up).
- `edge_tiles.py lip --seal`: five springs (four water, one lava) in the newly generated cliff just west of the
  box ran onto the edge ramp (x -21072 at z 32686, 32784, 32939, 32943, 33893). Each was sealed with a stone
  block inside the box at the lip, and the 56 fluid cells that had run in were cleared; one more stone under
  the seal at z 33893, where it hung one block over the edge road (now a 2-high stone against the cliff at the road's outer edge). A scan afterwards finds no fluid at the lip.
