"""Istanbul Park riding clearance: put the generator fixes into the world (rage-istanbul_park).

    BRIDGE_OFFLINE=1 PYTHONPATH=. python3 builds/istanbul_park/clearance_fix.py [--dry]

Run from app/. The finishing pass changed three things, each to 5 blocks of air for a rider:

- track/plan.py (rage's): the three covered footbridges over the lap (turn 2, the back straight,
  turn 8) one higher, `FOOT_AIR` 4 -> 5 (stair towers one taller with them); the two tunnels under
  the track one deeper, `TUNNEL_AIR` 4 -> 5 (the roof stays just under the track, so the floor and
  its ramps go one lower).
- buildings/gen.py (zonex's pit building, fixed by rage): the garage doors to the pit lane open to
  the slab, `GARAGE_OPEN` (the quartz lintel at 5 left 4 of air).
- two trees (synn0's ground) whose limbs hang 2-3 over a road and a farm track: the logs, leaves and
  fences within 5 over the way are cut, read from the world (tree sites are global in the ground
  generator and cannot be told apart there, so a ground rebuild brings these limbs back: run this
  after the buildings pass).

A rebuild from the generators has the first two. This builds each piece with the old and the new
values and puts only the cells that differ, tile by tile, so nothing placed since is touched;
a cell whose world block is not the old value is left and reported. Then compares each patch and
re-puts what differs.
"""
import argparse
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
APP = HERE.parents[1]
ROOT = APP.parent
sys.path[:0] = [str(HERE / "track")]
import plan as TP  # noqa: E402  (track plan)

from builds.istanbul_park.buildings import gen  # noqa: E402
from builds.istanbul_park.buildings import plan as P  # noqa: E402
from builds.istanbul_park.buildings import tile as T  # noqa: E402

OUT = APP / "out" / "istanbul_park_clearance"
BY = "rage-istanbul_park"
# the tree limbs over ways (clearance spots 11 and 12 of the scan before): (x1, z1, x2, z2)
TREES = [(16611, 9100, 16612, 9102), (17748, 7787, 17752, 7793)]
TREE_BLOCKS = ("_log", "leaves", "_fence", "_wood")


def track_cells(plan):
    cells = {}
    for k in plan.open_air:
        cells[k] = "air"
    for k, b in plan.carve.items():
        cells[k] = b
    for k, b in plan.above.items():
        cells[k] = b
    return cells


def track_diff():
    TP.FOOT_AIR, TP.TUNNEL_AIR = 4, 4
    old = track_cells(TP.build_plan(verbose=False))
    TP.FOOT_AIR, TP.TUNNEL_AIR = 5, 5
    new = track_cells(TP.build_plan(verbose=False))
    out = {}
    for k in set(old) | set(new):
        a, n = old.get(k), new.get(k, "air")  # None: the old plan left the world's own block there
        if a != n:
            out[k] = (a, n)
    return out


def pit_diff():
    T.load_ground()
    keep = P.keepout()
    out = {}
    for b in T.buildings():
        if b.kind != "pit":
            continue
        gen.GARAGE_OPEN = False
        old = dict(gen.build(b).blocks)
        gen.GARAGE_OPEN = True
        o = gen.build(b)
        new = dict(o.blocks)
        for k in set(old) | set(new):
            a, n = old.get(k), new.get(k, "air")
            if a == n:
                continue
            x, y, z = k
            if not P.in_box(x, z) or y > P.TOP_Y:
                continue
            if (x, z) in keep and not ((x, z) in o.extra and y >= o.extra[x, z] - 1):
                continue
            out[k] = (a, n)
    return out


def tree_diff():
    w = P.world()
    out = {}
    for x1, z1, x2, z2 in TREES:
        for x in range(x1 - 1, x2 + 2):
            for z in range(z1 - 1, z2 + 2):
                y, _ = P.column_top(x, z)
                if y is None or any(t in w.block(x, y + 1, z) for t in TREE_BLOCKS):
                    continue  # a trunk stands here: only limbs over the way are cut
                for yy in range(y + 1, y + 6):
                    b = w.block(x, yy, z)
                    if any(t in b for t in TREE_BLOCKS):
                        out[x, yy, z] = (b, "air")
    return out


def write(tag, i, j, cells):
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
    path = OUT / f"istanbul_park_clearance_{tag}_{i}_{j}.grid.json"
    path.write_text(json.dumps({"name": f"istanbul_park-clearance-{tag}-{i}-{j}", "origin": [X, Y, Z],
                                "facing": "north", "size": [w, h, d], "palette": pal, "layers": layers},
                               ensure_ascii=False), encoding="utf-8")
    return path, (X, Y, Z)


def run(*args):
    r = subprocess.run([sys.executable, "-m", "bridge", *args], cwd=ROOT, capture_output=True, text=True,
                       env={**__import__("os").environ, "PYTHONPATH": str(APP)})
    tail = (r.stdout + r.stderr).strip().splitlines()[-2:]
    print("  $", args[0], "|", " / ".join(t[:200] for t in tail), flush=True)
    return r.returncode


def same(a, b):
    return a.split("[")[0] == b.split("[")[0] if "[" not in a else a == b


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry", action="store_true")
    a = ap.parse_args()
    w = P.new_world()
    bad = []
    for tag, diff in (("pit", pit_diff()), ("track", track_diff()), ("trees", tree_diff())):
        cells, stale = {}, []
        for k, (old, new) in diff.items():
            now = w.block(*k)
            if tag == "trees" or old is None or same(old, now) or (old == "air" and now in ("air", "cave_air")):
                cells[k] = new
            elif now.split("[")[0] == new.split("[")[0]:
                continue  # already as wanted
            else:
                stale.append((k, old, now, new))
        by_tile = {}
        for k, v in cells.items():
            by_tile.setdefault(P.tile_of(k[0], k[2]), {})[k] = v
        print(f"{tag}: {len(diff)} cells change, {len(cells)} to put in {len(by_tile)} tiles, "
              f"{len(stale)} left (the world holds something else)", flush=True)
        for s in stale[:20]:
            print("   left", s, flush=True)
        for (i, j), cs in sorted(by_tile.items()):
            path, at = write(tag, i, j, cs)
            print(f"{tag} tile {i},{j}: {len(cs)} cells -> {path.name}", flush=True)
            if a.dry:
                continue
            at = [str(v) for v in at]
            rel = str(path.relative_to(ROOT))
            say = f"Istanbul Park: riding clearance, {tag} tile {i},{j}"
            run("put", rel, "--at", *at, "--facing", "north", "--say", say, "--by", BY)
            rc = run("compare", rel, "--at", *at, "--facing", "north")
            if rc:
                fix = APP / "out" / f"istanbul_park-clearance-{tag}-{i}-{j}.fix.grid.json"
                if fix.exists():
                    run("put", str(fix.relative_to(ROOT)), "--at", *at, "--facing", "north", "--say", say,
                        "--by", BY)
                rc = run("compare", rel, "--at", *at, "--facing", "north")
            if rc:
                bad.append((tag, i, j))
    print("left differing:", bad)


if __name__ == "__main__":
    main()
