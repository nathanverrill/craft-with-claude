# Logging

> Craft with Claude · © 2026 Nathan Verrill · [github.com/nathanverrill/craft-with-claude](https://github.com/nathanverrill/craft-with-claude) · MIT License · Not affiliated with, endorsed by or supported by Anthropic, Microsoft or Mojang.

The bridge and the Minecraft server each keep their own log of what happens. They share nothing, so
one can be checked against the other. Both stay on this computer and are gitignored.

| | Application (the bridge) | Minecraft server |
| --- | --- | --- |
| Where | `app/logs/` | `app/server/logs/` (`latest.log`; Paper's default is to compress each finished log beside it as `YYYY-MM-DD-N.log.gz`), copied with addresses removed to `app/logs/minecraft/`, and `docker compose --project-directory app logs mc` |
| Format | JSON lines (`events.jsonl`, `blocks.jsonl`, `turns.jsonl`, `worlds.jsonl`) | Paper's text log, `[HH:MM:SS INFO]` |
| Times | UTC, ISO 8601 with milliseconds (`YYYY-MM-DDTHH:MM:SS.mmmZ`) | UTC (`TZ: UTC` in `docker-compose.yml`); the date is in the archive's name |
| Archives | kept as they are; nothing rotates or deletes them | Paper compresses each finished log into `logs/`; the container's own copy keeps the last 10 files of 20 MB, which mcpq's debug lines fill in a few busy hours; `app/logs/minecraft/` keeps every log |

## The copy in `app/logs/minecraft/`

The server's folder is closed to Claude Code, and the container's copy rotates, so the bridge
copies the server's log out: each finished `YYYY-MM-DD-N.log.gz` once, and `latest.log` from where
the last copy stopped (whole lines only). Every IPv4 and IPv6 address, with its port, becomes
`<address>` (a four-part version number such as a Java build can be caught too); player names stay.
It runs when each turn ends (the Stop hook's `bridge stats collect`) and on `python3 -m bridge logs`.
Read the server log there, not through `docker compose logs`.

## What the server records on its own

Two game rules decide it, and the bridge sets both when a status bar starts:

- `send_command_feedback false`: no `[Rcon: ...]` lines in chat.
- `log_admin_commands true`: the same lines go to the server log instead. (Vanilla sends them to
  operators' chat only while `send_command_feedback` is on, and to the log while `log_admin_commands`
  is on, so the two are independent.) Earlier versions of the bridge turned this off; it never does now.

What reaches the server log, checked against the running server (Paper 26.3 build 273):

| Activity | In the server log? |
| --- | --- |
| Players joining, leaving, chatting, dying | Yes |
| RCON connections | Yes, as "Thread RCON Client ... started" with no command |
| `setblock` over RCON | Yes: "Changed the block at x, y, z" |
| `fill` over RCON | Only the result: "Successfully filled N block(s)", with no coordinates |
| Other RCON commands that change something (`gamerule`, `bossbar`, `tp`, `give`) | Yes, as the result text |
| RCON commands that only read (`list`, `time query`) | No |
| Blocks placed over the live connection (mcpq), which is most builds | Yes, because mcpq's debug lines are on (`app/patches/mcpq.json`): each call's block type and every position, with no request id. Without debug, no |
| `bridge undo` (also sent over mcpq) | The same: as mcpq debug lines |
| Structure placement (`bridge place`) | Not tested; `place template` over RCON prints a result line. `bridge put` of a .nbt goes over mcpq like any grid |
| Entities (mobs, the beacon) | Deaths and teleports of players only; spawns by command show as the result text |
| Water, fire, growth, explosions | No |

The command text itself is never in the server log for RCON: only what the command answered.

## CoreProtect

CoreProtect (a plugin that records block, entity and container changes in a database) was
investigated and **not installed**:

- **Paper 26.3 is not supported by a public release.** The newest on Modrinth and Hangar, 24.1
  (2026-09-24), lists Minecraft 1.16.5 to 26.2. Its maintainer said on 2026-10-24 that the code
  base supports 26.3 and that the compiled build (v25) is on the project's Patreon; the README
  links `coreprotect.net/latest` for 26.3. Nothing was downloaded or run.
- **It logs by listening to Bukkit events** (`BlockPlaceEvent`, `BlockBreakEvent`, explosions,
  burning, fading, spreading, pistons, entity and container listeners). Its only command listener is
  `PlayerCommandPreprocessEvent`, so it sees commands typed by players and none from RCON or the
  console. By how it is built, it would not see `fill` or `setblock` run from RCON, blocks the mcpq
  plugin sets through the server's API, or the bridge's undo, because none of those fire the player
  events it listens for. It has an API for other plugins to log changes (`BlockAPI`); neither the
  bridge nor mcpq calls it. This is from reading its source, not from running it.
- To test it for real, it would need the 26.3 build and a server restart (which disconnects the
  player).

## Matching the two logs

Every request has a four-character id (`#a1b2`), made when its status bar starts. It is in the
bar's name, so the server log shows it when the bar is created and removed ("Created custom bossbar
[Claude: Build a tower #a1b2]"), and it is the `req` field on every line of the bridge's
`events.jsonl` and `blocks.jsonl` while the request is open. Join on it, then on the time.
Commands sent outside a request have no id. The id is on the bars only, not in chat.

Each Claude Code run (the session at the computer, and each phone request's `claude -p`) has its
own status, so several requests can be open at once, each with its own id. A run's bars are named
after it (`craft:pid1234_build`, `craft:phone12_agent_scar`; a run with no `claude` process above
it keeps `craft:build`), and the sidebar (`scoreboard` objective `cwc`) has one line per open
request, named with its words and id. Both are display only, and show in the server log as
RCON commands like the bars.

A finished build's credit lectern is logged as a `credits` line in `events.jsonl` (the build's
number and where the lectern went, or the error); the server log shows its `setblock`, book
text included.

## What cannot be recorded independently

- Which request placed a block over the live connection: the server log has the block and position (mcpq debug) but no request id; the bridge's `blocks.jsonl` has both. Once both were recording every block, the two agreed block for block.
- The text of RCON commands: only the bridge's `blocks.jsonl` and `events.jsonl` have it.
- Anything a player does is in the server log, but not in the bridge's.

## Private information

The server log holds player names and, when a player joins, their network address; the bridge's
`events.jsonl` holds prompts as typed. Neither is committed, neither is sent anywhere, and Claude
is told not to read `app/server/` (see `CLAUDE.md`). Read the server log in `app/logs/minecraft/`,
where addresses are already removed.
