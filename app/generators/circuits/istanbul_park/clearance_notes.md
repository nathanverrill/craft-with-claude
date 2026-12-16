# Istanbul Park: riding clearance and edge tiles (rage-istanbul_park, finishing pass 2026-12-13, offline)

Finishing pass from `app/builds/f1_fix_brief.md`, server stopped, every command with `BRIDGE_OFFLINE=1`.
Rule: 5 blocks of air over anything a rider uses.

## Riding clearance

Scan before (improved checker, `bridge clearance 15749 7456 17822 9341`): 75 spots (kept as
`app/out/clearance/istanbul_park_before.json`). Scan after: 23 spots, all judged not real (below).

### Fixed: 52 spots

| Spots | Kind | What it was | Fix |
|---|---|---|---|
| 44 | tunnel / gantry / opening | zonex's pit building: every garage door onto the pit lane, 4 high under a quartz lintel at h 5 (the garages inside already had 5) | `buildings/gen.py` `pit_istanbul()`: `GARAGE_OPEN = True`, the front opens to the slab, 5 of air, the red line at h 6 is the door head (fixed by rage-istanbul_park) |
| 4 | bridge / gantry / tunnel | rage's three covered footbridges over the lap (turn 2, back straight, turn 8): 4 of air under the slab ceiling | `track/plan.py` `footbridge()`: `FOOT_AIR = 5`, floor one higher, stair towers one taller |
| 2 | tunnel | rage's two map tunnels under the track (x 16194 z 8777, x 17197 z 8538): 4 of air | `track/plan.py` `tunnels_and_culverts()`: `TUNNEL_AIR = 5`; the roof sits right under the track, so the tunnel floor and its ramps go one lower (a derived floor, not a mapped road height) |
| 2 | gantry | synn0's trees: limbs 2-3 over a road (x 16611 z 9100) and a farm track (x 17750 z 7790) | one-off: logs, leaves and fences within 5 over the way cut (27 cells; trunk columns left). Tree sites are global in the ground generator, so a ground rebuild brings these limbs back |

All put by `builds/istanbul_park/clearance_fix.py`: it builds the pit building and the track plan with
the old and the new values (the old plan reproduced `track/plan.pickle` exactly) and puts only the
cells that differ, tile by tile, after checking the world still held the old block in each (it did in
all): pit 276 cells in tiles 4,11 5,11 6,11 7,11; track 5,577 cells in 3,10 7,7 7,10 8,10 11,8 12,4;
trees 27 cells in 6,12 15,2. Every patch compared clean on the first put. Patches are in
`app/out/istanbul_park_clearance/`. The building tile grids and track tile grids on disk are the old
ones; a rebuild from the generators has the pit, footbridge and tunnel fixes, and `clearance_fix.py`
must run after the buildings pass for the two trees. `track/plan.pickle` is the old plan: rebuild it
(`plan.py`) before regenerating track tiles.

### Left as not real: 23 spots

- **1 spot, the sky-bridge gallery** between the two towers (x 16353..16687, y 129-131, 14,145 cells,
  2-3 of air): a glazed pedestrian gallery 27 m up at the towers' fifth storey, closed glass sides,
  reached only through the towers. A room, not a passage anyone rides.
- **1 spot in the east tower** (x 16677..16684 z 8886..8891, y 135): a storey inside the tower.
- **21 spots under synn0's trees** (oak and dark oak, x 15776..17647): limbs 2-4 over the coarse dirt,
  rooted dirt and packed mud of scrub and litter under the trees and at stream banks, 4 to 390 m from
  any mapped road or track. The checker counts coarse dirt and packed mud as path blocks; here they are
  ground texture, not ways.

## Edge tiles

The land outside was already generated (`generators/edge_rings.py`); nothing was force-loaded.
`builds/istanbul_park/edge_tiles.py` stacked each edge tile's grids in build order (deep, ground,
trunks, crowns, track, buildings, then the clearance patches), compared the stack with the region
files, put the diff within 16 blocks of the box edge and compared again.

- 60 edge tiles checked (columns i 0 and 16, rows j 0 and 14): all 60 had spill, all fixed, every
  after-compare as wanted; nothing further in than 16 blocks differed.
- 139,560 cells fixed: north edge 56,236, east 48,471, south 31,825, west 3,028. All underground:
  stone (102,213) and deepslate (37,345) of the fill that the outside land's generation had overwritten
  with its own caves and ore blobs reaching in (37,345 below y 0, 101,549 at y 0-59, 666 at y 60+),
  and 2 short grass. No water, trees or anything on the surface had come in.
- A second pass over all 60 (`app/out/istanbul_park_edge_verify.log`): VERIFY
