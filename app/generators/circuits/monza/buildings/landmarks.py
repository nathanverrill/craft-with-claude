"""Monza landmarks (keralis): the race buildings along the main straight.

  pits         Palazzina Box: 230 m of garages on the pit lane (open, 5 high, a team
               colour on each back wall), a glazed office floor and a glazed
               hospitality floor above, a white ribbed roof terrace with a glass rail.
  podium       Podio: the round deck out over the pit lane at the pit building's first
               floor (8 blocks of air under it), the three steps facing the straight,
               a glass rail, a dark disc of canopy on four posts, and the footbridge
               back to the pit building.
  hospitality  two glazed storeys under a white roof drawn in triangles (the tensile
               roof in the photo).
  medical      the Centro Medico: white, a red band, a red cross on the roof.
  stand        every grandstand: rows rising one block every two away from the track
               they watch; the main-straight three (Centrale, Laterali) in concrete
               under a white cantilever roof, the rest open steel stands on legs.
  tower        Torre Nord and Torre Sud, the old timing towers: a slender white
               shaft, a glazed cabin with an overhanging roof, a lightning rod.
  unit         the teams' trucks and motorhomes parked in rows on Paddock 1.
"""
import math
import random

from . import gen
from . import plan as P

DIRS = gen.DIRS
N4 = gen.N4
KINDS = ("pits", "podium", "hospitality", "medical", "stand", "tower", "unit")
TEAMS = ["orange_concrete", "blue_concrete", "red_concrete", "cyan_concrete", "green_concrete", "black_concrete",
         "white_concrete", "light_blue_concrete", "purple_concrete", "yellow_concrete", "gray_concrete"]
PODIUM_LIFT = 8  # the podium deck's top above the pit lane's ground


class Synthetic(P.Building):
    def __init__(self, fid, name, cells, kind, eave_m=4.0):
        f = {"kind": "synthetic", "id": fid, "tags": {"name": name, "building": "yes"}}
        super().__init__(f, cells, kind)
        self.eave_m = eave_m


def _finish(o, cells, base, top, found="light_gray_concrete"):
    o.hy = {c: (base, top) for c in cells}
    for c in cells:
        o.cols.setdefault(c, (base + 1, found))  # foundations fill from base down to the ground
    o.H = top - base
    if not hasattr(o, "over"):
        o.over = set()
    return o


def _faces(cells):
    """Per boundary cell, the outside directions."""
    out = {}
    for x, z in cells:
        outs = [(dx, dz) for dx, dz in N4 if (x + dx, z + dz) not in cells]
        if outs:
            out[x, z] = outs
    return out


def _base(cells):
    return min(P.ground_y(*c) for c in cells)


def pits_floor(cells):
    """The garages open level with the pit lane: the median ground just outside the
    pit-lane face (the footprint's own pad is levelled at its lowest corner)."""
    front = sorted(P.ground_y(x - 2, z) for (x, z) in cells if (x - 1, z) not in cells)
    return front[len(front) // 2]


# -- the pit building ---------------------------------------------------------------------------

def build_pits(b):
    keep = P.keepout()
    cells = {c for c in b.cells if c not in keep}
    o = gen.Out()
    o.style, o.over = "pits", set()
    g = pits_floor(cells)
    faces = _faces(cells)
    G_TOP = g + 7      # the lintel: 6 of air in each garage door
    F1 = g + 8         # first floor slab (offices; the podium's deck and footbridge are level with it)
    F2 = g + 12        # second floor slab (hospitality)
    ROOF = g + 16
    zs = sorted({z for _, z in cells})
    z0 = zs[0]
    team_of = lambda z: TEAMS[((z - z0) // 12) % len(TEAMS)]
    west_x = {}  # the pit-lane face of each row
    for x, z in cells:
        west_x[z] = min(west_x.get(z, x), x)
    for (x, z) in cells:
        f = faces.get((x, z), [])
        o.set(x, g, z, "light_gray_concrete" if x - west_x[z] < 16 else "smooth_stone")
        pitside = (-1, 0) in f
        paddock = (1, 0) in f
        ends = (0, -1) in f or (0, 1) in f
        depth = x - west_x[z]
        # ground floor: garages 15 deep from the pit lane, a corridor and service rooms behind
        for y in range(g + 1, G_TOP + 1):
            if pitside:
                blk = "white_concrete" if (z - z0) % 12 == 0 else "air"
                if y == G_TOP and blk == "air":
                    blk = "air"
            elif paddock or ends:
                blk = "white_concrete" if (y > g + 3 or (z - z0) % 6 not in (2, 3)) else "glass"
                if ends and depth < 15 and y <= g + 4 and (z - z0) % 12 not in (0,):
                    blk = "white_concrete"
            elif depth == 15:
                blk = team_of(z)  # the back wall of the garage, in its team's colour
            elif (z - z0) % 12 == 0 and depth < 15:
                blk = "light_gray_concrete"  # the wall between two garages
            else:
                blk = "air"
            o.set(x, y, z, blk)
        if pitside:
            o.set(x, G_TOP, z, "white_concrete")  # lintel... then the door is 4 high
            o.set(x, G_TOP - 1, z, "air" if (z - z0) % 12 else "white_concrete")
        # floor slabs
        o.set(x, F1, z, "white_concrete" if (pitside or paddock or ends) else "smooth_stone")
        o.set(x, F2, z, "white_concrete" if (pitside or paddock or ends) else "smooth_stone")
        for y in (F1 + 1, F1 + 2, F1 + 3, F2 + 1, F2 + 2, F2 + 3):
            if pitside or paddock or ends:
                blk = "white_concrete" if (z - z0) % 6 == 0 else "light_gray_stained_glass" \
                    if y < F2 else "glass"
            else:
                blk = "air"
            o.set(x, y, z, blk)
        # a lit office behind one window in five
        if (pitside or paddock) and (z * 7 + x) % 5 == 0:
            ix = x + (1 if pitside else -1)
            if (ix, z) in cells and (ix, z) not in faces:
                o.set(ix, F1 + 1, z, "glowstone")
        # the ribbed roof terrace
        o.set(x, ROOF, z, "smooth_quartz" if (z - z0) % 4 else "light_gray_concrete")
        if f:
            o.set(x, ROOF + 1, z, "glass_pane")
        # the hospitality floor steps back two from the pit lane: a terrace over the garages
    for (x, z) in cells:
        if x - west_x[z] < 2:
            for y in (F2 + 1, F2 + 2, F2 + 3):
                o.set(x, y, z, "air")
            o.set(x, F2 + 1, z, "glass_pane")
            o.set(x, ROOF, z, "air")
            o.set(x, ROOF + 1, z, "air")
        elif x - west_x[z] == 2:
            for y in (F2 + 1, F2 + 2, F2 + 3):
                o.set(x, y, z, "white_concrete" if (z - z0) % 6 == 0 else "glass")
            o.set(x, ROOF + 1, z, "glass_pane")
    # pit-lane canopy: a thin white slab out one over the garage doors (5 above the lane)
    for z in zs:
        x = west_x[z] - 1
        if (x, z) not in keep and P.in_box(x, z):
            o.set(x, g + 7, z, "smooth_quartz_slab[type=bottom]", True)
    return _finish(o, cells, g, ROOF + 1)


# -- the podium over the pit lane ------------------------------------------------------------------

def build_podium(b):
    """Its blocks are all PODIUM_LIFT above the ground or higher: the tile grid lets
    them stand over the keep-out."""
    o = gen.Out()
    o.style = "podium"
    cells = set(b.cells)
    pits = next((x for x in P.load() if x.kind == "pits"), None)
    g = pits_floor({c for c in pits.cells if c not in P.keepout()}) if pits else _base(cells)
    deck = g + PODIUM_LIFT
    cx = sum(c[0] for c in cells) / len(cells)
    cz = sum(c[1] for c in cells) / len(cells)
    faces = _faces(cells)
    for (x, z) in cells:
        o.set(x, deck - 1, z, "gray_concrete")       # the dark underside
        o.set(x, deck, z, "smooth_quartz")
        if (x, z) in faces:
            o.set(x, deck + 1, z, "glass_pane")
        r = math.hypot(x + 0.5 - cx, z + 0.5 - cz)
        # the canopy: a dark disc on four posts
        o.set(x, deck + 6, z, "gray_concrete" if r > 3.5 else "gray_stained_glass")
    # the three steps, facing the straight (west), winner in the middle
    mx, mz = math.floor(cx) - 1, math.floor(cz)
    for dz, top in ((-2, "white_concrete"), (-1, "white_concrete"), (0, "smooth_quartz"), (1, "smooth_quartz"),
                    (2, "smooth_quartz_slab[type=bottom]"), (3, "smooth_quartz_slab[type=bottom]")):
        for dx in (0, 1):
            if dz in (0, 1):
                o.set(mx + dx, deck + 1, mz + dz, "white_concrete")
                o.set(mx + dx, deck + 2, mz + dz, top)
            else:
                o.set(mx + dx, deck + 1, mz + dz, top)
    for dx, dz in ((-1, -1), (1, -1), (-1, 1), (1, 1)):
        px, pz = round(cx + dx * 3.5), round(cz + dz * 3.5)
        if (px, pz) in cells:
            for y in range(deck + 1, deck + 6):
                o.set(px, y, pz, "polished_blackstone_wall")
    # the footbridge (OSM 219396384) east to the pit building's first floor
    fb = P.BY_ID.get(("way", 219396384))
    if fb:
        line = P._dense(fb["points"])
        bridge = set()
        for lx, lz in line:
            for dz in (-1, 0, 1):
                bridge.add((math.floor(lx), math.floor(lz) + dz))
        pitc = pits.cells if pits else set()
        for (x, z) in bridge:
            if (x, z) in cells or (x, z) in pitc:
                continue
            for y in range(deck - 5, deck - 1):
                o.set(x, y, z, "air")
            o.set(x, deck - 1, z, "gray_concrete")
            o.set(x, deck, z, "smooth_quartz")
            edge = (x, z - 1) not in bridge or (x, z + 1) not in bridge
            o.set(x, deck + 1, z, "glass_pane" if edge else "air")
            for y in range(deck + 2, deck + 4):
                o.set(x, y, z, "air")
        # the opening in the pit building's facade where the bridge lands
        if pits:
            zs = {z for _, z in bridge}
            for z in zs:
                row = [c for c in pitc if c[1] == z]
                if row:
                    wx = min(c[0] for c in row)
                    for y in range(deck + 1, deck + 4):
                        o.set(wx, y, z, "air")
                    o.set(wx, deck, z, "smooth_quartz")
    # clear the podium's space: under the deck (down to 6 over the pit lane) and over it
    for (x, z) in cells:
        for y in list(range(deck - 5, deck - 1)) + list(range(deck + 1, deck + 6)):
            if (x, y, z) not in o.blocks:
                o.set(x, y, z, "air")
    o.over = set()
    o.hy = {c: (g, deck + 6) for c in cells}
    o.H = PODIUM_LIFT + 6
    o.lifted = deck - 5
    return o


# -- hospitality and medical centre ----------------------------------------------------------------

def build_hospitality(b):
    keep = P.keepout()
    cells = {c for c in b.cells if c not in keep}
    o = gen.Out()
    o.style, o.over = "hospitality", set()
    g = _base(cells)
    faces = _faces(cells)
    top = g + 10
    for (x, z) in cells:
        f = faces.get((x, z))
        o.set(x, g, z, "smooth_stone")
        if f:
            t = z if any(dx for dx, _ in f) else x
            for y in range(g + 1, top):
                if y in (g + 5, top - 1):
                    blk = "white_concrete"
                elif t % 5 == 0:
                    blk = "white_concrete"
                else:
                    blk = "glass" if y <= g + 4 else "light_gray_stained_glass"
                o.set(x, y, z, blk)
            o.set(x, top, z, "white_concrete")
            o.set(x, top + 1, z, "smooth_quartz_slab[type=bottom]")
        else:
            o.set(x, g + 5, z, "smooth_stone")
            if (x * 5 + z * 3) % 23 == 0:
                o.set(x, g + 4, z, "glowstone")
            tri = (x - z) % 14 == 0 or (x + z) % 14 == 0 or z % 14 == 0
            o.set(x, top, z, "light_gray_concrete" if tri else "white_concrete")
    return _finish(o, cells, g, top + 1)


def medical_extra(b, o):
    """A red band under the roof and a red cross on it."""
    if not o.hy:
        return
    bnd = gen.boundary(set(o.hy))
    for (x, z) in bnd:
        g, top = o.hy[x, z]
        o.set(x, top - 1, z, "red_concrete")
    xs = sorted(c[0] for c in o.hy)
    zs = sorted(c[1] for c in o.hy)
    cx, cz = xs[len(xs) // 2], zs[len(zs) // 2]
    for d in range(-3, 4):
        for c in ((cx + d, cz), (cx, cz + d), (cx + d, cz + 1), (cx + 1, cz + d)):
            if c in o.hy and c not in bnd:
                o.set(c[0], o.hy[c][1], c[1], "red_concrete")


def build_medical(b):
    keep = P.keepout()
    cells = {c for c in b.cells if c not in keep}
    b.eave_m = 7.0
    b.kind, b.flat = "modern", True
    o = gen.build(b, cells)
    b.kind = "medical"
    if o is not None:
        medical_extra(b, o)
    return o


# -- grandstands ------------------------------------------------------------------------------------

def stand_facing(cells):
    """The axis direction from the stand towards the nearest track it watches."""
    cx = sum(c[0] for c in cells) / len(cells)
    cz = sum(c[1] for c in cells) / len(cells)
    _, p = P.nearest_on([P.LAP_LINE, P.PIT_LINE] + P.RACE_LINES, cx, cz)
    dx, dz = p[0] - cx, p[1] - cz
    if abs(dx) >= abs(dz):
        return (1 if dx > 0 else -1, 0)
    return (0, 1 if dz > 0 else -1)


def build_stand(b):
    """Rows rise one block every two away from the track, counted from the front of each
    line across the stand (a stand beside a curve or a slanted straight has a slanted
    front), each line on its own ground, so a long stand steps with the slope."""
    keep = P.keepout()
    cells = {c for c in b.cells if c not in keep}
    if len(cells) < 6:
        return None
    o = gen.Out()
    o.style, o.over = "stand", set()
    fx, fz = stand_facing(cells)
    covered = b.id in P.COVERED_STANDS
    permanent = covered or len(cells) > 800
    rng = random.Random(b.id)
    seat = "dark_prismarine_stairs" if covered else rng.choice(["prismarine_brick_stairs", "dark_prismarine_stairs",
                                                                "red_nether_brick_stairs", "stone_brick_stairs"])
    side_blk = "light_gray_concrete" if permanent else "blue_concrete"
    key = (lambda c: c[1]) if fx else (lambda c: c[0])  # the line across the stand a cell is on
    proj = lambda c: c[0] * fx + c[1] * fz
    lines = {}
    for c in cells:
        lines.setdefault(key(c), []).append(c)
    front, g0, depth = {}, {}, {}
    for k, cs in lines.items():
        front[k] = max(proj(c) for c in cs)
        fr = [c for c in cs if proj(c) == front[k]]
        g0[k] = P.ground_y(*fr[0])
        depth[k] = max(front[k] - proj(c) for c in cs)
    # smooth the line grounds a little so neighbouring lines step at most one at a time
    ks = sorted(g0)
    for k in ks:
        near = [g0[q] for q in range(k - 3, k + 4) if q in g0]
        g0[k] = sorted(near)[len(near) // 2]
    max_row = 15
    faces = _faces(cells)
    hy = {}
    for (x, z) in cells:
        k = key((x, z))
        base = g0[k]
        d = front[k] - proj((x, z))
        row = min(max_row, d // 2)
        seat_y = base + 3 + row
        top_seat = base + 3 + min(max_row, depth[k] // 2)
        f = faces.get((x, z), [])
        back = (-fx, -fz) in f
        side = any(dd in f for dd in ((fz, fx), (-fz, -fx)))
        o.set(x, base, z, "smooth_stone")
        o.cols[x, z] = (base + 1, "light_gray_concrete")
        hy[x, z] = (base, top_seat + (6 if covered else 2))
        if d == 0:  # the front parapet, with a rail
            for y in range(base + 1, base + 3):
                o.set(x, y, z, "white_concrete")
            o.set(x, base + 3, z, "glass_pane")
            if covered:
                o.set(x, top_seat + 6, z, "smooth_quartz_slab[type=bottom]")
            continue
        if side or back:
            hi = seat_y + 2 if not covered else top_seat + 6
            for y in range(base + 1, hi + 1):
                glazed = covered and back and seat_y + 2 < y < top_seat + 6 and (x + z) % 4
                o.set(x, y, z, "light_gray_stained_glass" if glazed else side_blk)
            continue
        if d // 2 > max_row:  # behind the last row: the concourse at the top
            o.set(x, seat_y, z, "smooth_stone_slab[type=top]")
        elif d % 2 == 1:
            o.set(x, seat_y, z, f"{seat}[facing={DIRS[(-fx, -fz)]},half=bottom]")
        else:
            o.set(x, seat_y, z, "smooth_stone_slab[type=top]" if row else "smooth_stone")
        for y in range(seat_y + 1, seat_y + 3):
            o.set(x, y, z, "air")
        if permanent:
            leg = (x * 3 + z * 5) % 11 == 0
            fill = "light_gray_concrete" if leg else "air"
        else:
            fill = "scaffolding" if (x + z) % 4 == 0 else "air"
        for y in range(base + 1, seat_y):
            o.set(x, y, z, fill)
        if covered:  # the white roof, cantilevered from the back wall
            for y in range(seat_y + 3, top_seat + 6):
                o.set(x, y, z, "air")
            o.set(x, top_seat + 6, z, "smooth_quartz" if proj((x, z)) % 5 else "light_gray_concrete")
    for (x, z), (g, r) in hy.items():  # the stand's whole volume is its own: clear what it leaves empty
        for y in range(g + 1, r + 4):
            if (x, y, z) not in o.blocks:
                o.set(x, y, z, "air")
    o.hy = hy
    o.H = max(r - g for g, r in hy.values())
    o.ground_set = True  # each line stands on the terrain's own height: no whole-stand shift
    return o


# -- the old timing towers --------------------------------------------------------------------------

def tower_cells(name, x, z):
    """A 4 x 4 shaft and the 8 x 8 cabin's footprint, moved away from the lap until the
    cabin is outside the keep-out."""
    keep = P.keepout()
    _, p = P.nearest_on([P.LAP_LINE], x, z)
    ux, uz = x - p[0], z - p[1]
    n = math.hypot(ux, uz) or 1
    ux, uz = ux / n, uz / n
    for k in range(0, 40):
        cx, cz = round(x + ux * k), round(z + uz * k)
        cab = {(cx + dx, cz + dz) for dx in range(-4, 4) for dz in range(-4, 4)}
        if not cab & keep:
            return cab, k
    return set(), 0


def build_tower(b):
    o = gen.Out()
    o.style, o.over = "tower", set()
    cells = b.cells
    xs = sorted({c[0] for c in cells})
    zs = sorted({c[1] for c in cells})
    x0, z0 = xs[0], zs[0]
    g = _base(cells)
    shaft = {(x, z) for x in range(x0 + 2, x0 + 6) for z in range(z0 + 2, z0 + 6)}
    cab0, cab1 = g + 17, g + 21
    for (x, z) in shaft:
        edge = x in (x0 + 2, x0 + 5) or z in (z0 + 2, z0 + 5)
        for y in range(g, cab0):
            if edge:
                corner = x in (x0 + 2, x0 + 5) and z in (z0 + 2, z0 + 5)
                blk = "white_concrete" if corner or y % 4 else "light_gray_concrete"
                if not corner and y % 4 in (1, 2) and y > g + 3:
                    blk = "glass"  # the stair's slit windows
                o.set(x, y, z, blk)
            else:
                o.set(x, y, z, "air" if y > g else "smooth_stone")
    # the door, facing the lap
    o.set(x0 + 3, g + 1, z0 + 5, "air")
    o.set(x0 + 3, g + 2, z0 + 5, "air")
    o.set(x0 + 4, g + 1, z0 + 5, "air")
    o.set(x0 + 4, g + 2, z0 + 5, "air")
    for (x, z) in cells:
        edge = x in (x0, x0 + 7) or z in (z0, z0 + 7)
        o.set(x, cab0, z, "white_concrete")
        for y in range(cab0 + 1, cab1):
            o.set(x, y, z, ("light_gray_stained_glass" if y < cab1 - 1 else "white_concrete") if edge else "air")
        o.set(x, cab1, z, "white_concrete")
    for x in range(x0 - 1, x0 + 9):  # the overhanging roof
        for z in range(z0 - 1, z0 + 9):
            if (x, z) not in cells:
                o.set(x, cab1, z, "smooth_quartz_slab[type=bottom]", True)
    o.set(x0 + 3, cab1 + 1, z0 + 3, "lightning_rod")
    o.set(x0 + 4, cab0 + 1, z0 + 4, "glowstone")
    o.hy = {c: (g, cab1) for c in cells}
    o.cols = {c: (g + 1, "light_gray_concrete") for c in shaft}
    o.H = cab1 - g
    return o


# -- the paddock: trucks and motorhomes --------------------------------------------------------------

PADDOCK1 = 219396373


def paddock_units():
    f = P.BY_ID.get(("way", PADDOCK1))
    if not f:
        return []
    area = P._cells(f)
    taken = set()
    for b in P.load():
        for (x, z) in b.cells:
            for dx in range(-3, 4):
                for dz in range(-3, 4):
                    taken.add((x + dx, z + dz))
    keep = P.keepout()
    roads = P.road_cells()
    out = []
    n = 0
    xs = sorted({c[0] for c in area})
    zs = sorted({c[1] for c in area})
    # rows of units along z (the pit building's length), 3 wide, back to back in pairs with
    # an 8-block lane between pairs
    for x in range(xs[0] + 6, xs[-1] - 3, 14):
        for side in (0, 4):
            ux = x + side
            z = zs[0] + 4
            while z < zs[-1] - 14:
                L = 14 if (ux // 14 + z // 16) % 3 else 12  # motorhome or truck
                cells = {(ux + dx, z + dz) for dx in range(3) for dz in range(L)}
                if cells <= area and not cells & taken and not cells & keep and not cells & roads:
                    out.append(Synthetic(9_000_000 + n, f"unit {n}", cells, "unit", 4.0))
                    n += 1
                    z += L + 3
                else:
                    z += 2
    return out


def build_unit(b):
    o = gen.Out()
    o.style, o.over = "unit", set()
    cells = b.cells
    g = _base(cells)
    team = TEAMS[b.id % len(TEAMS)]
    xs = sorted({c[0] for c in cells})
    zs = sorted({c[1] for c in cells})
    truck = len(zs) == 12
    for (x, z) in cells:
        edge = x in (xs[0], xs[-1]) or z in (zs[0], zs[-1])
        wheel = z in (zs[1], zs[2], zs[-3], zs[-2]) and x in (xs[0], xs[-1])
        o.set(x, g + 1, z, "black_concrete" if wheel else "gray_concrete")
        o.set(x, g + 2, z, team if edge else "air")
        o.set(x, g + 3, z, ("gray_stained_glass" if (truck and z == zs[0]) or (not truck and z % 3 == 0 and x in (xs[0], xs[-1])) else "white_concrete") if edge else "air")
        if truck:
            o.set(x, g + 4, z, "white_concrete")
        else:  # the motorhome's upper deck (rage-monza, clearance pass: its awning rides 5 over the paddock)
            o.set(x, g + 4, z, "light_gray_concrete" if edge else "air")
            o.set(x, g + 5, z, ("gray_stained_glass" if z % 3 == 0 and x in (xs[0], xs[-1]) else team) if edge else "air")
            o.set(x, g + 6, z, "light_gray_concrete")
    if not truck:  # an awning out from the motorhome's side, at the upper deck: 5 of air under it
        ax = xs[-1] + 1
        for z in zs[2:-2]:
            if (ax, z) not in P.keepout():
                o.set(ax, g + 4, z, "air", True)  # where the first awning hung, too low to ride under
                o.set(ax, g + 6, z, f"{TEAMS[b.id % len(TEAMS)].replace('_concrete', '_wool')}", True)
    o.hy = {c: (g, g + (4 if truck else 6)) for c in cells}
    o.cols = {c: (g + 1, "gray_concrete") for c in cells}
    o.H = 4 if truck else 6
    return o


# -- load ---------------------------------------------------------------------------------------

_LM = None


def load():
    """The towers and paddock units (the OSM landmarks come from plan.load)."""
    global _LM
    if _LM is not None:
        return _LM
    out = []
    for key, name in P.TOWERS.items():
        f = P.BY_ID.get(key)
        if not f:
            continue
        x, z = P.FRAME.block(*f["points"][0])
        cells, moved = tower_cells(name, x, z)
        if cells:
            t = Synthetic(key[1], name, cells, "tower", 21.0)
            t.moved = moved
            out.append(t)
    out += paddock_units()
    _LM = out
    return out
