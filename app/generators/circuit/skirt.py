"""Close the cliff faces beside a circuit's strip.

    PYTHONPATH=app python3 app/generators/circuit/skirt.py <slug> plan|write [--server-stopped] [--say ...]

The ground pass gives every column a shell from the scan's ground down to its lowest neighbour's
ground. Beside the road that neighbour is a strip column, whose scan ground is the hillside the road
was cut into, so where the road runs under a bank the bank's shell stops far above it and its face is
open: from the road you look into the dark under the hillside, and from above through to the void.
For every column within REACH blocks of the strip (and not in it), whose ground top stands more than
two blocks over the nearest strip column's top, this fills stone from under the ground's top block down
to that strip column's lowest block (not within TUNNEL_KEEP blocks of a tunnel: its openings look out).
Only air is filled, so buildings, trees and anything else stay.
"""
from __future__ import annotations

import argparse
import math
import os
import sys
from pathlib import Path

APP = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(APP), str(APP / "generators")]
from generators.circuit.common import Frame, Raster, say, write_pass  # noqa: E402
from generators.circuit.strip import load_mask  # noqa: E402

REACH = 30
TUNNEL_KEEP = 40   # beside a tunnel the outside is left as it is (its openings look out)


def world():
    here = os.getcwd()
    os.chdir(APP)
    from bridge.common import load_env
    load_env()
    from bridge.offline import region_dir
    from bridge.region import World
    w = World(Path(region_dir()).resolve())
    os.chdir(here)
    return w


def plan(slug: str) -> tuple[dict, dict]:
    f = Frame.load(slug)
    G = Raster.load(f, "ground")
    mask = load_mask(slug)
    w = world()
    want: dict[tuple[int, int], tuple[int, int]] = {}   # column -> (top of the fill, bottom)
    near_tunnel = set()
    for (x, z), (lo, hi, tun) in mask.items():
        if tun:
            for dx in range(-TUNNEL_KEEP, TUNNEL_KEEP + 1):
                for dz in range(-TUNNEL_KEEP, TUNNEL_KEEP + 1):
                    near_tunnel.add((x + dx, z + dz))
    edge = [(c, v) for c, v in mask.items()
            if any((c[0] + dx, c[1] + dz) not in mask for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)))]
    for (x, z), (lo, hi, tun) in edge:
        if tun:
            continue
        for dx in range(-REACH, REACH + 1):
            for dz in range(-REACH, REACH + 1):
                c = (x + dx, z + dz)
                if c in mask or c in near_tunnel:
                    continue
                g = G.at(*c)
                if math.isnan(g):
                    continue
                top = f.y(g)
                road_top = hi if not tun else lo + 2
                if top <= road_top + 2:
                    continue
                prev = want.get(c)
                bottom = min(lo, prev[1]) if prev else lo
                want[c] = (top - 1, bottom)
    cells = {}
    for (x, z), (top, bottom) in want.items():
        for y in range(bottom, top + 1):
            if w.block(x, y, z) == "air":
                cells[(x, y, z)] = "stone"
    return cells, {"columns": len(want), "cells": len(cells)}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("slug")
    ap.add_argument("action", choices=["plan", "write"])
    ap.add_argument("--server-stopped", action="store_true")
    ap.add_argument("--say", default="cliff faces closed beside the track")
    a = ap.parse_args()
    cells, fig = plan(a.slug)
    if a.action == "plan":
        say(f"skirt: {fig['columns']:,} columns, {fig['cells']:,} cells of stone", a.slug, fig, "skirt_plan")
        return
    f = Frame.load(a.slug)

    def cells_for(b):
        x1, z1, x2, z2 = b
        return {c: v for c, v in cells.items() if x1 <= c[0] <= x2 and z1 <= c[2] <= z2}

    r = write_pass(a.slug, f"{a.slug}-skirt", a.say, "claude", cells_for, f.box,
                   skills=["real-terrain"], sources=["IGN LiDAR HD (Etalab Open Licence 2.0)"],
                   server_stopped=a.server_stopped)
    say(f"skirt written: {r['cells']:,} cells", a.slug, r, "skirt_write")


if __name__ == "__main__":
    main()
