# Craft with Claude

![Fallingwater at dusk over its falls, with Claude's status bar and beacon showing a new request in the game](docs/images/header.jpg)

> Not affiliated with, endorsed by or supported by Anthropic, Microsoft or Mojang.

This POC was created with [Claude Code](https://claude.com/claude-code) to build in single and multiplayer Minecraft with... Claude Code.

It uses sub-agents, skills and tools based on real architects, builders, artists, set designers. You can easily add new agents and skills based on YouTube transcripts and any other information you add. Just say 'add agent for [PAINTER NAME] and let Claude do the work.

Notably this can be used by voice while on Xbox which is badass (IMHO).

You can run multiple agent builds simultaneously, and interact with everything in real-time.

Runs locally in Docker (included in this repo), and deploy to Apex if you would like.

Intended to run locally for security purposes. Then the "vanilla" world is deployed to Apex / similar host which Claude Code does not have access to by default.

## Start

You need three things: [Claude Code](https://claude.com/claude-code), [Docker](https://www.docker.com/products/docker-desktop/) running, and Minecraft (Java or Bedrock).

Open Claude Code in this folder and say:

> What do I need to do?

Claude checks your computer, sets up and starts the Minecraft server, and tells you how to join. There is nothing to configure by hand. After that, you talk and it builds. To do it by voice from your phone, run `/remote-control` in Claude Code and connect from the Claude app.

Starting the server accepts the [Minecraft EULA](https://aka.ms/MinecraftEULA). This has only been tested on a Mac (Apple silicon, Docker Desktop). To set it up by hand, see [docs/reference.md](docs/reference.md).

Now you can:

Join the world in your Minecraft client, point somewhere and say (or type) what you want in Claude Code / Claude App.

> "Sheep."

That's easy, have more fun:

> "Make them giant."

Then...

> "Set them on fire."

Then...

> "Blow them up."

Then ask for something it has to make:

> "Make a giant Water Lilies painting right there."

It picks the best-known Water Lilies, finds a public-domain picture of it and lays it out in blocks where your crosshair is, as big as the world's height allows.

Then the big one:

> "Build Fallingwater on a river that looks like Monet painted it. Have Trixie Mattel decorate the inside, and hang paintings by famous artists on the walls. Put a fenced farm around it with rainbow sheep."

Then watch it happen. Frank Lloyd Wright's agent writes the brief for the house. Monet's directs the water, the lilies and the light. A builder who works in a Minecraft YouTuber's style raises it block by block in front of you. Trixie Mattel's does the interior, in pink, and the painters fill the walls. Each one has its own bar on your screen saying what it is doing.

It does small things just as happily: "put a round stone tower on that hill", "make it night", "undo that". Name an artwork and you get that painting, in blocks; say "make it look like Monet" and you get his style instead. Java and Bedrock players (phones, Xbox, tablets, consoles) can all join the same world.

The designer and builder agents are studies of real people's published work. Each one is written from publicly available sources, and every source is cited: see [Sources and citations](#sources-and-citations).

## How it works

```mermaid
flowchart LR
    you["You<br/>(typing, or voice from your phone)"] --> claude["Claude Code"]
    claude -->|"python3 -m bridge"| bridge["bridge<br/>(RCON and a live connection,<br/>localhost only)"]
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
    You->>Claude: "Build an Eiffel Tower in front of me"
    Claude->>Bridge: build eiffel --distance 20
    Bridge->>MC: where is the player, which way are they facing?
    MC-->>Bridge: position + facing
    Note over Bridge: turn the shape to face the player,<br/>group its blocks by type
    Bridge->>MC: one call per block type, layer by layer
    Note over MC: the tower rises from the ground up, with a beacon<br/>over it and a boss bar naming the request
    Claude-->>You: "Built a 120-block Eiffel Tower 20 blocks south of you."
```

## Connecting

| Player                              | How to join                                                           |
| ----------------------------------- | --------------------------------------------------------------------- |
| Java Edition 26.3                   | Add server `dev.craftwithclaude.com` (it points to your own computer) |
| Bedrock on phone, tablet or Windows | Add server with the address in `app/JOIN.txt`, port `19132`           |
| Xbox and other consoles             | Through a friend account, see below                                   |

Bedrock players appear with a `.` in front of their name.

**iPhone/iPad:** if joining fails with error code "Terracotta", turn on **Settings → Privacy & Security → Local Network → Minecraft**.

**If your computer's address changes**, ask Claude to restart the server: it finds the new address and updates `app/JOIN.txt`. Reserving the address in your router avoids this.

### Consoles (optional)

Consoles can't type in a server address. [MCXboxBroadcast](https://github.com/MCXboxBroadcast/Broadcaster) works around this: a spare Microsoft account shows the server as a joinable game to its Xbox friends.

1. Create a spare Microsoft account (adult birth date) and give it an Xbox profile at xbox.com.
2. Download `MCXboxBroadcastExtension.jar` (release 165 is the one tested) from the project's releases into `app/server/plugins/Geyser-Spigot/extensions/`, then ask Claude to restart the server.
3. Ask Claude for the sign-in link from the server log, open the link it shows, enter the code and sign in **as the spare account**.
4. In `app/server/plugins/Geyser-Spigot/extensions/mcxboxbroadcast/config.yml` set `remote-address` to your LAN IP and `remote-port` to `19132`, then restart again.
5. On the console, add the spare account as a friend and join its game from the Friends tab.

The friend account is whichever one signs in with the code; nothing about it is stored in this repo. Production needs its own spare account, signed in once on the production server in the same way: one account can only show one server. Put the two names in `app/.env` as `DEV_GAMERTAG` and `APEX_GAMERTAG` so Claude and the deploy script can tell players which to add. To switch accounts, delete `app/server/plugins/Geyser-Spigot/extensions/mcxboxbroadcast/cache.json` and restart to get a new code.

## Watching a build

Everything Claude does shows up in the game, so you never need to look at the terminal. It uses only vanilla blocks and boss bars, so Java and Bedrock players see the same thing.

**A simple request** ("put a round stone tower on that hill"):

1. The moment a prompt about the game arrives, before Claude has thought about it, a yellow boss bar reads **"Claude: <what you said>"** with a second bar under it that keeps changing ("Gallivanting...", "Noodling...", "Phoebeing...") so you can see it hasn't hung, and a beacon appears over the spot you're looking at, underground too. Two hooks in `.claude/settings.json` do this and tidy up when Claude's turn ends. Prompts about the project itself ("commit that", "update the README") don't show in the game.
2. A few seconds later the second bar says what Claude is doing ("claude: designing the tower...", with moving dots) and the beacon, on a small iron base, moves to float over the spot where the build will go. Its beam marks the place from any direction.
3. When Claude has finished designing, the build rises from the ground up in a few seconds. The beacon moves to sit just above the finished build.
4. The beam and the bar turn **green** and the bar reads "... - done". After about four seconds the beacon and the bar vanish, and only the build is left.

**A designed build** with several agents ("build Fallingwater on a lake that looks like Monet's water lilies"):

1. The yellow boss bar with your request appears straight away, and the beacon goes up over the site as soon as Claude knows where the build will be, before any blocks are placed.
2. Each agent gets its own bar under the main one, in its own colour, saying what it is doing right now: "scar: shaping the land", then "scar: planting trees". A bar disappears when its agent has finished.
3. The build grows in passes while the agents work, instead of landing at the end: first the land or the building's shape, then roofs and water, then windows and detail, then planting and interiors. Each pass rises layer by layer.
4. The beacon stays over everything built so far, moving up and across as the build gets taller and wider.
5. At the end the beam and main bar turn green ("... - done"), then everything except the build is removed.

| You see                        | It means                                            |
| ------------------------------ | --------------------------------------------------- |
| Yellow beam and yellow bar     | Claude is working on your request                   |
| Extra coloured bars            | One per agent, with what it is doing                |
| Blocks appearing in stages     | A pass of the build has just been placed            |
| Green beam, bar ends in "done" | Finished; the beacon and bars go in a few seconds   |
| Red beam, bar ends in "failed" | Something went wrong; Claude says what in its reply |

Chat stays quiet: the bars never show block or command counts, and the server's "[Rcon: ...]" lines are turned off. The beacon only ever takes empty air and removes only its own blocks, so it never damages the world. If you're standing where a build puts solid blocks, you're lifted up to stand on top of it instead of being built in. Claude also answers in one short sentence, such as "Built a glowstone arch 10 blocks south of you."

When a request ends, the game also plays a short chime and prints one green line in chat with the answer ("Claude: Built a stone tower where you were looking"). If it failed, the sound is lower and the line is red and says why.

**Things you can say**

| Say                               | What happens                                                                    |
| --------------------------------- | ------------------------------------------------------------------------------- |
| "Build a round stone tower there" | It goes where your crosshair is: on the ground, hill or roof you are looking at |
| "Add a balcony to the tower"      | Claude finds the tower in its list of builds and adds to it in place            |
| "Another one, over there"         | The same build again, where you are looking                                     |
| "Undo that"                       | The last build is removed and what was there before comes back                  |
| "Start a fresh world"             | The server switches to a new world with new terrain; the old one is kept        |

Some phrases skip the thinking and happen the moment you say them: "a bunch of sheep here", "set them on fire", "make them giant", "make one rainbow", "lightning", "turn the spiders into pigs", "make it night", "make it rain", "go faster", "make me tiny", "undo". The list is in `app/bridge/fast.py`.

Every build is remembered by name with what it replaced (ask "what have you built?"), up to the last 30. Undo puts back blocks but not chest contents, and very large builds (over 400,000 changed blocks) have none: use `app/scripts/backup.sh` before those.

To see it without building anything real, ask for "the demo": it raises a small throwaway tower over 12 seconds. To slow a real build down further (for watching or recording), ask for it, or add `--pace SECONDS`.

## Designed builds

For more than a simple shape, name who should design and build it, in any combination:

> "Build Fallingwater on a lake that looks like Monet's water lilies. Have Trixie Mattel decorate the inside, and hang paintings by famous artists on the walls."

You don't have to name anyone: for any build that is more than a plain shape, Claude picks the builder whose style fits best. It surveys the ground, hands the job to the agents, and they build in passes so you can watch the build take shape (see "Watching a build"). There are 50 agents plus two reviewers, `anatomy` and `world-check`, each with its own skills in `.claude/skills/` and its sourced research in `docs/`. [docs/README.md](docs/README.md) explains how they fit together, with diagrams, and how to add one from a YouTube channel.

| Kind                           | Agents                                                                                                             | What they do                                                                                                                                  |
| ------------------------------ | ------------------------------------------------------------------------------------------------------------------ | --------------------------------------------------------------------------------------------------------------------------------------------- |
| Builders (12)                  | `grian`, `pearl`, `scar`, `synn0`, `bdubs`, `sausage`, `rizzial`, `zaypixel`, `cortez`, `keralis`, `rage`, `zonex` | Minecraft YouTubers' styles. They write the blocks: houses, statues and creatures, landscapes, Japanese builds, cities, factories, megabases. |
| Architects (2)                 | `wright`, `gehry`                                                                                                  | Write the design brief for a building and review the result.                                                                                  |
| Look designers (2)             | `mead`, `mcquarrie`                                                                                                | Write the look brief for a place, vehicle or scene.                                                                                           |
| Face and character artists (2) | `raven`, `trixie`                                                                                                  | Drag makeup artists' styles (Raven, Trixie Mattel). Write the look brief for a face, figure or character, such as a statue.                   |
| Painters (2)                   | `monet`, `banksy`                                                                                                  | Write the look brief for a mural, facade, garden or scene in a painter's manner.                                                              |
| `anatomy`                      |                                                                                                                    | Checks a statue or figure of a person: proportions, pose, balance, joint angles, left and right. Fixes come as numbers.                       |
| `world-check`                  |                                                                                                                    | Holds every build to this world's rules in `WORLD_CONFIG.md`.                                                                                 |

Agents use whichever model is selected in Claude Code; the simple, fast jobs (`world-check`, short briefs and small box specs) run on Haiku, and each agent's file sets how much it thinks before acting (`effort:`). For most builds there is one handoff: the builder loads the designer's style rules itself, so a Monet pond goes straight to `scar` with Monet's rules in hand. A build is a cube of blocks: the builder gets its cube and what's in it now, writes the blocks it should hold, and the bridge puts them in the world. The architect and the look designer know nothing about Minecraft; the builders know nothing about this world; `world-check` knows only the world. For small things, like a single vehicle, a builder writes a short box spec (`python3 -m bridge spec file.json --at X Y Z`). For a whole building or landscape, builders write each cube of blocks as a grid file in `app/builds/<name>/`, placed with `python3 -m bridge put`. `app/builds/` is gitignored: the repo holds the tools, not the builds. A finished build is saved with `python3 -m bridge export <name> X1 Y1 Z1 X2 Y2 Z2` as a vanilla structure file, `app/builds/<name>.nbt`, and `python3 -m bridge place <name> X Y Z` puts it back. No plugin or mod is needed, and it leaves ordinary blocks.

### More agents, as plugins

The 22 agents above are always loaded. Another 28 are optional, so they cost nothing until you want them. Add this repo as a plugin source once, then install any of the five:

```
/plugin marketplace add nathanverrill/craft-with-claude
/plugin install architects@craft-with-claude
```

| Plugin               | Agents                                                                                                                                                                                                                                   |
| -------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `architects` (15)    | `aalto`, `ando`, `bawa`, `brunelleschi`, `corbusier`, `gaudi`, `hadid`, `kahn`, `kuma`, `mies`, `niemeyer`, `palladio`, `sinan`, `tange`, `wren`                                                                                         |
| `film-design` (4)    | `carter`, `cole`, `vermette`, `fraser`: production design, invented worlds, light                                                                                                                                                        |
| `makeup-artists` (1) | `kimchi` (Kim Chi)                                                                                                                                                                                                                       |
| `painters` (3)       | `dali`, `lichtenstein`, `mondrian`                                                                                                                                                                                                       |
| `formula-1` (5)      | `f1` checks a scene against the 2026 rules; `rwanda`, `mclaren`, `williams` and `partners` write the look brief for the proposed Rwanda circuit, a team's car, garage and sponsors, or a display of the organizations Anthropic supports |

Inside the repo you can use `/plugin marketplace add ./` to install from your own copy. A plugin's agents are named with the plugin in front, such as `architects:hadid`; asking for "Zaha Hadid" by name still works.

These agents are studies of published work, methods and facts. They are not affiliated with or endorsed by the people, teams or organizations they are named after. The Formula 1 agents carry 2026 season facts, which change.

## What you pick up along the way

Nobody has to come here to learn anything. It is a game, and the point is to build something ridiculous with your friends. But a lot rubs off:

- **How AI agents work.** The agents and skills are short text files in `.claude/agents/` and `.claude/skills/`. Read one, change a rule, and watch the build change. [docs/README.md](docs/README.md) explains how they fit together.
- **Making an agent from real life.** Pick a builder, an architect or an artist, gather what they have said and shown in public, write down each technique with its source, and mark what is only inferred. Then ask for a build and see whether it looks like their work. [docs/README.md](docs/README.md) has the method, including when the sources are too thin to bother.
- **Connecting Claude Code to other tools and systems.** This is Claude Code wired to a game server, with a small Python bridge, hooks that react to each prompt, permission rules, files Claude is not allowed to read, a deploy to a hosting company and versioned releases on GitHub. Each piece is small enough to read in a sitting.
- **Writing clear instructions.** Describe a build, see what comes out, and revise. Vague requests give vague builds.
- **Architecture, art and design history.** Ask for a building in a named architect's manner or a wall in a painter's, read the brief the agent wrote, and compare it with the real thing. Each agent's sourced research is in `docs/`.
- **Geometry and measurement.** One block is one metre. Plan a build with coordinates, dimensions and volumes, then check the numbers against the result.
- **Programming.** The bridge is plain Python on the standard library, with about 130 tests. Add a new shape to `app/bridge/builds.py` and test it without a server.
- **A way into computing.** It starts with a game people already play and a sentence said out loud. From there the path is short: read an agent, edit a skill, change some Python, run the tests, open a pull request.
- **Working together.** Several people can join one world from a computer, a console or a phone and build a shared site, each directing a different part.

### Things worth arguing about: AI and who owns a style

Every agent here is named after a real person, team or project and written from their published work. That is a good place to start a discussion:

- Is a style something a person can own? Is studying it different from copying a particular work?
- Does it matter whether the person is living, or agreed to it? What do you owe them: a citation, a disclaimer, payment, nothing?
- These agents cite every source, say they do not speak for anyone, and are told to direct original work and not to copy existing pieces. Is that enough?
- A team's colours and its sponsors' names are trademarks. Is building them in a private world different from publishing the result?
- When an AI builds in someone's manner, who made the thing: the person who asked, the model, the people it was trained on, or the person whose manner it is?

### For classrooms and programmes

Anthropic supports several education programmes. This project is not part of any of them and is not endorsed by them or by Anthropic, but it fits the same aims:

| Programme                                                                                   | What it does                                                                                                                                                                                                | How this project could be used                                                                                                                                             |
| ------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| [CodePath](https://www.anthropic.com/news/anthropic-codepath-partnership)                   | Puts Claude and Claude Code at the centre of computer science courses for more than 20,000 students at community colleges, state schools and historically Black colleges, including an open-source capstone | A small, readable open-source codebase to contribute to with Claude Code: add a shape, a test, an agent or a skill, and send a pull request                                |
| [Teach For All](https://www.anthropic.com/news/anthropic-teach-for-all)                     | AI training for educators in 63 countries, including an AI fluency series                                                                                                                                   | A classroom activity for AI fluency: students give instructions, see what an AI does with them, read the instructions the agents themselves follow, and discuss the limits |
| [Claude Corps](https://www.codepath.org/news/introducing-claude-corps)                      | Fellows spend a year helping non-profits use AI                                                                                                                                                             | A worked example of fitting Claude Code to an existing system with guard rails, for a library, a club or an after-school programme                                         |
| [Gates Foundation partnership](https://www.anthropic.com/news/gates-foundation-partnership) | Grants, Claude credits and technical support for health, education and economic mobility                                                                                                                    | Runs on one ordinary computer, and players join from a phone or a console they already have                                                                                |

The details of each programme, with sources, are in [docs/designers/partners.md](docs/designers/partners.md).

Before using it with students, check your school's policies on AI tools and on student accounts: players need their own Minecraft accounts, and whoever runs Claude Code needs a Claude account. See [Privacy](#privacy) for what passes through an AI service.

## What is in this folder

|                   |                                                                                                   |
| ----------------- | ------------------------------------------------------------------------------------------------- |
| `README.md`       | This page                                                                                         |
| `CLAUDE.md`       | What Claude reads: how to set up, build and report                                                |
| `WORLD_CONFIG.md` | The rules of your world, applied to every designed build                                          |
| `.claude/`        | The agents and their skills                                                                       |
| `plugins/`        | More agents you can add                                                                           |
| `docs/`           | How the agents work, the research behind each one, and the [command reference](docs/reference.md) |
| `app/`            | Everything that runs: the server and your world, the bridge, your builds, backups                 |

You never need to open `app/`. Claude works in it for you.

## Security

- **Passwords and addresses stay on your computer.** Setup generates the server password and finds your network address without showing either to Claude, so they never enter the conversation. How to join is written to `app/JOIN.txt` for you to open. Claude Code is denied from reading `app/.env`, `app/deploy.env`, `app/JOIN.txt` and the server's files, and the deploy script leaves the Apex login out of what it prints.
- **No secrets in the repo.** The generated server password lives in `app/.env` and the Apex login in `app/deploy.env`; world data, plugin keys and sign-in tokens live in `app/server/`. All are gitignored.
- **RCON is the admin door, and it only opens on your own computer.** It is bound to `127.0.0.1` and protected by `RCON_PASSWORD`. Never forward that port.
- **The game ports are open to your local network only.** Nothing is reachable from the internet unless you forward ports on your router. Don't, unless you mean to host publicly.
- **Accounts are checked.** Java players are verified by Mojang and Bedrock players by Xbox Live.
- **The bridge uses only Python's standard library.** The one optional extra is the client for the live connection (below), installed into `app/.deps` only when you ask for it.
- **The live connection only opens on your own computer.** The `mcpq` plugin places blocks about 25 times faster than RCON. It has no password, so it is bound to `127.0.0.1`. Never forward that port. It runs only on your computer: Apex gets the world's blocks and nothing else.
- **The bridge checks what it puts into a server command.** Positions must be whole numbers, blocks must be block ids and player names must be plain names. Text for the boss bars and chat is sent as a JSON string. A generated build file may contain only plain `fill` and `setblock` commands. The exception is `bridge cmd`, which runs any server command it is given with operator rights.
- **Two commands run without a permission prompt:** `python3 -m bridge` and `python3 -m builds` (the generators Claude writes in `app/builds/`). Generators are ordinary Python and run with your user's rights. Remove the second line from `.claude/settings.json` to be asked each time.
- **The status hooks stay local.** They pass the text of each prompt to the bridge, which shows it on a boss bar in your own server.
- **Deploys are encrypted only.** `app/scripts/deploy.sh` accepts `APEX_PROTO=sftp` or `ftps` and refuses plain `ftp`. It reads only the `APEX_*` lines of `app/deploy.env` and never runs the file as shell.
- **Deploys are never automatic.** Claude Code must ask before running the deploy script.
- **Downloads are pinned.** The server image, the Paper build and the Geyser, Floodgate and mcpq plugins are fixed to exact versions in `app/docker-compose.yml`, so a start never pulls in something new on its own. Update them deliberately, together.

## Deploying to Apex (optional)

Everything above runs on your own computer. Deploying is only for putting a finished world on a hosted server for others to join.

What it needs: `lftp` (`brew install lftp`), an Apex plan that offers SFTP or FTPS, and the Apex login in `app/deploy.env` (copy `app/deploy.env.example` and fill it in from the "FTP File Access" page of the Apex panel). It is the only thing you bring from somewhere else, and only the deploy script reads it.

```mermaid
flowchart LR
    subgraph dev["Your computer (dev)"]
        build["Build with Claude<br/>and any build tools you like"] --> world["World files<br/>server/world-v*"]
    end
    world -->|"/deploy<br/>dry run, confirm, upload"| apex["Apex MC Hosting (production)<br/>Paper + Geyser + Floodgate"]
    apex --> players["Java and Bedrock players"]
```

Only world files are deployed, so anything you build with ends up as ordinary blocks. `/deploy` in Claude Code shows what would change and asks before uploading; the script also downloads a backup of the remote world first, and ends by naming the Xbox account console players add to join production (`APEX_GAMERTAG` in `app/.env`). The broadcast sign-in is not deployed, so dev and production keep their own accounts.

Each deploy is a numbered release. Locally, every version is its own world folder (`world-v1`, `world-v2`, ...) with its own build list; say "start a fresh world" after a release and the server switches to the next one, with new terrain, while the old ones stay there to load again (`python3 -m bridge world`). The active world is uploaded to Apex as a folder of the same name, so the live world keeps running, and the same number is tagged and released on GitHub with a list of what the world holds. To make a release live, put its folder name in the World field of the Apex panel and restart; to roll back, put the previous name there. World files are never attached to a GitHub release.

```sh
app/scripts/deploy.sh --dry-run --as world-v2   # list what would be uploaded, upload nothing
app/scripts/deploy.sh --as world-v2             # upload the active world as its own folder
```

`/deploy` in Claude Code runs these for you, picks the next version number and cuts the GitHub release.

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

| Agent          | Studied from                                                           | Research and citations                                           | Sources           |
| -------------- | ---------------------------------------------------------------------- | ---------------------------------------------------------------- | ----------------- |
| `anatomy`      | Human anatomy: figure-drawing canons, classical statuary, joint ranges | [docs/designers/anatomy.md](docs/designers/anatomy.md)           | 21 linked sources |
| `banksy`       | Banksy                                                                 | [docs/designers/banksy.md](docs/designers/banksy.md)             | 47 linked sources |
| `carter`       | Rick Carter                                                            | [docs/designers/carter.md](docs/designers/carter.md)             | 14 linked sources |
| `cole`         | Dylan Cole                                                             | [docs/designers/cole.md](docs/designers/cole.md)                 | 15 linked sources |
| `dali`         | Salvador Dalí                                                          | [docs/designers/dali.md](docs/designers/dali.md)                 | 28 linked sources |
| `f1`           | Formula 1                                                              | [docs/designers/f1.md](docs/designers/f1.md)                     | 28 linked sources |
| `fraser`       | Greig Fraser                                                           | [docs/designers/fraser.md](docs/designers/fraser.md)             | 12 linked sources |
| `kimchi`       | Kim Chi                                                                | [docs/designers/kimchi.md](docs/designers/kimchi.md)             | 16 linked sources |
| `lichtenstein` | Roy Lichtenstein                                                       | [docs/designers/lichtenstein.md](docs/designers/lichtenstein.md) | 43 linked sources |
| `mclaren`      | McLaren Formula 1 team                                                 | [docs/designers/mclaren.md](docs/designers/mclaren.md)           | 20 linked sources |
| `mcquarrie`    | Ralph McQuarrie                                                        | [docs/designers/mcquarrie.md](docs/designers/mcquarrie.md)       | 11 linked sources |
| `mead`         | Syd Mead                                                               | [docs/designers/mead.md](docs/designers/mead.md)                 | 14 linked sources |
| `mondrian`     | Piet Mondrian                                                          | [docs/designers/mondrian.md](docs/designers/mondrian.md)         | 41 linked sources |
| `monet`        | Claude Monet                                                           | [docs/designers/monet.md](docs/designers/monet.md)               | 43 linked sources |
| `partners`     | Organizations Anthropic sponsors, funds or partners with               | [docs/designers/partners.md](docs/designers/partners.md)         | 34 linked sources |
| `raven`        | Raven                                                                  | [docs/designers/raven.md](docs/designers/raven.md)               | 19 linked sources |
| `rwanda`       | The Rwanda circuit (African Grand Prix, Bugesera)                      | [docs/designers/rwanda.md](docs/designers/rwanda.md)             | 70 linked sources |
| `trixie`       | Trixie Mattel                                                          | [docs/designers/trixie.md](docs/designers/trixie.md)             | 20 linked sources |
| `vermette`     | Patrice Vermette                                                       | [docs/designers/vermette.md](docs/designers/vermette.md)         | 10 linked sources |
| `williams`     | Williams (Formula 1 team)                                              | [docs/designers/williams.md](docs/designers/williams.md)         | 25 linked sources |

If you are a person or organization named here and want something corrected or removed, open an issue.

## Privacy

**Everything runs on your own computer.** The Minecraft server, your world, the bridge and every build stay on your hardware. The one outside connection this project makes is Claude Code talking to Anthropic.

- The bridge only ever connects to the server on the same computer (`127.0.0.1`). It has no other network code.
- No telemetry, no accounts, no cloud storage. Server usage statistics (bStats) are turned off.
- Deploying to a host and publishing a release on GitHub are optional and happen only when you ask.
- Logs stay local. `app/logs/` records what was asked, how long it took, tokens used and what was built, for your own reports (`python3 -m bridge report`). It is gitignored and never leaves your computer.

Two things outside this project's control make their own connections, as they do for anyone who runs Minecraft:

- **The first start downloads the server:** the Docker image, Paper, Geyser, Floodgate and mcpq, at the pinned versions. Installing the live connection's client (`python3 -m bridge setup --live`) downloads it from PyPI.
- **Minecraft checks accounts.** Java players are verified by Mojang and Bedrock players by Xbox Live, and Geyser may look up its own address to help Bedrock devices connect.

Claude Code is a cloud service, so what Claude reads and writes in a session goes to Anthropic.

**What is sent to Anthropic (in addition to what you allow Claude Code to send)**

- gamertags of players
- positions in the world
- what Claude Code builds

**What is not sent**

- Nothing that identifies or gives access to your local or production server: no server password, no network address, no hosting address or login.
- Setup creates the password and finds the address without showing either to Claude. How to join is written to a file you open yourself.
- Claude Code is denied from reading the settings files and the server's own files, and the deploy script prints no login details.

Anyone who joins your world should know that their gamertag and what they do in the game pass through an AI service. For children, tell a parent.

## The fine print

- **Independent project.** This is an independent open source project built for educational purposes. It is not associated with, endorsed by or supported by Anthropic, Microsoft or Mojang. Claude is a trademark of Anthropic; Minecraft is a trademark of Mojang and Microsoft.
- **Provided as is.** This is a proof of concept. There is no warranty and no support.
- **Your responsibility.** You are responsible for how you use Claude Code, Minecraft and your own computer, including what Claude Code is allowed to run, your accounts, your network and anything you deploy.
- **No liability.** Neither the author nor the code in this repository is accountable in any way for what happens when you use it. The [license](LICENSE) has the full terms.

## License

[MIT](LICENSE). Use it however you like; keep the copyright notice so the credit stays with it.

© 2026 Nathan Verrill · [MIT License](LICENSE) · [github.com/nathanverrill/craft-with-claude](https://github.com/nathanverrill/craft-with-claude)
