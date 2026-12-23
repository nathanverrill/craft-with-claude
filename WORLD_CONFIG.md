# World config

> Craft with Claude · © 2026 Nathan Verrill · github.com/nathanverrill/craft-with-claude · MIT License · Not affiliated with, endorsed by or supported by Anthropic, Microsoft or Mojang.

The designer and builder agents in `.claude/agents/` know their craft and
nothing about this world. This file holds the world. Its rules win over
any brief or technique and bind every build, however it is made. The
bridge enforces those marked *(enforced)*: it refuses or fixes them for
every `build`, `spec`, `run` and `put` (`world_block` in
`app/bridge/geometry.py`), and updates block names the game no longer
knows (`chain` to `iron_chain`). The rest are kept by whoever builds; the
`world-check` agent can review a build against them.

## The world

- Paper 26.3, creative, one overworld. Java players join directly;
  Bedrock players (phones, tablets, consoles) join through Geyser and
  Floodgate.
- Local is where building happens. Apex is production and receives the
  world files only.

## Rules that override any technique

- **Ordinary blocks only.** A build is finished when it is blocks in the
  world file. Nothing may depend on a datapack, plugin, command block,
  function or scoreboard at runtime. *(enforced: generated commands can
  only be plain `fill` and `setblock`, and command blocks are refused)*
- **No entities as detail.** No armor stands, item frames, display
  entities, boats or leashed mobs. Use a block-only substitute and note it.
  *(enforced for generated builds: they cannot summon)*
- **It must read on Bedrock.** Avoid tricks that only render on Java
  (debug-stick states, light blocks as invisible lamps, structure voids;
  the last two are refused *(enforced)*).
  When unsure a block or state shows the same through Geyser, pick a
  plainer one and note it.
- **The circuit reservation is a no-build zone.** A world can hold a circuit
  reservation: every column where a car may drive or stand (circuit, pit
  lane, garages, other vehicle areas) and a one-block perimeter round them,
  over the world's whole height. Its coloured marker blocks and glass only
  show it; the mask is the rule (`python3 -m bridge reserved [X1 Z1 X2 Z2]`).
  Nothing is built, cleared or planted in it, and nothing is cut to fit
  beside it: check a structure's footprint first, and redesign, move or
  list it as a conflict. Tunnels, bridges and gantries over or under the
  circuit wait for a later pass with its own clearance rules. *(enforced:
  every bridge write that touches a reserved column is refused whole)*
- **Write only the surface and what holds it up.** Place the blocks people
  see and walk on, and the few beneath that a surface feature needs (a
  filler under the surface block, foundations, a bridge's piers, the walls
  and roof of a tunnel). Never fill solid rock down to bedrock or under
  hollow ground just to make it solid: it is billions of blocks nobody sees.
  Where an offline-written chunk would leave a void below the surface, let
  the server generate the chunk first, or close it with one thin layer, not
  a deep fill.
- **Written text where it is accurate.** Real places carry real words: names
  painted on the ground (a geoglyph, a track's name), sponsor boards, signs
  and lettering on buildings. Build them where the real place has them, true
  to their words, script and colours, not invented. Lettering made of blocks
  is always fine. Generated commands still cannot carry sign or book text
  (a sign block's own text needs bridge support not yet built). The bridge's
  credit lectern is its own: builders never write it. *(enforced: sign and
  book text in commands is refused)*
- **Fire and fluids.** Fire spread is off in this world
  (`fire_spread_radius_around_player 0`), so fire is decoration. Water
  and lava flow when placed: contain every source, and never let lava
  touch anything flammable.
- **Leaves.** Leaves are placed as `persistent=true` so they do not decay.
  *(enforced: added if missing)*
- **What stands on what.** No carpet or flowers on a vertical face; no
  plants on water except `lily_pad`.
- **Nothing floats.** Every block joins the ground through blocks that
  touch face to face: a roof through its walls or posts, a boom through
  its mast, a lamp through its chain or bracket, a bridge through its
  piers. Touching at an edge or corner does not count, and air, water and
  light blocks hold nothing up. Boats and pontoons on water are the one
  exception. When something is removed, remove what it held up too.
  Check it in the saved world: `PYTHONPATH=app python3
  app/generators/floating.py [--box X1 Z1 X2 Z2]` lists every floating
  group (tree crowns that touch only at an edge are listed apart).
- **Too tall for the world.** A real building taller than the world allows is cut to a flat,
  walkable roof no higher than y 316 (air at 317 and 318), and the cut is recorded with its real
  height. Never squash a map sideways to make height fit.
- **Room to ride under.** Anything a person would expect to pass under must
  clear a player on a horse: at least **5 blocks of air** over the surface
  below, across the whole width that is used. That covers gantries, bridges,
  footbridges and overpasses over a track, road, path or pit lane; tunnels
  and culverts that carry a path or road; arches; gateways; and the openings
  of garages, stables and barns. Where the real thing is higher, use its real
  height. Check it in the saved world (`bridge column` under the structure),
  not by eye.
- **Track blocks are for tracks only.** The blocks named in
  `app/generators/track_blocks.json` (asphalt, racing line, white paint,
  red kerb, the buried centre-line marker, pit lane) are laid only on a
  race track's surface, by `app/generators/track_paint.py` from the
  circuit's measured track model. Nothing else uses them: not ground,
  car parks, roads, buildings or aerial-photo colours. A track can then be
  found, measured and replayed from its blocks alone. To change one, change
  the file and paint again; `"racing_line": "off"` lays the line as asphalt.
  *(checked: `app/generators/block_census.py` lists where each is used)*
- **Beacons cleared when a build is done.** A finished build leaves no
  status beacon behind: no `beacon`, the iron base under it or the stained
  glass over it. After the last pass, look for any in the build's box and
  remove them.
- **Build where asked.** Underground, behind the player, over or into other
  builds: wherever the request says. Keep to the cube the build was given.
  Backups and `bridge undo` make mistakes cheap, so don't stop to ask.
- **Back up first.** Run `app/scripts/backup.sh` before a build that clears,
  reshapes terrain or covers more than about 50 blocks in any direction.
- **Deploys.** Nothing goes to Apex without the user's explicit go,
  through `/deploy`.

## Conventions

- **Cubes:** a builder gets its cube (spot, facing, size) and what it holds
  now (`python3 -m bridge cube`), writes the blocks it should hold as a grid
  in `app/builds/<name>/` (gitignored: builds are not part of the repo) or a
  structure `.nbt`, and places it with `python3 -m bridge put`. The format is
  in `app/bridge/cube.py`. `python3 -m bridge compare` checks a put against
  the world, cell by cell.
- **Passes:** a builder puts its grid after every pass (shape, then
  roofs or water, then detail, then planting), not once at the end, so
  the build can be watched as it grows. The backup is taken before the
  first pass.
- **Quiet chat:** the status sets `send_command_feedback` to false, so RCON commands don't print "[Rcon: ...]" lines in chat, and `log_admin_commands` to true, so they still reach the server log. Both are saved with the world, so they reach Apex on deploy; that is harmless but intended.
- **Undo:** each world version keeps its build list and undo snapshots in
  `app/builds/.worlds/<world>/`, which is gitignored and never deployed.
- **Saving:** every grid that is put is saved as `app/builds/<name>.nbt`, a
  vanilla structure file, with later passes of the same build added to it;
  `python3 -m bridge export` saves any other box of the world the same way.

## Checks

1. For a command file, `python3 -m bridge run app/out/<name>.txt --dry-run` accepts every command.
2. `cd app && python3 -m pytest` passes if a generator or the bridge changed.
3. After each put, `python3 -m bridge compare <grid> --at X Y Z --facing F`
   finds every cell that is not as the grid says and writes a grid of just
   those cells to put again.
4. After the build, survey the same box again under a new name and look
   at the top and front pictures against the brief.
