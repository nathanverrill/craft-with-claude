# suzuka-experiment-1: what this checkpoint holds

> Craft with Claude · © 2026 Nathan Verrill · github.com/nathanverrill/craft-with-claude · MIT License · Not affiliated with, endorsed by or supported by Anthropic, Microsoft or Mojang.

1 January 2027. The Suzuka experiment as it stood when work on it stopped. It is a record and a comparison reference. The next
version starts fresh in a separate project, `f1-digital-twin`. Nothing here is refined after this tag.

## Approval status

| Item | State |
|---|---|
| The map: `circuit.geojson` (842 features) and `surroundings.geojson` (1,151) | **Approved baseline**, tag `suzuka-baseline-2`. Unchanged since: same SHA-256 |
| Two corrections, `barrier-37` and `runoff-12` (tip trimmed) | Approved one by one, 1 January 2027. In the candidate only |
| Candidate map (938 features: the 842, plus 96 proposed) | **Experimental. Never approved** |
| Paddock uses, season 2026 (8) | **Experimental. Never approved** |
| Reservation (372,136 m2, one piece, five sections) | **Experimental. Never approved** |
| 2D replay of the 2025 race on the approved map | Working. A check, not a product |
| Compact replay package (2 Hz) | Working, but placed on an **older, coarser circuit** than the approved map (below) |
| Half-metre Minecraft build | Finished 30 December. Built from the approved map, before the candidate and the reservation |

## Results

**Map.** Lap 5,807.3 m against 5,807 official. 18 of 18 corners. Widths measured separately in two photographs: middle 0.43 m apart,
95% within 1.15 m. Edges fixed by hand on 1,568 of 5,807 m. No feature without a source or evidence. Height 17.4 to 57.7 m; five stretches
inferred at the crossover and tunnels.

**Race on the map** (2025, OpenF1 session 10006, `replay/on_map.py`). 379,219 positions, 20 cars, one shift, turn and scale, no car snapped.

| | Middle | 95% within |
|---|---:|---:|
| Main track (376,812 positions), from the centre line | 1.0 m | 3.3 m |
| Pit lane (2,407 positions), from the pit lane line | 0.6 m | 1.3 m |

None lie outside both. Moving the race by 5 m drops the share on the road to 81%, so the check can fail.

**Pit stops** (measured for this record from the 10 Hz tracks). All 21 recorded stops show a standing car. Time at rest is a middle 0.2 s
under the official stop time, 0.7 s at most. Each car is on the pit route about 7 s longer than the official lane time; the two are not
measured between the same points.

**Recorded positions** arrive a middle 0.24 s apart, 99% within 0.52 s, 3.3 s at worst.

**Compact package:** 641 KB for the whole race; decoded positions within 0.58 m (95%) of the 10 Hz tracks.

**Reservation** (m2): circuit 65,587; pit lane 5,899; pit complex 14,980; run-off, verges, escape, link and service roads 239,286;
race-weekend ground 46,384.

## Known limits and open issues

**Map and candidate**
- The ground is as photographed on 31 July 2025 (Esri). Not checked for changes before the 2026 race.
- Service roads, paddocks and verges were missed by the approved map and found only when an agent read the FIA's plans against the
  photographs, after the map was frozen.
- 73 proposed verges were cut by script and their surface read from picture colour; 24 are low confidence. Surfaces were never reviewed.
- Service road edges are good to about 2 m; two pieces are low confidence, and where the outer road ends (drawn to about lap 2,100 m) is not known.
- Paddocks S, C and D are low confidence. Which lot is C and which D is uncertain.
- The close-up pictures were only partly inspected.
- Light panels are 2025 (22 of them; the FIA's 2026 map numbers 29). Marshal posts, barrier openings, garage bays and grid slots are not mapped:
  `event_configuration_todo.md`.

**Reservation**
- It has no road levels: at the crossover both roads fall in one flat shape.
- Its edge has jogs of up to about 8 m, and it takes in about 1,200 m2 of wood by the chicane.
- Team offices, the Center House and the yard at the pit exit are not reserved.

**Race**
- Two replay paths exist and do not agree. `replay/on_map.py` uses the approved map. `replay/race.py` and `package.py`, which make the
  compact package, use the older circuit in `data/place/suzuka/` (TUMFTM centre line, coarse worldwide heights, 5,802.7 m).
- **The clock offset is not settled.** On the approved map the positions run 0.51 s ahead of the timing clock. The 0.28 s written in the
  package and `event.json` is a Monaco figure fixed in the code (`race.py`, "median of 1,365 laps"). It was never measured at Suzuka.
- The package leaves out flags and race control messages, though the recording has them.
- The race is 2025. The 2026 race (session 11253) has not been fetched.
- The check cannot show track width, pit boxes, cars running wide or errors under about 2 m.

## Recovering it

1. Check out tag `suzuka-experiment-1`.
2. From the private repository `nathanverrill/craft-with-claude-worlds`, unzip in this order:
   - release `suzuka-baseline-2`, into `mvp/data/`: photographs, heights, map data, the FIA drawing, the recorded race, the approved map;
   - release `suzuka-experiment-1`, into the root of the checkout: everything since (list below).
3. Check: `shasum -a 256 -c mvp/data/suzuka-experiment-1.sha256`.

Tested on 1 January 2027 in an empty folder: every checksum matched, and rebuilding the race check, the candidate map and the
reservation gave identical files. Rebuilt on another day, the candidate and the reservation differ only in their `made` date. The scripts
need the Python set-up in `mvp/geopackage/README.md`.

The second archive holds the candidate map, corrections and paddock uses; the three reservation files; the F1 diagrams; the older circuit
and its sources; both forms of the race; the local replay page; the research on building heights with its photographs; and the previews.

**Kept private, and why.** The reservation files are traced from Esri photographs or made from shapes that were, so they are not in this
public repository. They are listed in `mvp/.gitignore`. Private storage does not settle a licence: each source's terms are in `mvp/data/circuits/suzuka/sources.json` and
`mvp/data/heights/suzuka/README.md`, and must be met or cleared before anything is released.

**Not in the archives:** the Minecraft world and its build files (`mvp/data/minecraft/`, 3.9 GB), which the scripts in `mvp/minecraft/`
make from the approved map, and the Monaco working data.

## Who made it

Nathan Verrill directed the work and approved what is approved. Claude coordinated it, wrote the scripts, and measured and traced the approved
map. AdamsApple (agent) drew the proposed features and the reservation, and reviewed them against the FIA's plans. The circuit
inspector (agent) checked the approved map independently and found 17 faults before it was frozen. Sources are credited per feature.
