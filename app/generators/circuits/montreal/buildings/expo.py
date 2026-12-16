"""Circuit Gilles Villeneuve: the landmarks' own generators (grian).

The Biosphère is the focal point and is built with the most care:
  - the lattice: a geodesic sphere 76 m across and 62 m high (the map's height; so its centre
    stands 24 m above the floor and the cut at the base leaves a ring about 59 m across), a
    double layer as Fuller built it - an outer net of triangles (an icosahedron cut six to an
    edge, struts about 6.6 m long: Fuller's are finer, but a one-block strut needs room round
    it to read as a net) with steel nodes where they meet, and an inner net of
    hexagons 2 m inside it (the duals of the triangles) in a darker grey, so the skin has two
    depths and reads as a lattice from every side; each strut is a face-connected line of blocks
    along its great circle, so it never breaks into diagonal steps;
  - the skin: the acrylic panels burned in 1976 and were never replaced, so the lattice is open;
    the glass is the museum's (the environment museum built inside in 1995);
  - the museum inside: three stacked, offset glass floors on white slabs that overhang their
    walls, a white lift core rising past them to a belvedere terrace, and an open escalator up
    to the first roof terrace, the 1967 pavilion's signature (its long escalators);
  - its ground: a concrete footing ring where the lattice meets the floor, a paved plaza inside,
    and a paved apron under the overhang outside the ring.

The Casino de Montréal is the French pavilion (white horizontal louvre bands over glass set
one back, on a two-storey podium, a glass crown set back on top) and the Québec pavilion (a
dark gold glass box on a grid of mullions over a recessed ground floor on columns), joined by
a glazed footbridge over the canal; the later wing is a plain white block.

The other Expo pavilions and park buildings each get one clear idea: Canada in grey concrete
with a deep white roof overhang; Jamaica under a hipped iron roof; Tunisia in white with
blue glass; Korea an open hall on dark posts under a big hipped tile roof; La Rotonde round
under a cone; the Lévis tower a stone keep with machicolations and battlements; the
Hélène-de-Champlain pavilion fieldstone under steep slate roofs; the lighthouse white with a
red lantern; the basin's boathouses pale halls with boat doors to the water.
"""
import math

from . import gen as G
from . import plan as P

Out = G.Out


def ring(out, b, cells, y, block, n=1):
    """A roof's overhang ring n out at height y: over the building's own lower roofs it is
    part of the building, past the footprint it is soft (never over another building)."""
    for (x, z) in G.dilate(cells, n) - set(cells):
        if (x, z) in P.keepout():
            continue
        if (x, z) in b.cells:
            if (x, y, z) not in out.blocks or out.blocks[x, y, z] == "air":
                out.set(x, y, z, block)
        elif P.FOOT.get((x, z), b.id) == b.id:
            out.soft_set(x, y, z, block)


def _m(v):
    return max(1, round(P.blocks(v)))


def _centre(cells):
    n = len(cells)
    return sum(c[0] for c in cells) / n + 0.5, sum(c[1] for c in cells) / n + 0.5


# == the Biosphère ===============================================================================

def _icosa():
    t = (1 + 5 ** 0.5) / 2
    vs = [(-1, t, 0), (1, t, 0), (-1, -t, 0), (1, -t, 0), (0, -1, t), (0, 1, t), (0, -1, -t), (0, 1, -t),
          (t, 0, -1), (t, 0, 1), (-t, 0, -1), (-t, 0, 1)]
    fs = [(0, 11, 5), (0, 5, 1), (0, 1, 7), (0, 7, 10), (0, 10, 11), (1, 5, 9), (5, 11, 4), (11, 10, 2),
          (10, 7, 6), (7, 1, 8), (3, 9, 4), (3, 4, 2), (3, 2, 6), (3, 6, 8), (3, 8, 9), (4, 9, 5),
          (2, 4, 11), (6, 2, 10), (8, 6, 7), (9, 8, 1)]
    # turn it so vertex 0 points straight up
    a = vs[0]
    L = math.sqrt(sum(c * c for c in a))
    ang = math.acos(a[1] / L)  # from +y
    ax = (a[2], 0.0, -a[0])  # rotation axis: a x y
    al = math.sqrt(ax[0] ** 2 + ax[2] ** 2)
    ax = (ax[0] / al, 0.0, ax[2] / al)

    def rot(v):
        c, s = math.cos(ang), math.sin(ang)
        k = ax
        dot = k[0] * v[0] + k[1] * v[1] + k[2] * v[2]
        cr = (k[1] * v[2] - k[2] * v[1], k[2] * v[0] - k[0] * v[2], k[0] * v[1] - k[1] * v[0])
        return tuple(v[i] * c + cr[i] * s + k[i] * dot * (1 - c) for i in range(3))
    vs = [rot(v) for v in vs]
    vs = [tuple(c / math.sqrt(sum(q * q for q in v)) for c in v) for v in vs]
    return vs, fs


def _norm(v):
    L = math.sqrt(sum(c * c for c in v))
    return tuple(c / L for c in v)


def geodesic(freq):
    """(outer edges, inner edges) as pairs of unit vectors: the triangles of an icosahedron
    cut `freq` to an edge, and the hexagon net joining the centres of neighbouring triangles."""
    vs, fs = _icosa()
    key = lambda v: tuple(round(c, 6) for c in v)
    outer = {}
    tri_of_edge = {}
    for f in fs:
        A, B, C = (vs[i] for i in f)

        def pt(i, j):
            k = freq - i - j
            return _norm(tuple((k * A[q] + i * B[q] + j * C[q]) / freq for q in range(3)))
        tris = []
        for i in range(freq):
            for j in range(freq - i):
                tris.append((pt(i, j), pt(i + 1, j), pt(i, j + 1)))
                if i + j < freq - 1:
                    tris.append((pt(i + 1, j), pt(i + 1, j + 1), pt(i, j + 1)))
        for a, b, c in tris:
            cen = _norm(tuple(a[q] + b[q] + c[q] for q in range(3)))
            for p, q in ((a, b), (b, c), (c, a)):
                e = tuple(sorted((key(p), key(q))))
                outer[e] = (p, q)
                tri_of_edge.setdefault(e, []).append(cen)
    inner = [tuple(cs) for cs in tri_of_edge.values() if len(cs) == 2]
    return list(outer.values()), inner


def _arc(u, v, r, step=0.25):
    """Points every `step` blocks along the great circle from u to v at radius r."""
    dot = max(-1.0, min(1.0, sum(a * b for a, b in zip(u, v))))
    om = math.acos(dot)
    n = max(2, math.ceil(om * r / step))
    so = math.sin(om) or 1e-9
    for k in range(n + 1):
        t = k / n
        a = math.sin((1 - t) * om) / so
        b = math.sin(t * om) / so
        yield tuple(r * (a * u[q] + b * v[q]) for q in range(3))


def _strut(u, v, r, cx, cy, cz, thin=False):
    """The cells of one strut, face-connected (a diagonal step gets its corner filled), or
    thin: a pixel line, corners touching."""
    out = []
    prev = None
    for px, py, pz in _arc(u, v, r):
        c = (math.floor(cx + px), math.floor(cy + py), math.floor(cz + pz))
        if prev is not None and c != prev and not thin:
            d = [c[i] - prev[i] for i in range(3)]
            cur = list(prev)
            for i in range(3):  # step one axis at a time
                if d[i]:
                    cur[i] += d[i]
                    if tuple(cur) != c:
                        out.append(tuple(cur))
        if c != prev:
            out.append(c)
            prev = c
    return out


# Riding clearance (finishing pass, rage-montreal): 5 blocks of air under anything a rider
# passes under. The boathouses' boat doors (were 5 m: 4 of air under the lintel), the Korean
# pavilion's open hall (5 m: 4 under the edge beam) and the Québec pavilion's recessed ground
# floor arcade behind its columns (4 m: 3 under the band) are one storey taller.
BOAT_DOOR_M = 6.0
KOREA_H_M = 6.0
QUEBEC_GROUND_M = 6.0
BIO_R_M = 38.0       # 76 m across
BIO_H_M = 62.0       # the map's height
BIO_FREQ = 6         # struts about 6.6 m: the net reads from far off
BIO_INNER_M = 2.0    # the hexagon net this far inside the triangles
BIO = {"strut": "white_concrete", "node": "iron_block", "inner": "light_gray_concrete",
       "ring": "light_gray_concrete", "footing": "polished_andesite", "plaza": "smooth_stone",
       "apron": "polished_andesite"}


def biosphere(b, rng):
    out = Out()
    cells = b.cells
    cxf, czf = _centre(cells)
    R = P.blocks(BIO_R_M)
    hc = P.blocks(BIO_H_M - BIO_R_M)
    rb = math.sqrt(R * R - hc * hc)  # the base ring
    base = [c for c in cells if math.hypot(c[0] + .5 - cxf, c[1] + .5 - czf) <= rb]
    gs = sorted(G.ground(*c) for c in base)
    y0 = gs[len(gs) // 2]
    cy = y0 + 0.5 + hc
    # the floor inside the ring, the footing ring, the apron outside
    for (x, z) in cells:
        r = math.hypot(x + .5 - cxf, z + .5 - czf)
        g = G.ground(x, z)
        if r <= rb + 1.0:
            ring = r > rb - 1.5
            out.col(x, z, y0, BIO["footing"] if ring else "stone")
            out.set(x, y0, z, BIO["ring"] if ring else BIO["plaza"])
            for y in range(y0 + 1, max(g, y0) + 4):
                out.set(x, y, z, "air")
            if ring:
                out.set(x, y0 + 1, z, BIO["ring"])
        elif r <= rb + 4.0 and abs(g - y0) <= 2:
            out.set(x, g, z, BIO["apron"])
    # the plaza: a triangle-paving pattern echoing the net, in a second grey
    for (x, z) in base:
        u, v = x - cxf, z - czf
        a = (u + v * 0.577) / 4.4
        bb = (u - v * 0.577) / 4.4
        if abs(a - round(a)) < 0.12 or abs(bb - round(bb)) < 0.12 or abs(v / 3.8 - round(v / 3.8)) < 0.13:
            if math.hypot(u, v) < rb - 1.5:
                out.set(x, y0, z, "polished_andesite")
    museum(out, b, cxf, czf, y0, rb)
    # the lattice
    outer, inner = geodesic(BIO_FREQ)
    floor_top = y0 + 1
    lat = {}
    for u, v in inner:
        for c in _strut(u, v, R - P.blocks(BIO_INNER_M), cxf, cy, czf):
            if c[1] > floor_top:
                lat[c] = BIO["inner"]
    for u, v in outer:
        for c in _strut(u, v, R, cxf, cy, czf):
            if c[1] > floor_top:
                lat[c] = BIO["strut"]
    nodes = set()
    for u, v in outer:
        for w in (u, v):
            c = (math.floor(cxf + R * w[0]), math.floor(cy + R * w[1]), math.floor(czf + R * w[2]))
            nodes.add(c)
    for c in nodes:
        if c[1] > floor_top:
            lat[c] = BIO["node"]
    for (x, y, z), blk in lat.items():
        out.set(x, y, z, blk)
    top = max(y for (_, y, _) in lat)
    print(f"   Biosphère: floor y {y0}, top y {top} ({top - y0 + 1} blocks), {len(lat)} lattice blocks", flush=True)
    return out


def museum(out, b, cxf, czf, y0, rb):
    """The museum inside: offset glass floors on overhanging white slabs, a lift core, a
    belvedere, an escalator to the first terrace."""
    M = P.blocks

    def box(x0, z0, x1, z1):
        return {(math.floor(cxf + M(u)), math.floor(czf + M(v)))
                for u in range(x0, x1 + 1) for v in range(z0, z1 + 1)}
    L0 = box(-20, -6, 14, 16) | box(-8, -18, 10, -4)
    L1 = box(-14, -12, 8, 10)
    L2 = box(-6, -6, 8, 6)
    core = box(9, -3, 13, 1)
    st = round(M(6))  # 6 m to a floor

    def level(cells, yb, frame, glass, slab="white_concrete", lit=True):
        bnd = G.boundary(cells)
        cor = G.corners(cells, bnd)
        for (x, z) in cells:
            for h in range(1, st):
                if (x, z) in bnd:
                    nx, nz = bnd[x, z]
                    u = round(x - cxf + z - czf)
                    blk = frame if ((x, z) in cor or u % 4 == 0 or h == st - 1) else glass
                    out.set(x, yb + h, z, blk)
                else:
                    out.set(x, yb + h, z, "air")
            lamp = lit and (x, z) not in bnd and (x * 5 + z * 3) % 23 == 0
            out.set(x, yb + st, z, "sea_lantern" if lamp else slab)
        # the slab overhangs its walls by one, a thin edge of quartz slab
        ring = G.dilate(cells, 1) - set(cells)
        for (x, z) in ring:
            if (x, yb + st, z) not in out.blocks:
                out.set(x, yb + st, z, "smooth_quartz_slab[type=top]")
    level(L0, y0, "white_concrete", "glass")
    level(L1, y0 + st, "light_gray_concrete", "glass")
    level(L2, y0 + 2 * st, "white_concrete", "light_blue_stained_glass")
    # glass rails round the open roof terraces
    for cells, above, yb in ((L0, L1, y0 + st), (L1, L2, y0 + 2 * st), (L2, set(), y0 + 3 * st)):
        bnd = G.boundary(cells)
        for (x, z) in bnd:
            if (x, z) not in above and (x, z) not in core:
                out.set(x, yb + 1, z, "glass_pane")
    # the lift core to the belvedere, one storey above the top floor
    ctop = y0 + 4 * st
    cb = G.boundary(core)
    for (x, z) in core:
        for y in range(y0 + 1, ctop + 1):
            if (x, z) in cb:
                ux = math.floor(x - cxf)
                out.set(x, y, z, "glass" if (ux == math.floor(M(11)) and y < ctop - 1) else "white_concrete")
            else:
                out.set(x, y, z, "air" if y < ctop else "white_concrete")
        out.set(x, ctop + 1, z, "smooth_quartz_slab[type=bottom]")
    # the escalator: up the west side of the ground floor to the first roof terrace
    z1, z2 = math.floor(czf + M(0)), math.floor(czf + M(1))
    xe = math.floor(cxf + M(-21))  # the terrace edge
    for k in range(st):
        x = xe - (st - 1 - k)
        for z in (z1, z2):
            y = y0 + 1 + k
            out.set(x, y, z, "smooth_quartz_stairs[facing=east,half=bottom]")
            for yy in range(y0 + 1, y):
                out.set(x, yy, z, "white_concrete" if yy == y - 1 else "air")
            out.set(x, y + 1, z, "air")
            out.set(x, y + 2, z, "air")
        for z in (z1 - 1, z2 + 1):
            out.set(x, y0 + 1 + k, z, "white_concrete")
            out.set(x, y0 + 2 + k, z, "glass_pane")
    # a bench of planters along the plaza (grian: plants put back, inside as out)
    for ang in range(0, 360, 30):
        a = math.radians(ang + 15)
        x = math.floor(cxf + math.cos(a) * (rb - 4))
        z = math.floor(czf + math.sin(a) * (rb - 4))
        if (x, y0 + 1, z) in out.blocks and out.blocks[x, y0 + 1, z] != "air":
            continue
        out.set(x, y0 + 1, z, "moss_block")
        out.set(x, y0 + 2, z, "azalea" if ang % 60 else "flowering_azalea")


# == the Casino ==================================================================================

def _erode(cells, n):
    cs = set(cells)
    for _ in range(n):
        cs = {c for c in cs if all((c[0] + dx, c[1] + dz) in cs for dx, dz in G.N4)}
    return cs


def _floor(cells):
    return G.mode([G.ground(*c) for c in cells])


def france(b, rng):
    """The French pavilion: a two-storey podium over the whole footprint, the body set back and
    banded in white louvres - a blade at every floor reaching one out, white fins in the face
    with the glass one back between them - and a glass crown set back again on top."""
    out = Out()
    cells = b.cells
    y0 = _floor(cells)
    st = _m(4)
    pod = 2 * st
    body = _erode(cells, _m(5))
    H_body = _m(28)
    H_crown = H_body + st
    for (x, z) in cells:
        out.col(x, z, y0, "smooth_stone")
        out.set(x, y0, z, "polished_andesite")
    # podium
    bnd = G.boundary(cells)
    cor = G.corners(cells, bnd)
    for (x, z) in cells:
        edge = (x, z) in bnd
        for h in range(1, pod + 1):
            if edge:
                t = round(x + z)
                blk = "white_concrete" if ((x, z) in cor or t % 6 == 0 or h % st == 0) else "glass"
                out.set(x, y0 + h, z, blk)
            else:
                out.set(x, y0 + h, z, "smooth_stone" if h % st == 0 else "air")
        if (x, z) not in body:
            out.set(x, y0 + pod + 1, z, "smooth_quartz_slab[type=bottom]" if edge else "smooth_stone")
    # body: louvre bands, fins over glass one back, lighter as it rises; the northern lobe two
    # floors higher than the rest so the mass has two wall tops
    zc = sorted(c[1] for c in body)[len(body) // 2]
    north = {c for c in body if c[1] <= zc}
    H_low = H_body - 2 * st
    crown = _erode(north, _m(7))
    bb_all, bb_n = G.boundary(body), G.boundary(north)
    shade = ["calcite", "white_concrete", "white_concrete", "smooth_quartz"]
    for (x, z) in body:
        Htop = H_body if (x, z) in north else H_low
        for h in range(pod + 1, Htop + 1):
            bb = bb_all if h <= H_low else bb_n
            edge = (x, z) in bb
            inside = body if h <= H_low else north
            frac = (h - pod) / (H_body - pod)
            fin = shade[min(3, int(frac * 4 + 0.3 * math.sin(x * 0.3 + z * 0.2)))]
            if edge:
                nx, nz = bb[x, z]
                o = G.unit_out(nx, nz)
                t = round(x * 0.7 + z * 0.7)
                if (h - pod) % st == 0:
                    out.set(x, y0 + h, z, fin)
                    if o:  # the louvre blade, one out
                        out.soft_set(x + o[0], y0 + h, z + o[1], "smooth_quartz_slab[type=top]")
                elif t % 2 == 0:
                    out.set(x, y0 + h, z, fin)
                else:
                    ix, iz = (x - o[0], z - o[1]) if o else (x, z)
                    if o and (ix, iz) in inside and (ix, iz) not in bb:
                        out.set(x, y0 + h, z, "air")
                        out.set(ix, y0 + h, iz, "gray_stained_glass" if h % st == 1 else "glass")
                    else:
                        out.set(x, y0 + h, z, "glass")
            elif (x, y0 + h, z) not in out.blocks:
                out.set(x, y0 + h, z, "smooth_stone" if (h - pod) % st == 0 else "air")
        if (x, z) not in crown:
            edge = (x, z) in (bb_n if (x, z) in north else bb_all)
            out.set(x, y0 + Htop + 1, z, "smooth_quartz_slab[type=bottom]" if edge else "smooth_stone")
    ring(out, b, body - north, y0 + H_low + 1, "smooth_quartz_slab[type=bottom]", n=1)
    ring(out, b, north, y0 + H_body + 1, "smooth_quartz_slab[type=bottom]", n=1)
    # crown: the glass restaurant floor, set back, a white roof with a two-block overhang
    cb = G.boundary(crown)
    for (x, z) in crown:
        for h in range(H_body + 1, H_crown + 1):
            if (x, z) in cb:
                out.set(x, y0 + h, z, "white_concrete" if (x + z) % 5 == 0 else "light_blue_stained_glass")
            else:
                out.set(x, y0 + h, z, "air")
        out.set(x, y0 + H_crown + 1, z, "white_concrete")
    ring(out, b, crown, y0 + H_crown + 1, "smooth_quartz_slab[type=bottom]", n=2)
    G.roof_clutter(out, crown, cb, y0 + H_crown + 2, rng, max(1, len(crown) // 200))
    b.floor_y = y0
    return out


def quebec(b, rng):
    """The Québec pavilion: a glass box of dark gold glass on a grid of grey mullions (a pier
    every 4, a band every floor), the ground floor set back two behind its columns, a dark
    parapet and a flat roof with an overhang ring."""
    out = Out()
    cells = b.cells
    y0 = _floor(cells)
    st = _m(4)
    gst = _m(QUEBEC_GROUND_M)  # the recessed ground floor's height; the storeys above step from it
    H = _m(24)
    bnd = G.boundary(cells)
    cor = G.corners(cells, bnd)
    inner = _erode(cells, 2)
    ib = G.boundary(inner)
    for (x, z) in cells:
        out.col(x, z, y0, "smooth_stone")
        out.set(x, y0, z, "polished_andesite")
        edge = (x, z) in bnd
        t = round(x + z) if edge else 0
        col = edge and ((x, z) in cor or (x % 8 == 0 and z % 8 == 0) or (x % 8 == 0 and bnd[x, z][0] == 0)
                        or (z % 8 == 0 and bnd[x, z][1] == 0))
        for h in range(1, H + 1):
            hu = h - gst  # height over the ground floor's band
            if h <= gst:  # the recessed ground floor
                if col:
                    blk = "gray_concrete"
                elif (x, z) in ib:
                    blk = "glass" if h < gst else "gray_concrete"
                elif edge or (x, z) not in inner:
                    blk = "gray_concrete" if h == gst else "air"
                else:
                    blk = "air"
            elif edge:
                mull = (x, z) in cor or (x % 4 == 0 and bnd[x, z][0] == 0) or (z % 4 == 0 and bnd[x, z][1] == 0)
                blk = "gray_concrete" if mull or hu % st == 0 else (
                    "brown_stained_glass" if (hu // st + 1) % 2 else "orange_stained_glass")
            else:
                blk = "smooth_stone" if hu % st == 0 else "air"
            out.set(x, y0 + h, z, blk)
        out.set(x, y0 + H + 1, z, "black_concrete" if edge else "gray_concrete")
        if edge:
            out.set(x, y0 + H + 2, z, "polished_blackstone_slab[type=bottom]")
    ring(out, b, cells, y0 + H + 1, "polished_blackstone_slab[type=top]", n=1)
    b.floor_y = y0
    return out


def casino_link(b, rng, deck_y):
    """The glazed footbridge over the canal between the two pavilions."""
    out = Out()
    cells = b.cells
    bnd = G.boundary(cells)
    for (x, z) in cells:
        out.set(x, deck_y, z, "white_concrete")
        out.set(x, deck_y - 1, z, "smooth_quartz_slab[type=top]")
        for h in (1, 2, 3):
            out.set(x, deck_y + h, z, "glass" if (x, z) in bnd else "air")
        out.set(x, deck_y + 4, z, "white_concrete")
        if (x, z) in bnd:
            out.set(x, deck_y + 5, z, "smooth_quartz_slab[type=bottom]")
        g = G.ground(x, z)
        wet = P.column_top(x, z)[1]
        if not wet and (x + z) % 9 == 0 and (x, z) not in bnd:  # piers on dry ground
            for y in range(g + 1, deck_y - 1):
                out.set(x, y, z, "white_concrete")
    return out


# == Expo pavilions and park buildings ===========================================================

def canada(b, rng):
    out = G.modern(b, rng, storeys=2, storey=_m(5), wall="light_gray_concrete", pier="white_concrete",
                   glass="glass", accent="gray_stained_glass", roofdeck="light_gray_concrete")
    y = max(G.level_floor(b.cells).values()) if len(b.cells) <= 600 else max(
        G.segment_floors(b, 24, pick=G.mode).values())
    ring(out, b, b.cells, y + 2 * _m(5) + 1, "smooth_quartz_slab[type=bottom]", n=2)
    return out


def tunisia(b, rng):
    """White walls, a blue band of glass, a flat roof behind a stepped white parapet."""
    out = G.modern(b, rng, storeys=1, storey=_m(5), wall="white_concrete", pier="calcite", glass="calcite",
                   accent="blue_stained_glass", roofdeck="white_concrete")
    y = max(G.level_floor(b.cells).values()) + _m(5) + 1
    bnd = G.boundary(b.cells)
    for (x, z) in bnd:
        if (x + z) % 3 == 0:
            out.set(x, y + 1, z, "white_concrete")
    ring(out, b, b.cells, y, "smooth_quartz_slab[type=top]", n=1)
    return out


def korea(b, rng):
    """An open hall: dark posts on a stone base under a big hipped tile roof that overhangs two."""
    out = Out()
    cells = b.cells
    bnd = G.boundary(cells)
    cor = G.corners(cells, bnd)
    y0 = _floor(cells)
    h = _m(KOREA_H_M)
    for (x, z) in cells:
        out.col(x, z, y0, "stone_bricks")
        out.set(x, y0, z, "polished_andesite" if (x, z) in bnd else "spruce_planks")
        post = (x, z) in cor or ((x, z) in bnd and (x + z) % 4 == 0)
        for y in range(y0 + 1, y0 + h):
            out.set(x, y, z, "stripped_dark_oak_log" if post else "air")
        out.set(x, y0 + h, z, "dark_oak_planks" if (x, z) in bnd else "air")
    G.roof(out, b, cells, y0 + h + 1, "slate", ov=2, hipped=True, gentle=False)
    for (x, z) in G.dilate(cells, 2) - set(cells):  # red-lacquer brackets under the eave
        if (x + z) % 4 == 0 and (x, y0 + h + 1, z) in out.soft:
            out.soft_set(x, y0 + h, z, "red_nether_brick_wall")
    return out


def levis(b, rng):
    """The Lévis tower: a stone keep, darker and mossy at the foot, slit windows, a corbelled
    machicolation ring, battlements and a slate-capped stair turret."""
    out = Out()
    cells = b.cells
    bnd = G.boundary(cells)
    cor = G.corners(cells, bnd)
    y0 = _floor(cells)
    H = _m(27)
    grad = ["mossy_stone_bricks", "cobblestone", "stone_bricks", "stone_bricks", "stone", "smooth_stone"]
    for (x, z) in cells:
        out.col(x, z, y0, "cobblestone")
        out.set(x, y0, z, "stone_bricks")
        for h in range(1, H + 1):
            if (x, z) in bnd:
                j = 1.4 * math.sin(x * 0.9 + z * 0.4 + h * 0.2)
                k = min(len(grad) - 1, max(0, int((h + j) / H * len(grad))))
                blk = grad[k] if k else ("mossy_stone_bricks" if (x * 3 + z + h) % 4 else "mossy_cobblestone")
                if (x, z) in cor:
                    blk = "polished_andesite"
                slit = (x + z) % 4 == 2 and h % 6 in (3, 4) and (x, z) not in cor
                out.set(x, y0 + h, z, "air" if slit else blk)
            else:
                out.set(x, y0 + h, z, "oak_planks" if h % 7 == 0 else "air")
        out.set(x, y0 + H, z, "stone_bricks")
    top = y0 + H
    for (x, z), (nx, nz) in bnd.items():  # machicolations: stairs upside down, one out
        o = G.unit_out(nx, nz)
        if o:
            f = G.cardinal(-o[0], -o[1])
            out.soft_set(x + o[0], top - 1, z + o[1], f"stone_brick_stairs[facing={f},half=top]")
            out.soft_set(x + o[0], top, z + o[1], "stone_bricks")
            out.soft_set(x + o[0], top + 1, z + o[1], "stone_bricks" if (x + z) % 2 == 0 else "air")
        out.set(x, top + 1, z, "stone_bricks" if (x + z) % 2 == 0 else "air")
    xs = [c[0] for c in cells]
    zs = [c[1] for c in cells]
    tx, tz = max(xs) - 2, min(zs) + 2  # the stair turret in the north-east corner
    for dx in (-1, 0, 1):
        for dz in (-1, 0, 1):
            c = (tx + dx, tz + dz)
            if c in cells:
                for y in range(top + 1, top + 5):
                    out.set(c[0], y, c[1], "stone_bricks" if (dx or dz) else "air")
                out.set(c[0], top + 5, c[1], "deepslate_tiles")
    out.set(tx, top + 6, tz, "deepslate_tile_slab[type=bottom]")
    return out


def champlain(b, rng):
    """Fieldstone walls (stone, andesite, cobblestone mixed in smooth patches) under steep slate
    roofs with an overhang ring."""
    out = G.house(b, rng, storeys=2, storey=_m(4), walls=("stone", "polished_andesite"), roof_key="slate",
                  ov=1, hipped=False, chimney=True, porch=False, gentle=False)
    for (x, y, z), blk in list(out.blocks.items()):
        if blk == "stone":
            n = math.sin(x * 0.7 + y * 0.9) + math.sin(z * 0.6 - y * 0.5)
            out.blocks[x, y, z] = "cobblestone" if n > 0.9 else "andesite" if n < -0.6 else "stone"
    return out


def lighthouse(b, rng):
    out = Out()
    cells = b.cells
    y0 = _floor(cells)
    H = _m(12)
    for (x, z) in cells:
        out.col(x, z, y0, "stone_bricks")
        out.set(x, y0, z, "stone_bricks")
        for h in range(1, H):
            out.set(x, y0 + h, z, "white_concrete" if h % 6 else "red_concrete")
        out.set(x, y0 + H, z, "glass")
        out.set(x, y0 + H + 1, z, "red_concrete")
    cx, cz = sorted(cells)[len(cells) // 2]
    out.set(cx, y0 + H, cz, "sea_lantern")
    out.set(cx, y0 + H + 2, cz, "lightning_rod")
    ring(out, b, cells, y0 + H - 1, "smooth_stone_slab[type=top]", n=1)
    return out


def boathall(b, rng):
    """The basin's boathouses: a pale hall with roof lights, its long side to the water in
    boat doors between white piers, a timber landing along the bank."""
    big = len(b.cells) > 1500
    out = G.hall(b, rng, height=_m(9) if big else _m(7))
    cells = b.cells
    bnd = G.boundary(cells)
    floors = G.level_floor(cells) if len(cells) <= 1500 else G.segment_floors(b, 40, pick=G.mode)
    for (x, z), (nx, nz) in bnd.items():
        o = G.unit_out(nx, nz)
        if not o or not G.near_water(x, z, *o, reach=30):
            continue
        y0 = floors[x, z]
        u, v = b.uv(x, z)
        if round(u + v) % 6 not in (0, 1):  # boat doors between piers
            for k in range(1, _m(BOAT_DOOR_M)):
                out.set(x, y0 + k, z, "air")
            out.set(x, y0 + _m(BOAT_DOOR_M), z, "white_concrete")
        else:
            for k in range(1, _m(BOAT_DOOR_M) + 1):
                out.set(x, y0 + k, z, "white_concrete")
        for j in (1, 2, 3):
            cx, cz = x + o[0] * j, z + o[1] * j
            if not G.free(cx, cz):
                break
            out.soft_set(cx, y0, cz, "spruce_planks")
    return out


def finish_tower(b, rng):
    out = G.modern(b, rng, storeys=4, storey=_m(3.5), wall="white_concrete", pier="light_gray_concrete",
                   glass="glass", accent="glass", roofdeck="white_concrete")
    y = max(G.level_floor(b.cells).values()) + 4 * _m(3.5) + 1
    ring(out, b, b.cells, y, "smooth_quartz_slab[type=bottom]", n=1)
    return out


def pirelli(b, rng):
    out = G.modern(b, rng, storeys=3, storey=_m(4), wall="black_concrete", pier="gray_concrete",
                   glass="gray_stained_glass", accent="yellow_stained_glass", roofdeck="gray_concrete")
    y = max(G.level_floor(b.cells).values()) + 3 * _m(4) + 1
    ring(out, b, b.cells, y, "polished_blackstone_slab[type=bottom]", n=1)
    return out


def expo_block(b, rng, storeys, wall="white_concrete", pier="light_gray_concrete", accent="glass", ov=1):
    """A plain Expo-modern block: the circuit kit with a flat roof's overhang ring."""
    st = _m(4)
    out = G.modern(b, rng, storeys=storeys, storey=st, wall=wall, pier=pier, glass="glass", accent=accent,
                   roofdeck="smooth_stone")
    n = len(b.cells)
    floors = G.segment_floors(b, 24, pick=G.mode) if n > 600 else G.level_floor(b.cells)
    ring(out, b, b.cells, max(floors.values()) + storeys * st + 1, "smooth_quartz_slab[type=bottom]", n=ov)
    return out


def kiosk(b, rng):
    """A park kiosk or concession: one storey, a deep flat roof on the overhang."""
    st = _m(4)
    out = G.modern(b, rng, storeys=1, storey=st, wall=rng.choice(["white_concrete", "smooth_sandstone",
                                                                   "light_gray_concrete"]),
                   pier="spruce_planks", glass="glass", accent="glass", roofdeck="spruce_planks")
    y = max(G.level_floor(b.cells).values()) + st + 1
    ring(out, b, b.cells, y, "spruce_slab[type=bottom]", n=1)
    return out
