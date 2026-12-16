"""Algarve International Circuit (Portimao) buildings: blocks for every piece of the plan (zonex).

Each generator returns an Out: {(x, y, z): (block, pass)} in world coordinates, set
on scar's ground as surveyed (plan.gy). Passes, each put on its own:
  1  mass: foundations, floors, walls and decks in the mass block, air inside
  2  edges and gradient: glass bands, dark edge lines, seats graded front to back,
     roof gradients
  3  ornament, accent, light and weathering: red cores and aisles, lights inside,
     roof plant, grime at the wall feet and stains on the roofs

Pieces: the pit building (garage modules stepping with the pit lane), the main
grandstand (covered, red back), the lettered stands B to I and the Paddock stand
(open terraces cut into their banks, one bay per 20 m of lap), the Torre VIP (the
focal drum), the FIVE restaurant, every other building as a white box, the kart
track (inside the box), the solar rows and the mast.
"""
import math
import statistics

try:
    from . import plan as P
except ImportError:  # run as a file
    import plan as P

N4 = [(0, -1), (0, 1), (1, 0), (-1, 0)]
DIRS = {(0, -1): "north", (0, 1): "south", (1, 0): "east", (-1, 0): "west"}
OPP = {"north": "south", "south": "north", "east": "west", "west": "east"}

MASS = ["white_concrete", "calcite", "white_concrete", "smooth_quartz"]
GLASS = "gray_stained_glass"
DARK = "polished_deepslate"
ACCENT = "red_concrete"
ACCENT_DARK = "red_nether_bricks"
CORE_GLASS = "red_stained_glass"
LIGHT = "sea_lantern"
GLOW = "glowstone"
FLOOR = "polished_andesite"
SEATS = ["polished_andesite_stairs", "andesite_stairs", "stone_stairs", "polished_diorite_stairs",
         "smooth_quartz_stairs"]
TREAD = "light_gray_concrete"
ASPHALT = "gray_concrete"


# -- noise and texture --------------------------------------------------------------

def _h(x, z, seed):
    n = (x * 374761393 + z * 668265263 + seed * 2147483647) & 0xFFFFFFFF
    n = ((n ^ (n >> 13)) * 1274126177) & 0xFFFFFFFF
    return (n ^ (n >> 16)) / 0xFFFFFFFF


def noise(x, z, scale, seed):
    """Smooth value noise in 0..1 (band edges wobble, not per-block speckle)."""
    fx, fz = x / scale, z / scale
    x0, z0 = math.floor(fx), math.floor(fz)
    tx, tz = fx - x0, fz - z0
    tx, tz = tx * tx * (3 - 2 * tx), tz * tz * (3 - 2 * tz)
    a, b = _h(x0, z0, seed), _h(x0 + 1, z0, seed)
    c, d = _h(x0, z0 + 1, seed), _h(x0 + 1, z0 + 1, seed)
    return (a + (b - a) * tx) * (1 - tz) + (c + (d - c) * tx) * tz


def mass(x, y, z):
    """The white mass, textured in its own family (never one block on a big face)."""
    n = noise(x + y * 3, z - y * 2, 5, 11)
    return "white_concrete" if n < 0.55 else "calcite" if n < 0.82 else "smooth_quartz"


def roof_tex(x, z, colour):
    n = noise(x, z, 7, 23)
    if colour in ("red", "orange", "brown"):
        return "red_terracotta" if n < 0.5 else "terracotta" if n < 0.8 else "granite"
    if colour == "dark":
        return "gray_concrete" if n < 0.6 else "cyan_terracotta"
    if colour in ("grey", "light", "green", "blue", None):
        return "light_gray_concrete" if n < 0.45 else "smooth_stone" if n < 0.8 else "andesite"
    return "white_concrete" if n < 0.5 else "calcite" if n < 0.8 else "smooth_quartz"


def stain(x, z):
    """Weathering on a flat roof: a few soft patches."""
    return noise(x, z, 4, 77) > 0.78


def grime(x, y, z):
    return noise(x + y, z, 3, 91) > 0.55


class Out:
    def __init__(self):
        self.blocks = {}

    def set(self, x, y, z, block, p=1):
        if y > P.TOP_Y or y < -60:
            return
        self.blocks[x, y, z] = (block, p)

    def get(self, x, y, z):
        v = self.blocks.get((x, y, z))
        return v[0] if v else None


def boundary(cells):
    return {c for c in cells if any((c[0] + dx, c[1] + dz) not in cells for dx, dz in N4)}


def outward(c, cells):
    """The single outward direction of a wall cell, or None at a corner."""
    outs = [(dx, dz) for dx, dz in N4 if (c[0] + dx, c[1] + dz) not in cells]
    return outs[0] if len(outs) == 1 else None


def foundation(out, cells, floor_y, block=FLOOR):
    """Fill from scar's ground up to the floor, and clear anything of the ground above it."""
    for (x, z) in cells:
        g = P.gy(x, z)
        for y in range(g + 1, floor_y):
            out.set(x, y, z, block, 1)
        if g > floor_y:
            for y in range(floor_y + 1, g + 1):
                out.set(x, y, z, "air", 1)


def median(v):
    return int(statistics.median(v)) if v else None


def axis_facing(dx, dz):
    """The world direction nearest a vector."""
    return ("east" if dx > 0 else "west") if abs(dx) >= abs(dz) else ("south" if dz > 0 else "north")


# -- a plain building: a white box with dark glass bands -----------------------------

ROAD_KINDS = ("primary", "secondary", "tertiary", "unclassified", "residential", "service", "track",
              "footway", "pedestrian", "path")
_ROADS = None


def roads():
    global _ROADS
    if _ROADS is None:
        pts = [p for f in P.OSM if f["kind"] == "way" and f["tags"].get("highway") in ROAD_KINDS
               and f.get("points") for p in P._dense(f["points"], 2.0)]
        _ROADS = P.Near(pts)
    return _ROADS


def build_box(b, style="box"):
    cells = {c for c in b.cells if not P.keepout(*c)}
    if len(cells) < 4:
        return None
    out = Out()
    f = median([P.gy(*c) for c in cells])
    n = len(cells)
    t = b.tags
    if t.get("height"):
        H = P.B(P.geo.metres(t["height"]) or 4)
    elif t.get("building:levels"):
        H = P.B(float(t["building:levels"]) * 4)
    elif style == "pavilion":
        H = P.B(8)
    else:
        H = P.B(3 if n < 30 else 4 if n < 200 else 6 if n < 700 else 8)
    H = max(3, H)
    storey = 4 if H >= 6 else H
    colour = P.roof_colour(b.key, cells)
    bnd = boundary(cells)
    foundation(out, cells, f)
    # the way in: an open double gap on the wall nearest a road, red lintel over it
    gate = set()
    cands = [c for c in bnd if outward(c, cells)]
    if cands and n >= 20:
        def road_d(c):
            r = roads().nearest(*c, 4)
            return r[0] if r else 99
        c = min(cands, key=lambda c: (road_d(c), c))
        o = outward(c, cells)
        along = (o[1], o[0])
        gate = {c} | ({(c[0] + along[0], c[1] + along[1])} if (c[0] + along[0], c[1] + along[1]) in bnd else set())
    for (x, z) in cells:
        out.set(x, f, z, FLOOR, 1)
        wall = (x, z) in bnd
        o = outward((x, z), cells) if wall else None
        run = (z if o and o[0] else x) if o else 0
        for r in range(1, H + 1):
            y = f + r
            k = (r - 1) % storey
            top_of_storey = (r % storey == 0) and r < H
            if not wall:
                if r == H:
                    out.set(x, y, z, roof_tex(x, z, colour), 1)
                elif top_of_storey:
                    out.set(x, y, z, "white_concrete", 1)
                    if x % 6 == 0 and z % 6 == 0:
                        out.set(x, y, z, LIGHT, 3)
                else:
                    out.set(x, y, z, "air", 1)
                    if r == H - 1 and x % 6 == 3 and z % 6 == 3 and H > 3:
                        out.set(x, y, z, LIGHT, 3)
                continue
            out.set(x, y, z, mass(x, y, z), 1)
            if r == 1:
                out.set(x, y, z, DARK, 2)  # the plinth line
            elif o is None:
                pass  # corners stay mass: the outline
            elif style == "pavilion" and r <= storey and k in (1, 2, 3) and run % 5:
                out.set(x, y, z, GLASS, 2)
            elif k in (1, 2) and run % 4 and r < H and H > 3:
                out.set(x, y, z, GLASS, 2)
            elif r == 2 and grime(x, y, z):
                out.set(x, y, z, "light_gray_concrete", 3)
            if (x, z) in gate and r <= 3:
                out.set(x, y, z, "air", 3)
            if (x, z) in gate and r == 4:
                out.set(x, y, z, ACCENT, 3)
        out.set(x, f + H + 1, z, DARK, 2) if wall else None  # the parapet: one sharp dark line
        if not wall and stain(x, z) and colour not in ("red", "orange", "brown"):
            out.set(x, f + H, z, "light_gray_concrete" if colour in ("white", None) else "andesite", 3)
    # roof plant: one unit per 150 m2, kept off the parapet
    inner = sorted(c for c in cells if all((c[0] + dx, c[1] + dz) in cells for dx in (-2, 0, 2) for dz in (-2, 0, 2)))
    for c in inner[:: max(1, 150)][: max(0, n // 150)]:
        out.set(c[0], f + H + 1, c[1], "light_gray_concrete", 3)
        out.set(c[0], f + H + 2, c[1], "iron_trapdoor[facing=north,half=bottom,open=false]", 3)
    if style == "pavilion":  # FIVE: a roof terrace behind a glass rail, planters at the corners of the rail
        for (x, z) in bnd:
            out.set(x, f + H + 1, z, "white_stained_glass_pane", 3)
        for c in inner[:: max(1, len(inner) // 8)]:
            out.set(c[0], f + H + 1, c[1], "potted_azalea_bush", 3)
    out.floor, out.H = f, H
    return out


# -- the pit building -------------------------------------------------------------

STRAIGHT_DIR = None


def _axis():
    """Unit vector up the main straight (south to north) and its right-hand normal (east)."""
    f = P._way(363133199)["points"]
    (x1, z1), (x2, z2) = P.xz(*f[0]), P.xz(*f[-1])
    if z1 < z2:
        x1, z1, x2, z2 = x2, z2, x1, z1
    L = math.hypot(x2 - x1, z2 - z1)
    ux, uz = (x2 - x1) / L, (z2 - z1) / L
    return ux, uz, -uz, ux  # (u), (n): n points east of the straight


def uv(x, z, origin):
    ux, uz, nx, nz = _axis()
    dx, dz = x + 0.5 - origin[0], z + 0.5 - origin[1]
    return dx * ux + dz * uz, dx * nx + dz * nz


GARAGE = 12  # metres per garage module


def build_pits(b):
    """Garages on the pit lane, two hospitality floors of dark glass over them behind
    white slabs that run out as balconies, a pale roof; red glowing cores at both ends.
    Each 12 m module sits at the pit lane's level beside it, so the floors step with
    the crest of the straight."""
    cells = {c for c in b.cells if not P.keepout(*c)}
    out = Out()
    o = (b.bbox[0], b.bbox[3])
    UV = {c: uv(*c, o) for c in cells}
    u0 = min(u for u, _ in UV.values())
    u1 = max(u for u, _ in UV.values())
    nmod = int((u1 - u0) // P.B(GARAGE)) + 1
    # the front (pit lane) and back per u-metre
    vfront, vback = {}, {}
    for c, (u, v) in UV.items():
        k = int(u - u0)
        vfront[k] = min(vfront.get(k, 1e9), v)
        vback[k] = max(vback.get(k, -1e9), v)
    # module floors: the apron's ground (between the building and the pit lane)
    floors = {}
    apron = {}
    for x in range(b.bbox[0] - 12, b.bbox[2] + 1):
        for z in range(b.bbox[1] - 4, b.bbox[3] + 5):
            if (x, z) in cells:
                continue
            u, v = uv(x, z, o)
            k = int(u - u0)
            if k in vfront and vfront[k] - 6 <= v <= vfront[k] - 2:
                m = int((u - u0) // P.B(GARAGE))
                apron.setdefault(m, []).append(P.gy(x, z))
    for m in range(nmod):
        floors[m] = median(apron.get(m) or apron.get(m - 1) or [median([P.gy(*c) for c in cells])])
    raw = dict(floors)  # a moving median over three modules: the floors step a block at a time
    for m in range(nmod):
        floors[m] = median([raw[q] for q in (m - 1, m, m + 1) if q in raw])
    bnd = boundary(cells)
    G, L1, L2, ROOF = 6, 11, 16, 16  # slab rows above the module floor (garage 5 clear)
    ends = set()
    for c in cells:
        u, v = UV[c]
        if u - u0 < 1.5 or u1 - u < 1.5:
            ends.add(c)
    for (x, z), (u, v) in UV.items():
        uu = u - u0
        m = min(nmod - 1, int(uu // P.B(GARAGE)))
        f = floors[m]
        ui = int(uu % P.B(GARAGE))
        k = int(uu)
        vf = v - vfront.get(k, v)
        vb = vback.get(k, v) - v
        g = P.gy(x, z)
        for y in range(g + 1, f):
            out.set(x, y, z, FLOOR, 1)
        out.set(x, f, z, FLOOR if vf > 0.9 else DARK, 1)
        wall = (x, z) in bnd
        front = wall and vf < 1.0
        back = wall and vb < 1.0 and not front
        end = (x, z) in ends and wall and not front and not back
        for r in range(1, ROOF + 2):
            y = f + r
            if r == ROOF + 1:
                if wall:
                    out.set(x, y, z, DARK, 2)  # the parapet line
                continue
            if r in (G, L1):
                out.set(x, y, z, "white_concrete", 1)
                if r == G and front and ui != 0:
                    out.set(x, y, z, DARK, 2)  # the band over the garage doors, in the slab's face
                continue
            if r == ROOF:
                out.set(x, y, z, roof_tex(x, z, "light") if not wall else "white_concrete", 1)
                if not wall and stain(x, z):
                    out.set(x, y, z, "andesite", 3)
                continue
            if front:
                if r < G:
                    if ui == 0:
                        out.set(x, y, z, mass(x, y, z), 1)  # the pillar between two garages
                    else:
                        # the door open to the slab: 5 of air for a rider (WORLD_CONFIG "Room to ride under")
                        out.set(x, y, z, "air", 1)
                else:
                    out.set(x, y, z, "white_concrete" if ui == 0 else GLASS, 2 if ui else 1)
            elif back:
                if r < G and 4 <= ui <= 8:
                    out.set(x, y, z, "air", 1)  # the garage's paddock door, open to the slab: 5 of air
                elif r == 1:
                    out.set(x, y, z, DARK, 2)
                else:
                    sr = (r - G - 1) % 5 if r > G else r
                    win = r > G and sr in (1, 2) and ui % 3
                    out.set(x, y, z, GLASS if win else mass(x, y, z), 2 if win else 1)
                    if r == 2 and grime(x, y, z):
                        out.set(x, y, z, "light_gray_concrete", 3)
            elif wall:
                out.set(x, y, z, mass(x, y, z), 1)
                if r == 1:
                    out.set(x, y, z, DARK, 2)
            else:
                # inside: garages to 14 m deep, partitions on the pillar lines, offices behind
                if r < G and (ui == 0 and vf < P.B(15)) or (r < G and abs(vf - P.B(15)) < 0.5):
                    out.set(x, y, z, "white_concrete", 1)
                    if r == 4 and abs(vf - P.B(15)) < 0.5 and ui % 3 == 1:
                        out.set(x, y, z, LIGHT, 3)
                else:
                    out.set(x, y, z, "air", 1)
                    if r in (G - 1, L1 - 1, ROOF - 1) and ui == 6 and int(vf) % 5 == 2:
                        out.set(x, y, z, LIGHT, 3)
        # balconies: the slabs run out 2 m over the apron (L1) and 1 m (L2), white glass rail
        if front:
            ox, oz = outward((x, z), cells) or (0, 0)
            if (ox, oz) != (0, 0):
                for d, r in ((1, G), (2, G), (1, L1)):
                    bx, bz = x + ox * d, z + oz * d
                    if P.keepout(bx, bz) or (bx, bz) in cells:
                        continue
                    if P.gy(bx, bz) + 5 >= f + r:
                        continue  # where the apron rises: keep 5 of air under the balcony for a rider
                    out.set(bx, f + r, bz, "smooth_quartz_slab[type=top]", 2)
                    if d == (2 if r == G else 1):
                        out.set(bx, f + r + 1, bz, "white_stained_glass_pane", 3)
        # red glowing cores at both ends: red glass with light behind, framed in red
        if end:
            ox, oz = outward((x, z), cells) or (0, 0)
            vmid = (vfront.get(k, v) + vback.get(k, v)) / 2
            dv = abs(v - vmid)
            for r in range(2, ROOF):
                if r in (G, L1):
                    continue
                if dv < 1.5:
                    out.set(x, f + r, z, CORE_GLASS, 3)
                    out.set(x - ox, f + r, z - oz, GLOW, 3)
                elif dv < 2.5:
                    out.set(x, f + r, z, ACCENT, 3)
                elif dv < 3.5:
                    out.set(x, f + r, z, ACCENT_DARK, 3)  # a step between red and white
    # roof plant on every other module, all at the same place in the module
    for (x, z), (u, v) in UV.items():
        uu = u - u0
        m = min(nmod - 1, int(uu // P.B(GARAGE)))
        k = int(uu)
        if int(uu % P.B(GARAGE)) == 6 and m % 2 == 0 and abs((v - vfront.get(k, v)) - P.B(17)) < 0.5:
            f = floors[m]
            out.set(x, f + ROOF + 1, z, "light_gray_concrete", 3)
            out.set(x, f + ROOF + 2, z, "iron_trapdoor[facing=north,half=bottom,open=false]", 3)
    out.floor = min(floors.values())
    out.H = ROOF + 1
    return out


# -- grandstands -------------------------------------------------------------------

def seat_block(x, z, depth_frac, facing):
    """Seats graded dark at the front to light at the back, band edges wobbling."""
    t = depth_frac + (noise(x, z, 6, 31) - 0.5) * 0.25
    i = max(0, min(len(SEATS) - 1, int(t * len(SEATS))))
    return f"{SEATS[i]}[facing={facing},half=bottom]"


def build_mainstand(b):
    """Bancada Principal (A): a covered stand facing the straight. Rows rise 1 m every
    2 m back, a white roof on the map's roof outline, cantilevered over the front with a
    dark line under its edge; the back is red over a white concourse wall with a band
    of dark glass; red aisles every 20 m; a lit concourse under the rake."""
    cells = {c for c in b.cells if not P.keepout(*c)}
    out = Out()
    o = (b.bbox[0], b.bbox[3])
    UV = {}
    for c in cells:
        u, _ = uv(*c, o)
        n = P.NEAR_LAP.nearest(*c)
        UV[c] = (u, n[0], n[2])
    u0 = min(u for u, _, _ in UV.values())
    u1 = max(u for u, _, _ in UV.values())
    vmin, vmax = {}, {}
    for c, (u, v, _) in UV.items():
        k = int(u - u0)
        vmin[k] = min(vmin.get(k, 1e9), v)
        vmax[k] = max(vmax.get(k, -1e9), v)
    MOD = P.B(20)
    nmod = int((u1 - u0) // MOD) + 1
    fronts = {}
    for c, (u, v, _) in UV.items():
        k = int(u - u0)
        if v - vmin[k] < 2:
            fronts.setdefault(int((u - u0) // MOD), []).append(P.gy(*c))
    floors = {m: median(fronts.get(m) or fronts.get(m - 1) or [P.gy(*next(iter(cells)))]) for m in range(nmod)}
    D = max(vmax[k] - vmin[k] for k in vmax)
    top_seat = 3 + int((D - 1) // 2) + 1
    ROOF = top_seat + 5
    bnd = boundary(cells)
    for (x, z), (u, v, li) in UV.items():
        uu = u - u0
        m = min(nmod - 1, int(uu // MOD))
        f = floors[m]
        k = int(uu)
        t = v - vmin[k]
        ti = int(t)
        dmax = vmax[k] - vmin[k]
        lx, lz, _ = P.LAP[li]
        away = axis_facing(x + 0.5 - lx, z + 0.5 - lz)
        ui = int(uu % MOD)
        aisle = ui in (0, 1) and 0 < uu < u1 - u0 - 1
        end = uu < 1 or uu > u1 - u0 - 1
        back = dmax - t < 1
        g = P.gy(x, z)
        for y in range(g + 1, f):
            out.set(x, y, z, FLOOR, 1)
        out.set(x, f, z, FLOOR, 1)
        if ti == 0:
            seat_y = f + 3
        else:
            kk = (ti - 1) // 2
            seat_y = f + 3 + kk + ((ti - 1) % 2)
        for y in range(f + 1, f + ROOF + 1):
            out.set(x, y, z, "air", 1)
        if back:
            for r in range(1, ROOF + 1):
                y = f + r
                if r == 1:
                    blk, p = DARK, 2
                elif r == ROOF - 1:
                    blk, p = ACCENT_DARK, 3  # the step from the white wall to the red roof edge
                elif r % 5 == 3 and r < ROOF - 2 and ui % 4:
                    blk, p = GLASS, 2  # the concourse levels' window bands
                else:
                    blk, p = mass(x, y, z), 1
                    if r == 2 and grime(x, y, z):
                        blk, p = "light_gray_concrete", 3
                out.set(x, y, z, mass(x, y, z), 1)
                out.set(x, y, z, blk, p)
        elif end:
            for r in range(1, seat_y - f + 2):
                out.set(x, f + r, z, mass(x, f + r, z), 1)
            out.set(x, seat_y + 1, z, DARK, 2)  # the cap follows the rake
            if (x + z) % 3 == 0 and seat_y - f > 5:
                out.set(x, f + 2, z, GLASS, 2)
        elif ti == 0:
            out.set(x, f + 1, z, mass(x, f + 1, z), 1)
            out.set(x, f + 2, z, GLASS, 2)  # boxes under the front row
            out.set(x, f + 3, z, DARK, 2)
            out.set(x, f + 4, z, "white_stained_glass_pane", 3)
        else:
            frac = t / max(1, dmax)
            tread = seat_y if (ti - 1) % 2 == 0 else seat_y - 1
            out.set(x, tread, z, TREAD, 1)
            if (ti - 1) % 2 == 1:
                out.set(x, seat_y, z, seat_block(x, z, frac, away), 2)
            if aisle:
                out.set(x, tread, z, ACCENT, 3)
                if (ti - 1) % 2 == 1:
                    out.set(x, seat_y, z, f"red_nether_brick_stairs[facing={away},half=bottom]", 3)
            # the concourse under the rake: columns on a 10 m grid, lights between
            if ui % 10 == 5 and ti % 8 == 4:
                for y in range(f + 1, tread):
                    out.set(x, y, z, "white_concrete", 1)
            elif ui % 10 == 0 and ti % 8 == 0 and tread - f > 3:
                out.set(x, tread - 1, z, LIGHT, 3)
        # the roof: white over everything, a dark line under its front edge, lights beneath
        out.set(x, f + ROOF, z, roof_tex(x, z, "white"), 1)
        if stain(x, z):
            out.set(x, f + ROOF, z, "light_gray_concrete", 3)
        if dmax - t < P.B(4):  # the red band along the back of the roof (the photographs)
            out.set(x, f + ROOF, z, "red_terracotta" if noise(x, z, 6, 5) < 0.25 else ACCENT, 3)
        elif dmax - t < P.B(5):
            out.set(x, f + ROOF, z, ACCENT_DARK if noise(x, z, 3, 8) < 0.5 else "light_gray_concrete", 3)
        if t < 1.5:
            out.set(x, f + ROOF - 1, z, DARK, 2)
        if (x, z) in bnd:
            out.set(x, f + ROOF + 1, z, "smooth_quartz_slab[type=bottom]", 2)
        if ui % 10 == 5 and abs(t - dmax / 2) < 0.5:
            out.set(x, f + ROOF - 1, z, LIGHT, 3)
        # the roof's masts: at the back, every 20 m, up through the roof and a little over it
        if back and ui == MOD // 2:
            for r in range(ROOF + 1, ROOF + 4):
                out.set(x, f + r, z, "white_concrete", 1)
            out.set(x, f + ROOF + 4, z, ACCENT, 3)
    out.floor = min(floors.values())
    out.H = ROOF + 4
    return out


STAND_DEPTH = 16  # metres of seating in an open stand (8 rows)
BAY = 40  # lap points (0.5 m apart) per bay: 20 m


def build_stand(b):
    """A lettered stand: open terraces in its plot along the lap, 16 m deep from the
    plot's edge nearest the lap, one bay per 20 m of lap, each bay at its own ground;
    seats graded dark to light, red aisles between bays, a white front wall with a
    dark cap, a white back parapet with lanterns; the bank under it in the mass block,
    the hill above cut back."""
    out = Out()
    info = {}
    for c in b.cells:
        if P.keepout(*c):
            continue
        n = P.NEAR_LAP.nearest(*c, 10)
        if not n:
            continue
        info[c] = (n[1], n[2])
    if not info:
        return None
    e0 = {}
    for c, (e, k) in info.items():
        bay = k // BAY
        e0[bay] = min(e0.get(bay, 1e9), e)
    D = P.B(STAND_DEPTH)
    cells = {}
    for c, (e, k) in info.items():
        bay = k // BAY
        t = e - e0[bay]
        if t <= D:
            cells[c] = (t, k, bay)
    from collections import Counter
    per_bay = Counter(v[2] for v in cells.values())
    full = BAY / 2 * D  # a whole bay: 20 blocks of lap (points are half a block apart) by the depth
    cells = {c: v for c, v in cells.items() if per_bay[v[2]] >= 0.45 * full}
    if len(cells) < 20:
        return None
    floors = {}
    for c, (t, k, bay) in cells.items():
        if t < 2:
            floors.setdefault(bay, []).append(P.gy(*c))
    floors = {bay: median(v) for bay, v in floors.items()}
    cs = set(cells)
    for (x, z), (t, k, bay) in cells.items():
        f = floors.get(bay)
        if f is None:
            continue
        ti = int(t)
        lx, lz, _ = P.LAP[k]
        away = axis_facing(x + 0.5 - lx, z + 0.5 - lz)
        aisle = any((x + dx, z + dz) in cells and cells[x + dx, z + dz][2] != bay for dx, dz in N4)
        side = any((x + dx, z + dz) not in cs for dx, dz in N4) and 0 < ti < D
        g = P.gy(x, z)
        if ti == 0:
            top = f + 2
        else:
            kk = (ti - 1) // 2
            top = f + 2 + kk + ((ti - 1) % 2)
        if ti >= D:
            top = f + 2 + (D - 1) // 2 + 1
        # the bank under it, the hill above it cut back
        for y in range(min(g, f) + 1, top):
            out.set(x, y, z, mass(x, y, z), 1)
        for y in range(top + 1, max(g, top) + 5):
            out.set(x, y, z, "air", 1)
        if ti == 0:
            out.set(x, top, z, DARK, 2)
            out.set(x, top - 1, z, mass(x, top - 1, z), 1)
            out.set(x, top + 1, z, "white_stained_glass_pane", 3)
        elif ti >= D:
            out.set(x, top, z, mass(x, top, z), 1)
            out.set(x, top + 1, z, mass(x, top + 1, z), 1)
            out.set(x, top + 2, z, DARK, 2)
            if (x + z) % 8 == 0:
                out.set(x, top + 3, z, "lantern[hanging=false]", 3)
            for y in range(top + 3 if (x + z) % 8 else top + 4, max(g, top) + 5):
                out.set(x, y, z, "air", 1)
        else:
            frac = ti / D
            if (ti - 1) % 2 == 0:
                out.set(x, top, z, TREAD, 1)
            else:
                out.set(x, top - 1, z, TREAD, 1)
                out.set(x, top, z, seat_block(x, z, frac, away), 2)
            if aisle:
                out.set(x, top if (ti - 1) % 2 == 0 else top - 1, z, ACCENT, 3)
                if (ti - 1) % 2 == 1:
                    out.set(x, top, z, f"red_nether_brick_stairs[facing={away},half=bottom]", 3)
            if side and not aisle:
                out.set(x, top + 1, z, DARK, 2)  # the cap down an open side follows the rake
            if (ti % 2) and noise(x, z, 3, 13) > 0.86:
                out.set(x, top - 1, z, "light_gray_concrete", 3)
    out.floor = min(floors.values()) if floors else None
    out.H = 3 + D // 2
    return out


# -- the Torre VIP: the focal drum -------------------------------------------------

def build_torre(b):
    """Five floors in a drum 47 m across: the lobby set back behind dark glass, four
    floors of dark glass between white slabs that flare out a little floor by floor
    (zOnex's tower grows thicker as it rises), each slab a balcony with a white glass
    rail; a red glowing core seen through the glass at night; the roof white at the
    centre grading to a dark rim, four plant units on the axes and a stair house over
    the core. Radially symmetric: one sector turned sixteen times."""
    cells = {c for c in b.cells if not P.keepout(*c)}
    out = Out()
    cx = sum(c[0] + 0.5 for c in b.cells) / len(b.cells)
    cz = sum(c[1] + 0.5 for c in b.cells) / len(b.cells)
    R = max(math.hypot(c[0] + 0.5 - cx, c[1] + 0.5 - cz) for c in b.cells) + 0.5
    f = median([P.gy(*c) for c in cells])
    SLABS = [(5, R - 2.0), (9, R - 1.5), (13, R - 1.0), (17, R - 0.5), (21, R)]
    LOBBY = R - 4.0
    reach = int(R) + 3
    for x in range(int(cx) - reach, int(cx) + reach + 1):
        for z in range(int(cz) - reach, int(cz) + reach + 1):
            if P.keepout(x, z) or not P.in_box(x, z):
                continue
            dx, dz = x + 0.5 - cx, z + 0.5 - cz
            d = math.hypot(dx, dz)
            ang = math.degrees(math.atan2(dz, dx)) % 360
            sector = (ang + 11.25) % 22.5 < 1.6  # mullion lines, 16 of them
            axis = min(abs(dx), abs(dz)) < 1.6  # the four ways in
            g = P.gy(x, z)
            if d > R + 2.5:
                continue
            if d > R:
                # the plinth terrace round the drum, graded to scar's ground
                if abs(g - f) <= 1:
                    out.set(x, f, z, "smooth_stone" if d > R + 1.5 else FLOOR, 2)
                    for y in range(f + 1, f + 4):
                        out.set(x, y, z, "air", 1)
                continue
            for y in range(g + 1, f):
                out.set(x, y, z, FLOOR, 1)
            out.set(x, f, z, FLOOR, 1)
            if d <= LOBBY and noise(x, z, 4, 3) > 0.7:
                out.set(x, f, z, "polished_diorite", 3)
            prev_r = LOBBY
            prev_s = 0.0
            base = 0
            for (sy, sr) in SLABS:
                # the storey below this slab: glass ring at the previous radius, air inside
                for r in range(base + 1, sy):
                    y = f + r
                    if d <= 3.0:
                        on_axis = min(abs(dx), abs(dz)) < 1.0 and d > 2.0
                        out.set(x, y, z, "white_concrete", 1)
                        if on_axis:
                            out.set(x, y, z, CORE_GLASS, 3)
                        elif d <= 1.5:
                            out.set(x, y, z, GLOW, 3)
                    elif prev_r - 1 < d <= prev_r:
                        if base == 0 and axis:
                            out.set(x, y, z, "air" if r <= 3 else ACCENT, 3 if r > 3 else 1)
                        else:
                            out.set(x, y, z, "white_concrete" if sector else GLASS, 1 if sector else 2)
                    elif d <= prev_r:
                        out.set(x, y, z, "air", 1)
                    elif base > 0 and r == base + 1 and prev_s - 1 < d <= prev_s:
                        out.set(x, y, z, "white_stained_glass_pane", 3)  # the balcony rail
                    else:
                        out.set(x, y, z, "air", 1)
                # the slab
                y = f + sy
                if d <= sr:
                    if sy == 21:
                        # the roof: white centre to a dark rim (a gradient ring by ring)
                        rim = sr - d
                        blk = ("polished_deepslate" if rim < 1 else "gray_concrete" if rim < 2 else
                               "light_gray_concrete" if rim < 3 else
                               ("smooth_stone" if noise(x, z, 4, 9) < 0.5 else "light_gray_concrete") if rim < 4.5 else
                               roof_tex(x, z, "white"))
                        out.set(x, y, z, "white_concrete", 1)
                        out.set(x, y, z, blk, 2)
                        if rim < 1:
                            out.set(x, y + 1, z, DARK, 2)
                    else:
                        out.set(x, y, z, "smooth_quartz" if d > sr - 1 else "white_concrete", 1)
                        if prev_r - 3 < d <= prev_r - 2 and sector:
                            out.set(x, y - 0, z, LIGHT, 3)  # lights set in the ceiling, under the mullions
                prev_r = sr - 1.5
                prev_s = sr
                base = sy
            # over the core: the stair house, white with a dark glass band
            if d <= 4.5:
                for r in range(22, 25):
                    if d > 3.5:
                        out.set(x, f + r, z, GLASS if r == 23 and not sector else "white_concrete", 2)
                    else:
                        out.set(x, f + r, z, "air", 1)
                out.set(x, f + 25, z, DARK if d > 3.5 else "white_concrete", 2)
    # four plant units on the axes (symmetric)
    for ax, az in ((10, 0), (-10, 0), (0, 10), (0, -10)):
        x, z = math.floor(cx + ax), math.floor(cz + az)
        out.set(x, f + 22, z, "light_gray_concrete", 3)
        out.set(x, f + 23, z, "iron_trapdoor[facing=north,half=bottom,open=false]", 3)
    out.floor, out.H = f, 25
    return out


# -- the kart track (inside the box) -----------------------------------------------

def build_kart(b):
    """The Kartodromo's track where it lies inside the box: 8 m of asphalt at scar's
    ground, smoothed along the line, red-and-white kerbs at the corners, a white line
    on the straights' edges, the grass cleared off it."""
    out = Out()
    pts = P.KART
    ys = {}
    for k, (x, z, _) in enumerate(pts):
        if P.in_box(math.floor(x), math.floor(z)):
            ys[k] = P.gy(math.floor(x), math.floor(z))
    sm = {}
    for k in ys:
        w = [ys[j] for j in range(k - 8, k + 9) if j in ys]
        sm[k] = median(w)

    def bend(k):
        if k - 10 < 0 or k + 10 >= len(pts):
            return 0
        a = (pts[k][0] - pts[k - 10][0], pts[k][1] - pts[k - 10][1])
        c = (pts[k + 10][0] - pts[k][0], pts[k + 10][1] - pts[k][1])
        la, lc = math.hypot(*a), math.hypot(*c)
        if la < 1 or lc < 1:
            return 0
        return math.acos(max(-1, min(1, (a[0] * c[0] + a[1] * c[1]) / la / lc)))
    for (x, z) in b.cells:
        if P.keepout(x, z):
            continue
        n = P.NEAR_KART.nearest(x, z, 2)
        if not n or n[2] not in sm:
            continue
        e, k = n[1], n[2]
        y = sm[k]
        g = P.gy(x, z)
        if e > 1.2:
            continue
        if e <= 0:
            out.set(x, y, z, ASPHALT, 1)
            if e > -1 and bend(k) < 0.2:
                out.set(x, y, z, "white_concrete", 2)
        else:
            if bend(k) >= 0.2:
                out.set(x, y, z, "red_concrete" if (k // 4) % 2 else "white_concrete", 3)
            else:
                continue
        for yy in range(g + 1, y):
            out.set(x, yy, z, "dirt", 1)
        for yy in range(y + 1, max(g, y) + 4):
            out.set(x, yy, z, "air", 1)
    out.floor, out.H = None, 1
    return out


# -- solar rows and the mast -------------------------------------------------------

def build_solar(b):
    """Rows of panels tilted to the south: a low edge on the ground side, the high edge
    a block up on posts; 7 m from row to row, a gap every 24 m."""
    out = Out()
    for (x, z) in b.cells:
        if P.keepout(x, z):
            continue
        gx = P.ground(x, z)
        if gx[2] or gx[1] == "water":
            continue
        zr = z % P.B(7)
        if zr not in (0, 1) or x % P.B(24) in (0, 1):
            continue
        g = gx[0]
        if abs(P.gy(x, z - 1) - g) > 1 or abs(P.gy(x, z + 1) - g) > 1:
            continue
        if zr == 0:  # the south (low) edge
            out.set(x, g + 1, z, "daylight_detector", 2)
        else:
            out.set(x, g + 1, z, "iron_bars" if x % 4 == 0 else "air", 1)
            out.set(x, g + 2, z, "daylight_detector", 2)
    out.floor, out.H = None, 2
    return out


def build_mast(b):
    """The 20 m lattice mast: iron corners with a ring every 4 m, a red top band."""
    (x0, z0), = b.cells
    out = Out()
    g = P.gy(x0, z0)
    H = P.B(20)
    for dx in (-1, 0, 1):
        for dz in (-1, 0, 1):
            out.set(x0 + dx, g, z0 + dz, FLOOR, 1)
            for r in range(1, H + 1):
                corner = dx and dz
                ring = r % 4 == 0
                if corner or ring:
                    out.set(x0 + dx, g + r, z0 + dz, "iron_bars", 1)
                else:
                    out.set(x0 + dx, g + r, z0 + dz, "air", 1)
            out.set(x0 + dx, g + H, z0 + dz, ACCENT, 3)
    out.set(x0, g + H + 1, z0, "lightning_rod", 3)
    out.floor, out.H = g, H
    return out


BUILDERS = {"pits": build_pits, "mainstand": build_mainstand, "stand": build_stand, "torre": build_torre,
            "five": lambda b: build_box(b, "pavilion"), "shed": build_box, "kart": build_kart,
            "solar": build_solar, "mast": build_mast}


def build(b):
    return BUILDERS[b.kind](b)
