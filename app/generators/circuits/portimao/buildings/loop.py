#!/usr/bin/env python3
"""Algarve International Circuit buildings, tile by tile (zonex; machinery after Monaco's).

Run from app/ (BRIDGE_OFFLINE=1 while the server is stopped):
    python3 builds/portimao/buildings/loop.py loop            # poll ground_done, build every tile
    python3 builds/portimao/buildings/loop.py tile I J [--dry] # one tile
    python3 builds/portimao/buildings/loop.py view KIND|ID     # top and side pictures of one piece
    python3 builds/portimao/buildings/loop.py order            # the tiles in the order they are built

A tile is built once it is in ground_done.json and every piece touching it has all its
tiles there too (a piece is set on scar's ground as surveyed, across tiles). Each tile:
survey (cached, never redone), three grids (mass; edges and gradient; ornament, light and
weathering), each put as soon as written, compare against all three merged, put what
differs, compare again, mark done.
"""
import json
import math
import os
import subprocess
import sys
import time
import traceback
from pathlib import Path

sys.path.insert(0, os.getcwd())
sys.path.insert(0, str(Path(__file__).resolve().parent))
import plan as P  # noqa: E402
import gen as G  # noqa: E402
from bridge.cube import to_grid  # noqa: E402

HERE = Path(__file__).resolve().parent
CIR = HERE.parent
DONE = CIR / "buildings_done.json"
GROUND = CIR / "ground_done.json"
NAME = "Algarve International Circuit"
BY = "zonex-portimao"
ALL = {(i, j) for i in range(P.NI) for j in range(P.NJ)}
PASSES = {0: "all", 1: "mass", 2: "edges", 3: "detail"}


def read(path):
    try:
        return {tuple(t) for t in json.loads(path.read_text())}
    except (OSError, ValueError):
        return set()


def mark_done(i, j):
    done = json.loads(DONE.read_text()) if DONE.exists() else []
    if [i, j] not in done:
        done.append([i, j])
    DONE.write_text(json.dumps(done))


def status(text=None):
    subprocess.run([sys.executable, "-m", "bridge", "status", "agent", BY] + ([text] if text else []),
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


_GEN = {}


def blocks_of(b):
    if b.key not in _GEN:
        for t in b.tiles():
            P.survey(*t)
        _GEN[b.key] = G.build(b)
    return _GEN[b.key]


def touching(i, j):
    x0, z0, x1, z1 = P.tile_range(i, j)
    out = []
    for b in P.load():
        bx0, bz0, bx1, bz1 = b.bbox
        if bx1 + 4 < x0 or bx0 - 4 > x1 or bz1 + 4 < z0 or bz0 - 4 > z1:
            continue
        out.append(b)
    return out


def ready(i, j, ground):
    return (i, j) in ground and all(b.tiles() <= ground for b in touching(i, j))


def gname(i, j, p):
    return f"por-buildings-{i}-{j}-{PASSES[p]}"


def write_grid(i, j, cells, p):
    xs = [c[0] for c in cells]
    ys = [c[1] for c in cells]
    zs = [c[2] for c in cells]
    bx0, bx1, ylo, yhi, bz0, bz1 = min(xs), max(xs), min(ys), max(ys), min(zs), max(zs)
    w, h, d = bx1 - bx0 + 1, yhi - ylo + 1, bz1 - bz0 + 1
    X, Y, Z = bx0 + w // 2, ylo, bz1
    local = {(x - X, y - Y, Z - z): blk for (x, y, z), blk in cells.items()}
    name = gname(i, j, p)
    grid = to_grid((w, h, d), local, name=name, origin=[X, Y, Z], facing="north")
    path = HERE / f"tile_{i}_{j}_{PASSES[p]}.grid.json"
    path.write_text(json.dumps(grid, ensure_ascii=False), encoding="utf-8")
    return path, (X, Y, Z)


def run(*args):
    r = subprocess.run([sys.executable, "-m", "bridge", *args], capture_output=True, text=True)
    tail = (r.stdout + r.stderr).strip().splitlines()[-2:]
    for line in tail:
        print("   ", line[:240], flush=True)
    return r.returncode, r.stdout + r.stderr


def tile(i, j, dry=False):
    x0, z0, x1, z1 = P.tile_range(i, j)
    P.survey(i, j)
    merged = {}
    per = {1: {}, 2: {}, 3: {}}
    names = []
    for b in touching(i, j):
        o = blocks_of(b)
        if o is None:
            continue
        n = 0
        for (x, y, z), (blk, p) in o.blocks.items():
            if x0 <= x <= x1 and z0 <= z <= z1:
                per[p][x, y, z] = blk
                n += 1
        if n:
            names.append(b.name or b.kind)
    for p in (1, 2, 3):
        merged.update(per[p])
    if not merged:
        print(f"tile {i},{j}: nothing to build", flush=True)
        return 0
    print(f"tile {i},{j}: {len(merged)} blocks of {', '.join(sorted(set(names)))[:200]}", flush=True)
    if dry:
        return 0
    say = f"{NAME}: buildings tile {i},{j}"
    for p in (1, 2, 3):
        if not per[p]:
            continue
        path, at = write_grid(i, j, per[p], p)
        run("put", str(path.relative_to(P.APP)), "--at", *map(str, at), "--facing", "north", "--say", say, "--by", BY)
    path, at = write_grid(i, j, merged, 0)
    final = HERE / f"tile_{i}_{j}.grid.json"
    path.rename(final)
    rel = str(final.relative_to(P.APP))
    rc, txt = run("compare", rel, "--at", *map(str, at), "--facing", "north")
    if rc:
        fixes = sorted((P.APP / "out").glob("por_buildings_*fix.grid.json"), key=lambda q: q.stat().st_mtime)
        if fixes:
            run("put", str(fixes[-1].relative_to(P.APP)), "--at", *map(str, at), "--facing", "north", "--say", say,
                "--by", BY)
        rc, txt = run("compare", rel, "--at", *map(str, at), "--facing", "north")
    return rc


def order():
    """Tiles the lap crosses first, in race order from the start of the main straight,
    then the rest nearest the lap first."""
    sx, sz = P.F["main_straight_start"][0], P.F["main_straight_start"][2]
    line = P.LAP
    k0 = min(range(len(line)), key=lambda k: (line[k][0] - sx) ** 2 + (line[k][1] - sz) ** 2)
    line = line[k0:] + line[:k0]
    rank = {}
    for k, (x, z, _) in enumerate(line):
        rank.setdefault(P.tile_of(math.floor(x), math.floor(z)), k)
    n = len(line)
    for t in ALL:
        if t not in rank:
            cx, cz = P.TX0 + P.TILE * t[0] + 64, P.TZ0 + P.TILE * t[1] + 64
            rank[t] = n + min(math.hypot(x - cx, z - cz) for x, z, _ in line[::20])
    return sorted(ALL, key=lambda t: rank[t])


def loop():
    tiles = order()
    failed = {}
    status("Starting the buildings")
    while True:
        done = read(DONE)
        if ALL <= done:
            print("every tile done", flush=True)
            status()
            return
        ground = read(GROUND)
        todo = [t for t in tiles if t not in done and failed.get(t, 0) < 3 and ready(*t, ground)]
        if not todo:
            status("Waiting for ground")
            time.sleep(60)
            continue
        i, j = todo[0]
        status(f"Buildings tile {i},{j}")
        t0 = time.time()
        try:
            rc = tile(i, j)
            if rc:
                failed[i, j] = failed.get((i, j), 0) + 1
                print(f"tile {i},{j}: still differs after a second put (try {failed[i, j]})", flush=True)
                if failed[i, j] < 3:
                    continue
                print(f"tile {i},{j}: left as it is, marked done with differences", flush=True)
            mark_done(i, j)
            print(f"tile {i},{j}: done in {time.time() - t0:.0f}s", flush=True)
        except Exception as e:
            traceback.print_exc()
            failed[i, j] = failed.get((i, j), 0) + 1
            print(f"tile {i},{j} failed: {e!r}", flush=True)
        sys.stdout.flush()


# -- pictures for review (a top view and a side view, BMP then PNG by sips) --------

COL = {"white": (240, 240, 236), "calcite": (225, 226, 222), "quartz": (236, 230, 222), "gray_stained": (70, 70, 80),
       "deepslate": (50, 50, 55), "red_nether": (90, 20, 20), "red": (170, 40, 35), "light_gray": (160, 160, 155),
       "andesite": (130, 130, 130), "diorite": (200, 200, 200), "stone": (125, 125, 125), "glowstone": (250, 220, 120),
       "sea_lantern": (210, 240, 235), "gray": (80, 80, 85), "terracotta": (150, 80, 60), "lantern": (250, 200, 90),
       "glass": (200, 225, 235), "iron": (180, 180, 180), "daylight": (60, 70, 110), "dirt": (120, 85, 60)}


def rgb(blk):
    for k, c in COL.items():
        if k in blk:
            return c
    return (255, 0, 255)


def bmp(path, img):
    import struct
    k = max(1, min(8, 500 // max(len(img[0]), len(img))))
    if k > 1:
        img = [[c for c in row for _ in range(k)] for row in img for _ in range(k)]
    H, W = len(img), len(img[0])
    row = (W * 3 + 3) & ~3
    data = bytearray()
    for j in range(H - 1, -1, -1):
        r = bytearray()
        for c in img[j]:
            r += bytes((c[2], c[1], c[0]))
        data += r + b"\0" * (row - W * 3)
    hdr = b"BM" + struct.pack("<IHHI", 54 + len(data), 0, 0, 54) + \
        struct.pack("<IiiHHIIiiII", 40, W, H, 1, 24, 0, len(data), 2835, 2835, 0, 0)
    Path(path).write_bytes(hdr + data)
    subprocess.run(["sips", "-s", "format", "png", path, "--out", str(path).replace(".bmp", ".png")],
                   capture_output=True)


def view(which, outdir):
    bs = [b for b in P.load() if b.kind == which or str(b.key[1]) == which or b.name.startswith(which)]
    for b in bs:
        o = blocks_of(b)
        if o is None:
            continue
        cells = {k: v[0] for k, v in o.blocks.items() if v[0] != "air"}
        for p in sorted(set(v[1] for v in o.blocks.values())):
            pass
        xs = [c[0] for c in cells]
        ys = [c[1] for c in cells]
        zs = [c[2] for c in cells]
        x0, x1, y0, y1, z0, z1 = min(xs), max(xs), min(ys), max(ys), min(zs), max(zs)
        top = {}
        for (x, y, z), blk in cells.items():
            if y >= top.get((x, z), (-999,))[0]:
                top[x, z] = (y, blk)
        img = [[(30, 90, 40)] * (x1 - x0 + 1) for _ in range(z1 - z0 + 1)]
        for (x, z), (y, blk) in top.items():
            c = rgb(blk)
            s = 0.75 + 0.25 * (y - y0) / max(1, y1 - y0)
            img[z - z0][x - x0] = tuple(min(255, int(v * s)) for v in c)
        stem = f"{outdir}/{b.kind}_{b.key[1]}"
        bmp(stem + "_top.bmp", img)
        # side view looking north (x across, y up), nearest block in front
        front = {}
        for (x, y, z), blk in cells.items():
            if z >= front.get((x, y), (-1e9,))[0]:
                front[x, y] = (z, blk)
        img = [[(150, 190, 230)] * (x1 - x0 + 1) for _ in range(y1 - y0 + 1)]
        for (x, y), (z, blk) in front.items():
            img[y1 - y][x - x0] = rgb(blk)
        bmp(stem + "_south.bmp", img)
        # side view looking east
        front = {}
        for (x, y, z), blk in cells.items():
            if x <= front.get((z, y), (1e9,))[0]:
                front[z, y] = (x, blk)
        img = [[(150, 190, 230)] * (z1 - z0 + 1) for _ in range(y1 - y0 + 1)]
        for (z, y), (x, blk) in front.items():
            img[y1 - y][z1 - z] = rgb(blk)
        bmp(stem + "_west.bmp", img)
        for q in range(0, z1 - z0 + 1, 120):
            if z1 - z0 > 130:
                bmp(stem + f"_west{q // 120}.bmp", [row[q:q + 120] for row in img])
        print(stem, len(cells), "blocks", (x0, y0, z0), (x1, y1, z1))


def main():
    a = sys.argv[1:]
    if not a or a[0] == "loop":
        loop()
    elif a[0] == "tile":
        rc = tile(int(a[1]), int(a[2]), dry="--dry" in a)
        if rc == 0 and "--dry" not in a and "--no-done" not in a:
            mark_done(int(a[1]), int(a[2]))
        print("compare:", "clean" if rc == 0 else "differs")
    elif a[0] == "order":
        print(order())
    elif a[0] == "view":
        view(a[1], a[2] if len(a) > 2 else "/private/tmp/claude-501/s/234164386831/scratchpad/por")


if __name__ == "__main__":
    main()
