Craft with Claude · © 2026 Nathan Verrill · github.com/nathanverrill/craft-with-claude · MIT License · Not affiliated with, endorsed by or supported by Anthropic, Microsoft or Mojang.

# Albert Park: riding clearance and edge tiles (rage-albert_park)

Finishing pass after `app/builds/f1_fix_brief.md`, world online. Box x 56250..58303, z 33750..36129.

## 1. Riding clearance

Before: 935 spots. After: 927 (`bridge clearance 56250 33750 58303 36129 --json app/out/clearance/albert_park.json`).
Every spot left is listed with its reason in `clearance_left.json` (numbered as in the clearance table).

**None of the 935 was over the race surface or the pit lane.** Every low cell was checked against the
track plan's surface columns (`track/plan.pickle`): 0 cells. The track corridor is cleared to 6 by
`track/tile.py` (CLEAR_ALL), the gantry is lifted 3 (7 air), the footbridge has 6 air and the two
underpasses 5. The spots counted "over race surfaces" were over smooth stone, grey concrete and
polished andesite that are also floors, footpaths and street paving of the buildings layer.

### Fixed

| What | Spots | How | Where |
|---|---|---|---|
| Flat canopy (building=roof) at 10 Queens Road, a drive-under porch, 4 air | 1 | roof raised to 6 over the floor (5 air), posts lengthened, old roof line cleared | `buildings/gen.py` `flat_canopy` (h at least 6); tile 10,2 re-put, compared clean |
| Roof eaves over car roads (overhang ring over a road where a footprint meets it), 2 to 4 air | 24 spots touched, 245 cells taken out | an eave or verandah block over a car road lower than 5 air is written as air | `buildings/tile.py` soft blocks; tiles 0,9 0,14 1,2 1,9 1,15 2,2 2,15 2,16 3,2 3,16 4,13 4,14 4,17 5,15 regenerated, the difference put, compared clean. No eave cell is left over a car road. |
| Low gum limbs over paths (3 to 4 air) | 3 | the limb blocks cut back to 5 air (21 blocks) | one-off `setblock` patch (scar's trees; the ground generator would grow them again) |

The eave fix removes only the cells over the road, so most of those 24 spots stay in the list as eaves
(the part over the footpath beside the road): 935 to 927.

### Left as not real (927)

| Reason | Spots | Why nobody rides under it |
|---|---|---|
| eave | 828 | A roof's overhang ring, 1 (sometimes 2 on a diagonal) blocks out from the wall of a house, shed or shop, 2 to 4 air over the footpath or garden beside it. The tool joins the ring into a long thin "passage"; a rider passes beside the wall, under open sky one block out, not under the eave. |
| verandah | 48 | The front verandah of a house, the footpath verandah of a Victorian shop, or the all-round verandah of a pavilion (Beaurepaire, Holdsworth): a porch deck along the building's own wall, lace at 2 air. A rider does not ride along a porch. Raising them to 5 air would make them 6 m tall, wrong for the real 3 m verandahs. |
| tree crowns with eaves | 32 | Eaves of neighbouring houses joined by tree crowns and low limbs over back gardens: no way through. |
| room inside a building | 19 | A storey inside a building whose floor is a "way" block: upper floors of modern blocks and shops, the St Kilda Road Towers and Aurora floors, six team paddock units' upper floors by the pit, two construction-site frames. Rooms, not passages. |

## 2. Edge tiles

- The ring of chunks one chunk wide outside the box (west x chunk 3514, east 3644, north z 2108,
  south 2259; 562 chunks) was force-loaded 16 at a time, waited on with `execute if loaded`, and
  released; no force-loaded chunks are left.
- All 68 edge tiles (first and last tile row and column) were checked layer by layer in build order:
  each tile's deep, ground, trunks, crowns and dams grids, then the track grid, then the buildings grid,
  laid into one grid of what the tile should hold and compared with `bridge compare`
  (`app/out/albert_park_edge_I_J.grid.json`).
- 36 tiles differed, 79,666 cells: all ore and stone blobs (granite, diorite, andesite, tuff, gravel,
  dirt, clay, coal and copper ore) spilled into the deep ground from the newly generated land, most on
  the narrow east strip (tile column 16) against a hill outside the box. Every difference was put back
  and compared again.
- The land generated east of the box is a hill rising to about y 110, cut off at the box edge as a
  cliff about 40 high, and springs in its face poured water into the box (onto a roof in tiles 16,9
  and 16,10, and onto the grass of tiles 16,3 to 16,8). Each was sealed with one stone block in the
  cliff face at x 58303 (y z: 68 34262, 87 34250, 95 34253, 95 34291, 76 34617, 85 34646, 71 34858,
  99 35024, 99 35032, 83 35244), plus one just outside the box at 58304 65 34646 where the spring sat
  at ground level; the spilled water (about 560 blocks) was cleared and the tiles put back. A scan of
  all four box edges found no other fluid pouring in.
- Beacons left by the puts (64) were cleared; no force-loaded chunks of ours are left.
- **Final check: all 68 edge tiles compare clean.** Cells fixed: 79,666 spilled ore and stone cells,
  plus about 30 surface cells (grass and leaf litter washed out, put back).
- Still to watch: the 40-block cliff at the east edge is the world's own land (outside the area, not
  touched); it is a sharp step from the eased edge of the circuit, and any other spring the server
  makes there later would show as a small flow at x 58303.
