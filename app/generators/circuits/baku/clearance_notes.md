# Baku: riding clearance and edge tiles (rage-baku, finishing pass)

> Craft with Claude · © 2026 Nathan Verrill · github.com/nathanverrill/craft-with-claude · MIT License · Not affiliated with, endorsed by or supported by Anthropic, Microsoft or Mojang.

## Clearance: 543 spots before, 1 after

Almost every spot (518 of 543) had exactly 4 blocks of air: the buildings generator was written to
the old 4-block rule. Nothing in the Old City gates needed changing: the Gosha Gala double gates and
Murad's Gate were already 5 clear.

Fixed in the generators (rebuild keeps it):

- `buildings/gen.py`: a new `RIDE = 5`; everything that sticks out of a facade over a pavement or
  road now starts 6 above the ground outside it: belle-époque balconies (and their railings only
  over their own slab, `STRICT`), Soviet loggias (whole or not at all), tower slabs, cornice
  stairs, shop awnings (moved up a block, not removed), shushabend bays, building passages (5 of
  air, lintel above), canopies on posts. `buildings/landmarks.py`: the city wall's corbel course.
  About 530 balcony/cornice/awning spots, the passages and canopies.
- `buildings/clearance_fix.py`: generates each building tile with the old rule and the new, puts
  only the cells that differ (65,382 cells over 286 tiles, all compared clean; 8 cells another
  pass had since changed were left alone) and patches the tile grids on disk.
- `track/plan.py`: the footbridge by the pit entry now clears the highest ground anywhere under it
  (the street past its north end was a block above the track, 4 of air); `track/clearance_fix.py`
  put the 688 changed cells (deck, railings, piers raised a block) and saved the plan cache.
- `buildings/clearance_patch.py` (one-off, run after the buildings pass on a rebuild): 11 short
  cornice runs in the north edge band (43 upside-down stairs), where buildings were lifted onto the
  eased ground and the pavement ended higher than planned, 2 to 4 of air: taken off. One passage
  lintel at x 24199..24201 z 4490 raised a block.

Left as not real (1):

- x 21910..21922 z 4716..4728, y 121..123: a deepslate-tile hip roof with a smooth stone top
  over it. A roof, nobody rides there.

Spots that went with other work: the two under the front of the main grandstand (x 24004..24046
z 4653..4673, coarse dirt under the seating, behind the track wall: not a way) and the Crescent
Hotel's stacked floors (x 24367..24527 z 4715..4800, rooms inside a tower) no longer show after the
status beacons were cleared; both would have been left as not real.

## Edge tiles

Ring of chunks one wide outside the box generated with `edge_ring.py` (748 chunks, a stretch of 32
at a time, each released after loading; 81 chunks other circuits held were left alone).
`edge_check.py` compared every grid reaching into the edge band (324 grids: deep, ground, trunks,
crowns, buildings; no track tile reaches the edge) in build order, found by position since some
ground grids carry the old box's tile numbers. 126 cells put back, all compared clean: ore and stone
blobs (tuff, andesite, diorite, granite) in the deep ground of the north row, 2 diorite in the
ground, 2 spruce log. Left alone: 155,257 differences that a later pass owns (buildings over the
ground) and 604 that are other passes' work (pavement, terrain re-put), not spills. No sea came in.
251 leftover status beacons in the box were cleared.
