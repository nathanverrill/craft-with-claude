Craft with Claude · © 2026 Nathan Verrill · github.com/nathanverrill/craft-with-claude · MIT License · Not affiliated with, endorsed by or supported by Anthropic, Microsoft or Mojang.

# Rwanda (Bugesera): riding clearance and edge tiles (rage-rwanda)

Finishing pass after `app/builds/f1_fix_brief.md`, world online. Box x 12939..15170, z 26209..28436.
Rule: 5 blocks of air over anything a rider uses.

## 1. Riding clearance

Before: 200 spots. After: 193 (`bridge clearance 12939 26209 15170 28436 --json app/out/clearance/rwanda.json`).
Every spot left is in `clearance_left.json` with its reason (numbered as in the new scan).

**None of the 200 was over the race surface or the pit lane except parked machines.** Every low cell was
checked against the track plan's surface columns (`track/plan.pickle`): only 6 spots touched it, 5 of
them the parked paver, dump trucks and excavator standing on the base course, and one (14838 212 27423,
an iron block 2 over the pit lane by the pit wall) that was already gone from the world before this
pass touched it: a leftover status-beacon base, gone with the beacons. The haul-road bridge over the
lap has 6 of air and the start gantry 6 (both in the track plan). No haul road has anything over it.

### Fixed (7 spots)

| What | Spots | How | Where |
|---|---|---|---|
| The conical tower's scaffold birdcage: the first lift of boards at 4 over the paddock paving, and the scaffold post hanging over the east gate (the way in to the tower's door) at 4 | 4 | first lift and the gate opening at 6 (`SCAFF_LIFT` 5 -> 6); the lifts now run 6, 10, 14, 18 and meet the planked deck at 22 | zonex's `buildings/gen.py` `tower()` (credited rage-rwanda) |
| canopy3's floor disc floating over the falling terrace, 2 of air over coarse dirt (canopy1's floated 5 over the slope too, not flagged) | 1 | canopy floors in the done and steel stages stand on gray concrete piers to the ground (`CANOPY_PIERS`) | `buildings/gen.py` `canopy()` |
| a leftover status-beacon base (7 iron blocks hanging at y 219 over the verge at 13941 27023) | 1 | removed (one-off `fill ... replace iron_block`, not from any generator) | world only |
| the pit-lane beacon base above | 1 | gone before this pass | - |

Put into the world by `builds/rwanda/clearance_fix.py` (run from app/: `python3 -m builds.rwanda.clearance_fix`):
it builds the tower with the old and new lift and puts only the 684 cells that differ, then the
169 + 195 pier cells under canopy3 and canopy1 (ground read from the saved world), and compares each
patch: all as wanted. Nothing else in those tiles was touched. The building tile grids on disk
(`buildings/tile_I_J.grid.json`) are the old ones; a rebuild from the generator has the fix.

### Left as not real (193)

| Reason | Spots | Why nobody rides under it |
|---|---|---|
| house | 89 | Rooms inside the village houses already on the land (packed-mud floor, walls 3 high, hipped roof 3 to 5 over the floor). Every low cell is inside a house footprint. |
| stand seats | 60 | The grandstands' seating rakes: precast treads and seats under the roof truss (iron bars) and the clad wave roof. Seating rows, not a way. |
| stand under | 4 | The wedge under the front of each seating rake, between the floor slab and the treads, closed by the 3-high front wall: a ceiling over a stair. |
| pavilion | 12 | The round thatched pavilions by the lake arm: the 1-block thatch eave ring outside each wall, and the room inside. |
| pit wall | 8 | Top of the unfinished blockwork back wall of the pit building under the slab edge: a wall top, not a floor. |
| pit floors | 2 | The pit building's upper storeys (3 of air between slabs). The garages below have 5. |
| unit | 6 | Storeys of the paddock hospitality units: rooms. |
| tree | 6 | Limbs of umbrella acacias over open savanna (the coarse dirt there is the land's texture, not a road). |
| machine | 5 | Parked paver, dump trucks and an excavator on the base course: their own undercarriage. |
| other | 1 | A vanilla overhang (mossy cobblestone ledge) at the box's west edge, no way. |

Not a clearance matter, but seen: at the ends of each wave the stand roof and its truss come down
through the top rows of seats (the roof's low point is below the back treads). Left for zonex.

## 2. Edge tiles

- `builds/rwanda/edge_tiles.py ring` (Monza's script by rage-monza, via Lusail) force-loaded a ring one
  chunk wide outside all four box edges, 16 chunks at a time, waited for each stretch and released
  exactly what it added (566 chunks generated; none of ours left force-loaded).
- `edge_tiles.py check` stacked each edge tile's grids in build order (ground, trunks, crowns, track,
  buildings), compared the stack with the world, put the diff and compared again. The ground
  generator's temporary dams (`ground/dams.json`) are skipped.
- **68 edge tiles checked: 12 clean, 56 fixed, 1,367 cells** on the first pass: 1,357 grass and dirt
  turned into each other (grass spreading or dying since the tiles were written) and 10 water cells.
  A second pass over the 5 tiles that still differed fixed 27 more cells, then 13 on tile 12,0 (dry grass
  washed out, below): about 1,407 cells in all. No ores or stone came in (Rwanda's edge is ordinary
  land at y 55 to 100, where the 200 m blend has brought the model down to the surrounding ground).
- **Fluids at the edges** (a scan of every edge column, y 50 to 320):
  - North edge, tile 12,0 (x 14482..14498, y 57): a trickle of water from a small spring just outside
    the box ran in over the grass. A slip of mine while finding its source (a `fill` that turned the
    flowing water into source blocks) made it spread; all water in x 14470..14520, z 26185..26212 was
    then cleared, the outside spring with it, and the 13 washed-out grass cells put back. Rechecked
    after a save: no water there.
  - East edge, tile 17,2 (x 15160..15170, y 73..74, z 26550..26580): a lava pool from the newly
    generated land outside had run into a cave inside the box, underground under 5 of stone. Sealed
    at the lip: the 104 lava blocks inside the box replaced with stone; the pool outside stays.
  - West edge 12939 26330 and south edge 13120 28436: sea-level water (y 61 to 62) from the new
    ocean next door in a low cell. Left, as the brief says.
- 61 leftover status beacons in the box (none for an open request) were cleared.
