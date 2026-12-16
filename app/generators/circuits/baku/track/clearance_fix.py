"""Baku track: the riding-clearance pass (rage-baku, finishing pass).

Run from app/:
    PYTHONPATH=.:builds/baku/track python3 builds/baku/track/clearance_fix.py [--put]

The plan (plan.py) now lifts the footbridge deck over the highest ground anywhere under it,
not only the track: the street past its north end stood a block above the track and had 4 of
air. This rebuilds the plan, compares its structures with the cached plan the tiles were built
from, puts only the cells that changed (never whole track tiles: buildings stand over some),
and saves the new plan as the cache so a rebuild of the tiles keeps the fix.
"""
import json
import pickle
import subprocess
import sys
from pathlib import Path

import plan as PL
from bridge import cube

APP = Path(__file__).resolve().parents[3]
OUT = APP / "out"


def bridge(*args):
    r = subprocess.run([sys.executable, "-m", "bridge", *args], cwd=APP, capture_output=True, text=True)
    return r.returncode, (r.stdout + r.stderr).strip()


def grid_of(cells, name):
    xs, ys, zs = [c[0] for c in cells], [c[1] for c in cells], [c[2] for c in cells]
    x0, x1, y0, y1, z0, z1 = min(xs), max(xs), min(ys), max(ys), min(zs), max(zs)
    w, h, d = x1 - x0 + 1, y1 - y0 + 1, z1 - z0 + 1
    X, Y, Z = x0 + w // 2, y0, z1
    g = cube.to_grid((w, h, d), {(x - X, y - Y, Z - z): b for (x, y, z), b in cells.items()},
                     name=name, origin=[X, Y, Z], facing="north")
    path = OUT / f"{name.replace('-', '_')}.grid.json"
    path.write_text(json.dumps(g), encoding="utf-8")
    return path, [str(X), str(Y), str(Z)], (x0, z0, x1, z1)


def main():
    put = "--put" in sys.argv
    old = pickle.loads(PL.CACHE.read_bytes())
    new = PL.build_plan()
    delta = {c: b for c, b in new.above.items() if old.above.get(c) != b}
    delta.update({c: "air" for c in old.above if c not in new.above})
    print(f"{len(delta)} structure cells change; surface columns changed: "
          f"{sum(1 for c in new.surf if old.surf.get(c) != new.surf[c])}")
    if not put or not delta:
        return
    path, at, (x0, z0, x1, z1) = grid_of(delta, "baku-clearfix-track")
    for x in range(x0 // 16 * 16, x1 + 1, 16):
        for z in range(z0 // 16 * 16, z1 + 1, 16):
            bridge("cmd", f"forceload add {x} {z}")
    try:
        say = "Baku City Circuit: 5 blocks to ride under, the footbridge by the pit entry"
        bridge("put", str(path), "--at", *at, "--facing", "north", "--say", say, "--by", "rage-baku")
        rc, txt = bridge("compare", str(path), "--at", *at, "--facing", "north")
        print("compare:", "clean" if rc == 0 else txt.splitlines()[-1][:200])
    finally:
        for x in range(x0 // 16 * 16, x1 + 1, 16):
            for z in range(z0 // 16 * 16, z1 + 1, 16):
                bridge("cmd", f"forceload remove {x} {z}")
    PL.CACHE.write_bytes(pickle.dumps(new))


if __name__ == "__main__":
    main()
