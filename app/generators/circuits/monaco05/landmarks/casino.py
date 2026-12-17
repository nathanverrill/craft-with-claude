#!/usr/bin/env python3
"""Casino de Monte-Carlo (Charles Garnier, 1878-79) at 1 block = 0.5 m, from the IGN LiDAR scan.

    python3 app/generators/circuits/monaco05/landmarks/casino.py [--before app/out/casino_before.grid.json]

Reads app/out/circuit/monaco05/casino_scan.json (surface and ground per column, OSM outline, track) and
the IGN aerial photo tiles it names, and writes four grids to app/out/, one per pass, all for

    python3 -m bridge put app/out/casino_<n>_<pass>.grid.json --at 3445 44 -740 --facing south

1 shell     walls and roofs extruded from the scan's surface cell by cell (the massing is the real roof),
            roof colour from the photo (verdigris copper, glazed roofs, stone terraces, grey zinc), and
            leftovers of earlier passes inside the Casino's extent cleared (from the --before cube)
2 facades   storeys hung from each cornice: rusticated ground storey, arched windows recessed a block
            behind pilasters, string courses with a ledge, chiseled frieze, cornice overhang, balustrade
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

# The build's box (world): x 3318..3572 (255 wide, odd), y 44..147, z -740..-428.
XMIN, XMAX, YMIN, YMAX, ZMIN, ZMAX = 3318, 3572, 44, 147, -740, -428
AT = ((XMIN + XMAX) // 2, YMIN, ZMIN)

# The building's own frame: O is the main entrance on the Place du Casino (under the clock group),
# A points from the Place front to the sea front, B along the Place front towards the north-east.
ORIGIN = (3347.5, -540.5)

STOREY = 13          # 6.5 m a storey
BAY = 8              # 4 m a bay: pilaster 2, wall 1, window 4, wall 1
MIN_RUN = 6          # a facade shorter than this gets no windows
UPPER_STEP = 6       # an inner drop this tall is a wall; less is a roof face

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

WALL_LO, WALL_HI = "cut_sandstone", "smooth_sandstone"
PLINTH = "birch_planks"
FRIEZE = KEY = "chiseled_sandstone"
BALUSTRADE = "sandstone_wall"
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
        if not (XMIN <= x <= XMAX and YMIN <= y <= YMAX and ZMIN <= z <= ZMAX):
            return
        if self.sc.t(x, z):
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
        self.mask = m
        # roof heightfield: median of the scan over the building's own 3x3, at least 4 over the ground
        R = {}
        for x, z in m:
            vals = sorted(sc.s(x + dx, z + dz) for dx in (-1, 0, 1) for dz in (-1, 0, 1) if (x + dx, z + dz) in m)
            R[(x, z)] = max(vals[len(vals) // 2], sc.g(x, z) + 4)
        # towers: a flat-topped square shaft under each dome
        self.tower_of = {}
        for i, t in enumerate(TOWERS):
            tu, tv = self.uv(*t["c"])
            for x, z in m:
                u, v = self.uv(x, z)
                if abs(u - tu) <= t["hw"] + 0.5 and abs(v - tv) <= t["hw"] + 0.5:
                    R[(x, z)] = t["top"]
                    self.tower_of[(x, z)] = i
        self.R = R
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
            if -0.5 <= u - self.clock_uf <= 4.0 and abs(v - cv) <= 4.5:
                R[(x, z)] = max(R[(x, z)], 106)
                self.clock.add((x, z))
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

    def role(self, s, y, top, base, corner, run_ok=True):
        if y >= top - 3:
            if y >= top:
                return "balustrade"
            return "cornice" if y >= top - 2 else "frieze"
        t0 = top - 4
        r = STOREY - 1 - (t0 - y) % STOREY
        sb = y - r
        if y <= base + 1:
            return "plinth"
        if r == 0 and sb > base + 1:
            return "string"
        if corner:
            return "quoin"
        q = math.floor(s + 2) % BAY
        lo, hi = max(sb + 3, base + 2), sb + 10
        if not run_ok or hi - lo < 4:
            return "pilaster" if q in (5, 6) else "wall"
        if q in (5, 6):
            return "pilaster"
        if lo <= y < hi and q in (0, 1, 2, 3):
            return "open"
        if y == hi and q in (1, 2):
            return "open"
        if y == hi + 1 and q in (1, 2):
            return "key"
        return "wall"

    def block_for(self, role, x, y, z, base, top):
        f = (y - base) / max(1, top - base)
        j = (noise(x + z, y, 7, 3.0) - 0.5) * 0.12
        low = f + j < 0.38
        if role == "plinth":
            return PLINTH if noise(x, z, 3, 2.5) < 0.8 or y == base else WALL_LO
        if role in ("wall", "open"):
            return WALL_LO if low else WALL_HI
        if role in ("pilaster", "quoin"):
            return WALL_HI if low else WALL_LO
        if role == "string":
            return WALL_HI
        if role in ("frieze", "key"):
            return FRIEZE
        if role == "cornice":
            return WALL_HI
        if role == "balustrade":
            return BALUSTRADE
        return WALL_HI

    # ---- pass 1 and 2: walls and roofs
    def shell(self, detail: bool):
        sc, R, m = self.sc, self.R, self.mask
        lower_out = lambda x, z: (x, z) not in m
        # cornice line along each facade: the outer layer's roof, smoothed over 4 blocks
        R1 = {}
        for x, z in self.d1:
            votes = {}
            for dx in range(-6, 7):
                for dz in range(-6, 7):
                    q = (x + dx, z + dz)
                    if q in self.d1 and abs(R[q] - R[(x, z)]) <= 6 and self.tower_of.get(q) == self.tower_of.get((x, z)):
                        votes[R[q]] = votes.get(R[q], 0) + 1
            R1[(x, z)] = max(votes, key=lambda k: (votes[k], k))
        # facade base: one above the lowest outside ground it faces
        base = {}
        for x, z in self.d1:
            gs = [sc.g(x + dx, z + dz) for dx in (-1, 0, 1) for dz in (-1, 0, 1)
                  if (x + dx, z + dz) not in m and sc.ok(x + dx, z + dz)]
            base[(x, z)] = min(gs + [sc.g(x, z)]) + 1 if gs else sc.g(x, z)
        # length of each facade run (cells of the outer layer facing the same way), for MIN_RUN
        info = {p: self.face(*p, lower_out) for p in self.d1}
        corner_zone = set()
        for p, (ab, s, corner, _) in info.items():
            if corner:
                corner_zone.add(p)
                continue
            for dx in range(-2, 3):
                for dz in range(-2, 3):
                    q = (p[0] + dx, p[1] + dz)
                    if q in info and info[q][0] != ab:
                        corner_zone.add(p)
        self.open_d1 = set()
        self.base_d1 = base
        tow = self.tower_of
        for x, z in self.d1:
            ab, s, _, n = info[(x, z)]
            corner = (x, z) in corner_zone
            top, b0 = R1[(x, z)], base[(x, z)]
            if (x, z) in tow:            # a tower's face: one opening centred on it
                t = TOWERS[tow[(x, z)]]
                tu, tv = self.uv(*t["c"])
                s = s - (tv if ab else tu)
            for y in range(b0, R[(x, z)] + 1):
                if not detail:
                    blk = self.block_for("wall", x, y, z, b0, top) if y < R[(x, z)] else WALL_HI
                    self.set(x, y, z, blk)
                    continue
                if y > top:
                    rl = "balustrade" if y == R[(x, z)] else "wall"
                else:
                    rl = self.role(s, y, top, b0, corner)
                if rl == "open":
                    self.open_d1.add((x, y, z))
                    self.set(x, y, z, "air")
                else:
                    self.set(x, y, z, self.block_for(rl, x, y, z, b0, top))
                # depth: the cornice overhang and the string-course ledge, one block out
                if rl in ("cornice", "string") and (y == top - 1 or rl == "string"):
                    for dx, dz, facing in DIRS4:
                        q = (x + dx, z + dz)
                        if q in m or q in self.marq or not sc.ok(*q) or sc.t(*q) or sc.g(*q) >= y:
                            continue
                        if (q[0], y, q[1]) in self.cells and self.stage.get((q[0], y, q[1])) == self.passno:
                            continue
                        blk = (f"smooth_sandstone_stairs[half=top,facing={OPP[facing]}]" if rl == "cornice"
                               else "smooth_sandstone_slab[type=top]")
                        self.set(q[0], y, q[1], blk)
        # the inner layer: glass behind every opening, wall elsewhere, roof on top
        for x, z in self.d2:
            nb = [(x + dx, z + dz) for dx in (-1, 0, 1) for dz in (-1, 0, 1) if (x + dx, z + dz) in self.d1]
            b0 = min(base[p] for p in nb)
            top = max(R1[p] for p in nb)
            for y in range(b0, min(top, R[(x, z)]) + 1):
                if y == R[(x, z)]:
                    break
                if detail and y < top - 3 and any((p[0], y, p[1]) in self.open_d1 for p in nb
                                                  if abs(p[0] - x) + abs(p[1] - z) == 1):
                    self.set(x, y, z, GLASS)
                else:
                    self.set(x, y, z, self.block_for("wall", x, y, z, b0, top) if y < top - 3 else WALL_HI)
        # everything else: inner walls (tall drops) and roof faces (short ones), then the roof itself
        for x, z in m:
            Rc = R[(x, z)]
            nbr = [self.top(x + dx, z + dz) for dx in (-1, 0, 1) for dz in (-1, 0, 1) if dx or dz]
            lo = min(nbr) + 1
            if (x, z) in self.d1:
                lo = Rc
            elif (x, z) in self.d2:
                lo = min(lo, Rc)
            drop = Rc - min(nbr)
            kind = self.cls[(x, z)]
            body, stairs = ROOF[kind]
            if kind == "glass":
                body = "waxed_oxidized_cut_copper"
            for y in range(lo, Rc):
                if drop >= UPPER_STEP and (x, z) not in self.d1:
                    b0 = min(nbr) + 1
                    if detail:
                        ab, s, corner, _ = self.face(x, z, lambda xx, zz: self.top(xx, zz) < y)
                        if (x, z) in tow:
                            t = TOWERS[tow[(x, z)]]
                            tu, tv = self.uv(*t["c"])
                            s = s - (tv if ab else tu)
                        rl = self.role(s, y, Rc, b0, corner)
                        blk = GLASS if rl == "open" else self.block_for(rl, x, y, z, b0, Rc)
                    else:
                        blk = self.block_for("wall", x, y, z, b0, Rc)
                else:
                    blk = body if kind != "glass" else "waxed_oxidized_cut_copper"
                    if kind in ("stone",):
                        blk = WALL_HI
                self.set(x, y, z, blk)
            # the roof cell
            if (x, z) in self.d1:
                self.set(x, Rc, z, BALUSTRADE if detail else WALL_HI)
                continue
            if drop >= UPPER_STEP and detail:
                self.set(x, Rc, z, BALUSTRADE)
                continue
            self.set(x, Rc, z, self.roof_block(x, z, kind))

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
                    if (x, z) not in cols or y <= self.sc.g(x, z) or (x, y, z) in self.cells:
                        continue
                    if pal.get(ch, "air") in ("air", "cave_air"):
                        continue
                    self.set(x, y, z, "air")
                    n += 1
        assert W == XMAX - XMIN + 1
        return n

    # ---- writing passes
    def snapshot(self):
        return dict(self.cells)

    def run(self):
        self.plan()
        passes = []
        self.passno = 1
        cleared = self.clear_leftovers()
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
