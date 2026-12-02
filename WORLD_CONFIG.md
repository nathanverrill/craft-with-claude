# World config

The designer and builder agents in `.claude/agents/` know their craft and
nothing about this world. This file holds the world. The `world-check`
agent holds every designed build to it, and its rules win over any
brief or technique.

## The world

- Paper 26.3, creative, one overworld. Java players join directly;
  Bedrock players (phones, tablets, consoles) join through Geyser and
  Floodgate.
- Local is where building happens. Apex is production and receives the
  world files only.

## Rules that override any technique

- **Ordinary blocks only.** A build is finished when it is blocks in the
  world file. Nothing may depend on a datapack, plugin, command block,
  function or scoreboard at runtime.
- **No entities as detail.** No armor stands, item frames, display
  entities, boats or leashed mobs. Use a block-only substitute and note it.
- **It must read on Bedrock.** Avoid tricks that only render on Java
  (debug-stick states, light blocks as invisible lamps, structure voids).
  When unsure a block or state shows the same through Geyser, pick a
  plainer one and note it.
- **No written text.** Generated commands cannot carry sign or book
  text. A sign made of blocks is fine.
- **Fire and fluids.** Fire spread is off in this world
  (`fire_spread_radius_around_player 0`), so fire is decoration. Water
  and lava flow when placed: contain every source, and never let lava
  touch anything flammable.
- **Leaves.** Place leaves as `persistent=true` so they do not decay.
- **Stay in the surveyed box.** A build changes nothing outside the
  area that was surveyed for it, and nothing behind the player.
- **Do not build over other builds.** If the survey shows blocks that
  are not natural terrain or trees, stop and ask before covering or
  clearing them.
- **Back up first.** Run `app/scripts/backup.sh` before a build that clears,
  reshapes terrain or covers more than about 50 blocks in any direction.
- **Deploys.** Nothing goes to Apex without the user's explicit go,
  through `/deploy`.

## Conventions

- **Survey:** `python3 -m bridge survey --distance N --width W --depth D --name <name>`
  writes `app/out/<name>.json` and two pictures. Read the pictures.
- **Scenes:** a builder writes `app/builds/<name>/<name>.scene.json` (the
  `app/builds/` folder is gitignored: builds are not part of the repo), a
  definition of what goes where, never code. `python3 -m bridge scene <file>
  --site app/out/<site>.json` builds it with the tested parts engine, which
  refuses a scene that would let water escape. `bridge scene --ops` lists the
  steps; examples are in `app/generators/scenes/`. A step the engine lacks is
  added to `app/generators/scene.py` with a test, not written by the builder.
- **Running:** `python3 -m bridge scene <file> --site app/out/<name>.json --dry-run`,
  then the same without `--dry-run`. Only plain `fill` and `setblock` commands
  with whole-number positions reach the world.
- **Passes:** a builder runs its generator after every pass (shape, then
  roofs or water, then detail, then planting), not once at the end, so
  the build can be watched as it grows. The backup is taken before the
  first pass.
- **Quiet chat:** the status sets `send_command_feedback` and `log_admin_commands` to false so RCON commands don't print "[Rcon: ...]" lines in chat. They are saved with the world, so they reach Apex on deploy; that is harmless but intended.
- **Status:** `bridge build`, `spec` and `run` show a beacon floating over the build and a boss bar counting blocks placed while they work, then a line in chat and a sound, and remove the beacon and bar afterwards. The beacon only uses empty cells, so it leaves nothing behind.
- **Placing:** each pass rises layer by layer (air cleared top down, solids bottom up, then water, then plants), over the live connection when it is there and over RCON otherwise. Either way the result is ordinary blocks.
- **Undo:** builds made through the bridge are listed by `bridge list` and can be put back with `bridge undo` (blocks only, up to 400,000 changed cells). Each world version has its own list and snapshots, in `app/builds/.worlds/<world>/`, which is gitignored and never deployed.
- **Saving:** when a build is finished, `python3 -m bridge export <name> X1 Y1 Z1 X2 Y2 Z2`
  saves the box as `app/builds/<name>.nbt`, a vanilla structure file;
  `python3 -m bridge place <name> X Y Z` puts it back.
- **Order within a build:** solids, then carved air, then fluids, then
  decoration, each as its own `cell_commands` call, so nothing is
  placed before what supports it.

## Checks

1. `python3 -m bridge run app/out/<name>.txt --dry-run` accepts every command.
2. `cd app && python3 -m pytest` passes if a generator or the bridge changed.
3. After the build, survey the same box again under a new name and look
   at the top and front pictures against the brief.
