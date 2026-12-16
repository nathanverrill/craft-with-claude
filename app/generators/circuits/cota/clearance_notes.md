# COTA: riding clearance and edge tiles (rage-cota, finishing pass 2026-12-13, offline)

Finishing pass from `app/builds/f1_fix_brief.md`, run with the server stopped (`BRIDGE_OFFLINE=1`).
Rule: 5 blocks of air over anything a rider uses.

## Riding clearance

Scan before, with the improved checker (`bridge clearance -34834 8218 -32407 9863`): 30 spots (kept as
`app/out/clearance/cota_before.json`). None was over the race surface or the pit lane: the lap, the
start gantry and rage's footbridges were all clear. Each spot was traced to the generator whose block
forms its ceiling (every zonex building generated again and matched cell by cell against the ceilings;
bdubs's trees checked against the mapped ways in the ground generator's map).

Scan after: 28 spots, all judged not real (below).

### Fixed: 2 spots, in zonex's generator (`buildings/gen.py`, credited rage-cota)

| Spots | Kind | What it was | Fix |
|---|---|---|---|
| 2 (6, 29) | bridge | the two `building=roof` canopies on posts by the Tiger Mart (x -34562..-34545 z 9530..9553): a flat dark oak roof with 4 of air over the smooth stone forecourt | `CANOPY_AIR = 5` in `canopy()`: posts one longer, roof one higher, 5 of air. The third canopy (991938796, x -33767 z 9069, not flagged) gets the same from the generator. |

Put by `builds/cota/clearance_fix.py`: it builds every canopy with the old and the new value and puts
only the 502 cells that differ (tiles 2,10 and 8,6), then compares each patch: both clean first time.
The building tile grids on disk (`buildings/tile_I_J.grid.json`) are the old ones; a rebuild from the
generator has the fix, and the world already has the patch (`app/out/cota_clearance/`).

### Left as not real: 28 spots

- **5 spots in zonex's grandstands** (main grandstand 460658889: spots 1, 3, 4, 5; Turn 15
  grandstands 460658892: spot 2):
  - 1, 2, 3, 5 (x -34448..-34198 z 9188..9388, y 93-96; x -34053..-33933 z 8866..9009, y 105): the
    hollow under the seating rake (`raked()`), polished andesite floor and the light grey concrete
    under the treads, where the rows come down toward the front. 2 of air at the low end, rising
    to the back. The wedge under a stair; the checker sees it open at the stand ends, but nobody
    rides into the narrowing space under the front rows (as at Bahrain, Monza and Rwanda).
  - 4 (x -34401..-34331 z 9261..9316, y 114-117): the top seat rows of the main grandstand under its
    white roof (lit underside). Seats, not a way.
- **2 spots at zonex's observation tower** (847781224; spots 7 and 13, x -34041..-34013 z 9045..9066,
  y 100-105): the two outer red tubes of the veil where they sweep down to their feet beside the
  amphitheatre stage, 2-4 over the rim walk. A sloping strut coming to the ground, 1 tube wide: a
  rider passes beside it or under its high part, not under its foot.
- **21 spots under bdubs's trees** (dark oak, a few with azalea; x -34824..-33291): branch logs 2-4
  over the grass, podzol and coarse dirt of the litter under each tree. None is on a mapped way: the
  nearest is spot 14 (x -33296 z 9646), 2.4 blocks off the edge of a caliche service track; the rest
  are 8 blocks or more from any road or path (most far from all). Not a way.

## Edge tiles

The land just outside the box was generated beforehand (`generators/edge_rings.py`); nothing was
force-loaded here. `builds/cota/edge_tiles.py check` (Madring's, Lusail's and Monza's script, offline)
stacked each edge tile's grids in build order (deep, ground, opened dams, trunks, crowns, track,
buildings, then this pass's clearance patches), compared the stack with the world, put the diff within
16 blocks of the box edge and compared again. A dry run (`EDGE_DRY=1`) went first to see what would go
in.

- 60 edge tiles checked (columns i 0 and 18, rows j 0 and 12): 29 clean, 31 fixed, every
  after-compare as wanted.
- 2,950 cells fixed: 2,458 on the east edge (column 18, all 13 tiles) and 492 on the south edge
  (row 12); none on the north or west. All underground, y -62 to 60, under the surface: the stone and
  deepslate fill that the outside land's own caves, ores and blobs had cut into. No water, trees or
  anything on the surface had come in, and nothing further in than 16 blocks differed.
