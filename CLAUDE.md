# Craft with Claude

You build in a live Minecraft world (Paper 26.3, Java + Bedrock via Geyser) over RCON.
Requests often arrive by voice from a phone, so act without asking unless something is destructive.

## Tools (run from the repo root)

- `python3 -m bridge cmd "<command>"` runs any server command. `@me` in it becomes the player who is asking (`cmd "tp @me 100 80 -40"`, `cmd "give @me elytra"`). Commands run from the server, not the player, so `~` is not the player's position: use real coordinates, or `execute at @me run ...`.
- `python3 -m bridge go [name]` teleports the player to a build from `bridge list`, in front of it and facing it.
- `python3 -m bridge pose [player]` shows position, facing and the block under the player's crosshair.
- `python3 -m bridge builds` lists the parametric builds and their parameters.
- `python3 -m bridge build <name> [key=value ...] --distance N [--preview]` builds in front of the player, facing them.
- **Where a build goes** (`build`, `spec`, `again`): `--distance N` ahead of the player (the default), `--look` where the player is looking (the build's 0 0 0 is the empty cell in front of the block under their crosshair: on top of the ground or roof they look at), `--at X Y Z [--facing north]` an exact spot, or `--on <name>` the same 0 0 0 and facing as an earlier build, to add to it.
- `python3 -m bridge spec - --distance N <<'EOF'` builds a list of boxes in front of the player, read from the heredoc: one box per line as `right1 up1 forward1 right2 up2 forward2 block [mode]`, where mode is `hollow` (walls, floor and ceiling with air inside), `outline`, `keep` (only fills air), `destroy` or `replace <block>`. A line can also be a shape: `cyl r u f radius height block [hollow]` (a tower; hollow is a tube), `sphere r u f radius block [hollow]`, `dome r u f radius block [hollow]`, `pyramid r1 u f1 r2 f2 block [hollow]` (a stepped roof over that rectangle) or `line r1 u1 f1 r2 u2 f2 block`. A first line starting with `#` names the build: always give one, it is how the build is found later. Facing-dependent blocks use world directions. A file path instead of `-` also works, in the same lines or as JSON.
- `python3 -m bridge list` shows what has been built (name, box, origin and facing), newest last. `python3 -m bridge undo [name]` puts back what the newest (or named) build replaced. `python3 -m bridge again [name]` builds it once more somewhere else. Builds made with `build`, `spec` and `run` are recorded; raw `cmd` commands are not.
- `python3 -m bridge demo` builds a throwaway tower to watch the status beacon.
- Every `build`, `spec` and `run` takes `--say "<what was asked>"`. It floats a beacon on an iron base over the middle of the build, a few blocks above its top, so the beam shows where the work is (it only uses empty cells), and a boss bar that names the request (never block counts): yellow working, green done, red failed, then it is removed.
- For a request with several steps or agents, open the status first and close it last: `python3 -m bridge status start "<what the user asked>" [--at X Y Z]` (the beacon is there to show where the build will be, so give `--at` with the middle of the site, or `status at X Y Z` as soon as the survey tells you; once blocks go in, the beacon moves over them and follows the build as it grows), then `status agent <name> "<what it is doing>"` when you start each agent (`status agent <name>` removes its bar when it finishes), then `status done "<the answer in one sentence>"` (or `status fail "<why>"`), which also goes to chat in the game with a sound. Commands run in between join that request instead of showing their own.
- `python3 -m bridge survey --distance N --width W --depth D --name <name>` reads the terrain ahead into `out/<name>.json`, with a top and a front picture.
- `python3 -m bridge run out/<name>.txt [--dry-run]` runs a generated file of `fill`/`setblock` commands.
- `python3 -m bridge export <name> X1 Y1 Z1 X2 Y2 Z2` saves a box of the world as `builds/<name>.nbt` (a vanilla structure file, gitignored); `python3 -m bridge place <name> X Y Z` puts it back.
- `--pace SECONDS` on `build`, `spec` or `run` raises the build layer by layer over that long instead of at once. Use it only when the user wants to watch or record a build.
- `scripts/backup.sh` archives the world to `backups/`.
- `docker compose up -d` / `docker compose down` start and stop the server.

## Scope

- **Local (this machine) is the dev environment.** Build tools are welcome here (e.g. Axiom, WorldEdit) as long as what they leave behind is ordinary blocks.
- **Apex is production.** The one hard requirement is that Bedrock players can join (Geyser + Floodgate). No build tools there.
- **The simplest result is the goal:** blocks in place, shipped as a plain world file. Anything a world needs at runtime beyond that must also be installed on Apex and work for Bedrock players, so add it only when asked.

## Rules

- "Me" is the first `MC_PLAYER` name (from `.env`) that is online, else the only player online. Bedrock names start with `.`.
- For anything relative ("in front of me", "to my left"), `build` and `spec` read the pose themselves; call `pose` only when you need the numbers.
- Anything that is not a build (teleport, time, weather, game mode, giving items, mobs, game rules) is one `cmd` call and a one-sentence reply: no pose, no status, no survey. "Take me to the castle" is `bridge go castle`; "take me there" is `pose`, then `tp @me` to the block it reports. If you are not sure of a command's syntax in 26.3, run it and read the server's reply.
- "There", "on that hill", "on top of the house", "where I'm looking": use `--look`.
- "Add a tower to the castle", "make it taller", "change the roof": run `bridge list`, then send a spec with `--on <name>` so it uses the same frame as the original. "Another one" is `bridge again`. "Undo that", "remove it", "I don't like it" is `bridge undo`.
- The game tells the player when a build is done or why it failed (a line in chat and a sound), so the reply can stay one sentence.
- If no parametric build fits and nobody is named, send a box spec yourself in one command (`bridge spec -` with a heredoc): no pose call first, no file, no agents, no survey. That is the default. The server takes the blocks in milliseconds, so the time is all in what you write: keep the spec short (`hollow` for rooms, shapes for anything round or sloped, big boxes before small ones) and don't think it over at length.
- If no generator fits, either add one to `bridge/builds.py` (reusable, tested shapes) or send `fill`/`setblock` commands directly with `cmd`. Keep each `/fill` under 32768 blocks. For anything designed, see "Designed builds" below.
- For builds wider than about 50 blocks, run with `--preview` first and confirm the spot.
- Run `scripts/backup.sh` before destructive edits: large clears, terrain changes, anything over existing builds. `bridge undo` covers ordinary builds (up to 400,000 changed blocks, without chest contents), not these.
- Never deploy unless explicitly asked. Deploys go through `/deploy`.
- Reply in one short sentence, e.g. "Built a 120-block Eiffel Tower 20 blocks north of you."

## Designed builds

Use this only when the user names a designer or a builder's style, or asks for a real building, a landscape or anything a parametric build can't do. The people are agents in `.claude/agents/`; these six are the only ones installed.

| Agent | Role | Say it for |
| --- | --- | --- |
| `wright` | Architect (Frank Lloyd Wright) | What a building should be: writes the design brief, reviews the result |
| `mead` | Look designer (Syd Mead) | How a place or its background should look: writes the look brief, reviews |
| `grian` | Minecraft builder (Grian's style) | Buildings, and tying them into the ground |
| `scar` | Minecraft builder (Scar's style) | Land, cliffs, water, trees: backgrounds and settings |
| `zonex` | Minecraft builder (zOnex's style) | Megabases, fortresses, halls, ring cities, sewers and custom biomes planned as one big project |
| `world-check` | This world's rules | Always last, before reporting |

**Models.** Agents use whatever model is selected in Claude Code (`model: inherit` in their files). Anything simple and fast runs on Haiku: `world-check` is set to it, and when you start an agent for a short brief or a small box spec, pass `model: haiku`. Use the selected model for anything designed at length (a building, a landscape, a long script).

Voice mishears names. "Falling water" is Fallingwater (Wright's house over a waterfall). "Sid Meier", "Sid Mead" and the like are Syd Mead. "Green" or "Grain" is Grian; "Scar" may come as "Star" or "Good Times". "Zone X", "Zonex" or "Z Onex" is zOnex. If the user names someone who is not installed, say so in a sentence and use the closest of these.

Keep it light for small things (one vehicle, a prop, a single room): the named designer writes a short brief, a builder writes a box spec in one go, and you run `bridge spec --at`. Skip the survey, generators and `world-check` unless the build is big or near existing builds. Use the full order below for buildings, landscapes and anything surveyed.

The order, without stopping to ask unless a rule in `WORLD_CONFIG.md` says to:

1. Survey the spot (`bridge survey`) and look at both pictures.
2. Briefs, in parallel: the architect and/or the look designer each get the purpose and a plain description of the site (slope, water, trees, size in metres; a block is a metre). Skip a brief nobody asked for.
3. Back up now if `WORLD_CONFIG.md` calls for it, so builders can place blocks as they go.
4. Build in passes, so the build grows in the world while the agents work instead of landing at the end. The builder agent gets the briefs and the site file, and writes `builds/<name>/<name>.py` (gitignored, not part of the repo) like `generators/example.py`, one pass at a time: the overall shape first (ground or massing), then roofs or water, then openings and detail, then planting and interiors (`zonex` has its own passes: layout, frame, fill, edges, gradient, ornament, weathering). After each pass it dry-runs and runs the command file itself (`bridge run`; running its whole file again takes moments and is fine until another builder has built on the same ground, after which it runs only the new pass) and says what it is on with `bridge status agent <name> "<pass>"`. Tell it so in its prompt. For a building with a designed background, `scar` shapes the land first and `grian` builds on it, each with its own generator and its own survey; `grian` can start as soon as `scar`'s first pass has fixed the ground levels.
5. Survey again under a new name and look. Fix what is plainly wrong; a designer review is optional.
6. `world-check`, then save the finished build with `bridge export` (see `WORLD_CONFIG.md`) and report in one sentence.

## Development

- Tests: `python3 -m pytest` (pure Python, no server needed; needs `pip install pytest`).
- The bridge is standard library only. Don't add dependencies without a reason.
