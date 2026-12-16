"""The F1 atlas: a hall high in the sky with a subway-style map of the Formula 1 circuits
on its floor, and a portal to each circuit's pole position.

`bridge atlas --f1` reads the circuit plots (generators/f1_plots.json), each circuit's
frame and lap, and the saved world, and makes:

- **The hall** (a put, so it is in the build list and can be undone): a glass floor at
  y F1_Y with a quartz walkway round it, glass walls and a gold landing pad on the south
  side. On the floor, a subway diagram: each circuit is a station placed by its plot's
  place on the world map, snapped to a grid and with empty rows and columns taken out
  (so every station keeps the plots' order west to east and north to south). Lines in a
  colour per region join neighbouring stations, each with a quartz walkway either side;
  links between regions are grey. Each station is a black ring, a white pad with an end
  gateway in an alcove in its region's colour, open on one side, and its three-letter
  code in black block letters on a white plate.
- **A portal to each circuit:** the gateway lands the player in pole position on the
  grid (found in the saved world from the yellow grid boxes, else worked out from the
  lap), and the alcove makes them walk in facing the race direction, which a gateway
  keeps. A circuit whose ground is not built yet lands on its plot marker (y 313).
- **A portal back:** an end gateway beside each pole position on solid ground, off the
  track, leading to the hall's landing pad. Circuits without built ground are listed as
  pending in builds/f1_atlas.json, and the next run adds theirs.

Re-running rebuilds the hall and moves only what changed. Nothing needs anything at
runtime: gateways are blocks, so the atlas works on Apex and for Bedrock players.
"""

import json
import math
from pathlib import Path

F1_Y = 288  # the map's floor
HALL = (262, 480)  # the hall's north-west corner (world x, z): east of the general atlas
UNIT = 5000  # world blocks a grid step, before empty rows and columns are taken out
PITCH = (22, 20)  # blocks between station centres (x, z)
EDGE = 2  # glass between the outermost plates and the walkway
WALK = 4  # walkway round the map
WALL = 3  # glass wall height
MARK_Y = 312  # plot markers (generators/f1_plot_markers.py)
PLOTS = Path("generators/f1_plots.json")
PLACE = Path("builds/f1_atlas.json")  # landing pad, stations, pending return gateways
BACKS = Path("builds/f1_atlas_gateways.json")  # the return gateways placed: {code: [x, y, z]}

SLUGS = {"BHR": "bahrain", "SAU": "jeddah", "AUS": "albert_park", "JPN": "suzuka", "CHN": "shanghai",
         "MIA": "miami", "CAN": "montreal", "MON": "monaco", "POR": "portimao", "GBR": "silverstone",
         "AUT": "red_bull_ring", "BEL": "spa", "HUN": "hungaroring", "ITA": "monza", "ESP": "madring",
         "AZE": "baku", "TUR": "istanbul_park", "SIN": "marina_bay", "USA": "cota", "MEX": "mexico_city",
         "BRA": "interlagos", "LVG": "las_vegas", "QAT": "lusail", "ABU": "yas_marina", "RWA": "rwanda"}
REGIONS = {
    "Europe": ("blue_concrete", ["GBR", "BEL", "MON", "POR", "ITA", "AUT", "HUN", "ESP", "TUR"]),
    "Middle East and Gulf": ("orange_concrete", ["BHR", "SAU", "AZE", "QAT", "ABU"]),
    "Asia-Pacific": ("red_concrete", ["AUS", "JPN", "CHN", "SIN"]),
    "Americas": ("green_concrete", ["MIA", "CAN", "USA", "MEX", "BRA", "LVG"]),
    "Africa": ("yellow_concrete", ["RWA"]),
}
REGION_OF = {c: r for r, (_, codes) in REGIONS.items() for c in codes}
LINK = "gray_concrete"  # a line between regions
FACES = {"north": (0, -1), "south": (0, 1), "east": (1, 0), "west": (-1, 0)}

# 5 x 7 block letters, rows top to bottom (the plot markers' font, plus the letters it lacks)
FONT = {
    "A": [".###.", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"],
    "B": ["####.", "#...#", "#...#", "####.", "#...#", "#...#", "####."],
    "C": [".###.", "#...#", "#....", "#....", "#....", "#...#", ".###."],
    "D": ["####.", "#...#", "#...#", "#...#", "#...#", "#...#", "####."],
    "E": ["#####", "#....", "#....", "####.", "#....", "#....", "#####"],
    "G": [".###.", "#...#", "#....", "#.###", "#...#", "#...#", ".####"],
    "H": ["#...#", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"],
    "I": ["#####", "..#..", "..#..", "..#..", "..#..", "..#..", "#####"],
    "J": ["..###", "...#.", "...#.", "...#.", "#..#.", "#..#.", ".##.."],
    "L": ["#....", "#....", "#....", "#....", "#....", "#....", "#####"],
    "M": ["#...#", "##.##", "#.#.#", "#.#.#", "#...#", "#...#", "#...#"],
    "N": ["#...#", "##..#", "#.#.#", "#..##", "#...#", "#...#", "#...#"],
    "O": [".###.", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."],
    "P": ["####.", "#...#", "#...#", "####.", "#....", "#....", "#...."],
    "Q": [".###.", "#...#", "#...#", "#...#", "#.#.#", "#..#.", ".##.#"],
    "R": ["####.", "#...#", "#...#", "####.", "#.#..", "#..#.", "#...#"],
    "S": [".####", "#....", "#....", ".###.", "....#", "....#", "####."],
    "T": ["#####", "..#..", "..#..", "..#..", "..#..", "..#..", "..#.."],
    "U": ["#...#", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."],
    "V": ["#...#", "#...#", "#...#", "#...#", "#...#", ".#.#.", "..#.."],
    "W": ["#...#", "#...#", "#...#", "#.#.#", "#.#.#", "##.##", "#...#"],
    "X": ["#...#", "#...#", ".#.#.", "..#..", ".#.#.", "#...#", "#...#"],
    "Z": ["#####", "....#", "...#.", "..#..", ".#...", "#....", "#####"],
}
PLATE = (19, 9)  # a station's name plate: three letters and a one-block margin
RING = 2  # a station's ring reaches this far from its centre


# -- the map -------------------------------------------------------------------------

def plots() -> list[dict]:
    return json.loads(PLOTS.read_text())["plots"]


def grid(items: list[dict], unit: int = UNIT) -> dict[str, tuple[int, int]]:
    """{code: (column, row)}: each plot snapped to a `unit` grid, then the empty rows
    taken out and neighbouring columns that share no row merged, as a subway diagram
    does, unless that would stack two plots that lie more east-west of each other than
    north-south. Both steps keep order, so a station is never east of one its plot is west of."""
    at = {p["code"]: p["centre"] for p in items}
    cell = {p["code"]: (round(p["centre"][0] / unit), round(p["centre"][1] / unit)) for p in items}
    if len(set(cell.values())) != len(cell):
        raise ValueError("two plots share a grid cell: use a smaller unit")
    rows = {r: i for i, r in enumerate(sorted({r for _, r in cell.values()}))}
    groups: list[tuple[list[int], set[int]]] = []
    for c in sorted({c for c, _ in cell.values()}):
        used = {r for cc, r in cell.values() if cc == c}
        upright = groups and all(abs(at[a][0] - at[b][0]) <= abs(at[a][1] - at[b][1])
                                 for a, (ca, _) in cell.items() if ca in groups[-1][0]
                                 for b, (cb, _) in cell.items() if cb == c)
        if groups and not groups[-1][1] & used and upright:
            groups[-1][0].append(c)
            groups[-1][1].update(used)
        else:
            groups.append(([c], set(used)))
    cols = {c: i for i, (cs, _) in enumerate(groups) for c in cs}
    return {code: (cols[c], rows[r]) for code, (c, r) in cell.items()}


def size(cells: dict) -> tuple[int, int]:
    """The hall's (width, depth) for a grid."""
    ncol = max(c for c, _ in cells.values()) + 1
    nrow = max(r for _, r in cells.values()) + 1
    w = (ncol - 1) * PITCH[0] + PLATE[0] + 2 * (EDGE + WALK)
    d = (nrow - 1) * PITCH[1] + 2 * (RING + 2 + PLATE[1]) + 1 + 2 * (EDGE + WALK)
    return w, d


def hall_box(cells: dict) -> tuple[tuple[int, int, int], tuple[int, int, int]]:
    w, d = size(cells)
    return (HALL[0], F1_Y, HALL[1]), (HALL[0] + w - 1, F1_Y + WALL, HALL[1] + d - 1)


def stations(cells: dict) -> dict[str, tuple[int, int]]:
    """{code: (x, z)}: each station's centre in the world."""
    x0 = HALL[0] + WALK + EDGE + PLATE[0] // 2
    z0 = HALL[1] + WALK + EDGE + PLATE[1] + 2 + RING
    return {code: (x0 + c * PITCH[0], z0 + r * PITCH[1]) for code, (c, r) in cells.items()}


def edges(where: dict[str, tuple[int, int]]) -> list[tuple[str, str, str]]:
    """Lines as (code, code, block): a tree joining every station, each region's own
    stations first (its lines in its colour), then the shortest links between regions
    (grey, or the colour of a region with one station, so it shows its line)."""
    pairs = sorted(((math.dist(where[a], where[b]) + (0 if REGION_OF[a] == REGION_OF[b] else 10_000), a, b)
                    for a in where for b in where if a < b))
    root = {c: c for c in where}

    def find(c):
        while root[c] != c:
            root[c] = root[root[c]]
            c = root[c]
        return c
    out = []
    for _, a, b in pairs:
        if find(a) == find(b):
            continue
        root[find(a)] = find(b)
        if REGION_OF[a] == REGION_OF[b]:
            block = REGIONS[REGION_OF[a]][0]
        else:
            lone = [c for c in (a, b) if len(REGIONS[REGION_OF[c]][1]) == 1]
            block = REGIONS[REGION_OF[lone[0]]][0] if lone else LINK
        out.append((a, b, block))
    return out


def route(a: tuple[int, int], b: tuple[int, int], diagonal_first: bool) -> list[tuple[int, int]]:
    """The cells from a to b along straight and 45-degree runs only."""
    (x, z), (bx, bz) = a, b
    sx, sz = (bx > x) - (bx < x), (bz > z) - (bz < z)
    diag = min(abs(bx - x), abs(bz - z))
    straight = max(abs(bx - x), abs(bz - z)) - diag
    lx, lz = (sx, 0) if abs(bx - x) > abs(bz - z) else (0, sz)
    steps = [(sx, sz)] * diag + [(lx, lz)] * straight if diagonal_first else [(lx, lz)] * straight + [(sx, sz)] * diag
    out = [(x, z)]
    for dx, dz in steps:
        x, z = x + dx, z + dz
        out.append((x, z))
    return out


def footprint(at: tuple[int, int], side: str | None = None) -> set[tuple[int, int]]:
    """A station's ring, and its plate on `side` ("north" or "south") if given."""
    x, z = at
    cells = {(x + i, z + k) for i in range(-RING, RING + 1) for k in range(-RING, RING + 1)}
    if side:
        x0, z0 = plate_corner(at, side)
        cells |= {(x0 + i, z0 + k) for i in range(PLATE[0]) for k in range(PLATE[1])}
    return cells


def plate_corner(at: tuple[int, int], side: str) -> tuple[int, int]:
    x, z = at
    return x - PLATE[0] // 2, (z + RING + 2 if side == "south" else z - RING - 1 - PLATE[1])


def lines(where: dict) -> list[tuple[list[tuple[int, int]], str]]:
    """Each line's path and block, each routed the way that crosses fewer other stations."""
    out = []
    for a, b, block in edges(where):
        others = set().union(*(footprint(where[c]) for c in where if c not in (a, b)))
        out.append((min((route(where[a], where[b], d) for d in (True, False)),
                        key=lambda p: sum((x + i, z + k) in others
                                          for x, z in p for i in (-1, 0, 1) for k in (-1, 0, 1))), block))
    return out


def sides(where: dict, painted: set) -> dict[str, str]:
    """Which side of its station each name plate goes: one that overlaps no other
    station or plate, and the fewest lines."""
    chosen: dict[str, str] = {}

    def fits(code, side, chosen):
        mine = footprint(where[code], side)
        return not any(mine & footprint(where[c], chosen.get(c)) for c in where if c != code)

    def solve(order):
        if not order:
            return True
        code = order[0]
        for side in sorted(("south", "north"), key=lambda s: len(footprint(where[code], s) & painted)):
            if fits(code, side, chosen):
                chosen[code] = side
                if solve(order[1:]):
                    return True
                del chosen[code]
        return False
    if not solve(sorted(where, key=lambda c: (where[c][1], where[c][0]))):
        raise ValueError("the name plates do not fit: widen PITCH")
    return chosen


def letters(code: str, corner: tuple[int, int]) -> dict[tuple[int, int], str]:
    x0, z0 = corner
    cells = {(x0 + i, z0 + k): "white_concrete" for i in range(PLATE[0]) for k in range(PLATE[1])}
    for n, ch in enumerate(code):
        for row, line in enumerate(FONT[ch]):
            for col, px in enumerate(line):
                if px == "#":
                    cells[x0 + 1 + n * 6 + col, z0 + 1 + row] = "black_concrete"
    return cells


def hall(items: list[dict], facing: dict[str, str] | None = None):
    """Every cell of the hall (air included, so a new one replaces the old), the
    gateway of each station and the landing pad. `facing` is each circuit's race
    direction: its alcove is open on the other side, so a player walks in facing it."""
    facing = facing or {}
    cells_grid = grid(items)
    where = stations(cells_grid)
    (x0, y0, z0), (x1, y1, z1) = hall_box(cells_grid)
    cells = {(x, y, z): "air" for x in range(x0, x1 + 1) for y in range(y0, y1 + 1) for z in range(z0, z1 + 1)}
    for x in range(x0, x1 + 1):
        for z in range(z0, z1 + 1):
            edge = x in (x0, x1) or z in (z0, z1)
            walk = min(x - x0, x1 - x, z - z0, z1 - z) < WALK
            cells[x, F1_Y, z] = "glass" if edge or not walk else "smooth_quartz"
            if edge:
                for y in range(F1_Y + 1, F1_Y + WALL + 1):
                    cells[x, y, z] = "glass"
            elif walk and min(x - x0, x1 - x, z - z0, z1 - z) == WALK // 2 and (x + z) % 8 == 0:
                cells[x, F1_Y, z] = "sea_lantern"
    paths = lines(where)
    painted = set()
    for brush, which in ((2, "smooth_quartz"), (1, None)):  # walkways, then the colours over them
        for path, block in paths:
            for x, z in path:
                for i in range(-brush, brush + 1):
                    for k in range(-brush, brush + 1):
                        cells[x + i, F1_Y, z + k] = which or block
                        painted.add((x + i, z + k))
    for path, _ in paths:  # light along each line
        for n, (x, z) in enumerate(path):
            if n % 9 == 4:
                cells[x, F1_Y, z] = "sea_lantern"
    side = sides(where, painted)
    gates = {}
    for code, (x, z) in where.items():
        colour = REGIONS[REGION_OF[code]][0]
        for i in range(-RING, RING + 1):
            for k in range(-RING, RING + 1):
                corner = abs(i) == RING and abs(k) == RING
                cells[x + i, F1_Y, z + k] = "sea_lantern" if corner else "black_concrete"
        for i in (-1, 0, 1):
            for k in (-1, 0, 1):
                cells[x + i, F1_Y + 1, z + k] = "white_concrete"
        cells[x, F1_Y + 1, z] = "end_gateway"
        gap = alcove_open(facing.get(code, "north"))
        for i in (-1, 0, 1):  # the alcove: closed ahead and to the sides, open behind
            for k in (-1, 0, 1):
                if (i, k) != (0, 0) and (i, k) not in gap:
                    for y in (F1_Y + 2, F1_Y + 3):
                        cells[x + i, y, z + k] = colour
        for (px, pz), block in letters(code, plate_corner((x, z), side[code])).items():
            cells[px, F1_Y, pz] = block
        gates[code] = [x, F1_Y + 1, z]
    landing = [(x0 + x1) // 2, F1_Y + 1, z1 - 2]
    for dx in (-1, 0, 1):
        for dz in (-1, 0, 1):
            cells[landing[0] + dx, F1_Y, landing[2] + dz] = "gold_block"
    return cells, gates, landing


def alcove_open(facing: str) -> list[tuple[int, int]]:
    """The pad cells left open (no wall) for a race direction: the row behind the gateway."""
    fx, fz = FACES[facing]
    return [(i, k) for i in (-1, 0, 1) for k in (-1, 0, 1) if (i, k) != (0, 0) and i * fx + k * fz < 0]


# -- where each portal lands -----------------------------------------------------------

CLEAR = {"grid": 12, "lap": 30}  # a return gateway's distance from the lap's centre line: the track
# is built (and its concrete avoided) or still to come, with its run-off, when there is no grid yet
TRACK = ("gray_concrete", "black_concrete", "white_concrete", "yellow_concrete", "red_concrete")
GROUND = ("grass_block", "dirt", "coarse_dirt", "podzol", "rooted_dirt", "moss_block", "sand", "red_sand",
          "mud", "packed_mud", "snow_block", "stone", "andesite", "granite", "diorite", "tuff", "calcite",
          "terracotta", "brown_terracotta", "red_terracotta", "orange_terracotta", "smooth_stone",
          "stone_bricks", "polished_andesite", "mossy_cobblestone", "cobblestone", "dirt_path")
OPEN = ("air", "cave_air", "void_air", "short_grass", "tall_grass", "fern", "large_fern", "dead_bush",
        "dandelion", "poppy", "snow", "end_gateway")  # a gateway: the return portal itself, kept where it is


def name(world, x, y, z) -> str:
    return world.block(x, y, z).split("[")[0].removeprefix("minecraft:")


def frame(slug: str) -> dict | None:
    try:
        return json.loads(Path(f"builds/{slug}/frame.json").read_text())
    except (OSError, ValueError):
        return None


def lap(slug: str, f: dict) -> list[tuple[float, float]]:
    """The lap's centre line in world blocks, one point a block, in race order."""
    from .geo import Frame
    try:
        raw = json.loads(Path(f"out/geo/{slug}.lap_points.json").read_text())
    except (OSError, ValueError):
        return []
    fr = Frame(f["lat0"], f["lon0"], f.get("scale", 1.0), f["x0"], f["z0"], f.get("y0", 64), f.get("base", 0))
    pts = [(fr.x0 + (lon - fr.lon0) * fr.east / fr.scale, fr.z0 - (lat - fr.lat0) * 111_320.0 / fr.scale)
           for lat, lon in raw]
    out = []
    for (ax, az), (bx, bz) in zip(pts, pts[1:] + pts[:1]):
        n = max(1, int(math.dist((ax, az), (bx, bz))))
        out += [(ax + (bx - ax) * t / n, az + (bz - az) * t / n) for t in range(n)]
    return out


def reference(slug: str, f: dict) -> list[int] | None:
    """The start of the main straight as the frame gives it."""
    ref = f.get("main_straight_start") or f.get("la_source_start")
    if ref:
        return list(ref)
    try:
        p = json.loads(Path(f"builds/{slug}/lap_plan.json").read_text())["points"][0]
        return [p["x"], p["track_y"], p["z"]]
    except (OSError, ValueError, KeyError, IndexError):
        return None


def nearest(path, x: float, z: float) -> int:
    return min(range(len(path)), key=lambda i: (path[i][0] - x) ** 2 + (path[i][1] - z) ** 2)


def grid_boxes(world, region_dir, ref, path) -> list[tuple[int, int, int]]:
    """The yellow grid boxes on the race surface near the start: (x, y, z) of each."""
    from .beacons import find
    hits = {h for h in find(region_dir, ref[0] - 400, ref[2] - 400, ref[0] + 400, ref[2] + 400, "yellow_concrete")
            if abs(h[1] - ref[1]) < 40}
    seen, boxes = set(), []
    for h in sorted(hits):
        if h in seen:
            continue
        stack, part = [h], []
        seen.add(h)
        while stack:
            x, y, z = stack.pop()
            part.append((x, y, z))
            for q in ((x + 1, y, z), (x - 1, y, z), (x, y, z + 1), (x, y, z - 1)):
                if q in hits and q not in seen:
                    seen.add(q)
                    stack.append(q)
        if not 2 <= len(part) <= 8:
            continue
        around = [name(world, x + dx, y, z + dz) for x, y, z in part for dx, dz in ((2, 0), (-2, 0), (0, 2), (0, -2))]
        x, y, z = part[0]
        if sum(a in TRACK for a in around) < 0.9 * len(around) or name(world, x, y + 1, z) not in OPEN:
            continue
        cx, cz = sum(p[0] for p in part) / len(part), sum(p[2] for p in part) / len(part)
        if path and math.dist(path[nearest(path, cx, cz)], (cx, cz)) > 12:
            continue
        boxes.append((round(cx), part[0][1], round(cz)))
    return boxes


def snap(dx: float, dz: float) -> str:
    return max(FACES, key=lambda k: FACES[k][0] * dx + FACES[k][1] * dz)


def surface(world, x: int, z: int, y: int, reach: int = 6) -> int | None:
    """The top solid block near height y (the highest one with two open cells over it)."""
    for h in range(y + reach, y - reach - 1, -1):
        if name(world, x, h, z) not in OPEN and all(name(world, x, h + k, z) in OPEN for k in (1, 2)):
            return h
    return None


def pole(world, region_dir, slug: str) -> dict | None:
    """Where the pole sitter stands: {"at": [x, y, z], "facing", "how"}, or None if the
    circuit's ground is not built (or nothing is known of it)."""
    f = frame(slug)
    ref = reference(slug, f) if f else None
    if not f or not ref:
        return None
    path = lap(slug, f)
    boxes = grid_boxes(world, region_dir, ref, path) if path else []
    if path and len(boxes) >= 4:
        i0, n = nearest(path, ref[0], ref[2]), len(path)

        def ahead(b):  # how far along the lap from the reference, between -n/2 and n/2
            d = (nearest(path, b[0], b[2]) - i0) % n
            return d - n if d > n // 2 else d
        bx, by, bz = max(boxes, key=ahead)
        i = nearest(path, bx, bz)
        (ax, az), (cx, cz) = path[(i - 3) % n], path[(i + 3) % n]
        ux, uz = (cx - ax), (cz - az)
        norm = math.hypot(ux, uz) or 1
        ux, uz = ux / norm, uz / norm
        for back in (3, 2, 4):
            x, z = round(bx - ux * back), round(bz - uz * back)
            y = surface(world, x, z, by, 2)
            if y is not None:
                return {"at": [x, y + 1, z], "facing": snap(ux, uz), "how": "grid"}
    if not path:
        return None
    # no grid painted yet: the first slot behind the start line, on the left of travel
    i, n = nearest(path, ref[0], ref[2]), len(path)
    (ax, az), (cx, cz) = path[(i - 3) % n], path[(i + 3) % n]
    norm = math.hypot(cx - ax, cz - az) or 1
    ux, uz = (cx - ax) / norm, (cz - az) / norm
    x, z = round(ref[0] - ux * 6 + uz * 3.5), round(ref[2] - uz * 6 - ux * 3.5)
    built = Path(f"builds/{slug}/ground_done.json")
    try:
        done = bool(json.loads(built.read_text()))
    except (OSError, ValueError):
        done = False
    y = surface(world, x, z, ref[1]) if done else None
    if y is None:
        return {"facing": snap(ux, uz), "how": "none"}
    return {"at": [x, y + 1, z], "facing": snap(ux, uz), "how": "lap"}


def back_spot(world, at, path=(), clear: int = 12, reach: int = 40) -> list[int] | None:
    """Beside the pole on solid ground, off the track and under open sky: the nearest
    cell at least `clear` from the lap's centre line, with no track block within 2 and
    level open ground round it to step out."""
    x0, y0, z0 = at
    local = [q for q in path if abs(q[0] - x0) <= reach + clear and abs(q[1] - z0) <= reach + clear]
    rings = sorted(((dx, dz) for dx in range(-reach, reach + 1) for dz in range(-reach, reach + 1)),
                   key=lambda d: (d[0] * d[0] + d[1] * d[1], d))
    for dx, dz in rings:
        if dx * dx + dz * dz < 16:
            continue
        x, z = x0 + dx, z0 + dz
        y = surface(world, x, z, y0 - 1, 4)
        if y is None or name(world, x, y, z) not in GROUND:
            continue
        if any(name(world, x, h, z) not in OPEN for h in range(y + 1, y + 12)):
            continue  # under something: a roof, a tree, a gantry
        near = [(x + i, z + k) for i in range(-2, 3) for k in range(-2, 3)]
        if any(name(world, nx, y + d, nz) in TRACK for nx, nz in near for d in (-1, 0, 1)):
            continue
        if any(name(world, nx, y + 1, nz) not in OPEN for nx, nz in near):
            continue  # level, open ground all round
        if any((qx - x) ** 2 + (qz - z) ** 2 < clear * clear for qx, qz in local):
            continue  # on or beside the race surface, built or still to come
        return [x, y + 1, z]
    return None


# -- running it ------------------------------------------------------------------------

def landing() -> list[int] | None:
    try:
        return [int(v) for v in json.loads(PLACE.read_text())["landing"]]
    except (OSError, ValueError, KeyError, TypeError):
        return None


def to_local(cells, box) -> tuple[list[int], tuple[int, int, int], dict]:
    (x0, y0, z0), (x1, y1, z1) = box
    w, h, d = x1 - x0 + 1, y1 - y0 + 1, z1 - z0 + 1
    ox = x0 + w // 2  # facing south, right is west
    return [ox, y0, z0], (w, h, d), {(ox - x, y - y0, z - z0): b for (x, y, z), b in cells.items()}


def plan(world, region_dir) -> dict:
    items = plots()
    arrive = {}
    for p in items:
        slug = SLUGS[p["code"]]
        got = pole(world, region_dir, slug) or {"facing": "north", "how": "none"}
        if "at" not in got:
            cx, cz = p["centre"]
            got["at"] = [cx, MARK_Y + 1, cz + 8]  # on the plot marker, clear of a status beacon at its middle
            got["how"] = "marker"
        else:
            f = frame(slug)
            got["back"] = (back_spot(world, got["at"], lap(slug, f), CLEAR[got["how"]])
                           or back_spot(world, got["at"], lap(slug, f), CLEAR[got["how"]], reach=100))
        arrive[p["code"]] = got
    cells, gates, pad = hall(items, {c: a["facing"] for c, a in arrive.items()})
    return {"cells": cells, "gates": gates, "landing": pad, "arrive": arrive, "box": hall_box(grid(items))}


def set_exit(rcon, at, exit_to) -> bool:
    """Point a gateway at a spot; True if it now leads there (changed or already so)."""
    from .atlas import gateway
    reply = gateway(rcon, at, exit_to)
    return reply.startswith("Modified") or reply.startswith("Nothing changed")


def run(rcon, say: str = "F1 atlas") -> str:
    import os
    import subprocess
    import sys
    import time
    from . import worlds
    from .atlas import loaded, place_backs
    from .cube import to_grid
    from .region import World
    rcon.command("save-all flush")
    region_dir = os.environ.get("WORLD_REGION_DIR") or worlds.region_dir()
    p = plan(World(region_dir), region_dir)
    origin, dims, local = to_local(p["cells"], p["box"])
    out = Path("builds/f1_atlas")
    out.mkdir(parents=True, exist_ok=True)
    path = out / "f1_atlas.grid.json"
    path.write_text(json.dumps(to_grid(dims, local, name="f1_atlas", origin=origin, facing="south")))
    put = subprocess.run([sys.executable, "-m", "bridge", "put", str(path), "--at", *map(str, origin),
                          "--facing", "south", "--say", say, "--by", "f1-atlas"], capture_output=True, text=True)
    (x0, _, z0), (x1, _, z1) = p["box"]
    loaded(rcon, x0, z0, x1, z1)
    ok = 0
    for code, (x, y, z) in p["gates"].items():
        for _ in range(100):  # the put's blocks may still be going in
            if rcon.command(f"execute if block {x} {y} {z} end_gateway").startswith("Test passed"):
                break
            time.sleep(0.1)
        else:
            rcon.command(f"setblock {x} {y} {z} end_gateway")
        ok += set_exit(rcon, [x, y, z], p["arrive"][code]["at"])
    rcon.command(f"forceload remove {x0} {z0} {x1} {z1}")
    try:
        placed = json.loads(BACKS.read_text())
    except (OSError, ValueError):
        placed = {}
    pending, backs = [], 0
    for code, a in p["arrive"].items():
        want, old = a.get("back"), placed.get(code)
        if not want:
            pending.append(code)
            continue
        if old == want:
            x, y, z = want
            loaded(rcon, x, z)
            still = rcon.command(f"execute if block {x} {y} {z} end_gateway").startswith("Test passed")
            if still and set_exit(rcon, want, p["landing"]):
                rcon.command(f"forceload remove {x} {z}")
                backs += 1
                continue
            rcon.command(f"forceload remove {x} {z}")
        b = [{"at": list(want)}]
        if place_backs(rcon, b, p["landing"], old=[{"at": old}] if old and old != want else []):
            placed[code] = b[0]["at"]
            backs += 1
        else:
            pending.append(code)
    BACKS.write_text(json.dumps(placed))
    PLACE.write_text(json.dumps({"landing": p["landing"], "box": p["box"], "pending": sorted(pending),
                                 "stations": {c: {"gate": p["gates"][c], **p["arrive"][c]} for c in p["gates"]}}))
    how = {}
    for c, a in p["arrive"].items():
        how.setdefault(a["how"], []).append(c)
    return (f"{put.stdout.strip() or put.stderr.strip()}\n"
            f"Station portals: {ok} of {len(p['gates'])} ({'; '.join(f'{k}: {' '.join(v)}' for k, v in how.items())}). "
            f"Portals back: {backs}; pending: {' '.join(sorted(pending)) or 'none'}. "
            f"Landing pad: {' '.join(map(str, p['landing']))}.")
