"""Monza buildings, one tile at a time (keralis; Monaco's machinery).

    python3 -m builds.monza.buildings.tile I J [--survey] [--grid] [--put] [--compare] [--done] [--only KINDS]

Run from app/. --survey reads the ground of the tile's building columns with
`bridge cube` (after the README's forceload procedure); --grid writes
builds/monza/buildings/tile_I_J.grid.json: every building whose blocks fall in
the tile, set on the ground bdubs built (a building in the edge band, where the
ground eases into the sea, is lifted or lowered whole by the difference),
foundations down to that ground, nothing on the lap; --put places it with the
chunks held loaded; --compare checks it and puts what differs; --done adds
[I, J] to builds/monza/buildings_done.json.
"""
import argparse
import os
import json
import subprocess
import sys
import time
from pathlib import Path

from . import gen
from . import landmarks as L
from . import plan as P

HERE = Path(__file__).resolve().parent
DONE = HERE.parent / "buildings_done.json"
DELTAS = HERE / "deltas.json"
BY = "keralis-monza"
OFFLINE = os.environ.get("BRIDGE_OFFLINE") == "1"
NOT_GROUND = ("air", "leaves", "_log", "_wood", "grass", "fern", "flower", "sapling", "bush", "vine", "snow",
              "leaf_litter", "dandelion", "poppy", "tulip", "orchid", "allium", "bluet", "oxeye", "cornflower",
              "lily", "berry", "petals", "carpet", "torch", "lantern", "kelp", "seagrass", "mushroom", "dripleaf",
              "azalea", "rose", "peony", "lilac", "sunflower", "eyeblossom", "cactus", "sugar_cane", "bamboo",
              "glow_lichen", "beacon", "iron_block", "stained_glass")
ONLY = None  # a set of building kinds, for a landmark pass
SKIP_KINDS = set()  # kinds left to their own pass


_ALL = []


def buildings():
    if not _ALL:
        bs = P.load()
        for b in bs:
            gen.ALL_FOOT |= b.cells
        _ALL.extend(bs + L.load())
    return [b for b in _ALL if (ONLY is None or b.kind in ONLY) and b.kind not in SKIP_KINDS]


_GEN = {}


def blocks_of(b):
    if b.key not in _GEN:
        if b.kind in L.KINDS:
            o = getattr(L, "build_" + b.kind)(b)
        else:
            o = gen.build(b)
            extra = getattr(L, b.kind + "_extra", None)
            if o is not None and extra:
                extra(b, o)
        _GEN[b.key] = o
    return _GEN[b.key]


def tile_range(i, j):
    x0 = P.TX0 + P.TILE * i
    z0 = P.TZ0 + P.TILE * j
    return x0, z0, min(x0 + P.TILE - 1, P.BOX[2]), min(z0 + P.TILE - 1, P.BOX[3])


def in_tile(i, j):
    x0, z0, x1, z1 = tile_range(i, j)
    out = []
    for b in buildings():
        bx0, bz0, bx1, bz1 = b.bbox
        if bx1 + 2 < x0 or bx0 - 2 > x1 or bz1 + 2 < z0 or bz0 - 2 > z1:
            continue
        o = blocks_of(b)
        if o is None:
            continue
        if any(x0 <= x <= x1 and z0 <= z <= z1 for (x, _, z) in o.blocks):
            out.append((b, o))
    return out


def deltas():
    try:
        return {k: v for k, v in json.loads(DELTAS.read_text()).items()}
    except (OSError, ValueError):
        return {}


def save_delta(key, v):
    d = deltas()
    d[key] = v
    DELTAS.write_text(json.dumps(d))


def kstr(b):
    return f"{b.key[0][0]}{b.key[1]}"


def ground_box(i, j):
    """The survey box: the tile's building columns, from below the lowest ground to
    above the highest (edge-band easing can move it several blocks)."""
    x0, z0, x1, z1 = tile_range(i, j)
    xs, zs, ys = [], [], []
    for b, o in in_tile(i, j):
        for (x, z), (g, _) in o.cols.items():
            if x0 <= x <= x1 and z0 <= z <= z1:
                xs.append(x)
                zs.append(z)
                ys.append(g)
        for (x, z), (g, r) in o.hy.items():
            if x0 <= x <= x1 and z0 <= z <= z1:
                xs.append(x)
                zs.append(z)
                ys.append(g)
    if not xs:
        return None
    return (max(x0, min(xs) - 2), max(-60, min(ys) - 24), max(z0, min(zs) - 2),
            min(x1, max(xs) + 2), min(P.TOP_Y, max(ys) + 24), min(z1, max(zs) + 2))


def name(i, j):
    return f"monza-buildings-{i}-{j}" + ("-" + "-".join(sorted(ONLY)) if ONLY else "")


def cmd(c):
    if OFFLINE:
        return subprocess.CompletedProcess([], 0, "passed", "")
    return subprocess.run([sys.executable, "-m", "bridge", "cmd", c], capture_output=True, text=True)


def forceload(bx, on=True):
    bx0, bz0, bx1, bz1 = bx
    for x in range(bx0, bx1 + 1, 128):
        for z in range(bz0, bz1 + 1, 128):
            cmd(f"forceload {'add' if on else 'remove'} {x} {z} {min(x + 127, bx1)} {min(z + 127, bz1)}")


def load_chunks(bx0, bz0, bx1, bz1, keep=False):
    """README: forceload add, wait until loaded, forceload remove, save-all flush."""
    if OFFLINE:
        return
    forceload((bx0, bz0, bx1, bz1))
    probes = [(bx0, bz0), (bx1, bz0), (bx0, bz1), (bx1, bz1), ((bx0 + bx1) // 2, (bz0 + bz1) // 2)]
    for _ in range(60):
        if all("passed" in (lambda r: (r.stdout + r.stderr).lower())(cmd(f"execute if loaded {x} 100 {z}"))
               for x, z in probes):
            break
        time.sleep(2)
    if not keep:
        forceload((bx0, bz0, bx1, bz1), on=False)
    cmd("save-all flush")


def survey(i, j):
    gb = ground_box(i, j)
    bx0, ylo, bz0, bx1, yhi, bz1 = gb
    load_chunks(bx0, bz0, bx1, bz1)
    w, h, d = bx1 - bx0 + 1, yhi - ylo + 1, bz1 - bz0 + 1
    subprocess.run([sys.executable, "-m", "bridge", "cube", "--at", str(bx0 + w // 2), str(ylo), str(bz1),
                    "--facing", "north", "--size", str(w), str(h), str(d), "--name", name(i, j) + "-survey"],
                   check=True, capture_output=True)


def ground_ok(block):
    return not any(k in block for k in NOT_GROUND) and block != "water"


SOLID = {}  # (x, z) -> every ground-like y in the survey
BLOCKS = {}  # (x, z) -> {y: block}, everything the survey read (for the riding-clearance check)
RIDE_AIR = 5  # WORLD_CONFIG "Room to ride under": air under anything hanging over a way
HANGING = ("_wool", "_stairs", "_slab", "_trapdoor", "_carpet")  # outside pieces (ours, from an earlier put)


def ride_ground(x, z, below):
    """The surface a rider uses under an outside piece at height `below`: the highest block
    under it that is not air or plant, passing over earlier outside pieces. None if that is
    not a way or a path (a lawn, a roof, a wall, water)."""
    from bridge.clearance import classify, AIR, TREE, FLUID, WAY, PATH, GROUND_PATH, NATURAL
    col = BLOCKS.get((x, z), {})
    for y in sorted((y for y in col if y < below), reverse=True):
        blk = col[y]
        k = classify(blk)
        if k in (AIR, TREE):
            continue
        if k == FLUID:
            return None
        if k in (WAY, PATH, GROUND_PATH):
            return y
        if k == NATURAL:
            return None  # a lawn or bed: the generator's own 4 of air stands
        if any(blk.split("[")[0].endswith(h) for h in HANGING):
            continue
        return None
    return None


def read_survey(i, j):
    gb = ground_box(i, j)
    bx0, ylo, bz0, bx1, yhi, bz1 = gb
    data = json.loads((P.APP / "out" / f"{name(i, j).replace('-', '_')}_survey.grid.json").read_text(encoding="utf-8"))
    pal = data["palette"]
    top, water = {}, set()
    SOLID.clear()
    BLOCKS.clear()
    for u, layer in enumerate(data["layers"]):
        y = ylo + u
        for f, row in enumerate(layer):
            z = bz1 - f
            for k, ch in enumerate(row):
                if ch == " ":
                    continue
                blk = pal[ch]
                x = bx0 + k
                BLOCKS.setdefault((x, z), {})[y] = blk
                if blk.startswith("water") or "seagrass" in blk or "kelp" in blk:
                    if y >= top.get((x, z), -999):
                        water.add((x, z))
                elif ground_ok(blk):
                    SOLID.setdefault((x, z), []).append(y)
                    if y > top.get((x, z), -999):
                        top[x, z] = y
                        water.discard((x, z))
    return top, water


def grid(i, j):
    top, water = read_survey(i, j)
    x0, z0, x1, z1 = tile_range(i, j)
    keep = P.keepout()
    dl = deltas()
    cells = {}
    built = []
    for b, o in in_tile(i, j):
        k = kstr(b)
        if k not in dl:  # the whole building moves by the median difference between bdubs's ground and ours
            diffs = [top[c] - g for c, (g, _) in o.hy.items() if c in top and c not in water]
            ours = [c for c in o.hy if x0 <= c[0] <= x1 and z0 <= c[1] <= z1]
            if b.kind in ("pits", "podium") or getattr(o, "ground_set", False):
                dlt = 0  # set on the pit lane's own level (landmarks.pits_floor)
            elif False:
                pits = next(p for p in buildings() if p.kind == "pits")
                dlt = dl.get(kstr(pits))
                if dlt is None:
                    pd = blocks_of(pits)
                    pdiffs = [top[c] - g for c, (g, _) in pd.hy.items() if c in top]
                    dlt = sorted(pdiffs)[len(pdiffs) // 2] if pdiffs else 0
            elif diffs and (len(diffs) >= max(3, len(o.hy) // 10) or len(ours) >= len(o.hy) // 2):
                dlt = sorted(diffs)[len(diffs) // 2]
            else:
                dlt = 0  # too little of it here to read: the plan's ground is bdubs's own outside the edge band
            wet = sum(1 for c in o.hy if c in water)
            if wet > len(o.hy) // 2:
                dlt = None  # standing in water: no building
            save_delta(k, dlt)
            dl[k] = dlt
        dlt = dl[k]
        if dlt is None:
            continue
        n = 0
        dropped = 0
        for (x, y, z), blk in o.blocks.items():
            if not (x0 <= x <= x1 and z0 <= z <= z1) or ((x, z) in water and b.kind != "podium"):
                continue
            if (x, z) in keep and not (b.kind == "podium" and y >= o.lifted):
                continue
            yy = y + dlt
            if yy > P.TOP_Y or yy < -60:
                continue
            if (x, y, z) in o.outside and blk != "air":
                # riding clearance (rage-monza): an awning, eave, ledge or shutter over a way keeps
                # 5 of air under it, or it is left off (air, to clear one put before)
                g = ride_ground(x, z, yy)
                if g is not None and yy - g - 1 < RIDE_AIR:
                    blk = "air"
                    dropped += 1
            cells[x, yy, z] = blk
            n += 1
        for (x, z), (g, found) in o.cols.items():  # foundations down to bdubs's ground
            if not (x0 <= x <= x1 and z0 <= z <= z1) or (x, z) in keep or (x, z) in o.over or b.kind == "podium":
                continue
            below = [y for y in SOLID.get((x, z), ()) if y < g - 1 + dlt]  # not our own floor from an earlier put
            t = max(below) if below else top.get((x, z))
            if t is None:
                continue
            for yy in range(g - 2 + dlt, t, -1):
                cells[x, yy, z] = found
        if n:
            built.append((b.key, b.kind, b.name, o.style, o.H))
        if dropped:
            print(f"  {b.name or b.key}: {dropped} outside pieces left off for riding clearance", flush=True)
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
    print(f"Wrote {out}: {len(cells)} cells, {len(built)} buildings, size {w}x{h}x{d} at {X} {Y} {Z}", flush=True)
    return out, (X, Y, Z)


def run(*args):
    print("$", " ".join(args[:2]), flush=True)
    r = subprocess.run([sys.executable, "-m", "bridge", *args], capture_output=True, text=True)
    tail = (r.stdout + r.stderr).strip().splitlines()[-3:]
    for line in tail:
        print("   ", line[:300], flush=True)
    return r.returncode


def place(i, j, path, at):
    x0, z0, x1, z1 = tile_range(i, j)
    at = [str(v) for v in at]
    say = f"Monza: buildings tile {i},{j}" + (f" ({', '.join(sorted(ONLY))})" if ONLY else "")
    forceload((x0, z0, x1, z1))
    try:
        run("put", str(path), "--at", *at, "--facing", "north", "--say", say, "--by", BY)
        rc = run("compare", str(path), "--at", *at, "--facing", "north")
        if rc:
            fix = P.APP / "out" / f"{name(i, j).replace('-', '_')}.fix.grid.json"
            if fix.exists():
                run("put", str(fix), "--at", *at, "--facing", "north", "--say", say, "--by", BY)
            rc = run("compare", str(path), "--at", *at, "--facing", "north")
    finally:
        forceload((x0, z0, x1, z1), on=False)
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
    ap.add_argument("--survey", action="store_true")
    ap.add_argument("--grid", action="store_true")
    ap.add_argument("--put", action="store_true")
    ap.add_argument("--done", action="store_true")
    ap.add_argument("--only")
    a = ap.parse_args()
    global ONLY
    if a.only:
        ONLY = set(a.only.split(","))
    if ground_box(a.i, a.j) is None:
        print("no buildings in this tile")
        if a.done:
            mark_done(a.i, a.j)
        return
    if a.survey:
        survey(a.i, a.j)
    path, at = None, None
    if a.grid:
        path, at = grid(a.i, a.j)
    else:
        f = HERE / f"tile_{a.i}_{a.j}{'_' + '_'.join(sorted(ONLY)) if ONLY else ''}.grid.json"
        if f.exists():
            path, at = f, json.loads(f.read_text(encoding="utf-8"))["origin"]
    if a.put and path:
        rc = place(a.i, a.j, path, at)
        print("compare:", "clean" if rc == 0 else "differs")
    if a.done:
        mark_done(a.i, a.j)


if __name__ == "__main__":
    main()


def place_check(i, j, path, at):
    """Compare a placed tile with the world and put what differs (after another builder
    worked over it)."""
    at = [str(v) for v in at]
    say = f"Monza: buildings tile {i},{j}"
    rc = run("compare", str(path), "--at", *at, "--facing", "north")
    if rc:
        fix = P.APP / "out" / f"{name(i, j).replace('-', '_')}.fix.grid.json"
        if fix.exists():
            run("put", str(fix), "--at", *at, "--facing", "north", "--say", say, "--by", BY)
        rc = run("compare", str(path), "--at", *at, "--facing", "north")
    return rc
