"""Marina Bay buildings, one tile at a time (keralis; after Monaco's tile.py).

    python3 -m builds.marina_bay.buildings.tile I J [--survey] [--grid] [--put] [--done]

Run from app/. --survey reads the tile's ground with `bridge cube` (after the
README's forceload procedure); --grid writes tile_I_J.grid.json: every mass
whose blocks fall in the tile, set on the ground synn0 built (each building's
ground is read once, from the first tile that shows enough of it, and kept in
grounds.json so a building across tiles stays level), foundations down to that
ground or the sea bed, nothing on the lap; --put places it with the chunks held
loaded, compares it and puts what differs; --done adds [I, J] to the done list.
"""
import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

from . import gen
from . import landmarks as L
from . import plan as P

HERE = Path(__file__).resolve().parent
DONE = HERE.parent / "buildings_done.json"
GROUNDS = HERE / "grounds.json"
CUTS = HERE / "cut.json"
YLO, YHI = 50, 90  # the survey's height band: flat reclaimed ground at y 62 to 75
NOT_GROUND = ("air", "leaves", "_log", "_wood", "grass", "fern", "flower", "sapling", "bush", "vine", "snow",
              "leaf_litter", "dandelion", "poppy", "tulip", "orchid", "allium", "bluet", "oxeye", "cornflower",
              "lily", "berry", "petals", "carpet", "torch", "lantern", "kelp", "seagrass", "mushroom", "dripleaf",
              "azalea", "rose", "peony", "lilac", "sunflower", "eyeblossom", "cactus", "sugar_cane", "bamboo",
              "glow_lichen", "beacon", "iron_block", "stained_glass", "bars", "wall", "fence", "chain", "rod",
              "button", "sign", "banner", "slab", "pane", "trapdoor", "door")

_ALL = []
RACE = ("stand", "pits", "unit")
OVER = ("viaduct", "pits", "ouelink")  # may pass over the lap or the pit lane, high enough to ride under


def buildings():
    if not _ALL:
        bs = P.load()
        for b in bs:
            gen.ALL_FOOT |= b.cells
        extra = L.load()
        for b in extra:
            if b.kind in ("stand", "unit", "supertree"):
                gen.ALL_FOOT |= b.cells
        _ALL.extend(bs + extra)
        for b in _ALL:
            b.gkey = "mbs" if b.kind in ("mbs", "skypark") else "flyer" if b.kind in ("flyer", "flyer_base") \
                else "grove" if b.kind in ("supertree", "skyway") \
                else f"{b.kind[0]}{b.id}" if b.kind in ("viaduct", "ouelink") else f"{b.parent['kind'][0]}{b.parent['id']}"
    return _ALL


_GEN = {}


def blocks_of(b, g):
    k = (b.key, b.kind, g)
    if k not in _GEN:
        if b.kind in L.BUILD:
            o = L.BUILD[b.kind](b, g)
        else:
            o = gen.build(b, g)
            if o is not None and b.kind in L.EXTRA:
                L.EXTRA[b.kind](b, o)
        if o is not None and o.cut:
            note_cut(b, o, g)
        _GEN[k] = o
    return _GEN[k]


def note_cut(b, o, g):
    try:
        cuts = json.loads(CUTS.read_text())
    except (OSError, ValueError):
        cuts = {}
    k = f"{b.key[0]}/{b.key[1]}"
    if k not in cuts:
        cuts[k] = {"name": b.name, "real_height_m": b.hi, "real_top_y": o.cut, "roof_y": P.TOP_Y - 1,
                   "parapet_y": P.TOP_Y, "ground_y": g}
        CUTS.write_text(json.dumps(cuts, indent=1, ensure_ascii=False))


def tile_range(i, j):
    x0 = P.TX0 + P.TILE * i
    z0 = P.TZ0 + P.TILE * j
    return x0, z0, min(x0 + P.TILE - 1, P.BOX[2]), min(z0 + P.TILE - 1, P.BOX[3])


def near_tile(i, j, m=16):
    x0, z0, x1, z1 = tile_range(i, j)
    out = []
    for b in buildings():
        bx0, bz0, bx1, bz1 = b.bbox
        mm = 90 if b.kind == "flyer" else m
        if bx1 + mm < x0 or bx0 - mm > x1 or bz1 + mm < z0 or bz0 - mm > z1:
            continue
        out.append(b)
    return out


def grounds():
    try:
        return json.loads(GROUNDS.read_text())
    except (OSError, ValueError):
        return {}


def save_ground(key, v):
    d = grounds()
    d[key] = v
    GROUNDS.write_text(json.dumps(d))


def survey_box(i, j):
    x0, z0, x1, z1 = tile_range(i, j)
    xs, zs = [], []
    for b in near_tile(i, j):
        for (x, z) in b.cells:
            if x0 - 2 <= x <= x1 + 2 and z0 - 2 <= z <= z1 + 2:
                xs.append(x)
                zs.append(z)
    if not xs:
        return x0, YLO, z0, x1, YHI, z1  # a tile with only overhangs: survey it whole
    return max(x0, min(xs) - 2), YLO, max(z0, min(zs) - 2), min(x1, max(xs) + 2), YHI, min(z1, max(zs) + 2)


def name(i, j):
    return f"marina-bay-buildings-{i}-{j}"


def cmd(c):
    return subprocess.run([sys.executable, "-m", "bridge", "cmd", c], capture_output=True, text=True)


def forceload(bx, on=True):
    bx0, bz0, bx1, bz1 = bx
    for x in range(bx0, bx1 + 1, 128):
        for z in range(bz0, bz1 + 1, 128):
            cmd(f"forceload {'add' if on else 'remove'} {x} {z} {min(x + 127, bx1)} {min(z + 127, bz1)}")


def load_chunks(bx0, bz0, bx1, bz1, keep=False):
    """README: forceload add, wait until loaded, forceload remove, save-all flush."""
    forceload((bx0, bz0, bx1, bz1))
    probes = [(bx0, bz0), (bx1, bz0), (bx0, bz1), (bx1, bz1), ((bx0 + bx1) // 2, (bz0 + bz1) // 2)]
    for _ in range(60):
        if all("passed" in (lambda r: (r.stdout + r.stderr).lower())(cmd(f"execute if loaded {x} 100 {z}"))
               for x, z in probes):
            break
        time.sleep(2)
    if not keep:
        forceload((bx0, bz0, bx1, bz1), on=False)
    cmd("save-all flush")


def survey(i, j):
    bx0, ylo, bz0, bx1, yhi, bz1 = survey_box(i, j)
    load_chunks(bx0, bz0, bx1, bz1)
    w, h, d = bx1 - bx0 + 1, yhi - ylo + 1, bz1 - bz0 + 1
    subprocess.run([sys.executable, "-m", "bridge", "cube", "--at", str(bx0 + w // 2), str(ylo), str(bz1),
                    "--facing", "north", "--size", str(w), str(h), str(d), "--name", name(i, j) + "-survey"],
                   check=True, capture_output=True)


def ground_ok(block):
    return not any(k in block for k in NOT_GROUND) and not block.startswith("water")


def read_survey(i, j):
    bx0, ylo, bz0, bx1, yhi, bz1 = survey_box(i, j)
    data = json.loads((P.APP / "out" / f"{name(i, j).replace('-', '_')}_survey.grid.json").read_text(encoding="utf-8"))
    pal = data["palette"]
    top, water = {}, set()
    for u, layer in enumerate(data["layers"]):
        y = ylo + u
        for f, row in enumerate(layer):
            z = bz1 - f
            for k, ch in enumerate(row):
                if ch == " ":
                    continue
                blk = pal[ch]
                x = bx0 + k
                if blk.startswith("water") or "seagrass" in blk or "kelp" in blk:
                    if y >= top.get((x, z), -999):
                        water.add((x, z))
                elif ground_ok(blk) and y > top.get((x, z), -999):
                    top[x, z] = y
                    water.discard((x, z))
    return top, water


def ground_of(b, top, water, gd):
    """The building's ground block y: kept once known; else the median of synn0's ground
    under it in this tile (enough of it), else the README's first guess (not kept)."""
    if b.gkey in gd:
        return gd[b.gkey]
    vals = sorted(top[c] for c in b.cells if c in top and c not in water)
    if len(vals) >= max(3, min(40, len(b.cells) // 10)):
        g = vals[len(vals) // 2]
        save_ground(b.gkey, g)
        gd[b.gkey] = g
        return g
    if vals:
        return vals[len(vals) // 2]
    return P.FRAME.y(P.GROUND_M)


def grid(i, j):
    top, water = read_survey(i, j)
    x0, z0, x1, z1 = tile_range(i, j)
    gd = grounds()
    keep_all, tight = P.keepout(), P.tight_keepout()
    cells = {}
    built = []
    # the SkyPark's ground is the towers' ground: decide the group first
    order = sorted(near_tile(i, j), key=lambda b: (b.kind == "skypark", b.lo, b.hi))
    for b in order:
        g = ground_of(b, top, water, gd)
        o = blocks_of(b, g)
        if o is None:
            continue
        keep = tight if b.kind in RACE else keep_all
        n = 0
        for (x, y, z), blk in o.blocks.items():
            if not (x0 <= x <= x1 and z0 <= z <= z1):
                continue
            if (x, z) in keep and not (b.kind in OVER and y >= o.hy.get((x, z), (g, 0))[0] + 5):
                continue  # nothing on the lap; decks and canopies only with 4+ blocks of air under them
            if y > P.TOP_Y or y < -60:
                continue
            if blk == "water" and b.kind != "skypark":
                continue
            if b.kind == "viaduct" and (x, z) in water and (x, z) in getattr(o, "piers", ()):
                continue  # nothing changes in the water: no piers there
            cells[x, y, z] = blk
            n += 1
        for (x, z), (base, found) in o.cols.items():  # foundations down to the ground or the sea bed
            if not (x0 <= x <= x1 and z0 <= z <= z1) or (x, z) in keep:
                continue
            if b.kind == "viaduct" and (x, z) in water:
                continue
            t = top.get((x, z))
            if t is None:
                continue
            for yy in range(base - 1, t, -1):
                cells.setdefault((x, yy, z), found)
        if n:
            built.append((b.key, b.kind, b.name, o.style, o.H))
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
        rows = []
        for f in range(d):
            z = bz1 - f
            rows.append("".join(chars.get(cells.get((bx0 + q, y, z)), " ") for q in range(w)).rstrip())
        while rows and not rows[-1]:
            rows.pop()
        layers.append(rows)
    while layers and not layers[-1]:
        layers.pop()
    X, Y, Z = bx0 + w // 2, ylo, bz1
    out = HERE / f"tile_{i}_{j}.grid.json"
    out.write_text(json.dumps({"name": name(i, j), "origin": [X, Y, Z], "facing": "north", "size": [w, h, d],
                               "palette": pal, "layers": layers}, ensure_ascii=False), encoding="utf-8")
    print(f"Wrote {out}: {len(cells)} cells, {len(built)} masses, size {w}x{h}x{d} at {X} {Y} {Z}", flush=True)
    return out, (X, Y, Z)


def run(*args):
    print("$", " ".join(args[:2]), flush=True)
    r = subprocess.run([sys.executable, "-m", "bridge", *args], capture_output=True, text=True)
    tail = (r.stdout + r.stderr).strip().splitlines()[-3:]
    for line in tail:
        print("   ", line[:300], flush=True)
    return r.returncode


def place(i, j, path, at):
    x0, z0, x1, z1 = tile_range(i, j)
    at = [str(v) for v in at]
    say = f"Marina Bay: buildings tile {i},{j}"
    load_chunks(x0, z0, x1, z1, keep=True)
    try:
        run("put", str(path), "--at", *at, "--facing", "north", "--say", say, "--by", "keralis-marina_bay")
        rc = run("compare", str(path), "--at", *at, "--facing", "north")
        if rc:
            fix = P.APP / "out" / f"{name(i, j).replace('-', '_')}.fix.grid.json"
            if fix.exists():
                run("put", str(fix), "--at", *at, "--facing", "north", "--say", say, "--by", "keralis-marina_bay")
            rc = run("compare", str(path), "--at", *at, "--facing", "north")
    finally:
        forceload((x0, z0, x1, z1), on=False)
    return rc


def mark_done(i, j):
    done = json.loads(DONE.read_text()) if DONE.exists() else []
    if [i, j] not in done:
        done.append([i, j])
    DONE.write_text(json.dumps(done))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("i", type=int)
    ap.add_argument("j", type=int)
    ap.add_argument("--survey", action="store_true")
    ap.add_argument("--grid", action="store_true")
    ap.add_argument("--put", action="store_true")
    ap.add_argument("--done", action="store_true")
    a = ap.parse_args()
    if not near_tile(a.i, a.j):
        print("no buildings in this tile")
        if a.done:
            mark_done(a.i, a.j)
        return
    if a.survey:
        survey(a.i, a.j)
    path, at = None, None
    if a.grid:
        path, at = grid(a.i, a.j)
    else:
        f = HERE / f"tile_{a.i}_{a.j}.grid.json"
        if f.exists():
            path, at = f, json.loads(f.read_text(encoding="utf-8"))["origin"]
    rc = 1
    if a.put and path:
        rc = place(a.i, a.j, path, at)
        print("compare:", "clean" if rc == 0 else "differs")
    if a.done and rc == 0:
        mark_done(a.i, a.j)


if __name__ == "__main__":
    main()
