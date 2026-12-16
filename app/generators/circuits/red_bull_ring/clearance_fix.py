"""Red Bull Ring riding clearance: put the generator fixes into the world (rage-red_bull_ring).

    cd app && BRIDGE_OFFLINE=1 python3 -m builds.red_bull_ring.clearance_fix [--dry] [--only buildings|track]

The finishing pass changed three generators so a rider on a horse has 5 blocks of air:

- buildings/gen.py (grian's): `boundary(cells, seal=True)` for the Alpine kit (house,
  farmhouse, hotel, apartments, schloss, chapel, barn, shed): a wall on a slant, or an inner
  corner, no longer touches the outside only at a block corner (the slits the scan read as
  open ways into rooms 2-3 high); `EAVE_AIR = 5` in `roof()`: the overhang ring stops short of
  a road or path where it would hang less than 5 over it (houses on a slope, the uphill side);
  and `GARAGE_LIFT = 1` in `pit()`: the garage bays 5 of air under the header, every course
  above one higher.
- track/plan.py (rage's): `TUNNEL_AIR = 5` for the road tunnels under the lap (the floor goes
  one lower; the roof stays under the track), the ramps a little longer.

A rebuild from the generators already has all three. This puts only the cells that change
between the old and the new values, tile by tile, so nothing placed since is touched, then
compares each patch and re-puts what differs. A rebuild from the tile grids on disk (which are
the old ones) must run this after the buildings pass.
"""
import argparse
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
APP = HERE.parents[1]
ROOT = APP.parent
OUT = APP / "out" / "red_bull_ring_clearance"
BY = "rage-red_bull_ring"
F = json.load(open(HERE / "frame.json"))
BX1, BZ1, BX2, BZ2 = F["world_box"]
TILE = F["tile"]


def tile_of(x, z):
    return (x - BX1) // TILE, (z - BZ1) // TILE


# -- buildings -------------------------------------------------------------------------------

def building_cells(seal, lift, eave):
    from .buildings import gen
    from .buildings import tile as T
    gen.SEAL, gen.GARAGE_LIFT, gen.EAVE_AIR = seal, lift, eave
    T._GEN.clear()
    T._ALL = None
    out = {}
    ni, nj = (BX2 - BX1) // TILE + 1, (BZ2 - BZ1) // TILE + 1
    for i in range(ni):
        for j in range(nj):
            cells, _ = T.cells_for(i, j)
            out.update(cells)
    return out


def building_changes():
    old = building_cells(False, 0, 0)
    new = building_cells(True, 1, 5)
    ch = {k: v for k, v in new.items() if old.get(k) != v}
    gone = {k: "air" for k in old if k not in new}
    print(f"buildings: {len(ch)} cells change, {len(gone)} old cells no longer built (cleared)", flush=True)
    return {**gone, **ch}


# -- track tunnels ---------------------------------------------------------------------------

def track_changes():
    sys.path.insert(0, str(HERE / "track"))
    import plan as PL
    p = PL.load()
    PL.CULVERTS[:] = []  # the culverts do not change; leave them as built
    carve = {}
    for air in (4, 5):
        PL.TUNNEL_AIR = air
        carve[air] = PL.tunnels_and_culverts(p.surf, p.flat)
    old, new = carve[4], carve[5]
    ch = {k: v for k, v in new.items() if old.get(k) != v}
    left = [k for k in old if k not in new]
    # no barrier or fence left hanging over the longer open approaches
    cut_old = {(x, z) for (x, y, z), b in old.items() if b == "air" and (x, z) in p.surf and y == p.surf[(x, z)][0]}
    cut_new = {(x, z) for (x, y, z), b in new.items() if b == "air" and (x, z) in p.surf and y == p.surf[(x, z)][0]}
    hang = 0
    for k, b in p.above.items():
        if (k[0], k[2]) in cut_new - cut_old and k not in ch:
            ch[k] = "air"
            hang += 1
    print(f"track: {len(ch)} cells change ({hang} barrier cells over the new approaches), "
          f"{len(left)} old tunnel cells not in the new plan (left)", flush=True)
    return ch


# -- writing and putting ---------------------------------------------------------------------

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
    name = f"red_bull_ring_clearance_{tag}_{i}_{j}"
    path = OUT / f"{name}.grid.json"
    path.write_text(json.dumps({"name": name, "origin": [X, Y, Z], "facing": "north", "size": [w, h, d],
                                "palette": pal, "layers": layers}, ensure_ascii=False), encoding="utf-8")
    return path, (X, Y, Z)


def run(*args):
    r = subprocess.run([sys.executable, "-m", "bridge", *args], capture_output=True, text=True, cwd=ROOT,
                       env={**__import__("os").environ, "PYTHONPATH": str(APP)})
    tail = (r.stdout + r.stderr).strip().splitlines()[-2:]
    print("  $", args[0], "|", " / ".join(t[:200] for t in tail), flush=True)
    return r.returncode


def put_all(tag, cells, dry):
    by_tile = {}
    for k, v in cells.items():
        if BX1 <= k[0] <= BX2 and BZ1 <= k[2] <= BZ2:
            by_tile.setdefault(tile_of(k[0], k[2]), {})[k] = v
    bad = []
    for (i, j), cs in sorted(by_tile.items()):
        path, at = write(tag, i, j, cs)
        print(f"{tag} tile {i},{j}: {len(cs)} cells -> {path.name}", flush=True)
        if dry:
            continue
        rel = str(path.relative_to(ROOT))
        at = [str(v) for v in at]
        say = f"Red Bull Ring: riding clearance, {tag} tile {i},{j}"
        run("put", rel, "--at", *at, "--facing", "north", "--say", say, "--by", BY)
        rc = run("compare", rel, "--at", *at, "--facing", "north")
        if rc:
            fix = APP / "out" / f"{path.name.replace('.grid.json', '')}.fix.grid.json"
            if fix.exists():
                run("put", str(fix.relative_to(ROOT)), "--at", *at, "--facing", "north", "--say", say, "--by", BY)
            rc = run("compare", rel, "--at", *at, "--facing", "north")
        if rc:
            bad.append((i, j))
    print(f"{tag}: {len(by_tile)} tiles, left differing: {bad}", flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry", action="store_true")
    ap.add_argument("--only", choices=["buildings", "track"])
    a = ap.parse_args()
    if a.only != "buildings":
        put_all("track", track_changes(), a.dry)
    if a.only != "track":
        put_all("buildings", building_changes(), a.dry)


if __name__ == "__main__":
    main()
