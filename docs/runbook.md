# Runbook

> Craft with Claude · © 2026 Nathan Verrill · [github.com/nathanverrill/craft-with-claude](https://github.com/nathanverrill/craft-with-claude) · MIT License · Not affiliated with, endorsed by or supported by Anthropic, Microsoft or Mojang.

How to run, check and fix Craft with Claude on one computer. Commands run from the repo root unless noted. Most of these can also be asked of Claude in plain words ("let's rock", "stop everything", "back up the world").

## Start and stop

| Task | Command |
| --- | --- |
| Start everything that isn't running | Say "let's rock", or `python3 -m bridge play` |
| Stop the Minecraft server | `docker compose --project-directory app down` |
| Start the phone page | Say "start the phone page", or `cd app && python3 -m bridge web` |
| Stop the phone page and whisper | `pkill -f 'bridge web'; pkill -f whisper-server` |
| Restart the server (address changed, settings changed) | `docker compose --project-directory app restart` |

`bridge play` is safe to run twice: it starts only what is down. Docker must be installed and running first; nothing else can do that step.

## Health check

1. `docker compose --project-directory app ps`: the server says "Up".
2. `python3 -m bridge cmd list`: the server answers and lists who is online.
3. `cd app && PYTHONPATH=. uvx pytest -q tests`: all tests pass, no server needed.
4. Phone page: `lsof -nP -iTCP:8765 -sTCP:LISTEN` shows it listening; whisper is on 8178.
5. Offline: `app/scripts/prove_offline.sh` (a player must be in the game). The report is in `app/logs/offline-proof-<date>-<language>.md`.

## Ports

| Port | What | Reachable from |
| --- | --- | --- |
| 25565 | Minecraft Java | home network |
| 19132 (UDP) | Minecraft Bedrock | home network |
| 25575 | RCON, the admin door | this computer only |
| 1789 | live connection for fast block placing | this computer only |
| 8765 | phone page (HTTPS) | home network, pairing code needed |
| 8178 | whisper.cpp | this computer only |

Never forward RCON or the live connection on the router.

## Backups and worlds

| Task | Command |
| --- | --- |
| Back up the active world | `app/scripts/backup.sh` (to `app/backups/`) |
| List worlds and archives | `python3 -m bridge world` |
| Start a fresh world | `python3 -m bridge world new v<next>`; restarts the server |
| Go back to a world | `python3 -m bridge world load v<n>` |
| Undo the newest build | `python3 -m bridge undo` |
| Undo another build | `python3 -m bridge list`, then `python3 -m bridge undo "#<number>"` |

Back up before large clears, terrain changes or anything over existing builds. Undo covers ordinary builds, up to 10 million changed blocks and without chest contents.

## A released world on another computer

A world release (`bridge release <line> <version> --publish`, the same releases Apex gets) runs on any computer with this repo. Example: Monaco at 0.5 m, `monaco v0.9` (world `world-v11`, about 35 MB).

On the other computer:

1. Install Docker, Python 3, git and the GitHub CLI; sign `gh` in to an account that can read the private repo `nathanverrill/craft-with-claude-worlds`.
2. `git clone https://github.com/nathanverrill/craft-with-claude && cd craft-with-claude`, then `git checkout monaco-half-metre` (or the branch the release was made on).
3. `python3 -m bridge play`: sets up, starts the server, does the first-run restart and says how to join. The first player to join alone becomes "me".
4. `gh release download monaco-v0.9 --repo nathanverrill/craft-with-claude-worlds --dir app/out/release`. Large releases come in parts: `cat <zip>.part* > <zip>`.
5. `unzip app/out/release/monaco-v0.9.zip -d app/server/`: the zip holds the world folder at its top, so this makes `app/server/world-v11/`.
6. `python3 -m bridge world load v11`: points the server at it and restarts.
7. Check: `python3 -m bridge column 3348 -217 --top 60 --bottom -20` shows stone bricks at y -1, then `python3 -m bridge cmd "tp @me 3348.5 0 -217.5"` stands you in Monaco.
8. A later update (`v0.9.1` ...): stop the server (`docker compose --project-directory app stop mc`), unzip it over the same folder, delete the files its `RELEASE-*.txt` lists under "delete", start the server.

What a release does not carry:

- **Players' data:** everyone starts fresh (inventory, position).
- **The build list:** `list`, `undo`, `go monaco` and `whomade` know nothing of the released builds. Teleport by coordinates. The credit record is the release's own (`app/releases/<line>-<version>.credits.json`, `bridge release verify`).
- **Working files in `app/out/`**, so the pole-lap replay (`playback.py`) needs its `playback.json` built again from the OpenF1 data in the private data repo.

Java players on the home network join at the other computer's address. Bedrock and Xbox players join through Geyser on port 19132, or by friending the dev gamertag (`DEV_GAMERTAG`) if that computer runs the Xbox broadcast. The server's own settings (`VIEW_DISTANCE` in `app/docker-compose.yml`, the startup patches in `app/patches/`) come with the repo.

## Deploy to Apex

Only when asked. Run `/deploy` in Claude Code: it makes the next numbered world release with `bridge release` (the whole world for a v1, only the changed files after that), asks before publishing, and publishes it on the private repo `nathanverrill/craft-with-claude-worlds`. Upload it yourself in the Apex panel's file manager and unzip it there, server stopped: uploads over FTPS to the current Apex server arrive cut short, so the old FTP mirror (`app/scripts/deploy.sh`) is not used. For a v1, set the World field in the panel to the world's folder name; to roll back an update, unzip the previous release over it. Details in `docs/reference.md`, World releases.

`app/scripts/apex.sh` reads the Apex server's files (listings, configs, logs) with the login in `app/deploy.env`. If it fails with "530 Authentication failed", that login is wrong or changed: update it from the Apex panel's FTP page.

The Apex server needs Paper on the same Minecraft version as the world, Geyser, Floodgate and the MCXboxBroadcast extension for Bedrock players, `auth-type: floodgate` in Geyser's config, and `enable-command-block=true` for the F1 kit counter.

## Troubleshooting

| Symptom | Likely cause | Fix |
| --- | --- | --- |
| "Cannot reach the server" | Server is down | `python3 -m bridge play` |
| "RCON password rejected" | `.env` changed after start | `docker compose --project-directory app restart` |
| Bedrock can't join | The computer's address changed | Say "let's rock" (setup updates the address), then restart |
| iPhone fails with "Terracotta" | Local network access off | Settings → Privacy & Security → Local Network → Minecraft |
| The status bar keeps naming an old request | Agents of an earlier request still listed | `python3 -m bridge status done --force` |
| Phone page: requests look stuck | Not a quick phrase, and no internet for Claude | The page answers at once with what it heard; say it as a quick phrase, or wait for the internet |
| Phone page: a language is misheard | whisper guessing the language (the phone is set to English) | Pick the language in the menu under the talk button, or start the page with `CRAFT_SPEECH_LANGUAGE=es` (or `el`, `he`) |
| Phone page: microphone won't open | Certificate not trusted on the phone | Tap "Set up the microphone" and trust the certificate once |
| Night doesn't turn the Mac dark | macOS permission, or no rules file | Allow the terminal to control System Events; `cp app/actions.example.json app/actions.json` (off by default) |
| A build left blocks behind | A sketch or an interrupted builder | `python3 -m bridge list`, then undo by number |
| A build is missing blocks or has wrong ones | A pass that was interrupted, or the game changed them (snow, grass, falling blocks) | `python3 -m bridge compare <grid> --at X Y Z --facing F`, then put the fix grid it writes |
| Snow keeps settling on a build | The build is in a snowy biome | `python3 -m bridge cmd "weather clear 7d"`, then put the build's grids again or remove the snow layers |
| The server log in Docker starts only a few hours back | mcpq's debug lines fill the container's 200 MB | Read `app/logs/minecraft/` instead (`python3 -m bridge logs` brings it up to date) |

## Logs and reports

The bridge's logs are below; the Minecraft server keeps its own, and what each can and cannot see is in [logging.md](logging.md).

- `app/logs/events.jsonl`: every request heard, status step, batch of blocks, compare, quick phrase, outside action, undo and deploy.
- `app/logs/blocks.jsonl`: every block command the bridge sent, one line each, with its request id.
- `app/logs/minecraft/`: the server's own log, copied with addresses removed as each turn ends.
- `app/logs/turns.jsonl`: each Claude Code turn, with time, tokens and agents.
- `python3 -m bridge report --since <YYYY-MM-DD>` writes a report to `app/logs/`.

Logs stay on this computer and are never committed.

## Secrets

The secrets are the RCON password and the phone page's pairing code (`app/.env`), the Apex login (`app/deploy.env`), the embeddings key of the library, set aside on the `library` branch (`app/library/library.env`, if it is still on disk), the network address (`app/JOIN.txt`, `app/PHONE.txt`, `app/PHONE.png`) and the server's own files (`app/server/`). All are gitignored, and Claude Code is denied reading them.

If one is exposed:

1. **RCON password:** in `app/.env`, empty the value after `RCON_PASSWORD=`, run `python3 -m bridge setup` (it makes a new one, without showing it), then restart the server.
2. **Pairing code:** in `app/.env`, empty the value after `WEB_TOKEN=`, restart the phone page, and pair each phone again from the new `app/PHONE.png`.
3. **Apex login:** change the password in the Apex panel, then update `app/deploy.env`.

Edit these lines without displaying the file.

## Turning features off

| Feature | Off |
| --- | --- |
| Game commands acting outside the game | Off by default; delete `app/actions.json` if it was turned on |
| Whole-second reply timing | `BRIDGE_CADENCE=0` |
| Language-only mode | `python3 -m bridge setup --language off` |
| Phone page | Stop it (above) |
| A build rising in steps | `BRIDGE_GROW=0` (all at once) |
| The live connection | `BRIDGE_LIVE=0` (everything by RCON, slower) |
