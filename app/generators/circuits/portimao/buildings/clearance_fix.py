#!/usr/bin/env python3
"""Portimão riding clearance, buildings (finishing pass, rage-portimao).

The pit building's garage doors (the pit lane side and the paddock side) and the
first-floor balcony over the apron left 4 blocks of air; `gen.py` now leaves 5. The
building tiles are not regenerated whole: this writes the pit building as one grid of
the cells it now has, for `bridge compare` against the world, and the fix grid that
compare writes (just the cells that differ) is what gets put.

Run from app/ (BRIDGE_OFFLINE=1 while the server is stopped):
    python3 builds/portimao/buildings/clearance_fix.py pits
then compare and put the fix as printed. A rebuild runs this after the buildings pass.
"""
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, os.getcwd())
sys.path.insert(0, str(Path(__file__).resolve().parent))
import plan as P  # noqa: E402
import gen as G  # noqa: E402
from bridge.cube import to_grid  # noqa: E402

HERE = Path(__file__).resolve().parent


def piece_grid(kind):
    for b in P.load():
        if b.kind != kind:
            continue
        for t in b.tiles():
            P.survey(*t)
        o = G.build(b)
        cells = {k: v[0] for k, v in o.blocks.items()}
        xs = [c[0] for c in cells]
        ys = [c[1] for c in cells]
        zs = [c[2] for c in cells]
        w, h, d = max(xs) - min(xs) + 1, max(ys) - min(ys) + 1, max(zs) - min(zs) + 1
        X, Y, Z = min(xs) + w // 2, min(ys), max(zs)
        local = {(x - X, y - Y, Z - z): blk for (x, y, z), blk in cells.items()}
        name = f"por_clearance_{kind}"
        path = HERE / f"{name}.grid.json"
        path.write_text(json.dumps(to_grid((w, h, d), local, name=name, origin=[X, Y, Z], facing="north"),
                                   ensure_ascii=False), encoding="utf-8")
        print(path.relative_to(P.APP.parent), len(cells), "cells, --at", X, Y, Z, "--facing north")


if __name__ == "__main__":
    for k in sys.argv[1:] or ["pits"]:
        piece_grid(k)
