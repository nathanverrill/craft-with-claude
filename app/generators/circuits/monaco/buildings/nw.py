"""Re-seat the buildings on the edge ramp (keralis). Run from app/.

    python3 -m builds.monaco.buildings.nw [--dry]

Scar's final ground eases the north and west edges into the sea further in than
the first survey saw (about 280 m in the north-west corner). For every tile on
those edges: survey it again, find the ground under each building (scar's blocks,
not ours), and per building either
  keep it      (its base sits on the ground: median within a block, nothing floating),
  step it      (move it whole to the new ground, foundations down to it), or
  drop it     (most of it over water, or the ground under it falls more than
               DROP_SPREAD blocks across it: it would hang off the ramp).
Our old blocks above the ground are cleared where they are not part of the new
building. Each tile is put with --say "Monaco: buildings edge ramp tile i,j".
"""
import json
import subprocess
import sys

from . import gen
from . import landmarks as L
from . import plan as P
from . import tile as T

DROP_SPREAD = 14
TILES = sorted({(i, j) for i in range(3) for j in range(13)} | {(i, j) for i in range(3, 8) for j in range(2)})
OUT = T.HERE / "nw"
OUT.mkdir(exist_ok=True)


def old_placed(i, j):
    """Every block our earlier grids put in this tile: position -> block."""
    out = {}
    for f in sorted(T.HERE.glob(f"tile_{i}_{j}*.grid.json")):
        g = json.loads(f.read_text(encoding="utf-8"))
        X, Y, Z = g["origin"]
        w, h, d = g["size"]
        x0 = X - w // 2
        pal = g["palette"]
        for u, layer in enumerate(g["layers"]):
            for fr, row in enumerate(layer):
                for k, ch in enumerate(row):
                    if ch != " ":
                        out[x0 + k, Y + u, Z - fr] = pal[ch]
    return out


def survey(i, j, ylo, yhi):
    x0, z0, x1, z1 = T.tile_range(i, j)
    T.load_chunks(x0, z0, x1, z1)
    w, h, d = x1 - x0 + 1, yhi - ylo + 1, z1 - z0 + 1
    name = f"kmon-nw-{i}-{j}"
    subprocess.run([sys.executable, "-m", "bridge", "cube", "--at", str(x0 + w // 2), str(ylo), str(z1), "--facing",
                    "north", "--size", str(w), str(h), str(d), "--name", name], check=True, capture_output=True)
    g = json.loads((P.APP / "out" / f"{name.replace('-', '_')}.grid.json").read_text(encoding="utf-8"))
    pal = g["palette"]
    world = {}
    for u, layer in enumerate(g["layers"]):
        for fr, row in enumerate(layer):
            for k, ch in enumerate(row):
                if ch != " " and pal[ch] != "air":
                    world[x0 + k, ylo + u, z1 - fr] = pal[ch]
    return world


def ground_now(world, mine):
    """Per column: the top of scar's ground (ours masked where the world still holds our
    block), and whether water stands on it."""
    top, wet = {}, set()
    for (x, y, z), b in world.items():
        if mine.get((x, y, z)) == b:
            continue
        if b.startswith("water") or "seagrass" in b or "kelp" in b:
            if y >= top.get((x, z), -999):
                wet.add((x, z))
            continue
        if T.ground_ok(b) and y > top.get((x, z), -999):
            top[x, z] = y
            wet.discard((x, z))
    low = {}
    for (x, y, z), b in world.items():
        if mine.get((x, y, z)) == b and y < low.get((x, z), 999):
            low[x, z] = y
    return top, wet, low


def survey_tile(i, j, bs, dl, per_tile, tops, wets, mines, worlds, lows):
    x0, z0, x1, z1 = T.tile_range(i, j)
    here = []
    for b in bs:
        bx0, bz0, bx1, bz1 = b.bbox
        if bx1 < x0 - 2 or bx0 > x1 + 2 or bz1 < z0 - 2 or bz0 > z1 + 2:
            continue
        o = T.blocks_of(b)
        if o is None:
            continue
        here.append((b, o))
    if not here:
        return
    per_tile[i, j] = here
    ys = [g + (dl.get(T.kstr(b)) or 0) for b, o in here for (g, _) in o.hy.values()]
    rs = [r for b, o in here for (_, r) in o.hy.values()]
    ylo, yhi = max(-60, min(ys) - 45), min(P.TOP_Y, max(rs) + 4)
    print(f"survey {i},{j} y {ylo}..{yhi}", flush=True)
    mine = old_placed(i, j)
    world = survey(i, j, ylo, yhi)
    top, wet, low = ground_now(world, mine)
    lows.update(low)
    tops.update(top)
    wets.update({c: True for c in wet})
    mines[i, j] = mine
    worlds[i, j] = {p for p, blk in mine.items() if world.get(p) == blk}  # our blocks still standing


def main():
    dry = "--dry" in sys.argv
    bs = [b for b in T.buildings() if b.kind not in L.KINDS]
    dl = T.deltas()
    per_tile = {}
    tops, wets, mines, worlds, lows = {}, {}, {}, {}, {}
    for (i, j) in TILES:
        survey_tile(i, j, bs, dl, per_tile, tops, wets, mines, worlds, lows)
    # decide per building, over all its cells
    decide = {}
    seen = {}
    for (i, j), here in per_tile.items():
        for b, o in here:
            seen[b.key] = (b, o)
    for key, (b, o) in seen.items():
        k = T.kstr(b)
        old = dl.get(k, 0)
        cells = [c for c in o.hy if c in tops or c in wets]
        if not cells:
            continue
        nwet = sum(1 for c in cells if c in wets)
        es = sorted(tops[c] - o.hy[c][0] for c in cells if c in tops and c not in wets)
        if nwet > len(cells) // 2 or not es:
            decide[key] = ("drop", old, None)
            continue
        spread = es[int(len(es) * 0.9)] - es[int(len(es) * 0.1)]  # how far the ground leaves the real slope
        med = es[len(es) // 2]
        if old is None:
            continue  # dropped before, stays dropped
        if spread > DROP_SPREAD:
            decide[key] = ("drop", old, None)
        elif abs(med - old) > 1 or any(lows.get(c, -999) > tops[c] + 1 for c in o.cols if c in tops and c not in wets):
            decide[key] = ("step", old, med if abs(med - old) > 1 else old)
    if "--decisions" in sys.argv:  # reuse a run's decisions (the world has moved since)
        import ast
        import re
        decide = {}
        for line in open(sys.argv[sys.argv.index("--decisions") + 1]):
            m = re.match(r"  (drop|step) (\('\w+', -?\d+\)) .* delta (\S+) -> (\S+) at", line)
            if m:
                key = ast.literal_eval(m.group(2))
                if key in seen:
                    decide[key] = (m.group(1), ast.literal_eval(m.group(3)), ast.literal_eval(m.group(4)))
    decide = {k: v for k, v in decide.items() if v[1] is not None}  # never placed: nothing to move
    skip = set()
    if "--skip" in sys.argv:
        skip = {tuple(map(int, t.split(","))) for t in sys.argv[sys.argv.index("--skip") + 1].split(";")}
    from collections import Counter
    print(Counter(v[0] for v in decide.values()), flush=True)
    for key, v in decide.items():
        b = seen[key][0]
        print(f"  {v[0]} {key} {b.name!r} delta {v[1]} -> {v[2]} at {b.bbox}", flush=True)
    if dry:
        return
    # tiles beyond the edge band that a changed building reaches into: survey them for it too
    more = set()
    for key in decide:
        b = seen[key][0]
        bx0, bz0, bx1, bz1 = b.bbox
        for x in (bx0, bx1):
            for z in (bz0, bz1):
                t = P.tile_of(x, z)
                if t not in per_tile:
                    more.add(t)
    changed = [seen[k][0] for k in decide]
    for (i, j) in sorted(more):
        survey_tile(i, j, changed, dl, per_tile, tops, wets, mines, worlds, lows)
    # write each tile
    for (i, j), here in per_tile.items():
        if (i, j) in skip:
            continue
        x0, z0, x1, z1 = T.tile_range(i, j)
        mine, world = mines[i, j], worlds[i, j]
        cells = {}
        for b, o in here:
            if b.key not in decide:
                continue
            what, old, new = decide[b.key]
            oldset = set()
            for (x, y, z), blk in o.blocks.items():
                if x0 <= x <= x1 and z0 <= z <= z1:
                    oldset.add((x, y + old, z))
            cols = set(o.hy)
            for p, blk in mine.items():  # old foundations in its columns
                if (p[0], p[2]) in cols:
                    oldset.add(p)
            newb = {}
            if what == "step":
                for (x, y, z), blk in o.blocks.items():
                    if x0 <= x <= x1 and z0 <= z <= z1 and (x, z) not in wets and y + new <= P.TOP_Y:
                        newb[x, y + new, z] = blk
                for (x, z), (g, found) in o.cols.items():
                    if not (x0 <= x <= x1 and z0 <= z <= z1) or (x, z) in o.over or (x, z) not in tops:
                        continue
                    for y in range(g - 2 + new, tops[x, z], -1):
                        newb[x, y, z] = found
            for p in oldset:
                if p in newb:
                    continue
                if p in world and p[1] > tops.get((p[0], p[2]), -999):
                    cells[p] = "air"
            cells.update(newb)
        if not cells:
            continue
        path = write(i, j, cells)
        g = json.loads(path.read_text(encoding="utf-8"))
        at = [str(v) for v in g["origin"]]
        T.forceload((x0, z0, x1, z1))
        try:
            say = f"Monaco: buildings edge ramp tile {i},{j}"
            T.run("put", str(path), "--at", *at, "--facing", "north", "--say", say, "--by", "keralis")
            rc = T.run("compare", str(path), "--at", *at, "--facing", "north")
            if rc:
                fix = P.APP / "out" / f"{g['name'].replace('-', '_')}.fix.grid.json"
                if fix.exists():
                    T.run("put", str(fix), "--at", *at, "--facing", "north", "--say", say, "--by", "keralis")
                T.run("compare", str(path), "--at", *at, "--facing", "north")
        finally:
            T.forceload((x0, z0, x1, z1), on=False)
    for key, v in decide.items():
        T.save_delta(T.kstr(seen[key][0]), v[2])


def write(i, j, cells):
    from bridge.cube import CHARS, FIXED
    xs = [c[0] for c in cells]
    ys = [c[1] for c in cells]
    zs = [c[2] for c in cells]
    bx0, bx1, ylo, yhi, bz0, bz1 = min(xs), max(xs), min(ys), max(ys), min(zs), max(zs)
    w, h, d = bx1 - bx0 + 1, yhi - ylo + 1, bz1 - bz0 + 1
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
        rows = []
        for f in range(d):
            rows.append("".join(chars.get(cells.get((bx0 + q, ylo + u, bz1 - f)), " ") for q in range(w)).rstrip())
        while rows and not rows[-1]:
            rows.pop()
        layers.append(rows)
    while layers and not layers[-1]:
        layers.pop()
    out = OUT / f"edge_{i}_{j}.grid.json"
    out.write_text(json.dumps({"name": f"monaco-buildings-edge-{i}-{j}", "origin": [bx0 + w // 2, ylo, bz1],
                               "facing": "north", "size": [w, h, d], "palette": pal, "layers": layers},
                              ensure_ascii=False), encoding="utf-8")
    print(f"Wrote {out}: {len(cells)} cells", flush=True)
    return out


if __name__ == "__main__":
    main()
