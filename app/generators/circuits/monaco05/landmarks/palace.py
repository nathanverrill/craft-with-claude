#!/usr/bin/env python3
"""Prince's Palace of Monaco (Palais princier) on the Rock, at 1 block = 0.5 m, from the IGN LiDAR scan.

    python3 -m bridge cube --at 2093 86 1052 --facing south --size 299 90 328 --name palace_before --offline
    python3 app/generators/circuits/monaco05/landmarks/palace.py

Reads app/out/circuit/monaco05/landmarks/palace_scan.json (LiDAR surface and ground per column, the OSM
outline with its Cour d'Honneur hole) and app/out/palace_before.grid.json (the box as it was before this
build: the old extruded shells to clear, and the true ground top per column), and writes one grid per
pass to app/out/, each split in parts of at most PART cells, all for

    python3 -m bridge put app/out/palace_<n>_<pass>[_<part>].grid.json --at 2093 86 1052 --facing south

1 massing    old shells cleared inside the outline and the courtyard; the plan's straight OSM walls raised
             two blocks thick from the real ground to each wing's eave; wings found by levelling the scan
             (median, snapped to 4 blocks, mode-filtered, small wings merged); the three towers at the
             scan's peaks, squared to the Place facade's axis
2 walls      zOnex edges and gradient: grey rampart stone below the palace floor (the Genoese fortress on
             the cliff), ochre render above in a banded mix, white string courses, cornice and quoins;
             windows recessed a block with white sills and lintels on a bay rhythm centred on the gate;
             crenellated parapets on the Place facade, the harbour front and every tower; corbel rings
3 roofs      terracotta hipped roofs rising 1 in 2 from each eave to the scan's ridge, dark eave row
             overhanging one block, lighter toward the ridge; tower terraces; the clock tower's belfry,
             dials, pyramid roof and the red-and-white flag
4 courtyard  the Cour d'Honneur: pebble-mosaic paving, the two-storey Galerie d'Hercule arcade on the north
             side with its frescoed back wall, and the double horseshoe marble staircase on the courtyard's
             axis, seen through the gate
5 place      the Place du Palais: the fan of radial paving centred on the gate (as the aerial photo shows
             it), the grey paved square with granite bands, the marble gate portal with the Grimaldi
             lozenges, two striped sentry boxes, symmetric rows of cannons with shot piles, lamps
6 weathering cracked and mossy stone on the ramparts, rain streaks under sills, broken merlons

Focal point: the main gate and the clock tower behind it; the square, its fan, the sentry boxes, the
cannons and the lamps are mirror-symmetric about the gate's axis. The palace itself keeps its real,
irregular plan: zOnex's symmetry is applied to the composition round the gate, not forced on the wings.
Look in one sentence: a long ochre fortress-palace on its cliff, warm render over grey rampart stone,
crisp white edges and crenellations, terracotta roofs, the red-and-white of the Grimaldis as the accent.
Mass smooth sandstone, edge calcite / smooth quartz, accent red (flag, sentry boxes, arms).

Grid columns run east to west (x = 2242 - column), rows north to south (z = 1052 + row), layers up from
y 86. Before regenerating, copy app/out/palace_all.grid.json to app/out/palace_prev.grid.json so what the
last version put and this one does not is cleared.
Technique: zOnex's megabuild technique (docs/builders/zonex.md): one sentence, three blocks, a focal point
with a symmetric setting, frame before fill, edges and banded gradients, ornament, crumble last.
Sources: IGN LiDAR HD (Etalab Open Licence 2.0); IGN aerial photos (IGN-F / Geoportail, Etalab) for the
Place du Palais paving (the palace itself is blurred in them); OpenStreetMap outline (ODbL).
"""
from __future__ import annotations

import json
import math
import statistics
import sys
from collections import Counter, deque
from pathlib import Path

APP = Path(__file__).resolve().parents[4]
SCAN = APP / "out/circuit/monaco05/landmarks/palace_scan.json"
OUT = APP / "out"
BEFORE = OUT / "palace_before.grid.json"
PREVIOUS = OUT / "palace_prev.grid.json"

XMIN, XMAX, YMIN, YMAX, ZMIN, ZMAX = 1944, 2242, 86, 175, 1052, 1379
AT = ((XMIN + XMAX) // 2, YMIN, ZMIN)
PART = 350_000

F0 = 112             # the palace floor: the Cour d'Honneur's paving is at 112, the floor one above
STOREY = 9           # 4.5 m a storey
BAY = 6              # 3 m a bay: window 2, pier 4
GROUND = {"stone", "dirt", "grass_block", "polished_andesite", "gray_concrete", "water", "coarse_dirt"}
GATE_HINT = (2195, 1224)          # centre of the paving fan in the aerial photo
TOWERS = [  # (centre x, z, half width, top y, kind): the scan's three peaks
    (2022, 1164, 5, 153, "keep"),
    (2100, 1286, 5, 152, "keep"),
    (2195, 1204, 5, 150, "clock"),
]


def noise(x, y, seed, scale):
    def h(ix, iy):
        n = (ix * 374761393 + iy * 668265263 + seed * 2246822519) & 0xFFFFFFFF
        n = ((n ^ (n >> 13)) * 1274126177) & 0xFFFFFFFF
        return (n & 0xFFFF) / 65535.0
    fx, fy = x / scale, y / scale
    ix, iy = math.floor(fx), math.floor(fy)
    tx, ty = fx - ix, fy - iy
    tx, ty = tx * tx * (3 - 2 * tx), ty * ty * (3 - 2 * ty)
    a = h(ix, iy) + (h(ix + 1, iy) - h(ix, iy)) * tx
    b = h(ix, iy + 1) + (h(ix + 1, iy + 1) - h(ix, iy + 1)) * tx
    return a + (b - a) * ty


def rnd(x, y, z, seed=0):
    n = (x * 73856093 ^ y * 19349663 ^ z * 83492791 ^ seed * 2654435761) & 0xFFFFFFFF
    n = ((n ^ (n >> 15)) * 2246822519) & 0xFFFFFFFF
    return (n & 0xFFFF) / 65535.0


def inpoly(x, z, poly):
    c = False
    for i in range(len(poly)):
        (x1, z1), (x2, z2) = poly[i], poly[i - 1]
        if (z1 > z) != (z2 > z) and x < (x2 - x1) * (z - z1) / (z2 - z1) + x1:
            c = not c
    return c


def read_grid(path, keep_air=True):
    g = json.loads(path.read_text())
    pal, W = g["palette"], g["size"][0]
    x0 = g["origin"][0] + W // 2
    out = {}
    for l, layer in enumerate(g["layers"]):
        for f, row in enumerate(layer):
            for i, ch in enumerate(row):
                if ch != " " and (keep_air or pal[ch] != "air"):
                    out[(x0 - i, YMIN + l, ZMIN + f)] = pal[ch]
    return out


class Palace:
    def __init__(self):
        d = json.loads(SCAN.read_text())
        self.X1, self.Z1 = d["x1"], d["z1"]
        self.s, self.g, fp = d["surface_y"], d["ground_y"], d["footprint"]
        self.rings = d["outline_blocks"]
        self.FP = {(self.X1 + i, self.Z1 + j) for j, r in enumerate(fp) for i, v in enumerate(r) if v}
        hole = self.rings[1]
        self.HOLE = {(x, z) for x in range(2040, 2170) for z in range(1150, 1260)
                     if inpoly(x + .5, z + .5, hole) and (x, z) not in self.FP}
        self.ZONE = self.FP | self.HOLE
        self.before = read_grid(BEFORE, keep_air=False)
        self.gtop = {}
        for (x, y, z), b in self.before.items():
            if b in GROUND and y > self.gtop.get((x, z), -99):
                self.gtop[(x, z)] = y
        self.cells = {}
        # the Place facade's frame: u along the facade (north-east), n out of it into the square
        (ax, az), (bx, bz) = (2160, 1260), (2211, 1207)
        L = math.hypot(bx - ax, bz - az)
        self.u = ((bx - ax) / L, (bz - az) / L)
        self.n = (-self.u[1], self.u[0])
        if (2100 - ax) * self.n[0] + (1200 - az) * self.n[1] > 0:
            self.n = (-self.n[0], -self.n[1])
        t = ((GATE_HINT[0] - ax) * self.u[0] + (GATE_HINT[1] - az) * self.u[1])
        self.G = (ax + self.u[0] * t, az + self.u[1] * t)
        self.edges = []
        for ri, ring in enumerate(self.rings):
            for i in range(len(ring)):
                p, q = ring[i - 1], ring[i]
                if math.dist(p, q) > 0.5:
                    self.edges.append((ri, p, q))

    # ---- helpers
    def gt(self, x, z):
        v = self.gtop.get((x, z))
        if v is None:
            j, i = z - self.Z1, x - self.X1
            v = self.g[j][i] if 0 <= j < len(self.g) and 0 <= i < len(self.g[0]) and self.g[j][i] else F0
        return v

    def sc(self, x, z):
        j, i = z - self.Z1, x - self.X1
        return self.s[j][i] if 0 <= j < len(self.s) and 0 <= i < len(self.s[0]) else None

    def set(self, x, y, z, b):
        if XMIN <= x <= XMAX and ZMIN <= z <= ZMAX and YMIN <= y <= YMAX:
            self.cells[(x, y, z)] = b

    def local(self, x, z, c=None):
        cx, cz = c or self.G
        px, pz = x + .5 - cx, z + .5 - cz
        return px * self.u[0] + pz * self.u[1], px * self.n[0] + pz * self.n[1]

    def world(self, a, b, c=None):
        cx, cz = c or self.G
        return (math.floor(cx + a * self.u[0] + b * self.n[0]), math.floor(cz + a * self.u[1] + b * self.n[1]))

    def nearest_edge(self, x, z):
        px, pz = x + .5, z + .5
        best = None
        for k, (ri, p, q) in enumerate(self.edges):
            dx, dz = q[0] - p[0], q[1] - p[1]
            L2 = dx * dx + dz * dz
            t = max(0.0, min(1.0, ((px - p[0]) * dx + (pz - p[1]) * dz) / L2))
            dd = math.hypot(px - p[0] - t * dx, pz - p[1] - t * dz)
            if best is None or dd < best[0]:
                best = (dd, k, t * math.sqrt(L2), math.sqrt(L2))
        return best[1], best[2], best[3]

    # ---- layout
    def plan(self):
        FP = self.FP
        # depth into the building from outside (1 = the outer face)
        self.depth = {}
        q = deque()
        for (x, z) in FP:
            if any((x + dx, z + dz) not in FP for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1))):
                self.depth[(x, z)] = 1
                q.append((x, z))
        while q:
            x, z = q.popleft()
            for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                c = (x + dx, z + dz)
                if c in FP and c not in self.depth:
                    self.depth[c] = self.depth[(x, z)] + 1
                    q.append(c)
        # towers
        self.tower_of = {}
        self.tcells = []
        for ti, (cx, cz, h, top, kind) in enumerate(TOWERS):
            cs = set()
            for x in range(cx - 12, cx + 13):
                for z in range(cz - 12, cz + 13):
                    a, b = self.local(x, z, (cx + .5, cz + .5))
                    if abs(a) <= h + .5 and abs(b) <= h + .5:
                        cs.add((x, z))
                        self.tower_of[(x, z)] = ti
            self.tcells.append(cs)
        # wings from the scan
        sm = {}
        for (x, z) in FP:
            vals = [self.sc(x + dx, z + dz) for dx in range(-4, 5, 2) for dz in range(-4, 5, 2)
                    if (x + dx, z + dz) in FP and self.sc(x + dx, z + dz)]
            sm[(x, z)] = 4 * round(statistics.median(vals) / 4) if vals else self.gt(x, z) + 28
        for _ in range(2):
            nxt = {}
            for (x, z) in FP:
                c = Counter(sm[(x + dx, z + dz)] for dx in range(-4, 5, 2) for dz in range(-4, 5, 2)
                            if (x + dx, z + dz) in sm)
                nxt[(x, z)] = c.most_common(1)[0][0]
            sm = nxt
        for _ in range(6):
            reg, comps = {}, []
            for c0 in sm:
                if c0 in reg:
                    continue
                comp, q = [c0], deque([c0])
                reg[c0] = len(comps)
                while q:
                    x, z = q.popleft()
                    for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                        c = (x + dx, z + dz)
                        if c in sm and c not in reg and sm[c] == sm[c0]:
                            reg[c] = len(comps)
                            comp.append(c)
                            q.append(c)
                comps.append(comp)
            changed = False
            for comp in comps:
                if len(comp) >= 300:
                    continue
                nb = Counter()
                for (x, z) in comp:
                    for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                        c = (x + dx, z + dz)
                        if c in sm and sm[c] != sm[comp[0]]:
                            nb[sm[c]] += 1
                if nb:
                    v = nb.most_common(1)[0][0]
                    for c in comp:
                        sm[c] = v
                    changed = True
            if not changed:
                break
        self.region, self.comps = reg, comps
        self.eave, self.cap = {}, {}
        for r, comp in enumerate(comps):
            raw = sorted(self.sc(x, z) for x, z in comp if self.sc(x, z) and (x, z) not in self.tower_of)
            if not raw:
                raw = [sm[comp[0]]]
            e = 2 * round(raw[len(raw) // 4] / 2) - 1
            self.eave[r] = e
            self.cap[r] = min(max(raw[int(len(raw) * .9)] - e, 3), 9)
        # depth inside each wing (for the hips)
        self.rdepth = {}
        q = deque()
        for c, r in reg.items():
            x, z = c
            if any(reg.get((x + dx, z + dz)) != r for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1))):
                self.rdepth[c] = 1
                q.append(c)
        while q:
            x, z = q.popleft()
            for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                c = (x + dx, z + dz)
                if c in reg and c not in self.rdepth and reg[c] == reg[(x, z)]:
                    self.rdepth[c] = self.rdepth[(x, z)] + 1
                    q.append(c)
        # which outer edge every face cell belongs to, and its position along it
        self.edge_at = {}
        for c, dd in self.depth.items():
            if dd <= 6:
                self.edge_at[c] = self.nearest_edge(*c)
        # the edges: the Place facade, the harbour front (crenellated) and the gallery side
        self.facade_edge = self.nearest_edge(math.floor(self.G[0] - 2 * self.n[0]), math.floor(self.G[1] - 2 * self.n[1]))[0]
        self.cren_edges = {self.facade_edge, self.nearest_edge(2115, 1141)[0], self.nearest_edge(2088, 1100)[0],
                           self.nearest_edge(2052, 1100)[0], self.nearest_edge(2070, 1085)[0]}
        self.gallery_edge = self.nearest_edge(2112, 1182)[0]
        self.stair_edge = self.nearest_edge(2056, 1182)[0]
        # the gate's position along the facade edge
        ri, p, q2 = self.edges[self.facade_edge]
        self.gate_s = math.dist(p, self.G)

    # ---- wall shading: the zOnex banded gradient
    def wall_block(self, x, y, z, base):
        n = noise(x + z, y, 7, 5)
        if y < F0 - 1 and y < base + 40:
            band = (y - (base if base < F0 - 1 else F0)) / max(1, F0 - base)
            if y <= base + 1:
                return "tuff" if n < .5 else "andesite"
            if band < .35:
                return ("andesite", "stone_bricks", "tuff")[int(n * 2.99)]
            if band < .75:
                return ("stone_bricks", "stone_bricks", "andesite", "stone")[int(n * 3.99)]
            return ("stone_bricks", "polished_andesite", "stone_bricks")[int(n * 2.99)]
        if y <= max(base, F0 - 1) + 2:
            return "sandstone" if n < .6 else "cut_sandstone"
        if n < .14:
            return "cut_sandstone"
        if n > .9:
            return "sandstone"
        return "smooth_sandstone"

    def is_window(self, s, y, base, eave, edge_len, k):
        first = max(base, F0) + 2
        if y < first or y > eave - 3:
            return False
        rel = (y - first) % STOREY
        if rel >= 4:
            return False
        off = self.gate_s if k == self.facade_edge else edge_len / 2
        ph = (s - off) % BAY
        return 2.0 <= ph < 4.0 and 3 < s < edge_len - 3

    # ---- passes
    def massing(self, detail):
        for (x, z), dd in self.depth.items():
            if (x, z) in self.tower_of:
                continue
            r = self.region[(x, z)]
            e = self.eave[r]
            rd = self.rdepth[(x, z)]
            base = self.gt(x, z)
            wall = dd <= 2 or rd == 1
            if wall:
                for y in range(base + 1, e + 1):
                    self.set(x, y, z, self.wall_block(x, y, z, base) if detail else "smooth_sandstone")
            top = e + 1 + min((rd - 1) // 2, self.cap[r])
            lo = min(self.roof_top(x + dx, z + dz) for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)))
            for y in range(max(e + 1, min(lo + 1, top)), top + 1):
                self.set(x, y, z, "terracotta" if not detail else self.roof_block(x, y, z, top, e, rd))
        for ti, cs in enumerate(self.tcells):
            cx, cz, h, top, kind = TOWERS[ti]
            for (x, z) in cs:
                base = self.gt(x, z)
                a, b = self.local(x, z, (cx + .5, cz + .5))
                edge = max(abs(a), abs(b)) > h - 1.5
                if not edge:
                    self.set(x, top - 4, z, "smooth_stone")
                    continue
                for y in range(base + 1, top - 3):
                    self.set(x, y, z, self.wall_block(x, y, z, base) if detail else "cut_sandstone")

    def roof_top(self, x, z):
        r = self.region.get((x, z))
        if r is None or (x, z) in self.tower_of:
            return -99
        return self.eave[r] + 1 + min((self.rdepth[(x, z)] - 1) // 2, self.cap[r])

    def roof_block(self, x, y, z, top, e, rd):
        if rd == 1:
            return "brown_terracotta"
        n = noise(x + z * .3, z - x * .3, 3, 4)          # tile colour in soft patches, not in height bands
        m = rnd(x, y, z, 5)
        if n < .18 or m < .04:
            return "brown_terracotta"
        if n > .72 or m > .9:
            return "terracotta"
        return "red_terracotta"

    def walls(self):
        """Edges, string courses, quoins, windows, parapets and crenellations."""
        verts = [tuple(p) for ring in self.rings for p in ring]
        for (x, z), dd in self.depth.items():
            if dd > 2 or (x, z) in self.tower_of:
                continue
            k, s, L = self.edge_at[(x, z)]
            r = self.region[(x, z)]
            e = self.eave[r]
            base = self.gt(x, z)
            corner = min(math.dist((x + .5, z + .5), v) for v in verts) < 1.8
            for y in range(base + 1, e + 1):
                if dd == 1 and y >= F0:
                    rel = (y - (max(base, F0 - 1) + 1)) % STOREY
                    if corner:
                        self.set(x, y, z, "calcite" if (y // 2) % 2 else "smooth_quartz")
                        continue
                    if rel == 0 and y > max(base, F0) + 2:
                        self.set(x, y, z, "cut_sandstone")       # string course between storeys
                    if self.is_window(s, y, base, e, L, k):
                        self.set(x, y, z, "air")
                        if self.is_window(s, y - 1, base, e, L, k) is False:
                            self.set(x, y - 1, z, "smooth_quartz")
                        if self.is_window(s, y + 1, base, e, L, k) is False:
                            self.set(x, y + 1, z, "calcite")
                elif dd == 1 and y < F0 - 3 and corner:
                    self.set(x, y, z, "polished_andesite" if (y // 2) % 2 else "stone_bricks")
                elif dd == 1 and y < F0 - 3 and base < F0 - 8:
                    # arrow slits in the fortress below the palace floor
                    if (s - L / 2) % 14 < 1 and (y - base) % 10 in (4, 5, 6) and 4 < s < L - 4:
                        self.set(x, y, z, "air")
                if dd == 2 and self.is_window(s, y, base, e, L, k) and y >= F0:
                    self.set(x, y, z, "gray_stained_glass")
            # cornice: white edge one block proud above the top storey
            if dd == 1:
                self.set(x, e, z, "smooth_quartz")
                self.set(x, e - 1, z, "calcite")
            if k in self.cren_edges and dd == 1 and self.edges[k][0] == 0:
                for y in (e + 1, e + 2):
                    self.set(x, y, z, "smooth_sandstone")
                if (s // 2) % 2 == 0:
                    for y in (e + 3, e + 4):
                        self.set(x, y, z, "smooth_quartz" if y == e + 4 else "smooth_sandstone")
                self.set(x, e + 3 - (0 if (s // 2) % 2 == 0 else 1), z,
                         "smooth_quartz" if (s // 2) % 2 else "smooth_sandstone")
        # the eave overhang on plain edges, a corbel line under the crenellations
        for (x, z), dd in self.depth.items():
            if dd != 1 or (x, z) in self.tower_of:
                continue
            k = self.edge_at[(x, z)][0]
            e = self.eave[self.region[(x, z)]]
            for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                c = (x + dx, z + dz)
                if c in self.ZONE and c in self.FP:
                    continue
                if self.gt(*c) >= e - 1:
                    continue
                if k in self.cren_edges and self.edges[k][0] == 0:
                    self.set(c[0], e - 1, c[1], "smooth_quartz")
                else:
                    self.set(c[0], e + 1, c[1], "brown_terracotta")
                    self.set(c[0], e, c[1], "smooth_quartz_slab[type=top]")
        # towers: corbel ring, parapet, merlons, quoins
        for ti, cs in enumerate(self.tcells):
            cx, cz, h, top, kind = TOWERS[ti]
            c0 = (cx + .5, cz + .5)
            for (x, z) in cs:
                a, b = self.local(x, z, c0)
                if max(abs(a), abs(b)) <= h - 1.5:
                    continue
                base = self.gt(x, z)
                corner = abs(abs(a) - h) < 1.3 and abs(abs(b) - h) < 1.3
                if corner:
                    for y in range(max(base + 1, F0), top - 3):
                        self.set(x, y, z, "calcite" if (y // 3) % 2 else "smooth_quartz")
                per = a if abs(b) > abs(a) else b
                if kind == "keep":
                    for y in range(top - 3, top - 1):
                        self.set(x, y, z, "smooth_sandstone")
                    if math.floor(per + h) % 4 < 2:
                        self.set(x, top - 1, z, "smooth_sandstone")
                        self.set(x, top, z, "smooth_quartz")
                    elif rnd(x, 0, z) < 1:
                        self.set(x, top - 1, z, "smooth_quartz_slab")
                else:
                    for y in range(top - 3, top - 1):
                        self.set(x, y, z, "smooth_sandstone")
                # tall slit windows on the tower faces
                if abs(per) < 1 and kind == "keep":
                    for y in range(F0 + 4, top - 8):
                        if (y - F0) % 9 < 4:
                            self.set(x, y, z, "air")
            # corbel ring one block proud under the parapet
            for x in range(cx - 14, cx + 15):
                for z in range(cz - 14, cz + 15):
                    a, b = self.local(x, z, c0)
                    m = max(abs(a), abs(b))
                    if h + .5 < m <= h + 1.5 and (x, z) not in cs:
                        self.set(x, top - 4, z, "smooth_quartz")
                        self.set(x, top - 5, z, "calcite" if math.floor(a + b) % 2 else "air")

    def additions(self):
        """Harbour ramparts, Place facade plinth and pilasters, filled zig-zag notches, chimneys,
        roof terraces and the battered feet of the two keeps."""
        N4 = ((1, 0), (-1, 0), (0, 1), (0, -1))
        harbour = {k for k in self.cren_edges if k != self.facade_edge}
        # distance outward from the footprint, up to 6
        out, q = {}, deque()
        for c, dd in self.depth.items():
            if dd == 1:
                q.append((c, 0))
        seen = set(self.FP)
        while q:
            (x, z), k = q.popleft()
            if k >= 6:
                continue
            for dx, dz in N4:
                c = (x + dx, z + dz)
                if c not in seen and c not in self.HOLE:
                    seen.add(c)
                    out[c] = k + 1
                    q.append((c, k + 1))

        def free(c):        # nothing of another build stands in this column
            g = self.gtop.get(c)
            return g is not None and not any((c[0], y, c[1]) in self.before for y in range(g + 1, g + 40))

        def owner(c):
            for dx, dz in N4:
                o = (c[0] + dx, c[1] + dz)
                if o in self.region and o not in self.tower_of:
                    return o
            return None

        # 1 the harbour front: three crenellated terraces stepping down toward the cliff
        for c, k in out.items():
            ek, s, L = self.nearest_edge(*c)
            if ek not in harbour or not free(c) or not 2 < s < L - 2:
                continue
            e = 129 if self.region.get(self.nearest_fp(c)) is None else max(self.eave[self.region[self.nearest_fp(c)]] - 2, 127)
            step = (k - 1) // 2
            top = e - 2 - 6 * step
            g = self.gtop[c]
            if top < g + 3:
                continue
            for y in range(g + 1, top + 1):
                self.set(c[0], y, c[1], self.wall_block(c[0], y, c[1], g))
            front = k % 2 == 0
            self.set(c[0], top, c[1], "smooth_quartz" if front else "polished_andesite")
            if front:
                self.set(c[0], top - 1, c[1], "calcite")
                if (s // 2) % 2 == 0:
                    self.set(c[0], top + 1, c[1], "stone_bricks")
                    self.set(c[0], top + 2, c[1], "smooth_quartz")
                else:
                    self.set(c[0], top + 1, c[1], "stone_brick_slab")
        # 2 the Place facade: plinth and pilasters one block proud; zig-zag notches filled everywhere
        for c, k in out.items():
            o = owner(c)
            if o is None:
                continue
            nfp = sum((c[0] + dx, c[1] + dz) in self.FP for dx, dz in N4)
            ek, s, L = self.edge_at.get(o, self.nearest_edge(*o))
            e = self.eave[self.region[o]]
            g = self.gt(*c)
            if ek == self.facade_edge and k == 1:
                ds = s - self.gate_s
                if abs(ds) < 7 or not 1 < s < L - 1:
                    continue
                for y in range(g + 1, g + 4):
                    self.set(c[0], y, c[1], "polished_andesite" if y < g + 3 else "smooth_stone")
                if (s - self.gate_s) % BAY < 1.2 or (s - self.gate_s) % BAY > BAY - .2:
                    for y in range(g + 4, e - 1):
                        self.set(c[0], y, c[1], "cut_sandstone")
                    self.set(c[0], e - 1, c[1], "calcite")
                elif nfp >= 2:
                    for y in range(g + 4, e - 1):
                        self.set(c[0], y, c[1], self.wall_block(c[0], y, c[1], g))
            elif k == 1 and nfp >= 2 and ek not in (self.gallery_edge, self.stair_edge) and free(c) and g < e - 4:
                for y in range(g + 1, e - 1):
                    self.set(c[0], y, c[1], self.wall_block(c[0], y, c[1], g))
        for c in self.HOLE:
            nfp = [(c[0] + dx, c[1] + dz) for dx, dz in N4 if (c[0] + dx, c[1] + dz) in self.region]
            if len(nfp) >= 2 and all(o not in self.tower_of for o in nfp):
                ek = self.edge_at.get(nfp[0], (None,))[0]
                if ek in (self.gallery_edge, self.stair_edge):
                    continue
                e = min(self.eave[self.region[o]] for o in nfp)
                for y in range(F0 + 1, e - 1):
                    self.set(c[0], y, c[1], self.wall_block(c[0], y, c[1], F0))
        # 3 chimneys on the wide roofs, and a few flat roof terraces with balustrades
        tcount = Counter()
        for (x, z), rd in sorted(self.rdepth.items(), key=lambda t: -t[1]):
            r = self.region[(x, z)]
            if rd >= 7 and tcount[r] < 1 and len(self.comps[r]) > 1500 and (x, z) not in self.tower_of:
                tcount[r] += 1
                e = self.eave[r]
                for dx in range(-5, 6):
                    for dz in range(-5, 6):
                        c = (x + dx, z + dz)
                        if self.region.get(c) != r or self.rdepth[c] < 3:
                            continue
                        for y in range(e + 3, e + 12):
                            if (c[0], y, c[1]) in self.cells:
                                self.set(c[0], y, c[1], "air")
                        rim = max(abs(dx), abs(dz)) == 5
                        self.set(c[0], e + 2, c[1], "smooth_stone" if (dx + dz) % 2 else "polished_diorite")
                        if rim:
                            self.set(c[0], e + 3, c[1], "diorite_wall")
        for (x, z), rd in self.rdepth.items():
            if x % 17 or z % 15 or rd < 4 or (x, z) in self.tower_of:
                continue
            r = self.region[(x, z)]
            cs = [(x + dx, z + dz) for dx in (0, 1) for dz in (0, 1)]
            if any(self.region.get(c) != r or c in self.tower_of for c in cs):
                continue
            t = max(self.roof_top(*c) for c in cs)
            if (x, t, z) in self.cells and self.cells[(x, t, z)] == "smooth_stone":
                continue
            for c in cs:
                for y in range(self.eave[r] + 1, t + 5):
                    self.set(c[0], y, c[1], "smooth_sandstone" if y < t + 3 else "bricks")
                self.set(c[0], t + 5, c[1], "stone_brick_slab")
        # 4 battered feet of the two keeps: two steps out, rampart stone, a white band on top
        for ti in (0, 1):
            cx, cz, h, top, kind = TOWERS[ti]
            c0 = (cx + .5, cz + .5)
            for x in range(cx - 10, cx + 11):
                for z in range(cz - 10, cz + 11):
                    a, b = self.local(x, z, c0)
                    m = max(abs(a), abs(b))
                    if not h + .5 < m <= h + 2.5 or (x, z) in self.HOLE:
                        continue
                    g = self.gt(x, z)
                    hi = g + (12 if m <= h + 1.5 else 6)
                    for y in range(g + 1, hi + 1):
                        if (x, y, z) not in self.cells or y < hi:
                            self.set(x, y, z, self.wall_block(x, y, z, min(g, F0 - 12)))
                    self.set(x, hi, z, "smooth_quartz")

    def nearest_fp(self, c):
        best = None
        for dx in range(-7, 8):
            for dz in range(-7, 8):
                o = (c[0] + dx, c[1] + dz)
                if o in self.region and (best is None or dx * dx + dz * dz < best[0]):
                    best = (dx * dx + dz * dz, o)
        return best[1] if best else None

    def roofs(self):
        self.massing(detail=True)
        self.walls()
        self.additions()
        # the clock tower: belfry, dials toward the square, pyramid roof, flag
        cx, cz, h, top, kind = TOWERS[2]
        c0 = (cx + .5, cz + .5)
        bf0, bf1 = top - 2, top + 6
        for x in range(cx - 10, cx + 11):
            for z in range(cz - 10, cz + 11):
                a, b = self.local(x, z, c0)
                m = max(abs(a), abs(b))
                if m > h - 1 + .5:
                    continue
                edge = m > h - 2.5
                pier = abs(abs(a) - (h - 1)) < 1.6 and abs(abs(b) - (h - 1)) < 1.6
                for y in range(bf0, bf1 + 1):
                    if pier or y == bf1 or y == bf0:
                        if edge or y == bf0:
                            self.set(x, y, z, "smooth_quartz" if y in (bf0, bf1) else "calcite")
                    elif edge and y == bf1 - 1:
                        self.set(x, y, z, "calcite")
                if edge and not pier and abs(a if abs(b) > abs(a) else b) < 1.2:
                    self.set(x, bf0 + 3, z, "bell" if False else "air")
                # pyramid roof
                rise = int((h - 1 + .5 - m) * 1.1)
                for y in range(bf1 + 1, bf1 + 2 + rise):
                    self.set(x, y, z, "red_terracotta" if y == bf1 + 1 + rise else "terracotta")
        # the bell
        self.set(cx, bf0 + 4, cz, "bell[attachment=ceiling]")
        for y in range(bf0 + 5, bf1):
            self.set(cx, y, cz, "iron_chain")
        # dials on the two faces toward the square
        dy0 = top - 10
        for side in (self.n, (self.u[0], self.u[1])):
            for da in range(-8, 9):
                for dyy in range(-4, 5):
                    ra = da / 2
                    rr = math.hypot(ra, dyy)
                    if rr > 3.6:
                        continue
                    px = cx + .5 + side[0] * (h + 1) + ra * (-side[1])
                    pz = cz + .5 + side[1] * (h + 1) + ra * side[0]
                    blk = "gold_block" if rr > 2.7 else "white_wool"
                    if (abs(ra) < .4 and 0 <= dyy <= 2) or (dyy == 0 and 0 <= ra <= 1.6):
                        blk = "black_wool"
                    self.set(math.floor(px), dy0 + dyy, math.floor(pz), blk)
        # flagpole and the Monaco flag (red over white) on the tallest point
        ptop = bf1 + 6 + 12
        for y in range(bf1 + 2, ptop + 1):
            self.set(cx, y, cz, "iron_bars" if y < ptop else "lightning_rod")
        for i in range(1, 9):
            for j in range(4):
                fx, fz = math.floor(cx + .5 + self.u[0] * i), math.floor(cz + .5 + self.u[1] * i)
                self.set(fx, ptop - 1 - j, fz, "red_wool" if j < 2 else "white_wool")
        # keep tower terraces: a lantern-lit flagstone roof and a small corner stair hut
        for ti in (0, 1):
            cx, cz, h, top, kind = TOWERS[ti]
            for (x, z) in self.tcells[ti]:
                a, b = self.local(x, z, (cx + .5, cz + .5))
                if max(abs(a), abs(b)) <= h - 1.5:
                    self.set(x, top - 4, z, "polished_andesite" if (math.floor(a) + math.floor(b)) % 2 else "smooth_stone")
            for y in range(top - 3, top + 1):
                for dx in (-1, 0, 1):
                    for dz in (-1, 0, 1):
                        self.set(cx + dx, y, cz + dz, "smooth_sandstone" if y < top else "red_terracotta")
            self.set(cx, top + 1, cz, "iron_bars")
            self.set(cx, top + 2, cz, "iron_bars")
            self.set(cx, top + 3, cz, "lantern")

    def courtyard(self):
        cu = (2156 - 2074, 1199 - 1160)
        L = math.hypot(*cu)
        cu = (cu[0] / L, cu[1] / L)
        cn = (-cu[1], cu[0])
        cc = (2103, 1203)
        for (x, z) in self.HOLE:
            y = F0                                  # the courtyard is levelled to its paving
            gy = self.gt(x, z)
            for yy in range(min(gy, y) + 1, max(gy, y) + 1):
                self.set(x, yy, z, "air" if yy > y else "stone")
            a = (x + .5 - cc[0]) * cu[0] + (z + .5 - cc[1]) * cu[1]
            b = (x + .5 - cc[0]) * cn[0] + (z + .5 - cc[1]) * cn[1]
            # pebble mosaic: white and grey diamonds with dark borders, a star at the centre
            i, j = math.floor((a + b) / 7), math.floor((a - b) / 7)
            fa, fb = ((a + b) / 7) % 1, ((a - b) / 7) % 1
            r = math.hypot(a, b)
            if abs(r - 9) < .7 or abs(r - 5) < .6:
                blk = "polished_blackstone"
            elif r < 9 and (math.degrees(math.atan2(b, a)) % 45) < 22.5:
                blk = "calcite"
            elif r < 9:
                blk = "polished_andesite"
            elif min(fa, fb, 1 - fa, 1 - fb) < .09:
                blk = "polished_andesite"
            elif (i + j) % 2:
                blk = "polished_diorite"
            else:
                blk = "smooth_stone"
            self.set(x, y, z, blk)
        # Galerie d'Hercule: a two-storey arcade four blocks deep on the north side
        k = self.gallery_edge
        ri, p, q = self.edges[k]
        Lg = math.dist(p, q)
        for (x, z), dd in self.depth.items():
            if dd > 6 or self.edge_at.get((x, z), (None,))[0] != k:
                continue
            s = self.edge_at[(x, z)][1]
            if not 6 < s < Lg - 6:
                continue
            base = F0
            ph = (s - Lg / 2) % 7
            for st in (0, 1):
                y0 = base + 1 + st * 10
                for y in range(y0, y0 + 9):
                    hgt = y - y0
                    if dd <= 4:
                        opening = 1.5 <= ph < 6.5
                        if opening:
                            arch = 6 + math.sqrt(max(0, 6.25 - (ph - 4) ** 2)) * .9
                            if hgt < arch:
                                self.set(x, y, z, "air" if dd > 1 or hgt < arch else "calcite")
                                continue
                        if dd == 1:
                            self.set(x, y, z, "smooth_quartz" if not opening else "calcite")
                        elif hgt >= 8:
                            self.set(x, y, z, "smooth_stone")        # the vault
                    elif dd == 5:
                        # frescoed back wall: ochre ground, panels in blue and white
                        pf = (s % 14)
                        if 2 <= hgt <= 6 and 3 <= pf <= 11:
                            blk = "light_blue_terracotta" if (hgt + int(pf)) % 5 else "white_terracotta"
                            if hgt in (2, 6) or pf < 4 or pf > 10:
                                blk = "orange_terracotta"
                        else:
                            blk = "yellow_terracotta" if hgt < 8 else "smooth_stone"
                        if st == 0 and abs(ph - 4) < 1 and hgt < 6:
                            blk = "dark_oak_door[half=lower]" if False else "spruce_planks"
                        self.set(x, y, z, blk)
                # floors of both storeys and balustrade on the upper arcade
                if dd <= 4:
                    self.set(x, y0 - 1, z, "smooth_quartz" if st else ("polished_diorite" if dd % 2 else "calcite"))
                    if st == 1 and dd == 1:
                        self.set(x, y0, z, "diorite_wall")
        # the double horseshoe staircase on the courtyard's axis, up to the gallery floor
        k = self.stair_edge
        ri, p, q = self.edges[k]
        mid = ((p[0] + q[0]) / 2, (p[1] + q[1]) / 2)
        su = ((q[0] - p[0]) / math.dist(p, q), (q[1] - p[1]) / math.dist(p, q))
        sn = (-su[1], su[0])
        if (cc[0] - mid[0]) * sn[0] + (cc[1] - mid[1]) * sn[1] < 0:
            sn = (-sn[0], -sn[1])
        landing = F0 + 10

        def W(a, b):
            return (math.floor(mid[0] + a * su[0] + b * sn[0]), math.floor(mid[1] + a * su[1] + b * sn[1]))

        top = {}
        rail = {}
        for ia in range(-50, 51):
            for ib in range(-1, 9):
                a, b = ia / 10 * 5, ib / 2
                if abs(a) <= 5 and 0 <= b <= 3.5:
                    top[W(a, b)] = landing
        N = 400
        for i in range(N + 1):
            t = i / N
            for sg in (-1, 1):
                ca, cb = sg * (5 + 8 * math.sin(math.pi * t)), 2 + 15 * t
                ta, tb = sg * 8 * math.pi * math.cos(math.pi * t), 15
                tl = math.hypot(ta, tb)
                na, nb = -tb / tl, ta / tl
                hgt = F0 + round((landing - F0) * (1 - t))
                for w in (-1.5, -1, -.5, 0, .5, 1, 1.5):
                    c = W(ca + na * w, cb + nb * w)
                    if c in self.HOLE and top.get(c, -1) < hgt:
                        top[c] = hgt
                for w in (-2.3, 2.3):
                    c = W(ca + na * w, cb + nb * w)
                    rail[c] = max(rail.get(c, 0), hgt)
        for (x, z), hgt in top.items():
            for y in range(hgt - 1, hgt + 1):
                if y > F0:
                    self.set(x, y, z, "smooth_quartz" if y == hgt else "calcite")
        for (x, z), hgt in rail.items():
            if (x, z) not in top and (x, z) in self.HOLE and hgt > F0:
                self.set(x, hgt + 1, z, "diorite_wall")
                self.set(x, hgt, z, "calcite")
        # the doorway at the landing into the upper gallery
        for a in range(-2, 3):
            for b in (-1, -2, -3):
                x, z = W(a, b)
                if (x, z) in self.FP:
                    for y in range(landing + 1, landing + 7):
                        self.set(x, y, z, "air")
                    self.set(x, landing, z, "smooth_quartz")
        for a in (-3, 3):
            x, z = W(a, -.5)
            for y in range(landing + 1, landing + 8):
                self.set(x, y, z, "chiseled_quartz_block")
        for a in range(-3, 4):
            x, z = W(a, -.5)
            self.set(x, landing + 8, z, "chiseled_quartz_block")

    def place(self):
        # the square: paved cells outside the palace within reach of the gate
        self.SQ = set()
        for x in range(2140, XMAX + 1):
            for z in range(1170, 1340):
                if (x, z) in self.ZONE:
                    continue
                y = self.gtop.get((x, z))
                if y is None or self.before.get((x, y, z)) != "polished_andesite" or not 104 <= y <= 110:
                    continue
                a, b = self.local(x, z)
                if b > -1 and math.hypot(a, b) < 85:
                    self.SQ.add((x, z))
        for (x, z) in self.SQ:
            y = self.gtop[(x, z)]
            for yy in range(y + 1, y + 20):
                b0 = self.before.get((x, yy, z))
                if b0 and b0 != "air":
                    self.set(x, yy, z, "air")
            a, b = self.local(x, z)
            r = math.hypot(a, b)
            if r < 36:
                ang = math.degrees(math.atan2(a, b))
                spoke = abs(((ang + 7.5) % 15) - 7.5) * math.pi / 180 * r < .6
                ring = r > 6 and (r % 9) < 1
                blk = "polished_diorite" if (spoke or ring) and r > 4 else (
                    "polished_granite" if noise(x, z, 4, 4) < .5 else "granite")
                if r < 4:
                    blk = "calcite"
                if 35 <= r:
                    blk = "smooth_quartz"
            else:
                ga, gb = a % 14, b % 14
                if ga < 1 or gb < 1:
                    blk = "polished_granite"
                else:
                    n = noise(x, z, 5, 4)
                    blk = "polished_andesite" if n < .62 else ("andesite" if n < .88 else "stone")
            self.set(x, y, z, blk)

        def ground(x, z):
            return self.gtop.get((x, z), 107)

        # the gate: a marble portal, arched opening, the Grimaldi lozenges above
        k = self.facade_edge
        for (x, z), dd in self.depth.items():
            if self.edge_at.get((x, z), (None,))[0] != k:
                continue
            s = self.edge_at[(x, z)][1]
            ds = s - self.gate_s
            base = self.gtop.get(self.world(0, 2), 107)
            if abs(ds) <= 3.5:
                for y in range(base + 1, base + 12):
                    hgt = y - base
                    archtop = 8 + math.sqrt(max(0, 12.25 - ds * ds)) * .9
                    if hgt < archtop:
                        self.set(x, y, z, "air")
                    elif dd == 1:
                        self.set(x, y, z, "smooth_quartz")
            elif abs(ds) <= 5.5 and dd == 1:
                for y in range(base + 1, base + 14):
                    self.set(x, y, z, "chiseled_quartz_block" if y in (base + 1, base + 13) else "quartz_pillar")
            if abs(ds) <= 5.5 and dd == 1:
                for y in (base + 14, base + 15):
                    self.set(x, y, z, "smooth_quartz")
                # the arms: red and white lozenges
                if abs(ds) <= 3.5:
                    for y in range(base + 16, base + 21):
                        if abs(ds) + abs(y - base - 18) <= 3.5:
                            self.set(x, y, z, "red_concrete" if (math.floor(ds + 4) + y) % 2 else "white_wool")
                    self.set(x, base + 21, z, "gold_block" if abs(ds) < 1.5 else "smooth_quartz")
        # the passage through the wing into the courtyard
        for t in range(-40, 3):
            for w in (-3, -2, -1, 0, 1, 2, 3):
                x, z = self.world(w, t)
                if (x, z) in self.FP:
                    gy = self.gt(x, z)
                    for y in range(gy + 1, gy + 12):
                        self.set(x, y, z, "air")
                    self.set(x, gy + 12, z, "smooth_stone")
                    self.set(x, gy, z, "polished_andesite" if w in (-3, 3) else "smooth_stone")

        def mirror(a, b):
            return [(a, b), (-a, b)]

        # sentry boxes either side of the gate, red and white
        for a, b in mirror(7.5, 3):
            x0, z0 = self.world(a, b)
            gy = ground(x0, z0)
            for dx in (-1, 0, 1):
                for dz in (-1, 0, 1):
                    for y in range(gy + 1, gy + 8):
                        open_side = (dx, dz) in ((1, 0), (0, 1)) and y < gy + 6
                        if dx == 0 and dz == 0 or open_side:
                            self.set(x0 + dx, y, z0 + dz, "air")
                            continue
                        stripe = (dx + dz) % 2 == 0
                        self.set(x0 + dx, y, z0 + dz, "red_concrete" if stripe and y < gy + 7 else "white_wool")
                    self.set(x0 + dx, gy + 8, z0 + dz, "red_terracotta")
            self.set(x0, gy + 9, z0, "smooth_quartz_slab")
        # cannons in mirrored rows, pointing out of the square, with piles of shot
        for b in (14, 24, 34, 44):
            for a, side in ((24, +1), (-24, -1)):
                x0, z0 = self.world(a, b)
                if (x0, z0) not in self.SQ:
                    continue
                gy = ground(x0, z0)
                if side > 0:           # barrel along +x
                    along, across, axis = (1, 0), (0, 1), "x"
                else:                  # its mirror: barrel along +z
                    along, across, axis = (0, 1), (1, 0), "z"
                cross_axis = "z" if axis == "x" else "x"
                for i in range(-1, 3):
                    self.set(x0 + along[0] * i, gy + 1, z0 + along[1] * i, "dark_oak_slab[type=top]")
                for i in (0, 2):
                    for sgn in (-1, 1):
                        self.set(x0 + along[0] * i + across[0] * sgn, gy + 1, z0 + along[1] * i + across[1] * sgn,
                                 f"dark_oak_log[axis={cross_axis}]")
                for i in range(-1, 5):
                    blk = "polished_blackstone" if i < 4 else "chiseled_polished_blackstone"
                    self.set(x0 + along[0] * i, gy + 2, z0 + along[1] * i, blk)
                px, pz = x0 - across[0] * 3, z0 - across[1] * 3
                for dx in (0, 1):
                    for dz in (0, 1):
                        self.set(px + dx, gy + 1, pz + dz, "polished_blackstone")
                self.set(px, gy + 2, pz, "blackstone_slab")
        # lamps round the fan, mirrored
        for ang in (15, 45, 75):
            for sg in (1, -1):
                a, b = math.sin(math.radians(ang)) * 38 * sg, math.cos(math.radians(ang)) * 38
                x0, z0 = self.world(a, b)
                if (x0, z0) not in self.SQ:
                    continue
                gy = ground(x0, z0)
                self.set(x0, gy + 1, z0, "polished_blackstone")
                for y in range(gy + 2, gy + 8):
                    self.set(x0, y, z0, "polished_blackstone_wall")
                for dx, dz in ((1, 0), (-1, 0)):
                    self.set(x0 + dx, gy + 7, z0 + dz, "polished_blackstone_wall")
                    self.set(x0 + dx, gy + 8, z0 + dz, "lantern")
                self.set(x0, gy + 8, z0, "lantern")

    def weathering(self):
        for (x, y, z), b in list(self.cells.items()):
            r = rnd(x, y, z, 11)
            if b == "stone_bricks" and r < .18:
                self.cells[(x, y, z)] = "cracked_stone_bricks" if r < .1 else "mossy_stone_bricks"
            elif b in ("andesite", "tuff") and y < F0 - 6 and r < .08:
                self.cells[(x, y, z)] = "mossy_cobblestone"
            elif b == "smooth_quartz" and (x, y - 1, z) in self.cells and self.cells.get((x, y + 1, z)) is None \
                    and self.cells.get((x, y - 1, z)) == "smooth_sandstone" and r < .1:
                self.cells[(x, y, z)] = "air"              # a broken merlon cap
            elif b == "smooth_sandstone" and self.cells.get((x, y + 1, z)) == "smooth_quartz" \
                    and self.cells.get((x, y + 2, z)) == "air" and r < .5:
                self.cells[(x, y, z)] = "sandstone"       # rain streak under a sill
            elif b == "smooth_sandstone" and self.cells.get((x, y + 2, z)) == "smooth_quartz" \
                    and self.cells.get((x, y + 3, z)) == "air" and r < .3:
                self.cells[(x, y, z)] = "cut_sandstone"

    # ---- clearing
    def clear(self, final):
        n = 0
        old = {}
        for (x, y, z), b in self.before.items():
            if (x, z) in self.ZONE and b != "air" and b not in GROUND and y > self.gtop.get((x, z), -99):
                old[(x, y, z)] = b
        if PREVIOUS.exists():
            for c, b in read_grid(PREVIOUS).items():
                if b != "air":
                    old[c] = b
        for c in old:
            if c not in final:
                self.cells[c] = "air"
                n += 1
        return n

    def run(self):
        self.plan()
        stages = [("massing", lambda: self.massing(False)), ("walls", lambda: (self.massing(True), self.walls(), self.additions())),
                  ("roofs", self.roofs), ("courtyard", self.courtyard), ("place", self.place),
                  ("weathering", self.weathering)]
        for _, f in stages:
            f()
        final = dict(self.cells)
        self.cells = {}
        cleared = self.clear(final)
        passes = []
        for name, f in stages:
            f()
            passes.append((name, dict(self.cells)))
        return passes, cleared


def write_grid(name, cells, title):
    W, H, D = XMAX - XMIN + 1, YMAX - YMIN + 1, ZMAX - ZMIN + 1
    kinds = sorted(set(cells.values()))
    chars = [c for c in "abcefhijklmnopqrtuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789*+=-_/|<>^%&@$?;,'`()[]{}"]
    chars += [chr(n) for n in range(0xC0, 0x250) if chr(n).isalpha()]
    pal, rev = {}, {}
    for k in kinds:
        ch = "." if k == "air" else chars.pop(0)
        pal[ch], rev[k] = k, ch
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
    pal = Palace()
    passes, cleared = pal.run()
    prev, lines = {}, []
    for n, (name, snap) in enumerate(passes, 1):
        diff = {k: v for k, v in snap.items() if prev.get(k) != v}
        keys = sorted(diff, key=lambda c: (c[2], c[0]))
        parts = [keys[i:i + PART] for i in range(0, len(keys), PART)] or [[]]
        for pi, part in enumerate(parts):
            nm = f"palace_{n}_{name}" + (f"_{pi + 1}" if len(parts) > 1 else "")
            write_grid(nm, {c: diff[c] for c in part}, f"Prince's Palace: {name}")
            lines.append(f"{nm} {len(part)}")
        prev = snap
    write_grid("palace_all", {k: v for k, v in prev.items()}, "Prince's Palace")
    print(f"palace: {len(pal.comps)} wings, eaves {sorted(set(pal.eave.values()))}, cleared {cleared}; "
          + ", ".join(lines) + f"; put --at {AT[0]} {AT[1]} {AT[2]} --facing south")


if __name__ == "__main__":
    main()
