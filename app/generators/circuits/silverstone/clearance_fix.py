"""Silverstone riding clearance: put the generator fixes into the world (rage-silverstone).

    BRIDGE_OFFLINE=1 PYTHONPATH=.:builds/silverstone/track python3 -m builds.silverstone.clearance_fix [--dry] [--only wing,tunnels]

Run from app/. The finishing pass (2026-12-13) made two fixes, each to 5 blocks of air for a rider:

- zonex's Wing (buildings/gen.py wing(), GARAGE_AIR 5): the garage doors run up to the dark line at
  k 6; they had a header at k 5, 4 of air over the garage floor (scan spot 22, the north end door).
- rage's tunnels under Copse (track/plan.py tunnels_and_culverts(), TUNNEL_AIR 5): the roof stays just
  under the track, so the tunnel floor and its ramps go one block deeper; they had 4 of air (spot 21).

A rebuild from the generators has both. This puts only the cells that change, tile by tile, so nothing
placed since is touched: the Wing built with the old and the new value (moved by its pad delta, cut by
the keep-out as buildings/tile.py does), the tunnels carved with the old and the new value. It also
writes the new carve into track/plan.pickle so a track tile rebuilt from the cache has it. Each patch
is compared after the put and what differs put again. The building and track tile grids on disk are
the old ones: a rebuild from those grids must run this afterwards.
"""
import argparse
import json
import os
import pickle
import subprocess
import sys
from pathlib import Path

from .buildings import gen
from .buildings import plan as P
from .buildings import tile as T

HERE = Path(__file__).resolve().parent
OUT = P.APP / "out" / "silverstone_clearance"
BY = "rage-silverstone"


def wing_cells():
    ko = T.keep()
    cells = {}
    for b in T.buildings():
        if b.kind != "wing":
            continue
        gen.GARAGE_AIR = 4
        old = gen.build(b)
        gen.GARAGE_AIR = 5
        new = gen.build(b)
        dl = T.delta_of(b, new)
        assert dl is not None
        for k in set(old.blocks) | set(new.blocks):
            a, n = old.blocks.get(k), new.blocks.get(k, "air")
            if a == n:
                continue
            x, y, z = k
            if not P.in_box(x, z) or y + dl > P.TOP_Y:
                continue
            if (x, z) in ko and not ((x, z) in new.extra and y >= new.extra[x, z]):
                continue
            cells[x, y + dl, z] = n
    gen.GARAGE_AIR = 5
    return cells


def tunnel_cells(dry):
    import plan as PL  # builds/silverstone/track on the path
    p = PL.load()
    PL.TUNNEL_AIR = 4
    old = PL.tunnels_and_culverts(p.surf, p.flat)
    assert old == p.carve, "the cached carve is not the generator's at 4 of air"
    PL.TUNNEL_AIR = 5
    new = PL.tunnels_and_culverts(p.surf, p.flat)
    cells = {k: b for k, b in new.items() if old.get(k) != b}
    gone = [k for k in old if k not in new]
    print(f"tunnels: {len(cells)} cells change, {len(gone)} old cells not in the new carve (left)", flush=True)
    if not dry:
        p.carve = new
        PL.CACHE.write_bytes(pickle.dumps(p))
    return cells


def write(tag, i, j, cells):
    from bridge.cube import to_grid
    xs = [c[0] for c in cells]
    ys = [c[1] for c in cells]
    zs = [c[2] for c in cells]
    bx0, bx1, ylo, yhi, bz0, bz1 = min(xs), max(xs), min(ys), max(ys), min(zs), max(zs)
    w, h, d = bx1 - bx0 + 1, yhi - ylo + 1, bz1 - bz0 + 1
    X, Y, Z = bx0 + w // 2, ylo, bz1
    local = {(x - X, y - Y, Z - z): b for (x, y, z), b in cells.items()}
    OUT.mkdir(parents=True, exist_ok=True)
    name = f"silverstone_clearance_{tag}_{i}_{j}"
    path = OUT / f"{name}.grid.json"
    path.write_text(json.dumps(to_grid((w, h, d), local, name=name, origin=[X, Y, Z], facing="north"),
                               ensure_ascii=False), encoding="utf-8")
    return path, (X, Y, Z)


def run(*args):
    env = dict(os.environ, PYTHONPATH=str(P.APP), BRIDGE_OFFLINE="1")
    r = subprocess.run([sys.executable, "-m", "bridge", *args], capture_output=True, text=True,
                       cwd=P.APP.parent, env=env)
    tail = (r.stdout + r.stderr).strip().splitlines()[-2:]
    print("  $", args[0], "|", " / ".join(t[:200] for t in tail), flush=True)
    return r.returncode


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry", action="store_true")
    ap.add_argument("--only", default="wing,tunnels")
    a = ap.parse_args()
    only = set(a.only.split(","))
    sets = []
    if "wing" in only:
        sets.append(("wing", wing_cells()))
    if "tunnels" in only:
        sets.append(("tunnels", tunnel_cells(a.dry)))
    bad = []
    for tag, cells in sets:
        by_tile = {}
        for k, v in cells.items():
            by_tile.setdefault(P.tile_of(k[0], k[2]), {})[k] = v
        print(f"{tag}: {len(cells)} cells in {len(by_tile)} tiles", flush=True)
        for (i, j), cs in sorted(by_tile.items()):
            path, at = write(tag, i, j, cs)
            print(f"tile {i},{j}: {len(cs)} cells -> {path.name}", flush=True)
            if a.dry:
                continue
            at = [str(v) for v in at]
            rel = str(path.relative_to(P.APP.parent))
            say = f"Silverstone: riding clearance, {tag} tile {i},{j}"
            run("put", rel, "--at", *at, "--facing", "north", "--say", say, "--by", BY)
            rc = run("compare", rel, "--at", *at, "--facing", "north")
            if rc:
                fix = P.APP / "out" / f"{path.name.replace('.grid.json', '')}.fix.grid.json"
                if fix.exists():
                    run("put", str(fix.relative_to(P.APP.parent)), "--at", *at, "--facing", "north",
                        "--say", say, "--by", BY)
                rc = run("compare", rel, "--at", *at, "--facing", "north")
            if rc:
                bad.append((tag, i, j))
    print("left differing:", bad)


if __name__ == "__main__":
    main()
