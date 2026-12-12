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
python3 -m bridge mural app/art/water-lilies.jpg --width 128   # reproduce a picture in blocks (--preview-only to check first)
python3 -m bridge glb --build "#4"                    # a build as a 3D model, app/out/<name>.glb (also a grid, .nbt or --box)
python3 -m bridge import scan.glb --size 80           # a 3D model (.glb/.gltf, e.g. a phone scan) as app/builds/scan.nbt, to `put`; --scale 1 keeps real size, --solid fills it, a scan at an angle is turned square (--turn); --relief makes an open scan (a wall, a room) a solid panel
python3 -m bridge export house 0 60 0 30 90 30        # save a box as app/builds/house.nbt
python3 -m bridge place house 100 64 100              # place it again
python3 -m bridge world                               # the active world, the others, the archives
python3 -m bridge world new v3                        # switch to a fresh world-v3 (restarts the server)
python3 -m bridge world load v2                       # switch back
python3 -m bridge world save                          # archive the active world and its build list
python3 -m bridge report --days 7 --json              # report from app/logs/: requests, time, tokens, builds
python3 -m bridge logs                                # copy the server's log to app/logs/minecraft/, addresses removed (also done as each turn ends)
python3 -m bridge stats collect                       # copy Claude Code's turns into app/logs/turns.jsonl (the Stop hook runs it)
python3 -m bridge saved "stone tower"                 # the `put` command for a saved build a request names
python3 -m bridge web                                 # the phone page (port 8765) and whisper.cpp (port 8178)
python3 -m bridge setup --language spanish            # only requests in Spanish are done; `off` to stop
app/scripts/prove_offline.sh [--keep] [--language=es|el|he]  # the phone page in a no-internet sandbox
app/scripts/backup.sh                                 # archive the active world to app/backups/
app/scripts/bench_placement.py                        # time placing one build over RCON and over mcpq
docker compose --project-directory app down          # stop the server
(cd app && python3 -m pytest)                         # run the tests (needs: pip install pytest)
(cd app && PYTHONPATH=. uvx pytest -q tests)          # or without installing pytest
```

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
| `BRIDGE_FILL_MAX` | blocks one `/fill` may change; raise only with the server's own limit | `32768` |
| `BRIDGE_BEACON_LIFT` | blocks of air under the beacon; `0` sits it on the surface of the build site, in view | `0` |
| `BRIDGE_SHOW_DONE`, `BRIDGE_SHOW_FAILED` | seconds a finished or failed request stays on screen | `4`, `15` |
| `BRIDGE_BAR_CHARS` | characters of the request on its bar, after "Claude: " (cut at a word to fit) | `24` |
| `BRIDGE_CREDITS` | `off` stops the credit lectern: on `status done`, a lectern beside the build (on the side facing whoever asked) holding a book of what was asked, who asked, which agents built it and whose techniques they practise, and the build's size and time; it joins the build in the build list, so `undo` removes it, and its text is kept in `app/builds/credits/<number>.txt` | on |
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
  - where and how blocks go in: `where.py` (the player, their line of sight, where a build goes), `placing.py` (sending blocks, the undo snapshot, the beacon around a build), `live.py` (the live connection over mcpq), `rcon.py`, `geometry.py` (positions, commands, the world's rules), `spec.py` (box specs and command files), `builds.py` (parametric builds), `image.py` (pictures to blocks), `glb.py` and `glb_import.py` (builds to and from 3D models);
  - cubes and the world on disk: `cube.py` (the grid format and `cube`, `put`, `compare`), `region.py` (reading the world's region files), `survey.py`, `structure.py` (`.nbt` files), `saved.py`;
  - keeping track: `ledger.py` (the build list and undo), `worlds.py` (world versions), `status.py` (the beacon and bars), `stats.py` (logs and reports), `serverlog.py` (the copy of the server's log), `settings.py` (the limits), `common.py` (what all of them share);
  - the rest: quick phrases (`fast.py`), the phone page (`web.py`), outside actions (`actions.py`), whole-second timing (`cadence.py`), smooth noise for generators (`noise.py`) and `bridge play`'s checks (`play.py`).
- `app/tests/`: pure-Python tests, no server needed.
- `app/generators/`: `example.py`, a sample generator written as code, run as `python3 -m generators.example` (builders now write cubes of blocks instead, see `app/bridge/cube.py`).
- `app/builds/`: made as you build and gitignored: builders' grids (`<name>/<name>.grid.json`), saved `.nbt` files and each world's build list (`.worlds/`).
- `app/scripts/`: world backup, Apex deploy, the placement benchmark, the offline proof.
- `app/logs/`, `app/art/`, `app/.deps/`: logs and reports, pictures to reproduce, and the optional live-connection client (all gitignored).
