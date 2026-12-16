"""Jeddah riding clearance: put the generator fix into the world (rage-jeddah, finishing pass
2026-12-13; after Interlagos's script).

    BRIDGE_OFFLINE=1 python3 -m builds.jeddah.clearance_fix [--dry]

Run from app/. grian's pit building (buildings/gen.py pit(), GARAGE_AIR 5): the garage doors
onto the pit lane run up to the slab; they had a white header at h 5, 4 of air over the garage
floor (the scan's two openings at x 17525 z 18130-18135 and x 17531 z 18148-18152).

A rebuild from the generator has the fix. This builds the pit with the old and the new value
and puts only the cells that differ, tile by tile, so nothing placed since is touched; each
patch is compared after the put and what differs put again. The building tile grids on disk
are the old ones: a rebuild from those grids must run this afterwards.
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
OUT = P.APP / "out" / "jeddah_clearance"
BY = "rage-jeddah"


def blocks(b, garage):
    gen.GARAGE_AIR = garage
    o = gen.build(b)
    return (dict(o.blocks), o) if o else ({}, None)


def building_cells():
    """{(x, y, z): block} that the garage fix changes, inside the box, off the keep-out."""
    T.load_ground()
    keep = P.keepout()
    cells = {}
    for b in T.buildings():
        if b.kind != "pit":
            continue
        old, _ = blocks(b, 4)
        new, o = blocks(b, 5)
        for k in set(old) | set(new):
            a, n = old.get(k), new.get(k, "air")
            if a == n:
                continue
            x, y, z = k
            if not P.in_box(x, z) or y > P.TOP_Y:
                continue
            if (x, z) in keep and not ((x, z) in getattr(o, "extra", {}) and y >= o.extra[x, z] - 1):
                continue
            cells[k] = n
    gen.GARAGE_AIR = 5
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
    path = OUT / f"jeddah_clearance_{tag}_{i}_{j}.grid.json"
    path.write_text(json.dumps({"name": f"jeddah-clearance-{tag}-{i}-{j}", "origin": [X, Y, Z],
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
    a = ap.parse_args()
    sets = [("pit", building_cells())]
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
            say = f"Jeddah: riding clearance, {tag} tile {i},{j}"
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
