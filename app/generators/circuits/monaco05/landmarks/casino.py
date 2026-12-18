#!/usr/bin/env python3
"""Casino de Monte-Carlo (Charles Garnier, 1878-79) at 1 block = 0.5 m, from the IGN LiDAR scan.

    python3 app/generators/circuits/monaco05/landmarks/casino.py [--before app/out/casino_before.grid.json]

Reads app/out/circuit/monaco05/casino_scan.json (surface and ground per column, OSM outline, track) and
the IGN aerial photo tiles it names, and writes four grids to app/out/, one per pass, all for

    python3 -m bridge put app/out/casino_<n>_<pass>.grid.json --at 3445 44 -740 --facing south

1 shell     the massing squared up: the scan's plan snapped to 2-block cells in the building's own frame
            (so every wall is a straight line along Garnier's axes), roof levels snapped and grouped
            into blocks of the building, each block with ONE cornice height all round (the median
            scan just inside its edge), a walkway behind it and a hipped roof rising one a block to
            its own level; roof colour from the photo (verdigris copper, glazed roofs, stone
            terraces, grey zinc); leftovers of earlier passes and of the previous version
            (casino_prev.grid.json: copy casino_all.grid.json there before regenerating) cleared
2 facades   storeys hung from each cornice, so windows line up along a face: rusticated ground storey,
            arched windows recessed a block with sills, pilasters on the bays, string courses with a
            ledge, chiseled frieze, a continuous cornice lip and a balustrade with pedestals on every
            roof edge
3 towers    the Place du Casino towers and the Salle Garnier's sea towers: shafts with centred arches,
            ribbed verdigris domes, lanterns, gilt finials; the clock group over the entrance; the
            finial on the Salle Garnier's hipped roof
4 entrance  the glass-and-iron marquise where the scan has it, its lamps and posts, the doors, the
            red carpet and the candelabra lamps on the forecourt

Grid columns run east to west (x = 3572 - column), rows north to south (z = -740 + row), layers up from
y 44. Technique: Grian's (shape first, overhang on every roof edge, two wall depths, value gradient dark
at the base, restraint), applied to Garnier's building as the scan and photos show it.
Sources: IGN LiDAR HD (Etalab Open Licence 2.0), IGN aerial photos (IGN-F / Geoportail, Etalab),
OpenStreetMap outline (ODbL).
"""
from __future__ import annotations

import argparse
import colorsys
import json
import math
import struct
import subprocess
import sys
from pathlib import Path

APP = Path(__file__).resolve().parents[4]
sys.path[:0] = [str(APP), str(APP / "generators")]

SCAN = APP / "out/circuit/monaco05/casino_scan.json"
PHOTO = APP / "out/circuit/monaco05/casino_photo"
OUT = APP / "out"
PREVIOUS = OUT / "casino_prev.grid.json"   # the version in the world now (copy of casino_all), cleared first

# The build's box (world): x 3318..3572 (255 wide, odd), y 44..147, z -740..-428.
XMIN, XMAX, YMIN, YMAX, ZMIN, ZMAX = 3318, 3572, 44, 147, -740, -428
AT = ((XMIN + XMAX) // 2, YMIN, ZMIN)
# the Casino's own extent inside it: nothing is written outside this
BX0, BX1, BZ0, BZ1 = 3322, 3570, -739, -430
# the track's strip: no block in these columns, at any height ("x,z" -> [low y, high y, tunnel])
STRIP = {tuple(map(int, k.split(","))) for k in
         json.loads((APP / "out/circuit/monaco05/strip_mask.json").read_text())}

# The building's own frame: O is the main entrance on the Place du Casino (under the clock group),
# A points from the Place front to the sea front, B along the Place front towards the north-east.
ORIGIN = (3347.5, -540.5)

STOREY = 13          # 6.5 m a storey
BAY = 8              # 4 m a bay: pilaster 2, wall 1, window 4, wall 1
MIN_RUN = 6          # a facade shorter than this gets no windows
UPPER_STEP = 6       # an inner drop this tall is a wall; less is a roof face
COARSE = 2           # the plan is squared up on cells this wide in the building's frame
LEVEL_STEP = 7       # roof levels snap to this many blocks (3 read as contour lines: fwhip, DrDonut)
MIN_REGION = 30      # a roof region smaller than this many coarse cells joins its neighbour
GROUP_SPAN = 14      # one block of the building spans at most this many blocks of roof level
MIN_GROUP = 40       # a block of the building smaller than this many columns joins its neighbour
BLUR = 4             # roof levels are averaged over this radius so roof faces are planes
CLOCK_TOP = 106      # the clock attic's cornice

# Towers (world centre, half width of the shaft, shaft top y, dome radius, dome rise), from the scan's
# peaks and the photos' tower shadows: the two Place du Casino towers flanking the entrance and the
# two Salle Garnier towers on the sea front (the scan's best-sampled one tops out at y 140 with its
# finial; both are built alike, as they are).
TOWERS = [
    dict(name="place_north", c=(3357.0, -550.0), hw=3, top=106, r=4.0, rise=7, big=False),
    dict(name="place_south", c=(3340.5, -527.5), hw=3, top=106, r=4.0, rise=7, big=False),
    dict(name="sea_west", c=(3419.0, -459.0), hw=6, top=120, r=6.5, rise=15, big=True),
    dict(name="sea_east", c=(3446.0, -497.0), hw=6, top=120, r=6.5, rise=15, big=True),
]
CLOCK = (3348.0, -541.0)       # the clock and statue group over the entrance, on the facade
OPERA_APEX = (3419, -488)      # the Salle Garnier's hipped roof

# dressed stone, value graded dark at the base to light at the cornice; a block per part
WALL = WALL_HI = "smooth_sandstone"         # the ashlar of the upper storeys
RUSTIC = PILASTER = "cut_sandstone"         # rusticated ground storey, quoins and the order's pilasters
PLINTH = "sandstone"
FRIEZE = KEY = "chiseled_sandstone"
SILL = "smooth_sandstone_slab[type=top]"
LEDGE = "smooth_sandstone_slab[type=top]"   # string course, one block out
CORNICE_LIP = "smooth_sandstone_slab[type=top]"
BALUSTRADE = "sandstone_wall"
PEDESTAL = "smooth_sandstone"
GLASS = "gray_stained_glass"
ROOF = {
    "copper": ("waxed_oxidized_cut_copper", "waxed_oxidized_cut_copper_stairs"),
    "grey": ("polished_andesite", "polished_andesite_stairs"),
    "light": ("polished_diorite", "polished_diorite_stairs"),
    "stone": ("smooth_sandstone", "smooth_sandstone_stairs"),
    "glass": ("tinted_glass", None),
}
DIRS4 = [(1, 0, "east"), (-1, 0, "west"), (0, 1, "south"), (0, -1, "north")]
OPP = {"east": "west", "west": "east", "south": "north", "north": "south"}


def noise(x: float, y: float, seed: int, scale: float) -> float:
    """Smooth value noise in [0, 1)."""
    def h(ix, iy):
        n = (ix * 374761393 + iy * 668265263 + seed * 1442695041) & 0xFFFFFFFF
        n = ((n ^ (n >> 13)) * 1274126177) & 0xFFFFFFFF
        return (n & 0xFFFF) / 65536
    fx, fy = x / scale, y / scale
    ix, iy = math.floor(fx), math.floor(fy)
    tx, ty = fx - ix, fy - iy
    sx, sy = tx * tx * (3 - 2 * tx), ty * ty * (3 - 2 * ty)
    a, b, c, d = h(ix, iy), h(ix + 1, iy), h(ix, iy + 1), h(ix + 1, iy + 1)
    return a + (b - a) * sx + (c - a) * sy + (a - b - c + d) * sx * sy


# ---------------------------------------------------------------- data

class Scan:
    def __init__(self):
        d = json.loads(SCAN.read_text())
        self.d = d
        self.x1, self.z1 = d["x1"], d["z1"]
        self.S, self.G, self.F, self.T = d["surface_y"], d["ground_y"], d["footprint"], d["track"]
        self.rows, self.cols = len(self.S), len(self.S[0])

    def ok(self, x, z):
        return 0 <= z - self.z1 < self.rows and 0 <= x - self.x1 < self.cols

    def s(self, x, z):
        return self.S[z - self.z1][x - self.x1]

    def g(self, x, z):
        return self.G[z - self.z1][x - self.x1]

    def f(self, x, z):
        return self.ok(x, z) and self.F[z - self.z1][x - self.x1] == 1

    def t(self, x, z):
        return self.ok(x, z) and self.T[z - self.z1][x - self.x1] == 1


def photo_rgb(scan: Scan) -> dict:
    """Mean photo colour of every scan column, cached in casino_photo/rgb.json."""
    cache = PHOTO / "rgb.json"
    if cache.exists():
        return json.loads(cache.read_text())
    from generators.circuit.common import Frame
    fr = Frame.load("monaco05")
    PHOTO.mkdir(parents=True, exist_ok=True)
    idx = json.loads((APP / "out/geo/monaco05.ign.z19.json").read_text())
    tiles = {(t["x"], t["y"]): t for t in idx["tiles"]}
    loaded = {}

    def tile(tx, ty):
        if (tx, ty) not in loaded:
            t = tiles.get((tx, ty))
            if not t:
                loaded[(tx, ty)] = None
            else:
                bmp = PHOTO / f"{tx}_{ty}.bmp"
                if not bmp.exists():
                    subprocess.run(["sips", "-s", "format", "bmp", str(APP / t["file"]), "--out", str(bmp)],
                                   capture_output=True, check=True)
                b = bmp.read_bytes()
                off = struct.unpack("<I", b[10:14])[0]
                w, h = struct.unpack("<ii", b[18:26])
                loaded[(tx, ty)] = (b, off, w, abs(h), h < 0)
        return loaded[(tx, ty)]

    def px(lat, lon):
        n = 2 ** 19
        xf = (lon + 180) / 360 * n
        yf = (1 - math.log(math.tan(math.radians(lat)) + 1 / math.cos(math.radians(lat))) / math.pi) / 2 * n
        t = tile(int(xf), int(yf))
        if not t:
            return None
        b, off, w, h, topdown = t
        X, Y = int((xf - int(xf)) * 256), int((yf - int(yf)) * 256)
        if not topdown:
            Y = h - 1 - Y
        i = off + Y * ((w * 3 + 3) // 4 * 4) + X * 3
        return b[i + 2], b[i + 1], b[i]

    rgb = []
    for r in range(scan.rows):
        row = []
        for c in range(scan.cols):
            acc, n = [0, 0, 0], 0
            for fx in (0.25, 0.75):
                for fz in (0.25, 0.75):
                    p = px(*fr.latlon(scan.x1 + c - 0.5 + fx, scan.z1 + r - 0.5 + fz))
                    if p:
                        acc = [a + q for a, q in zip(acc, p)]
                        n += 1
            row.append([round(a / n) for a in acc] if n else None)
        rgb.append(row)
    out = {"x1": scan.x1, "z1": scan.z1, "rgb": rgb}
    cache.write_text(json.dumps(out))
    return out


def roof_class(rgb) -> str:
    r, g, b = rgb
    _, l, _ = colorsys.rgb_to_hls(r / 255, g / 255, b / 255)
    if l < 0.25:
        return "glass"
    if r > g + 6 and r > b + 15:
        return "stone"
    if g - (r + b) / 2 >= 7:
        return "copper"
    return "light" if l >= 0.62 else "grey"


# ---------------------------------------------------------------- design

class Casino:
    def __init__(self, before: Path | None):
        self.sc = Scan()
        self.before = before
        self.b = self.axis()
        self.a = (-self.b[1], self.b[0])
        self.cells: dict = {}           # (x, y, z) -> block, the design so far
        self.stage: dict = {}           # (x, y, z) -> pass number that last set it
        self.passno = 1

    # frame
    def axis(self):
        sc = self.sc
        pts = [(sc.x1 + c, sc.z1 + r) for r in range(sc.rows) for c in range(sc.cols) if sc.F[r][c]]
        mx = sum(p[0] for p in pts) / len(pts)
        mz = sum(p[1] for p in pts) / len(pts)
        sxx = sum((p[0] - mx) ** 2 for p in pts)
        szz = sum((p[1] - mz) ** 2 for p in pts)
        sxz = sum((p[0] - mx) * (p[1] - mz) for p in pts)
        ang = 0.5 * math.atan2(2 * sxz, sxx - szz)
        b = (math.cos(ang), math.sin(ang))
        if b[1] > 0:
            b = (-b[0], -b[1])
        return b

    def uv(self, x, z):
        px, pz = x - ORIGIN[0], z - ORIGIN[1]
        return px * self.a[0] + pz * self.a[1], px * self.b[0] + pz * self.b[1]

    def set(self, x, y, z, block):
        if not (BX0 <= x <= BX1 and YMIN <= y <= YMAX and BZ0 <= z <= BZ1):
            return
        if self.sc.t(x, z) or (x, z) in STRIP:
            return                       # never on the track
        self.cells[(x, y, z)] = block
        self.stage[(x, y, z)] = self.passno

    # ---- massing from the scan
    def plan(self):
        sc = self.sc
        X = range(XMIN, XMAX + 1)
        Z = range(ZMIN, ZMAX + 1)
        # marquise: outside the outline, in front of the entrance, a canopy over the forecourt
        self.marq = set()
        for x in X:
            for z in Z:
                if not sc.ok(x, z) or sc.f(x, z) or sc.t(x, z):
                    continue
                u, v = self.uv(x, z)
                if -16 <= u <= 0.5 and abs(v) <= 15 and 8 <= sc.s(x, z) - sc.g(x, z) <= 20:
                    self.marq.add((x, z))
        hs = sorted(sc.s(x, z) for x, z in self.marq)
        self.marq_y = hs[len(hs) // 2] if hs else 82
        # the building: outline less open courts, plus eaves and the towers' fronts the outline misses
        m = set()
        for x in X:
            for z in Z:
                if sc.f(x, z) and sc.s(x, z) - sc.g(x, z) >= 3 and (x, z) not in self.marq:
                    m.add((x, z))
        fp = {(x, z) for x in X for z in Z if sc.f(x, z)}

        def near(x, z, cells, rad):
            return any((x + dx, z + dz) in cells for dx in range(-rad, rad + 1) for dz in range(-rad, rad + 1))

        for x in X:
            for z in Z:
                if (x, z) in m or (x, z) in self.marq or not sc.ok(x, z) or sc.t(x, z):
                    continue
                if sc.s(x, z) - sc.g(x, z) >= 5 and near(x, z, fp, 2):
                    m.add((x, z))
        # grow on the Place du Casino side, where the towers and pavilions stand proud of the outline
        frontier = [p for p in m]
        dist = {p: 0 for p in m}
        while frontier:
            nxt = []
            for x, z in frontier:
                for dx, dz, _ in DIRS4:
                    q = (x + dx, z + dz)
                    if q in dist or q in self.marq or not sc.ok(*q) or sc.t(*q):
                        continue
                    if not (3330 <= q[0] <= 3400 and -590 <= q[1] <= -490):
                        continue
                    if sc.s(*q) - sc.g(*q) < 8 or dist[(x, z)] >= 14:
                        continue
                    dist[q] = dist[(x, z)] + 1
                    m.add(q)
                    nxt.append(q)
            frontier = nxt
        # roof heightfield: median of the scan over the building's own 3x3, at least 4 over the ground
        R = {}
        for x, z in m:
            vals = sorted(sc.s(x + dx, z + dz) for dx in (-1, 0, 1) for dz in (-1, 0, 1) if (x + dx, z + dz) in m)
            R[(x, z)] = max(vals[len(vals) // 2], sc.g(x, z) + 4)
        self.Rscan = R
        # the scan is noisy: square the plan up in the building's own frame and find its roof regions
        m = self.regularise(m, R)
        self.mask = m
        # towers: a flat-topped square shaft under each dome
        self.tower_of = {}
        self.fixed = {}
        for i, t in enumerate(TOWERS):
            tu, tv = self.uv(*t["c"])
            for x, z in m:
                u, v = self.uv(x, z)
                if abs(u - tu) <= t["hw"] + 0.5 and abs(v - tv) <= t["hw"] + 0.5:
                    self.fixed[(x, z)] = (f"tower{i}", t["top"])
                    self.tower_of[(x, z)] = i
        # facade layers: d1 touches the outside, d2 is the next one in
        out = lambda x, z: (x, z) not in m
        self.d1 = {p for p in m if any(out(p[0] + dx, p[1] + dz) for dx in (-1, 0, 1) for dz in (-1, 0, 1))}
        self.d2 = {p for p in m if p not in self.d1 and
                   any((p[0] + dx, p[1] + dz) in self.d1 for dx in (-1, 0, 1) for dz in (-1, 0, 1))}
        # the clock attic over the entrance, from the facade's own front line back four blocks
        cu, cv = self.uv(*CLOCK)
        front = [self.uv(x, z)[0] for x, z in self.d1
                 if abs(self.uv(x, z)[1] - cv) <= 4.5 and abs(self.uv(x, z)[0] - cu) < 8]
        self.clock_uf = min(front) if front else cu
        self.clock = set()
        for x, z in m:
            u, v = self.uv(x, z)
            if -0.5 <= u - self.clock_uf <= 4.0 and abs(v - cv) <= 4.5 and (x, z) not in self.fixed:
                self.fixed[(x, z)] = ("clock", CLOCK_TOP)
                self.clock.add((x, z))
        self.R = self.heights()
        # roof colour from the photo, 3x3 mean
        P = photo_rgb(sc)
        self.cls = {}
        for x, z in m:
            acc, n = [0, 0, 0], 0
            for dx in (-1, 0, 1):
                for dz in (-1, 0, 1):
                    r, c = z + dz - P["z1"], x + dx - P["x1"]
                    if 0 <= r < len(P["rgb"]) and 0 <= c < len(P["rgb"][0]) and P["rgb"][r][c]:
                        acc = [a + q for a, q in zip(acc, P["rgb"][r][c])]
                        n += 1
            self.cls[(x, z)] = roof_class([a / n for a in acc]) if n else "copper"
        # 5x5 majority so roofs read as areas, not speckle
        sm = {}
        for x, z in m:
            votes = {}
            for dx in range(-2, 3):
                for dz in range(-2, 3):
                    k = self.cls.get((x + dx, z + dz))
                    if k:
                        votes[k] = votes.get(k, 0) + 1
            sm[(x, z)] = max(votes, key=votes.get)
        self.cls = sm

    def regularise(self, m, R):
        """The plan squared up on a coarse grid in the building's frame, and its roof regions.

        Each world column falls in one COARSE x COARSE cell of the (u, v) frame; a cell is inside when
        most of its columns are, then spurs and notches are filled, so every wall is a straight line in
        the building's frame. Each coarse cell's level is the median scan in it, snapped to LEVEL_STEP;
        regions of one level smaller than MIN_REGION coarse cells join their nearest neighbour."""
        sc = self.sc
        cells = {}
        for x in range(BX0, BX1 + 1):
            for z in range(BZ0, BZ1 + 1):
                if not sc.ok(x, z):
                    continue
                u, v = self.uv(x, z)
                cells.setdefault((math.floor(u / COARSE), math.floor(v / COARSE)), []).append((x, z))
        self.ckey = {p: k for k, l in cells.items() for p in l}
        inside = {k for k, l in cells.items() if 2 * sum(p in m for p in l) >= len(l)}
        n4 = lambda k: [(k[0] + 1, k[1]), (k[0] - 1, k[1]), (k[0], k[1] + 1), (k[0], k[1] - 1)]
        for _ in range(4):
            new = set(inside)
            for k in cells:
                c = sum(q in inside for q in n4(k))
                if k in inside and c <= 1:
                    new.discard(k)
                elif k not in inside and c >= 3:
                    new.add(k)
            inside = new
        m2 = {p for k in inside for p in cells[k]
              if p not in self.marq and not sc.t(*p) and p not in STRIP}
        # coarse levels
        h = {}
        for k in inside:
            vals = sorted(R[p] for p in cells[k] if p in R)
            if vals:
                h[k] = vals[len(vals) // 2]
        todo = [k for k in inside if k not in h]
        while todo:
            left = []
            for k in todo:
                nb = [h[q] for q in n4(k) if q in h]
                if nb:
                    h[k] = sorted(nb)[len(nb) // 2]
                else:
                    left.append(k)
            if len(left) == len(todo):
                for k in left:
                    h[k] = 80
                break
            todo = left
        q = {k: round(v / LEVEL_STEP) for k, v in h.items()}
        # regions: connected cells of one level; small ones merge into the neighbour nearest in level
        while True:
            lab, regs = {}, []
            for k in q:
                if k in lab:
                    continue
                lab[k] = len(regs)
                reg, st = [k], [k]
                while st:
                    a = st.pop()
                    for b in n4(a):
                        if b in q and b not in lab and q[b] == q[k]:
                            lab[b] = lab[k]
                            reg.append(b)
                            st.append(b)
                regs.append(reg)
            changed = False
            for reg in sorted(regs, key=len):
                if len(reg) >= MIN_REGION:
                    break
                lv = q[reg[0]]
                if any(q[k] != lv for k in reg):
                    continue
                border = {}
                for a in reg:
                    for b in n4(a):
                        if b in q and q[b] != lv:
                            border[q[b]] = border.get(q[b], 0) + 1
                if not border:
                    continue
                best = min(border, key=lambda L: (abs(L - lv), -border[L]))
                for a in reg:
                    q[a] = best
                changed = True
            if not changed:
                break
        self.creg = lab
        self.clev = {}
        for i, reg in enumerate(regs):
            vals = sorted(h[k] for k in reg)
            self.clev[i] = vals[len(vals) // 2]
        return m2

    def heights(self):
        """Roof heights: one cornice per group of regions, a hipped roof behind a walkway.

        Regions whose levels differ by less than UPPER_STEP form a group (one block of the building);
        the group's cornice is the median scan just inside its edge, the same all round it. Behind the
        cornice a one-block walkway, then the roof rises one a block (hipped) up to the regions' own
        levels, blurred so the roof surfaces are planes, not steps."""
        m = self.mask
        reg = {}
        for p in m:
            reg[p] = self.fixed[p][0] if p in self.fixed else self.creg[self.ckey[p]]
        lev = dict(self.clev)
        for p, (name, top) in self.fixed.items():
            lev[name] = top
        parent = {r: r for r in set(reg.values())}

        def find(a):
            while parent[a] != a:
                parent[a] = parent[parent[a]]
                a = parent[a]
            return a
        pairs = set()
        for (x, z), r in reg.items():
            if isinstance(r, str):
                continue
            for dx, dz in ((1, 0), (0, 1), (1, 1), (1, -1)):
                r2 = reg.get((x + dx, z + dz))
                if r2 is None or isinstance(r2, str) or r2 == r:
                    continue
                pairs.add((min(r, r2), max(r, r2)))
        lo = {r: lev[r] for r in parent}
        hi = dict(lo)
        for a, b in sorted(pairs, key=lambda e: abs(lev[e[0]] - lev[e[1]])):
            fa, fb = find(a), find(b)
            if fa == fb or abs(lev[a] - lev[b]) >= UPPER_STEP:
                continue
            if max(hi[fa], hi[fb]) - min(lo[fa], lo[fb]) > GROUP_SPAN:
                continue
            parent[fa] = fb
            lo[fb], hi[fb] = min(lo[fa], lo[fb]), max(hi[fa], hi[fb])
        # a raised group wholly inside another is its roof (a skylight hall, the opera's hip), not an attic
        while True:
            grp = {p: find(r) for p, r in reg.items()}
            nbrs = {}
            for (x, z), g in grp.items():
                if isinstance(g, str):
                    continue
                for dx in (-1, 0, 1):
                    for dz in (-1, 0, 1):
                        g2 = grp.get((x + dx, z + dz), "outside")
                        if g2 != g:
                            nbrs.setdefault(g, set()).add(g2)
            merged = False
            size = {}
            for g in grp.values():
                size[g] = size.get(g, 0) + 1
            for g, ns in nbrs.items():
                real = [n for n in ns if not isinstance(n, str)]
                if size[g] < MIN_GROUP and real:
                    g2 = min(real, key=lambda n: abs(lev[n] - lev[g]))
                    parent[g] = g2
                    lo[g2], hi[g2] = min(lo[g], lo[g2]), max(hi[g], hi[g2])
                    merged = True
                    break
                ns = {n for n in ns if not (isinstance(n, str) and n != "outside")}
                if len(ns) == 1 and "outside" not in ns:
                    (g2,) = ns
                    if lev[g] > lev[g2] and hi[g] > hi[g2]:
                        parent[g] = g2
                        lo[g2], hi[g2] = min(lo[g], lo[g2]), max(hi[g], hi[g2])
                        merged = True
                if merged:
                    break
            if not merged:
                break
        self.grp = grp
        # distance to the group's own edge (8-connected)
        d = {}
        front = []
        for (x, z), g in grp.items():
            if any(grp.get((x + dx, z + dz)) != g for dx in (-1, 0, 1) for dz in (-1, 0, 1)):
                d[(x, z)] = 0
                front.append((x, z))
        while front:
            nxt = []
            for x, z in front:
                for dx in (-1, 0, 1):
                    for dz in (-1, 0, 1):
                        q = (x + dx, z + dz)
                        if q in grp and q not in d and grp[q] == grp[(x, z)]:
                            d[q] = d[(x, z)] + 1
                            nxt.append(q)
            front = nxt
        self.dist = d
        # cornice per group: the median scan one to three blocks inside the edge
        rim = {}
        for p, g in grp.items():
            if 1 <= d[p] <= 3:
                rim.setdefault(g, []).append(self.Rscan.get(p, lev[reg[p]]))
        C = {}
        for g in set(grp.values()):
            if isinstance(g, str):
                C[g] = lev[g]
                continue
            vals = sorted(rim.get(g) or [lev[g]])
            C[g] = vals[len(vals) // 2]
        self.cornice = C
        H = {}
        for (x, z), g in grp.items():
            if isinstance(g, str):
                H[(x, z)] = lev[g]
                continue
            acc, n = 0, 0
            for dx in range(-BLUR, BLUR + 1):
                for dz in range(-BLUR, BLUR + 1):
                    q = (x + dx, z + dz)
                    if grp.get(q) == g:
                        acc += lev[reg[q]]
                        n += 1
            cap = max(C[g], round(acc / n))
            H[(x, z)] = min(C[g] + max(0, d[(x, z)] - 1), cap)
        return H

    def top(self, x, z):
        """What stands highest in a column: the roof inside the building, the ground outside it."""
        if (x, z) in self.R:
            return self.R[(x, z)]
        return self.sc.g(x, z) if self.sc.ok(x, z) else YMIN

    # ---- facade description of a wall cell
    def face(self, x, z, lower):
        """Normal (towards `lower` cells), along-coordinate and whether the cell is a corner."""
        nx = sum(dx for dx in (-1, 0, 1) for dz in (-1, 0, 1) if (dx or dz) and lower(x + dx, z + dz))
        nz = sum(dz for dx in (-1, 0, 1) for dz in (-1, 0, 1) if (dx or dz) and lower(x + dx, z + dz))
        na = nx * self.a[0] + nz * self.a[1]
        nb = nx * self.b[0] + nz * self.b[1]
        u, v = self.uv(x, z)
        along_b = abs(na) >= abs(nb)     # the face looks along A, so it runs along B
        s = v if along_b else u
        corner = (min(abs(na), abs(nb)) > 0.6 * max(abs(na), abs(nb), 1e-9))
        return along_b, s, corner, (nx, nz)

    def role(self, s, y, top, base, corner, inner=False):
        """What a wall cell is, from the cornice down: storeys hang from the cornice, so every window
        on a face lines up however the ground falls under it."""
        if y >= top:
            return "cornice"
        if y == top - 1:
            return "frieze"
        t0 = top - 3
        r = STOREY - 1 - (t0 - y) % STOREY
        sb = y - r
        if y <= base + 1 and not inner:
            return "plinth"
        g0 = base + 2
        ground = sb <= g0 < sb + STOREY
        if r == 0 and sb > base + 1:
            return "string"
        if corner:
            return "quoin"
        q = math.floor(s + 2) % BAY
        lo, hi = max(sb + 3, base + 2), sb + 10
        if hi - lo < 4 or y > t0:
            return "pilaster" if q in (5, 6) else ("rustic" if ground else "wall")
        if q in (5, 6):
            return "pilaster"
        if lo <= y < hi and q in (0, 1, 2, 3):
            return "open"
        if y == hi and q in (1, 2):
            return "open"
        if y == hi + 1 and q in (1, 2):
            return "key"
        if y == lo - 1 and q in (0, 1, 2, 3):
            return "sill"
        return "rustic" if ground else "wall"

    def block_for(self, role):
        return {"plinth": PLINTH, "rustic": RUSTIC, "quoin": RUSTIC, "pilaster": PILASTER,
                "string": WALL, "frieze": FRIEZE, "key": KEY, "cornice": WALL, "sill": SILL}.get(role, WALL)

    # ---- pass 1 and 2: walls and roofs
    def shell(self, detail: bool):
        sc, H, m = self.sc, self.R, self.mask
        top = self.top
        tow, d = self.tower_of, self.dist
        # facade base: one above the lowest outside ground it faces
        base = {}
        for x, z in self.d1:
            gs = [sc.g(x + dx, z + dz) for dx in (-1, 0, 1) for dz in (-1, 0, 1)
                  if (x + dx, z + dz) not in m and sc.ok(x + dx, z + dz)]
            base[(x, z)] = min(gs + [sc.g(x, z)]) + 1 if gs else sc.g(x, z)
        self.base_d1 = base
        # every wall column: the block's edge where something next to it is lower
        walls = {}
        for (x, z), Hc in H.items():
            low = min(top(x + dx, z + dz) for dx in (-1, 0, 1) for dz in (-1, 0, 1) if dx or dz)
            if d[(x, z)] == 0 and low < Hc:
                walls[(x, z)] = low
        info = {p: self.face(*p, lambda xx, zz, Hc=H[p]: top(xx, zz) < Hc - 1) for p in walls}
        corner_zone = set()
        for p, (ab, sv, corner, _) in info.items():
            if corner:
                corner_zone.add(p)
                continue
            for dx in range(-2, 3):
                for dz in range(-2, 3):
                    q = (p[0] + dx, p[1] + dz)
                    if q in info and info[q][0] != ab and H[q] == H[p]:
                        corner_zone.add(p)
        self.open_d1 = set()
        for (x, z), Hc in H.items():
            kind = self.cls[(x, z)]
            body = ROOF[kind][0] if kind != "glass" else "waxed_oxidized_cut_copper"
            if kind == "stone":
                body = WALL
            if (x, z) not in walls:
                # a roof face: the step's side in the roof's own block, then the roof cell
                low = min(top(x + dx, z + dz) for dx in (-1, 0, 1) for dz in (-1, 0, 1) if dx or dz)
                for y in range(low + 1, Hc):
                    self.set(x, y, z, body)
                self.set(x, Hc, z, WALL if d[(x, z)] == 0 else self.roof_block(x, z, kind))
                continue
            inner = (x, z) not in self.d1
            b0 = walls[(x, z)] + 1 if inner else base[(x, z)]
            ab, sv, _, _ = info[(x, z)]
            if (x, z) in tow:            # a tower's face: one opening centred on it
                t = TOWERS[tow[(x, z)]]
                tu, tv = self.uv(*t["c"])
                sv = sv - (tv if ab else tu) - 2.5
            corner = (x, z) in corner_zone
            for y in range(b0, Hc + 1):
                if not detail:
                    self.set(x, y, z, WALL)
                    continue
                rl = self.role(sv, y, Hc, b0, corner, inner)
                if rl == "open":
                    if inner:
                        self.set(x, y, z, GLASS)
                        continue
                    self.open_d1.add((x, y, z))
                    self.set(x, y, z, "air")
                    for dx, dz, _ in DIRS4:
                        q = (x + dx, z + dz)
                        if q in m and q not in self.d1 and H[q] >= y:
                            self.set(q[0], y, q[1], GLASS)
                    continue
                self.set(x, y, z, WALL if rl == "sill" else self.block_for(rl))
                # the string-course ledge and the window sills, one block out
                if rl in ("string", "sill") and not inner:
                    for dx, dz, _ in DIRS4:
                        q = (x + dx, z + dz)
                        if q in m or q in self.marq or not sc.ok(*q) or sc.g(*q) >= y:
                            continue
                        if self.stage.get((q[0], y, q[1])) == self.passno:
                            continue
                        self.set(q[0], y, q[1], LEDGE)
            if not detail or (x, z) in self.fixed:
                continue
            # cornice overhang one out all round, and the balustrade on the edge
            for dx in (-1, 0, 1):
                for dz in (-1, 0, 1):
                    q = (x + dx, z + dz)
                    if q in self.marq or not sc.ok(*q) or top(*q) >= Hc - 1:
                        continue
                    if (q[0], Hc, q[1]) in self.cells and self.stage.get((q[0], Hc, q[1])) == self.passno:
                        continue
                    self.set(q[0], Hc, q[1], CORNICE_LIP)
            # one row of balustrade on the cells that face the drop square on, pedestals on the bays
            if any(top(x + dx, z + dz) < Hc - 1 for dx, dz, _ in DIRS4):
                qq = math.floor(sv + 2) % BAY
                self.set(x, Hc + 1, z, PEDESTAL if (corner or qq == 5) else BALUSTRADE)

    def roof_block(self, x, z, kind):
        R = self.R
        Rc = R[(x, z)]
        body, stairs = ROOF[kind]
        if kind == "glass":
            u, v = self.uv(x, z)
            return "waxed_oxidized_cut_copper" if math.floor(u) % 6 == 0 else body
        if not stairs:
            return body
        best = None
        for dx, dz, facing in DIRS4:
            q = (x + dx, z + dz)
            if q in R and R[q] == Rc - 1:
                opp = (x - dx, z - dz)
                if self.top(*opp) >= Rc:
                    best = facing
                    break
        if best:
            return f"{stairs}[facing={OPP[best]},half=bottom]"
        return body

    # ---- pass 3: towers, domes, the clock group, the opera's finial
    def towers(self):
        for t in TOWERS:
            cx, cz = t["c"]
            r, rise, yb = t["r"], t["rise"], t["top"] + 1
            # drum cornice: a ring one out with upside-down stairs under it
            ring = math.ceil(r + 1.5)
            for x in range(int(cx) - ring - 1, int(cx) + ring + 2):
                for z in range(int(cz) - ring - 1, int(cz) + ring + 2):
                    d = math.hypot(x - cx, z - cz)
                    h = lambda dd: rise * math.sqrt(max(0.0, 1 - (dd / r) ** 2)) if dd <= r else -1
                    if d <= r:
                        topy = yb + round(h(d))
                        loy = yb + max(0, round(h(d + 1.0)))
                        ang = math.atan2(z - cz, x - cx)
                        rib = abs(math.sin(4 * ang)) < 0.22 and d > 1.2
                        for y in range(min(loy, topy), topy + 1):
                            self.set(x, y, z, "waxed_oxidized_copper" if rib else "waxed_oxidized_cut_copper")
                        if d >= r - 1.0:
                            self.set(x, yb - 1, z, "smooth_sandstone")
                    elif d <= r + 1.0:
                        self.set(x, yb - 1, z, "smooth_sandstone_slab[type=top]")
                        self.set(x, yb, z, BALUSTRADE if t["big"] else "air")
            # lantern on the crown, then the gilt finial
            ytop = yb + rise
            ix, iz = round(cx), round(cz)
            if t["big"]:
                for dx in (-1, 0, 1):
                    for dz in (-1, 0, 1):
                        for y in range(ytop + 1, ytop + 3):
                            post = dx != 0 and dz != 0
                            self.set(ix + dx, y, iz + dz, "sandstone_wall" if post else
                                     ("gold_block" if dx == 0 and dz == 0 else "air"))
                        self.set(ix + dx, ytop + 3, iz + dz, "waxed_oxidized_cut_copper_slab[type=bottom]")
                self.set(ix, ytop + 3, iz, "waxed_oxidized_cut_copper")
                self.set(ix, ytop + 4, iz, "gold_block")
                self.set(ix, ytop + 5, iz, "lightning_rod[facing=up]")
            else:
                self.set(ix, ytop + 1, iz, "sandstone_wall")
                self.set(ix, ytop + 2, iz, "gold_block")
                self.set(ix, ytop + 3, iz, "lightning_rod[facing=up]")
        # the clock over the entrance: a white face in a gilt ring on the attic, statues either side
        cu, cv = self.uv(*CLOCK)
        cy = 104
        for x, z in self.clock:
            if (x, z) not in self.d1:
                continue
            u, v = self.uv(x, z)
            for y in range(cy - 2, cy + 3):
                d = math.hypot(v - cv, (y - cy) * 1.0)
                if d <= 1.3:
                    self.set(x, y, z, "smooth_quartz" if d > 0.5 else "black_concrete")
                elif d <= 2.4:
                    self.set(x, y, z, "gold_block")
            self.set(x, 106, z, "smooth_sandstone_slab[type=bottom]")
        for side in (-1, 1):
            # statues stand on the cornice beside the attic, in the facade's outer layer
            best = None
            for x, z in self.d1:
                u, v = self.uv(x, z)
                if abs(v - (cv + side * 5.5)) < 0.8 and abs(u - self.clock_uf) < 2:
                    if best is None or u < best[0]:
                        best = (u, x, z)
            if best:
                _, x, z = best
                top = self.R[(x, z)]
                self.set(x, top, z, "smooth_quartz")
                self.set(x, top + 1, z, "quartz_pillar[axis=y]")
                self.set(x, top + 2, z, "quartz_pillar[axis=y]")
                self.set(x, top + 3, z, "smooth_quartz_slab[type=bottom]")
        # the Salle Garnier's hipped roof: a gilt finial on its apex
        ax, az = OPERA_APEX
        cand = [(self.R[(x, z)], x, z) for x in range(ax - 4, ax + 5) for z in range(az - 4, az + 5) if (x, z) in self.R]
        if cand:
            h, x, z = max(cand)
            self.set(x, h, z, "waxed_oxidized_copper")
            self.set(x, h + 1, z, "waxed_oxidized_cut_copper_slab[type=bottom]")
            self.set(x, h + 2, z, "gold_block")
            self.set(x, h + 3, z, "lightning_rod[facing=up]")

    # ---- pass 4: the marquise, doors, red carpet and forecourt lamps
    def entrance(self):
        sc = self.sc
        my = self.marq_y
        edge = {p for p in self.marq if any((p[0] + dx, p[1] + dz) not in self.marq and (p[0] + dx, p[1] + dz) not in self.mask
                                             for dx, dz, _ in DIRS4)}
        for x, z in self.marq:
            u, v = self.uv(x, z)
            if (x, z) in edge:
                self.set(x, my, z, "polished_blackstone")
                self.set(x, my + 1, z, "gold_block" if math.floor(v) % 6 == 0 else "iron_bars")
                self.set(x, my - 1, z, "polished_blackstone_slab[type=top]")
            else:
                self.set(x, my, z, "glass" if math.floor(v) % 4 else "polished_blackstone")
        # lamps hung under the front edge, posts at the outer corners
        fronts = sorted((self.uv(x, z)[1], x, z) for x, z in edge if self.uv(x, z)[0] < -6)
        for i, (v, x, z) in enumerate(fronts):
            if i % 4 == 2:
                self.set(x, my - 2, z, "iron_chain[axis=y]")
                self.set(x, my - 3, z, "lantern[hanging=true]")
        for v, x, z in (fronts[:1] + fronts[-1:]):
            for y in range(sc.g(x, z) + 1, my - 1):
                self.set(x, y, z, "polished_blackstone_wall")
        # doors: the three openings under the marquise run down to the steps, glazed and lit from within
        cu, cv = self.uv(*CLOCK)
        for (x, z) in self.d1:
            u, v = self.uv(x, z)
            if abs(v - cv) > 10.5 or abs(u - cu) >= 4:
                continue
            col = [y for (xx, y, zz) in self.open_d1 if xx == x and zz == z]
            if not col:
                continue
            for y in range(self.base_d1[(x, z)], min(col)):
                self.set(x, y, z, "air")
                self.open_d1.add((x, y, z))
        for (x, y, z) in list(self.open_d1):
            u, v = self.uv(x, z)
            if abs(v - cv) <= 4.5 and abs(u - cu) < 4 and y < my:
                for dx, dz, _ in DIRS4:
                    q = (x + dx, z + dz)
                    if q in self.d2:
                        self.set(q[0], y, q[1], "orange_stained_glass")
        # red carpet from the doors across the forecourt, under the marquise
        for x in range(XMIN, XMAX + 1):
            for z in range(-575, -505):
                if (x, z) in self.mask or not sc.ok(x, z) or sc.t(x, z):
                    continue
                u, v = self.uv(x, z)
                if abs(v - cv) <= 2.5 and -14 <= u - cu <= 1:
                    self.set(x, sc.g(x, z) + 1, z, "red_carpet")
        # two candelabra lamps flanking the carpet at the marquise's front
        for side in (-1, 1):
            best = None
            for x in range(3320, 3360):
                for z in range(-570, -515):
                    u, v = self.uv(x, z)
                    dd = math.hypot(u - (cu - 15), v - (cv + side * 7))
                    if (best is None or dd < best[0]) and (x, z) not in self.mask and (x, z) not in self.marq and not sc.t(x, z):
                        best = (dd, x, z)
            if best:
                _, x, z = best
                g = sc.g(x, z)
                self.set(x, g + 1, z, "polished_blackstone")
                for y in range(g + 2, g + 7):
                    self.set(x, y, z, "polished_blackstone_wall")
                self.set(x, g + 7, z, "gold_block")
                for dx, dz, _ in DIRS4:
                    self.set(x + dx, g + 7, z + dz, "lantern[hanging=false]")
                self.set(x, g + 8, z, "lantern[hanging=false]")

    # ---- clearing what earlier passes left inside the Casino's extent
    def clear_leftovers(self):
        if not self.before or not self.before.exists():
            return 0
        g = json.loads(self.before.read_text())
        pal = g["palette"]
        W = g["size"][0]
        cols = set(self.mask) | set(self.marq)
        n = 0
        for l, layer in enumerate(g["layers"]):
            y = YMIN + l
            for f, row in enumerate(layer):
                z = ZMIN + f
                for i, ch in enumerate(row):
                    if ch in (" ", "."):
                        continue
                    x = XMAX - i
                    if (x, z) not in cols or y <= self.sc.g(x, z) or (x, y, z) in self.final_cells:
                        continue
                    if pal.get(ch, "air") in ("air", "cave_air"):
                        continue
                    self.set(x, y, z, "air")
                    n += 1
        assert W == XMAX - XMIN + 1
        return n

    def clear_previous(self):
        """Clear what the last version of this design put that this one does not."""
        if not PREVIOUS.exists():
            return 0
        g = json.loads(PREVIOUS.read_text())
        pal = g["palette"]
        n = 0
        mine = self.final_cells
        for l, layer in enumerate(g["layers"]):
            y = YMIN + l
            for f, row in enumerate(layer):
                z = ZMIN + f
                for i, ch in enumerate(row):
                    if ch in (" ", ".") or pal.get(ch, "air") in ("air", "cave_air"):
                        continue
                    x = XMAX - i
                    if (x, y, z) in mine or (self.sc.ok(x, z) and y <= self.sc.g(x, z)):
                        continue
                    self.set(x, y, z, "air")
                    n += 1
        return n

    # ---- writing passes
    def snapshot(self):
        return dict(self.cells)

    def run(self):
        self.plan()
        # design once to know the final cells, then again in passes with the old version cleared first
        self.shell(False); self.shell(True); self.towers(); self.entrance()
        self.final_cells = dict(self.cells)
        self.cells, self.stage = {}, {}
        passes = []
        self.passno = 1
        cleared = self.clear_leftovers() + self.clear_previous()
        self.shell(detail=False)
        passes.append(("shell", self.snapshot()))
        self.passno = 2
        self.shell(detail=True)
        passes.append(("facades", self.snapshot()))
        self.passno = 3
        self.towers()
        passes.append(("towers", self.snapshot()))
        self.passno = 4
        self.entrance()
        passes.append(("entrance", self.snapshot()))
        return passes, cleared


def write_grid(name: str, cells: dict, title: str) -> Path:
    W, H, D = XMAX - XMIN + 1, YMAX - YMIN + 1, ZMAX - ZMIN + 1
    kinds = sorted(set(cells.values()))
    fixed = {"air": "."}
    chars = [c for c in "abcefhijklmnopqrtuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789*+=-_/|<>^%&@$?;,'`()[]{}"]
    chars += [chr(n) for n in range(0xC0, 0x250) if chr(n).isalpha()]
    pal, rev = {}, {}
    for k in kinds:
        ch = fixed.get(k) or chars.pop(0)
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
    p.write_text(json.dumps({"name": title, "origin": [AT[0], AT[1], AT[2]], "facing": "south",
                             "size": [W, H, D], "palette": pal, "layers": layers}, separators=(",", ":")))
    return p


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--before", default=str(OUT / "casino_before.grid.json"),
                    help="the cube of the box before the build (bridge cube), to clear leftovers")
    a = ap.parse_args()
    c = Casino(Path(a.before))
    passes, cleared = c.run()
    prev = {}
    lines = []
    for n, (name, snap) in enumerate(passes, 1):
        diff = {k: v for k, v in snap.items() if prev.get(k) != v}
        p = write_grid(f"casino_{n}_{name}", diff, f"Casino de Monte-Carlo: {name}")
        lines.append(f"{p.name} {len(diff)}")
        prev = snap
    # the finished design in one grid: to compare against the world, or to rebuild in one put
    allp = write_grid("casino_all", prev, "Casino de Monte-Carlo")
    lines.append(f"{allp.name} {len(prev)}")
    ang = math.degrees(math.atan2(c.b[1], c.b[0]))
    xs = [k[0] for k in prev]
    ys = [k[1] for k in prev]
    zs = [k[2] for k in prev]
    print(f"casino: axis {ang:.1f} deg, mask {len(c.mask)} columns, marquise {len(c.marq)} at y {c.marq_y}, "
          f"cleared {cleared}, box x {min(xs)}..{max(xs)} y {min(ys)}..{max(ys)} z {min(zs)}..{max(zs)}; "
          + ", ".join(lines) + f"; put --at {AT[0]} {AT[1]} {AT[2]} --facing south")


if __name__ == "__main__":
    main()
