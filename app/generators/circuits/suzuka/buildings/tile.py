"""Suzuka buildings, one tile at a time (zonex; after keralis's Spa code).

    python3 -m builds.suzuka.buildings.tile I J [--survey] [--grid] [--put] [--compare] [--done]

Run from app/. --survey reads the tile's building box with `bridge cube`;
--grid writes builds/suzuka/buildings/tile_I_J.grid.json from the plan and that
survey (foundations down to the ground, ground cut away above the roofs,
nothing on the racing surfaces); --put places it; --compare checks it;
--done adds [I, J] to builds/suzuka/buildings_done.json.
"""
import argparse
import json
import subprocess
import sys
from pathlib import Path

from . import gen
from . import plan as P

HERE = Path(__file__).resolve().parent
DONE = HERE.parent / "buildings_done.json"
SKIP = set()
NOT_GROUND = ("air", "leaves", "_log", "_wood", "short_grass", "tall_grass", "fern", "flower", "sapling",
              "bush", "vine", "snow", "leaf_litter", "dandelion", "poppy", "tulip", "orchid", "allium",
              "bluet", "oxeye", "cornflower", "lily", "berry", "petals", "carpet", "torch", "lantern",
              "water", "kelp", "seagrass", "mushroom", "dripleaf", "azalea", "moss_carpet", "rose",
              "peony", "lilac", "sunflower", "eyeblossom", "cactus", "sugar_cane", "bamboo", "hanging_roots",
              "glow_lichen", "cobweb")

_ALL = None
_KEEP = None
FOOT = set()


def buildings():
    global _ALL
    if _ALL is None:
        _ALL = [b for b in P.load() if b.kind not in SKIP]
    return _ALL


def keepout():
    global _KEEP
    if _KEEP is None:  # the map's footprints win over the estimate; rage's plan wins over both
        foot = set().union(*(b.cells for b in buildings() if b.kind not in ("wheel", "monorail")))
        FOOT.update(foot)
        # the map's grandstands are this zone even where rage's photo reading put run-off under
        # their seats; those tiles wait for rage's put (see loop.py), so neither erases the other
        stands = set().union(*(b.cells for b in buildings() if b.kind == "stand"))
        _KEEP = (P.keepout() - foot) | (set(P.rage_surface()) - stands)
    return _KEEP


_GEN = {}


def blocks_of(b):
    if b.id not in _GEN:
        _GEN[b.id] = gen.build(b)
    return _GEN[b.id]


def tile_range(i, j):
    x0 = P.TX0 + P.TILE * i
    z0 = P.TZ0 + P.TILE * j
    return x0, z0, min(x0 + P.TILE - 1, P.BOX[2]), min(z0 + P.TILE - 1, P.BOX[3])


ONLY = None  # a set of kinds, to put one pass of a tile
FURNITURE_ONLY = False  # the street-life pass alone


def in_tile(i, j):
    x0, z0, x1, z1 = tile_range(i, j)
    out = []
    for b in buildings():
        if ONLY and b.kind not in ONLY:
            continue
        bx0, bz0, bx1, bz1 = b.bbox
        if bx1 + 6 < x0 or bx0 - 6 > x1 or bz1 + 6 < z0 or bz0 - 6 > z1:
            continue
        o = blocks_of(b)
        if o is None:
            continue
        if any(x0 <= x <= x1 and z0 <= z <= z1 for (x, _, z) in o.blocks):
            out.append((b, o))
    return out


def box(i, j):
    """The cube for the tile: the buildings' columns in the tile, floor-14 to roof+2
    (or the ground, where it stands above the roof)."""
    x0, z0, x1, z1 = tile_range(i, j)
    xs, zs, ys = [], [], []
    for b, o in in_tile(i, j):
        for (x, y, z) in o.blocks:
            if x0 <= x <= x1 and z0 <= z <= z1:
                xs.append(x)
                zs.append(z)
                ys.append(y)
        for (x, z), (fy, _) in o.cols.items():
            if x0 <= x <= x1 and z0 <= z <= z1:
                ys.append(fy - 14)
                ys.append(P.ground_y(x, z) + 4)
        for (x, z), stack in getattr(o, "on_ground", {}).items():
            if x0 <= x <= x1 and z0 <= z <= z1:
                xs.append(x)
                zs.append(z)
                ys.append(P.ground_y(x, z) - 6)
                ys.append(P.ground_y(x, z) + len(stack) + 6)
    if not xs:
        return None
    bx0, bx1, bz0, bz1 = max(x0, min(xs) - 1), min(x1, max(xs) + 1), max(z0, min(zs) - 1), min(z1, max(zs) + 1)
    ylo, yhi = max(-60, min(ys)), min(318, max(ys) + 2)
    return bx0, ylo, bz0, bx1, yhi, bz1


def where(bx):
    bx0, ylo, bz0, bx1, yhi, bz1 = bx
    w, h, d = bx1 - bx0 + 1, yhi - ylo + 1, bz1 - bz0 + 1
    return (bx0 + w // 2, ylo, bz1), (w, h, d)


def suffix():
    return ("_" + "_".join(sorted(ONLY)) if ONLY else "") + ("_life" if FURNITURE_ONLY else "")


def name(i, j):
    return f"suzuka-buildings-{i}-{j}" + suffix().replace("_", "-")


def load_chunks(bx):
    """README: forceload the box, wait until it is loaded, release it, flush to disk."""
    import time
    bx0, ylo, bz0, bx1, yhi, bz1 = bx
    subprocess.run([sys.executable, "-m", "bridge", "cmd", f"forceload add {bx0} {bz0} {bx1} {bz1}"],
                   capture_output=True, text=True)
    probes = [(bx0, bz0), (bx1, bz0), (bx0, bz1), (bx1, bz1), ((bx0 + bx1) // 2, (bz0 + bz1) // 2)]
    for _ in range(60):
        ok = True
        for x, z in probes:
            r = subprocess.run([sys.executable, "-m", "bridge", "cmd", f"execute if loaded {x} 100 {z}"],
                               capture_output=True, text=True)
            if "passed" not in (r.stdout + r.stderr).lower():
                ok = False
                break
        if ok:
            break
        time.sleep(2)
    subprocess.run([sys.executable, "-m", "bridge", "cmd", f"forceload remove {bx0} {bz0} {bx1} {bz1}"],
                   capture_output=True, text=True)
    subprocess.run([sys.executable, "-m", "bridge", "cmd", "save-all flush"], capture_output=True, text=True)


def survey(i, j):
    bx = box(i, j)
    (X, Y, Z), (w, h, d) = where(bx)
    load_chunks(bx)
    subprocess.run([sys.executable, "-m", "bridge", "cube", "--at", str(X), str(Y), str(Z), "--facing", "north",
                    "--size", str(w), str(h), str(d), "--name", name(i, j) + "-survey"], check=True)


def ground_ok(block):
    return not any(k in block for k in NOT_GROUND)


def read_survey(i, j, bx):
    data = json.loads((P.APP / "out" / f"suzuka_buildings_{i}_{j}{suffix()}_survey.grid.json").read_text(encoding="utf-8"))
    bx0, ylo, bz0, bx1, yhi, bz1 = bx
    pal = data["palette"]
    top = {}
    world = {}
    for u, layer in enumerate(data["layers"]):
        for f, row in enumerate(layer):
            for i_, ch in enumerate(row):
                if ch == " ":
                    continue
                blk = pal[ch]
                x, y, z = bx0 + i_, ylo + u, bz1 - f
                world[x, y, z] = blk
                if ground_ok(blk):
                    if y > top.get((x, z), -999):
                        top[x, z] = y
    return top, world


def grid(i, j):
    bx = box(i, j)
    top, world = read_survey(i, j, bx)
    bx0, ylo, bz0, bx1, yhi, bz1 = bx
    x0, z0, x1, z1 = tile_range(i, j)
    keep = keepout()
    cells = {}
    built = []
    for b, o in in_tile(i, j):
        extra = getattr(o, "extra", {})
        n = 0
        colmax = {}
        for (x, y, z), blk in ([] if FURNITURE_ONLY else o.blocks.items()):
            if not (x0 <= x <= x1 and z0 <= z <= z1) or not (ylo <= y <= yhi):
                continue
            if (x, z) in keep and not ((x, z) in extra and y >= extra[x, z] - 1):
                continue
            cells[x, y, z] = blk
            colmax[x, z] = max(colmax.get((x, z), -999), y)
            n += 1
        for (x, z), (fy, found) in ([] if FURNITURE_ONLY else o.cols.items()):
            if not (x0 <= x <= x1 and z0 <= z <= z1) or (x, z) in keep:
                continue
            g = top.get((x, z))
            if g is None:
                g = P.ground_y(x, z)
            # foundation: the column under the floor down to the ground
            for y in range(fy - 1, max(ylo - 1, g), -1):
                cells[x, y, z] = found
            # ground above the building is cut away
            for y in range(colmax.get((x, z), fy) + 1, min(yhi, g) + 1):
                cells[x, y, z] = "air"
        for (x, z), stack in getattr(o, "on_ground", {}).items():  # street furniture on the real ground
            if not (x0 <= x <= x1 and z0 <= z <= z1) or (x, z) in keep or (x, z) in FOOT:
                continue
            g = top.get((x, z))
            if g is None or world.get((x, g, z), "").startswith(("water", "glass")):
                continue
            if not ylo <= g + len(stack) < yhi:
                continue
            for k, blk in enumerate(stack):
                cells[x, g + 1 + k, z] = blk
            n += 1
        if n:
            built.append((b.id, b.kind, b.name))
    w, h, d = bx1 - bx0 + 1, yhi - ylo + 1, bz1 - bz0 + 1
    pal = {}
    chars = {}
    import itertools
    from bridge.cube import CHARS, FIXED
    spare = iter(c for c in CHARS)
    for blk in sorted(set(cells.values())):
        ch = FIXED.get(blk)
        if ch is None or ch in pal:
            ch = next(spare)
        pal[ch] = blk
        chars[blk] = ch
    layers = []
    for u in range(h):
        y = ylo + u
        rows = []
        for f in range(d):
            z = bz1 - f
            row = "".join(chars.get(cells.get((bx0 + k, y, z)), " ") for k in range(w)).rstrip()
            rows.append(row)
        while rows and not rows[-1]:
            rows.pop()
        layers.append(rows)
    while layers and not layers[-1]:
        layers.pop()
    (X, Y, Z), size = where(bx)
    out = HERE / f"tile_{i}_{j}{suffix()}.grid.json"
    out.write_text(json.dumps({"name": name(i, j), "origin": [X, Y, Z], "facing": "north", "size": list(size),
                               "palette": pal, "layers": layers}, ensure_ascii=False), encoding="utf-8")
    print(f"Wrote {out}: {len(cells)} cells, {len(built)} buildings, size {size} at {X} {Y} {Z}")
    for bid, kind, nm in built:
        print(f"  {bid} {kind} {nm}")
    return out, (X, Y, Z)


def run(*args):
    print("$", " ".join(args), flush=True)
    return subprocess.run([sys.executable, "-m", "bridge", *args]).returncode


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("i", type=int)
    ap.add_argument("j", type=int)
    ap.add_argument("--survey", action="store_true")
    ap.add_argument("--grid", action="store_true")
    ap.add_argument("--put", action="store_true")
    ap.add_argument("--compare", action="store_true")
    ap.add_argument("--done", action="store_true")
    ap.add_argument("--only", help="comma-separated kinds: a pass of just those (e.g. team)")
    ap.add_argument("--life", action="store_true", help="the street-life pass alone (furniture on the ground)")
    a = ap.parse_args()
    i, j = a.i, a.j
    global ONLY, FURNITURE_ONLY
    FURNITURE_ONLY = a.life
    if a.only:
        ONLY = set(a.only.split(","))
    if box(i, j) is None:
        print(f"tile {i},{j}: no buildings")
        if a.done:
            mark_done(i, j)
        return
    if a.survey:
        survey(i, j)
    path = HERE / f"tile_{i}_{j}{suffix()}.grid.json"
    if a.grid:
        path, _ = grid(i, j)
    g = json.loads(path.read_text(encoding="utf-8")) if path.exists() else None
    at = [str(v) for v in g["origin"]] if g else []
    if a.put:
        rc = run("put", str(path), "--at", *at, "--facing", "north", "--say", f"Suzuka: buildings tile {i},{j}",
                 "--by", "zonex")
        if rc:
            print("put returned", rc)
    if a.compare:
        rc = run("compare", str(path), "--at", *at, "--facing", "north")
        if rc and a.done:  # put what differs again, with the chunks held loaded
            bx0, _, bz0, bx1, _, bz1 = box(i, j)
            fix = P.APP / "out" / f"suzuka_buildings_{i}_{j}{suffix()}.fix.grid.json"
            for x in range(bx0, bx1 + 1, 64):
                for z in range(bz0, bz1 + 1, 64):
                    run("cmd", f"forceload add {x} {z} {min(x + 63, bx1)} {min(z + 63, bz1)}")
            run("put", str(fix), "--at", *at, "--facing", "north", "--say", f"Suzuka: buildings tile {i},{j}",
                "--by", "zonex")
            run("cmd", f"forceload remove {bx0} {bz0} {bx1} {bz1}")
            rc = run("compare", str(path), "--at", *at, "--facing", "north")
            if rc:
                print(f"tile {i},{j} still differs: not marked done")
                return
    if a.done:
        mark_done(i, j)


def mark_done(i, j):
    done = json.loads(DONE.read_text()) if DONE.exists() else []
    if [i, j] not in done:
        done.append([i, j])
    DONE.write_text(json.dumps(done))
    print(f"buildings_done: {done}")


if __name__ == "__main__":
    main()
