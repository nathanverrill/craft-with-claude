# Reference

> Craft with Claude · © 2026 Nathan Verrill · [github.com/nathanverrill/craft-with-claude](https://github.com/nathanverrill/craft-with-claude) · MIT License · Not affiliated with, endorsed by or supported by Anthropic, Microsoft or Mojang.

Claude Code runs all of this for you. This page is for doing it by hand or for reading the code.

## Setting up by hand

Needs Docker, Python 3.11 or newer (declared in `app/pyproject.toml`), and Minecraft.

```sh
(cd app && python3 -m bridge play)               # all of the below in one step: what "let's rock" runs; safe to run again
(cd app && python3 -m bridge setup)              # makes app/.env: a generated RCON password and this computer's LAN address
(cd app && python3 -m bridge setup --live)       # optional: the live-connection client (mcpq) into app/.deps, about 25 times faster placing
docker compose --project-directory app up -d     # Paper 26.3 + Geyser + Floodgate; the first start takes a minute or two
docker compose --project-directory app restart   # first time only: applies the Bedrock settings to Geyser's new config
cd app && python3 -m bridge cmd list             # check the bridge can talk to the server
```

The settings you might change are `MC_PLAYER` in `app/.env`, your in-game name for "me" (left blank, it is set to the first player who joins alone), and `LEVEL`, the active world (changed for you by `bridge world`). Setup fills in the RCON password and the LAN address; ports have defaults that can be changed there. The Apex login, used only for deploying, is in its own file, `app/deploy.env`.

Inside Claude Code, `python3 -m bridge` works from the repo root, because `.claude/settings.json` puts `app/` on `PYTHONPATH`. In a terminal, run it from `app/` or set `PYTHONPATH=app`. Wherever it starts, the bridge works inside `app/`; a file you pass it is found from where you ran the command.

## Commands

```sh
python3 -m bridge builds                              # list parametric builds
python3 -m bridge build eiffel height=120 --distance 20
python3 -m bridge pose                                # where am I, and what am I looking at?
python3 -m bridge cmd "time set day"                  # any server command; @me is you
python3 -m bridge go castle                           # teleport to something you built
python3 -m bridge column 805 1060 794 1057 --top 110   # what stands in those columns, top down (no chunk loading)
python3 -m bridge beacons 1664 -1334 3535 1335 [--clear]  # leftover status beacons in an x/z box; --clear removes them (a finished build leaves none)
python3 -m bridge clearance 44737 5435 47300 7084      # low places over a way (less than 5 air under a tunnel, bridge, gantry or gateway), from the region files; --min N, --json FILE, --region DIR, --trees
python3 -m bridge spec house.json --distance 10       # build a list of boxes, with a status beacon
python3 -m bridge spec - --distance 10 <<< "0 0 0 4 3 4 oak_planks hollow"  # the same from stdin, one box per line
python3 -m bridge spec - --look <<< "cyl 0 0 0 4 12 stone_bricks hollow"   # a round tower where you are looking
python3 -m bridge list                                # what has been built, newest last
python3 -m bridge undo                                # put back what the last build replaced
python3 -m bridge undo "#4"                           # undo a particular build, by its number in `bridge list`
python3 -m bridge credits "#4"                        # place that build's credit lectern again (replacing the old one)
python3 -m bridge credits "#4" --at 10 70 5 --facing east --crew grian,wright  # at a chosen spot, naming who built it
python3 -m bridge again tower --look                  # build it once more somewhere else
python3 -m bridge spec - --on tower <<< "dome 0 12 0 4 glass hollow"       # add to an earlier build
python3 -m bridge spec car.json --at 90 80 60 --facing north  # same, at an exact spot
python3 -m bridge status start "Build a castle"       # bar naming the request (the player's own words when the prompt hook heard them; beacon goes to the build's site); then:
python3 -m bridge status agent scar "shaping the land"  # one bar per agent, its step in three words at most; `status done` ends it
# A builder subagent gets its bar the moment it starts and loses it when it stops (the SubagentStart/SubagentStop hooks run `status hired`/`status left`, and stopping one with TaskStop runs `status stopped`), so a turn that ends while builders work leaves the status open and no bar outlives its builder.
python3 -m bridge geo find "Circuit de Spa-Francorchamps" --online   # a real place: point and box (OpenStreetMap search)
python3 -m bridge geo osm --bbox S W N E --name spa --online           # what stands there: buildings, roads, raceways, water, trees
python3 -m bridge geo terrain --bbox S W N E --scale 4 --name spa --online  # ground heights; all three save to app/out/geo/, only with the person's go
python3 -m bridge survey --distance 10 --name site    # read the terrain ahead into app/out/
python3 -m bridge survey --at 6 85 48 --facing south --width 80 --depth 64 --name site  # or from an exact spot
python3 -m bridge run app/out/build.txt                   # run a generated build
python3 -m bridge run app/out/build.txt --pace 60         # same, rising layer by layer over a minute (for recording)
python3 -m bridge cube --at 6 70 13 --facing south --size 20 12 20 --name hut   # what a cube holds now, as app/out/hut.grid.json
python3 -m bridge put app/builds/hut/hut.grid.json --at 6 70 13 --facing south  # place a cube of blocks; also saves app/builds/<name>.nbt (later passes with the same --say are added to it; --by AGENT names who placed it in the credit book)
python3 -m bridge compare app/builds/hut/hut.grid.json --at 6 70 13 --facing south  # every cell checked against the world; writes app/out/hut.fix.grid.json of what differs
python3 -m bridge put app/builds/stone_hut.nbt --look   # another one where you are looking
# With the server stopped, straight into the region files (app/bridge/anvil.py, docs/performance.md): no commands, no flush.
# The live world needs --server-stopped and refuses while RCON answers; a copy (--region-dir or WORLD_REGION_DIR) needs only its session.lock free.
python3 -m bridge put app/builds/hut/hut.grid.json --offline --server-stopped --at 6 70 13 --facing south --say "..."  # recorded as put records it (build list, undo, credit, .nbt; --no-nbt skips the .nbt)
python3 -m bridge offline-put app/builds/monaco/ground/tiles --server-stopped --no-nbt  # a batch: every grid in the folder (or files), each at its own origin, one write per region file
python3 -m bridge compare app/builds/hut/hut.grid.json --offline   # reads the files as they are, no save-all flush (also `cube --offline`)
python3 -m bridge undo --offline --server-stopped     # the undo written into the files
python3 -m bridge reserved                           # the active world's circuit reservation (columns no build may enter), if it has one
python3 -m bridge reserved X1 Z1 X2 Z2               # would a box of columns touch it? Every bridge write that does is refused whole (app/bridge/reserved.py)
python3 -m bridge deepfill X1 Z1 X2 Z2 --server-stopped [--dry-run]  # rock down to bedrock under land written offline in chunks never generated (deepslate, stone, sparse ores); generated land, water and hollows above are left alone; no undo
python3 -m bridge atlas [--f1]                        # a hall high in the sky with a portal to every build and one back from each; --f1: the subway-map hall of the F1 circuits, a station landing at each pole position
python3 -m bridge compass [--f1]                      # give a player the atlas compass (right-click goes to the atlas); the F1 one also works with no bridge running, through the world's `cwc_f1` datapack
python3 -m bridge names                               # name the build under each player's crosshair, over the hotbar (runs until stopped: start it in the background)
python3 -m bridge release f1 v1.1 [--publish]         # a world release for Apex: the first of a name (v1) is the whole world, later ones zip only files changed since; --publish puts it on the private worlds repo (see World releases below)
python3 -m bridge lego app/builds/lego/car.brick      # a LEGO model: check it, write its LDraw model, parts lists, pictures and who made each part (also --build "#N", --box or a grid; see LEGO credit below)
python3 -m bridge lego-view app/out/<name>.ldr [--port 8770]   # a LEGO model as a viewer shows it (real parts, studs, light) in the browser, on this computer only, from BrickLink Studio's LDraw library (or LDRAW_DIR); ?view=iso|front|side|top, ?spin=1
python3 -m bridge mural app/art/water-lilies.jpg --width 128   # reproduce a picture in blocks (--preview-only to check first)
python3 -m bridge glb --build "#4"                    # a build as a 3D model, app/out/<name>.glb (also a grid, .nbt or --box)
python3 -m bridge import scan.glb --size 80           # a 3D model (.glb/.gltf, e.g. a phone scan) as app/builds/scan.nbt, to `put`; --scale 1 keeps real size, --solid fills it, a scan at an angle is turned square (--turn); --relief makes an open scan (a wall, a room) a solid panel
python3 -m bridge render --camera app/out/monaco_camera.json --shot hairpin [--spp 512] [--size 1920x1080] [--out PNG]   # a path-traced still with Chunky (optional, see Rendering stills below), app/out/<shot>.png
python3 -m bridge render --set app/generators/circuits/monaco05/review_cameras.json --out-dir app/out/render/review/r8   # every shot of a fixed set, with set.json naming the set by hash
python3 -m bridge export house 0 60 0 30 90 30        # save a box as app/builds/house.nbt
python3 -m bridge place house 100 64 100              # place it again
python3 -m bridge world                               # the active world, the others, the archives
python3 -m bridge world new v3                        # switch to a fresh world-v3 (restarts the server)
python3 -m bridge world load v2                       # switch back
python3 -m bridge world save                          # archive the active world and its build list
python3 -m bridge report --days 7 --json              # report from app/logs/: requests, time, tokens, builds, cells and seconds by transport (mcpq, rcon, region)
python3 -m bridge report --credits --circuit monaco   # credit: agents, skills, people and sources, blocks (see Credits below)
python3 -m bridge whomade 1643 75 11813               # who made this block, director first (see Credits below); --look: the block under the crosshair
python3 -m bridge release fingerprint f1 v1 [--publish]  # the release's credit record and its Merkle root (see Credit fingerprint below); --publish attaches both files to the existing release
python3 -m bridge release verify f1 v1                 # recompute the root from the leaves and check it
python3 -m bridge release prove f1 v1 X Y Z            # the inclusion proof for the placement that made this block
python3 -m bridge credentials spa_eau_rouge            # C2PA Content Credentials on a LEGO model's pictures (also `lego ... --credentials`; needs c2patool)
python3 -m bridge logs                                # copy the server's log to app/logs/minecraft/, addresses removed (also done as each turn ends)
python3 -m bridge stats collect                       # copy Claude Code's turns into app/logs/turns.jsonl (the Stop hook runs it)
python3 -m bridge saved "stone tower"                 # the `put` command for a saved build a request names
python3 -m bridge web                                 # the phone page (port 8765) and whisper.cpp (port 8178)
python3 -m bridge setup --language spanish            # only requests in Spanish are done; `off` to stop
app/scripts/prove_offline.sh [--keep] [--language=es|el|he]  # the phone page in a no-internet sandbox
app/scripts/backup.sh                                 # archive the active world to app/backups/ (pauses saving while it copies)
app/scripts/apex.sh "cls -1 default/plugins"          # lftp commands against the Apex server with the login in app/deploy.env, host and login hidden; reads and deletes only (uploads to Apex over FTPS arrive cut short: upload in the Apex panel)
app/scripts/bench_placement.py                        # time placing one build over RCON and over mcpq
# Internal, used by hooks and scripts: `chain` (a fast-path chain of steps), `heard` (the prompt hook), `log` (add an event to logs/events.jsonl).
docker compose --project-directory app down          # stop the server
(cd app && .venv/bin/python -m pytest -q)             # run the tests (pytest is in app/.venv)
(cd app && PYTHONPATH=. uvx pytest -q tests)          # or without installing pytest
```

## Rendering stills

`render` makes a path-traced picture of the world with [Chunky](https://chunky-dev.github.io/docs/), headless. Chunky is optional and not part of the bridge: it lives in `app/downloads/chunky/` (gitignored) with its own settings home, `app/downloads/chunky/home/`. To install it (needs Java 17 or newer; `CHUNKY_JAVA` chooses one), put `chunky-<version>.jar` from the chunky-dev/chunky GitHub releases (the launcher) in that folder, then from it:

```bash
java -Dchunky.home=$PWD/home -jar chunky-2.4.6.jar --updateAlpha      # the newest core (2.5 snapshot: reads 26.x blocks) into home/lib/
java -Dchunky.home=$PWD/home -jar chunky-2.4.6.jar -download-mc 26.3  # the Minecraft client jar, for textures
```

A render never reads the world the server is writing: the server's save is flushed (if it runs), the region files within `--radius` (200) blocks of the camera and `level.dat` are copied to `app/out/render/world/`, and Chunky renders that copy. The scene, Chunky's log and its snapshots are in `app/out/render/scenes/`. The camera file is `{"shots": [{"name", "x", "y", "z", "yaw", "pitch", "fov", "sun_azimuth_deg", "sun_altitude_deg"}]}`: yaw and pitch as Minecraft shows them (yaw 0 looks south, 90 west; pitch positive looks down), `fov` the vertical field of view in degrees (default 70), the sun as a compass bearing (0 north, 90 east) and an angle above the horizon (defaults 135 and 40). Chunky runs with `--memory` (8g) of Java heap on all cores (`--threads`). A shot may carry its own `radius` (blocks loaded around it), used unless `--radius` is given. `--set FILE` renders every shot of a camera file (or those `--shot a,b` names) into `--out-dir` (default `app/out/render/set/<file name>/`) and writes `set.json` there with the camera file's SHA-256, the size, samples and seconds a shot: renders from two review rounds are comparable only when the hashes match. A circuit's fixed review views are its `review_cameras.json` (Monaco: `app/generators/circuits/monaco05/review_cameras.json`); a critic gets that set's renders and `app/out/circuit/<slug>/review_figures.json` (from `app/generators/circuit/review_figures.py <slug>`: pit-lane steps, what stands over the fast lane, footbridge clearance and stairs, floating groups), never its own scans.

## World releases

The world goes to Apex as numbered releases made by `bridge release` from a backup (saving paused, so no file is half-written). `f1 v1` is the whole world; `f1 v1.1`, `v1.2` ... hold only the files changed since the previous one, with a `RELEASE-<name>-<version>.txt` inside listing what each replaces and deletes. Players' own data (`players/`) is never included. Each release's list of files and their hashes is kept in `app/releases/<name>-<version>.json` (committed); the zips go to `app/out/release/` and, with `--publish`, to GitHub Releases on the private repo `nathanverrill/craft-with-claude-worlds`, in parts under 2 GB (join them with `cat <zip>.part* > <zip>`). World files never go on this public repo.

To load one on Apex: stop the server, upload the zip in the panel's file manager (FTP uploads there arrive cut short), unzip it in the server folder, delete what its RELEASE file says to delete, then start the server (for v1, also set the World field to the world's folder name).

**Credit fingerprint.** Every release also has a credit record: one leaf per placement in its world up to the release's backup time (`--until` to change it), with the entry, time, the build's own words, its box and circuit, who signed it and how that is known, Claude's models in that turn, the agent's model and the skills of its run when the logs have them, and the grid file with its sha256 when it is still on disk. No prompt and nothing personal: the leaves are checked for emails, network addresses, secrets, player names and prompts before anything is written. `release fingerprint` writes `app/releases/<name>-<version>.credits.jsonl.gz` (the leaves) and `<name>-<version>.credits.json` (the root, leaf count, algorithm, director, models and makers); a full `release ... --publish` attaches both. The tree: a leaf's canonical bytes are its JSON with sorted keys, separators `,` and `:`, UTF-8; leaves are sorted by (ts, canonical bytes); leaf hash = sha256(0x00 || bytes), node hash = sha256(0x01 || left || right), level by level, an odd last node carried up unchanged; no leaves: sha256 of nothing. A proof lists each sibling from the leaf up with `L` (it is on the left) or `R`. Anyone with the two files can recompute the root (`app/bridge/release.py`).

## Credits

Every credit starts with the person who directed the work (`DIRECTOR` in `app/bridge/common.py`), then Claude as coordinator named by model, then the agents with their models, skills, the people whose techniques they practise and the sources those were studied from.

`python3 -m bridge report --credits [--since YYYY-MM-DD | --days N] [--circuit SLUG] [--md FILE]` writes who and what went into the builds, per F1 circuit and overall (all time unless a period is given; default file `app/logs/credits-<date>.md`). It reads `app/logs/turns.jsonl`, where `bridge stats collect` records for every turn and agent run the skills it used (**preloaded** from the agent's `skills:`, as the transcript shows them loading; **invoked** with the Skill tool; **read** as files under `.claude/skills/` or `plugins/*/skills/`), the research docs it read (`docs/`) and its `--say` words. A new record version reads every transcript still on disk again; turns whose transcript Claude Code has since deleted keep their effort but have no skills.

- **Agents:** runs, agent-hours, tokens (input, cache, output), tool calls, and each one's share of time and tokens. The main session's turns count as `claude (main session)`.
- **Skills:** loads by kind, and a share of time and tokens **apportioned** evenly across the skills a run loaded: it says a skill was there, not how much it was used.
- **People and sources:** the person each agent and skill practises (a skill belongs to the agent whose name it starts with) and what their `docs/<role>/<name>.md` was studied from: the channel and videos read, or the sources listed.
- **Blocks:** visible and all-block shares from `app/generators/f1_credits.py`, beside each builder's effort.

A run counts toward a circuit when its `--say` words, or else its description or prompt, name it (the names in `f1_credits.py`, plus "Vegas" and "Singapore"); one naming two circuits is split evenly, and a main-session prompt naming several is left to the overall section. The report opens (under the project line) with "Directed by", the number of turns, and the coordinator's model(s) with their share of the main session's tokens.

**`python3 -m bridge whomade X Y Z`** (or `--look`, `--world NAME`) answers for one block, top down: directed by (the person's real request behind the placement from `turns.jsonl`: the prompt an agent's brief quotes as the person's words, else the turn that launched the agent run, and when that turn was not the person's (a task notification, an agent's message, a check-in such as "No world changes - good.", a loop's repeated prompt, a context-continuation summary) their last real prompt in that session before the run began), coordinated by Claude with the turn's model, the placement (build number, words, date, file), the agent and its model, its skills, the person and their sources, and the map data for an F1 circuit. It keeps an index of every placement and its box in `app/logs/placements_index.json` (read on from where it stopped as `events.jsonl` grows; delete it to rebuild) and takes the newest placement whose box holds the point and whose grid sets that cell (not a blank, and not air where a block now stands). A placement logged with only its box counts for all of it ("known by its box only"), after the grids when it is very large. Otherwise it is the coordinator's scripted pass (edge restore, clearance lowering, dams, deep fill) over that area, else "generated by the game". The signer comes from the credit log, `credits_backfill.jsonl`, the build list's crew, or the agent run whose `--say` words match. No model is asked.

**LEGO credit.** A `.brick` says what it was made from in comment lines at its top: `# source: box X1 Y1 Z1 X2 Y2 Z2` (or `build #N`, `file <path>`), `# world:`, `# shrink:`, `# directed by:`, `# designed by: <LEGO agent>`, `# built by: <who made the source>`; the check refuses a `source:` it cannot read. A part line may end `# credit: scar 4 studs, rage 2 studs`. `bridge lego` writes `app/out/<name>.credits.json` (the director first, then each maker with their studs, parts, parts made alone and full credit chain once, then every part in file order with its makers) and a `0 // credit: ...` comment before each part in the `.ldr`. A conversion (`--box`, `--build`, a grid or `.nbt`) writes the source lines and a credit on every part of `app/out/<name>.brick`: it keeps which cells each part stands for (with `--budget`, each stud stands for a k x k x k group, shared evenly among its cells), and asks `whomade` once for all of them (`find_many`: the placements meeting the box, walked once, newest first); a part's studs are shared among its cells' makers (`claude` for the coordinator's scripts, `game` for the world generator). A converted grid or `.nbt` is credited as a whole to its credit tag or the placement logged from it. A designed `.brick` credits every part to its `designed by` agent (unless the part names its own), and the source as a whole to `built by` (`app/bridge/lego_credit.py`).


**Content Credentials.** `bridge credentials <name>` (or `bridge lego ... --credentials`) signs `app/out/<name>.front.png`, `.side.png` and `.top.png` with a C2PA manifest through `c2patool` (optional: `brew install c2patool`; skipped with a note when missing). Its assertions: `c2pa.actions` (created by this bridge), `stds.schema-org.CreativeWork` (the director as author) and `org.craftwithclaude.credit`: the director first, Claude and its model, each maker with stud share, model, skills, the person whose technique it practises and their sources, the data sources, and the sha256 and size of the model's `.ldr`, `.brick` and `.credits.json`. Read one back with `c2patool app/out/<name>.front.png`. The key is made once with openssl in `~/.config/craft-with-claude/c2pa/` (outside the repo; keys readable only by their owner; `CWC_C2PA_DIR` to move it): a local CA and a signer it issued. It is self-signed, so verifiers show the signer as untrusted (`signingCredential.untrusted`) until a key and certificate from a trusted issuer replace `signer.key` and `chain.pem`. Nothing is fetched (no timestamp authority, no OCSP) (`app/bridge/credentials.py`).
**The credit tag.** Every `.nbt` that `put` (or `import`) saves carries a root-level compound `craft_with_claude` {director, by, say, entry, time, world}; Minecraft ignores keys it does not know, so the file loads as before (`app/bridge/credit_tag.py`: `append` inserts it before the root's final TAG_End and replaces an earlier one, `read` returns it). Files saved before it existed were tagged from the logs by `python3 generators/credit_tag_backfill.py [--write]` (from `app/`; without `--write` it only counts); a file whose maker the logs do not show is left as it is.

## Settings

Set in `app/.env` (by `setup` or by hand) or in the shell before a command. A number setting that is not a number is ignored, with a warning.

| Setting | What it does | Default |
| --- | --- | --- |
| `MC_PLAYER` | who "me" is | the first player to join alone |
| `LEVEL` | the active world folder in `app/server/` | set by `bridge world` |
| `BRIDGE_LIVE` | `0` sends blocks over RCON only | the live connection when it answers |
| `BRIDGE_GROW` | seconds a build takes to rise; `0` puts it in at once | `auto` (below) |
| `BRIDGE_GROW_STEPS` | the build shows in this many steps, each a slice of its layers (`10`: a tenth at a time); `0` is one step a layer (`--pace` always rises a layer at a time) | `10` |
| `BRIDGE_GROW_PER_LAYER` | with `auto`, seconds a solid layer | `0.1` |
| `BRIDGE_GROW_MAX` | with `auto`, the longest a build takes to rise (seconds) | `6` |
| `BRIDGE_GROW_FROM` | with `auto`, changes of fewer cells go in at once | `300` |
| `BRIDGE_SETTLE_SECONDS` | the longest the bridge waits for the last block to show in the world | `15` |
| `BRIDGE_LIVE_MAX_CELLS` | a batch larger than this goes by RCON fills, not the live connection | `2000000` |
| `BRIDGE_UNDO_MAX_CELLS` | a build changing more cells than this is listed without an undo (a 10-million-cell undo takes a few GB of memory while it is saved) | `10000000` |
| `BRIDGE_KEEP_BUILDS` | builds kept in the build list (older ones and their undo are dropped) | `200` |
| `BRIDGE_JOIN_SECONDS` | a pass with the same `--say` this soon after the last one joins that build | `1800` |
| `WORLD_REGION_DIR` | the region folder `cube`, `compare`, the undo snapshot and `--offline` read and write (a copy of a world, for tests); `--region-dir` sets it for one command | the active world's |
| `BRIDGE_BLOCKS_REPORT` | the game's own `blocks.json` (from its data generator, `--reports`): `--offline` then refuses any block or state the game does not have, instead of the game dropping it on load | unset: only the world's rules are checked |
| `BRIDGE_FILL_MAX` | blocks one `/fill` may change; raise only with the server's own limit | `32768` |
| `BRIDGE_BEACON_LIFT` | blocks of air under the beacon; `0` sits it on the surface of the build site, in view | `0` |
| `BRIDGE_SHOW_DONE`, `BRIDGE_SHOW_FAILED` | seconds a finished or failed request stays on screen | `4`, `15` |
| `BRIDGE_BAR_CHARS` | characters of the request on its bar, after "Claude: " (cut at a word to fit) | `24` |
| `BRIDGE_CREDITS` | `off` stops the credit lectern: on `status done`, a lectern beside the build (on the side facing whoever asked) holding a book of what was asked, who asked, which agents built it and whose techniques they practise, and the build's size and time; it joins the build in the build list, so `undo` removes it, and its text is kept in `app/builds/credits/<number>.txt` | on |
| `BRIDGE_OVERPASS` | the Overpass server `geo osm` asks for OpenStreetMap data; set it to a public mirror when the main one is down or refusing | `https://overpass-api.de/api/interpreter` |
| `BRIDGE_PARTICLES` | `off` stops the particles: a slow shimmer rising from the beacon every few seconds while a request is open, a few over the blocks going in (one command a second at most), a burst at the site when a request is done, a puff of smoke when it fails | on |
| `CRAFT_RUN_ID` | which Claude Code run a command belongs to; each run has its own status (bars, beacon, sidebar line, `app/out/status/<run>.json`), and its turn ending closes only that one. Unset: the nearest `claude` process above the command, else one shared run. The phone page sets it to `phone<id>` | found |
| `CRAFT_REPLY_ID` | set by the phone page for the `claude -p` run it starts: that run's steps go on its card (`app/out/web-steps.json`) | unset |
| `BRIDGE_LOOK_REACH` | blocks `--look` follows the player's line of sight | `320` |
| `BRIDGE_CADENCE` | answers land on this step after the prompt (seconds, or a ladder such as `0.5,1,2`); `0` turns it off | `1` |
| `BRIDGE_LAN_IP` | overrides this computer's address on the home network (the offline proof sets it) | found by `setup` |
| `CRAFT_FAST_BLOCK` | `0` lets the model reply after a quick phrase the prompt hook has already done; otherwise the prompt ends there with no model asked | on |
| `CRAFT_LOG_BLOCKS` | `0` stops `app/logs/blocks.jsonl`, the line-per-command record of every block the bridge sends (fill, setblock, place template, and block commands sent with `cmd`) | on |
| `CRAFT_LANGUAGE` | language-only mode, set by `setup --language` | off |
| `CRAFT_HOME_PORT` | the home page's port on this computer (`http://localhost:<port>/`), served with the phone page | 8766 |
| `CRAFT_SPEECH_LANGUAGE` | the phone page's speech language for every phone (`es`, `el`, `he`...), so whisper stops guessing | what the player picks on the page, else this, else the phone's own language if it isn't English, else guess |
| `WHISPER_MODEL` | whisper.cpp's model file | `~/models/craft/ggml-small.bin` |
| `WEB_TOKEN` | the phone page's pairing code; empty it to pair phones again | made once |

Ports, all on this computer only unless noted: 25575 RCON, 1789 the live connection, 8765 the phone page (home network), 8178 whisper.cpp. The game itself uses 25565 (Java) and 19132 (Bedrock) on the home network.


## What is in `app/`

About 7,500 lines of Python and shell in `app/bridge/`, `app/generators/` and `app/scripts/`. The bridge uses only the standard library; the live-connection client is optional.

- `app/docker-compose.yml`: the server, with the Geyser, Floodgate and mcpq plugins pinned. Each world version is a folder in `app/server/` (gitignored), chosen by `LEVEL`.
- `app/actions.example.json`: the rules for game commands that also act on the Mac, off by default (copy it to `app/actions.json`, which is gitignored, to turn them on) (night turns on dark mode); the actions themselves are in `app/bridge/actions.py`. Delete the file to turn it off.
- `app/patches/`: settings applied when the server starts: `geyser.json` (what Bedrock needs when running in Docker), `bstats.json` (turns off server usage statistics) and `mcpq.json` (lets the bridge reach the live connection from outside the container, and turns on its debug lines so every block it places is in the server log).
- `app/bridge/`, about 30 files, none over 600 lines:
  - the command line: `__main__.py` (arguments and dispatch only), `commands.py` (the small commands), `request.py` (the prompt hook and `bridge status`), `startup.py` (`setup`, `play`, `web`);
  - where and how blocks go in: `where.py` (the player, their line of sight, where a build goes), `placing.py` (sending blocks, the undo snapshot, the beacon around a build), `live.py` (the live connection over mcpq), `rcon.py`, `geometry.py` (positions, commands, the world's rules), `spec.py` (box specs and command files), `builds.py` (parametric builds), `image.py` (pictures to blocks), `glb.py` and `glb_import.py` (builds to and from 3D models), `render.py` (path-traced stills with Chunky);
  - cubes and the world on disk: `cube.py` (the grid format and `cube`, `put`, `compare`), `region.py` (reading the world's region files), `anvil.py` and `offline.py` (writing them, server stopped), `survey.py`, `structure.py` (`.nbt` files), `saved.py`;
  - keeping track: `ledger.py` (the build list and undo), `worlds.py` (world versions), `status.py` (the beacon and bars), `stats.py` (logs and reports), `credit_report.py` (`report --credits`), `whomade.py` (`whomade`), `credentials.py` (C2PA Content Credentials), `lego_credit.py` (who made each LEGO part, a `.brick`'s source), `credit_tag.py` (the credit tag in `.nbt` files), `serverlog.py` (the copy of the server's log), `settings.py` (the limits), `common.py` (what all of them share);
  - the rest: quick phrases (`fast.py`), the phone page (`web.py`), outside actions (`actions.py`), whole-second timing (`cadence.py`), smooth noise for generators (`noise.py`) and `bridge play`'s checks (`play.py`).
- `app/tests/`: pure-Python tests, no server needed.
- `app/generators/`: `example.py`, a sample generator written as code, run as `python3 -m generators.example` (builders now write cubes of blocks instead, see `app/bridge/cube.py`), and the F1 tools, each run from `app/`:
  - `f1_plots.py` and `f1_plot_markers.py`: where each circuit sits on the world map, and the markers for the plots;
  - `f1_progress.py` (the progress table), `f1_sidebar.py` (the in-game sidebar of done circuits, `--every N` to refresh), `f1_credits.py` (block shares per builder), `credit_backfill.py` and `credit_tag_backfill.py` (signers and `.nbt` credit tags for placements made before the credit log);
  - `set_biome.py <slug> <biome>`: a circuit's box to one biome, tile by tile (server running);
  - `f1_kit.py`: spawn on the F1 atlas, the kit counter (elytra, fireworks, horse, compass; needs command blocks on) and the `cwc_f1` compass datapack;
  - F1 timing data from OpenF1 (openf1.org, unofficial, CC BY-NC-SA 4.0, fetched only with the person's go, cached in gitignored `app/out/openf1/`): `openf1.py fetch-race <year> "<circuit>"` (each driver's fastest race lap: positions and car data) and `openf1_align.py <slug> <session> [...]` (fits F1's position frame to the built circuit and stores it as `f1_frame` in the circuit's `frame.json`, with how far the build sits from the cars; tunnels left out). `bridge/f1frame.py` converts between F1 positions and blocks. The positions are F1's single reference path placed by progress round the lap, not each car's own line; `openf1_reroute.py <slug> <lap_m>` writes a corrected stretch to the circuit's gitignored `reroute.json` where the map's road and the cars part (the median of the fitted cars' path), which the track plan splices in through `bridge/reroute.py`; its `merge` and `restore` steps keep the rest of the lap as built and put the circuit's own ground back on the old corridor. `f1_reference.py [slug ...]` saves F1's line per circuit from the cached laps (CSV in world blocks, a transparent 1-block-a-pixel overlay PNG, a preview against our line) in gitignored `app/out/openf1/reference/`.
  - fly-throughs of a real lap: `f1_flythrough.py <slug> <year> "<circuit>" <session> [--driver N] [--view onboard|chase]` takes a session's fastest lap from OpenF1 (fetched with the person's go) for its timing only: the camera rides the circuit's track model's racing line (`track_model.py <slug>` makes `circuits/<slug>/track_model.json` first), the car's speed summed to distance and pinned at each numbered corner (MultiViewer's, fetched by `fetch_sources.py`). It checks the whole path and writes nothing if the camera would be inside a block (`--force` overrides). It writes `app/out/flythrough/<name>.json` and a datapack, `flythrough:<name>`. `f1_flythrough.py play <name> [--player P] [--from S]` plays it from this computer at real speed (server lag drops frames, never slows the lap); `/execute as <player> run function flythrough:<name>` plays it in the game at the server's tick rate, and `/function flythrough:stop` stops it.
  - track models and track blocks: `track_model.py <slug>` (and `--check <slug>` against TUMFTM, bacinger, MultiViewer and OpenF1) measures the built track along OpenStreetMap's roads and solves its racing line; `track_paint.py <slug>` writes a command file laying the reserved track blocks (`generators/track_blocks.json`) inside it; `block_census.py [block ...]` lists where blocks are used in the saved world. How circuits should be built from now on, data first: `docs/circuit-build-plan.md`.
  - circuit accuracy and simulation data (all output gitignored, non-commercial sources): `track_sources.py` compares each built centre line, metre by metre, with independent sources (F1 positions, MultiViewer's outline, TUMFTM racetrack-database, bacinger/f1-circuits) and flags stretches where two independent families agree the track is elsewhere; a person decides, and `openf1_reroute.py <slug> <lap_m> [--from M --to M]` corrects one. `f1_timing_lines.py` finds the control and sector lines from when the cars cross them (checked against the FIA maps' sector lengths, extracted to `app/out/sources/fia/circuit_data.json`); `openf1.py pit-passes` and `f1_pit_lanes.py` trace F1's pit lane and measure ours against it; `openf1.py car-laps` and `sim_pack.py` write each circuit's simulation pack to `app/out/sim/<slug>/` (every metre: position, world height, heading, curvature, widths where known, speed, throttle, brake, gear; plus corners, marshal panels, timing lines, pit lane and FIA figures), read with `bridge/simtrack.py` (`Track.load(slug)`).
  - finishing passes, scripts rather than agents: `edge_rings.py` (generate the land just outside circuits, server running), `edge_restore.py` (put back what that land spilled into the edges, from a backup, server stopped) and `clearance_lower.py` (lower the way under low tunnels and bridges to 5 blocks of air, never a race surface).
- `app/builds/`: made as you build and gitignored: builders' grids (`<name>/<name>.grid.json`), saved `.nbt` files and each world's build list (`.worlds/`).
- `app/scripts/`: world backup (`backup.sh`), Apex deploy (`deploy.sh`) and file access (`apex.sh`), the placement benchmark, the offline proof (`prove_offline.sh` and `prove_offline.py`).
- `app/releases/`: the file list of each world release (see World releases).
- `app/logs/`, `app/art/`, `app/.deps/`: logs and reports, pictures to reproduce, and the optional live-connection client (all gitignored).
