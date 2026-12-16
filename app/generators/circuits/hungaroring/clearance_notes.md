# Hungaroring: riding clearance and edge tiles (rage-hungaroring, finishing pass 2026-12-13, offline)

> Craft with Claude · © 2026 Nathan Verrill · github.com/nathanverrill/craft-with-claude · MIT License · Not affiliated with, endorsed by or supported by Anthropic, Microsoft or Mojang.

Finishing pass from `app/builds/f1_fix_brief.md`, run with the server stopped (`BRIDGE_OFFLINE=1`).
Rule: 5 blocks of air over anything a rider uses.

## Riding clearance

Scan before, with the improved checker: 5 spots (`app/out/clearance/hungaroring_pre.json`). None
over the race surface or the pit lane. Scan after (`bridge clearance 14729 1619 16402 3428`,
`app/out/clearance/hungaroring.json`): 2 spots, both judged not real (below).

### Fixed: 3 spots, in two generators

| Spots | Kind | What it was | Fix |
|---|---|---|---|
| 2 (x 15559 z 1662, x 14935 z 2482) | tunnel / bridge | keralis's `building=roof` canopies on posts: dark oak roof at y0 + 4, 3 of air over the smooth stone floor | `buildings/gen.py` `canopy()`: `CANOPY_AIR = 5`, posts two longer, roof two higher. Every canopy in the circuit (6 tiles) gets it. |
| 1 (x 15084..15089 z 2553..2585) | tunnel | rage's walkable road tunnel under the track at turn 1: 4 of air | `track/plan.py` `tunnels_and_culverts()`: `TUNNEL_AIR = 5`. The roof stays pinned under the track (the race surface does not move); the tunnel floor goes one lower and the ramps one cell longer to grade. The cached `track/plan.pickle` carve was updated to match. |

Put by `builds/hungaroring/clearance_fix.py`: it builds each canopy and the tunnels with the old and the
new value (the old tunnel rule reproduces the cached plan exactly: 3,363 cells, 0 different) and puts only
the cells that differ: 2,151 canopy cells in tiles 1,6 2,1 3,1 3,2 6,0 8,0 and 1,458 tunnel cells in
tile 2,7. Every patch compared clean first time. Patches in `app/out/hungaroring_clearance/`. The
building and track tile grids on disk are the old ones: a rebuild from those grids must run
`clearance_fix.py` after the buildings pass; a rebuild from the generators already has the fix.

### Left as not real: 2 spots

- **Spot 1, keralis's pit building** (OSM 123905481, `pit()`, x 15289..15540 z 2782..2983, y 149-150):
  the hospitality floor (h 7-10) over the garages, with the 3-deep terrace behind its glass rail and the
  media floor slab above; the low cells are where the 20 m sections step with the pit lane. Rooms and a
  terrace on the first floor, reached from inside the building, not a way. The garages under them have
  5 of air (h 1-5) onto the pit lane and were not flagged.
- **Spot 2, keralis's marquee** (`_tent()`, x 15658..15662 z 1681..1686, y 78): the white wool roof
  sloping down to its walls, 4 of air at the low edge over the tent's own smooth stone floor. Inside a
  tent, next to its wall; not a way.

## Edge tiles

The land just outside the box was generated beforehand (`generators/edge_rings.py`); nothing was
force-loaded here. `builds/hungaroring/edge_tiles.py check` (COTA's script) stacked each edge tile's grids
in build order (ground, trunks, crowns, track, buildings, then this pass's clearance patches), compared
the stack with the world, put the diff within 16 blocks of the box edge and compared again. A dry run
(`EDGE_DRY=1`) went first.

- 54 edge tiles checked (columns i 0 and 13, rows j 0 and 14): 46 clean, 8 fixed, every after-compare
  as wanted.
- 47 cells fixed: 20 on the west edge (tiles 0,6 0,7 0,8: grass blocks and tall grass at y 62-65),
  24 on the north edge (1,0: 21 stone at y 59-60; 6,0 and 8,0: 3 grass blocks), 3 on the east edge
  (13,5 13,6: dirt at y 64). No water, trees or ores had come in.
- 240 differences further than 16 blocks in (west and north edge tiles) were counted, not put: not
  from the outside land.
