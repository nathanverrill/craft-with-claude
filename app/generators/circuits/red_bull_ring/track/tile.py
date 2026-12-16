"""Red Bull Ring track corridor, one 128 x 128 tile at a time (rage-red_bull_ring).

Run from app/ (offline window: BRIDGE_OFFLINE=1 in the environment):
    PYTHONPATH=.:builds/red_bull_ring/track python3 builds/red_bull_ring/track/tile.py order
    PYTHONPATH=.:builds/red_bull_ring/track python3 builds/red_bull_ring/track/tile.py tile I J [--dry]
    PYTHONPATH=.:builds/red_bull_ring/track python3 -u builds/red_bull_ring/track/tile.py watch   # detached loop

A tile: forceload, wait until loaded, release, save, `bridge cube` (all answered at once offline);
write one grid (surface, cut and fill, slopes, structures, tunnels and culverts); put it, compare,
put the fix until the compare is clean, and only then list it in track_done.json.
Adapted from builds/suzuka/track/tile.py and builds/marina_bay/track/tile.py.
"""
import json
import math
import subprocess
import sys
import time
from pathlib import Path

import plan as PL
from bridge import ledger
from bridge.cube import read_grid, to_grid

APP = Path(__file__).resolve().parents[3]
ROOT = APP.parent
SPA = APP / "builds/red_bull_ring"
F = json.load(open(SPA / "frame.json"))
BX1, BZ1, BX2, BZ2 = F["world_box"]
TILE = 128
DONE = SPA / "track_done.json"
GROUND = SPA / "ground_done.json"
OUT = SPA / "track/tiles"
BY = "rage-red_bull_ring"


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)

NOT_GROUND = ("air", "cave_air", "void_air")
SOFT = ("leaves", "log", "wood", "sapling", "grass", "fern", "flower", "bush", "vine", "moss_carpet",
        "dandelion", "poppy", "tulip", "orchid", "allium", "bluet", "daisy", "cornflower", "lily",
        "berry", "mushroom", "dead_bush", "snow", "fence", "petals", "roots", "propagule", "leaf_litter",
        "dripleaf", "button", "rose", "lilac", "peony", "sunflower", "hanging", "pale_moss")


def bridge(*args, check=False):
    import os
    env = {**os.environ, "PYTHONPATH": str(APP)}
    r = subprocess.run([sys.executable, "-m", "bridge", *args], cwd=ROOT, capture_output=True, text=True, env=env)
    if check and r.returncode:
        raise SystemExit(f"bridge {' '.join(args[:2])} failed: {r.stdout[-800:]} {r.stderr[-800:]}")
    return r


def tile_box(i, j):
    x0, z0 = BX1 + TILE * i, BZ1 + TILE * j
    return x0, z0, x0 + TILE - 1, z0 + TILE - 1


def tile_of(x, z):
    return (x - BX1) // TILE, (z - BZ1) // TILE


def order(p):
    seen = []
    pts = [pt for _, pt, _ in p.lap_pts]
    for x, z in pts:
        for dx in (-45, 0, 45):
            for dz in (-45, 0, 45):
                t = tile_of(math.floor(x + dx), math.floor(z + dz))
                if t not in seen:
                    seen.append(t)
    have = {tile_of(*c) for c in p.surf}
    out = [t for t in seen if t in have]
    out += sorted(have - set(out))
    return out


def is_ground(b):
    name = b.split("[")[0]
    if name in NOT_GROUND:
        return False
    if name in ("grass_block", "short_grass", "tall_grass") :
        return name == "grass_block"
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


PASS = {"name": "red_bull_ring_track_{i}_{j}", "say": "Red Bull Ring: track tile {i},{j}", "done": DONE, "prev": None}


def server_up():
    r = bridge("cmd", "list")
    return r.returncode == 0 and "players" in (r.stdout + r.stderr).lower()


def wait_server():
    """Wait out a restart rather than fail (offline, the bridge answers at once)."""
    n = 0
    while not server_up():
        if n % 10 == 0:
            log("server not answering; waiting")
        n += 1
        time.sleep(30)


def wait_loaded(x1, z1, x2, z2):
    pts = [(x1, z1), (x2, z1), (x1, z2), (x2, z2), ((x1 + x2) // 2, (z1 + z2) // 2)]
    for _ in range(90):
        if all("passed" in bridge("cmd", f"execute if loaded {x} 0 {z}").stdout for x, z in pts):
            return True
        time.sleep(2)
    return False


def build(i, j, p, dry=False):
    x1, z1, x2, z2 = tile_box(i, j)
    inside = lambda x, z: x1 <= x <= x2 and z1 <= z <= z2
    cols = {c: v for c, v in p.surf.items() if inside(*c)}
    prev = PASS["prev"]
    prev_tops = {}
    if prev is not None:
        for c, v in prev.surf.items():
            if inside(*c):
                prev_tops[c] = v[0]
                if c not in cols and c not in getattr(p, "keep_clear", ()):
                    cols[c] = (PL.model_top(c), PL.GRASS)   # back to the natural ground
    above = {k: b for k, b in p.above.items() if inside(k[0], k[2])}
    carve = {k: b for k, b in getattr(p, "carve", {}).items() if inside(k[0], k[2])}
    if not cols and not carve:
        return None
    tops = [v[0] for v in cols.values()] + list(prev_tops.values())
    model = [PL.model_top(c) for c in cols]
    lo = min(min(tops), min(model), min((k[1] for k in carve), default=999)) - 5
    hi = max(max(tops), max(model), max((k[1] for k in above), default=0),
             max((k[1] for k in carve), default=0)) + 16
    H = hi - lo + 1
    origin = [x1 + TILE // 2, lo, z2]
    name = PASS["name"].format(i=i, j=j)
    if not dry:
        wait_server()
        bridge("cmd", f"forceload add {x1} {z1} {x2} {z2}", check=True)
        wait_loaded(x1, z1, x2, z2)
        bridge("cmd", f"forceload remove {x1} {z1} {x2} {z2}")
        bridge("cmd", "save-all flush")
    r = bridge("cube", "--at", *map(str, origin), "--facing", "north", "--size", str(TILE), str(H), str(TILE),
               "--name", name + "_now", check=True)
    now_path = APP / "out" / f"{ledger.slug(name + '_now')}.grid.json"
    _, now = read_grid(json.loads(now_path.read_text()))

    def at(x, y, z):  # world -> what the cube holds now
        return now.get((x - origin[0], y - lo, z2 - z), "air")

    cells = {}
    water_warn = 0
    for (x, z), (y, kind) in cols.items():
        # the natural top as it stands
        a = None
        for yy in range(hi, lo - 1, -1):
            b = at(x, yy, z)
            if b.startswith("water") or is_ground(b):
                a = yy
                break
        if a is None:
            a = lo
        top = surface_block(kind, x, z)
        cells[(x, y, z)] = top
        grassy = top == "grass_block"
        fill = getattr(p, "fill_block", {}).get((x, z), "stone")
        under = "dirt" if grassy else ("gravel" if top == "gravel" else "stone")
        for k in (1, 2, 3):
            if y - k >= lo and not at(x, y - k, z).startswith("water"):
                cells[(x, y - k, z)] = "dirt" if grassy else ("gravel" if top == "gravel" and k == 1 else fill)
        for yy in range(max(lo, a + 1), y - 3):
            cells[(x, yy, z)] = fill
        for yy in range(y + 1, hi + 1):
            b = at(x, yy, z)
            if b != "air":
                if b.startswith("water"):
                    water_warn += 1
                cells[(x, yy, z)] = "air"
    for (x, y, z), b in above.items():
        cells[(x, y, z)] = b
    for (x, y, z), b in carve.items():
        if b == "air" and at(x, y, z) == "air" and (x, y, z) not in cells:
            continue
        cells[(x, y, z)] = b
    # iron bars, walls: the game joins them to their neighbours itself
    local = {(x - origin[0], y - lo, z2 - z): b for (x, y, z), b in cells.items()}
    grid = to_grid((TILE, H, TILE), local, name=name, origin=origin, facing="north")
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / f"{name}.grid.json"
    path.write_text(json.dumps(grid, ensure_ascii=False), encoding="utf-8")
    info = f"tile {i},{j}: {len(cols)} columns, {len(cells)} cells, y {lo}..{hi}, water cleared {water_warn}"
    if dry:
        return info
    rel = str(path.relative_to(ROOT))
    say = PASS["say"].format(i=i, j=j)
    at_args = ["--at", *map(str, origin), "--facing", "north"]
    clean, line = False, ""
    wait_server()
    bridge("cmd", f"forceload add {x1} {z1} {x2} {z2}", check=True)
    try:
        wait_loaded(x1, z1, x2, z2)
        r = bridge("put", rel, *at_args, "--say", say, "--by", BY)
        if r.returncode:
            log("put failed", r.stdout[-600:], r.stderr[-600:])
        for attempt in range(4):
            c = bridge("compare", rel, *at_args)
            line = (c.stdout.strip().splitlines() or [""])[0] + (f" (+{attempt} fix)" if attempt else "")
            if c.returncode == 0 and "as wanted" in c.stdout:
                clean = True
                break
            fix = APP / "out" / f"{ledger.slug(name)}.fix.grid.json"
            if not fix.exists():
                break
            bridge("put", str(fix.relative_to(ROOT)), *at_args, "--say", say, "--by", BY)
    finally:
        bridge("cmd", f"forceload remove {x1} {z1} {x2} {z2}")
    if clean:
        done = read_json(PASS["done"], [])
        if [i, j] not in done:
            done.append([i, j])
            PASS["done"].write_text(json.dumps(done))
    return info + " | " + line, clean


def finish():
    bridge("beacons", str(BX1), str(BZ1), str(BX2), str(BZ2), "--clear")
    bridge("status", "agent", BY)
    log("beacons cleared, status bar cleared")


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
        # build each tile once the ground lists it, in lap order; check the list every minute
        tiles = order(p)
        fails = {}
        idle = 0
        while True:
            done = [tuple(v) for v in read_json(DONE, [])]
            left = [t for t in tiles if t not in done]
            if not left:
                log("all tiles done")
                finish()
                break
            ground = [tuple(v) for v in read_json(GROUND, [])]
            ready = [t for t in left if t in ground and fails.get(t, 0) < 3]
            if not ready:
                if all(fails.get(t, 0) >= 3 for t in left if t in ground) and len(ground) >= 165:
                    log("giving up on", [t for t in left if fails.get(t, 0) >= 3])
                    finish()
                    break
                if idle % 10 == 0:
                    log(f"waiting for ground: {len(left)} tiles left")
                idle += 1
                time.sleep(60)
                continue
            t = ready[0]
            bridge("status", "agent", BY, f"Track tile {t[0]},{t[1]}")
            try:
                res = build(*t, p)
                if res is None:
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
                fails[t] = fails.get(t, 0) + 1
                log("FAILED", t, e)
                time.sleep(30)


if __name__ == "__main__":
    main()
