"""Interlagos edge tiles, offline (bdubs-interlagos, finishing pass 2026-12-13; after Lusail's,
Monza's and Madring's scripts).

    BRIDGE_OFFLINE=1 PYTHONPATH=. python3 builds/interlagos/edge_tiles.py check [I,J ...]
    BRIDGE_OFFLINE=1 PYTHONPATH=. python3 builds/interlagos/edge_tiles.py lip [--seal]

Run from app/ with the server stopped. The border tiles were written while the land outside
had never been generated; generators/edge_rings.py has since generated a ring one chunk wide
outside the box, and its ores, caves, trees or water can reach a few blocks in.

`check` stacks each edge tile's grids in build order (scar's deep fill, ground, dams, trunks,
crowns; bdubs's track; keralis's buildings; then this pass's riding-clearance patches, so the
old building grids on disk do not undo them: a later layer wins a cell), compares the stack
with the world, puts the cells of the diff within BAND blocks of the box edge (where the land
outside can reach) and compares that patch again. Differences further in are counted, not put:
they belong to later passes or the game itself (grass spread), not to the land outside.

`lip` walks the box's outermost ring and lists every water or lava block just outside it that
stands level with air or fluid inside (where it would run in); `--seal` puts one block of stone in
the inside cell there and clears the fluid that ran in from it.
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
HERE = APP / "builds/interlagos"
F = json.load(open(HERE / "frame.json"))
BX1, BZ1, BX2, BZ2 = F["world_box"]
TILE = 128
NI, NJ = (BX2 - BX1) // TILE + 1, (BZ2 - BZ1) // TILE + 1
BY = "bdubs-interlagos"
BAND = 16   # blocks in from the box edge where the outside land can have reached
OUT = APP / "out" / "interlagos_edge"


def bridge(*args):
    env = {**os.environ, "PYTHONPATH": str(APP), "BRIDGE_OFFLINE": "1"}
    return subprocess.run([sys.executable, "-m", "bridge", *args], cwd=ROOT, capture_output=True, text=True,
                          env=env)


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
    g = HERE / "ground/tiles"
    c = APP / "out/interlagos_clearance"
    out = [g / f"deep_{i}_{j}.grid.json", g / f"ground_{i}_{j}.grid.json", g / f"dams_{i}_{j}.grid.json",
           g / f"trunks_{i}_{j}.grid.json", g / f"crowns_{i}_{j}.grid.json",
           HERE / f"track/tiles/interlagos_track_{i}_{j}.grid.json", HERE / f"buildings/tile_{i}_{j}.grid.json",
           c / f"interlagos_clearance_buildings_{i}_{j}.grid.json", c / f"interlagos_clearance_trees_{i}_{j}.grid.json"]
    return [p for p in out if p.exists()]


def near_edge(x, z):
    return min(x - BX1, BX2 - x, z - BZ1, BZ2 - z) < BAND


def write(name, cells):
    xs = [k[0] for k in cells]
    ys = [k[1] for k in cells]
    zs = [k[2] for k in cells]
    x1, x2, y1, y2, z1, z2 = min(xs), max(xs), min(ys), max(ys), min(zs), max(zs)
    w, h, d = x2 - x1 + 1, y2 - y1 + 1, z2 - z1 + 1
    origin = [x1 + w // 2, y1, z2]
    local = {(x - origin[0], y - y1, z2 - z): b for (x, y, z), b in cells.items()}
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / f"{name}.grid.json"
    path.write_text(json.dumps(to_grid((w, h, d), local, name=name, origin=origin, facing="north"),
                               ensure_ascii=False), encoding="utf-8")
    return path, ["--at", *map(str, origin), "--facing", "north"]


def first(r):
    return (r.stdout.strip().splitlines() or [""])[0]


def check(i, j):
    x1, z1, x2, z2 = tile_box(i, j)
    want = {}
    for p in layers(i, j):
        for (x, y, z), b in world_cells(p).items():
            if x1 <= x <= x2 and z1 <= z <= z2:
                want[x, y, z] = b
    if not want:
        return "no grids", 0, 0
    name = f"interlagos_edge_{i}_{j}"
    path, at = write(name, want)
    c = bridge("compare", str(path.relative_to(ROOT)), *at)
    fix = APP / "out" / f"{name}.fix.grid.json"
    if c.returncode == 0 or not fix.exists():
        return f"clean | {first(c)}", 0, 0
    fd = json.loads(fix.read_text(encoding="utf-8"))
    fo = fd["origin"]
    _, fc = read_grid(fd)
    diff = {(fo[0] + r, fo[1] + u, fo[2] - f): b for (r, u, f), b in fc.items()}
    keep = {k: b for k, b in diff.items() if near_edge(k[0], k[2])}
    inner = len(diff) - len(keep)
    if not keep:
        return f"nothing near the edge ({inner} further in) | {first(c)}", 0, inner
    sys.path.insert(0, str(APP))
    from builds.interlagos.buildings import plan as P
    W = P.world()
    for (x, y, z), b in keep.items():
        was = W.block(x, y, z).replace("minecraft:", "").split("[")[0]
        STATS[was] = STATS.get(was, 0) + 1
        side = "west" if x - BX1 < BAND else "east" if BX2 - x < BAND else "north" if z - BZ1 < BAND else "south"
        SIDES[side] = SIDES.get(side, 0) + 1
        band = "below y 0" if y < 0 else "y 0-61" if y < 62 else "y 62 and up"
        YS[band] = YS.get(band, 0) + 1
    fpath, fat = write(name + "_fix", keep)
    rel = str(fpath.relative_to(ROOT))
    bridge("put", rel, *fat, "--say", f"Interlagos: edge tile {i},{j} fix", "--by", BY)
    c2 = bridge("compare", rel, *fat)
    if c2.returncode:
        again = APP / "out" / f"{name}_fix.fix.grid.json"
        if again.exists():
            bridge("put", str(again.relative_to(ROOT)), *fat, "--say", f"Interlagos: edge tile {i},{j} fix",
                   "--by", BY)
        c2 = bridge("compare", rel, *fat)
    return f"fixed {len(keep)} cells ({inner} further in, left) | {first(c)} || after: {first(c2)}", len(keep), inner


FLUID = ("water", "lava", "bubble_column")
STATS, SIDES, YS = {}, {}, {}   # what the fixed cells held, which edge, which depth


def lip(seal=False):
    sys.path.insert(0, str(APP))
    from builds.interlagos.buildings import plan as P
    W = P.world()
    name = lambda x, y, z: W.block(x, y, z).replace("minecraft:", "").split("[")[0]
    ring = []
    for x in range(BX1, BX2 + 1):
        ring += [((x, BZ1), (x, BZ1 - 1)), ((x, BZ2), (x, BZ2 + 1))]
    for z in range(BZ1, BZ2 + 1):
        ring += [((BX1, z), (BX1 - 1, z)), ((BX2, z), (BX2 + 1, z))]
    found = {}
    for (ix, iz), (ox, oz) in ring:
        for y in range(-60, 260):
            o = name(ox, y, oz)
            if not o.startswith(FLUID):
                continue
            if y <= F["sea_y"] and o == "water":
                continue      # the sea at y 62 and below may fill in (brief)
            i_ = name(ix, y, iz)
            if i_ in ("air", "cave_air") or i_.startswith(FLUID):
                found[ix, y, iz] = "stone"
    # what already ran in: the fluid joined to each lip cell inside the box, near the edge
    seen, todo = set(found), list(found)
    while todo:
        x, y, z = todo.pop()
        for dx, dy, dz in ((1, 0, 0), (-1, 0, 0), (0, -1, 0), (0, 1, 0), (0, 0, 1), (0, 0, -1)):
            k = (x + dx, y + dy, z + dz)
            if k in seen or not (BX1 <= k[0] <= BX2 and BZ1 <= k[2] <= BZ2) or not near_edge(k[0], k[2]):
                continue
            if name(*k).startswith(FLUID):
                seen.add(k)
                todo.append(k)
                found.setdefault(k, "air")
    print(f"{sum(1 for v in found.values() if v == 'stone')} lip cells where fluid outside meets air or "
          f"fluid inside; {sum(1 for v in found.values() if v == 'air')} fluid cells run in from them")
    for k in sorted(found)[:40]:
        print("  ", k, name(k[0], k[1], k[2]))
    if seal and found:
        path, at = write("interlagos_edge_lip_seal", found)
        r = bridge("put", str(path.relative_to(ROOT)), *at, "--say", "Interlagos: edge lip seal", "--by", BY)
        print(first(r))
        print(first(bridge("compare", str(path.relative_to(ROOT)), *at)))


def main():
    if sys.argv[1] == "lip":
        lip("--seal" in sys.argv)
        return
    tiles = [tuple(map(int, a.split(","))) for a in sys.argv[2:]] or edge_tiles()
    tot = inn = 0
    for i, j in tiles:
        msg, n, inner = check(i, j)
        tot += n
        inn += inner
        print(time.strftime("%H:%M:%S"), f"edge tile {i},{j}:", msg, flush=True)
    print(f"{len(tiles)} edge tiles, {tot} cells fixed near the edge, {inn} differing further in")
    print("held before:", sorted(STATS.items(), key=lambda kv: -kv[1]))
    print("by edge:", SIDES, "by depth:", YS)


if __name__ == "__main__":
    main()
