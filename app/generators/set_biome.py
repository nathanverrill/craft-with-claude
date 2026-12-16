"""Set a circuit's whole world box to one biome, tile by tile (grass, leaf and water colour, rain).

Run from app/: `python3 generators/set_biome.py <slug> <biome>`, e.g. `las_vegas desert`.
`fillbiome` refuses more than `max_block_modifications` cells at once, so the rule is raised
for the run and put back after. Biomes change no blocks, so builders working on the
same tiles are not disturbed; a chunk must be loaded, so each tile is force-loaded
for a moment (only chunks this script added are released).
"""

import json
import sys
from pathlib import Path

APP = Path(__file__).resolve().parents[1]
TILE = 128


def main(slug: str, biome: str) -> None:
    sys.path.insert(0, str(APP))
    from bridge.common import connect, load_env
    from bridge.placing import held_loaded
    load_env()
    x1, z1, x2, z2 = json.loads((APP / "builds" / slug / "frame.json").read_text())["world_box"]
    done = failed = 0
    with connect() as rcon:
        before = rcon.command("gamerule max_block_modifications").split()[-1]
        rcon.command(f"gamerule max_block_modifications {(TILE + 8) * (TILE + 8) * 384 + 1}")
        try:
            for x in range(x1, x2 + 1, TILE):
                for z in range(z1, z2 + 1, TILE):
                    xe, ze = min(x + TILE - 1, x2), min(z + TILE - 1, z2)
                    # only chunks this adds are released: a builder's loop may hold the same tile
                    cells = {(x, z), (xe, ze), (x, ze), (xe, z)} | \
                        {(cx, cz) for cx in range(x, xe + 1, 16) for cz in range(z, ze + 1, 16)}
                    for attempt in range(4):  # a busy server can take a while to load a tile
                        with held_loaded(rcon, cells, tries=300 * (attempt + 1)):
                            reply = rcon.command(f"fillbiome {x} -64 {z} {xe} 319 {ze} minecraft:{biome}")
                        if "not loaded" not in reply:
                            break
                    if "biome" in reply.lower() and not reply.lower().startswith(("too many", "unknown", "that position")):
                        done += 1
                    else:
                        failed += 1
                        print(f"tile at {x} {z}: {reply}", flush=True)
        finally:
            rcon.command(f"gamerule max_block_modifications {before}")
    print(f"{slug}: {done} tiles set to {biome}, {failed} failed; max_block_modifications back to {before}")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
