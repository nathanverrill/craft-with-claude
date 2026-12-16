"""3x3 audit of the ground's top surface, from the tile grids (what was put).
Run from app/: python3 builds/red_bull_ring/ground/audit.py -> share of 3x3 windows of one unbroken block, by block"""
import json, sys, os, collections
sys.path.insert(0, os.getcwd())
from bridge.cube import load
done = json.load(open("builds/red_bull_ring/ground_done.json"))
tot, uni, by = 0, 0, collections.Counter()
for i, j in done:
    top = {}
    for part in ("ground", "crowns"):
        p = f"builds/red_bull_ring/ground/tiles/{part}_{i}_{j}.grid.json"
        if not os.path.exists(p):
            continue
        _, size, cells = load(p)
        for (r, u, f), b in cells.items():
            if b == "air":
                continue
            if (r, f) not in top or u + (1000 if part == "crowns" else 0) > top[r, f][0]:
                top[r, f] = (u + (1000 if part == "crowns" else 0), b.split("[")[0])
    for (r, f), (u, b) in top.items():
        if r % 3 or f % 3:
            continue
        w = [top.get((r + a, f + c), (0, None))[1] for a in range(3) for c in range(3)]
        tot += 1
        if len(set(w)) == 1 and w[0]:
            uni += 1
            by[w[0]] += 1
print(f"{uni} of {tot} 3x3 windows unbroken ({100 * uni / max(1, tot):.0f}%)")
for b, n in by.most_common(8):
    print(f"  {b}: {n}")
