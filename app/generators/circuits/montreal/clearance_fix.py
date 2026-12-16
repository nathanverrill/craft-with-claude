"""Circuit Gilles Villeneuve riding clearance: put the generator fixes into the world (rage-montreal).

    BRIDGE_OFFLINE=1 PYTHONPATH=.:builds/montreal/track python3 -m builds.montreal.clearance_fix [--dry]

Run from app/. The finishing pass (2026-12-13) changed these generators so a rebuild has the fix:

- track/plan.py (rage): the Pont de la Concorde's approach holds 5 blocks of air over Chemin
  Macdonald where the road passes under it (UNDER_ROADS, ROAD_AIR, ROAD_GRADE); where a bridge
  ramp comes down with less than 5 of air under it, the space is filled as a stone-brick
  embankment instead of being left as a low void over the paths (FILL_AIR 3 -> 5).
- buildings/gen.py (grian's, fixed by rage-montreal): the pit garages' doors open the full
  garage height, no lintel at h 5 (GARAGE_LINTEL).
- buildings/expo.py (grian's, fixed by rage-montreal): boathouse boat doors 5 -> 6 m
  (BOAT_DOOR_M), the Korean pavilion's open hall 5 -> 6 m (KOREA_H_M), the Québec pavilion's
  recessed ground-floor arcade 4 -> 6 m (QUEBEC_GROUND_M).

This builds each changed piece with the old and the new values and puts only the cells that
differ, tile by tile, so nothing placed since (ground, other buildings) is touched; then compares
each patch and puts what differs. On a rebuild from the generators nothing needs running: the
tiles come out fixed. Also rewrites track/plan.pickle with the new plan.
"""
import argparse
import json
import pickle
import subprocess
import sys

import plan as PL  # builds/montreal/track on PYTHONPATH

from .buildings import expo as E
from .buildings import gen
from .buildings import plan as P
from .buildings import tile as T

OUT = P.APP / "out" / "montreal_clearance"
BY = "rage-montreal"
OLD = {"GARAGE_LINTEL": True, "BOAT_DOOR_M": 5.0, "KOREA_H_M": 5.0, "QUEBEC_GROUND_M": 4.0,
       "UNDER_ROADS": {}, "FILL_AIR": 3}
NEW = {"GARAGE_LINTEL": False, "BOAT_DOOR_M": 6.0, "KOREA_H_M": 6.0, "QUEBEC_GROUND_M": 6.0,
       "UNDER_ROADS": dict(PL.UNDER_ROADS), "FILL_AIR": PL.FILL_AIR}


def use(v):
    gen.GARAGE_LINTEL = v["GARAGE_LINTEL"]
    E.BOAT_DOOR_M, E.KOREA_H_M, E.QUEBEC_GROUND_M = v["BOAT_DOOR_M"], v["KOREA_H_M"], v["QUEBEC_GROUND_M"]
    PL.UNDER_ROADS, PL.FILL_AIR = v["UNDER_ROADS"], v["FILL_AIR"]


def track_cells():
    use(OLD)
    old = PL.build_plan(verbose=False)
    use(NEW)
    new = PL.build_plan(verbose=False)
    # the plan last put (an earlier run of this fix) may hold cells neither old nor new has
    last = pickle.loads(PL.CACHE.read_bytes()).above if PL.CACHE.exists() else {}
    PL.CACHE.write_bytes(pickle.dumps(new))
    cells = {}
    for k in set(old.above) | set(new.above) | set(last):
        n = new.above.get(k, "air")
        if (old.above.get(k) != n or last.get(k, "air") != n) and P.in_box(k[0], k[2]):
            cells[k] = n
    return cells


def fixed(b):
    return b.kind in ("pit", "korea", "quebec") or (b.kind == "boathall" and not b.name.startswith("Pavillon"))


def merged(b):
    o = gen.build(b)
    if o is None:
        return {}, o
    out = {k: v for k, v in o.soft.items() if T.FOOT.get((k[0], k[2]), b.id) == b.id}
    out.update(o.blocks)
    return out, o


def building_cells():
    T.load_ground()
    keep = P.keepout()
    cells = {}
    for b in T.buildings():
        if not fixed(b):
            continue
        use(OLD)
        old, _ = merged(b)
        use(NEW)
        new, o = merged(b)
        n0 = len(cells)
        for k in set(old) | set(new):
            a, n = old.get(k), new.get(k, "air")
            if a == n:
                continue
            x, y, z = k
            if not P.in_box(x, z) or y > P.TOP_Y:
                continue
            if (x, z) in keep and not ((x, z) in o.extra and y >= o.extra[x, z] - 1):
                continue
            cells[k] = n
        print(f"  {b.kind} {b.id} {b.name[:40]}: {len(cells) - n0} cells", flush=True)
    return cells


def write(i, j, cells):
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
    path = OUT / f"montreal_clearance_{i}_{j}.grid.json"
    path.write_text(json.dumps({"name": f"montreal-clearance-{i}-{j}", "origin": [X, Y, Z], "facing": "north",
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
    cells = track_cells()
    print(f"track: {len(cells)} cells", flush=True)
    bc = building_cells()
    clash = [k for k in bc if k in cells]
    print(f"buildings: {len(bc)} cells ({len(clash)} also in the track patch; the building wins)", flush=True)
    cells.update(bc)
    by_tile = {}
    for k, v in cells.items():
        by_tile.setdefault(P.tile_of(k[0], k[2]), {})[k] = v
    print(f"{len(cells)} cells in {len(by_tile)} tiles", flush=True)
    bad = []
    for (i, j), cs in sorted(by_tile.items()):
        path, at = write(i, j, cs)
        print(f"tile {i},{j}: {len(cs)} cells -> {path.name}", flush=True)
        if a.dry:
            continue
        at = [str(v) for v in at]
        say = f"Circuit Gilles Villeneuve: riding clearance tile {i},{j}"
        run("put", str(path), "--at", *at, "--facing", "north", "--say", say, "--by", BY)
        rc = run("compare", str(path), "--at", *at, "--facing", "north")
        if rc:
            fix = P.APP / "out" / f"montreal_clearance_{i}_{j}.fix.grid.json"
            if fix.exists():
                run("put", str(fix), "--at", *at, "--facing", "north", "--say", say, "--by", BY)
            rc = run("compare", str(path), "--at", *at, "--facing", "north")
        if rc:
            bad.append((i, j))
    print("left differing:", bad)


if __name__ == "__main__":
    main()
