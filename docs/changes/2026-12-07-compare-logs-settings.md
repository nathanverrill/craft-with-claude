# Checking builds, keeping the server log, and settings for the limits

> Craft with Claude · © 2026 Nathan Verrill · [github.com/nathanverrill/craft-with-claude](https://github.com/nathanverrill/craft-with-claude) · MIT License · Not affiliated with, endorsed by or supported by Anthropic, Microsoft or Mojang.

Prompted by the world-v9 analytics: builders checked by hand more than they placed (177 `cube`
read-backs against 150 puts), `cube` refused six cubes of more than 90 kinds of block, the
container's copy of the server log had rotated away all but the last two hours, and the growing
animation took 72% of live placing time.

## What changed

- **`bridge cube` has no 90-kind limit.** Past the ASCII characters a grid's palette uses letters
  from other alphabets, then CJK ideographs: over 21,000 kinds. Grids are written as UTF-8.
- **`bridge compare <grid or .nbt>`** checks every cell against the saved world. A cell is as
  wanted when the block matches (any air is air) and so does every state the grid names; states
  it leaves out are the world's to choose. The save stores a block whose states are all defaults
  with no states, so those are checked against a table of the game's defaults. It writes
  `app/out/<name>.compare.json` (every difference) and `app/out/<name>.fix.grid.json` (just those
  cells, to `put` again), and exits 1 when anything differs. Where it was put: `--at`/`--facing`,
  `--on <build>`, the grid's own origin, or for a saved `.nbt` the build list entry that saved it.
- **The server's log is copied to `app/logs/minecraft/`** with every address replaced by
  `<address>`: finished logs once, `latest.log` from where the last copy stopped. It runs as each
  turn ends and on `bridge logs`.
- **The animation shows a tenth at a time** (`BRIDGE_GROW_STEPS=10`; `0` is the old layer by
  layer), and its timing is settable. `--pace` still rises a layer at a time.
- **Limits are settings:** live batch size, undo size, builds kept, the join window, the
  `/fill` size, the beacon's height, how long done and failed stay up, how far `--look` reaches,
  and the wait for the last block. The table is in `docs/reference.md`.

## Verified (2026-12-07)

- 300 tests pass (`cd app && pytest`).
- `compare` on the world-v9 "beautiful building": its last two passes matched in every cell
  (1,603 and 74); earlier passes showed only what later passes and the game changed since
  (grass over dirt, composters filling).
- `bridge logs` copied 39 finished logs (from 2026-12-04) and today's 100 MB `latest.log`; a count
  of address-like strings in the copy was 0. A second run took a tenth of a second.

## Not yet verified

- The tenth-at-a-time animation has not been watched in the game.
- `--on` uses the spot the build list recorded, which for a build begun by a sketch is the
  sketch's: give `--at` and `--facing` when the passes went elsewhere.
