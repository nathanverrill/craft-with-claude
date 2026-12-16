"""Give a rider 5 blocks of air under low tunnels and bridges by lowering the way beneath (no agents).

Run from app/ with the server stopped:
    BRIDGE_OFFLINE=1 python3 generators/clearance_lower.py <spots.json> [--dry]

<spots.json> is {slug: [spot, ...]} with spots as `bridge clearance --json` writes them. For each
low cell (surface with `air` blocks over it, under 5) the surface block moves down by 5 - air,
leaving 5 of air; the way around the spot is eased down to it one block per block (a ramp a horse
and a walker can take), so no step is left at the mouth. Never lowered: a race surface. A spot
whose floor is black or grey concrete under a bridge, gantry or opening may be the lap itself, so
it is listed, not changed (tunnels are service roads under the track and are lowered).
Writes go through the offline region writer under the shared lock.
"""
import json
import sys
from collections import Counter, deque
from pathlib import Path

APP = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(APP))
NEED = 5
RACE = {"black_concrete", "gray_concrete"}
AIR = {"air", "cave_air", "void_air"}
PASS = AIR | {"short_grass", "tall_grass", "fern", "torch", "rail", "snow", "leaf_litter"}  # what a rider passes through


def base(name: str) -> str:
    return name.split("[")[0]


def plan(spot, world):
    """{(x, y, z): block} to lower one spot and ease its surroundings."""
    cells = {}
    low = {(x, z): (y, NEED - air) for x, y, z, air in spot["low_cells"] if air < NEED}
    for (x, z), (y, d) in low.items():
        floor = world.block(x, y, z)
        for k in range(d):
            cells[(x, y - k, z)] = "minecraft:air"
        cells[(x, y - d, z)] = "minecraft:" + floor
    # ease: way cells next to the spot drop by d - distance, so the mouth becomes a ramp
    seen = set(low)
    queue = deque((x, z, y, d) for (x, z), (y, d) in low.items())
    while queue:
        x, z, y, d = queue.popleft()
        if d <= 1:
            continue
        for nx, nz in ((x + 1, z), (x - 1, z), (x, z + 1), (x, z - 1)):
            if (nx, nz) in seen:
                continue
            seen.add((nx, nz))
            for ny in (y, y + 1, y - 1):  # the way may climb or fall a block
                if base(world.block(nx, ny, nz)) in PASS or base(world.block(nx, ny + 1, nz)) not in PASS:
                    continue
                drop = d - 1
                floor = world.block(nx, ny, nz)
                for k in range(drop):
                    cells[(nx, ny - k, nz)] = "minecraft:air"
                cells[(nx, ny - drop, nz)] = "minecraft:" + floor
                queue.append((nx, nz, ny, drop))
                break
    return cells


def main(argv):
    from bridge import anvil, offline
    from bridge.common import load_env
    from bridge.region import World
    load_env()
    dry = "--dry" in argv
    spots = json.loads(Path([a for a in argv if a != "--dry"][0]).read_text())
    listed = []
    for slug, items in spots.items():
        world, cells, kinds = World(offline.region_dir()), {}, Counter()
        for spot in items:
            floor = max(spot["below"], key=spot["below"].get)
            if spot["kind"] != "tunnel" and base(floor) in RACE:
                listed.append((slug, spot["kind"], spot["least_air"], spot["box"], floor))
                continue
            got = plan(spot, world)
            cells.update(got)
            kinds[spot["kind"]] += 1
        if cells and not dry:
            with offline.writing():
                writer = anvil.Writer(offline.region_dir())
                result = offline.place(writer, cells, name=f"{slug}: clearance lower", by="claude", record=False,
                                       say=f"{slug}: lower the way under low tunnels and bridges")
                writer.save()
            offline.log_put(f"{slug}: clearance lower", cells, result["seconds"], say=f"{slug}: clearance lower")
        print(f"{slug}: {'would change' if dry else 'changed'} {len(cells)} cells for {dict(kinds)}", flush=True)
    for row in listed:
        print("listed, not changed (floor may be the lap):", *row)


if __name__ == "__main__":
    main(sys.argv[1:])
