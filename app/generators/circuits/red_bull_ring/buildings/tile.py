"""Red Bull Ring buildings, one tile at a time (grian; machinery after keralis's Spa and Monaco).

    python3 -m builds.red_bull_ring.buildings.tile I J [--grid] [--put] [--done] [--only KINDS]

Run from app/ (BRIDGE_OFFLINE=1 in the build window). The ground under every building
was read once from the saved world before anything of ours went in (plan.py survey), so
a tile needs no survey: --grid writes builds/red_bull_ring/buildings/tile_I_J.grid.json
(every building whose blocks fall in the tile, foundations down to bdubs's ground,
ground cut away above, nothing within 5 m of the lap, overhangs never over another
building); --put places it, compares, puts what differs and compares again; --done adds
[I, J] to builds/red_bull_ring/buildings_done.json.
"""
import argparse
import json
import subprocess
import sys
from pathlib import Path

from . import gen
from . import plan as P

HERE = Path(__file__).resolve().parent
DONE = HERE.parent / "buildings_done.json"
BY = "grian-red_bull_ring"
ONLY = None
_ALL = None
FOOT = {}  # column -> building id


def buildings():
    global _ALL
    if _ALL is None:
        _ALL = P.load()
        for b in _ALL:
            for c in b.cells:
                FOOT.setdefault(c, b.id)
    return [b for b in _ALL if ONLY is None or b.kind in ONLY]


_GEN = {}


def blocks_of(b):
    if b.id not in _GEN:
        _GEN[b.id] = gen.build(b)
    return _GEN[b.id]


def tile_range(i, j):
    x0 = P.TX0 + P.TILE * i
    z0 = P.TZ0 + P.TILE * j
    return x0, z0, min(x0 + P.TILE - 1, P.BOX[2]), min(z0 + P.TILE - 1, P.BOX[3])


def in_tile(i, j):
    x0, z0, x1, z1 = tile_range(i, j)
    out = []
    for b in buildings():
        bx0, bz0, bx1, bz1 = b.bbox
        if bx1 + 24 < x0 or bx0 - 24 > x1 or bz1 + 24 < z0 or bz0 - 24 > z1:
            continue
        o = blocks_of(b)
        if o is None:
            continue
        xs = [p[0] for p in o.blocks] + [p[0] for p in o.soft] + [c[0] for c in o.ground_set] + \
             [c[0] for c in o.on_ground] + [a[0] for a in o.anchored]
        zs = [p[2] for p in o.blocks] + [p[2] for p in o.soft] + [c[1] for c in o.ground_set] + \
             [c[1] for c in o.on_ground] + [a[1] for a in o.anchored]
        if any(x0 - 3 <= x <= x1 + 3 for x in xs) and any(z0 - 3 <= z <= z1 + 3 for z in zs):
            out.append((b, o))
    return out


def name(i, j):
    return f"red-bull-ring-buildings-{i}-{j}" + ("-" + "-".join(sorted(ONLY)) if ONLY else "")


def cells_for(i, j):
    """{(x, y, z): block} for the tile."""
    x0, z0, x1, z1 = tile_range(i, j)
    hard, soft_keep = P.keepout()
    core = P.core()

    def inside(x, z):
        return x0 <= x <= x1 and z0 <= z <= z1

    cells = {}
    owner = {}
    built = []
    pairs = in_tile(i, j)
    for b, o in pairs:  # 1. each building's own blocks, foundations, cut ground
        n = 0
        colmax = {}
        for (x, y, z), blk in o.blocks.items():
            if not inside(x, z) or (x, z) in hard or y > P.TOP_Y:
                continue
            if (x, z) in soft_keep and FOOT.get((x, z)) != b.id and not (
                    (x, z) in o.over and y >= o.over[x, z]):
                continue
            if FOOT.get((x, z), b.id) != b.id and b.kind != "pit":
                continue  # another building's footprint: theirs
            cells[x, y, z] = blk
            owner[x, y, z] = b.id
            colmax[x, z] = max(colmax.get((x, z), -999), y)
            n += 1
        for (x, z), (fy, found) in o.cols.items():
            if not inside(x, z) or (x, z) in hard or FOOT.get((x, z), b.id) != b.id:
                continue
            g = P.ground_y(x, z)
            for y in range(fy - 1, g, -1):
                cells[x, y, z] = found
                owner[x, y, z] = b.id
            for y in range(colmax.get((x, z), fy) + 1, g + 1):  # ground above the building is cut away
                cells[x, y, z] = "air"
        if n:
            built.append(b)
    for b, o in pairs:  # 2. what reaches past the footprint, never over another building
        for (x, y, z), blk in o.soft.items():
            if not inside(x, z) or y > P.TOP_Y or (x, z) in core:
                continue
            if ((x, z) in hard or (x, z) in soft_keep) and not ((x, z) in o.over and y >= o.over[x, z]):
                continue  # only a roof high over the pit lane and the verge
            f = FOOT.get((x, z))
            if f is not None and f != b.id:
                continue
            if (x, y, z) in cells and owner.get((x, y, z)) != b.id:
                continue
            if y <= P.ground_y(x, z):
                continue  # never into the bank
            cells[x, y, z] = blk
            owner[x, y, z] = b.id
    for b, o in pairs:  # 3. the ground round it: paths, props, trees
        def free(x, z):
            return inside(x, z) and (x, z) not in hard and (x, z) not in soft_keep and (x, z) not in FOOT
        for (x, z), blk in o.ground_set.items():
            if free(x, z) and P.ground_block(x, z) in ("grass_block", "dirt", "coarse_dirt", "podzol",
                                                       "dirt_path", "gravel", "rooted_dirt", "mud"):
                g = P.ground_y(x, z)
                if (x, g + 1, z) in cells:
                    continue
                cells[x, g, z] = blk
        for (x, z), stack in o.on_ground.items():
            if not free(x, z) or P.ground_block(x, z) not in ("grass_block", "dirt", "coarse_dirt", "podzol",
                                                               "dirt_path", "gravel", "stone", "smooth_stone",
                                                               "polished_andesite", "andesite"):
                continue
            g = P.ground_y(x, z)
            if any((x, g + 1 + k, z) in cells for k in range(len(stack))):
                continue
            for k, blk in enumerate(stack):
                cells[x, g + 1 + k, z] = blk
        for ax_, az_, parts in o.anchored:
            if not free(ax_, az_) or P.ground_block(ax_, az_) != "grass_block":
                continue
            g = P.ground_y(ax_, az_)
            ok = all(free(ax_ + dx, az_ + dz) or not inside(ax_ + dx, az_ + dz) for dx, _, dz, _ in parts)
            if not ok:
                continue
            for dx, dy, dz, blk in parts:
                x, y, z = ax_ + dx, g + dy, az_ + dz
                if inside(x, z) and (x, y, z) not in cells and y > P.ground_y(x, z):
                    cells[x, y, z] = blk
    return cells, built


def grid(i, j):
    cells, built = cells_for(i, j)
    if not cells:
        return None, None
    xs = [c[0] for c in cells]
    ys = [c[1] for c in cells]
    zs = [c[2] for c in cells]
    bx0, bx1, ylo, yhi, bz0, bz1 = min(xs), max(xs), min(ys), max(ys), min(zs), max(zs)
    w, h, d = bx1 - bx0 + 1, yhi - ylo + 1, bz1 - bz0 + 1
    from bridge.cube import CHARS, FIXED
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
        rows = []
        for f in range(d):
            z = bz1 - f
            rows.append("".join(chars.get(cells.get((bx0 + q, y, z)), " ") for q in range(w)).rstrip())
        while rows and not rows[-1]:
            rows.pop()
        layers.append(rows)
    while layers and not layers[-1]:
        layers.pop()
    X, Y, Z = bx0 + w // 2, ylo, bz1
    out = HERE / f"tile_{i}_{j}{'_' + '_'.join(sorted(ONLY)) if ONLY else ''}.grid.json"
    out.write_text(json.dumps({"name": name(i, j), "origin": [X, Y, Z], "facing": "north", "size": [w, h, d],
                               "palette": pal, "layers": layers}, ensure_ascii=False), encoding="utf-8")
    kinds = {}
    for b in built:
        kinds[b.kind] = kinds.get(b.kind, 0) + 1
    print(f"Wrote {out.name}: {len(cells)} cells, {len(built)} buildings {kinds}, size {w}x{h}x{d} at {X} {Y} {Z}",
          flush=True)
    return out, (X, Y, Z)


def run(*args):
    print("$", " ".join(args[:2]), flush=True)
    r = subprocess.run([sys.executable, "-m", "bridge", *args], capture_output=True, text=True)
    for line in (r.stdout + r.stderr).strip().splitlines()[-3:]:
        print("   ", line[:300], flush=True)
    return r.returncode


def place(i, j, path, at):
    at = [str(v) for v in at]
    say = f"Red Bull Ring: buildings tile {i},{j}" + (f" ({', '.join(sorted(ONLY))})" if ONLY else "")
    run("put", str(path), "--at", *at, "--facing", "north", "--say", say, "--by", BY)
    rc = run("compare", str(path), "--at", *at, "--facing", "north")
    if rc:
        fix = P.APP / "out" / f"{name(i, j).replace('-', '_')}.fix.grid.json"
        if fix.exists():
            run("put", str(fix), "--at", *at, "--facing", "north", "--say", say, "--by", BY)
        rc = run("compare", str(path), "--at", *at, "--facing", "north")
    return rc


def mark_done(i, j):
    done = json.loads(DONE.read_text()) if DONE.exists() else []
    if [i, j] not in done:
        done.append([i, j])
    DONE.write_text(json.dumps(done))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("i", type=int)
    ap.add_argument("j", type=int)
    ap.add_argument("--grid", action="store_true")
    ap.add_argument("--put", action="store_true")
    ap.add_argument("--done", action="store_true")
    ap.add_argument("--only")
    a = ap.parse_args()
    global ONLY
    if a.only:
        ONLY = set(a.only.split(","))
    path, at = None, None
    if a.grid:
        path, at = grid(a.i, a.j)
    else:
        f = HERE / f"tile_{a.i}_{a.j}.grid.json"
        if f.exists():
            path, at = f, json.loads(f.read_text(encoding="utf-8"))["origin"]
    if a.put and path:
        rc = place(a.i, a.j, path, at)
        print("compare:", "clean" if rc == 0 else "differs")
        if rc == 0 and a.done:
            mark_done(a.i, a.j)
    elif a.done and path is None:
        mark_done(a.i, a.j)


if __name__ == "__main__":
    main()
