"""Madring's own pieces (zonex): IFEMA's halls, the convention centres, the Alfredo Di
Stefano stadium, football pitches, Valdebebas apartment blocks and the Civil War bunker.

Written pass by pass inside each generator, in zOnex's order: frame (piers, corner
towers, cornices in the edge block), fill (panels in the mass block), basics
(entrances as open gaps, floors), gradient and edge lines (panels darken toward
the foot, a calcite line beside every quartz pier, the red accent line under the
eave), ornament (skylights, the rotunda's ribs, roof plant), weathering (smooth
noise of andesite and stone in the plinths and roofs; the bunker crumbles).
Every size is metres through P.blocks, so the plan can be rebuilt bigger.
"""
import math

from . import gen as G
from . import plan as P

EDGE = "smooth_quartz"
EDGE_SLAB = "smooth_quartz_slab[type=bottom]"
ACCENT = "red_concrete"
NEXT_TO_EDGE = "calcite"


def noise(x, z, scale=9.0, seed=0):
    """Smooth value noise in 0..1 (bilinear over a hashed lattice): for wobbling band
    edges and weathering patches, never per-block random."""
    def h(i, j):
        n = (i * 374761393 + j * 668265263 + seed * 2147483647) & 0xFFFFFFFF
        n = (n ^ (n >> 13)) * 1274126177 & 0xFFFFFFFF
        return (n & 0xFFFF) / 65535.0
    fx, fz = x / scale, z / scale
    i, j = math.floor(fx), math.floor(fz)
    tx, tz = fx - i, fz - j
    tx, tz = tx * tx * (3 - 2 * tx), tz * tz * (3 - 2 * tz)
    a = h(i, j) * (1 - tx) + h(i + 1, j) * tx
    b = h(i, j + 1) * (1 - tx) + h(i + 1, j + 1) * tx
    return a * (1 - tz) + b * tz


def rnd(m):
    return max(1, round(P.blocks(m)))


def _along(b, bnd, x, z):
    """(position along the wall, True when the wall runs along the long axis)."""
    nx, nz = bnd[x, z]
    u, v = b.uv(x, z)
    along_u = abs(nx * b.axis[1] - nz * b.axis[0]) > abs(nx * b.axis[0] + nz * b.axis[1])
    return (round(u) if along_u else round(v)), along_u


def _extent(b):
    us = [b.uv(*c)[0] for c in b.cells]
    vs = [b.uv(*c)[1] for c in b.cells]
    return min(us), max(us), min(vs), max(vs)


def _corner_cells(b):
    """The four outermost cells of the footprint along its diagonals (uv space)."""
    out = []
    for su, sv in ((1, 1), (1, -1), (-1, 1), (-1, -1)):
        out.append(max(b.cells, key=lambda c: su * b.uv(*c)[0] + sv * b.uv(*c)[1]))
    return out


def _panel(k, h, x, z, seed):
    """The mass gradient up a hall wall: andesite and grey at the foot, light grey in the
    body, white toward the cornice; band edges wobble with smooth noise."""
    t = (k + (noise(x, z, 7, seed) - 0.5) * 2.0) / h
    if t < 0.07:
        return "gray_concrete"
    if t < 0.13:
        return "polished_andesite" if noise(x + 50, z, 5, seed) > 0.35 else "andesite"
    if t < 0.62:
        return "light_gray_concrete"
    if t < 0.72:
        return "light_gray_concrete" if noise(x, z + 50, 4, seed) > 0.5 else "white_concrete"
    return "white_concrete"


# -- IFEMA halls ---------------------------------------------------------------------------

HALL_H = {1: 13, 2: 13, 12: 20, 14: 20}   # m to the cornice; the others 17


def pavilion(b, rng, num=None, h_m=None, towers=True, roof="skylights"):
    """An IFEMA exhibition hall (zOnex megastructure scaled to a real hall):
    frame: smooth quartz piers every 10 m and corner towers 2 m proud of the roof,
           a quartz cornice with the red accent line under it;
    fill: light grey concrete panels in a gradient from grey at the foot to white;
    basics: two open entrances 6 m wide on each long side, a flat floor;
    edge lines: calcite beside every pier;
    ornament: rows of dark skylights (halls 3-10), ribs (12, 14) or a dark ribbed
           roof (1, 2) as the photos show, lights within;
    weathering: andesite stains in the plinth, stone patches on the roof."""
    out = G.Out()
    cells = b.cells
    bnd = G.boundary(cells)
    cor = G.corners(cells, bnd)
    h = rnd(h_m or HALL_H.get(num, 17))
    y0 = G.median([G.ground(*c) for c in cells])  # one flat floor
    umin, umax, vmin, vmax = _extent(b)
    L = umax - umin
    bay = rnd(10)
    doors = (umin + L * 0.25, umin + L * 0.75)
    seed = b.id % 997
    for (x, z) in cells:
        edge = (x, z) in bnd
        out.col(x, z, y0, "gray_concrete" if edge else "stone")
        u, v = b.uv(x, z)
        if edge:
            t, along_u = _along(b, bnd, x, z)
            pier = (x, z) in cor or t % bay == 0
            nextp = t % bay in (1, bay - 1)
            door = along_u and any(abs(u - d) < rnd(3) for d in doors)
            out.set(x, y0, z, "polished_andesite")
            for k in range(1, h + 1):
                if k == h:
                    blk = EDGE
                elif k == h - 1:
                    blk = ACCENT if not pier else EDGE
                elif k == h - 2:
                    blk = EDGE
                elif door and k <= rnd(5):
                    blk = "air"
                elif door and k == rnd(5) + 1:
                    blk = EDGE  # the lintel
                elif pier:
                    blk = EDGE
                elif nextp:
                    blk = NEXT_TO_EDGE
                elif 3 <= k <= 4 and not door:
                    blk = "light_gray_stained_glass"  # the glazed ground floor band
                elif h - 6 <= k <= h - 5:
                    blk = "gray_stained_glass"  # clerestory, lit from inside
                else:
                    blk = _panel(k, h, x, z, seed)
                out.set(x, y0 + k, z, blk)
            out.set(x, y0 + h + 1, z, EDGE_SLAB)
        else:
            # the floor: a pattern of andesite fields in smooth stone lines, lights at crossings
            gu, gv = round(u - umin) % rnd(12), round(v - vmin) % rnd(12)
            if gu == 0 and gv == 0:
                fl = "sea_lantern"
            elif gu == 0 or gv == 0:
                fl = "smooth_stone"
            else:
                fl = "polished_andesite"
            out.set(x, y0, z, fl)
            for k in range(1, h):
                out.set(x, y0 + k, z, "air")
            # the roof
            du, dv = round(u - umin), round(v - vmin)
            inset = min(du, round(umax - u), dv, round(vmax - v))
            if roof == "skylights" and inset > 4 and du % rnd(14) < 4 and dv % rnd(9) < 6:
                rb = "gray_stained_glass"
            elif roof == "dark":
                rb = "gray_concrete" if du % 4 else "light_gray_concrete"
            elif roof == "ribs":
                rb = "smooth_stone" if du % 6 == 0 else "light_gray_concrete"
            else:
                rb = "light_gray_concrete"
            if rb in ("light_gray_concrete",) and noise(x, z, 11, seed + 3) > 0.72:
                rb = "smooth_stone"  # weathered patches
            out.set(x, y0 + h, z, rb)
            if rb != "gray_stained_glass" and (du % rnd(14) == 7) and (dv % rnd(9) == 7):
                out.set(x, y0 + h - 1, z, "sea_lantern")  # lights hung under the roof
    # plinth stains: andesite creeping up from the ground in noise patches
    for (x, z) in bnd:
        if noise(x, z, 5, seed + 9) > 0.7:
            for k in (1, 2):
                if out.blocks.get((x, y0 + k, z)) in ("gray_concrete", "polished_andesite", "light_gray_concrete"):
                    out.set(x, y0 + k, z, "andesite" if k == 2 else "tuff")
    # roof plant: a few air-handling boxes
    G.roof_clutter(out, cells, bnd, y0 + h + 1, rng, max(2, len(cells) // 2500))
    if towers:
        for c in _corner_cells(b):
            _tower(out, b, c, y0, h, rnd(6))
    return out


def _tower(out, b, corner, y0, h, rise):
    """A corner tower: 5 x 5, the hall's tallest point, a glowing core up the middle of
    each face, dark toward its edges, quartz corners, a straight bevel on top."""
    cx, cz = corner
    # move the tower 2 into the footprint so it straddles the corner
    ux, uz = b.centre[0] - cx, b.centre[1] - cz
    L = math.hypot(ux, uz) or 1
    tx, tz = round(cx + 2 * ux / L), round(cz + 2 * uz / L)
    top = y0 + h + rise
    for dx in range(-2, 3):
        for dz in range(-2, 3):
            x, z = tx + dx, tz + dz
            if (x, z) in P.keepout():
                continue
            g = G.ground(x, z)
            if (x, z) not in b.cells:
                out.col(x, z, min(y0, g + 1), "gray_concrete")
                for y in range(min(y0, g + 1), y0):
                    out.set(x, y, z, "gray_concrete")
            ring = max(abs(dx), abs(dz))
            for y in range(y0, top + 1):
                k = y - y0
                if ring < 2:
                    blk = "air" if 0 < k < top - y0 else EDGE
                elif abs(dx) == 2 and abs(dz) == 2:
                    blk = EDGE
                elif k == h - 1 or k == top - y0 - 1:
                    blk = ACCENT
                elif (dx == 0 or dz == 0) and 2 < k < top - y0 - 2:
                    blk = "sea_lantern" if k % 4 else "light_gray_stained_glass"  # the glowing core
                elif abs(dx) == 1 or abs(dz) == 1:
                    blk = "gray_concrete" if k > 2 else "polished_andesite"
                else:
                    blk = "gray_concrete"
                out.set(x, y, z, blk)
            # the bevel: two stepped rings of quartz slabs to a point
            if ring == 2:
                out.set(x, top + 1, z, EDGE_SLAB)
            elif ring == 1:
                out.set(x, top + 1, z, EDGE)
                out.set(x, top + 2, z, EDGE_SLAB)
            else:
                out.set(x, top + 1, z, EDGE)
                out.set(x, top + 2, z, EDGE)
                out.set(x, top + 3, z, "lightning_rod[facing=up]")


# -- convention centres ------------------------------------------------------------------

def convention(b, rng, levels, storey_m=5, dome=False, roof_lantern=True):
    """A convention centre: a curtain wall of glass panels in a quartz grid (a frame every
    8 m and at every level), the panels grading light blue at the foot to grey glass at the
    top, a quartz cornice over the red line; the South Centre carries its glass rotunda
    (the photos) as the focal point of IFEMA's south front."""
    out = G.Out()
    cells = b.cells
    bnd = G.boundary(cells)
    cor = G.corners(cells, bnd)
    st = rnd(storey_m)
    h = levels * st
    y0 = G.median([G.ground(*c) for c in cells])
    grid = rnd(8)
    for (x, z) in cells:
        edge = (x, z) in bnd
        out.col(x, z, y0, "gray_concrete" if edge else "stone")
        out.set(x, y0, z, "polished_andesite" if edge else ("smooth_stone" if (x + z) % 6 else "polished_diorite"))
        if edge:
            t, _ = _along(b, bnd, x, z)
            for k in range(1, h + 1):
                lvl = k % st == 0
                if k == h:
                    blk = EDGE
                elif k == h - 1:
                    blk = ACCENT
                elif (x, z) in cor or t % grid == 0:
                    blk = EDGE
                elif t % grid in (1, grid - 1) and not lvl:
                    blk = NEXT_TO_EDGE if k > st else "light_gray_concrete"
                elif lvl:
                    blk = "white_concrete"
                else:
                    f = k / h
                    blk = ("light_blue_stained_glass" if f < 0.3 else "glass" if f < 0.7
                           else "light_gray_stained_glass")
                out.set(x, y0 + k, z, blk)
            out.set(x, y0 + h + 1, z, EDGE_SLAB)
        else:
            for k in range(1, h + 1):
                lvl = k % st == 0 and k < h
                out.set(x, y0 + k, z, ("sea_lantern" if (x * 7 + z * 13) % 37 == 0 else "smooth_stone")
                        if lvl else "air")
            out.set(x, y0 + h, z, "light_gray_concrete" if noise(x, z, 9, 5) < 0.7 else "smooth_stone")
    top = y0 + h
    cx, cz = b.centre
    inner = [c for c in cells if c not in bnd]
    if dome and inner:
        # the rotunda: a glass dome on a quartz drum, 8 ribs, a lit oculus
        R = min(_extent(b)[1] - _extent(b)[0], _extent(b)[3] - _extent(b)[2]) * 0.28
        R = max(6.0, R)
        drum = 2
        for (x, z) in cells:
            d = math.hypot(x + 0.5 - cx, z + 0.5 - cz)
            if d > R + 0.5:
                continue
            ang = math.atan2(z - cz, x - cx)
            rib = abs(((ang / (math.pi / 4)) % 1) - 0.5) > 0.42
            for k in range(1, drum + 1):
                if d > R - 1:
                    out.set(x, top + k, z, EDGE if k == drum else "white_concrete")
                else:
                    out.set(x, top + k, z, "air")
            if d <= R - 1 or True:
                hh = math.sqrt(max(0.0, R * R - d * d))
                yt = top + drum + round(hh * 0.55)
                for y in range(top + drum + 1, yt):
                    out.set(x, y, z, "air")
                if d < 1.6:
                    out.set(x, yt, z, "sea_lantern")
                    out.set(x, yt + 1, z, EDGE_SLAB)
                else:
                    out.set(x, yt, z, EDGE if rib else ("light_blue_stained_glass" if d > R * 0.6 else "glass"))
            out.set(x, top, z, "air" if d < R - 1 else EDGE)
            if d < R - 1:  # open well down through the floors under the dome
                for k in range(st, h):
                    if k % st == 0:
                        out.set(x, y0 + k, z, "air")
        # a fountain-like ring of light round the well's foot
        for (x, z) in cells:
            d = math.hypot(x + 0.5 - cx, z + 0.5 - cz)
            if R - 2 < d < R - 1:
                out.set(x, y0, z, "sea_lantern")
    elif roof_lantern and inner:
        # a long glazed roof lantern along the axis, lit from within
        for (x, z) in inner:
            u, v = b.uv(x, z)
            if abs(v) < rnd(4) and abs(u) < (_extent(b)[1] - _extent(b)[0]) * 0.35:
                out.set(x, top, z, "air")
                out.set(x, top + 1, z, EDGE if abs(v) >= rnd(4) - 1 else "glass")
                out.set(x, top + 2, z, EDGE_SLAB if abs(v) >= rnd(4) - 1 else "air")
                if abs(v) < rnd(4) - 1 and round(u) % 6 == 0:
                    out.set(x, top + 1, z, "sea_lantern")
    G.roof_clutter(out, {c for c in cells if math.hypot(c[0] - cx, c[1] - cz) > 20}, bnd, top + 1, rng,
                   max(2, len(cells) // 1500))
    return out


# -- football pitches --------------------------------------------------------------------

def pitch(b, rng, soccer=None):
    """A pitch laid into the ground: mown stripes (grass and moss blocks every 5 m along the
    length), white lines (touchlines, halfway, centre circle, penalty and goal areas, spots),
    goals of white posts and a bar with room under it; other sports a court and its line."""
    out = G.Out()
    cells = b.cells
    if soccer is None:
        soccer = b.tags.get("sport", "soccer") in ("soccer", "football", "soccer;futsal") and len(cells) > 1500
    bnd = G.boundary(cells)
    umin, umax, vmin, vmax = _extent(b)
    L, W = umax - umin, vmax - vmin
    uc, vc = (umin + umax) / 2, (vmin + vmax) / 2
    line = "white_concrete"
    for (x, z) in cells:
        g = G.ground(x, z)
        u, v = b.uv(x, z)
        u, v = u - uc, v - vc
        if not soccer:
            surf = "green_terracotta" if b.tags.get("sport") not in ("tennis", "padel") else "terracotta"
            blk = line if (x, z) in bnd else surf
        else:
            inL, inW = L / 2 - 2, W / 2 - 2
            au, av = abs(u), abs(v)
            pa_d, pa_w = P.blocks(16.5), P.blocks(20.15)
            ga_d, ga_w = P.blocks(5.5), P.blocks(9.16)
            onl = False
            if au <= inL + 0.5 and av <= inW + 0.5:
                if abs(au - inL) < 0.5 or abs(av - inW) < 0.5:
                    onl = True  # touch and goal lines
                elif abs(u) < 0.5:
                    onl = True  # halfway
                elif abs(math.hypot(u, v) - P.blocks(9.15)) < 0.5:
                    onl = True
                elif (abs(au - (inL - pa_d)) < 0.5 and av <= pa_w) or (au >= inL - pa_d and abs(av - pa_w) < 0.5):
                    onl = True
                elif (abs(au - (inL - ga_d)) < 0.5 and av <= ga_w) or (au >= inL - ga_d and abs(av - ga_w) < 0.5):
                    onl = True
                elif abs(au - (inL - P.blocks(11))) < 0.5 and av < 0.5:
                    onl = True
                elif math.hypot(u, v) < 0.7:
                    onl = True
            if onl:
                blk = line
            else:
                blk = "grass_block" if math.floor((u + L) / P.blocks(5)) % 2 else "moss_block"
        out.set(x, g, z, blk)
        out.set(x, g + 1, z, "air")
        out.set(x, g + 2, z, "air")
        # goals at both ends: posts 7.32 m apart, 2.44 m bar
        if soccer:
            inL = L / 2 - 2
            if abs(abs(u) - inL) < 0.5 and abs(abs(v) - P.blocks(3.66)) < 0.5:
                for k in (1, 2):
                    out.set(x, g + k, z, "white_concrete")
                out.set(x, g + 3, z, "white_concrete")
            elif abs(abs(u) - inL) < 0.5 and abs(v) < P.blocks(3.66):
                out.set(x, g + 3, z, "white_concrete")
    return out


# -- the Alfredo Di Stefano stadium -------------------------------------------------------

def stadium(b, rng):
    """Stands round the pitch (the bowl less the pitch), rising one in two toward the
    outside and facing the centre spot; white seats with Real Madrid's purple-blue in the
    middle of each side; the main west stand under a white roof (OSM 156210003) on a row
    of back columns, its fascia lit; the pitch drawn in."""
    pitch_b = getattr(b, "pitch", None)
    out = G.Out()
    if pitch_b is not None:
        pc = set(pitch_b.cells)
        apron = set()
        for (x, z) in pc:
            for dx in range(-3, 4):
                for dz in range(-3, 4):
                    apron.add((x + dx, z + dz))
        ring = set(b.cells) - apron
        target = pitch_b.centre
    else:
        ring, target = set(b.cells), b.centre
    ring_b = P._synthetic(b.id, b.name, ring, "stand")
    st = G.stand(ring_b, rng, covered=False, target=target, seat="quartz_stairs")
    for k, v in st.blocks.items():
        out.blocks[k] = v
    out.cols.update(st.cols)
    # purple-blue seats in the middle third of each side (the club's colour)
    for (x, y, z), blk in list(out.blocks.items()):
        if blk.startswith("quartz_stairs") and noise(x, z, 14, 3) > 0.62:
            out.set(x, y, z, blk.replace("quartz_stairs", "purpur_stairs"))
    if pitch_b is not None:
        p = pitch(pitch_b, rng, soccer=True)
        for k, v in p.blocks.items():
            out.blocks[k] = v
        for (x, z) in apron - set(pc) - ring:
            if (x, z) in P.keepout():
                continue
            g = G.ground(x, z)
            out.set(x, g, z, "green_terracotta")  # the running apron
            out.set(x, g + 1, z, "air")
    roof = getattr(b, "roof", None)
    if roof:
        # the main stand's roof: 6 over the highest row beneath, columns at the back
        surf = {}
        for (x, y, z), blk in out.blocks.items():
            if (x, z) in roof and blk != "air":
                surf[x, z] = max(surf.get((x, z), -999), y)
        if surf:
            ry = max(surf.values()) + rnd(6)
            rb = G.boundary(roof)
            tx, ty = target
            for (x, z) in roof:
                out.set(x, ry, z, "white_concrete" if (x, z) not in rb else EDGE)
                if (x + z) % 9 == 0:
                    out.set(x, ry, z, "sea_lantern")
                for y in range(surf.get((x, z), ry - 6) + 2, ry):
                    if out.blocks.get((x, y, z)) is None:
                        out.set(x, y, z, "air")
            # columns along the back edge (the side away from the pitch), every 9
            back = [c for c in rb if math.hypot(c[0] - tx, c[1] - ty) >
                    max(math.hypot(q[0] - tx, q[1] - ty) for q in roof) - 3]
            for (x, z) in back:
                if (x + z) % 9 == 0:
                    g = G.ground(x, z)
                    for y in range(g + 1, ry):
                        out.set(x, y, z, "white_concrete")
                    out.col(x, z, g + 1, "stone")
            # the fascia over the pitch side, one down, lit
            front = [c for c in rb if c not in back]
            for (x, z) in front:
                out.set(x, ry - 1, z, "sea_lantern" if (x + z) % 4 == 0 else EDGE)
    return out


# -- Valdebebas apartment blocks ----------------------------------------------------------

FLAT_SKINS = [  # (wall, frame, balcony slab): Madrid's brick and Valdebebas's white and grey
    ("white_concrete", EDGE, "smooth_stone_slab"),
    ("light_gray_concrete", "white_concrete", "smooth_stone_slab"),
    ("bricks", "white_concrete", "smooth_quartz_slab"),
    ("terracotta", "smooth_sandstone", "smooth_sandstone_slab"),
    ("smooth_sandstone", "white_concrete", "smooth_quartz_slab"),
    ("white_terracotta", "gray_concrete", "smooth_stone_slab"),
    ("granite", "white_concrete", "smooth_quartz_slab"),
]


BALCONY_AIR = 5  # keralis-madring: air kept under the lowest balcony (0: the check off, as first built)
_PAVE = {}


def _pavement(x, z, start):
    """The way's top under a balcony line (keralis-madring): the highest block below `start` that
    is not air, a plant or one of our own balcony slabs, rails or shutters, so a run over a built
    world reads the pavement, not the balcony."""
    if (x, z) not in _PAVE:
        w = P.world()
        y = start
        while y > start - 64:
            blk = w.block(x, y, z)
            if not (blk in ("air", "cave_air") or "_slab" in blk or "pane" in blk or "trapdoor" in blk
                    or not P.is_ground(blk)):
                break
            y -= 1
        _PAVE[x, z] = y
    return _PAVE[x, z]


def flats(b, rng, storeys):
    """A Madrid block of flats: a darker ground floor of shops and the portal, storeys of
    3 m with windows two in three, a balcony slab and glass rail on alternate bays of the
    sunny side, quartz-framed corners, a flat roof with parapet, plant and lift tower."""
    out = G.Out()
    cells = b.cells
    bnd = G.boundary(cells)
    cor = G.corners(cells, bnd)
    wall, frame, slab = rng.choice(FLAT_SKINS)
    st = rnd(3)
    h = storeys * st
    floors = G.segment_floors(b, 30, pick=G.mode) if len(cells) > 900 else G.level_floor(cells)
    for (x, z) in cells:
        y0 = floors[x, z]
        edge = (x, z) in bnd
        out.col(x, z, y0, "gray_concrete" if edge else "stone")
        out.set(x, y0, z, "polished_andesite")
        if edge:
            t, _ = _along(b, bnd, x, z)
            nx, nz = bnd[x, z]
            sunny = nz > 0 or (nz == 0 and nx > 0)
            ox = (1 if nx > 0 else -1 if nx < 0 else 0)
            oz = (1 if nz > 0 else -1 if nz < 0 else 0)
            straight = bool(ox) != bool(oz)
            for k in range(1, h + 2):
                s_k = (k - 1) % st
                lvl = (k - 1) // st
                if k == h + 1:
                    blk = frame  # parapet
                elif (x, z) in cor:
                    blk = frame
                elif lvl == 0:
                    blk = ("gray_stained_glass" if s_k in (0, 1) and t % 4 else "gray_concrete")
                elif s_k == 0:
                    blk = frame if wall != frame else "light_gray_concrete"  # floor band
                elif t % 3 != 0 and s_k in (1, 2):
                    blk = "glass_pane" if s_k == 2 else "glass"
                else:
                    blk = wall
                out.set(x, y0 + k, z, blk)
                # balconies on the sunny side, alternate bays, from the second floor
                # (keralis-madring: only where 5 of air stay under the slab for a rider on the pavement)
                if (sunny and straight and lvl >= 1 and s_k == 0 and k < h and (t // 3) % 2 == 0
                        and (x + ox, z + oz) not in cells
                        and (not BALCONY_AIR or y0 + k >= _pavement(x + ox, z + oz, y0 + h + 2) + BALCONY_AIR + 1)):
                    out.set(x + ox, y0 + k, z + oz, f"{slab}[type=top]")
                    out.set(x + ox, y0 + k + 1, z + oz, "glass_pane")
        else:
            for k in range(1, h + 1):
                out.set(x, y0 + k, z, ("smooth_stone" if k % st == 0 and k < h else "air"))
            out.set(x, y0 + h, z, "light_gray_concrete" if noise(x, z, 8, 2) < 0.75 else "gravel")
    top = max(floors.values()) + h + 1
    inner = [c for c in cells if c not in bnd and all((c[0] + dx, c[1] + dz) in cells
                                                      for dx in (-2, 0, 2) for dz in (-2, 0, 2))]
    if inner and len(cells) > 150:  # the lift and stair head
        c = min(inner, key=lambda q: (q[0] - b.centre[0]) ** 2 + (q[1] - b.centre[1]) ** 2)
        for dx in (-1, 0, 1):
            for dz in (-1, 0, 1):
                if (c[0] + dx, c[1] + dz) in cells:
                    for y in range(top, top + 3):
                        out.set(c[0] + dx, y, c[1] + dz, frame if y < top + 2 else "light_gray_concrete")
    G.roof_clutter(out, cells, bnd, top, rng, max(1, len(cells) // 200))
    return out


# -- Bunker Mata Espesa --------------------------------------------------------------------

def bunker(b, rng):
    """A Civil War pillbox, half sunk and crumbling: a low dome of cracked and mossy stone,
    a firing slit to the south-west, the top broken open."""
    out = G.Out()
    x0, z0 = b.node
    g = G.ground(x0, z0)
    for dx in range(-3, 4):
        for dz in range(-3, 4):
            d = math.hypot(dx, dz)
            if d > 3.3:
                continue
            x, z = x0 + dx, z0 + dz
            gy = G.ground(x, z)
            top = g + (2 if d < 1.5 else 1 if d < 2.6 else 0)
            for y in range(gy + 1, top + 1):
                n = noise(x * 3, y * 3 + z, 2, 11)
                blk = ("mossy_cobblestone" if n > 0.66 else "cracked_stone_bricks" if n > 0.4
                       else "cobblestone" if n > 0.2 else "andesite")
                out.set(x, y, z, blk)
            if d < 1.5:
                out.set(x, g + 1, z, "air")
            if d < 2.6 and dx == -2 and dz == 1:
                out.set(x, g + 1, z, "air")  # the slit
    out.set(x0 + 1, g + 2, z0, "air")  # broken open
    out.set(x0 + 1, g + 3, z0 - 1, "mossy_cobblestone_slab[type=bottom]")
    out.set(x0 - 1, g + 3, z0 + 1, "cobblestone_wall")
    return out
