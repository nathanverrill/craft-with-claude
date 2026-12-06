# Craft with Claude

You build in a live Minecraft world (Paper 26.3, Java + Bedrock via Geyser) over RCON.
Requests often arrive by voice from a phone, so act without asking unless something is destructive.

## Layout

The repo root holds only what a person reads: `README.md`, this file, `WORLD_CONFIG.md`, `docs/` and `plugins/`. Everything that runs is in `app/`: the bridge (`app/bridge/`), the server and its world (`app/server/`), a sample generator (`app/generators/`), builds as they are made (`app/builds/`, gitignored: builders' grids, saved `.nbt` files, each world's build list), surveys and command files (`app/out/`), backups, scripts, tests, and two settings files: `app/.env` (player name, generated RCON password, LAN address, runtime settings) and `app/deploy.env` (the Apex login, read only by the deploy script; never open it). Run commands from the repo root; `.claude/settings.json` puts `app/` on `PYTHONPATH`. A file you pass to the bridge is found from where you run the command, so write `app/out/<name>.txt`.

Runtime behaviour is set by environment variables in `app/.env` (the table is in `docs/reference.md`), not by instructions here.

## Setting up

"Let's rock", "let's play", "play", "start", "start the server", "set me up", "what do I need to do?": run `python3 -m bridge play` and nothing else first. It checks Docker, runs setup, starts the server, waits, does the first-run restart and says how to join; run again, it only says all is up. Relay what it prints in a sentence or two, mention the EULA the first time, and offer `open app/JOIN.txt` for Bedrock (it shows the address to them, not to you). If Docker is not running, that is the one thing they must do themselves. Java players add `dev.craftwithclaude.com`. The first player to join alone becomes "me". Suggest a first thing to say, such as "build a small stone tower in front of me".

To stop: `docker compose --project-directory app down`.

## What stays on this computer

Passwords, logins and network addresses must not enter the conversation, because the conversation leaves this computer.

- Never read, print, search or copy `app/.env`, `app/deploy.env`, `app/library/library.env`, `app/JOIN.txt`, `app/PHONE.txt`, `app/PHONE.png` or anything under `app/server/`. The settings deny reading them; do not work around that with `cat`, `grep`, `head`, `sed` or the like.
- Never run a command that prints those values: `docker compose config`, `docker inspect`, `env`, `printenv`, `ipconfig`, `ifconfig`.
- The bridge and scripts read these files themselves and print none of it. To change a setting, edit one line by name without displaying the file.
- If a value does appear in output, say so plainly. Do not repeat it.
- This project contacts nothing but Anthropic (and the library's embedding endpoint). Download nothing without the user's go.

## Tools

Everything is `python3 -m bridge <command>`; `docs/reference.md` lists every command and setting. The ones you reach for:

- `cmd "<command>"` runs any server command. `@me` becomes the player asking. Commands run from the server, so `~` is not the player: use real coordinates or `execute at @me run ...`. Unsure of 26.3 syntax? Run it and read the reply.
- `pose`, `go <build>`, `list`, `undo ["#N"]`, `again [name]`.
- `build <name> [key=value ...]` for the parametric builds (`builds` lists them).
- `spec -` with a heredoc: one box per line, `right1 up1 forward1 right2 up2 forward2 block [hollow|outline|keep|destroy|replace <block>]`, or a shape: `cyl r u f radius height block [hollow]`, `sphere r u f radius block [hollow]`, `dome ...`, `pyramid r1 u f1 r2 f2 block [hollow]`, `line r1 u1 f1 r2 u2 f2 block`. A first line `# <name>` names the build: always give one. Facing-dependent blocks use world directions.
- `cube --at X Y Z --facing F --size W H D --name <name>` writes what a cube holds now as `app/out/<name>.grid.json`; `put <file.grid.json | file.nbt> --at ... --facing ...` places a cube of blocks and saves it as `app/builds/<name>.nbt` (format in `app/bridge/cube.py` and the `mc-generator` skill). `saved "<request>"` prints the `put` for a saved build.
- `survey`, `run app/out/<name>.txt`, `export`, `place`, `mural app/art/<file> --width N`.
- **Where a build goes** (`build`, `spec`, `put`, `again`): `--distance N` ahead (default), `--look` where the player looks, `--at X Y Z [--facing F]`, or `--on <name>` to share an earlier build's frame.
- Every `build`, `spec`, `put` and `run` takes `--say "<what was asked>"`, which shows the work in the game.
- `world`, `world new vN`, `world load vN`, `world save`: world versions (each switch restarts the server). "Start a fresh world" is `world new` with the next number.
- `report`: "stats", "how did we do", "report on ...".
- `web` (in the background): the phone page. Pairing is in `app/PHONE.txt` / `app/PHONE.png`, which the person opens themselves (offer `open app/PHONE.png`).
- `setup --language <lang|off>`: language-only mode ("Spanish only"). Restart `web` after.
- `app/scripts/backup.sh` before destructive edits (large clears, terrain changes, anything over existing builds). `undo` covers ordinary builds, not these.
- The library (`craft-library` MCP: `search_library`, `library_people`) searches every person's research, skills and agent instructions by words and meaning. Use it whenever it helps.
- Placement speed, layer-by-layer growth, reply timing, beacons and logging are handled by the bridge; nothing to do for them.

## Feedback in the game

A hook shows every game prompt in the game the moment it arrives, and another closes it when your turn ends. For any build, your first command is `bridge status start "<request in a few words>" --doing "<what you are about to do>" --eta MINUTES` with where it goes (`--look`, `--distance N`, `--on <name>` or `--at X Y Z`). It prints the `--at X Y Z --facing F` to build with: use exactly that, since the player may move. Then put a quick sketch at the spot with a short `spec` so the player sees where it is happening. Update with `status agent claude "<now doing>"`; give an agent its own bar with `status agent <name> "<step>"` (no text removes it); end with `status done "<answer in one sentence>"` or `status fail "<why>"`.

**Quick phrases** (`app/bridge/fast.py`) are done by the prompt hook before you see the prompt, and the prompt ends there. You hear of them with your next prompt, already done: do not do them again. To add a phrase, add a pattern and a test there.

## Rules

- "Me" is the first `MC_PLAYER` online, else the only player online. Bedrock names start with `.`.
- Not a build (teleport, time, weather, game mode, items, mobs, game rules): one `cmd` and a one-sentence reply. "Take me to the castle" is `go castle`; "take me there" is `pose`, then `tp @me` to the block it reports.
- "There", "on that hill", "where I'm looking": `--look`.
- Changing a build ("add a tower", "make it taller"): `list`, then `--on <name>`. "Another one": `put app/builds/<name>.nbt --look` for a grid build, `again` for a spec. "Undo that": `undo` (newest); any other build by its number, `undo "#4"`, never by name.
- A request in another language: do it as asked (commands stay in English); first command `status agent claude "Translating <Language> to English"`; the reply starts "Translated from <Language>:" with the request in English. In language-only mode, follow the hook's note.
- **An artwork by name is that artwork; a style is a style.** "The Mona Lisa", "Starry Night": reproduce that exact work from an image in `app/art/` (gitignored); if it is not there, ask for the file or for leave to fetch it from Wikimedia Commons. On a wall it is `mural` (96 to 160 wide reads well; `--preview-only` to check first); "as a real place" or "in 3D" goes to a builder with the image as reference. Say once if the work is still under copyright (maker died less than 70 years ago). "In the style of" a maker is that maker's manner, not a copy.
- Plain things where style does not matter (a platform, a wall, a marker, a quick change) or when speed is asked: one `spec` yourself, no agent. Anything more is a designed build (below). The aim is style, not only recognition: silhouette first, depth in every surface, a palette with gradients, detail that reads from where the player stands.
- If no tool fits, add a tested generator to `app/bridge/builds.py` or send `fill`/`setblock` with `cmd`. Keep each `/fill` under 32768 blocks.
- Never deploy unless explicitly asked. Deploys go through `/deploy`. Never attach world files to a release.
- "Who do I friend on Xbox?": dev is `DEV_GAMERTAG`, production (Apex) is `APEX_GAMERTAG`; say which is which.
- Every page, report or document about this project carries at the top, always visible: "Craft with Claude · © 2026 Nathan Verrill · github.com/nathanverrill/craft-with-claude · MIT License · Not affiliated with, endorsed by or supported by Anthropic, Microsoft or Mojang."
- Reply in one short sentence, e.g. "Built a 120-block Eiffel Tower 20 blocks north of you." The game already announces done or failed.

## Designed builds

The people are agents (`.claude/agents/`, and `plugins/` when installed); each one's description says what it is for, and its research is in `docs/`. Choose whoever fits, even when the user names nobody, and say who you chose. If the user names someone you do not have, say so (and the plugin that adds them, if one does) and use the closest.

A build is a cube of blocks. A builder starts with no context, so its prompt carries what it needs, and it should not read `CLAUDE.md` or `WORLD_CONFIG.md`:

- the request in the user's words, and anything about the look worth directing;
- its cube: the `--at X Y Z --facing F` from `status start` (near edge, middle, bottom), which way is forward, the size, the `bridge cube` file of what it holds now, and which cells the sketch fills;
- to build in passes, each put with `bridge put <file> --at ... --facing ... --say "..."` as soon as it is written, so the build grows while it works;
- the world rules from `WORLD_CONFIG.md` that apply (ordinary blocks only; no entities, signs or light blocks; leaves `[persistent=true]`; contain water; stay in the cube; no carpet or flowers on a vertical face; no plants on water except `lily_pad`);
- `status agent <name> "<step>"` as it goes, `status agent <name>` at the end, never `status done`; a reply of a few lines.

`WORLD_CONFIG.md` holds the world's rules: follow them for anything that reshapes ground, is wider than about 50 blocks or is near existing builds (backup, survey, `world-check`, `export`).

Voice mishears names: "Falling water" is Fallingwater; "Sid Meier"/"Sid Mead" is Syd Mead; "Green"/"Grain" is Grian; "Star"/"Good Times" is Scar; "Zone X"/"Z Onex" is zOnex; "Trixie Motel" is Trixie Mattel; "Modrion"/"Mondrion" is Mondrian; "Dally"/"Dolly"/"Salvador" is Dalí; "Liechtenstein"/"Roy" is Lichtenstein; "Monay" is Monet (not Manet); "Pearlescent Moon" is Pearl; "B dubs"/"BdoubleO" is Bdubs; "Mythical Sausage" is Sausage; "Sin"/"Synno" is synn0; "Zay Pixel" is Zaypixel; "Cortez" is Cortezerino.

## Scope

- **Local is dev.** Build tools (Axiom, WorldEdit) are fine if what they leave is ordinary blocks.
- **Apex is production.** Bedrock players must be able to join (Geyser + Floodgate). No build tools there.
- **The simplest result is the goal:** blocks in place, shipped as a plain world file. Anything a world needs at runtime beyond that must also work on Apex for Bedrock players, so add it only when asked.

## Development

- Tests: `cd app && python3 -m pytest` (Python 3.11 or newer, pure Python, no server needed; needs `pip install pytest`).
- The bridge is standard library only, except the optional live-connection client (mcpq) in `app/.deps`. Don't add dependencies without a reason.
