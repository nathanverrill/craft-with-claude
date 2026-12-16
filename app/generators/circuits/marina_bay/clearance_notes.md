# Marina Bay: riding clearance and edge tiles (rage-marina_bay, finishing pass 2026-12-13)

Craft with Claude · © 2026 Nathan Verrill · github.com/nathanverrill/craft-with-claude · MIT License · Not affiliated with, endorsed by or supported by Anthropic, Microsoft or Mojang.

Finishing pass from `app/builds/f1_fix_brief.md`. Rule: 5 blocks of air over anything a rider uses.

## Riding clearance

Scan before: 327 spots (152 with 3 or less of air). Scan after (`bridge clearance 40059 20578 42868 23087`):
**99 spots, none over the race surface or the pit lane**, all accounted for below.

### Fixed in keralis's generators (credited rage-marina_bay)

| What | Spots | Fix |
|---|---|---|
| East Coast Parkway, Benjamin Sheares Bridge and its links, the footbridges: the lap ran under them with 4 of air (turns 17-18 by the Flyer, the pit-straight approaches), the roads and pavements beside with 3 | ~110 (all 51 over the race surface) | `buildings/landmarks.py`: `DECK_LOW` 6.5 -> 8 m (6.5 rounded to 6), `LAP_DECK` 6 -> 7 over the lap's band, `CROSS_DECK` 8 m where a ground street or path crosses under a ramp (a ramp by a grounded end may steepen to 1 in 4, `MAX_GRADE`), `DECK_HIGH` 13 -> 15 m (5 of air over the layer-1 decks), `_stack`: a deck crossing over another lifted to 7 m above it; a short stub over a deck joins it (`STUB`). Piers, parapet lamps and lamp posts move up with each deck: every light kept |
| Building passages (OSM `tunnel=building_passage`: Marina Square, Millenia Walk, Republic Plaza, Pan Pacific, SMU, Afro Asia, Kallang blocks...) at 4 of air | ~150 | `buildings/gen.py`: `PASSAGE_AIR` 4 -> 5 |
| Parts in the air over open ground (min_height 3-5 m: Suntec's raised block, the Marina Square link 393090492, small roofs) and `building=roof` canopies at 2-3 of air | ~10 | `buildings/gen.py`: `FLOAT_AIR`, `CANOPY_AIR` 5 plus `GROUND_SLACK` 2 (synn0's ground lies up to 2 above a mass's median ground) |
| Leftover status beacons (iron bases) over the lap and the Esplanade | 3 | cleared (`bridge beacons --clear`, 144 in all over the run) |

Put into the world by `builds/marina_bay/clearance_fix.py` (two rounds: `--base original`, then `--base round1`
for the upper decks and the stub): it composes every changed buildings tile from the surveys twice, old values and
new, and puts only the cells that differ (330,241 + 53,636 cells, 128 + 12 tiles), then compares each: all as
wanted (two tiles at first showed a status beacon in the way; cleared). Nothing else in those tiles was touched;
a rebuild from the generators has the fix. 17 of the changed tiles no longer reproduce their grid on disk exactly
(later passes); only cells the fix changes were written there.

One-off patch, `builds/marina_bay/clearance_patch.py` (run after the buildings pass on a rebuild): two Sheares
viaduct piers the track pass had cut 3 above Republic Boulevard filled down to the ground; a tree trunk growing
through the viaduct deck by the Flyer trimmed above the deck; Millenia Walk's passage, where an overlapping part's
shopfront trim kept 4 of air, trim at y 72 taken out (no light touched).

Lights: the parapet lamps, lamp posts and window lights move with their decks and parts; across all patched tiles
the light blocks went from 306,556 to 306,506 (31 pearlescent and 6 ochre froglights on the raised floating parts,
13 end rods on lamp posts clipped over the keep-out). The Supertrees, Marina Bay Sands and the Flyer are unchanged.

### Left: 99 spots

- **36 on the SkyPark deck** (y 267): parasols and cabana roofs (quartz slab, jungle leaves, a froglight) over the
  pool deck 200 m up. No rider gets there.
- **27 shophouse five-foot-way ledges** (smooth quartz slab, 1 block deep, 3 of air): the awning ledge along shop
  fronts in the Civic District and Raffles Place. A ledge against the wall, not over the street; raising it would
  collide with the shutters of the upper windows.
- **10 tree trunks through canopy roofs** (Gardens by the Bay East pavilions 1451530390/1, and 475416264): the
  "surface" is the top of the canopy roof. Nobody rides on a roof.
- **13 viaduct overlaps**: 11 where two OSM ways drawn at full width lie side by side, so a ramp climbing
  alongside (763519453, 740112303, 74722808/122067627) overlaps the next deck's parapet or edge lane; 2 under the
  foot of a ramp near its grounded end over grass (21786033, footbridge 164881354); and the short footbridge stub
  464189934 over the Jubilee Bridge (the generator now sets it at the Jubilee's level, `STUB`, but its tile was not
  re-put: it has no ground key). Separating side-by-side decks needs a lateral offset in the viaduct generator.
- **3 grandstands** (Bay, Turn 1, Esplanade Waterfront): the space under the front of a temporary stand's seating
  rake, closed at the front, scaffold posts every 4. Like the space under a stair.
- **3 on the Flyer terminal's roof garden** (y 78) and **4 low stone-floored halls** (Clifford Pier sheds,
  660596707, 166311389/91, 723285351): roofs and room interiors, not ways.
- **3 others**: Shaw Towers' roof terrace, a pitched eave over a neighbouring terrace roof (407926383), the Old
  Supreme Court's dome interior.

## Edge tiles

`builds/marina_bay/edge_tiles.py ring` (Lusail's and Monza's script, pointed at Marina Bay) force-loaded a ring one
chunk wide outside all four edges, 16 chunks at a time, and released exactly what it added (672 chunks generated;
no Marina Bay chunk left force-loaded). `edge_tiles.py check` stacked each edge tile's grids (ground, trunks,
crowns, lights, track, buildings, then the clearance patches), compared with the world, put the diff and compared
again.

- 80 edge tiles checked (columns i 0 and 21, rows j 0 and 19): 53 clean, 27 fixed.
- 2,287 cells fixed, all within 16 blocks of the box edge, nearly all on the south edge (j 19): stone the outside
  generation had turned to ore and other blobs, a few grass plants. Six fix patches read as unplaced right after
  the put; compared again after a save, all clean (one more 2-cell fix on 11,19).
