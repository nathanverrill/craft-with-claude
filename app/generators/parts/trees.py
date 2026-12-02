"""Trees: a weeping willow with a leaning trunk, limbs, a sun-lit crown and a curtain."""

import math
import random

from bridge.noise import noise

from .canvas import LEAF

WILLOW_LEAVES = ["dark_oak_leaves", "mangrove_leaves", "oak_leaves", "azalea_leaves"]  # dark -> light


def willow(canvas, n, r, f, base, *, trunk=7, radius=5, toward=None, floor=None, sun=(-0.8, -0.35),
           leaves=WILLOW_LEAVES, log="dark_oak_log", wood="dark_oak_wood", limb="oak_wood",
           twig="dark_oak_fence", strand_share=.62, seed=0, rough=False) -> set:
    """A weeping willow standing on the block at y `base` in column (r, f).

    toward: (r, f) it leans to (the water); floor(c) -> y the curtain hangs
    down to (default: the surveyed ground); sun: (r, f) direction the light
    comes from, so that side of the crown is lighter. rough=True draws only
    the trunk and a plain dome, for a first pass. Returns the wood cells."""
    t = random.Random(seed)
    floor = floor or (lambda c: canvas.ground.get(c, base))
    wood_cells = set()
    vx, vz = ((toward[0] - r), (toward[1] - f)) if toward else (0.0, 0.0)
    m = math.hypot(vx, vz) or 1
    lean = 0 if rough else t.uniform(.12, .3)
    lx, lz = vx / m * lean, vz / m * lean
    x, z = float(r), float(f)
    top = (r, base, f)
    for k in range(trunk):
        y = base + 1 + k
        cx, cz = round(x), round(z)
        canvas.put(n, cx, y, cz, log)
        wood_cells.add((cx, y, cz))
        if not rough and k < 3 and trunk >= 7:
            for a, b in ((1, 0), (0, 1)):
                if k == 0 or t.random() < .5:
                    canvas.put(n, cx + a, y, cz + b, wood)
                    wood_cells.add((cx + a, y, cz + b))
        x, z = x + lx, z + lz
        top = (cx, y, cz)
    tops = [top]
    if not rough:
        nl = t.choice((3, 4, 4, 5))
        a0 = t.uniform(0, 6.28)
        for j in range(nl):
            ang = a0 + j * 6.28 / nl + t.uniform(-.5, .5)
            ln = t.randint(max(2, radius - 3), max(2, radius - 1))
            px, pz, py = float(top[0]), float(top[2]), float(top[1] - t.randint(1, 3))
            cell = top
            for s in range(ln):
                px += math.cos(ang)
                pz += math.sin(ang)
                py += .7 if s < ln - 1 else .2
                cell = (round(px), round(py), round(pz))
                canvas.put(n, cell[0], cell[1], cell[2], wood if s < 2 else limb)
                wood_cells.add(cell)
            tops.append(cell)
            if twig and t.random() < .25:
                canvas.put(n, cell[0], cell[1] + 2, cell[2], twig)
                wood_cells.add((cell[0], cell[1] + 2, cell[2]))
    crown = {}
    for ex, ey, ez in tops:
        rad = radius * (.75 if (ex, ey, ez) == top else .62)
        for dx in range(-radius - 1, radius + 2):
            for dz in range(-radius - 1, radius + 2):
                for dy in range(-2, 3):
                    q = (dx / rad) ** 2 + (dz / rad) ** 2 + (dy / (rad * .55)) ** 2
                    if q > 1 + (0 if rough else t.uniform(-.25, .1)):
                        continue
                    cell = (ex + dx, ey + dy + 1, ez + dz)
                    if cell in wood_cells:
                        continue
                    ox, oz, oy = cell[0] - r, cell[2] - f, cell[1] - top[1]
                    expo = (ox * sun[0] + oz * sun[1]) / radius * .5 + oy / 4 + .25 * q
                    expo += .5 * (noise(cell[0] * 1.7, cell[2] * 1.7 + cell[1], 41) - .5)
                    crown[cell] = max(crown.get(cell, 0), max(0, min(len(leaves) - 1, int(1.6 + expo * 1.8))))
    rim = {}
    for (cx, cy, cz), idx in crown.items():
        if (cx, cy - 1, cz) in crown or math.hypot(cx - r, cz - f) < radius * .45:
            continue
        rim[(cx, cz)] = min(rim.get((cx, cz), (999, 0))[0], cy), idx
    for (cx, cz), (cy, idx) in sorted(rim.items()):
        if t.random() > strand_share:
            continue
        stop = floor((cx, cz)) + 1 + t.choice((1, 1, 2, 2, 3, 4))
        for y in range(cy - 1, stop - 1, -1):
            k = min(len(leaves) - 1, idx + (1 if y < stop + 2 else 0))
            crown[(cx, y, cz)] = k if t.random() > .15 else max(1, k - 1)
    for (cx, cy, cz), idx in crown.items():
        if (cx, cz) in canvas.cols and cy > floor((cx, cz)):
            canvas.put(n, cx, cy, cz, leaves[idx] + LEAF)
    return wood_cells
