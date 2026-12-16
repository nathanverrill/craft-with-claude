"""Monaco riding clearance: the finishing pass after every layer is in (grian).

Run from app/, after a rebuild too (it only touches low cells over streets):
    python3 -m builds.monaco.clearance_fix world [--dry]

The causes are fixed in buildings/gen.py and buildings/tile.py (awnings, ledges,
shutters and cornices at least 5 blocks of air over the street, building
passages 5 high), but the tile grids on disk are not regenerated: gen.py no
longer reproduces them exactly (landmark passes and the edge ramp changed which
buildings a tile holds), so a regenerated tile would add or drop whole buildings.
This pass makes the same change in the world, cell by cell.

`world` reads app/out/clearance/monaco.json and, for every low cell whose
surface is a street (a way block that is not a building's ledge, roof or
terrace), clears the band up to 5 blocks of air over it: low tree branches over
a pavement, awnings and ledges where the built pavement stands higher than the
scan said, and passages through the edge-ramp buildings (nw.py) whose grids
are not regenerated. An awning cut out is hung again one block higher, a
passage's lintel is set again over the new opening. Rooms, roofs, ledges and
lawns are not touched: their low cells are not streets.
"""
import json
import re
import subprocess
import sys
from collections import defaultdict
from pathlib import Path

APP = Path(__file__).resolve().parents[2]
ROOT = APP.parent
HERE = APP / "builds/monaco"
SPOTS = APP / "out/clearance/monaco.json"
RIDE = 5  # blocks of air over a way (WORLD_CONFIG.md)
BY = "grian-monaco"

sys.path.insert(0, str(APP))
from bridge.clearance import classify, WAYS  # noqa: E402
from bridge.cube import to_grid  # noqa: E402

TRIMS = ("smooth_quartz", "cut_sandstone", "smooth_sandstone", "light_gray_concrete")


def bridge(*args):
    return subprocess.run([sys.executable, "-m", "bridge", *args], cwd=ROOT, capture_output=True, text=True,
                          env={**__import__("os").environ, "PYTHONPATH": str(APP)})


def grid_cells(path):
    g = json.loads(Path(path).read_text(encoding="utf-8"))
    ox, oy, oz = g["origin"]
    w = g["size"][0]
    x0 = ox - w // 2
    pal = g["palette"]
    out = {}
    for u, layer in enumerate(g["layers"]):
        for f, row in enumerate(layer):
            for i, ch in enumerate(row):
                if ch != " ":
                    out[x0 + i, oy + u, oz - f] = pal[ch]
    return out


def put_cells(cells, name, say):
    """Put world cells {(x, y, z): block} as one grid, chunks held loaded, then compare and re-put."""
    if not cells:
        return "nothing to put"
    xs, ys, zs = zip(*cells)
    x0, x1, y0, y1, z0, z1 = min(xs), max(xs), min(ys), max(ys), min(zs), max(zs)
    w, h, d = x1 - x0 + 1, y1 - y0 + 1, z1 - z0 + 1
    X = x0 + w // 2
    local = {(x - X, y - y0, z1 - z): b for (x, y, z), b in cells.items()}
    path = APP / "out" / f"{name}.grid.json"
    path.write_text(json.dumps(to_grid((w, h, d), local, name=name, origin=[X, y0, z1], facing="north"),
                               ensure_ascii=False), encoding="utf-8")
    rel = str(path.relative_to(ROOT))
    at = ["--at", str(X), str(y0), str(z1), "--facing", "north"]
    bridge("cmd", f"forceload add {x0} {z0} {x1} {z1}")
    try:
        r = bridge("put", rel, *at, "--say", say, "--by", BY)
        c = bridge("compare", rel, *at)
        line = (c.stdout.strip().splitlines() or [""])[0]
        if c.returncode:
            fix = APP / "out" / f"{name}.fix.grid.json"
            if fix.exists():
                bridge("put", str(fix.relative_to(ROOT)), *at, "--say", say, "--by", BY)
                c = bridge("compare", rel, *at)
                line += " | after fix: " + (c.stdout.strip().splitlines() or [""])[0]
    finally:
        bridge("cmd", f"forceload remove {x0} {z0} {x1} {z1}")
    return f"{len(cells)} cells, {w}x{h}x{d}: {(r.stdout.strip().splitlines() or [''])[-1][:120]} | {line[:160]}"


def columns(cols):
    """{(x, z): {y: block}} from the saved world (bridge column), y 50..320."""
    out = {}
    cols = sorted(cols)
    for k in range(0, len(cols), 60):
        part = cols[k:k + 60]
        r = bridge("column", *[str(v) for c in part for v in c], "--top", "320", "--bottom", "50")
        for line in r.stdout.splitlines():
            head, _, rest = line.partition(":")
            try:
                x, z = map(int, head.split())
            except ValueError:
                continue
            col = {}
            for run in rest.split(";"):
                run = run.strip()
                if not run:
                    continue
                ys, _, blk = run.partition(" ")
                hi, _, lo = ys.partition("-")
                hi = int(hi)
                lo = int(lo) if lo else hi
                for y in range(lo, hi + 1):
                    col[y] = blk
            out[x, z] = col
    return out


def building_cells():
    """Every cell a buildings grid (tiles, landmark passes, edge ramp) sets, latest wins by file order."""
    out = {}
    files = sorted((HERE / "buildings").glob("tile_*.grid.json")) + sorted((HERE / "buildings/nw").glob("*.grid.json"))
    for f in files:
        out.update(grid_cells(f))
    return out


def passage_cells():
    """The building passages (OSM tunnel=building_passage, covered ways), widened as gen.py cuts them."""
    from builds.monaco.buildings import plan as P
    out = set()
    for line in P.PASSAGES:
        for lx, lz in line:
            for dx in (-1, 0, 1):
                for dz in (-1, 0, 1):
                    out.add((int(lx // 1) + dx, int(lz // 1) + dz))
    return out


def world(dry=False):
    spots = json.loads(SPOTS.read_text())["spots"]
    bld = building_cells()
    passages = passage_cells()
    # the JSON lists only each spot's lowest cells: read every column of its box for all of them
    cols = columns({(x, z) for s in spots for x in range(s["box"][0], s["box"][3] + 1)
                    for z in range(s["box"][2], s["box"][5] + 1)})
    low = set()
    for s in spots:
        x1, y1, z1, x2, y2, z2 = s["box"]
        for x in range(x1, x2 + 1):
            for z in range(z1, z2 + 1):
                col = cols.get((x, z), {})
                for y in range(y1, y2 + 1):
                    if col.get(y, "air") == "air" or classify(col.get(y + 1, "air")) != b".":
                        continue
                    a = 0
                    while a < RIDE and classify(col.get(y + 1 + a, "air")) == b".":
                        a += 1
                    if a < RIDE:
                        low.add((x, y, z, a))
    cells, why = {}, defaultdict(int)
    for x, y, z, a in low:
        col = cols.get((x, z), {})
        floor = col.get(y, "air")
        if classify(floor) not in WAYS:
            why["not a way underfoot"] += 1
            continue
        fb = bld.get((x, y, z), "")
        if fb and not (fb.startswith("polished_andesite") and (x, z) in passages):
            why["a building's floor, ledge, roof or terrace"] += 1
            continue
        lowest = col.get(y + a + 1, "air")
        for yy in range(y + 1, y + RIDE + 1):
            if col.get(yy, "air") not in ("air", "cave_air"):
                cells[x, yy, z] = "air"
        above = col.get(y + RIDE + 1, "air")
        base = lowest.partition("[")[0]
        if base.endswith("_wool") and above == "air":
            cells[x, y + RIDE + 1, z] = base  # the awning hung one block higher
        elif base in TRIMS and above not in ("air", "cave_air"):
            cells[x, y + RIDE + 1, z] = base  # the lintel over the raised opening
        why["street: band cleared"] += 1
    print(dict(why), len(cells), "cells", flush=True)
    if dry:
        return
    # one grid per 128-block tile
    per = defaultdict(dict)
    for (x, y, z), b in cells.items():
        per[(x - 1264) // 128, (z - 10578) // 128][x, y, z] = b
    n = 1 + max((int(m.group(1)) for f in (APP / "out").glob("monaco_clear_world_p*_*.grid.json")
                 if (m := re.match(r"monaco_clear_world_p(\d+)_", f.name))), default=1)  # pass 1 had no number
    for (i, j), cs in sorted(per.items()):
        print(f"tile {i},{j}:", put_cells(cs, f"monaco_clear_world_p{n}_{i}_{j}",
                                          f"Monaco: clearance fix, 5 blocks of air over streets, tile {i},{j}"), flush=True)


if __name__ == "__main__":
    if sys.argv[1] == "world":
        world("--dry" in sys.argv)
