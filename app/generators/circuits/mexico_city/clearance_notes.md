# Mexico City: riding clearance and edge tiles (rage-mexico_city, finishing pass 2026-12-13)

Finishing pass from `app/builds/f1_fix_brief.md`, offline (`BRIDGE_OFFLINE=1`). Rule: 5 blocks of air
over anything a rider uses.

## Riding clearance

Scan before, with the improved checker (`bridge clearance -37188 13657 -35139 15298`): 239 spots.
None was over the race surface: the Foro Sol stand bridge over the lap already had 5 of air (checked
cell by cell: 506 race-surface cells under the deck at 5; the only lower readings are on the catch-fence
bars and barrier banners at its edges, not ways). Every spot came from a generator: zonex's buildings or
synn0's trees.

Scan after: 99 spots, all judged not real (below).

### Fixed: 140 spots, in the generators they came from (credited rage-mexico_city)

| Spots | Kind | What it was | Fix |
|---|---|---|---|
| 31 | tunnel / opening | the Paddock building's garage doors onto the pit lane: a white header at h 5, 4 of air over the garage floor | `buildings/gen.py` `pit()`: `GARAGE_DOOR = 5`, the door opens to the h 6 slab (5 of air), nothing else moves |
| 14 | tunnel / bridge | the park's `building=roof` canopies on posts (the covered walks in the south of the sports park, 461008105-117, 1184308422, 1184309260, 866781191): 4 of air | `buildings/gen.py` `canopy()`: `CANOPY_AIR = 5`, posts one longer, roof one higher |
| 1 | opening | the velodrome's end doors, 4 high under the glass band | `buildings/gen.py` `velodrome()`: `VELO_DOOR = 5` |
| 94 | gantry | synn0's trees (jacarandas, elms, gums): low limbs 2-4 over paved yards, forecourts and car parks (smooth stone, stone bricks, polished andesite, gray concrete); roads were already kept clear | `ground/gen.py` `build()`: `RIDE_AIR = 5` over `PAVED` surfaces too: a limb or crown cell with air between it and paving less than 6 up is dropped; a trunk or bush standing solid on the paving stays |

Put into the world by `builds/mexico_city/clearance_fix.py`: it builds every pit, canopy and velodrome
with the old and new values (the old reproduce the world exactly) and puts only the 8,724 cells that
differ in 17 tiles; for the trees it applies the new rule to the trunk and crown grids on disk and clears
the 3,715 cells the world still holds, in 121 tiles. Every patch compared clean. The patches are in
`app/out/mexico_city_clearance/`. Checked on tile 6,7: the ground generator now drops exactly the 112 cells
the patch cleared. The tile grids on disk (`buildings/tile_I_J.grid.json`, `ground/tiles/`) are the old
ones; a rebuild from the generators has the fixes, a rebuild from the old grids must run
`clearance_fix.py` after the buildings pass.

### Left as not real: 99 spots

- **87 tree limbs over unpaved ground** (coarse dirt, podzol, rooted dirt, packed mud, grass): the dry
  patches of the lawns, the woodland floor and the eased ground of the 200 m blend at the box edge
  (y 64-146). Open ground a rider crosses anywhere and goes round a tree on; no path or road under any of
  them (roads, gravel walks and paving are kept clear by the generator).
- **7 sealed hollows under the stands** (Foro Sol north and south stands, the baseball stand, Platea Alta
  Izquierda and Derecha, Berma Izquierda and Derecha; spots 1-6, 44): the low wedge at the front of the
  void under the raked rows, 2-3 of air under the first rows. The void is closed by the front parapet, the
  side walls and the back facade; a flood fill at floor level finds no way in. The checker sees it as open
  only where the void grows deeper than 5 behind it.
- **1 room** (spot 43, Edificio de Gobierno): its single storey, 3 of air, walled and glazed; an office.
- **4 seat rows** (spots 45, 75-77, the baseball stand under the Platea Alta and the Tridente roof): seats
  and the walkway behind them, 3 under the upper tier's front edge. Stand rows, not a way.

## Edge tiles

Offline, so the land outside was already generated (`generators/edge_rings.py`) and nothing was
force-loaded. `builds/mexico_city/edge_tiles.py check` (Lusail's script without the ring step) stacks
each edge tile's grids in build order (deep, ground, trunks, crowns, track, buildings, then this pass's
clearance patches so they are not taken back), compares the stack with the world, puts the diff and
compares again. A dry run over all of them came first.

- 56 edge tiles checked (columns i 0 and 16, rows j 0 and 12): 37 clean, 15 fixed, 4 left.
- 16,363 cells fixed in 15 tiles: the whole east edge (16,0-16,12) and the corners 15,0 and 15,12, all
  within 8 blocks of the box edge and all underground (y -63 to 62): granite, diorite, andesite, tuff,
  gravel and dirt blobs of the outside land reaching into the stone and deepslate fill. No water, trees or
  anything on the surface had come in. Every fix compared clean afterwards.
- Left: 11 cells in 4 tiles that are not spills. Tile 0,2: 8 cells of water where the grid has the mud of a
  dam that was opened afterwards (the ground pass's own later work). Tiles 0,6, 2,0 and 6,0: one grass block
  each gone to dirt, one of them 124 blocks inside the box.
