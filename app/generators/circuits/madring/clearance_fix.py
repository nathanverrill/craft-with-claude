"""Madring riding clearance: put the generator fixes into the live world (keralis-madring).

    python3 -m builds.madring.clearance_fix [--dry] [--only pit,canopy,flats,decks,trees]

Run from app/. The finishing pass changed three of zonex's pieces and one of bdubs's, each
to leave 5 blocks of air over a way for a rider:

- buildings/gen.py pit(): GARAGE_LIFT 0 -> 1, garage doors 5 high (were 4); every floor
  above, the podium over the pit lane and race control one block higher.
- buildings/gen.py canopy(): CANOPY_AIR 3 -> 5, the building=roof canopies on longer posts.
- buildings/madrid.py flats(): BALCONY_AIR 0 -> 5, no balcony slab with less than 5 of air
  over the pavement under it (the first-floor balconies over the street go).
- ground/gen.py decks: no beam under a deck with only 4 of air under the beam; the deck is
  one slab of road there.

A rebuild from the generators already has all four. This puts only the cells that change,
tile by tile, so nothing placed in a tile since is touched, and compares each patch. The
decks and two tree trims are read from the world (one-off): for decks, the beam (smooth
stone under a road deck with exactly 4 air under it) becomes air; for trees, the low branch
logs and leaves of bdubs's trees within 5 blocks over a paved way or a dirt path are cut.
"""
import argparse
import json
import subprocess
import sys

from .buildings import gen
from .buildings import madrid as M
from .buildings import plan as P
from .buildings import tile as T

OUT = P.APP / "out" / "madring_clearance"
BY = "keralis-madring"
SPOTS = P.APP / "out" / "clearance" / "madring_before.json"
# deck spots and tree-over-path spots of the scan before the fix (indices in madring_before.json)
DECK_SPOTS = (267, 268, 270, 271, 272, 294, 306, 318)
TREE_SPOTS = (46, 225, 237, 275, 277, 305)
WAY = ("smooth_stone", "polished_andesite", "gray_concrete", "light_gray_concrete", "dirt_path",
       "stone_bricks", "black_concrete")


def bridge(*args):
    r = subprocess.run([sys.executable, "-m", "bridge", *args], capture_output=True, text=True)
    return r.returncode, (r.stdout + r.stderr)


def gen_blocks(b, old):
    gen.GARAGE_LIFT = 0 if old else 1
    gen.CANOPY_AIR = 3 if old else 5
    M.BALCONY_AIR = 0 if old else 5
    o = gen.build(b)
    return o


def building_cells(kinds):
    T.load_ground()
    keep = P.keepout()
    cells = {}
    for b in T.buildings():
        if b.kind not in kinds:
            continue
        o_old, o_new = gen_blocks(b, True), gen_blocks(b, False)
        if not o_old or not o_new:
            continue
        old, new = o_old.blocks, o_new.blocks
        for k in set(old) | set(new):
            a, n = old.get(k), new.get(k, "air")
            if a == n:
                continue
            x, y, z = k
            if not P.in_box(x, z) or y > P.TOP_Y:
                continue
            ex = o_new.extra.get((x, z), o_old.extra.get((x, z)))
            if (x, z) in keep and not (ex is not None and y >= ex - 1):
                continue
            cells[k] = n
    return cells


def deck_cells():
    """Beams under a road deck with 4 of air under them, round the deck spots, read from the world."""
    spots = json.loads(SPOTS.read_text())["spots"]
    w = P.new_world()
    cells = {}
    for n in DECK_SPOTS:
        x1, y1, z1, x2, y2, z2 = spots[n]["box"]
        for x in range(x1 - 30, x2 + 31):
            for z in range(z1 - 30, z2 + 31):
                if not P.in_box(x, z):
                    continue
                for y in range(y1 - 6, y2 + 12):
                    if w.block(x, y, z) != "smooth_stone":
                        continue
                    deck = w.block(x, y + 1, z)
                    if deck not in ("gray_concrete", "smooth_stone"):
                        continue
                    if all(w.block(x, y - k, z) == "air" for k in range(1, 5)) and w.block(x, y - 5, z) != "air":
                        cells[x, y, z] = "air"
    return cells


def tree_cells():
    spots = json.loads(SPOTS.read_text())["spots"]
    w = P.new_world()
    cells = {}
    for n in TREE_SPOTS:
        for x, y, z, air in spots[n]["low_cells"]:
            if w.block(x, y, z).split("[")[0] not in WAY:
                continue
            for yy in range(y + 1, y + 6):
                blk = w.block(x, yy, z)
                if any(t in blk for t in ("_log", "_wood", "fence", "leaves")):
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
    name = f"madring_clearance_{tag}_{i}_{j}"
    path = OUT / f"{name}.grid.json"
    path.write_text(json.dumps({"name": name, "origin": [X, Y, Z], "facing": "north", "size": [w, h, d],
                                "palette": pal, "layers": layers}, ensure_ascii=False), encoding="utf-8")
    return path, name, (X, Y, Z)


def place(tag, cells, dry, what):
    by_tile = {}
    for k, v in cells.items():
        by_tile.setdefault(P.tile_of(k[0], k[2]), {})[k] = v
    print(f"{tag}: {len(cells)} cells in {len(by_tile)} tiles", flush=True)
    bad = []
    for (i, j), cs in sorted(by_tile.items()):
        path, name, at = write(tag, i, j, cs)
        print(f"  tile {i},{j}: {len(cs)} cells -> {path.name}", flush=True)
        if dry:
            continue
        at = [str(v) for v in at]
        say = f"Madring: riding clearance, {what} tile {i},{j}"
        bridge("put", str(path), "--at", *at, "--facing", "north", "--say", say, "--by", BY)
        rc, out = bridge("compare", str(path), "--at", *at, "--facing", "north")
        if rc:
            fix = P.APP / "out" / f"{name}.fix.grid.json"
            if fix.exists():
                bridge("put", str(fix), "--at", *at, "--facing", "north", "--say", say, "--by", BY)
            rc, out = bridge("compare", str(path), "--at", *at, "--facing", "north")
        print("    compare:", "clean" if rc == 0 else out.strip().splitlines()[0][:200], flush=True)
        if rc:
            bad.append((i, j))
    return bad


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry", action="store_true")
    ap.add_argument("--only", default="pit,canopy,flats,decks,trees")
    a = ap.parse_args()
    only = a.only.split(",")
    bridge("cmd", "save-all flush")
    bad = []
    if "decks" in only:
        bad += place("decks", deck_cells(), a.dry, "deck beams")
    if "trees" in only:
        bad += place("trees", tree_cells(), a.dry, "low branches over paths")
    P.new_world()
    for kind, what in (("pit", "pit garages"), ("canopy", "canopies"), ("flats", "balconies")):
        if kind in only:
            bad += place(kind, building_cells((kind,)), a.dry, what)
    print("left differing:", bad)


if __name__ == "__main__":
    main()
