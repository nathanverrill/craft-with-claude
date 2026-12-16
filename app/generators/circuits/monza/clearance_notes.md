# Monza: riding clearance and edge tiles (rage-monza, 2026-12-13)

Finishing pass from `app/builds/f1_fix_brief.md`. Rule: 5 blocks of air over anything a rider uses.

## Riding clearance

Scan before: 188 spots (`bridge clearance 3223 4303 5100 7284`). Scan after: 28 spots, all judged not real (below).

### Fixed: 160 spots, in the generators

| Kind | Spots | Fix | Where |
|---|---|---|---|
| Paddock motorhome awnings (wool, 3 of air) | 107 | motorhomes get an upper deck; the awning hangs from it, 5 over the paddock; the old awning cell is cleared | `buildings/landmarks.py` `build_unit` (keralis's) |
| Old oval undersides (banking deck 2-4 over its own ground) | 29 | the oval stands on pillars only where 5 of air fit under its beams (`LIFT_AIR`); lower, it sits on a solid embankment. Its three bridges already cleared 5 (deck 7 over what passes under) | `track/plan.py`, `track/tile.py` |
| Tunnels under the main straight, pit lane, Parabolica, oval (4 of air) | 10 | `TUNNEL_AIR = 5`: the tunnel floor goes one deeper (the track over it keeps its height), ramps one step longer | `track/plan.py` `tunnels` |
| Covered footbridge over the back straight (3 of air inside) | 1 | roof raised to 6 over the deck, glass walls 5 high | `track/plan.py` `build_footbridges` |
| Eaves, ledges, shop awnings, shutters over roads and paths | 11 | `buildings/tile.py` leaves off any outside piece with under 5 of air over a way or path (measured on the surveyed ground, since the edge-band shift and raised roads made `ground_y` read low); building passages lifted to 5 of air (a low roof over a passage becomes a raised gate) | `buildings/tile.py`, `buildings/gen.py` |
| Torre Sud's shaft hanging 3 over the run-off | 1 | foundation re-put to the ground (the track's run-off had cut under it) | buildings tile 2,15 re-put |
| A stray status-beacon glass by the start line | 1 | gone with the tile re-put | |

Track tiles patched (only the changed cells in tunnel, oval and footbridge columns, so nothing placed since was touched; `track/fix_clearance.py`): 34 tiles, 40,187 cells, every patch compared clean (tile 5,20 after one extra put). Building tiles re-put with survey, grid, put, compare: 21 tiles, all clean.

### Left: 28 spots, not real

- **#1, the Palazzina Box's upper floors** (x 3577..3624, y 112): the glazed storeys over the garages, 3-high rooms; nobody rides up there.
- **17 grandstand spots** (Centrale, Laterali, Ascari, Roggia, Parabolica and the rest: dark prismarine, red nether brick and stone brick seats): the void under the seating rows, closed by the front parapet and the side and back walls, and the 2-high gap between rows. Not a way.
- **#20, the Tribuna Centrale's side wall top** (x 3514..3525, y 125): a ledge on the roof structure.
- **8 cascina spots** (x 4880..5022, granite stairs over coarse dirt): the inside of long farm barns whose floor is the yard's earth; the low cells are under their own roofs, walled on both long sides. Rooms, not passages (no mapped way through them).

## Lakes

The 2,591 dam cells opened late are holding: 117,652 still water blocks above the sea in the box, none of them over air, and no mud dam left beside any water. The Lambro and the Roggia have no flowing water at all. 478 flowing cells remain, all underground (y 63..96, under 3 to 30 blocks of stone and earth): springs and dripstone caves of the old world below the shell, sealed in. Left alone.

## Edge tiles

`edge_tiles.py ring` force-loaded a ring one chunk wide outside all four box edges, 16 chunks at a time, waited for each to load and released exactly what it added (616 chunks generated; no force-load of ours left). `edge_tiles.py check` stacked each edge tile's grids in build order (ground, trunks, planting, track, park bridges, buildings), compared the stack with the world, put the diff and compared again.

- 74 edge tiles checked: 27 clean, 1 differing only by opened dams (mud in the ground grid, water now: left), 46 fixed.
- 544 cells fixed, 281 of them within 16 blocks of the box edge. What had come in: granite, andesite, diorite, gravel and dirt blobs of the outside land's generation in the fill under the edge band (stone wanted: 275 cells, most along the east edge at y 57-58), grass turned to dirt (66), and farmland, wheat and berry states that had moved on (197; harmless, put back anyway as compare reported them).
- 2 farmland cells in tile 6,0 dry back to moisture 6 after the put (no water near): natural, left.
