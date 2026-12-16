"""Block light on the race surface from the plan alone (no sky): python3 measure.py x1 z1 x2 z2.
Prints the share of race-surface columns at each light level one block above the surface."""
import sys
from collections import Counter, deque
import plan as PL
x1, z1, x2, z2 = map(int, sys.argv[1:5])
p = PL.load()
EMIT = {"sea_lantern": 15, "pearlescent_froglight": 15, "end_rod": 14, "verdant_froglight": 15}
CLEAR = ("air", "iron_bars", "_wall", "end_rod", "slab")
m = 16
blocks = {}
for (x, z), (y, k) in p.surf.items():
    if x1 - m <= x <= x2 + m and z1 - m <= z <= z2 + m:
        for yy in range(y - 2, y + 1):
            blocks[(x, yy, z)] = "stone"
for src in (p.above, p.lights):
    for k, b in src.items():
        if x1 - m <= k[0] <= x2 + m and z1 - m <= k[2] <= z2 + m:
            blocks[k] = b
ys = [v[0] for c, v in p.surf.items() if x1 <= c[0] <= x2 and z1 <= c[1] <= z2]
floor = min(ys) - 3
def opaque(c):
    b = blocks.get(c)
    if b is None:
        # outside the corridor: ground at the modelled height
        return c[1] <= floor + 2 and (c[0], c[2]) not in p.surf
    base = b.split("[")[0]
    return not any(t in base for t in CLEAR) and base not in EMIT
light = {}
q = deque()
for c, b in blocks.items():
    e = EMIT.get(b.split("[")[0])
    if e:
        light[c] = e
        q.append(c)
while q:
    c = q.popleft()
    v = light[c] - 1
    if v <= 0:
        continue
    x, y, z = c
    for n in ((x+1,y,z),(x-1,y,z),(x,y+1,z),(x,y-1,z),(x,y,z+1),(x,y,z-1)):
        if opaque(n) or light.get(n, 0) >= v:
            continue
        light[n] = v
        q.append(n)
cnt = Counter()
low = []
for (x, z), (y, k) in p.surf.items():
    if x1 <= x <= x2 and z1 <= z <= z2 and k in PL.RACE:
        v = light.get((x, y + 1, z), 0)
        cnt[v] += 1
        if v < 11:
            low.append((x, z))
tot = sum(cnt.values())
print(f"{tot} race columns; level>=11: {sum(n for l, n in cnt.items() if l >= 11) / tot:.0%}; min {min(cnt)}; "
      "by level", dict(sorted(cnt.items())))
