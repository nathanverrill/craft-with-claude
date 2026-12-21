"""Small rock stubs standing out of open water (scan grit), cleared to water (DrDonut round 3).

    PYTHONPATH=app python3 app/generators/circuits/monaco05/fixes/rock_stubs.py [--write]

Finds them with the same test as checks.py's sea_stubs line (review_figures.sea_stubs) over the
whole frame, and clears those columns: rubble to water up to the sea's level, anything over it to air.
"""
import os
import sys
from pathlib import Path

APP = Path(__file__).resolve().parents[4]
sys.path[:0] = [str(APP), str(APP / "generators")]
from generators.circuit.common import Frame, Raster, write_pass  # noqa: E402
from generators.circuit.review_figures import sea_stubs  # noqa: E402
from generators.circuit.seaclean import RUBBLE  # noqa: E402
from generators.circuit.tunnel import world  # noqa: E402

f = Frame.load("monaco05")
sy = f.sea_y
w = world()
box = f.box
stubs = sea_stubs(w, f, box, RUBBLE, 40, Raster.load(f, "ground"))
out = {}
for st in stubs:
    for x, z in st["cols"]:
        for y in range(sy - 6, sy + 1):          # the rubble down to the seabed becomes water
            if w.block(x, y, z).split("[")[0] in RUBBLE:
                out[(x, y, z)] = "water"
        for y in range(sy + 1, sy + 12):         # over the sea, the whole stub goes (caps included)
            if w.block(x, y, z).split("[")[0] not in ("air", "cave_air"):
                out[(x, y, z)] = "air"
print(len(stubs), "stubs", len(out), "cells")
if "--write" in sys.argv:
    os.chdir(APP)
    print(write_pass("monaco05", "monaco05-stubs", "rock stubs cleared from the open water (DrDonut)", "claude",
                     lambda bx: {k: v for k, v in out.items() if bx[0] <= k[0] <= bx[2] and bx[1] <= k[2] <= bx[3]},
                     box, server_stopped="--server-stopped" in sys.argv))
