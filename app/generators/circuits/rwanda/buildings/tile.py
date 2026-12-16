"""Rwanda buildings, one tile at a time (zonex; after the Suzuka buildings code).

    python3 -m builds.rwanda.buildings.tile I J [--survey] [--grid] [--put] [--compare] [--done]

Run from app/. Floors that follow the graded ground are read once per
structure with `bridge column` and kept in floors.json, so a building split
over tiles stands level. Nothing is placed within 35 m of the lap's centre
line (29 m for the pit building, which faces the pit lane).
"""
import argparse
import glob
import json
import statistics
import subprocess
import sys
import time

from . import gen
from . import plan as P
from . import site as S

HERE = S.HERE
DONE = HERE.parent / "buildings_done.json"
FLOORS = HERE / "floors.json"
NAME = "zonex-rwanda"
NOT_GROUND = ("air", "leaves", "_log", "_wood", "short_grass", "tall_grass", "fern", "flower", "sapling",
              "bush", "vine", "snow", "leaf_litter", "dandelion", "poppy", "tulip", "orchid", "allium",
              "bluet", "oxeye", "cornflower", "lily", "berry", "petals", "carpet", "torch", "lantern",
              "water", "kelp", "seagrass", "mushroom", "dripleaf", "azalea", "moss_carpet", "rose",
              "peony", "lilac", "sunflower", "eyeblossom", "cactus", "sugar_cane", "bamboo", "hanging_roots",
              "glow_lichen", "cobweb", "fence", "_wall", "rod", "end_rod", "tripwire", "string", "rail",
              "scaffolding", "chain", "bars", "button", "sign", "banner", "beacon",
              "glass", "deadbush", "dead_bush", "bed", "door", "trapdoor", "pane", "lectern")
ONLY = None
_ALL = None
_GEN = {}


def run(*args, quiet=False):
    print("$", " ".join(args), flush=True)
    if quiet:
        r = subprocess.run([sys.executable, "-m", "bridge", *args], capture_output=True, text=True)
        return r.returncode, r.stdout + r.stderr
    return subprocess.run([sys.executable, "-m", "bridge", *args]).returncode


def bq(*args):
    r = subprocess.run([sys.executable, "-m", "bridge", *args], capture_output=True, text=True)
    return r.stdout + r.stderr


def ground_ok(block):
    return not any(k in block for k in NOT_GROUND)


def buildings():
    global _ALL
    if _ALL is None:
        _ALL = P.load()
        fl = floors()
        for b in _ALL:
            if b.floor is None and b.id in fl:
                b.floor = fl[b.id]
    return _ALL


def floors():
    try:
        return json.loads(FLOORS.read_text())
    except (OSError, ValueError):
        return {}


def tile_range(i, j):
    x0 = S.TX0 + S.TILE * i
    z0 = S.TZ0 + S.TILE * j
    return x0, z0, min(x0 + S.TILE - 1, S.BOX[2]), min(z0 + S.TILE - 1, S.BOX[3])


def load_chunks(x0, z0, x1, z1):
    """README: forceload, wait until loaded, release, flush."""
    boxes = [(x, z, min(x + 191, x1), min(z + 191, z1)) for x in range(x0, x1 + 1, 192) for z in range(z0, z1 + 1, 192)]
    for (a, b_, c, d) in boxes:
        bq("cmd", f"forceload add {a} {b_} {c} {d}")
    probes = [(x0, z0), (x1, z0), (x0, z1), (x1, z1), ((x0 + x1) // 2, (z0 + z1) // 2)]
    for _ in range(60):
        if all("passed" in bq("cmd", f"execute if loaded {x} 100 {z}").lower() for x, z in probes):
            break
        time.sleep(2)
    for (a, b_, c, d) in boxes:
        bq("cmd", f"forceload remove {a} {b_} {c} {d}")
    bq("cmd", "save-all flush")


def column_tops(points):
    out = {}
    for k in range(0, len(points), 12):
        chunk = points[k:k + 12]
        args = [str(v) for p in chunk for v in p]
        txt = bq("column", *args, "--top", "300", "--bottom", "120")
        for line in txt.splitlines():
            if ":" not in line:
                continue
            head, runs = line.split(":", 1)
            try:
                x, z = [int(v) for v in head.split()]
            except ValueError:
                continue
            for run_ in runs.split(";"):
                run_ = run_.strip()
                if not run_:
                    continue
                rng, blk = run_.split(" ", 1)
                hi = int(rng.split("-")[0])
                if ground_ok(blk):
                    out[x, z] = hi
                    break
    return out


def sample_points(b):
    x0, z0, x1, z1 = b.bbox
    if b.kind == "house":
        return [tuple(c) for c in b.kw["cells"][:: max(1, len(b.kw["cells"]) // 5)]]
    if b.kind == "crane":
        mx, mz = b.kw["m"]
        return [(mx + a, mz + c) for a in (-2, 0, 2) for c in (-2, 0, 2)]
    if b.kind in ("pavilions", "pavilions2"):
        cx, cz = b.kw["c"]
        return [(cx + a, cz + c) for a in (14, 17, 20) for c in (-8, 0, 8)]
    if b.kind == "canopy":
        cx, cz = b.kw["c"]
        R = b.kw["R"]
        return [(cx + a, cz + c) for a in (-R + 1, 0, R - 1) for c in (-R + 1, 0, R - 1)]
    xs = [x0 + (x1 - x0) * k // 4 for k in range(1, 4)]
    zs = [z0 + (z1 - z0) * k // 4 for k in range(1, 4)]
    return [(x, z) for x in xs for z in zs]


def resolve_floor(b):
    """The structure's floor: the median of the graded ground under it (else the land model)."""
    if b.floor is not None:
        return b.floor
    pts = sample_points(b)
    if b.kind == "house":
        b.floor = round(statistics.median(S.ground_y(x, z) for x, z in pts))
    else:
        xs, zs = [p[0] for p in pts], [p[1] for p in pts]
        load_chunks(min(xs), min(zs), max(xs), max(zs))
        tops = column_tops(pts)
        if len(tops) >= max(1, len(pts) // 2):
            b.floor = round(statistics.median(tops.values()))
        else:
            b.floor = round(statistics.median(S.ground_y(x, z) for x, z in pts))
            print(f"{b.id}: no ground read, land model floor {b.floor}", flush=True)
    fl = floors()
    fl[b.id] = b.floor
    FLOORS.write_text(json.dumps(fl, indent=0))
    return b.floor


def blocks_of(b):
    if b.id not in _GEN:
        resolve_floor(b)
        _GEN[b.id] = gen.build(b)
    return _GEN[b.id]


def touches(b, i, j, pad=6):
    x0, z0, x1, z1 = tile_range(i, j)
    bx0, bz0, bx1, bz1 = b.bbox
    return not (bx1 + pad < x0 or bx0 - pad > x1 or bz1 + pad < z0 or bz0 - pad > z1)


def in_tile(i, j):
    x0, z0, x1, z1 = tile_range(i, j)
    out = []
    for b in buildings():
        if ONLY and b.kind not in ONLY:
            continue
        if not touches(b, i, j):
            continue
        o = blocks_of(b)
        if o is None:
            continue
        cols = {(x, z) for (x, _, z) in o.blocks} | set(o.piers) | set(o.cut) | set(o.paint) | set(o.on_ground)
        if any(x0 <= x <= x1 and z0 <= z <= z1 for (x, z) in cols):
            out.append((b, o))
    return out


_KEEP = {}


def kept_out(x, z, kind):
    """Within the lap corridor: nothing stands here."""
    k = (x, z)
    if k not in _KEEP:
        d, idx = S.nearest_lap(x, z, 64)
        _KEEP[k] = (d, idx)
    d, idx = _KEEP[k]
    if d >= 35:
        return False
    if kind == "pit" and d >= 29 and idx is not None and (S.LAP[idx]["s"] <= 640 or S.LAP[idx]["s"] >= 5960):
        return False
    return True


def box(i, j):
    x0, z0, x1, z1 = tile_range(i, j)
    xs, zs, ys = [], [], []
    for b, o in in_tile(i, j):
        for (x, y, z) in o.blocks:
            if x0 <= x <= x1 and z0 <= z <= z1:
                xs.append(x)
                zs.append(z)
                ys.append(y)
        for (x, z), (fy, _) in o.piers.items():
            if x0 <= x <= x1 and z0 <= z <= z1:
                xs.append(x)
                zs.append(z)
                ys.append(min(fy, S.ground_y(x, z)) - 12)
        for (x, z), fy in o.cut.items():
            if x0 <= x <= x1 and z0 <= z <= z1:
                ys.append(max(fy, S.ground_y(x, z)) + 6)
        for (x, z) in list(o.paint) + list(o.on_ground):
            if x0 <= x <= x1 and z0 <= z <= z1:
                xs.append(x)
                zs.append(z)
                g = S.ground_y(x, z)
                ys.extend((g - 10, g + 10))
    if not xs:
        return None
    bx0, bx1, bz0, bz1 = max(x0, min(xs) - 1), min(x1, max(xs) + 1), max(z0, min(zs) - 1), min(z1, max(zs) + 1)
    return bx0, max(-60, min(ys)), bz0, bx1, min(300, max(ys) + 2), bz1


def where(bx):
    bx0, ylo, bz0, bx1, yhi, bz1 = bx
    w, h, d = bx1 - bx0 + 1, yhi - ylo + 1, bz1 - bz0 + 1
    return (bx0 + w // 2, ylo, bz1), (w, h, d)


def suffix():
    return "_" + "_".join(sorted(ONLY)) if ONLY else ""


def name(i, j):
    return f"rwanda-buildings-{i}-{j}" + suffix().replace("_", "-")


def survey(i, j):
    bx = box(i, j)
    (X, Y, Z), (w, h, d) = where(bx)
    load_chunks(bx[0], bx[2], bx[3], bx[5])
    subprocess.run([sys.executable, "-m", "bridge", "cube", "--at", str(X), str(Y), str(Z), "--facing", "north",
                    "--size", str(w), str(h), str(d), "--name", name(i, j) + "-survey"], check=True,
                   stdout=subprocess.DEVNULL)


def survey_file(i, j):
    base = name(i, j) + "-survey"
    for cand in (base, base.replace("-", "_")):
        p = S.APP / "out" / f"{cand}.grid.json"
        if p.exists():
            return p
    hits = glob.glob(str(S.APP / "out" / f"*{base.replace('-', '?')}*.grid.json"))
    return hits[0]


def read_survey(i, j, bx):
    data = json.loads(open(survey_file(i, j), encoding="utf-8").read())
    bx0, ylo, bz0, bx1, yhi, bz1 = bx
    pal = data["palette"]
    top, world = {}, {}
    for u, layer in enumerate(data["layers"]):
        for f, row in enumerate(layer):
            for k, ch in enumerate(row):
                if ch == " ":
                    continue
                blk = pal[ch]
                x, y, z = bx0 + k, ylo + u, bz1 - f
                world[x, y, z] = blk
                if ground_ok(blk) and y > top.get((x, z), -999):
                    top[x, z] = y
    return top, world


def grid(i, j):
    bx = box(i, j)
    top, world = read_survey(i, j, bx)
    bx0, ylo, bz0, bx1, yhi, bz1 = bx
    x0, z0, x1, z1 = tile_range(i, j)
    cells = {}
    built = []
    mine = set()
    for b, o in in_tile(i, j):
        for (x, y, z) in o.blocks:
            mine.add((x, z))
    for b, o in in_tile(i, j):
        n = 0
        # ground above the floor cleared (trees, earth), first, so blocks win
        for (x, z), fy in o.cut.items():
            if not (x0 <= x <= x1 and z0 <= z <= z1) or kept_out(x, z, b.kind):
                continue
            g = top.get((x, z))
            hi = max(g if g is not None else fy, fy + 8)
            for y in range(fy + 1, yhi + 1):
                was = world.get((x, y, z), "air")
                if was == "air" or (x, y, z) in o.blocks or (x, y, z) in cells:
                    continue
                if y <= hi + 6 or any(k in was for k in ("leaves", "_log", "vine")):
                    cells[x, y, z] = "air"
        for (x, z), (fy, found) in o.piers.items():
            if not (x0 <= x <= x1 and z0 <= z <= z1) or kept_out(x, z, b.kind):
                continue
            g = top.get((x, z), S.ground_y(x, z))
            for y in range(fy - 1, max(ylo - 1, g), -1):
                cells[x, y, z] = found
        for (x, y, z), blk in o.blocks.items():
            if not (x0 <= x <= x1 and z0 <= z <= z1) or not (ylo <= y <= yhi) or kept_out(x, z, b.kind):
                continue
            cells[x, y, z] = blk
            n += 1
        for (x, z), blk in o.paint.items():
            if not (x0 <= x <= x1 and z0 <= z <= z1) or kept_out(x, z, b.kind) or (x, z) in mine:
                continue
            g = top.get((x, z))
            if g is None or world.get((x, g, z), "").startswith(("water", "glass")) or (x, g, z) in cells:
                continue
            cells[x, g, z] = blk
        for (x, z), st in o.on_ground.items():
            if not (x0 <= x <= x1 and z0 <= z <= z1) or kept_out(x, z, b.kind) or (x, z) in mine:
                continue
            g = top.get((x, z))
            if g is None or world.get((x, g, z), "").startswith(("water", "glass")):
                continue
            if not ylo <= g + len(st) < yhi:
                continue
            for k, blk in enumerate(st):
                cells[x, g + 1 + k, z] = blk
            n += 1
        if n:
            built.append((b.id, b.kind))
    w, h, d = bx1 - bx0 + 1, yhi - ylo + 1, bz1 - bz0 + 1
    from bridge.cube import CHARS, FIXED
    pal, chars = {}, {}
    spare = iter(c for c in CHARS)
    for blk in sorted(set(cells.values())):
        ch = FIXED.get(blk)
        if ch is None or ch in pal:
            ch = next(spare)
            while ch in pal or ch == " ":
                ch = next(spare)
        pal[ch] = blk
        chars[blk] = ch
    layers = []
    for u in range(h):
        y = ylo + u
        rows = []
        for f in range(d):
            z = bz1 - f
            rows.append("".join(chars.get(cells.get((bx0 + k, y, z)), " ") for k in range(w)).rstrip())
        while rows and not rows[-1]:
            rows.pop()
        layers.append(rows)
    while layers and not layers[-1]:
        layers.pop()
    (X, Y, Z), size = where(bx)
    out = HERE / f"tile_{i}_{j}{suffix()}.grid.json"
    out.write_text(json.dumps({"name": name(i, j), "origin": [X, Y, Z], "facing": "north", "size": list(size),
                               "palette": pal, "layers": layers}, ensure_ascii=False), encoding="utf-8")
    print(f"Wrote {out}: {len(cells)} cells, {len(built)} structures, size {size} at {X} {Y} {Z}", flush=True)
    for bid, kind in built:
        print(f"  {bid} {kind}")
    return out, (X, Y, Z)


def only_beacon(i, j):
    try:
        d = json.loads((S.APP / "out" / f"{name(i, j).replace('-', '_')}.compare.json").read_text())
    except (OSError, ValueError):
        return False
    return all((x["found"].split("[")[0] in ("iron_block", "beacon") or "stained_glass" in x["found"])
               and x["want"] == "air" for x in d.get("differences", []))


def mark_done(i, j):
    done = json.loads(DONE.read_text()) if DONE.exists() else []
    if [i, j] not in done:
        done.append([i, j])
    DONE.write_text(json.dumps(done))
    print(f"buildings_done: {len(done)} tiles", flush=True)


def put_tile(i, j, path, at):
    at = [str(v) for v in at]
    say = f"Rwanda: buildings tile {i},{j}"
    run("put", str(path), "--at", *at, "--facing", "north", "--say", say, "--by", NAME)
    if run("compare", str(path), "--at", *at, "--facing", "north") and not only_beacon(i, j):
        bx0, _, bz0, bx1, _, bz1 = box(i, j)
        fix = S.APP / "out" / f"{name(i, j).replace('-', '_')}.fix.grid.json"
        if not fix.exists():
            hits = glob.glob(str(S.APP / "out" / f"*{name(i, j).replace('-', '?')}*.fix.grid.json"))
            fix = hits[0] if hits else None
        if fix:
            bq("cmd", f"forceload add {bx0} {bz0} {bx1} {bz1}")
            run("put", str(fix), "--at", *at, "--facing", "north", "--say", say, "--by", NAME)
            bq("cmd", f"forceload remove {bx0} {bz0} {bx1} {bz1}")
        if run("compare", str(path), "--at", *at, "--facing", "north") and not only_beacon(i, j):
            print(f"tile {i},{j} still differs", flush=True)
            return False
    return True


def main():
    global ONLY
    ap = argparse.ArgumentParser()
    ap.add_argument("i", type=int)
    ap.add_argument("j", type=int)
    ap.add_argument("--survey", action="store_true")
    ap.add_argument("--grid", action="store_true")
    ap.add_argument("--put", action="store_true")
    ap.add_argument("--done", action="store_true")
    ap.add_argument("--only")
    a = ap.parse_args()
    if a.only:
        ONLY = set(a.only.split(","))
    if box(a.i, a.j) is None:
        print("no buildings in this tile")
        if a.done:
            mark_done(a.i, a.j)
        return
    if a.survey:
        survey(a.i, a.j)
    if a.grid:
        path, at = grid(a.i, a.j)
        if a.put and put_tile(a.i, a.j, path, at) and a.done:
            mark_done(a.i, a.j)


if __name__ == "__main__":
    main()
