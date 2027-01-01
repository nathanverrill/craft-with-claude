# Suzuka: season-specific items left for later

Decided by Nathan on 2027-01-01: build the place once, configure it for each event. These change from season to season, so they are not part of the map of the place and were not researched further. What the map already holds stays as it is, with its season.

Found by comparing the map with the FIA's 2026 Japanese Grand Prix document (`mvp/data/geopackage/suzuka/raw/fia_2026_map/suzuka_2026.pdf`, 2026-03-26). Positions on that document are schematic: none of these may be placed from it alone.

- **Light panels.** The FIA 2026 map numbers 29. The map holds 22 (`marshal_light`), from 2025 timing data. Panels 23 to 29 (West straight, 130R, chicane, pit entry) are not in it.
- **Marshal posts.** About 31 on the FIA map (M0.5 to M18). The map has no such layer.
- **Barrier openings.** About 22 push-in openings and two drive-in refuges (inside Spoon between T13 and T14; right at T7) on the FIA emergency exits map. The map's barriers carry none.
- **Pit lane.** 55 numbered garages, the fast lane, the 80 km/h limit line, Safety Car Lines 1 and 2, pit entry status panels 28 and 29, the blue-flag marshal, the collection point. The map's `marking-2` and `marking-3` are probably the two Safety Car lines (they say so, as a judgement).
- **Grid positions.** None in the map.
- **Timing lines.** Kept as they are. Two differ from the FIA's wording when measured from the map's corner points (speed trap 133 m after T15 against "70 m after"; overtake activation 59 m before T18 against "apex of T18"); the sector ends agree within 8 m. Probably a matter of where T15 and T18 are referenced. Not to be moved for that reason alone.
- **Paddock and other uses of ground.** Recorded by season in `mvp/data/circuits/suzuka/candidate/event_uses.geojson`, apart from the ground itself.
- **Temporary stands, signage and other race-weekend structures.** Not started.

The F1-published 2026 diagram (formula1.com, fetched 2027-01-01 at Nathan's word; © Formula One, reference only) is `mvp/data/geopackage/suzuka/raw/f1_map/suzuka_2026_detailed.png`. It shows two straight mode zones (the main straight and the West straight), overtake detection at the chicane exit, overtake activation at T18, the speed trap after T15 and the three sectors. It is a schematic: use it to know what exists in 2026, not where.
