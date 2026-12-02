"""Time placing the same build over RCON and over the live connection (mcpq).

The build is the full pond from generators.parts.rough on a surveyed site,
lifted into empty sky (y 200 and up) so nothing on the ground is touched,
with water and things that need support swapped for glass (so nothing flows
or drops). The area is force-loaded while the test runs. Each method places
the build, is checked against a sample of cells, then clears it again.

    python3 scripts/bench_placement.py out/lilypond.json   (from app/)

Writes logs/bench-placement-<time>.json and prints a summary.
"""

import json
import random
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from bridge import live
from bridge.__main__ import OK_REPLIES, connect, load_env
from bridge.geometry import cell_commands
from generators.parts import rough

load_env()
site = json.loads(Path(sys.argv[1] if len(sys.argv) > 1 else "out/lilypond.json").read_text())
canvas, _ = rough.pond(site, full=True)
cells = {}
lift = 200 - min(y for _, y, _ in canvas.cells())
for (x, y, z), b in canvas.cells().items():
    if b == "air":
        continue  # the sky is air already
    name = b.split("[")[0]
    if name in live.FLUIDS or live._order(b) == 3:
        b = "light_blue_stained_glass" if name in live.FLUIDS else "glass"
    cells[x, y + lift, z] = b
xs, zs = [p[0] for p in cells], [p[2] for p in cells]
build_cmds = cell_commands(cells)
clear_cmds = cell_commands({p: "air" for p in cells})
sample = random.Random(1).sample(sorted(cells), 300)
result = {"cells": len(cells), "block_types": len(set(cells.values())), "rcon_commands": len(build_cmds)}

with connect() as rcon:
    rcon.command(f"forceload add {min(xs)} {min(zs)} {max(xs)} {max(zs)}")
    time.sleep(3)
    conn = live.Live.connect()
    if conn is None:
        sys.exit("mcpq is not reachable: is the plugin installed and app/.deps set up?")

    def check():
        return sum(conn.mc.getBlock(conn.Vec3(*p)) == cells[p].split("[")[0] for p in sample)

    def via_rcon(cmds):
        t, bad = time.time(), 0
        for c in cmds:
            bad += not rcon.command(c).startswith(OK_REPLIES)
        return time.time() - t, bad

    def via_mcpq(cs):
        t = time.time()
        calls, problems = conn.place(cs)
        return time.time() - t, len(problems), calls

    for name in ("rcon", "mcpq"):
        if name == "rcon":
            t_build, bad = via_rcon(build_cmds)
            calls = len(build_cmds)
        else:
            t_build, bad, calls = via_mcpq(cells)
        time.sleep(1)
        ok = check()
        t_clear = via_rcon(clear_cmds)[0] if name == "rcon" else via_mcpq({p: "air" for p in cells})[0]
        result[name] = {"build_seconds": round(t_build, 2), "calls": calls, "errors": bad,
                        "sample_correct": f"{ok}/{len(sample)}", "clear_seconds": round(t_clear, 2)}
        time.sleep(1)
    rcon.command(f"forceload remove {min(xs)} {min(zs)} {max(xs)} {max(zs)}")

result["speedup"] = round(result["rcon"]["build_seconds"] / max(result["mcpq"]["build_seconds"], 1e-3), 1)
out = Path("logs") / f"bench-placement-{time.strftime('%Y%m%d-%H%M%S')}.json"
out.parent.mkdir(exist_ok=True)
out.write_text(json.dumps(result, indent=1))
print(json.dumps(result, indent=1))
print(f"Wrote app/{out}")
