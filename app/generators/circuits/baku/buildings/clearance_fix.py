"""Baku buildings: the riding-clearance pass (rage-baku, finishing pass).

    python3 -m builds.baku.buildings.clearance_fix [--put] [--tiles I,J ...]

Run from app/. The building generator (gen.py, landmarks.py) now keeps 5 blocks
of air (gen.RIDE) under everything that sticks out of a facade over a pavement
or road: balconies, loggias, cornice stairs, shop awnings, building passages,
canopies on posts, the city wall's corbels. For each building tile grid on disk
this generates the tile twice, with the old rule (4 of air) and the new, puts
only the cells that differ, never the whole tile (a whole tile would re-put every
building over cells others have since finished), and patches the grid on disk
with them, so a rebuild from the grids keeps the fix. Run once: a second run finds
nothing new to change but puts the same cells again.
"""
import argparse
import json
import subprocess
import sys
from pathlib import Path

from bridge import cube

from . import gen
from . import tile as T
from . import plan as P

HERE = Path(__file__).resolve().parent
OUT = P.APP / "out"


def cells_of(path):
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    (w, h, d), local = cube.read_grid(data)
    X, Y, Z = data["origin"]
    return {(X + r, Y + u, Z - f): b for (r, u, f), b in local.items()}


def diff_grid(old, new, name):
    """A grid of what changed: new blocks, and air where an old block is gone."""
    ch = {c: b for c, b in new.items() if old.get(c) != b}
    ch.update({c: "air" for c in old if c not in new})
    if not ch:
        return None, None, ch
    xs, ys, zs = [c[0] for c in ch], [c[1] for c in ch], [c[2] for c in ch]
    x0, x1, y0, y1, z0, z1 = min(xs), max(xs), min(ys), max(ys), min(zs), max(zs)
    w, h, d = x1 - x0 + 1, y1 - y0 + 1, z1 - z0 + 1
    X, Y, Z = x0 + w // 2, y0, z1
    local = {(x - X, y - Y, Z - z): b for (x, y, z), b in ch.items()}
    g = cube.to_grid((w, h, d), local, name=name, origin=[X, Y, Z], facing="north")
    path = OUT / f"{name.replace('-', '_')}.grid.json"
    path.write_text(json.dumps(g, ensure_ascii=False), encoding="utf-8")
    return path, (X, Y, Z, x0, z0, x1, z1), ch


def bridge(*args):
    r = subprocess.run([sys.executable, "-m", "bridge", *args], capture_output=True, text=True)
    return r.returncode, (r.stdout + r.stderr).strip()


def regen(i, j, ride, strict):
    """The tile's cells as the generator makes them with this rule (the file is rewritten)."""
    gen.RIDE, gen.STRICT = ride, strict
    T._GEN.clear()
    path, _ = T.grid(i, j)
    return cells_of(path) if path else {}


def write_tile(i, j, cells):
    """The tile grid on disk, as T.grid writes it, from world cells."""
    xs, ys, zs = [c[0] for c in cells], [c[1] for c in cells], [c[2] for c in cells]
    x0, x1, y0, y1, z0, z1 = min(xs), max(xs), min(ys), max(ys), min(zs), max(zs)
    w, h, d = x1 - x0 + 1, y1 - y0 + 1, z1 - z0 + 1
    X, Y, Z = x0 + w // 2, y0, z1
    local = {(x - X, y - Y, Z - z): b for (x, y, z), b in cells.items()}
    g = cube.to_grid((w, h, d), local)
    g = {"name": T.name(i, j), "origin": [X, Y, Z], "facing": "north", **g}
    (HERE / f"tile_{i}_{j}.grid.json").write_text(json.dumps(g, ensure_ascii=False), encoding="utf-8")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--put", action="store_true")
    ap.add_argument("--tiles", nargs="*")
    a = ap.parse_args()
    tiles = sorted((int(p.name.split("_")[1]), int(p.name.split("_")[2].split(".")[0]))
                   for p in HERE.glob("tile_*_*.grid.json") if p.name.count("_") == 2)
    if a.tiles:
        want = {tuple(int(v) for v in t.split(",")) for t in a.tiles}
        tiles = [t for t in tiles if t in want]
    total = 0
    for i, j in tiles:
        cur = HERE / f"tile_{i}_{j}.grid.json"
        old_text = cur.read_text(encoding="utf-8")
        old = cells_of(cur)
        # the change alone: the generator with the old rule (4 of air, loose railings) against the new,
        # both from today's plan, so nothing else the plan may have gained since is put
        before = regen(i, j, 4, False)
        after = regen(i, j, 5, True)
        gen.RIDE, gen.STRICT = 5, True
        delta = {c: after.get(c, "air") for c in set(before) | set(after) if before.get(c) != after.get(c)}
        delta = {c: b for c, b in delta.items() if not (b == "air" and c not in old)}  # never put there: leave it
        patched = dict(old)
        for c, b in delta.items():
            if b == "air":
                patched.pop(c, None)
            else:
                patched[c] = b
        cur.write_text(old_text, encoding="utf-8")  # regen rewrote it; patched only once the cells are put
        dpath, where, ch = diff_grid({}, delta, f"baku-clearfix-buildings-{i}-{j}")
        total += len(ch)
        print(f"tile {i},{j}: {len(ch)} cells change", flush=True)
        if not (a.put and dpath):
            continue
        X, Y, Z, x0, z0, x1, z1 = where
        at = [str(X), str(Y), str(Z)]
        say = f"Baku City Circuit: 5 blocks to ride under, buildings tile {i},{j}"
        T.forceload((x0, z0, x1, z1))
        try:
            # only where the world still holds what this generator put: another pass may own the cell now
            was = {c: old[c] for c in delta if c in old}
            epath, ewhere, _ = diff_grid({}, was, f"baku-clearfix-was-{i}-{j}")
            if epath:
                bridge("compare", str(epath), "--at", *[str(v) for v in ewhere[:3]], "--facing", "north")
                rep = OUT / f"{epath.name.replace('.grid.json', '.compare.json')}"
                gone = set()
                if rep.exists():
                    for e in json.loads(rep.read_text())["differences"]:
                        if e["want"].partition("[")[0] != (e.get("found") or "air").partition("[")[0]:
                            gone.add(tuple(e["at"]))
                if gone:
                    print(f"   {len(gone)} cells now hold another pass's block: left alone", flush=True)
                    for c in gone:
                        delta.pop(c, None)
                        patched[c] = old[c]  # the grid keeps what it had there
                    dpath, where, ch = diff_grid({}, delta, f"baku-clearfix-buildings-{i}-{j}")
                    if not dpath:
                        continue
                    X, Y, Z, x0, z0, x1, z1 = where
                    at = [str(X), str(Y), str(Z)]
            bridge("put", str(dpath), "--at", *at, "--facing", "north", "--say", say, "--by", "rage-baku")
            rc, txt = bridge("compare", str(dpath), "--at", *at, "--facing", "north")
            if rc:
                fix = OUT / f"{dpath.name.replace('.grid.json', '.fix.grid.json')}"
                if fix.exists():
                    bridge("put", str(fix), "--at", *at, "--facing", "north", "--say", say, "--by", "rage-baku")
                rc, txt = bridge("compare", str(dpath), "--at", *at, "--facing", "north")
            print("   compare:", "clean" if rc == 0 else txt.splitlines()[-1][:200], flush=True)
            write_tile(i, j, patched if patched else old)
        finally:
            T.forceload((x0, z0, x1, z1), on=False)
    print("cells changed in all:", total)


if __name__ == "__main__":
    main()
