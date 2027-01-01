# When players can't join

> Craft with Claude · © 2026 Nathan Verrill · [github.com/nathanverrill/craft-with-claude](https://github.com/nathanverrill/craft-with-claude) · MIT License · Not affiliated with, endorsed by or supported by Anthropic, Microsoft or Mojang.

What went wrong with Bedrock joins on the local server at the end of December 2026, what fixed it, and what to
check next time. Seen on a Mac with Docker Desktop 4.79.0, Geyser 2.12.2 and MCXboxBroadcast 167.

## Check in this order

1. **The address.** Run `python3 -m bridge setup`. If it says the address changed, wait until nobody is online and run
   `docker compose --project-directory app up -d`. A plain restart keeps the old address.
2. **The server log, for a real failed join.** Find the matching row below.
3. **Whether replies leave the computer** (Mac): `netstat -anbv -p udp | grep 19133`, on the `com.docker` line. The
   first byte count is traffic in, the second is traffic out.
4. **Java players:** the port. It is `JAVA_PORT` in `app/.env`, 25565 unless changed.

| The log says, after a failed join | Bytes on 19133 | Cause |
|---|---|---|
| "Failed to relay offer ... connection refused" | | The broadcast has an old address (problem 1) |
| "no network path to this server was found" | none in | Players are given an old address (problem 2) |
| "no network path to this server was found" | in, but none out | Docker loses the replies (problem 3) |
| Nothing at all | | The join never reached the server: is the friend account online? |

On an Xbox, problems 2 and 3 both show the error code **"Door"**.

## The three problems

**1. The Xbox broadcast pointed at an old address.** The friend account looked online, but joining failed while
connecting to the address directly worked.
*Fix:* `app/patches/mcxboxbroadcast.json` sets the broadcast's address and port to `auto`, so it finds the server itself.

**2. Geyser gave players an old address.** The router gave the Mac a new address while the server was running. The
server reads its address only when its container is created, so it kept giving out the old one. An iPhone still got in,
after about 15 seconds; the Xbox did not. The phone probably used a connection the server opened out to it.
*Fix:* step 1 above. `bridge play` checks and sets the address each time it starts the server; a change while the
server is up is still a to-do (below).

**3. Docker Desktop lost the server's replies.** With the address right, the Xbox's traffic reached Minecraft and
Minecraft answered, but no reply left the Mac. Docker's setting **Use kernel networking for UDP** was on, which sends
replies out another way, and here they were lost.
*Fix:* turn that setting off in Docker Desktop (Settings, under Resources > Network in some versions), then
Apply & restart. The next Xbox join worked, on the normal ports with nothing extra running.

Problems 2 and 3 were there together, so fixing one alone still gave "Door".

## If Docker will not restart

Docker Desktop twice stopped with "Invalid virtual machine configuration. The storage device attachment is invalid."
Its disk file was fine both times. Choose **Quit** and open Docker again (or `docker desktop stop`, then
`docker desktop start`). **Never choose "Reset to factory defaults"**: it erases every container and volume.

## What it was not

- **The Mac's Local Network permission for Docker.** Turning it on and restarting Docker changed nothing.
- **The compose file.** The Minecraft ports had not changed since the first commit.
- **The Geyser and broadcast updates of 12 December.** The failures first appear in the log after them, but the
  same versions work now.

## To do

- **The address changes while the server is up.** Nothing notices by itself. The same goes for a server that Docker
  starts again on its own, after the Mac or Docker restarts: it keeps the address it had. Until this is built, run
  `python3 -m bridge setup` whenever someone can't join, and recreate the server if it says the address changed.
  Reserving the address in the router was considered and decided against.

## Not explained

- When the Docker setting was turned on, and why joins in early December worked.
- Why the iPhone could get in by another way and the Xbox could not.

## Lessons

- Start from a real failed join and compare it with a good one. A home-made test kept passing because it looked up the
  current address itself, while the players were being given the old one.
- Change one thing at a time. A temporary relay program hid problem 3 while problem 2 was being fixed; it has been removed.
- Before restarting, check that nobody is playing.
