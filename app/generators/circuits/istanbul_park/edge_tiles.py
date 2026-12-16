"""Istanbul Park edge tiles, offline (rage-istanbul_park, finishing pass 2026-12-13; the Lusail,
Monza and Madring script without the force-loading).

    BRIDGE_OFFLINE=1 PYTHONPATH=. python3 builds/istanbul_park/edge_tiles.py [I,J ...]

The border tiles were written while the land outside had never been generated; when it was
generated (generators/edge_rings.py, server stopped since), its trees and ores could spill a few
blocks in. This stacks each edge tile's grids in build order (deep, ground, trunks, crowns, track,
buildings, then the clearance pass's patches from out/istanbul_park_clearance: a later layer wins
a cell), compares the stack with the region files, puts the diff `compare` writes within NEAR
blocks of the box edge (where the outside land could spill in; differences further in are
counted, not put), and compares again. Nothing is force-loaded.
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
MZ = APP / "builds/istanbul_park"
F = json.load(open(MZ / "frame.json"))
BX1, BZ1, BX2, BZ2 = F["world_box"]
TILE = 128
NI, NJ = (BX2 - BX1) // TILE + 1, (BZ2 - BZ1) // TILE + 1
BY = "rage-istanbul_park"
NEAR = 16


def bridge(*args):
    env = {**os.environ, "PYTHONPATH": str(APP), "BRIDGE_OFFLINE": "1"}
    return subprocess.run([sys.executable, "-m", "bridge", *args], cwd=ROOT, capture_output=True, text=True, env=env)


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
    g = MZ / "ground/tiles"
    out = [g / f"deep_{i}_{j}.grid.json", g / f"ground_{i}_{j}.grid.json", g / f"trunks_{i}_{j}.grid.json",
           g / f"crowns_{i}_{j}.grid.json", MZ / f"track/tiles/istanbul_park_track_{i}_{j}.grid.json",
           MZ / f"buildings/tile_{i}_{j}.grid.json"]
    out += sorted((APP / "out/istanbul_park_clearance").glob(f"istanbul_park_clearance_*_{i}_{j}.grid.json"))
    return [p for p in out if p.exists()]


def write(path, cells, name):
    xs = [k[0] for k in cells]
    ys = [k[1] for k in cells]
    zs = [k[2] for k in cells]
    x1, x2, lo, hi, z1, z2 = min(xs), max(xs), min(ys), max(ys), min(zs), max(zs)
    W, H, D = x2 - x1 + 1, hi - lo + 1, z2 - z1 + 1
    origin = [x1 + W // 2, lo, z2]
    local = {(x - origin[0], y - lo, z2 - z): b for (x, y, z), b in cells.items()}
    path.write_text(json.dumps(to_grid((W, H, D), local, name=name, origin=origin, facing="north"),
                               ensure_ascii=False), encoding="utf-8")
    return ["--at", *map(str, origin), "--facing", "north"]


def check(i, j):
    x1, z1, x2, z2 = tile_box(i, j)
    want = {}
    for p in layers(i, j):
        for (x, y, z), b in world_cells(p).items():
            if x1 <= x <= x2 and z1 <= z <= z2:
                want[x, y, z] = b
    if not want:
        return "no grids", 0
    name = f"istanbul_park_edge_{i}_{j}"
    path = APP / "out" / f"{name}.grid.json"
    at = write(path, want, name)
    c = bridge("compare", str(path.relative_to(ROOT)), *at)
    first = (c.stdout.strip().splitlines() or [""])[0]
    fix = APP / "out" / f"{name}.fix.grid.json"
    if c.returncode == 0 or not fix.exists():
        return f"clean | {first}", 0
    fd = json.loads(fix.read_text(encoding="utf-8"))
    fo = fd["origin"]
    _, fc = read_grid(fd)
    keep, far = {}, 0
    for (r, u, f), b in fc.items():
        wx, wy, wz = fo[0] + r, fo[1] + u, fo[2] - f
        if min(wx - BX1, BX2 - wx, wz - BZ1, BZ2 - wz) >= NEAR:
            far += 1
            continue
        keep[(wx, wy, wz)] = b
    fix.unlink()
    if not keep:
        return f"nothing near the edge to put ({far} further in) | {first}", 0
    fpath = APP / "out" / f"{name}_fix.grid.json"
    fat = write(fpath, keep, name + "_fix")
    rel = str(fpath.relative_to(ROOT))
    bridge("put", rel, *fat, "--say", f"Istanbul Park: edge tile {i},{j} fix", "--by", BY)
    c2 = bridge("compare", rel, *fat)
    second = (c2.stdout.strip().splitlines() or [""])[0]
    return f"fixed {len(keep)} cells within {NEAR} of the edge ({far} further in left) | {first} || after: {second}", len(keep)


def main():
    tiles = [tuple(map(int, a.split(","))) for a in sys.argv[1:]] or edge_tiles()
    total = 0
    for i, j in tiles:
        msg, n = check(i, j)
        total += n
        print(time.strftime("%H:%M:%S"), f"edge tile {i},{j}:", msg, flush=True)
    print(f"{len(tiles)} edge tiles, {total} cells fixed")


if __name__ == "__main__":
    main()
