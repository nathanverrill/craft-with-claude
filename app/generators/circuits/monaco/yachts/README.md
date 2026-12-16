# Monaco yachts detail pass (rage-yachts): stopped before any put

Nothing of this pass is in the world; the 582 old yachts from keralis stand unchanged.
Backup taken first: app/backups/world-v10-20261212-160925.tar.gz.

Done so far (run from app/):
- `python3 -m builds.monaco.yachts.survey` writes `berths.json`: the 582 berths from
  `buildings/landmarks.yachts()` (footprint cells u, v, half), the plan's harbour water,
  and every footprint column (+2 ring, the gap and quay behind the stern) y 55..80 from the saved world.
- `python3 candidates.py` (from app/) lists berths that can grow into 60-80 m superyachts
  (water ahead, 15 m channel left, neighbours on the same stern line absorbed).

Findings to carry on with:
- Footprints all lie in u 1..L; u = 0 is a 1-block water gap behind the stern. Only 102 berths
  have a solid quay behind (top y 63-65); 480 back onto OSM pontoon lines that were never built
  (water), so passerelles/lines there have nothing to reach (logged in f1_issues.md).
- 14 berths have their stern rows under a later quay (stone, y 59-64): trim to the first row
  whose column at y 61 is water or an old hull block, and never touch the rest.
- Old yacht blocks: y 61..70 (hull 61-63, decks 64-67, mast 68-70); one tree leaf at y 69 in a footprint: only clear old-hull blocks.
- Max footprint is 37 m, so the 60-90 m class means extending a berth (candidates above).

Planned kit (not written yet): tender (<7 m), small motor yacht, sport yacht, motor yacht
(20-29 m, flybridge), large motor yacht (30-37 m, 3 decks), superyacht (60-80 m, 4 decks at
5-block pitch so every overhang has 4 air, helipad on foredeck, jacuzzi contained on sun deck
put in a second pass, mast with radar domes), sailing yacht (end-rod mast ~1.3 L, chain stays).
Water at y <= 62 in cleared cells, air above; puts per tile of the stern with
`--say "Monaco: yachts tile i,j" --by rage-yachts`, shape pass then detail pass, then compare.
