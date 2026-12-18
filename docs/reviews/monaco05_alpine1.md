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

## Round 2 (after fixes 1–5)

**What I looked at:**
- `raceday.json` and `raceday_plan.json`, the new `footbridges()` and `_stair()` code, and `Kit` for the end positions of each bridge.
- `bridge column` at each bridge end and across the new garage row at z 572.
- Four renders, of which only `crit_alpine_fb3040_2` shows anything useful. `fb3300_2` was taken from inside a building, and `fb2300_2` and `crowd_route_2` were pitched into open sky or sea.

**Could not judge:** the walk south from the s 3300 landing to the harbour stand.

**Pass now:**
- **Garages.** At z 572 they run from x 2375 to past 2400, more than 12 m deep, with all 22 cars placed.
- **The Piscine stand** at 11 m deep with 11 rows: one step a row.
- **The s 3300 bridge.** It spans the straight and the pit lane, from (2253, 393) to (2306, 387), with stairs at both ends, landing at x 2310 east of the pit lane. This removes the old pit-lane crossing.
- **Stand ends.** The open end treads give a way down.

### Score: 8.5 / 10
- **−1.0. Two of the three bridges still connect nothing.**
  - **s 2300:** the left tower at (2549, −9) stands in the harbour, with water at y −16 and a moored hull at (2550, −5). Only the right end has a stair.
  - **s 3040:** the left end at (2416, 892) is still a solid steel tower with no stair, and the plan log shows `stairs: 1`.

  So every spectator goes through s 3300, and a single crowd route is a fault in itself.
- **−0.5. Nine of the 20 marshal posts are still missing.**

### Remaining fixes, ranked
1. **s 2300 bridge (+0.5).** In `footbridges()`, slide `s0` up to ±30 m until both ends have `ground_y` above the sea and both take a stair. If none does, log it as a failure and leave that bridge out rather than build it. Set the config `s` to the station found.
2. **s 3040, left end (2416, 892) (+0.5).** When the "out" and "along" stairs both fail, add a third kind in `_stair()`: a switchback of two flights of 7 steps with a 1.5 m landing, in a 3 × 4 m footprint. Otherwise slide `s0` as in fix 1.
3. **Marshal posts (+0.5).** For the 9 left out, build a 2 × 2 m cabin on two legs, with its floor 2.5 m up over the pavement behind the debris fence. That is about 30 blocks a post.
4. **Guard against this happening again (no score change).** Add a check in `checks.py` that fails when any footbridge in `raceday_plan.json` has fewer than 2 stairs.

Fixes 1 and 2 bring the score to 9.5, or fix 1 and fix 3 to 9.0.

## Round 3 (bridges re-sited, marshal posts searched to 8 m)

**What I looked at:**
- `bridge column` at both ends of the new bridges at s 3036 and s 2288 (end positions from `Kit`), and around the s 2288 left end.
- The old bridge sites: (2549, −9) is now open water and (2416, 892) bare pavement, so both are cleared.
- `raceday_plan.json`: 14 marshal posts built.

No new renders.

**Pass:**
- **s 3036:** both ends are on land, at (2420, 898) and (2451, 875).
- **s 2288:**
  - The right flight comes down at (2568, −49).
  - The left pier stands in the harbour at (2574, −13), next to a moored hull at (2568–2572, −7 to −13), with the deck 13 blocks above the hull.
  - Its flight runs along the quay and lands on ground at (2580, −16), inside the debris fence at (2578, −19).
- With three working crossings, the crowd is no longer funnelled through a single route.

### Score: 9.5 / 10
- **−0.5. Six marshal posts are still missing.** MP2, MP3 and MP4 (s 558, 723, 853) leave the run from MP1 (s 165) to MP5 (s 1084) with no post: about 900 m of the Beau Rivage climb, Massenet and Casino with no marshal in sight. MP9 (s 1715, in the tunnel), MP11 and MP20 are also missing.

**Could not judge:**
- The walk from the s 3300 landing to the harbour stand.
- The pit entry from the air.
- Drainage.

### Remaining fixes
1. **MP2, MP3, MP4 first, then MP11 and MP20 (+0.5).** In `marshal_posts()`, where no ground cell within 8 m behind the barrier is free, raise the post as a 2 × 2 m cabin on two legs, with its floor 2.5 m up over the pavement (or on a building's ground-floor line). That is about 30 blocks a post. MP9 stays out, since the tunnel posts are left out by design.
2. **Guard (no score change).** A `checks.py` line that fails if any footbridge logs fewer than 2 stairs or a pier with no flight landing on ground.
