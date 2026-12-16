# Craft with Claude Plan

> Craft with Claude · © 2026 Nathan Verrill · [github.com/nathanverrill/craft-with-claude](https://github.com/nathanverrill/craft-with-claude) · MIT License · Not affiliated with, endorsed by or supported by Anthropic, Microsoft or Mojang.

This is the plan the project started from, kept for reference. `docs/guide.md` describes what was built, which differs in places (Docker instead of start and stop scripts, Java and Bedrock together).

## Goal

Build Minecraft worlds with Claude Code against a local server. Deploy to Apex MC Hosting when you choose. Give spoken build commands from your phone through Claude Code Remote Control, such as "Build an Eiffel Tower in front of me."

## Workflow

```
Phone (Claude app, voice) ──Remote Control──▶ Claude Code (local machine)
                                                  │ RCON
                                                  ▼
                                    Local Minecraft server ◀── you, in game
                                                  │ deploy (on request)
                                                  ▼
                                    Apex MC Hosting (SFTP/FTP)
```

## Phases

### 1. Local server
- Put a Paper (Java Edition) server in `server/`. Ignore its world and jar files in git.
- Enable RCON in `server.properties` and keep the password in `.env`.
- Add `scripts/start.sh` and `scripts/stop.sh`.

### 2. Claude ↔ Minecraft bridge
- Add a small MCP server, or a Python CLI, in `bridge/` that talks to the game over RCON. It provides these tools:
  - `run_command(cmd)`: runs any server command.
  - `player_pose(name)`: returns position and facing, read with `data get entity <name> Pos` and `Rotation`.
  - `fill` and `setblock` helpers that batch large builds and chunk them to stay under the `/fill` volume limit.
- Add a `builds/` library of parametric Python generators, such as tower, house and Eiffel Tower. Each one outputs block placements relative to an origin and facing.
- "In front of me" means: read the player's pose, move N blocks along their facing, then build oriented toward them.

### 3. Project instructions (`CLAUDE.md`)
- Default player name. Set by `MC_PLAYER` in `.env` and used for "me".
- Always read the player's pose before a relative build. Place a preview outline first for very large builds.
- Back up the world before any destructive edit, such as large clears or terrain changes.
- Never deploy unless explicitly asked.

### 4. Apex deploy
- Store credentials in `.env` (gitignored): `APEX_HOST`, `APEX_PORT`, `APEX_USER`, `APEX_PASS`. Commit a `.env.example`.
- Add `scripts/deploy.sh`, using `lftp` mirror over SFTP or FTP:
  1. Save the local world (`save-all`). Stop the Apex server from its panel, or warn first.
  2. Download a timestamped backup of the remote world to `backups/`.
  3. Upload the world, plus any datapacks and plugins.
  4. Support a `--dry-run` that lists changes without uploading.
- Add a `/deploy` slash command (`.claude/commands/deploy.md`) that runs the dry run, shows the diff and asks for confirmation before uploading.

### 5. Voice via Remote Control
- Start Claude Code in this repo with Remote Control enabled. Connect from the Claude mobile app and speak commands with its voice dictation.
- Pre-approve the bridge tools and build scripts in `.claude/settings.json` so voice commands don't stall on permission prompts. Keep deploy approval-gated.
- Have Claude reply with short confirmations, such as "Built a 120-block Eiffel Tower 20 blocks north of you."

## To do

Done 2026-12-14: credit tags in saved builds and `bridge whomade`, each LEGO model's source in its `.brick`, the person first in every credit chain with the models named, each agent's full brief kept, per-brick LEGO credit, the Tyler LEGO builder.

- **Shared circuit generators, so agents only design** (from the F1 numbers: builder agents spent 50.8 M of 59.4 M agent tokens, Rage 17.6 M over 46 runs on track alone, and about 97% of blocks written were rock under the surface). Build, test and document in `app/generators/`, each run with no agent:
  - **Track:** from the OpenStreetMap centre line and the circuit's plan: asphalt at the right width, kerbs on the corners, run-off, the pit lane and its lines.
  - **Ground:** from elevation data, surface only (the surface block and a filler beneath; `WORLD_CONFIG.md`), with each builder's look as a small config (palette, trees, cliffs, shorelines) chosen once per circuit.
  - **Buildings:** map footprints extruded with a style per circuit; agents design only the landmarks people come for (the Grand Hotel, pit buildings, signature stands).
  - **Checks:** `compare` with a pass/fail threshold and a one-line summary.
  - **Best data first:** for each place, the most authoritative efficient source before the global defaults: national LiDAR (as IGN LiDAR HD did for Monaco; candidates such as USGS 3DEP, England's national LiDAR, AHN, swissALTI3D, GSI), official building footprints and heights, aerial photos for detail. A `geo` fetcher per source, each with its credit line (see the `real-world-data` skill).
  - **Cheaper models** for any mechanical agent work left over; the most capable model for design.
- **An F1 simulation from the rules.** Use the `f1-rules` and `f1-commentary` skills for an interactive race on the circuits: start lights, flags, safety car, pit stops, timing.
- **F1 detail passes:** Monaco landmarks and yachts, Marina Bay's 50 lost lights, the 10 low spots left over the lap (`app/builds/f1_issues.md`, gitignored, lists them).

## Open questions
- Java Edition or Bedrock? This plan assumes Java with Paper.
- Which Minecraft version does your Apex server run? Local should match it.
- Should deploys push the whole world, or only builds, for example as schematics or datapacks?
