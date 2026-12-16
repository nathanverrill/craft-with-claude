"""Rwanda buildings: each structure as blocks in world coordinates (zonex).

gen.build(b) -> Out with
  blocks    {(x, y, z): block}
  piers     {(x, z): (floor_y, block)}  filled down to the ground
  cut       {(x, z): floor_y}           ground above the floor cleared (not where a block is)
  paint     {(x, z): block}             the ground's top block repainted (mud at feet, slabs of earth)
  on_ground {(x, z): [blocks]}          stacked on the ground as found (pallets, stacks, hoarding)
"""
import math
import random

from . import plan as P
from . import site as S

GLASS = "light_blue_stained_glass"
# riding clearance (rage-rwanda, finishing pass): the tower scaffold's first lift and the gate
# under it at 6, so 5 of air at the way in; canopy floors on piers, not floating over the slope
SCAFF_LIFT = 6
CANOPY_PIERS = True
SEAT = ("mangrove_stairs[facing=east]", "acacia_stairs[facing=east]", "spruce_stairs[facing=east]")


class Out:
    def __init__(self):
        self.blocks, self.piers, self.cut, self.paint, self.on_ground = {}, {}, {}, {}, {}

    def put(self, x, y, z, blk, over=True):
        if over or (x, y, z) not in self.blocks:
            self.blocks[x, y, z] = blk


def noise(x, z, seed=0, scale=7.0):
    """Smooth value noise 0..1."""
    def h(i, j):
        return random.Random((i * 73856093) ^ (j * 19349663) ^ (seed * 83492791)).random()
    fx, fz = x / scale, z / scale
    i, j = math.floor(fx), math.floor(fz)
    tx, tz = fx - i, fz - j
    tx, tz = tx * tx * (3 - 2 * tx), tz * tz * (3 - 2 * tz)
    a = h(i, j) * (1 - tx) + h(i + 1, j) * tx
    b = h(i, j + 1) * (1 - tx) + h(i + 1, j + 1) * tx
    return a * (1 - tz) + b * tz


def column_block(k, top):
    """A concrete column darkens to its foot: gray, andesite, then the light grey frame."""
    return "gray_concrete" if k == 0 else "polished_andesite" if k == 1 else "light_gray_concrete"


# -- material stacks: small things beside the big ones ---------------------------

def stack(kind, rnd):
    if kind == "bricks":
        return ["spruce_slab[type=bottom]", "bricks", "bricks"][: 2 + rnd.randint(0, 1)]
    if kind == "blocks":
        return ["spruce_slab[type=bottom]", "polished_andesite", "polished_andesite", "stone_bricks"][: 2 + rnd.randint(0, 2)]
    if kind == "cement":
        return ["spruce_slab[type=bottom]", "white_concrete_powder"]
    if kind == "rebar":
        return ["iron_chain[axis=z]"]
    if kind == "pipes":
        return ["lightning_rod[facing=east]"]
    if kind == "precast":
        return ["light_gray_concrete", "light_gray_concrete"]
    if kind == "planks":
        return ["spruce_planks", "spruce_slab[type=bottom]"]
    return ["spruce_slab[type=bottom]"]


def yard(o, x0, z0, x1, z1, seed, kinds=("bricks", "blocks", "cement", "rebar", "pipes", "planks")):
    """A laydown yard: pallets and stacks in rows with aisles, 2 x 2 lots, a gap between."""
    rnd = random.Random(seed)
    for x in range(x0, x1 - 1, 4):
        for z in range(z0, z1 - 1, 3):
            if rnd.random() < 0.3:
                continue
            kind = rnd.choice(kinds)
            st = stack(kind, rnd)
            w = 3 if kind in ("rebar", "pipes") else 2
            for dx in range(w):
                for dz in range(2):
                    if rnd.random() < 0.15:
                        continue
                    o.on_ground[x + dx, z + dz] = st if kind != "rebar" else ["iron_chain[axis=x]"]


# -- the pit building ---------------------------------------------------------------

def pit(b):
    o = Out()
    for bay in range(P.BAYS):
        z0 = P.PIT_Z0 + 10 * bay
        cx, F = P.centre_at(z0 + 5)
        d = abs(bay - (P.BAYS - 1) / 2)       # 0.5 .. 14.5 from the middle
        stage = "done" if d < 5 else "frame" if d < 10 else "early"

        def X(u):
            return cx - u
        last = bay == P.BAYS - 1
        zs = range(z0, z0 + 10 + (1 if last else 0))
        col_lines = [z0] + ([z0 + 10] if last else [])
        rows = (30, 38, 45)
        # ground slab, poured everywhere
        for z in zs:
            for u in range(30, 46):
                edge = u in (30, 45)
                blk = "smooth_stone" if edge else ("light_gray_concrete" if stage == "done" else "gray_concrete")
                o.put(X(u), F, z, blk)
                o.cut[X(u), z] = F
        # piers under the column lines and under the slab edges every 5 m
        for z in zs:
            for u in rows:
                if z in col_lines or (z - z0) % 5 == 0:
                    o.piers[X(u), z] = (F, "gray_concrete")
        top = {"done": 15, "frame": 14 if d < 7.5 else 10, "early": 6 if d < 12.5 else 3}[stage]
        # columns
        for z in col_lines:
            for u in rows:
                for k in range(1, top + 1 if stage != "done" else 15):
                    o.put(X(u), F + k, z, column_block(k - 1, top))
                if stage != "done" and (stage == "early" or top == 10):
                    for k in (1, 2):
                        o.put(X(u), F + top + k, z, "iron_bars")
        # slabs
        levels = {"done": (6, 10, 14), "frame": (6, 10, 14) if top == 14 else (6, 10), "early": (6,) if d < 12.5 else ()}[stage]
        for L in levels:
            for z in zs:
                for u in range(30, 46):
                    if stage == "early":  # formwork on props, half poured, ragged
                        n = noise(u, z, bay)
                        if u > 30 + (14.5 - d) * 6 * n + 4:
                            continue
                        blk = "spruce_planks" if n < 0.45 else "light_gray_concrete"
                        o.put(X(u), F + L, z, blk)
                        if blk == "spruce_planks" and (u % 3 == 0 and (z - z0) % 3 == 1):
                            for k in range(1, L):
                                o.put(X(u), F + k, z, "oak_fence")
                        continue
                    edge = u in (30, 45) or z in (z0,) and False
                    if stage == "done":
                        blk = "smooth_quartz" if u == 30 or u == 45 else "white_concrete"
                    else:
                        blk = "smooth_stone" if edge else "light_gray_concrete"
                    o.put(X(u), F + L, z, blk)
        if stage == "done":
            for z in zs:
                for u in range(30, 46):
                    o.put(X(u), F, z, "light_gray_concrete" if 30 < u < 45 else "smooth_stone")
                # garage back wall and the corridor behind it
                for k in range(1, 6):
                    o.put(X(42), F + k, z, "white_concrete")
                # upper floors: glazed front, white back with a window band
                for lv in (7, 11):
                    for k in range(lv, lv + 3):
                        o.put(X(30), F + k, z, GLASS if z not in col_lines else "white_concrete")
                        o.put(X(45), F + k, z, GLASS if k == lv + 1 and z not in col_lines else "white_concrete")
                # back of the ground floor closed, door every bay
                for k in range(1, 6):
                    if not ((z - z0) in (4, 5) and k <= 4):
                        o.put(X(45), F + k, z, "white_concrete")
                # parapet
                o.put(X(30), F + 15, z, "smooth_quartz")
                o.put(X(45), F + 15, z, "smooth_quartz")
            for u in range(30, 46):  # garage dividing walls (the front stays open)
                for k in range(1, 6):
                    o.put(X(u), F + k, z0, "white_concrete" if u > 30 else "smooth_quartz")
                    if last:
                        o.put(X(u), F + k, z0 + 10, "white_concrete")
                for k in range(7, 15):
                    if u in (30, 45) or k in (10,):
                        continue
            # bay ends of the finished block: frame-coloured transition column
        elif stage == "frame":
            rnd = random.Random(bay)
            # blockwork going up on the back wall, unevenly (masonry by hand)
            for z in zs:
                h = 1 + int(5 * noise(z, 0, 7, 9.0)) if d < 7.5 else int(2 * noise(z, 0, 8, 6.0))
                for k in range(1, h + 1):
                    o.put(X(45), F + k, z, "stone_bricks" if (z + k) % 5 else "polished_andesite")
            # edge protection: a rail at each open slab edge
            for L in levels:
                for z in zs:
                    o.put(X(30), F + L + 1, z, "iron_bars")
            # a pallet of blocks on each slab
            for L in levels[:-1] if top == 14 else levels:
                zz = z0 + rnd.randint(2, 6)
                for dz in range(2):
                    for du in (35, 36):
                        o.put(X(du), F + L + 1, zz + dz, "spruce_slab[type=bottom]")
                        o.put(X(du), F + L + 2, zz + dz, "bricks" if L == 6 else "white_concrete_powder")
        else:  # early: rebar mats on the ground slab where columns stand alone
            if d >= 12.5:
                for z in zs:
                    for u in range(32, 44, 2):
                        if (z - z0) % 2 == 0:
                            o.put(X(u), F + 1, z, "iron_chain[axis=z]")
    # crumbling at the far ends: the slab edge broken, mud at the feet
    for z in (P.PIT_Z0, P.PIT_Z0 + 10 * P.BAYS):
        cx, F = P.centre_at(z)
        for u in range(30, 46):
            if noise(u, z, 3, 2.5) < 0.35:
                o.blocks.pop((cx - u, F, z), None)
    for (x, z) in list(o.piers):
        for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            if random.Random(x * 7 + z * 13 + dx).random() < 0.25:
                o.paint[x + dx, z + dz] = "packed_mud" if (x + z) % 2 else "coarse_dirt"
    # laydown behind the pit building at both ends (mirrored)
    for zc in (P.PIT_Z0 + 40, P.PIT_Z0 + 10 * P.BAYS - 52):
        cx, _ = P.centre_at(zc)
        yard(o, cx - 54, zc, cx - 48, zc + 12, zc)
    return o


# -- grandstands ------------------------------------------------------------------------

def wave(t):
    """0 at the ends and the middle of a stand, 1 at its two crests."""
    return 0.5 - 0.5 * math.cos(2 * math.pi * t / 45.0)


def stand(b):
    o = Out()
    za, cx, F, far = b.kw["za"], b.kw["cx"], b.floor, b.kw["stage"] == "far"
    zc = za + 44.5

    def X(v):
        return cx + v
    rows = 11
    bents = list(range(za, za + 90, 9)) + [za + 89]

    def yrow(r):
        return F + 3 + r
    for z in range(za, za + 90):
        bent = z in bents
        mid = abs(z - zc) <= 30
        # floor slab and front wall
        for v in range(38, 63):
            o.put(X(v), F, z, "smooth_stone" if v in (38, 62) else "gray_concrete")
            o.cut[X(v), z] = F
            o.piers[X(v), z] = (F, "gray_concrete")
        for k in range(1, 4):
            o.put(X(38), F + k, z, "light_gray_concrete" if k < 3 else "smooth_stone")
        o.put(X(38), F + 4, z, "iron_bars")
        # the rake: precast treads; the early stands have only the front half laid
        laid = rows if (far or mid and noise(z, 0, b.kw["za"], 5) > 0.3) else 5 + int(4 * noise(z, 1, za, 8.0))
        if not far and not mid:
            laid = 4 + int(4 * noise(z, 1, za, 8.0))
        for r in range(rows + 1):
            v0 = 39 + 2 * r
            if r <= laid:
                y = yrow(r)
                o.put(X(v0), y, z, "light_gray_concrete")
                o.put(X(v0 + 1), y, z, "light_gray_concrete")
                o.put(X(v0), y - 1, z, "light_gray_concrete")
                # seats, banded red - orange - brown front to back, edges wobbled
                if far and mid and not bent:
                    band = min(2, int((r + 3 * (noise(z, r, za, 6) - 0.5)) / 4))
                    if noise(z, r, za + 1, 4) < 0.85:
                        o.put(X(v0), y + 1, z, SEAT[max(0, band)])
            if bent:  # raker beam under the treads, two deep
                y = yrow(r)
                for v in (v0, v0 + 1):
                    o.put(X(v), y - 1, z, "light_gray_concrete", over=False)
                    o.put(X(v), y - 2, z, "light_gray_concrete", over=False)
        if bent:
            for v in (38, 50, 62):
                o.piers[X(v), z] = (F, "gray_concrete")
                top = yrow(min(rows, (v - 39) // 2)) - 2 if v < 62 else yrow(rows) + 1
                for k in range(1, top - F + 1):
                    o.put(X(v), F + k, z, column_block(k - 1, top), over=False)
        # back rail
        o.put(X(62), yrow(rows) + 1, z, "light_gray_concrete")
        o.put(X(62), yrow(rows) + 2, z, "iron_bars")
        # the wave roof
        w = wave(z - za)
        T, C = F + 16, F + 24
        H = T + (C - T) * w
        vf = 36 + round(3 * (1 - w))
        clad = far and abs(z - zc) <= 26 + 6 * noise(z, 0, za + 5, 3)
        for v in range(vf, 64):
            y = round(H - (v - 36) * 0.12)
            front = v == vf
            if clad:
                blk = "smooth_quartz" if front else ("smooth_quartz" if w > 0.75 else "white_concrete" if w > 0.3 else "calcite")
                o.put(X(v), y, z, blk)
            elif bent or front or (v - 36) % 6 == 0:
                o.put(X(v), y, z, "light_gray_concrete" if (bent or front) else "iron_bars")
            # the truss under each bent: bottom chord and posts
            if bent and v >= 39:
                o.put(X(v), y - 3, z, "iron_bars")
                if (v - 39) % 3 == 0:
                    for k in (1, 2):
                        o.put(X(v), y - k, z, "iron_bars")
        # roof columns at the back of each bent, slender
        if bent:
            yt = round(H - (63 - 36) * 0.12)
            for k in range(yrow(rows) + 3, yt):
                o.put(X(63), k, z, "light_gray_concrete")
            o.piers[X(63), z] = (F, "gray_concrete")
            for k in range(1, yrow(rows) + 3 - F):
                o.put(X(63), F + k, z, column_block(k - 1, 0))
    # precast treads waiting by the early stands; cladding panels by the far ones
    if far:
        yard(o, X(66), za + 30, X(76), za + 60, za, ("cement", "planks", "pipes"))
    else:
        yard(o, X(66), za + 20, X(76), za + 70, za, ("precast", "precast", "rebar", "blocks"))
    for (x, z) in list(o.piers):
        if random.Random(x * 5 + z * 11).random() < 0.5:
            o.paint[x + 1, z] = "packed_mud"
    return o


# -- the conical tower ---------------------------------------------------------------

def tower(b):
    o = Out()
    tx, tz = P.TOWER
    F = b.floor
    Ht = 40

    def r(h):
        return 7.5 - 5.5 * h / Ht
    for dx in range(-11, 12):
        for dz in range(-11, 12):
            o.cut[tx + dx, tz + dz] = F
            dd = math.hypot(dx, dz)
            o.put(tx + dx, F, tz + dz, "smooth_stone" if dd > 9.5 else "light_gray_concrete")
            if dd <= 8:
                o.piers[tx + dx, tz + dz] = (F, "gray_concrete")
    for h in range(1, Ht + 1):
        R = r(h)
        for dx in range(-8, 9):
            for dz in range(-8, 9):
                dd = math.hypot(dx, dz)
                x, z, y = tx + dx, tz + dz, F + h
                ang = math.atan2(dz, dx)
                shell = R - 1.0 < dd <= R
                if shell:
                    clad_to = 17 + 4 * noise(ang * 6, 0, 2, 1.3)
                    door = dx > 0 and abs(dz) <= 1 and h <= 4
                    if door:
                        continue
                    if h <= clad_to:
                        # gradient up the cladding: grey at the foot to white, quartz at the line
                        blk = ("gray_concrete" if h == 1 else "light_gray_concrete" if h <= 3 else
                               "smooth_stone" if h <= 5 else "white_concrete" if h < clad_to - 1 else "smooth_quartz")
                        if 6 <= h <= 15 and h % 5 == 3 and abs(math.sin(ang * 4)) < 0.2:
                            blk = GLASS
                        o.put(x, y, z, blk)
                    elif h % 5 == 0 or abs(math.sin(ang * 4)) < 0.13:
                        if h <= 36:
                            o.put(x, y, z, "light_gray_concrete")  # ribs and ring beams, not yet clad
                if h % 5 == 0 and h <= 30 and dd <= R - 1 and dd > 2.2:
                    o.put(x, y, z, "light_gray_concrete")          # floor slabs
                if 1.2 < dd <= 2.2 and h <= 34:
                    o.put(x, y, z, "gray_concrete" if h < 3 else "light_gray_concrete")  # the core
                if 1.2 < dd <= 2.2 and h in (35, 36) and (dx + dz) % 2 == 0:
                    o.put(x, y, z, "iron_bars")
    # scaffolding: a square birdcage, posts every 3 on the ground, a narrower one on a deck at 22
    for (hw, h0, h1) in ((10, 1, 22), (6, 23, 42)):
        for dx in range(-hw, hw + 1):
            for dz in range(-hw, hw + 1):
                if max(abs(dx), abs(dz)) != hw:
                    continue
                post = (dx % 3 == 0 and dz % 3 == 0) or (abs(dx) == hw and abs(dz) == hw)
                gate = dx > 0 and abs(dz) <= 2 and h0 == 1  # the way in, east, to the door
                for h in range(h0, h1 + 1):
                    deck = (h - h0) % 4 == 3 if h0 > 1 else (h >= SCAFF_LIFT and (h - SCAFF_LIFT) % 4 == 0)
                    if gate and h < SCAFF_LIFT:
                        continue
                    if post:
                        o.put(tx + dx, F + h, tz + dz, "scaffolding")
                    elif deck:   # boards between the posts: scaffolding would fall if placed before its post
                        o.put(tx + dx, F + h, tz + dz, "spruce_slab[type=bottom]")
    for dx in range(-10, 11):      # the deck at 22 that carries the upper cage, planked
        for dz in range(-10, 11):
            if 6 <= max(abs(dx), abs(dz)) <= 10:
                o.put(tx + dx, F + 22, tz + dz, "spruce_planks" if max(abs(dx), abs(dz)) in (6, 10) else "spruce_slab[type=bottom]")
    # mud and splashes round the foot
    for dx in range(-13, 14):
        for dz in range(-13, 14):
            if 10.5 < math.hypot(dx, dz) < 13 and noise(dx, dz, 9, 2) < 0.4:
                o.paint[tx + dx, tz + dz] = "packed_mud" if noise(dx, dz, 10, 2) < 0.5 else "mud"
    return o


def canopy(b):
    o = Out()
    cx, cz = b.kw["c"]
    R, H, st, F = b.kw["R"], b.kw["H"], b.kw["stage"], b.floor
    for dx in range(-R, R + 1):
        for dz in range(-R, R + 1):
            dd = math.hypot(dx, dz)
            if dd > R + 0.3:
                continue
            x, z = cx + dx, cz + dz
            o.cut[x, z] = F
            if CANOPY_PIERS and st in ("done", "steel"):
                o.piers[x, z] = (F, "gray_concrete")
            if st == "done":
                o.put(x, F, z, "smooth_stone" if dd > R - 1 else "polished_diorite")
                y = F + H + (1 if dd < R / 2 else 0)
                o.put(x, y, z, "smooth_quartz" if dd > R - 1 else "white_concrete")
            elif st == "steel":
                o.put(x, F, z, "gray_concrete")
                if dd > R - 1:
                    o.put(x, F + H, z, "light_gray_concrete")
                elif dx == 0 or dz == 0 or abs(dx) == abs(dz):
                    o.put(x, F + H, z, "iron_bars")
            else:
                if dd <= R - 1:
                    o.paint[x, z] = "gray_concrete" if noise(dx, dz, cx, 3) < 0.6 else "coarse_dirt"
    tops = {"done": H, "steel": H, "begun": H - 3}
    o.piers[cx, cz] = (F, "gray_concrete")
    for k in range(1, tops[st]):
        o.put(cx, F + k, cz, "white_concrete" if st == "done" and k > 2 else column_block(k - 1, 0))
    if st == "begun":
        o.put(cx, F + tops[st], cz, "iron_bars")
        o.put(cx, F + tops[st] + 1, cz, "iron_bars")
    for sx in (-1, 1):
        for sz in (-1, 1):
            px, pz = cx + sx * (R - 3), cz + sz * (R - 3)
            o.piers[px, pz] = (F, "gray_concrete")
            top = H if st != "begun" else 3
            for k in range(1, top):
                o.put(px, F + k, pz, "white_concrete" if st == "done" else column_block(k - 1, 0))
            if st == "begun":
                o.put(px, F + top, pz, "iron_bars")
    if st == "done":  # two young palms beside the finished canopy, mirrored
        for sgn in (-1, 1):
            px, pz = cx + sgn * (R + 2), cz
            o.on_ground[px, pz] = ["jungle_log"] * 5 + ["jungle_leaves[persistent=true]"]
    return o


def unit(b):
    """A brick hospitality unit in the paddock village, 12 x 12, two storeys."""
    o = Out()
    x0, z0, x1, z1 = b.bbox
    F, st = b.floor, b.kw["stage"]
    for x in range(x0, x1 + 1):
        for z in range(z0, z1 + 1):
            o.cut[x, z] = F
            o.piers[x, z] = (F, "gray_concrete")
            o.put(x, F, z, "smooth_stone" if x in (x0, x1) or z in (z0, z1) else "light_gray_concrete")
    corners = [(x, z) for x in (x0, x0 + 6, x1) for z in (z0, z0 + 6, z1)]
    for (x, z) in corners:
        for k in range(1, 11 if st != "frame" else 6):
            o.put(x, F + k, z, column_block(k - 1, 0))
    for L in ((5, 10) if st != "frame" else (5,)):
        for x in range(x0, x1 + 1):
            for z in range(z0, z1 + 1):
                edge = x in (x0, x1) or z in (z0, z1)
                o.put(x, F + L, z, ("smooth_quartz" if edge else "white_concrete") if st == "done" and L == 10
                      else "smooth_stone" if edge else "light_gray_concrete")
    if st == "frame":
        for (x, z) in corners:
            o.put(x, F + 6, z, "iron_bars")
            o.put(x, F + 7, z, "iron_bars")
        return o
    ring = [(x, z) for x in range(x0, x1 + 1) for z in range(z0, z1 + 1) if x in (x0, x1) or z in (z0, z1)]
    for (x, z) in ring:
        if (x, z) in corners:
            continue
        for k in range(1, 10):
            if k == 5:
                continue
            if st == "walls" and k > 1 + int(4 * noise(x, z, 4, 3.0)):
                continue
            # the local brick: darker at the foot, warmer toward the eaves
            blk = "brown_terracotta" if k == 1 else "terracotta" if k < 8 else "orange_terracotta"
            door = x == x0 and z in (z0 + 2, z0 + 3, z0 + 4, z1 - 4, z1 - 3, z1 - 2) and k <= 4
            win = k in (2, 7) and (x + z) % 3 == 0 and not door
            if door:
                continue
            o.put(x, F + k, z, GLASS if (win and st == "done") else blk)
    if st == "done":  # glazed upper floor towards the pits, and a white eave
        for z in range(z0 + 1, z1):
            for k in (6, 7, 8):
                o.put(x1, F + k, z, GLASS)
        for x in range(x0 - 1, x1 + 2):
            for z in (z0 - 1, z1 + 1):
                o.put(x, F + 10, z, "smooth_quartz")
        for z in range(z0 - 1, z1 + 2):
            for x in (x0 - 1, x1 + 1):
                o.put(x, F + 10, z, "smooth_quartz")
    else:
        rnd = random.Random(z0)
        o.on_ground[x0 - 3, z0 + 5] = stack("bricks", rnd)
        o.on_ground[x0 - 3, z0 + 6] = stack("bricks", rnd)
    return o


# -- tower cranes ------------------------------------------------------------------------

def crane(b):
    o = Out()
    mx, mz = b.kw["m"]
    H, L, (dx, dz) = b.kw["H"], b.kw["L"], b.kw["d"]
    F = b.floor
    px, pz = -dz, dx           # across the jib

    def at(t, s, y, blk):
        o.put(mx + dx * t + px * s, y, mz + dz * t + pz * s, blk)
    base = F + 2
    if b.kw.get("portal"):
        # a portal base astride the haul road: four legs outside the road, the mast on a
        # deck 7 up, so a rider passes beneath (6 blocks of air)
        for lx in (-3, 3):
            for lz in (-9, 9):
                for ax in (0, 1):
                    for az in (0, 1):
                        x, z = mx + lx + ax * (1 if lx > 0 else -1) * 0, mz + lz + az * (1 if lz > 0 else -1)
                        o.piers[x, z] = (F, "gray_concrete")
                        o.cut[x, z] = F
                        o.put(x, F, z, "gray_concrete")
                        for k in range(1, 7):
                            o.put(x, F + k, z, "yellow_concrete" if k > 1 else "gray_concrete")
        for ax in range(-3, 4):
            for az in range(-10, 11):
                if abs(ax) == 3 or abs(az) <= 1 or abs(az) >= 9:
                    o.put(mx + ax, F + 7, mz + az, "yellow_concrete" if abs(ax) == 3 or abs(az) >= 9 else "gray_concrete")
        base = F + 8
    else:
        for ax in range(-2, 3):    # footing
            for az in range(-2, 3):
                o.piers[mx + ax, mz + az] = (F, "gray_concrete")
                o.cut[mx + ax, mz + az] = F
                o.put(mx + ax, F, mz + az, "gray_concrete")
                o.put(mx + ax, F + 1, mz + az, "gray_concrete" if max(abs(ax), abs(az)) < 2 else "smooth_stone")
    top = F + H - 6
    for y in range(base, top + 1):
        k = y - F
        for ax in (-1, 0, 1):
            for az in (-1, 0, 1):
                corner = ax != 0 and az != 0
                face = (ax == 0) != (az == 0)
                if corner or (face and k % 4 == 0):
                    o.put(mx + ax, y, mz + az, "yellow_concrete")
                elif face and k % 4 == 2:
                    o.put(mx + ax, y, mz + az, "iron_bars")
    for ax in (-1, 0, 1):      # slewing ring and turntable
        for az in (-1, 0, 1):
            o.put(mx + ax, top + 1, mz + az, "gray_concrete")
            o.put(mx + ax, top + 2, mz + az, "yellow_concrete")
    for y in range(top + 3, top + 9):   # the apex
        o.put(mx, y, mz, "yellow_concrete")
    o.put(mx, top + 9, mz, "red_concrete")  # aircraft light, unlit
    jy = top + 2
    for t in range(2, L + 1):           # jib: two bottom chords, a top chord, braces
        at(t, -1, jy, "yellow_concrete")
        at(t, 1, jy, "yellow_concrete")
        at(t, 0, jy + 1, "yellow_concrete")
        if t % 3 == 0:
            at(t, 0, jy, "yellow_concrete")
    for t in range(-12, -1):            # counter-jib walkway
        at(t, -1, jy, "yellow_concrete")
        at(t, 1, jy, "yellow_concrete")
        at(t, 0, jy, "gray_concrete")
    for t in range(-13, -9):            # counterweights
        for s in (-1, 0, 1):
            for y in range(jy - 3, jy):
                at(t, s, y, "gray_concrete" if y > jy - 3 else "light_gray_concrete")
    # cab beside the mast, under the jib's root
    for t in (1, 2):
        for s in (1, 2):
            for y in (jy - 2, jy - 1):
                at(t, s, y, GLASS if t == 2 else "white_concrete")
    # trolley and hook, hanging well clear above anything below
    t = round(L * 0.6)
    at(t, 0, jy - 1, "gray_concrete")
    hook = F + 24
    for y in range(hook + 1, jy - 1):
        at(t, 0, y, "iron_chain[axis=y]")
    at(t, 0, hook, "iron_block")
    # spare mast sections and ballast at the foot
    if b.kw.get("portal"):
        return o
    o.on_ground[mx + px * 4 - dx * 4, mz + pz * 4 - dz * 4] = ["yellow_concrete", "yellow_concrete"]
    o.on_ground[mx + px * 4 - dx * 5, mz + pz * 4 - dz * 5] = ["yellow_concrete"]
    return o


# -- round thatched pavilions on stone terraces -----------------------------------------

THATCH = ("packed_mud", "hay_block", "hay_block", "stripped_bamboo_block")


def pavilion(o, cx, cz, F, R, finished, seed):
    Rr = R + 1.5
    for dx in range(-math.ceil(Rr) - 1, math.ceil(Rr) + 2):
        for dz in range(-math.ceil(Rr) - 1, math.ceil(Rr) + 2):
            dd = math.hypot(dx, dz)
            x, z = cx + dx, cz + dz
            if dd <= R + 0.5:
                o.put(x, F, z, "mud_bricks" if dd < R - 0.5 else "polished_granite")
            # wall ring
            if R - 0.5 < dd <= R + 0.5:
                ang = math.degrees(math.atan2(dz, dx)) % 360
                door = min(abs(ang - a) for a in (0, 90, 180, 270, 360)) < (22 if ang < 10 or ang > 350 else 14)
                hw = 4 if finished else int(1 + 3 * noise(dx, dz, seed, 2.5))
                for k in range(1, hw + 1):
                    if door:
                        break
                    o.put(x, F + k, z, "brown_terracotta" if k == 1 else "terracotta" if k < 4 else "white_terracotta")
            if finished and dd <= Rr:
                # conical thatch: 1 thick, height falling with the radius
                hroof = F + 5 + (Rr - dd) * 0.9
                y = math.floor(hroof)
                band = min(3, int((Rr - dd) / Rr * 4))
                o.put(x, y, z, THATCH[band] if not (band == 1 and noise(dx, dz, seed, 2) < 0.2) else "hay_block")
                if y > F + 5 and dd + 1 <= Rr:
                    pass
    if finished:
        top = math.floor(F + 5 + Rr * 0.9)
        o.put(cx, top + 1, cz, "spruce_fence")
        o.put(cx, top + 2, cz, "spruce_fence")
        # fill the slope's steps so the cone reads as a cone, not floating rings
        cells = [(x, y, z) for (x, y, z), bk in list(o.blocks.items())
                 if bk in THATCH and abs(x - cx) <= Rr + 1 and abs(z - cz) <= Rr + 1 and y >= F + 5]
        have = set(cells)
        for (x, y, z) in cells:
            for ddx, ddz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                n = (x + ddx, z + ddz)
                if (n[0], y - 1, n[1]) in have or (n[0], y - 2, n[1]) in have:
                    if math.hypot(n[0] - cx, n[1] - cz) > math.hypot(x - cx, z - cz):
                        o.put(n[0], y - 1, n[1], o.blocks[x, y, z], over=False)
    else:
        # bare frame: a centre post and eight rafters climbing to it
        top = round(F + 5 + Rr * 0.9)
        for k in range(1, top - F + 1):
            o.put(cx, F + k, cz, "stripped_spruce_log")
        for a in range(0, 360, 45):
            ca, sa = math.cos(math.radians(a)), math.sin(math.radians(a))
            for step in range(0, int(Rr * 4)):
                rr = Rr - step / 4
                if rr < 0.5:
                    break
                y = math.floor(F + 5 + (Rr - rr) * 0.9)
                o.put(round(cx + rr * ca), y, round(cz + rr * sa), "stripped_spruce_log")


def pavilions(b, finished=True):
    o = Out()
    cx, cz = b.kw["c"]
    F = b.floor
    # three terraces stepping down west to the water, 2 m each; a stair down the axis
    terr = [(0, -2, 20), (2, -18, -3), (4, -30, -19)]   # (drop, x from, x to) relative to cx
    x0, z0, x1, z1 = b.bbox
    for (drop, ua, ub) in terr:
        for x in range(cx + ua, cx + ub + 1):
            for z in range(z0 + 2, z1 - 1):
                y = F - drop
                o.cut[x, z] = y
                o.piers[x, z] = (y, "cobblestone")
                o.put(x, y, z, "packed_mud" if abs(z - cz) > 1 else "stone_bricks")
                if x == cx + ua and drop < 4:   # the retaining wall face of the step below
                    pass
        # retaining wall at the low edge of this terrace, darkening downward
        xe = cx + ua
        for z in range(z0 + 2, z1 - 1):
            for k in range(0, 3):
                y = F - drop - k
                o.put(xe, y, z, "stone_bricks" if k == 0 else "cracked_stone_bricks" if k == 1 else "tuff")
            if abs(z - cz) <= 1:   # stairs down the axis
                for k in range(0, 2):
                    o.put(xe - k, F - drop - k, z, "stone_brick_stairs[facing=east]")
    if finished:
        pavilion(o, cx + 7, cz, F, 7, True, 1)
        for sz in (-1, 1):
            pavilion(o, cx - 8, cz + sz * 16, F - 2, 4, True, 2 + sz)
    else:
        pavilion(o, cx + 7, cz, F, 6, False, 11)
        for sz in (-1, 1):
            pavilion(o, cx - 8, cz + sz * 12, F - 2, 4, False, 12 + sz)
        yard(o, cx + 14, cz - 6, cx + 20, cz + 6, 7, ("bricks", "planks", "cement"))
    return o


def og_yard(x0, z0, x1, z1):
    t = Out()
    yard(t, x0, z0, x1, z1, 3)
    for (x, z), st in t.on_ground.items():
        for h, blk in enumerate(st):
            yield (x, z, h), blk


# -- the site compound -----------------------------------------------------------------

CABIN = ("white_concrete", "light_blue_concrete", "white_concrete", "lime_concrete")
CONT = ("blue_concrete", "red_concrete", "green_concrete", "orange_concrete", "gray_concrete")


def compound(b):
    o = Out()
    x0, z0, x1, z1 = b.bbox
    F = b.floor
    for x in range(x0, x1 + 1):     # the pad: graded and gravelled, flat
        for z in range(z0, z1 + 1):
            o.cut[x, z] = F
            o.piers[x, z] = (F, "coarse_dirt")
            o.put(x, F, z, "gravel" if noise(x, z, 21, 5) < 0.5 else "coarse_dirt")

    class G(dict):
        def __setitem__(self, k, blk):
            x, z, h = k
            o.put(x, F + 1 + h, z, blk)
    og = G()
    # hoarding: green panels on grey posts, a gate on the west side (toward the stands)
    gz = (z0 + z1) // 2
    for x in range(x0, x1 + 1):
        for z in range(z0, z1 + 1):
            if not (x in (x0, x1) or z in (z0, z1)):
                continue
            if x == x0 and abs(z - gz) <= 4:
                continue
            post = (x + z) % 4 == 0
            for h, blk in enumerate(["gray_concrete"] * 3 if post else ["green_concrete", "green_concrete"]):
                og[x, z, h] = blk
    # cabin offices, two high, in a row along the north
    for k in range(5):
        cxa = x0 + 6 + k * 9
        for lv in (0, 1):
            col = CABIN[(k + lv) % len(CABIN)]
            for dx in range(7):
                for dz in range(3):
                    for h in range(3):
                        edge = dx in (0, 6) or dz in (0, 2) or h == 2
                        if not edge:
                            continue
                        blk = col
                        if dz == 2 and h == 1 and dx in (2, 4):
                            blk = GLASS
                        if dz == 2 and dx == 1 and h < 2 and lv == 0:
                            blk = "air"
                        og[(cxa + dx, z0 + 4 + dz, lv * 3 + h)] = blk
    # containers, stacked, in the south-east
    for k in range(6):
        cxa, cza = x1 - 16, z1 - 22 + k * 3
        lv = 1 if k in (1, 2) else 0
        col = CONT[k % len(CONT)]
        for dx in range(12):
            for dz in range(2):
                for h in range(3):
                    og[(cxa + dx, cza + dz, h)] = col
        if lv:
            for dx in range(1, 11):
                for dz in range(2):
                    for h in range(3, 5):
                        og[(cxa + dx, cza + dz, h)] = CONT[(k + 2) % len(CONT)]
    # the concrete batching plant: two silos on legs, a mixing tower, a conveyor up to it
    bx, bz = x0 + 22, z1 - 22
    for sx in (0, 7):
        for dx in range(-2, 3):
            for dz in range(-2, 3):
                if math.hypot(dx, dz) > 2.3:
                    continue
                for h in range(6, 20):
                    og[(bx + sx + dx, bz + dz, h)] = "light_gray_concrete" if h < 19 else "smooth_stone"
                if abs(dx) == 2 and abs(dz) == 2 or (abs(dx) == 2 and dz == 0) or (dx == 0 and abs(dz) == 2):
                    pass
            for h in (4, 5):
                og[(bx + sx, bz, h)] = "gray_concrete"
        for lx, lz in ((-2, -2), (2, -2), (-2, 2), (2, 2)):
            for h in range(0, 6):
                og[(bx + sx + lx, bz + lz, h)] = "iron_bars" if h < 5 else "light_gray_concrete"
    tx_, tz_ = bx + 15, bz
    for dx in range(-2, 3):
        for dz in range(-2, 3):
            for h in range(0, 12):
                edge = abs(dx) == 2 or abs(dz) == 2
                if not edge and h < 11:
                    continue
                blk = "yellow_concrete" if h in (5, 11) else "light_gray_concrete"
                if h < 5 and abs(dz) == 2 and abs(dx) <= 1:
                    blk = "air"  # truck bay under the mixer: open through, 5 high
                og[(tx_ + dx, tz_ + dz, h)] = blk
    for t in range(0, 12):   # conveyor from the aggregate bins up to the tower
        og[(tx_ - 3 - t, tz_ + 6, max(0, 10 - t))] = "black_concrete"
    for dx in range(-14, -3):  # aggregate bins: sand and gravel heaps behind walls
        for dz in range(4, 9):
            og[(tx_ + dx, tz_ + dz, 0)] = "sand" if dx < -9 else "gravel"
    for k in range(4):         # portable toilets in a row
        og[(x0 + 3 + 2 * k, z1 - 3, 0)] = "blue_concrete"
        og[(x0 + 3 + 2 * k, z1 - 3, 1)] = "blue_concrete"
        og[(x0 + 3 + 2 * k, z1 - 3, 2)] = "white_concrete"
    for (x, z, h), blk in list(og_yard(x0 + 4, z0 + 30, x0 + 20, z0 + 60)):
        og[x, z, h] = blk
    return o


# -- the houses already on the land -------------------------------------------------------

def house(b):
    o = Out()
    cells = set(b.kw["cells"])
    xs, zs = [c[0] for c in cells], [c[1] for c in cells]
    F = b.floor
    edge = {c for c in cells if any((c[0] + a, c[1] + d) not in cells for a, d in ((1, 0), (-1, 0), (0, 1), (0, -1)))}
    # distance to the edge, for a hipped roof that follows any outline
    dist = {c: 1 for c in edge}
    frontier = set(edge)
    d = 1
    while frontier:
        d += 1
        nxt = set()
        for c in frontier:
            for a, e in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                n = (c[0] + a, c[1] + e)
                if n in cells and n not in dist:
                    dist[n] = d
                    nxt.add(n)
        frontier = nxt
    door = max(edge, key=lambda c: (c[1], -abs(c[0] - sum(xs) / len(xs))))
    grey = b.kw["roof"] == "grey"
    for c in cells:
        x, z = c
        o.piers[x, z] = (F, "cobblestone")
        o.cut[x, z] = F
        o.put(x, F, z, "packed_mud")
        if c in edge:
            for k in (1, 2, 3):
                if c == door and k < 3:
                    continue
                win = k == 2 and (x * 3 + z) % 4 == 0 and c != door
                o.put(x, F + k, z, "glass_pane" if win else "brown_terracotta" if k == 1 else "terracotta")
        dd = min(dist[c], 3)
        roof = ("light_gray_concrete", "smooth_stone", "smooth_stone") if grey else ("red_terracotta", "red_terracotta", "brown_terracotta")
        o.put(x, F + 3 + dd, z, roof[dd - 1])
    return o


def build(b):
    k = b.kind
    if k == "pit":
        return pit(b)
    if k == "stand":
        return stand(b)
    if k == "tower":
        return tower(b)
    if k == "canopy":
        return canopy(b)
    if k == "unit":
        return unit(b)
    if k == "crane":
        return crane(b)
    if k == "pavilions":
        return pavilions(b, True)
    if k == "pavilions2":
        return pavilions(b, False)
    if k == "compound":
        return compound(b)
    if k == "house":
        return house(b)
    return None
