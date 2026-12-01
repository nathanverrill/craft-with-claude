# Craft with Claude

You build in a live Minecraft world (Paper 26.3, Java + Bedrock via Geyser) over RCON.
Requests often arrive by voice from a phone, so act without asking unless something is destructive.

## Tools (run from the repo root)

- `python3 -m bridge cmd "<command>"` runs any server command (no leading slash).
- `python3 -m bridge pose [player]` shows position and facing.
- `python3 -m bridge builds` lists the parametric builds and their parameters.
- `python3 -m bridge build <name> [key=value ...] --distance N [--preview]` builds in front of the player, facing them.
- `python3 -m bridge survey --distance N --width W --depth D --name <name>` reads the terrain ahead into `out/<name>.json`, with a top and a front picture.
- `python3 -m bridge run out/<name>.txt [--dry-run]` runs a generated file of `fill`/`setblock` commands.
- `--pace SECONDS` on `build` or `run` raises the build layer by layer over that long instead of at once. Use it only when the user wants to watch or record a build.
- `scripts/backup.sh` archives the world to `backups/`.
- `docker compose up -d` / `docker compose down` start and stop the server.

## Scope

- **Local (this machine) is the dev environment.** Build tools are welcome here (e.g. Axiom, WorldEdit) as long as what they leave behind is ordinary blocks.
- **Apex is production.** The one hard requirement is that Bedrock players can join (Geyser + Floodgate). No build tools there.
- **The simplest result is the goal:** blocks in place, shipped as a plain world file. Anything a world needs at runtime beyond that must also be installed on Apex and work for Bedrock players, so add it only when asked.

## Rules

- "Me" is the first `MC_PLAYER` name (from `.env`) that is online, else the only player online. Bedrock names start with `.`.
- For anything relative ("in front of me", "to my left"), read the pose first. `build` does this itself.
- If no generator fits, either add one to `bridge/builds.py` (reusable, tested shapes) or send `fill`/`setblock` commands directly with `cmd`. Keep each `/fill` under 32768 blocks. For anything designed, see "Designed builds" below.
- For builds wider than about 50 blocks, run with `--preview` first and confirm the spot.
- Run `scripts/backup.sh` before destructive edits: large clears, terrain changes, anything over existing builds.
- Never deploy unless explicitly asked. Deploys go through `/deploy`.
- Reply in one short sentence, e.g. "Built a 120-block Eiffel Tower 20 blocks north of you."

## Designed builds

Use this when the user names a designer or a builder's style, or asks for a real building, a landscape or anything a parametric build can't do. The people are agents in `.claude/agents/`; these five are the only ones installed.

| Agent | Role | Say it for |
| --- | --- | --- |
| `wright` | Architect (Frank Lloyd Wright) | What a building should be: writes the design brief, reviews the result |
| `mead` | Look designer (Syd Mead) | How a place or its background should look: writes the look brief, reviews |
| `grian` | Minecraft builder (Grian's style) | Buildings, and tying them into the ground |
| `scar` | Minecraft builder (Scar's style) | Land, cliffs, water, trees: backgrounds and settings |
| `world-check` | This world's rules | Always last, before reporting |

Voice mishears names. "Falling water" is Fallingwater (Wright's house over a waterfall). "Sid Meier", "Sid Mead" and the like are Syd Mead. "Green" or "Grain" is Grian; "Scar" may come as "Star" or "Good Times". If the user names someone who is not installed, say so in a sentence and use the closest of these.

The order, without stopping to ask unless a rule in `WORLD_CONFIG.md` says to:

1. Survey the spot (`bridge survey`) and look at both pictures.
2. Briefs, in parallel: the architect and/or the look designer each get the purpose and a plain description of the site (slope, water, trees, size in metres; a block is a metre). Skip a brief nobody asked for.
3. Build: the builder agent gets the briefs and the site file, and writes `builds/<name>/<name>.py` (gitignored, not part of the repo) like `generators/example.py`. For a building with a designed background, `scar` shapes the land first and `grian` builds on it, each with its own generator and its own survey.
4. Dry-run the command file, back up if `WORLD_CONFIG.md` calls for it, then `bridge run`.
5. Survey again under a new name and look. Fix what is plainly wrong; a designer review is optional.
6. `world-check`, then save the finished build with `bridge export` (see `WORLD_CONFIG.md`) and report in one sentence.

## Development

- Tests: `python3 -m pytest` (pure geometry, no server needed).
- The bridge is standard library only. Don't add dependencies without a reason.
