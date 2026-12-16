"""Two-block plants that did not survive a put: set their one-block kin. Run from app/:
python3 builds/red_bull_ring/ground/fix_tall.py I,J [I,J ...]"""
import json, os, subprocess, sys
SINGLE = {"tall_grass": "short_grass", "large_fern": "fern", "peony": "pink_tulip", "rose_bush": "poppy",
          "lilac": "allium", "sunflower": "dandelion"}
ROOT = os.path.dirname(os.getcwd())
cmds = []
for t in sys.argv[1:]:
    i, j = t.split(",")
    g = f"app/builds/red_bull_ring/ground/tiles/crowns_{i}_{j}.grid.json"
    grid = json.load(open(g.removeprefix("app/")))
    o = grid["origin"]
    subprocess.run([sys.executable, "-m", "bridge", "compare", g, "--at", *map(str, o), "--facing", "north"],
                   cwd=ROOT, capture_output=True)
    cmp = json.load(open(f"out/red_bull_ring_crowns_{i}_{j}.compare.json"))
    for c in cmp["differences"]:
        b = c["want"].split("[")[0]
        if c["want"].endswith("half=lower]") and b in SINGLE and c["found"] == "air":
            x, y, z = c["at"]
            cmds.append(f"setblock {x} {y} {z} {SINGLE[b]}")
open("out/rbr_tall_fix.txt", "w").write("\n".join(cmds) + "\n")
print(len(cmds))
if cmds:
    r = subprocess.run([sys.executable, "-m", "bridge", "run", "app/out/rbr_tall_fix.txt", "--say",
                        "Red Bull Ring: ground plant fix"], cwd=ROOT, capture_output=True, text=True)
    print(r.stdout[-300:])
