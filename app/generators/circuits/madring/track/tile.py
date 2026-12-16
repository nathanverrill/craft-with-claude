"""Madring track corridor, one 128 x 128 tile at a time (keralis-madring).

Run from app/:
    PYTHONPATH=.:builds/madring/track python3 builds/madring/track/tile.py order
    PYTHONPATH=.:builds/madring/track python3 builds/madring/track/tile.py tile I J [--dry]
    BRIDGE_OFFLINE=1 PYTHONPATH=.:builds/madring/track python3 builds/madring/track/tile.py watch

A tile: forceload it, wait until loaded, release, save, `bridge cube`; write the grid (the race road,
kerbs and verges cut or filled to the plan with La Monumental's banking in half-block steps, air
above, walls and debris fencing with retaining walls in the cuttings, the tunnels under the M-11,
pit lane, grid, gantry, marshal panels, street furniture); put it with the tile held loaded,
compare, put the fix until clean, and only then list it in track_done.json. In an offline build
window (BRIDGE_OFFLINE=1) the bridge reads and writes the region files and answers the loading
commands as done.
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
MR = APP / "builds/madring"
F = json.load(open(MR / "frame.json"))
BX1, BZ1, BX2, BZ2 = F["world_box"]
TILE = 128
DONE = MR / "track_done.json"
GROUND = MR / "ground_done.json"
OUT = MR / "track/tiles"
BY = "keralis-madring"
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
    """Wait out a server restart: until a plain command gets an answer (offline: at once)."""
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


def order(p):
    seen = []
    for _, (x, z), _ in p.lap_pts:
        for dx in (-45, 0, 45):
            for dz in (-45, 0, 45):
                t = tile_of(math.floor(x + dx), math.floor(z + dz))
                if t not in seen:
                    seen.append(t)
    have = {tile_of(*c) for c in p.surf if in_box(*c)}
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


def surface_blocks(kind, y, h, x, z):
    """{y: block} for a surface column: flat, or banked (full blocks, then a slab on a half)."""
    if kind == PL.DITHER:
        kind = PL.RACING if (x + z) % 2 else PL.ASPHALT
    if not h:
        return {y: PL.SURF[kind]}
    full, slab = PL.BANK_SURF.get(kind, PL.BANK_SURF[PL.ASPHALT])
    out = {yy: "stone" for yy in range(y, y + math.floor(h))}
    out[y + math.floor(h)] = full
    if h % 1:
        out[y + math.ceil(h)] = slab + "[type=bottom]"
    return out


def build(i, j, p, dry=False):
    x1, z1, x2, z2 = tile_box(i, j)
    inside = lambda x, z: x1 <= x <= x2 and z1 <= z <= z2
    cols = {c: v for c, v in p.surf.items() if inside(*c)}
    above = {k: b for k, b in p.above.items() if inside(k[0], k[2])}
    if not cols and not above:
        return None, True
    tops = [v[0] + math.ceil(v[2]) for v in cols.values()] + [k[1] for k in above]
    model = [PL.model_top(c) for c in list(cols)[::7]] or [min(tops)]
    lo = max(-60, min(min(tops), min(model)) - 8)
    hi = min(319, max(max(tops) + CLEAR_UP, max(model)) + 6)
    H = hi - lo + 1
    name = f"madring_track_{i}_{j}"
    origin = [x1 + TILE // 2, lo, z2]
    if not dry:
        wait_server()
        bridge("cmd", f"forceload add {x1} {z1} {x2} {z2}", check=True)
        wait_loaded(x1, z1, x2, z2)
        bridge("cmd", f"forceload remove {x1} {z1} {x2} {z2}")
        bridge("cmd", "save-all flush")
    bridge("cube", "--at", *map(str, origin), "--facing", "north", "--size", str(TILE), str(H), str(TILE),
           "--name", name + "_now", check=True)
    now_path = APP / "out" / f"{ledger.slug(name + '_now')}.grid.json"
    if not now_path.exists():
        now_path = APP / "out" / f"{name}_now.grid.json"
    _, now = read_grid(json.loads(now_path.read_text()))

    def at(x, y, z):
        return now.get((x - origin[0], y - lo, z2 - z), "air")

    gcache = {}

    def ground_top(x, z):
        if (x, z) in gcache:
            return gcache[(x, z)]
        out = (lo, False)
        for yy in range(hi, lo - 1, -1):
            b = at(x, yy, z)
            if b.startswith("water"):
                out = (yy, True)
                break
            if is_ground(b):
                out = (yy, False)
                break
        gcache[(x, z)] = out
        return out

    cells = {}
    cleared_water = []
    tcols = p.tunnel_cols
    for (x, z), (y, kind, h) in cols.items():
        a, _ = ground_top(x, z)
        for yy, b in surface_blocks(kind, y, h, x, z).items():
            cells[(x, yy, z)] = b
        for k in (1, 2, 3):
            if not at(x, y - k, z).startswith("water"):
                cells[(x, y - k, z)] = "stone"
        for yy in range(max(lo, a + 1), y - 3):
            cells[(x, yy, z)] = "stone"
        top = y + math.ceil(h)
        if (x, z) in tcols:
            reach = top + PL.TUNNEL_AIR    # under the motorway: only the tunnel's air, the roof is put after
        else:
            reach = max(top + CLEAR_UP, a)  # in a cutting, everything over the road down to it
        for yy in range(top + 1, min(hi, reach) + 1):
            b = at(x, yy, z)
            if b != "air":
                if b.startswith("water"):
                    cleared_water.append((x, yy, z))
                cells[(x, yy, z)] = "air"
    # the tunnel wall columns: ground over them down to the road is replaced by the wall itself
    for k, b in above.items():
        cells[k] = b
    # retaining walls: where the ground behind a wall stands above it, the wall climbs to it
    retained = 0
    for (x, z) in p.barrier:
        if not inside(x, z) or (x, z) not in cols:
            continue
        y, _, h = cols[(x, z)]
        b0 = y + math.ceil(h) + 1
        behind = [ground_top(nx, nz)[0] for nx, nz in ((x + 1, z), (x - 1, z), (x, z + 1), (x, z - 1))
                  if (nx, nz) not in cols and (nx, nz) not in tcols and inside(nx, nz)]
        g = max(behind) if behind else b0
        if g > b0:
            for yy in range(b0 + 1, g + 1):
                cells[(x, yy, z)] = "smooth_stone"
            for yy in range(g + 1, b0 + 4):
                cells[(x, yy, z)] = "iron_bars"
            if g >= b0 + 3:
                cells[(x, g + 1, z)] = "andesite_wall"     # a rail along the top of the cutting
            retained += 1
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
    info = (f"tile {i},{j}: {len(cols)} columns, {len(above)} structure, {len(cells)} cells, "
            f"y {lo}..{hi}, retaining {retained}, water cleared {len(cleared_water)}, contained {contained}")
    if dry:
        return info, True
    rel = str(path.relative_to(ROOT))
    say = f"Madring: track tile {i},{j}"
    at_args = ["--at", *map(str, origin), "--facing", "north"]
    clean = False
    bridge("cmd", f"forceload add {x1} {z1} {x2} {z2}", check=True)
    line = ""
    try:
        wait_loaded(x1, z1, x2, z2)
        r = bridge("put", rel, *at_args, "--say", say, "--by", BY)
        if r.returncode:
            print(r.stdout[-800:], r.stderr[-800:], flush=True)
        for rnd in range(4):
            c = bridge("compare", rel, *at_args)
            out = c.stdout.strip().splitlines() + [""]
            line = out[0] + " " + (out[1] if c.returncode else "")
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
        done = read_json(DONE, [])
        if [i, j] not in done:
            done.append([i, j])
            DONE.write_text(json.dumps(done))
    return info + " | " + line.strip(), clean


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
        print(time.strftime("%H:%M:%S"), f"watching: {len(tiles)} tiles", flush=True)
        idle, fails = 0, {}
        while True:
            done = [tuple(v) for v in read_json(DONE, [])]
            left = [t for t in tiles if t not in done]
            active = [t for t in left if fails.get(t, 0) < 3]
            if not active:
                print(time.strftime("%H:%M:%S"), "all tiles done", flush=True)
                r = bridge("beacons", str(BX1), str(BZ1), str(BX2), str(BZ2), "--clear")
                print(r.stdout[-400:], flush=True)
                bridge("status", "agent", BY)
                break
            ground = [tuple(v) for v in read_json(GROUND, [])]
            ready = [t for t in active if t in ground]
            if not ready:
                if idle % 10 == 0:
                    print(time.strftime("%H:%M:%S"), f"waiting for ground: {len(left)} tiles left", flush=True)
                idle += 1
                time.sleep(60)
                continue
            t = ready[0]
            bridge("status", "agent", BY, f"Track tile {t[0]},{t[1]}")
            try:
                info, clean = build(*t, p)
                print(time.strftime("%H:%M:%S"), info, flush=True)
                if not clean:
                    fails[t] = fails.get(t, 0) + 1
                    if fails[t] >= 3:
                        with open(APP / "builds/f1_issues.md", "a") as f:
                            f.write(f"- **Madring:** track tile {t[0]},{t[1]} would not compare clean after "
                                    f"three tries ({info.split('|')[-1].strip()[:160]}); left off the done list.\n")
            except SystemExit as e:
                print("FAILED", t, e, flush=True)
                fails[t] = fails.get(t, 0) + 1
                time.sleep(60)


if __name__ == "__main__":
    main()
