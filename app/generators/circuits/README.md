# F1 circuits: the code and plans that built them

> Craft with Claude · © 2026 Nathan Verrill · [github.com/nathanverrill/craft-with-claude](https://github.com/nathanverrill/craft-with-claude) · MIT License · Not affiliated with, endorsed by or supported by Anthropic, Microsoft or Mojang.

One folder per circuit (25: the 2027 calendar and Rwanda's proposed Bugesera circuit), copied from
`app/builds/<slug>/`, where the builds ran. Each holds what is needed to build the circuit again
with no AI: the generators and plans the builder agents wrote, not their output.

- `README.md`: the circuit's brief: area, heights, who built which layer, the landmarks.
- `frame.json`: where the circuit sits in the world and how map coordinates become blocks.
- `ground/`, `track/`, `buildings/`: each layer's generators (`gen.py`, `plan.py`, `tile.py`,
  `loop.py` and the like) and their small plan files.
- Finishing-pass scripts (`clearance_fix.py`, `edge_tiles.py`) and `clearance_notes.md`, where there are any.

Left out: the tile grids, logs, done lists and caches the builds produced, and the downloaded map,
terrain and photo data (`app/out/geo/`), which is fetched again rather than stored.

## Building a circuit again

1. Copy the folder to `app/builds/<slug>/`: the scripts expect to live there and keep their state beside them.
2. Fetch its data with `bridge geo` (the commands are in `docs/reference.md`; only with the person's go).
   OpenStreetMap changes over time, so a rebuild is close to the original, not identical.
3. Run the layers in order, ground, then track, then buildings, each as its README and scripts say,
   then the finishing passes (`generators/edge_restore.py`, `generators/clearance_lower.py`).

Some scripts hold absolute paths from the computer they were written on; adjust them for another machine.
Who wrote each script is in its circuit's README and in the credits (`bridge report --credits`).
