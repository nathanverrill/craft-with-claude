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
- This project contacts nothing but Anthropic. Download nothing without the user's go.

## Tools

Everything is `python3 -m bridge <command>`: `python3 -m bridge --help` and `docs/reference.md` list every command and setting, and each command has `--help`. What the help does not say:

- `cmd "<command>"` runs any server command; `@me` becomes the player asking. Commands run from the server, so `~` is not the player: use real coordinates or `execute at @me run ...`. Unsure of 26.3 syntax? Run it and read the reply. To see what stands somewhere (ground, water, a floor), `column X Z [X Z ...]` reads it top down from the saved world: no loops of `execute if block` and no forceloading.
- `spec -` with a heredoc: one box per line, `right1 up1 forward1 right2 up2 forward2 block [hollow|outline|keep|destroy|replace <block>]`, or a shape: `cyl r u f radius height block [hollow]`, `sphere r u f radius block [hollow]`, `dome r u f radius block [hollow]`, `pyramid r1 u f1 r2 f2 block [hollow]`, `line r1 u1 f1 r2 u2 f2 block`. A first line `# <name>` names the build: always give one. Facing-dependent blocks use world directions. Big boxes before small ones; `hollow` for rooms.
- Where a build goes (`build`, `spec`, `put`, `again`): `--distance N` ahead (default), `--look` where the player looks, `--at X Y Z [--facing F]`, or `--on <name>` for an earlier build's frame. Every `build`, `spec`, `put` and `run` takes `--say "<what was asked>"`: several builds can run at once, and each `--say` is recorded (for `list` and `undo`) and marked by the beacon as its own build, so give every build its own request words.
- A build is a cube of blocks: `cube` writes what a cube holds now as `app/out/<name>.grid.json`; `put <grid or .nbt>` places one and saves it as `app/builds/<name>.nbt` (format in `app/bridge/cube.py` and the `mc-generator` skill); `compare <grid or .nbt>` checks it cell by cell against the world and writes a grid of just what differs, to `put` again.
- Two logs, kept apart: the bridge writes `app/logs/` and the Minecraft server writes its own `logs/`, both in UTC (`docs/logging.md`). Read the server's in `app/logs/minecraft/` (copied with addresses removed as each turn ends; `python3 -m bridge logs` copies it now). Never turn the server's `log_admin_commands` off.
- Every build is in Minecraft unless the request says LEGO: "make the Washington Monument" is built in the world as always. Only "in LEGO", "a LEGO model of ...", "out of LEGO bricks" and the like make a LEGO model: a designed build for a LEGO builder from the `brick-builders` plugin, which writes it in real parts as `app/builds/lego/<name>.brick` (format in its `brick-model` skill) and checks it with `lego <file>`; no game is needed and no status bar. `lego` writes `app/out/<name>.ldr` (offer `open` on it: BrickLink Studio or LeoCAD), a BrickLink wanted list and pictures; say the part count, size and anything loose. To start from a Minecraft build instead: `lego --build "#N"` or `lego <grid or .nbt>` (`--scale cube`: a block is 2x2 studs).
- Phrases: "start the phone page" / "I'm offline on my phone" is `web` in the background (pairing is in `app/PHONE.png`, which the person opens: offer `open app/PHONE.png`); "open the home page" / "the Craft with Claude page" is `open http://localhost:8766` once `web` runs (the same app on this computer, with the QR code for phones); "Spanish only" / "turn off Spanish mode" is `setup --language <lang|off>`, then restart `web`; "new world" / "reset the world" is `world new` with the next number (it restarts the server); "save it as a GLB" / "a 3D model of the castle" is `glb --build "#N"` (or a grid or `.nbt`), then offer `open app/out/<name>.glb`; "build this 3D model" / "bring in my scan" (a `.glb` or `.gltf`) is `import <file> --size N` (`--scale 1` for real size, `--relief` for a scanned room or wall), then `put app/builds/<name>.nbt --look` with `status` as for any build; "stats" / "how did we do" is `report`; "build the real <place>", "the real track at Spa", "from OpenStreetMap" is real map data (`geo`, skills `real-world-data` and, for a circuit, `f1-circuit-from-map`): ask once to fetch that place unless the request already says to use real map data, and pass `--online` only then; "take me to the castle" is `go castle`; "take me there" is `pose`, then `tp @me` to the block it reports (when `bridge names` has just named a build over the player's hotbar, the fast path takes them to that build instead, before you see the prompt).

## Feedback in the game

A hook shows every game prompt in the game the moment it arrives, and another closes it when your turn ends. For any build, your first command is `bridge status start "<request in a few words>" --doing "<what you are about to do>" --eta MINUTES` with where it goes (`--look`, `--distance N`, `--on <name>` or `--at X Y Z`). It prints the `--at X Y Z --facing F` to build with: use exactly that, since the player may move. Then put a quick sketch at the spot with a short `spec` so the player sees where it is happening. Update with `status agent claude "<now doing>"`; give an agent its own bar with `status agent <name> "<step>"` (no text removes it). The top bar shows the player's own words; a bar's step shows three words at most, so write steps of three words ("laying the base"); end with `status done "<answer in one sentence>"` or `status fail "<why>"`.

**Quick phrases** (`app/bridge/fast.py`) are done by the prompt hook before you see the prompt, and the prompt ends there. You hear of them with your next prompt, already done: do not do them again. To add a phrase, add a pattern and a test there.

## Rules

- `WORLD_CONFIG.md` holds the world's rules (blocks, Bedrock, fluids, backups, deploys). They bind every build, yours included; the bridge refuses or fixes what code can check.
- "Me" is the first `MC_PLAYER` online, else the only player online. Bedrock names start with `.`.
- **Credit everyone whose work went in.** Reports and credits name every agent and skill used, each with its effort (time, tokens, tool calls) and usage (runs, loads), and, through them, the person whose technique it practises and the sources that technique was studied from (`docs/<role>/<name>.md`: videos, books, interviews). Block counts alone are not credit: ground dwarfs design work. `bridge report` and `app/generators/f1_credits.py` produce them from the logs.
- Not a build (teleport, time, weather, game mode, items, mobs, game rules): one `cmd` and a one-sentence reply.
- "There", "on that hill", "where I'm looking": `--look`.
- Changing a build ("add a tower", "make it taller"): `list`, then `--on <name>`. "Another one": `put app/builds/<name>.nbt --look` for a grid build, `again` for a spec. "Undo that": `undo` (newest); any other build by its number, `undo "#4"`, never by name.
- A request in another language: do it as asked (commands stay in English); first command `status agent claude "Translating from <Language>"`; the reply starts "Translated from <Language>:" with the request in English. In language-only mode, follow the hook's note.
- **An artwork by name is that artwork; a technique is a technique.** "The Mona Lisa", "Starry Night": reproduce that exact work from an image in `app/art/` (gitignored); if it is not there, ask for the file or for leave to fetch it from Wikimedia Commons. On a wall it is `mural` (96 to 160 wide reads well; `--preview-only` to check first); "as a real place" or "in 3D" goes to a builder with the image as reference. Say once if the work is still under copyright (maker died less than 70 years ago). "In the style of" a maker, or "using their technique", is that person's agent working in their way, not a copy.
- Plain things where style does not matter (a platform, a wall, a marker, a quick change) or when speed is asked: one `spec` yourself, no agent. Anything more is a designed build (below).
- If no tool fits, add a tested generator to `app/bridge/builds.py` or send `fill`/`setblock` with `cmd`. Keep each `/fill` under 32768 blocks.
- **Efficiency before brute force.** During long or repeated work (many circuits, many agents, many passes), stop from time to time and ask whether it can be done more cheaply: a shared script or bridge command instead of each agent adapting its own copy, a better check that cuts false alarms before agents judge them, skipping agents where nothing is left to do, offline writes when nobody is playing, more in parallel where nothing contends. When the same thing has been done by hand or copied twice, centralize it (in `app/bridge/` or `app/generators/`, tested) before the third time.
- **Watch token use; scripts over AI.** Check agents' token use as work goes (each task notification gives it). When agents are spending heavily on work that is mechanical (comparing, measuring, restoring, applying a known fix), stop and write a script or bridge command for it instead, and keep agents for judgement and design. Tell the person when spend is climbing and what would cut it.
- **Never use an LLM where a deterministic script will do.** No agent, model call or AI judgement for anything a script can compute, check, convert, fetch or place. Keep it simple: the smallest script that works, no speculative structure.
- **Agents design; scripts build.** An agent's run is for choices that need a person's technique: a landmark, a style, a palette, where the eye goes. What follows from data is a shared script, run with no agent: the track from the map's centre line (width, kerbs, pit lane), the ground from elevation data (surface only, see `WORLD_CONFIG.md`), buildings extruded from map footprints in a style chosen once per place, and checks with a pass/fail threshold so an agent sees only real failures. An agent hands over a small config or a landmark generator and exits; it does not stay running while blocks go in.
- **Cheapest model that can do the job.** Mechanical agent work (fixes, tile passes, applying a known change) runs on a cheaper model (`model: "haiku"` or `"sonnet"`); the most capable model is for design and judgement.
- **Quiet output.** Commands and scripts print a one-line summary, with detail in a file; agents and the coordinator never read large logs, diffs or check results into their context, and never poll. Long reports of figures are scripts (like `app/generators/f1_numbers.py`), not exploration in the conversation.
- Never deploy unless explicitly asked. Deploys go through `/deploy`. Never attach world files to a release of this (public) repo: world releases (`bridge release`) go only to the private repo `nathanverrill/craft-with-claude-worlds` as GitHub Releases, and carry no player data.
- "Who do I friend on Xbox?": dev is `DEV_GAMERTAG`, production (Apex) is `APEX_GAMERTAG`; say which is which.
- Every page, report or document about this project carries at the top, always visible: "Craft with Claude · © 2026 Nathan Verrill · github.com/nathanverrill/craft-with-claude · MIT License · Not affiliated with, endorsed by or supported by Anthropic, Microsoft or Mojang."
- Reply in one short sentence, e.g. "Built a 120-block Eiffel Tower 20 blocks north of you." The game already announces done or failed.

## Designed builds

The people are agents (`.claude/agents/`, and `plugins/` when installed); each one's description says what it is for, and its research is in `docs/`. A person's *technique* is how they work: their philosophy, foundational skills and order of work (*style* is how the finished work looks). Each agent practises one person's technique and starts with its skills loaded; every skill is open to every agent, so techniques combine ("Wright's architectural technique with Grian's building technique"). `mc-generator`, `architect-brief` and `art-direction-brief` are this project's shared formats, not anyone's technique. Choose whoever fits, even when the user names nobody, and say who you chose. If the user names someone you do not have, say so (and the plugin that adds them, if one does) and use the closest.

A builder starts with no context, so its prompt carries what it needs; it reads the rules in `WORLD_CONFIG.md`, not `CLAUDE.md`:

- the request in the user's words, and anything about the look worth directing;
- its cube: the `--at X Y Z --facing F` from `status start` (near edge, middle, bottom), which way is forward, the size, the `bridge cube` file of what it holds now, and which cells the sketch fills;
- to build in passes, each put with `bridge put <file> --at ... --facing ... --say "..." --by <its name>` as soon as it is written, so the build grows while it works, and checked with `bridge compare <file> --at ... --facing ...`;
- `status agent <name> "<step in three words>"` as it goes, `status agent <name>` at the end, never `status done`; a reply of a few lines.

How the world's rules are met is up to whoever builds; `world-check` can review a build against them when that helps.

Voice mishears names: "Falling water" is Fallingwater; "Sid Meier"/"Sid Mead" is Syd Mead; "Green"/"Grain" is Grian; "Star"/"Good Times" is Scar; "Zone X"/"Z Onex" is zOnex; "Trixie Motel" is Trixie Mattel; "Modrion"/"Mondrion" is Mondrian; "Dally"/"Dolly"/"Salvador" is Dalí; "Liechtenstein"/"Roy" is Lichtenstein; "Monay" is Monet (not Manet); "Pearlescent Moon" is Pearl; "B dubs"/"BdoubleO" is Bdubs; "Mythical Sausage" is Sausage; "Sin"/"Synno" is synn0; "Zay Pixel" is Zaypixel; "Cortez" is Cortezerino; "Shenoi" is Shenoy; "Saw Ya"/"Sawyer" is Sawaya; "Rock"/"Rok Kobe"/"Cobe" is Kobe; "Tiny Bricks"/"Tiny Brick City" is tinybrick; "Taylor"/"Wayne Taylor" is Tyler; "Bernard"/"Berrard" is Berard; "Sorry El"/"Ariel" is Sariel; "Alleman"/"JK Brickworks" is Allemann; "Alfin" is Alphin; "Brega"/"Breguette" is Breguet; "Journey"/"FP Journey" is Journe; "Do four"/"Dufore" is Dufour; "Grim thorp" is Grimthorpe; "Click spring" is Clickspring; "Lang" is Lange; "Patek" is Philippe; "Vouti" is Voutilainen; "Adam's Apple"/"Adams Apples"/"Adam Apple" is AdamsApple.

## Scope

- **Local is dev.** Build tools (Axiom, WorldEdit) are fine if what they leave is ordinary blocks.
- **Apex is production.** Bedrock players must be able to join (Geyser + Floodgate). No build tools there.
- **The simplest result is the goal:** blocks in place, shipped as a plain world file. Anything a world needs at runtime beyond that must also work on Apex for Bedrock players, so add it only when asked.

## Development

- Tests: `cd app && python3 -m pytest` (no server needed). Requirements are declared in `app/pyproject.toml`.
- Test only what is consequential: logic that could quietly break a world, a build, a credit or a secret, or that has broken before. Passing a setting through, a new flag, a message or other plumbing needs no test of its own.
- The bridge is standard library only, except the optional live-connection client (mcpq) in `app/.deps`. Don't add dependencies without a reason.
