# Craft with Claude: the full guide

![Build by voice while you play: run /remote-control, talk from your phone and watch Claude build live. The idea, how it works, what you can say, cross-platform joining, security and the optional deploy](images/craftwithclaude.jpg)

> Craft with Claude · © 2026 Nathan Verrill · [github.com/nathanverrill/craft-with-claude](https://github.com/nathanverrill/craft-with-claude) · MIT License · Not affiliated with, endorsed by or supported by Anthropic, Microsoft or Mojang.

[Back to the README](../README.md)

## Setting up

You need [Claude Code](https://claude.com/claude-code), [Docker](https://www.docker.com/products/docker-desktop/) running, and Minecraft (Java or Bedrock).

```sh
git clone https://github.com/nathanverrill/craft-with-claude
cd craft-with-claude && claude
```

Then say:

> Let's rock

That's it.

Claude checks your computer, starts a local Minecraft server and tells you how to join.

(this has only been tested on Apple Silicon, but is deliberately lightweight so hopefully will work as easily on others)

## Once it starts...

Join the world, look somewhere, and say (or type) what you want.

> "Sheep."

> "Make them giant."

> "Set them on fire."

> "Blow them up."

Then ask for something it has to make:

> "Make a giant Water Lilies painting right there."

With your go, it fetches a public-domain image of the painting and lays it out in blocks where you're looking.

Then the big one:

> "Build Fallingwater on a river that looks like Monet painted it. Have Trixie Mattel decorate the inside, and hang paintings by famous artists on the walls. Put a fenced farm around it with rainbow sheep."

Then watch. Frank Lloyd Wright's agent plans the house, Monet's directs the water and light, a builder in a Minecraft YouTuber's style raises it block by block, and Trixie Mattel's does the pink interior. Each agent has its own bar on your screen.

Small things work too: "put a round stone tower on that hill", "make it night", "undo that". Name a painting and you get that painting; say "make it look like Monet" and you get his style.

- Java and Bedrock players (phones, tablets, Xbox, consoles) share one world.
- Works by voice when using the Claude app.
- Several builds can run at once, live.
- Agents are based on real architects, builders, artists and designers, written from public sources with every source cited ([Sources and citations](#sources-and-citations)). Say "add an agent for [name]" to make a new one.
- Runs locally in Docker. Optionally deploy the finished, plain world to a host like Apex, which Claude Code can't reach.

## The home page

With the phone page running (say "start the phone page"), open **http://localhost:8766** on this computer, or say "open the home page". It is the same app as on the phone: the big talk button, typing, the language menu and every request with its steps. Beside it is a QR code: scan it with a phone's camera, on the same Wi-Fi, to open the app there. The home page answers only this computer, so it needs no pairing.

## Talking from your phone, even offline

The Claude app needs the internet, but the phone page doesn't. Say "start the phone page", then run `open app/PHONE.png` on the computer and scan the QR code with your phone (same Wi-Fi). The address is also in `app/PHONE.txt`.

- The page asks for your gamertag once; everything you say is done for that player, who must be in the game.
- Hold the big button, speak, and let go. The words are turned into text on the computer (whisper.cpp), so it works with the phone in airplane mode and Wi-Fi on. Or type in the box below it; the keyboard's own microphone works there too.
- The first time, the phone warns that the connection isn't private: continue. If the button can't reach the microphone, tap "Set up the microphone" and trust the computer's certificate once, or use the keyboard's microphone.
- Known phrases ("sheep", "set them on fire", "make it night") happen at once, with no AI involved. Anything else goes to Claude Code on the computer, and the answer appears on the page.
- Speak in any language. Claude gets your words as you said them and shows "Translating Spanish to English" on the bar. A quick phrase ("que se haga de noche") runs at once and is marked "Translated from Spanish: night".

  ![A weathered stone tower BdoubleO built from the Spanish request "Construye una torre de piedra", with Claude's chat note in the game saying so](images/spanish-tower.jpg)

- **Learning a language?** Say "Spanish only" (or run `python3 -m bridge setup --language spanish`; any language works, `off` turns it off). Then only requests in Spanish are done. Anything else gets back how to say it in Spanish, and each answer comes in Spanish with the English in brackets and a kind correction if something was off. Say "turn off Spanish mode" to go back.
- **Pick the language you're speaking** in the menu under the talk button; the phone remembers it. Left on "The phone's language", a phone set to Spanish (or any language but English) listens for that, and an English phone guesses, so any language works. To fix one language for every phone that hasn't picked one, set it: `CRAFT_SPEECH_LANGUAGE=es` before `python3 -m bridge web` (any two-letter code; unset means guess). Guessing, whisper heard "ovejas" as "Overhouse" and "Au revoir"; set to Spanish, it heard it right.
- With no internet, a request that isn't a quick phrase is answered at once with what was heard, instead of waiting on Claude.
- Keep the address and the QR code private: anyone on your Wi-Fi with them can send requests. It can't run raw server commands.
- Hold-to-talk needs `brew install whisper-cpp` and its multilingual model in `~/models/craft/ggml-small.bin` (`WHISPER_MODEL` points elsewhere) (`curl -L -o ~/models/craft/ggml-small.bin https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-small.bin`). The QR code needs `brew install qrencode`.

### Quick phrases in Spanish, Greek and Hebrew

Whisper's English translation is rough, so the phone page also matches the words themselves. Spanish, Greek and Hebrew words run quick phrases even when the English misses, and near-misses count ("¡Higante!" still means *gigantes*). Accents and Hebrew vowel marks are ignored, and Hebrew's joined prefixes ("the", "and", "to", "in") are stripped, so הכבשים still means כבשים (sheep).

| Does | Spanish | Greek | Hebrew |
| --- | --- | --- | --- |
| sheep, pigs, cows, spiders, chickens | ovejas, cerdos, vacas, arañas, gallinas | πρόβατα, γουρούνια, αγελάδες, αράχνες, κότες | כבשים, חזירים, פרות, עכבישים, תרנגולות |
| make them giant or tiny | gigantes, pequeñas | γίγαντες, μικρά | ענקים, קטנים |
| set them on fire | fuego | φωτιά | אש |
| blow them up | explotar | έκρηξη | פיצוץ |
| night, day, rain | noche, día, lluvia | νύχτα, μέρα, βροχή | לילה, יום, גשם |
| lightning | rayo | κεραυνός | ברק |
| undo | deshacer | αναίρεση | בטל |
| put another one there | otra | άλλο | עוד |

The full lists are `WORDS` in `app/bridge/web.py`.

### Proving it works offline

`app/scripts/prove_offline.sh` runs the phone page, whisper.cpp and the bridge inside a macOS sandbox that refuses every network connection except to this computer (`app/scripts/offline.sb`). It checks the internet really is refused, then sends a typed "sheep" and a spoken request for night in Spanish through the page, checks both happened in the game, and lists every connection the page held. The report goes to `app/logs/offline-proof-<date>-<language>.md`. Add `--keep` to leave the page running offline for a test from your phone, and `--language=el` or `--language=he` to speak Greek or Hebrew instead of Spanish (macOS's Melina and Carmit voices).

Tested on 4 December 2026: all 7 checks passed, and 10 of 13 Spanish requests spoken from a phone in airplane mode worked, including "otra" placing a saved 1,122-block tower in under a second. The Minecraft server runs outside the sandbox: players already signed in keep playing, but new sign-ins need Mojang or Xbox Live.

## Game commands that act outside the game

Minecraft's commands can stand for actions in the real world. Every command the bridge sends over RCON is checked against `app/actions.json`: a rule names a command pattern and an action, and when the server accepts a matching command, the action runs on the computer.

This is off by default, so a fresh copy never changes anyone's Mac. To turn it on: `cp app/actions.example.json app/actions.json`. Delete `app/actions.json` to turn it off again.

| Command in the game | On the Mac |
| --- | --- |
| `time set night` | dark mode on |
| `time set day` | dark mode off |
| `weather rain` | a rain sound |
| `summon lightning_bolt` | a thunder sound |
| `summon sheep` | the Mac says "sheep" |

So "noche", νύχτα or לילה said on the phone, even offline, turns the world to night and the computer dark. Rules can only name the actions written into `app/bridge/actions.py`, never run a command of their own, and a burst of the same command (twelve sheep) runs its action once. Each one is logged in `app/logs/events.jsonl` as `outside`. The first time, macOS asks permission for the terminal to control System Events. The actions are for macOS; on other systems nothing happens. Delete `app/actions.json` to turn it off.

## Connecting

| Player                              | How to join                                                           |
| ----------------------------------- | --------------------------------------------------------------------- |
| Java Edition 26.3                   | Add server `dev.craftwithclaude.com` (it points to your own computer) |
| Bedrock on phone, tablet or Windows | Add server with the address in `app/JOIN.txt`, port `19132`           |
| Xbox and other consoles             | Through a friend account, see below                                   |

Bedrock names start with a `.`.

**iPhone/iPad:** if joining fails with "Terracotta", turn on **Settings → Privacy & Security → Local Network → Minecraft**.

**If joining fails, check the address first.** Your router can give your computer a new address while the server runs, and the server keeps handing out the old one. An Xbox then says "Door"; a phone may still get in, slowly. Ask Claude to check the address and restart the server; it updates `app/JOIN.txt`. Reserving the address in your router avoids this. If it still fails, see [When players can't join](joining-problems.md).

### Consoles (optional)

Consoles can't type a server address. [MCXboxBroadcast](https://github.com/MCXboxBroadcast/Broadcaster) gets around it: a spare Microsoft account shows the server as a game its Xbox friends can join.

1. Create a spare Microsoft account (adult birth date) and give it an Xbox profile at xbox.com.
2. Put `MCXboxBroadcastExtension.jar` (release 165 is tested) in `app/server/plugins/Geyser-Spigot/extensions/` and ask Claude to restart the server.
3. Ask Claude for the sign-in link, open it, enter the code and sign in **as the spare account**.
4. Ask Claude to restart the server once more. `app/patches/mcxboxbroadcast.json` points the broadcast at this server by itself (`auto`), so there is no address to type in or keep up to date.
5. On the console, friend the spare account and join its game from the Friends tab.

Nothing about the account is stored in this repo. Production needs its own spare account (one account shows one server). Put both names in `app/.env` as `DEV_GAMERTAG` and `APEX_GAMERTAG` so Claude can tell players which to add. To switch accounts, delete `.../mcxboxbroadcast/cache.json` and restart.

## Watching a build

Everything shows up in the game, using only vanilla blocks and boss bars, so Java and Bedrock see the same thing.

**A simple request** ("put a round stone tower on that hill"):

1. Instantly, a yellow bar shows **"Claude: <what you said>"**, with a second bar that keeps changing ("Gallivanting...", "Noodling...") so you know it's alive. A beacon appears where you're looking. Project prompts ("commit that") don't show in the game.
2. The second bar then says what Claude is doing, and the beacon moves to the build site.
3. The build rises from the ground up in a few seconds, a tenth at a time (how fast and in how many steps are settings: `docs/reference.md`).
4. The beam and bar turn **green** ("done"), then vanish, leaving only the build.

**A designed build** with several agents:

1. The bar and beacon appear straight away, on the site, before any blocks.
2. Each agent gets its own coloured bar saying what it's doing ("scar: shaping the land").
3. The build grows in passes: shape, then roofs and water, then detail, then planting and interiors.
4. The beacon follows the build as it grows, sitting on its top.
5. Green at the end, then everything but the build disappears.

| You see                        | It means                                            |
| ------------------------------ | --------------------------------------------------- |
| Yellow beam and yellow bar     | Claude is working on your request                   |
| Extra coloured bars            | One per agent, with what it is doing                |
| Blocks appearing in stages     | A pass of the build has just been placed            |
| Green beam, bar ends in "done" | Finished; the beacon and bars go in a few seconds   |
| Red beam, bar ends in "failed" | Something went wrong; Claude says what in its reply |
| "Claude is building" sidebar   | Every request under way, with how far along it is   |
| Words over your hotbar         | The step your own request is on                     |
| "Done" across your screen      | Your request is finished (red "Failed" if not)      |
| Sparkles over the site         | Blocks going in; a burst when done, smoke if failed |
| A lectern beside the build     | Its credit book: what was asked, who asked, who built it and whose techniques |

Several requests can run at once (yours at the computer and others from phones): each has its own bars and beacon, and one finishing never closes another. A request sent from the phone page shows its steps on its card as they happen.

When a build is done, a lectern appears beside it, on your side, holding a book: what was asked and by whom, each agent that built it with the real person whose technique it practises, its size and how long it took. Undoing the build removes the lectern too; `bridge credits "#4"` puts one back, and `BRIDGE_CREDITS=off` stops them.

Answers land on whole seconds after you speak: a quick phrase ready in 0.3 s shows at 1 s, one ready in 4.6 s at 5 s, which feels steadier than a jumpy instant. Past 10 s nothing is held. `BRIDGE_CADENCE=0` turns this off (`app/bridge/cadence.py`).

Chat stays quiet. The beacon sits on the highest block at the middle of the build site, at eye level where the work begins (the ground, then the build's top as it grows, and the land over a cave; if you are flying, it still goes on the ground below), and only uses empty air, so it never damages anything. If you're standing where a build goes, you're lifted on top of it. When a request ends, a chime plays and one line in chat gives the answer (red if it failed).

**Things you can say**

| Say                               | What happens                                            |
| --------------------------------- | ------------------------------------------------------- |
| "Build a round stone tower there" | It goes where you're looking: ground, hill or roof      |
| "Add a balcony to the tower"      | Claude finds the tower and adds to it                   |
| "Another one, over there"         | The same build again, where you're looking              |
| "Undo that"                       | The last build is removed and what was there comes back |
| "Start a fresh world"             | A new world with new terrain; the old one is kept       |

Some phrases happen instantly, with no thinking: "a bunch of sheep here", "set them on fire", "make them giant", "make one rainbow", "lightning", "turn the spiders into pigs", "make it night", "make it rain", "go faster", "make me tiny", "undo". The list is in `app/bridge/fast.py`.

Claude remembers the last 200 builds (ask "what have you built?"). Undo restores blocks but not chest contents, and not builds over 10 million blocks; back up first with `app/scripts/backup.sh`.

To slow any build down for recording, ask, or add `--pace SECONDS`.

## Designed builds

For anything more than a simple shape, name who should design and build it, in any mix:

> "Build Fallingwater on a lake that looks like Monet's water lilies. Have Trixie Mattel decorate the inside, and hang paintings by famous artists on the walls."

Or name no one: Claude picks the builder whose style fits best. There are 174 agents, two of them reviewers (`anatomy` and `world-check`) and two mapping experts (`gis` and `wu`). Their skills are in `.claude/skills/` and their research in `docs/`. [docs/README.md](README.md) explains how they fit together and how to add one.

| Kind                           | Agents                                                                                                             | What they do                                                                                  |
| ------------------------------ | ------------------------------------------------------------------------------------------------------------------ | --------------------------------------------------------------------------------------------- |
| Builders (13)                  | `grian`, `pearl`, `scar`, `synn0`, `bdubs`, `sausage`, `rizzial`, `zaypixel`, `cortez`, `keralis`, `rage`, `zonex`, `erbkamm` | They place the blocks: houses, statues, land, cities, factories, in Minecraft YouTubers' styles; `erbkamm` builds real towns from OpenStreetMap. |
| Architects (2)                 | `wright`, `gehry`                                                                                                  | Plan a building and review it.                                                                |
| Look designers (2)             | `mead`, `mcquarrie`                                                                                                | Plan the look of a place, vehicle or scene.                                                   |
| Face and character artists (2) | `raven`, `trixie`                                                                                                  | Drag makeup styles. Plan a face, figure or statue.                                            |
| Painters (2)                   | `monet`, `banksy`                                                                                                  | Plan a mural, facade, garden or scene in a painter's manner.                                  |
| `anatomy`                      |                                                                                                                    | Checks a figure's proportions, pose, balance and left/right. Fixes come as numbers.           |
| `world-check`                  |                                                                                                                    | Reviews a build against the world's rules in `WORLD_CONFIG.md` when it helps (the bridge enforces those code can check). |
| `gis`                          |                                                                                                                    | Finds, measures and checks map data for real places: coordinates, heights, areas, accuracy.    |
| `wu`                           |                                                                                                                    | Turns aerial photos and other pictures into map data (GeoJSON): buildings, roads, water, kerbs. |

How it fits together, briefly:

- Agents use the model selected in Claude Code; quick jobs run on Haiku.
- Usually there's one handoff: the builder loads the designer's rules itself.
- A build is a cube of blocks. The builder gets the cube and what's in it, writes what it should hold, and the bridge places it and checks it cell by cell (`bridge compare`).
- Builds are saved in `app/builds/` (not in the repo) as vanilla structure files: each placed grid automatically, any box of the world with `bridge export`. "Another one, over there" puts one again.
- No mods or plugins are needed in the finished world: just ordinary blocks.

### More agents, as plugins

30 agents are always loaded. 157 more are optional. Add this repo as a plugin source once, then install any of the twelve:

```
/plugin marketplace add nathanverrill/craft-with-claude
/plugin install architects@craft-with-claude
```

| Plugin               | Agents                                                                                                                                           |
| -------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------ |
| `architects` (15)    | `aalto`, `ando`, `bawa`, `brunelleschi`, `corbusier`, `gaudi`, `hadid`, `kahn`, `kuma`, `mies`, `niemeyer`, `palladio`, `sinan`, `tange`, `wren` |
| `film-design` (4)    | `carter`, `cole`, `vermette`, `fraser`: production design, invented worlds, light                                                                |
| `makeup-artists` (1) | `kimchi` (Kim Chi)                                                                                                                               |
| `painters` (3)       | `dali`, `lichtenstein`, `mondrian`                                                                                                               |
| `formula-1` (6)      | `f1` checks the 2026 rules; `rwanda`, `mclaren`, `williams` and `partners` style the Rwanda circuit, team looks and partner displays; `adamsapple` (AdamsApple) converts real and game tracks to blocks at one to one and makes them race. Shared skills: `iceboat-circuit` (an ice-boat course, only when asked) and `f1-car` (an F1 car in blocks) |
| `circuit-designers` (34) | People: `alan-wilson`, `barnard`, `berti`, `bowen`, `brawn`, `carsten`, `craig-wilson`, `fernandez`, `hellmund`, `hugenholtz`, `hughes`, `macdonald`, `noghes`, `peter-wright`, `pinheiro`, `puricelli`, `sanson`, `schwantz`, `sicking`, `symonds`, `tilke`, `wahl`, `whiting`, `willshire`, `wurz`, `zaffelli`. Firms: `aecom`, `asymptote`, `fabg`, `hok`, `iedm`, `klai`, `mirorivera`, `populous`. Each designs or reviews a racing circuit, its safety or its buildings in that person's or firm's way |
| `circuits` (25) | `albert-park`, `bahrain`, `baku`, `bugesera`, `cota`, `hungaroring`, `interlagos`, `istanbul-park`, `jeddah`, `las-vegas`, `lusail`, `madring`, `marina-bay`, `mexico-city`, `miami`, `monaco`, `montreal`, `monza`, `portimao`, `red-bull-ring`, `shanghai`, `silverstone`, `spa`, `suzuka`, `yas-marina`. What is really at a circuit, how big, since when and according to whom, and the sources of what was built |
| `circuit-survey` (7) | `gantelius` measures from one photograph; `butler` reads laser scans; `heilmeier` checks a centre line, its widths and racing line; `schonberger` plans and judges models from many photographs; `footman` rebuilds a drivable surface and its edges; `trackside` knows kerbs, run-off, barriers and fences; `circuit-inspector` checks a built circuit against sourced facts |
| `open-data` (6) | `godefroy` (OpenF1) and `schaefer` (FastF1) for Formula 1 timing; `newell` for results since 1950 (Ergast, Jolpica); `bacinger` for circuit outlines (f1-circuits); `olbricht` for OpenStreetMap through Overpass; `dees` for open terrain tiles. What each source holds, how to ask, how far to trust it, licence and credit |
| `f1-grid` (34) | `albon`, `alonso`, `alpine`, `antonelli`, `aston-martin`, `audi`, `bearman`, `bortoleto`, `bottas`, `cadillac`, `camara`, `colapinto`, `ferrari`, `gasly`, `haas`, `hadjar`, `hamilton`, `hulkenberg`, `lawson`, `leclerc`, `lindblad`, `mclaren-team`, `mercedes`, `norris`, `ocon`, `perez`, `piastri`, `racing-bulls`, `red-bull`, `russell`, `sainz`, `stroll`, `verstappen`, `williams-team`. How a driver drives and races, or how a team and its car work, with the source and minute behind each claim |
| `clockmakers` (12)   | Clocks with gears: `harrison`, `clickspring`; tower clocks: `grimthorpe`, `pugin`; watches: `breguet`, `philippe`, `lange`, `daniels`, `dufour`, `journe`, `voutilainen`, `smith` |

From your own copy, use `/plugin marketplace add ./`. Plugin agents carry the plugin's name (`architects:hadid`), but asking for "Zaha Hadid" still works.

These agents study published work. They aren't affiliated with or endorsed by the people or teams they're named after. F1 facts are for 2026 and will change.

## 3D models and phone scans

Scan a room or an object with your phone and walk around it in the game. Or take any build out of the game as a 3D model.

**Into the game.** [Scaniverse](https://scaniverse.com) (free, iPhone with LiDAR) scans a room or object. Export the scan as **GLB**, put the file on the Mac, and say:

> "Bring in my scan, the Whiteboard.glb in Downloads, where I'm looking."

Claude runs `bridge import`, which turns the model into blocks and saves it as `app/builds/<name>.nbt`, then places it like any other build (it is in the build list, and "undo" removes it).

- **Colour comes from the scan's photo texture**, each block the nearest match.
- **Size:** the longest side is 64 blocks unless you say otherwise ("make it 120 blocks wide"). `--scale 1` keeps it at real size, a block a metre.
- **Straight:** a scan is rarely made facing north, so it is turned square with the blocks first.
- **Shell or solid:** a scan is a surface, so it comes in as a shell one block thick. A closed object can be filled (`--solid`). A room or a wall can't be closed, so `--relief` makes it a solid panel instead, which also holds together as a LEGO model.

Any `.glb` or `.gltf` works, not just scans: from Polycam, 3d Scanner App, Blender or a game engine. Scaniverse's GLB has its texture inside and isn't compressed. A file with compressed meshes (Draco or meshopt) is refused: export it again without compression. Scaniverse's other exports (PLY and LAS point clouds, SPZ Gaussian splats) have no surface to sample, so use GLB.

**Out of the game.** "Save the castle as a GLB" writes `app/out/<name>.glb` with `bridge glb`, from any build in the list, a saved `.nbt` or a box of the world. Blender, 3D viewers and game engines open it. Each block is a one-metre cube in its colour; glass and water are see-through; torches, flowers, carpets and other thin things are left out.

Both are written with Python's standard library: nothing to install.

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

When you ask for something near you:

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
    Bridge->>MC: one call per block type, a tenth of the layers at a time
    Note over MC: the tower rises from the ground up, with a beacon<br/>on top of it and a boss bar naming the request
    Claude-->>You: "Built a 120-block Eiffel Tower 20 blocks south of you."
```


## What you pick up along the way

It's a game first. But a lot rubs off:

- **How AI agents work.** Agents and skills are short text files in `.claude/`. Change a rule and watch the build change.
- **Making an agent from real life.** Gather what someone has said and shown in public, cite it, and test whether builds look like their work. Method in [docs/README.md](README.md).
- **Connecting Claude Code to other systems.** A small Python bridge, hooks, permission rules, a deploy and GitHub releases, each small enough to read in a sitting.
- **Writing clear instructions.** Vague requests give vague builds.
- **Architecture, art and design history.** Compare an agent's brief with the real thing.
- **Geometry and measurement.** One block is one metre.
- **Programming.** The bridge is plain standard-library Python with over 300 tests. Add a shape to `app/bridge/builds.py` and test it without a server.
- **A way into computing.** From a sentence said out loud to reading an agent, editing a skill, and opening a pull request.
- **Working together.** Several people, on any device, can build one site.

### Things worth arguing about: AI and who owns a style

Every agent is named after a real person, team or project:

- Can a style be owned? Is studying it different from copying a work?
- Does it matter if the person is living, or agreed? What do you owe them?
- These agents cite sources, don't speak for anyone, and make original work. Is that enough?
- Team colours and sponsors are trademarks. Is a private world different from publishing?
- When an AI builds in someone's manner, who made it?

### For classrooms and programmes

Anthropic supports several education programmes. This project isn't part of them or endorsed by them, but fits their aims:

| Programme                                                                                   | What it does                                                            | How this could be used                                                          |
| ------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------- | ------------------------------------------------------------------------------- |
| [CodePath](https://www.anthropic.com/news/anthropic-codepath-partnership)                   | Claude and Claude Code in computer science courses for 20,000+ students | A small open-source codebase to contribute to: a shape, a test, an agent        |
| [Teach For All](https://www.anthropic.com/news/anthropic-teach-for-all)                     | AI training for educators in 63 countries                               | A class activity: give instructions, see the result, read the agents' own rules |
| [Claude Corps](https://www.codepath.org/news/introducing-claude-corps)                      | Fellows spend a year helping non-profits use AI                         | An example of fitting Claude Code to a system with guard rails                  |
| [Gates Foundation partnership](https://www.anthropic.com/news/gates-foundation-partnership) | Grants, credits and support for health, education and economic mobility | Runs on one ordinary computer; players join from devices they already have      |

A language class can use it too: with a language-only mode on, the world only answers in the language being learned (see [Talking from your phone](#talking-from-your-phone-even-offline)). Asking for sheep, rain or a stone tower in Spanish, and seeing it happen, gives a reason to get the words right.

Details and sources: [docs/designers/partners.md](designers/partners.md).

Before using it with students, check your school's AI and account policies: players need Minecraft accounts, and whoever runs Claude Code needs a Claude account. See [Privacy](#privacy).

## What is in this folder

|                   |                                                                                              |
| ----------------- | -------------------------------------------------------------------------------------------- |
| `README.md`       | The short start page                                                                         |
| `CLAUDE.md`       | What Claude reads: how to set up, build and report                                           |
| `WORLD_CONFIG.md` | The rules of your world, applied to every designed build                                     |
| `.claude/`        | The agents and their skills                                                                  |
| `plugins/`        | More agents you can add                                                                      |
| `docs/`           | How the agents work, the research behind each one, and the [command reference](reference.md) |
| `app/`            | Everything that runs: the server and your world, the bridge, your builds, backups            |

You never need to open `app/`.

## The library (set aside)

The library, a search over every agent's research, skills and instructions served to Claude Code over MCP, was taken out on 7 December 2026 to keep the application simple: in the world-v9 session no agent used it. It is kept whole on the `library` branch. To bring it back: `git checkout library -- app/library app/tests/test_library.py .mcp.json`, then restore its service in `app/docker-compose.yml`, its lines in `.claude/settings.json` and its settings file step in `bridge setup` from the same branch (`git diff main library` shows them all).

## Security

- **Passwords and addresses stay on your computer.** Claude never sees them. How to join is in `app/JOIN.txt`, for you to open. Claude Code can't read the settings or server files.
- **No secrets in the repo.** Passwords, logins, world data and tokens are all gitignored.
- **RCON only opens on your computer** (`127.0.0.1`, password-protected). Never forward that port.
- **Game ports are local-network only** unless you forward them on your router.
- **Accounts are checked** by Mojang (Java) and Xbox Live (Bedrock).
- **The bridge uses only Python's standard library**, plus an optional client for the live connection.
- **The live connection only opens on your computer.** It's 25× faster than RCON but has no password, so it's bound to `127.0.0.1`. It never goes to Apex.
- **The bridge checks what it sends**: whole-number positions, real block ids, plain names. `bridge cmd` is the exception: it runs any command as operator.
- **A few commands skip the permission prompt:** `python3 -m bridge`, the backup script, and reading the server's status and logs. Edit `.claude/settings.json` to be asked each time. Deploys always ask.
- **The status hooks stay local**, showing your prompt only in your own server.
- **Deploys are encrypted** (SFTP or FTPS only) and **never automatic**.
- **Downloads are pinned** to exact versions in `app/docker-compose.yml`.

## Deploying to Apex (optional)

Only for putting a finished world on a hosted server for others.

You need the `gh` command signed in to GitHub, a private repo for world releases, and an Apex plan whose panel has a file manager. `app/deploy.env` (copy `app/deploy.env.example`) holds the Apex login for reading the server's files with `app/scripts/apex.sh`; only scripts read it.

```mermaid
flowchart LR
    subgraph dev["Your computer (dev)"]
        build["Build with Claude<br/>and any build tools you like"] --> world["World files<br/>server/world-v*"]
    end
    world -->|"/deploy<br/>a numbered release"| repo["Private GitHub repo<br/>world releases"]
    repo -->|"you upload it<br/>in the Apex panel"| apex["Apex MC Hosting (production)<br/>Paper + Geyser + Floodgate"]
    apex --> players["Java and Bedrock players"]
```

Only world files go up, so what goes up is ordinary blocks, and never players' own data. Each release is numbered: `f1 v1` is the whole world, and `f1 v1.1`, `v1.2` ... hold only the files changed since, so an update after a new circuit or a fix is tens of megabytes rather than the whole world. `/deploy` makes the release, asks before publishing it to the private repo, and tells you how to load it and which Xbox account console players should add.

```sh
python3 -m bridge release f1 v1.1            # zip only what changed since the last f1 release (app/out/release/)
python3 -m bridge release f1 v1.1 --publish  # and publish it as a GitHub Release on the private repo
```

Upload the zip in the Apex panel and unzip it there with the server stopped. Uploading over FTP is avoided: on the current Apex server, uploads arrive cut short. World files are never attached to releases of this public repo.

## Sources and citations

Every agent is written from public material (videos, interviews, books, official sites, regulations). Each has a research file with citations, marking what's inferred. Any rule an agent follows can be traced to its source.

**Builders**

| Agent      | Studied from             | Research and citations                            | Sources                                      |
| ---------- | ------------------------ | ------------------------------------------------- | -------------------------------------------- |
| `adamsapple` | AdamsApple (plugin `formula-1`) | [docs/builders/adamsapple.md](builders/adamsapple.md) | YouTube videos, cited by video id and minute |
| `bdubs`    | BdoubleO100              | [docs/builders/bdubs.md](builders/bdubs.md)       | YouTube videos, cited by video id and minute |
| `cortez`   | Cortezerino              | [docs/builders/cortez.md](builders/cortez.md)     | YouTube videos, cited by video id and minute |
| `erbkamm`  | Louis Erbkamm (Arnis)    | [docs/builders/erbkamm.md](builders/erbkamm.md)   | Open-source code, wiki, articles and a film  |
| `grian`    | Grian                    | [docs/builders/grian.md](builders/grian.md)       | YouTube videos, cited by video id and minute |
| `keralis`  | Keralis                  | [docs/builders/keralis.md](builders/keralis.md)   | YouTube videos, cited by video id and minute |
| `pearl`    | PearlescentMoon          | [docs/builders/pearl.md](builders/pearl.md)       | YouTube videos, cited by video id and minute |
| `rage`     | RagePlaysGames           | [docs/builders/rage.md](builders/rage.md)         | YouTube videos, cited by video id and minute |
| `rizzial`  | Rizzial                  | [docs/builders/rizzial.md](builders/rizzial.md)   | YouTube videos, cited by video id and minute |
| `sausage`  | Mythical Sausage         | [docs/builders/sausage.md](builders/sausage.md)   | YouTube videos, cited by video id and minute |
| `scar`     | Scar (Goodtimeswithscar) | [docs/builders/scar.md](builders/scar.md)         | YouTube videos, cited by video id and minute |
| `synn0`    | synn0                    | [docs/builders/synn0.md](builders/synn0.md)       | YouTube videos, cited by video id and minute |
| `zaypixel` | Zaypixel                 | [docs/builders/zaypixel.md](builders/zaypixel.md) | YouTube videos, cited by video id and minute |
| `zonex`    | zOnex EN                 | [docs/builders/zonex.md](builders/zonex.md)       | YouTube videos, cited by video id and minute |

**Architects**

| Agent          | Studied from             | Research and citations                                        | Sources           |
| -------------- | ------------------------ | ------------------------------------------------------------- | ----------------- |
| `aalto`        | Alvar Aalto              | [docs/architects/aalto.md](architects/aalto.md)               | 9 linked sources  |
| `ando`         | Tadao Ando               | [docs/architects/ando.md](architects/ando.md)                 | 7 linked sources  |
| `bawa`         | Geoffrey Bawa            | [docs/architects/bawa.md](architects/bawa.md)                 | 13 linked sources |
| `brunelleschi` | Filippo Brunelleschi     | [docs/architects/brunelleschi.md](architects/brunelleschi.md) | 10 linked sources |
| `corbusier`    | Le Corbusier             | [docs/architects/corbusier.md](architects/corbusier.md)       | 9 linked sources  |
| `gaudi`        | Antoni Gaudí             | [docs/architects/gaudi.md](architects/gaudi.md)               | 10 linked sources |
| `gehry`        | Frank Gehry              | [docs/architects/gehry.md](architects/gehry.md)               | 9 linked sources  |
| `hadid`        | Zaha Hadid               | [docs/architects/hadid.md](architects/hadid.md)               | 11 linked sources |
| `kahn`         | Louis Kahn               | [docs/architects/kahn.md](architects/kahn.md)                 | 7 linked sources  |
| `kuma`         | Kengo Kuma               | [docs/architects/kuma.md](architects/kuma.md)                 | 16 linked sources |
| `mies`         | Ludwig Mies van der Rohe | [docs/architects/mies.md](architects/mies.md)                 | 8 linked sources  |
| `niemeyer`     | Oscar Niemeyer           | [docs/architects/niemeyer.md](architects/niemeyer.md)         | 9 linked sources  |
| `palladio`     | Andrea Palladio          | [docs/architects/palladio.md](architects/palladio.md)         | 9 linked sources  |
| `sinan`        | Mimar Sinan              | [docs/architects/sinan.md](architects/sinan.md)               | 14 linked sources |
| `tange`        | Kenzo Tange              | [docs/architects/tange.md](architects/tange.md)               | 11 linked sources |
| `wren`         | Christopher Wren         | [docs/architects/wren.md](architects/wren.md)                 | 13 linked sources |
| `wright`       | Frank Lloyd Wright       | [docs/architects/wright.md](architects/wright.md)             | 7 linked sources  |

**Look designers, artists and Formula 1**

| Agent          | Studied from                                                           | Research and citations                                      | Sources           |
| -------------- | ---------------------------------------------------------------------- | ----------------------------------------------------------- | ----------------- |
| `anatomy`      | Human anatomy: figure-drawing canons, classical statuary, joint ranges | [docs/designers/anatomy.md](designers/anatomy.md)           | 21 linked sources |
| `banksy`       | Banksy                                                                 | [docs/designers/banksy.md](designers/banksy.md)             | 47 linked sources |
| `carter`       | Rick Carter                                                            | [docs/designers/carter.md](designers/carter.md)             | 14 linked sources |
| `cole`         | Dylan Cole                                                             | [docs/designers/cole.md](designers/cole.md)                 | 15 linked sources |
| `dali`         | Salvador Dalí                                                          | [docs/designers/dali.md](designers/dali.md)                 | 28 linked sources |
| `f1`           | Formula 1                                                              | [docs/designers/f1.md](designers/f1.md)                     | 28 linked sources |
| `gis`          | GIS and mapping: standards, courses, talks, tests of AI agents on GIS   | [docs/specialists/gis.md](specialists/gis.md)               | 17 linked sources |
| `wu`           | Qiusheng Wu                                                            | [docs/specialists/wu.md](specialists/wu.md)                 | 19 linked sources, 12 videos |
| `aecom` | AECOM (plugin `circuit-designers`) | [docs/circuit-designers/aecom.md](circuit-designers/aecom.md) | 11 linked sources |
| `alan-wilson` | Alan Wilson (plugin `circuit-designers`) | [docs/circuit-designers/alan-wilson.md](circuit-designers/alan-wilson.md) | 15 linked sources |
| `asymptote` | Asymptote (plugin `circuit-designers`) | [docs/circuit-designers/asymptote.md](circuit-designers/asymptote.md) | 4 linked sources |
| `barnard` | Bob Barnard (plugin `circuit-designers`) | [docs/circuit-designers/barnard.md](circuit-designers/barnard.md) | 10 linked sources |
| `berti` | Antonino Berti (plugin `circuit-designers`) | [docs/circuit-designers/berti.md](circuit-designers/berti.md) | 8 linked sources |
| `bowen` | Clive Bowen (plugin `circuit-designers`) | [docs/circuit-designers/bowen.md](circuit-designers/bowen.md) | 12 linked sources |
| `brawn` | Ross Brawn (plugin `circuit-designers`) | [docs/circuit-designers/brawn.md](circuit-designers/brawn.md) | 17 linked sources |
| `carsten` | Carsten Tilke (plugin `circuit-designers`) | [docs/circuit-designers/carsten.md](circuit-designers/carsten.md) | 19 linked sources |
| `craig-wilson` | Craig Wilson (plugin `circuit-designers`) | [docs/circuit-designers/craig-wilson.md](circuit-designers/craig-wilson.md) | 12 linked sources |
| `fabg` | FABG (plugin `circuit-designers`) | [docs/circuit-designers/fabg.md](circuit-designers/fabg.md) | 5 linked sources |
| `fernandez` | Óscar Fernández (plugin `circuit-designers`) | [docs/circuit-designers/fernandez.md](circuit-designers/fernandez.md) | 6 linked sources |
| `hellmund` | Tavo Hellmund (plugin `circuit-designers`) | [docs/circuit-designers/hellmund.md](circuit-designers/hellmund.md) | 9 linked sources |
| `hok` | HOK (plugin `circuit-designers`) | [docs/circuit-designers/hok.md](circuit-designers/hok.md) | 16 linked sources |
| `hugenholtz` | John Hugenholtz (plugin `circuit-designers`) | [docs/circuit-designers/hugenholtz.md](circuit-designers/hugenholtz.md) | 13 linked sources |
| `hughes` | Mark Hughes (plugin `circuit-designers`) | [docs/circuit-designers/hughes.md](circuit-designers/hughes.md) | 16 linked sources |
| `iedm` | iEDM (plugin `circuit-designers`) | [docs/circuit-designers/iedm.md](circuit-designers/iedm.md) | 13 linked sources |
| `klai` | Klai Juba Wald (plugin `circuit-designers`) | [docs/circuit-designers/klai.md](circuit-designers/klai.md) | 5 linked sources |
| `macdonald` | Drew MacDonald (plugin `circuit-designers`) | [docs/circuit-designers/macdonald.md](circuit-designers/macdonald.md) | 6 linked sources |
| `mirorivera` | Miró Rivera Architects (plugin `circuit-designers`) | [docs/circuit-designers/mirorivera.md](circuit-designers/mirorivera.md) | 7 linked sources |
| `noghes` | Antony Noghès (plugin `circuit-designers`) | [docs/circuit-designers/noghes.md](circuit-designers/noghes.md) | 9 linked sources |
| `peter-wright` | Peter Wright (plugin `circuit-designers`) | [docs/circuit-designers/peter-wright.md](circuit-designers/peter-wright.md) | 4 linked sources |
| `pinheiro` | Paulo Pinheiro (plugin `circuit-designers`) | [docs/circuit-designers/pinheiro.md](circuit-designers/pinheiro.md) | 9 linked sources |
| `populous` | Populous (plugin `circuit-designers`) | [docs/circuit-designers/populous.md](circuit-designers/populous.md) | 19 linked sources |
| `puricelli` | Piero Puricelli (plugin `circuit-designers`) | [docs/circuit-designers/puricelli.md](circuit-designers/puricelli.md) | 10 linked sources |
| `sanson` | Louis Romero Sanson (plugin `circuit-designers`) | [docs/circuit-designers/sanson.md](circuit-designers/sanson.md) | 6 linked sources |
| `schwantz` | Kevin Schwantz (plugin `circuit-designers`) | [docs/circuit-designers/schwantz.md](circuit-designers/schwantz.md) | 5 linked sources |
| `sicking` | Dean Sicking (plugin `circuit-designers`) | [docs/circuit-designers/sicking.md](circuit-designers/sicking.md) | 10 linked sources |
| `symonds` | Pat Symonds (plugin `circuit-designers`) | [docs/circuit-designers/symonds.md](circuit-designers/symonds.md) | 10 linked sources |
| `tilke` | Hermann Tilke (plugin `circuit-designers`) | [docs/circuit-designers/tilke.md](circuit-designers/tilke.md) | 17 linked sources |
| `wahl` | Peter Wahl (plugin `circuit-designers`) | [docs/circuit-designers/wahl.md](circuit-designers/wahl.md) | 8 linked sources |
| `whiting` | Charlie Whiting (plugin `circuit-designers`) | [docs/circuit-designers/whiting.md](circuit-designers/whiting.md) | 14 linked sources |
| `willshire` | Ben Willshire (plugin `circuit-designers`) | [docs/circuit-designers/willshire.md](circuit-designers/willshire.md) | 20 linked sources |
| `wurz` | Alexander Wurz (plugin `circuit-designers`) | [docs/circuit-designers/wurz.md](circuit-designers/wurz.md) | 14 linked sources |
| `zaffelli` | Jarno Zaffelli (plugin `circuit-designers`) | [docs/circuit-designers/zaffelli.md](circuit-designers/zaffelli.md) | 23 linked sources |
| `circuits` | Circuit references: 25 pages, one for each | [docs/circuits/](circuits/) | 742 sources, each with its date and licence |
| `butler` | Howard Butler (plugin `circuit-survey`) | [docs/circuit-survey/butler.md](circuit-survey/butler.md) | 24 linked sources |
| `circuit-inspector` | Circuit inspection: FIA procedure, survey accuracy standards (plugin `circuit-survey`) | [docs/circuit-survey/circuit-inspector.md](circuit-survey/circuit-inspector.md) | 14 linked sources |
| `footman` | Andy Footman, Q3D Studios (plugin `circuit-survey`) | [docs/circuit-survey/footman.md](circuit-survey/footman.md) | 14 linked sources |
| `gantelius` | Per Gantelius (plugin `circuit-survey`) | [docs/circuit-survey/gantelius.md](circuit-survey/gantelius.md) | 14 linked sources |
| `heilmeier` | Alexander Heilmeier (plugin `circuit-survey`) | [docs/circuit-survey/heilmeier.md](circuit-survey/heilmeier.md) | 12 linked sources |
| `schonberger` | Johannes L. Schönberger (plugin `circuit-survey`) | [docs/circuit-survey/schonberger.md](circuit-survey/schonberger.md) | 17 linked sources |
| `trackside` | Kerbs, run-off, barriers and fences: FIA and FIM documents, makers' papers (plugin `circuit-survey`) | [docs/circuit-survey/trackside.md](circuit-survey/trackside.md) | 27 linked sources |
| `bacinger` | Tomislav Bacinger, f1-circuits (plugin `open-data`) | [docs/open-data/bacinger.md](open-data/bacinger.md) | 11 linked sources |
| `dees` | Ian Dees, open Terrain Tiles (Tilezen) (plugin `open-data`) | [docs/open-data/dees.md](open-data/dees.md) | 11 linked sources |
| `godefroy` | Bruno Godefroy, OpenF1 (plugin `open-data`) | [docs/open-data/godefroy.md](open-data/godefroy.md) | 28 linked sources |
| `newell` | Chris Newell, Ergast; and Jolpica (plugin `open-data`) | [docs/open-data/newell.md](open-data/newell.md) | 27 linked sources |
| `olbricht` | Roland Olbricht, Overpass API for OpenStreetMap (plugin `open-data`) | [docs/open-data/olbricht.md](open-data/olbricht.md) | 58 linked sources |
| `schaefer` | Philipp Schaefer, FastF1 (plugin `open-data`) | [docs/open-data/schaefer.md](open-data/schaefer.md) | 34 linked sources |
| `f1-grid` | Drivers and teams: 34 pages, one for each | [docs/grid/](grid/) | 1540 sources, each with its date and licence |
| `fraser`       | Greig Fraser                                                           | [docs/designers/fraser.md](designers/fraser.md)             | 12 linked sources |
| `kimchi`       | Kim Chi                                                                | [docs/designers/kimchi.md](designers/kimchi.md)             | 16 linked sources |
| `lichtenstein` | Roy Lichtenstein                                                       | [docs/designers/lichtenstein.md](designers/lichtenstein.md) | 43 linked sources |
| `mclaren`      | McLaren Formula 1 team                                                 | [docs/designers/mclaren.md](designers/mclaren.md)           | 20 linked sources |
| `mcquarrie`    | Ralph McQuarrie                                                        | [docs/designers/mcquarrie.md](designers/mcquarrie.md)       | 11 linked sources |
| `mead`         | Syd Mead                                                               | [docs/designers/mead.md](designers/mead.md)                 | 14 linked sources |
| `mondrian`     | Piet Mondrian                                                          | [docs/designers/mondrian.md](designers/mondrian.md)         | 41 linked sources |
| `monet`        | Claude Monet                                                           | [docs/designers/monet.md](designers/monet.md)               | 43 linked sources |
| `partners`     | Organizations Anthropic sponsors, funds or partners with               | [docs/designers/partners.md](designers/partners.md)         | 34 linked sources |
| `raven`        | Raven                                                                  | [docs/designers/raven.md](designers/raven.md)               | 19 linked sources |
| `rwanda`       | The Rwanda circuit (African Grand Prix, Bugesera)                      | [docs/designers/rwanda.md](designers/rwanda.md)             | 70 linked sources |
| `trixie`       | Trixie Mattel                                                          | [docs/designers/trixie.md](designers/trixie.md)             | 20 linked sources |
| `vermette`     | Patrice Vermette                                                       | [docs/designers/vermette.md](designers/vermette.md)         | 10 linked sources |
| `williams`     | Williams (Formula 1 team)                                              | [docs/designers/williams.md](designers/williams.md)         | 25 linked sources |

**Clockmakers and watchmakers**

| Agent | Studied from | Research and citations | Sources |
| --- | --- | --- | --- |
| `breguet` | Abraham-Louis Breguet | [docs/clockmakers/breguet.md](clockmakers/breguet.md) | 25 linked sources |
| `clickspring` | Chris Budiselic (Clickspring) | [docs/clockmakers/clickspring.md](clockmakers/clickspring.md) | 42 linked sources |
| `daniels` | George Daniels | [docs/clockmakers/daniels.md](clockmakers/daniels.md) | 35 linked sources |
| `dufour` | Philippe Dufour | [docs/clockmakers/dufour.md](clockmakers/dufour.md) | 26 linked sources |
| `grimthorpe` | Edmund Beckett Denison, Lord Grimthorpe | [docs/clockmakers/grimthorpe.md](clockmakers/grimthorpe.md) | 13 linked sources |
| `harrison` | John Harrison | [docs/clockmakers/harrison.md](clockmakers/harrison.md) | 21 linked sources |
| `journe` | François-Paul Journe | [docs/clockmakers/journe.md](clockmakers/journe.md) | 19 linked sources |
| `lange` | Ferdinand Adolph Lange | [docs/clockmakers/lange.md](clockmakers/lange.md) | 22 linked sources |
| `philippe` | Adrien Philippe | [docs/clockmakers/philippe.md](clockmakers/philippe.md) | 14 linked sources |
| `pugin` | Augustus Pugin | [docs/clockmakers/pugin.md](clockmakers/pugin.md) | 15 linked sources |
| `smith` | Roger W. Smith | [docs/clockmakers/smith.md](clockmakers/smith.md) | 22 linked sources |
| `voutilainen` | Kari Voutilainen | [docs/clockmakers/voutilainen.md](clockmakers/voutilainen.md) | 32 linked sources |

If you're named here and want something corrected or removed, open an issue.

## Privacy

**Everything runs on your computer.** The only outside connection this project makes is Claude Code talking to Anthropic.

- The bridge only connects to the local server (`127.0.0.1`).
- No telemetry, accounts or cloud storage. bStats is off.
- Deploys and GitHub releases happen only when you ask.
- Logs in `app/logs/` stay local and are gitignored. That includes a copy of the server's log, with network addresses removed (`app/logs/minecraft/`).

Two things outside this project connect on their own, as for anyone running Minecraft:

- **The first start downloads the server** (Docker image, Paper, Geyser, Floodgate, mcpq) at pinned versions. The optional live-connection client comes from PyPI.
- **Minecraft checks accounts** with Mojang and Xbox Live.

Claude Code is a cloud service, so what Claude reads and writes goes to Anthropic.

**Sent to Anthropic** (besides what you let Claude Code send)

- players' gamertags
- positions in the world
- what Claude builds

**Not sent**

- No server password, network address or hosting login.
- Setup creates these without showing them to Claude.
- Claude Code can't read the settings or server files.

Anyone who joins should know their gamertag and actions pass through an AI service. For children, tell a parent.

## The fine print

- **Independent project.** An independent, open-source educational project, not associated with, endorsed by or supported by Anthropic, Microsoft or Mojang. Claude is a trademark of Anthropic; Minecraft is a trademark of Mojang and Microsoft.
- **Provided as is.** A proof of concept. No warranty, no support.
- **Your responsibility.** You're responsible for how you use Claude Code, Minecraft and your computer, including what Claude Code may run, your accounts, your network and anything you deploy.
- **Data from others.** Real places and circuits are built from others' data, credited here and fetched only on request into gitignored folders (none of it is in this repo):
  - map data © [OpenStreetMap](https://www.openstreetmap.org/copyright) contributors (ODbL); terrain from the Tilezen joerd sources via AWS Open Data; aerial imagery © Esri, Maxar, Earthstar Geographics and the GIS user community, used only as a guide to look at;
  - Formula 1 timing positions and car data from [OpenF1](https://openf1.org) (unofficial, CC BY-NC-SA 4.0: non-commercial use);
  - corners, marshal posts and pit loss from [MultiViewer](https://multiviewer.app)'s circuit data (unofficial);
  - centre lines and track widths from the [TUMFTM racetrack-database](https://github.com/TUMFTM/racetrack-database) (LGPL-3.0) and circuit outlines from [bacinger/f1-circuits](https://github.com/bacinger/f1-circuits) (MIT);
  - official circuit figures (lengths, sectors, speed trap, zones) read from the FIA's circuit maps at [fia.com](https://www.fia.com/documents), © Formula One World Championship Limited.
  Formula 1 and related marks belong to Formula One Licensing BV; this project is not affiliated with Formula 1, the FIA or any team.
- **No liability.** The author and this code aren't accountable for what happens when you use it. See the [license](../LICENSE).

## License

[MIT](../LICENSE). Use it however you like; keep the copyright notice.

© 2026 Nathan Verrill · [MIT License](../LICENSE) · [github.com/nathanverrill/craft-with-claude](https://github.com/nathanverrill/craft-with-claude)
