#!/usr/bin/env python3
"""Chapelle Sainte-Devote (Monaco, the church that names Turn 1) at 1 block = 0.5 m, from the IGN LiDAR scan.

    PYTHONPATH=app python3 app/generators/circuits/monaco05/landmarks/sainte_devote.py

Reads app/out/circuit/monaco05/landmarks/sainte_devote_scan.json (ground and LiDAR surface per column,
the OSM outline, the track strip), the cube of the site as it stood (app/out/sainte_devote_before.grid.json,
from `bridge cube --at 2223 -5 -204 --facing south --size 81 42 65 --name sainte_devote_before`), the
previous version if one was put (app/out/sainte_devote_all.grid.json, read before it is rewritten) and
the columns the race-day kit holds (generators/circuit/raceday.py's own plan, cached in
app/out/sainte_devote_kit_cols.json). Writes four grids to app/out/, one per pass, all for

    python3 -m bridge put app/out/sainte_devote_<n>_<pass>.grid.json --at 2223 -5 -204 --facing south \
        --say "Chapelle Sainte-Devote: <pass>" --by rizzial

1 body      the old extruded shell inside the outline cleared; a stone-brick plinth two high with a
            quartz cap, ochre (smooth sandstone) walls with quartz pilasters every 3 m; three sections
            of different heights, all on the OSM outline in the chapel's own frame (38 degrees off the
            grid): the nave (ridge 15.5 m up), the choir behind it a block taller (the scan's step),
            lean-to aisles either side and the low sacristy at the back; terracotta (brick) roofs at
            the scan's pitch, half a block a block, every edge trimmed in quartz with a quartz
            under-slab so the eave is two thick
2 front     the raised front: a pediment rising above the nave roof to the scan's 12 m peak with a
            quartz raking edge and a cornice across its base, pilasters full height; the campanile
            where the scan has it (front right, 3 m square, 13 m to the cornice, 15 m to the tip): quartz corner posts,
            a string course, the belfry open through all four faces, a projecting cornice and a red
            pyramid roof
3 details   the feature, the rose window (8 sectors of orange and red glass round a yellow eye, quartz
            spokes and ring, warm shroomlight behind so it glows from the track) over the arched west door; the entrance porch built out on quartz columns
            with its own little gable; arched aisle windows in every bay with a quartz hood and sill;
            the bell in the belfry; crosses on the pediment and the tower
4 forecourt the parvis where the procession starts: grey paving in a 1 m check inside a stone-brick
            border, a step up to the porch, two lamp posts, flower beds either side of the porch,
            leaves along the foot of the walls between the pilasters

Grid columns run east to west (x = 2263 - column), rows north to south (z = -204 + row), layers up from
y -5. Nothing is written in a track-strip column or a column of the race-day kit.

Technique: Rizzial's (purpose and one feature first, a footprint of exact sections, a plinth and a
post rhythm, a roof built from one profile with a trim of a second material and an under-eave row,
every window framed, plants at the foot of the walls), applied to the chapel as the scan and photos
show it. Sources: IGN LiDAR HD (Etalab Open Licence 2.0), IGN aerial photos (IGN-F / Geoportail,
Etalab), OpenStreetMap outline and tags (ODbL).
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

APP = Path(__file__).resolve().parents[4]
sys.path[:0] = [str(APP), str(APP / "generators")]

SCAN = APP / "out/circuit/monaco05/landmarks/sainte_devote_scan.json"
OUT = APP / "out"
BEFORE = OUT / "sainte_devote_before.grid.json"
PREVIOUS = OUT / "sainte_devote_all.grid.json"
KITCACHE = OUT / "sainte_devote_kit_cols.json"
STRIPMASK = APP / "out/circuit/monaco05/strip_mask.json"

XMIN, XMAX, YMIN, YMAX, ZMIN, ZMAX = 2183, 2263, -5, 36, -204, -140
AT = ((XMIN + XMAX) // 2, YMIN, ZMIN)

S = json.loads(SCAN.read_text())
OUTLINE = [tuple(p) for p in S["outline_blocks"][0]]
# corners of the outline: A (front-left), B (front-right... in plan), see below
_A, _B, _C, _D = OUTLINE[0], OUTLINE[1], OUTLINE[3], OUTLINE[4]   # 2192,-179 / 2232,-148 / 2249,-170 / 2211,-200
FRONT = ((_B[0] + _C[0]) / 2, (_B[1] + _C[1]) / 2)                  # the south-east end: the west front
BACK = ((_A[0] + _D[0]) / 2, (_A[1] + _D[1]) / 2)
LEN = math.dist(FRONT, BACK)
U = ((BACK[0] - FRONT[0]) / LEN, (BACK[1] - FRONT[1]) / LEN)       # front -> back
V = (-U[1], U[0])
if ((_C[0] - FRONT[0]) * V[0] + (_C[1] - FRONT[1]) * V[1]) < 0:
    V = (U[1], -U[0])                                                  # +v toward the tower side

FLOOR = -1          # floor block; the forecourt is at -2
NAVE_END = 36.0     # choir from here back, a block taller
HALF = 9.75         # nave walls' outer face
NE_OUT, SW_OUT = 14.0, 12.5
POSTS = [1.0 + 6 * i for i in range(9)]       # pilasters every 3 m along u
TOWER = (8.5, 8.0)  # tower centre (u, v), half-size 3
WALL = "smooth_sandstone"
TRIM = "smooth_quartz"
TOPSLAB = "smooth_quartz_slab[type=top]"
ROOF = "bricks"
ROOFSLAB = "brick_slab[type=bottom]"
BASE = "stone_bricks"
POST = "quartz_pillar[axis=y]"


def uv(x, z):
    px, pz = x + 0.5 - FRONT[0], z + 0.5 - FRONT[1]
    return px * U[0] + pz * U[1], px * V[0] + pz * V[1]


def pip(x, z, poly):
    c = False
    for i in range(len(poly) - 1):
        x1, z1 = poly[i]
        x2, z2 = poly[i + 1]
        if (z1 > z) != (z2 > z) and x < x1 + (z - z1) * (x2 - x1) / (z2 - z1):
            c = not c
    return c


def kit_columns() -> set:
    if KITCACHE.exists():
        return {tuple(c) for c in json.loads(KITCACHE.read_text())}
    sys.path.insert(0, str(APP / "generators/circuit"))
    import raceday  # noqa: E402
    cells = raceday.Kit("monaco05", "monaco.osm.json").build()
    cols = sorted({(x, z) for (x, y, z), b in cells.items()
                   if b != "air" and XMIN - 2 <= x <= XMAX + 2 and ZMIN - 2 <= z <= ZMAX + 2})
    KITCACHE.write_text(json.dumps(cols))
    return set(cols)


def read_grid(path: Path) -> dict:
    """(x, z) -> {y: block} for every non-air cell of a south-facing grid at AT."""
    g = json.loads(path.read_text())
    pal = g["palette"]
    x0 = AT[0] + (g["size"][0] - 1) // 2
    out: dict = {}
    for l, layer in enumerate(g["layers"]):
        for f, row in enumerate(layer):
            for i, ch in enumerate(row):
                b = pal.get(ch, "air") if ch != " " else "air"
                if b not in ("air", "cave_air", "void_air"):
                    out.setdefault((x0 - i, ZMIN + f), {})[YMIN + l] = b
    return out


# ---- sections, as data: (name, u0, u1, v0, v1) and their roofs -----------------------------------------
def roof_top(sec, u, v):
    """Roof top surface (half-block steps) of a section at (u, v)."""
    a = abs(v)
    if sec == "nave":
        t = 16 - a / 2
    elif sec == "choir":
        t = 17 - a / 2
    elif sec == "aisle":
        t = 10.5 - (a - HALF) / 2
    else:                                  # sacristy: low and flat
        t = 8
    return math.floor(t * 2) / 2


def section(u, v, grow=0.0):
    """Which section holds (u, v); grow widens the sides and back (the overhang), never the front."""
    if -0.75 <= u <= LEN + grow and abs(v) <= HALF + grow:
        return "nave" if u < NAVE_END else "choir"
    if 1.0 <= u <= 46.0 + grow and (HALF < v <= NE_OUT + grow or -SW_OUT - grow <= v < -HALF):
        return "aisle"
    return None


class Chapel:
    def __init__(self):
        self.before = read_grid(BEFORE)
        self.prev = read_grid(PREVIOUS) if PREVIOUS.exists() else {}
        strip = {tuple(map(int, k.split(","))) for k in json.loads(STRIPMASK.read_text())}
        x1, z1 = S["x1"], S["z1"]
        for r, row in enumerate(S["track"]):
            for c, t in enumerate(row):
                if t:
                    strip.add((x1 + c, z1 + r))
        self.blocked = strip | kit_columns()
        self.cols = {}                     # (x, z) -> (u, v)
        for x in range(XMIN, XMAX + 1):
            for z in range(ZMIN, ZMAX + 1):
                self.cols[(x, z)] = uv(x, z)
        self.foot = {(x, z) for (x, z) in self.cols if pip(x + 0.5, z + 0.5, OUTLINE)}
        self.cells: dict = {}

    def set(self, x, y, z, b):
        if (x, z) in self.blocked or not (XMIN <= x <= XMAX and ZMIN <= z <= ZMAX and YMIN <= y <= YMAX):
            return
        self.cells[(x, y, z)] = b

    def sec(self, u, v):
        s = section(u, v)
        if s is None and u > LEN - 1 and -13 <= v <= 6:
            return "sacristy"
        return s

    def body(self, x, z):
        u, v = self.cols[(x, z)]
        s = self.sec(u, v)
        if s == "sacristy" and (x, z) not in self.foot:
            return None
        return s

    def is_wall(self, x, z):
        if self.body(x, z) is None:
            return False
        u, v = self.cols[(x, z)]
        for du, dv in ((1.5, 0), (-1.5, 0), (0, 1.5), (0, -1.5)):
            uu, vv = u + du, v + dv
            px = FRONT[0] + uu * U[0] + vv * V[0] - 0.5
            pz = FRONT[1] + uu * U[1] + vv * V[1] - 0.5
            s = self.sec(uu, vv)
            if s is None or (s == "sacristy" and not pip(px + 0.5, pz + 0.5, OUTLINE)):
                return True
        return False

    def ground(self, x, z, top=2):
        """Top solid ground block of the site as it stood (leaves and logs are not ground)."""
        col = self.before.get((x, z), {})
        for y in range(top, YMIN - 1, -1):
            b = col.get(y)
            if b and "leaves" not in b and "log" not in b and "glass" not in b:
                return y, b
        return None, None

    # ---- pass 1: body and roofs --------------------------------------------------------------------
    def pass_body(self):
        for (x, z), (u, v) in self.cols.items():
            s = self.body(x, z)
            if s is None:
                # overhang: sides and back, one block
                g = section(u, v, grow=1.2)
                if g is not None and u > 0.5:
                    t = roof_top(g, u, v)
                    yt = math.floor(t - 0.5) if t != int(t) else int(t) - 1
                    self.set(x, yt, z, TRIM if t == int(t) else "smooth_quartz_slab[type=bottom]")
                    self.set(x, yt - 1, z, TOPSLAB)
                continue
            t = roof_top(s, u, v)
            wall = self.is_wall(x, z)
            if t == int(t):
                ytop = int(t) - 1
                self.set(x, ytop, z, ROOF)
            else:
                ytop = int(math.floor(t))
                self.set(x, ytop, z, ROOFSLAB)
                self.set(x, ytop - 1, z, ROOF)
            self.set(x, FLOOR, z, "spruce_planks" if not wall else BASE)
            if wall:
                for y in range(FLOOR, ytop - (0 if t == int(t) else 1)):
                    b = BASE if y <= 0 else TRIM if y == 1 else WALL
                    if y > 1 and s != "sacristy" and abs(u) > 1.0 and u < LEN - 1.0 and \
                            any(abs(u - p) < 0.75 for p in POSTS):
                        b = POST
                    self.set(x, y, z, b)
                # ridge and gable-end trim: the top of a wall column is quartz where the roof's edge is
                if u > LEN - 1.6 or u < 1.6:
                    self.set(x, ytop, z, TRIM if t == int(t) else "smooth_quartz_slab[type=bottom]")
            else:
                for y in range(FLOOR + 1, ytop - (0 if t == int(t) else 1)):
                    self.set(x, y, z, "air")

    # ---- pass 2: the raised front and the campanile ------------------------------------------------
    def pass_front(self):
        for (x, z), (u, v) in self.cols.items():
            if self.body(x, z) in ("nave",) and u < 0.75 and abs(v) <= HALF:
                peak = 22 - int(round(abs(v)))
                for y in range(FLOOR, peak + 1):
                    b = BASE if y <= 0 else TRIM if y in (1, 12) else WALL
                    if any(abs(abs(v) - p) < 0.6 for p in (4.5, 9.2)) and 1 < y < 12:
                        b = POST
                    self.set(x, y, z, b)
                self.set(x, peak, z, TRIM)
                self.set(x, peak - 1, z, TRIM if abs(v) > 0.6 else WALL)
            if -1.6 <= u < -0.75 and abs(v) <= HALF + 0.5:
                self.set(x, 12, z, TOPSLAB)          # cornice ledge across the pediment's base
                peak = 22 - int(round(abs(v)))
                self.set(x, peak, z, "smooth_quartz_slab[type=bottom]")   # raking edge, one out
        tu, tv = TOWER
        for (x, z), (u, v) in self.cols.items():
            du, dv = u - tu, v - tv
            m = max(abs(du), abs(dv))
            if m <= 3.0:
                corner = abs(du) > 2.0 and abs(dv) > 2.0
                for y in range(FLOOR, 25):
                    if m <= 1.9 and y < 20:
                        if y > 18:
                            self.set(x, y, z, "spruce_planks")   # bell-chamber floor
                        continue
                    b = BASE if y <= 0 else TRIM if y in (1, 12, 20) else POST if corner else WALL
                    if 21 <= y <= 23 and not corner and (abs(du) <= 1.0 or abs(dv) <= 1.0) and m > 0.6:
                        b = "air"
                    if y == 24 and not corner and (abs(du) <= 0.5 or abs(dv) <= 0.5) and m > 1.9:
                        b = "air"
                    if 21 <= y <= 23 and m <= 0.6:
                        b = "air"
                    self.set(x, y, z, b)
                self.set(x, 25, z, TRIM)
            if 3.0 < m <= 3.9:
                self.set(x, 25, z, TOPSLAB)                 # the cornice, projecting
            if 3.0 < m <= 3.6:
                self.set(x, 20, z, TOPSLAB)                 # ledge under the belfry
            for y, lim in ((26, 3.6), (27, 2.7), (28, 1.7), (29, 0.7)):
                if m <= lim:
                    self.set(x, y, z, ROOF)                 # the red pyramid
            if 3.0 < m <= 3.6:
                self.set(x, 26, z, "brick_slab[type=bottom]")

    # ---- pass 3: openings and the rose window --------------------------------------------------------
    def window_cell(self, x, z, u, v):
        for p in POSTS[:-1]:
            c = p + 3
            if c > 46 or (c < 12 and v > 0):       # no NE window behind the tower
                continue
            du = abs(u - c)
            if du <= 1.6:
                return du
        return None

    def pass_details(self):
        tu, tv = TOWER
        for (x, z), (u, v) in self.cols.items():
            s = self.body(x, z)
            # aisle windows: arched, quartz hood, sill one out
            if s == "aisle" and self.is_wall(x, z) and 1.6 < u < 46:
                du = self.window_cell(x, z, u, v)
                if du is not None:
                    glass = "light_blue_stained_glass"
                    if du <= 1.0:
                        for y in range(2, 6):
                            self.set(x, y, z, glass)
                    if du <= 0.5:
                        self.set(x, 6, z, glass)
                        self.set(x, 7, z, TRIM)
                    elif du <= 1.5:
                        self.set(x, 6, z, TRIM)
            if s is None and 1.6 < u < 46 and (NE_OUT + 0.75 < v <= NE_OUT + 1.6 or -SW_OUT - 1.6 <= v < -SW_OUT - 0.75):
                du = self.window_cell(x, z, u, v)
                if du is not None and du <= 1.0:
                    self.set(x, 1, z, TOPSLAB)
            # the west front: door, rose window, porch
            if s == "nave" and u < 0.75:
                av = abs(v)
                for y in range(0, 4):
                    if av <= 1.5:
                        self.set(x, y, z, "dark_oak_planks")
                    elif av <= 2.5:
                        self.set(x, y, z, POST)
                if av <= 2.5:
                    self.set(x, 4, z, "dark_oak_planks" if av <= 1.0 else TRIM)
                    self.set(x, 5, z, TRIM)
                for y in range(11, 20):
                    r = math.hypot(v, y - 15.5)
                    if r < 1.2:
                        self.set(x, y, z, "yellow_stained_glass")
                    elif r < 2.6:
                        a = int(((math.atan2(y - 15.5, v) + math.pi) / (2 * math.pi)) * 8 + 0.5) % 8
                        spoke = abs(v) < 0.5 or abs(y - 15.5) < 0.6
                        self.set(x, y, z, TRIM if spoke else
                                 "orange_stained_glass" if a % 2 else "red_stained_glass")
                    elif r < 3.5:
                        self.set(x, y, z, TRIM)
                # cross on the pediment
                if av < 0.55:
                    for y in (23, 24, 25, 26):
                        self.set(x, y, z, TRIM)
                elif av < 1.6:
                    self.set(x, 25, z, TRIM)
            if s == "nave" and 0.75 <= u < 1.9:
                for y in range(12, 20):
                    if math.hypot(v, y - 15.5) < 2.6:
                        self.set(x, y, z, "shroomlight")            # the rose glows from inside
            # porch built out, its own gable
            if -3.75 <= u < -0.75 and abs(v) <= 3.75:
                col = abs(u + 3.0) < 0.75 and abs(abs(v) - 3.0) < 0.75
                self.set(x, FLOOR, z, "smooth_stone")
                for y in range(0, 5):
                    self.set(x, y, z, POST if col else "air")
                self.set(x, 5, z, TRIM)
                t = 7.5 - abs(v) / 2
                t = math.floor(t * 2) / 2
                edge = abs(v) > 3.0 or u < -3.2
                if t == int(t):
                    self.set(x, int(t) - 1, z, TRIM if edge else ROOF)
                    for y in range(6, int(t) - 1):
                        self.set(x, y, z, WALL if u < -3.2 else ROOF)
                else:
                    self.set(x, int(t), z, "smooth_quartz_slab[type=bottom]" if edge else ROOFSLAB)
                    for y in range(6, int(t)):
                        self.set(x, y, z, WALL if u < -3.2 else ROOF)
                if abs(v) < 0.55 and u < -3.2:
                    self.set(x, 8, z, TRIM)
            # bell and the tower's cross
            du, dv = u - tu, v - tv
            if max(abs(du), abs(dv)) <= 0.6:
                self.set(x, 23, z, "bell[attachment=ceiling,facing=north]")
                for y in (30, 31, 32):
                    self.set(x, y, z, TRIM)
            elif abs(dv) < 0.6 and abs(du) < 1.6:
                self.set(x, 31, z, TRIM)

    # ---- pass 4: the forecourt ---------------------------------------------------------------------
    def pass_forecourt(self):
        flowers = ["poppy", "oxeye_daisy", "red_tulip", "allium"]
        for (x, z), (u, v) in self.cols.items():
            if self.body(x, z) is not None:
                continue
            gy, gb = self.ground(x, z)
            clear_above = all(self.before.get((x, z), {}).get(y) in (None,) for y in range(-1, 3))
            # parvis
            if -11.0 <= u < -0.75 and abs(v) <= 11.0 and gy is not None and -3 <= gy <= -2 and clear_above:
                porch = u >= -3.75 and abs(v) <= 3.75
                if porch:
                    continue
                border = abs(v) > 10.0 or u < -10.0
                if border:
                    b = BASE
                else:
                    b = "polished_andesite" if (math.floor(u / 2) + math.floor(v / 2)) % 2 else "smooth_stone"
                self.set(x, -2, z, b)
                if gy == -3:
                    self.set(x, -3, z, "stone")
                if -4.75 <= u < -3.75 and abs(v) <= 3.75:
                    self.set(x, -1, z, "stone_brick_slab[type=bottom]")     # the step up to the porch
                elif -1.6 <= u < -0.75 and 4.6 < abs(v) <= 8.5:
                    self.set(x, -1, z, "coarse_dirt")                        # flower bed under the front
                    k = int(abs(v) * 2 + (v > 0)) % len(flowers)
                    self.set(x, 0, z, flowers[k])
                elif -2.6 <= u < -1.6 and 4.6 < abs(v) <= 8.6:
                    self.set(x, -1, z, "stone_brick_slab[type=bottom]")      # the bed's kerb
                elif abs(u + 7.5) < 0.6 and abs(abs(v) - 6.5) < 0.6:
                    for y in (-1, 0, 1):
                        self.set(x, y, z, "stone_brick_wall")
                    self.set(x, 2, z, "lantern")
                continue
            # leaves at the foot of the side walls, between the pilasters
            side = (NE_OUT + 0.75 < v <= NE_OUT + 1.7 or -SW_OUT - 1.7 <= v < -SW_OUT - 0.75
                    or (u > LEN + 0.7 and u <= LEN + 1.7 and abs(v) <= HALF))
            if side and 1.0 < u < LEN + 2 and gy is not None and -3 <= gy <= 0 and \
                    all(self.before.get((x, z), {}).get(y) is None for y in range(gy + 1, gy + 3)):
                if all(abs(u - p) > 1.0 for p in POSTS):
                    self.set(x, gy + 1, z, "flowering_azalea_leaves[persistent=true]"
                             if int(u) % 5 == 0 else "azalea_leaves[persistent=true]")

    # ---- clearing and passes -----------------------------------------------------------------------
    def clearing(self, final: dict) -> dict:
        out = {}
        cols = set(self.foot) | {(x, z) for (x, y, z) in final} | set(self.prev)
        for (x, z) in cols:
            if (x, z) in self.blocked:
                continue
            u, v = self.cols[(x, z)]
            inside = (x, z) in self.foot or self.body(x, z) is not None
            for src in (self.before, self.prev):
                for y, b in src.get((x, z), {}).items():
                    if (x, y, z) in final:
                        continue
                    if src is self.prev and y < FLOOR:
                        out[(x, y, z)] = self.before.get((x, z), {}).get(y, "air")
                    elif inside and y >= FLOOR or src is self.prev:
                        out[(x, y, z)] = "air"
        return out

    def run(self):
        steps = [("body", self.pass_body), ("front", self.pass_front),
                 ("details", self.pass_details), ("forecourt", self.pass_forecourt)]
        for _, f in steps:
            f()
        final = dict(self.cells)
        self.cells = {}
        clear = self.clearing(final)
        passes = []
        for n, (name, f) in enumerate(steps):
            if n == 0:
                self.cells.update(clear)
            f()
            passes.append((name, dict(self.cells)))
        return passes, final, len(clear)


def write_grid(name: str, cells: dict, title: str) -> Path:
    W, H, D_ = XMAX - XMIN + 1, YMAX - YMIN + 1, ZMAX - ZMIN + 1
    kinds = sorted(set(cells.values()))
    chars = list("abcefhijklmnopqrtuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789*+=-_/|<>^%&@$?;,'`()[]{}")
    chars += [chr(n) for n in range(0xC0, 0x250) if chr(n).isalpha()]
    pal, rev = {}, {}
    for k in kinds:
        ch = "." if k == "air" else chars.pop(0)
        pal[ch] = k
        rev[k] = ch
    layers = []
    for l in range(H):
        rows = []
        for f in range(D_):
            row = [" "] * W
            for i in range(W):
                b = cells.get((XMAX - i, YMIN + l, ZMIN + f))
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
    ch = Chapel()
    passes, final, cleared = ch.run()
    prev: dict = {}
    lines = []
    for n, (name, snap) in enumerate(passes, 1):
        diff = {k: v for k, v in snap.items() if prev.get(k) != v}
        p = write_grid(f"sainte_devote_{n}_{name}", diff, f"Chapelle Sainte-Devote: {name}")
        lines.append(f"{p.name} {len(diff)}")
        prev = snap
    allp = write_grid("sainte_devote_all", final, "Chapelle Sainte-Devote")
    lines.append(f"{allp.name} {len(final)}")
    print(f"sainte_devote: frame {LEN:.1f} blocks long, {len(ch.foot)} outline columns, kit columns "
          f"{len(ch.blocked & set(ch.cols))} blocked, cleared {cleared}; " + ", ".join(lines)
          + f"; put --at {AT[0]} {AT[1]} {AT[2]} --facing south")


if __name__ == "__main__":
    main()
