# Craft with Claude

Run Minecraft locally and build worlds with [Claude Code](https://claude.com/claude-code).

Join the world in your Minecraft client, then tell Claude what you want in plain English: "build a stone castle on that hill", "put a glowing arch in front of me". Claude places the blocks while you watch. Java and Bedrock players (phones, tablets, consoles) can all join the same world.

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
    Claude-->>You: "Built a glowstone arch 10 blocks south of you."
```

## Getting started

What this assumes:

- You have [Claude Code](https://claude.com/claude-code) installed and signed in. It is what does the building.
- You have [Docker](https://www.docker.com/products/docker-desktop/) installed and running. The Minecraft server runs inside it.
- You have Python 3.10 or newer. Deploying also needs `lftp` (`brew install lftp`).
- You own Minecraft (Java or Bedrock) to join the world.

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

| Player | How to join |
| --- | --- |
| Java Edition 26.3 | Add server `localhost` (add `:JAVA_PORT` if you changed it from 25565) |
| Bedrock on phone, tablet or Windows | Add server with your computer's LAN IP, port `19132` |
| Xbox and other consoles | Through a friend account, see below |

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

The friend account is whichever one signs in with the code; nothing about it is stored in this repo. To switch accounts, delete `server/plugins/Geyser-Spigot/extensions/mcxboxbroadcast/cache.json` and restart to get a new code.

## Dev and production

```mermaid
flowchart LR
    subgraph dev["Your computer (dev)"]
        build["Build with Claude<br/>and any build tools you like"] --> world["World files<br/>server/world*"]
    end
    world -->|"/deploy<br/>dry run, confirm, upload"| apex["Apex MC Hosting (production)<br/>Paper + Geyser + Floodgate"]
    apex --> players["Java and Bedrock players"]
```

Only world files are deployed, so anything you build with ends up as ordinary blocks. `/deploy` in Claude Code shows what would change and asks before uploading; the script also downloads a backup of the remote world first.

## Commands

```sh
python3 -m bridge builds                              # list parametric builds
python3 -m bridge build eiffel height=120 --distance 20
python3 -m bridge pose                                # where am I?
python3 -m bridge cmd "time set day"                  # any server command
scripts/backup.sh                                     # archive the world to backups/
scripts/deploy.sh --dry-run                           # preview an Apex deploy
docker compose down                                   # stop the server
python3 -m pytest                                     # run the tests
```

## Layout

About 430 lines of Python and shell, standard library only.

- `docker-compose.yml`: the server. Its data lives in `server/` (gitignored).
- `patches/geyser.json`: the Geyser settings Bedrock needs when running in Docker.
- `bridge/`: RCON client, geometry and build generators.
- `scripts/`: world backup and Apex deploy.
- `CLAUDE.md`, `.claude/`: instructions, permissions and the `/deploy` command for Claude Code.

## Security

- **No secrets in the repo.** Passwords and host details live in `.env`; world data, plugin keys and sign-in tokens live in `server/`. Both are gitignored.
- **RCON is the admin door, and it only opens on your own computer.** It is bound to `127.0.0.1` and protected by `RCON_PASSWORD`. Never forward that port.
- **The game ports are open to your local network only.** Nothing is reachable from the internet unless you forward ports on your router. Don't, unless you mean to host publicly.
- **Accounts are checked.** Java players are verified by Mojang and Bedrock players by Xbox Live.
- **No third-party Python packages.** The bridge only accepts numbers, block ids and player names as input, so nothing else can be slipped into a server command.
- **Deploys are never automatic.** Claude Code must ask before running the deploy script.
- **Downloads are pinned.** The server image, the Paper build and the Geyser/Floodgate plugins are fixed to exact versions in `docker-compose.yml`, so a start never pulls in something new on its own. Update them deliberately, together.

## License

[MIT](LICENSE). Use it however you like; keep the copyright notice so the credit stays with it.
