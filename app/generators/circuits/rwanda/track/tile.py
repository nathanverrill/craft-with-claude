"""Rwanda track corridor, under construction, one 128 x 128 tile at a time (rage-rwanda).

Run from app/:
    PYTHONPATH=.:builds/rwanda/track python3 builds/rwanda/track/tile.py order
    PYTHONPATH=.:builds/rwanda/track python3 builds/rwanda/track/tile.py tile I J [--dry]
    PYTHONPATH=.:builds/rwanda/track python3 builds/rwanda/track/tile.py watch   # every tile once synn0 lists it

A tile: forceload it, wait until loaded, release, save, `bridge cube`; write the grid (flat corridor cut
or filled to the plan, slopes eased to the ground as it now stands, everything standing on the
surface); put it (forceloaded), compare, put the fix, list it in track_done.json.
"""
import json
import math
import subprocess
import sys
import time
from pathlib import Path

import plan as PL
from bridge.cube import read_grid, to_grid
from bridge import ledger

APP = Path(__file__).resolve().parents[3]
ROOT = APP.parent
RW = APP / "builds/rwanda"
F = json.load(open(RW / "frame.json"))
BX1, BZ1, BX2, BZ2 = F["world_box"]
TILE = 128
DONE = RW / "track_done.json"
GROUND = RW / "ground_done.json"
OUT = RW / "track/tiles"
BY = "rage-rwanda"

NOT_GROUND = ("air", "cave_air", "void_air")
SOFT = ("leaves", "log", "wood", "sapling", "grass", "fern", "flower", "bush", "vine", "carpet",
        "dandelion", "poppy", "tulip", "orchid", "allium", "bluet", "daisy", "cornflower", "lily",
        "berry", "mushroom", "dead_bush", "snow", "fence", "petals", "roots", "propagule", "leaf_litter",
        "dripleaf", "button", "rose", "lilac", "peony", "sunflower", "hanging", "pale_moss", "bamboo",
        "sugar_cane", "wheat", "torch", "lantern", "end_rod", "chain", "bars", "wall", "slab", "stairs",
        "trapdoor", "door", "sign", "rail", "scaffolding", "cactus", "kelp", "seagrass", "pickle")


def bridge(*args, check=False):
    import os
    env = {**os.environ, "PYTHONPATH": str(APP)}
    r = subprocess.run([sys.executable, "-m", "bridge", *args], cwd=ROOT, capture_output=True, text=True, env=env)
    if check and r.returncode:
        raise SystemExit(f"bridge {' '.join(args[:2])} failed: {r.stdout[-800:]} {r.stderr[-800:]}")
    return r


def tile_box(i, j):
    x0, z0 = BX1 + TILE * i, BZ1 + TILE * j
    return x0, z0, min(BX2, x0 + TILE - 1), min(BZ2, z0 + TILE - 1)


def tile_of(x, z):
    return (x - BX1) // TILE, (z - BZ1) // TILE


def in_box(x, z):
    return BX1 <= x <= BX2 and BZ1 <= z <= BZ2


def order(p):
    seen = []
    for _, (x, z), _ in p.lap_pts:
        for dx in (-45, 0, 45):
            for dz in (-45, 0, 45):
                t = tile_of(math.floor(x + dx), math.floor(z + dz))
                if t not in seen:
                    seen.append(t)
    have = {tile_of(*c) for c in list(p.surf) + list(p.slope) if in_box(*c)}
    have |= {tile_of(k[0], k[2]) for k in p.above if in_box(k[0], k[2])}
    out = [t for t in seen if t in have]
    out += sorted(have - set(out))
    return out


def is_ground(b):
    name = b.split("[")[0]
    if name in NOT_GROUND:
        return False
    if name == "grass_block":
        return True
    return not any(s in name for s in SOFT)


def read_json(path, default):
    try:
        return json.loads(path.read_text())
    except (OSError, ValueError):
        return default


def wait_loaded(x1, z1, x2, z2):
    pts = [(x1, z1), (x2, z1), (x1, z2), (x2, z2), ((x1 + x2) // 2, (z1 + z2) // 2)]
    for _ in range(90):
        if all("passed" in bridge("cmd", f"execute if loaded {x} 0 {z}").stdout for x, z in pts):
            return True
        time.sleep(2)
    return False


def slope_top(st, x, z):
    if st == PL.FIN:
        return "grass_block"
    return PL.surface_block("earth", x, z)


def build(i, j, p, dry=False):
    x1, z1, x2, z2 = tile_box(i, j)
    inside = lambda x, z: x1 <= x <= x2 and z1 <= z <= z2
    cols = {c: v for c, v in p.surf.items() if inside(*c)}
    slopes = {c: v for c, v in p.slope.items() if inside(*c)}
    above = {k: b for k, b in p.above.items() if inside(k[0], k[2])}
    if not cols and not slopes and not above:
        return None
    tops = [v[0] for v in cols.values()] + [v[0] for v in slopes.values()]
    model = [PL.model_top(c) for c in list(cols)[::7] + list(slopes)[::7]]
    lo = min(min(tops), min(model)) - 8
    hi = max(max(tops), max(model), max((k[1] for k in above), default=0)) + 20
    lo = max(lo, -60)
    hi = min(hi, 299)
    H = hi - lo + 1
    origin = [x1 + TILE // 2, lo, z2]
    name = f"rwanda_track_{i}_{j}"
    if not dry:
        bridge("cmd", f"forceload add {x1} {z1} {x2} {z2}", check=True)
        wait_loaded(x1, z1, x2, z2)
        time.sleep(1)
        bridge("cmd", f"forceload remove {x1} {z1} {x2} {z2}")
        bridge("cmd", "save-all flush")
    bridge("cube", "--at", *map(str, origin), "--facing", "north", "--size", str(TILE), str(H), str(TILE),
           "--name", name + "_now", check=True)
    now_path = APP / "out" / f"{name}_now.grid.json"
    _, now = read_grid(json.loads(now_path.read_text()))

    def at(x, y, z):
        return now.get((x - origin[0], y - lo, z2 - z), "air")

    def ground_top(x, z):
        for yy in range(hi, lo - 1, -1):
            b = at(x, yy, z)
            if b.startswith("water"):
                return yy, True
            if is_ground(b):
                return yy, False
        return lo, False

    cells = {}
    cleared_water = []

    def clear_above(x, y0, z):
        for yy in range(y0, hi + 1):
            b = at(x, yy, z)
            if b != "air":
                if b.startswith("water"):
                    cleared_water.append((x, yy, z))
                cells[(x, yy, z)] = "air"

    for (x, z), (y, kind) in cols.items():
        a, _ = ground_top(x, z)
        top = PL.surface_block(kind, x, z)
        cells[(x, y, z)] = top
        soft = top in ("grass_block", "coarse_dirt", "packed_mud", "terracotta")
        for k in (1, 2, 3):
            if not at(x, y - k, z).startswith("water"):
                if soft:
                    cells[(x, y - k, z)] = "dirt"
                elif top in ("gravel", "andesite", "sand"):
                    cells[(x, y - k, z)] = "gravel" if k == 1 else "stone"
                else:
                    cells[(x, y - k, z)] = "stone"
        for yy in range(max(lo, a + 1), y - 3):
            cells[(x, yy, z)] = "stone"
        y_clear = y + 1
        if (x, z) in p.half:
            cells[(x, y + 1, z)] = PL.SLAB.get(p.half[(x, z)], "polished_blackstone_slab")
            y_clear = y + 2
        clear_above(x, y_clear, z)

    changed = 0
    for (x, z), (ye, dv, st) in slopes.items():
        a, wet = ground_top(x, z)
        tgt = max(min(a, ye + dv), ye - dv)
        if tgt == a or (wet and tgt < a):
            continue
        changed += 1
        top = slope_top(st, x, z)
        cells[(x, tgt, z)] = top
        if tgt > a:
            for yy in range(max(lo, a + 1), tgt):
                cells[(x, yy, z)] = "dirt" if tgt - yy <= 3 else "stone"
        else:
            cells[(x, tgt - 1, z)] = "dirt"
        clear_above(x, tgt + 1, z)
        # erosion matting on fresh slopes, in patches, on the top face only
        if st != PL.FIN and abs(tgt - a) >= 2 and PL.h32(x // 7, z // 7, 9) < 0.3:
            cells[(x, tgt + 1, z)] = "brown_carpet" if PL.h32(x // 7, z // 7, 10) < 0.6 else "green_carpet"

    for (x, y, z), b in above.items():
        cells[(x, y, z)] = b

    # contain any water next to a cleared cell
    contained = 0
    for (x, y, z) in cleared_water + [k for k, b in cells.items() if b == "air"]:
        for nx, nz in ((x + 1, z), (x - 1, z), (x, z + 1), (x, z - 1)):
            if (nx, y, nz) not in cells and inside(nx, nz) and at(nx, y, nz).startswith("water"):
                cells[(nx, y, nz)] = "dirt"
                contained += 1
        if (x, y + 1, z) not in cells and at(x, y + 1, z).startswith("water"):
            cells[(x, y + 1, z)] = "dirt"
            contained += 1

    local = {(x - origin[0], y - lo, z2 - z): b for (x, y, z), b in cells.items() if lo <= y <= hi}
    grid = to_grid((TILE, H, TILE), local, name=name, origin=origin, facing="north")
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / f"{name}.grid.json"
    path.write_text(json.dumps(grid, ensure_ascii=False), encoding="utf-8")
    info = (f"tile {i},{j}: {len(cols)} flat, {changed}/{len(slopes)} slope changed, {len(cells)} cells, "
            f"y {lo}..{hi}, water cleared {len(cleared_water)}, contained {contained}")
    if dry:
        return info
    rel = str(path.relative_to(ROOT))
    say = f"Rwanda: track tile {i},{j}"
    at_args = ["--at", *map(str, origin), "--facing", "north"]
    bridge("cmd", f"forceload add {x1} {z1} {x2} {z2}", check=True)
    try:
        wait_loaded(x1, z1, x2, z2)
        r = bridge("put", rel, *at_args, "--say", say, "--by", BY)
        if r.returncode:
            print(r.stdout[-1200:], r.stderr[-1200:])
        c = bridge("compare", rel, *at_args)
        line = (c.stdout.strip().splitlines() or [""])[0]
        fix = APP / "out" / f"{ledger.slug(name)}.fix.grid.json"
        if (c.returncode or "differ" in c.stdout) and fix.exists():
            bridge("put", str(fix.relative_to(ROOT)), *at_args, "--say", say, "--by", BY)
            c = bridge("compare", rel, *at_args)
            line += " | after fix: " + (c.stdout.strip().splitlines() or [""])[0]
    finally:
        bridge("cmd", f"forceload remove {x1} {z1} {x2} {z2}")
    done = read_json(DONE, [])
    if [i, j] not in done:
        done.append([i, j])
        DONE.write_text(json.dumps(done))
    return info + " | " + line


def main():
    p = PL.load()
    cmd = sys.argv[1]
    if cmd == "order":
        o = order(p)
        print(len(o), o)
    elif cmd == "tile":
        i, j = int(sys.argv[2]), int(sys.argv[3])
        print(build(i, j, p, dry="--dry" in sys.argv))
    elif cmd == "watch":
        tiles = order(p)
        idle = 0
        while True:
            done = [tuple(v) for v in read_json(DONE, [])]
            left = [t for t in tiles if t not in done]
            if not left:
                print("all tiles done", flush=True)
                break
            ground = [tuple(v) for v in read_json(GROUND, [])]
            ready = [t for t in left if t in ground]
            if not ready:
                if idle % 10 == 0:
                    print(time.strftime("%H:%M:%S"), f"waiting for ground: {len(left)} tiles left", flush=True)
                idle += 1
                time.sleep(60)
                continue
            t = ready[0]
            bridge("status", "agent", BY, f"Track tile {t[0]},{t[1]}")
            try:
                print(time.strftime("%H:%M:%S"), build(*t, p), flush=True)
            except SystemExit as e:
                print("FAILED", t, e, flush=True)
                time.sleep(60)


if __name__ == "__main__":
    main()
