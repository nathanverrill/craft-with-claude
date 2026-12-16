"""Las Vegas edge tiles (rage-las_vegas, finishing pass 2026-12-13; Madring's and Lusail's script, offline).

    BRIDGE_OFFLINE=1 PYTHONPATH=. python3 builds/las_vegas/edge_tiles.py [I,J ...]

Run from app/ with the server stopped. The border tiles were written while the land outside had
never been generated; generators/edge_rings.py has since generated a ring outside the box, and its
trees and ores could spill a few blocks in. For every edge tile (first and last tile row and column,
128-block tiles from the box's north-west corner) this stacks the tile's grids in build order -
ground, trunks, crowns, track, buildings, then the clearance fix's patches (a later layer wins a
cell) - compares the stack with the world, puts the diff `compare` writes within NEAR blocks of the
box edge (where the outside land could spill in; differences further in are counted, not put:
they are later passes, not spill), and compares again. Nothing is force-loaded.
"""
import json
import os
import subprocess
import sys
import time
from pathlib import Path

from bridge.cube import read_grid, to_grid

APP = Path(__file__).resolve().parents[2]
ROOT = APP.parent
LV = APP / "builds/las_vegas"
F = json.load(open(LV / "frame.json"))
BX1, BZ1, BX2, BZ2 = F["world_box"]
TILE = 128
NI, NJ = (BX2 - BX1) // TILE + 1, (BZ2 - BZ1) // TILE + 1
BY = "rage-las_vegas"
NEAR = 16
ENV = {**os.environ, "BRIDGE_OFFLINE": "1", "PYTHONPATH": str(APP)}


def bridge(*args):
    return subprocess.run([sys.executable, "-m", "bridge", *args], cwd=ROOT, capture_output=True, text=True, env=ENV)


def tile_box(i, j):
    x1, z1 = BX1 + TILE * i, BZ1 + TILE * j
    return x1, z1, min(x1 + TILE - 1, BX2), min(z1 + TILE - 1, BZ2)


def edge_tiles():
    return [(i, j) for i in range(NI) for j in range(NJ) if i in (0, NI - 1) or j in (0, NJ - 1)]


def world_cells(path):
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    ox, oy, oz = data["origin"]
    assert data.get("facing", "north") == "north", path
    _, cells = read_grid(data)
    return {(ox + r, oy + u, oz - f): b for (r, u, f), b in cells.items()}


def layers(i, j):
    g = LV / "ground/tiles"
    out = [g / f"ground_{i}_{j}.grid.json", g / f"trunks_{i}_{j}.grid.json", g / f"crowns_{i}_{j}.grid.json",
           LV / f"track/tiles/lv_track_{i}_{j}.grid.json", LV / f"buildings/tile_{i}_{j}.grid.json",
           APP / f"out/las_vegas_clearance/lv_clearance_{i}_{j}.grid.json"]
    out += sorted((APP / "out/las_vegas_clearance").glob(f"lv_clearance_round*_{i}_{j}.grid.json"))
    return [p for p in out if p.exists()]


def write(name, cells):
    xs = [k[0] for k in cells]
    ys = [k[1] for k in cells]
    zs = [k[2] for k in cells]
    x1, x2, lo, hi, z1, z2 = min(xs), max(xs), min(ys), max(ys), min(zs), max(zs)
    W, H, D = x2 - x1 + 1, hi - lo + 1, z2 - z1 + 1
    origin = [x1 + W // 2, lo, z2]
    local = {(x - origin[0], y - lo, z2 - z): b for (x, y, z), b in cells.items()}
    path = APP / "out" / f"{name}.grid.json"
    path.write_text(json.dumps(to_grid((W, H, D), local, name=name, origin=origin, facing="north"),
                               ensure_ascii=False), encoding="utf-8")
    return str(path.relative_to(ROOT)), ["--at", *map(str, origin), "--facing", "north"]


def check(i, j):
    x1, z1, x2, z2 = tile_box(i, j)
    want = {}
    for p in layers(i, j):
        for (x, y, z), b in world_cells(p).items():
            if x1 <= x <= x2 and z1 <= z <= z2:
                want[x, y, z] = b
    if not want:
        return "no grids", 0, 0
    name = f"lv_edge_{i}_{j}"
    rel, at = write(name, want)
    c = bridge("compare", rel, *at)
    first = (c.stdout.strip().splitlines() or [""])[0]
    fix = APP / "out" / f"{name}.fix.grid.json"
    if c.returncode == 0 or not fix.exists():
        return f"clean | {first}", 0, 0
    fd = json.loads(fix.read_text(encoding="utf-8"))
    fo = fd["origin"]
    _, fc = read_grid(fd)
    keep, far = {}, 0
    for (r, u, f), b in fc.items():
        wx, wy, wz = fo[0] + r, fo[1] + u, fo[2] - f
        if min(wx - BX1, BX2 - wx, wz - BZ1, BZ2 - wz) >= NEAR:
            far += 1
            continue
        keep[wx, wy, wz] = b
    if not keep:
        return f"nothing near the edge to put ({far} further in) | {first}", 0, far
    frel, fat = write(name + "_near", keep)
    bridge("put", frel, *fat, "--say", f"Las Vegas Strip Circuit: edge tile {i},{j} fix", "--by", BY)
    c2 = bridge("compare", frel, *fat)
    second = (c2.stdout.strip().splitlines() or [""])[0]
    return f"fixed {len(keep)} cells within {NEAR} of the edge ({far} further in left) | {first} || after: {second}", \
        len(keep), far


def main():
    tiles = [tuple(map(int, a.split(","))) for a in sys.argv[1:]] or edge_tiles()
    total, fixed, cells = 0, 0, 0
    for i, j in tiles:
        msg, n, far = check(i, j)
        total += 1
        fixed += bool(n)
        cells += n
        print(time.strftime("%H:%M:%S"), f"edge tile {i},{j}:", msg, flush=True)
    print(f"{total} edge tiles checked, {fixed} fixed, {cells} cells put")


if __name__ == "__main__":
    main()
