"""Riding-clearance pass on finished track tiles (rage-monza, 2026-12-13).

    PYTHONPATH=.:builds/monza/track python3 builds/monza/track/fix_clearance.py OLD_TILES_DIR I,J [I,J ...]

The plan now gives every tunnel 5 of air (TUNNEL_AIR), stands the oval on pillars only
where 5 of air fit under its beams (LIFT_AIR; lower, it sits on a solid embankment) and
roofs the covered footbridge 5 over its deck. A tile already in the world is rebuilt
offline-style (build(..., dry=True) reads the world and writes the whole grid), then only
the cells that changed in the tunnel, oval and footbridge columns are put, so nothing
another builder placed since is touched. The patch is compared and re-put until clean.
"""
import json
import pickle
import sys
from pathlib import Path

import plan as PL
import tile as T
from bridge.cube import read_grid, to_grid

OLD_PLAN = None


def world_cells(path):
    if not Path(path).exists():
        return {}
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    ox, oy, oz = data["origin"]
    _, cells = read_grid(data)
    return {(ox + r, oy + u, oz - f): b for (r, u, f), b in cells.items()}


def patch(i, j, p, old_dir):
    x1, z1, x2, z2 = T.tile_box(i, j)
    inside = lambda x, z: x1 <= x <= x2 and z1 <= z <= z2
    name = f"monza_track_{i}_{j}"
    old = world_cells(Path(old_dir) / f"{name}.grid.json")
    res = T.build(i, j, p, dry=True)
    if res is None:
        return "nothing here"
    new = world_cells(T.OUT / f"{name}.grid.json")
    # the columns this pass changes
    span = {}
    for src in (p.carve, OLD_PLAN.carve):
        for (x, y, z) in src:
            if inside(x, z):
                lo, hi = span.get((x, z), (y, y))
                span[x, z] = (min(lo, y), max(hi, y))
    for src in (p.above, OLD_PLAN.above):
        for (x, y, z) in src:
            if inside(x, z) and p.above.get((x, y, z)) != OLD_PLAN.above.get((x, y, z)):
                lo, hi = span.get((x, z), (y, y))
                span[x, z] = (min(lo, y), max(hi, y))
    oval = {c: o for c, o in p.oval.items() if inside(*c) and not o.get("over")}
    out = {}
    for (x, y, z), b in new.items():
        c = (x, z)
        hit = (c in span and span[c][0] - 1 <= y <= span[c][1] + 1) or (c in oval and y <= oval[c]["y"])
        if hit and old.get((x, y, z)) != b:
            out[x, y, z] = b
    if not out:
        return "no change"
    xs = [k[0] for k in out]
    ys = [k[1] for k in out]
    zs = [k[2] for k in out]
    bx1, bx2, lo, hi, bz1, bz2 = min(xs), max(xs), min(ys), max(ys), min(zs), max(zs)
    W, H, D = bx2 - bx1 + 1, hi - lo + 1, bz2 - bz1 + 1
    origin = [bx1 + W // 2, lo, bz2]
    local = {(x - origin[0], y - lo, bz2 - z): b for (x, y, z), b in out.items()}
    pname = f"monza_clearance_track_{i}_{j}"
    grid = to_grid((W, H, D), local, name=pname, origin=origin, facing="north")
    path = T.OUT / f"{pname}.grid.json"
    path.write_text(json.dumps(grid, ensure_ascii=False), encoding="utf-8")
    rel = str(path.relative_to(T.ROOT))
    at = ["--at", *map(str, origin), "--facing", "north"]
    say = f"Monza: riding clearance, track tile {i},{j}"
    T.bridge("cmd", f"forceload add {bx1} {bz1} {bx2} {bz2}", check=True)
    try:
        T.wait_loaded(bx1, bz1, bx2, bz2)
        T.bridge("put", rel, *at, "--say", say, "--by", T.BY)
        line = ""
        for attempt in range(3):
            c = T.bridge("compare", rel, *at)
            line = (c.stdout.strip().splitlines() or [""])[0]
            if c.returncode == 0:
                break
            fix = T.APP / "out" / f"{pname}.fix.grid.json"
            if not fix.exists():
                break
            T.bridge("put", str(fix.relative_to(T.ROOT)), *at, "--say", say, "--by", T.BY)
    finally:
        T.bridge("cmd", f"forceload remove {bx1} {bz1} {bx2} {bz2}")
    return f"{len(out)} cells | {line}"


def main():
    global OLD_PLAN
    old_dir = sys.argv[1]
    OLD_PLAN = pickle.loads((Path(old_dir).parent / "plan.pickle").read_bytes())
    p = PL.load()
    for a in sys.argv[2:]:
        i, j = map(int, a.split(","))
        T.log(f"tile {i},{j}:", patch(i, j, p, old_dir))


if __name__ == "__main__":
    main()
