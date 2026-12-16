"""Hungaroring riding clearance: put the generator fixes into the world (rage-hungaroring,
finishing pass 2026-12-13, offline).

    BRIDGE_OFFLINE=1 python3 -m builds.hungaroring.clearance_fix [--dry]

Run from app/. The finishing pass changed two generators so a rebuild has the fixes:

- keralis's buildings/gen.py: CANOPY_AIR 3 -> 5 (building=roof canopies on posts: posts
  two longer, roof two higher).
- rage's track/plan.py: TUNNEL_AIR 4 -> 5 (the walkable tunnels under the track: the roof
  stays pinned under the track, the floor goes one lower and the ramps one cell longer).
  The cached plan (track/plan.pickle) gets the new tunnel cells too.

This puts only the cells that change, tile by tile, so nothing placed since is touched;
then compares each patch and puts what differs. (COTA's script.)
"""
import argparse
import json
import pickle
import subprocess
import sys

from .buildings import gen
from .buildings import plan as P
from .buildings import tile as T

OUT = P.APP / "out" / "hungaroring_clearance"
BY = "rage-hungaroring"
TRACK = P.APP / "builds" / "hungaroring" / "track"


def canopy_cells():
    T.load_ground()
    keep = P.keepout()
    cells = {}
    for b in T.buildings():
        if b.kind != "canopy":
            continue
        res = []
        for air in (3, 5):
            gen.CANOPY_AIR = air
            o = gen.build(b)
            res.append(dict(o.blocks) if o else {})
        old, new = res
        for k in set(old) | set(new):
            a, n = old.get(k), new.get(k, "air")
            if a == n:
                continue
            x, y, z = k
            if not P.in_box(x, z) or y > P.TOP_Y or (x, z) in keep:
                continue
            cells[k] = n
    gen.CANOPY_AIR = 5
    return cells


def tunnel_cells(save):
    sys.path.insert(0, str(TRACK))
    import plan as PL
    p = PL.load()
    culverts, PL.CULVERTS = PL.CULVERTS, []
    res = []
    for air in (4, 5):
        PL.TUNNEL_AIR = air
        res.append(PL.tunnels_and_culverts(p.surf, p.flat))
    PL.CULVERTS = culverts
    old, new = res
    bad = sum(1 for k, v in old.items() if p.carve.get(k) != v)
    print(f"tunnels: old rule {len(old)} cells, {bad} not as in the cached plan", flush=True)
    cells = {k: v for k, v in new.items() if old.get(k) != v}
    gone = [k for k in old if k not in new]
    print(f"tunnels: {len(cells)} cells change, {len(gone)} old cells not in the new rule (left)", flush=True)
    if save and not bad:
        for k in gone:
            p.carve.pop(k, None)
        p.carve.update(new)
        PL.CACHE.write_bytes(pickle.dumps(p))
        print("tunnels: cached plan updated", flush=True)
    return {k: v for k, v in cells.items() if P.in_box(k[0], k[2])}


def write(name, cells):
    from bridge.cube import CHARS, FIXED
    xs = [c[0] for c in cells]
    ys = [c[1] for c in cells]
    zs = [c[2] for c in cells]
    bx0, bx1, ylo, yhi, bz0, bz1 = min(xs), max(xs), min(ys), max(ys), min(zs), max(zs)
    w, h, d = bx1 - bx0 + 1, yhi - ylo + 1, bz1 - bz0 + 1
    pal, chars = {}, {}
    spare = iter(CHARS)
    for blk in sorted(set(cells.values())):
        ch = FIXED.get(blk)
        if ch is None or ch in pal:
            ch = next(spare)
            while ch in pal or ch == " ":
                ch = next(spare)
        pal[ch] = blk
        chars[blk] = ch
    layers = []
    for u in range(h):
        y = ylo + u
        rows = ["".join(chars.get(cells.get((bx0 + q, y, bz1 - f)), " ") for q in range(w)).rstrip()
                for f in range(d)]
        while rows and not rows[-1]:
            rows.pop()
        layers.append(rows)
    X, Y, Z = bx0 + w // 2, ylo, bz1
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / f"{name}.grid.json"
    path.write_text(json.dumps({"name": name, "origin": [X, Y, Z], "facing": "north",
                                "size": [w, h, d], "palette": pal, "layers": layers}, ensure_ascii=False),
                    encoding="utf-8")
    return path, (X, Y, Z)


def run(*args):
    r = subprocess.run([sys.executable, "-m", "bridge", *args], capture_output=True, text=True)
    tail = (r.stdout + r.stderr).strip().splitlines()[-2:]
    print("  $", args[0], "|", " / ".join(t[:200] for t in tail), flush=True)
    return r.returncode


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry", action="store_true")
    a = ap.parse_args()
    bad = []
    for what, cells in (("canopies", canopy_cells()), ("tunnels", tunnel_cells(save=not a.dry))):
        by_tile = {}
        for k, v in cells.items():
            by_tile.setdefault(P.tile_of(k[0], k[2]), {})[k] = v
        print(f"{what}: {len(cells)} cells in {len(by_tile)} tiles", flush=True)
        for (i, j), cs in sorted(by_tile.items()):
            name = f"hungaroring_clearance_{what}_{i}_{j}"
            path, at = write(name, cs)
            print(f"tile {i},{j}: {len(cs)} cells -> {path.name}", flush=True)
            if a.dry:
                continue
            at = [str(v) for v in at]
            say = f"Hungaroring: riding clearance, {what} tile {i},{j}"
            run("put", str(path), "--at", *at, "--facing", "north", "--say", say, "--by", BY)
            rc = run("compare", str(path), "--at", *at, "--facing", "north")
            if rc:
                fix = P.APP / "out" / f"{name}.fix.grid.json"
                if fix.exists():
                    run("put", str(fix), "--at", *at, "--facing", "north", "--say", say, "--by", BY)
                rc = run("compare", str(path), "--at", *at, "--facing", "north")
            if rc:
                bad.append((what, i, j))
    print("left differing:", bad)


if __name__ == "__main__":
    main()
