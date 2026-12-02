# Reference

Claude Code runs all of this for you. This page is for doing it by hand or for reading the code.

## Setting up by hand

Needs Docker, Python 3.10 or newer, and Minecraft.

```sh
(cd app && python3 -m bridge setup)              # makes app/.env: a generated RCON password and this computer's LAN address
docker compose --project-directory app up -d     # Paper 26.3 + Geyser + Floodgate; the first start takes a minute or two
docker compose --project-directory app restart   # first time only: applies the Bedrock settings to Geyser's new config
cd app && python3 -m bridge cmd list             # check the bridge can talk to the server
```

The only setting is `MC_PLAYER` in `app/.env`, your in-game name for "me". Left blank, it is set to the first player who joins alone. Setup fills in the RCON password and the LAN address; ports have defaults that can be changed there. The Apex login, used only for deploying, is in its own file, `app/deploy.env`.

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
python3 -m bridge run app/out/build.txt                   # run a generated build
python3 -m bridge run app/out/build.txt --pace 60         # same, rising layer by layer over a minute
python3 -m bridge export house 0 60 0 30 90 30        # save a box as app/builds/house.nbt
python3 -m bridge place house 100 64 100              # place it again
app/scripts/backup.sh                                 # archive the world to app/backups/
docker compose --project-directory app down          # stop the server
(cd app && python3 -m pytest)                         # run the tests (needs: pip install pytest)
```


## What is in `app/`

About 2,300 lines of Python and shell in `app/bridge/` and `app/scripts/`, standard library only.

- `app/docker-compose.yml`: the server. Its data lives in `app/server/` (gitignored).
- `app/patches/`: settings applied when the server starts: `geyser.json` (what Bedrock needs when running in Docker) and `bstats.json` (turns off server usage statistics).
- `app/bridge/`: RCON client, geometry, parametric builds, the terrain survey (it reads the world's region files), the build status beacon and bars, the list of builds with undo, and structure export/place.
- `app/tests/`: pure-Python tests, no server needed.
- `app/generators/`: `example.py`, the template for a build's generator.
- `app/builds/`: your own builds, generators and saved `.nbt` files (gitignored).
- `app/scripts/`: world backup and Apex deploy.
