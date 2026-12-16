"""Yas Marina Circuit track corridor, one 128 x 128 tile at a time (rage-yas_marina).
Adapted from Lusail's tile.py.

Run from app/ (PYTHONPATH absolute: A=/Users/nathanverrill/craft-with-claude/app):
    PYTHONPATH=$A:$A/builds/yas_marina/track python3 builds/yas_marina/track/tile.py order
    BRIDGE_OFFLINE=1 PYTHONPATH=$A:$A/builds/yas_marina/track python3 builds/yas_marina/track/tile.py tile I J [--dry]
    BRIDGE_OFFLINE=1 PYTHONPATH=$A:$A/builds/yas_marina/track nohup python3 -u builds/yas_marina/track/tile.py watch \
        >> builds/yas_marina/track/watch.log 2>&1 &

A tile: (forceload when the server runs) `bridge cube`; write one grid: the surface cut or filled
to the plan, kerbs, blue run-off, verges, barriers and fencing, the start gantry, braking boards,
marshal posts, floodlight masts and the lanterns in the surface, the tunnels under the lap and the
pit-exit tunnel, the bridges over it; slopes fitted to pearl's ground as found (never into the
marina's water); put it, compare, put the fix until the compare is clean, and only then list it in
track_done.json. Waits for pearl's ground (ground_done.json) first.
"""
import json
import math
import os
import subprocess
import sys
import time
from pathlib import Path

import plan as PL
from bridge import ledger
from bridge.cube import read_grid, to_grid

APP = Path(__file__).resolve().parents[3]
ROOT = APP.parent
CIR = APP / "builds/yas_marina"
F = json.load(open(CIR / "frame.json"))
BX1, BZ1, BX2, BZ2 = F["world_box"]
TILE = 128
DONE = CIR / "track_done.json"
GROUND = CIR / "ground_done.json"
OUT = CIR / "track/tiles"
BY = "rage-yas_marina"
OFFLINE = os.environ.get("BRIDGE_OFFLINE") == "1"
CLEAR_ALL = 6        # everything is cleared this far over the surface; above it only natural ground and plants

NOT_GROUND = ("air", "cave_air", "void_air")
SOFT = ("leaves", "log", "wood", "sapling", "grass", "fern", "flower", "bush", "vine", "carpet",
        "dandelion", "poppy", "tulip", "orchid", "allium", "bluet", "daisy", "cornflower", "lily",
        "berry", "mushroom", "dead_bush", "snow", "petals", "roots", "propagule", "leaf_litter",
        "dripleaf", "rose", "lilac", "peony", "sunflower", "hanging", "pale_moss", "bamboo",
        "sugar_cane", "wheat", "cactus", "kelp", "seagrass", "pickle", "moss", "carrots", "potatoes",
        "beetroots", "hay_block", "pumpkin", "melon", "firefly", "cattail")
NATURAL = ("grass_block", "dirt", "coarse_dirt", "rooted_dirt", "podzol", "sand", "gravel", "mud", "clay",
           "stone", "deepslate", "tuff", "andesite", "diorite", "granite", "water", "farmland", "dirt_path")


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


def bridge(*args, check=False):
    env = {**os.environ, "PYTHONPATH": str(APP)}
    r = subprocess.run([sys.executable, "-m", "bridge", *args], cwd=ROOT, capture_output=True, text=True, env=env)
    if check and r.returncode:
        raise SystemExit(f"bridge {' '.join(args[:2])} failed: {r.stdout[-800:]} {r.stderr[-800:]}")
    return r


def server_up():
    if OFFLINE:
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
    """The main straight first, then turn 1 (the heavy braking zone), then the rest of the lap in order."""
    seen = []
    key = lambda q: 0 if (q[0] < 480 or q[0] > 5250) else (1 if q[0] <= 650 else 2)
    for _, (x, z), _ in sorted(p.lap_pts, key=lambda q: (key(q), q[0])):
        for dx in (-45, 0, 45):
            for dz in (-45, 0, 45):
                t = tile_of(math.floor(x + dx), math.floor(z + dz))
                if t not in seen:
                    seen.append(t)
    have = {tile_of(*c) for c in p.surf if in_box(*c)}
    have |= {tile_of(k[0], k[2]) for k in list(p.above) + list(p.carve) if in_box(k[0], k[2])}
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


def surface_block(kind, x, z):
    if kind == PL.DITHER:
        return "black_concrete" if (x + z) % 2 else "gray_concrete"
    return PL.SURF[kind]


def wait_loaded(x1, z1, x2, z2):
    if OFFLINE:
        return True
    pts = [(x1, z1), (x2, z1), (x1, z2), (x2, z2), ((x1 + x2) // 2, (z1 + z2) // 2)]
    for _ in range(90):
        if all("passed" in bridge("cmd", f"execute if loaded {x} 0 {z}").stdout for x, z in pts):
            return True
        time.sleep(2)
    return False


def load_tile(x1, z1, x2, z2):
    if OFFLINE:
        return
    wait_server()
    bridge("cmd", f"forceload add {x1} {z1} {x2} {z2}", check=True)
    wait_loaded(x1, z1, x2, z2)


def release_tile(x1, z1, x2, z2):
    if not OFFLINE:
        bridge("cmd", f"forceload remove {x1} {z1} {x2} {z2}")


def build(i, j, p, dry=False):
    x1, z1, x2, z2 = tile_box(i, j)
    inside = lambda x, z: x1 <= x <= x2 and z1 <= z <= z2
    cols = {c: v for c, v in p.surf.items() if inside(*c)}
    above = {k: b for k, b in p.above.items() if inside(k[0], k[2])}
    carve = {k: b for k, b in p.carve.items() if inside(k[0], k[2])}
    open_air = [k for k in p.open_air if inside(k[0], k[2])]
    if not cols and not above and not carve:
        return None
    ys = [v[0] for v in cols.values()] + [k[1] for k in above] + [k[1] for k in carve]
    model = [PL.model_top(c) for c in cols]
    lo = max(-60, min(ys + model) - 8)
    hi = min(316, max(ys + model) + 16)
    H = hi - lo + 1
    origin = [x1 + TILE // 2, lo, z2]
    name = f"yas_marina_track_{i}_{j}"
    if not dry:
        load_tile(x1, z1, x2, z2)
        if not OFFLINE:
            release_tile(x1, z1, x2, z2)
            bridge("cmd", "save-all flush")
    bridge("cube", "--at", *map(str, origin), "--facing", "north", "--size", str(TILE), str(H), str(TILE),
           "--name", name + "_now", check=True)
    now_path = APP / "out" / f"{ledger.slug(name + '_now')}.grid.json"
    _, now = read_grid(json.loads(now_path.read_text()))

    def at(x, y, z):
        return now.get((x - origin[0], y - lo, z2 - z), "air")

    cells = {}
    cleared_water = []
    slope_info = getattr(p, "slope_info", {})
    for (x, z), (y, kind) in cols.items():
        a, ab = None, None
        under_link = (x, z) in getattr(p, "link", ())
        for yy in range(min(hi, y + CLEAR_ALL) if under_link else hi, lo - 1, -1):
            b = at(x, yy, z)
            if b.startswith("water") or is_ground(b):
                a, ab = yy, b
                break
        if a is None:
            a = lo
        top = surface_block(kind, x, z)
        si = slope_info.get((x, z))
        if si:
            # a slope: fitted to the ground pearl made, one up for one across from the corridor's
            # edge; water (the marina, a pond) is left alone, and so is ground already in reach
            if ab is None or ab.startswith("water"):
                continue
            ye, dv = si
            y = max(min(a, ye + dv), ye - dv)
            if y == a:
                continue
            nm = ab.split("[")[0]
            top = nm if nm in ("grass_block", "sand", "dirt", "coarse_dirt", "podzol", "gravel", "red_sand",
                               "sandstone", "moss_block", "rooted_dirt", "mud") else "grass_block"
        cells[(x, y, z)] = top
        grassy = top == "grass_block"
        fill = p.fill.get((x, z), "stone")
        for k in (1, 2, 3):
            cells[(x, y - k, z)] = "dirt" if grassy else ("gravel" if top == "gravel" and k == 1 else fill)
        for yy in range(max(lo, a + 1), y - 3):
            cells[(x, yy, z)] = fill
        for yy in range(y + 1, (y + CLEAR_ALL if under_link else hi) + 1):
            b = at(x, yy, z)
            if b == "air":
                continue
            nm = b.split("[")[0]
            if yy <= y + CLEAR_ALL or any(s in nm for s in SOFT) or nm in NATURAL or nm.startswith("water"):
                if nm.startswith("water"):
                    cleared_water.append((x, yy, z))
                cells[(x, yy, z)] = "air"
    for k in open_air:
        if lo <= k[1] <= hi and at(*k) != "air":
            cells[k] = "air"
    for k, b in above.items():
        cells[k] = b
    for (x, y, z), b in carve.items():
        if b == "air" and at(x, y, z) == "air" and (x, y, z) not in cells:
            continue
        cells[(x, y, z)] = b
    # contain any water beside a cleared cell
    contained = 0
    for (x, y, z) in cleared_water + [k for k, b in cells.items() if b == "air"]:
        for nx, ny, nz in ((x + 1, y, z), (x - 1, y, z), (x, y, z + 1), (x, y, z - 1), (x, y + 1, z)):
            if (nx, ny, nz) not in cells and inside(nx, nz) and lo <= ny <= hi and at(nx, ny, nz).startswith("water"):
                cells[(nx, ny, nz)] = "stone"
                contained += 1
    local = {(x - origin[0], y - lo, z2 - z): b for (x, y, z), b in cells.items() if lo <= y <= hi and inside(x, z)}
    grid = to_grid((TILE, H, TILE), local, name=name, origin=origin, facing="north")
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / f"{name}.grid.json"
    path.write_text(json.dumps(grid, ensure_ascii=False), encoding="utf-8")
    info = (f"tile {i},{j}: {len(cols)} columns, {len(cells)} cells, y {lo}..{hi}, "
            f"water cleared {len(cleared_water)}, contained {contained}")
    if dry:
        return info, True
    rel = str(path.relative_to(ROOT))
    say = f"Yas Marina: track tile {i},{j}"
    at_args = ["--at", *map(str, origin), "--facing", "north"]
    clean = False
    line = ""
    load_tile(x1, z1, x2, z2)
    try:
        r = bridge("put", rel, *at_args, "--say", say, "--by", BY)
        if r.returncode:
            log("put failed", r.stdout[-600:], r.stderr[-600:])
        for attempt in range(4):
            c = bridge("compare", rel, *at_args)
            line = (c.stdout.strip().splitlines() or [""])[0] + (f" (+{attempt} fix)" if attempt else "")
            if c.returncode == 0 and "as wanted" in c.stdout and "of" in c.stdout:
                words = c.stdout.split()
                try:
                    k = words.index("of")
                    clean = words[k - 1] == words[k + 1]
                except (ValueError, IndexError):
                    clean = False
                if clean:
                    break
            if not server_up():
                break
            fix = APP / "out" / f"{ledger.slug(name)}.fix.grid.json"
            if not fix.exists():
                break
            bridge("put", str(fix.relative_to(ROOT)), *at_args, "--say", say, "--by", BY)
    finally:
        release_tile(x1, z1, x2, z2)
    if clean:
        done = read_json(DONE, [])
        if [i, j] not in done:
            done.append([i, j])
            DONE.write_text(json.dumps(done))
    return info + " | " + line, clean


def finish():
    if not OFFLINE:
        bridge("beacons", str(BX1), str(BZ1), str(BX2), str(BZ2), "--clear")
    bridge("status", "agent", BY)
    log("all tiles done; status bar cleared")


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
        log(f"{len(tiles)} tiles in lap order; offline={OFFLINE}")
        fails = {}
        idle = 0
        while True:
            done = [tuple(v) for v in read_json(DONE, [])]
            left = [t for t in tiles if t not in done]
            if not left:
                finish()
                break
            ground = [tuple(v) for v in read_json(GROUND, [])]
            ready = [t for t in left if t in ground and fails.get(t, 0) < 3]
            if not ready:
                if idle % 10 == 0:
                    log(f"waiting for ground: {len(left)} tiles left ({sum(fails.get(t, 0) >= 3 for t in left)} gave up)")
                idle += 1
                time.sleep(60)
                continue
            t = ready[0]
            bridge("status", "agent", BY, f"Track tile {t[0]},{t[1]}")
            try:
                res = build(*t, p)
                if not res:
                    d = read_json(DONE, [])
                    d.append([t[0], t[1]])
                    DONE.write_text(json.dumps(d))
                    log(f"tile {t}: nothing to build")
                    continue
                info, clean = res
                log(info)
                if not clean:
                    fails[t] = fails.get(t, 0) + 1
                    log("not clean, will retry", t, fails[t])
            except SystemExit as e:
                log("FAILED", t, e)
                fails[t] = fails.get(t, 0) + 1
                time.sleep(20)


if __name__ == "__main__":
    main()
