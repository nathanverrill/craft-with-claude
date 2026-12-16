"""Shanghai riding clearance: put the generator fixes into the world (rage-shanghai, finishing pass 2026-12-13).

    BRIDGE_OFFLINE=1 PYTHONPATH=.:builds/shanghai/track python3 -m builds.shanghai.clearance_fix [--dry]

Run from app/ with the server stopped. Three fixes, each made in the generator it comes from,
so a rebuild already has them:

- track/plan.py (rage's), TUNNEL_AIR 4 -> 5: the two service tunnels under the track get 5 of
  air (the floor and ramps one lower, the roof stays under the track). The cached plan
  (track/plan.pickle) gets the new carve too.
- buildings/gen.py (zonex's), GARAGE_DOOR_5: the pit building's garage doors open up to the
  h 6 slab, 5 of air (the h 5 header between the piers goes).
- buildings/gen.py (zonex's), DRUM_LOBBY: the wings' glass drums lose their interior floor
  at 4 m, so the ground storey under the wing is a lobby 7 high (was 3), its doors on the
  paddock side 5 high (were 3).

Each fix is generated with the old and the new value; only the cells that differ are put,
and only where the world still holds the old value (so whatever a later layer put there is
kept). Tile by tile, then each patch is compared and what differs put again (COTA's script).
"""
import argparse
import json
import pickle
import subprocess
import sys
from pathlib import Path

from .buildings import gen
from .buildings import plan as P
from .buildings import tile as T

APP = P.APP
OUT = APP / "out" / "shanghai_clearance"
BY = "rage-shanghai"
TRACK = Path(__file__).resolve().parent / "track"
_TP = []


def track_cells():
    sys.path.insert(0, str(TRACK))
    import plan as TP  # the track plan module (rage's), imported as its tile.py does
    _TP.append(TP)
    p = pickle.loads((TRACK / "plan.pickle").read_bytes())
    TP.TUNNEL_AIR = 4
    old = TP.tunnels_and_culverts(p.surf, p.flat)
    TP.TUNNEL_AIR = 5
    new = TP.tunnels_and_culverts(p.surf, p.flat)
    same = old == p.carve
    print(f"track: old carve {'matches' if same else 'DIFFERS FROM'} the cached plan ({len(old)} vs {len(p.carve)})")
    cells = {k: v for k, v in new.items() if old.get(k) != v}
    gone = [k for k in old if k not in new]
    return cells, old, gone, p, new


def building_cells():
    T.load_ground()
    keep = P.keepout()
    cells, old_of = {}, {}
    for b in T.buildings():
        if b.kind not in ("pit", "wing"):
            continue
        outs = {}
        for flag in (False, True):
            gen.GARAGE_DOOR_5 = flag
            gen.DRUM_LOBBY = flag
            o = gen.build(b)
            outs[flag] = (dict(o.blocks), dict(o.extra)) if o else ({}, {})
        (old, _), (new, extra) = outs[False], outs[True]
        for k in set(old) | set(new):
            a, n = old.get(k), new.get(k, "air")
            if a == n:
                continue
            x, y, z = k
            if not P.in_box(x, z) or y > P.TOP_Y:
                continue
            if (x, z) in keep and not ((x, z) in extra and y >= extra[x, z] - 1):
                continue
            cells[k] = n
            old_of[k] = a
    gen.GARAGE_DOOR_5 = gen.DRUM_LOBBY = True
    return cells, old_of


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
    path = OUT / f"shanghai_clearance_{tag}_{i}_{j}.grid.json"
    path.write_text(json.dumps({"name": f"shanghai-clearance-{tag}-{i}-{j}", "origin": [X, Y, Z], "facing": "north",
                                "size": [w, h, d], "palette": pal, "layers": layers}, ensure_ascii=False),
                    encoding="utf-8")
    return path, (X, Y, Z)


def run(*args):
    r = subprocess.run([sys.executable, "-m", "bridge", *args], capture_output=True, text=True)
    tail = (r.stdout + r.stderr).strip().splitlines()[-2:]
    print("  $", args[0], "|", " / ".join(t[:200] for t in tail), flush=True)
    return r.returncode


def base(b):
    return (b or "air").partition("[")[0]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry", action="store_true")
    a = ap.parse_args()
    P.new_world()
    W = P.world()
    tcells, told, gone, plan, tnew = track_cells()
    print(f"track: {len(tcells)} cells change, {len(gone)} only in the old carve (left as they are)")
    bcells, bold = building_cells()
    print(f"buildings: {len(bcells)} cells change")
    todo = {}
    skipped = 0
    water = 0
    for tag, cells, old in (("track", tcells, told), ("buildings", bcells, bold)):
        for k, v in cells.items():
            now = W.block(*k)
            if base(now) == base(v):
                continue
            if old.get(k) is not None and base(now) != base(old[k]):
                skipped += 1  # a later layer holds this cell: keep it
                continue
            todo.setdefault(tag, {})[k] = v
            if v == "air":
                x, y, z = k
                for n in ((x + 1, y, z), (x - 1, y, z), (x, y, z + 1), (x, y, z - 1), (x, y + 1, z)):
                    if n not in cells and W.block(*n).startswith("water"):
                        water += 1
    print(f"to put: {', '.join(f'{t} {len(c)}' for t, c in todo.items())}; skipped {skipped} held by a later layer; "
          f"water beside new air: {water}")
    if not a.dry:
        plan.carve = tnew
        sys.modules["plan"] = _TP[0]  # the track plan module under the name the pickle uses
        plan.__class__ = _TP[0].Plan
        (TRACK / "plan.pickle").write_bytes(pickle.dumps(plan))
        print("track/plan.pickle: carve updated")
    bad = []
    for tag, cells in todo.items():
        by_tile = {}
        for k, v in cells.items():
            by_tile.setdefault(P.tile_of(k[0], k[2]), {})[k] = v
        for (i, j), cs in sorted(by_tile.items()):
            path, at = write(tag, i, j, cs)
            print(f"{tag} tile {i},{j}: {len(cs)} cells -> {path.name}", flush=True)
            if a.dry:
                continue
            at = [str(v) for v in at]
            say = f"Shanghai: riding clearance, {tag} tile {i},{j}"
            run("put", str(path), "--at", *at, "--facing", "north", "--say", say, "--by", BY)
            rc = run("compare", str(path), "--at", *at, "--facing", "north")
            if rc:
                fix = APP / "out" / f"shanghai_clearance_{tag}_{i}_{j}.fix.grid.json"
                if fix.exists():
                    run("put", str(fix), "--at", *at, "--facing", "north", "--say", say, "--by", BY)
                rc = run("compare", str(path), "--at", *at, "--facing", "north")
            if rc:
                bad.append((tag, i, j))
    print("left differing:", bad)


if __name__ == "__main__":
    main()
