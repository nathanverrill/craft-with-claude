#!/usr/bin/env python3
"""Stade Nautique Rainier III (the Swimming Pool, Monaco) at 1 block = 0.5 m, from the IGN LiDAR scan.

    PYTHONPATH=app python3 app/generators/circuits/monaco05/landmarks/pool.py

Reads app/out/circuit/monaco05/landmarks/pool_scan.json (ground and LiDAR surface per column, the OSM
outlines of the sports centre, the basin and the diving tower, the track strip), the cube of the site
as it stood (app/out/pool_before.grid.json, from
`bridge cube --at 2397 -26 378 --facing south --size 103 57 197 --name pool_before`) and the columns
the race-day kit holds (computed once from generators/circuit/raceday.py, cached in
app/out/pool_kit_cols.json), and writes five grids to app/out/, one per pass, all for

    python3 -m bridge put app/out/pool_<n>_<pass>.grid.json --at 2397 -26 378 --facing south \
        --say "Swimming Pool (Stade Nautique Rainier III): <pass>" --by keralis

1 deck        the pool's own level (y -14, the scan's ground over the whole complex): a travertine deck
              in pale sandstone with joints every 4 m, two blocks of body under it; the old extruded
              shells and anything else above the deck inside the outline cleared (never a strip column,
              never a barrier column, never a column of the race-day kit)
2 basin       the 50 m basin on OSM's outline in its own frame (10 degrees off north): a sealed tub of
              white tile with quartz coping, 2.5 m deep at the north end falling to 5.5 m under the
              diving tower, eight lanes with T ends in dark blue, lane ropes on the surface (red at the
              ends, blue and white between), sea-lantern underwater lights, water
              flush with the coping and contained on every side and below
3 tower       the 10 m diving tower centred on the south end wall (OSM's tower outline, the scan's
              top at 10 m): a white stair core, a spine and cantilevered platforms at 3, 5, 7.5 and
              10 m staggered west and east, rails, and the 10 m board reaching 2.5 m over the water
4 buildings   Keralis's box-then-shape: the north pavilion (cafe, glazed to the pool, a roof that
              overhangs 1 m as a canopy on slim columns); the south building as a one-storey podium
              whose roof is the sun terrace, reached from the deck by seven tiers of seating facing the
              pool, with a two-storey block set back on it (ribbon windows, fins, kept below the tower:
              the tower owns the skyline); the green slide spiralling from the south roof into the
              basin's south-east corner; the snack kiosk with a striped awning on the east deck; the
              stepped stand along the west side of the basin
5 street      street life: loungers and parasols on the east deck and the podium terrace, cafe tables
              on the north deck, lamps along the coping walk, Monaco flags (red over white) and hedges
              along the harbour-side edge facing the Piscine, palms in offset groups of three in
              planters (the neighbours' palm style), rooftop plant and a vent drum

Grid columns run east to west (x = 2448 - column), rows north to south (z = 378 + row), layers up from
y -26. The race-day kit (stands, garages) west and south of the basin is left as it is: no block of
this build goes in a column the kit holds.

Plan (keralis-city-planning): purpose, a public open-air pool on the harbour front that a driver sees
across the Piscine chicanes. Space budget: the basin (99 x 38 blocks), the diving tower, the south
building and its terrace, the north pavilion, the east sun deck along the harbour side, the west stand.
Approach: the pool's own axis (OSM, 10 degrees off north) sets the basin, the lanes, the stand and the
anchors of every item on the deck; buildings stay on the world grid and follow the outline's edges.
Focal point: the diving tower, centred on the basin's south end, the one thing that rises; the view
down the basin from the north pavilion ends on it, and nothing else in the complex is taller.

Technique: Keralis's (plan first, heights low by the water and below the landmark, box then shape,
street fronts first, repeated items on a rhythm, then street life and planting in offset groups).
Sources: IGN LiDAR HD (Etalab Open Licence 2.0); IGN aerial photos (IGN-F / Geoportail, Etalab);
OpenStreetMap outlines and tags (ODbL): Stade Nautique Rainier III, ways 197170037, 167625723,
952067351 (diving tower height 10 m).
"""
from __future__ import annotations

import json
import math
import random
import sys
from pathlib import Path

APP = Path(__file__).resolve().parents[4]
sys.path[:0] = [str(APP), str(APP / "generators")]

SCAN = APP / "out/circuit/monaco05/landmarks/pool_scan.json"
BEFORE = APP / "out/pool_before.grid.json"
KITCACHE = APP / "out/pool_kit_cols.json"
OUT = APP / "out"
PREVIOUS = OUT / "pool_prev.grid.json"   # the last version of this design (copy of pool_all), cleared first

XMIN, XMAX, YMIN, YMAX, ZMIN, ZMAX = 2346, 2448, -26, 30, 378, 574
AT = ((XMIN + XMAX) // 2, YMIN, ZMIN)
D = -14                     # the deck: the scan's ground over the whole complex
STRIP_PAD = 5               # no block within this many columns of the track strip (kerbs, barriers, fences)

STRIP = {tuple(map(int, k.split(","))) for k in
         json.loads((APP / "out/circuit/monaco05/strip_mask.json").read_text())}

# the basin's frame from OSM's outline: A the north-west corner, U down the long side, V across to the east
A = (2367.8, 432.1)
_L = math.hypot(17.5, 97.6)
U = (17.5 / _L, 97.6 / _L)
V = (U[1], -U[0])
LEN, WID = 99.2, 38.2       # 49.6 m by 19.1 m
LANES = 8
DEEP_FROM, DEEP_TO = 62.0, 74.0   # the floor falls from 2.5 m to 5.5 m between these u
SHALLOW, DEEP = 5, 11             # floor this far below the deck

TOWER_X = 2404              # the tower's centre line (the basin's centre on its south wall)
WALL_Z = 526                # the basin's south wall at the tower

PODIUM_Z = (537, 553)       # the south building
UPPER_Z = (544, 553)
PODIUM_TOP = D + 7          # 3.5 m: the sun terrace
UPPER_TOP = D + 17          # two storeys over the podium, below the 10 m board (D + 20)
PAVILION = (2362, 2405, 383, 397)
PAVILION_TOP = D + 7

ROT_BLOCKS = {"north": "south", "south": "north", "east": "west", "west": "east"}


def pip(x, z, poly):
    c = False
    for i in range(len(poly) - 1):
        x1, z1 = poly[i]
        x2, z2 = poly[i + 1]
        if (z1 > z) != (z2 > z) and x < x1 + (z - z1) * (x2 - x1) / (z2 - z1):
            c = not c
    return c


def uv(x, z):
    px, pz = x + 0.5 - A[0], z + 0.5 - A[1]
    return px * U[0] + pz * U[1], px * V[0] + pz * V[1]


def xz(u, v):
    return math.floor(A[0] + u * U[0] + v * V[0]), math.floor(A[1] + u * U[1] + v * V[1])


def kit_columns() -> set:
    """Columns the race-day kit holds in this box (raceday.py's own plan, run once and cached)."""
    if KITCACHE.exists():
        return {tuple(c) for c in json.loads(KITCACHE.read_text())}
    sys.path.insert(0, str(APP / "generators/circuit"))
    import raceday  # noqa: E402  (the kit's own generator: what it places is what it would place again)
    cells = raceday.Kit("monaco05", "monaco.osm.json").build()
    cols = sorted({(x, z) for (x, y, z), b in cells.items()
                   if b != "air" and XMIN - 2 <= x <= XMAX + 2 and ZMIN - 2 <= z <= ZMAX + 2})
    KITCACHE.write_text(json.dumps(cols))
    return set(cols)


def read_grid(path: Path) -> dict:
    """(x, z) -> {y: block} for every non-air cell of a south-facing grid at AT."""
    g = json.loads(path.read_text())
    pal = g["palette"]
    W = g["size"][0]
    x0 = AT[0] + (W - 1) // 2
    out: dict = {}
    for l, layer in enumerate(g["layers"]):
        y = YMIN + l
        for f, row in enumerate(layer):
            z = ZMIN + f
            for i, ch in enumerate(row):
                if ch == " ":
                    continue
                b = pal.get(ch, "air")
                if b in ("air", "cave_air", "void_air"):
                    continue
                out.setdefault((x0 - i, z), {})[y] = b
    return out


class Pool:
    def __init__(self):
        sc = json.loads(SCAN.read_text())
        self.sc = sc
        self.polys = sc["outline_blocks"]           # basin, sports centre, diving tower
        self.before = read_grid(BEFORE)
        self.kit = kit_columns()
        self.rng = random.Random(1939)              # the year the Grand Prix first passed a pool site
        near = set()
        for (x, z) in STRIP:
            if XMIN - STRIP_PAD <= x <= XMAX + STRIP_PAD and ZMIN - STRIP_PAD <= z <= ZMAX + STRIP_PAD:
                for dx in range(-STRIP_PAD, STRIP_PAD + 1):
                    for dz in range(-STRIP_PAD, STRIP_PAD + 1):
                        near.add((x + dx, z + dz))
        self.writable = set()
        for x in range(XMIN, XMAX + 1):
            for z in range(ZMIN, ZMAX + 1):
                if (x, z) in near or (x, z) in self.kit:
                    continue
                if not pip(x + 0.5, z + 0.5, self.polys[1]):
                    continue
                col = self.before.get((x, z), {})
                if any(b in ("iron_bars", "stone_brick_wall") for b in col.values()):
                    continue                        # a debris fence or barrier: the track's, not ours
                ti = self.track(x, z)
                if ti:
                    continue
                self.writable.add((x, z))
        self.basin = {c for c in self.writable if 0 <= uv(*c)[0] <= LEN and 0 <= uv(*c)[1] <= WID}
        self.edge = {c for c in self.basin
                     if any((c[0] + dx, c[1] + dz) not in self.basin for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)))}
        self.cells: dict = {}

    def track(self, x, z):
        zi, xi = z - self.sc["z1"], x - self.sc["x1"]
        if 0 <= zi < len(self.sc["track"]) and 0 <= xi < len(self.sc["track"][0]):
            return self.sc["track"][zi][xi]
        return 0

    def surf(self, x, z):
        zi, xi = z - self.sc["z1"], x - self.sc["x1"]
        v = self.sc["surface_y"][zi][xi]
        return D if v is None else v

    def set(self, x, y, z, b):
        if (x, z) in self.writable and YMIN <= y <= YMAX:
            self.cells[(x, y, z)] = b

    def free(self, x, z, y=D + 1):
        """A deck cell with nothing of ours on it yet."""
        return ((x, z) in self.writable and (x, z) not in self.basin and not self.occ(x, y, z)
                and self.occ(x, D, z))

    def occ(self, x, y, z):
        return self.cells.get((x, y, z), "air") != "air"

    # ---- 1 the deck ------------------------------------------------------------------------------
    def deck(self):
        for (x, z) in self.writable:
            if (x, z) in self.basin:
                continue
            u, v = uv(x, z)
            joint = (round(u) % 8 == 0 and -40 < v < 80) or (round(v) % 8 == 0)
            self.set(x, D, z, "cut_sandstone" if joint else "smooth_sandstone")
            self.set(x, D - 1, z, "stone")
            self.set(x, D - 2, z, "stone")

    # ---- 2 the basin -----------------------------------------------------------------------------
    def floor_depth(self, u):
        if u <= DEEP_FROM:
            return SHALLOW
        if u >= DEEP_TO:
            return DEEP
        return SHALLOW + round((u - DEEP_FROM) / (DEEP_TO - DEEP_FROM) * (DEEP - SHALLOW))

    def basin_pass(self):
        lane_w = (WID - 2) / LANES
        for (x, z) in self.basin:
            u, v = uv(x, z)
            depth = max(self.floor_depth(min(max(u, 0), LEN)),
                        max((self.floor_depth(uv(x + dx, z + dz)[0]) for dx in (-1, 0, 1) for dz in (-1, 0, 1)
                             if (x + dx, z + dz) in self.basin), default=0))
            fy = D - depth
            if (x, z) in self.edge:
                for y in range(fy - 1, D):
                    self.set(x, y, z, "white_concrete")
                self.set(x, D, z, "smooth_quartz")
                # underwater lights every 4 m along the long walls
                if 0 < u < LEN and round(u) % 8 == 4 and (v < 1.5 or v > WID - 1.5):
                    self.set(x, D - 2, z, "sea_lantern")
                continue
            self.set(x, fy - 1, z, "stone")
            # lane lines on the floor, T at each end; dark target cross on the end walls' feet
            k = (v - 1) / lane_w
            centre = abs(k - math.floor(k) - 0.5) * lane_w
            line = centre < 0.55 and 5 <= u <= LEN - 5
            tee = centre < 1.6 and (5 <= u <= 6.2 or LEN - 6.2 <= u <= LEN - 5)
            self.set(x, fy, z, "blue_concrete" if (line or tee) else "white_concrete")
            for y in range(fy + 1, D + 1):
                self.set(x, y, z, "water")
            # lane ropes floating on the surface between lanes: red over the last 5 m, blue and white between
            b = (v - 1) / lane_w
            if 0.5 < b < LANES - 0.5 and abs(b - round(b)) * lane_w < 0.5 and 1 <= u <= LEN - 1:
                if u < 10 or u > LEN - 10:
                    rope = "red"
                else:
                    rope = "blue" if int(u // 4) % 2 else "white"
                self.set(x, D, z, f"{rope}_stained_glass_pane[waterlogged=true]")
        # starting blocks on the north coping at each lane's centre
        for n in range(LANES):
            cx, cz = xz(-0.5, 1 + lane_w * (n + 0.5))
            if (cx, cz) in self.writable and (cx, cz) not in self.basin:
                self.set(cx, D + 1, cz, "smooth_quartz_slab[type=top]")
                self.set(cx, D + 2, cz, "white_carpet")

    # ---- 3 the diving tower ----------------------------------------------------------------------
    def tower(self):
        X = TOWER_X
        top = D + 20
        # stair core behind the end wall, rising past the 10 m board
        for x in range(X - 3, X + 4):
            for z in range(531, 537):
                shell = x in (X - 3, X + 3) or z in (531, 536)
                for y in range(D + 1, top + 1):
                    if shell:
                        slit = (x in (X - 3, X + 3) and z in (533, 534) and (y - D) % 5 in (2, 3)) or \
                               (z == 536 and x == X and (y - D) % 5 in (2, 3))
                        self.set(x, y, z, "light_gray_stained_glass" if slit else "white_concrete")
                    elif (y - D) % 5 == 0:
                        self.set(x, y, z, "smooth_quartz")       # landings
                    else:
                        self.set(x, y, z, "air")
        # the spine: a 3-wide wall from the core to the wall's edge carrying every platform
        for x in range(X - 1, X + 2):
            for z in range(WALL_Z + 1, 531):
                for y in range(D + 1, top):
                    self.set(x, y, z, "white_concrete")
        # platforms: (height above the water in blocks, x from, x to, front z)
        boards = [(6, X - 7, X - 3, WALL_Z - 1),      # 3 m, west
                  (10, X + 3, X + 7, WALL_Z - 2),     # 5 m, east
                  (15, X - 7, X - 3, WALL_Z - 3),     # 7.5 m, west
                  (20, X - 3, X + 3, WALL_Z - 5)]     # 10 m, centre, the longest
        for h, x0, x1, zf in boards:
            y = D + h
            for x in range(x0, x1 + 1):
                for z in range(zf, 531):
                    self.set(x, y, z, "smooth_quartz" if z > zf else "white_concrete")
                self.set(x, y - 1, zf, "light_blue_concrete")      # a pool-blue lip under each board
            for z in range(zf + 1, 531):
                for x in (x0, x1):
                    self.set(x, y + 1, z, "iron_bars")
                    self.set(x, y + 2, z, "iron_bars")
            # a pier from the deck under each side board's back, so it reads as carried
            if h < 20:
                px = x0 if x0 < X else x1
                for z in (529, 530):
                    for y2 in range(D + 1, y):
                        self.set(px, y2, z, "white_concrete")
                # a door from the core to the board
                dx = X - 3 if x0 < X else X + 3
                for y2 in (y + 1, y + 2, y + 3):
                    self.set(dx, y2, 532, "air")
                    self.set(dx, y2, 533, "air")
        # the core's roof and the top rail, a flagpole on the top
        for x in range(X - 3, X + 4):
            for z in range(531, 537):
                self.set(x, top + 1, z, "smooth_quartz_slab[type=bottom]")
        for z in range(WALL_Z - 4, 531):
            self.set(X - 3, top + 1, z, "iron_bars")
            self.set(X + 3, top + 1, z, "iron_bars")
        for y in range(top + 2, top + 9):
            self.set(X + 3, y, 536, "iron_bars")
        for y, b in ((top + 8, "red_wool"), (top + 7, "white_wool")):
            for z in (537, 538, 539):
                self.set(X + 3, y, z, b)

    # ---- 4 the buildings and the seating --------------------------------------------------------
    def box(self, cols, y0, y1, wall, inside="air"):
        """Walls on the footprint's edge, air inside (Keralis: box first, then shape)."""
        for (x, z) in cols:
            edge = any((x + dx, z + dz) not in cols for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)))
            for y in range(y0, y1 + 1):
                self.set(x, y, z, wall if edge else inside)
        return {c for c in cols if any((c[0] + dx, c[1] + dz) not in cols for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)))}

    def buildings(self):
        self.pavilion()
        self.south()
        self.seating()
        self.slide()
        self.kiosk()
        self.west_stand()

    def pavilion(self):
        x0, x1, z0, z1 = PAVILION
        cols = {(x, z) for x in range(x0, x1 + 1) for z in range(z0, z1 + 1)
                if (x, z) in self.writable and (x, z) not in self.basin}
        edge = self.box(cols, D + 1, PAVILION_TOP - 1, "white_concrete")
        for (x, z) in cols:
            self.set(x, PAVILION_TOP, z, "smooth_quartz")
            self.set(x, D, z, "polished_diorite")
        # south face to the pool: full-height glass between piers every 5, a door pair in the middle
        for (x, z) in edge:
            south = (x, z + 1) not in cols
            if south and x not in (x0, x1):
                pier = (x - x0) % 5 == 0
                for y in range(D + 1, PAVILION_TOP - 1):
                    self.set(x, y, z, "white_concrete" if pier else "glass_pane")
                self.set(x, PAVILION_TOP - 1, z, "white_concrete")
            elif not south and (x, z - 1) not in cols and (x - x0) % 4 in (1, 2):
                self.set(x, D + 4, z, "glass_pane")       # a high band on the street side
                self.set(x, D + 5, z, "glass_pane")
        # the roof overhangs 2 to the south as a canopy on slim columns (1 m)
        for x in range(x0 - 1, x1 + 2):
            zs = [z for z in range(z0, z1 + 1) if (x, z) in cols]
            if not zs:
                continue
            for z in (max(zs) + 1, max(zs) + 2):
                if (x, z) in self.writable and (x, z) not in self.basin:
                    self.set(x, PAVILION_TOP, z, "smooth_quartz_slab[type=top]")
            if (x - x0) % 10 == 0 and (x, max(zs) + 2) in self.writable:
                for y in range(D + 1, PAVILION_TOP):
                    self.set(x, y, max(zs) + 2, "quartz_pillar")
        # roof: a parapet lip, plant and a vent drum (rooftop clutter), a pergola over the east end
        for (x, z) in edge:
            self.set(x, PAVILION_TOP + 1, z, "smooth_quartz_slab[type=bottom]")
        for (ux, uz) in ((x0 + 6, z0 + 7), (x0 + 9, z0 + 7)):
            for dx in (0, 1):
                for dz in (0, 1):
                    if (ux + dx, uz + dz) in cols:
                        self.set(ux + dx, PAVILION_TOP + 1, uz + dz, "light_gray_concrete")
                        self.set(ux + dx, PAVILION_TOP + 2, uz + dz, "iron_trapdoor[half=bottom]")
        if (x0 + 15, z0 + 8) in cols:
            self.set(x0 + 15, PAVILION_TOP + 1, z0 + 8, "cauldron")
        for x in range(x1 - 12, x1 - 1):
            for z in range(z0 + 6, z1 - 1):
                if (x, z) not in cols:
                    continue
                post = (x - x1) % 4 == 0 and (z - z0) in (6, z1 - z0 - 2)
                if post:
                    for y in (PAVILION_TOP + 1, PAVILION_TOP + 2, PAVILION_TOP + 3):
                        self.set(x, y, z, "stripped_birch_log")
                if (x - x1) % 2 == 0 or post:
                    self.set(x, PAVILION_TOP + 4, z, "birch_slab[type=bottom]")

    def south(self):
        z0, z1 = PODIUM_Z
        cols = {(x, z) for (x, z) in self.writable for _ in [0] if z0 <= z <= z1 and (x, z) not in self.basin}
        xs = sorted({x for x, z in cols})
        self.podium_cols = cols
        edge = self.box(cols, D + 1, PODIUM_TOP - 1, "white_concrete")
        for (x, z) in cols:
            self.set(x, PODIUM_TOP, z, "smooth_quartz")
        # podium faces: piers every 5 with recessed dark glass between; a quartz lip over them
        for (x, z) in edge:
            outward = [(dx, dz) for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)) if (x + dx, z + dz) not in cols]
            if not outward:
                continue
            dx, dz = outward[0]
            pier = ((x + z) % 5 == 0)
            if not pier:
                for y in range(D + 1, PODIUM_TOP - 1):
                    self.set(x, y, z, "light_gray_stained_glass_pane" if y > D + 1 else "light_gray_concrete")
            self.set(x + dx, PODIUM_TOP, z + dz, "smooth_quartz_slab[type=top]")
        # the upper block: set back on the podium, the east end left low as terrace by the harbour
        uz0, uz1 = UPPER_Z
        ux1 = max(xs) - 10
        ucols = {(x, z) for (x, z) in cols if uz0 <= z <= uz1 and x <= ux1 and (x - 1, z) in cols}
        self.upper_cols = ucols
        uedge = self.box(ucols, PODIUM_TOP + 1, UPPER_TOP - 1, "white_concrete")
        floors = [PODIUM_TOP + 5]           # the slab between the two storeys
        for (x, z) in ucols:
            self.set(x, UPPER_TOP, z, "smooth_quartz")
            for fy in floors:
                self.set(x, fy, z, "smooth_quartz")
        # ribbon windows 3 high on each storey, fins every 6 stepped out by one (Keralis's fins)
        for (x, z) in uedge:
            outward = [(dx, dz) for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)) if (x + dx, z + dz) not in ucols]
            if not outward:
                continue
            dx, dz = outward[0]
            along = x if dz else z
            fin = along % 6 == 0
            for base in (PODIUM_TOP + 1, PODIUM_TOP + 6):
                for y in range(base + 1, base + 4):
                    if not fin:
                        self.set(x, y, z, "glass_pane")
            if fin:
                for y in range(PODIUM_TOP + 1, UPPER_TOP + 1):
                    self.set(x + dx, y, z + dz, "smooth_quartz")
            self.set(x + dx, UPPER_TOP, z + dz, "smooth_quartz_slab[type=bottom]")
            # balcony slab on the pool side of the upper storey, glass rail
            if dz == -1:
                for k in (1, 2):
                    self.set(x, PODIUM_TOP + 5, z - k, "smooth_quartz_slab[type=top]")
                self.set(x, PODIUM_TOP + 6, z - 2, "glass_pane")
        # the terrace's glass balustrade round the podium's open roof
        for (x, z) in edge:
            if (x, z) in ucols:
                continue
            if (x, z - 1) not in cols and x in range(TOWER_X - 4, TOWER_X + 5):
                continue
            self.set(x, PODIUM_TOP + 1, z, "glass_pane")
        # rooftop of the upper block: plant, a vent drum, a parapet
        for (x, z) in uedge:
            self.set(x, UPPER_TOP + 1, z, "smooth_quartz_slab[type=bottom]")
        uxs = sorted({x for x, z in ucols})
        if uxs:
            for k, x in enumerate(range(uxs[0] + 5, uxs[-1] - 4, 9)):
                for dx in (0, 1, 2):
                    for dz in (0, 1):
                        if (x + dx, uz0 + 3 + dz) in ucols:
                            self.set(x + dx, UPPER_TOP + 1, uz0 + 3 + dz, "light_gray_concrete")
                            self.set(x + dx, UPPER_TOP + 2, uz0 + 3 + dz,
                                     "iron_trapdoor[half=bottom]" if k % 2 else "light_gray_concrete")
            cx = uxs[len(uxs) // 2]
            for y in (UPPER_TOP + 1, UPPER_TOP + 2, UPPER_TOP + 3):
                self.set(cx, y, uz1 - 2, "cauldron" if y == UPPER_TOP + 3 else "polished_andesite")

    def seating(self):
        """Seven tiers from the pool walk up to the podium's terrace, facing the pool (north)."""
        z0 = PODIUM_Z[0]
        for x in range(XMIN, XMAX + 1):
            if abs(x - TOWER_X) <= 3:
                continue
            for k in range(1, 8):                  # tier k tops at D + k, at row z0 - 8 + k
                z = z0 - 8 + k
                if (x, z) not in self.writable or (x, z) in self.basin:
                    continue
                if any((x, z - j) in self.basin for j in (1, 2)):
                    continue
                for y in range(D + 1, D + k):
                    self.set(x, y, z, "white_concrete")
                self.set(x, D + k, z, "quartz_stairs[facing=south]" if k < 7 else "smooth_quartz")

    def slide(self):
        """The green slide from the upper roof down a spiral into the basin's south-east corner."""
        cx, cz, r = 2428, 529, 4
        if (cx, cz) not in self.writable:
            return
        ytop, ybot = PODIUM_TOP + 9, D + 2
        for y in range(D + 1, ytop + 1):
            self.set(cx, y, cz, "white_concrete")
        # the chute from the upper block's roof across the terrace to the spiral's head
        ux = max((x for x, z in getattr(self, "upper_cols", set())), default=cx)
        sx = min(cx + r, ux)
        for z in range(UPPER_Z[0], cz):
            y = max(UPPER_TOP + 1 - (UPPER_Z[0] - z) // 3, ytop)
            self.set(sx, y, z, "lime_concrete")
            self.set(sx - 1, y + 1, z, "white_concrete")
            self.set(sx + 1, y + 1, z, "white_concrete")
            if (z - cz) % 5 == 0:
                for y2 in range(PODIUM_TOP + 1 if (sx, z) in self.podium_cols else D + 1, y):
                    self.set(sx, y2, z, "white_concrete")
        # two and a half turns down, starting east of the column
        turns = 2.25
        steps = int(2 * math.pi * r * turns * 2)
        last = None
        for i in range(steps + 1):
            t = i / steps
            a = t * turns * 2 * math.pi
            x = cx + round(r * math.cos(a))
            z = cz + round(r * math.sin(a))
            y = round(ytop - t * (ytop - ybot))
            if (x, y, z) != last:
                self.set(x, y, z, "lime_concrete")
                ox = cx + round((r + 1) * math.cos(a))
                oz = cz + round((r + 1) * math.sin(a))
                if (ox, oz) != (x, z):
                    self.set(ox, y + 1, oz, "white_concrete")
                last = (x, y, z)
        # the run-out west into the corner of the basin
        x, z = last[0], last[2]
        for k in range(1, 6):
            if (x - k, z) in self.basin:
                break
            self.set(x - k, ybot - 1 if k > 2 else ybot, z, "lime_concrete")

    def kiosk(self):
        x0, x1, z0, z1 = 2421, 2425, 477, 486
        cols = {(x, z) for x in range(x0, x1 + 1) for z in range(z0, z1 + 1) if (x, z) in self.writable}
        if len(cols) < 30:
            return
        edge = self.box(cols, D + 1, D + 5, "white_concrete")
        for (x, z) in cols:
            self.set(x, D + 6, z, "smooth_quartz")
        for z in range(z0 + 1, z1):
            self.set(x0, D + 3, z, "glass_pane")         # the serving hatch to the pool
            stripe = "red_wool" if z % 2 else "white_wool"
            self.set(x0 - 1, D + 5, z, stripe)            # the striped awning
            self.set(x0 - 2, D + 4, z, stripe)

    def west_stand(self):
        """Low concrete terraces along the basin's west side, parallel to it, rising away from the water."""
        for (x, z) in self.writable:
            if (x, z) in self.basin:
                continue
            u, v = uv(x, z)
            if not (1 <= u <= 60) or v > -3:
                continue
            n = math.ceil((-v - 3) / 2)
            if n < 1:
                continue
            if n > 5:
                if n == 6:
                    for y in range(D + 1, D + 7):
                        self.set(x, y, z, "white_concrete")
                    self.set(x, D + 7, z, "glass_pane")
                continue
            for y in range(D + 1, D + n):
                self.set(x, y, z, "white_concrete")
            front = math.ceil((-v - 3 - 1) / 2) < n     # the tier's front row: the seat
            self.set(x, D + n, z, "light_gray_concrete" if front and n % 2 == 1 else "smooth_quartz")

    # ---- 5 street life ---------------------------------------------------------------------------
    def palm(self, x, z, h, lean=(0, 0)):
        if not self.free(x, z):
            return
        for dx in (-1, 0, 1):
            for dz in (-1, 0, 1):
                if (dx or dz) and self.free(x + dx, z + dz):
                    self.set(x + dx, D + 1, z + dz, "smooth_stone_slab[type=bottom]")
        tx, tz = x, z
        for k in range(1, h + 1):
            if k == h // 2 + 1:
                tx, tz = tx + lean[0], tz + lean[1]
            self.set(tx, D + k, tz, "stripped_jungle_log")
        top = D + h
        leaf = "jungle_leaves[persistent=true]"
        self.set(tx, top + 1, tz, leaf)
        for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            for d, dy in ((1, 0), (2, 0), (3, -1), (4, -2)):
                self.set(tx + dx * d, top + dy, tz + dz * d, leaf)
        for dx, dz in ((1, 1), (-1, 1), (1, -1), (-1, -1)):
            for d, dy in ((1, 0), (2, -1), (3, -2)):
                self.set(tx + dx * d, top + dy, tz + dz * d, leaf)

    def group(self, x, z):
        """Three palms in an offset group, three heights, never in a row."""
        r = self.rng
        for (dx, dz), h in zip(((0, 0), (4 + r.randint(0, 1), 2), (1, 5 + r.randint(0, 1))),
                               r.sample([10, 12, 14], 3)):
            self.palm(x + dx, z + dz, h, lean=(r.choice((-1, 0, 1)), r.choice((-1, 0, 1))))

    def parasol(self, x, z, kind="smooth_quartz"):
        if not all(self.free(x + dx, z + dz, D + 5) for dx in (-1, 0, 1) for dz in (-1, 0, 1)):
            return
        if not self.free(x, z):
            return
        for y in range(D + 1, D + 5):
            self.set(x, y, z, "oak_fence")
        for dx in (-1, 0, 1):
            for dz in (-1, 0, 1):
                self.set(x + dx, D + 5, z + dz, f"{kind}_slab[type=top]")
        self.set(x, D + 6, z, f"{kind}_slab[type=bottom]")

    def lounger(self, x, z, towel):
        cells = [(x, z), (x + 1, z), (x + 2, z)]
        if not all(self.free(*c) for c in cells):
            return
        self.set(x, D + 1, z, "quartz_slab[type=bottom]")
        self.set(x + 1, D + 1, z, towel)
        self.set(x + 2, D + 1, z, "white_carpet")

    def lamp(self, x, z):
        if not self.free(x, z):
            return
        for y in range(D + 1, D + 6):
            self.set(x, y, z, "iron_bars")
        self.set(x, D + 6, z, "sea_lantern")
        self.set(x, D + 7, z, "smooth_stone_slab[type=bottom]")

    def flag(self, x, z):
        if not self.free(x, z):
            return
        for y in range(D + 1, D + 13):
            self.set(x, y, z, "iron_bars")
        for k in (1, 2, 3):
            if (x, z - k) in self.writable:
                self.set(x, D + 12, z - k, "red_wool")
                self.set(x, D + 11, z - k, "white_wool")

    def street(self):
        r = self.rng
        lane_w = (WID - 2) / LANES
        # east deck along the harbour side: two rows of loungers with parasols between, the edge
        # (hedges and flags) on the deck's outer line, lamps on the coping walk
        for k, u in enumerate(range(3, 98, 4)):
            x, z = xz(u, WID + 3)
            self.lounger(x, z, "light_blue_carpet" if k % 3 == 0 else "white_carpet")
            x, z = xz(u + 2, WID + 8)
            self.lounger(x, z, "white_carpet" if k % 4 else "red_carpet")
            if k % 2 == 0:
                x, z = xz(u + 2, WID + 5.5)
                self.parasol(x, z, "smooth_quartz" if k % 4 else "birch")
        for u in range(2, 99, 11):
            x, z = xz(u, WID + 1.6)
            self.lamp(x, z)
        # the harbour-side edge: for each deck row, the last writable column before the fence
        edge = {}
        for (x, z) in self.writable:
            if (x, z) in self.basin:
                continue
            u, v = uv(x, z)
            if v > WID + 2 and -2 < u < 104:
                if z not in edge or x > edge[z]:
                    edge[z] = x
        for z, x in sorted(edge.items()):
            u, _ = uv(x, z)
            slot = round(u) % 14
            if slot == 0:
                self.flag(x, z)
            elif 3 <= slot <= 11 and self.free(x, z):
                self.set(x, D + 1, z, "dark_oak_leaves[persistent=true]")
                if slot in (5, 6, 7, 8):
                    self.set(x, D + 2, z, "dark_oak_leaves[persistent=true]")
        # north deck: cafe tables with chairs under parasols in front of the pavilion
        for u in (-24, -17, -10):
            for v in range(4, 38, 8):
                x, z = xz(u, v + (2 if u == -17 else 0))
                if not self.free(x, z):
                    continue
                self.set(x, D + 1, z, "spruce_fence")
                self.set(x, D + 2, z, "spruce_pressure_plate")
                for dx, dz, f in ((1, 0, "west"), (-1, 0, "east"), (0, 1, "north"), (0, -1, "south")):
                    if self.free(x + dx, z + dz) and r.random() < 0.8:
                        self.set(x + dx, D + 1, z + dz, f"spruce_stairs[facing={f}]")
                if not self.occ(x, D + 5, z):
                    for y in (D + 3, D + 4):
                        self.set(x, y, z, "oak_fence")
                    for dx in (-1, 0, 1):
                        for dz in (-1, 0, 1):
                            self.set(x + dx, D + 5, z + dz, "smooth_quartz_slab[type=top]")
                    self.set(x, D + 6, z, "smooth_quartz_slab[type=bottom]")
        for u in range(-2, 100, 12):
            for v in (-1.6,):
                x, z = xz(u, v)
                self.lamp(x, z)
        for v in range(4, 38, 10):
            x, z = xz(-1.6, v)
            self.lamp(x, z)
        # palms in offset groups of three: the deck's corners, by the pavilion, by the kiosk
        for (u, v) in ((-14, -4), (-12, WID + 6), (52, WID + 9), (103, WID + 6)):
            x, z = xz(u, v)
            self.group(x, z)
        # the podium terrace: loungers in pairs and parasols, a planter row along the glass
        for (x, z) in sorted(getattr(self, "podium_cols", ())):
            if (x, z) in getattr(self, "upper_cols", ()) or self.occ(x, PODIUM_TOP + 1, z):
                continue
            if z == PODIUM_Z[0] + 2 and x % 4 == 0:
                for dz in (0, 1, 2):
                    if (x, z + dz) in self.podium_cols and not self.occ(x, PODIUM_TOP + 1, z + dz):
                        self.set(x, PODIUM_TOP + 1, z + dz, "white_carpet" if dz else "quartz_slab[type=bottom]")
            if z == PODIUM_Z[0] + 5 and x % 8 == 2:
                ok = all((x + dx, z + dz) in self.podium_cols and (x + dx, z + dz) not in self.upper_cols
                         for dx in (-1, 0, 1) for dz in (-1, 0, 1))
                if ok:
                    for y in range(PODIUM_TOP + 1, PODIUM_TOP + 5):
                        self.set(x, y, z, "oak_fence")
                    for dx in (-1, 0, 1):
                        for dz in (-1, 0, 1):
                            self.set(x + dx, PODIUM_TOP + 5, z + dz, "birch_slab[type=top]")

    # ---- clearing --------------------------------------------------------------------------------
    def clearing(self, final: dict) -> dict:
        out = {}
        for (x, z) in self.writable:
            for y, b in self.before.get((x, z), {}).items():
                if (x, y, z) in final:
                    continue
                if y > D:
                    out[(x, y, z)] = "air"
                elif b == "water" or b.startswith("water"):
                    out[(x, y, z)] = "stone"           # old water outside the new tub: sealed
        if PREVIOUS.exists():
            for (x, z), col in read_grid(PREVIOUS).items():
                if (x, z) not in self.writable:
                    continue
                for y in col:
                    if (x, y, z) not in final and y > D:
                        out[(x, y, z)] = "air"
        return out

    def run(self):
        steps = [("deck", self.deck), ("basin", self.basin_pass), ("tower", self.tower),
                 ("buildings", self.buildings), ("street", self.street)]
        self.rng = random.Random(1939)
        for _, f in steps:
            f()
        final = {k: v for k, v in self.cells.items()}
        self.cells = {}
        passes = []
        clear = self.clearing(final)
        self.rng = random.Random(1939)
        for n, (name, f) in enumerate(steps):
            if n == 0:
                self.cells.update(clear)
            f()
            passes.append((name, dict(self.cells)))
        assert passes[-1][1].keys() >= final.keys()
        return passes, final, len(clear)


def write_grid(name: str, cells: dict, title: str) -> Path:
    W, H, D_ = XMAX - XMIN + 1, YMAX - YMIN + 1, ZMAX - ZMIN + 1
    kinds = sorted(set(cells.values()))
    chars = [c for c in "abcefhijklmnopqrtuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789*+=-_/|<>^%&@$?;,'`()[]{}"]
    chars += [chr(n) for n in range(0xC0, 0x250) if chr(n).isalpha()]
    pal, rev = {}, {}
    for k in kinds:
        ch = "." if k == "air" else chars.pop(0)
        pal[ch] = k
        rev[k] = ch
    layers = []
    for l in range(H):
        y = YMIN + l
        rows = []
        for f in range(D_):
            z = ZMIN + f
            row = [" "] * W
            for i in range(W):
                b = cells.get((XMAX - i, y, z))
                if b is not None:
                    row[i] = rev[b]
            rows.append("".join(row).rstrip())
        while rows and not rows[-1]:
            rows.pop()
        layers.append(rows)
    while layers and not layers[-1]:
        layers.pop()
    p = OUT / f"{name}.grid.json"
    p.write_text(json.dumps({"name": title, "origin": list(AT), "facing": "south",
                             "size": [W, H, D_], "palette": pal, "layers": layers}, separators=(",", ":")))
    return p


def main():
    pool = Pool()
    passes, final, cleared = pool.run()
    prev: dict = {}
    lines = []
    for n, (name, snap) in enumerate(passes, 1):
        diff = {k: v for k, v in snap.items() if prev.get(k) != v}
        p = write_grid(f"pool_{n}_{name}", diff, f"Stade Nautique Rainier III: {name}")
        lines.append(f"{p.name} {len(diff)}")
        prev = snap
    allp = write_grid("pool_all", final, "Stade Nautique Rainier III")
    lines.append(f"{allp.name} {len(final)}")
    print(f"pool: {len(pool.writable)} columns writable, basin {len(pool.basin)}, kit columns "
          f"{len(pool.kit)}, cleared {cleared}; " + ", ".join(lines)
          + f"; put --at {AT[0]} {AT[1]} {AT[2]} --facing south")


if __name__ == "__main__":
    main()
