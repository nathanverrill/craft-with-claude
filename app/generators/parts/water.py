"""Water: outlines, depths, a floor painted to show through, the water itself."""

import math
import random

from bridge.noise import noise


def blobs(cols, shapes) -> set:
    """Columns inside any of `shapes`: (centre_r, centre_f, radius_r, radius_f,
    phase), each a wobbly ellipse; overlapping shapes join (a lobe and a neck)."""
    out = set()
    for r, f in cols:
        for cr, cf, rr, rf, ph in shapes:
            a = math.atan2((f - cf) / rf, (r - cr) / rr)
            wob = 1 + .07 * math.sin(3 * a + ph) + .05 * math.sin(5 * a + ph * .7) + .03 * math.sin(9 * a + 2)
            if ((r - cr) / rr) ** 2 + ((f - cf) / rf) ** 2 <= wob * wob:
                out.add((r, f))
                break
    return out


def pond_shapes(canvas, margin=9) -> list:
    """A broad body and a far lobe sized to the box, kept `margin` from its edges."""
    w, d = canvas.W / 2 - margin, canvas.D - 2 * margin
    return [(0, margin + d * .42, w * .95, d * .32, 1.3),
            (-w * .18, margin + d * .82, w * .36, d * .2, 4.0)]


def depth_by_distance(dw, steps=(2, 5)):
    """Depth 1 within steps[0] of the edge, 2 within steps[1], else 3."""
    def depth(c):
        x = dw[c]
        return 1 if x <= steps[0] else 2 if x <= steps[1] else 3
    return depth


SKY = ["light_blue_concrete", "white_concrete", "light_blue_wool", "light_blue_terracotta", "pink_wool"]
DEEP = ["light_blue_concrete", "blue_concrete", "light_blue_terracotta", "cyan_concrete", "purple_concrete"]


def painted_floor(canvas, mask, level, depth, n=1, *, zones=(), base=SKY, deep=DEEP, seed=11):
    """The floor under the water, in touches of two colours. `zones` is a list
    of (test(r, f) -> bool, palette, cell(r, f) -> key), checked in order; the
    key groups cells into one touch (e.g. (r // 3, f) is a 3-wide stroke).
    Also digs out the column above the floor (water goes in with fill_water)."""
    for c in mask:
        if not canvas.inside(c):
            continue
        r, f = c
        bed = level - depth(c)
        for y in range(min(canvas.ground[c], bed - 1) + 1, bed):
            canvas.put(n, r, y, f, "dirt")
        for y in range(bed + 1, max(canvas.top[c], canvas.ground[c]) + 1):
            canvas.put(n, r, y, f, "air")
        pal, key = (deep if depth(c) >= 3 else base), (r // 3, f)
        for test, zp, zkey in zones:
            if test(r, f):
                pal, key = zp, zkey(r, f)
                break
        t = random.Random(hash((key, seed)))
        a = pal[min(len(pal) - 1, int(t.random() ** 1.6 * len(pal)))]
        b = pal[min(len(pal) - 1, int(t.random() ** 1.3 * len(pal)))]
        x = random.Random(hash((r, f, seed))).random()
        canvas.put(n, r, bed, f, a if x < .62 else b)


def fill_water(canvas, mask, level, depth, n=2, *, weed=None, seed=31):
    """Water from the floor up to `level`. `weed(c) -> bool` puts seagrass on
    the floor of those columns (depth 2 or more)."""
    for c in mask:
        if not canvas.inside(c):
            continue
        r, f = c
        for y in range(level - depth(c) + 1, level + 1):
            canvas.put(n, r, y, f, "water")
        if weed and depth(c) >= 2 and weed(c) and noise(r * 2, f * 2, seed) > .66:
            canvas.put(n, r, level - depth(c) + 1, f, "seagrass")


def gravel_sweep(canvas, mask, level) -> list[str]:
    """Commands that turn gravel back into water (in `mask`) or air (on land)
    after cutting columns let it fall: run them after the build."""
    tops = {}
    for (x, y, z), b in canvas.cells().items():
        if b != "air":
            tops[x, z] = max(tops.get((x, z), -999), y)
    cmds = []
    for f in range(1, canvas.D - 1):
        run = []  # columns along r with the same (wet, height), merged into one fill
        for r in range(-canvas.half + 1, canvas.W - canvas.half):
            x, _, z = canvas.world(r, 0, f)
            key = None
            if canvas.inside((r, f)) and canvas.edge((r, f)) > 0 and (x, z) in tops:
                key = ((r, f) in mask, tops[x, z])
            if run and (key is None or key != run[0][0]):
                (wet, h), (xa, za), (xb, zb) = run[0][0], run[0][1], run[-1][1]
                lo, hi = (min(xa, xb), min(za, zb)), (max(xa, xb), max(za, zb))
                top = level if wet else h + 10
                cmds.append(f"fill {lo[0]} {h + 1} {lo[1]} {hi[0]} {top} {hi[1]} "
                            f"{'water' if wet else 'air'} replace gravel")
                run = []
            if key is not None:
                run.append((key, (x, z)))
    return cmds
