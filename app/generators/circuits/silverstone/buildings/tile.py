"""Silverstone buildings, one tile at a time (zonex; machinery after Monaco's and Suzuka's).

    python3 -m builds.silverstone.buildings.tile I J [--grid] [--put] [--done] [--only KINDS]

Run from app/ with PYTHONPATH=. (and BRIDGE_OFFLINE=1 in the offline build window).
--grid surveys the tile's building columns with `bridge cube` and writes
builds/silverstone/buildings/tile_I_J.grid.json: every building whose blocks fall in
the tile, moved whole by the difference between its pad and the ground synn0 laid
(read once per building with `bridge column` and kept in deltas.json, so a building
cut by a tile seam stays one piece), foundations down to the ground, ground cut away
above, nothing on the keep-out; --put places it, compares, puts what differs and
compares again (chunks held loaded throughout); --done marks it in buildings_done.json.
"""
import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

from . import gen
from . import plan as P

HERE = Path(__file__).resolve().parent
DONE = HERE.parent / "buildings_done.json"
GROUND = HERE.parent / "ground_done.json"
DELTAS = HERE / "deltas.json"
BY = "zonex-silverstone"
NOT_GROUND = ("air", "leaves", "_log", "_wood", "short_grass", "tall_grass", "fern", "flower", "sapling",
              "bush", "vine", "snow", "leaf_litter", "dandelion", "poppy", "tulip", "orchid", "allium",
              "bluet", "oxeye", "cornflower", "lily", "berry", "petals", "carpet", "torch", "lantern",
              "water", "kelp", "seagrass", "mushroom", "dripleaf", "azalea", "rose", "peony", "lilac",
              "sunflower", "eyeblossom", "wheat", "carrots", "potatoes", "beetroots", "hay_block", "bamboo",
              "sugar_cane", "glow_lichen", "cobweb", "iron_block", "beacon", "stained_glass", "pumpkin",
              "melon", "fence", "wall", "button", "pressure_plate", "rail", "sign", "banner", "slab",
              "stairs", "trapdoor", "door", "pane", "bars", "chain", "candle", "pot")
ONLY = None

_ALL = []
_GEN = {}
_FOOT = set()


def buildings():
    if not _ALL:
        bands = P.keepout_bands()
        for b in P.load():
            if b.kind != "bridge":  # trimmed to the keep-out first, so walls stand on the new edge
                cut = b.cells - bands
                if len(cut) < 4:
                    continue
                if len(cut) < len(b.cells):
                    b.cells = cut
                    xs = [c[0] for c in cut]
                    zs = [c[1] for c in cut]
                    b.bbox = (min(xs), min(zs), max(xs), max(zs))
                    for p in b.parts:  # the wing-tip roof plate may stand over the pit lane (18 m up)
                        if p.tags.get("building:part") != "roof":
                            p.cells = p.cells - bands
                _FOOT.update(b.cells)
            _ALL.append(b)
    return [b for b in _ALL if ONLY is None or b.kind in ONLY]


def keep():
    """The keep-out: the bands round the lap, pit lane and other racing surfaces, and
    rage's planned surface where no building stands."""
    buildings()
    return P.keepout_bands() | (set(P.rage_surface()) - _FOOT)


def blocks_of(b):
    if b.key not in _GEN:
        _GEN[b.key] = gen.build(b)
    return _GEN[b.key]


def tile_range(i, j):
    x0 = P.TX0 + P.TILE * i
    z0 = P.TZ0 + P.TILE * j
    return x0, z0, min(x0 + P.TILE - 1, P.BOX[2]), min(z0 + P.TILE - 1, P.BOX[3])


def in_tile(i, j):
    x0, z0, x1, z1 = tile_range(i, j)
    out = []
    for b in buildings():
        bx0, bz0, bx1, bz1 = b.bbox
        if bx1 + 6 < x0 or bx0 - 6 > x1 or bz1 + 6 < z0 or bz0 - 6 > z1:
            continue
        o = blocks_of(b)
        if o is None:
            continue
        if any(x0 <= x <= x1 and z0 <= z <= z1 for (x, _, z) in o.blocks) or \
                any(x0 <= x <= x1 and z0 <= z <= z1 for (x, z) in o.on_ground):
            out.append((b, o))
    return out


def has_buildings(i, j):
    return bool(in_tile(i, j))


def name(i, j):
    return f"silverstone-buildings-{i}-{j}" + ("-" + "-".join(sorted(ONLY)) if ONLY else "")


def stem(i, j):
    return name(i, j).replace("-", "_")


def bridge(*args, quiet=True):
    import os
    env = dict(os.environ, PYTHONPATH=str(P.APP))
    r = subprocess.run([sys.executable, "-m", "bridge", *args], capture_output=True, text=True, cwd=P.APP.parent, env=env)
    if not quiet:
        print("$", " ".join(args[:2]), flush=True)
        for line in (r.stdout + r.stderr).strip().splitlines()[-3:]:
            print("   ", line[:300], flush=True)
    return r


def forceload(x0, z0, x1, z1, on=True):
    bridge("cmd", f"forceload {'add' if on else 'remove'} {x0} {z0} {x1} {z1}")


def ground_ok(block):
    return not any(k in block for k in NOT_GROUND)


# -- deltas: each building's pad against the ground synn0 laid --------------------------------

def deltas():
    try:
        return json.loads(DELTAS.read_text())
    except (OSError, ValueError):
        return {}


def save_delta(key, v):
    d = deltas()
    d[key] = v
    DELTAS.write_text(json.dumps(d))


def kstr(b):
    return f"w{b.id}"


def ground_done():
    try:
        return {tuple(t) for t in json.loads(GROUND.read_text())}
    except (OSError, ValueError):
        return set()


def column_tops(cols):
    """The top ground block of each column, read from the world (`bridge column`)."""
    out = {}
    for k in range(0, len(cols), 40):
        part = cols[k:k + 40]
        args = [str(v) for c in part for v in c]
        r = bridge("column", "--top", "200", "--bottom", "40", *args)
        for line in r.stdout.splitlines():
            m = re.match(r"(-?\d+) (-?\d+): (.*)", line)
            if not m:
                continue
            x, z = int(m[1]), int(m[2])
            for run in m[3].split("; "):
                ys, blk = run.split(" ", 1)
                if ground_ok(blk):
                    out[x, z] = int(ys.split("-")[0])
                    break
    return out


def delta_of(b, o):
    """The building's shift (None: wait, its ground is not laid yet)."""
    if o.no_delta:
        return 0
    k = kstr(b)
    d = deltas()
    if k in d:
        return d[k]
    cells = sorted(b.cells)
    sample = cells[:: max(1, len(cells) // 24)]
    done = ground_done()
    if not all(P.tile_of(*c) in done for c in sample):
        return None
    tops = column_tops(sample)
    diffs = [tops[c] - b.pad for c in sample if c in tops]
    if len(diffs) < max(3, len(sample) // 3):
        return None
    dl = median(diffs)
    if abs(dl) <= 1:
        dl = 0
    save_delta(k, dl)
    return dl


def median(v):
    s = sorted(v)
    return s[len(s) // 2]


# -- the grid ------------------------------------------------------------------------------

def survey_box(i, j, items):
    x0, z0, x1, z1 = tile_range(i, j)
    xs, zs, ys = [], [], []
    for b, o, dl in items:
        for (x, z), (fy, _) in o.cols.items():
            if x0 <= x <= x1 and z0 <= z <= z1:
                xs.append(x)
                zs.append(z)
                ys.append(fy + dl)
        for (x, z) in o.on_ground:
            if x0 <= x <= x1 and z0 <= z <= z1:
                xs.append(x)
                zs.append(z)
                ys.append(P.ground_y(x, z))
    if not xs:
        return None
    return (max(x0, min(xs) - 1), max(-60, min(ys) - 14), max(z0, min(zs) - 1),
            min(x1, max(xs) + 1), min(318, max(ys) + 8), min(z1, max(zs) + 1))


def survey(i, j, sb):
    bx0, ylo, bz0, bx1, yhi, bz1 = sb
    w, h, d = bx1 - bx0 + 1, yhi - ylo + 1, bz1 - bz0 + 1
    r = bridge("cube", "--at", str(bx0 + w // 2), str(ylo), str(bz1), "--facing", "north",
               "--size", str(w), str(h), str(d), "--name", name(i, j) + "-survey")
    if r.returncode:
        raise RuntimeError("cube failed: " + (r.stdout + r.stderr)[-300:])
    data = json.loads((P.APP / "out" / f"{stem(i, j)}_survey.grid.json").read_text(encoding="utf-8"))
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
    """Write the tile's grid. Returns (path, origin), (None, None) when nothing is to be
    placed, or ("wait", None) when a building's ground is not laid yet."""
    x0, z0, x1, z1 = tile_range(i, j)
    items = []
    for b, o in in_tile(i, j):
        dl = delta_of(b, o)
        if dl is None:
            print(f"tile {i},{j}: {b.kind} {b.id} waits for its ground", flush=True)
            return "wait", None
        items.append((b, o, dl))
    sb = survey_box(i, j, items)
    if sb is None:
        return None, None
    top, world = survey(i, j, sb)
    ylo, yhi = sb[1], sb[4]
    ko = keep()
    cells = {}
    built = []
    for b, o, dl in items:
        n = 0
        colmax = {}
        for (x, y, z), blk in o.blocks.items():
            if not (x0 <= x <= x1 and z0 <= z <= z1):
                continue
            if (x, z) in ko and not ((x, z) in o.extra and y >= o.extra[x, z]):
                continue
            yy = y + dl
            if yy > P.TOP_Y or yy < -60:
                continue
            cells[x, yy, z] = blk
            colmax[x, z] = max(colmax.get((x, z), -999), yy)
            n += 1
        for (x, z), (fy, found) in o.cols.items():
            if not (x0 <= x <= x1 and z0 <= z <= z1) or (x, z) in ko:
                continue
            g = top.get((x, z), ylo)
            for y in range(fy + dl - 1, g, -1):  # foundation down to the ground
                cells[x, y, z] = found
            for y in range(colmax.get((x, z), fy + dl) + 1, g + 1):  # ground above the building cut away
                if y <= yhi:
                    cells[x, y, z] = "air"
        for (x, z), stack in o.on_ground.items():  # small things beside the big ones, on the ground
            if not (x0 <= x <= x1 and z0 <= z <= z1) or (x, z) in ko or (x, z) in _FOOT:
                continue
            g = top.get((x, z))
            if g is None or world.get((x, g, z), "").startswith(("water", "glass", "dirt_path")):
                continue
            if g + len(stack) >= 318:
                continue
            for k, blk in enumerate(stack):
                cells[x, g + 1 + k, z] = blk
            n += 1
        if n:
            built.append((b.id, b.kind, b.name))
    if not cells:
        return None, None
    xs = [c[0] for c in cells]
    ys = [c[1] for c in cells]
    zs = [c[2] for c in cells]
    bx0, bx1, ylo, yhi, bz0, bz1 = min(xs), max(xs), min(ys), max(ys), min(zs), max(zs)
    w, h, d = bx1 - bx0 + 1, yhi - ylo + 1, bz1 - bz0 + 1
    from bridge.cube import CHARS, FIXED
    pal, chars = {}, {}
    spare = iter(CHARS)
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
        rws = []
        for f in range(d):
            z = bz1 - f
            rws.append("".join(chars.get(cells.get((bx0 + q, y, z)), " ") for q in range(w)).rstrip())
        while rws and not rws[-1]:
            rws.pop()
        layers.append(rws)
    while layers and not layers[-1]:
        layers.pop()
    X, Y, Z = bx0 + w // 2, ylo, bz1
    out = HERE / f"tile_{i}_{j}{'_' + '_'.join(sorted(ONLY)) if ONLY else ''}.grid.json"
    out.write_text(json.dumps({"name": name(i, j), "origin": [X, Y, Z], "facing": "north", "size": [w, h, d],
                               "palette": pal, "layers": layers}, ensure_ascii=False), encoding="utf-8")
    print(f"Wrote {out.name}: {len(cells)} cells, {len(built)} buildings, {w}x{h}x{d} at {X} {Y} {Z}", flush=True)
    for bid, kind, nm in built:
        if nm or kind not in ("modern", "shed", "house", "factory"):
            print(f"  {bid} {kind} {nm}", flush=True)
    return out, (X, Y, Z)


def place(i, j, path, at):
    """Put, compare, put what differs, compare again; the chunks held loaded throughout.
    Returns True when the last compare is clean."""
    x0, z0, x1, z1 = tile_range(i, j)
    at = [str(v) for v in at]
    say = f"Silverstone: buildings tile {i},{j}" + (f" ({', '.join(sorted(ONLY))})" if ONLY else "")
    forceload(x0, z0, x1, z1)
    try:
        bridge("put", str(path), "--at", *at, "--facing", "north", "--say", say, "--by", BY, quiet=False)
        r = bridge("compare", str(path), "--at", *at, "--facing", "north", quiet=False)
        if r.returncode:
            fix = P.APP / "out" / f"{stem(i, j)}.fix.grid.json"
            if fix.exists():
                bridge("put", str(fix), "--at", *at, "--facing", "north", "--say", say, "--by", BY, quiet=False)
            r = bridge("compare", str(path), "--at", *at, "--facing", "north", quiet=False)
    finally:
        forceload(x0, z0, x1, z1, on=False)
        bridge("cmd", "save-all flush")
    return r.returncode == 0


def mark_done(i, j):
    done = json.loads(DONE.read_text()) if DONE.exists() else []
    if [i, j] not in done:
        done.append([i, j])
    DONE.write_text(json.dumps(done))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("i", type=int)
    ap.add_argument("j", type=int)
    ap.add_argument("--grid", action="store_true")
    ap.add_argument("--put", action="store_true")
    ap.add_argument("--done", action="store_true")
    ap.add_argument("--only")
    a = ap.parse_args()
    global ONLY
    if a.only:
        ONLY = set(a.only.split(","))
    path, at = None, None
    if a.grid:
        path, at = grid(a.i, a.j)
        if path == "wait":
            print("waiting for the ground")
            return
    else:
        f = HERE / f"tile_{a.i}_{a.j}{'_' + '_'.join(sorted(ONLY)) if ONLY else ''}.grid.json"
        if f.exists():
            path, at = f, json.loads(f.read_text(encoding="utf-8"))["origin"]
    clean = True
    if a.put and path:
        clean = place(a.i, a.j, path, at)
        print("compare:", "clean" if clean else "differs")
    if a.done and clean:
        mark_done(a.i, a.j)


if __name__ == "__main__":
    main()
