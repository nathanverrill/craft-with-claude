"""Shanghai edge tiles (rage-shanghai, finishing pass 2026-12-13, offline; Madring's, Lusail's and Monza's script).

    BRIDGE_OFFLINE=1 PYTHONPATH=. python3 builds/shanghai/edge_tiles.py check [I,J ...]  (EDGE_DRY=1: compare only)

Offline (server stopped): the land outside the box was generated beforehand by
generators/edge_rings.py, so `check` force-loads nothing; `ring` is the online way, unused here.
    PYTHONPATH=. python3 builds/shanghai/edge_tiles.py check [I,J ...] # compare and fix the edge tiles

The border tiles were written while the land outside had never been generated; when the game
generated it, its trees and ores could spill a few blocks in. `ring` force-loads a ring of
chunks one chunk wide along the outside of each box edge, a stretch at a time, waits until it
is loaded and releases exactly what it added. `check` stacks each edge tile's grids in build
order (deep, ground, opened dams, trunks, crowns, track, buildings, then the clearance
pass's patches from out/shanghai_clearance: a later layer wins a cell), compares the stack
with the world, puts the diff `compare` writes within NEAR blocks of the box edge (where the
outside land could spill in; differences further in are counted, not put), and compares again.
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
MZ = APP / "builds/shanghai"
F = json.load(open(MZ / "frame.json"))
BX1, BZ1, BX2, BZ2 = F["world_box"]
TILE = 128
NI, NJ = (BX2 - BX1) // TILE + 1, (BZ2 - BZ1) // TILE + 1
BY = "rage-shanghai"
DRY = os.environ.get("EDGE_DRY") == "1"
NEAR = 16  # only cells this close to the box edge are put: what the outside land spilled in
STRETCH = 16  # chunks a forceload


def bridge(*args):
    env = {**os.environ, "PYTHONPATH": str(APP)}
    return subprocess.run([sys.executable, "-m", "bridge", *args], cwd=ROOT, capture_output=True, text=True, env=env)


def cmd(c):
    r = bridge("cmd", c)
    return r.stdout + r.stderr


def loaded(x, z):
    return "passed" in cmd(f"execute if loaded {x} 0 {z}").lower()


def ring():
    cx1, cx2, cz1, cz2 = BX1 >> 4, BX2 >> 4, BZ1 >> 4, BZ2 >> 4
    strips = []
    for cx in range(cx1 - 1, cx2 + 2, STRETCH):  # north and south, corners included
        e = min(cx + STRETCH - 1, cx2 + 1)
        strips += [(cx, cz1 - 1, e, cz1 - 1), (cx, cz2 + 1, e, cz2 + 1)]
    for cz in range(cz1, cz2 + 1, STRETCH):      # west and east
        e = min(cz + STRETCH - 1, cz2)
        strips += [(cx1 - 1, cz, cx1 - 1, e), (cx2 + 1, cz, cx2 + 1, e)]
    before = cmd("forceload query")
    print("forceloaded before:", before.strip()[:200], flush=True)
    n = 0
    for a, b, c, d in strips:
        x1, z1, x2, z2 = a * 16, b * 16, c * 16 + 15, d * 16 + 15
        cmd(f"forceload add {x1} {z1} {x2} {z2}")
        probes = [(x1, z1), (x2, z2), ((x1 + x2) // 2, (z1 + z2) // 2)]
        for _ in range(120):
            if all(loaded(x, z) for x, z in probes):
                break
            time.sleep(2)
        else:
            print("  not loaded in time:", x1, z1, x2, z2)
        time.sleep(3)  # let the features settle into the neighbours
        cmd(f"forceload remove {x1} {z1} {x2} {z2}")
        n += (c - a + 1) * (d - b + 1)
        print(f"  ring {x1},{z1}..{x2},{z2} loaded and released", flush=True)
    cmd("save-all flush")
    print(f"{n} chunks generated; forceloaded after:", cmd("forceload query").strip()[:200])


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
    out = [g / f"deep_{i}_{j}.grid.json", g / f"ground_{i}_{j}.grid.json", g / f"dams_{i}_{j}.grid.json",
           g / f"trunks_{i}_{j}.grid.json", g / f"crowns_{i}_{j}.grid.json",
           MZ / f"track/tiles/shanghai_track_{i}_{j}.grid.json", MZ / f"buildings/tile_{i}_{j}.grid.json"]
    out += sorted((APP / "out/shanghai_clearance").glob(f"shanghai_clearance_*_{i}_{j}.grid.json"))
    return [p for p in out if p.exists()]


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
    name = f"shanghai_edge_{i}_{j}"
    local = {(x - origin[0], y - lo, z2 - z): b for (x, y, z), b in want.items()}
    path = APP / "out" / f"{name}.grid.json"
    path.write_text(json.dumps(to_grid((W, H, D), local, name=name, origin=origin, facing="north"),
                               ensure_ascii=False), encoding="utf-8")
    at = ["--at", *map(str, origin), "--facing", "north"]
    rel = str(path.relative_to(ROOT))
    if True:  # offline: the land outside is generated already (generators/edge_rings.py), no force-loading
        c = bridge("compare", rel, *at)
        first = (c.stdout.strip().splitlines() or [""])[0]
        fix = APP / "out" / f"{name}.fix.grid.json"
        if c.returncode == 0 or not fix.exists():
            return f"clean | {first}"
        fd = json.loads(fix.read_text(encoding="utf-8"))
        fo = fd.get("origin", origin)
        _, fc = read_grid(fd)
        keep = {}
        far = 0
        for (r, u, f), b in fc.items():
            wx, wy, wz = fo[0] + r, fo[1] + u, fo[2] - f
            if (wx, wy, wz) in dams:
                continue
            if min(wx - BX1, BX2 - wx, wz - BZ1, BZ2 - wz) >= NEAR:
                far += 1
                continue
            keep[(wx, wy, wz)] = b
        if not keep:
            return f"nothing near the edge to put ({far} further in) | {first}"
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
        near = len(keep)
        from collections import Counter
        kinds = Counter(b.partition("[")[0] for b in keep.values())
        print(f"    {i},{j} to put: {near}, y {by1}..{by2}:", dict(kinds.most_common(8)), flush=True)
        if DRY:
            return f"dry: {near} cells to put ({far} further in) | {first}"
        bridge("put", str(fpath.relative_to(ROOT)), "--at", *map(str, forg), "--facing", "north",
               "--say", f"Shanghai: edge tile {i},{j} fix", "--by", BY)
        c2 = bridge("compare", str(fpath.relative_to(ROOT)), "--at", *map(str, forg), "--facing", "north")
        second = (c2.stdout.strip().splitlines() or [""])[0]
        return f"fixed {near} cells within {NEAR} of the edge ({far} further in left) | {first} || after: {second}"


def main():
    if sys.argv[1] == "ring":
        ring()
        return
    tiles = [tuple(map(int, a.split(","))) for a in sys.argv[2:]] or edge_tiles()
    for i, j in tiles:
        print(time.strftime("%H:%M:%S"), f"edge tile {i},{j}:", check(i, j), flush=True)


if __name__ == "__main__":
    main()
