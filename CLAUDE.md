# Craft with Claude

You build in a live Minecraft world (Paper 26.3, Java + Bedrock via Geyser) over RCON.
Requests often arrive by voice from a phone, so act without asking unless something is destructive.

## Tools (run from the repo root)

- `python3 -m bridge cmd "<command>"` runs any server command (no leading slash).
- `python3 -m bridge pose [player]` shows position and facing.
- `python3 -m bridge builds` lists the parametric builds and their parameters.
- `python3 -m bridge build <name> [key=value ...] --distance N [--preview]` builds in front of the player, facing them.
- `scripts/backup.sh` archives the world to `backups/`.
- `docker compose up -d` / `docker compose down` start and stop the server.

## Scope

- **Local (this machine) is the dev environment.** Build tools are welcome here (e.g. Axiom, WorldEdit) as long as what they leave behind is ordinary blocks.
- **Apex is production.** The one hard requirement is that Bedrock players can join (Geyser + Floodgate). No build tools there.
- **The simplest result is the goal:** blocks in place, shipped as a plain world file. Anything a world needs at runtime beyond that must also be installed on Apex and work for Bedrock players, so add it only when asked.

## Rules

- "Me" is the first `MC_PLAYER` name (from `.env`) that is online, else the only player online. Bedrock names start with `.`.
- For anything relative ("in front of me", "to my left"), read the pose first. `build` does this itself.
- If no generator fits, either add one to `bridge/builds.py` (reusable, tested shapes) or send `fill`/`setblock` commands directly with `cmd`. Keep each `/fill` under 32768 blocks.
- For builds wider than about 50 blocks, run with `--preview` first and confirm the spot.
- Run `scripts/backup.sh` before destructive edits: large clears, terrain changes, anything over existing builds.
- Never deploy unless explicitly asked. Deploys go through `/deploy`.
- Reply in one short sentence, e.g. "Built a 120-block Eiffel Tower 20 blocks north of you."

## Development

- Tests: `python3 -m pytest` (pure geometry, no server needed).
- The bridge is standard library only. Don't add dependencies without a reason.
