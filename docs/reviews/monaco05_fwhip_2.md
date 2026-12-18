Craft with Claude · © 2026 Nathan Verrill · github.com/nathanverrill/craft-with-claude · MIT License · Not affiliated with, endorsed by or supported by Anthropic, Microsoft or Mojang.

# Monaco at 0.5 m (world-v11): the town, second review in fWhip's manner

Critic: the `fwhip` agent (skills `fwhip-critique`, `critique-format`), 2026-12-17. Follows `docs/reviews/monaco05_fwhip.md` (6/10).
Work judged: district styles and plan by **keralis** (`styles.json`), extruded by `buildings.py` and `rework.py`; ground, sea, trees and
`streetlife.py` (scripts); landmarks by gehry/grian (Casino), keralis (Hôtel de Paris, Fairmont), rizzial (Sainte-Dévote), zonex (Palace),
bdubs, wright/grian, alpine1, judged only as they sit in the town.

## What I looked at

`crit_*.png` (11) and `m05_start_tower.png` against the old `fwhip_*.png`; one new render, `crit_fwhip_harbour_floor.png`
(camera 2600 15 700, yaw 120, pitch 35). Two street-level tries in La Condamine (`crit_fwhip_condamine_street*.png`) came out
inside walls or clipped, so I could not see street life from eye height. `crit_palace_from_harbour.png` is a camera against a
roof and shows nothing of the palace. `bridge column` at five spots; `styles.json`. Track, kerbs, barriers: outside my material.

## Verdict

A real step up. The ground is paved, La Condamine is warm and no longer brown, awnings and trees line Albert 1er, the start
straight has its flags. What still breaks the spell is the edges: the sea floor still shows its rings and sunken scan lumps, and
scan leftovers (poles, speckled faces, roof contour lines) still read as noise from the flythrough heights.

## Score: 7 / 10 (working scale)

Base 7 (four rules hold: Monte-Carlo 4/4, La Condamine and Monaco-Ville 3/4). +1 skyline, +1 street life in patches (awnings,
lamps, flags, terraces seen in `crit_albert1er`, `m05_start_tower`, `crit_pool_aerial`). −1 hard edge (the sea floor, raw stone
banks), −1 mixed window styles (dotted scan faces and blue-striped towers next to the clean bay grid). Fixes 1 and 2 reach 9.

## What works

1. La Condamine's colour (`crit_albert1er`, `crit_condamine`): pink, ochre, white, cream with white piers; one family.
2. Street life where it shows: blue awnings over shopfronts on Albert 1er, flags and palms on the start straight.
3. The Turn 1 view (`crit_turn1_chapel`): cleared trees give a true sight line to Sainte-Dévote between the cliffs.

## Fixes, ranked by gain

1. **The water (+1).** `crit_establish_harbour` lower half, `crit_fwhip_harbour_floor` centre (about x 2480–2620, z 600–760),
   and all sea in x 2150–2850, z 250–1150 and beyond. Concentric depth rings and grey sunken scan mounds show through clear water;
   loose white/sand blobs sit in open water (lower left of `crit_fwhip_harbour_floor`, middle of `crit_establish_harbour`).
   Fix in `sea.py`/`seaclean.py`: every water column gets one bed height, `-16 - min(10, 2 + dist_to_shore_blocks // 6)` clamped,
   plus ±1 noise by 5×5 patch, in `mud`/`gravel`/`sand` by patch; delete every solid component under y -16 not joined to a quay,
   hull or mapped breakwater; delete every solid component above water of under 200 cells not joined to a quay or a hull in
   `boats.py`'s list.
2. **Scan leftovers and window styles (+1).** `crit_fairmont_portier` right: black 1×1 poles rising past the roof of the
   blue-striped tower; Fairmont facade: dotted black single-cell holes. `m05_start_tower` centre: a 2–3 wide brick column ~30
   tall at the end of the straight. Fix in `rework.py`: remove any built column of 1–3 cells cross-section standing more than
   6 blocks above its neighbours; on scan-only facades replace single-cell dark holes with the district bay grid; Tower style:
   `light_blue_stained_glass_pane` only in bays (wall pier every bay), never as unbroken horizontal bands.
3. **Roof contours (+0.5).** `crit_establish_montecarlo` lower right and the Casino/Hôtel de Paris copper roofs: every 1-block
   height step is drawn in trim, so roofs read as maps. Snap each flat roof to at most 3 levels (steps of a whole floor, 7 blocks);
   draw trim only on steps of 7 or more; copper landmark roofs: no trim on inner steps.
4. **Long quay block under the Rock (+0.3).** `crit_rock` left half, the 150 m block on the quay: segments change within one
   salmon tone and the parapet is level. Per 24–36 block segment, alternate hue family (pink / yellow / white terracotta) and
   raise or drop the parapet 2–4 blocks.
5. **Raw stone banks (+0.2).** `crit_casino_district` foreground: grey stone with black stair teeth on the slope below the Casino
   terrace. Replace the stair teeth with full blocks, mix `andesite`, `tuff`, `mossy_stone_bricks` by 3×3 patch, `vine` on top 2 rows.
6. **Copies (+0.2).** `crit_condamine` centre: three identical rounded white-and-brick towers. Give the middle one
   `yellow_terracotta` bays and a parapet 3 blocks higher.

## What I could not judge

Street life and plinths at eye height in La Condamine and Monte-Carlo (renders failed), the palace from the harbour, interiors, night.

## Round 3 (same cameras, new renders)

Looked at: `crit_establish_harbour`, `crit_harbour_water`, `crit_establish_montecarlo`, `crit_fairmont_portier`, `crit_rock`,
`crit_condamine`. The brick column in `m05_start_tower` is the timing tower, by design; withdrawn.

**Score: 8 / 10.** The water now works: one dark bed, no rings, yachts moored abreast at the quays, nothing loose on the sea
(`crit_establish_harbour`). That earns the edges point: 7 base, +1 skyline, +1 street life, +1 edges, −1 mixed window styles
(the tower glass bands are still there). The Portier pole tower is gone, and the flat roofs lower right of `crit_establish_montecarlo` are clean.

Remaining, ranked:
1. **Tower glass bands (+1, reaches 9).** Every `Tower`-style building in `buildings.py`: put `light_blue_stained_glass_pane`
   only inside bays, with a wall pier of 1 block every bay (bay_m 3.5 = 7 blocks) and trim only every second floor, so towers
   share the district's window grid.
2. **Box trees (+0.3).** `crit_condamine`: the dark green leaf slab left of centre and the thin green columns right of centre.
   Delete any leaf mass over 8 blocks tall and 1–4 blocks thick, and replace it with a `trees.py` tree at its base when the cell is
   green in the photos.
3. **Casino copper roof contours (+0.3).** `crit_establish_montecarlo` centre: the copper roof still steps in 1-block rings with
   trim. Snap the landmark roof cells the same way (3 levels, 7 apart), with no trim on inner steps.
4. **Copies and the quay block (+0.2).** `crit_condamine` centre: give the middle of the three towers `yellow_terracotta` bays
   and a parapet 3 blocks higher. `crit_rock` left: alternate pink, yellow and white per 24–36 block segment.

## Round 4 (fresh renders)

Looked at: `crit_establish_montecarlo`, `crit_condamine`, `crit_casino_district`, `crit_fairmont_portier`.

**Score: 9 / 10.** This is 7 base, +1 skyline, +1 street life, +1 edges, −1 copies. The mixed-window deduction is gone: towers now share the
bay grid with piers (`crit_condamine` right, `crit_fairmont_portier` back). The box trees are gone from La Condamine, and the Casino
roof reads as a few broad copper levels, not a contour map. What holds it under 10 is the three identical towers (copies).

Remaining, ranked:
1. **Copies (+1).** `crit_condamine` centre: three identical rounded white-and-brick towers. Give the middle one
   `yellow_terracotta` bays and a parapet 3 blocks higher. In `crit_rock` (left), alternate pink, yellow and white every 24–36 block segment.
2. **Casino bank (+0.3).** `crit_casino_district` foreground: black stair teeth on the slope. Swap the stairs for full blocks in an
   `andesite`/`tuff`/`mossy_stone_bricks` mix by 3x3 patch.
3. **Topiary boxes (+0.2).** `crit_casino_district` centre: square dark-green canopies behind the palms. Round off the corners: drop
   leaf cells where 2 or more horizontal faces are exposed on the top and bottom rows of each canopy.
