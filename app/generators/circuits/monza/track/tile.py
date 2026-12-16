"""Monza track corridor, one 128 x 128 tile at a time, then the park bridges (rage-monza).

Run from app/:
    PYTHONPATH=.:builds/monza/track python3 builds/monza/track/tile.py order
    PYTHONPATH=.:builds/monza/track python3 builds/monza/track/tile.py tile I J [--dry]
    PYTHONPATH=.:builds/monza/track python3 builds/monza/track/tile.py bridge WAY_ID [--dry]
    BRIDGE_OFFLINE=1 PYTHONPATH=.:builds/monza/track nohup python3 builds/monza/track/tile.py watch \
        >> builds/monza/track/loop.log 2>&1 &

A tile waits for the ground builder's done list, holds its chunks, is read with `bridge cube`,
written as one grid (the lap and pit lane cut or filled to the plan, the oval's deck on its
pillars or on the ground, tunnels, footbridges, slopes eased to the ground left by bdubs),
put, compared, fixed until clean, and only then listed in track_done.json. A park bridge over
the Lambro waits until every tile under it has its ground, and is listed in bridges_done.json.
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
from line import BY_ID, FRAME

APP = Path(__file__).resolve().parents[3]
ROOT = APP.parent
MZ = APP / "builds/monza"
F = json.load(open(MZ / "frame.json"))
BX1, BZ1, BX2, BZ2 = F["world_box"]
TILE = 128
DONE = MZ / "track_done.json"
GROUND = MZ / "ground_done.json"
BRIDGES_DONE = MZ / "track/bridges_done.json"
OUT = MZ / "track/tiles"
BY = "rage-monza"

# the park bridges the ground builder leaves (over the Lambro and the Roggia), and the railway's
PARK_BRIDGES = [42763791, 48172473, 141681977, 231023271, 264823692, 264823697, 286930912, 286930916,
                1290877263, 1313013966, 1308020748, 258134362]

NOT_GROUND = ("air", "cave_air", "void_air")
SOFT = ("leaves", "log", "wood", "sapling", "grass", "fern", "flower", "bush", "vine", "carpet",
        "dandelion", "poppy", "tulip", "orchid", "allium", "bluet", "daisy", "cornflower", "lily",
        "berry", "mushroom", "dead_bush", "snow", "petals", "roots", "leaf_litter", "dripleaf", "rose",
        "lilac", "peony", "sunflower", "hanging", "pale_moss", "bamboo", "sugar_cane", "wheat", "hay",
        "barrel", "fence", "lantern", "torch", "button", "pumpkin", "melon", "moss_carpet", "cactus")
LOOSE = ("grass_block", "dirt", "coarse_dirt", "rooted_dirt", "podzol", "sand", "gravel", "mud", "dirt_path")
CLEAR_ALL = 3
MINE = ("iron_bars", "andesite_wall", "black_wool", "red_wool", "white_wool", "blue_wool", "light_gray_concrete",
        "orange_concrete", "verdant_froglight", "smooth_stone_slab")   # a barrier or post left by an older plan
OVAL_STRUCT = ("andesite", "mossy_stone_bricks", "smooth_stone", "sea_lantern")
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
    for _, (x, z), _ in p.lap_pts + p.oval_pts:
        for dx in (-45, 0, 45):
            for dz in (-45, 0, 45):
                t = tile_of(math.floor(x + dx), math.floor(z + dz))
                if t not in seen:
                    seen.append(t)
    have = {tile_of(*c) for c in list(p.surf) + list(p.oval) + list(p.ruins) + list(p.piers) if in_box(*c)}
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


def build(i, j, p, dry=False):
    x1, z1, x2, z2 = tile_box(i, j)
    inside = lambda x, z: x1 <= x <= x2 and z1 <= z <= z2
    oval = {c: o for c, o in p.oval.items() if inside(*c) and not o.get("over")}
    cols = {c: v for c, v in p.surf.items() if inside(*c) and c not in oval}
    ruins = {c: b for c, b in p.ruins.items() if inside(*c) and c not in oval}
    piers = {c: v for c, v in p.piers.items() if inside(*c)}
    above = {k: b for k, b in p.above.items() if inside(k[0], k[2])}
    carve = {k: b for k, b in p.carve.items() if inside(k[0], k[2])}
    if not (cols or oval or ruins or piers or above or carve):
        return None
    allc = list(cols) + list(oval) + list(ruins) + list(piers)
    ys = [v[0] for v in cols.values()] + [o["y"] for o in oval.values()] + [k[1] for k in above] + \
         [k[1] for k in carve] + [PL.model_top(c) for c in allc[::7]]
    lo = max(-60, min(ys) - 14)
    hi = min(316, max(ys) + 14)
    name = f"monza_track_{i}_{j}"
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
            if yy <= y_all or any(s in nm for s in SOFT) or nm in LOOSE or (yy <= y0 + 6 and nm in MINE):
                if b.startswith("water"):
                    cleared_water.append((x, yy, z))
                cells[(x, yy, z)] = "air"

    # 1. the lap, pit lane, other raceways, verges: cut or filled to the plan
    for (x, z), (y, kind) in cols.items():
        a, wet = ground_top(x, z, y + CLEAR_SOFT)
        top = surface_block(kind, x, z)
        cells[(x, y, z)] = top
        grassy = top == "grass_block"
        for k in (1, 2, 3):
            cells[(x, y - k, z)] = "dirt" if grassy else ("gravel" if top == "gravel" and k == 1 else "stone")
        for yy in range(max(lo, a + 1), y - 3):
            cells[(x, yy, z)] = "stone"
        clear_above(x, y + 1, z, y + CLEAR_ALL, y + CLEAR_SOFT)

    # 2. the oval: on the ground, or on pillars and beams where it stands high enough to walk under
    lifted = 0
    for (x, z), o in oval.items():
        y0 = o["y"]
        g = y0 - 2           # the ground under the deck, past our own beams and pillars
        while g > lo:
            b = at(x, g, z)
            if b.startswith("water") or (is_ground(b) and b.split("[")[0] not in OVAL_STRUCT):
                break
            g -= 1
        if y0 - 3 - g >= PL.LIFT_AIR:   # a rider fits under the beams; lower, a solid embankment
            lifted += 1
            cells[(x, y0, z)] = o["top"]
            cells[(x, y0 - 1, z)] = "sea_lantern" if PL.rnd(x, z, 21) < 0.015 else "smooth_stone"
            if o["beam"]:
                cells[(x, y0 - 2, z)] = "smooth_stone"
            if o["pillar"]:
                for yy in range(g + 1, y0 - 2):
                    cells[(x, yy, z)] = "mossy_stone_bricks" if yy <= g + 1 else "andesite"
            else:
                for yy in range(g + 1, y0 - (2 if o["beam"] else 1)):
                    b = at(x, yy, z)
                    if b != "air" and not b.startswith("water"):
                        cells[(x, yy, z)] = "air"
                b = at(x, g, z)
                if b.startswith("grass_block"):
                    cells[(x, g, z)] = "coarse_dirt" if PL.rnd(x, z, 23) < 0.5 else "podzol"
        else:
            cells[(x, y0, z)] = o["top"]
            for yy in range(max(lo, min(g, y0 - 4) + 1), y0):
                cells[(x, yy, z)] = "stone"
        if o["slab"]:
            cells[(x, y0 + 1, z)] = o["slab"]
        if o["rail"]:
            cells[(x, y0 + 1, z)] = "light_gray_concrete"
            cells[(x, y0 + 2, z)] = "iron_bars"
            cells[(x, y0 + 3, z)] = "iron_bars"
        clear_above(x, y0 + 1, z, y0 + 6, y0 + CLEAR_SOFT)

    # 3. the Pirelli ruins laid on the ground as it is
    for (x, z), b in ruins.items():
        g, wet = ground_top(x, z, hi)
        if wet:
            continue
        cells[(x, g, z)] = b
        clear_above(x, g + 1, z, g, g + 8)

    # 4. slopes: from the corridor's edge, one up or down a block across, to the ground bdubs left
    changed = 0
    src = {c: y for c, y in p.slope_src.items()
           if x1 - PL.SLOPE <= c[0] <= x2 + PL.SLOPE and z1 - PL.SLOPE <= c[1] <= z2 + PL.SLOPE}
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
            if dv > dist.get(c, 1e9) or dv >= PL.SLOPE:
                continue
            for a, b, w in steps:
                nb = (c[0] + a, c[1] + b)
                if nb in src or nb in p.buildings or nb in p.oval:
                    continue
                nd = dv + w
                if nd < dist.get(nb, 1e9):
                    dist[nb] = nd
                    owner[nb] = owner[c]
                    heapq.heappush(heap, (nd, nb))
        for c, dv in dist.items():
            if dv == 0 or not inside(*c) or c in ruins or c in piers:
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
            if tgt > a:
                for yy in range(max(lo, a + 1), tgt):
                    cells[(x, yy, z)] = "dirt" if tgt - yy <= 3 else "stone"
                cells[(x, tgt, z)] = "grass_block"
            else:
                cells[(x, tgt, z)] = "grass_block"
                cells[(x, tgt - 1, z)] = "dirt"
                for yy in range(tgt + 1, a + 1):
                    cells[(x, yy, z)] = "air"
            for yy in range(max(tgt, a) + 1, max(tgt, a) + 12):
                b = at(x, yy, z)
                if b != "air" and any(s in b for s in SOFT):
                    cells[(x, yy, z)] = "air"

    # 5. piers to the ground, structures, tunnels
    for (x, z), (ytop, b) in piers.items():
        g, wet = ground_top(x, z, ytop)
        for yy in range(g + 1, ytop + 1):
            cells[(x, yy, z)] = b
    for k, b in above.items():
        cells[k] = b
    for k, b in carve.items():
        if b == "air" and at(*k) == "air" and k not in cells:
            continue
        cells[k] = b

    # 6. contain any water beside an emptied cell
    contained = 0
    for (x, y, z) in cleared_water + [k for k, b in cells.items() if b == "air"]:
        for nx, ny, nz in ((x + 1, y, z), (x - 1, y, z), (x, y, z + 1), (x, y, z - 1), (x, y + 1, z)):
            if (nx, ny, nz) not in cells and inside(nx, nz) and at(nx, ny, nz).startswith("water"):
                cells[(nx, ny, nz)] = "stone"
                contained += 1

    info = (f"tile {i},{j}: {len(cols)} columns, {len(oval)} oval ({lifted} on pillars), {len(ruins)} ruin, "
            f"{changed} slope, {len(cells)} cells, y {lo}..{hi}, water cleared {len(cleared_water)}, "
            f"contained {contained}")
    if dry:
        put_grid_only(name, cells, (x1, z1, x2, z2), lo, hi, origin)
        return info, True
    clean, line = put_and_check(name, cells, (x1, z1, x2, z2), lo, hi, origin, f"Monza: track tile {i},{j}")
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


# -- the park bridges ---------------------------------------------------------------------

def bridge_cells(wid):
    f = BY_ID[wid]
    t = f["tags"]
    cells = PL.four_connected(geo.line(FRAME, f["points"]))
    (ax, az), (bx, bz) = cells[0], cells[-1]
    along = (1, 0) if abs(bx - ax) >= abs(bz - az) else (0, 1)
    sgn = 1 if ((bx - ax) if along[0] else (bz - az)) >= 0 else -1
    half = 3 if t.get("highway") in ("residential", "tertiary", "secondary") else \
        (2 if t.get("highway") == "service" or t.get("railway") else 1)
    return cells, along, sgn, half


def bridge_tiles(wid):
    cells, along, sgn, half = bridge_cells(wid)
    xs = [c[0] for c in cells]
    zs = [c[1] for c in cells]
    out = set()
    for x in (min(xs) - 16, max(xs) + 16):
        for z in (min(zs) - 16, max(zs) + 16):
            x, z = max(BX1, min(BX2, x)), max(BZ1, min(BZ2, z))
            out.add(tile_of(x, z))
    return out


def build_bridge(wid, dry=False):
    """A park bridge: a deck from bank to bank a block or more over the water, abutments down
    to the banks, piers to the bed on a long span, parapets, ramps where a bank is low."""
    f = BY_ID[wid]
    t = f["tags"]
    cells, along, sgn, half = bridge_cells(wid)
    across = (along[1], along[0])
    # reach 4 past each end for the banks, and up to 10 more for a ramp
    first, last = cells[0], cells[-1]
    pre = [(first[0] - along[0] * sgn * k, first[1] - along[1] * sgn * k) for k in range(14, 0, -1)]
    post = [(last[0] + along[0] * sgn * k, last[1] + along[1] * sgn * k) for k in range(1, 15)]
    line = pre + cells + post
    xs = [c[0] for c in line]
    zs = [c[1] for c in line]
    x1, x2 = max(BX1, min(xs) - half - 2), min(BX2, max(xs) + half + 2)
    z1, z2 = max(BZ1, min(zs) - half - 2), min(BZ2, max(zs) + half + 2)
    mt = [PL.model_top(c) for c in line]
    lo, hi = min(mt) - 14, max(mt) + 16
    name = f"monza_park_bridge_{wid}"
    at, origin = read_cube(name, x1, z1, x2, z2, lo, hi)

    def tops(c):
        """(ground top, water top or None) of a column."""
        w = None
        for yy in range(hi, lo - 1, -1):
            b = at(c[0], yy, c[1])
            if b.startswith("water"):
                if w is None:
                    w = yy
                continue
            if is_ground(b):
                return yy, w
        return lo, w

    info = {c: tops(c) for c in line}
    wet = [k for k, c in enumerate(line) if info[c][1] is not None]
    k_a = len(pre) - 4
    k_b = len(pre) + len(cells) + 3
    if wet:
        k_a = min(k_a, wet[0] - 2)
        k_b = max(k_b, wet[-1] + 2)
    k_a, k_b = max(0, k_a), min(len(line) - 1, k_b)
    end_a, end_b = info[line[k_a]][0], info[line[k_b]][0]
    water = max((info[c][1] for c in line if info[c][1] is not None), default=None)
    deck = max(end_a, end_b, (water + 2) if water is not None else -999)
    surf_tag = t.get("surface", "")
    top = {"asphalt": "gray_concrete", "concrete": "smooth_stone", "sett": "stone_bricks", "wood": "spruce_planks",
           "unhewn_cobblestone": "mossy_cobblestone", "gravel": "gravel", "ground": "coarse_dirt"}.get(
        surf_tag, "gray_concrete" if t.get("highway") in ("service", "residential") else "polished_andesite")
    if t.get("railway"):
        top = "gravel"
    wall = "iron_bars" if t.get("railway") or t.get("highway") in ("residential", "cycleway") else \
        ("spruce_fence" if surf_tag == "wood" else ("brick_wall" if "Bertoli" in t.get("name", "") else "stone_brick_wall"))
    body = "bricks" if "Bertoli" in t.get("name", "") else ("spruce_planks" if surf_tag == "wood" else "stone_bricks")
    cells_out = {}
    levels = {}
    for k in range(k_a, k_b + 1):
        levels[k] = deck
    # ramps down to a low bank, one block every two
    for rng, kb in ((range(k_a - 1, -1, -1), k_a), (range(k_b + 1, len(line)), k_b)):
        y = deck
        for n_, k in enumerate(rng, 1):
            y = deck - (n_ + 1) // 2
            if y <= info[line[k]][0]:
                break
            levels[k] = y
    span = 0
    for k, y in levels.items():
        c = line[k]
        on_water = info[c][1] is not None
        span = span + 1 if on_water else 0
        for o in range(-half - 1, half + 2):
            cc = (c[0] + across[0] * o, c[1] + across[1] * o)
            if not (x1 <= cc[0] <= x2 and z1 <= cc[1] <= z2):
                continue
            g, w = info.get(cc) or tops(cc)
            edge = abs(o) == half + 1
            cells_out[(cc[0], y, cc[1])] = body if edge else top
            cells_out[(cc[0], y - 1, cc[1])] = body
            if top == "gravel" and not edge:
                cells_out[(cc[0], y - 1, cc[1])] = "stone_bricks"
            if edge and k_a <= k <= k_b:
                cells_out[(cc[0], y + 1, cc[1])] = wall
            # down to the ground on the banks; piers every 8 blocks across the water
            pier = w is not None and (k - k_a) % 8 == 4 and k_b - k_a > 12
            if w is None or pier:
                for yy in range(g + 1, y - 1):
                    cells_out[(cc[0], yy, cc[1])] = body
            for yy in range(y + (2 if edge and k_a <= k <= k_b else 1), y + 6):
                b = at(cc[0], yy, cc[1])
                if b != "air" and not b.startswith("water"):
                    cells_out[(cc[0], yy, cc[1])] = "air"
    # contain water beside anything emptied
    for (x, y, z), b in list(cells_out.items()):
        if b != "air":
            continue
        for nx, ny, nz in ((x + 1, y, z), (x - 1, y, z), (x, y, z + 1), (x, y, z - 1), (x, y + 1, z)):
            if (nx, ny, nz) not in cells_out and at(nx, ny, nz).startswith("water"):
                cells_out[(nx, ny, nz)] = body
    desc = f"bridge {wid} {t.get('name', t.get('highway', t.get('railway')))}: deck y {deck}, water {water}, " \
           f"{k_b - k_a + 1} long, {len(cells_out)} cells"
    if dry:
        put_grid_only(name, cells_out, (x1, z1, x2, z2), lo, hi, origin)
        return desc, True
    clean, res = put_and_check(name, cells_out, (x1, z1, x2, z2), lo, hi, origin, f"Monza: park bridge {wid}")
    if clean:
        mark(BRIDGES_DONE, wid)
    return desc + " | " + res, clean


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
    elif cmd == "bridge":
        print(build_bridge(int(sys.argv[2]), dry="--dry" in sys.argv))
    elif cmd == "watch":
        tiles = order(p)
        log(f"watching: {len(tiles)} tiles, {len(PARK_BRIDGES)} park bridges; offline={offline()}")
        fails = {}
        idle = 0
        while True:
            done = [tuple(v) for v in read_json(DONE, [])]
            bdone = read_json(BRIDGES_DONE, [])
            left = [t for t in tiles if t not in done]
            bleft = [w for w in PARK_BRIDGES if w not in bdone]
            if not left and not bleft:
                log("all tiles and bridges done")
                finish()
                break
            ground = {tuple(v) for v in read_json(GROUND, [])}
            ready = [t for t in left if t in ground and fails.get(t, 0) < 3]
            bready = [w for w in bleft if bridge_tiles(w) <= ground and fails.get(w, 0) < 3]
            if not ready and not bready:
                if not [t for t in left if fails.get(t, 0) < 3] and not [w for w in bleft if fails.get(w, 0) < 3]:
                    log("only failed items left:", [t for t in left], bleft)
                    finish()
                    break
                if idle % 10 == 0:
                    log(f"waiting for ground: {len(left)} tiles and {len(bleft)} bridges left")
                idle += 1
                time.sleep(60)
                continue
            idle = 0
            try:
                if ready:
                    t = ready[0]
                    bridge("status", "agent", BY, f"Track tile {t[0]},{t[1]}")
                    res = build(*t, p)
                    if not res:
                        mark(DONE, [t[0], t[1]])
                        log(f"tile {t}: nothing to build")
                        continue
                    info, clean = res
                    log(info)
                else:
                    t = bready[0]
                    bridge("status", "agent", BY, "Park bridges")
                    info, clean = build_bridge(t)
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
