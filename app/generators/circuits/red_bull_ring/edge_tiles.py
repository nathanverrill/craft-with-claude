"""Red Bull Ring edge tiles (rage-red_bull_ring, finishing pass 2026-12-13; after Lusail's,
Madring's and Monza's scripts).

    cd app && BRIDGE_OFFLINE=1 python3 builds/red_bull_ring/edge_tiles.py [I,J ...]   # compare and fix
    cd app && BRIDGE_OFFLINE=1 python3 builds/red_bull_ring/edge_tiles.py lip         # seal the lip

Offline: the server is stopped and the land outside the box was already generated
(generators/edge_rings.py), so nothing is force-loaded. The border tiles were written while
that land had never been generated; its caves, ores, trees, springs and lava could reach a few
blocks in. For every edge tile this stacks the tile's grids in build order (ground, trunks,
crowns, track, buildings, then the clearance pass's patches from out/red_bull_ring_clearance,
so the stale building and track grids on disk do not undo the fixes: a later layer wins a
cell), compares the stack with the world, and puts back what differs within NEAR blocks of
the box edge (where the outside land can spill in). Differences further in are counted, not
put. Plants (short grass, flowers, the halves of two-block plants) that differ are left: the
ground pass swapped two-block plants for one-block ones where a put lost a half (fix_tall.py).
`lip` then seals the box edge where water or lava from outside runs in (see lip()).
"""
import json
import os
import subprocess
import sys
import time
from pathlib import Path

APP = Path(__file__).resolve().parents[2]
ROOT = APP.parent
sys.path.insert(0, str(APP))
from bridge.cube import read_grid, to_grid  # noqa: E402
from bridge.clearance import PASSABLE, PASSABLE_ENDINGS  # noqa: E402

RB = APP / "builds/red_bull_ring"
F = json.load(open(RB / "frame.json"))
BX1, BZ1, BX2, BZ2 = F["world_box"]
TILE = F["tile"]
NI, NJ = (BX2 - BX1) // TILE + 1, (BZ2 - BZ1) // TILE + 1
BY = "rage-red_bull_ring"
NEAR = 16
PLANT_WORDS = ("grass", "fern", "flower", "tulip", "daisy", "poppy", "dandelion", "allium", "bluet", "orchid",
               "cornflower", "lily", "peony", "rose_bush", "lilac", "sunflower", "bush", "petals", "berry")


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
    g = RB / "ground/tiles"
    out = [g / f"ground_{i}_{j}.grid.json", g / f"trunks_{i}_{j}.grid.json", g / f"crowns_{i}_{j}.grid.json",
           RB / f"track/tiles/red_bull_ring_track_{i}_{j}.grid.json", RB / f"buildings/tile_{i}_{j}.grid.json"]
    out = [p for p in out if p.exists()]
    out += sorted((APP / "out/red_bull_ring_clearance").glob(f"red_bull_ring_clearance_track_{i}_{j}.grid.json"))
    out += sorted((APP / "out/red_bull_ring_clearance").glob(f"red_bull_ring_clearance_buildings_{i}_{j}.grid.json"))
    out += sorted((APP / "out").glob("red_bull_ring_lip_*.grid.json"))  # the lip seals (lip()) win last
    return out


def base(b):
    return b.removeprefix("minecraft:").partition("[")[0]


def plantish(b):
    n = base(b)
    return n in PASSABLE or n.endswith(PASSABLE_ENDINGS) or any(w in n for w in PLANT_WORDS) and "block" not in n


def near_edge(x, z):
    return min(x - BX1, BX2 - x, z - BZ1, BZ2 - z) < NEAR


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


def check(i, j):
    x1, z1, x2, z2 = tile_box(i, j)
    want = {}
    for p in layers(i, j):
        for (x, y, z), b in world_cells(p).items():
            if x1 <= x <= x2 and z1 <= z <= z2:
                want[x, y, z] = b
    if not want:
        return {"tile": [i, j], "note": "no grids"}
    name = f"red_bull_ring_edge_{i}_{j}"
    path, org = write(name, want)
    rel = str(path.relative_to(ROOT))
    at = ["--at", *map(str, org), "--facing", "north"]
    c = bridge("compare", rel, *at)
    cj = APP / "out" / f"{name}.compare.json"
    diffs = json.loads(cj.read_text())["differences"] if cj.exists() else []
    put, far, plants, kinds = {}, 0, 0, {}
    for dfr in diffs:
        x, y, z = dfr["at"]
        w, f = dfr["want"], dfr.get("found", "air")
        if not near_edge(x, z):
            far += 1
            continue
        if plantish(w) and plantish(f):
            plants += 1
            continue
        put[x, y, z] = w
        k = f"{base(f)}->{base(w)}"
        kinds[k] = kinds.get(k, 0) + 1
    res = {"tile": [i, j], "cells": len(want), "differ": len(diffs), "far": far, "plants": plants,
           "put": len(put), "kinds": dict(sorted(kinds.items(), key=lambda kv: -kv[1])[:8])}
    if put:
        fpath, forg = write(name + "_fix", put)
        frel = str(fpath.relative_to(ROOT))
        fat = ["--at", *map(str, forg), "--facing", "north"]
        bridge("put", frel, *fat, "--say", f"Red Bull Ring: edge tile {i},{j} fix", "--by", BY)
        c2 = bridge("compare", frel, *fat)
        res["after"] = (c2.stdout.strip().splitlines() or [""])[0][-60:]
    return res


def _world():
    from bridge.common import load_env
    from bridge import worlds
    from bridge.region import World
    os.chdir(APP)
    load_env()
    return World(os.environ.get("WORLD_REGION_DIR") or worlds.region_dir())


def _level(b):
    if "level=" not in b:
        return 0
    return int(b.split("level=")[1].split(",")[0].rstrip("]"))


def lip():
    """Seal the lip where water or lava from the land outside runs in: every inside cell on the
    box edge beside outside fluid that is air, a plant, flowing fluid, or fluid above the sea
    (y 62) becomes ground (grass on top, dirt under, stone below the sea line); then the flowing
    fluid cut off behind it, within NEAR of the edge, is cleared. Sea-level water meeting sea-level
    water (the sea and the low rivers outside) is left: sea at y 62 is fine."""
    W = _world()
    pairs = []
    for x in range(BX1, BX2 + 1):
        pairs += [((x, BZ1), (x, BZ1 - 1)), ((x, BZ2), (x, BZ2 + 1))]
    for z in range(BZ1, BZ2 + 1):
        pairs += [((BX1, z), (BX1 - 1, z)), ((BX2, z), (BX2 + 1, z))]
    seal = {}
    for (ix, iz), (ox, oz) in pairs:
        for y in range(40, 321):
            o = W.block(ox, y, oz).removeprefix("minecraft:")
            if base(o) not in ("water", "lava"):
                continue
            i = W.block(ix, y, iz).removeprefix("minecraft:")
            fluid_in = base(i) in ("water", "lava")
            if fluid_in and _level(i) == 0 and y <= 62 and _level(o) == 0:
                continue  # the sea, or an underground lake both sides: leave
            if not (fluid_in or plantish(i)):
                continue
            if y <= 62 and not fluid_in:
                continue  # sea-level water by a low beach cell: fine
            above = W.block(ix, y + 1, iz).removeprefix("minecraft:")
            seal[ix, y, iz] = ("stone" if y <= 62 else
                               "grass_block" if plantish(above) or base(above) in ("water", "lava") else "dirt")
    # the flowing fluid left behind the seal, within NEAR of the edge
    clear = {}
    todo = [(x + dx, y + dy, z + dz) for (x, y, z) in seal for dx, dy, dz in
            ((1, 0, 0), (-1, 0, 0), (0, 0, 1), (0, 0, -1), (0, -1, 0))]
    while todo:
        c = todo.pop()
        x, y, z = c
        if c in clear or c in seal or not (BX1 <= x <= BX2 and BZ1 <= z <= BZ2) or not near_edge(x, z):
            continue
        b = W.block(x, y, z).removeprefix("minecraft:")
        if base(b) not in ("water", "lava") or _level(b) == 0:
            continue
        clear[c] = "air"
        todo += [(x + dx, y + dy, z + dz) for dx, dy, dz in
                 ((1, 0, 0), (-1, 0, 0), (0, 0, 1), (0, 0, -1), (0, -1, 0), (0, 1, 0))]
    cells = {**clear, **seal}
    print(f"lip: {len(seal)} cells sealed, {len(clear)} cut-off flowing cells cleared", flush=True)
    groups = {}
    for k, v in cells.items():
        groups.setdefault((k[0] // 64, k[2] // 64), {})[k] = v
    for n, (g, cs) in enumerate(sorted(groups.items())):
        path, org = write(f"red_bull_ring_lip_{n}", cs)
        rel = str(path.relative_to(ROOT))
        at = ["--at", *map(str, org), "--facing", "north"]
        bridge("put", rel, *at, "--say", f"Red Bull Ring: edge lip seal {n}", "--by", BY)
        c = bridge("compare", rel, *at)
        print(f"  lip {n}: {len(cs)} cells at {org}: " + (c.stdout.strip().splitlines() or [""])[0][-40:], flush=True)


def main():
    if sys.argv[1:] == ["lip"]:
        lip()
        return
    tiles = [tuple(map(int, a.split(","))) for a in sys.argv[1:]] or edge_tiles()
    log = APP / "out" / "red_bull_ring_edge_tiles.jsonl"
    with log.open("a") as fh:
        for i, j in tiles:
            r = check(i, j)
            print(time.strftime("%H:%M:%S"), json.dumps(r), flush=True)
            fh.write(json.dumps(r) + "\n")


if __name__ == "__main__":
    main()
