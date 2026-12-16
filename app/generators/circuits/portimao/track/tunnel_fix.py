"""Portimão service tunnels at 5 blocks of air (finishing pass, rage-portimao).

The tunnels under the lap were carved with 4 of air; `plan.py` now carves 5 (the roof
stays right under the track, at its real height, and the floor goes one block deeper,
the ramps one step longer). The track tiles are not put whole again (a whole track tile
clears the air over the road and would cut later work), so this writes just the tunnel
cells, one grid per tunnel, for `bridge put` and `bridge compare`.

Run from app/ after `plan.py` (offline: BRIDGE_OFFLINE=1):
    PYTHONPATH=$PWD:$PWD/builds/portimao/track python3 builds/portimao/track/tunnel_fix.py
"""
import json
from pathlib import Path

import plan as PL
from bridge.cube import to_grid

OUT = Path(__file__).resolve().parent / "tiles"
# the two tunnels in the plan's carve (the culverts carve nothing new)
BOXES = {"south_service": (-8600, -8520, 13730, 13800), "pit_exit": (-9015, -8920, 13815, 13855)}


def main():
    p = PL.load()
    for name, (x1, x2, z1, z2) in BOXES.items():
        cells = {k: b for k, b in p.carve.items() if x1 <= k[0] <= x2 and z1 <= k[2] <= z2}
        lo = min(k[1] for k in cells)
        hi = max(k[1] for k in cells)
        w = x2 - x1 + 1
        w += w % 2
        origin = [x1 + w // 2, lo, z2]
        local = {(x - origin[0], y - lo, z2 - z): b for (x, y, z), b in cells.items()}
        grid = to_grid((w, hi - lo + 1, z2 - z1 + 1), local, name=f"portimao_tunnel_{name}",
                       origin=origin, facing="north")
        path = OUT / f"portimao_tunnel_{name}.grid.json"
        path.write_text(json.dumps(grid, ensure_ascii=False), encoding="utf-8")
        print(path, len(cells), "cells, --at", *origin, "--facing north")


if __name__ == "__main__":
    main()
