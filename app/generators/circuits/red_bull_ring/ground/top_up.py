"""After a change to the plants: for tiles already done, set only the new plant cells, and only
where the world holds air now (setblock ... keep), so nobody else's work is touched.
Run from app/: python3 builds/red_bull_ring/ground/top_up.py I,J [...]"""
import json, os, subprocess, sys
sys.path.insert(0, os.getcwd()); sys.path.insert(0, "builds/red_bull_ring/ground")
import gen
from bridge.cube import load
ROOT = os.path.dirname(os.getcwd())
cmds = []
for t in sys.argv[1:]:
    i, j = map(int, t.split(","))
    old = {}
    path = f"builds/red_bull_ring/ground/tiles/crowns_{i}_{j}.grid.json"
    if os.path.exists(path):
        g = json.load(open(path))
        o = g["origin"]
        _, size, cells = load(path)
        for (r, u, f), b in cells.items():
            old[o[0] + r, o[1] + u, o[2] - f] = b
    p, ground, plants, trunks, crowns, dams, _ = gen.build(i, j)
    for (x, y, z), b in plants.items():
        if (x, y, z) not in old and b.split("[")[0] in ("short_grass", "oxeye_daisy", "dandelion", "fern"):
            cmds.append(f"setblock {x} {y} {z} {b} keep")
open("out/rbr_top_up.txt", "w").write("\n".join(cmds) + "\n")
print(len(cmds))
r = subprocess.run([sys.executable, "-m", "bridge", "run", "app/out/rbr_top_up.txt", "--say",
                    "Red Bull Ring: ground rough grass"], cwd=ROOT, capture_output=True, text=True)
print(r.stdout[-300:], r.stderr[-300:])
