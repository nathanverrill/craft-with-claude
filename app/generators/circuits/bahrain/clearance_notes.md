# Bahrain: riding clearance and edge tiles (rage-bahrain, finishing pass)

## Riding clearance (5 blocks of air)

Before: 138 spots (`app/out/clearance/bahrain.json`), 137 with 4 of air, one with 2.
After: 1 spot (rerun of `bridge clearance 21502 10073 22911 11878`).

### Fixed: 137 spots, all in the generators

| Spots | Kind | What it was | Fix | Generator |
|---|---|---|---|---|
| 4 (spots 9, 11, 12, 13) | tunnel | the two service tunnels under the lap (x 21836 z 10614, x 22125 z 10665) and the drag strip tunnel (x 21950 z 11530) | `H` 4 -> 5 in `tunnels_and_culverts`: the roof stays right under the track (which keeps its real height), the floor goes one block deeper and each ramp one step longer | `track/plan.py` (plan cache updated) |
| 87 (spots 1-6, 14-94) | bridge / tunnel | keralis's car-park shade sails over the parking bays west of the main straight | `clear` 5 -> 6 in `shade()` | `buildings/gen.py` |
| 3 (spots 7, 8, 10) | tunnel | open roofs on posts (`building=roof`: by the Sakhir Tower, west of the pit lane, the east tip) | roof one higher (`y0 + 6`), posts lengthened | `buildings/gen.py` `canopy()` |
| 43 (spots 95-137) | opening / gantry | pit garage doors onto the pit lane (the lintel at h 5), including the podium bays | the lintel taken out: the door opens to the h 6 slab, 5 of air | `buildings/gen.py` `pit()` |

Tiles re-put (only the cells the generators now change, then `bridge compare`, all clean):
track carve in tiles 2,4 4,4 5,4 3,11; buildings tiles 0,1 0,2 0,3 1,1 1,2 1,3 1,4 2,1 2,2 2,5 2,6 2,7 2,8 3,3 8,1.
The track tiles were not put whole because a whole track tile clears 6 blocks over the surface and would
cut the podium and other later work. The building tile grids on disk are regenerated with the fix
(tile 6,13 kept as built: regenerating it moved one lamp post, unrelated to this pass).

### Left as not real: 1

- x 22101..22112 z 11624, 2-3 of air: the inside of a 13 x 3 one-storey building (way 1487606638,
  keralis `modern`), a one-block-wide room between two glass walls with a two-high door at its east end.
  A room inside a building, not a way anyone rides through.

## Edge tiles

The land in a ring one chunk wide outside the box was generated in 28 force-loaded stretches, each
released afterwards; no force-loaded chunks are left in the world.

- 50 edge tiles checked (rows j 0 and 14, columns i 0 and 11), 179 layer grids, in build order
  (deep, ground, trunks, crowns, then buildings; no track tile lies on the edge).
- 34 tiles differed. 40,864 cells of spill fixed (put the diff, then compared clean), nearly all
  ore, granite, diorite, andesite, tuff, gravel and dirt blobs reaching into the deep and ground
  layers along the east edge (tiles 11,0..11,14 and 10,0), and a few along the south edge.
- Left on purpose (by build order, the later layer wins): 2,144 ground cells under keralis's
  car-park and path paving (tiles 0,1 0,2 0,3 0,9 0,10 2,0) and 19 trunk tops under scar's
  crowns. The fix pass put these back to ground for a moment and the building and crown puts restored
  them; the building layer of every edge tile compares clean.
- One leftover status beacon was cleared.
