# The bridge's command line split into modules

> Craft with Claude · © 2026 Nathan Verrill · [github.com/nathanverrill/craft-with-claude](https://github.com/nathanverrill/craft-with-claude) · MIT License · Not affiliated with, endorsed by or supported by Anthropic, Microsoft or Mojang.

`app/bridge/__main__.py` had grown to 1,694 lines: the argument parser, and most of the bridge's
work. It now holds only the arguments and the dispatch (294 lines). The rest moved, unchanged, to:

| Module | What moved there |
| --- | --- |
| `common.py` | where the bridge runs, `.env`, the server connection, the mark that the world changed |
| `startup.py` | `setup`, `play`, `web` |
| `where.py` | the player, their line of sight, where a build goes, the beacon's spot |
| `placing.py` | sending blocks, lifting players out of the way, the undo snapshot, the beacon around a build |
| `spec.py` | box specs, build parameters, command files |
| `request.py` | the prompt hook (`heard`) and `bridge status` |
| `commands.py` | the smaller commands |
| `cube.py` | `cube`, `put`, `compare` and saving builds, below the grid format |

`python3 -m bridge` works as before; only code that imported from `bridge.__main__` changed
(the tests and two scripts).

## Found on the way

`bridge stats collect`, run by the Stop hook as each turn ends, had been failing on a transcript
with an empty token count, so `turns.jsonl` had stopped growing and the copy of the server's log
that runs with it was skipped. Empty counts now count as none, and the log copy runs first.

## Verified (2026-12-07)

- 291 tests pass.
- Every command's `--help` works; `list`, `world`, `saved`, `builds`, `pose`, `logs`,
  `stats collect` and `report` ran against the live server and logs.
- Not run since the split: a build placed in the game.
