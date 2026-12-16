"""Circuit Gilles Villeneuve track corridor, one 128 x 128 tile at a time (rage-montreal; reused from rage-albert_park).

Run from app/:
    PYTHONPATH=.:builds/montreal/track python3 builds/montreal/track/tile.py order
    BRIDGE_OFFLINE=1 PYTHONPATH=.:builds/montreal/track python3 builds/montreal/track/tile.py tile I J [--dry]
    BRIDGE_OFFLINE=1 PYTHONPATH=.:builds/montreal/track nohup python3 builds/montreal/track/tile.py watch \
        >> builds/montreal/track/loop.log 2>&1 &

A tile waits for the ground builder's done list, holds its chunks (nothing to hold offline), is
read with `bridge cube`, written as one grid (the lap and pit lane cut or filled level to the
plan, walls, fences, gantry, footbridge, slopes eased to the ground scar left), put, compared,
fixed until clean, and only then listed in track_done.json.
"""
import json
import math
import os
import subprocess
import sys
import time
from pathlib import Path

import plan as PL
from bridge import geo, ledger
from bridge.cube import read_grid, to_grid

APP = Path(__file__).resolve().parents[3]
ROOT = APP.parent
BK = APP / "builds/montreal"
F = json.load(open(BK / "frame.json"))
BX1, BZ1, BX2, BZ2 = F["world_box"]
TILE = 128
DONE = BK / "track_done.json"
GROUND = BK / "ground_done.json"
OUT = BK / "track/tiles"
BY = "rage-montreal"

NOT_GROUND = ("air", "cave_air", "void_air")
SOFT = ("leaves", "log", "wood", "sapling", "grass", "fern", "flower", "bush", "vine", "carpet",
        "dandelion", "poppy", "tulip", "orchid", "allium", "bluet", "daisy", "cornflower", "lily",
        "berry", "mushroom", "dead_bush", "snow", "petals", "roots", "leaf_litter", "dripleaf", "rose",
        "lilac", "peony", "sunflower", "hanging", "pale_moss", "bamboo", "sugar_cane", "wheat", "hay",
        "barrel", "fence", "lantern", "torch", "button", "pumpkin", "melon", "moss_carpet", "cactus")
LOOSE = ("grass_block", "dirt", "coarse_dirt", "rooted_dirt", "podzol", "sand", "gravel", "mud", "dirt_path")
CLEAR_ALL = 6       # every block cleared to 6 over the corridor: 4+ blocks of air for a rider
MINE = ("iron_bars", "andesite_wall", "black_wool", "red_wool", "white_wool", "blue_wool", "light_gray_concrete",
        "orange_concrete", "verdant_froglight", "smooth_stone_slab")   # a barrier or post left by an older plan
CLEAR_SOFT = 30


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


def bridge(*args, check=False):
    env = {**os.environ, "PYTHONPATH": str(APP)}
    r = subprocess.run([sys.executable, "-m", "bridge", *args], cwd=ROOT, capture_output=True, text=True, env=env)
    if check and r.returncode:
        raise SystemExit(f"bridge {' '.join(args[:2])} failed: {r.stdout[-800:]} {r.stderr[-800:]}")
    return r


def offline():
    return os.environ.get("BRIDGE_OFFLINE") == "1"


def server_up():
    if offline():
        return True
    r = bridge("cmd", "list")
    return r.returncode == 0 and "players" in (r.stdout + r.stderr).lower()


def wait_server():
    n = 0
    while not server_up():
        if n % 10 == 0:
            log("server not answering; waiting")
        n += 1
        time.sleep(30)


def tile_box(i, j):
    x0, z0 = BX1 + TILE * i, BZ1 + TILE * j
    return x0, z0, min(BX2, x0 + TILE - 1), min(BZ2, z0 + TILE - 1)


def tile_of(x, z):
    return (x - BX1) // TILE, (z - BZ1) // TILE


def in_box(x, z):
    return BX1 <= x <= BX2 and BZ1 <= z <= BZ2


def order(p):
    seen = []
    for _, (x, z), _ in p.lap_pts + p.pit_pts:
        for dx in (-45, 0, 45):
            for dz in (-45, 0, 45):
                t = tile_of(math.floor(x + dx), math.floor(z + dz))
                if t not in seen:
                    seen.append(t)
    have = {tile_of(*c) for c in p.surf if in_box(*c)}
    have |= {tile_of(k[0], k[2]) for k in p.above if in_box(k[0], k[2])}
    have |= {tile_of(k[0], k[2]) for k in p.cut if in_box(k[0], k[2])}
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


def mark(path, item):
    done = read_json(path, [])
    if item not in done:
        done.append(item)
        path.write_text(json.dumps(done))


def surface_block(kind, x, z):
    if kind == PL.DITHER:
        return "black_concrete" if (x + z) % 2 else "gray_concrete"
    return PL.SURF[kind]


def wait_loaded(x1, z1, x2, z2):
    if offline():
        return True
    pts = [(x1, z1), (x2, z1), (x1, z2), (x2, z2), ((x1 + x2) // 2, (z1 + z2) // 2)]
    for _ in range(90):
        if all("passed" in bridge("cmd", f"execute if loaded {x} 0 {z}").stdout for x, z in pts):
            return True
        time.sleep(2)
    return False


def read_cube(name, x1, z1, x2, z2, lo, hi):
    """What a box holds now: (at(x, y, z), origin). The box's columns are held loaded first."""
    W = x2 - x1 + 1
    D = z2 - z1 + 1
    origin = [x1 + W // 2, lo, z2]
    if not offline():
        wait_server()
        bridge("cmd", f"forceload add {x1} {z1} {x2} {z2}", check=True)
        wait_loaded(x1, z1, x2, z2)
        time.sleep(1)
        bridge("cmd", f"forceload remove {x1} {z1} {x2} {z2}")
        bridge("cmd", "save-all flush")
    bridge("cube", "--at", *map(str, origin), "--facing", "north", "--size", str(W), str(hi - lo + 1), str(D),
           "--name", name + "_now", check=True)
    _, now = read_grid(json.loads((APP / "out" / f"{ledger.slug(name + '_now')}.grid.json").read_text()))
    return (lambda x, y, z: now.get((x - origin[0], y - lo, z2 - z), "air")), origin


def put_and_check(name, cells, box, lo, hi, origin, say):
    x1, z1, x2, z2 = box
    W, D, H = x2 - x1 + 1, z2 - z1 + 1, hi - lo + 1
    local = {(x - origin[0], y - lo, z2 - z): b for (x, y, z), b in cells.items()
             if lo <= y <= hi and x1 <= x <= x2 and z1 <= z <= z2}
    grid = to_grid((W, H, D), local, name=name, origin=origin, facing="north")
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / f"{name}.grid.json"
    path.write_text(json.dumps(grid, ensure_ascii=False), encoding="utf-8")
    rel = str(path.relative_to(ROOT))
    at_args = ["--at", *map(str, origin), "--facing", "north"]
    clean, line = False, ""
    if not offline():
        bridge("cmd", f"forceload add {x1} {z1} {x2} {z2}", check=True)
    try:
        wait_loaded(x1, z1, x2, z2)
        r = bridge("put", rel, *at_args, "--say", say, "--by", BY)
        if r.returncode:
            log("put failed", r.stdout[-600:], r.stderr[-600:])
        for attempt in range(4):
            c = bridge("compare", rel, *at_args)
            line = (c.stdout.strip().splitlines() or [""])[0] + (f" (+{attempt} fix)" if attempt else "")
            if c.returncode == 0 and "as wanted" in c.stdout and "differ" not in c.stdout.split("\n")[0]:
                clean = True
                break
            if not server_up():
                break
            fix = APP / "out" / f"{ledger.slug(name)}.fix.grid.json"
            if not fix.exists():
                break
            bridge("put", str(fix.relative_to(ROOT)), *at_args, "--say", say, "--by", BY)
    finally:
        if not offline():
            bridge("cmd", f"forceload remove {x1} {z1} {x2} {z2}")
    return clean, line




SLOPE = 10       # blocks: the corridor's edge eases to the ground over at most this far, 1 up for 1 across


def build(i, j, p, dry=False):
    x1, z1, x2, z2 = tile_box(i, j)
    inside = lambda x, z: x1 <= x <= x2 and z1 <= z <= z2
    cols = {c: v for c, v in p.surf.items() if inside(*c)}
    above = {k: b for k, b in p.above.items() if inside(k[0], k[2])}
    cut = {k: b for k, b in p.cut.items() if inside(k[0], k[2])}
    if not (cols or above or cut):
        return None
    ys = [v[0] for v in cols.values()] + [k[1] for k in above] + [k[1] for k in cut] + [PL.model_top(c) for c in list(cols)[::7]]
    lo = max(-60, min(ys) - 14)
    hi = min(316, max(ys) + 16)
    name = f"montreal_track_{i}_{j}"
    at, origin = read_cube(name, x1, z1, x2, z2, lo, hi)

    def ground_top(x, z, below):
        for yy in range(min(below, hi), lo - 1, -1):
            b = at(x, yy, z)
            if b.startswith("water"):
                return yy, True
            if is_ground(b):
                return yy, False
        return lo, False

    cells = {}
    cleared_water = []

    def clear_above(x, y0, z, y_all, y_soft):
        for yy in range(y0, min(hi, y_soft) + 1):
            b = at(x, yy, z)
            if b == "air" or (x, yy, z) in cells:
                continue
            nm = b.split("[")[0]
            if yy <= y_all or any(s in nm for s in SOFT) or nm in LOOSE:
                if b.startswith("water"):
                    cleared_water.append((x, yy, z))
                cells[(x, yy, z)] = "air"

    # 1. the race surface, pit lane, walls' footing and escape roads: cut or filled level
    for (x, z), (y, kind) in cols.items():
        a, wet = ground_top(x, z, y + CLEAR_SOFT)
        cells[(x, y, z)] = surface_block(kind, x, z)
        for k in (1, 2, 3):
            cells[(x, y - k, z)] = "stone"
        for yy in range(max(lo, a + 1), y - 3):
            cells[(x, yy, z)] = "stone"
        clear_above(x, y + 1, z, y + CLEAR_ALL, y + CLEAR_SOFT)

    # 2. slopes from the corridor's edge to the ground scar left, off building footprints
    changed = 0
    src = {c: y for c, y in p.slope_src.items()
           if x1 - SLOPE <= c[0] <= x2 + SLOPE and z1 - SLOPE <= c[1] <= z2 + SLOPE}
    if src:
        import heapq
        dist = {c: 0.0 for c in src}
        owner = {c: c for c in src}
        heap = [(0.0, c) for c in src]
        heapq.heapify(heap)
        steps = [(1, 0, 1), (-1, 0, 1), (0, 1, 1), (0, -1, 1), (1, 1, 1.414), (1, -1, 1.414), (-1, 1, 1.414),
                 (-1, -1, 1.414)]
        while heap:
            dv, c = heapq.heappop(heap)
            if dv > dist.get(c, 1e9) or dv >= SLOPE:
                continue
            for a_, b_, w in steps:
                nb = (c[0] + a_, c[1] + b_)
                if nb in src or nb in p.flat or nb in p.buildings or nb in p.water:
                    continue
                nd = dv + w
                if nd < dist.get(nb, 1e9):
                    dist[nb] = nd
                    owner[nb] = owner[c]
                    heapq.heappush(heap, (nd, nb))
        for c, dv in dist.items():
            if dv == 0 or not inside(*c):
                continue
            x, z = c
            ye = src[owner[c]]
            a, wet = ground_top(x, z, ye + int(dv) + 2)
            if wet:
                continue
            tgt = max(min(a, ye + math.floor(dv)), ye - math.floor(dv))
            if tgt == a:
                continue
            changed += 1
            top_b = at(x, a, z)
            top_b = top_b if top_b.split("[")[0] in ("grass_block", "dirt", "coarse_dirt", "podzol", "sand",
                                                       "stone", "smooth_stone", "gravel", "dirt_path") else "grass_block"
            if tgt > a:
                for yy in range(max(lo, a + 1), tgt):
                    cells[(x, yy, z)] = "dirt" if tgt - yy <= 3 else "stone"
                cells[(x, tgt, z)] = top_b
            else:
                cells[(x, tgt, z)] = top_b
                cells[(x, tgt - 1, z)] = "dirt" if top_b == "grass_block" else "stone"
                for yy in range(tgt + 1, a + 1):
                    cells[(x, yy, z)] = "air"
            for yy in range(max(tgt, a) + 1, max(tgt, a) + 12):
                b = at(x, yy, z)
                if b != "air" and any(s in b for s in SOFT) and "leaves" not in b and "log" not in b:
                    cells[(x, yy, z)] = "air"

    # 3. walls, fences, panels, gantry, footbridge; then the underpasses and their ramps
    for k, b in above.items():
        cells[k] = b
    for k, b in cut.items():
        cells[k] = b

    # 4. contain any water beside an emptied cell
    contained = 0
    for (x, y, z) in cleared_water + [k for k, b in cells.items() if b == "air"]:
        for nx, ny, nz in ((x + 1, y, z), (x - 1, y, z), (x, y, z + 1), (x, y, z - 1), (x, y + 1, z)):
            if (nx, ny, nz) not in cells and inside(nx, nz) and at(nx, ny, nz).startswith("water"):
                cells[(nx, ny, nz)] = "stone"
                contained += 1

    info = (f"tile {i},{j}: {len(cols)} columns, {changed} slope, {len(cells)} cells, y {lo}..{hi}, "
            f"water cleared {len(cleared_water)}, contained {contained}")
    if dry:
        put_grid_only(name, cells, (x1, z1, x2, z2), lo, hi, origin)
        return info, True
    clean, line = put_and_check(name, cells, (x1, z1, x2, z2), lo, hi, origin,
                                f"Circuit Gilles Villeneuve: track tile {i},{j}")
    if clean:
        mark(DONE, [i, j])
    return info + " | " + line, clean


def put_grid_only(name, cells, box, lo, hi, origin):
    x1, z1, x2, z2 = box
    local = {(x - origin[0], y - lo, z2 - z): b for (x, y, z), b in cells.items()
             if lo <= y <= hi and x1 <= x <= x2 and z1 <= z <= z2}
    grid = to_grid((x2 - x1 + 1, hi - lo + 1, z2 - z1 + 1), local, name=name, origin=origin, facing="north")
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"{name}.grid.json").write_text(json.dumps(grid, ensure_ascii=False), encoding="utf-8")


def finish():
    if not offline():
        bridge("beacons", str(BX1), str(BZ1), str(BX2), str(BZ2), "--clear")
        log("beacons cleared")
    else:
        log("offline build window: no beacons were put, nothing to clear")
    bridge("status", "agent", BY)
    log("status bar cleared")


def main():
    p = PL.load()
    cmd = sys.argv[1]
    if cmd == "order":
        o = order(p)
        print(len(o), o)
    elif cmd == "tile":
        print(build(int(sys.argv[2]), int(sys.argv[3]), p, dry="--dry" in sys.argv))
    elif cmd == "watch":
        tiles = order(p)
        log(f"watching: {len(tiles)} tiles; offline={offline()}")
        fails = {}
        idle = 0
        while True:
            done = [tuple(v) for v in read_json(DONE, [])]
            left = [t for t in tiles if t not in done]
            if not left:
                log("all tiles done")
                finish()
                break
            ground = {tuple(v) for v in read_json(GROUND, [])}
            ready = [t for t in left if t in ground and fails.get(t, 0) < 3]
            if not ready:
                if not [t for t in left if fails.get(t, 0) < 3]:
                    log("only failed tiles left:", left)
                    finish()
                    break
                if idle % 10 == 0:
                    log(f"waiting for ground: {len(left)} tiles left")
                idle += 1
                time.sleep(60)
                continue
            idle = 0
            wait_server()
            t = ready[0]
            try:
                bridge("status", "agent", BY, f"Track tile {t[0]},{t[1]}")
                res = build(*t, p)
                if not res:
                    mark(DONE, [t[0], t[1]])
                    log(f"tile {t}: nothing to build")
                    continue
                info, clean = res
                log(info)
                if not clean:
                    fails[t] = fails.get(t, 0) + 1
                    log("not clean, will retry", t, fails[t])
            except (SystemExit, Exception) as e:
                fails[t] = fails.get(t, 0) + 1
                log("FAILED", t, repr(e)[:400])
                time.sleep(30)


if __name__ == "__main__":
    main()
