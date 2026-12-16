"""Mexico City riding clearance: put the generator fixes into the world (rage-mexico_city).

    BRIDGE_OFFLINE=1 python3 -m builds.mexico_city.clearance_fix [--dry] [--only trees|buildings]

Run from app/. The finishing pass changed two generators so a rebuild has the fixes:

- zonex's buildings/gen.py: GARAGE_DOOR 4 -> 5 (the Paddock's garage doors onto the pit
  lane open up to the slab), CANOPY_AIR 4 -> 5 (the park's building=roof canopies on
  posts), VELO_DOOR 4 -> 5 (the velodrome's end doors).
- synn0's ground/gen.py: tree limbs and crowns keep RIDE_AIR (5) of air over paving
  (yards, forecourts, car parks) as they already did over roads.

This puts only the cells that change, tile by tile, so nothing placed since is touched:
for the buildings, each pit, canopy and velodrome built with the old and the new values
(the same cuts as buildings/tile.py); for the trees, every trunk and crown cell of the
ground tiles on disk that the new rule drops and the world still holds. Then compares
each patch and puts what differs.
"""
import argparse
import json
import subprocess
import sys

from .buildings import gen
from .buildings import plan as P
from .buildings import tile as T

OUT = P.APP / "out" / "mexico_city_clearance"
BY = "rage-mexico_city"
GROUND_TILES = P.APP / "builds" / "mexico_city" / "ground" / "tiles"
RIDE_AIR = 5
PAVED = {"smooth_stone", "stone_bricks", "polished_andesite", "andesite", "gray_concrete", "light_gray_concrete",
         "cyan_terracotta", "dirt_path", "gravel"}
KINDS = ("pit", "canopy", "velodrome")


def blocks(b, v):
    gen.GARAGE_DOOR = gen.CANOPY_AIR = gen.VELO_DOOR = v
    o = gen.build(b)
    return o


def building_cells():
    """{(x, y, z): block} the building fixes change, inside the box, off the keep-out."""
    T.load_ground()
    keep = P.keepout()
    cells = {}
    for b in T.buildings():
        if b.kind not in KINDS:
            continue
        old, new = blocks(b, 4), blocks(b, 5)
        if old is None or new is None:
            continue
        ob, nb = old.blocks, new.blocks
        for k in set(ob) | set(nb):
            a, n = ob.get(k), nb.get(k, "air")
            if a == n:
                continue
            x, y, z = k
            if not P.in_box(x, z) or y > P.TOP_Y:
                continue
            if (x, z) in keep and not ((x, z) in new.extra and y >= new.extra[x, z] - 1):
                continue
            cells[k] = n
    return cells


def grid_cells(path):
    from bridge.cube import read_grid
    d = json.loads(path.read_text(encoding="utf-8"))
    ox, oy, oz = d["origin"]
    _, c = read_grid(d)
    return {(ox + r, oy + u, oz - f): blk for (r, u, f), blk in c.items()}


def tree_cells():
    """{(x, y, z): 'air'}: trunk and crown cells with air between them and paving under
    RIDE_AIR + 1 up, that the world still holds (the rule now in ground/gen.py)."""
    world = P.world()
    cells = {}
    for tp in sorted(GROUND_TILES.glob("trunks_*.grid.json")) + sorted(GROUND_TILES.glob("crowns_*.grid.json")):
        i, j = tp.stem.split(".")[0].split("_")[1:3]
        gp = GROUND_TILES / f"ground_{i}_{j}.grid.json"
        if not gp.exists():
            continue
        if not hasattr(tree_cells, "_tree"):
            tree_cells._tree = {}
        tree_cells._tree.setdefault((i, j), {}).update(grid_cells(tp))
    for (i, j), tree in tree_cells._tree.items():
        ground = grid_cells(GROUND_TILES / f"ground_{i}_{j}.grid.json")
        surf = {}
        for (x, y, z), blk in ground.items():
            if blk != "air" and y > surf.get((x, z), (-999, ""))[0]:
                surf[x, z] = (y, blk)
        for (x, y, z), blk in tree.items():
            s, sb = surf.get((x, z), (None, None))
            if s is None or sb.split("[")[0] not in PAVED or y - s > RIDE_AIR or y <= s:
                continue
            if all((x, yy, z) in tree for yy in range(s + 1, y)):
                continue            # a trunk or bush standing solid on the paving
            if world.block(x, y, z).split("[")[0] != blk.split("[")[0]:
                continue            # a later pass has it now
            cells[x, y, z] = "air"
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
    path = OUT / f"mexico_city_{tag}_{i}_{j}.grid.json"
    path.write_text(json.dumps({"name": f"mexico_city-{tag}-{i}-{j}", "origin": [X, Y, Z], "facing": "north",
                                "size": [w, h, d], "palette": pal, "layers": layers}, ensure_ascii=False),
                    encoding="utf-8")
    return path, (X, Y, Z)


def run(*args):
    r = subprocess.run([sys.executable, "-m", "bridge", *args], capture_output=True, text=True)
    tail = (r.stdout + r.stderr).strip().splitlines()[-2:]
    print("  $", args[0], "|", " / ".join(t[:200] for t in tail), flush=True)
    return r.returncode


def apply(tag, what, cells, dry):
    by_tile = {}
    for k, v in cells.items():
        by_tile.setdefault(P.tile_of(k[0], k[2]), {})[k] = v
    print(f"{tag}: {len(cells)} cells in {len(by_tile)} tiles", flush=True)
    bad = []
    for (i, j), cs in sorted(by_tile.items()):
        path, at = write(tag, i, j, cs)
        print(f"tile {i},{j}: {len(cs)} cells -> {path.name}", flush=True)
        if dry:
            continue
        at = [str(v) for v in at]
        say = f"Autódromo Hermanos Rodríguez: riding clearance, {what} tile {i},{j}"
        run("put", str(path), "--at", *at, "--facing", "north", "--say", say, "--by", BY)
        rc = run("compare", str(path), "--at", *at, "--facing", "north")
        if rc:
            fix = P.APP / "out" / f"mexico_city_{tag}_{i}_{j}.fix.grid.json"
            if fix.exists():
                run("put", str(fix), "--at", *at, "--facing", "north", "--say", say, "--by", BY)
            rc = run("compare", str(path), "--at", *at, "--facing", "north")
        if rc:
            bad.append((i, j))
    print(f"{tag} left differing:", bad, flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry", action="store_true")
    ap.add_argument("--only", choices=("trees", "buildings"))
    a = ap.parse_args()
    if a.only in (None, "buildings"):
        apply("bld", "garage doors, canopies, velodrome doors", building_cells(), a.dry)
    if a.only in (None, "trees"):
        apply("trees", "low limbs over paving", tree_cells(), a.dry)


if __name__ == "__main__":
    main()
