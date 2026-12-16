"""Derive a corrected stretch of a circuit's centre line from F1 timing positions.

Where a circuit's lap was chained from public roads and the race really runs elsewhere (a car
park at Albert Park, a barriered arc at Las Vegas), the F1 positions show the way the cars go.
This finds the stretch around a lap distance where our line and the positions part by more than
a threshold, takes the median path of every fitted car through it, blends it into our line at
both ends, and writes it to app/builds/<slug>/reroute.json, which the circuit's track plan
splices in (bridge/reroute.py). The positions are F1's reference path, a few metres either way:
--shift moves the stretch that many metres back toward our old line (most in the middle, none
at the ends), for a path known to hug one side of the road.

Run from the repo root with PYTHONPATH=app:
    python3 app/generators/openf1_reroute.py <slug> <lap_m> [--shift M] [--threshold M] [--from M --to M] [--dry]

Then, from app/, with the circuit's track plan rebuilt (its plan.py splices the stretch in) and
the plan it replaced kept as track/plan.before_reroute.pickle:
    python3 generators/openf1_reroute.py merge <slug>     # new plan near the stretch, old elsewhere
    python3 generators/openf1_reroute.py restore <slug>   # the old corridor back to its ground
    then the circuit's own track/tile.py for each tile `merge` lists.
`merge` keeps the plan the same as what is built everywhere more than REGION_M from the stretch
(a longer lap shifts kerb colours and run-off ends along the rest of it). `restore` lays the
circuit's own ground (its ground/gen.py) back on columns the old corridor used and the new one
does not, and clears what the track left standing there.

Needs the circuit's f1_frame (openf1_align.py) and its sessions' laps cached (openf1.py).
Position data: OpenF1 (openf1.org), CC BY-NC-SA 4.0; kept out of the public repo.
"""
from __future__ import annotations

import json
import math
import os
import statistics
import sys
from pathlib import Path

APP = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(APP))
sys.path.insert(0, str(APP / "generators"))

from bridge import reroute  # noqa: E402
from bridge.f1frame import F1Frame  # noqa: E402
from openf1_align import Grid, frame, load_traces, resample, to_xz  # noqa: E402

BLEND_M = 15      # metres at each end over which the stretch eases from our line to the F1 path
MARGIN_M = 20     # metres added at each end beyond where the two agree again
SMOOTH_M = 3      # half-window of the final smoothing, metres


def smoothstep(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


def lap_line(slug):
    _, fr = frame(slug)
    pts = json.loads((APP / "out" / "geo" / f"{slug}.lap_points.json").read_text())
    line = [to_xz(fr, lat, lon) for lat, lon in pts]
    length = sum(abs(line[i + 1] - line[i]) for i in range(len(line) - 1)) + abs(line[0] - line[-1])
    return resample(line, int(length)), length


def car_paths(slug):
    f, _ = frame(slug)
    ff = F1Frame.from_dict(f["f1_frame"])
    out = []
    for _, _, rows in load_traces(f["f1_frame"]["fitted_from_sessions"]):
        pts = []
        for r in rows:
            x, _, z = ff.to_world(r["x"], r["y"])
            pts.append(complex(x, z))
        out.append(pts)
    return out


def stretch_bounds(dev, k0, threshold):
    n = len(dev)
    if dev[k0] <= threshold:
        near = [k for k in range(k0 - 60, k0 + 61) if dev[k % n] > threshold]
        if not near:
            raise SystemExit(f"our line and the positions agree within {threshold} m around {k0} m")
        k0 = min(near, key=lambda k: abs(k - k0)) % n
    a = k0
    while dev[(a - 1) % n] > 2.0 and k0 - a < n // 4:
        a -= 1
    b = k0
    while dev[(b + 1) % n] > 2.0 and b - k0 < n // 4:
        b += 1
    return a - MARGIN_M, b + MARGIN_M


def sub_path(path, p_from, p_to, n):
    """The part of one car's lap from the point nearest p_from to the point nearest p_to."""
    ia = min(range(len(path)), key=lambda i: abs(path[i] - p_from))
    ib = min(range(len(path)), key=lambda i: abs(path[i] - p_to))
    seg = path[ia:ib + 1] if ib > ia else path[ia:] + path[:ib + 1]
    if len(seg) < 3 or abs(seg[0] - p_from) > 15 or abs(seg[-1] - p_to) > 15:
        return None
    return resample(seg, n, closed=False)


def main(slug, lap_m, shift=0.0, threshold=4.0, dry=False, bounds=None):
    dense, length = lap_line(slug)
    n = len(dense)
    cars = car_paths(slug)
    pooled = Grid([p for c in cars for p in c])
    dev = [pooled.nearest(p)[0] for p in dense]
    a, b = bounds if bounds else stretch_bounds(dev, int(lap_m) % n, threshold)
    ours = [dense[k % n] for k in range(a, b + 1)]
    m = len(ours)
    subs = [s for s in (sub_path(c, ours[0], ours[-1], m) for c in cars) if s]
    if len(subs) < 3:
        raise SystemExit(f"only {len(subs)} cars cover {a}..{b} m")
    f1 = [complex(statistics.median(s[k].real for s in subs), statistics.median(s[k].imag for s in subs))
          for k in range(m)]
    new = []
    for k in range(m):
        w = smoothstep(min(k, m - 1 - k) / BLEND_M)
        p = ours[k] + w * (f1[k] - ours[k])
        if shift:
            v = ours[k] - p
            d = abs(v)
            if d > 1e-6:
                p += v / d * min(shift * w, d)
        new.append(p)
    h = SMOOTH_M
    smooth = [new[k] if k < h or k >= m - h else sum(new[k - h:k + h + 1]) / (2 * h + 1) for k in range(m)]
    spread = statistics.median(max(abs(s[k] - f1[k]) for s in subs) for k in range(m))
    moved = max(abs(smooth[k] - ours[k]) for k in range(m))
    new_len = sum(abs(smooth[k + 1] - smooth[k]) for k in range(m - 1))
    f, _ = frame(slug)
    entry = {"from_s": a, "to_s": b, "points": [[round(p.real, 2), round(p.imag, 2)] for p in smooth],
             "cars": len(subs), "sessions": f["f1_frame"]["fitted_from_sessions"], "shift_m": shift,
             "moved_max_m": round(moved, 1), "length_m": round(new_len, 1), "old_length_m": m - 1,
             "car_spread_median_m": round(spread, 1),
             "source": "median of the fitted cars' OpenF1 positions (openf1.org, CC BY-NC-SA 4.0) "
                       "through the f1_frame; generators/openf1_reroute.py"}
    print(f"{slug}: stretch {a}..{b} m of {length:.0f}; {len(subs)} cars (spread {spread:.1f} m); "
          f"moved up to {moved:.1f} m; {m - 1} m becomes {new_len:.1f} m" + (" (dry)" if dry else ""))
    if dry:
        return entry
    path = reroute.path_for(slug)
    old = json.loads(path.read_text()) if path.exists() else {"stretches": []}
    keep = [s for s in old["stretches"] if s["to_s"] < a or s["from_s"] > b]
    path.write_text(json.dumps({"stretches": sorted(keep + [entry], key=lambda s: s["from_s"])}, indent=1))
    return entry


REGION_M = 45      # metres either side of the old and new stretch where the new plan is taken
SLOPE_BAND = 10    # blocks beyond the old corridor its slopes reached
TRACK_LEFT = ("gray_concrete", "black_concrete", "white_concrete", "red_concrete", "light_gray_concrete",
              "orange_concrete", "smooth_stone", "smooth_stone_slab", "stone", "gravel", "andesite_wall",
              "iron_bars", "black_wool", "red_wool", "white_wool", "blue_wool", "verdant_froglight", "dirt",
              "grass_block", "coarse_dirt", "rooted_dirt", "podzol", "moss_block", "sand", "dirt_path",
              "polished_andesite", "andesite", "tyre", "black_concrete_powder", "short_grass", "tall_grass")


def _circuit(slug):
    import importlib.util
    os.chdir(APP)
    for d in (f"builds/{slug}/track",):
        if d not in sys.path:
            sys.path.insert(0, str(APP / d))
    import plan as PL  # noqa: the circuit's track plan
    import tile as TL  # noqa: the circuit's track tiles
    spec = importlib.util.spec_from_file_location(f"{slug}_ground", APP / f"builds/{slug}/ground/gen.py")
    return PL, TL, spec


def _cols(p):
    return set(p.surf) | {(k[0], k[2]) for k in p.above} | {(k[0], k[2]) for k in getattr(p, "cut", {})}


def _region(slug, lap_xz):
    pts = lap_xz()
    cells = set()
    for st in reroute.load(slug):
        a, b = st["points"][0], st["points"][-1]
        ia = min(range(len(pts)), key=lambda i: (pts[i][0] - a[0]) ** 2 + (pts[i][1] - a[1]) ** 2)
        ib = min(range(len(pts)), key=lambda i: (pts[i][0] - b[0]) ** 2 + (pts[i][1] - b[1]) ** 2)
        for x, z in [tuple(q) for q in st["points"]] + pts[ia:ib + 1]:
            for dx in range(-REGION_M, REGION_M + 1):
                for dz in range(-REGION_M, REGION_M + 1):
                    if dx * dx + dz * dz <= REGION_M * REGION_M:
                        cells.add((math.floor(x) + dx, math.floor(z) + dz))
    return cells


def merge(slug):
    import pickle
    PL, TL, _ = _circuit(slug)
    from line import lap_xz
    old = pickle.loads((PL.HERE / "plan.before_reroute.pickle").read_bytes())
    new = PL.load()
    region = _region(slug, lap_xz)
    def col(k):
        return (k[0], k[1]) if len(k) == 2 else (k[0], k[2])
    for name, nv in vars(new).items():
        ov = getattr(old, name, None)
        if isinstance(nv, dict) and isinstance(ov, dict) and all(isinstance(k, tuple) and len(k) in (2, 3)
                                                                  for k in list(nv)[:50] + list(ov)[:50]):
            setattr(new, name, {**{k: v for k, v in ov.items() if col(k) not in region},
                                **{k: v for k, v in nv.items() if col(k) in region}})
        elif isinstance(nv, set) and isinstance(ov, set) and all(isinstance(k, tuple) and len(k) in (2, 3)
                                                                 for k in list(nv)[:50] + list(ov)[:50]):
            setattr(new, name, {k for k in ov if col(k) not in region} | {k for k in nv if col(k) in region})
    PL.CACHE.write_bytes(pickle.dumps(new))
    diff = {c for c in set(old.surf) | set(new.surf) if old.surf.get(c) != new.surf.get(c)}
    for name in ("above", "cut"):
        o, n = getattr(old, name, {}), getattr(new, name, {})
        diff |= {(k[0], k[2]) for k in set(o) | set(n) if o.get(k) != n.get(k)}
    tiles = sorted({TL.tile_of(*c) for c in diff})
    print(f"{slug}: plan merged ({len(region)} columns from the new plan); {len(diff)} columns differ; tiles {tiles}")
    return tiles


def restore(slug):
    import pickle
    PL, TL, spec = _circuit(slug)
    from line import lap_xz
    old = pickle.loads((PL.HERE / "plan.before_reroute.pickle").read_bytes())
    new = PL.load()
    region = _region(slug, lap_xz)
    oc, nc = _cols(old), _cols(new)
    gone = {c for c in oc - nc if c in region}
    band = set(gone)
    for x, z in gone:
        for dx in range(-SLOPE_BAND, SLOPE_BAND + 1):
            for dz in range(-SLOPE_BAND, SLOPE_BAND + 1):
                band.add((x + dx, z + dz))
    band = {c for c in band if c in region and c not in nc}
    old_above = {}
    for k, b in old.above.items():
        if (k[0], k[2]) in gone:
            old_above[k] = b
    gen = importlib_module(spec)
    tiles = sorted({TL.tile_of(*c) for c in gone})
    total = 0
    for i, j in tiles:
        x1, z1, x2, z2 = TL.tile_box(i, j)
        cols = {c for c in band if x1 <= c[0] <= x2 and z1 <= c[1] <= z2}
        if not cols:
            continue
        p, ground, plants, *_ = gen.build(i, j)
        bdist = getattr(p, "bdist", {})
        surf = {c: p.surf[c] for c in cols if c in p.surf and c not in p.bld and bdist.get(c, 99) > 1}
        ys = [y for y in surf.values()] + [k[1] for k in old_above if x1 <= k[0] <= x2 and z1 <= k[2] <= z2]
        lo, hi = max(-60, min(ys) - 16), min(316, max(ys) + 16)
        name = f"{slug}_reroute_restore_{i}_{j}"
        at, origin = _read_cube(name, x1, z1, x2, z2, lo, hi)
        cells = {}
        for (x, y, z), b in ground.items():
            c = (x, z)
            if c in surf and b != "air" and y >= lo:
                cells[x, y, z] = b
        for (x, y, z), b in plants.items():
            if (x, z) in surf and y == surf[x, z] + 1:
                cells[x, y, z] = b
        for (x, z), s in surf.items():
            for y in range(s + 1, min(hi, s + 13) + 1):
                if (x, y, z) in cells:
                    continue
                now = at(x, y, z).split("[")[0]
                if now != "air" and ((x, y, z) in old_above or now in TRACK_LEFT or now.endswith("_wall")):
                    cells[x, y, z] = "air"
        clean, line = _put_and_check(name, cells, (x1, z1, x2, z2), lo, hi, origin,
                                       f"{slug}: old corridor restored after reroute, tile {i},{j}")
        total += len(cells)
        print(f"tile {i},{j}: {len(surf)} columns, {len(cells)} cells | {line}", flush=True)
    print(f"{slug}: {len(gone)} old corridor columns ({len(band)} with its slopes) restored over {len(tiles)} tiles; "
          f"{total} cells")


def _bridge(*args, check=False):
    import subprocess
    r = subprocess.run([sys.executable, "-m", "bridge", *args], cwd=APP.parent, capture_output=True, text=True,
                       env={**os.environ, "PYTHONPATH": str(APP)})
    if check and r.returncode:
        raise SystemExit(f"bridge {args[0]} failed: {r.stdout[-400:]} {r.stderr[-400:]}")
    return r


def _offline():
    return os.environ.get("BRIDGE_OFFLINE") == "1"


def _loaded(x1, z1, x2, z2):
    import time
    if _offline():
        return
    pts = [(x1, z1), (x2, z1), (x1, z2), (x2, z2), ((x1 + x2) // 2, (z1 + z2) // 2)]
    for _ in range(90):
        if all("passed" in _bridge("cmd", f"execute if loaded {x} 0 {z}").stdout for x, z in pts):
            return
        time.sleep(2)


def _read_cube(name, x1, z1, x2, z2, lo, hi):
    """What a box holds now: (at(x, y, z), origin), its chunks held loaded while it is saved."""
    from bridge import ledger
    from bridge.cube import read_grid
    W, D = x2 - x1 + 1, z2 - z1 + 1
    origin = [x1 + W // 2, lo, z2]
    if not _offline():
        _bridge("cmd", f"forceload add {x1} {z1} {x2} {z2}", check=True)
        _loaded(x1, z1, x2, z2)
        _bridge("cmd", f"forceload remove {x1} {z1} {x2} {z2}")
        _bridge("cmd", "save-all flush")
    _bridge("cube", "--at", *map(str, origin), "--facing", "north", "--size", str(W), str(hi - lo + 1), str(D),
            "--name", name + "_now", check=True)
    _, now = read_grid(json.loads((APP / "out" / f"{ledger.slug(name + '_now')}.grid.json").read_text()))
    return (lambda x, y, z: now.get((x - origin[0], y - lo, z2 - z), "air")), origin


def _put_and_check(name, cells, box, lo, hi, origin, say):
    """Put a sparse grid (unnamed cells kept), compare, put the differences again until clean."""
    from bridge import ledger
    from bridge.cube import to_grid
    x1, z1, x2, z2 = box
    local = {(x - origin[0], y - lo, z2 - z): b for (x, y, z), b in cells.items()
             if lo <= y <= hi and x1 <= x <= x2 and z1 <= z <= z2}
    grid = to_grid((x2 - x1 + 1, hi - lo + 1, z2 - z1 + 1), local, name=name, origin=origin, facing="north")
    path = APP / "out" / f"{name}.grid.json"
    path.write_text(json.dumps(grid, ensure_ascii=False), encoding="utf-8")
    rel = str(path.relative_to(APP.parent))
    at = ["--at", *map(str, origin), "--facing", "north"]
    if not _offline():
        _bridge("cmd", f"forceload add {x1} {z1} {x2} {z2}", check=True)
    clean, line = False, ""
    try:
        _loaded(x1, z1, x2, z2)
        _bridge("put", rel, *at, "--say", say, "--by", "openf1-reroute")
        for attempt in range(4):
            c = _bridge("compare", rel, *at)
            line = (c.stdout.strip().splitlines() or [""])[0] + (f" (+{attempt} fix)" if attempt else "")
            if c.returncode == 0 and "as wanted" in c.stdout and "differ" not in c.stdout.split("\n")[0]:
                clean = True
                break
            fix = APP / "out" / f"{ledger.slug(name)}.fix.grid.json"
            if not fix.exists():
                break
            _bridge("put", str(fix.relative_to(APP.parent)), *at, "--say", say, "--by", "openf1-reroute")
    finally:
        if not _offline():
            _bridge("cmd", f"forceload remove {x1} {z1} {x2} {z2}")
    return clean, line


def importlib_module(spec):
    import importlib.util
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


if __name__ == "__main__":
    args = sys.argv[1:]
    if args[0] in ("merge", "restore"):
        (merge if args[0] == "merge" else restore)(args[1])
        raise SystemExit
    opt = lambda k, d: float(args[args.index(k) + 1]) if k in args else d
    bounds = (int(opt("--from", 0)), int(opt("--to", 0))) if "--from" in args else None
    main(args[0], float(args[1]), shift=opt("--shift", 0.0), threshold=opt("--threshold", 4.0), dry="--dry" in args,
         bounds=bounds)
