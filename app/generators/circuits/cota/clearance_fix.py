"""COTA riding clearance: put the generator fix into the world (rage-cota, finishing pass 2026-12-13).

    BRIDGE_OFFLINE=1 python3 -m builds.cota.clearance_fix [--dry]

Run from app/. The finishing pass raised zonex's building=roof canopies in
buildings/gen.py (CANOPY_AIR 4 -> 5: posts one longer, roof one higher) so a
rider has 5 blocks of air under them. A rebuild from the generator already has
it. This puts only the cells that change between the old and the new value,
tile by tile, so nothing placed since (track, ground, other buildings) is
touched; then compares each patch and puts what differs. (Lusail's script.)
"""
import argparse
import json
import subprocess
import sys

from .buildings import gen
from .buildings import plan as P
from .buildings import tile as T

OUT = P.APP / "out" / "cota_clearance"
BY = "rage-cota"


def blocks(b, air):
    gen.CANOPY_AIR = air
    o = gen.build(b)
    return dict(o.blocks) if o else {}


def changed():
    """{(x, y, z): block} that the fix changes, inside the box and off the keep-out."""
    T.load_ground()
    keep = P.keepout()
    cells = {}
    for b in T.buildings():
        if b.kind != "canopy":
            continue
        old, new = blocks(b, 4), blocks(b, 5)
        for k in set(old) | set(new):
            a, n = old.get(k), new.get(k, "air")
            if a == n:
                continue
            x, y, z = k
            if not P.in_box(x, z) or y > P.TOP_Y or (x, z) in keep:
                continue
            cells[k] = n
    return cells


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
        y = ylo + u
        rows = ["".join(chars.get(cells.get((bx0 + q, y, bz1 - f)), " ") for q in range(w)).rstrip()
                for f in range(d)]
        while rows and not rows[-1]:
            rows.pop()
        layers.append(rows)
    X, Y, Z = bx0 + w // 2, ylo, bz1
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / f"cota_clearance_{i}_{j}.grid.json"
    path.write_text(json.dumps({"name": f"cota-clearance-{i}-{j}", "origin": [X, Y, Z], "facing": "north",
                                "size": [w, h, d], "palette": pal, "layers": layers}, ensure_ascii=False),
                    encoding="utf-8")
    return path, (X, Y, Z)


def run(*args):
    r = subprocess.run([sys.executable, "-m", "bridge", *args], capture_output=True, text=True)
    tail = (r.stdout + r.stderr).strip().splitlines()[-2:]
    print("  $", args[0], "|", " / ".join(t[:200] for t in tail), flush=True)
    return r.returncode


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry", action="store_true")
    a = ap.parse_args()
    cells = changed()
    by_tile = {}
    for k, v in cells.items():
        by_tile.setdefault(P.tile_of(k[0], k[2]), {})[k] = v
    print(f"{len(cells)} cells in {len(by_tile)} tiles", flush=True)
    bad = []
    for (i, j), cs in sorted(by_tile.items()):
        path, at = write(i, j, cs)
        print(f"tile {i},{j}: {len(cs)} cells -> {path.name}", flush=True)
        if a.dry:
            continue
        at = [str(v) for v in at]
        say = f"Circuit of the Americas: riding clearance, canopies tile {i},{j}"
        run("put", str(path), "--at", *at, "--facing", "north", "--say", say, "--by", BY)
        rc = run("compare", str(path), "--at", *at, "--facing", "north")
        if rc:
            fix = P.APP / "out" / f"cota_clearance_{i}_{j}.fix.grid.json"
            if fix.exists():
                run("put", str(fix), "--at", *at, "--facing", "north", "--say", say, "--by", BY)
            rc = run("compare", str(path), "--at", *at, "--facing", "north")
        if rc:
            bad.append((i, j))
    print("left differing:", bad)


if __name__ == "__main__":
    main()
