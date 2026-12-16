"""Las Vegas set pieces (keralis-las_vegas): the Sphere, the Eiffel Tower replica,
the Grand Prix Plaza pit building, the Venetian's Campanile, Paris's Arc and
balloon, the monorail viaduct and the footbridges. Each is a plan.Building of
its own kind built here into a gen.Out, so tile.py cuts and puts it like any
other. Light from light.py (mead's LIGHTING.md).
"""
import math

from . import gen
from . import light as LT
from . import plan as P

N4 = gen.N4
DIRS = gen.DIRS
KINDS = ("sphere", "eiffel", "gpp", "campanile", "arc", "balloon", "monorail", "footbridge")


def _synthetic(fid, name, cells, kind, tags=None):
    f = {"kind": "way", "id": fid, "tags": dict(tags or {}, name=name)}
    b = P.Building(f, cells, kind)
    b.ident = None
    return b


def axes(cells):
    """The footprint's own axes: the angle (radians) whose rotated bounding box is least,
    the centre, and the half-lengths along u and v."""
    cx = sum(c[0] for c in cells) / len(cells) + 0.5
    cz = sum(c[1] for c in cells) / len(cells) + 0.5
    best = None
    pts = list(cells)[:: max(1, len(cells) // 2000)]
    for deg in range(0, 90):
        a = math.radians(deg)
        ca, sa = math.cos(a), math.sin(a)
        us = [(x + 0.5 - cx) * ca + (z + 0.5 - cz) * sa for x, z in pts]
        vs = [-(x + 0.5 - cx) * sa + (z + 0.5 - cz) * ca for x, z in pts]
        area = (max(us) - min(us)) * (max(vs) - min(vs))
        if best is None or area < best[0]:
            best = (area, a, (min(us), max(us)), (min(vs), max(vs)))
    _, a, ur, vr = best
    ca, sa = math.cos(a), math.sin(a)
    # recentre on the box
    mu, mv = (ur[0] + ur[1]) / 2, (vr[0] + vr[1]) / 2
    cx, cz = cx + mu * ca - mv * sa, cz + mu * sa + mv * ca
    return a, cx, cz, (ur[1] - ur[0]) / 2, (vr[1] - vr[0]) / 2


def local(a, cx, cz, x, z):
    ca, sa = math.cos(a), math.sin(a)
    dx, dz = x + 0.5 - cx, z + 0.5 - cz
    return dx * ca + dz * sa, -dx * sa + dz * ca


# -- the Sphere ------------------------------------------------------------------------------

SPHERE_W = 157.0  # metres across
SPHERE_H = 112.0  # metres high
SPHERE_SKIRT = 5  # rage-las_vegas finishing pass: where the shell overhangs the plaza with less than
                  # this much air, the wedge under it is closed in the dark base (0: the old open wedge)
SKIRT_DEEP = 3    # ... from this far under the map's ground (the plaza west of it lies 2 lower)
FOOT_SLACK = 1    # footbridges not over the lap: the deck clears the highest ground under its whole
                  # width plus a pavement (0: the old deck, from the ground under the centre line)
GPP_CANOPY_OVER = True  # the pit-front canopy 6 over the pit apron in front (rage's surface), not
                        # over the garage floor, which lies lower (False: the old height)


def build_sphere(b):
    out = gen.Out()
    out.style = "sphere"
    R = P.blocks(SPHERE_W / 2)
    a, cx, cz, hu, hv = axes(b.cells)
    g = P.ground_y(int(cx), int(cz))
    cy = g + P.blocks(SPHERE_H) - R  # the centre, above the ground
    out.H = int(P.blocks(SPHERE_H))
    keep = P.keepout()
    ri = int(R) + 2
    for x in range(int(cx) - ri, int(cx) + ri + 1):
        for z in range(int(cz) - ri, int(cz) + ri + 1):
            dxz2 = (x + 0.5 - cx) ** 2 + (z + 0.5 - cz) ** 2
            if dxz2 > (R + 0.5) ** 2 or (x, z) in keep or not P.in_box(x, z):
                continue
            col = False
            gy = P.ground_y(x, z)
            for y in range(gy, int(cy + R) + 2):
                d = math.sqrt(dxz2 + (y + 0.5 - cy) ** 2)
                if d > R:
                    continue
                if d > R - 1:
                    layer = 0
                elif d > R - 2.3:
                    layer = 1
                else:
                    continue
                col = True
                if y - gy < P.blocks(LT.SPHERE_DARK_BASE):
                    blk = LT.SPHERE_DARK
                elif layer == 0:
                    blk = LT.sphere_glass(y + 0.5 - cy, (y - g - P.blocks(LT.SPHERE_DARK_BASE)) / max(1.0, cy + R - g - P.blocks(LT.SPHERE_DARK_BASE)))
                else:
                    blk = LT.SPHERE_SOURCE
                out.set(x, y, z, blk)
            if col and SPHERE_SKIRT:
                ys = [y for y in range(gy, int(cy + R) + 2) if (x, y, z) in out.blocks]
                low = min(ys) if ys else None
                if low is not None and gy < low <= gy + SPHERE_SKIRT:
                    for y in range(gy + 1 - SKIRT_DEEP, low):
                        out.set(x, y, z, LT.SPHERE_DARK)
            if col:
                out.hy[x, z] = (gy, int(cy + R))
            if dxz2 <= R * R - (cy - gy) ** 2 and col:  # inside the ground ring: a dark floor
                out.set(x, gy, z, "black_concrete")
                out.cols[x, z] = (gy, "black_concrete")
    return out


# -- the Eiffel Tower replica ------------------------------------------------------------------

def build_eiffel(b):
    """Half the real tower: four legs curving in to the first (28.5 m) and second (57.5 m)
    platforms, one shaft to the third (138 m), the spire to 165 m. On the footprint's own
    axes (the map's outline is turned)."""
    out = gen.Out()
    out.style = "eiffel"
    a, cx, cz, hu, hv = axes(b.cells)
    half = min(hu, hv) * 0.92  # the legs' outer corners
    g = P.ground_y(int(cx), int(cz))
    top = P.blocks(165)
    p1, p2, p3 = P.blocks(28.5), P.blocks(57.5), P.blocks(138)
    k = P.blocks(50.0)

    def w(h):
        return max(1.6, half * math.exp(-h / k))

    def leg(h):  # leg thickness, merging at the second platform
        L0 = half * 0.32
        t = min(1.0, h / p2)
        return L0 + (w(h) - L0) * t ** 1.5

    ri = int(half) + 4
    gold = LT.EIFFEL_GOLD
    out.H = int(top)
    for x in range(int(cx) - ri - 2, int(cx) + ri + 3):
        for z in range(int(cz) - ri - 2, int(cz) + ri + 3):
            u, v = local(a, cx, cz, x, z)
            au, av = abs(u), abs(v)
            if max(au, av) > half + 3:
                continue
            gy = P.ground_y(x, z)
            for hy in range(0, int(top) + 1):
                y = g + hy
                W = w(hy)
                blk = None
                if hy < p2 - 0.5:
                    L = leg(hy)
                    inleg = W - L - 0.5 <= au <= W + 0.5 and W - L - 0.5 <= av <= W + 0.5
                    if inleg:
                        onu = abs(au - W) < 0.75 or abs(au - (W - L)) < 0.75
                        onv = abs(av - W) < 0.75 or abs(av - (W - L)) < 0.75
                        if onu and onv:
                            blk = LT.EIFFEL_EDGE
                            if abs(au - W) < 0.75 and abs(av - W) < 0.75 and hy % 3 == 0:
                                blk = gold[(hy // 3) % 2]
                        elif onu or onv:
                            blk = LT.EIFFEL_LINE if (hy + int(au + av)) % 3 else LT.EIFFEL_EDGE
                    # the arch between the legs on each face, a gold line
                    if blk is None and hy < p1:
                        inner = W - leg(0)  # the legs' inner edge at the foot
                        for s in (au, av):
                            o = av if s is au else au
                            if abs(o - W) < 0.8 and s < W - leg(hy):
                                arch = p1 * 0.82 * math.sqrt(max(0.0, 1 - (s / max(1.0, inner)) ** 2))
                                if abs(hy - arch) < 0.8:
                                    blk = gold[0]
                else:
                    onu = abs(au - W) < 0.75
                    onv = abs(av - W) < 0.75
                    if au <= W + 0.5 and av <= W + 0.5 and (onu or onv) and hy < p3 + 6:
                        blk = LT.EIFFEL_EDGE if onu and onv else LT.EIFFEL_LINE
                        if onu and onv and hy % 3 == 0:
                            blk = gold[(hy // 3) % 2]
                    elif hy >= p3 + 6 and au < 1 and av < 1:  # the spire
                        blk = LT.EIFFEL_EDGE
                        if hy >= top - 1:
                            blk = LT.EIFFEL_TOP[0] if hy == top else LT.EIFFEL_TOP[1]
                # the platforms: decks a little wider than the tower, a gold rim
                for p, ext in ((p1, 3), (p2, 2), (p3, 1)):
                    if abs(hy - round(p)) < 0.5:
                        Wp = w(p) + ext
                        if au <= Wp + 0.5 and av <= Wp + 0.5:
                            rim = au > Wp - 0.5 or av > Wp - 0.5
                            hole = p == p1 and au < W - leg(p) - 1 and av < W - leg(p) - 1  # the first floor is a ring
                            if not hole:
                                blk = gold[1] if rim else "dark_oak_planks"
                    if abs(hy - round(p) - 1) < 0.5:
                        Wp = w(p) + ext
                        if au <= Wp + 0.5 and av <= Wp + 0.5 and (au > Wp - 0.5 or av > Wp - 0.5):
                            blk = LT.EIFFEL_LINE
                if blk:
                    out.set(x, y, z, blk)
                    out.hy[x, z] = (gy, g + int(top))
                    if hy == 0:
                        out.cols[x, z] = (gy, "polished_blackstone")
    # the foot of each leg: a stone pier
    for x in range(int(cx) - ri, int(cx) + ri + 1):
        for z in range(int(cz) - ri, int(cz) + ri + 1):
            u, v = local(a, cx, cz, x, z)
            W, L = w(0), leg(0)
            if W - L - 0.5 <= abs(u) <= W + 0.5 and W - L - 0.5 <= abs(v) <= W + 0.5:
                for y in range(g, g + 3):
                    out.set(x, y, z, "polished_blackstone_bricks")
    return out


# -- the Grand Prix Plaza ------------------------------------------------------------------------

def _delta(b):
    """How far the tile pass moved this building off the map's ground (buildings/deltas.json)."""
    import json
    from pathlib import Path
    try:
        d = json.loads((Path(__file__).resolve().parent / "deltas.json").read_text())
    except (OSError, ValueError):
        return 0
    return d.get(f"{b.key[0][0]}{b.key[1]}") or 0


def build_gpp(b):
    """The pit building: 19.5 m, white, glass front lit in every bay, garages opening to the
    pit lane, a dark roof with the red F1 swoosh read from the air, a white light line round
    the roof edge."""
    keep = P.keepout()
    cells = {c for c in b.cells if c not in keep}
    out = gen.Out()
    out.style = "gpp"
    bnd = gen.boundary(cells)
    a, cx, cz, hu, hv = axes(cells)
    gys = sorted(P.ground_y(*c) for c in list(cells)[::50])
    gmed = gys[len(gys) // 2]
    roof = gmed + P.up(19.5)
    out.H = roof - gmed
    pit = P.PIT_LINE[::4]

    def dpit(x, z):
        return min(math.hypot(px - x, pz - z) for px, pz in pit)

    for c in cells:
        out.hy[c] = (P.ground_y(*c), roof)
    for (x, z), (nx, nz) in bnd.items():
        g = P.ground_y(x, z)
        out.cols[x, z] = (g, "polished_andesite")
        ox, oz = gen.outward(nx, nz, x, z)
        t = gen.along(x, z, ox, oz)
        ix, iz = x - ox, z - oz
        inner = (ix, iz) in cells and (ix, iz) not in bnd
        pitside = dpit(x + ox * 8, z + oz * 8) < dpit(x, z) - 3
        for y in range(g, roof + 1):
            k = y - g
            if k == 0:
                blk = "polished_andesite"
            elif pitside and k <= 5:
                blk = "white_concrete" if t % 5 == 0 else "air"  # garage doors: 5 clear
            elif k in (6, 11, 16) or t % 8 == 0:
                blk = "white_concrete"
            else:
                blk = "light_blue_stained_glass" if pitside else "glass"
                if inner:
                    out.set(ix, y, iz, LT.PITS_ROOM)
            out.set(x, y, z, blk)
        out.set(x, roof + 1, z, LT.PITS_LINE)  # the roof edge: one white line
        if pitside:  # the pit-front canopy at 6 m, lit along its edge
            fx, fz = x + ox, z + oz
            if (fx, fz) not in cells and (fx, fz) not in P.keepout():
                cy6 = g + 6
                if GPP_CANOPY_OVER:  # the apron is the world's (the building is placed `dl` off the map's ground)
                    apron = [P.rage().surf_y.get(c, P.ground_y(*c)) for c in
                             ((fx, fz), (x + 2 * ox, z + 2 * oz), (x + 3 * ox, z + 3 * oz))]
                    cy6 = max(g, max(apron) - _delta(b)) + 6
                out.set(fx, cy6, fz, "smooth_quartz_slab[type=top]")
                fx2, fz2 = x + 2 * ox, z + 2 * oz
                if (fx2, fz2) not in P.keepout() and (fx2, fz2) not in cells:
                    out.set(fx2, cy6, fz2, LT.PITS_LINE)
    # the garages: open 8 deep behind the pit-side doors, a lit ceiling, team-coloured backs
    teams = ["blue_concrete", "red_concrete", "cyan_concrete", "orange_concrete", "green_concrete",
             "light_blue_concrete", "white_concrete", "gray_concrete", "black_concrete", "lime_concrete", "pink_concrete"]
    for (x, z), (nx, nz) in bnd.items():
        ox, oz = gen.outward(nx, nz, x, z)
        if not dpit(x + ox * 8, z + oz * 8) < dpit(x, z) - 3:
            continue
        g = P.ground_y(x, z)
        t = gen.along(x, z, ox, oz)
        for d in range(1, 10):
            ix, iz = x - ox * d, z - oz * d
            if (ix, iz) not in cells or (ix, iz) in bnd:
                break
            for k in range(1, 6):
                out.set(ix, g + k, iz, "air" if d < 9 else teams[(t // 10) % len(teams)])
            out.set(ix, g, iz, "smooth_stone")
            out.set(ix, g + 6, iz, LT.WHITE if (d + t) % 3 == 0 else "white_concrete")
    # the roof: dark, with the F1 mark drawn in red outline along the building, as the photos
    # show it (an F of two slanted bars and its stem, and the slanted 1)
    L = max(hu, hv)
    Wd = min(hu, hv)
    lu = {}
    for (x, z) in cells:
        u, v = local(a, cx, cz, x, z)
        if hv > hu:
            u, v = v, u
        lu[x, z] = (u, v)

    def mark(u, v):
        q = v / Wd
        w = u / L + q * 0.35  # the slant
        if abs(q) > 0.72:
            return False
        if -0.72 <= q <= -0.28 and -0.62 <= w <= 0.30:
            return True
        if -0.12 <= q <= 0.28 and -0.62 <= w <= 0.02:
            return True
        if -0.62 <= w <= -0.47:
            return True
        return 0.36 <= w <= 0.52

    inmark = {c for c, (u, v) in lu.items() if c not in bnd and mark(u, v)}
    for (x, z) in cells:
        if (x, z) in bnd:
            continue
        blk = "gray_concrete"
        if (x, z) in inmark:
            ring = any((x + dx, z + dz) not in inmark for dx in (-1, 0, 1) for dz in (-1, 0, 1))
            blk = "red_concrete" if ring else "black_concrete"
        out.set(x, roof, z, blk)
    return out


# -- the Campanile, the Arc, the balloon ---------------------------------------------------------

def build_campanile(b):
    """St Mark's bell tower after the Venetian: a brick shaft with pilaster strips, a white
    loggia lit warm, a white attic and a green pyramid with a gold tip."""
    out = gen.Out()
    out.style = "campanile"
    cells = b.cells
    bnd = gen.boundary(cells)
    gys = sorted(P.ground_y(*c) for c in cells)
    g = gys[len(gys) // 2]
    H = P.up(96)
    shaft, loggia, attic = int(H * 0.52), int(H * 0.62), int(H * 0.70)
    out.H = H
    a, cx, cz, hu, hv = axes(cells)
    for c in cells:
        out.hy[c] = (P.ground_y(*c), g + H)
    for (x, z) in cells:
        edge = (x, z) in bnd
        gy = P.ground_y(x, z)
        if edge:
            out.cols[x, z] = (gy, "stone_bricks")
            ox, oz = gen.outward(*bnd[(x, z)], x, z)
            t = gen.along(x, z, ox, oz)
            for y in range(gy, g + attic + 1):
                k = y - g
                if k < 3:
                    blk = "stone_bricks"
                elif k < shaft:
                    blk = "bricks" if t % 4 else "red_nether_bricks"
                elif k < loggia:
                    blk = "smooth_quartz" if t % 3 == 0 or k in (shaft, loggia - 1) or k == loggia - 2 and t % 3 == 1 else "air"
                else:
                    blk = "smooth_quartz" if (k - loggia) % 4 else "quartz_bricks"
                out.set(x, y, z, blk)
        else:
            out.set(x, g + shaft, z, "smooth_quartz")
            out.set(x, g + shaft + 1, z, LT.WARM if (x + z) % 3 == 0 else "smooth_stone")
            out.set(x, g + attic, z, "smooth_quartz")
    # the pyramid
    for x in range(int(cx) - int(hu) - 2, int(cx) + int(hu) + 3):
        for z in range(int(cz) - int(hv) - 2, int(cz) + int(hv) + 3):
            u, v = local(a, cx, cz, x, z)
            m = max(abs(u), abs(v))
            span = max(hu, hv) - 0.5
            if m > span:
                continue
            h = int((1 - m / span) * (H - attic - 2))
            out.set(x, g + attic + 1 + h, z, "waxed_oxidized_cut_copper")
            if m < 1.2:
                for y in range(g + attic + 1 + h, g + H + 1):
                    out.set(x, y, z, "gold_block" if y >= g + H - 2 else "waxed_oxidized_cut_copper")
    return out


def build_arc(b):
    """Paris's Arc de Triomphe: a stone block with the great arch through its long axis and
    the side arches across, a cornice, lit gold from the foot."""
    out = gen.Out()
    out.style = "arc"
    cells = b.cells
    a, cx, cz, hu, hv = axes(cells)
    gys = sorted(P.ground_y(*c) for c in cells)
    g = gys[len(gys) // 2]
    H = max(P.up(b.top_m), 14)
    out.H = H
    bnd = gen.boundary(cells)
    for (x, z) in cells:
        gy = P.ground_y(x, z)
        out.hy[x, z] = (gy, g + H)
        out.cols[x, z] = (gy, "smooth_sandstone")
        u, v = local(a, cx, cz, x, z)
        for y in range(gy, g + H + 1):
            k = y - g
            main = abs(v) < hv * 0.42 and k < H * 0.62 * math.sqrt(max(0, 1 - (v / (hv * 0.42)) ** 2)) + 1
            side = abs(u) < hu * 0.30 and k < H * 0.38 * math.sqrt(max(0, 1 - (u / (hu * 0.30)) ** 2)) + 1
            if (main or side) and k >= 1:
                blk = "air"
            elif k == int(H * 0.8) or k == H:
                blk = "chiseled_sandstone" if k < H else "smooth_sandstone_slab[type=bottom]"
            else:
                blk = "smooth_sandstone" if (x, z) in bnd or k >= int(H * 0.62) + 1 else "sandstone"
            out.set(x, y, z, blk)
        if (x, z) in bnd and (x + z) % 3 == 0:
            ox, oz = gen.outward(*bnd[(x, z)], x, z)
            if (x + ox, z + oz) not in cells:
                out.set(x + ox, gy, z + oz, LT.WARM)  # lit from the foot
    for (x, z) in cells:  # the floor under the arches
        out.set(x, P.ground_y(x, z), z, "smooth_sandstone")
    return out


def build_balloon(b):
    """The Paris balloon sign, 46 m: a lit balloon of blue and gold gores on a slim
    pedestal; a ring of chaser lights round its waist."""
    out = gen.Out()
    out.style = "balloon"
    a, cx, cz, hu, hv = axes(b.cells)
    g = P.ground_y(int(cx), int(cz))
    H = P.up(46)
    R = min(hu, hv, P.blocks(11.0))
    cy = g + H - R
    out.H = H
    ri = int(R) + 2
    for x in range(int(cx) - ri, int(cx) + ri + 1):
        for z in range(int(cz) - ri, int(cz) + ri + 1):
            dx, dz = x + 0.5 - cx, z + 0.5 - cz
            r2 = dx * dx + dz * dz
            gy = P.ground_y(x, z)
            used = False
            ang = math.atan2(dz, dx)
            gore = int((ang + math.pi) / (2 * math.pi) * 12) % 2
            for y in range(int(cy - R * 1.4), int(cy + R) + 1):
                hy_ = y + 0.5 - cy
                rr = R if hy_ >= 0 else R * max(0.15, 1 + hy_ / (R * 1.6))  # a teardrop: narrow at the foot
                d = math.sqrt(r2)
                if rr - 1.2 < d <= rr + 0.0 or (hy_ > R - 1.5 and d <= rr):
                    blk = ("blue_stained_glass" if gore else "yellow_stained_glass")
                    if abs(hy_) < 1:
                        blk = LT.WARM
                    out.set(x, y, z, blk)
                    used = True
                elif rr - 2.4 < d <= rr - 1.2:
                    out.set(x, y, z, LT.WHITE if gore else LT.GOLD)
                    used = True
            if r2 <= 2.3:  # the pedestal
                for y in range(gy, int(cy - R * 1.4) + 1):
                    out.set(x, y, z, "polished_blackstone" if r2 > 0.6 else LT.GOLD)
                used = True
                out.cols[x, z] = (gy, "polished_blackstone")
            if used:
                out.hy[x, z] = (gy, g + H)
    return out


# -- the monorail and the footbridges -----------------------------------------------------------

def _lines(pred):
    out = []
    for f in P.OSM:
        if f["kind"] == "way" and f.get("points") and pred(f["tags"]):
            out.append((f, P._dense(f["points"], False)))
    return out


MONO_UP = 11  # metres: the beam's top over the ground (rage: 9 of air, a 2 m beam)
MONO_SPAN = 30  # metres between columns


def build_monorail(b):
    """The monorail's beam on T columns behind the east side: a slim pale beam 10-11 m up,
    columns every 30 m where the ground is free, never on a road or the lap."""
    out = gen.Out()
    out.style = "monorail"
    out.elevated = True
    keep = P.keepout()
    roads = P.road_cells()
    foot = gen.FOOT
    rg = P.rage()
    for f, line in b.lines:
        last_col = -999
        run = 0.0
        prev = None
        for x, z in line:
            if prev:
                run += math.hypot(x - prev[0], z - prev[1])
            prev = (x, z)
            c = (math.floor(x), math.floor(z))
            if not P.in_box(*c) or c in foot or c in rg.above or c in rg.surf:
                continue  # over the lap the beam is rage's
            gy = P.ground_y(*c)
            top = gy + P.up(MONO_UP)
            out.set(c[0], top, c[1], "light_gray_concrete")
            out.set(c[0], top - 1, c[1], "light_gray_concrete")
            out.hy[c] = (top - 1, top)
            if run - last_col >= P.blocks(MONO_SPAN) and c not in keep and \
                    not any((c[0] + dx, c[1] + dz) in roads for dx in (-2, 0, 2) for dz in (-2, 0, 2)):
                last_col = run
                for y in range(gy + 1, top - 1):
                    out.set(c[0], y, c[1], "light_gray_concrete")
                out.set(c[0], top - 2, c[1], "smooth_stone")
                out.cols[c] = (gy + 1, "light_gray_concrete")
                out.hy[c] = (gy, top)
    return out


BRIDGE_UP = 7  # deck block over the road: 6 of air under it (rage: road + 7)
BRIDGE_W = 6.0


def build_footbridge(b):
    """A footbridge, in rage's section so the two halves join: a smooth stone deck 6 m wide
    7 over the road, white edges and soffit, glass sides 3 high, a white roof, a white light
    under each deck edge every 2 m; and a glass stair-and-lift tower at each free end. Over
    the lap the span is rage's (its plan's columns are left to it)."""
    out = gen.Out()
    out.style = "footbridge"
    out.elevated = True
    f, line = b.lines[0]
    if len(line) < 2:
        return None
    rg = P.rage()
    hw = P.blocks(BRIDGE_W) / 2
    cells = {}
    for i, (x, z) in enumerate(line):
        j = min(len(line) - 1, i + 1)
        k = max(0, i - 1)
        dx, dz = line[j][0] - line[k][0], line[j][1] - line[k][1]
        L = math.hypot(dx, dz) or 1
        px, pz = -dz / L, dx / L
        s = -hw - 1
        while s <= hw + 1:
            c = (math.floor(x + px * s), math.floor(z + pz * s))
            cells[c] = min(cells.get(c, 99), abs(s))
            s += 0.5
    if f["id"] in rg.decks:
        deck = rg.decks[f["id"]][1]
    else:
        gmax = max(P.ground_y(math.floor(x), math.floor(z)) for x, z in line)
        if FOOT_SLACK:  # the highest ground under the whole width, off the buildings, plus a pavement
            under = [rg.surf_y.get(c, P.ground_y(*c) + FOOT_SLACK) for c in cells
                     if c not in gen.FOOT and P.in_box(*c)]
            gmax = max([gmax + FOOT_SLACK] + under)
        deck = gmax + P.up(BRIDGE_UP)
    for (x, z), s in cells.items():
        if (x, z) in rg.above or (x, z) in rg.surf or (x, z) in gen.FOOT:
            continue
        edge = s > hw
        out.hy[x, z] = (deck - 1, deck + 4)
        out.set(x, deck - 1, z, "white_concrete")
        out.set(x, deck + 4, z, "white_concrete")
        if edge:
            out.set(x, deck, z, "white_concrete")
            for kk in (1, 2, 3):
                out.set(x, deck + kk, z, "light_blue_stained_glass")
            if (x + z) % 2 == 0:
                out.set(x, deck - 1, z, LT.WHITE)
        else:
            out.set(x, deck, z, "smooth_stone")
            for kk in (1, 2, 3):
                out.set(x, deck + kk, z, "air")
    # the end towers, where the ground is free
    keep = P.keepout()
    for (x, z) in (line[0], line[-1]):
        c0 = (math.floor(x), math.floor(z))
        tower = [(c0[0] + dx, c0[1] + dz) for dx in range(-2, 3) for dz in range(-2, 3)]
        if any(c in keep or c in gen.FOOT or c in rg.above for c in tower):
            continue
        g = min(P.ground_y(*c) for c in tower)
        for c in tower:
            edge = abs(c[0] - c0[0]) == 2 or abs(c[1] - c0[1]) == 2
            out.cols[c] = (g, "polished_andesite")
            out.hy[c] = (g, deck + 4)
            for y in range(g, deck + 5):
                if edge:
                    corner = abs(c[0] - c0[0]) == 2 and abs(c[1] - c0[1]) == 2
                    blk = "white_concrete" if corner or y in (g, deck, deck + 4) else "light_blue_stained_glass"
                    if (c[0] == c0[0] or c[1] == c0[1]) and (g < y <= g + 4 or deck < y <= deck + 3):
                        blk = "air"  # the doorways, at the street and onto the deck
                else:
                    blk = "air" if y not in (g, deck + 4) else ("smooth_stone" if y == g else LT.WHITE)
                out.set(c[0], y, c[1], blk)
    return out


_SYN = None


def load():
    """The synthetic pieces: the monorail (one, all its ways) and each footbridge."""
    global _SYN
    if _SYN is not None:
        return _SYN
    out = []
    mono = _lines(lambda t: t.get("railway") == "monorail")
    if mono:
        cells = {(math.floor(x), math.floor(z)) for _, ln in mono for x, z in ln}
        cells = {c for c in cells if P.in_box(*c)}
        b = _synthetic(900000001, "Las Vegas Monorail", cells, "monorail")
        b.lines = mono
        b.bottom_m = MONO_UP - 2
        out.append(b)
    fb = _lines(lambda t: t.get("bridge") and t.get("highway") in ("footway", "corridor", "steps", "pedestrian"))
    for f, ln in fb:
        cells = {(math.floor(x), math.floor(z)) for x, z in ln}
        cells = {c for c in cells if P.in_box(*c)}
        if len(cells) < 12 or not (cells & P.road_cells()):
            continue  # only the bridges over a street: walkways inside the resorts are left to the ground
        b = _synthetic(f["id"], f["tags"].get("name", "footbridge"), cells, "footbridge", f["tags"])
        b.lines = [(f, ln)]
        b.bottom_m = BRIDGE_UP - 1
        b.crosses_lap = False  # the span over the lap is rage's; ours stops at its plan
        out.append(b)
    _SYN = out
    return out
