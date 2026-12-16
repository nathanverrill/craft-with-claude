"""Interlagos track corridor, one 128 x 128 tile at a time (bdubs).

Run from app/:
    PYTHONPATH=.:builds/interlagos/track python3 builds/interlagos/track/tile.py order
    PYTHONPATH=.:builds/interlagos/track python3 builds/interlagos/track/tile.py tile I J [--dry]
    PYTHONPATH=.:builds/interlagos/track python3 builds/interlagos/track/tile.py loop     # every ready tile, lap order

A tile is read with `bridge cube` after scar's ground is in, written as one grid
(surface, cut and fill, structures), put, compared, fixed, and listed in
builds/interlagos/track_done.json.
"""
import json
import math
import subprocess
import sys
import time
from pathlib import Path

import plan as PL
from bridge.cube import read_grid, to_grid

APP = Path(__file__).resolve().parents[3]
ROOT = APP.parent
SPA = APP / "builds/interlagos"
BY = "bdubs-interlagos"
CIRCUIT = "Interlagos"
F = json.load(open(SPA / "frame.json"))
BX1, BZ1, BX2, BZ2 = F["world_box"]
TILE = 128
DONE = SPA / "track_done.json"
GROUND = SPA / "ground_done.json"
OUT = SPA / "track/tiles"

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


PASS = {"name": "interlagos_track_{i}_{j}", "say": CIRCUIT + ": track tile {i},{j}", "done": DONE, "prev": None}


def check(rel, at_args):
    """(first line of compare, clean?): clean when every cell is as wanted."""
    import re
    c = bridge("compare", rel, *at_args)
    line = (c.stdout.strip().splitlines() or [c.stderr.strip()[-300:]])[0]
    m = re.search(r"(\d+) of (\d+) cells as wanted", c.stdout)
    return line, bool(m) and m.group(1) == m.group(2) and c.returncode == 0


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
             max((k[1] for k in carve), default=0)) + 30     # scar's crowns over a cut slope too
    H = hi - lo + 1
    origin = [x1 + TILE // 2, lo, z2]
    name = PASS["name"].format(i=i, j=j)
    r = bridge("cube", "--at", *map(str, origin), "--facing", "north", "--size", str(TILE), str(H), str(TILE),
               "--name", name + "_now", check=True)
    now_path = APP / "out" / f"{name}_now.grid.json"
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
        top = getattr(p, "paint", {}).get((x, z)) or surface_block(kind, x, z)
        if kind == PL.GRASS:
            # verges and eased slopes keep the ground builder's own top block (dry grass, earth, banks)
            nat = at(x, a, z)
            if is_ground(nat) and not nat.startswith(("water", "stone", "gravel", "sand", "red_sand", "mud")):
                top = nat
        cells[(x, y, z)] = top
        grassy = top == "grass_block" or kind == PL.GRASS
        fill = getattr(p, "fill_block", {}).get((x, z), "stone")
        under = "dirt" if grassy else ("gravel" if top == "gravel" else "stone")
        for k in (1, 2, 3):
            if y - k >= lo:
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
    # contain any water beside or over a cell made air
    contained = 0
    for (x, y, z), b in list(cells.items()):
        if b != "air":
            continue
        for nx, ny, nz in ((x + 1, y, z), (x - 1, y, z), (x, y, z + 1), (x, y, z - 1), (x, y + 1, z)):
            if (nx, ny, nz) not in cells and inside(nx, nz) and lo <= ny <= hi and at(nx, ny, nz).startswith("water"):
                cells[(nx, ny, nz)] = "dirt"
                contained += 1
    # iron bars, walls: the game joins them to their neighbours itself
    local = {(x - origin[0], y - lo, z2 - z): b for (x, y, z), b in cells.items()}
    grid = to_grid((TILE, H, TILE), local, name=name, origin=origin, facing="north")
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / f"{name}.grid.json"
    path.write_text(json.dumps(grid, ensure_ascii=False), encoding="utf-8")
    info = f"tile {i},{j}: {len(cols)} columns, {len(cells)} cells, y {lo}..{hi}, water cleared {water_warn}, contained {contained}"
    if dry:
        return info
    rel = str(path.relative_to(ROOT))
    say = PASS["say"].format(i=i, j=j)
    at_args = ["--at", *map(str, origin), "--facing", "north"]
    bridge("cmd", f"forceload add {x1} {z1} {x2} {z2}")
    try:
        r = bridge("put", rel, *at_args, "--say", say, "--by", BY)
        if r.returncode:
            raise SystemExit("put failed: " + r.stdout[-600:] + r.stderr[-600:])
        line, ok = check(rel, at_args)
        for _ in range(2):
            if ok:
                break
            fixes = sorted((APP / "out").glob(f"{name}*.fix.grid.json"), key=lambda q: q.stat().st_mtime)
            if not fixes:
                break
            bridge("put", str(fixes[-1].relative_to(ROOT)), *at_args, "--say", say, "--by", BY)
            line2, ok = check(rel, at_args)
            line += " | after fix: " + line2
    finally:
        bridge("cmd", f"forceload remove {x1} {z1} {x2} {z2}")
    if ok:
        done = read_json(PASS["done"], [])
        if [i, j] not in done:
            done.append([i, j])
            PASS["done"].write_text(json.dumps(done))
    else:
        line += " | NOT marked done"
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
    elif cmd == "loop":
        limit = int(sys.argv[2]) if len(sys.argv) > 2 else 999
        n = 0
        for t in order(p):
            done = [tuple(v) for v in read_json(DONE, [])]
            if t in done:
                continue
            ground = [tuple(v) for v in read_json(GROUND, [])]
            if t not in ground:
                continue
            print(build(*t, p), flush=True)
            n += 1
            if n >= limit:
                break
        print(f"{n} tiles built")
    elif cmd == "photos":
        # the details pass from the aerial photographs, over every corridor tile
        import pickle
        PASS.update(name="suzuka_trackphoto_{i}_{j}", say="Suzuka: track details from photos tile {i},{j}",
                    done=SPA / "track_photo_done.json",
                    prev=pickle.loads((SPA / "track/plan_built.pickle").read_bytes()))
        tiles = order(p)
        extra = sorted({tile_of(k[0], k[2]) for k in p.carve} - set(tiles))
        only = [tuple(map(int, a.split(","))) for a in sys.argv[2:]]
        for t in tiles + extra:
            if only and t not in only:
                continue
            if [t[0], t[1]] in read_json(PASS["done"], []):
                continue
            bridge("status", "agent", BY, f"Photo tile {t[0]},{t[1]}")
            print(time.strftime("%H:%M:%S"), build(*t, p), flush=True)
    elif cmd == "watch":
        # build each tile once the ground builder lists it, in lap order; check the list every minute.
        # A tile that fails (or will not compare clean) is tried again later, three times at most.
        tiles = order(p)
        fails = {}
        while True:
            done = [tuple(v) for v in read_json(DONE, [])]
            left = [t for t in tiles if t not in done and fails.get(t, 0) < 5]
            if not left:
                gave_up = [t for t in tiles if t not in done]
                print(time.strftime("%H:%M:%S"), "all tiles done", "gave up on", gave_up, flush=True)
                bridge("beacons", str(BX1), str(BZ1), str(BX2), str(BZ2), "--clear")
                bridge("status", "agent", BY)
                break
            ground = [tuple(v) for v in read_json(GROUND, [])]
            ready = [t for t in left if t in ground]
            ready.sort(key=lambda t: fails.get(t, 0))
            if not ready:
                print(time.strftime("%H:%M:%S"), f"waiting for ground: {len(left)} tiles left", flush=True)
                time.sleep(60)
                continue
            t = ready[0]
            bridge("status", "agent", BY, f"Track tile {t[0]},{t[1]}")
            try:
                print(time.strftime("%H:%M:%S"), build(*t, p), flush=True)
            except (SystemExit, Exception) as e:
                print(time.strftime("%H:%M:%S"), "FAILED", t, e, flush=True)
                time.sleep(30)
            if [t[0], t[1]] not in read_json(DONE, []):
                fails[t] = fails.get(t, 0) + 1
                time.sleep(120 * fails[t])     # a server restart or a busy disk: wait it out, then try again


if __name__ == "__main__":
    main()
