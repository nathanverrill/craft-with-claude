# Lusail: riding clearance and edge tiles (rage-lusail, finishing pass 2026-12-13)

Finishing pass from `app/builds/f1_fix_brief.md`. Rule: 5 blocks of air over anything a rider uses.

## Riding clearance

Scan before: 67 spots (`app/out/clearance/lusail.json`). None was over the race surface or the pit
lane: the "race surface" count read the car-park asphalt (gray concrete) as a way. Every spot was
under one of rizzial's buildings.

Scan after (`bridge clearance 22261 18305 24116 20384`): 9 spots, all judged not real (below).

### Fixed: 59 spots, in rizzial's generator (`buildings/gen.py`, credited rage-lusail)

| Spots | Kind | What it was | Fix |
|---|---|---|---|
| 55 (12-66) | bridge / gantry | the car-park shade sails over the parking bays east of the pit building and round the paddock, 4 of air under the canvas (and under the doubled cloth at each panel's peak) | `SHADE_CLEAR` 5 -> 6 in `shade()`: canvas one higher, posts one longer, 5 of air everywhere |
| 4 (8-11) | tunnel / bridge | the six spiral ramp drums behind the main grandstand: 3 of air between one turn of the helix and the lit underside of the turn above | `RAMP_PER` 6 -> 8 in `ramp()`: the helix climbs 8 a turn (fewer turns to the same concourse), 5 of air over every turn under the light hung beneath the next |

Put into the world by `builds/lusail/clearance_fix.py`: it builds every shade and ramp with the old and
the new values and puts only the 15,878 cells that differ, tile by tile (13 tiles: 3,6 3,7 3,8 3,9 3,10
4,7 4,8 4,10 4,11 5,8 6,8 6,11 6,12), then compares each patch: all clean (tile 5,8 after one re-put of
4 wall cells). Nothing else in those tiles was touched. The building tile grids on disk
(`buildings/tile_I_J.grid.json`) are the old ones; a rebuild from the generator has the fix, and on the
live world the patch is already in.

### Left as not real: 9 spots

- **3 spots in the pit building** (152483597; x 22754..22975 z 19383..19748, y 75-85): its upper
  storeys (hospitality, media, the race control end at the turn 1 end and its raised box on the roof
  deck), rooms 3-4 high and 2 under race control. Upper floors nobody rides through; the garages on the
  ground floor and the wing over the paddock street (6 clear) are not flagged.
- **5 spots in the paddock team buildings** (1316027517, -518, -519, -520, and the modern block
  1316027524; x 22810..23038 z 19399..19750, y 75-78): the upper storey of each two-storey L-shaped unit
  (4 m storeys, 3 of air inside), floor of smooth stone under the roof courts. Rooms, not passages.
- **1 spot in ramp drum -104** (x 22815..22822 z 19694..19710, y 71, 2 of air): the drum's floor under
  the start of the helix, where the ramp leaves the ground and rises over it, the space under a
  stair. A rider goes up the ramp, not under its first steps.

## Edge tiles

`builds/lusail/edge_tiles.py ring` (Monza's script, rage-monza, pointed at Lusail) force-loaded a ring
one chunk wide outside all four box edges, 16 chunks at a time, waited for each stretch to load and
released exactly what it added (500 chunks generated; `forceload query` empty before and after).
`edge_tiles.py check` stacked each edge tile's grids in build order (deep, ground, trunks, crowns,
track, buildings: a later layer wins a cell), compared the stack with the world, put the diff and
compared again.

- 60 edge tiles checked (rows j 0 and 16, columns i 0 and 14): 29 clean, 31 fixed.
- 33,361 cells fixed, all within 16 blocks of the box edge, nearly all on the north edge (30,145) and
  the west edge (2,871); 345 on the east, none on the south. All underground: tuff, andesite, granite,
  diorite, gravel, clay and dirt blobs of the outside land's generation reaching into the stone and
  deepslate fill (9,685 below y 0, 23,631 at y 0-59, 45 at y 60-61 just under the sand). No water,
  trees or anything on the surface had come in.
- Five fix patches (tiles 0,0 11,0 12,0 13,0 14,0) read as partly unplaced on the compare straight after
  the put, before the world had saved; compared again afterwards, all five are fully as wanted.
- 36 leftover status beacons in the box (none for an open request) were cleared.
