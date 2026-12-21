#!/usr/bin/env python3
"""Hotel de Paris Monte-Carlo (1864, wings rebuilt 2014-19) at 1 block = 0.5 m, from the IGN LiDAR scan.

    PYTHONPATH=app python3 app/generators/circuits/monaco05/landmarks/hotel_de_paris.py

Reads app/out/circuit/monaco05/landmarks/hotel_de_paris_scan.json (ground and LiDAR surface per column,
the OSM outline, the track strip), the cube of the site as it stood (app/out/hotel_de_paris_before.grid.json,
from `bridge cube --at 3192 62 -611 --facing south --size 259 104 285 --name hotel_de_paris_before`) and
the columns the race-day kit holds (generators/circuit/raceday.py's own plan, cached in
app/out/hotel_de_paris_kit_cols.json), and writes four grids to app/out/, one per pass, and
hotel_de_paris_all (the whole build; a later version clears what the last one held and this one does not:
put it as `bridge compare`'s fix grid to update the world), all for

    python3 -m bridge put app/out/hotel_de_paris_<n>_<pass>.grid.json --at 3192 62 -611 --facing south \
        --say "Hotel de Paris: <pass>" --by keralis

1 massing    the plan in the hotel's own frame (36.7 degrees, the Place du Casino front), squared on
             2-block cells so every wall is a straight line; roof levels from the scan snapped to
             3 blocks and smoothed; the curved Rotonde wing kept on OSM's circle; a hollow shell
             (walls three deep, roof slab), the old extruded shells inside the outline cleared
2 facades    floor lines shared by the whole block (a 4.5 m ground storey, 3.5 m above), 4 m bays:
             the historic Place front in rusticated cut sandstone with arched ground-floor openings,
             a wrought-iron balcony along the piano nobile, iron rails in every upper window and a
             cornice lip; the 2014-19 wings in smooth stone with wide windows; the Rotonde with
             floor-to-ceiling glass and a balcony ring on every floor; dark window backs, one in six lit
3 roofs      each wing's roof as a few broad flat planes (the scan's levels clustered per wing, small
             patches merged, so no contour rings): verdigris copper mansards with sandstone dormers
             and a copper deck on the historic wing, grey only on the curb where slope meets deck,
             its pavilions rising steeper with a gilt finial each; the low front annex as a
             balustraded terrace; the new wings and the Rotonde flat copper with a grey parapet line,
             the roof pools, and the Rotonde's copper dome with a lantern where the scan peaks
4 frontage   the square side: the glass-and-iron marquise over the entrance, red carpet, candelabra
             lamps and box planters in offset groups on the forecourt

Nothing is written in a column of the track strip (at any height), of the race-day kit, or inside the
Casino's box (x >= 3322). Grid columns run east to west (x = 3321 - column), rows north to south
(z = -611 + row), layers up from y 62.
Technique: Keralis's (plan first: one frame, one floor-line list and one bay rhythm for the whole block;
street fronts first; a few modules - historic bay, modern bay, Rotonde bay - repeated and recoloured;
then street life and green), applied to the hotel as the scan and photos show it.
Sources: IGN LiDAR HD (Etalab Open Licence 2.0), IGN aerial photos (IGN-F / Geoportail, Etalab),
OpenStreetMap outline (ODbL).
"""
from __future__ import annotations

import json
import math
import statistics
import sys
from collections import Counter, deque
from pathlib import Path

APP = Path(__file__).resolve().parents[4]
SCAN = APP / "out/circuit/monaco05/landmarks/hotel_de_paris_scan.json"
BEFORE = APP / "out/hotel_de_paris_before.grid.json"
KITCACHE = APP / "out/hotel_de_paris_kit_cols.json"
OUT = APP / "out"

XMIN, XMAX, YMIN, YMAX, ZMIN, ZMAX = 3063, 3321, 62, 165, -611, -327
AT = ((XMIN + XMAX) // 2, YMIN, ZMIN)
CASINO_X0, CASINO_Z1 = 3322, -430        # the Casino's box starts here: never written

ANG = math.radians(36.67)                # the hotel's frame (mean of the OSM edges, mod 90)
U = (math.cos(ANG), math.sin(ANG))       # along the Place front, north-west to south-east
V = (-U[1], U[0])                        # across it, Place side (negative) to the back
O = (3200.0, -470.0)
ROT_C, ROT_R = (3263.7, -416.3), 43.4    # the Rotonde wing's circle (OSM)

COARSE = 2          # plan cells in the frame
LSTEP = 3           # roof levels snap to this
PLANES = {"hist": 2, "annex": 1, "new": 3, "rot": 1}   # flat roof planes per wing (DrDonut round 4)
MIN_PLANE = 400     # columns: a smaller patch of one level joins the plane around it
FLOOR0 = 71         # the ground floor along the Place front
GROUND_STOREY = 9   # 4.5 m
STOREY = 7          # 3.5 m
BAY = 8             # 4 m
HIST_V = -44        # the historic Place wing: frame v below this
ANNEX_V = -78.5     # its low front annex (lobby) beyond this
POOLS = ((3241, -507), (3189, -431))   # roof pools, from the IGN photo tiles 272960_191168/191169
LIT = 6             # one window in LIT lit
SHELL = {"smooth_quartz", "smooth_sandstone", "smooth_stone", "calcite", "light_gray_stained_glass_pane",
         "deepslate_tiles", "cut_sandstone", "glass", "smooth_quartz_slab", "light_gray_concrete", "iron_bars"}
FLOORS = [FLOOR0] + [FLOOR0 + GROUND_STOREY + STOREY * k for k in range(12)]
FACING = {(1, 0): "east", (-1, 0): "west", (0, 1): "south", (0, -1): "north"}
N4 = ((1, 0), (-1, 0), (0, 1), (0, -1))


def h32(*a) -> float:
    n = 2166136261
    for v in a:
        n = ((n ^ (int(v) & 0xFFFFFFFF)) * 16777619) & 0xFFFFFFFF
    n = ((n ^ (n >> 13)) * 1274126177) & 0xFFFFFFFF
    return (n & 0xFFFF) / 65536


def noise(x, y, seed, scale):
    fx, fy = x / scale, y / scale
    ix, iy = math.floor(fx), math.floor(fy)
    tx, ty = fx - ix, fy - iy
    sx, sy = tx * tx * (3 - 2 * tx), ty * ty * (3 - 2 * ty)
    a, b, c, d = h32(ix, iy, seed), h32(ix + 1, iy, seed), h32(ix, iy + 1, seed), h32(ix + 1, iy + 1, seed)
    return a + (b - a) * sx + (c - a) * sy + (a - b - c + d) * sx * sy


def uv(x, z):
    px, pz = x + 0.5 - O[0], z + 0.5 - O[1]
    return px * U[0] + pz * U[1], px * V[0] + pz * V[1]


def storey(y):
    """(storey index, offset in it) for a y, or (-1, y - FLOOR0) below the ground floor."""
    if y < FLOOR0:
        return -1, y - FLOOR0
    k = 0
    while k + 1 < len(FLOORS) and y >= FLOORS[k + 1]:
        k += 1
    return k, y - FLOORS[k]


def read_grid(path: Path) -> dict:
    g = json.loads(path.read_text())
    pal, W = g["palette"], g["size"][0]
    x0 = AT[0] + (W - 1) // 2
    out: dict = {}
    for l, layer in enumerate(g["layers"]):
        for f, row in enumerate(layer):
            for i, ch in enumerate(row):
                if ch == " ":
                    continue
                b = pal.get(ch, "air")
                if b not in ("air", "cave_air", "void_air"):
                    out[(x0 - i, YMIN + l, ZMIN + f)] = b
    return out


class Hotel:
    def __init__(self):
        d = json.loads(SCAN.read_text())
        self.x1, self.z1 = d["x1"], d["z1"]
        self.S, self.G, self.F, self.T = d["surface_y"], d["ground_y"], d["footprint"], d["track"]
        self.kit = {tuple(c) for c in json.loads(KITCACHE.read_text())}
        self.cells: dict = {}
        self.plan()

    # ------------------------------------------------------------ the plan
    def inbox(self, x, z):
        return XMIN <= x <= XMAX and ZMIN <= z <= ZMAX and 0 <= z - self.z1 < len(self.S) \
            and 0 <= x - self.x1 < len(self.S[0])

    def free(self, x, z):
        """A column this build may write at all."""
        return (self.inbox(x, z) and not self.T[z - self.z1][x - self.x1] and (x, z) not in self.kit
                and not (x >= CASINO_X0 and z <= CASINO_Z1))

    def g(self, x, z):
        return self.G[z - self.z1][x - self.x1]

    def plan(self):
        """Square the outline on 2-block cells in the frame, snap and smooth the roof levels."""
        # OSM's inner rings where the LiDAR shows a roof (the pool terraces): building too
        self.holes = set()
        seen, q = set(), deque()
        for z in range(ZMIN, ZMAX + 1):
            for x in range(XMIN, XMAX + 1):
                if (x in (XMIN, XMAX) or z in (ZMIN, ZMAX)) and not self.F[z - self.z1][x - self.x1]:
                    seen.add((x, z))
                    q.append((x, z))
        while q:
            x, z = q.popleft()
            for dx, dz in N4:
                n = (x + dx, z + dz)
                if n not in seen and self.inbox(*n) and not self.F[n[1] - self.z1][n[0] - self.x1]:
                    seen.add(n)
                    q.append(n)
        for z in range(ZMIN, ZMAX + 1):
            for x in range(XMIN, XMAX + 1):
                r, c = z - self.z1, x - self.x1
                if not self.F[r][c] and (x, z) not in seen and self.S[r][c] - self.G[r][c] >= 12:
                    self.holes.add((x, z))
        self.F = [row[:] for row in self.F]
        for x, z in self.holes:
            self.F[z - self.z1][x - self.x1] = 1
        members: dict = {}
        self.uvs = {}
        for z in range(ZMIN, ZMAX + 1):
            for x in range(XMIN, XMAX + 1):
                if not self.inbox(x, z):
                    continue
                u, v = uv(x, z)
                self.uvs[(x, z)] = (u, v)
                members.setdefault((math.floor(u / COARSE), math.floor(v / COARSE)), []).append((x, z))
        lev = {}
        for k, cols in members.items():
            inside = [c for c in cols if self.F[c[1] - self.z1][c[0] - self.x1]]
            if len(inside) * 2 >= len(cols):
                med = statistics.median(self.S[z - self.z1][x - self.x1] for x, z in inside)
                lev[k] = FLOOR0 + round((med - FLOOR0) / LSTEP) * LSTEP
        for _ in range(2):   # 3x3 mode filter: roof faces become planes
            new = {}
            for (a, b), l in lev.items():
                c = Counter(lev[n] for n in ((a + i, b + j) for i in (-1, 0, 1) for j in (-1, 0, 1)) if n in lev)
                top, cnt = c.most_common(1)[0]
                new[(a, b)] = top if cnt >= 5 else l
            lev = new
        self.top = {}
        for k, l in lev.items():
            for x, z in members[k]:
                if self.rotonde(x, z):
                    continue
                if self.free(x, z) and l - self.g(x, z) >= 6:
                    self.top[(x, z)] = l
        # the Rotonde keeps OSM's circle: its columns take the level of their plan cell
        for (x, z), (u, v) in self.uvs.items():
            if self.rotonde(x, z) and self.F[z - self.z1][x - self.x1] and self.free(x, z):
                l = lev.get((math.floor(u / COARSE), math.floor(v / COARSE)))
                if l and l - self.g(x, z) >= 6:
                    self.top[(x, z)] = l
        self.zone = {}
        for (x, z) in self.top:
            u, v = self.uvs[(x, z)]
            if self.rotonde(x, z):
                self.zone[(x, z)] = "rot"
            elif (x, z) in self.holes:
                self.zone[(x, z)] = "new"     # a modern roof terrace inside the old block
            elif v < ANNEX_V:
                self.zone[(x, z)] = "annex"
            elif v < HIST_V and u < 76 and self.top[(x, z)] <= 124:
                self.zone[(x, z)] = "hist"
            else:
                self.zone[(x, z)] = "new"
        self.flatten()
        hist = [self.top[c] for c, zn in self.zone.items() if zn == "hist"]
        hmed = statistics.median(hist)
        # cornice on a floor line, about 4.5 m under the mansard's top
        self.cornice = min((f - 1 for f in FLOORS), key=lambda c: abs(c - (hmed - 9)))
        rot = [c for c, zn in self.zone.items() if zn == "rot"]
        rtop = max(self.S[z - self.z1][x - self.x1] for x, z in rot)
        peak = [(x, z) for x, z in rot if self.S[z - self.z1][x - self.x1] >= rtop - 4]
        self.dome_c = (sum(p[0] for p in peak) / len(peak) + 0.5, sum(p[1] for p in peak) / len(peak) + 0.5)
        self.dome_top = rtop

    def flatten(self):
        """Each wing's roof as a few broad planes: the scan's levels in a zone clustered to PLANES[zone]
        levels (1-D k-means on the columns), then any patch smaller than MIN_PLANE columns merged into
        the level around it, so no contour ring is left. The historic pavilions keep their own height."""
        keep = {c for c, zn in self.zone.items()
                if zn == "hist" and self.top[c] >= 114 and self.uvs[c][1] < -62}   # pavilions
        for zn, k in PLANES.items():
            cols = [c for c, z2 in self.zone.items() if z2 == zn and c not in keep]
            if not cols:
                continue
            vals = sorted(self.top[c] for c in cols)
            cen = [vals[int((i + 0.5) * len(vals) / k)] for i in range(k)]
            for _ in range(20):
                grp = [[] for _ in cen]
                for v in vals:
                    grp[min(range(len(cen)), key=lambda i: abs(v - cen[i]))].append(v)
                cen = [FLOOR0 + round((statistics.median(g) - FLOOR0) / LSTEP) * LSTEP if g else c
                       for g, c in zip(grp, cen)]
            for c in cols:
                self.top[c] = min(cen, key=lambda l: abs(self.top[c] - l))
            for _ in range(4):          # small patches join the plane around them
                seen, changed = set(), 0
                for c in cols:
                    if c in seen:
                        continue
                    comp, q, ring = [c], deque([c]), Counter()
                    seen.add(c)
                    while q:
                        x, z = q.popleft()
                        for dx, dz in N4:
                            n = (x + dx, z + dz)
                            if self.zone.get(n) != zn or n in keep:
                                continue
                            if self.top[n] == self.top[c]:
                                if n not in seen:
                                    seen.add(n)
                                    comp.append(n)
                                    q.append(n)
                            else:
                                ring[self.top[n]] += 1
                    if len(comp) < MIN_PLANE and ring:
                        l = ring.most_common(1)[0][0]
                        for m in comp:
                            self.top[m] = l
                        changed += 1
                if not changed:
                    break
        for c in [c for c, t in self.top.items() if t - self.g(*c) < 6]:
            del self.top[c]          # a plane below the ground here: no building
            del self.zone[c]

    def rotonde(self, x, z):
        return math.hypot(x + 0.5 - ROT_C[0], z + 0.5 - ROT_C[1]) <= ROT_R + 1.5 and \
            x + 0.5 >= ROT_C[0] - 8 and z + 0.5 >= ROT_C[1] - 40

    # ------------------------------------------------------------ helpers
    def put(self, x, y, z, b):
        if self.free(x, z) and YMIN <= y <= YMAX:
            self.cells[(x, y, z)] = b

    def solid(self, x, y, z):
        t = self.top.get((x, z))
        return t is not None and self.g(x, z) < y <= t

    def exposed(self, x, y, z):
        """The directions this building cell shows a face to."""
        out = []
        for dx, dz in N4:
            n = (x + dx, z + dz)
            t = self.top.get(n)
            if t is None:
                if not self.inbox(*n) or y > self.g(*n):
                    out.append((dx, dz))
            elif y > t:
                out.append((dx, dz))
        return out

    def face_t(self, x, z, d):
        """The position along the face a cell shows to direction d (for the bay rhythm)."""
        if self.zone[(x, z)] == "rot":
            return ROT_R * math.atan2(z + 0.5 - ROT_C[1], x + 0.5 - ROT_C[0])
        u, v = self.uvs[(x, z)]
        nu, nv = d[0] * U[0] + d[1] * U[1], d[0] * V[0] + d[1] * V[1]
        return u if abs(nv) >= abs(nu) else v

    # ------------------------------------------------------------ passes
    def massing(self):
        """Walls three deep and the roof slab: the shell, layer by layer."""
        self.layer = {}
        for (x, z), t in self.top.items():
            for y in range(self.g(x, z) + 1, t + 1):
                e = self.exposed(x, y, z)
                if e:
                    self.layer[(x, y, z)] = (1, e)
        for depth in (2, 3):
            for (x, z), t in self.top.items():
                for y in range(self.g(x, z) + 1, t + 1):
                    if (x, y, z) in self.layer:
                        continue
                    for dx, dz in N4:
                        q = self.layer.get((x + dx, y, z + dz))
                        if q and q[0] == depth - 1:
                            self.layer[(x, y, z)] = (depth, q[1])
                            break
        for (x, y, z), (depth, _) in self.layer.items():
            if depth < 3:
                self.put(x, y, z, self.wall(x, y, z))
        for (x, z), t in self.top.items():
            self.put(x, t, z, "smooth_sandstone")
            self.put(x, t - 1, z, "smooth_sandstone")

    def wall(self, x, y, z):
        zn = self.zone[(x, z)]
        k, o = storey(y)
        if zn in ("hist", "annex"):
            if k <= 0:   # rusticated: alternate courses
                return "cut_sandstone" if (y // 2) % 2 else "smooth_sandstone"
            return "smooth_sandstone"
        return "smooth_sandstone" if zn == "rot" else ("sandstone" if k <= 0 else "smooth_sandstone")

    def face_key(self, x, z, d, y=None):
        """(face class, bay) for a face cell: which way the face looks in the frame, and its bay.

        The way it looks is the sum of the directions to open air around it (5x5), not the one
        open side: on a stepped 36.7-degree face half the cells open east and half north."""
        u, v = self.uvs[(x, z)]
        if y is not None:
            sx = sz = 0
            for dx in (-2, -1, 0, 1, 2):
                for dz in (-2, -1, 0, 1, 2):
                    if (dx or dz) and not self.solid(x + dx, y, z + dz):
                        sx, sz = sx + dx, sz + dz
            if sx or sz:
                d = (sx, sz)
        nu, nv = d[0] * U[0] + d[1] * U[1], d[0] * V[0] + d[1] * V[1]
        if abs(nv) >= abs(nu):
            return ("v", nv > 0, math.floor(u / BAY)), u
        return ("u", nu > 0, math.floor(v / BAY)), v

    def bay_list(self):
        """One list of positions per face and bay: the face's columns in a bay, ranked along it.

        On a face at 36.7 degrees the columns step 0.6 or 0.8 blocks along it, so a window cut by
        position comes out 3 or 5 wide; ranking the bay's own columns and taking the middle N makes
        every window on a face the same width."""
        groups: dict = {}
        self.keys = {}
        for (x, y, z), (depth, e) in self.layer.items():
            if depth == 1 and self.zone[(x, z)] != "rot":
                key, t = self.face_key(x, z, e[0], y)
                key = key + (y,)    # ranked per course: a set-back face higher up is its own run
                groups.setdefault(key, {})[(x, z)] = t
                self.keys[(x, y, z)] = key
        self.rank = {}
        for key, cols in groups.items():
            left = set(cols)
            while left:   # split a bay's columns into runs that touch (two faces can share a bay)
                seed = left.pop()
                run, q = [seed], [seed]
                while q:
                    cx, cz = q.pop()
                    for dx in (-2, -1, 0, 1, 2):
                        for dz in (-2, -1, 0, 1, 2):
                            n = (cx + dx, cz + dz)
                            if n in left:
                                left.discard(n)
                                run.append(n)
                                q.append(n)
                run.sort(key=lambda c: cols[c])
                for i, c in enumerate(run):
                    self.rank[(c, key)] = (i, len(run))
        # columns a bay holds on each family of faces (a stepped face packs more than BAY): one
        # window width per family, so every window on a face is the same width
        self.dens = {}
        for fam in ("u", "v"):
            ns = [n for (c, key), (i, n) in self.rank.items() if key[0] == fam and BAY - 2 <= n <= 2 * BAY]
            self.dens[fam] = statistics.median(ns) if ns else BAY

    def slot(self, x, z, d, N, y):
        """The column's place in its bay's window of N: 0..N-1 inside, -1 and N the surround."""
        key = self.keys[(x, y, z)]
        i, n = self.rank.get(((x, z), key), (0, 0))
        N = max(2, round(N * self.dens[key[0]] / BAY))
        if n < N + 2:
            return None
        return i - (n - N) // 2, N

    def facades(self):
        self.bay_list()
        opened = {}
        for (x, y, z), (depth, e) in sorted(self.layer.items(), key=lambda kv: kv[1][0]):
            zn = self.zone[(x, z)]
            top = self.top[(x, z)]
            if zn == "hist" and y > self.cornice:
                continue                     # the mansard's, in the roof pass
            if y >= top - 1:
                continue
            k, o = storey(y)
            if k < 0 or y <= self.g(x, z) + 1:
                continue
            d = e[0]
            t = self.face_t(x, z, d)
            lit = h32(math.floor(t / BAY), k, round(self.uvs[(x, z)][1] / 9), 7) < 1 / LIT
            if depth > 1:   # the window's back: follow the face cell in front of it
                src = [opened[(x + dx, y, z + dz)] for dx, dz in N4 if (x + dx, y, z + dz) in opened]
                if not src:
                    continue
                opened[(x, y, z)] = src[0]
                if depth == 2:   # (black_concrete is the track's: never off it)
                    self.put(x, y, z, "shroomlight" if src[0] else "black_terracotta")
                else:
                    self.put(x, y, z, "air")   # the first version's window backs sat here
                continue
            win = False
            if zn in ("hist", "annex"):
                if k == 0:
                    p, N = self.slot(x, z, d, 5, y) or (None, 5)
                    if p is not None and (0 <= p < N and 1 <= o <= 6 or 1 <= p < N - 1 and o == 7):
                        win = True
                    elif o == GROUND_STOREY - 1:
                        self.put(x, y, z, "cut_sandstone")
                else:
                    p, N = self.slot(x, z, d, 4, y) or (None, 4)
                    if p is not None and 0 <= p < N and 2 <= o <= 5:
                        win = True
                    elif p is not None and p in (-1, N) and 1 <= o <= 6:
                        self.put(x, y, z, "cut_sandstone")          # the window surround
                    elif p is not None and 0 <= p < N and o == 1:
                        self.put(x, y, z, "cut_sandstone")          # the sill
                    if y == self.cornice - 1:
                        self.put(x, y, z, "chiseled_sandstone" if p is not None and 0 < p < N - 1
                                 else "cut_sandstone")
            elif zn == "rot":
                if not (t % BAY < 1.2) and 1 <= o <= 5:
                    win = True
                elif o == 0:
                    self.put(x, y, z, "cut_sandstone")
            else:
                p, N = self.slot(x, z, d, 5, y) or (None, 5)
                if p is not None and 0 <= p < N and 1 <= o <= 5:
                    win = True
                elif o == 0:
                    self.put(x, y, z, "cut_sandstone")
            if not win:
                continue
            opened[(x, y, z)] = lit
            # flush glass: on a face at 36.7 degrees a recess turns into a sawtooth
            self.put(x, y, z, "light_blue_stained_glass" if zn in ("rot", "new") else "light_gray_stained_glass")
        # balconies: the piano nobile of the Place front, every floor of the Rotonde
        for (x, y, z), (depth, e) in self.layer.items():
            if depth != 1:
                continue
            zn = self.zone[(x, z)]
            k, o = storey(y)
            if y >= self.top[(x, z)] - 1:
                continue
            if zn == "hist" and k in (1, 3) and o in (1, 2) or zn == "rot" and k >= 1 and o in (0, 1):
                for dx, dz in e:
                    n = (x + dx, z + dz)
                    if n in self.top or not self.inbox(*n) or y <= self.g(*n) + 2:
                        continue
                    if o == (1 if zn == "hist" else 0):
                        self.put(n[0], y, n[1], "smooth_sandstone_slab[type=top]")
                    else:
                        self.put(n[0], y, n[1], "iron_bars" if zn == "hist" else "white_stained_glass_pane")
        # the cornice lip of the historic wing and the annex's terrace edge
        for (x, y, z), (depth, e) in self.layer.items():
            zn = self.zone[(x, z)]
            if depth != 1 or not (zn == "hist" and y == self.cornice):
                continue
            for dx, dz in e:
                n = (x + dx, z + dz)
                if n not in self.top and self.inbox(*n) and y > self.g(*n) + 3:
                    self.put(n[0], y, n[1], f"smooth_sandstone_stairs[facing={FACING[(-dx, -dz)]},half=top]")

    def roofs(self):
        hist = {c for c, zn in self.zone.items() if zn == "hist" and self.top[c] > self.cornice + 2}
        # distance in from the mansard's eaves (8-connected), from columns with a lower side
        dist, q = {}, deque()
        for (x, z) in hist:
            for dx, dz in N4:
                n = (x + dx, z + dz)
                if n not in hist and self.top.get(n, 0) <= self.cornice + 1:
                    dist[(x, z)] = 0
                    q.append((x, z))
                    break
        while q:
            x, z = q.popleft()
            for dx in (-1, 0, 1):
                for dz in (-1, 0, 1):
                    n = (x + dx, z + dz)
                    if n in hist and n not in dist:
                        dist[n] = dist[(x, z)] + 1
                        q.append(n)
        C = self.cornice
        self.mdist = dist
        for (x, z) in hist:
            t = self.top[(x, z)]
            for y in range(C + 1, t + 1):      # the shell above the cornice: mansard instead
                if (x, y, z) in self.cells:
                    self.cells[(x, y, z)] = "air"
            pav = self.is_pav(x, z)
            if pav:
                continue                            # a domed cap, below
            dd = dist.get((x, z), 9)
            mh = C + min(t - C, 3 + 4 * dd)
            for y in range(C + 1, mh + 1):        # one copper: the slope in cut copper, the deck plain
                self.put(x, y, z, "waxed_oxidized_cut_copper")
            if mh >= t:
                # the deck; grey only on the curb, where the mansard's slope breaks to the flat
                curb = any((x + dx, z + dz) in hist and not self.is_pav(x + dx, z + dz)
                           and C + min(self.top[(x + dx, z + dz)] - C, 3 + 4 * dist.get((x + dx, z + dz), 9))
                           < self.top[(x + dx, z + dz)] for dx, dz in N4)
                self.put(x, t, z, "smooth_stone" if curb else "waxed_oxidized_copper")
            self.put(x, C, z, "smooth_sandstone")
            if mh >= t and dd >= 3 and h32(x, z, 11) < 0.006:
                for y in range(t + 1, t + 3):        # a few chimney stacks on the deck
                    self.put(x, y, z, "bricks" if y < t + 2 else "smooth_stone_slab")
        # dormers on the eaves row, one per bay, and a gilt finial on each pavilion
        for (x, z) in hist:
            if dist.get((x, z)) != 0 or self.is_pav(x, z):
                continue
            outs = [d for d in N4 if (x + d[0], z + d[1]) not in hist
                    and self.top.get((x + d[0], z + d[1]), 0) <= C + 1]
            if not outs:
                continue
            m = self.face_t(x, z, outs[0]) % BAY
            if 2.5 <= m < 5.5:
                for y in range(C + 1, C + 6):
                    self.put(x, y, z, "light_gray_stained_glass" if 3.5 <= m < 4.5 and C + 2 <= y <= C + 4
                             else "smooth_sandstone")
                self.put(x, C + 6, z, "smooth_sandstone_slab")
                ins = (x - outs[0][0], z - outs[0][1])
                for y in range(C + 1, C + 6):
                    self.put(ins[0], y, ins[1], "waxed_oxidized_cut_copper")
        pav = {}
        for c in hist:
            if self.is_pav(*c):
                pav.setdefault((round(self.uvs[c][0] / 20)), []).append(c)
        for group in pav.values():
            self.pavilion(group, C)
        # the annex: a terrace with a balustrade
        for (x, z), zn in self.zone.items():
            if zn != "annex":
                continue
            t = self.top[(x, z)]
            self.put(x, t, z, "smooth_sandstone")
            if any(self.top.get((x + dx, z + dz), -1) < t for dx, dz in N4):
                self.put(x, t + 1, z, "sandstone_wall" if (x + z) % 3 else "smooth_sandstone")
                self.put(x, t + 2, z, "smooth_sandstone_slab" if (x + z) % 3 == 0 else "air")
        # the new wings and the Rotonde: flat copper planes, a grey parapet line along each edge
        for (x, z), zn in self.zone.items():
            if zn not in ("new", "rot"):
                continue
            t = self.top[(x, z)]
            edge = any(self.top.get((x + dx, z + dz), -1) < t for dx, dz in N4)
            self.put(x, t, z, "smooth_stone" if edge else "waxed_oxidized_copper")
            if edge:
                self.put(x, t + 1, z, "smooth_stone_slab")
        self.pools()
        self.dome()

    def is_pav(self, x, z):
        """A pavilion: the taller bays of the Place front (the scan's bumps along its first 8 m)."""
        return self.zone.get((x, z)) == "hist" and self.top[(x, z)] >= 114 and self.uvs[(x, z)][1] < -62

    def pavilion(self, group, C):
        """A pavilion's cap: a steep copper base, then a dome on its plan (squared, French), ribbed
        at the bays, a gilt finial on top."""
        if len(group) < 6:
            for x, z in group:
                self.put(x, C + 1, z, "waxed_oxidized_cut_copper")
            return
        us = [self.uvs[c][0] for c in group]
        vs = [self.uvs[c][1] for c in group]
        cu, cv = (min(us) + max(us)) / 2, (min(vs) + max(vs)) / 2
        ru, rv = max(1.0, (max(us) - min(us)) / 2 + 0.5), max(1.0, (max(vs) - min(vs)) / 2 + 0.5)
        base = C + 4
        rise = max(self.top[c] for c in group) - base + 4
        apex, ah = None, -1
        for x, z in group:
            u, v = self.uvs[(x, z)]
            rn = min(1.0, max(abs(u - cu) / ru, abs(v - cv) / rv))
            h = math.floor(base + rise * math.sqrt(max(0.0, 1 - rn ** 2.2)))
            rib = (u - cu) % 4 < 0.9 or (v - cv) % 4 < 0.9
            for y in range(C + 1, h + 1):
                if y <= base:
                    b = "waxed_oxidized_cut_copper"
                else:
                    b = "waxed_weathered_cut_copper" if rib and y >= h - 1 else "waxed_oxidized_cut_copper"
                self.put(x, y, z, b)
            for y in range(h + 1, self.top[(x, z)] + 1):
                self.put(x, y, z, "air")
            if h > ah or h == ah and abs(u - cu) + abs(v - cv) < abs(self.uvs[apex][0] - cu) + abs(self.uvs[apex][1] - cv):
                apex, ah = (x, z), h
        self.put(apex[0], ah + 1, apex[1], "gold_block")
        self.put(apex[0], ah + 2, apex[1], "end_rod")

    def pools(self):
        """The roof pools the aerial photos show, on the new wings' flat roofs: a tub of water flush
        with a white coping, light blue below, contained on every side."""
        self.pool_log = []
        for px, pz in POOLS:
            done = False
            for L, W in ((14, 8), (12, 7), (10, 6), (8, 5), (7, 4)):
                for su in (0, -2, 2, -4, 4, -6, 6, -9, 9, -12, 12):
                    for sv in (0, -2, 2, -4, 4, -7, 7, -10, 10):
                        cu, cv = uv(px, pz)
                        cu, cv = cu + su, cv + sv
                        rect = {c for c, (u, v) in self.uvs.items()
                                if abs(u - cu) <= L / 2 and abs(v - cv) <= W / 2}
                        ring = {(x + dx, z + dz) for x, z in rect for dx in (-1, 0, 1) for dz in (-1, 0, 1)}
                        tops = {self.top.get(c) for c in ring}
                        if len(tops) != 1 or None in tops or any(
                                self.zone.get(c) not in ("new", "hist") or self.is_pav(*c)
                                or self.zone[c] == "hist" and self.mdist.get(c, 9) < 3 for c in ring):
                            continue
                        t = tops.pop()
                        for x, z in ring:
                            self.put(x, t, z, "smooth_quartz")
                            for y in range(t + 1, t + 6):
                                if (x, y, z) in self.cells:
                                    self.cells[(x, y, z)] = "air"
                        for x, z in rect:
                            edge = any((x + dx, z + dz) not in rect for dx, dz in N4)
                            if not edge:
                                self.put(x, t - 1, z, "light_blue_terracotta")
                                self.put(x, t, z, "water")
                        self.pool_log.append(f"pool {L}x{W} at y {t}")
                        done = True
                        break
                    if done:
                        break
                if done:
                    break
            if not done:
                self.pool_log.append(f"no flat roof for a pool at {px},{pz}")

    def dome(self):
        """The Rotonde's copper dome, on a drum, where the scan peaks."""
        cx, cz = self.dome_c
        base = max(self.top.get((math.floor(cx), math.floor(cz)), 0),
                   statistics.median(t for c, t in self.top.items() if self.zone[c] == "rot"))
        R, rise = 9, max(6, self.dome_top - base + 2)
        for x in range(math.floor(cx) - R - 1, math.floor(cx) + R + 2):
            for z in range(math.floor(cz) - R - 1, math.floor(cz) + R + 2):
                r = math.hypot(x + 0.5 - cx, z + 0.5 - cz)
                if r > R + 0.5 or (x, z) not in self.top:
                    continue
                if r > R - 1.5:   # the drum: piers and windows
                    a = math.atan2(z + 0.5 - cz, x + 0.5 - cx)
                    for y in range(base + 1, base + 5):
                        win = (round(a * 12 / math.pi) % 2 == 0) and base + 2 <= y <= base + 3
                        self.put(x, y, z, "light_gray_stained_glass" if win else "smooth_sandstone")
                    self.put(x, base + 5, z, "cut_sandstone")
                h = base + 5 + rise * math.sqrt(max(0.0, 1 - (r / R) ** 2))
                hi = math.floor(h)
                ring = round(math.atan2(z + 0.5 - cz, x + 0.5 - cx) * 8 / math.pi) % 2 == 0 and r > 2
                for y in range(max(base + 6, hi - 1), hi + 1):
                    self.put(x, y, z, "waxed_weathered_cut_copper" if ring and r > 3 else "waxed_oxidized_cut_copper")
        hx, hz = math.floor(cx), math.floor(cz)
        topy = base + 5 + rise
        for y in range(topy + 1, topy + 4):
            self.put(hx, y, hz, "smooth_sandstone" if y < topy + 3 else "lantern")
        self.put(hx, topy + 4, hz, "gold_block")
        self.put(hx, topy + 5, hz, "end_rod")

    def frontage(self):
        """The Place du Casino side: marquise, carpet, lamps and planters on the forecourt."""
        front = []
        for z in range(ZMIN, ZMAX + 1):
            for x in range(XMIN, XMAX + 1):
                if not self.free(x, z) or (x, z) in self.top:
                    continue
                u, v = self.uvs[(x, z)]
                if v > ANNEX_V + 1 or u > 76:
                    continue
                nb = min((abs(dx) + abs(dz) for dx in range(-6, 7) for dz in range(-6, 7)
                          if self.zone.get((x + dx, z + dz)) in ("annex", "hist")), default=99)
                if nb <= 6:
                    front.append((x, z, nb, u, v))
        annex = [self.top[c] for c, zn in self.zone.items() if zn == "annex"]
        if not annex:
            return
        mu = statistics.median(self.uvs[c][0] for c, zn in self.zone.items() if zn == "annex")
        for x, z, nb, u, v in front:
            g = self.g(x, z)
            under = abs(u - mu) <= 11 and nb <= 5
            if under:
                y = g + 10
                edge = nb == 5 or abs(u - mu) > 10
                self.put(x, y, z, "polished_blackstone_slab[type=top]" if edge else "light_gray_stained_glass")
                if edge:
                    self.put(x, y + 1, z, "iron_bars")
                    if nb == 5 and round(u) % 6 == 0:
                        for yy in range(g + 1, y):
                            self.put(x, yy, z, "iron_bars")
                        self.put(x, y + 2, z, "lantern")
                if abs(u - mu) <= 2:
                    self.put(x, g + 1, z, "red_carpet")
                continue
            if nb == 3 and round(u) % 10 == 0:          # candelabra lamps
                for yy in range(g + 1, g + 6):
                    self.put(x, yy, z, "polished_blackstone_wall")
                self.put(x, g + 6, z, "lantern")
            elif nb == 2 and noise(u, v, 21, 3) > 0.62:  # box planters, offset groups
                self.put(x, g + 1, z, "spruce_planks")
                self.put(x, g + 2, z, "azalea_leaves[persistent=true]" if h32(x, z, 2) < 0.6
                         else "flowering_azalea_leaves[persistent=true]")
                if noise(u, v, 22, 2) > 0.6:
                    self.put(x, g + 3, z, "azalea_leaves[persistent=true]")

    def run(self):
        before = read_grid(BEFORE)
        cleared = 0
        for (x, y, z), b in before.items():
            if not self.free(x, z) or y <= self.g(x, z):
                continue
            inside = self.F[z - self.z1][x - self.x1]
            edge = b in SHELL and any(self.inbox(x + dx, z + dz) and self.F[z + dz - self.z1][x + dx - self.x1]
                                      for dx, dz in N4)
            if inside or edge:   # the old extruded shell (and its one-block overhang)
                self.cells[(x, y, z)] = "air"
                cleared += 1
        prev = OUT / "hotel_de_paris_all.grid.json"
        if prev.exists():   # the last version in the world: whatever it held that this one doesn't, cleared
            for c in read_grid(prev):
                if self.free(c[0], c[2]):
                    self.cells.setdefault(c, "air")
        passes = []
        self.massing()
        passes.append(("massing", dict(self.cells)))
        self.facades()
        passes.append(("facades", dict(self.cells)))
        self.roofs()
        passes.append(("roofs", dict(self.cells)))
        self.frontage()
        passes.append(("frontage", dict(self.cells)))
        return passes, self.cells, cleared


def write_grid(name: str, cells: dict, title: str) -> Path:
    W, H, D_ = XMAX - XMIN + 1, YMAX - YMIN + 1, ZMAX - ZMIN + 1
    kinds = sorted(set(cells.values()))
    chars = [c for c in "abcefhijklmnopqrtuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789*+=-_/|<>^%&@$?;,'`()[]{}"]
    pal, rev = {}, {}
    for k in kinds:
        ch = "." if k == "air" else chars.pop(0)
        pal[ch], rev[k] = k, ch
    layers = []
    for l in range(H):
        y = YMIN + l
        rows = []
        for f in range(D_):
            z = ZMIN + f
            row = "".join(rev[cells[(XMAX - i, y, z)]] if (XMAX - i, y, z) in cells else " " for i in range(W))
            rows.append(row.rstrip())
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
    h = Hotel()
    passes, final, cleared = h.run()
    prev: dict = {}
    lines = []
    for n, (name, snap) in enumerate(passes, 1):
        diff = {k: v for k, v in snap.items() if prev.get(k) != v}
        p = write_grid(f"hotel_de_paris_{n}_{name}", diff, f"Hotel de Paris: {name}")
        lines.append(f"{p.name} {len(diff)}")
        prev = snap
    allp = write_grid("hotel_de_paris_all", final, "Hotel de Paris")
    lines.append(f"{allp.name} {len(final)}")
    zones = Counter(h.zone.values())
    print("; ".join(h.pool_log))
    print(f"hotel_de_paris: {len(h.top)} columns ({dict(zones)}), cornice y {h.cornice}, cleared {cleared}; "
          + ", ".join(lines) + f"; put --at {AT[0]} {AT[1]} {AT[2]} --facing south")


if __name__ == "__main__":
    sys.exit(main())
