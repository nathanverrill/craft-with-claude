"""Monaco track corridor, one 128 x 128 tile at a time (rage).

Run from app/:
    PYTHONPATH=.:builds/monaco/track python3 builds/monaco/track/tile.py order
    PYTHONPATH=.:builds/monaco/track python3 builds/monaco/track/tile.py tile I J [--dry]
    PYTHONPATH=.:builds/monaco/track python3 builds/monaco/track/tile.py loop     # every ready tile, lap order

A tile is read with `bridge cube` after scar's ground is in, written as one grid
(surface, cut and fill, structures), put, compared, fixed, and listed in
builds/monaco/track_done.json.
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
SPA = APP / "builds/monaco"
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


def load_tile(x1, z1, x2, z2):
    """The README's procedure: forceload, wait until loaded, release, flush the save."""
    bridge("cmd", f"forceload add {x1} {z1} {x2} {z2}")
    for _ in range(90):
        ok = all("passed" in bridge("cmd", f"execute if loaded {x} 64 {z}").stdout.lower()
                 for x in (x1, x2) for z in (z1, z2))
        if ok:
            break
        time.sleep(2)
    bridge("cmd", f"forceload remove {x1} {z1} {x2} {z2}")
    bridge("cmd", "save-all flush")
    time.sleep(2)


PASS = {"name": "monaco_track_{i}_{j}", "say": "Monaco: track tile {i},{j}", "done": DONE, "prev": None}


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
        load_tile(x1, z1, x2, z2)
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
        for yy in range(y + 1, min(hi, p.clear_to.get((x, z), hi)) + 1):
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
    r = bridge("put", rel, *at_args, "--say", say, "--by", "rage")
    if r.returncode:
        print(r.stdout[-1200:], r.stderr[-1200:])
    c = bridge("compare", rel, *at_args)
    line = (c.stdout.strip().splitlines() or [""])[0]
    if c.returncode:
        fix = APP / "out" / f"{name}.fix.grid.json"
        if fix.exists():
            bridge("put", str(fix.relative_to(ROOT)), *at_args, "--say", say, "--by", "rage")
            c = bridge("compare", rel, *at_args)
            line += " | after fix: " + (c.stdout.strip().splitlines() or [""])[0]
    done = read_json(PASS["done"], [])
    if [i, j] not in done:
        done.append([i, j])
        PASS["done"].write_text(json.dumps(done))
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
            bridge("status", "agent", "rage", f"Photo tile {t[0]},{t[1]}")
            print(time.strftime("%H:%M:%S"), build(*t, p), flush=True)
    elif cmd == "watch":
        # build each tile once scar lists it, in lap order; check the list every minute
        tiles = order(p)
        while True:
            done = [tuple(v) for v in read_json(DONE, [])]
            left = [t for t in tiles if t not in done]
            if not left:
                print("all tiles done", flush=True)
                break
            ground = [tuple(v) for v in read_json(GROUND, [])]
            ready = [t for t in left if t in ground]
            if not ready:
                time.sleep(60)
                continue
            t = ready[0]
            bridge("status", "agent", "rage", f"Track tile {t[0]},{t[1]}")
            try:
                print(time.strftime("%H:%M:%S"), build(*t, p), flush=True)
            except SystemExit as e:
                print("FAILED", t, e, flush=True)
                time.sleep(60)


if __name__ == "__main__":
    main()
