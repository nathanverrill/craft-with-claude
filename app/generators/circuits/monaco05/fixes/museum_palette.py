"""One-off: the Oceanographic Museum's grey weathering patches set to its sandstone (DrDonut round 3)."""
import json, sys, zlib
sys.path[:0] = ["/Users/ai/craft-with-claude/app"]
from generators.circuit.common import write_pass
from generators.circuit.tunnel import world
d = json.load(open("/Users/ai/craft-with-claude/app/out/circuit/monaco05/landmarks/oceanographic_scan.json"))
GREY = {"calcite", "mushroom_stem", "diorite", "light_gray_terracotta", "smooth_quartz_stairs"}
SAND = ["smooth_sandstone", "smooth_sandstone", "cut_sandstone", "sandstone"]
fp = {(x, z) for x in range(d["x1"], d["x2"] + 1) for z in range(d["z1"], d["z2"] + 1)}
w = world()
out = {}
for x, z in fp:
    for y in range(160, 62, -1):
        b = w.block(x, y, z).split("[")[0]
        if b == "air":
            continue
        # only a face: a block with air beside it
        if b in GREY and any(w.block(x + dx, y, z + dz).split("[")[0] == "air" for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1))):
            if b == "smooth_quartz_stairs":
                out[(x, y, z)] = w.block(x, y, z).replace("smooth_quartz_stairs", "smooth_sandstone_stairs")
                continue
            out[(x, y, z)] = SAND[zlib.crc32(f"{x//2},{y//2},{z//2}".encode()) % len(SAND)]
print(len(out))
if "--write" in sys.argv:
    print(write_pass("monaco05", "monaco05-museum-palette-3", "the museum's grey patches set to its sandstone (DrDonut)", "bdubs",
                     lambda b: {k: v for k, v in out.items() if b[0] <= k[0] <= b[2] and b[1] <= k[2] <= b[3]},
                     (d["x1"], d["z1"], d["x2"], d["z2"]), server_stopped=True))
