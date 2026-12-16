# Yas Marina: riding clearance and edge tiles (rage-yas_marina, finishing pass)

## Riding clearance (5 blocks of air)

Before: 210 spots (kept as `app/out/clearance/yas_marina_before.json`).
After: 7 spots (rerun of `bridge clearance 26237 13144 27648 16177 --json app/out/clearance/yas_marina.json`).

The lap's own passages were already clear and needed nothing: under the W Hotel's link the lap has
15 blocks of air (gray concrete y 64, the link's soffit y 80), the pit-exit tunnel 6 (`pit_tunnel`,
`H = 6` in `track/plan.py`), the mapped tunnels under the lap 5. None of the 210 spots came from the
track generator except one marshal post (below).

### Fixed: 203 spots, all in zonex's generator (`buildings/gen.py`), fixes credited to rage-yas_marina

| Spots | Kind | What it was | Fix | Function |
|---|---|---|---|---|
| 73 | bridge / gantry / tunnel | the car-park shade sails (Yas Mall car park north-east, the car parks east of the hairpin and west of the main straight), 4 of air | canvas one higher: `clear` 5 -> 6 | `shade()` |
| 44 | opening / gantry / bridge / tunnel | the pit garage doors onto the pit lane (lintel at h 5), 4 of air | lintel taken out: the door opens to the h 6 slab, 5 of air | `pit()` |
| 86 | gantry / tunnel / bridge | Ferrari World: the wedge under the red roof where it lands (2 to 4 of air over the smooth-stone floor), and the entrances where the mapped walks (ways 521283058, 521283060, 403061456, 1324764766) run in under the roof edge | where a mapped way runs under the roof, the roof lifts to 5 of air in a band 3 m either side, with a 5-high door through the glazed hall's wall; elsewhere the wedge with less than 5 of air (sealed behind the closed rim, no way through it) is closed down to the floor in the roof's red terracotta | `ferrari()` |

Re-put: only the cells the fixed generator changes (old vs new output of each changed building,
written per tile and put, then `bridge compare`, all clean): 21,468 cells (shade and pit, tiles
0,0 0,1 0,14 0,15 1,14 1,15 2,13 3,12 4,15 5,15 6,15 7,9 7,10 7,15 8,9 8,10 10,0 11,0) and
48,044 cells (Ferrari World, tiles 4,0..9,3). No whole tile was put, so nothing over the track
was cut. The building tile grids on disk for those tiles are regenerated with the fix and compare
clean against the world.

### Left as not real: 7

- x 26880..26927 z 13571..13617 (2 of air): inside building 817603135 (`building=yes`, `layer=-1`),
  a three-storey block next to Ferrari World; the low cells are its ground-floor rooms (3 m storeys)
  over its polished-andesite floor (the scan reads it as open, likely where a tree stands in its box).
  A room inside a building.
- x 27386..27394 z 13890 (2): inside building 1161977229, a one-block corridor between two
  sandstone walls with a 2-high door. A room inside a building.
- x 27367..27371 z 13992 (2): inside shed 1161977220, a one-wide room between two glass walls.
  A room inside a building.
- x 26748..26750 z 15387..15388 (2): one of rage's own marshal posts (`track/plan.py`, 3 x 3 hut,
  2 high under its slab roof). A hut nobody rides through.
- x 26618..26676 z 15053..15117, three spots (3): the three building sites (`building=construction`,
  zonex's `site()`), a concrete frame with 4-block storeys; the low cells are the frame's ground floor
  on its own gray-concrete slab, open between the columns. The inside of a building, not a way.

## Edge tiles

The land in a ring one chunk wide outside the box (chunks x 1638 and 1729, z 820 and 1012) was
generated in 26 force-loaded stretches of up to 24 chunks, each released as soon as `execute if loaded`
passed; no force-loaded chunks of ours are left.

- 68 edge tiles checked (columns i 0 and 11, rows j 0 and 23), every layer on disk in build order:
  deep, ground, trunks, crowns, then buildings (no track tile lies on the edge; the dams grids are
  temporary and were opened, so not compared).
- 19 tiles differed in layers no later layer covers: 3,184 cells fixed (diff put, then compared clean),
  nearly all in the ground layer along the west edge (tiles 0,5..0,12, 0,17, 0,18) and the south-east
  (8,23, 9,23, 11,9..11,18), 6 in the deep layer of 0,0.
- Cells a later layer owns were not put from the earlier layer (122,576 ground cells under zonex's
  paving and buildings, 11 trunk and 2 crown cells under crowns and buildings): the later layer of
  every one of those tiles compares clean, so the world holds what the build order wants.
- One fix (3 cells, tile 11,16) differed because a leftover status beacon stood there; the 52 leftover
  beacons in the box (most from this pass's puts) were cleared with `bridge beacons --clear`, and the
  cells then compared clean.

After all of this the clearance rerun still finds 7 spots, the 7 above.
