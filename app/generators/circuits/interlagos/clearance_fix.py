"""Interlagos riding clearance: put the generator fixes into the world (bdubs-interlagos).

    BRIDGE_OFFLINE=1 python3 -m builds.interlagos.clearance_fix [--dry] [--only pit,canopy,trees]

Run from app/. The finishing pass (2026-12-13) made three fixes, each to 5 blocks of air for
a rider:

- keralis's pit building (buildings/gen.py pit(), GARAGE_AIR 5): the garage doors onto the
  pit lane run up to the slab; they had a header at h 5, 4 of air.
- keralis's filling station roofs (buildings/gen.py fuel_canopy(), CANOPY_AIR 5): deck one
  higher, posts one longer; they had 4 of air.
- scar's trees, a one-off: the low branches the scan found over paved yards (logs 2-3 over
  the paving) cut, with the leaves on them, to 5 of air (see tree_cells()).

A rebuild from the generators has the two building fixes. This puts only the cells that
change, tile by tile, so nothing placed since (track, ground, other buildings) is touched: for
the buildings it builds each pit and canopy with the old and the new values; for the trees see
tree_cells(). Each patch is compared after the put and what differs put again. The building
tile grids on disk are the old ones: a rebuild from those grids must run this afterwards.
"""
import argparse
import json
import subprocess
import sys
from pathlib import Path

from .buildings import gen
from .buildings import plan as P
from .buildings import tile as T


HERE = Path(__file__).resolve().parent
OUT = P.APP / "out" / "interlagos_clearance"
BY = "bdubs-interlagos"
TREE_PART = ("leaves", "_log", "_wood", "fence", "wool", "stem", "hyphae")
WOOD = ("_log", "_wood", "fence")
SCANS = [P.APP / "out" / "clearance" / f"interlagos{s}.json" for s in ("_before", "")]  # before, now
PAVED = ("smooth_stone", "andesite", "stone_bricks", "polished_andesite", "terracotta", "brown_terracotta",
         "gray_concrete", "light_gray_concrete", "dirt_path")   # scar's yard paving, roads


def blocks(b, garage, canopy):
    gen.GARAGE_AIR, gen.CANOPY_AIR = garage, canopy
    o = gen.build(b)
    return (dict(o.blocks), o) if o else ({}, None)


def building_cells():
    """{(x, y, z): block} that the pit and canopy fixes change, inside the box, off the keep-out."""
    T.load_ground()
    keep = P.keepout()
    cells = {}
    for b in T.buildings():
        if b.kind not in ("pit", "canopy"):
            continue
        old, _ = blocks(b, 4, 4)
        new, o = blocks(b, 5, 5)
        for k in set(old) | set(new):
            a, n = old.get(k), new.get(k, "air")
            if a == n:
                continue
            x, y, z = k
            if not P.in_box(x, z) or y > P.TOP_Y:
                continue
            if (x, z) in keep and not ((x, z) in o.extra and y >= o.extra[x, z] - 1):
                continue
            cells[k] = n
    gen.GARAGE_AIR, gen.CANOPY_AIR = 5, 5
    return cells


def tree_cells():
    """At the scans' tree spots (a branch log over paving), the tree cells within 5 over a
    paved surface, in every column of the spot's box and one round it: {(x, y, z): 'air'}. Read from the world: tree sites are global in scar's
    ground generator and a branch over paving cannot be told from one over grass there, so a
    rebuild of the ground brings these back and must run this again."""
    W = P.world()
    name = lambda x, y, z: W.block(x, y, z).replace("minecraft:", "")
    cells = {}
    for scan in SCANS:
        if not scan.exists():
            continue
        for sp in json.loads(scan.read_text())["spots"]:
            if not any(any(t in k for t in WOOD) for k in sp.get("above", {})):
                continue
            x1, y1, z1, x2, y2, z2 = sp["box"]
            for x in range(x1 - 1, x2 + 2):
                for z in range(z1 - 1, z2 + 2):
                    y = y2 + 6
                    while y >= y1 - 1 and (name(x, y, z) in ("air", "cave_air")
                                           or any(t in name(x, y, z) for t in TREE_PART)):
                        y -= 1
                    if name(x, y, z).split("[")[0] not in PAVED:
                        continue                   # leaf litter, grass: not a way
                    for yy in range(y + 1, y + 6):
                        if any(t in name(x, yy, z) for t in TREE_PART):
                            cells[x, yy, z] = "air"
    return cells


def write(tag, i, j, cells):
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
        y = ylo + u
        rows = ["".join(chars.get(cells.get((bx0 + q, y, bz1 - f)), " ") for q in range(w)).rstrip()
                for f in range(d)]
        while rows and not rows[-1]:
            rows.pop()
        layers.append(rows)
    X, Y, Z = bx0 + w // 2, ylo, bz1
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / f"interlagos_clearance_{tag}_{i}_{j}.grid.json"
    path.write_text(json.dumps({"name": f"interlagos-clearance-{tag}-{i}-{j}", "origin": [X, Y, Z],
                                "facing": "north", "size": [w, h, d], "palette": pal, "layers": layers},
                               ensure_ascii=False), encoding="utf-8")
    return path, (X, Y, Z)


def run(*args):
    r = subprocess.run([sys.executable, "-m", "bridge", *args], capture_output=True, text=True,
                       cwd=P.APP.parent)
    tail = (r.stdout + r.stderr).strip().splitlines()[-2:]
    print("  $", args[0], "|", " / ".join(t[:200] for t in tail), flush=True)
    return r.returncode


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry", action="store_true")
    ap.add_argument("--only", default="pit,canopy,trees")
    a = ap.parse_args()
    only = set(a.only.split(","))
    sets = []
    if only & {"pit", "canopy"}:
        sets.append(("buildings", building_cells()))
    if "trees" in only:
        sets.append(("trees", tree_cells()))
    bad = []
    for tag, cells in sets:
        by_tile = {}
        for k, v in cells.items():
            by_tile.setdefault(P.tile_of(k[0], k[2]), {})[k] = v
        print(f"{tag}: {len(cells)} cells in {len(by_tile)} tiles", flush=True)
        for (i, j), cs in sorted(by_tile.items()):
            path, at = write(tag, i, j, cs)
            print(f"tile {i},{j}: {len(cs)} cells -> {path.name}", flush=True)
            if a.dry:
                continue
            at = [str(v) for v in at]
            rel = str(path.relative_to(P.APP.parent))
            say = f"Interlagos: riding clearance, {tag} tile {i},{j}"
            run("put", rel, "--at", *at, "--facing", "north", "--say", say, "--by", BY)
            rc = run("compare", rel, "--at", *at, "--facing", "north")
            if rc:
                fix = P.APP / "out" / f"{path.name.replace('.grid.json', '')}.fix.grid.json"
                if fix.exists():
                    run("put", str(fix.relative_to(P.APP.parent)), "--at", *at, "--facing", "north",
                        "--say", say, "--by", BY)
                rc = run("compare", rel, "--at", *at, "--facing", "north")
            if rc:
                bad.append((tag, i, j))
    print("left differing:", bad)


if __name__ == "__main__":
    main()
