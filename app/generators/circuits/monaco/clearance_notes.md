# Monaco: riding clearance and edge tiles (grian-monaco, finishing pass)

## Riding clearance

`bridge clearance 1264 10578 2601 12153`: **321 spots before, 3 after** (all 3 left as not real, below).

None of the 321 sat on the lap's racing surface or the pit lane as the track plan (`track/plan.py`)
draws them; the grey concrete under many is the city's streets. The lap's tunnel under the Fairmont
had no spot: it keeps 7 blocks of air over the road (`TUNNEL_AIR = 7`), its lights and sea openings
untouched (checked at four points along it).

Where they came from and what was done (318 fixed):

- **Shop awnings** (~150, wool one block out from the shopfront): `gen.py` hung them at the scan's
  ground + 5, so 4 blocks of air, less where the built pavement stands higher than the scan.
  Now at the higher of the building's and the street's ground + 6 (`RIDE = 6`); in the world each
  one was lifted a block (or more) to give 5 blocks of air over the pavement.
- **Building passages, ledges and cornices over the street** (~120, smooth quartz / cut sandstone /
  light grey concrete lintels, slab ledges): passages (OSM `tunnel=building_passage`) were cut 4
  high; now 5 blocks of air with the lintel set again one higher. Balcony ledges, shutters and
  cornice slabs over a street now start at ground + 6.
- **Low tree branches over pavements and roads** (~30): leaves and limbs below 5 blocks over the
  way trimmed (one 5-leaf trim on the pool deck by `fill`, a one-off).
- **Bridge and footbridge undersides** (2): the stone-brick underside of the road bridge at Portier
  (x 2261..2265, z 10892..10897) and of the footbridge by the start (x 1655, z 11797) was 4 over
  the pavement at their edges; the underside course was cut so the deck sits 5 clear. Decks and
  road heights unchanged.
- **Roof eaves** (2): eave stairs hanging over a path, cut back.
- **Leftover status-beacon bases** (2): floating iron blocks over roads (x 1455 z 11281, x 1655
  z 11565), removed.

How: the causes are fixed in `buildings/gen.py` (awnings, ledges, shutters, cornices, passages)
and `buildings/tile.py` (an awning, ledge or shutter with under 5 blocks of air over the surveyed
ground is left out), so a rebuild keeps them. The tile grids on disk were **not** regenerated:
`gen.py` no longer reproduces them exactly (landmark passes and the edge-ramp pass changed which
buildings a tile holds; a regenerated tile adds or drops whole buildings). The world was fixed
instead by `clearance_fix.py world`, which reads the clearance JSON, reads every column of each
spot's box and clears the band up to 5 blocks of air over each low cell whose surface is a street
(rehanging an awning or lintel one higher), one grid per tile, put and compared clean. Run it again
after a rebuild. Three passes (the JSON lists only each spot's lowest cells; the third pass reads
whole boxes).

Left as not real (3), all ledge over ledge on a facade: the surface is a building's own balcony slab
(`smooth_stone_slab`, a way block to the scanner) under the next ledge up; nobody rides on a
one-block ledge:

- x 1617..1622, y 125..128, z 11206
- x 1645, y 81, z 11302..11306
- x 1536..1539, y 73, z 11737

## Edge tiles

The ring of chunks one wide outside every edge of the box (370 chunks) was force-loaded a stretch
of 24 at a time until loaded, then released (no force-loads of mine remain).

`edge_check.py` checked all **44 edge tiles**: every layer's grid (ground, drain, cut wood, cut
cover, trunks, crowns, track, track fixes, buildings, landmark passes, edge ramp, the clearance
fix) laid over the tile in the order it was last put (`app/logs/events.jsonl`), compared with
`bridge compare`, and the differences that are generated land (trees, plants, natural ground,
water) put back and compared again. Comparing the composite rather than each layer in turn gives
the same end state without putting a lower layer's stale cells over a later one.

- **2,695 cells put back**, most in the north-west corner tile 0,0 (1,487: vanilla spruce and oak
  trees, grass and bushes that the newly generated chunks grew over Scar's cut edge band) and the
  west edge (water, see below). 22 edge tiles were already clean.
- **Lakes outside the box** spilt over the west edge at x 1264 (waterfalls at y 75..93, z 11507..11547):
  sealed with 9 stone blocks inside the box at each lake's lip; no water above sea level is left
  on the box's edge.
- **Not put back**: in tiles 0,7, 0,8, 0,10 and 7,0 about 530 cells at or below y 62 that the grids
  left as air now hold still sea water: low beach and ramp cells at sea level beside the sea, which
  the generated ocean next door filled. Draining them would only refill them; they are sea, as the
  README asks below y 62, and the water there is still (no flowing water left in those pockets).
  Grass and dirt swapping on a few cells per tile is the game's grass spread, not spill.
- 92 status beacons from these puts cleared (`bridge beacons ... --clear`).
