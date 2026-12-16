"""Generate the land just outside circuits' world boxes, so edge tiles can be checked offline.

Run from app/ with the server up: `python3 generators/edge_rings.py <slug> [<slug> ...]`.
For each circuit it force-loads a ring of chunks one chunk wide along the outside of its
world box, a stretch at a time, waits until the game has them loaded (which generates
them), then releases exactly what it added. Afterwards the land beside every edge tile
exists in the saved world, and `compare` can be run against it with the server stopped.
"""
import json
import sys
import time
from pathlib import Path

APP = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(APP))
STRETCH = 24  # chunks force-loaded at once


def ring(box):
    x1, z1, x2, z2 = box
    cx1, cz1, cx2, cz2 = (x1 >> 4) - 1, (z1 >> 4) - 1, (x2 >> 4) + 1, (z2 >> 4) + 1
    cells = []
    for cx in range(cx1, cx2 + 1):
        cells += [(cx, cz1), (cx, cz2)]
    for cz in range(cz1 + 1, cz2):
        cells += [(cx1, cz), (cx2, cz)]
    return cells


def main(slugs):
    from bridge.common import connect, load_env
    load_env()
    with connect() as rcon:
        already = rcon.command("forceload query")
        for slug in slugs:
            box = json.loads((APP / "builds" / slug / "frame.json").read_text())["world_box"]
            chunks = ring(box)
            t0, slow = time.time(), 0
            for i in range(0, len(chunks), STRETCH):
                part = chunks[i:i + STRETCH]
                added = [c for c in part if f"[{c[0]}, {c[1]}]" not in already]
                for cx, cz in added:
                    rcon.command(f"forceload add {cx * 16} {cz * 16}")
                for cx, cz in part:
                    for _ in range(600):
                        if rcon.command(f"execute if loaded {cx * 16} 64 {cz * 16}").startswith("Test passed"):
                            break
                        time.sleep(0.1)
                    else:
                        slow += 1
                for cx, cz in added:
                    rcon.command(f"forceload remove {cx * 16} {cz * 16}")
            rcon.command("save-all flush")
            print(f"{slug}: {len(chunks)} ring chunks generated in {time.time() - t0:.0f}s"
                  + (f", {slow} slow to load" if slow else ""), flush=True)


if __name__ == "__main__":
    main(sys.argv[1:])
