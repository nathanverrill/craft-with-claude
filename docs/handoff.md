# Handoff

> Craft with Claude · © 2026 Nathan Verrill · [github.com/nathanverrill/craft-with-claude](https://github.com/nathanverrill/craft-with-claude) · MIT License · Not affiliated with, endorsed by or supported by Anthropic, Microsoft or Mojang.

Where things stand on 7 December 2026, for a new session starting with no context. Read `CLAUDE.md` first; it holds the working rules. Running and fixing the stack is in `docs/runbook.md`; what everything does is in `docs/guide.md`; every command and setting is in `docs/reference.md`.

## State

- **Branch:** `main`, pushed and clean. 290 tests pass (`cd app && PYTHONPATH=. uvx pytest -q tests`, or `pytest` where it is installed). The latest code release on GitHub, `release-2026-12-04`, is older than `main`.
- **Other branches:**
  - `library`: the library (search over every agent's research and skills, its own container and MCP server), set aside on 7 December to keep the application simple. How to bring it back is in `docs/changes/2026-12-07-library-set-aside.md`.
  - `opencode-experiment`: kept on purpose and not for merging. It swaps Claude Code for OpenCode, which doesn't apply `.claude/settings.json`, so the rules that hide secrets don't hold there.
- **World:** the active world is `world-v9`. Apex last received `v5`; nothing has been deployed since.
- **Running services:** may be up or down. Say "let's rock" to start what's missing.

## What changed most recently (5 to 7 December)

1. **Placing blocks:** doors, beds, tall plants and hanging blocks go in last by exact `setblock`, since the live connection broke them. Builds placing at the same time no longer wait on each other. A pass joins its build through the build list when it is asked for in the same words (`--say`), and the saved `.nbt` holds every pass.
2. **Checking builds:** `bridge compare` checks a grid or `.nbt` against the world cell by cell and writes a grid of just what differs. `bridge cube` grids can hold over 21,000 kinds of block (before: about 90).
3. **Logs:** every request has an id on its status bar and in the bridge's logs. The server's own log is copied to `app/logs/minecraft/` with addresses removed as each turn ends (`bridge logs`). mcpq's debug lines are on, so the server log shows every block it places. `docs/logging.md` has the details.
4. **Settings:** builds show a tenth at a time (`BRIDGE_GROW_STEPS`), and the bridge's limits are settings, listed in `docs/reference.md`.
5. **Beacon:** it sits on the surface where the work is, not 10 blocks up, and a build started while flying starts on the ground below.

## Open items

- **Undo of build #38** (the Buddha in a Williams car, world-v9): four passes landed in the sky by mistake and were cleared, but the build list's box for #38 now reaches y 225. Undoing #38 would put back far more than the town; use the backup taken before it (`app/backups/world-v9-20261207-095048.tar.gz`) instead.
- **`--on <build>`** uses the spot the build list recorded first. For a build begun with a sketch somewhere else, that is the sketch's spot: give `--at` and `--facing` instead.
- **Snowy biomes:** snow settles on builds there whenever the weather turns. `weather clear 7d` holds it off for a week.
- **Watched by eye:** the tenth-at-a-time animation and the beacon on the surface pass their tests but have not been confirmed by the player in the game.
- **Phone, unproven end to end:** a Greek or Hebrew word becoming a Minecraft command and then dark mode on the Mac has never run in one go (`app/scripts/prove_offline.sh --language=el` with a player in the game, then look for an `outside` line in `app/logs/events.jsonl`). Greek and Hebrew were tested with synthetic voices only.
- **Ideas discussed, not built:** a review pass by the matching architect or designer after a build; a `flash` action for lightning; outside actions triggered by game events; a learning loop for misheard words.
- **Accepted risk:** anyone on the home Wi-Fi with the pairing code can use the phone page.
- **Old player names:** real gamertags appear in older commits only, not in current files.

## Secrets

The secrets are in `app/.env`, `app/deploy.env`, `app/JOIN.txt`, `app/PHONE.txt`, `app/PHONE.png`, `app/server/` and, if it is still on disk, the set-aside library's `app/library/library.env`. All are gitignored and denied to Claude Code. How to rotate each is in the runbook.

## Working preferences

- **In the game:** act without asking; reply in a sentence; sketch a build at once, then hand it to the agents that fit best, chosen fresh each time, not by habit.
- **Features:** each on its own branch, merged when it's proven. Commit and push only when asked.
- **Pages and reports:** carry the "Craft with Claude · © 2026 Nathan Verrill · … · Not affiliated…" line at the top. Time is given as working hours; no estimates of how long Claude's own work will take.
- **Claims:** report results honestly. If a step didn't run, say so; never present a link as proven when it wasn't.
