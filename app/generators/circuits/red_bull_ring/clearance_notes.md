# Red Bull Ring: riding clearance and edge tiles (rage-red_bull_ring, finishing pass 2026-12-13)

> Craft with Claude · © 2026 Nathan Verrill · github.com/nathanverrill/craft-with-claude · MIT License · Not affiliated with, endorsed by or supported by Anthropic, Microsoft or Mojang.

Finishing pass from `app/builds/f1_fix_brief.md`, offline (server stopped, `BRIDGE_OFFLINE=1`).
Rule: 5 blocks of air over anything a rider uses.

## Riding clearance

Scan before, with the improved checker: 61 spots (kept as `app/out/clearance/red_bull_ring_before.json`).
Scan after (`bridge clearance 8686 2586 10539 3977`): 23 spots, all judged not real (below).

### Fixed: 39 spots (and the walls of every slanted Alpine building closed)

| Spots | Kind | What it was | Fix (generator) |
|---|---|---|---|
| 4 | tunnel | the road tunnels under the lap (Red-Bull-Ring-Strasse and the service roads; two run on a diagonal, x 9145..9172 z 3069..3097 and x 10154..10180 z 3227..3253), 4 of air | `track/plan.py` `TUNNEL_AIR = 5`: the floor one lower, the roof stays under the track (it cannot rise: the race surface sits on it), the ramps to grade a few blocks longer. The road in the tunnel is ours, not a mapped height. |
| 25 | opening / gantry | grian's pit building: the garage bays onto the pit lane, 4 high under the white header | `buildings/gen.py` `pit()`: `GARAGE_LIFT = 1`, the course under the header carried up, every floor above (terrace, media floor, race control) and the wing one block higher (credited rage-red_bull_ring) |
| 9 | gantry / bridge | grian's houses, hotel and barns on a slope: the dark oak overhang ring 2-3 over a road or path on the uphill side (x 9197..9221 z 2795..2808, 9393 z 2727, 8905 z 3804, 10111 z 2661, 10088..10094 z 3911..3920, 8717 z 3418, 8766 z 3882) | `buildings/gen.py` `roof()`: `EAVE_AIR = 5`, the ring stops short of a road or path cell (from the survey, or the building's own door path) where it would hang under 5 over it |
| - | (walls) | grian's `boundary()` left a wall on a slant (or an inner corner) touching the outside only at block corners: see-through slits the scan read as open ways into the rooms | `boundary(cells, seal=True)` for house, farmhouse, hotel, apartments, schloss, chapel, barn and shed: the inside cell of every corner gap joins the wall |

All put by `builds/red_bull_ring/clearance_fix.py`: it builds the tunnels and every building with
the old and the new values and puts only the cells that differ, tile by tile (track 3,664 cells in 8
tiles; buildings 84,418 changed and 10,045 no longer built, cleared, in 35 tiles), then compares each
patch: all as wanted. Patches in `app/out/red_bull_ring_clearance/`. The track and building tile
grids on disk are the old ones; a rebuild from the generators has the fixes, a rebuild from the
grids must run `clearance_fix.py` after the buildings pass.

### Left as not real: 23 spots

- **18 spots inside grian's sheds, garages, barns and a farmhouse** (west of the lap, x 8686..8984
  z 3418..3954, and the Party-Stadl 155452047): rooms 2-4 high under the roof (3 high storeys, 2 under
  the eave ring inside), the garage's smooth stone or the shed's coarse dirt floor read as a way. Their
  walls are now closed; the scan still reaches them through the door, one block wide and 2 high: no
  rider fits through it. Rooms, not passages.
- **1 spot at house 568520809** (x 10500..10506 z 3826..3832, east edge): the house cut into the
  hillside, its own door path beside the wall under the low uphill side; a garden path along a wall,
  not a way through.
- **2 spots at the steel bull** (x 9489..9504 z 3523..3536): the space between its legs and under its
  belly, 2 high, over its smooth stone plinth. A sculpture on a plinth; nobody rides under it.
- **1 spot at the covered Start/Ziel stand** 312030921 (x 9768..9778 z 3655, y 158-160): the top of the
  stand's side wall under the edge of its roof, 3 of air. A wall top at the back of the rows.
- **1 spot of bdubs's ground** (x 9981..9983 z 2937..2939): a mossy cobblestone boulder hanging 3 over
  the coarse dirt of the forest floor on a slope. Not a path.

## Edge tiles

Offline: the land outside was already generated, so nothing was force-loaded.
`builds/red_bull_ring/edge_tiles.py` stacks each edge tile's grids in build order (ground, trunks,
crowns, track, buildings, then this pass's clearance patches and lip seals, a later layer winning a
cell), compares with the world and puts back what differs within 16 blocks of the box edge. Plants
that differ from plants are left (bdubs swapped lost two-block plants for one-block ones,
`ground/fix_tall.py`); differences further in are counted, not put.

- 48 edge tiles checked (columns i 0 and 14, rows j 0 and 10): 11 clean, 37 with cells put;
  a second check: all clean.
- 8,923 cells put on the first check. Of these 8,446 were in tile 0,1, whose trunks and crowns
  grids had never gone in (the ground loop's puts failed there during a bridge fault after a server
  restart): the forest of the tile was missing. So the whole trunks (5,241) and crowns (43,320) grids
  of tile 0,1 were put, and the same for interior tile 1,4, found the same way (7,502 + 58,880): both
  compare clean. The rest, 477 cells: spruce fences and farmland states (304), grass turned to dirt
  (77 back to grass, 16 the other way), 23 water cells run in from outside and 4 plants under them.
- The lip (`edge_tiles.py lip`): wherever outside water or lava meets the box edge above the sea, or
  flows in, the inside edge cell is sealed with ground (15 cells: a hillside spring running in on the
  west edge at x 8686 z 3489..3496 y 78..86, a pond at x 8686 z 3633..3644 y 59..61, underground
  water at z 3901 and a lava trickle at x 10140 y 43 on the north edge) and the flowing fluid cut off
  behind it cleared (81 cells). Left: sea-level water against sea-level water along the low edges
  (the sea and rivers outside, fine at y 62), a few sea cells by low beach cells at y 62, and an
  underground lava lake straddling the north edge at x 10003..10006 y 54 (source blocks on both sides,
  in natural stone below our ground).
