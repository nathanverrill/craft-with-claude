"""One-off: small rock stubs standing out of open water (scan grit), cleared to water (DrDonut round 3)."""
import sys
from collections import deque
sys.path[:0] = ["/Users/ai/craft-with-claude/app"]
from generators.circuit.common import Frame, write_pass
from generators.circuit.seaclean import RUBBLE
from generators.circuit.tunnel import world
f = Frame.load("monaco05"); sy = f.sea_y
X1, Z1, X2, Z2 = 3450, -1300, 4336, -300   # the Larvotto and Fairmont sea front
w = world()
b = lambda x, y, z: w.block(x, y, z).split("[")[0]
rub = {(x, z) for x in range(X1, X2) for z in range(Z1, Z2) if b(x, sy, z) in RUBBLE}
seen, out, n = set(), {}, 0
for s in rub:
    if s in seen: continue
    comp, q, shore = [], deque([s]), False
    seen.add(s)
    while q:
        p = q.popleft(); comp.append(p)
        for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            o = (p[0] + dx, p[1] + dz)
            if o in rub:
                if o not in seen: seen.add(o); q.append(o)
            elif b(o[0], sy, o[1]) != "water":
                shore = True
    if shore or len(comp) > 40: continue
    n += 1
    for x, z in comp:
        for y in range(sy - 6, sy + 10):
            if b(x, y, z) in RUBBLE:
                out[(x, y, z)] = "water" if y <= sy else "air"
print(n, "stubs", len(out), "cells")
if "--write" in sys.argv:
    print(write_pass("monaco05", "monaco05-stubs", "rock stubs cleared from the open water (DrDonut)", "claude",
                     lambda bx: {k: v for k, v in out.items() if bx[0] <= k[0] <= bx[2] and bx[1] <= k[2] <= bx[3]},
                     (X1, Z1, X2, Z2), server_stopped=True))
