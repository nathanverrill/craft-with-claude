# Madring: riding clearance and edge tiles (keralis-madring, finishing pass 2026-12-13)

Finishing pass from `app/builds/f1_fix_brief.md`. Rule: 5 blocks of air over anything a rider uses.

## Riding clearance

Scan before: 325 spots (kept as `app/out/clearance/madring_before.json`). None was over the race
surface: the lap (track tiles clear 8 blocks over every corridor column) and both M-11 tunnels (5 of
air, `TUNNEL_AIR`) were already clear. Each spot was traced to the generator whose block forms its
ceiling (every building generated again and matched cell by cell; the track plan's structures; the
ground's decks and trees).

Scan after (`bridge clearance -4805 8920 -3074 11339`): 68 spots: 67 judged not real (below) and one
status beacon from this pass's own puts (an iron block 2 over the ground), cleared with the others.

### Fixed: 258 spots

| Spots | Kind | What it was | Fix (generator, credited keralis-madring) |
|---|---|---|---|
| 209 | gantry / tunnel / bridge | zonex's Madrid and Valdebebas flats: the first-floor balcony slabs (and their glass rail) hung 2-4 over the pavement along the sunny fronts | `buildings/madrid.py` `flats()`: `BALCONY_AIR = 5`, a balcony only where 5 of air stay between the pavement (`_pavement()`, read past our own slabs and rails) and its slab; the first-floor balconies over the street go, the upper ones stay |
| 31 | opening / gantry | zonex's pit building: the garage doors onto the pit lane, 4 high, and the podium's edge over the pit lane | `buildings/gen.py` `pit()`: `GARAGE_LIFT = 1`, garage door header at 6 (5 of air), every floor above, the terrace, the media floor, race control and the podium one block higher |
| 5 | tunnel / bridge | zonex's `building=roof` canopies (car-park and forecourt roofs on posts), 3 of air | `buildings/gen.py` `canopy()`: `CANOPY_AIR = 5`, posts 2 longer, roof 2 higher |
| 8 | gantry / tunnel / bridge | bdubs's road decks over the M-11 cutting and its side roads (west edge by the railway, south-west streets, the north-east link): 4 of air under the smooth stone beam | `ground/gen.py` decks: the beam only where 5 of air stay under it; a deck with 6 between road and deck is one slab thick (5 of air) |
| 5 | gantry | bdubs's trees: a low branch log 2-4 over a pavement, road or dirt path (x -3360 z 11090, -3278 z 11026, -4523 z 9238, -4726 z 9303, -3108 z 10976) | one-off: the logs and leaves within 5 over the way cut (16 cells); tree sites are global in the ground generator and cannot be told apart there, so a ground rebuild brings these branches back |

All put by `builds/madring/clearance_fix.py`: for the three building fixes it builds every pit,
canopy and block of flats with the old and the new values and puts only the cells that differ
(pit 25,547 cells in tiles 5,15 5,16 6,15 7,15; canopies 3,855 in 2,8 3,8 6,0; flats 3,498 in 12
tiles), tile by tile, then compares each patch: all clean. Decks (210 beam cells in 7 tiles) and the
tree trims (16 cells in 4 tiles) are read from the world. The patches are in
`app/out/madring_clearance/`. The building tile grids on disk (`buildings/tile_I_J.grid.json`) and the
ground tile grids are the old ones; a rebuild from the generators has the building and deck fixes, and
`clearance_fix.py` must run after the buildings pass for the trees (or the whole patch set on a
rebuild from the old grids).

### Left as not real: 67 spots

- **40 spots inside zonex's blocks of flats** (light gray concrete roof or smooth stone floor over a
  smooth stone floor, 2 of air): the 3 m storeys of the flats, one-block floors. Rooms upstairs,
  closed by the glass of the facade; the scan reads the windows as open edges. Nobody rides through a
  flat.
- **12 spots at zonex's village houses** (most in Las Carcavas; x -4744..-3752, z 9055..9871): the open
  shutters (trapdoors) folded flat against the wall beside each window, 2 over the pavement. A panel on
  the wall face, not overhead: a rider passes beside them.
- **12 spots under bdubs's trees** (dark oak and birch, x -4802..-3327): branch logs 2-3 over the coarse
  dirt, rooted dirt and grass of the litter under the tree, not a path or road; one of them (x -3856
  z 9613) kept its two path cells cut and only the litter part is left.
- **1 spot in the Centro de Convenciones Sur** (x -3823..-3729 z 10828..10922, y 162): its upper floors,
  5 m storeys with 4 of air under each floor slab, inside the curtain wall. Rooms.
- **2 spots at the Estadio Alfredo Di Stefano** (x -3653 z 9596..9660, y 174): the top of the main
  stand's back wall under the edge of its roof, 22 above the ground. A wall top, not a concourse; nothing
  leads up to it.

## Edge tiles

`builds/madring/edge_tiles.py ring` (Lusail's and Monza's script, pointed at Madring) force-loaded a
ring one chunk wide outside all four box edges, 16 chunks at a time, waited for each stretch to load
and released exactly what it added (526 chunks generated; `forceload query` empty after).
`edge_tiles.py check` stacked each edge tile's grids in build order (deep, ground, opened dams, trunks,
crowns, track, buildings, then this pass's clearance patches, so the stale building grids on disk do
not undo the fixes), compared the stack with the world, put the diff within 16 blocks of the box edge
(where the land outside could spill in) and compared again.

- 62 edge tiles checked (columns i 0 and 13, rows j 0 and 18): 21 clean, 37 fixed, 4 with nothing near
  the edge to put.
- 67,903 cells fixed (6 more in a first try of tile 0,0), every after-compare as wanted. Nearly all on
  the east edge (59,621) and the south edge (8,213); 68 on the north and 1 on the west. All
  underground: cells of the stone (51,512) and deepslate (16,388) fill that the outside land's
  generation had overwritten with its own underground features reaching in; 3 grass blocks.
  No water, trees or anything on the surface had come in.
- 38 cells further in than 16 blocks differed. A second check of the 13 tiles that had any (after
  the 59 leftover status beacons in the box were cleared with `bridge beacons ... --clear`; one
  belonging to an open request was kept) put 16 more cells near the edge and showed what the rest are:
  grass blocks the game has turned to dirt under bdubs's tree trunks and other blocks since they were
  placed (18 in tile 0,2, more on every look), plus the beacons of the check's own puts. That is the game
  ticking, not the outside land, and was left; the beacons were cleared again at the end.
