"""Las Vegas riding clearance: put the generator fixes into the world (rage-las_vegas, 2026-12-13).

    BRIDGE_OFFLINE=1 PYTHONPATH=. python3 builds/las_vegas/clearance_fix.py plan    # what would change
    BRIDGE_OFFLINE=1 PYTHONPATH=. python3 builds/las_vegas/clearance_fix.py put     # put it, then compare

Run from app/. The finishing pass changed the generators so what a rider passes under leaves 5
blocks of air (WORLD_CONFIG.md, "Room to ride under"):

- track/plan.py (rage): a footbridge deck clears the highest surface anywhere under the bridge
  (`BRIDGE_OVER_ALL`, `GROUND_SLACK`), not only the race road: decks 1 to 3 higher. The piers and
  the lights under each deck edge (track/lights.py) follow the deck.
- buildings/landmarks.py (keralis): footbridges off the lap from the highest ground under their
  whole width (`FOOT_SLACK`); keralis's halves of the bridges over the lap follow rage's deck;
  the Sphere's low overhang ring closed in its dark base (`SPHERE_SKIRT`); the Grand Prix Plaza's
  pit-front canopy and its light line 6 over the apron (`GPP_CANOPY_OVER`).
- buildings/gen.py (keralis): shop awnings (`AWNING_AIR`) and porte-cocheres (`CANOPY_AIR`).

A rebuild from the generators already has all of it. This builds the changed pieces twice, with
the old values and the new, and puts only the cells that differ (removed cells become air), so
nothing else placed since is touched. A cell is left alone, and listed, where the world holds
something other than what the old build put there (a later pass changed it); a new cell is not
put over a light source or another build's block. Then each patch is compared and the
differences put again.
"""
import json
import os
import pickle
import subprocess
import sys
from collections import Counter, defaultdict
from pathlib import Path

APP = Path(__file__).resolve().parents[2]
ROOT = APP.parent
LV = APP / "builds/las_vegas"
OUT = APP / "out/las_vegas_clearance"
BY = "rage-las_vegas"
F = json.load(open(LV / "frame.json"))
BX1, BZ1, BX2, BZ2 = F["world_box"]
TILE = 128
LIGHTS = ("lantern", "froglight", "sea_lantern", "glowstone", "shroomlight", "end_rod", "redstone_lamp",
          "campfire", "torch", "candle", "beacon", "jack_o_lantern")
ENV = {**os.environ, "BRIDGE_OFFLINE": "1", "PYTHONPATH": str(APP)}


def is_light(b):
    return any(k in b for k in LIGHTS)


# -- rage's track: footbridge decks ---------------------------------------------------------------

def track_cells(over_all):
    """{(x, y, z): block} of the track plan's structures and lights with the old or new deck rule."""
    code = (
        "import pickle, sys; import plan as PL, lights as LI; "
        f"PL.BRIDGE_OVER_ALL = {over_all!r}; p = PL.build_plan(verbose=False); "
        "c = dict(p.above); c.update(LI.lights(p)); "
        "sys.stdout.buffer.write(pickle.dumps((c, p.decks, p.surf)))")
    r = subprocess.run([sys.executable, "-c", code], cwd=LV / "track", capture_output=True,
                       env={**ENV, "PYTHONPATH": f"{APP}:{LV / 'track'}"}, check=True)
    return pickle.loads(r.stdout)


# -- keralis's buildings: the pieces the fix changes ------------------------------------------------

ROUNDS = {  # the values the world held before each round, so a round puts only what it changes
    "original": {"gen": {"AWNING_AIR": 0, "CANOPY_AIR": 0, "CANOPY_LIFT": {}, "TOWER_CORE_AIR": 0},
                 "landmarks": {"SPHERE_SKIRT": 0, "SKIRT_DEEP": 0, "FOOT_SLACK": 0, "GPP_CANOPY_OVER": False},
                 "track": False},
    # round 1 (put 2026-12-13): decks, awnings, canopies, Plaza canopy, a shallow Sphere skirt
    "round1": {"gen": {"CANOPY_LIFT": {}, "TOWER_CORE_AIR": 0}, "landmarks": {"SKIRT_DEEP": 0}, "track": True},
}
BASE = os.environ.get("LV_CLEARANCE_BASE", "original")  # a rebuilt world from the old generators: original
OLD = ROUNDS[BASE]


def building_cells(which, plan_path):
    """{piece key: {(x, y, z): block}} as the tile pass places them (its delta, box, keep-out)."""
    code = (
        "import pickle, sys, json; sys.path.insert(0, '.'); "
        "from builds.las_vegas.clearance_fix import _buildings; "
        f"sys.stdout.buffer.write(pickle.dumps(_buildings({which!r}, {str(plan_path)!r})))")
    r = subprocess.run([sys.executable, "-c", code], cwd=APP, capture_output=True, env=ENV)
    if r.returncode:
        sys.stderr.write(r.stderr.decode()[-3000:])
        raise SystemExit("composing the buildings failed")
    return pickle.loads(r.stdout)


def _buildings(which, plan_path):
    from builds.las_vegas.buildings import gen, landmarks as L, plan as P, tile as T
    P.RAGE_PLAN = Path(plan_path)
    if which == "old":
        for k, v in OLD["gen"].items():
            setattr(gen, k, v)
        for k, v in OLD["landmarks"].items():
            setattr(L, k, v)
    dl = T.deltas()
    keep = P.keepout()
    res = {}
    for b in T.buildings():
        if b.kind in ("footbridge", "sphere", "gpp"):
            pass
        elif b.kind != "building":
            continue
        o = T.blocks_of(b)
        if o is None:
            continue
        if b.kind == "building" and o.style not in ("canopy", "low", "tower"):
            continue
        k = T.kstr(b)
        dlt = 0 if o.elevated else dl.get(k, "missing")
        if dlt is None or dlt == "missing":
            continue  # never placed (under the sea, or not surveyed)
        cells = {}
        for (x, y, z), blk in o.blocks.items():
            if not P.in_box(x, z) or ((x, z) in keep and not o.elevated):
                continue
            yy = y + dlt
            if yy > P.CUT_Y or yy < -60:
                continue
            cells[x, yy, z] = blk
        res[(b.key, b.kind, o.style)] = cells
    return res


# -- the diff, checked against the world -------------------------------------------------------------

def columns(cols, lo, hi):
    """{(x, z): {y: block}} read from the saved world through `bridge column`."""
    import re
    out = {}
    cols = sorted(cols)
    for i in range(0, len(cols), 400):
        part = cols[i:i + 400]
        r = subprocess.run([sys.executable, "-m", "bridge", "column", "--top", str(hi), "--bottom", str(lo),
                            *[str(v) for c in part for v in c]], cwd=ROOT, capture_output=True, text=True, env=ENV)
        for line in r.stdout.splitlines():
            m = re.match(r"(-?\d+) (-?\d+): (.*)", line)
            if not m:
                continue
            col = {}
            for seg in m[3].split("; "):
                rng, _, blk = seg.partition(" ")
                k = rng.find("-", 1)
                a, b = (int(rng[:k]), int(rng[k + 1:])) if k > 0 else (int(rng), int(rng))
                for y in range(min(a, b), max(a, b) + 1):
                    col[y] = blk
            out[int(m[1]), int(m[2])] = col
    return out


def base(b):
    return b.partition("[")[0]


def diff(old, new, label, want, report):
    """Add to want the cells that change from old to new: removed ones to air."""
    for k in set(old) | set(new):
        a, b = old.get(k), new.get(k)
        if a == b:
            continue
        want.setdefault(k, []).append((label, a, b if b is not None else "air"))


def plan():
    OUT.mkdir(parents=True, exist_ok=True)
    print("track plan, old and new deck rule ...", flush=True)
    t_old, d_old, _ = track_cells(OLD["track"])
    t_new, d_new, _ = track_cells(True)
    for a, b in zip(d_old, d_new):
        if a[2] != b[2]:
            print(f"  way {a[0]}: deck {a[2]} -> {b[2]}")
    # the two plans, for keralis's pieces that read rage's decks
    for which, over in (("old", OLD["track"]), ("new", True)):
        code = (f"import pickle, plan as PL; PL.BRIDGE_OVER_ALL = {over!r}; p = PL.build_plan(verbose=False); "
                f"open({str(OUT / f'plan_{which}.pickle')!r}, 'wb').write(pickle.dumps(p))")
        subprocess.run([sys.executable, "-c", code], cwd=LV / "track", check=True,
                       env={**ENV, "PYTHONPATH": f"{APP}:{LV / 'track'}"})
    print("buildings, old and new ...", flush=True)
    b_old = building_cells("old", OUT / "plan_old.pickle")
    b_new = building_cells("new", OUT / "plan_new.pickle")
    want = {}
    report = Counter()
    diff(t_old, t_new, "track footbridges", want, report)
    for key in set(b_old) | set(b_new):
        diff(b_old.get(key, {}), b_new.get(key, {}), f"{key[1]}/{key[2]}", want, report)
    by_piece = Counter()
    for k, v in want.items():
        for label, a, b in v:
            by_piece[label] += 1
    print("changed cells by piece:", dict(by_piece))
    # check against the world
    cols = {(x, z) for (x, y, z) in want}
    ys = [y for (x, y, z) in want]
    world = columns(cols, min(ys) - 1, max(ys) + 1)
    put, skipped = {}, []
    lights_before = lights_after = 0
    for k, v in want.items():
        x, y, z = k
        now = world.get((x, z), {}).get(y, "air")
        olds = {a for _, a, _ in v}
        new = v[-1][2]
        if len(v) > 1:  # two pieces disagree at one cell: a block wins over air
            blocks = [b for _, _, b in v if b != "air"]
            new = blocks[-1] if blocks else "air"
        was = [a for a in olds if a is not None]
        if was and base(now) not in {base(a) for a in was} and now != "air":
            skipped.append((k, "world has " + now, v))
            continue
        if not was and now != "air" and base(now) != base(new):
            if is_light(now) or not any(s in now for s in ("grass", "flower", "bush", "fern", "petals", "leaf_litter")):
                skipped.append((k, "in the way: " + now, v))
                continue
        lights_before += is_light(now)
        lights_after += is_light(new)
        put[k] = new
    print(f"{len(put)} cells to put, {len(skipped)} left (the world differs); light blocks {lights_before} -> {lights_after}")
    for s in skipped[:30]:
        print("   left", s)
    (OUT / f"put_{BASE}.pickle").write_bytes(pickle.dumps(put))
    (OUT / "skipped.json").write_text(json.dumps([[list(k), w, [list(map(str, t)) for t in v]] for k, w, v in skipped]))
    return put


def tiles_of(cells):
    per = defaultdict(dict)
    for (x, y, z), b in cells.items():
        per[(x - BX1) // TILE, (z - BZ1) // TILE][x, y, z] = b
    return per


def write_grid(name, cells):
    from bridge.cube import to_grid
    xs = [c[0] for c in cells]
    ys = [c[1] for c in cells]
    zs = [c[2] for c in cells]
    x1, x2, lo, hi, z1, z2 = min(xs), max(xs), min(ys), max(ys), min(zs), max(zs)
    W, H, D = x2 - x1 + 1, hi - lo + 1, z2 - z1 + 1
    origin = [x1 + W // 2, lo, z2]
    local = {(x - origin[0], y - lo, z2 - z): b for (x, y, z), b in cells.items()}
    path = OUT / f"{name}.grid.json"
    path.write_text(json.dumps(to_grid((W, H, D), local, name=name, origin=origin, facing="north"),
                               ensure_ascii=False), encoding="utf-8")
    return path, origin


def bridge(*args):
    return subprocess.run([sys.executable, "-m", "bridge", *args], cwd=ROOT, capture_output=True, text=True, env=ENV)


def put_all():
    put = pickle.loads((OUT / f"put_{BASE}.pickle").read_bytes())
    for (i, j), cells in sorted(tiles_of(put).items()):
        name = f"lv_clearance_{i}_{j}" if BASE == "original" else f"lv_clearance_{BASE}_{i}_{j}"
        path, origin = write_grid(name, cells)
        rel = str(path.relative_to(ROOT))
        at = ["--at", *map(str, origin), "--facing", "north"]
        say = f"Las Vegas Strip Circuit: riding clearance fix tile {i},{j}"
        r = bridge("put", rel, *at, "--say", say, "--by", BY)
        if r.returncode:
            print(r.stdout[-500:], r.stderr[-500:])
        c = bridge("compare", rel, *at)
        first = (c.stdout.strip().splitlines() or [""])[0]
        if c.returncode:
            fix = APP / "out" / f"{name}.fix.grid.json"
            if fix.exists():
                bridge("put", str(fix.relative_to(ROOT)), *at, "--say", say, "--by", BY)
                c = bridge("compare", rel, *at)
                first = (c.stdout.strip().splitlines() or [""])[0]
        print(f"tile {i},{j}: {len(cells)} cells | {first}", flush=True)


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "plan"
    if cmd == "plan":
        plan()
    elif cmd == "put":
        put_all()
