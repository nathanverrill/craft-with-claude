"""Mexico City edge tiles (rage-mexico_city, finishing pass 2026-12-13; Lusail's and Monza's script).

    BRIDGE_OFFLINE=1 PYTHONPATH=. python3 builds/mexico_city/edge_tiles.py check [--dry] [I,J ...]

Offline: the land outside the box was already generated (generators/edge_rings.py), so
there is no `ring` step and nothing is force-loaded. The clearance patches
(out/mexico_city_clearance/, from clearance_fix.py) are stacked last, so the fixes they
made are not taken back.

The border tiles were written while the land outside had never been generated; when the game
generated it, its trees and ores could spill a few blocks in. `check` stacks each edge tile's grids in build
order (deep, ground, trunks, crowns, track, buildings: a later layer wins a cell),
compares the stack with the world, puts the diff `compare` writes, and compares again.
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
MZ = APP / "builds/mexico_city"
F = json.load(open(MZ / "frame.json"))
BX1, BZ1, BX2, BZ2 = F["world_box"]
TILE = 128
NI, NJ = (BX2 - BX1) // TILE + 1, (BZ2 - BZ1) // TILE + 1
BY = "rage-mexico_city"
DRY = False


def bridge(*args):
    env = {**os.environ, "PYTHONPATH": str(APP)}
    return subprocess.run([sys.executable, "-m", "bridge", *args], cwd=ROOT, capture_output=True, text=True, env=env)


def tile_box(i, j):
    x1, z1 = BX1 + TILE * i, BZ1 + TILE * j
    return x1, z1, min(x1 + TILE - 1, BX2), min(z1 + TILE - 1, BZ2)


def edge_tiles():
    return [(i, j) for i in range(NI) for j in range(NJ) if i in (0, NI - 1) or j in (0, NJ - 1)]


def world_cells(path):
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    ox, oy, oz = data["origin"]
    facing = data.get("facing", "north")
    assert facing == "north", path
    _, cells = read_grid(data)
    return {(ox + r, oy + u, oz - f): b for (r, u, f), b in cells.items()}


def layers(i, j):
    g = MZ / "ground/tiles"
    out = [g / f"deep_{i}_{j}.grid.json", g / f"ground_{i}_{j}.grid.json", g / f"trunks_{i}_{j}.grid.json",
           g / f"crowns_{i}_{j}.grid.json", MZ / f"track/tiles/mexico_city_track_{i}_{j}.grid.json",
           MZ / f"buildings/tile_{i}_{j}.grid.json"]
    out += sorted((APP / "out/mexico_city_clearance").glob(f"mexico_city_*_{i}_{j}.grid.json"))
    return [p for p in out if p.exists() and ".fix." not in p.name]


def check(i, j):
    x1, z1, x2, z2 = tile_box(i, j)
    want = {}
    dams = set()
    for p in layers(i, j):
        for (x, y, z), b in world_cells(p).items():
            if x1 <= x <= x2 and z1 <= z <= z2:
                want[x, y, z] = b
    if not want:
        return "no grids"
    ys = [k[1] for k in want]
    lo, hi = min(ys), max(ys)
    W, H, D = x2 - x1 + 1, hi - lo + 1, z2 - z1 + 1
    origin = [x1 + W // 2, lo, z2]
    name = f"mexico_city_edge_{i}_{j}"
    local = {(x - origin[0], y - lo, z2 - z): b for (x, y, z), b in want.items()}
    path = APP / "out" / f"{name}.grid.json"
    path.write_text(json.dumps(to_grid((W, H, D), local, name=name, origin=origin, facing="north"),
                               ensure_ascii=False), encoding="utf-8")
    at = ["--at", *map(str, origin), "--facing", "north"]
    rel = str(path.relative_to(ROOT))
    try:
        c = bridge("compare", rel, *at)
        first = (c.stdout.strip().splitlines() or [""])[0]
        fix = APP / "out" / f"{name}.fix.grid.json"
        if c.returncode == 0 or not fix.exists():
            return f"clean | {first}"
        fd = json.loads(fix.read_text(encoding="utf-8"))
        fo = fd.get("origin", origin)
        _, fc = read_grid(fd)
        keep = {}
        for (r, u, f), b in fc.items():
            wx, wy, wz = fo[0] + r, fo[1] + u, fo[2] - f
            if (wx, wy, wz) in dams:
                continue
            keep[(wx, wy, wz)] = b
        if not keep:
            return f"nothing to put | {first}"
        if DRY:
            return f"would fix {len(keep)} cells | {first}"
        kx = [k[0] for k in keep]
        ky = [k[1] for k in keep]
        kz = [k[2] for k in keep]
        bx1, bx2, by1, by2, bz1, bz2 = min(kx), max(kx), min(ky), max(ky), min(kz), max(kz)
        fw, fh, fdp = bx2 - bx1 + 1, by2 - by1 + 1, bz2 - bz1 + 1
        forg = [bx1 + fw // 2, by1, bz2]
        floc = {(x - forg[0], y - by1, bz2 - z): b for (x, y, z), b in keep.items()}
        fpath = APP / "out" / f"{name}_fix.grid.json"
        fpath.write_text(json.dumps(to_grid((fw, fh, fdp), floc, name=name + "_fix", origin=forg, facing="north"),
                                    ensure_ascii=False), encoding="utf-8")
        near = sum(1 for (x, y, z) in keep if min(x - BX1, BX2 - x, z - BZ1, BZ2 - z) < 16)
        bridge("put", str(fpath.relative_to(ROOT)), "--at", *map(str, forg), "--facing", "north",
               "--say", f"Mexico City: edge tile {i},{j} fix", "--by", BY)
        c2 = bridge("compare", str(fpath.relative_to(ROOT)), "--at", *map(str, forg), "--facing", "north")
        second = (c2.stdout.strip().splitlines() or [""])[0]
        return f"fixed {len(keep)} cells ({near} within 16 of the edge) | {first} || after: {second}"
    finally:
        pass


def main():
    global DRY
    args = sys.argv[2:]
    DRY = "--dry" in args
    args = [a for a in args if a != "--dry"]
    tiles = [tuple(map(int, a.split(","))) for a in args] or edge_tiles()
    for i, j in tiles:
        print(time.strftime("%H:%M:%S"), f"edge tile {i},{j}:", check(i, j), flush=True)


if __name__ == "__main__":
    main()
