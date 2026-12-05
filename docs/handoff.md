# Handoff

> Not affiliated with, endorsed by or supported by Anthropic, Microsoft or Mojang.

Where things stand on 4 December 2026, for a new session starting with no context. Read `CLAUDE.md` first; it holds the working rules. Running and fixing the stack is in `docs/runbook.md`; what everything does is in `docs/guide.md`.

## State

- **Branch:** `main`, pushed and clean. Latest code release: `release-2026-12-04` on GitHub. 256 tests pass (`cd app && PYTHONPATH=. uvx pytest -q tests`).
- **Other branch:** `opencode-experiment`, kept on purpose and not for merging. It swaps Claude Code for OpenCode. It works in outline, but OpenCode doesn't apply `.claude/settings.json`, so the rules that hide secrets don't hold there, and the instant phrases are off.
- **World:** the active world is `world-v5`, also deployed to Apex as release `v5`. The next `/deploy` would be `v6` after `bridge world new v6`, or `v5` again only if the tag is removed.
- **Running services:** may be up or down. Say "let's rock" to start what's missing.

## What was built most recently

1. **Phone page** (`app/bridge/web.py`, `bridge web`, port 8765): hold-to-talk speech from a phone on the home Wi-Fi, even in airplane mode.
   - Speech is turned into text on the computer by whisper.cpp (port 8178).
   - Instant phrases run with no AI; anything else goes to `claude -p`, given on stdin.
   - Paired by a code in `app/.env` (`WEB_TOKEN`); the address and a QR code are in `app/PHONE.txt` and `app/PHONE.png`.
2. **Languages:** quick-phrase word lists for Spanish, Greek and Hebrew (`WORDS` in `web.py`), with near-misses, accents, Hebrew vowel marks and joined Hebrew prefixes handled. `CRAFT_SPEECH_LANGUAGE=es|el|he` sets whisper's language; it hears much better with it set.
3. **Offline proof:** `app/scripts/prove_offline.sh [--keep] [--language=es|el|he]` runs the page, whisper and the bridge in a macOS sandbox (`app/scripts/offline.sb`) that refuses the internet, then checks real requests and audits connections. It needs a player in the game. It passed in all three languages; a real Spanish speaker on a phone got 10 of 13 requests through.
4. **Outside actions:** off by default. `cp app/actions.example.json app/actions.json` turns them on (the copy is gitignored). The rules map Minecraft commands to actions on the Mac, from `app/bridge/actions.py`: night means dark mode, plus rain and thunder sounds and a spoken word. They're checked after every RCON command the server accepts. Rules can only name actions written in code. Delete the JSON file to turn them off.
5. **Whole-second replies** (`app/bridge/cadence.py`): results show on the next whole second after the prompt, up to 10 s. `BRIDGE_CADENCE=0` turns it off.
6. **"Let's rock"** (`bridge play`): starts whatever isn't running.

## Open items

- **Full chain, unproven:** a Greek or Hebrew word becoming a Minecraft command, then dark mode on the Mac, has never run in one go. Every link is proven on its own, but the last attempt found no player online. To run it: join the game, then `app/scripts/prove_offline.sh --language=el`, and check for an `outside` line in `app/logs/events.jsonl`.
- **Native speakers:** Greek and Hebrew were tested with macOS's synthetic voices only.
- **Ideas discussed, not built:**
  - a `flash` action for lightning
  - outside actions triggered by game events (a lever, an area entered), not only commands
  - a smart light, then a simulated drone (PX4), before anything physical
  - a hybrid word and sound lookup, with SQLite before OpenSearch
  - a learning loop for misheard words
  - Latin
- **Accepted risk:** anyone on the home Wi-Fi with the pairing code can use the phone page.
- **Not checksummed:** model downloads in `local-models.sh` are checked against pinned SHA-256s, except the chat model, which llama.cpp downloads itself.
- **Old player names:** real gamertags appear in older commits only, not in current files. Rewriting public history was judged not worth it.

## Secrets

The secrets are in `app/.env`, `app/deploy.env`, `app/JOIN.txt`, `app/PHONE.txt`, `app/PHONE.png` and `app/server/`. All are gitignored and denied to Claude Code. A scan of every tracked file and the git history on 4 December found no passwords, keys, home paths, addresses or real gamertags. How to rotate each secret is in the runbook.

## Working preferences

- **In the game:** act without asking; reply in a sentence; sketch a build at once, then hand it to the builder agent that fits best, chosen fresh each time, not by habit.
- **Features:** each on its own branch, then merged when it's proven. Commit and push only when asked.
- **Pages and reports:** carry the "Craft with Claude · © 2026 Nathan Verrill · … · Not affiliated…" line. Time is given as working hours.
- **Claims:** report results honestly. If a step didn't run, say so; never present a link as proven when it wasn't.
