"""Red Bull Ring buildings: blocks for every building (grian; machinery after keralis's Spa kit).

Each generator returns an Out: `blocks` {(x, y, z): block} in world coordinates from the
floor up (air inside), `soft` {(x, y, z): block} for what reaches past the footprint
(overhang rings, shutters, flower boxes, balconies: never over another building),
`cols` {(x, z): (floor y, foundation block)}, `ground_set` {(x, z): block} replacing the
top ground block (paths, aprons), `on_ground` {(x, z): [blocks]} stacked on the ground,
`anchored` [(x, z, [(dx, dy, dz, block)])] set from the ground at (x, z) (trees), and
`over` {(x, z): least y} where a roof may reach over the pit lane.

Alpine kit (grian-massing, -detail, -palette): stone plinth, white render, a dark oak beam
at the upper floor line, spruce boarding above with dark oak corner posts, windows one in
three with spruce shutters, flower boxes under the upper windows, a gable balcony on
braces toward the sun, a shallow gable roof (half a block a step) in grey slate or red
tile with a two-block dark oak overhang ring. Barns: stone and render below, boarded
above on posts, a wide door. Circuit kit: white piers and glass bands, navy accents.
"""
import heapq
import math
import random

from . import plan as P

DIRS = {(0, -1): "north", (0, 1): "south", (1, 0): "east", (-1, 0): "west"}
OPP = {"north": "south", "south": "north", "east": "west", "west": "east"}
N4 = list(DIRS)
ROAD = [c for _, cs in P.ROADS for c in cs[::2]]
SUN = (0.45, 0.48)  # light from the south-east (x east, z south)


def cardinal(vx, vz):
    if abs(vx) >= abs(vz):
        return "east" if vx > 0 else "west"
    return "south" if vz > 0 else "north"


SEAL = True  # rage-red_bull_ring: close the corner gaps of walls on a slant (riding-clearance pass)


def boundary(cells, seal=False):
    """Edge cells and their outward normals. seal: also the inside cell of every corner
    gap, where a wall on a slant (or an inner corner) touches the outside only at a corner,
    so the wall is a closed line of blocks with no slit to see or ride through
    (rage-red_bull_ring, finishing pass)."""
    out = {}
    for x, z in cells:
        nx = nz = 0
        for dx, dz in N4:
            if (x + dx, z + dz) not in cells:
                nx += dx
                nz += dz
        if any((x + dx, z + dz) not in cells for dx, dz in N4):
            out[x, z] = (nx, nz)
    if seal and SEAL:
        for x, z in cells:
            if (x, z) in out:
                continue
            diag = [(dx, dz) for dx in (-1, 1) for dz in (-1, 1) if (x + dx, z + dz) not in cells]
            if diag:
                out[x, z] = (sum(d[0] for d in diag), sum(d[1] for d in diag))
    return out


def corners(cells, bnd):
    out = set()
    for (x, z) in bnd:
        outs = [(dx, dz) for dx, dz in N4 if (x + dx, z + dz) not in cells]
        if any(a[0] * b[0] + a[1] * b[1] == 0 for a in outs for b in outs if a != b):
            out.add((x, z))
    return out


def distance_from(cells, sources):
    dist = {c: 0.0 for c in sources}
    heap = [(0.0, c) for c in sources]
    steps = [(dx, dz, math.hypot(dx, dz)) for dx in (-1, 0, 1) for dz in (-1, 0, 1) if dx or dz]
    while heap:
        d, (x, z) = heapq.heappop(heap)
        if d > dist.get((x, z), 1e9):
            continue
        for dx, dz, w in steps:
            c = (x + dx, z + dz)
            if c in cells and d + w < dist.get(c, 1e9):
                dist[c] = d + w
                heapq.heappush(heap, (d + w, c))
    return dist


def median(vals):
    s = sorted(vals)
    return s[len(s) // 2]


def dilate(cells, n):
    out = set(cells)
    for _ in range(n):
        out |= {(x + dx, z + dz) for x, z in out for dx in (-1, 0, 1) for dz in (-1, 0, 1)}
    return out


def segment_floors(b, length, pick=median, cells=None):
    cells = cells or b.cells
    segs = {}
    for c in cells:
        segs.setdefault(math.floor(b.uv(*c)[0] / length), []).append(c)
    floors = {}
    for cs in segs.values():
        y = pick([P.ground_y(*c) for c in cs])
        for c in cs:
            floors[c] = y
    return floors


class Out:
    def __init__(self):
        self.blocks = {}
        self.soft = {}
        self.cols = {}
        self.ground_set = {}
        self.on_ground = {}
        self.anchored = []
        self.over = {}

    def set(self, x, y, z, block):
        self.blocks[x, y, z] = block

    def soft_set(self, x, y, z, block):
        if (x, y, z) not in self.blocks:
            self.soft[x, y, z] = block

    def col(self, x, z, floor, found):
        self.cols[x, z] = (floor, found)


def smooth_noise(x, z, s, seed):
    """Low-frequency value noise in [0, 1] (for texture patches, never checkerboards)."""
    def h(i, j):
        n = (i * 73856093 ^ j * 19349663 ^ seed * 83492791) & 0xFFFFFFFF
        n = (n ^ (n >> 13)) * 1274126177 & 0xFFFFFFFF
        return (n & 0xFFFF) / 65535
    fx, fz = x / s, z / s
    i, j = math.floor(fx), math.floor(fz)
    tx, tz = fx - i, fz - j
    tx, tz = tx * tx * (3 - 2 * tx), tz * tz * (3 - 2 * tz)
    a = h(i, j) + (h(i + 1, j) - h(i, j)) * tx
    b = h(i, j + 1) + (h(i + 1, j + 1) - h(i, j + 1)) * tx
    return a + (b - a) * tz


# -- roofs (grian-massing: a heightfield over the footprint grown by the overhang) ----------

ROOFS = {"slate": ("deepslate_tile_stairs", "deepslate_tiles", "deepslate_tile_slab"),
         "tile": ("brick_stairs", "bricks", "brick_slab"),
         "dark": ("polished_blackstone_brick_stairs", "polished_blackstone_bricks", "polished_blackstone_brick_slab")}
RING = ("dark_oak_stairs", "dark_oak_planks", "dark_oak_slab")


# rage-red_bull_ring (riding-clearance pass): the overhang ring stops short of a road or path
# where it would hang less than EAVE_AIR over it (buildings on a slope, the uphill side)
EAVE_AIR = 5
WAY_GROUND = {"gray_concrete", "black_concrete", "light_gray_concrete", "smooth_stone", "polished_andesite",
              "stone_bricks", "dirt_path", "gravel", "packed_mud", "mud_bricks"}


def roof(out, b, cells, wtop, mat, ov=2, hipped=False, gentle=True, ring=RING):
    """Gable (along the long axis) or hip roof over `cells` grown by `ov`, eave at wtop.
    gentle: half a block a step (the Alpine pitch); else a stair a step. The grown ring is
    the overhang, in its own block. Returns ({cell: roof y}, {cell: steps from the eave})."""
    grown = dilate(cells, ov)
    if hipped:
        gb = boundary(grown)
        d = {c: math.floor(v + 0.01) for c, v in distance_from(grown, set(gb)).items()}
    else:
        rows = {}
        for c in grown:
            u, v = b.uv(*c)
            rows.setdefault(round(u), []).append(v)
        d = {}
        for c in grown:
            u, v = b.uv(*c)
            vs = rows[round(u)]
            d[c] = max(0, math.floor(min(v - min(vs), max(vs) - v) + 0.01))
    tops = {}
    for (x, z), k in d.items():
        if (x, z) not in cells and EAVE_AIR and (P.ground_block(x, z) in WAY_GROUND or (x, z) in out.ground_set):
            y = wtop + ((k + 1 - 1) // 2 if gentle else k)
            if y - P.ground_y(x, z) - 1 < EAVE_AIR:
                continue  # no eave low over a road or path: a rider passes beside the house
        stair, full, slab = ring if (x, z) not in cells else mat
        if gentle:
            hh = k + 1
            y = wtop + (hh - 1) // 2
            out_set = out.set if (x, z) in cells else out.soft_set
            out_set(x, y, z, f"{slab}[type=bottom]" if hh % 2 == 1 else full)
            if (x, z) not in cells and hh % 2 == 0 and k == ov - 1:
                pass
            tops[x, z] = y
            continue
        y = wtop + k
        higher = [(dx, dz) for dx, dz in N4 if d.get((x + dx, z + dz), -1) > k]
        out_set = out.set if (x, z) in cells else out.soft_set
        if higher:
            fx, fz = max(higher, key=lambda v: d[(x + v[0], z + v[1])])
            out_set(x, y, z, f"{stair}[facing={DIRS[(fx, fz)]},half=bottom]")
        else:
            out_set(x, y, z, full)
        tops[x, z] = y
    return tops, d


# -- the Alpine house --------------------------------------------------------------------------

PLINTH = ("cobblestone", "stone_bricks", "mossy_cobblestone")
RENDER = "white_concrete"
BOARDS = "spruce_planks"
BEAM = "dark_oak_planks"
POST = "dark_oak_log[axis=y]"
FLOWERS = ("poppy", "dandelion", "azure_bluet", "oxeye_daisy", "cornflower", "red_tulip", "allium")


def _door_cell(b, cells, bnd, cor):
    rp, _ = P.nearest(ROAD, *b.centre) if ROAD else (None, 0)
    cand = [c for c in bnd if c not in cor and sum(1 for dx, dz in N4 if (c[0] + dx, c[1] + dz) not in cells) == 1]
    if not cand:
        return None
    if rp:
        return min(cand, key=lambda c: (c[0] - rp[0]) ** 2 + (c[1] - rp[1]) ** 2)
    return cand[0]


def _out_dir(cells, c):
    outs = [(dx, dz) for dx, dz in N4 if (c[0] + dx, c[1] + dz) not in cells]
    return outs[0] if len(outs) == 1 else None


def house(b, rng, storeys=2, storey=4, roof_mat=None, timber_top=True, render=RENDER, hipped=None,
          gentle=True, ov=2, balcony=True, chimney=True, garden=True, tall_windows=False):
    out = Out()
    cells = b.cells
    bnd = boundary(cells, seal=True)
    cor = corners(cells, bnd)
    floors = segment_floors(b, 22) if len(cells) > 400 else {c: median([P.ground_y(*c) for c in cells])
                                                             for c in cells}
    roof_mat = roof_mat or ROOFS[rng.choice(["slate", "slate", "tile", "tile", "slate", "dark"])]
    if hipped is None:
        hipped = b.aspect < 1.25
    h = storeys * storey
    seed = b.id & 0xFFFF
    door = _door_cell(b, cells, bnd, cor)
    upper0 = (storeys - 1) * storey + 1 if (timber_top and storeys >= 2) else 99  # the beam course
    windows = {}
    for (x, z) in cells:
        y0 = floors[x, z]
        edge = (x, z) in bnd
        out.col(x, z, y0, "stone_bricks" if edge else "stone")
        out.set(x, y0, z, "spruce_planks" if not edge else PLINTH[0])
        if not edge:
            for k in range(1, h + 1):
                line = k % storey == 0 and k < h
                out.set(x, y0 + k, z, "spruce_planks" if line else "air")
            continue
        nx, nz = bnd[x, z]
        u, v = b.uv(x, z)
        along_u = abs(nx * b.axis[1] - nz * b.axis[0]) > abs(nx * b.axis[0] + nz * b.axis[1])
        t = round(u) if along_u else round(v)
        for k in range(1, h + 1):
            s_k = (k - 1) % storey
            if k == 1:
                blk = PLINTH[0] if smooth_noise(x, z, 4, seed) < 0.55 else (
                    PLINTH[2] if smooth_noise(x, z, 3, seed + 1) < 0.3 else PLINTH[1])
            elif k == upper0:
                blk = BEAM  # the floor beam under the timber storey
            elif (x, z) in cor:
                blk = POST if k > upper0 else render
            elif k > upper0:
                blk = BOARDS
            else:
                blk = render
            win = t % 3 == 1 and (x, z) not in cor and k > 1
            rows = (1, 2) if storey >= 4 or tall_windows else (1,)
            if win and s_k in rows and k != upper0 and k < h:
                blk = "glass_pane"
                windows[(x, z, k)] = (nx, nz)
            out.set(x, y0 + k, z, blk)
        if (x, z) == door:
            facing = cardinal(-nx, -nz)
            out.set(x, y0 + 1, z, f"spruce_door[facing={facing},half=lower,hinge=left,open=false]")
            out.set(x, y0 + 2, z, f"spruce_door[facing={facing},half=upper,hinge=left,open=false]")
            for k in (1, 2):
                windows.pop((x, z, k), None)
            d = _out_dir(cells, (x, z))
            if d:
                ox, oz = d
                out.soft_set(x + ox, y0 + 3, z + oz, "dark_oak_slab[type=top]")  # a door hood
                for s in range(1, 5):  # the path from the door
                    jitter = rng.choice([0, 0, 0, 1, -1]) if s > 2 else 0
                    px, pz = x + ox * s + (oz and jitter), z + oz * s + (ox and jitter)
                    out.ground_set[px, pz] = rng.choice(["dirt_path", "dirt_path", "gravel", "coarse_dirt"])
    # shutters and flower boxes on axis-aligned walls (grian-detail: one treatment per panel)
    for (x, z, k), (nx, nz) in windows.items():
        if (nx == 0) == (nz == 0):
            continue
        ox, oz = (1 if nx > 0 else -1 if nx < 0 else 0), (1 if nz > 0 else -1 if nz < 0 else 0)
        y = floors[x, z] + k
        sx, sz = -oz, ox
        face = cardinal(ox, oz)
        for s in (-1, 1):
            wx, wz = x + sx * s, z + sz * s
            if (wx, wz) in bnd and (wx, wz, k) not in windows:
                out.soft_set(wx + ox, y, wz + oz, f"spruce_trapdoor[facing={face},half=bottom,open=true]")
        if k > upper0 and (x, z, k - 1) not in windows and (x + ox, z + oz) not in cells:
            out.soft_set(x + ox, y - 1, z + oz, "flowering_azalea_leaves[persistent=true]"
                         if smooth_noise(x, z, 5, seed + 2) < 0.6 else "azalea_leaves[persistent=true]")
    inner = [c for c in cells if c not in bnd]
    if inner:
        c = inner[len(inner) // 2]
        for s in range(storeys - 1):
            out.set(c[0], floors[c] + (s + 1) * storey, c[1], "glowstone")
    wtop = max(floors.values()) + h + 1
    for (x, z) in cells:
        edge = (x, z) in bnd
        for y in range(floors[x, z] + h + 1, wtop):
            out.set(x, y, z, (BOARDS if upper0 < 99 else render) if edge else "air")
    tops, d = roof(out, b, cells, wtop, roof_mat, ov=ov, hipped=hipped, gentle=gentle)
    for (x, z) in cells:
        y = tops[x, z]
        for yy in range(wtop, y):
            out.set(x, yy, z, (BOARDS if upper0 < 99 else render) if (x, z) in bnd else "air")
    # the gable balcony toward the sun, under the overhang, on braces
    if balcony and storeys >= 2 and not hipped and len(cells) >= 50:
        _balcony(out, b, cells, bnd, floors, (storeys - 1) * storey, rng)  # floor of the upper storey
    if chimney and inner and len(cells) >= 50:
        far = max(inner, key=lambda c: abs(b.uv(*c)[0]) - abs(b.uv(*c)[1]) * 0.5)
        cx, cz = far
        top = tops[cx, cz]
        for yy in range(wtop, top + 3):
            out.set(cx, yy, cz, "stone_bricks")
        out.set(cx, top + 3, cz, "stone_brick_wall")
    if garden:
        _garden(out, b, cells, bnd, floors, door, rng)
    return out


def _balcony(out, b, cells, bnd, floors, k_floor, rng):
    ax, az = b.axis
    ends = {}
    for c, (nx, nz) in bnd.items():
        if (nx == 0) == (nz == 0):
            continue
        along = nx * ax + nz * az
        if abs(along) > 0.9:
            ends.setdefault(1 if along > 0 else -1, []).append((c, (nx, nz)))
    if not ends:
        return
    side = max(ends, key=lambda s: ax * s * SUN[0] + az * s * SUN[1])
    run = ends[side]
    if len(run) < 4:
        return
    for k, ((x, z), (nx, nz)) in enumerate(sorted(run)):
        ox, oz = (1 if nx > 0 else -1 if nx < 0 else 0), (1 if nz > 0 else -1 if nz < 0 else 0)
        y = floors[x, z] + k_floor
        px, pz = x + ox, z + oz
        if (px, pz) in cells:
            continue
        out.soft_set(px, y, pz, "spruce_slab[type=top]")
        out.soft_set(px, y + 1, pz, "flowering_azalea_leaves[persistent=true]" if k % 3 == 1 else "spruce_fence")
        if k % 3 == 0:
            out.soft_set(px, y - 1, pz, f"dark_oak_stairs[facing={cardinal(-ox, -oz)},half=top]")
    # a door onto it from the upper floor
    mid = sorted(run)[len(run) // 2]
    (x, z), (nx, nz) = mid
    y = floors[x, z] + k_floor
    facing = cardinal(-nx, -nz)
    out.set(x, y + 1, z, f"spruce_door[facing={facing},half=lower,hinge=left,open=false]")
    out.set(x, y + 2, z, f"spruce_door[facing={facing},half=upper,hinge=left,open=false]")


def _garden(out, b, cells, bnd, floors, door, rng):
    """grian-surroundings: a flower patch by the door, a woodpile under the eaves, and
    now and then a small fruit tree in the yard."""
    near = dilate(cells, 3) - dilate(cells, 1)
    yard = sorted(c for c in near if P.ground_block(*c) == "grass_block")
    if not yard:
        return
    if door:
        patch = sorted(yard, key=lambda c: (c[0] - door[0]) ** 2 + (c[1] - door[1]) ** 2)[2:7]
        for c in patch:
            if rng.random() < 0.7:
                out.on_ground[c] = [rng.choice(FLOWERS)]
    walls = [(c, n) for c, n in bnd.items() if (n[0] == 0) != (n[1] == 0) and c != door]
    if walls and rng.random() < 0.5:
        (x, z), (nx, nz) = rng.choice(walls)
        ox, oz = (1 if nx > 0 else -1 if nx < 0 else 0), (1 if nz > 0 else -1 if nz < 0 else 0)
        sx, sz = -oz, ox
        axis = "x" if ox else "z"
        for s in range(-1, 2):
            c = (x + ox + sx * s, z + oz + sz * s)
            if c not in cells:
                out.on_ground[c] = [f"spruce_log[axis={axis}]"] * (2 if s else 2)
    if len(cells) > 60 and rng.random() < 0.35:
        far = [c for c in dilate(cells, 7) - dilate(cells, 4) if P.ground_block(*c) == "grass_block"]
        if far:
            tx, tz = rng.choice(sorted(far))
            out.anchored.append((tx, tz, fruit_tree(rng)))


def fruit_tree(rng):
    """A small orchard tree (grian-surroundings: branches first, fences up and out,
    leaves on the tips, outer leaves touching only diagonally, a second leaf mixed in)."""
    parts = []
    h = rng.choice([3, 4])
    for y in range(1, h + 1):
        parts.append((0, y, 0, "oak_wood"))
    tips = []
    for dx, dz in rng.sample([(1, 0), (-1, 0), (0, 1), (0, -1)], 3):
        y = h - rng.choice([0, 1])
        parts.append((dx, y, dz, "oak_fence"))
        parts.append((dx * 2, y + 1, dz * 2, "oak_fence"))
        tips.append((dx * 2, y + 1, dz * 2))
    tips.append((0, h + 1, 0))
    leaves = set()
    for tx, ty, tz in tips:
        for dx in (-1, 0, 1):
            for dz in (-1, 0, 1):
                for dy in (0, 1):
                    if abs(dx) + abs(dz) + dy <= 2:
                        leaves.add((tx + dx, ty + dy, tz + dz))
    taken = {(p[0], p[1], p[2]) for p in parts}
    for c in sorted(leaves):
        if c in taken:
            continue
        leaf = "flowering_azalea_leaves[persistent=true]" if rng.random() < 0.15 else "oak_leaves[persistent=true]"
        parts.append((c[0], c[1], c[2], leaf))
    return parts


def barn(b, rng):
    """A Styrian Stadl: stone and render below, spruce boards above on dark posts every
    four, a wide door on the long side, hay inside, the big shallow roof."""
    out = Out()
    cells = b.cells
    bnd = boundary(cells, seal=True)
    cor = corners(cells, bnd)
    floors = segment_floors(b, 24) if len(cells) > 500 else {c: median([P.ground_y(*c) for c in cells])
                                                             for c in cells}
    seed = b.id & 0xFFFF
    low, h = 4, 8
    lower = rng.choice(["render", "stone"])
    door = _door_cell(b, cells, bnd, cor)
    for (x, z) in cells:
        y0 = floors[x, z]
        edge = (x, z) in bnd
        out.col(x, z, y0, "cobblestone" if edge else "stone")
        out.set(x, y0, z, "coarse_dirt" if not edge else "cobblestone")
        if not edge:
            for k in range(1, h + 1):
                out.set(x, y0 + k, z, "spruce_planks" if k == low else "air")
            if smooth_noise(x, z, 3, seed) > 0.72:
                out.set(x, y0 + low + 1, z, "hay_block[axis=y]")
            continue
        nx, nz = bnd[x, z]
        u, v = b.uv(x, z)
        along_u = abs(nx * b.axis[1] - nz * b.axis[0]) > abs(nx * b.axis[0] + nz * b.axis[1])
        t = round(u) if along_u else round(v)
        for k in range(1, h + 1):
            if k == 1:
                blk = "cobblestone" if smooth_noise(x, z, 4, seed) < 0.6 else "mossy_cobblestone"
            elif k < low:
                blk = RENDER if lower == "render" else ("stone_bricks" if smooth_noise(x, z + k, 5, seed) < 0.7
                                                        else "cracked_stone_bricks")
                if t % 4 == 2 and k == low - 1 and (x, z) not in cor:
                    blk = "iron_bars"
            elif k == low:
                blk = BEAM
            elif (x, z) in cor or t % 4 == 0:
                blk = POST
            else:
                blk = BOARDS
            out.set(x, y0 + k, z, blk)
    if door:
        d = _out_dir(cells, door)
        if d:
            ox, oz = d
            sx, sz = -oz, ox
            y0 = floors[door]
            for s in (-1, 0, 1):
                c = (door[0] + sx * s, door[1] + sz * s)
                if c in bnd:
                    for k in range(1, low):
                        out.set(c[0], y0 + k, c[1], "air")
                    out.set(c[0], y0 + low, c[1], "dark_oak_log[axis=%s]" % ("x" if sx else "z"))
            for s in range(1, 5):
                out.ground_set[door[0] + ox * s, door[1] + oz * s] = rng.choice(["coarse_dirt", "gravel",
                                                                                 "dirt_path", "mud"])
    wtop = max(floors.values()) + h + 1
    for (x, z) in cells:
        for y in range(floors[x, z] + h + 1, wtop):
            out.set(x, y, z, BOARDS if (x, z) in bnd else "air")
    mat = ROOFS[rng.choice(["slate", "slate", "tile", "dark"])]
    tops, d = roof(out, b, cells, wtop, mat, ov=2, hipped=False, gentle=True)
    for (x, z) in cells:
        for yy in range(wtop, tops[x, z]):
            out.set(x, yy, z, BOARDS if (x, z) in bnd else "air")
    return out


def shed(b, rng):
    """Garages, huts and woodsheds: one storey, boards or render, an overhang of one."""
    out = Out()
    cells = b.cells
    bnd = boundary(cells, seal=True)
    cor = corners(cells, bnd)
    y0 = median([P.ground_y(*c) for c in cells])
    garage = b.tags.get("building") in ("garage", "garages")
    wall = RENDER if garage and rng.random() < 0.6 else BOARDS
    h = 3
    door = _door_cell(b, cells, bnd, cor)
    for (x, z) in cells:
        edge = (x, z) in bnd
        out.col(x, z, y0, "cobblestone" if edge else "stone")
        out.set(x, y0, z, "cobblestone" if edge else ("smooth_stone" if garage else "coarse_dirt"))
        for k in range(1, h + 1):
            if not edge:
                blk = "air"
            elif (x, z) in cor:
                blk = POST
            else:
                blk = wall
            out.set(x, y0 + k, z, blk)
    if door:
        for k in (1, 2):
            out.set(door[0], y0 + k, door[1], "air")
    tops, d = roof(out, b, cells, y0 + h + 1, ROOFS[rng.choice(["slate", "tile", "dark"])], ov=1,
                   hipped=False, gentle=True)
    for (x, z) in cells:
        for yy in range(y0 + h + 1, tops[x, z]):
            out.set(x, yy, z, wall if (x, z) in bnd else "air")
    return out


def chapel(b, rng):
    """A wayside chapel: white render, a steep red-tile roof, a little bell tower with a
    copper pyramid at the far gable."""
    out = house(b, rng, storeys=1, storey=6, roof_mat=ROOFS["tile"], timber_top=False, hipped=False,
                gentle=False, ov=1, balcony=False, chimney=False, garden=True, tall_windows=True)
    cells = b.cells
    inner = sorted(cells, key=lambda c: b.uv(*c)[0])
    end = inner[-1]
    y0 = median([P.ground_y(*c) for c in cells])
    top = max(y for (_, y, _) in out.blocks)
    tx, tz = end
    tower = [(tx + dx, tz + dz) for dx in (-1, 0, 1) for dz in (-1, 0, 1) if (tx + dx, tz + dz) in cells]
    for (x, z) in tower:
        for y in range(y0 + 1, top + 4):
            edge = any((x + dx, z + dz) not in tower for dx, dz in N4)
            out.set(x, y, z, RENDER if edge else "air")
        out.set(x, top + 2, z, "air")
    out.set(tx, top + 1, tz, "spruce_planks")
    out.set(tx, top + 2, tz, "bell[attachment=floor,facing=north]")
    for (x, z) in tower:
        out.set(x, top + 4, z, "oxidized_cut_copper")
    out.set(tx, top + 5, tz, "oxidized_cut_copper_slab[type=bottom]")
    return out


# -- circuit buildings ---------------------------------------------------------------------

def roof_clutter(out, cells, bnd, y, rng, n):
    inner = sorted(c for c in cells if c not in bnd and all((c[0] + dx, c[1] + dz) in cells and
                                                           (c[0] + dx, c[1] + dz) not in bnd
                                                           for dx in (-1, 0, 1) for dz in (-1, 0, 1)))
    rng.shuffle(inner)
    used = set()
    for (x, z) in inner[:n * 3]:
        if n <= 0:
            break
        if any((x + dx, z + dz) in used for dx in range(-2, 3) for dz in range(-2, 3)):
            continue
        used.add((x, z))
        n -= 1
        out.set(x, y, z, "light_gray_concrete")
        out.set(x, y + 1, z, "iron_trapdoor[facing=north,half=bottom,open=false]")


MODERN = [("white_concrete", "light_gray_concrete", "blue_stained_glass"),
          ("white_concrete", "gray_concrete", "light_gray_stained_glass"),
          ("light_gray_concrete", "blue_terracotta", "blue_stained_glass")]


def modern(b, rng, storeys=None, storey=4, colours=None):
    """A circuit building: piers every six, glass bands, a glazed ground floor, a flat roof
    with a parapet, roof plant; navy and silver like the Ring's own buildings."""
    out = Out()
    wall, pier, accent = colours or rng.choice(MODERN)
    cells = b.cells
    bnd = boundary(cells)
    cor = corners(cells, bnd)
    n = len(cells)
    if storeys is None:
        storeys = 1 if n < 80 else 2 if n < 1200 else 3
    floors = segment_floors(b, 24) if n > 600 else {c: median([P.ground_y(*c) for c in cells]) for c in cells}
    h = storeys * storey
    door = _door_cell(b, cells, bnd, cor)
    for (x, z) in cells:
        y0 = floors[x, z]
        edge = (x, z) in bnd
        out.col(x, z, y0, "smooth_stone" if edge else "stone")
        out.set(x, y0, z, "smooth_stone" if edge else "polished_andesite")
        if edge:
            nx, nz = bnd[x, z]
            u, v = b.uv(x, z)
            along_u = abs(nx * b.axis[1] - nz * b.axis[0]) > abs(nx * b.axis[0] + nz * b.axis[1])
            t = round(u) if along_u else round(v)
            for k in range(1, h + 1):
                s_k = (k - 1) % storey
                if (x, z) in cor or t % 6 == 0:
                    blk = pier
                elif s_k == storey - 1:
                    blk = wall
                elif k <= storey:
                    blk = "glass"
                else:
                    blk = accent if s_k == 0 else "glass"
                out.set(x, y0 + k, z, blk)
            out.set(x, y0 + h + 1, z, wall)
            if (x, z) == door:
                out.set(x, y0 + 1, z, "air")
                out.set(x, y0 + 2, z, "air")
        else:
            for k in range(1, h + 1):
                line = k % storey == 0 and k < h
                out.set(x, y0 + k, z, "smooth_stone" if line else "air")
            out.set(x, y0 + h, z, "light_gray_concrete")
            if (x * 7 + z * 13) % 31 == 0:
                for s in range(storeys):
                    out.set(x, y0 + (s + 1) * storey, z, "sea_lantern")
            out.set(x, y0 + h + 1, z, "air")
    for (x, z) in bnd:
        out.set(x, floors[x, z] + h, z, wall)
    roof_clutter(out, cells, bnd, max(floors.values()) + h + 1, rng, max(1, n // 150))
    if door and n < 2500:
        d = _out_dir(cells, door)
        if d:
            ox, oz = d
            sx, sz = -oz, ox
            x, z = door
            for k in (-1, 1):
                c = (x + ox + sx * k * 2, z + oz + sz * k * 2)
                if c not in cells:
                    out.on_ground[c] = [rng.choice(["potted_azalea_bush", "potted_flowering_azalea_bush"])]
            c = (x + ox * 4 + sx * 3, z + oz * 4 + sz * 3)
            if c not in cells:
                out.on_ground[c] = LAMP
    if b.kind == "team":
        street_life_team(b, out, cells, bnd, rng)
    return out


LAMP = ["stone_brick_wall", "stone_brick_wall", "stone_brick_wall", "lantern[hanging=false]"]


def street_life_team(b, out, cells, bnd, rng):
    fx, fz = b.front
    ax, az = b.axis
    front = [c for c, (nx, nz) in bnd.items() if nx * fx + nz * fz > 0.5]
    if not front:
        return
    us = sorted(front, key=lambda c: (c[0] - b.centre[0]) * az - (c[1] - b.centre[1]) * ax)
    for k, (x, z) in enumerate(us):
        c = (round(x + fx * 2), round(z + fz * 2))
        if c in cells:
            continue
        if k % 5 == 2:
            out.on_ground[c] = ["spruce_fence", "white_carpet"]
        elif k % 5 in (1, 3) and rng.random() < 0.7:
            out.on_ground[c] = [f"spruce_stairs[facing={OPP[cardinal(-fx, -fz)]},half=bottom]"]
    for (x, z) in (us[0], us[-1]):
        c = (round(x + fx * 4), round(z + fz * 4))
        if c not in cells:
            out.on_ground[c] = ["potted_azalea_bush"]


# -- grandstands -------------------------------------------------------------------------------

def stand(b, rng, covered=False, seat="blue_concrete"):
    """Rows two deep facing the lap: a seat course and a tread in each, stone aisles every
    fourteen, a parapet at the front, side walls following the rows.
    Bank stands (uncovered) follow the hillside: each row sits on the bank, rising at least
    one in three rows. Covered stands rise one a row under a flat roof of solar panels on
    columns, cantilevered over the front."""
    out = Out()
    cells = b.cells
    bnd = boundary(cells)
    (tx, tz), _ = P.nearest(P.LAP_CELLS, *b.centre)
    fx, fz = tx - b.centre[0], tz - b.centre[1]
    L = math.hypot(fx, fz) or 1
    fx, fz = fx / L, fz / L
    if b.aspect > 1.6:
        ax, az = b.axis
        nx, nz = -az, ax
        if nx * fx + nz * fz < 0:
            nx, nz = -nx, -nz
        fx, fz = nx, nz
    b.front = (fx, fz)
    front = {c for c, (nx, nz) in bnd.items() if (nx * fx + nz * fz) / (math.hypot(nx, nz) or 1) > 0.35}
    if not front:
        front = set(bnd)
    if b.aspect > 1.6:  # straight rows: depth measured square to the front, per slice along the stand
        proj = {c: -((c[0] - b.centre[0]) * fx + (c[1] - b.centre[1]) * fz) for c in cells}
        lo = {}
        for c in cells:
            k = round(b.uv(*c)[0])
            lo[k] = min(lo.get(k, 1e9), proj[c])
        depth = {c: proj[c] - lo[round(b.uv(*c)[0])] for c in cells}
    else:
        depth = distance_from(cells, front)
    maxd = max(depth.values()) if depth else 0
    seg_len = 16
    seg = {c: math.floor(b.uv(*c)[0] / seg_len) for c in cells}
    rows = {}
    for c in cells:
        rows.setdefault((seg[c], int(depth.get(c, 0) // 2)), []).append(c)
    level = {}
    for s in sorted({k[0] for k in rows}):
        rr = sorted(r for (ss, r) in rows if ss == s)
        prev = None
        for r in rr:
            g = median([P.ground_y(*c) for c in rows[s, r]]) + 1
            if prev is None:
                lv = g if not covered else sorted(P.ground_y(*c) for c in rows[s, r])[len(rows[s, r]) // 5] + 1
            elif covered:
                lv = prev + 1
            else:
                lv = max(prev + (1 if r % 3 == 0 else 0), min(g, prev + 2))
            level[s, r] = lv
            prev = lv
    surf = {c: level[seg[c], int(depth.get(c, 0) // 2)] for c in cells}
    roof_y = {}
    if covered:
        for s in {k[0] for k in rows}:
            cs = [c for c in cells if seg[c] == s]
            top = max(surf[c] for c in cs) + 5
            for c in cs:
                roof_y[c] = top
        # one roof line, stepping only where the ground does
        tops = sorted(set(roof_y.values()))
        if tops:
            hi = max(tops)
            for c in roof_y:
                roof_y[c] = max(roof_y[c], hi - 3)
    for (x, z) in cells:
        s = surf[x, z]
        d = depth.get((x, z), 0.0)
        g = P.ground_y(x, z)
        y0 = min(g, s - 1)
        edge = (x, z) in bnd
        out.col(x, z, y0, "light_gray_concrete" if edge else "stone")
        for y in range(y0, s):
            out.set(x, y, z, ("smooth_stone" if round(b.uv(x, z)[0]) % 6 == 0 else "light_gray_concrete")
                    if edge else "stone")
        u, _ = b.uv(x, z)
        aisle = round(u) % 14 in (0, 1)
        in_row = d - 2 * int(d // 2)
        if (x, z) in front:
            out.set(x, s, z, "light_gray_concrete")
            out.set(x, s + 1, z, "white_concrete")
            top = s + 1
        elif edge and d > maxd - 1.5:
            top = roof_y.get((x, z), s + 2)
            for y in range(s, top):
                out.set(x, y, z, "light_gray_concrete")
        elif edge:
            out.set(x, s, z, "light_gray_concrete")
            out.set(x, s + 1, z, "light_gray_concrete")
            top = s + 1
        elif in_row < 1.0:
            out.set(x, s, z, "stone_bricks" if aisle else seat)
            top = s
        else:
            out.set(x, s, z, "polished_andesite" if aisle else "light_gray_concrete")
            top = s
        ry = roof_y.get((x, z))
        if ry is not None:
            for y in range(top + 1, ry):
                out.set(x, y, z, "air")
            # solar panels in frames of light grey, every 5 x 3
            panel = round(u) % 5 != 0 and int(d) % 3 != 0
            out.set(x, ry, z, "light_gray_concrete" if edge or not panel else "blue_terracotta")
            out.set(x, ry - 1, z, "white_concrete" if edge else "air")
            if 0.55 * maxd <= d < 0.55 * maxd + 1.0 and round(u) % 12 == 6 and maxd > 12:
                for y in range(s + 1, ry):
                    out.set(x, y, z, "white_concrete")
        else:
            for y in range(top + 1, top + 4):
                out.set(x, y, z, "air")
    if covered:
        for (x, z), ry in roof_y.items():
            if (x * 5 + z * 11) % 37 == 0 and (x, z) not in bnd:
                out.set(x, ry - 1, z, "sea_lantern")
    return out


# -- the pit building ----------------------------------------------------------------------

GARAGE_LIFT = 1  # rage-red_bull_ring: garage doors 5 of air for a rider (riding-clearance pass)


def pit(b, rng, levels=3):
    """The pit building as one cross-section repeated along its length:
      h 1-5   garages, 10-wide bays opening onto the pit lane, tool walls at the back
      h 6     slab, lights in it
      h 7-10  hospitality behind a terrace with a glass rail
      h 11    slab
      h 12-15 media centre, glass to the lane
      h 16    roof; race control a glass box at the turn 1 end (h 17-19)
    and over it all the wing: a white roof on slender columns, rising from the paddock
    side toward the track and reaching out over the pit lane, widest mid-length (the
    curved wing roof of the photos, its section guessed)."""
    out = Out()
    cells = b.cells
    bnd = boundary(cells)
    cor = corners(cells, bnd)
    (tx, tz), _ = P.nearest(P.PIT_CELLS, *b.centre)
    ax, az = b.axis
    nx, nz = -az, ax
    if nx * (tx - b.centre[0]) + nz * (tz - b.centre[1]) < 0:
        nx, nz = -nx, -nz
    b.front = (nx, nz)
    proj = {c: -((c[0] - b.centre[0]) * nx + (c[1] - b.centre[1]) * nz) for c in cells}
    rows = {}
    for c in cells:
        rows.setdefault(round(b.uv(*c)[0]), []).append(proj[c])
    depth = {c: proj[c] - min(rows[round(b.uv(*c)[0])]) for c in cells}
    width = {c: max(rows[round(b.uv(*c)[0])]) - min(rows[round(b.uv(*c)[0])]) for c in cells}
    floors = segment_floors(b, 20)
    us = [b.uv(*c)[0] for c in cells]
    umin, umax = min(us), max(us)
    sign = 1 if b.uv(*P.TURN1)[0] < 0 else -1  # count k from the turn 1 end
    bay, TERR = 10, 3
    for (x, z) in cells:
        y0 = floors[x, z]
        u = b.uv(x, z)[0]
        k = round(u - umin) if sign == 1 else round(umax - u)
        d, w = depth[x, z], width[x, z]
        edge = (x, z) in bnd
        front = edge and d < 1.5
        back = edge and d > w - 1.5
        end = edge and not front and not back
        pier = k % bay in (0, 1)
        out.col(x, z, y0, "smooth_stone" if edge else "stone")

        def put(hh, blk):  # every course from the garage header up sits GARAGE_LIFT higher
            out.set(x, y0 + hh + (GARAGE_LIFT if hh >= 5 else 0), z, blk)
        put(0, "light_gray_concrete")
        for hh in range(1, 6):
            if end or (x, z) in cor:
                blk = "white_concrete"
            elif front:
                blk = "white_concrete" if pier or hh == 5 else "air"
            elif back:
                blk = "white_concrete" if pier or hh == 5 else ("air" if k % bay == 5 and hh <= 2 else "gray_concrete")
            elif pier:
                blk = "light_gray_concrete"
            elif d > w - 4 and k % bay in (3, 4, 7, 8) and hh <= 2:
                blk = "gray_concrete" if hh == 1 else "polished_andesite"
            else:
                blk = "air"
            put(hh, blk)
            if hh == 4:  # the extra garage height: the course under the header carried up
                for lift in range(GARAGE_LIFT):
                    out.set(x, y0 + 5 + lift, z, blk)
        lamp = not edge and k % 5 == 3 and int(d) % 6 == 3
        put(6, "white_concrete" if edge or d < TERR else ("sea_lantern" if lamp else "smooth_stone"))
        for hh in range(7, 11):
            if end:
                blk = "white_concrete" if hh in (7, 10) else "glass"
            elif d < TERR - 0.5:
                blk = "light_gray_stained_glass" if hh == 7 and front else "air"
            elif d < TERR + 0.5:
                blk = "white_concrete" if (pier and k % bay == 0) or hh == 10 else (
                    "blue_stained_glass" if hh == 7 else "glass")
            elif back:
                blk = "glass" if hh in (8, 9) and not pier else "white_concrete"
            else:
                blk = "air"
            put(hh, blk)
        put(11, "white_concrete" if edge or d < TERR + 0.5 else ("sea_lantern" if lamp else "smooth_stone"))
        for hh in range(12, 16):
            if end:
                blk = "white_concrete" if hh in (12, 15) else "glass"
            elif front:
                blk = "glass" if hh < 15 else "white_concrete"
            elif back:
                blk = "glass" if hh in (13, 14) and not pier else "white_concrete"
            else:
                blk = "air"
            put(hh, blk)
        put(16, "white_concrete" if edge else "light_gray_concrete")
        if k < 16:  # race control
            for hh in range(17, 20):
                blk = ("white_concrete" if (x, z) in cor else "glass") if edge else "air"
                put(hh, blk)
            put(20, "white_concrete")
    # the wing
    K = umax - umin
    y_base = max(floors.values()) + 21 + GARAGE_LIFT
    wing = {}
    rr = math.ceil(max(width.values())) + 12
    cx, cz = b.centre
    for x in range(math.floor(min(c[0] for c in cells)) - rr, math.floor(max(c[0] for c in cells)) + rr):
        for z in range(math.floor(min(c[1] for c in cells)) - rr, math.floor(max(c[1] for c in cells)) + rr):
            u = (x - cx) * ax + (z - cz) * az
            if not (umin - 1 <= u <= umax + 1):
                continue
            ru = round(u)
            if ru not in rows:
                continue
            p = -((x - cx) * nx + (z - cz) * nz)
            front_p, back_p = min(rows[ru]), max(rows[ru])
            t_along = min(1.0, max(0.0, (u - umin) / max(1.0, K)))
            reach = 3 + 7 * math.sin(math.pi * t_along) ** 0.7  # beyond the front face
            tail = 1 + 1.5 * math.sin(math.pi * t_along)        # beyond the back face
            if not (front_p - reach <= p <= back_p + tail):
                continue
            t = (back_p + tail - p) / max(1.0, (back_p + tail) - (front_p - reach))  # 0 back .. 1 tip
            hh = 2 + round(9 * math.sin(math.pi / 2 * t))  # half blocks over y_base
            wing[x, z] = (hh, t)
    for (x, z), (hh, t) in wing.items():
        y = y_base + hh // 2
        edge = any((x + dx, z + dz) not in wing for dx, dz in N4)
        top = "smooth_quartz_slab[type=bottom]" if hh % 2 else "smooth_quartz"
        under = "light_gray_concrete" if edge else "white_concrete"
        if (x, z) in cells:
            out.set(x, y, z, top)
            out.set(x, y - 1, z, under)
        else:
            out.soft_set(x, y, z, top)
            out.soft_set(x, y - 1, z, under)
            out.over[x, z] = y - 2
    # columns: from the media roof to the wing, every bay, at the front and back faces
    for (x, z) in cells:
        u = b.uv(x, z)[0]
        k = round(u - umin) if sign == 1 else round(umax - u)
        d, w = depth[x, z], width[x, z]
        if k % bay == 0 and (d < 1.0 or d > w - 1.0 or abs(d - w / 2) < 0.5) and (x, z) in wing:
            hh, _ = wing[x, z]
            for y in range(floors[x, z] + 17 + GARAGE_LIFT, y_base + hh // 2 - 1):
                if not (k < 16 and (x, z) in bnd and y <= floors[x, z] + 20 + GARAGE_LIFT):
                    out.set(x, y, z, "quartz_pillar[axis=y]")
    return out


def canopy(b, rng):
    out = Out()
    bnd = boundary(b.cells)
    cor = corners(b.cells, bnd)
    y0 = median([P.ground_y(*c) for c in b.cells])
    for (x, z) in b.cells:
        out.col(x, z, y0, "stone")
        out.set(x, y0, z, "smooth_stone")
        post = (x, z) in cor or ((x, z) in bnd and (x + z) % 6 == 0)
        for y in range(y0 + 1, y0 + 4):
            out.set(x, y, z, "dark_oak_log[axis=y]" if post else "air")
        out.set(x, y0 + 4, z, "dark_oak_slab[type=bottom]" if (x, z) in bnd else "dark_oak_planks")
    return out


def build(b):
    rng = random.Random(b.id)
    k = b.kind
    if k == "pit":
        return pit(b, rng)
    if k == "team":
        return modern(b, rng, storeys=2, colours=b.colours)
    if k == "stand":
        return stand(b, rng, covered=b.id in P.COVERED, seat=P.STAND_SEATS.get(b.id, "blue_concrete"))
    if k == "modern":
        return modern(b, rng)
    if k == "hotel":
        return house(b, rng, storeys=3, roof_mat=ROOFS["slate"])
    if k == "apartments":
        return house(b, rng, storeys=3)
    if k == "schloss":
        return house(b, rng, storeys=3, storey=4, roof_mat=ROOFS["tile"], timber_top=False, hipped=True,
                     gentle=False, ov=1, balcony=False, render="white_terracotta", tall_windows=True)
    if k == "farmhouse":
        return house(b, rng, storeys=2)
    if k == "house":
        return house(b, rng, storeys=2 if len(b.cells) > 45 else 1)
    if k == "barn":
        return barn(b, rng)
    if k == "shed":
        return shed(b, rng)
    if k == "chapel":
        return chapel(b, rng)
    if k == "canopy":
        return canopy(b, rng)
    if k == "bull":
        from .bull import bull
        return bull(b)
    return None
