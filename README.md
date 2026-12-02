# Craft with Claude

> **Disclaimer:** This is an independent open source project built for educational purposes. It is not associated with, endorsed by or supported by Anthropic, Microsoft or Mojang. Claude is a trademark of Anthropic; Minecraft is a trademark of Mojang and Microsoft.

This POC was created with [Claude Code](https://claude.com/claude-code) to build in single and multiplayer Minecraft with... Claude Code.

It uses sub-agents, skills and tools based on real architects, builders, artists, set designers. You can easily add new agents and skills based on YouTube transcripts and any other information you add. Just say 'add agent for [PAINTER NAME] and let Claude do the work.

Notably this can be used by voice while on Xbox which is badass (IMHO).

You can run multiple agent builds simultaneously, and interact with everything in real-time.

Runs locally in Docker (included in this repo), and deploy to Apex if you would like.

Intended to run locally for security purposes. Then the "vanilla" world is deployed to Apex / similar host which Claude Code does not have access to by default.

## Startup

You have Claude Code and Minecraft locally, grab your local IP

```sh
cp .env.example .env        # set RCON_PASSWORD (any long random string) and BEDROCK_ADDRESS (your LAN IP)
docker compose up -d        # Paper 26.3 + Geyser + Floodgate; the first start takes a minute or two
python3 -m bridge cmd list  # check the bridge can talk to the server
docker compose restart      # first time only: applies the Bedrock settings to Geyser's new config
```

Now you can:

Join the world in your Minecraft client, then tell Claude what you want in plain English: "build a stone castle on that hill", "put a glowing arch in front of me". Claude places the blocks while you watch. Java and Bedrock players (phones, Xbox, tablets, consoles) can all join the same world.

The designer and builder agents are studies of real people's published work. Each one is written from publicly available sources, and every source is cited: see [Sources and citations](#sources-and-citations).

## How to use this in education

- **Architecture and design history.** Ask for a building in a named architect's manner, then read the design brief the agent wrote and compare it with the real building. Each agent's sourced research is in `docs/`.
- **Writing clear instructions.** Students describe a build in plain English, see what comes out, and revise. Vague requests give vague builds, which makes the value of precise language visible.
- **Geometry and measurement.** One block is one metre. Have students plan a build with coordinates, dimensions and volumes, then check their numbers against the result.
- **How AI agents work.** The agents and skills are short text files in `.claude/agents/` and `.claude/skills/`. Students can read one, change a rule, and see the build change. `docs/README.md` explains how they fit together.
- **Research and sourcing.** Add a new agent for an architect, artist or builder: gather sources, record what the person said or showed, and mark what is inferred. `docs/README.md` has the method.
- **Programming.** The bridge is plain Python with no dependencies and 100 tests. Students can add a new shape to `bridge/builds.py` and test it without a server.
- **Group projects.** Several students can join one world from Java, console or phone and build a shared site, each directing a different part.

For classroom use, check your school's policies on AI tools and on student accounts first: players need their own Minecraft accounts, and whoever runs Claude Code needs a Claude account.

## How it works

```mermaid
flowchart LR
    you["You<br/>(typing, or voice from your phone)"] --> claude["Claude Code"]
    claude -->|"python3 -m bridge"| bridge["bridge<br/>(RCON, localhost only)"]
    bridge --> server

    subgraph docker["Docker on your computer"]
        server["Paper server<br/>+ Geyser + Floodgate"]
    end

    java["Java Edition"] --> server
    bedrock["Bedrock<br/>phone / tablet / Windows"] --> server
    console["Xbox / console<br/>(joins via a friend account)"] --> server
```

What happens when you ask for something relative to yourself:

```mermaid
sequenceDiagram
    participant You
    participant Claude as Claude Code
    participant Bridge as bridge
    participant MC as Minecraft server
    You->>Claude: "Put a big glowing arch in front of me"
    Claude->>Bridge: build arch --distance 10
    Bridge->>MC: where is the player, which way are they facing?
    MC-->>Bridge: position + facing
    Note over Bridge: turn the shape to face the player,<br/>split it into /fill commands
    Bridge->>MC: fill ... glowstone (x21)
    Note over MC: blocks appear, with a beacon over them<br/>and a boss bar naming the request
    Claude-->>You: "Built a glowstone arch 10 blocks south of you."
```

## Getting started

What this assumes:

- You have [Claude Code](https://claude.com/claude-code) installed and signed in. It is what does the building.
- You have [Docker](https://www.docker.com/products/docker-desktop/) installed and running. The Minecraft server runs inside it.
- You have Python 3.10 or newer.
- You own Minecraft (Java or Bedrock) to join the world.

- Optionally to deploy to Apex you'll specify the username, password and ftps address in .env.

**This has only been tested on a Mac** (Apple silicon, Docker Desktop). It should work on Linux and Windows, but nobody has tried.

```sh
cp .env.example .env        # set RCON_PASSWORD (any long random string) and BEDROCK_ADDRESS (your LAN IP)
docker compose up -d        # Paper 26.3 + Geyser + Floodgate; the first start takes a minute or two
python3 -m bridge cmd list  # check the bridge can talk to the server
docker compose restart      # first time only: applies the Bedrock settings to Geyser's new config
```

Starting the server accepts the [Minecraft EULA](https://aka.ms/MinecraftEULA).

Then open Claude Code in this folder and ask for something. To do it by voice from your phone, run `/remote-control` in Claude Code and connect from the Claude app.

## Connecting

| Player                              | How to join                                                            |
| ----------------------------------- | ---------------------------------------------------------------------- |
| Java Edition 26.3                   | Add server `localhost` (add `:JAVA_PORT` if you changed it from 25565) |
| Bedrock on phone, tablet or Windows | Add server with your computer's LAN IP, port `19132`                   |
| Xbox and other consoles             | Through a friend account, see below                                    |

Bedrock players appear with a `.` in front of their name.

**iPhone/iPad:** if joining fails with error code "Terracotta", turn on **Settings → Privacy & Security → Local Network → Minecraft**.

**If your computer's LAN IP changes**, update `BEDROCK_ADDRESS` in `.env` and run `docker compose up -d` again. Reserving the IP in your router avoids this.

### Consoles (optional)

Consoles can't type in a server address. [MCXboxBroadcast](https://github.com/MCXboxBroadcast/Broadcaster) works around this: a spare Microsoft account shows the server as a joinable game to its Xbox friends.

1. Create a spare Microsoft account (adult birth date) and give it an Xbox profile at xbox.com.
2. Download `MCXboxBroadcastExtension.jar` (release 165 is the one tested) from the project's releases into `server/plugins/Geyser-Spigot/extensions/`, then `docker compose restart`.
3. Run `docker compose logs mc | grep -i "sign in"`, open the link it shows, enter the code and sign in **as the spare account**.
4. In `server/plugins/Geyser-Spigot/extensions/mcxboxbroadcast/config.yml` set `remote-address` to your LAN IP and `remote-port` to `19132`, then restart again.
5. On the console, add the spare account as a friend and join its game from the Friends tab.

The friend account is whichever one signs in with the code; nothing about it is stored in this repo. Production needs its own spare account, signed in once on the production server in the same way: one account can only show one server. Put the two names in `.env` as `DEV_GAMERTAG` and `APEX_GAMERTAG` so Claude and the deploy script can tell players which to add. To switch accounts, delete `server/plugins/Geyser-Spigot/extensions/mcxboxbroadcast/cache.json` and restart to get a new code.

## Watching a build

Everything Claude does shows up in the game, so you never need to look at the terminal. It uses only vanilla blocks and boss bars, so Java and Bedrock players see the same thing.

**A simple request** ("put a glowing arch in front of me"):

1. The moment your prompt arrives, before Claude has thought about it, a yellow boss bar reads **"Claude: <what you said>"** with a second bar under it that keeps changing ("Gallivanting...", "Noodling...", "Percolating...") so you can see it hasn't hung. Two hooks in `.claude/settings.json` do this and tidy up when Claude's turn ends.
2. A few seconds later the second bar says what Claude is doing ("claude: designing the arch...", with moving dots) and a beacon on a small iron base appears floating over the spot where the build will go. Its beam marks the place from any direction.
3. The blocks appear all at once when Claude has finished designing; the server places a whole build in well under a second. The beacon moves to sit just above the finished build.
4. The beam and the bar turn **green** and the bar reads "... - done". After about four seconds the beacon and the bar vanish, and only the build is left.

**A designed build** with several agents ("make Fallingwater in Grian's style with a background by Syd Mead"):

1. The yellow boss bar with your request appears straight away, and the beacon goes up over the site as soon as Claude knows where the build will be, before any blocks are placed.
2. Each agent gets its own bar under the main one, in its own colour, saying what it is doing right now: "scar: shaping the land", then "scar: planting trees". A bar disappears when its agent has finished.
3. The build grows in passes while the agents work, instead of landing at the end: first the rough shape of the land or the building, then roofs and water, then windows and detail, then planting and interiors. The main bar fills as each pass goes in.
4. The beacon stays over everything built so far, moving up and across as the build gets taller and wider.
5. At the end the beam and main bar turn green ("... - done"), then everything except the build is removed.

| You see                        | It means                                            |
| ------------------------------ | --------------------------------------------------- |
| Yellow beam and yellow bar     | Claude is working on your request                   |
| Extra coloured bars            | One per agent, with what it is doing                |
| Blocks appearing in stages     | A pass of the build has just been placed            |
| Green beam, bar ends in "done" | Finished; the beacon and bars go in a few seconds   |
| Red beam, bar ends in "failed" | Something went wrong; Claude says what in its reply |

Chat stays quiet: the bars never show block or command counts, and the server's "[Rcon: ...]" lines are turned off. The beacon only ever takes empty air and removes only its own blocks, so it never damages the world. Claude also answers in one short sentence, such as "Built a glowstone arch 10 blocks south of you."

When a request ends, the game also plays a short chime and prints one green line in chat with the answer ("Claude: Built a stone tower where you were looking"). If it failed, the sound is lower and the line is red and says why.

**Things you can say**

| Say                               | What happens                                                                    |
| --------------------------------- | ------------------------------------------------------------------------------- |
| "Build a round stone tower there" | It goes where your crosshair is: on the ground, hill or roof you are looking at |
| "Add a balcony to the tower"      | Claude finds the tower in its list of builds and adds to it in place            |
| "Another one, over there"         | The same build again, where you are looking                                     |
| "Undo that"                       | The last build is removed and what was there before comes back                  |

Every build is remembered by name with what it replaced (`python3 -m bridge list`), up to the last 30. Undo puts back blocks but not chest contents, and very large builds (over 400,000 changed blocks) have none: use `scripts/backup.sh` before those.

To see it without building anything real, run `python3 -m bridge demo`: it raises a small throwaway tower over 12 seconds. To slow a real build down so it rises layer by layer (for watching or recording), ask for it, or add `--pace SECONDS`.

## Designed builds

For more than a simple shape, name who should design and build it:

> "Make Fallingwater 10 blocks in front of me in Grian's build style, with a background designed by Syd Mead."

You don't have to name anyone: for any build that is more than a plain shape, Claude picks the builder whose style fits best. It surveys the ground, hands the job to the agents, and they build in passes so you can watch the build take shape (see "Watching a build"). There are 49 agents plus `world-check`, each with its own skills in `.claude/skills/` and its sourced research in `docs/`. [docs/README.md](docs/README.md) explains how they fit together, with diagrams, and how to add one from a YouTube channel.

| Kind                           | Agents                                                                                                             | What they do                                                                                                                                  |
| ------------------------------ | ------------------------------------------------------------------------------------------------------------------ | --------------------------------------------------------------------------------------------------------------------------------------------- |
| Builders (12)                  | `grian`, `pearl`, `scar`, `synn0`, `bdubs`, `sausage`, `rizzial`, `zaypixel`, `cortez`, `keralis`, `rage`, `zonex` | Minecraft YouTubers' styles. They write the blocks: houses, statues and creatures, landscapes, Japanese builds, cities, factories, megabases. |
| Architects (2)                 | `wright`, `gehry`                                                                                                  | Write the design brief for a building and review the result.                                                                                  |
| Look designers (2)             | `mead`, `mcquarrie`                                                                                                | Write the look brief for a place, vehicle or scene.                                                                                           |
| Face and character artists (2) | `raven`, `trixie`                                                                                                  | Drag makeup artists' styles (Raven, Trixie Mattel). Write the look brief for a face, figure or character, such as a statue.                   |
| Painters (2)                   | `monet`, `banksy`                                                                                                  | Write the look brief for a mural, facade, garden or scene in a painter's manner.                                                              |
| `world-check`                  |                                                                                                                    | Holds every build to this world's rules in `WORLD_CONFIG.md`.                                                                                 |

Agents use whichever model is selected in Claude Code; the simple, fast jobs (`world-check`, short briefs and small box specs) run on Haiku. The architect and the look designer know nothing about Minecraft; the builders know nothing about this world; `world-check` knows only the world. For small things, like a single vehicle, a builder writes a short box spec (`python3 -m bridge spec file.json --at X Y Z`). For a whole building or landscape, builders write each build as a small seeded Python generator in `builds/<name>/`. `builds/` is gitignored: the repo holds the tools, not the builds. A finished build is saved with `python3 -m bridge export <name> X1 Y1 Z1 X2 Y2 Z2` as a vanilla structure file, `builds/<name>.nbt`, and `python3 -m bridge place <name> X Y Z` puts it back. No plugin or mod is needed, and it leaves ordinary blocks.

### More agents, as plugins

The 21 agents above are always loaded. Another 27 are optional, so they cost nothing until you want them. Add this repo as a plugin source once, then install any of the five:

```
/plugin marketplace add nathanverrill/craft-with-claude
/plugin install architects@craft-with-claude
```

| Plugin               | Agents                                                                                                                                                                                                                                   |
| -------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `architects` (15)    | `aalto`, `ando`, `bawa`, `brunelleschi`, `corbusier`, `gaudi`, `hadid`, `kahn`, `kuma`, `mies`, `niemeyer`, `palladio`, `sinan`, `tange`, `wren`                                                                                         |
| `film-design` (4)    | `carter`, `cole`, `vermette`, `fraser`: production design, invented worlds, light                                                                                                                                                        |
| `makeup-artists` (1) | `kimchi` (Kim Chi)                                                                                                                                                                                                                       |
| `painters` (2)       | `lichtenstein`, `mondrian`                                                                                                                                                                                                               |
| `formula-1` (5)      | `f1` checks a scene against the 2026 rules; `rwanda`, `mclaren`, `williams` and `partners` write the look brief for the proposed Rwanda circuit, a team's car, garage and sponsors, or a display of the organizations Anthropic supports |

Inside the repo you can use `/plugin marketplace add ./` to install from your own copy. A plugin's agents are named with the plugin in front, such as `architects:hadid`; asking for "Zaha Hadid" by name still works.

These agents are studies of published work, methods and facts. They are not affiliated with or endorsed by the people, teams or organizations they are named after. The Formula 1 agents carry 2026 season facts, which change.

## Dev and production

```mermaid
flowchart LR
    subgraph dev["Your computer (dev)"]
        build["Build with Claude<br/>and any build tools you like"] --> world["World files<br/>server/world*"]
    end
    world -->|"/deploy<br/>dry run, confirm, upload"| apex["Apex MC Hosting (production)<br/>Paper + Geyser + Floodgate"]
    apex --> players["Java and Bedrock players"]
```

Only world files are deployed, so anything you build with ends up as ordinary blocks. `/deploy` in Claude Code shows what would change and asks before uploading; the script also downloads a backup of the remote world first, and ends by naming the Xbox account console players add to join production (`APEX_GAMERTAG` in `.env`). The broadcast sign-in is not deployed, so dev and production keep their own accounts.

Each deploy is a numbered release. The world is uploaded to Apex as its own folder (`world-v1`, `world-v2`, ...), so the live world keeps running, and the same number is tagged and released on GitHub with a list of what the world holds. To make a release live, put its folder name in the World field of the Apex panel and restart; to roll back, put the previous name there. World files are never attached to a GitHub release.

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
python3 -m bridge survey --distance 10 --name site    # read the terrain ahead into out/
python3 -m bridge run out/build.txt                   # run a generated build
python3 -m bridge run out/build.txt --pace 60         # same, rising layer by layer over a minute
python3 -m bridge export house 0 60 0 30 90 30        # save a box as builds/house.nbt
python3 -m bridge place house 100 64 100              # place it again
scripts/backup.sh                                     # archive the world to backups/
scripts/deploy.sh --dry-run                           # preview an Apex deploy
scripts/deploy.sh --as runway-v1                      # upload as a separate world; load it from the Apex panel's World field
docker compose down                                   # stop the server
python3 -m pytest                                     # run the tests (needs: pip install pytest)
```

## Layout

About 2,300 lines of Python and shell in `bridge/` and `scripts/`, standard library only.

- `docker-compose.yml`: the server. Its data lives in `server/` (gitignored).
- `patches/geyser.json`: the Geyser settings Bedrock needs when running in Docker.
- `bridge/`: RCON client, geometry, parametric builds, the terrain survey (it reads the world's region files), the build status beacon and bars, the list of builds with undo, and structure export/place.
- `tests/`: pure-Python tests, no server needed.
- `generators/`: `example.py`, the template for a build's generator.
- `builds/`: your own builds, generators and saved `.nbt` files (gitignored).
- `WORLD_CONFIG.md`: this world's rules, applied to every designed build.
- `scripts/`: world backup and Apex deploy.
- `CLAUDE.md`, `.claude/`: instructions, permissions, the two status hooks, the `/deploy` command, and the designer and builder agents with their skills.
- `docs/`: how the agents and skills work ([docs/README.md](docs/README.md)) and the research behind each agent.

## Security

- **No secrets in the repo.** Passwords and host details live in `.env`; world data, plugin keys and sign-in tokens live in `server/`. Both are gitignored.
- **RCON is the admin door, and it only opens on your own computer.** It is bound to `127.0.0.1` and protected by `RCON_PASSWORD`. Never forward that port.
- **The game ports are open to your local network only.** Nothing is reachable from the internet unless you forward ports on your router. Don't, unless you mean to host publicly.
- **Accounts are checked.** Java players are verified by Mojang and Bedrock players by Xbox Live.
- **No third-party Python packages.**
- **The bridge checks what it puts into a server command.** Positions must be whole numbers, blocks must be block ids and player names must be plain names. Text for the boss bars and chat is sent as a JSON string. A generated build file may contain only plain `fill` and `setblock` commands. The exception is `bridge cmd`, which runs any server command it is given with operator rights.
- **Two commands run without a permission prompt:** `python3 -m bridge` and `python3 -m builds` (the generators Claude writes in `builds/`). Generators are ordinary Python and run with your user's rights. Remove the second line from `.claude/settings.json` to be asked each time.
- **The status hooks stay local.** They pass the text of each prompt to the bridge, which shows it on a boss bar in your own server.
- **Deploys are encrypted only.** `scripts/deploy.sh` accepts `APEX_PROTO=sftp` or `ftps` and refuses plain `ftp`. It reads only the `APEX_*` lines of `.env` and never runs the file as shell.
- **Deploys are never automatic.** Claude Code must ask before running the deploy script.
- **Downloads are pinned.** The server image, the Paper build and the Geyser/Floodgate plugins are fixed to exact versions in `docker-compose.yml`, so a start never pulls in something new on its own. Update them deliberately, together.

## Sources and citations

Every agent is written from publicly available material: videos, interviews, essays, books, official sites and published regulations. Each agent has a research file that records what the person said or showed, with citations, and marks where something is inferred rather than stated. The skills are distilled from those files, so any rule an agent follows can be traced back to its source and corrected.

**Builders**

| Agent      | Studied from             | Research and citations                                 | Sources                                      |
| ---------- | ------------------------ | ------------------------------------------------------ | -------------------------------------------- |
| `bdubs`    | BdoubleO100              | [docs/builders/bdubs.md](docs/builders/bdubs.md)       | YouTube videos, cited by video id and minute |
| `cortez`   | Cortezerino              | [docs/builders/cortez.md](docs/builders/cortez.md)     | YouTube videos, cited by video id and minute |
| `grian`    | Grian                    | [docs/builders/grian.md](docs/builders/grian.md)       | YouTube videos, cited by video id and minute |
| `keralis`  | Keralis                  | [docs/builders/keralis.md](docs/builders/keralis.md)   | YouTube videos, cited by video id and minute |
| `pearl`    | PearlescentMoon          | [docs/builders/pearl.md](docs/builders/pearl.md)       | YouTube videos, cited by video id and minute |
| `rage`     | RagePlaysGames           | [docs/builders/rage.md](docs/builders/rage.md)         | YouTube videos, cited by video id and minute |
| `rizzial`  | Rizzial                  | [docs/builders/rizzial.md](docs/builders/rizzial.md)   | YouTube videos, cited by video id and minute |
| `sausage`  | Mythical Sausage         | [docs/builders/sausage.md](docs/builders/sausage.md)   | YouTube videos, cited by video id and minute |
| `scar`     | Scar (Goodtimeswithscar) | [docs/builders/scar.md](docs/builders/scar.md)         | YouTube videos, cited by video id and minute |
| `synn0`    | synn0                    | [docs/builders/synn0.md](docs/builders/synn0.md)       | YouTube videos, cited by video id and minute |
| `zaypixel` | Zaypixel                 | [docs/builders/zaypixel.md](docs/builders/zaypixel.md) | YouTube videos, cited by video id and minute |
| `zonex`    | zOnex EN                 | [docs/builders/zonex.md](docs/builders/zonex.md)       | YouTube videos, cited by video id and minute |

**Architects**

| Agent          | Studied from             | Research and citations                                             | Sources           |
| -------------- | ------------------------ | ------------------------------------------------------------------ | ----------------- |
| `aalto`        | Alvar Aalto              | [docs/architects/aalto.md](docs/architects/aalto.md)               | 9 linked sources  |
| `ando`         | Tadao Ando               | [docs/architects/ando.md](docs/architects/ando.md)                 | 7 linked sources  |
| `bawa`         | Geoffrey Bawa            | [docs/architects/bawa.md](docs/architects/bawa.md)                 | 13 linked sources |
| `brunelleschi` | Filippo Brunelleschi     | [docs/architects/brunelleschi.md](docs/architects/brunelleschi.md) | 10 linked sources |
| `corbusier`    | Le Corbusier             | [docs/architects/corbusier.md](docs/architects/corbusier.md)       | 9 linked sources  |
| `gaudi`        | Antoni Gaudí             | [docs/architects/gaudi.md](docs/architects/gaudi.md)               | 10 linked sources |
| `gehry`        | Frank Gehry              | [docs/architects/gehry.md](docs/architects/gehry.md)               | 9 linked sources  |
| `hadid`        | Zaha Hadid               | [docs/architects/hadid.md](docs/architects/hadid.md)               | 11 linked sources |
| `kahn`         | Louis Kahn               | [docs/architects/kahn.md](docs/architects/kahn.md)                 | 7 linked sources  |
| `kuma`         | Kengo Kuma               | [docs/architects/kuma.md](docs/architects/kuma.md)                 | 16 linked sources |
| `mies`         | Ludwig Mies van der Rohe | [docs/architects/mies.md](docs/architects/mies.md)                 | 8 linked sources  |
| `niemeyer`     | Oscar Niemeyer           | [docs/architects/niemeyer.md](docs/architects/niemeyer.md)         | 9 linked sources  |
| `palladio`     | Andrea Palladio          | [docs/architects/palladio.md](docs/architects/palladio.md)         | 9 linked sources  |
| `sinan`        | Mimar Sinan              | [docs/architects/sinan.md](docs/architects/sinan.md)               | 14 linked sources |
| `tange`        | Kenzo Tange              | [docs/architects/tange.md](docs/architects/tange.md)               | 11 linked sources |
| `wren`         | Christopher Wren         | [docs/architects/wren.md](docs/architects/wren.md)                 | 13 linked sources |
| `wright`       | Frank Lloyd Wright       | [docs/architects/wright.md](docs/architects/wright.md)             | 7 linked sources  |

**Look designers, artists and Formula 1**

| Agent          | Studied from                                             | Research and citations                                           | Sources           |
| -------------- | -------------------------------------------------------- | ---------------------------------------------------------------- | ----------------- |
| `banksy`       | Banksy                                                   | [docs/designers/banksy.md](docs/designers/banksy.md)             | 47 linked sources |
| `carter`       | Rick Carter                                              | [docs/designers/carter.md](docs/designers/carter.md)             | 14 linked sources |
| `cole`         | Dylan Cole                                               | [docs/designers/cole.md](docs/designers/cole.md)                 | 15 linked sources |
| `f1`           | Formula 1                                                | [docs/designers/f1.md](docs/designers/f1.md)                     | 28 linked sources |
| `fraser`       | Greig Fraser                                             | [docs/designers/fraser.md](docs/designers/fraser.md)             | 12 linked sources |
| `kimchi`       | Kim Chi                                                  | [docs/designers/kimchi.md](docs/designers/kimchi.md)             | 16 linked sources |
| `lichtenstein` | Roy Lichtenstein                                         | [docs/designers/lichtenstein.md](docs/designers/lichtenstein.md) | 43 linked sources |
| `mclaren`      | McLaren Formula 1 team                                   | [docs/designers/mclaren.md](docs/designers/mclaren.md)           | 20 linked sources |
| `mcquarrie`    | Ralph McQuarrie                                          | [docs/designers/mcquarrie.md](docs/designers/mcquarrie.md)       | 11 linked sources |
| `mead`         | Syd Mead                                                 | [docs/designers/mead.md](docs/designers/mead.md)                 | 14 linked sources |
| `mondrian`     | Piet Mondrian                                            | [docs/designers/mondrian.md](docs/designers/mondrian.md)         | 41 linked sources |
| `monet`        | Claude Monet                                             | [docs/designers/monet.md](docs/designers/monet.md)               | 43 linked sources |
| `partners`     | Organizations Anthropic sponsors, funds or partners with | [docs/designers/partners.md](docs/designers/partners.md)         | 34 linked sources |
| `raven`        | Raven                                                    | [docs/designers/raven.md](docs/designers/raven.md)               | 19 linked sources |
| `rwanda`       | The Rwanda circuit (African Grand Prix, Bugesera)        | [docs/designers/rwanda.md](docs/designers/rwanda.md)             | 70 linked sources |
| `trixie`       | Trixie Mattel                                            | [docs/designers/trixie.md](docs/designers/trixie.md)             | 20 linked sources |
| `vermette`     | Patrice Vermette                                         | [docs/designers/vermette.md](docs/designers/vermette.md)         | 10 linked sources |
| `williams`     | Williams (Formula 1 team)                                | [docs/designers/williams.md](docs/designers/williams.md)         | 25 linked sources |

If you are a person or organization named here and want something corrected or removed, open an issue.

## License

[MIT](LICENSE). Use it however you like; keep the copyright notice so the credit stays with it.
