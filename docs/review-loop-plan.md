# Fixing the review loop: Monaco first, then every circuit

> Craft with Claude · © 2026 Nathan Verrill · [github.com/nathanverrill/craft-with-claude](https://github.com/nathanverrill/craft-with-claude) · MIT License · Not affiliated with, endorsed by or supported by Anthropic, Microsoft or Mojang.

Written 2026-12-21, at the end of the session that took Monaco (`monaco05`, world `world-v11`, branch
`monaco-half-metre`) to release `monaco v0.9.3`. Start a fresh session from this file.

## Where things stand

- **The world:** `world-v11`, released as `monaco v0.9.3` to the private repo
  `nathanverrill/craft-with-claude-worlds`. The last backup is `app/backups/world-v11-20261221-125350.tar.gz`,
  taken before the floating fix.
- **The branch:** the last 9 commits are not pushed (`d36594a` .. `8db2f36`).
- **The last scores:**

  | Critic | Score |
  | --- | --- |
  | F1 | 8.9 |
  | AdamsApple | 9.3 |
  | DrDonut | 9.0 |
  | fWhip | 9 |
  | Alpine1 | 9.5 |

  These scores are biased (problem 1 below), so they are not a baseline.
- **The reviews:** in `docs/reviews/monaco05_*.md`. F1, AdamsApple and DrDonut have rounds 2–7 there.
- **The floating-block check:** `app/generators/floating.py`, with its tests, and the "Nothing floats" rule in `WORLD_CONFIG.md`.
  - Its `--fix` wrote 15,089 cells straight into the world, which is drift (problem 4).
  - The check is not in `checks.py`.

## The problems, checked against the repo

1. **Critics mark their own homework.** Each round a critic got its earlier reviews, its own fix list
   and a list of changes. It then predicted its next score and confirmed it. Decimal scores add false
   precision. fWhip scores by formula (base 7, ±1).
2. **Scores are not comparable from round to round.**
   - The coordinator picks a new set of pictures each round. DrDonut fell from 8.3 to 8.1 only because it saw close-ups for the first time.
   - The early review cameras (`crit_establish_harbour` and the rest) are nowhere in the repo.
   - The F1 and AdamsApple render cameras are in `app/out/render/*_cameras.json`, which is not committed.
3. **Look fixes are never checked against the aerial photos.** The DrDonut changes to the Fairmont, the
   Hotel de Paris and the Oceanographic Museum (rounds 5–7) and fWhip's colour changes were never checked
   against the IGN photos. DrDonut rates contest entries for wow; it was never meant to judge accuracy.
4. **The world has drifted from the code.** The world was written by six routes:
   - the generators;
   - `rework.py`, which writes "only where the world still holds the old design", so the result depends on the order the passes ran;
   - `fixes/*.py`;
   - agents' `bridge put` placements;
   - `--box` strip rewrites;
   - `floating.py --fix`.

   Rerunning the scripts does not give the released world.
5. **One-off scripts only work on one computer.** `app/generators/circuits/monaco05/fixes/rock_stubs.py` and
   `museum_palette.py` contain `/Users/ai/craft-with-claude`, read gitignored files, and patch the world, not the
   generator that made the fault.
6. **Repeated complaints never became checks.** Two examples:
   - Alpine1 asked twice for a footbridge-stairs check, and `checks.py` has none.
   - Problems the critics found in the world (floating booms and roofs, steps in the pit lane) came back pass after pass, because only a critic was looking for them.
7. **Costs are not recorded.** No review file has tokens or time; they were reported only in chat. `docs/handoff.md`
   is stale (it still says fWhip is "still to run").

## The plan

Do these in order. Steps 1–3 are cheap and stop the drift in scores. Step 4 is the big one. One session per step is fine.

### 1. Freeze the review views (no agent)

- Commit `app/generators/circuits/monaco05/review_cameras.json`: one fixed set of 8–12 shots.
  - Shots: establishing harbour, start straight and grid, pit lane both ends, Casino square, Fairmont hairpin, tunnel exit, chicane, Rascasse, the Rock.
  - Gather them from `critic_cameras.json`, `cameras.json` and `app/out/render/{f1r*,aa*,r5*}_cameras.json`.
- Add `bridge render --set review_cameras.json --out-dir app/out/render/review/<round>/`, or a small script that renders every shot in the set.
  - Every critic sees the same set every round.
  - A new shot means a new baseline, noted in the review.
- Also keep the review figures: `app/generators/circuit/review_figures.py` writes a JSON of measurements read from the world.
  - Pit-lane steps, fast-lane clearance, floating groups, footbridge stairs.
  - Critics read the figures, not their own scans.

**Done 2026-12-21.**
- `app/generators/circuits/monaco05/review_cameras.json`: 11 shots, one sun. Seven come from earlier cameras (AdamsApple's pit entry, F1's pit exit, DrDonut's Hotel de Paris aerial for Casino Square) or from the broadcast camera mounts C06/C09/C14/C16/C21/C24, aimed at a track station. The harbour establishing shot and the Rock are new: the old `m05_harbour` camera now stands in a tree.
- `python3 -m bridge render --set <file> --out-dir app/out/render/review/<round>` renders the set and writes `set.json` with the camera file's SHA-256. Low-resolution previews of every shot are in `app/out/render/review/preview/`.
- `app/generators/circuit/review_figures.py monaco05` takes about 3 minutes with the floating scan and 2 seconds without (`--no-floating`). Its first reading of world-v11:
  - 8 full-block steps in the pit lane's surface;
  - 88 columns with something 2 or more blocks high inside the lane's width (the exit lights and the concrete edge wall at s 145-151, among others);
  - 7 blocks of the start gantry 5.5-6 m over the fast lane at s 0;
  - the footbridge at s 2300 has no stairs on its left side;
  - footbridge clearance is 5.5, 6.0 and 5.5 m against the 6.5 m the config asks;
  - 0 floating groups.

  Step 2 decides which of these fail.
- Caution for step 2: 26.x saves store a block in its default state as a bare name, so a slab with no `type` is a bottom slab. Any sampler that looks for `type=bottom` counts every such slab as a full block.

### 2. Turn repeated complaints into checks (no agent)

Add pass/fail lines to `app/generators/circuit/checks.py`, each with a test in `app/tests/`:

- **Nothing floats** inside the circuit's frame: call `generators.floating` with `--box` from `frame.json`.
- **Footbridges:** every footbridge over the track has stairs at both ends and 5 blocks of clearance (WORLD_CONFIG "Room to ride under").
- **Pit lane:** no full-block step anywhere in the lane's own surface. Use the sampler the round-6 and round-7 fix agents wrote and left in the scratchpad; rewrite it in the repo.
- **Fast lane clear:** nothing over the fast lane between 1 m and 6 m up.
- **Rock stubs in open water** (fixes/rock_stubs.py's target) and **contour rings on roofs** (DrDonut's round-2 complaint).
- **Marshal posts:** every post in `raceday.json` is present in the world.

After this step a critic judges only what no script can.

**Done 2026-12-21.** `checks.py` now ends with seven lines judged from `review_figures.py`'s figures:

| Check | Result |
| --- | --- |
| floating | pass |
| pit_steps | pass |
| fast_lane | **fail** |
| footbridges | **fail** |
| marshal_posts | pass |
| flat_roofs | pass |
| sea_stubs | **fail** |

Settings are in `circuits/monaco05/checks.json`; tests are in `app/tests/test_circuit_checks.py`. The three failures go to step 4 as generator fixes:
- 7 start-gantry blocks 5.5–6 m over the fast lane at s 0;
- no left stairs on the s 2298 footbridge;
- 154 rock stubs in open water outside the box the one-off fix cleared.

Notes on how the checks work:
- Pit-lane columns are found by the chiseled tuff the strip lays under every lane cell, not by the nominal width. The 8 "steps" in step 1's figures were garage floors and edge blocks beside the lane.
- The roof check covers only roofs named as flat in `checks.json`. Ornamented roofs (the Palace, the Yacht Club, Sainte-Dévote) ripple by design.

**Finished 2026-12-21: all 13 checks pass.** Fixes:
- the gantry's underside is counted from the air over the road, and its span is joined face to face;
- the old footbridge copy at s 2300 is cleared (`footbridge.erase_s`, plus one 45-block pillar cleared by hand);
- `fixes/rock_stubs.py` clears stubs over the whole sea and leaves piles under a deck.

The plan stops here: steps 3–6 are not being done.

### 3. Re-score honestly: accuracy first (agents, about 300k tokens)

- **Fresh critics.** Each round's critic gets:
  - the frozen render set and the review figures;
  - a fixed scoring guide;
  - **no** earlier reviews and no change list.

  Earlier reviews go only to whoever makes the fixes.
- **Whole-number scores**, no "+0.x per fix" predictions.
- **Accuracy is the gate:** run F1 and AdamsApple fresh, then Alpine1 for layout.
- **Look fixes need photo evidence:** before one goes in, compare it with the IGN aerial photo of that spot (`aerial-reference` skill).
  - Reject a fix that makes the place less like Monaco, and say so in the review.
  - Recheck the DrDonut-era changes (Fairmont crown and planters, Hotel de Paris roofs, museum palette) against the photos, and revert any that fail.
- **Narrow DrDonut's role.** It becomes a "does each landmark read as itself" check against a photo, or a minor input only.
- **A new target:** accuracy ≥ 8 from F1 and AdamsApple, Alpine1 ≥ 8, and all checks pass. Then look scores.

### 4. Make the world reproducible from the repo (Sonnet agents for the mechanical parts)

- **Fold every fix into its generator or the circuit's config, then delete them:**
  - `fixes/rock_stubs.py` goes into the ground/sea pass.
  - `fixes/museum_palette.py` goes into `landmarks/oceanographic.py`.
  - The `roofprops` and `.fix.grid` puts go into their landmark generators.
  - The `rework.py` passes are folded in, and `rework.py` is removed or made order-independent.
- **Floating:** each generator runs the floating check on its own output before writing.
  - Joins and posts become part of the design. The Casino and Palace roofs need their walls modelled.
  - The world-level `floating.py --fix` stays a last resort, and every use of it is logged.
- **No hard-coded paths:** grep for `/Users/` under `app/` and fix every hit.
- **Prove it:**
  - Rebuild Monaco into a scratch world (`WORLD_REGION_DIR` pointing at a copy) from the committed inputs only.
  - Diff it against the release, per region (`bridge compare` or a region-file diff script).
  - Every difference is drift: either fix the code or accept the world as the new truth and record why.
  - Add this rebuild-and-diff as a script, so it can be rerun.
- **Store the inputs:** the scan rasters, the strip plan and `stations.csv` go to the private data repo (`app/data`, `data_repo.py sync`). Alternatively the world release carries them. Either way, another computer can rebuild.

### 5. Record the cost of every round (no agent)

- At the end of every review file round, add a line: critic, model, tokens, tool calls, minutes, score change. Fix passes get the same line.
  - The figures come from the task notifications.
  - Better still, `bridge report` or a small script writes them from the logs.
- **The stop rule:** stop when a round gains less than about 0.3 (once scores are whole numbers: no gain) for its cost.

### 6. Housekeeping

- Update `docs/handoff.md`.
- Push the branch once the user asks.
- Release `monaco v0.10` only after step 4's rebuild-and-diff is clean.

## Do not

- Patch the world directly to satisfy a critic. Change the generator or config, then rerun it.
- Give a critic its own earlier review or a list of what was fixed.
- Accept a fix agent's own report as proof. Checks and figures read from the saved world are the proof.
