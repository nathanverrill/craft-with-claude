"""Marina Bay track corridor, one 128 x 128 tile at a time (rage-marina_bay).

Run from app/:
    PYTHONPATH=.:builds/marina_bay/track python3 builds/marina_bay/track/tile.py order
    PYTHONPATH=.:builds/marina_bay/track python3 builds/marina_bay/track/tile.py tile I J [--dry]
    PYTHONPATH=.:builds/marina_bay/track python3 builds/marina_bay/track/tile.py watch     # detached loop
    PYTHONPATH=.:builds/marina_bay/track python3 builds/marina_bay/track/tile.py relight   # floodlights again

A tile: forceload, wait until loaded, release, save, `bridge cube`; write the grid (the street
surface cut or filled to the plan, bridge decks over the water with piers, slopes eased to the
ground synn0 left, walls, fencing, the gantry, posts and floodlights); put it while forceloaded,
compare, put the fix until the compare is clean, and only then list it in track_done.json.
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
MB = APP / "builds/marina_bay"
F = json.load(open(MB / "frame.json"))
BX1, BZ1, BX2, BZ2 = F["world_box"]
TILE = 128
DONE = MB / "track_done.json"
GROUND = MB / "ground_done.json"
OUT = MB / "track/tiles"
LIGHTS_BUILT = MB / "track/lights_built.json"     # the floodlight cells each tile was given
LIGHTING_MD = MB / "LIGHTING.md"
BY = "rage-marina_bay"

NOT_GROUND = ("air", "cave_air", "void_air")
SOFT = ("leaves", "log", "wood", "sapling", "grass", "fern", "flower", "bush", "vine", "carpet",
        "dandelion", "poppy", "tulip", "orchid", "allium", "bluet", "daisy", "cornflower", "lily",
        "berry", "mushroom", "dead_bush", "snow", "petals", "roots", "propagule", "leaf_litter",
        "dripleaf", "rose", "lilac", "peony", "sunflower", "hanging", "pale_moss", "bamboo",
        "sugar_cane", "wheat", "cactus", "kelp", "seagrass", "pickle", "moss")
LOOSE = ("grass_block", "dirt", "coarse_dirt", "rooted_dirt", "podzol", "sand", "gravel", "mud")


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


def bridge(*args, check=False):
    env = {**os.environ, "PYTHONPATH": str(APP)}
    r = subprocess.run([sys.executable, "-m", "bridge", *args], cwd=ROOT, capture_output=True, text=True, env=env)
    if check and r.returncode:
        raise SystemExit(f"bridge {' '.join(args[:2])} failed: {r.stdout[-800:]} {r.stderr[-800:]}")
    return r


def server_up():
    r = bridge("cmd", "list")
    return r.returncode == 0 and "players" in (r.stdout + r.stderr).lower()


def wait_server():
    """Wait out a restart rather than fail."""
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
    for _, (x, z), _ in p.lap_pts:
        for dx in (-45, 0, 45):
            for dz in (-45, 0, 45):
                t = tile_of(math.floor(x + dx), math.floor(z + dz))
                if t not in seen:
                    seen.append(t)
    have = {tile_of(*c) for c in p.surf if in_box(*c)}
    have |= {tile_of(k[0], k[2]) for k in list(p.above) + list(p.lights) if in_box(k[0], k[2])}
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
    pts = [(x1, z1), (x2, z1), (x1, z2), (x2, z2), ((x1 + x2) // 2, (z1 + z2) // 2)]
    for _ in range(90):
        if all("passed" in bridge("cmd", f"execute if loaded {x} 0 {z}").stdout for x, z in pts):
            return True
        time.sleep(2)
    return False


def build(i, j, p, dry=False, only_lights=False):
    x1, z1, x2, z2 = tile_box(i, j)
    inside = lambda x, z: x1 <= x <= x2 and z1 <= z <= z2
    key = f"{i},{j}"
    built = read_json(LIGHTS_BUILT, {})
    old_lights = {tuple(map(int, k.split(","))): b for k, b in built.get(key, {}).items()}
    lights = {k: b for k, b in p.lights.items() if inside(k[0], k[2])}
    cols = {} if only_lights else {c: v for c, v in p.surf.items() if inside(*c)}
    above = {} if only_lights else {k: b for k, b in p.above.items() if inside(k[0], k[2])}
    if not cols and not above and not lights and not old_lights:
        return None
    ys = [v[0] for v in cols.values()] + [k[1] for k in lights] + [k[1] for k in old_lights] + [k[1] for k in above]
    deep = any(c in p.deck_cols or c in p.piers for c in cols)
    lo = min(ys) - (24 if deep else 8)
    hi = max(ys) + 10
    lo, hi = max(lo, -60), min(hi, 316)
    H = hi - lo + 1
    origin = [x1 + TILE // 2, lo, z2]
    name = f"marina_bay_track{'_lights' if only_lights else ''}_{i}_{j}"
    if not dry:
        wait_server()
        bridge("cmd", f"forceload add {x1} {z1} {x2} {z2}", check=True)
        wait_loaded(x1, z1, x2, z2)
        time.sleep(1)
        bridge("cmd", f"forceload remove {x1} {z1} {x2} {z2}")
        bridge("cmd", "save-all flush")
    bridge("cube", "--at", *map(str, origin), "--facing", "north", "--size", str(TILE), str(H), str(TILE),
           "--name", name + "_now", check=True)
    now_path = APP / "out" / f"{ledger.slug(name + '_now')}.grid.json"
    _, now = read_grid(json.loads(now_path.read_text()))

    def at(x, y, z):
        return now.get((x - origin[0], y - lo, z2 - z), "air")

    def ground_top(x, z, below=None):
        for yy in range((below if below is not None else hi), lo - 1, -1):
            b = at(x, yy, z)
            if b.startswith("water"):
                return yy, True
            if is_ground(b):
                return yy, False
        return lo, False

    cells = {}
    cleared_water = []
    decks = piers = 0

    def clear_above(x, y0, z, y_all, y_soft):
        for yy in range(y0, min(hi, y_soft) + 1):
            b = at(x, yy, z)
            if b == "air" or (x, yy, z) in cells:
                continue
            name_ = b.split("[")[0]
            if yy <= y_all or any(s in name_ for s in SOFT) or name_ in LOOSE:
                if b.startswith("water"):
                    cleared_water.append((x, yy, z))
                cells[(x, yy, z)] = "air"

    for (x, z), (y, kind) in cols.items():
        a, wet = ground_top(x, z, y + PL.CLEAR_SOFT)
        top = surface_block(kind, x, z)
        cells[(x, y, z)] = top
        if (x, z) in p.deck_cols and not wet:
            # judged from below the deck's own two blocks, so a deck already built is not
            # taken for ground when a tile is built again
            a, wet = ground_top(x, z, y - 2)
        if (x, z) in p.deck_cols or wet:
            # a deck: the surface and a smooth underside; below stays open (the river, a
            # promenade), except the piers, which go down to the bed
            if not wet and a >= y - 2:
                cells[(x, y - 1, z)] = "stone"
            else:
                decks += 1
                cells[(x, y - 1, z)] = "smooth_stone"
                if (x, z) in p.piers:
                    piers += 1
                    yy = y - 2
                    while yy > lo:
                        b = at(x, yy, z)
                        if is_ground(b) and not b.startswith("water"):
                            break
                        cells[(x, yy, z)] = "stone_bricks"
                        yy -= 1
        else:
            for k in (1, 2, 3):
                cells[(x, y - k, z)] = "stone"
            for yy in range(max(lo, a + 1), y - 3):
                cells[(x, yy, z)] = "stone"
        clear_above(x, y + 1, z, y + PL.CLEAR_ALL, y + PL.CLEAR_SOFT)

    # slopes: up to 4 blocks out from the corridor's edge, eased one block a block to the ground
    # as synn0 left it; never into water or building footprints
    changed = 0
    if cols:
        frontier = {c: (v[0], 0) for c, v in cols.items()}
        edge = dict(frontier)
        for dist in range(1, 5):
            nxt = {}
            for (x, z), (ye, _) in frontier.items():
                for nb in ((x + 1, z), (x - 1, z), (x, z + 1), (x, z - 1)):
                    if nb in edge or nb in nxt or not inside(*nb) or nb in p.surf or nb in p.buildings:
                        continue
                    nxt[nb] = (ye, dist)
            edge.update(nxt)
            frontier = nxt
        for (x, z), (ye, dv) in edge.items():
            if dv == 0:
                continue
            a, wet = ground_top(x, z, ye + dv + 2)
            if wet:
                continue
            tgt = max(min(a, ye + dv), ye - dv)
            if tgt == a:
                continue
            changed += 1
            if tgt > a:
                for yy in range(max(lo, a + 1), tgt):
                    cells[(x, yy, z)] = "dirt" if tgt - yy <= 3 else "stone"
                cells[(x, tgt, z)] = "grass_block"
            else:
                cells[(x, tgt, z)] = "grass_block"
                cells[(x, tgt - 1, z)] = "dirt"
                for yy in range(tgt + 1, a + 1):
                    cells[(x, yy, z)] = "air"
            for yy in range(max(tgt, a) + 1, max(tgt, a) + 4):
                b = at(x, yy, z)
                if b != "air" and any(s in b for s in SOFT):
                    cells[(x, yy, z)] = "air"     # plants left floating or buried

    for (x, y, z), b in above.items():
        cells[(x, y, z)] = b
    for k in old_lights:
        if k not in lights and inside(k[0], k[2]):
            sv = p.surf.get((k[0], k[2]))
            if k in p.above:
                cells[k] = p.above[k]
            elif sv and sv[0] == k[1]:
                cells[k] = surface_block(sv[1], k[0], k[2])
            elif sv and k[1] == sv[0] - 1:
                cells[k] = "smooth_stone"
            elif k[1] <= (sv[0] if sv else -999) and k not in cells:
                cells[k] = "stone"
            else:
                cells[k] = "air"
    for k, b in lights.items():
        cells[k] = b

    # contain any water beside a cleared cell
    contained = 0
    for (x, y, z) in cleared_water + [k for k, b in cells.items() if b == "air"]:
        for nx, ny, nz in ((x + 1, y, z), (x - 1, y, z), (x, y, z + 1), (x, y, z - 1), (x, y + 1, z)):
            if (nx, ny, nz) not in cells and inside(nx, nz) and at(nx, ny, nz).startswith("water"):
                cells[(nx, ny, nz)] = "stone"
                contained += 1

    local = {(x - origin[0], y - lo, z2 - z): b for (x, y, z), b in cells.items() if lo <= y <= hi and inside(x, z)}
    grid = to_grid((TILE, H, TILE), local, name=name, origin=origin, facing="north")
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / f"{name}.grid.json"
    path.write_text(json.dumps(grid, ensure_ascii=False), encoding="utf-8")
    info = (f"tile {i},{j}: {len(cols)} columns, {decks} deck, {piers} pier, {changed} slope, {len(lights)} light, "
            f"{len(cells)} cells, y {lo}..{hi}, water cleared {len(cleared_water)}, contained {contained}")
    if dry:
        return info, True
    rel = str(path.relative_to(ROOT))
    say = f"Marina Bay: track {'floodlights ' if only_lights else ''}tile {i},{j}"
    at_args = ["--at", *map(str, origin), "--facing", "north"]
    clean = False
    line = ""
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
            if not server_up():
                break
            fix = APP / "out" / f"{ledger.slug(name)}.fix.grid.json"
            if not fix.exists():
                break
            bridge("put", str(fix.relative_to(ROOT)), *at_args, "--say", say, "--by", BY)
    finally:
        bridge("cmd", f"forceload remove {x1} {z1} {x2} {z2}")
    if clean:
        built = read_json(LIGHTS_BUILT, {})
        built[key] = {f"{k[0]},{k[1]},{k[2]}": b for k, b in lights.items()}
        LIGHTS_BUILT.write_text(json.dumps(built))
        if not only_lights:
            done = read_json(DONE, [])
            if [i, j] not in done:
                done.append([i, j])
                DONE.write_text(json.dumps(done))
    return info + " | " + line, clean


def finish(p):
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
    elif cmd == "relight":
        # the floodlights again on every tile already done (after LIGHTING.md changes the plan)
        for t in order(p):
            if [t[0], t[1]] not in read_json(DONE, []):
                continue
            bridge("status", "agent", BY, f"Relight tile {t[0]},{t[1]}")
            log(build(*t, p, only_lights=True))
    elif cmd == "watch":
        tiles = order(p)
        lighting_seen = LIGHTING_MD.exists()
        fails = {}
        idle = 0
        while True:
            if not lighting_seen and LIGHTING_MD.exists():
                lighting_seen = True
                log("LIGHTING.md has appeared: the floodlights need its settings (plan.py, lighting.json)")
            # a newer plan (new floodlight settings): load it and relight the done tiles
            if PL.CACHE.stat().st_mtime > p_mtime[0]:
                p = PL.load()
                p_mtime[0] = PL.CACHE.stat().st_mtime
                log("plan reloaded; relighting done tiles")
                for t in tiles:
                    if [t[0], t[1]] in read_json(DONE, []):
                        try:
                            log(build(*t, p, only_lights=True))
                        except SystemExit as e:
                            log("RELIGHT FAILED", t, e)
            done = [tuple(v) for v in read_json(DONE, [])]
            left = [t for t in tiles if t not in done]
            if not left:
                log("all tiles done")
                finish(p)
                break
            ground = [tuple(v) for v in read_json(GROUND, [])]
            ready = [t for t in left if t in ground and fails.get(t, 0) < 3]
            if not ready:
                if idle % 10 == 0:
                    log(f"waiting for ground: {len(left)} tiles left")
                idle += 1
                time.sleep(60)
                continue
            t = ready[0]
            bridge("status", "agent", BY, f"Track tile {t[0]},{t[1]}")
            try:
                res = build(*t, p)
                info, clean = res if res else (f"tile {t}: nothing to build", True)
                if not res:
                    d = read_json(DONE, [])
                    d.append([t[0], t[1]])
                    DONE.write_text(json.dumps(d))
                log(info)
                if not clean:
                    fails[t] = fails.get(t, 0) + 1
                    log("not clean, will retry", t, fails[t])
                    time.sleep(30)
            except SystemExit as e:
                log("FAILED", t, e)
                fails[t] = fails.get(t, 0) + 1
                time.sleep(60)


p_mtime = [PL.CACHE.stat().st_mtime if PL.CACHE.exists() else 0]

if __name__ == "__main__":
    main()
