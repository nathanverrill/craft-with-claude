"""Circuit Gilles Villeneuve edge tiles (rage-montreal, finishing pass 2026-12-13; after Madring's,
Lusail's and Monza's scripts). Offline: the server is stopped and the land just outside the box
is already generated (generators/edge_rings.py), so nothing is force-loaded.

    BRIDGE_OFFLINE=1 PYTHONPATH=. python3 builds/montreal/edge_tiles.py check [--dry] [I,J ...]

The border tiles were written while the land outside had never been generated; when it was,
its ores, blobs, trees and water could spill a few blocks in. `check` stacks each edge tile's
grids in build order (deep, ground, opened dams, trunks, crowns, track, buildings, then the
riding-clearance patches from out/montreal_clearance: a later layer wins a cell), compares the
stack with the world, and puts the cells `compare` reports within NEAR blocks of the box edge
(where the outside land could reach; differences further in are counted, not put), then
compares again. River water (the St Lawrence and the Seaway) at or under RIVER_Y that has run
into a low edge cell from outside is left: it matches the river.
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
MZ = APP / "builds/montreal"
F = json.load(open(MZ / "frame.json"))
BX1, BZ1, BX2, BZ2 = F["world_box"]
TILE = 128
NI, NJ = (BX2 - BX1) // TILE + 1, (BZ2 - BZ1) // TILE + 1
BY = "rage-montreal"
NEAR = 16
RIVER_Y = 67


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
    out = [g / f"deep_{i}_{j}.grid.json", g / f"ground_{i}_{j}.grid.json", g / f"dams_{i}_{j}.grid.json",
           g / f"trunks_{i}_{j}.grid.json", g / f"crowns_{i}_{j}.grid.json",
           MZ / f"track/tiles/montreal_track_{i}_{j}.grid.json", MZ / f"buildings/tile_{i}_{j}.grid.json"]
    out += sorted((APP / "out/montreal_clearance").glob(f"montreal_clearance_{i}_{j}.grid.json"))
    return [p for p in out if p.exists()]


def edge_dist(x, z):
    return min(x - BX1, BX2 - x, z - BZ1, BZ2 - z)


def fix_cells(path, origin):
    fd = json.loads(path.read_text(encoding="utf-8"))
    fo = fd.get("origin", origin)
    _, fc = read_grid(fd)
    return {(fo[0] + r, fo[1] + u, fo[2] - f): b for (r, u, f), b in fc.items()}


def write(name, cells):
    kx = [k[0] for k in cells]
    ky = [k[1] for k in cells]
    kz = [k[2] for k in cells]
    bx1, bx2, by1, by2, bz1, bz2 = min(kx), max(kx), min(ky), max(ky), min(kz), max(kz)
    w, h, d = bx2 - bx1 + 1, by2 - by1 + 1, bz2 - bz1 + 1
    org = [bx1 + w // 2, by1, bz2]
    loc = {(x - org[0], y - by1, bz2 - z): b for (x, y, z), b in cells.items()}
    path = APP / "out" / f"{name}.grid.json"
    path.write_text(json.dumps(to_grid((w, h, d), loc, name=name, origin=org, facing="north"), ensure_ascii=False),
                    encoding="utf-8")
    return path, org


def world_at(cells):
    """What the world holds now at these cells (one offline cube over their box)."""
    path, org = write("montreal_edge_probe", {k: "air" for k in cells})
    xs = [k[0] for k in cells]
    ys = [k[1] for k in cells]
    zs = [k[2] for k in cells]
    w, h, d = max(xs) - min(xs) + 1, max(ys) - min(ys) + 1, max(zs) - min(zs) + 1
    bridge("cube", "--at", *map(str, org), "--facing", "north", "--size", str(w), str(h), str(d),
           "--name", "montreal_edge_probe_now", "--offline")
    got = world_cells(APP / "out/montreal_edge_probe_now.grid.json")
    return {k: got.get(k, "air") for k in cells}


def check(i, j, dry=False):
    x1, z1, x2, z2 = tile_box(i, j)
    want = {}
    for p in layers(i, j):
        for (x, y, z), b in world_cells(p).items():
            if x1 <= x <= x2 and z1 <= z <= z2:
                want[x, y, z] = b
    if not want:
        return "no grids", 0
    ys = [k[1] for k in want]
    lo, hi = min(ys), max(ys)
    W, H, D = x2 - x1 + 1, hi - lo + 1, z2 - z1 + 1
    origin = [x1 + W // 2, lo, z2]
    name = f"montreal_edge_{i}_{j}"
    local = {(x - origin[0], y - lo, z2 - z): b for (x, y, z), b in want.items()}
    path = APP / "out" / f"{name}.grid.json"
    path.write_text(json.dumps(to_grid((W, H, D), local, name=name, origin=origin, facing="north"),
                               ensure_ascii=False), encoding="utf-8")
    at = ["--at", *map(str, origin), "--facing", "north"]
    c = bridge("compare", str(path.relative_to(ROOT)), *at)
    first = (c.stdout.strip().splitlines() or [""])[0]
    fix = APP / "out" / f"{name}.fix.grid.json"
    if c.returncode == 0 or not fix.exists():
        return f"clean | {first}", 0
    diff = fix_cells(fix, origin)
    near = {k: b for k, b in diff.items() if edge_dist(k[0], k[2]) < NEAR}
    far = len(diff) - len(near)
    now = world_at(near) if near else {}
    river = {k for k in near if now[k].startswith("water") and k[1] <= RIVER_Y}
    keep = {k: b for k, b in near.items() if k not in river}
    summary = f"{len(diff)} differ: {len(keep)} to put near the edge, {len(river)} river water left, {far} further in"
    if not keep or dry:
        return f"{summary} | {first}", 0
    fpath, forg = write(name + "_fix", keep)
    bridge("put", str(fpath.relative_to(ROOT)), "--at", *map(str, forg), "--facing", "north",
           "--say", f"Circuit Gilles Villeneuve: edge tile {i},{j} fix", "--by", BY)
    c2 = bridge("compare", str(fpath.relative_to(ROOT)), "--at", *map(str, forg), "--facing", "north")
    second = (c2.stdout.strip().splitlines() or [""])[0]
    return f"fixed {len(keep)} | {summary} | after: {second}", len(keep)


def main():
    args = sys.argv[1:]
    assert args and args[0] == "check", __doc__
    dry = "--dry" in args
    tiles = [tuple(map(int, a.split(","))) for a in args[1:] if a != "--dry"] or edge_tiles()
    total = 0
    for i, j in tiles:
        msg, n = check(i, j, dry)
        total += n
        print(time.strftime("%H:%M:%S"), f"edge tile {i},{j}:", msg, flush=True)
    print(f"{len(tiles)} edge tiles, {total} cells put")


if __name__ == "__main__":
    main()
