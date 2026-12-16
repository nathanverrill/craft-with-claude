"""Las Vegas track corridor, one 128 x 128 tile at a time (rage-las_vegas).

Run from app/:
    PYTHONPATH=.:builds/las_vegas/track python3 builds/las_vegas/track/tile.py order
    PYTHONPATH=.:builds/las_vegas/track python3 builds/las_vegas/track/tile.py tile I J [--dry]
    PYTHONPATH=.:builds/las_vegas/track python3 builds/las_vegas/track/tile.py watch   # the detached loop

A tile: forceload it, wait until loaded, release, save, `bridge cube`; write the grid (the race road
and verges cut or filled to the plan, air above the race road, walls, fencing, pit lane, grid,
gantry, bridges, then the lights from lights.py); put it with the tile held loaded, compare, put the
fix until clean, and only then list it in track_done.json. Each tile's light cells are saved, so
when lights.py changes the loop re-puts every finished tile with the old lights taken away.
"""
import json
import math
import subprocess
import sys
import time
from pathlib import Path

import lights as LI
import plan as PL
from bridge import ledger
from bridge.cube import read_grid, to_grid

APP = Path(__file__).resolve().parents[3]
ROOT = APP.parent
LV = APP / "builds/las_vegas"
F = json.load(open(LV / "frame.json"))
BX1, BZ1, BX2, BZ2 = F["world_box"]
TILE = 128
DONE = LV / "track_done.json"
GROUND = LV / "ground_done.json"
LIGHTS_DONE = LV / "track/lights_done.json"     # {"i,j": lights version}
OUT = LV / "track/tiles"
BY = "rage-las_vegas"
CLEAR_UP = 8          # blocks of air made over every corridor column (the rule asks for 4)

NOT_GROUND = ("air", "cave_air", "void_air")
SOFT = ("leaves", "log", "wood", "sapling", "grass", "fern", "flower", "bush", "vine", "carpet",
        "dandelion", "poppy", "tulip", "orchid", "allium", "bluet", "daisy", "cornflower", "lily",
        "berry", "mushroom", "dead_bush", "snow", "fence", "petals", "roots", "propagule", "leaf_litter",
        "dripleaf", "button", "rose", "lilac", "peony", "sunflower", "hanging", "pale_moss", "bamboo",
        "sugar_cane", "wheat", "torch", "lantern", "end_rod", "chain", "bars", "wall", "slab", "stairs",
        "trapdoor", "door", "sign", "rail", "scaffolding", "cactus", "kelp", "seagrass", "pickle",
        "froglight", "glass", "pane", "beacon")


def bridge(*args, check=False):
    import os
    env = {**os.environ, "PYTHONPATH": str(APP)}
    r = subprocess.run([sys.executable, "-m", "bridge", *args], cwd=ROOT, capture_output=True, text=True, env=env)
    if check and r.returncode:
        raise SystemExit(f"bridge {' '.join(args[:2])} failed: {r.stdout[-800:]} {r.stderr[-800:]}")
    return r


def wait_server():
    """Wait out a server restart: until a plain command gets an answer."""
    k = 0
    while True:
        r = bridge("cmd", "list")
        if r.returncode == 0 and "players" in r.stdout.lower():
            return
        if k % 10 == 0:
            print(time.strftime("%H:%M:%S"), "server not answering, waiting", flush=True)
        k += 1
        time.sleep(30)


def tile_box(i, j):
    x0, z0 = BX1 + TILE * i, BZ1 + TILE * j
    return x0, z0, min(BX2, x0 + TILE - 1), min(BZ2, z0 + TILE - 1)


def tile_of(x, z):
    return (x - BX1) // TILE, (z - BZ1) // TILE


def in_box(x, z):
    return BX1 <= x <= BX2 and BZ1 <= z <= BZ2


def order(p, lt):
    seen = []
    for _, (x, z), _ in p.lap_pts:
        for dx in (-45, 0, 45):
            for dz in (-45, 0, 45):
                t = tile_of(math.floor(x + dx), math.floor(z + dz))
                if t not in seen:
                    seen.append(t)
    have = {tile_of(*c) for c in p.surf if in_box(*c)}
    have |= {tile_of(k[0], k[2]) for k in list(p.above) + list(lt) if in_box(k[0], k[2])}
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


def build(i, j, p, lt, dry=False):
    x1, z1, x2, z2 = tile_box(i, j)
    inside = lambda x, z: x1 <= x <= x2 and z1 <= z <= z2
    cols = {c: v for c, v in p.surf.items() if inside(*c)}
    above = {k: b for k, b in p.above.items() if inside(k[0], k[2])}
    light = {k: b for k, b in lt.items() if inside(k[0], k[2])}
    name = f"lv_track_{i}_{j}"
    lpath = OUT / f"{name}.lights.json"
    old_light = [tuple(v) for v in read_json(lpath, [])]
    if not cols and not above and not light and not old_light:
        return None, True
    tops = [v[0] for v in cols.values()] + [k[1] for k in above] + [k[1] for k in light] + [k[1] for k in old_light]
    model = [PL.model_top(c) for c in list(cols)[::7]] or [min(tops)]
    lo = max(-60, min(min(tops), min(model)) - 8)
    hi = min(319, max(max(tops) + CLEAR_UP, max(model)) + 4)
    H = hi - lo + 1
    origin = [x1 + TILE // 2, lo, z2]
    if not dry:
        wait_server()
        bridge("cmd", f"forceload add {x1} {z1} {x2} {z2}", check=True)
        wait_loaded(x1, z1, x2, z2)
        time.sleep(1)
        bridge("cmd", f"forceload remove {x1} {z1} {x2} {z2}")
        bridge("cmd", "save-all flush")
        time.sleep(2)
    bridge("cube", "--at", *map(str, origin), "--facing", "north", "--size", str(TILE), str(H), str(TILE),
           "--name", name + "_now", check=True)
    now_path = APP / "out" / f"{ledger.slug(name + '_now')}.grid.json"
    if not now_path.exists():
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
    for (x, z), (y, kind) in cols.items():
        a, _ = ground_top(x, z)
        top = PL.SURF[kind] if kind != PL.DITHER else ("black_concrete" if (x + z) % 2 else "gray_concrete")
        cells[(x, y, z)] = top
        for k in (1, 2, 3):
            if not at(x, y - k, z).startswith("water"):
                cells[(x, y - k, z)] = "stone"
        for yy in range(max(lo, a + 1), y - 3):
            cells[(x, yy, z)] = "stone"
        for yy in range(y + 1, min(hi, y + CLEAR_UP) + 1):
            b = at(x, yy, z)
            if b != "air":
                if b.startswith("water"):
                    cleared_water.append((x, yy, z))
                cells[(x, yy, z)] = "air"
    for k, b in above.items():
        cells[k] = b
    for k in old_light:
        if k not in light and k not in above and inside(k[0], k[2]) and lo <= k[1] <= hi:
            c = (k[0], k[2])
            if c in cols and k[1] == cols[c][0]:
                continue                       # a surface cell: the surface block above wins
            cells[k] = "air"
    for k, b in light.items():
        cells[k] = b
    # contain water next to anything cleared
    contained = 0
    for (x, y, z) in cleared_water + [k for k, b in cells.items() if b == "air"]:
        for nx, nz in ((x + 1, z), (x - 1, z), (x, z + 1), (x, z - 1)):
            if (nx, y, nz) not in cells and inside(nx, nz) and at(nx, y, nz).startswith("water"):
                cells[(nx, y, nz)] = "stone"
                contained += 1
        if (x, y + 1, z) not in cells and at(x, y + 1, z).startswith("water"):
            cells[(x, y + 1, z)] = "stone"
            contained += 1

    local = {(x - origin[0], y - lo, z2 - z): b for (x, y, z), b in cells.items() if lo <= y <= hi}
    grid = to_grid((TILE, H, TILE), local, name=name, origin=origin, facing="north")
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / f"{name}.grid.json"
    path.write_text(json.dumps(grid, ensure_ascii=False), encoding="utf-8")
    info = (f"tile {i},{j}: {len(cols)} columns, {len(above)} structure, {len(light)} light, {len(cells)} cells, "
            f"y {lo}..{hi}, water cleared {len(cleared_water)}, contained {contained}")
    if dry:
        return info, True
    rel = str(path.relative_to(ROOT))
    say = f"Las Vegas Strip Circuit: track tile {i},{j}"
    at_args = ["--at", *map(str, origin), "--facing", "north"]
    clean = False
    bridge("cmd", f"forceload add {x1} {z1} {x2} {z2}", check=True)
    try:
        wait_loaded(x1, z1, x2, z2)
        r = bridge("put", rel, *at_args, "--say", say, "--by", BY)
        if r.returncode:
            print(r.stdout[-800:], r.stderr[-800:], flush=True)
        line = ""
        for rnd in range(4):
            c = bridge("compare", rel, *at_args)
            line = (c.stdout.strip().splitlines() or [""])[0] + " " + \
                   ((c.stdout.strip().splitlines() + [""])[1] if c.returncode else "")
            if c.returncode == 0:
                clean = True
                break
            fix = APP / "out" / f"{ledger.slug(name)}.fix.grid.json"
            if not fix.exists() or rnd == 3:
                break
            bridge("put", str(fix.relative_to(ROOT)), *at_args, "--say", say, "--by", BY)
    finally:
        bridge("cmd", f"forceload remove {x1} {z1} {x2} {z2}")
    if clean:
        lpath.write_text(json.dumps(sorted(light)))
        done = read_json(DONE, [])
        if [i, j] not in done:
            done.append([i, j])
            DONE.write_text(json.dumps(done))
        ld = read_json(LIGHTS_DONE, {})
        ld[f"{i},{j}"] = LI.VERSION
        LIGHTS_DONE.write_text(json.dumps(ld))
    return info + " | " + line.strip(), clean


def main():
    p = PL.load()
    lt = LI.lights(p)
    cmd = sys.argv[1]
    if cmd == "order":
        o = order(p, lt)
        print(len(o), o)
    elif cmd == "tile":
        i, j = int(sys.argv[2]), int(sys.argv[3])
        print(build(i, j, p, lt, dry="--dry" in sys.argv))
    elif cmd == "watch":
        tiles = order(p, lt)
        print(time.strftime("%H:%M:%S"), f"watching: {len(tiles)} tiles, lights {LI.VERSION}", flush=True)
        idle, fails = 0, {}
        while True:
            done = [tuple(v) for v in read_json(DONE, [])]
            ld = read_json(LIGHTS_DONE, {})
            stale = [t for t in done if t in tiles and ld.get(f"{t[0]},{t[1]}") != LI.VERSION]
            left = [t for t in tiles if t not in done]
            active = [t for t in left if fails.get(t, 0) < 3]
            if not active and not stale:
                print(time.strftime("%H:%M:%S"), "all tiles done", flush=True)
                r = bridge("beacons", str(BX1), str(BZ1), str(BX2), str(BZ2), "--clear")
                print(r.stdout[-400:], flush=True)
                bridge("status", "agent", BY)
                break
            ground = [tuple(v) for v in read_json(GROUND, [])]
            ready = [t for t in left if t in ground and fails.get(t, 0) < 3] + stale
            if not ready:
                if idle % 10 == 0:
                    print(time.strftime("%H:%M:%S"), f"waiting for ground: {len(left)} tiles left", flush=True)
                idle += 1
                time.sleep(60)
                continue
            t = ready[0]
            bridge("status", "agent", BY, f"Track tile {t[0]},{t[1]}")
            try:
                info, clean = build(*t, p, lt)
                print(time.strftime("%H:%M:%S"), info, flush=True)
                if not clean:
                    fails[t] = fails.get(t, 0) + 1
                    if fails[t] >= 3:
                        with open(APP / "builds/f1_issues.md", "a") as f:
                            f.write(f"- **Las Vegas Strip Circuit:** track tile {t[0]},{t[1]} would not compare "
                                    f"clean after three tries ({info.split('|')[-1].strip()[:160]}); left off the done list.\n")
            except SystemExit as e:
                print("FAILED", t, e, flush=True)
                fails[t] = fails.get(t, 0) + 1
                time.sleep(60)


if __name__ == "__main__":
    main()
