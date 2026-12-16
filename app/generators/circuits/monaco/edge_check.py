"""Monaco edge tiles: put back what the newly generated land outside spilled in (grian).

Run from app/, after the ring of chunks outside the box has been generated:
    python3 -m builds.monaco.edge_check [--dry] [I,J ...]

For each tile on the border of the world box, every layer's grid (ground,
drain, trunks, crowns and the other ground passes, track, track fixes,
buildings, landmark passes, the edge ramp, the clearance fix) is laid over the
tile in the order it was put (its last put in app/logs/events.jsonl), so the
result is what the world should hold. That composite is checked with
`bridge compare`; the cells it reports are put back from its fix grid and
compared again. Comparing the composite instead of each layer in turn gives the
same end state without putting a lower layer's stale cells over a later one.
"""
import json
import subprocess
import sys
from collections import Counter
from pathlib import Path

APP = Path(__file__).resolve().parents[2]
ROOT = APP.parent
HERE = APP / "builds/monaco"
F = json.loads((HERE / "frame.json").read_text())
BX1, BZ1, BX2, BZ2 = F["world_box"]
TILE = 128
NI, NJ = (BX2 - BX1) // TILE + 1, (BZ2 - BZ1) // TILE + 1
BY = "grian-monaco"
sys.path.insert(0, str(APP))
from bridge.cube import to_grid  # noqa: E402
from bridge.clearance import TREE_PARTS, classify, NATURAL, TREE, FLUID, GROUND_PATH, AIR  # noqa: E402

SKIPPED = []
BEACON = ("beacon", "iron_block", "stained_glass")


def is_spill(found):
    """What generating the land next door leaves here: trees, plants, natural ground, ores, water."""
    base = found.partition("[")[0]
    if base in ("air", "cave_air") or any(k in base for k in BEACON):
        return False
    return (classify(base) in (NATURAL, TREE, FLUID, GROUND_PATH) or classify(base) == AIR
            or base.endswith(TREE_PARTS) or "azalea" in base or base in ("gravel", "coarse_dirt", "podzol"))


def bridge(*args):
    import os
    return subprocess.run([sys.executable, "-m", "bridge", *args], cwd=ROOT, capture_output=True, text=True,
                          env={**os.environ, "PYTHONPATH": str(APP)})


def put_times():
    last = {}
    with open(APP / "logs/events.jsonl", encoding="utf-8") as fh:
        for line in fh:
            if '"blocks"' not in line:
                continue
            e = json.loads(line)
            if e.get("kind") == "blocks" and e.get("label"):
                last[e["label"]] = e["ts"]
    return last


def grids():
    files = (list((HERE / "ground/tiles").glob("*.grid.json")) + list((HERE / "track/tiles").glob("*.grid.json")) +
             list((HERE / "buildings").glob("tile_*.grid.json")) + list((HERE / "buildings/nw").glob("*.grid.json")) +
             list((APP / "out").glob("monaco_clear_world_*.grid.json")))
    times = put_times()
    out = []
    for f in files:
        g = json.loads(f.read_text(encoding="utf-8"))
        ts = times.get(g.get("name")) or times.get(f.name.removesuffix(".grid.json"))
        if ts is None:
            continue  # written but never put
        ox, oy, oz = g["origin"]
        w, h, d = g["size"]
        out.append((ts, f, (ox - w // 2, oz - d + 1, ox - w // 2 + w - 1, oz)))
    return sorted(out)


def cells_in(f, x0, z0, x1, z1, into):
    g = json.loads(f.read_text(encoding="utf-8"))
    ox, oy, oz = g["origin"]
    w = g["size"][0]
    gx0 = ox - w // 2
    pal = g["palette"]
    for u, layer in enumerate(g["layers"]):
        for fr, row in enumerate(layer):
            z = oz - fr
            if not z0 <= z <= z1:
                continue
            for i, ch in enumerate(row):
                if ch != " ":
                    x = gx0 + i
                    if x0 <= x <= x1:
                        into[x, oy + u, z] = pal[ch]


def edge_tiles():
    return sorted({(i, j) for i in range(NI) for j in range(NJ) if i in (0, NI - 1) or j in (0, NJ - 1)})


def check(i, j, gl, dry):
    x0, z0 = BX1 + TILE * i, BZ1 + TILE * j
    x1, z1 = min(x0 + TILE - 1, BX2), min(z0 + TILE - 1, BZ2)
    want = {}
    n = 0
    for ts, f, (a0, b0, a1, b1) in gl:
        if a1 < x0 or a0 > x1 or b1 < z0 or b0 > z1:
            continue
        cells_in(f, x0, z0, x1, z1, want)
        n += 1
    if not want:
        return f"tile {i},{j}: no grid", 0
    ys = [c[1] for c in want]
    y0, y1 = min(ys), max(ys)
    w, h, d = x1 - x0 + 1, y1 - y0 + 1, z1 - z0 + 1
    X = x0 + w // 2
    name = f"monaco_edge_{i}_{j}"
    path = APP / "out" / f"{name}.grid.json"
    local = {(x - X, y - y0, z1 - z): b for (x, y, z), b in want.items()}
    path.write_text(json.dumps(to_grid((w, h, d), local, name=name, origin=[X, y0, z1], facing="north"),
                               ensure_ascii=False), encoding="utf-8")
    rel = str(path.relative_to(ROOT))
    at = ["--at", str(X), str(y0), str(z1), "--facing", "north"]
    bridge("cmd", f"forceload add {x0} {z0} {x1} {z1}")
    try:
        c = bridge("compare", rel, *at, "--show", "40")
        first = (c.stdout.strip().splitlines() or [""])[0]
        fixed = 0
        rep = APP / "out" / f"{name}.compare.json"
        if c.returncode and rep.exists():
            r = json.loads(rep.read_text(encoding="utf-8"))
            diffs = r.get("differences", [])
            if len(diffs) < r.get("differ", 0):
                first += f" | only {len(diffs)} of {r['differ']} differences listed"
            spill = {tuple(dd["at"]): dd["want"] for dd in diffs if is_spill(dd["found"])}
            kinds = Counter(dd["found"].partition("[")[0] for dd in diffs if tuple(dd["at"]) in spill)
            other = Counter(f'{dd["found"].partition("[")[0]}->{dd["want"].partition("[")[0]}'
                            for dd in diffs if tuple(dd["at"]) not in spill)
            fixed = len(spill)
            first += (f" | spill {fixed}: " + ", ".join(f"{b} {k}" for b, k in kinds.most_common(6)) +
                      (" | left (not spill): " + ", ".join(f"{b} {k}" for b, k in other.most_common(6)) if other else ""))
            if spill and not dry:
                SKIPPED.extend(other.elements())
                sx, sy, sz = zip(*spill)
                fx0, fy0, fz1 = min(sx), min(sy), max(sz)
                fw, fh, fd = max(sx) - fx0 + 1, max(sy) - fy0 + 1, fz1 - min(sz) + 1
                FX = fx0 + fw // 2
                fl = {(x - FX, y - fy0, fz1 - z): b for (x, y, z), b in spill.items()}
                fpath = APP / "out" / f"{name}_spill.grid.json"
                fpath.write_text(json.dumps(to_grid((fw, fh, fd), fl, name=name + "_spill", origin=[FX, fy0, fz1],
                                                    facing="north"), ensure_ascii=False), encoding="utf-8")
                fat = ["--at", str(FX), str(fy0), str(fz1), "--facing", "north"]
                frel = str(fpath.relative_to(ROOT))
                bridge("put", frel, *fat, "--say", f"Monaco: edge tile {i},{j} spill put back", "--by", BY)
                c2 = bridge("compare", frel, *fat)
                first += " | after: " + (c2.stdout.strip().splitlines() or [""])[0]
    finally:
        bridge("cmd", f"forceload remove {x0} {z0} {x1} {z1}")
    return f"tile {i},{j}: {n} grids, {len(want)} cells: {first}", fixed


def main():
    dry = "--dry" in sys.argv
    only = [tuple(map(int, a.split(","))) for a in sys.argv[1:] if "," in a]
    gl = grids()
    total = 0
    tiles = only or edge_tiles()
    for i, j in tiles:
        bridge("status", "agent", BY, f"edge tile {i},{j}")
        line, fixed = check(i, j, gl, dry)
        total += fixed
        print(line[:900], flush=True)
    print(f"{len(tiles)} edge tiles checked, {total} cells {'differ' if dry else 'put back'}")


if __name__ == "__main__":
    main()
