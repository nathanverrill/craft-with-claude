# Monaco at 0.5 m: facilities review (alpine1)

> Craft with Claude · © 2026 Nathan Verrill · github.com/nathanverrill/craft-with-claude · MIT License · Not affiliated with, endorsed by or supported by Anthropic, Microsoft or Mojang.

Critic: **alpine1** agent (`alpine1-critique`, `critique-format`). The circuit checks (pit lane, paddock, stands, crowd access) extend Alpine1's planner's method. They are not his published words.
Work judged: the track config by **adamsapple**; the race-day kit designed from the **f1**, **alpine1** and **adamsapple** reviews, with the Piscine stand changed by **keralis**; all of it placed by the shared scripts `strip.py`, `raceday.py` and `ads.py`.

## What I looked at
- `raceday.json`, `track_config.json`, `README.md`, the garage, grandstand and footbridge code in `raceday.py`, `checks.json` (6 of 6 pass) and `playback_check.json` (0 blocked stations).
- Renders: `m05_start_tower`, `crit_turn1_chapel`, `crit_pool_aerial`, `crit_harbour_water`, `crit_albert1er` and `crit_fairmont_portier`. I made `crit_alpine_pit_aerial`, `_garages`, `_pitlane_garages`, `_paddock` and `_footbridge3250`. My sixth, `_pitentry`, came out blank because the camera was inside a building, so I went one render over the five allowed.
- `bridge column` across the garages at z 683 and across the footbridge at x 2270–2350, z 490.
- The room behind the pit lane, measured with `raceday.Kit` at every 10 m of pit-lane station from 2960 to 3550 (the same test `garages()` uses).

**Could not judge:** the pit entry from the air, the garage and stand interiors, night lighting, how the track drains, and the base of the timing tower.

## Verdict
The cars are well served: they have a clean lap, a one-way pit lane on the real quay with a fast lane and a working lane, and an exit that rejoins behind the wall after Sainte-Dévote. The people are not. None of the three footbridges has a stair. The stands inside the lap therefore have no way in. Half the garages cannot hold a car. **Five faults stand between this and a 9.**

## Score: 5.5 / 10 (function first; nothing added for looks)
- **−1.5. The footbridges cannot be climbed** (s 2300, 3040, 3250). Each end is a solid tower of `light_gray_concrete` from the ground to the deck (`footbridges()`, the `tower` cells). With no stair, the crowd has no route to the harbour, Piscine and Piscine–Rascasse stands, which hold most of the seats.
- **−1.0. Six garages are shallower than a car.** At pit-lane stations 3030–3155 (z 864 to 655) the room behind the lane is 3.75–5.5 m before the Piscine–Rascasse track's fence. At z 683 the garage runs only x 2411–2418 (4 m). A car is 11 rows, 5.5 m. By my measure these are the garages nearest the **pit entry**, not the start. From pit-lane station 3160 on there is 12 m or more of room.
- **−0.5. The Piscine stand (s 2685–2715) is nearly flat.** It rises 3 m over 24 m, about 7°. Its 30 rows share six 0.5 m steps, so about five rows sit on each step and only the front row of each step can see the track.
- **−0.5. The s 3250 bridge leads to a dead end.** Its east end lands at x 2306, between the straight and the pit lane (x 2340–2350). The only way on from there is across the pit lane at grade.
- **−0.5. The stands can only be left by the front.** In `grandstand()` the ends and backs are walled (`closed = end or back`). A crowd of 37 rows (the harbour stand, 110 m long) can leave only along the 6 m strip behind the barrier, which the marshals also use.
- **−0.5. Nine of the 20 marshal posts are missing** because there is no room for them behind the barrier.

**Pass:**
- The pit lane, on OSM's Voie des stands: one direction, fast and working lanes, a pit wall.
- The pit exit, s 155–246.
- The start gantry: 6 m clear.
- The pit-exit lights.
- The Nouvelle chicane escape road: open inside, kerb only.
- Tecpro at the heavy corners.
- The pole lap meets no block.
- The ad boards stay off the run-off.
- The harbour water and quays seen in `crit_harbour_water` and `crit_fairmont_portier`.

## Fixes, ranked by gain
1. **Stairs on every footbridge (+1.5).** Where: both ends of the bridges at s 2300, 3040 and 3250. What: in `footbridges()`, replace the solid tower with a straight flight of 13 stair blocks (6.5 m rise), 6 blocks wide, running parallel to the track behind the barrier, with a 2-block landing at the deck. That is about 80 stairs at each end and about 500 in all, plus a post every 3 m under the flight.
2. **Move the garages to where a car fits (+1.0).** Where: pit-lane stations 3050–3155. What: in `raceday.json`, `garages` from 3160 to 3300, count 11, which gives 12.7 m per bay and 12 m of depth. Let `garages()` clear the scan-only blocks it meets at 3255–3300 (only 3 to 5 of 24 cells are free there today). Use the freed 4 m strip at 3050–3155 for tyre and FIA bays with no cars.
3. **Give the Piscine stand a rake (+0.5).** In `raceday.json`, Piscine stand: `depth_m` 11, `rows` 11, `front_h_m` 0.5, `back_h_m` 6.0. That makes one 0.5 m step per row, about 27°, and keeps it under the diving tower.
4. **Land the s 3250 bridge beyond the pit lane (+0.5).** Lengthen the east span by about 40 m (`dr` measured to the outer edge of the pit lane, not the track's barrier) and land it behind the last garage. Or move the bridge to s 3300, past the garage row.
5. **Exits at the ends and back of the stands (+0.5).** In `grandstand()`, leave a 2 m opening with a stair at both ends, and one at the back wherever an aisle meets the top row (every `aisle` metres). That makes about 12 exits on the harbour stand.
6. **Raised posts for the 9 missing marshal posts (+0.5).** Where there is no room behind the barrier, put a 2 × 2 m cabin on two legs with its floor 2.5 m up, over the pavement behind the debris fence. That is about 30 blocks a post.

Fixes 1, 2 and two of 3–6 together reach **9.0**.

## What I could not judge
- The pit entry: my render failed.
- Inside the garages and under the stands.
- The lights at night.
- Where the track and the stands drain.
- Seat counts against the ACM seating plan. There is no number for them in the data.
