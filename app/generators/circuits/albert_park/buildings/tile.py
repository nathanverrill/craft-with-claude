"""Albert Park buildings, one tile at a time (grian; machinery after Jeddah's).

    python3 -m builds.albert_park.buildings.tile I J [--grid] [--put] [--done]

Run from app/ (BRIDGE_OFFLINE=1 while the server is stopped). --grid writes
builds/albert_park/buildings/tile_I_J.grid.json: every building whose blocks fall
in the tile, on the ground scar built (read once from the region files and kept
in ground.json, so a later run never takes our own blocks for ground),
foundations down to that ground, ground and stray tree crowns cut away above,
nothing on the keep-out; --put places it, compares, puts what differs and
compares again; --done adds [I, J] to builds/albert_park/buildings_done.json.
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
GROUND_DONE = HERE.parent / "ground_done.json"
GROUND_CACHE = HERE / "ground.json"
BY = "grian-albert_park"
FOOT = P.FOOT
_GEN = {}


def read(path):
    try:
        return {tuple(t) for t in json.loads(path.read_text())}
    except (OSError, ValueError):
        return set()


def load_ground():
    if not gen._G and GROUND_CACHE.exists():
        gen._G.update({tuple(map(int, k.split(","))): v for k, v in json.loads(GROUND_CACHE.read_text()).items()})


def save_ground():
    tmp = GROUND_CACHE.with_suffix(".tmp")
    tmp.write_text(json.dumps({f"{x},{z}": v for (x, z), v in gen._G.items()}))
    tmp.replace(GROUND_CACHE)


def buildings():
    return P.load()


def ready(b, ground_done):
    """A building is made only once scar's ground is in under all of it."""
    return all(t in ground_done for t in b.tiles() if 0 <= t[0] < P.NI and 0 <= t[1] < P.NJ)


def blocks_of(b):
    if b.id not in _GEN:
        load_ground()
        n = len(gen._G)
        _GEN[b.id] = gen.build(b)
        if len(gen._G) != n:
            save_ground()
    return _GEN[b.id]


def tile_range(i, j):
    x0 = P.TX0 + P.TILE * i
    z0 = P.TZ0 + P.TILE * j
    return x0, z0, min(x0 + P.TILE - 1, P.BOX[2]), min(z0 + P.TILE - 1, P.BOX[3])


def touching(i, j, margin=8):
    x0, z0, x1, z1 = tile_range(i, j)
    out = []
    for b in buildings():
        bx0, bz0, bx1, bz1 = b.bbox
        if bx1 + margin < x0 or bx0 - margin > x1 or bz1 + margin < z0 or bz0 - margin > z1:
            continue
        out.append(b)
    return out


def tile_ready(i, j, ground_done):
    return (i, j) in ground_done and all(ready(b, ground_done) for b in touching(i, j))


def name(i, j):
    return f"albert_park-buildings-{i}-{j}"


def grid(i, j):
    """The tile's grid file and origin, or (None, None) when nothing of ours is in it."""
    x0, z0, x1, z1 = tile_range(i, j)
    keep = P.keepout()
    P.new_world()  # read the region files as they are now
    cells = {}
    built = []
    for b in touching(i, j):
        o = blocks_of(b)
        if o is None:
            continue
        n = 0
        colmax, colmin = {}, {}
        for (x, y, z), blk in o.blocks.items():
            if not (x0 <= x <= x1 and z0 <= z <= z1) or y > P.TOP_Y:
                continue
            if (x, z) in keep and not ((x, z) in o.extra and y >= o.extra[x, z] - 1):
                continue
            cells[x, y, z] = blk
            if blk != "air":
                colmax[x, z] = max(colmax.get((x, z), -999), y)
            n += 1
        for (x, z), (fy, found) in o.cols.items():
            if not (x0 <= x <= x1 and z0 <= z <= z1) or (x, z) in keep:
                continue
            g = gen.ground(x, z)
            for y in range(fy - 1, g, -1):  # foundation down to the ground
                cells[x, y, z] = found
            top = colmax.get((x, z), fy)
            for y in range(top + 1, g + 1):  # ground standing above the building is cut away
                cells[x, y, z] = "air"
            # stray crowns and trunks of scar's trees over the building
            for y in range(max(top, g) + 1, max(top, g) + 16):
                if (x, y, z) in cells:
                    continue
                w = P.world().block(x, y, z)
                if "leaves" in w or w.endswith("_log") or "_log[" in w:
                    cells[x, y, z] = "air"
        for (x, y, z), blk in o.soft.items():  # overhangs, verandahs, decks: never over another
            if not (x0 <= x <= x1 and z0 <= z <= z1) or y > P.TOP_Y or (x, z) in keep:
                continue
            if FOOT.get((x, z), b.id) != b.id or (x, y, z) in cells:
                continue
            if (x, z) in P.CAR_ROADS and y - gen.ground(x, z) <= 5:
                # rage-albert_park, riding clearance: no eave or verandah over a car road
                # lower than 5 blocks of air; an eave put there before is taken out
                cells[x, y, z] = "air"
                continue
            cells[x, y, z] = blk
            n += 1
        for (x, z), stack in o.on_ground.items():  # street furniture on the ground
            if not (x0 <= x <= x1 and z0 <= z <= z1) or (x, z) in keep or (x, z) in FOOT:
                continue
            g = gen.ground(x, z)
            for k, blk in enumerate(stack):
                cells[x, g + 1 + k, z] = blk
            n += 1
        if n:
            built.append((b.id, b.kind, b.name))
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
    out = HERE / f"tile_{i}_{j}.grid.json"
    out.write_text(json.dumps({"name": name(i, j), "origin": [X, Y, Z], "facing": "north", "size": [w, h, d],
                               "palette": pal, "layers": layers}, ensure_ascii=False), encoding="utf-8")
    print(f"Wrote {out.name}: {len(cells)} cells, {len(built)} pieces, size {w}x{h}x{d} at {X} {Y} {Z}", flush=True)
    for bid, kind, nm in built:
        if kind not in ("house", "shed", "lightmast"):
            print(f"   {bid} {kind} {nm}", flush=True)
    return out, (X, Y, Z)


def run(*args):
    r = subprocess.run([sys.executable, "-m", "bridge", *args], capture_output=True, text=True)
    tail = (r.stdout + r.stderr).strip().splitlines()[-2:]
    print("  $", args[0], "|", " / ".join(t[:200] for t in tail), flush=True)
    return r.returncode


def place(i, j, path, at):
    """Put, compare, put what differs, compare again: 0 when clean."""
    at = [str(v) for v in at]
    say = f"Albert Park: buildings tile {i},{j}"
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
    tmp = DONE.with_suffix(".tmp")
    tmp.write_text(json.dumps(done))
    tmp.replace(DONE)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("i", type=int)
    ap.add_argument("j", type=int)
    ap.add_argument("--grid", action="store_true")
    ap.add_argument("--put", action="store_true")
    ap.add_argument("--done", action="store_true")
    a = ap.parse_args()
    path, at = None, None
    if a.grid:
        path, at = grid(a.i, a.j)
    else:
        f = HERE / f"tile_{a.i}_{a.j}.grid.json"
        if f.exists():
            path, at = f, json.loads(f.read_text(encoding="utf-8"))["origin"]
    rc = 0
    if a.put and path:
        rc = place(a.i, a.j, path, at)
        print("compare:", "clean" if rc == 0 else "differs")
    if a.done and rc == 0:
        mark_done(a.i, a.j)


if __name__ == "__main__":
    main()
