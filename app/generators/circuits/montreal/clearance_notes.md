# Circuit Gilles Villeneuve: riding clearance and edge tiles (rage-montreal, finishing pass 2026-12-13)

Craft with Claude · © 2026 Nathan Verrill · github.com/nathanverrill/craft-with-claude · MIT License · Not affiliated with, endorsed by or supported by Anthropic, Microsoft or Mojang.

Finishing pass from `app/builds/f1_fix_brief.md`, done offline (server stopped, `BRIDGE_OFFLINE=1`).
Rule: 5 blocks of air over anything a rider uses.

## Riding clearance

Scan before (improved checker, `bridge clearance -26409 1327 -24988 3924`): 119 spots. None over the
race surface or the pit lane itself. Scan after: **42 spots, none real**, all accounted for below.

### Fixed: 77 spots, in the generators (credited rage-montreal)

| Spots | Kind | What it was | Fix |
|---|---|---|---|
| 42 | opening | the Paddocks pit building (grian, 42229671): every garage door on the pit-lane face had a lintel at h 5, 4 of air for a rider coming in from the pit lane (5 inside) | `buildings/gen.py` `pit()`: `GARAGE_LINTEL = False`, the doors open to the slab at h 6 |
| 18 | opening | the boathouse on the rowing basin by the hairpin (grian, 115814115): boat doors 5 m, 4 of air under the lintel | `buildings/expo.py` `boathall()`: `BOAT_DOOR_M` 5 -> 6 |
| 12 | gantry | the Korean pavilion (grian, 310084402), an open hall on posts: 4 of air under the edge beam between the posts | `buildings/expo.py` `korea()`: `KOREA_H_M` 5 -> 6 (roof, eave and brackets one up) |
| 1 | tunnel | the Casino's Québec pavilion (grian): the recessed ground-floor arcade behind its columns, 3 of air | `buildings/expo.py` `quebec()`: `QUEBEC_GROUND_M` 4 -> 6; the floors above step from the new band (same 24 m, same glass) |
| 1 | bridge | Chemin Macdonald under the Pont de la Concorde's approach on Île Sainte-Hélène (rage), 2-5 of air: the generator ramped the deck down to its OSM end over the road | `track/plan.py`: `UNDER_ROADS` {Chemin Macdonald}, the deck holds 5 of air over it (`ROAD_AIR`, `ROAD_SLACK` 1) and drops beyond at up to 1 in 3 (`ROAD_GRADE`) |
| 3 | tunnel / bridge | ramp ends of Avenue Pierre-Dupuy and the Pont des Îles cycleway (rage): the wedge under each ramp's last metres, 2-3 of air over paths | `track/plan.py`: `FILL_AIR` 3 -> 5, a ramp with less than 5 of air under it stands on a stone-brick embankment |

Put by `builds/montreal/clearance_fix.py`: it builds each changed piece with the old and the new values
and puts only the 29,363 cells that differ, tile by tile (13 tiles: 2,4 2,8 4,8 5,2 5,8 6,2 6,3 6,11
7,12 8,12 8,13 8,14 8,15), then compares each: all as wanted. Most of it (22,835) is the Québec pavilion's
facade, whose floor bands all move up with the taller ground floor. The track plan pickle was rewritten
with the new plan; a rebuild from the generators has every fix, and nothing needs running after it. The
building tile grids on disk (`buildings/tile_I_J.grid.json`) and track tiles are the old ones.

### Left as not real: 42 spots

- **19 in the Biosphère** (26288030, x -26061..-25991 z 1693..1760): at the foot (y 70-74) the wedge
  between the plaza apron and the lattice where the sphere's bulge comes down to its base ring, and the
  space under the escalator to the first terrace; high up (y 102-122) the gap between the outer
  triangle net and the inner hexagon net 2 m inside it. The plaza and the museum floors inside have 5
  or more.
- **7 room interiors**: the Jean-Drapeau metro station (91535518) and the Restaurant Le Ste-Hélène
  (697021602), one-storey Expo blocks; five park kiosks (643207350, 1270986625, 697865983,
  1250608012, 1243714700). 3 of air inside over a stone floor, glazed all round, a door 2 high: a room
  nobody rides into.
- **9 eaves of park pavilions and sheds**, mostly over ground falling away from the wall: Pavillon
  d'information (697029049), Chalet de la Plage (433148457, 2), Abri de la colline (82249721), the
  pavilion 1208644114 (3), Vespasiennes des étangs (438638939), shed 16311917. The deep roof overhang
  along a wall, 2-4 of air at its edge.
- **7 tree branches** (scar's ground): a log of a tree's branch 2-4 over a dirt path in the parkland
  (x -26369..-25650). Trees, ridden round; left as grown.

## Edge tiles

Offline: the land outside was already generated (`generators/edge_rings.py`), nothing force-loaded.
`builds/montreal/edge_tiles.py check` stacked each edge tile's grids (deep, ground, opened dams, trunks,
crowns, track, buildings, then the clearance patches), compared the stack with the world and put the
cells that differ within 16 blocks of the box edge, then compared each patch again: all as wanted.

- 62 edge tiles checked (columns i 0 and 11, rows j 0 and 20): 42 clean, 20 differing.
- **538 cells fixed**, all within 16 of the edge, nearly all on the west edge (column 0, 505): stone and
  deepslate the outside generation had turned to ore and blobs (y -63..55), and on the east edge (tile
  11,17) 33 cells of the Seaway dyke's mud seal at y 64-70 that outside water had replaced.
- Left: 86 cells of river water at or under y 67 that ran into low edge cells from the St Lawrence
  outside (tiles 0,10, 8,20 and 11,17): it matches the river. And 838 cells further in (tile 0,10: 705,
  tile 8,20: 133), mud of the riverbed grid where the world holds river water: not from the edge
  (the opened dams and the river level since), counted, not put.
