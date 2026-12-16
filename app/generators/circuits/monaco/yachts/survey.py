"""Read the berths of Monaco's yachts from the saved world (rage-yachts). Run from app/.

    python3 -m builds.monaco.yachts.survey

Writes builds/monaco/yachts/berths.json: every yacht keralis placed (landmarks.yachts),
its footprint, the harbour water from the plan, and per column what the saved world
holds from y 55 to y 80 now: the old hull, water, or something else (a quay). Nothing
is fetched and nothing in the world is changed (one save-all flush).
"""
import json
import os
import subprocess
import sys
from pathlib import Path

from bridge import worlds
from bridge.common import load_env
from bridge.region import World

from ..buildings import landmarks as L

HERE = Path(__file__).resolve().parent
OUT = HERE / "berths.json"
Y0, Y1 = 55, 80


def main():
    subprocess.run([sys.executable, "-m", "bridge", "cmd", "save-all flush"], capture_output=True)
    load_env()
    world = World(os.environ.get("WORLD_REGION_DIR") or worlds.region_dir())
    water, piers = L.water_cells()
    ys = L.yachts()
    want = set()
    berths = []
    for b in ys:
        x, z, dx, dz, Ln, B, cells, hull, r = b.hull
        berths.append({"id": b.id, "x": x, "z": z, "dx": dx, "dz": dz, "L": Ln, "B": B, "hull": hull, "r": r,
                       "cells": [[c[0], c[1], u, v, half] for c, (u, v, half) in cells.items()]})
        for c in cells:
            for ax in range(-2, 3):
                for az in range(-2, 3):
                    want.add((c[0] + ax, c[1] + az))
        for k in range(-3, 1):  # the gap and the quay behind the stern
            for w in range(-B // 2 - 1, B - B // 2 + 1):
                want.add((x + dx * k - dz * w, z + dz * k + dx * w))
    cols = {}
    for (x, z) in sorted(want):
        col = []
        for y in range(Y0, Y1 + 1):
            col.append(world.block(x, y, z).removeprefix("minecraft:").partition("[")[0])
        cols[f"{x},{z}"] = col
    OUT.write_text(json.dumps({"y0": Y0, "berths": berths, "water": sorted(water), "cols": cols}))
    print(f"{len(berths)} berths, {len(cols)} columns -> {OUT}")


if __name__ == "__main__":
    main()
