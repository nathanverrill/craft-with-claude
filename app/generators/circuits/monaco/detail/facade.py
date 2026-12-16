"""Grian's Belle Epoque facade engine for Monaco's landmarks (run from app/).

A building is its OSM footprint, turned into its own axes: u along its long side,
v across it. It is split into zones (masses), each with a floor, a list of
storeys, a cornice and a roof. Walls are laid by bay along each face, two depths
deep: piers and columns on the face, windows one block back. Everything stays
inside the footprint; only the cornice lip and the balustrade's statues may
reach one block past it, never near the lap.
"""
import math
from collections import deque

from builds.monaco.buildings import plan as P

N4 = ((1, 0), (-1, 0), (0, 1), (0, -1))


def footprint(key):
    b = [b for b in P.load() if b.key == key][0]
    return b, set(b.cells) - P.keepout()


class Frame2:
    """u, v axes of a footprint (principal axis, or a given angle in degrees)."""

    def __init__(self, cells, angle=None, centre=None):
        xs = [c[0] + 0.5 for c in cells]
        zs = [c[1] + 0.5 for c in cells]
        mx, mz = centre or (sum(xs) / len(xs), sum(zs) / len(zs))
        if angle is None:
            sxx = sum((x - mx) ** 2 for x in xs)
            szz = sum((z - mz) ** 2 for z in zs)
            sxz = sum((x - mx) * (z - mz) for x, z in zip(xs, zs))
            a = 0.5 * math.atan2(2 * sxz, sxx - szz)
        else:
            a = math.radians(angle)
        self.mx, self.mz, self.a = mx, mz, a
        self.ux, self.uz = math.cos(a), math.sin(a)

    def uv(self, x, z):
        dx, dz = x + 0.5 - self.mx, z + 0.5 - self.mz
        return dx * self.ux + dz * self.uz, -dx * self.uz + dz * self.ux

    def xz(self, u, v):
        return (math.floor(self.mx + u * self.ux - v * self.uz), math.floor(self.mz + u * self.uz + v * self.ux))


def depth(cells):
    """4-neighbour distance from outside: 0 on the outline."""
    d = {}
    q = deque()
    for (x, z) in cells:
        if any((x + dx, z + dz) not in cells for dx, dz in N4):
            d[x, z] = 0
            q.append((x, z))
    while q:
        x, z = q.popleft()
        for dx, dz in N4:
            c = (x + dx, z + dz)
            if c in cells and c not in d:
                d[c] = d[x, z] + 1
                q.append(c)
    return d


def normals(cells, d):
    """Smoothed outward direction of each outline cell."""
    raw = {}
    for (x, z), k in d.items():
        if k:
            continue
        nx = sum(dx for dx, dz in N4 if (x + dx, z + dz) not in cells)
        nz = sum(dz for dx, dz in N4 if (x + dx, z + dz) not in cells)
        raw[x, z] = (nx, nz)
    out = {}
    for (x, z) in raw:
        sx = sz = 0
        for i in range(-3, 4):
            for j in range(-3, 4):
                if (x + i, z + j) in raw:
                    sx += raw[x + i, z + j][0]
                    sz += raw[x + i, z + j][1]
        L = math.hypot(sx, sz) or 1
        out[x, z] = (sx / L, sz / L)
    return out


class Palette(dict):
    def __getattr__(self, k):
        return self[k]


CREAM = Palette(
    plinth="sandstone", rust="cut_sandstone", wall="smooth_sandstone", attic="end_stone_bricks",
    trim="smooth_quartz", trim_slab="smooth_quartz_slab", column="quartz_pillar", cap="chiseled_quartz_block",
    glass="glass", pane="glass_pane", baluster="sandstone_wall", floor="smooth_stone",
    roof=["waxed_weathered_cut_copper", "waxed_oxidized_cut_copper"], roof_top="waxed_oxidized_cut_copper",
    roof_slab="waxed_oxidized_cut_copper_slab", dormer="smooth_quartz", interior="air",
)


class Zone:
    """One mass: cells where `test(u, v)` holds; floor y F (the top of the ground at its
    front); storeys bottom up as (kind, height); roof (kind, rise) over the top."""

    def __init__(self, name, test, F, storeys, roof=("mansard", 7), pal=CREAM, bay=8, faces=None,
                 balustrade=True):
        self.name, self.test, self.F, self.storeys, self.roof = name, test, F, storeys, roof
        self.pal, self.bay, self.faces, self.balustrade = pal, bay, faces, balustrade
        self.eave = F + sum(h for _, h in storeys)  # the top of the cornice


def face_of(fr, n):
    """Which face an outward normal belongs to, in the building's axes, and the
    coordinate that runs along that face."""
    nu = n[0] * fr.ux + n[1] * fr.uz
    nv = -n[0] * fr.uz + n[1] * fr.ux
    if abs(nv) >= abs(nu):
        return ("v+" if nv > 0 else "v-")
    return ("u+" if nu > 0 else "u-")


class Building:
    def __init__(self, cube, cells, fr, zones, keep=None):
        self.c, self.cells, self.fr, self.zones = cube, cells, fr, zones
        self.keep = keep or set()
        self.zone_of = {}
        for (x, z) in cells:
            u, v = fr.uv(x, z)
            for zn in zones:
                if zn.test(u, v):
                    self.zone_of[x, z] = zn
                    break
        self.zcells = {zn.name: {c for c, k in self.zone_of.items() if k is zn} for zn in zones}
        self.d = {}
        self.n = {}
        for zn in zones:
            cs = self.zcells[zn.name]
            dz = depth(cs)
            self.d.update(dz)
            self.n.update(normals(cs, dz))
        self.all_d = depth(set(self.zone_of))

    def along(self, x, z, face):
        u, v = self.fr.uv(x, z)
        return u if face[0] == "v" else v

    def lower_neighbour(self, x, z, zn):
        """The highest eave of the zones outside this cell (the ground's if none)."""
        best = None
        for dx, dz in N4:
            o = (x + dx, z + dz)
            k = self.zone_of.get(o)
            if k is zn:
                continue
            e = k.eave if k else None
            if e is not None and (best is None or e > best):
                best = e
        return best

    # -- the pass -----------------------------------------------------------------------------

    def build(self, wall_fn, roof_fn=None, clear_top=None):
        c = self.c
        for (x, z), zn in self.zone_of.items():
            g = P.ground_y(x, z)
            k = self.d[x, z]
            out = k == 0
            top = clear_top or c.y1
            # clear what stands here now, above the ground and the plinth
            lo = min(g, zn.F) + 1
            for y in range(lo, top + 1):
                c.set(x, y, z, "air")
            # foundation / plinth up to the floor
            for y in range(min(g, zn.F) - 2, zn.F + 1):
                if y > g or k == 0:
                    c.set(x, y, z, zn.pal.plinth if out else zn.pal.floor)
            if out:
                face = face_of(self.fr, self.n[x, z])
                s = self.along(x, z, face)
                low = self.lower_neighbour(x, z, zn)
                y = zn.F + 1
                for kind, h in zn.storeys:
                    for r in range(h):
                        b = wall_fn(self, zn, face, s, kind, r, h, x, y, z)
                        if b:
                            c.set(x, y, z, b)
                        y += 1
            else:
                # floors at each storey line, hidden light under the ground floor's
                y = zn.F
                for kind, h in zn.storeys[:-1]:
                    if kind in ("band", "entab"):
                        c.set(x, y, z, zn.pal.floor)
                    y += h
            (roof_fn or self.roof)(zn, x, z, k)

    def roof(self, zn, x, z, k):
        """Mansard: a steep copper slope from the cornice, dark at the eave to light at the
        crest, then a flat top. k is the depth in from the outline."""
        kind, rise = zn.roof
        c, pal = self.c, zn.pal
        R = zn.eave  # the cornice's top row
        if kind == "flat":
            c.set(x, R, z, pal.trim if k == 0 else pal.floor)
            return
        if kind == "terrace":
            c.set(x, R, z, pal.trim if k == 0 else "smooth_stone")
            return
        # mansard rows: depth 1, 2 ... carry heights; behind the balustrade
        prof = [0, 2, 4, 5, 6, 7, 7, 7]  # rise in blocks by depth (0: the balustrade ring)
        if k == 0:
            return
        h = prof[min(k, len(prof) - 1)]
        h = min(h, rise)
        for y in range(R, R + h + 1):
            t = (y - R) / max(1, rise)
            blk = pal.roof[0] if t < 0.45 else pal.roof[1]
            c.set(x, y, z, blk)
        if k >= rise:
            c.set(x, R + h, z, pal.roof_top)


# -- walls -----------------------------------------------------------------------------------------

def bay_pos(s, bay, off=0.0):
    return int(math.floor(s - off)) % bay


def classic_wall(b, zn, face, s, kind, r, h, x, y, z, door=None):
    """The Beaux-Arts wall by storey kind, per bay of zn.bay: paired columns, arched
    windows one back, banded rustication below. Windows set back: the face cell goes
    to air and the cell behind it to glass."""
    pal = zn.pal
    p = bay_pos(s, zn.bay)
    win = 3 <= p <= zn.bay - 3
    mid = p == zn.bay // 2 + (0 if zn.bay % 2 else 0)
    if kind == "plinth":
        return pal.plinth
    if kind == "rust":  # rusticated ground floor, round-arched openings
        if r == 0:
            return pal.plinth
        if win and 1 <= r <= h - 2:
            set_back(b, x, y, z, pal.glass)
            return "air"
        if win and r == h - 1 and mid:
            set_back(b, x, y, z, pal.glass)
            return "air"
        return pal.rust if r % 2 else pal.wall
    if kind == "noble":  # the piano nobile: paired columns, tall arched windows with sills
        if p in (0, 2):
            return pal.cap if r == h - 1 else (pal.trim if r == 0 else pal.column)
        if r == 0:
            return pal.trim_slab + "[type=top]" if win else pal.wall
        if win and 1 <= r <= h - 3:
            set_back(b, x, y, z, pal.glass)
            return "air"
        if win and r == h - 2 and mid:
            set_back(b, x, y, z, pal.glass)
            return "air"
        return pal.wall
    if kind == "upper":  # a plain upper storey: smaller windows, square heads
        if p == 0:
            return pal.trim
        if win and 1 <= r <= h - 2:
            set_back(b, x, y, z, pal.glass)
            return "air"
        return pal.attic if r == h - 1 else pal.wall
    if kind == "band":
        return pal.trim
    if kind == "entab":
        return pal.trim if r == 0 else pal.wall
    if kind == "cornice":
        lip(b, x, y, z, pal.trim_slab + "[type=top]")
        return pal.trim
    if kind == "balus":
        if not zn.balustrade:
            return None
        if r == 0:
            return pal.trim if p == 0 else pal.baluster
        return pal.trim_slab + "[type=bottom]" if p else pal.trim
    if kind == "attic":
        return pal.attic if p else pal.trim
    return pal.wall


def set_back(b, x, y, z, blk):
    """The cell behind a face cell (one in from the outline) gets the window."""
    for dx, dz in N4:
        cc = (x + dx, z + dz)
        if b.d.get(cc) == 1 and b.zone_of.get(cc) is b.zone_of.get((x, z)):
            b.c.set(cc[0], y, cc[1], blk)


def lip(b, x, y, z, blk):
    """A one-block cornice lip past the face, never near the lap or over another's cell."""
    for dx, dz in N4:
        cc = (x + dx, z + dz)
        if cc in b.zone_of or cc in b.keep:
            continue
        if b.c.get(cc[0], y, cc[1]) in ("air", "cave_air"):
            b.c.set(cc[0], y, cc[1], blk)


# -- statement pieces ------------------------------------------------------------------------------

def dome(c, cx, cz, r, y0, rib="waxed_weathered_cut_copper", skin="waxed_oxidized_cut_copper",
         lantern=True, finial="lightning_rod", ribs=8, squash=1.0):
    """A copper dome on a ring at y0 (centre cx, cz in block coords, may be .5), ribbed,
    a lantern and finial on top. Returns the top y."""
    top = y0
    R = r + 0.5
    for x in range(math.floor(cx - R), math.ceil(cx + R) + 1):
        for z in range(math.floor(cz - R), math.ceil(cz + R) + 1):
            dx, dz = x + 0.5 - cx, z + 0.5 - cz
            dd = math.hypot(dx, dz)
            if dd > R:
                continue
            hgt = math.sqrt(max(0.0, R * R - dd * dd)) * squash
            ang = math.atan2(dz, dx)
            is_rib = ribs and abs(((ang / (2 * math.pi) * ribs) % 1) - 0.5) > 0.42
            for y in range(y0, y0 + int(round(hgt)) + 1):
                outer = math.hypot(dd, (y - y0) / squash) > R - 1.3
                c.set(x, y, z, (rib if is_rib else skin) if outer else "air")
            top = max(top, y0 + int(round(hgt)))
    cxi, czi = math.floor(cx), math.floor(cz)
    if lantern:
        for y in range(top + 1, top + 4):
            for i in (-1, 0, 1):
                for j in (-1, 0, 1):
                    corner = i and j
                    if corner:
                        c.set(cxi + i, y, czi + j, "smooth_quartz" if y < top + 3 else "waxed_oxidized_cut_copper")
                    elif (i, j) == (0, 0):
                        c.set(cxi, y, czi, "lantern" if y == top + 1 else "air")
                    else:
                        c.set(cxi + i, y, czi + j, "air" if y < top + 3 else "waxed_oxidized_cut_copper")
        c.set(cxi, top + 4, czi, "waxed_oxidized_cut_copper")
        c.set(cxi, top + 5, czi, "gold_block")
        c.set(cxi, top + 6, czi, finial)
        return top + 6
    c.set(cxi, top + 1, czi, finial)
    return top + 1


def statue(c, x, y, z, kind=0):
    """A figure suggested in blocks on a pedestal: plinth, robe, shoulders, head."""
    c.set(x, y, z, "smooth_quartz")
    c.set(x, y + 1, z, "polished_diorite" if kind % 2 else "calcite")
    c.set(x, y + 2, z, "diorite_wall")
    c.set(x, y + 3, z, "white_concrete_powder" if kind % 3 == 2 else "calcite")
