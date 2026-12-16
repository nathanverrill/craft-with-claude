"""Baku buildings: a one-off clearance patch after clearance_fix.py (rage-baku, finishing pass).

    python3 -m builds.baku.buildings.clearance_patch [--put]   (from app/, after the buildings pass)

The generator keeps 5 of air under a cornice over the ground *as planned*; in the north edge
band the buildings were lifted whole onto the eased ground and a few pavements beside them ended
up higher than planned, so 11 short cornice runs (43 upside-down stairs) sat 2 to 4 blocks over
the pavement. They are taken off here. And one lintel of a passage at x 24199..24201 z 4490,
held low by its building's height, is raised a block (the stone above it becomes the lintel).
Run after the buildings pass on any rebuild; it also takes these cells out of the tile grids.
"""
import json
import subprocess
import sys
from pathlib import Path

from bridge import cube

HERE = Path(__file__).resolve().parent
APP = HERE.parents[2]
CELLS = [[21799, 100, 4092, "air"], [21799, 100, 4093, "air"], [21799, 100, 4094, "air"], [21799, 100, 4095, "air"], [21801, 100, 4096, "air"], [21802, 100, 4096, "air"], [21803, 100, 4096, "air"], [21805, 100, 4095, "air"], [21806, 100, 4095, "air"], [21807, 100, 4095, "air"], [21808, 100, 4095, "air"], [21821, 97, 4081, "air"], [21821, 97, 4082, "air"], [21821, 97, 4083, "air"], [21821, 97, 4084, "air"], [21821, 97, 4085, "air"], [22448, 77, 4031, "air"], [22449, 77, 4031, "air"], [22450, 77, 4031, "air"], [22488, 77, 4020, "air"], [22489, 77, 4020, "air"], [22490, 77, 4020, "air"], [22491, 77, 4020, "air"], [22505, 78, 4025, "air"], [22505, 78, 4026, "air"], [22505, 78, 4027, "air"], [22505, 78, 4028, "air"], [22505, 78, 4029, "air"], [22506, 78, 4030, "air"], [22506, 78, 4031, "air"], [22506, 78, 4032, "air"], [22506, 78, 4033, "air"], [22520, 78, 4028, "air"], [22520, 78, 4029, "air"], [22520, 78, 4030, "air"], [22520, 78, 4031, "air"], [22520, 78, 4032, "air"], [22802, 71, 3983, "air"], [22803, 71, 3983, "air"], [22804, 71, 3983, "air"], [23343, 79, 4030, "air"], [23344, 79, 4030, "air"], [23345, 79, 4030, "air"], [24199, 88, 4490, "air"], [24199, 89, 4490, "cut_sandstone"], [24200, 88, 4490, "air"], [24200, 89, 4490, "cut_sandstone"], [24201, 88, 4490, "air"], [24201, 89, 4490, "cut_sandstone"]]


def main():
    cells = {tuple(c[:3]): c[3] for c in CELLS}
    xs, ys, zs = [c[0] for c in cells], [c[1] for c in cells], [c[2] for c in cells]
    x0, y0, z1 = min(xs), min(ys), max(zs)
    w, h, d = max(xs) - x0 + 1, max(ys) - y0 + 1, z1 - min(zs) + 1
    X = x0 + w // 2
    g = cube.to_grid((w, h, d), {(x - X, y - y0, z1 - z): b for (x, y, z), b in cells.items()},
                     name="baku-clearance-patch", origin=[X, y0, z1], facing="north")
    path = APP / "out/baku_clearance_patch.grid.json"
    path.write_text(json.dumps(g))
    if "--put" not in sys.argv:
        return print(path)
    for (x, y, z) in cells:  # small and scattered: hold each chunk while it is put
        subprocess.run([sys.executable, "-m", "bridge", "cmd", f"forceload add {x} {z}"], cwd=APP, capture_output=True)
    try:
        for args in (["put", str(path), "--say", "Baku City Circuit: 5 blocks to ride under, low cornices",
                      "--by", "rage-baku"], ["compare", str(path)]):
            r = subprocess.run([sys.executable, "-m", "bridge", *args], cwd=APP, capture_output=True, text=True)
            print((r.stdout + r.stderr).strip().splitlines()[-1])
    finally:
        for (x, y, z) in cells:
            subprocess.run([sys.executable, "-m", "bridge", "cmd", f"forceload remove {x} {z}"], cwd=APP,
                           capture_output=True)
    # the tile grids: drop removed cells, set the new lintel
    for p in HERE.glob("tile_*_*.grid.json"):
        data = json.loads(p.read_text(encoding="utf-8"))
        X0, Y0, Z0 = data["origin"]
        size, local = cube.read_grid(data)
        changed = False
        for (x, y, z), b in cells.items():
            k = (x - X0, y - Y0, Z0 - z)
            if not (-(size[0] // 2) <= k[0] < size[0] - size[0] // 2 and 0 <= k[1] < size[1] and 0 <= k[2] < size[2]):
                continue
            if b == "air" and k in local:
                del local[k]
                changed = True
            elif b != "air" and k in local and local[k] != b:
                local[k] = b
                changed = True
        if changed:
            g2 = cube.to_grid(size, local)
            p.write_text(json.dumps({"name": data["name"], "origin": data["origin"], "facing": "north", **g2},
                                    ensure_ascii=False), encoding="utf-8")
            print("patched", p.name)


if __name__ == "__main__":
    main()
