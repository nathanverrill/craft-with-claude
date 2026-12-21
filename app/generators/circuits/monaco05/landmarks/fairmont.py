#!/usr/bin/env python3
"""Fairmont Monte Carlo (ex Loews, 1973-75) over the tunnel, with the Grand Hotel hairpin, at 1 block = 0.5 m.

    PYTHONPATH=app python3 app/generators/circuits/monaco05/landmarks/fairmont.py

Reads app/out/circuit/monaco05/landmarks/fairmont_scan.json (LiDAR surface and ground per column, the OSM
outline with its two holes, the track strip and tunnel), the IGN aerial photo tiles it names, the tunnel's
own dressing (app/out/circuit/monaco05/tunnel_cells.json) and the cube of the box as it was before this
build (app/out/fairmont_original.grid.json, from `bridge cube`, taken once), and writes one grid per pass to
app/out/, each for

    python3 -m bridge put app/out/fairmont_<n>_<pass>.grid.json --at 3665 -16 -815 --facing south \
        --say "Fairmont Monte Carlo and the hairpin: <pass>" --by keralis

1 massing   the plan: the OSM footprint (no strip column, nothing at or below the tunnel's roof) with
            three roof levels from the scan, snapped and smoothed so every step is a clean line: the
            sea podium (deck y 26), the ring round the courtyards (roof y 50, level with the Avenue des
            Spelugues) and the main block (roof y 56); the old extruded shell cleared; plain skin
            and floor lines every storey (6 blocks = 3 m); the sea front terraced from the sea wall to
            the roof, a storey a tier, each SEA_STEP blocks behind the one below; the stubs left
            standing in the sea in front (from app/out/fairmont_seastrip.grid.json) cleared
2 facades   the continuous balcony bands that make the hotel: on every face a white slab-and-parapet
            band, the balcony behind it and bronze glazing two blocks back, the rooms behind blocked
            dark with a few lit; the bands run unbroken round the zig-zag sea front, down the podium
            to the sea wall and over the tunnel's mouths; a white quartz crown on the two high roofs
3 roofs     roof colours from the IGN photo (grey gravel, the terracotta walkway on the ring, white
            decks), the two hexagonal courtyard roofs with their six-pointed star pattern painted from
            the photo, the Nikki Beach pool with its deck and loungers, plant rooms, vents and lift
            overruns on the main roof
4 hairpin   the frontage on the hairpin: the two-storey glazed lobby on the north-west face, the glass
            canopy over the drop-off, entrance steps, lamps along the forecourt
5 life      palms and bushes in offset groups on the forecourt, the terraces and the courtyards,
            pots on the sea deck, uplights along the parapets, and a planter line of azalea (flowering
            in drifts, a sprig hanging into the opening below) on every sea terrace's edge

Grid columns run east to west (x = 3790 - column), rows north to south (z = -815 + row), layers up from
y -16. Never a block in a strip column (track 1) at any height; in a tunnel column (track 2) only above
track_top_y; nothing solid within 4 blocks beyond a tunnel opening at the opening's height; the tunnel's
dressing cells are never touched.

Technique: Keralis's (city-scale planning, facades first, one repeated unit - here the storey band -
copied round the whole building, then roofs and street life), applied to the Fairmont as the scan and
photos show it.
Sources: IGN LiDAR HD (Etalab Open Licence 2.0), IGN aerial photos (IGN-F / Geoportail, Etalab),
OpenStreetMap outline and tags (ODbL, way 2093796).
"""
from __future__ import annotations

import colorsys
import math
import json
import struct
import subprocess
import sys
from collections import deque
from pathlib import Path

APP = Path(__file__).resolve().parents[4]
SCAN = APP / "out/circuit/monaco05/landmarks/fairmont_scan.json"
PHOTO = APP / "out/circuit/monaco05/landmarks/fairmont_photo"
TUNNEL = APP / "out/circuit/monaco05/tunnel_cells.json"
OUT = APP / "out"
ORIGINAL = OUT / "fairmont_original.grid.json"   # the box before this build, taken once with bridge cube
PREVIOUS = OUT / "fairmont_all.grid.json"        # the design in the world now: cells it set and we drop are cleared

# the build's box (world): x 3540..3790 (251, odd), y -16..79, z -815..-415
XMIN, XMAX, YMIN, YMAX, ZMIN, ZMAX = 3540, 3790, -16, 79, -815, -415
AT = ((XMIN + XMAX) // 2, YMIN, ZMIN)

STOREY = 6          # 3 m floor to floor
FLOOR0 = 2          # floor slabs at y = 2 (mod 6): ... -10, -4, 2, 8, 14, 20, 26, 32, 38, 44, 50, 56
DECK, RING, MAIN = 26, 50, 56   # the three roof levels the scan shows (27, 48-51, 55-57)
# the sea front is terraced from the sea wall to the roof: a storey a tier, each tier SEA_STEP blocks
# behind the one below (DrDonut round 4: "step each floor back 1 or 2 blocks"); the first terrace is at
# SEA_FIRST, the next at every floor line above it, and no tier goes below the column's own base
SEA_STEP = 2
SEA_FIRST = -4
SEA_X = 3690        # the sea lies east of this
STUB_FLUID = {"air", "cave_air", "water", "bubble_column", "kelp", "kelp_plant", "seagrass", "tall_seagrass"}
SEASTRIP = OUT / "fairmont_seastrip.grid.json"   # bridge cube --at 3740 -16 -815 --facing south --size 101 12 401
TUNNEL_SAFE = 13    # the tunnel's roof (track_top_y): nothing at or below it in a tunnel column
SEAWALL = -14       # the sea wall's top at the water's edge (sea level y -16)
LAMP_STEP = 12      # lamps on the forecourt, on this grid
OPEN_CLEAR = 4      # blocks kept clear beyond a tunnel opening

# the old extruded shell's blocks (the buildings script), cleared inside the footprint
SHELL = {"smooth_quartz", "smooth_sandstone", "smooth_stone", "light_gray_stained_glass_pane",
         "white_terracotta", "light_gray_concrete", "glass", "deepslate_tiles", "smooth_quartz_slab",
         "calcite", "jungle_leaves[persistent=true]", "jungle_log[axis=y]"}

# palette: white 1970s concrete bands, bronze glass, dark rooms behind
# never the track's reserved blocks (app/generators/track_blocks.json: white_concrete is the track's paint)
SLAB = "quartz_block"
BAND = "smooth_quartz"
CAP = "smooth_quartz_slab[type=bottom]"
BALC = "smooth_quartz_slab[type=bottom]"
GLASS = "brown_stained_glass_pane"
GLASS2 = "gray_stained_glass_pane"
ROOM = "black_terracotta"
LIT = "ochre_froglight"
CURTAIN = "white_wool"
RAIL = "white_stained_glass_pane"
PART = "calcite"   # the wall between two rooms' balconies
BAY = 8                   # a room's width along the face: 4 m
ROOF = "light_gray_concrete"

# the courtyards (OSM: the north hole; the south hexagon the outline wraps round) and the roof pool
N_COURT = [(3594, -643), (3628, -682), (3668, -679), (3704, -608), (3679, -582), (3621, -587)]
S_COURT = [(3581, -550), (3650, -542), (3662, -511), (3622, -459), (3578, -465), (3562, -507)]
POOL = [(3693, -728), (3698, -717), (3700, -722), (3707, -720), (3727, -745), (3720, -762), (3716, -762),
        (3695, -739), (3697, -734)]


# the hexagons' three edge directions (measured on the OSM courtyard outline: 4.5, 63.5 and 132.5 degrees
# from east, z south) and the lattice of lines along them that the roof steps snap to
EDGE_DEG = (4.5, 63.5, 132.5)
NORMALS = [(-math.sin(math.radians(a)), math.cos(math.radians(a))) for a in EDGE_DEG]
LATTICE = 7


def star_class(hexa, x, z) -> str:
    """The courtyard roof's pattern, drawn on its own hexagon: a planted border, a six-pointed star
    (two triangles through the hexagon's corners) outlined in white bands with white rays from the
    centre to its points and a small white hexagon at the centre, on light stone."""
    cx = sum(p[0] for p in hexa) / len(hexa)
    cz = sum(p[1] for p in hexa) / len(hexa)

    def scaled(k):
        return [(cx + (px - cx) * k, cz + (pz - cz) * k) for px, pz in hexa]
    if not inside(scaled(STAR_BORDER), x, z):
        return "green"
    rad = sum(math.hypot(px - cx, pz - cz) for px, pz in hexa) / len(hexa)
    pts = scaled(STAR_REACH)
    k_in = STAR_REACH - STAR_LINE / rad
    inner = scaled(k_in)
    tri = lambda q, i: [q[i], q[(i + 2) % 6], q[(i + 4) % 6]]
    in_star = inside(tri(pts, 0), x, z) or inside(tri(pts, 1), x, z)
    in_core = inside(tri(inner, 0), x, z) or inside(tri(inner, 1), x, z)
    if in_star and not in_core:
        return "white"
    if inside(scaled(STAR_HUB / rad), x, z):
        return "white" if not inside(scaled((STAR_HUB - STAR_LINE) / rad), x, z) else "beige"
    for px, pz in pts:                       # the rays
        vx, vz = px - cx, pz - cz
        L = math.hypot(vx, vz)
        t = ((x - cx) * vx + (z - cz) * vz) / (L * L)
        if 0 <= t <= 1 and abs((x - cx) * vz - (z - cz) * vx) / L < STAR_LINE / 2:
            return "white"
    return "beige"


STAR_BORDER = 0.84   # the pattern fills the hexagon to this fraction; outside it, planting
STAR_REACH = 0.78    # the star's points reach this fraction of the way to the hexagon's corners
STAR_LINE = 2.5      # white band width, blocks
STAR_HUB = 7         # the centre hexagon's radius, blocks


def h32(*a) -> int:
    n = 2166136261
    for v in a:
        n = ((n ^ (v & 0xFFFFFFFF)) * 16777619) & 0xFFFFFFFF
    n ^= n >> 15
    n = (n * 2246822519) & 0xFFFFFFFF
    return n ^ (n >> 13)


def inside(poly, x, z) -> bool:
    c = False
    j = len(poly) - 1
    for i in range(len(poly)):
        xi, zi = poly[i]
        xj, zj = poly[j]
        if (zi > z) != (zj > z) and x < (xj - xi) * (z - zi) / (zj - zi) + xi:
            c = not c
        j = i
    return c


# ---------------------------------------------------------------- data

class Site:
    def __init__(self):
        d = json.loads(SCAN.read_text())
        self.x1, self.z1 = d["x1"], d["z1"]
        self.S, self.G, self.F = d["surface_y"], d["ground_y"], d["footprint"]
        self.T, self.TT = d["track"], d["track_top_y"]
        self.tiles = d["photo_tiles"]
        self.cols = [(x, z) for z in range(ZMIN, ZMAX + 1) for x in range(XMIN, XMAX + 1)]

    def at(self, arr, x, z):
        return arr[z - self.z1][x - self.x1]

    def s(self, x, z):
        return self.at(self.S, x, z)

    def track(self, x, z):
        return self.at(self.T, x, z)

    def fp(self, x, z):
        return self.at(self.F, x, z) == 1


def photo_rgb(site: Site) -> dict:
    """Photo colour of every column of the box, from the scan's photo tiles; cached."""
    cache = PHOTO / "rgb.json"
    if cache.exists():
        d = json.loads(cache.read_text())
    else:
        PHOTO.mkdir(parents=True, exist_ok=True)
        tiles = []
        for t in site.tiles:
            bmp = PHOTO / (Path(t["file"]).stem + ".bmp")
            if not bmp.exists():
                subprocess.run(["sips", "-s", "format", "bmp", str(APP / t["file"]), "--out", str(bmp)],
                               capture_output=True, check=True)
            b = bmp.read_bytes()
            off = struct.unpack("<I", b[10:14])[0]
            w, h = struct.unpack("<ii", b[18:26])
            tiles.append((t, b, off, w, abs(h), h < 0))
        rows, ncol = len(site.S), len(site.S[0])
        rgb = [[None] * ncol for _ in range(rows)]
        for r in range(rows):
            for c in range(ncol):
                x, z = site.x1 + c + 0.5, site.z1 + r + 0.5
                for t, b, off, w, h, td in tiles:
                    (a0, a1), (b0, b1) = t["blocks_x"], t["blocks_z"]
                    if a0 <= x < a1 and b0 <= z < b1:
                        X, Y = int((x - a0) / (a1 - a0) * w), int((z - b0) / (b1 - b0) * h)
                        if not td:
                            Y = h - 1 - Y
                        i = off + Y * ((w * 3 + 3) // 4 * 4) + X * 3
                        rgb[r][c] = (b[i + 2], b[i + 1], b[i])
                        break
        d = {"x1": site.x1, "z1": site.z1, "rgb": rgb}
        cache.write_text(json.dumps(d))
    out = {}
    for (x, z) in site.cols:
        p = d["rgb"][z - d["z1"]][x - d["x1"]]
        if p:
            out[(x, z)] = tuple(p)
    return out


def load_grid(path: Path) -> dict:
    """A grid written for --at AT --facing south, as {(x, y, z): block} for its non-space cells."""
    g = json.loads(path.read_text())
    pal = g["palette"]
    xmax = AT[0] + g["size"][0] // 2
    cells = {}
    for l, layer in enumerate(g["layers"]):
        y = YMIN + l
        for f, row in enumerate(layer):
            z = ZMIN + f
            for i, ch in enumerate(row):
                if ch != " ":
                    cells[(xmax - i, y, z)] = pal[ch]
    return cells


def photo_class(p) -> str:
    """white, tan (terracotta walkway), beige (stone deck), grey, dark, green, blue (water/glass)."""
    if p is None:
        return "grey"
    r, g, b = p
    hh, l, s = colorsys.rgb_to_hls(r / 255, g / 255, b / 255)
    hue = hh * 360
    if l > 0.78:
        return "white"
    if l < 0.22:
        return "dark"
    if s > 0.18 and 160 <= hue <= 230 and b > r + 15:
        return "blue"
    if s > 0.12 and 60 <= hue < 160 and g > r:
        return "green"
    if s > 0.22 and hue < 40 and r > b + 35:
        return "tan"
    if s > 0.10 and hue < 60 and r > b + 12:
        return "beige"
    return "grey"


# ---------------------------------------------------------------- the plan

class Fairmont:
    def __init__(self):
        self.site = Site()
        self.orig = load_grid(ORIGINAL)
        self.rgb = photo_rgb(self.site)
        tc = json.loads(TUNNEL.read_text())
        self.tunnel_cells = {tuple(map(int, k.split(","))) for k in tc}
        self.openings = [tuple(map(int, k.split(","))) for k, v in tc.items() if v == "air"]
        self.cells: dict = {}
        self._norm: dict = {}
        self.plan()

    # -- columns
    def plan(self):
        st = self.site
        S = st
        self.strip = {(x, z) for (x, z) in st.cols if st.track(x, z) == 1}
        self.tun = {(x, z) for (x, z) in st.cols if st.track(x, z) == 2}
        self.pool = {(x, z) for (x, z) in st.cols if inside(POOL, x + 0.5, z + 0.5)}
        # the hole's rim columns the polygon test misses (neither footprint nor pool) join the pool
        self.pool |= {(x + dx, z + dz) for (x, z) in list(self.pool) for dx in (-1, 0, 1) for dz in (-1, 0, 1)
                      if not st.fp(x + dx, z + dz) and st.track(x + dx, z + dz) == 0}
        self.court = {(x, z): ("N" if inside(N_COURT, x + 0.5, z + 0.5) else "S")
                      for (x, z) in st.cols
                      if (inside(N_COURT, x + 0.5, z + 0.5) or inside(S_COURT, x + 0.5, z + 0.5))
                      and (x, z) not in self.strip and not st.fp(x, z)}
        B = {(x, z) for (x, z) in st.cols if (st.fp(x, z) or (x, z) in self.pool) and (x, z) not in self.strip}
        # the old ground-level pool's water under the roof pool: cleared within a few blocks of it
        self.pool_near = {(x + dx, z + dz) for (x, z) in self.pool for dx in range(-4, 5) for dz in range(-4, 5)
                          if (x + dx, z + dz) not in self.strip and (x + dx, z + dz) not in self.tun}
        # roof level: 5x5 median of the scan, three classes, then a majority filter so steps are lines
        lev = {}
        for (x, z) in B:
            v = sorted(S.s(x + dx, z + dz) for dx in range(-2, 3) for dz in range(-2, 3)
                       if (x + dx, z + dz) in B and S.s(x + dx, z + dz) is not None)
            m = v[len(v) // 2] if v else 50
            lev[(x, z)] = DECK if m < 38 else RING if m < 53 else MAIN
        lev = self.majority(B, lev, 4, 3)
        # a roof level that covers less than a block of the building is rooftop plant, not a level:
        # it joins the level round it (the plant goes back on in the roof pass)
        for level, least in ((MAIN, 1500), (DECK, 250), (RING, 400)):
            for comp in self.components(B, lev, level):
                if len(comp) < least:
                    ring = {}
                    for (x, z) in comp:
                        for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                            k = lev.get((x + dx, z + dz))
                            if k is not None and k != level:
                                ring[k] = ring.get(k, 0) + 1
                    if ring:
                        to = max(ring, key=ring.get)
                        for c in comp:
                            lev[c] = to
        # square the steps up on the building's own lines: cells cut by three families of lines along
        # the hexagons' edge directions, one level a cell, so every step between levels is a straight
        # run along a hexagon edge
        cell = {}
        for c in B:
            if lev[c] != DECK:
                cell.setdefault(self.lattice(c), []).append(c)
        for cs in cell.values():
            cnt = {}
            for c in cs:
                cnt[lev[c]] = cnt.get(lev[c], 0) + 1
            best = max(cnt, key=lambda k: (cnt[k], k))
            for c in cs:
                lev[c] = best
        lev = self.majority(B, lev, 1, 1)
        # the pool sits at the level of the deck round it
        ring = {}
        for (x, z) in self.pool:
            for dx in range(-4, 5):
                for dz in range(-4, 5):
                    n = (x + dx, z + dz)
                    if n in B and n not in self.pool:
                        ring[lev[n]] = ring.get(lev[n], 0) + 1
        self.pool_deck = max(ring, key=ring.get) if ring else RING
        for c in self.pool:
            lev[c] = self.pool_deck
        self.B, self.top = B, lev
        # the ground as it stands: terrain top under the old shell, and the open ground outside
        colmax = {}
        for (x, y, z), b in self.orig.items():
            if b == "air" or b in SHELL or "leaves" in b or "_log" in b or b.startswith("water"):
                continue
            if y > colmax.get((x, z), -99):
                colmax[(x, z)] = y
        self.gtop = colmax
        near_tun = set()
        for (x, z) in self.tun:
            for dx in range(-3, 4):
                for dz in range(-3, 4):
                    near_tun.add((x + dx, z + dz))
        self.base = {}
        self.seawall = set()
        for c in B:
            g = colmax.get(c)
            if g is None or g >= lev[c]:
                g = min(lev[c] - 1, S.s(*c) if S.s(*c) is not None else lev[c] - 1)
            if c in near_tun:
                g = max(g, TUNNEL_SAFE)
            if g < SEAWALL:          # at the water: a sea wall to y -14, the building on it
                self.seawall.add(c)
                g = SEAWALL
            self.base[c] = g + 1
        # keep-out: 4 blocks beyond every tunnel opening, at its height
        self.keep = set()
        for (x, y, z) in self.openings:
            for dx in range(-OPEN_CLEAR, OPEN_CLEAR + 1):
                for dz in range(-OPEN_CLEAR, OPEN_CLEAR + 1):
                    if (x + dx, z + dz) not in self.strip and (x + dx, z + dz) not in self.tun:
                        self.keep.add((x + dx, y, z + dz))
        # distance (Chebyshev, in columns) to the open air at three heights
        self.outside = (lambda c: c not in B, lambda c: c not in B or lev[c] == DECK,
                        lambda c: c not in B or lev[c] < MAIN)
        self.d0, self.d1, self.d2 = (self.dist(f) for f in self.outside)
        # the sea front steps back as it rises, a storey a tier, from the sea wall to the roof: the
        # columns nearer the sea than the land take the terrace their distance from the sea gives
        # (SEA_STEP columns a tier), never above the level they had and never below their own base
        self.sea = {(x, z) for (x, z) in st.cols if (x, z) not in B and (x, z) not in self.strip
                    and (x, z) not in self.tun and x >= SEA_X and colmax.get((x, z), -99) < SEAWALL}
        ds = self.dist(lambda c: c in self.sea, cap=40)
        dl = self.dist(lambda c: c not in B and c not in self.sea, cap=40)
        self.sea_tier = {}
        for c in B:
            s = ds.get(c)
            if s is None or c in self.pool or s > dl.get(c, 99):
                continue
            t = SEA_FIRST + STOREY * ((s - 1) // SEA_STEP)
            if t <= self.base[c]:
                t += STOREY * ((self.base[c] - t) // STOREY + 1)
            if t < lev[c]:
                lev[c] = t
            if lev[c] == t:
                self.sea_tier[c] = t
        self.terr = {DECK} | {t for t in self.sea_tier.values() if t < RING}   # terraces (the rest: roofs)
        self.levels = sorted(set(lev.values()))
        # one distance field a band of height between two roof levels: outside = lower roof than the band
        self.bands, self.fields = [], []
        lo = -99
        for L in self.levels:
            self.bands.append((lo + 1, L))
            self.fields.append((lambda lo_: (lambda c: c not in B or lev[c] <= lo_))(lo))
            lo = L
        self.dfield = [self.dist(f) for f in self.fields]

    @staticmethod
    def lattice(c):
        x, z = c[0] + 0.5, c[1] + 0.5
        return tuple(math.floor((x * nx + z * nz) / LATTICE) for nx, nz in NORMALS)

    @staticmethod
    def majority(B, lev, rad, times):
        for _ in range(times):
            nl = {}
            for (x, z) in B:
                cnt = {}
                for dx in range(-rad, rad + 1):
                    for dz in range(-rad, rad + 1):
                        k = lev.get((x + dx, z + dz))
                        if k is not None:
                            cnt[k] = cnt.get(k, 0) + 1
                nl[(x, z)] = max(cnt, key=lambda k: (cnt[k], k))
            lev = nl
        return lev

    @staticmethod
    def components(B, lev, level):
        seen, out = set(), []
        for c in B:
            if lev[c] != level or c in seen:
                continue
            comp, q = [], [c]
            seen.add(c)
            while q:
                x, z = q.pop()
                comp.append((x, z))
                for n in ((x + 1, z), (x - 1, z), (x, z + 1), (x, z - 1)):
                    if n in B and n not in seen and lev[n] == level:
                        seen.add(n)
                        q.append(n)
            out.append(comp)
        return out

    def dist(self, outside, cap=6):
        d = {}
        q = deque()
        for c in self.B:
            x, z = c
            if any(outside((x + dx, z + dz)) for dx in (-1, 0, 1) for dz in (-1, 0, 1) if dx or dz):
                d[c] = 1
                q.append(c)
            elif outside(c):
                pass
        while q:
            c = q.popleft()
            if d[c] >= cap:
                continue
            x, z = c
            for dx in (-1, 0, 1):
                for dz in (-1, 0, 1):
                    n = (x + dx, z + dz)
                    if n in self.B and n not in d and not outside(n):
                        d[n] = d[c] + 1
                        q.append(n)
        return d

    def band(self, y):
        for i, (a, b) in enumerate(self.bands):
            if y <= b:
                return i
        return len(self.bands) - 1

    def dist_at(self, c, y):
        return self.dfield[self.band(y)].get(c, 99)

    def outside_ground(self, c):
        """The highest open ground next to a column (what a facade cell must clear to be seen)."""
        x, z = c
        best = -99
        for dx in (-1, 0, 1):
            for dz in (-1, 0, 1):
                n = (x + dx, z + dz)
                if n not in self.B:
                    best = max(best, self.gtop.get(n, -99))
        return best

    # -- writing
    def put(self, x, y, z, b):
        if not (XMIN <= x <= XMAX and YMIN <= y <= YMAX and ZMIN <= z <= ZMAX):
            return
        if (x, z) in self.strip or ((x, z) in self.tun and y <= TUNNEL_SAFE):
            return
        if (x, y, z) in self.tunnel_cells:
            return
        if b != "air" and (x, y, z) in self.keep:
            return
        self.cells[(x, y, z)] = b

    def clear_old(self):
        """The old shell inside the footprint, and anything this generator put before and drops now."""
        n = 0
        for (x, y, z), b in self.orig.items():
            if ((x, z) in self.B or (x, z) in self.pool_near) and \
                    (b in SHELL or (b.startswith("water") and y > YMIN + 1)) \
                    and not (b == "smooth_stone" and y == TUNNEL_SAFE):
                self.put(x, y, z, "water" if y <= YMIN else "air")   # the sea comes back in at sea level
                n += 1
        return n

    # ------------------------------------------------------------ pass 1: massing

    def massing(self):
        for c in self.seawall:
            if self.d0.get(c, 99) <= 3:
                for y in range(YMIN, SEAWALL + 1):
                    self.put(c[0], y, c[1], "smooth_stone" if y < SEAWALL else "smooth_stone_slab[type=double]")
        for c in self.B:
            x, z = c
            top = self.top[c]
            og = self.outside_ground(c)
            for y in range(self.base[c], top + 1):
                d = self.dist_at(c, y)
                p = (y - FLOOR0) % STOREY
                if y == top:
                    self.put(x, y, z, ROOF if d > 1 else BAND)
                elif d == 1:
                    self.put(x, y, z, SLAB if p == 0 else BAND)
                elif p == 0 and d <= 4 and y > og:
                    self.put(x, y, z, SLAB)
            # parapet on every roof edge
            if self.dist_at(c, top + 1) <= 1 or self.d2.get(c, 99) == 1 and top == MAIN:
                pass
            if self.edge_of_roof(c) or (top not in self.terr and self.dist_at(c, top) == 2):
                self.put(x, top + 1, z, RAIL if top in self.terr else CAP)

    def edge_of_roof(self, c):
        x, z = c
        t = self.top[c]
        for dx in (-1, 0, 1):
            for dz in (-1, 0, 1):
                n = (x + dx, z + dz)
                if n not in self.B or self.top[n] < t:
                    return True
        return False

    # ------------------------------------------------------------ pass 2: facades

    def room(self, x, y, z):
        """What a room behind the glass shows: mostly dark, some lit, some curtained (per room, not per cell)."""
        k = h32(x // 4, (y - FLOOR0) // STOREY, z // 4, 7) % 100
        return LIT if k < 13 else CURTAIN if k < 24 else ROOM

    def normal(self, c, field):
        """Outward direction of the face a column belongs to (unit vector), from the open air round it."""
        key = (c, field)
        if key not in self._norm:
            x, z = c
            out = self.fields[field]
            sx = sz = 0.0
            for dx in range(-5, 6):
                for dz in range(-5, 6):
                    n = (x + dx, z + dz)
                    if (dx or dz) and out(n):
                        w = 1.0 / (dx * dx + dz * dz)
                        sx += dx * w
                        sz += dz * w
            ln = math.hypot(sx, sz) or 1.0
            self._norm[key] = (sx / ln, sz / ln)
        return self._norm[key]

    def partition(self, c, y):
        """A wall between two rooms' balconies every BAY blocks along the face."""
        field = self.band(y)
        nx, nz = self.normal(c, field)
        along = c[0] * -nz + c[1] * nx
        return math.floor(along) % BAY == 0

    def facades(self):
        for c in self.B:
            x, z = c
            top = self.top[c]
            og = self.outside_ground(c)
            for y in range(self.base[c], top):
                d = self.dist_at(c, y)
                if d > 4:
                    continue
                p = (y - FLOOR0) % STOREY
                buried = y <= og
                part = d == 2 and p >= 1 and not buried and self.partition(c, y)
                if d == 1:
                    b = SLAB if p == 0 else BAND if (p <= 2 or buried) else "air"
                elif buried:
                    b = None
                elif d == 2:
                    b = BALC if p == 0 else PART if part else "air"
                elif d == 3:
                    if p == 0:
                        b = SLAB
                    else:
                        b = GLASS2 if h32(x // 3, z // 3, 11) % 5 == 0 else GLASS
                else:
                    b = SLAB if p == 0 else self.room(x, y, z)
                if b:
                    self.put(x, y, z, b)
            # the top storey under each roof: the band at roof level is the fascia, a capped parapet above
            d = self.dist_at(c, top)
            if d == 1:
                self.put(x, top, z, BAND)
                # the white crown on the two high roofs (DrDonut: "a top band of white quartz"): the top
                # storey's band closes up to one dark glass line, with a solid quartz parapet over it
                if top >= RING and top - 3 > self.outside_ground(c):
                    for y in (top - 2, top - 1):
                        self.put(x, y, z, BAND)
                    self.put(x, top + 1, z, SLAB)
                    self.put(x, top + 2, z, CAP)

    def notches(self):
        """Where a face runs on the diagonal its outer columns form a staircase and every band top shows
        a tooth: fill each notch (an outside column with two orthogonal neighbours on the face) with the
        band, capped by a slab, so the bands and parapets read as one smooth line."""
        near_strip = {(x + dx, z + dz) for (x, z) in self.strip for dx in range(-2, 3) for dz in range(-2, 3)}
        n_put = 0
        for i, (a, b) in enumerate(self.bands):
            seen = set()
            for c, d in self.dfield[i].items():
                if d != 1:
                    continue
                for nx, nz in ((c[0] + 1, c[1]), (c[0] - 1, c[1]), (c[0], c[1] + 1), (c[0], c[1] - 1)):
                    n = (nx, nz)
                    if n in seen or n in near_strip or n in self.tun or n in self.pool:
                        continue
                    if not self.fields[i](n):
                        continue
                    ins = [m for m in ((nx + 1, nz), (nx - 1, nz), (nx, nz + 1), (nx, nz - 1))
                           if not self.fields[i](m)]
                    if len(ins) < 2:
                        continue
                    seen.add(n)
                    tn = min(self.top[m] for m in ins)
                    g = self.gtop.get(n, -99)
                    if n in self.B:
                        g = max(g, self.top[n])
                    for y in range(max(a, g + 1), min(b, tn) + 1):
                        p = (y - FLOOR0) % STOREY
                        if y == tn:
                            self.put(nx, y, nz, BAND)
                            if tn >= RING and tn not in self.terr:
                                # the white crown continues round the diagonal: same height as the facade's
                                for yy in (tn - 2, tn - 1):
                                    if yy > g:
                                        self.put(nx, yy, nz, BAND)
                                self.put(nx, tn + 1, nz, SLAB)
                                self.put(nx, tn + 2, nz, CAP)
                            else:
                                self.put(nx, y + 1, nz, RAIL if tn in self.terr else CAP)
                        elif p == 0:
                            self.put(nx, y, nz, SLAB)
                        elif p == 1:
                            self.put(nx, y, nz, BAND)
                        elif p == 2:
                            self.put(nx, y, nz, CAP)
                        n_put += 1
        return n_put

    # ------------------------------------------------------------ pass 3: roofs

    def roofs(self):
        # roof finish from the photo
        mat = {"white": "quartz_block", "tan": "white_terracotta", "beige": "smooth_sandstone",
               "grey": ROOF, "dark": "gray_concrete", "green": "moss_block", "blue": "light_gray_concrete"}
        for c in self.B:
            if c in self.pool:
                continue
            x, z = c
            t = self.top[c]
            if self.dist_at(c, t) <= 1:
                continue
            if self.sea_tier.get(c) == t and t in self.terr:
                self.put(x, t, z, "smooth_sandstone")    # the sea terraces' warm decking, not grey roof
                continue
            k = photo_class(self.rgb.get(c))
            b = mat[k]
            if k == "grey":
                l = sum(self.rgb.get(c, (128, 128, 128))) / 3
                b = "smooth_stone" if l > 150 else ROOF if l > 105 else "andesite"
            self.put(x, t, z, b)
        # the courtyard roofs with the star pattern: repaint the top block from the photo
        # the courtyards: light stone diamonds, white bands of the six-pointed star, planted borders;
        # classed by lightness inside each courtyard (the photo's planting is dark, the star light)
        cmat = {"white": "quartz_block", "beige": "smooth_sandstone", "green": "moss_block"}
        self.court_tops = {}
        for c, which in self.court.items():
            x, z = c
            g = self.gtop.get(c)
            sv = self.site.s(x, z)
            if g is None or sv is None or g <= TUNNEL_SAFE + 1 or abs(g - sv) > 4:
                continue
            k = star_class(N_COURT if which == "N" else S_COURT, x + 0.5, z + 0.5)
            self.put(x, g, z, cmat[k])
            self.court_tops[c] = (g, k)
        # Nikki Beach: the pool on the main roof, its deck and loungers
        deck = self.pool_deck
        for c in self.pool:
            x, z = c
            dp = 1
            while dp < 3 and all((x + dx, z + dz) in self.pool
                                 for dx in range(-dp, dp + 1) for dz in range(-dp, dp + 1)):
                dp += 1
            if dp == 1:      # the rim: solid all the way down the basin
                col = {deck: "smooth_quartz", deck - 1: "quartz_block", deck - 2: "quartz_block",
                       deck - 3: "quartz_block"}
            elif dp == 2:    # the shallow step
                col = {deck: "water", deck - 1: "light_blue_concrete", deck - 2: "quartz_block"}
            else:            # deep water
                col = {deck: "water", deck - 1: "water", deck - 2: "light_blue_concrete",
                       deck - 3: "quartz_block"}
            for y, b in col.items():
                self.put(x, y, z, b)
        # loungers and umbrellas round the pool, where the photo shows white
        for c in self.B:
            if c in self.pool or self.top[c] != deck:
                continue
            x, z = c
            near = any((x + dx, z + dz) in self.pool for dx in range(-6, 7) for dz in range(-6, 7))
            if not near or self.dist_at(c, deck) <= 2:
                continue
            if photo_class(self.rgb.get(c)) == "white":
                self.put(x, deck, z, "quartz_block")
                hk = h32(x, z, 3) % 100
                if hk < 18:
                    self.put(x, deck + 1, z, "white_carpet")
                elif hk < 21 and (x + z) % 3 == 0:
                    self.put(x, deck + 1, z, "oak_fence")
                    self.put(x, deck + 2, z, "oak_fence")
                    self.put(x, deck + 3, z, "white_wool")
                    for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                        self.put(x + dx, deck + 3, z + dz, "white_carpet")
        # plant rooms, lift overruns and vents on the main roof, on a grid so they read as building services
        self.rooftop_kit()

    def rooftop_kit(self):
        placed = []
        cand = sorted(c for c in self.B if self.top[c] == MAIN and self.d2.get(c, 99) >= 6
                      and c not in self.pool and photo_class(self.rgb.get(c)) in ("grey", "dark", "white"))
        for c in cand:
            x, z = c
            if x % 11 or z % 11:
                continue
            if any(abs(x - a) < 20 and abs(z - b) < 20 for a, b in placed):
                continue
            k = h32(x, z, 5) % 4
            if k == 0:     # plant room with louvres
                w, dd, hh = 6, 4, 3
                blk = "light_gray_concrete"
            elif k == 1:   # lift overrun
                w, dd, hh = 3, 3, 4
                blk = "quartz_block"
            else:          # air-handling units
                w, dd, hh = 4, 2, 1
                blk = "iron_block"
            ok = all((x + i, z + j) in self.B and self.top[(x + i, z + j)] == MAIN
                     and self.d2.get((x + i, z + j), 99) >= 4 and (x + i, z + j) not in self.pool
                     for i in range(w) for j in range(dd))
            if not ok:
                continue
            placed.append(c)
            for i in range(w):
                for j in range(dd):
                    for y in range(MAIN + 1, MAIN + 1 + hh):
                        side = i in (0, w - 1) or j in (0, dd - 1)
                        b = blk
                        if k == 0 and side and y == MAIN + 2:
                            b = "iron_bars"
                        self.put(x + i, y, z + j, b if side or y == MAIN + hh else "air")
                    if k == 2:
                        self.put(x + i, MAIN + 2, z + j, "iron_trapdoor[half=bottom]")
            if k == 2:
                self.put(x + w + 1, MAIN + 1, z, "cauldron")
                self.put(x + w + 1, MAIN + 1, z + 1, "cauldron")

    # ------------------------------------------------------------ pass 4: the hairpin frontage

    def hairpin(self):
        """The lobby on the NW face, the glass canopy over the drop-off, lamps on the forecourt."""
        st = self.site
        # the NW face between (3663,-733) and (3728,-812): its columns at distance 1 that look north-west
        face = []
        for c in self.B:
            x, z = c
            if self.d0.get(c) != 1:
                continue
            if not (3640 <= x <= 3712 and -800 <= z <= -722):
                continue
            # outside lies to the north-west
            if (x - 1, z - 1) in self.B:
                continue
            face.append(c)
        self.lobby = face
        lobby_cells = 0
        for c in face:
            x, z = c
            g = self.outside_ground(c)
            if g < 14:
                continue
            # two storeys of full-height glass from the forecourt up, framed by a white band
            for y in range(g + 1, g + 11):
                for dd, (ox, oz) in enumerate(((0, 0), (1, 1), (2, 2))):
                    cx, cz = x + ox, z + oz
                    if (cx, cz) not in self.B:
                        continue
                    if dd == 0:
                        b = "glass_pane" if y < g + 10 else BAND
                        if y == g + 5:
                            b = SLAB
                    elif dd == 1:
                        b = "air"
                    else:
                        b = "air" if y < g + 10 else SLAB
                    self.put(cx, y, cz, b)
                    lobby_cells += 1
            # lobby floor and lights inside
            self.put(x + 1, g, z + 1, "polished_diorite")
            self.put(x + 2, g, z + 2, "polished_diorite")
            if h32(x, z, 9) % 4 == 0:
                self.put(x + 2, g + 9, z + 2, "pearlescent_froglight")
        # the glass canopy over the drop-off: where the photo shows the glazed roof outside the face
        canopy = []
        for (x, z), p in self.rgb.items():
            if (x, z) in self.B or (x, z) in self.strip or (x, z) in self.tun:
                continue
            if not (3625 <= x <= 3690 and -775 <= z <= -728):
                continue
            r, g, b = p
            if b > r + 20 and g > r + 10:
                canopy.append((x, z))
        canopy = set(canopy)
        # fill small gaps so the canopy is one sheet
        grown = set(canopy)
        for (x, z) in canopy:
            for dx in (-1, 0, 1):
                for dz in (-1, 0, 1):
                    n = (x + dx, z + dz)
                    if n not in self.B and n not in self.strip and n not in self.tun and \
                            sum((n[0] + a, n[1] + b) in canopy for a in (-1, 0, 1) for b in (-1, 0, 1)) >= 4:
                        grown.add(n)
        self.canopy = grown
        for (x, z) in grown:
            g = self.gtop.get((x, z))
            if g is None:
                continue
            cy = g + 7
            edge = any((x + a, z + b) not in grown for a in (-1, 0, 1) for b in (-1, 0, 1))
            self.put(x, cy, z, "quartz_block" if edge else "light_blue_stained_glass")
            if edge and h32(x, z, 4) % 7 == 0:
                for y in range(g + 1, cy):
                    self.put(x, y, z, "quartz_pillar[axis=y]")
            elif not edge and (x + z) % 9 == 0:
                self.put(x, cy - 1, z, "pearlescent_froglight")
        # lamps on the forecourt between the canopy and the hairpin's inside kerb (never on the strip)
        self.lamps = []
        for (x, z) in sorted(self.rgb):
            if not (3600 <= x <= 3700 and -790 <= z <= -722):
                continue
            if (x, z) in self.B or (x, z) in self.strip or (x, z) in self.tun or (x, z) in grown:
                continue
            if x % LAMP_STEP or z % LAMP_STEP:
                continue
            near_strip = any((x + a, z + b) in self.strip for a in range(-3, 4) for b in range(-3, 4))
            if near_strip:
                continue
            g = self.gtop.get((x, z))
            if g is None or g < 14:
                continue
            self.lamps.append((x, g, z))
            for y in range(g + 1, g + 5):
                self.put(x, y, z, "dark_oak_fence" if y < g + 4 else "lantern[hanging=false]")
            self.put(x, g + 1, z, "andesite_wall")
        return lobby_cells

    # ------------------------------------------------------------ pass 5: life

    def palm(self, x, g, z, hgt, lean):
        lx, lz = lean
        for i in range(1, hgt + 1):
            ox, oz = (lx * i) // (hgt + 1), (lz * i) // (hgt + 1)
            self.put(x + ox, g + i, z + oz, "jungle_log[axis=y]")
        tx, tz, ty = x + lx * hgt // (hgt + 1), z + lz * hgt // (hgt + 1), g + hgt + 1
        self.put(tx, ty, tz, "jungle_leaves[persistent=true]")
        for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (-1, -1), (1, -1), (-1, 1)):
            self.put(tx + dx, ty, tz + dz, "jungle_leaves[persistent=true]")
            if dx and dz:
                continue
            self.put(tx + 2 * dx, ty, tz + 2 * dz, "jungle_leaves[persistent=true]")
            self.put(tx + 3 * dx, ty - 1, tz + 3 * dz, "jungle_leaves[persistent=true]")

    def bush(self, x, y, z, big):
        leaf = "azalea_leaves[persistent=true]" if h32(x, z, 2) % 3 else "flowering_azalea_leaves[persistent=true]"
        self.put(x, y, z, leaf)
        if big:
            for dx, dz in ((1, 0), (0, 1), (-1, 0), (0, -1)):
                if h32(x + dx, z + dz, 6) % 3:
                    self.put(x + dx, y, z + dz, leaf)
            self.put(x, y + 1, z, leaf)

    def life(self):
        groups = 0
        # palms on the forecourt and the courtyards' planted borders, in offset groups of two or three
        spots = []
        for c, (g, k) in sorted(self.court_tops.items()):
            if k == "green" and c[0] % 11 == 0 and c[1] % 11 == 0:
                spots.append((c[0], g, c[1]))
        for i, (x, g, z) in enumerate(self.lamps):
            if i % 3 == 0:
                spots.append((x + 4, g, z + 3))
        for (x, g, z) in spots:
            n = 2 + h32(x, z, 1) % 2
            for i in range(n):
                px, pz = x + (i * 3) - (i // 2) * 5, z + (i * 2) % 5 - 1
                if (px, pz) in self.strip or (px, pz) in self.B or (px, pz) in self.canopy or any(
                        (px + a, pz + b) in self.B for a in range(-5, 6) for b in range(-5, 6)) or any(
                        (px + a, pz + b) in self.strip for a in range(-3, 4) for b in range(-3, 4)):
                    continue
                gy = self.gtop.get((px, pz))
                if gy is None or abs(gy - g) > 2:
                    continue
                hg = 9 + h32(px, pz, 8) % 5
                lean = (h32(px, pz, 12) % 3 - 1, h32(px, pz, 13) % 3 - 1)
                self.palm(px, gy, pz, hg, lean)
                self.bush(px + 1, gy + 1, pz - 1, True)
            groups += 1
        # planters on the sea deck, along its parapet, and bushes on the ring roof walkway's edges
        for c in self.B:
            x, z = c
            t = self.top[c]
            if t in self.terr and self.dist_at(c, t) == 2 and h32(x, z, 21) % 9 == 0:
                self.put(x, t + 1, z, "spruce_trapdoor[half=bottom]" if False else "potted_azalea_bush")
            if t == RING and self.dist_at(c, t) == 2 and h32(x, z, 22) % 11 == 0:
                self.bush(x, t + 1, z, False)
            # uplights in the parapet caps
            if self.edge_of_roof(c) and t not in self.terr and h32(x, z, 23) % 17 == 0:
                self.put(x, t + 1, z, "sea_lantern")
        # the planted terrace edges (DrDonut: "planters along each edge"): the glass rail on every
        # terrace's edge becomes a planter line of azalea, flowering in drifts, with a sprig hanging
        # into the balcony opening below now and then
        sea_levels = {t for t in self.sea_tier.values() if t in self.terr}
        for (x, y, z), b in list(self.cells.items()):
            if b != RAIL or (y - 1) not in sea_levels:
                continue
            drift = h32(x // 3, z // 3, 31) % 10 < 3
            self.put(x, y, z, "flowering_azalea_leaves[persistent=true]" if drift
                     else "azalea_leaves[persistent=true]")
            k = h32(x, z, 32) % 10
            if k < 3 and self.cells.get((x, y - 2, z)) == "air":
                self.put(x, y - 2, z, "azalea_leaves[persistent=true]")
                if k == 0 and self.cells.get((x, y - 3, z)) == "air":
                    self.put(x, y - 3, z, "azalea_leaves[persistent=true]")
        self.shaft_ledges()
        return groups

    def shaft_ledges(self):
        """Where a wall faces a steep bank instead of the sea its columns take no terrace and stand as a
        pale shaft (DrDonut round 6): on every storey line of such a wall a one-block ledge juts out
        with an azalea planter on it, so the planter lines run across the shaft like the terraces beside."""
        light = {SLAB, BAND}
        n = 0
        for c in self.B:
            x, z = c
            if x < 3705 or c in self.sea_tier or c in self.pool:
                continue
            col = [y for y in range(YMIN + 2, self.top[c]) if self.cells.get((x, y, z)) in light]
            run = best = 0
            prev = None
            for y in col:
                run = run + 1 if prev is not None and y == prev + 1 else 1
                best = max(best, run)
                prev = y
            if best < 12:
                continue
            for y in col:
                if (y - FLOOR0) % STOREY != 0:
                    continue
                for nx, nz in ((x + 1, z), (x - 1, z), (x, z + 1), (x, z - 1)):
                    m = (nx, nz)
                    if m in self.strip or m in self.tun or m in self.pool or self.gtop.get(m, -99) >= y - 1 \
                            or (m in self.B and y >= self.base[m]):
                        continue
                    if self.cells.get((nx, y, nz), "air") != "air" or self.cells.get((nx, y + 1, nz), "air") != "air":
                        continue
                    self.put(nx, y, nz, SLAB)
                    self.put(nx, y + 1, nz, "flowering_azalea_leaves[persistent=true]"
                             if h32(nx // 3, nz // 3, 33) % 10 < 3 else "azalea_leaves[persistent=true]")
                    n += 1
        self.shaft_n = n

    def sea_stubs(self):
        """Solid stubs standing in the open sea in front of the hotel (scan leftovers seaclean leaves in a
        landmark's box): from the sea strip's cube, every non-fluid block at or over sea level on an open
        sea column goes (water at sea level, air above)."""
        if not SEASTRIP.exists():
            return 0
        g = json.loads(SEASTRIP.read_text())
        pal, xmax = g["palette"], XMAX
        cells = {}
        for l, layer in enumerate(g["layers"]):
            for f, row in enumerate(layer):
                for i, ch in enumerate(row):
                    if ch != " ":
                        cells[(xmax - i, YMIN + l, ZMIN + f)] = pal[ch]
        wet = {(x, z) for (x, y, z), b in cells.items() if b.startswith("water")}
        n = 0
        for (x, y, z), b in cells.items():
            c = (x, z)
            if c not in wet or c in self.B or c in self.strip or c in self.tun or x < SEA_X or \
                    b.split("[")[0] in STUB_FLUID or b.startswith("water"):
                continue
            if any((x + dx, z + dz) in self.B for dx in (-1, 0, 1) for dz in (-1, 0, 1)):
                continue        # against the building: the sea wall's foot
            self.put(x, y, z, "water" if y <= YMIN else "air")
            n += 1
        return n

    # ------------------------------------------------------------ run

    def run(self):
        passes = []
        cleared = self.clear_old()
        self.stubs = self.sea_stubs()
        self.massing()
        passes.append(("massing", dict(self.cells)))
        self.facades()
        self.notches()
        passes.append(("facades", dict(self.cells)))
        self.roofs()
        passes.append(("roofs", dict(self.cells)))
        self.hairpin()
        passes.append(("hairpin", dict(self.cells)))
        self.life()
        passes.append(("life", dict(self.cells)))
        return passes, cleared


def write_grid(name: str, cells: dict, title: str) -> Path:
    W, H, D = XMAX - XMIN + 1, YMAX - YMIN + 1, ZMAX - ZMIN + 1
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
        y = YMIN + l
        rows = []
        for f in range(D):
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
                             "size": [W, H, D], "palette": pal, "layers": layers}, separators=(",", ":")))
    return p


def main():
    f = Fairmont()
    passes, cleared = f.run()
    final = passes[-1][1]
    # cells an earlier version of this generator set that the new design drops go back to what was there
    if PREVIOUS.exists():
        old = load_grid(PREVIOUS)
        dropped = {k: f.orig.get(k, "air") for k, b in old.items()
                   if k not in final and b != "air" and not (k[1] <= YMIN + 1 and f.orig.get(k, "air") == "air")}
        for n in range(len(passes)):
            passes[n][1].update(dropped)
    prev, lines = {}, []
    for n, (name, snap) in enumerate(passes, 1):
        diff = {k: v for k, v in snap.items() if prev.get(k) != v}
        p = write_grid(f"fairmont_{n}_{name}", diff, f"Fairmont Monte Carlo: {name}")
        lines.append(f"{p.name} {len(diff)}")
        prev = snap
    allp = write_grid("fairmont_all", prev, "Fairmont Monte Carlo")
    lev = {}
    for c, t in f.top.items():
        lev[t] = lev.get(t, 0) + 1
    print(f"fairmont: {len(f.B)} columns (levels {dict(sorted(lev.items()))}), cleared {cleared}, "
          f"keep-out {len(f.keep)}, courtyard tops {len(f.court_tops)}, canopy {len(f.canopy)}, "
          f"lamps {len(f.lamps)}, sea stubs {f.stubs}, sea tiers {len(f.sea_tier)}; " + ", ".join(lines) + f", {allp.name} {len(prev)}; "
          f"put --at {AT[0]} {AT[1]} {AT[2]} --facing south")


if __name__ == "__main__":
    main()
