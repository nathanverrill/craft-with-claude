# Live placement: blocks over mcpq instead of one RCON command each

2 December 2026, local (dev) server only. Apex receives the world's blocks and nothing else, so none of this reaches production.

## Result

Placing a full pond build of 16,056 blocks took **6.37 s over RCON and 0.25 s over the live connection: 25 times faster**. Both versions placed a random sample of 300 blocks correctly. Clearing it took 3.0 s against 0.19 s.

| | Before: RCON | After: mcpq | Change |
| --- | ---: | ---: | ---: |
| Calls to the server | 4,378 commands | 26 calls (one per block type) | 168× fewer |
| Time to place 16,056 blocks | 6.37 s | 0.25 s | 25× faster |
| Time to clear them | 3.00 s | 0.19 s | 16× faster |
| Errors | 0 | 0 | |
| Sample of 300 cells correct | 300/300 | 300/300 | |

Measured with `app/scripts/bench_placement.py`. On the day, the script used a full pond made by reusable generator parts, built in empty sky at y 200 and up, with water swapped for stained glass and anything that needs support for plain glass, so nothing flowed or dropped. Those parts have since been removed; the script now builds a similar made-up landscape of about 16,000 blocks over 26 kinds. The area is force-loaded during the test. Raw result: `app/logs/bench-placement-20261202-151651.json`.

For scale, the real lily pond build sent 6,338 commands over RCON in 6.26 s, plus 1,216 more for the gravel sweep (`app/logs/events.jsonl`).

## Why it was slow before

A generator describes a build block by block. The bridge merges neighbouring identical blocks into `fill` boxes, but varied surfaces barely merge. Graded land has a different height in every column, a painted floor alternates two colours in small touches, and a willow is mostly single leaves. The pond's roughly 52,000 changed blocks therefore became 6,338 commands, about 8 blocks each.

RCON sends one command, waits for its reply and then sends the next. Each round trip is about 1 ms, so the cost grows with the number of commands, not the number of blocks.

## What changed

- **Optional dependency.** `app/bridge/live.py` uses the mcpq Python client from `app/.deps`, installed by `python3 -m bridge setup --live` and gitignored. It talks to the mcpq 2.3 Paper plugin.
- **Plugin.** The plugin is pinned in `app/docker-compose.yml`. Its port 1789 is published on `127.0.0.1` only, because the plugin has no password: anything that can reach the port can control the server. `app/patches/mcpq.json` makes it listen inside the container so the port mapping reaches it.
- **How placing works.** For a batch of plain `fill` and `setblock` commands, the bridge works out the final block of every cell and groups the cells by block type. It then sends each group in one call, in a safe order:
  1. solids and leaves;
  2. air;
  3. fluids;
  4. things that need support, such as plants, lily pads, fences and torches.
- **Writes land on the next tick.** The bridge reads the last solid cell back and waits until it shows the new block, so the timing and the status bar mean "in the world", not "queued".
- **Fallback to RCON.** RCON is used, as before, for:
  - commands with a mode (`hollow`, `keep`, `outline`, `destroy`, `replace`);
  - `--pace`, because layer-by-layer recording needs individual commands;
  - batches over 2,000,000 cells;
  - `BRIDGE_LIVE=0`;
  - any time the plugin or the client is missing or doesn't answer.
- **Unchanged.** Undo snapshots and the build list are unchanged. They read the saved world files before the blocks go in.
- **Logging.** Every batch in `app/logs/events.jsonl` now records `transport` (`mcpq` or `rcon`) and, for mcpq, `calls`.
- **Tests.** `app/tests/test_live.py` covers turning commands into cells, the fallback cases and the placing order. 127 tests pass.

## What was tried and not adopted

- **Amulet, to read the world.** The stable 1.9 release needs a C++20 compiler to build one of its parts, and there isn't one on this Mac. The 2.0 pre-release (amulet-core 2.0.11a2, amulet-level 1.0.7a0) installs and opens the world, but:
  - it can't find 26.3's chunks under `dimensions/minecraft/overworld/region` without a link to that folder;
  - it then fails with "Block has no Name attribute" on the 26.3 chunk format.
- **mcpq for reading in bulk.** It works, but slowly: about 3.6 ms a block (4,096 blocks in 14.8 s). It is good for single lookups (1.7 ms a block). For whole areas the bridge's own file reader stays.
- **mcpq events to keep a live copy of the world.** The plugin only reports players hitting blocks, chat, joins and leaves, deaths and projectile hits. It doesn't report blocks being placed or broken, so it can't keep a copy of the world current.

## The survey, for reference

For the pond's 80 × 64 area a survey takes about a second in all:

| Step | Time |
| --- | --- |
| `save-all flush` over RCON | 0.25 to 0.9 s |
| Reading the region files with the bridge's own reader | 0.40 s |
| JSON for the agents (120 KB) | 0.001 s |
| Top and front pictures | 0.09 s |

The output has, for each column: ground height, ground block, water depth, and the top of anything standing on it, such as trees. It also has the origin and facing that turn local (right, forward) positions into world positions. Generators read that file. Builder agents read it and look at the two pictures.

The four minutes that looked like "reading the site" during the pond build were the builder agent thinking, not the survey.

## Recommended next steps

1. **Done (same day): builds grow in view.** Passes now rise layer by layer over up to 6 seconds, and the status bar counts blocks placed. The original step was: **Make builds visible as they grow.** With placement this fast, a generator can run every pass, or even parts of a pass, as soon as it is written. Have builders send each pass the moment it exists (already in `CLAUDE.md`), and show a short "placed N blocks" line on the status bar for each pass.
2. **Move undo snapshots and spot checks to mcpq where they are small.** A snapshot of a few thousand cells could be read live instead of flushing the world to disk first. Above a few thousand cells, the file reader is faster.
3. **A local copy of the world for agents.** Keep surveyed areas in memory as numpy arrays on top of the bridge's own reader. Update them from what the bridge itself places (it knows every cell) and from a fresh read after a flush. That gives agents fast height and block queries without re-surveying.
4. **Player edits as they happen.** Try CoreProtect, which records every block players place or break, Bedrock players included, with a database the bridge can query. Or write a small plugin that streams place and break events. Then the local copy also follows what people build by hand.
5. **Send RCON commands in batches** for the paths that still use it (modes, `--pace`). Writing many commands before reading the replies should cut those round trips too.
6. **Keep the benchmark.** Re-run `app/scripts/bench_placement.py` after updating Paper or the plugin. It records its result in `app/logs/`.
