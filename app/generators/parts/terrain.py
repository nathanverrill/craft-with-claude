"""Land: distance fields, grading ground up from a shoreline, painting it."""

import heapq
import math

from bridge.noise import noise

SIDES = ((1, 0), (-1, 0), (0, 1), (0, -1))


def dist_field(sources, region) -> dict:
    """Chamfer distance (8 neighbours) from `sources` to every cell of `region`."""
    d = {c: 0.0 for c in sources}
    h = [(0.0, c) for c in sources]
    while h:
        dc, c = heapq.heappop(h)
        if dc > d[c]:
            continue
        for dr in (-1, 0, 1):
            for df in (-1, 0, 1):
                n = (c[0] + dr, c[1] + df)
                if (dr or df) and n in region:
                    nd = dc + (1.414 if dr and df else 1.0)
                    if nd < d.get(n, 1e9):
                        d[n] = nd
                        heapq.heappush(h, (nd, n))
    return d


def shores(mask, cols):
    """(land, shore_land, shore_water, dl, dw): the land around `mask`, the cells
    either side of the shoreline, and distances from it (1 on the shore)."""
    land = cols - mask
    shore_land = {c for c in land if any((c[0] + a, c[1] + b) in mask for a, b in SIDES)}
    shore_water = {c for c in mask if any((c[0] + a, c[1] + b) in land for a, b in SIDES)}
    dl = {c: v + 1 for c, v in dist_field(shore_land, land).items()}
    dw = {c: v + 1 for c, v in dist_field(shore_water, mask).items()}
    return land, shore_land, shore_water, dl, dw


def varied_slope(centre_f: float, lo=.3, hi=1.3):
    """A slope that changes all round a centre, so no two banks match."""
    def slope(r, f):
        t = math.atan2(f - centre_f, r)
        s = .55 + .25 * math.sin(2 * t + .7) + .15 * math.sin(5 * t + 2.1) + .55 * max(0, math.sin(t)) ** 2
        return min(hi, max(lo, s))
    return slope


def grade(canvas, land, dl, level: int, *, slope=None, flat=(1.5, 2.5), fill_drop=.7,
          edge_blend=8, far_blend=None, adjust=None, seed=7) -> dict:
    """Heights for `land` that rise from a level shore at `level`: a flat band
    (`flat` = base and noise width), then `slope` blocks per cell, cutting
    ground above that line and filling ground below a gentler one, blended
    into the untouched survey over `edge_blend` cells at the box edges
    (`far_blend` at the far edge). Shore cells never sit below `level`, so
    water beside them is held. `adjust(c, h) -> h` changes single columns
    (paths, terraces) before blending."""
    slope = slope or varied_slope(canvas.D * .4)
    far_blend = far_blend or edge_blend
    H = {}
    for c in land:
        r, f = c
        d = dl[c]
        band = flat[0] + flat[1] * noise(r * 2, f * 2, seed)
        run = max(0.0, d - band)
        cut = level + run * slope(r, f) + .015 * run * run + 1.2 * (noise(r, f, seed + 3) - .5) * min(1, d / 4)
        if adjust:
            cut = adjust(c, cut)
        fill = level if d <= 2.5 else level - (d - 2.5) * fill_drop
        orig = canvas.ground[c]
        raw = cut if orig > cut else max(orig, fill)
        rr, ff = r + canvas.half, f
        e = min(rr, canvas.W - 1 - rr, ff, (canvas.D - 1 - ff) * edge_blend / far_blend)
        w = min(1.0, e / edge_blend)
        H[c] = round(orig + (raw - orig) * w)
        if d <= 2.5:
            H[c] = max(H[c], level)
    return H


def paint_ground(canvas, land, H, dl, n=1, *, wet_near=1.5, surface=("moss_block", "grass_block"),
                 under="dirt", bank=("moss_block", "green_terracotta"), keep_edge=True, seed=5):
    """Set each land column to its height in H: fill with `under`, clear above
    to air (trees included), top with wet `surface[0]` near the water and
    `surface[1]` further up, and show `bank` layers where the ground drops."""
    def h_of(c):
        return H.get(c, canvas.ground.get(c, 0))
    for c in land:
        if not canvas.inside(c) or (keep_edge and canvas.edge(c) == 0):
            continue
        r, f = c
        h, g0 = H[c], canvas.ground[c]
        for y in range(min(g0, h) + 1, h):
            canvas.put(n, r, y, f, under)
        for y in range(h + 1, max(canvas.top[c], g0) + 1):
            canvas.put(n, r, y, f, "air")
        d = dl[c]
        wet = d <= wet_near or (d <= 4 and noise(r * 3, f * 3, seed) > .55) or noise(r * 1.5, f * 1.5, seed + 4) > .82
        canvas.put(n, r, h, f, surface[0] if wet else surface[1])
        drop = max(h - h_of((r + a, f + b)) for a, b in SIDES)
        if drop >= 2:
            canvas.put(n, r, h - 1, f, bank[0])
            if drop >= 3:
                canvas.put(n, r, h - 2, f, bank[1])
