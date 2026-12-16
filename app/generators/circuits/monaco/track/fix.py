"""Put one of the plan's fix passes: python3 fix.py "<name>" (run from app/ with PYTHONPATH=.:builds/monaco/track).
Each pass is cut into 128 x 128 pieces, loaded as the README says, put with
--say "Monaco: track fix <name>" --by rage, and compared."""
import json
import sys
from pathlib import Path

import plan as PL
from tile import bridge, load_tile, APP, ROOT
from bridge.cube import to_grid

name = sys.argv[1]
p = PL.load()
cells = p.tunnel_pass if name == "tunnel" else p.fix[name]
say = sys.argv[2] if len(sys.argv) > 2 else f"Monaco: track fix {name}"
pieces = {}
for (x, y, z), b in cells.items():
    pieces.setdefault(((x - 1264) // 128, (z - 10578) // 128), {})[(x, y, z)] = b
slug = name.replace(" ", "_")
for (i, j), part in sorted(pieces.items()):
    xs = [k[0] for k in part]; ys = [k[1] for k in part]; zs = [k[2] for k in part]
    x1, x2, z1, z2 = min(xs), max(xs), min(zs), max(zs)
    lo, hi = min(ys), max(ys)
    W, H, D = x2 - x1 + 1, hi - lo + 1, z2 - z1 + 1
    origin = [x1 + W // 2, lo, z2]
    load_tile(x1, z1, x2, z2)
    local = {(x - origin[0], y - lo, z2 - z): b for (x, y, z), b in part.items()}
    gname = f"monaco_trackfix_{slug}_{i}_{j}"
    grid = to_grid((W, H, D), local, name=gname, origin=origin, facing="north")
    path = APP / "builds/monaco/track/tiles" / f"{gname}.grid.json"
    path.write_text(json.dumps(grid, ensure_ascii=False), encoding="utf-8")
    rel = str(path.relative_to(ROOT))
    at = ["--at", *map(str, origin), "--facing", "north"]
    r = bridge("put", rel, *at, "--say", say, "--by", "rage")
    if r.returncode:
        print(r.stdout[-600:], r.stderr[-600:])
    c = bridge("compare", rel, *at)
    print(gname, len(part), "cells |", (c.stdout.strip().splitlines() or [""])[0], flush=True)
