"""The steel bull on the turn 1 hillside (grian).

Not on the map and not found in the aerial photos (they follow the lap): its place is the
README's guess (the turn 1 hillside above the start), its size the README's ~15 m. The
form is the charging bull: head low, horns forward, hump high, tail whipped up, one fore
leg reaching and one hind leg driving back. Built as a smooth union of ellipsoids and
capsules in metres, voxelised as a two-block shell (hollow inside), on a stone plinth.
Steel shaded by its surface normal against the south-east sun, darkest under the belly,
brightest on the back (grian-palette: grays, dark to light, by light not by pattern).
"""
import math

from . import plan as P
from .gen import Out

STEEL = ["gray_concrete", "polished_andesite", "light_gray_concrete", "iron_block", "smooth_quartz"]
SUN = (0.45, 0.75, 0.48)
S = P.SC  # metres a block


def _ell(p, c, r):
    """Approximate signed distance to an ellipsoid (centre c, radii r), in metres."""
    q = [(p[i] - c[i]) / r[i] for i in range(3)]
    k = math.sqrt(sum(v * v for v in q))
    return (k - 1.0) * min(r)


def _cap(p, a, b, ra, rb):
    """Distance to a capsule a-b with radius tapering ra to rb."""
    ab = [b[i] - a[i] for i in range(3)]
    ap = [p[i] - a[i] for i in range(3)]
    L2 = sum(v * v for v in ab) or 1e-9
    t = max(0.0, min(1.0, sum(ap[i] * ab[i] for i in range(3)) / L2))
    q = [a[i] + ab[i] * t - p[i] for i in range(3)]
    return math.sqrt(sum(v * v for v in q)) - (ra + (rb - ra) * t)


def _poly(p, pts, r0, r1):
    n = len(pts) - 1
    return min(_cap(p, pts[i], pts[i + 1], r0 + (r1 - r0) * i / n, r0 + (r1 - r0) * (i + 1) / n)
               for i in range(n))


def _smin(a, b, k=1.2):
    h = max(0.0, min(1.0, 0.5 + 0.5 * (b - a) / k))
    return b + (a - b) * h - k * h * (1 - h)


def sdf(p):
    """The bull in local metres: a forward (head +a), h up from the plinth top, w to its right."""
    a, h, w = p
    q = (a, h, w)
    d = _ell(q, (0, 9.4, 0), (8.8, 4.4, 3.9))                      # barrel
    d = _smin(d, _ell(q, (4.2, 11.6, 0), (4.9, 3.4, 3.6)))           # hump and shoulders
    d = _smin(d, _ell(q, (-6.2, 9.6, 0), (3.9, 4.0, 3.4)))           # haunches
    d = _smin(d, _cap(q, (6.5, 10.8, 0), (10.6, 8.4, 0), 3.0, 2.3))  # neck, low
    d = _smin(d, _cap(q, (11.0, 8.6, 0), (13.6, 4.8, 0), 2.4, 1.7), 0.8)  # head charging down
    d = _smin(d, _ell(q, (13.9, 4.2, 0), (1.3, 1.1, 1.4)), 0.6)      # muzzle
    for s in (-1, 1):
        horn = [(11.6, 9.2, 1.3 * s), (12.3, 9.9, 3.2 * s), (13.8, 10.6, 4.3 * s), (15.8, 11.0, 3.6 * s),
                (17.0, 11.8, 2.6 * s)]
        d = min(d, _poly(q, horn, 0.95, 0.45))
        d = _smin(d, _ell(q, (11.2, 8.8, 1.9 * s), (0.7, 0.5, 0.9)), 0.4)  # ears
    # legs: shoulder/hip -> knee/hock -> hoof (charging stride)
    legs = [((5.0, 8.0, 2.0), (8.3, 4.5, 2.1), (11.0, 0.6, 2.0)),    # near fore, reaching
            ((5.0, 8.0, -2.0), (3.6, 4.2, -2.1), (5.4, 0.6, -2.0)),  # off fore, under
            ((-6.5, 7.5, 2.2), (-9.4, 4.0, 2.3), (-12.4, 0.6, 2.2)),  # near hind, driving back
            ((-6.5, 7.5, -2.2), (-4.6, 4.0, -2.3), (-6.6, 0.6, -2.2))]  # off hind, under
    for hip, knee, hoof in legs:
        d = _smin(d, _cap(q, hip, knee, 1.9, 1.2), 0.9)
        d = min(d, _cap(q, knee, hoof, 1.15, 0.85))
        d = min(d, _ell(q, (hoof[0] + 0.3, 0.6, hoof[2]), (0.95, 0.6, 0.9)))
    tail = [(-9.6, 11.2, 0), (-11.4, 12.8, 0.2), (-12.2, 14.4, 0.5), (-11.6, 15.6, 0.6)]
    d = min(d, _poly(q, tail, 0.75, 0.55))
    d = min(d, _ell(q, (-11.3, 16.2, 0.6), (0.9, 1.1, 0.9)))        # tuft
    return d


PLINTH_H = 2  # blocks


def bull(b):
    out = Out()
    cx, cz = b.site
    hx, hz = b.head
    ys = [P.ground_y(*c) for c in b.cells]
    top = max(ys) + PLINTH_H  # plinth top
    # plinth: stone bricks with a smooth stone cap; a gravel apron round it
    from .gen import boundary, dilate
    bnd = boundary(b.cells)
    for (x, z) in b.cells:
        out.col(x, z, top - PLINTH_H, "stone_bricks")
        for y in range(top - PLINTH_H, top):
            out.set(x, y, z, "stone_bricks" if (x, z) in bnd else "stone")
        out.set(x, top, z, "smooth_stone_slab[type=bottom]" if (x, z) in bnd else "smooth_stone")
    for c in dilate(b.cells, 1) - b.cells:
        out.ground_set[c] = "gravel"
    # the bull: world cell -> local metres
    rxz = 18 / S
    sx, sz = -hz, hx  # the bull's right in the world
    cells = {}
    for x in range(math.floor(cx - rxz), math.ceil(cx + rxz) + 1):
        for z in range(math.floor(cz - rxz), math.ceil(cz + rxz) + 1):
            dx, dz = (x + 0.5 - cx) * S, (z + 0.5 - cz) * S
            a = dx * hx + dz * hz
            w = dx * sx + dz * sz
            for yy in range(0, math.ceil(18 / S)):
                hh = (yy + 0.5) * S
                if sdf((a, hh, w)) <= 0:
                    cells[x, top + 1 + yy, z] = (a, hh, w)
    for (x, y, z), p in cells.items():
        shell = any((x + dx, y + dy, z + dz) not in cells
                    for dx, dy, dz in ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1),
                                       (2, 0, 0), (-2, 0, 0), (0, 2, 0), (0, -2, 0), (0, 0, 2), (0, 0, -2)))
        if not shell:
            continue
        e = 0.35
        a, hh, w = p
        ga = sdf((a + e, hh, w)) - sdf((a - e, hh, w))
        gh = sdf((a, hh + e, w)) - sdf((a, hh - e, w))
        gw = sdf((a, hh, w + e)) - sdf((a, hh, w - e))
        n = math.sqrt(ga * ga + gh * gh + gw * gw) or 1
        # local normal -> world (x east, y up, z south)
        nxw = (ga * hx + gw * sx) / n
        nzw = (ga * hz + gw * sz) / n
        nyw = gh / n
        lum = 0.48 + 0.34 * (nxw * SUN[0] + nyw * SUN[1] + nzw * SUN[2]) / math.sqrt(sum(v * v for v in SUN))
        lum += 0.16 * (hh / 15 - 0.5)  # lighter high up
        idx = max(0, min(len(STEEL) - 1, int(lum * len(STEEL))))
        out.set(x, y, z, STEEL[idx])
    return out
