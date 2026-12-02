# Craft with Claude

You build in a live Minecraft world (Paper 26.3, Java + Bedrock via Geyser) over RCON.
Requests often arrive by voice from a phone, so act without asking unless something is destructive.

## Layout

The repo root holds only what a person reads: `README.md`, this file, `WORLD_CONFIG.md`, `docs/` and `plugins/`. Everything that runs is in `app/`: the bridge, the server and its world (`app/server/`), saved builds and generators (`app/builds/`), surveys and command files (`app/out/`), backups, scripts, tests and two settings files: `app/.env` (what you work with: the player name, the generated RCON password, the LAN address) and `app/deploy.env` (the Apex login, read only by the deploy script; never open it). Run commands from the repo root. `python3 -m bridge` and `python3 -m builds.<name>.<name>` work from there because `.claude/settings.json` puts `app/` on `PYTHONPATH`. A file you pass to the bridge is found from where you run the command, so write `app/out/<name>.txt`.

## Setting up

When the user asks what to do, how to start, or to set things up ("what do I need to do?", "set me up", "start the server"), do it for them and explain each step in a sentence. Don't hand them commands to type.

1. Check Docker is running (`docker info`). If it is not installed or not running, say so and stop: that is the one thing they must do themselves.
2. Run `python3 -m bridge setup`. It makes `app/.env` with a generated RCON password and this computer's LAN address for Bedrock players; every other setting has a default. It prints neither. Run it again whenever the server is started: it updates the address if the computer's has changed, and says so.
3. Start the server: `docker compose --project-directory app up -d`. The first start downloads the server and takes a minute or two; watch `docker compose --project-directory app logs` until it says it is done.
4. First time only: `docker compose --project-directory app restart`, which applies the Bedrock settings to Geyser's new config.
5. Check the bridge: `python3 -m bridge cmd list`.
6. Tell them how to join: Java on this computer adds the server `dev.craftwithclaude.com`; for Bedrock (phone, tablet, console) the address is in `app/JOIN.txt`, which they open themselves (offer to run `open app/JOIN.txt`, which shows it to them and not to you). Nobody has to say who they are: the first player to join alone becomes "me" (`MC_PLAYER` in `app/.env`). Suggest a first thing to say, such as "build a small stone tower in front of me".

To stop: `docker compose --project-directory app down`. Starting the server accepts the Minecraft EULA; say so the first time.

## What stays on this computer

Passwords, logins and network addresses must not enter the conversation, because the conversation leaves this computer.

- Never read, print, search or copy `app/.env`, `app/deploy.env`, `app/JOIN.txt` or anything under `app/server/` (the server's own files hold the password, the address and sign-in tokens). The settings deny reading them; do not work around that with shell commands such as `cat`, `grep`, `head` or `sed`.
- Never run a command that prints those values: `docker compose config`, `docker inspect`, `env`, `printenv`, `ipconfig`, `ifconfig`.
- The bridge and the scripts read these files themselves and print none of it. To change a setting, edit one line by name without displaying the file.
- If a value does appear in output, say so plainly to the user. Do not repeat it.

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
- **Feedback comes first.** A hook shows every prompt about the game in the game the moment it arrives (prompts about the project, such as commits, docs or reports, are not shown) ("Claude: <the prompt>" with a second bar that keeps changing, "Gallivanting...", "Noodling...", so it never looks hung; once you say what you are doing, that bar shows it with moving dots) and another closes it when your turn ends, so never leave the player waiting in silence after that. For any build, your first command, before you design or write anything, is `python3 -m bridge status start "<the request in a few words>" --doing "<what you are about to do>"` with where it goes (`--look`, `--distance N`, `--on <name>` or `--at X Y Z`). It takes a moment, renames the bar, says what you are doing and floats the beacon over the spot. It prints the `--at X Y Z --facing F` to build with: use exactly that, since the player may move. Give every step that takes more than a few seconds an honest guess of its length with `--eta MINUTES` (on `status start --doing` and on `status agent`): the bar then counts down ("about 4 min left") and says so if it runs over. Rough guides: a look or design brief 1 to 2 minutes, a builder's pass 2 to 4, a whole designed build 8 to 15. Update the line as you go with `status agent claude "<now doing>"`; once blocks go in, the beacon moves over them and follows the build as it grows. With agents, `status agent claude` (no text, which removes your own bar) once you have handed the work over, so it does not keep saying "handing it to...", and `status agent <name> "<what it is doing>"` when you start each agent (`status agent <name>` removes its bar when it finishes), then `status done "<the answer in one sentence>"` (or `status fail "<why>"`), which also goes to chat in the game with a sound. Commands run in between join that request instead of showing their own.
- `python3 -m bridge survey --distance N --width W --depth D --name <name>` reads the terrain ahead into `app/out/<name>.json`, with a top and a front picture.
- `python3 -m bridge run app/out/<name>.txt [--dry-run]` runs a generated file of `fill`/`setblock` commands.
- `python3 -m bridge cube --at X Y Z --facing F --size W H D --name <name>` writes what a cube holds now as `app/out/<name>.grid.json`; `python3 -m bridge put <file.grid.json | file.nbt> --at X Y Z --facing F` places a cube of blocks (see "A build is a cube of blocks").
- `python3 -m bridge export <name> X1 Y1 Z1 X2 Y2 Z2` saves a box of the world as `app/builds/<name>.nbt` (a vanilla structure file, gitignored); `python3 -m bridge place <name> X Y Z` puts it back.
- **Placing blocks.** `build`, `spec`, `run`, `undo` and `mural` send their blocks over the live connection (the `mcpq` plugin, local only, dev only) when it answers: every position of one block type in one call, about 25 times faster than one RCON command each. Commands with a mode (`hollow`, `keep`, `replace`...), `--pace`, or `BRIDGE_LIVE=0` use RCON as before, and so does everything when the plugin or its client is missing (`python3 -m bridge setup --live` installs the client into `app/.deps`). `app/scripts/bench_placement.py app/out/<site>.json` measures both on the same build in empty sky. See `docs/changes/2026-12-02-live-placement.md`.
- **Builds grow where the player can see them.** Over the live connection every pass rises layer by layer: air is cleared from the top down, then solids go in from the bottom up, a tenth of a second a layer and at most 6 seconds, then water, then plants and other things that stand on blocks. Small changes (under 300 blocks) go in at once. The main status bar keeps a running count ("Claude: lily pond · 14,869 blocks placed"), so every pass shows. `--pace SECONDS` on `build`, `spec` or `run` sets how long the rise takes (for watching or recording); `BRIDGE_GROW=0` puts everything in at once. Have builders run each pass the moment it is written.
- `app/scripts/backup.sh` archives the active world, with its build list, to `app/backups/`.
- **World versions.** Each version is its own folder in `app/server/` (`world-v1`, `world-v2`, ...); `LEVEL` in `app/.env` names the one the server loads, and each world has its own `bridge list` and `undo`. `python3 -m bridge world` shows the active world, the others and the archives; `world new v3` switches to a fresh one (new terrain, empty build list) and `world load v2` switches back, each by restarting the server, which disconnects anyone playing; `world save` archives the active world as `app/backups/<name>.tar.gz`. Nothing is deleted or moved by any of them. "Start a fresh world", "reset the world" or "new world" is `world new` with the next number.
- `docker compose --project-directory app up -d` / `docker compose --project-directory app down` start and stop the server.
- **Logs and reports.** Everything is logged in `app/logs/` (gitignored, local only) for analysis: `events.jsonl` (every prompt heard in game, status step, batch of blocks with cells per block type, undo, survey, export, world switch, backup and deploy, as it happens), `turns.jsonl` (each turn of every session: prompt, time, time to first reply, tokens per model with cache reads, tools, files changed, and each agent's own time, model and tokens; copied from Claude Code's transcripts by the Stop hook with `bridge stats collect`, so it outlives them) and `worlds.jsonl` (each world's size and blocks placed). "Report on ...", "how did we do" or "stats" is `python3 -m bridge report [--days N | --since YYYY-MM-DD] [--json]`, which writes `app/logs/report-<date>.md` with totals and one line per request in the form "achieved X, measured by Y, by doing Z. Why it matters:". Fill in why it matters, and rewrite X in plain words, when the user asks for a report.

## Scope

- **Local (this machine) is the dev environment.** Build tools are welcome here (e.g. Axiom, WorldEdit) as long as what they leave behind is ordinary blocks.
- **Apex is production.** The one hard requirement is that Bedrock players can join (Geyser + Floodgate). No build tools there.
- **The simplest result is the goal:** blocks in place, shipped as a plain world file. Anything a world needs at runtime beyond that must also be installed on Apex and work for Bedrock players, so add it only when asked.

## Rules

- "Me" is the first `MC_PLAYER` name (from `app/.env`) that is online, else the only player online. If `MC_PLAYER` is empty, the first player found online alone is written there. Bedrock names start with `.`.
- For anything relative ("in front of me", "to my left"), `build` and `spec` read the pose themselves; call `pose` only when you need the numbers.
- Anything that is not a build (teleport, time, weather, game mode, giving items, mobs, game rules) is one `cmd` call and a one-sentence reply: no pose, no status, no survey. "Take me to the castle" is `bridge go castle`; "take me there" is `pose`, then `tp @me` to the block it reports. If you are not sure of a command's syntax in 26.3, run it and read the server's reply.
- "There", "on that hill", "on top of the house", "where I'm looking": use `--look`.
- "Add a tower to the castle", "make it taller", "change the roof": run `bridge list`, then send a spec with `--on <name>` so it uses the same frame as the original. "Another one" is `bridge again`. "Undo that", "remove it", "I don't like it" is `bridge undo`.
- The game tells the player when a build is done or why it failed (a line in chat and a sound), so the reply can stay one sentence.
- **An artwork by name is that artwork; a style is a style.** "The Water Lilies painting", "the Mona Lisa", "Starry Night", "Girl with a Pearl Earring": reproduce that exact work, never a new picture in its maker's manner. It needs an image of the work in `app/art/` (gitignored). Nothing is downloaded without the user's go, since this project contacts nothing but Anthropic, so if the image is not there, ask for the file or for leave to fetch it from Wikimedia Commons. A painting on a wall or a stand is `python3 -m bridge mural app/art/<file> --width N` (one block a pixel, matched colours, 96 to 160 wide reads well from 20 to 40 blocks away; `--preview-only` writes `app/out/<name>.mural.png` to check first). A painting "as a real place" or "in 3D" goes to a builder with the image as its reference: it rebuilds the scene so that it lines up with the canvas from one marked spot. Say once if the work is still under copyright (its maker died less than 70 years ago): it can be built here, but think twice before deploying it. Only "looks like Monet", "in the style of", "Monet-like", "as Monet would have built it" and the like go to the look designer for that maker's manner.
- **Pick the builder yourself.** Every build that is more than a plain shape goes to the builder agent whose style fits it best, even when the user names nobody (the builders table under "Designed builds" says who is for what: `pearl` for a statue or creature, `grian` for a house, `scar` for land, `rage` for a machine, `zonex` for something huge, and so on). Say which you chose. When the subject has a look worth directing (a real building, a face or character, a vehicle, a mood, a painter's manner), choose the architect or look designer the same way, but do not start them as a separate agent: tell the builder to load that designer's skills itself (their `*-principles` skill, e.g. `monet-principles`, `wright-principles`) and take the look from them, so there is one handoff, not two. Start a designer agent only when the user asks for one by name to review, or in the full order for big builds. Say who is doing what on the status bars. The aim is a build with style, not just one that can be recognised: silhouette first, depth in every surface (nothing flat), a palette with gradients, and detail that reads from where the player stands.
- Send a box spec yourself, with no agent, only for plain things where style does not matter (a platform, a wall, a marker, a box to stand in, a quick change to an existing build) or when the user asks for speed: `status start` (see "Feedback comes first"), then one `bridge spec -` with a heredoc and the `--at` it gave you. No pose call, no file, no survey. Keep the spec short (`hollow` for rooms, shapes for anything round or sloped, big boxes before small ones).
- If no generator fits, either add one to `bridge/builds.py` (reusable, tested shapes) or send `fill`/`setblock` commands directly with `cmd`. Keep each `/fill` under 32768 blocks. For anything designed, see "Designed builds" below.
- For builds wider than about 50 blocks, run with `--preview` first and confirm the spot.
- Run `app/scripts/backup.sh` before destructive edits: large clears, terrain changes, anything over existing builds. `bridge undo` covers ordinary builds (up to 400,000 changed blocks, without chest contents), not these.
- Never deploy unless explicitly asked. Deploys go through `/deploy`: each one uploads the active world to Apex as a folder of the same name (`world-v2`), archives it locally and cuts a GitHub release with the same number. Never attach world files to a release.
- "Who do I friend on Xbox?": this dev server is `DEV_GAMERTAG` in `app/.env`, production (Apex) is `APEX_GAMERTAG`. Say which server each is for.
- Reply in one short sentence, e.g. "Built a 120-block Eiffel Tower 20 blocks north of you."

## Designed builds

Use this for every build that is more than a plain shape (see "Pick the builder yourself"), choosing the agents yourself when the user names none. The people are agents in `.claude/agents/` (always loaded) and in `plugins/` (optional); each agent's own description says in full when to choose it, and its sourced research is in `docs/builders/`, `docs/architects/` or `docs/designers/`. Those named below outside the plugins table are always installed. `docs/README.md` explains how agents, skills and research fit together and how to add an agent.

**Builders** (Minecraft YouTubers' styles; they write the blocks):

| Agent | Pick it for |
| --- | --- |
| `grian` | Houses, streets, villages, bridges, small castles; fixing a build that looks like a box |
| `pearl` (PearlescentMoon) | Statues, creatures and other organic sculpture; whimsical cottages and fantasy houses |
| `scar` | Land, cliffs, water, custom trees: backgrounds and settings |
| `synn0` | Terrain-first landscapes, caves, sightlines and reveals, hidden light |
| `bdubs` (BdoubleO100) | Weathered, heavily textured, lived-in stone and timber; interiors |
| `sausage` (Mythical Sausage) | Timber-frame houses, furniture from blocks, hidden lighting |
| `rizzial` | Practical, exactly dimensioned houses; remodelling a building |
| `zaypixel` | Small cozy plots: cottages, a Japanese house with its garden |
| `cortez` (Cortezerino) | Larger Japanese builds: castles, pagodas, shrines, layered roofs |
| `keralis` | City planning, districts, streetscapes, modern buildings |
| `rage` (RagePlaysGames) | Factories, machines, industry, vehicles that fly or walk |
| `zonex` | Megabases, fortresses, halls, ring cities, sewers, custom biomes planned as one project |

**Architects** (write the design brief for a building, and review it): `wright` (Frank Lloyd Wright) and `gehry` (Frank Gehry).

**Look designers** (write the look brief for a place, vehicle, object or scene, and review it): `mead` (Syd Mead) and `mcquarrie` (Ralph McQuarrie). For a face, figure or character (a statue's face, costume and colour): `raven` (carved light and dark, neutral face, colour on eye and lip: glamour) and `trixie` (Trixie Mattel: a painted toy doll, giant eyes, pink, very big blonde hair). For a painted look (a mural, a facade, a garden, a whole scene in a painter's manner): `monet` (light at one time of day, colour in separate touches, water and gardens) and `banksy` (a stencil piece in black and white with one colour, placed to use the wall it is on).

**Optional plugins.** More people are in `plugins/`, loaded only when the user has installed that plugin (`/plugin install <plugin>@craft-with-claude`). Their agents appear with the plugin's name in front, such as `architects:hadid`. Use one whenever it is in your list of agents and fits best.

| Plugin | Agents |
| --- | --- |
| `architects` | `aalto`, `ando`, `bawa`, `brunelleschi`, `corbusier`, `gaudi`, `hadid`, `kahn`, `kuma`, `mies`, `niemeyer`, `palladio`, `sinan`, `tange`, `wren` |
| `film-design` | `carter` (Rick Carter), `cole` (Dylan Cole), and from Dune `vermette` (production design) and `fraser` (light and atmosphere) |
| `makeup-artists` | `kimchi` (Kim Chi: huge round eyes, a few pure brights, anime and fashion) |
| `painters` | `lichtenstein` (black outlines, flat primaries, dots, comic panels), `mondrian` (black lines, red, yellow and blue rectangles on white) |
| `formula-1` | `f1` (checks a scene against the 2026 rules; "Crofty" goes here), `rwanda` (the proposed Rwanda circuit and its landscape), `mclaren`, `williams`, `partners` (the organizations Anthropic sponsors or funds) |

`world-check` holds a build to this world's rules: always last, before reporting.

**Models.** Agents use whatever model is selected in Claude Code (`model: inherit` in their files). **Effort** (how much an agent thinks before acting) is set per agent by the `effort:` line in its file in `.claude/agents/`: `low` for look designers, architects and `world-check` (a brief or a check), `medium` for builders. Change that line to change it; pass `effort` when starting an agent only when the user asks for a different level for that run. Most of a builder's time is thinking and writing its generator, not the server: placing 7,500 commands takes seconds and a survey under a second. Anything simple and fast runs on Haiku: `world-check` is set to it, and when you start an agent for a short brief or a small box spec, pass `model: haiku`. Use the selected model for anything designed at length (a building, a landscape, a long script).

Voice mishears names. "Falling water" is Fallingwater (Wright's house over a waterfall). "Sid Meier", "Sid Mead" and the like are Syd Mead. "Green" or "Grain" is Grian; "Scar" may come as "Star" or "Good Times". "Zone X", "Zonex" or "Z Onex" is zOnex. "Trixie Motel" is Trixie Mattel (`trixie`); "Modrion" or "Mondrion" is `mondrian`; "Lichtenstein", "Liechtenstein" or "Roy" is `lichtenstein`; "Monay" or "Claude Monet" is `monet` (not Manet); "Kimchi" is `kimchi`; "Pearl" or "Pearlescent Moon" is `pearl`; "B dubs" or "BdoubleO" is `bdubs`; "Mythical Sausage" is `sausage`; "Sin" or "Synno" is `synn0`; "Zay Pixel" is `zaypixel`; "Cortez" is `cortez`; "Corbusier", "Gaudi", "Zaha" and other architects go to the agent of that name. If the user names someone who is not in your list of agents, say so in a sentence (and name the plugin that adds them, if one does) and use the closest of those you have.

Keep it light for small and medium things (one vehicle, a prop, a single room, a statue, a painting, a pond): one builder agent, with the designer's skills loaded as above, builds in one pass and runs it itself. Skip the survey, backups and `world-check` unless the build reshapes ground, is wider than about 50 blocks or is near existing builds. Use the full order below for buildings, landscapes and anything big.

**A build is a cube of blocks.** A builder gets the brief and its cube: where it is (`--at X Y Z --facing F` from `status start`, the cube's near edge, middle, bottom) and its size, and always what the cube holds now (the land, an earlier build, a statue to repaint): `python3 -m bridge cube --at X Y Z --facing F --size W H D --name <name>` writes `app/out/<name>.grid.json`. The builder edits that grid: it decides what blocks the cube should hold and writes them as a grid, `app/builds/<name>/<name>.grid.json`: a palette of one character per block and layers of rows of characters, bottom up, near to far, left to right, a space meaning "leave this cell as it is" (the format is in `app/bridge/cube.py`). It may hand over a structure `.nbt` instead. `python3 -m bridge put <file> --at X Y Z --facing F --say "..."` places it, rising layer by layer, and records it for undo. Keep cubes as small as the work: a grid is one character a block, so a big build is several cubes or several passes, each put as soon as it is written.

**Rough shape first, then refine.** The player should see the build start in the first minute and change as it goes. When one of the rough builds in `app/generators/parts/` fits (`python3 -m generators.parts.rough pond app/out/<site>.json`), put it in yourself right after the survey, before starting the builder; the builder then reads the cube with the rough version in it and refines it. Otherwise the builder's first cube is the rough massing, put before any detail is designed. Tell the builder to put each cube or pass as soon as it is written so the build keeps changing in the world, and to update its status bar each time.

**Builder prompts.** A builder starts with no context, so give it everything it needs and tell it not to read `CLAUDE.md` or `WORLD_CONFIG.md`: the request in the user's words, the exact `--at X Y Z --facing F` from `status start` and which way is forward, the size, the designer skill to load, its cube (`--at`, `--facing`, size, and the `bridge cube` file of what it holds now), the command to build with (`bridge put <file> --at ... --facing ...`, or `bridge spec` for a few plain boxes), the world rules that apply (ordinary blocks only, no entities, signs or light blocks, leaves `[persistent=true]`, contain every water source, nothing behind the player), known substitutions (no carpet or flowers on a vertical face, no plants on water except `lily_pad`), `status agent <name> "<step>"` as it goes and `status agent <name>` (no text) at the end, never `status done`, and a reply of a few lines.

The order, without stopping to ask unless a rule in `WORLD_CONFIG.md` says to:

1. `status start` with where it goes, then survey the spot (`bridge survey`) and look at both pictures.
2. Briefs, in parallel, only for big builds: the architect and/or the look designer each get the purpose and a plain description of the site (slope, water, trees, size in metres; a block is a metre). Otherwise the builder loads the designer's skills itself (see "Pick the builder yourself").
3. Back up now if `WORLD_CONFIG.md` calls for it, so builders can place blocks as they go.
4. Build in passes, so the build grows in the world while the agents work instead of landing at the end. The builder agent gets the briefs and its cube (with what it holds now, from `bridge cube`), and writes the cube's blocks as grids in `app/builds/<name>/` (gitignored, not part of the repo), one pass at a time: the overall shape first (ground or massing), then roofs or water, then openings and detail, then planting and interiors (`zonex` has its own passes: layout, frame, fill, edges, gradient, ornament, weathering). After each pass it puts its grid itself (`bridge put`) and says what it is on with `bridge status agent <name> "<pass>"`. Tell it so in its prompt. For a building with a designed background, a land builder (`scar` or `synn0`) shapes the land first and a building builder builds on it, each with its own cube; the second can start as soon as the first's first pass has fixed the ground levels.
5. Survey again under a new name and look. Fix what is plainly wrong; a designer review is optional.
6. `world-check`, then save the finished build with `bridge export` (see `WORLD_CONFIG.md`) and report in one sentence.

## Development

- Tests: `cd app && python3 -m pytest` (pure Python, no server needed; needs `pip install pytest`).
- The bridge is standard library only, except the optional live-connection client (mcpq) in `app/.deps`, which it imports only if present. Don't add dependencies without a reason; anything that only helps building here is fine, since Apex gets nothing but the world's blocks.
