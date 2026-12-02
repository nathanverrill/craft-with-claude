# Reference

Claude Code runs all of this for you. This page is for doing it by hand or for reading the code.

## Setting up by hand

Needs Docker, Python 3.10 or newer, and Minecraft.

```sh
(cd app && python3 -m bridge setup)              # makes app/.env: a generated RCON password and this computer's LAN address
(cd app && python3 -m bridge setup --live)       # optional: the live-connection client (mcpq) into app/.deps, about 25 times faster placing
docker compose --project-directory app up -d     # Paper 26.3 + Geyser + Floodgate; the first start takes a minute or two
docker compose --project-directory app restart   # first time only: applies the Bedrock settings to Geyser's new config
cd app && python3 -m bridge cmd list             # check the bridge can talk to the server
```

The settings you might change are `MC_PLAYER` in `app/.env`, your in-game name for "me", and `LEVEL`, the active world (changed for you by `bridge world`). Left blank, it is set to the first player who joins alone. Setup fills in the RCON password and the LAN address; ports have defaults that can be changed there. The Apex login, used only for deploying, is in its own file, `app/deploy.env`.

Inside Claude Code, `python3 -m bridge` works from the repo root, because `.claude/settings.json` puts `app/` on `PYTHONPATH`. In a terminal, run it from `app/` or set `PYTHONPATH=app`. Wherever it starts, the bridge works inside `app/`; a file you pass it is found from where you ran the command.

## Commands

```sh
python3 -m bridge builds                              # list parametric builds
python3 -m bridge build eiffel height=120 --distance 20
python3 -m bridge pose                                # where am I, and what am I looking at?
python3 -m bridge cmd "time set day"                  # any server command; @me is you
python3 -m bridge go castle                           # teleport to something you built
python3 -m bridge spec house.json --distance 10       # build a list of boxes, with a status beacon
python3 -m bridge spec - --distance 10 <<< "0 0 0 4 3 4 oak_planks hollow"  # the same from stdin, one box per line
python3 -m bridge spec - --look <<< "cyl 0 0 0 4 12 stone_bricks hollow"   # a round tower where you are looking
python3 -m bridge list                                # what has been built, newest last
python3 -m bridge undo                                # put back what the last build replaced
python3 -m bridge again tower --look                  # build it once more somewhere else
python3 -m bridge spec - --on tower <<< "dome 0 12 0 4 glass hollow"       # add to an earlier build
python3 -m bridge demo                                # watch the status beacon and boss bar work
python3 -m bridge spec car.json --at 90 80 60 --facing north  # same, at an exact spot
python3 -m bridge status start "Build a castle"       # bar naming the request (beacon goes to the build's site); then:
python3 -m bridge status agent scar "shaping the land"  # one bar per agent; `status done` ends it
python3 -m bridge survey --distance 10 --name site    # read the terrain ahead into app/out/
python3 -m bridge survey --at 6 85 48 --facing south --width 80 --depth 64 --name site  # or from an exact spot
python3 -m bridge run app/out/build.txt                   # run a generated build
python3 -m bridge run app/out/build.txt --pace 60         # same, rising layer by layer over a minute (BRIDGE_GROW=0: all at once)
python3 -m bridge cube --at 6 70 13 --facing south --size 20 12 20 --name hut   # what a cube holds now, as app/out/hut.grid.json
python3 -m bridge put app/builds/hut/hut.grid.json --at 6 70 13 --facing south  # place a cube of blocks (.grid.json or .nbt)
python3 -m bridge blocks oak stairs south             # find block codes in the central list (app/bridge/blocks.json)
(cd app && python3 scripts/make_blocks.py)           # after a Minecraft update: add new blocks to the list, keeping every code
python3 -m bridge mural app/art/water-lilies.jpg --width 128   # reproduce a picture in blocks (--preview-only to check first)
python3 -m bridge export house 0 60 0 30 90 30        # save a box as app/builds/house.nbt
python3 -m bridge place house 100 64 100              # place it again
python3 -m bridge world                               # the active world, the others, the archives
python3 -m bridge world new v3                        # switch to a fresh world-v3 (restarts the server)
python3 -m bridge world load v2                       # switch back
python3 -m bridge world save                          # archive the active world and its build list
python3 -m bridge report --days 7 --json              # report from app/logs/: requests, time, tokens, builds
app/scripts/backup.sh                                 # archive the active world to app/backups/
app/scripts/bench_placement.py                        # time placing one build over RCON and over mcpq
docker compose --project-directory app down          # stop the server
(cd app && python3 -m pytest)                         # run the tests (needs: pip install pytest)
```


## What is in `app/`

About 4,500 lines of Python and shell in `app/bridge/`, `app/generators/` and `app/scripts/`. The bridge uses only the standard library; the live-connection client is optional.

- `app/docker-compose.yml`: the server, with the Geyser, Floodgate and mcpq plugins pinned. Each world version is a folder in `app/server/` (gitignored), chosen by `LEVEL`.
- `app/patches/`: settings applied when the server starts: `geyser.json` (what Bedrock needs when running in Docker), `bstats.json` (turns off server usage statistics) and `mcpq.json` (lets the bridge reach the live connection from outside the container).
- `app/bridge/`: RCON client, live placement over mcpq (`live.py`), geometry, parametric builds, the terrain survey (it reads the world's region files), the build status beacon and bars, the list of builds with undo, world versions (`worlds.py`), pictures to blocks (`image.py`), logs and reports (`stats.py`), and structure export/place.
- `app/tests/`: pure-Python tests, no server needed.
- `app/generators/`: `example.py`, a sample generator written as code (builders now write cubes of blocks instead, see `app/bridge/cube.py`).
- `app/builds/`: your own builds, generators, saved `.nbt` files and each world's build list (gitignored).
- `app/scripts/`: world backup, Apex deploy and the placement benchmark.
- `app/logs/`, `app/art/`, `app/.deps/`: logs and reports, pictures to reproduce, and the optional live-connection client (all gitignored).
