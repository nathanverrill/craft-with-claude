#!/usr/bin/env python3
"""Yacht Club de Monaco (Norman Foster, 2014) at 1 block = 0.5 m, from the IGN LiDAR scan.

    PYTHONPATH=app python3 app/generators/circuits/monaco05/landmarks/yacht_club.py

Reads app/out/circuit/monaco05/landmarks/yacht_club_scan.json (surface and ground per column, OSM
outline, track strip, IGN photo tiles), app/out/circuit/monaco05/strip_mask.json and
app/out/yacht_club_before.grid.json (the box as it was: bridge cube --at 3348 -16 -222 --facing south
--size 345 80 125 --name yacht_club_before), and writes five grids to app/out/, one per pass, all for

    python3 -m bridge put app/out/yacht_club_<n>_<pass>.grid.json --at 3348 -16 -222 --facing south \
        --say "Yacht Club de Monaco: <pass>" --by grian

1 decks     the massing: the scan's roof heights snapped to deck levels (quay -11, then 7 and 8 blocks
            a deck, 3.5-4 m, to the main roof at 34 and the bridge deck to 41); each deck's plan is the
            OSM outline where the building reaches that deck, opened with a radius that grows with the
            deck (so the ends round off like a ship's stern, more so as it rises) and stepped back from
            the harbour one block a deck; a white slab per deck with posts on the glass line; the old
            extruded shell inside the outline cleared (never a strip column, never race-day kit)
2 terraces  teak (jungle planks) decks 3 deep round every deck, a two-block fascia on every slab edge,
            the band graded dark at the quay to light at the top (smooth stone, white terracotta, calcite,
            smooth quartz, quartz)
3 glass     dark glass set back behind the terraces with white mullions, glass rails on every band,
            hidden sea-lantern light in the ceilings
4 roof      the bridge deck's lid with a two-block overhang, the faceted white canopy and the teak roof
            terrace with parasols where the photo shows them, loungers round the club's pool (the OSM
            inner ring: its water is kept and its basin walls are sealed in pass 1, before any
            clearing), the mast with its yard and the Monaco flag
5 quay      a light paved band along the harbour face, bollards on the quay edge, lamp posts, white
            planters with custom olive trees at the prows

Grid columns run east to west (x = 3520 - column), rows north to south (z = -222 + row), layers up from
y -16. Technique: Grian's (shape before detail, a plan that is never a box, an overhang on every roof,
two wall depths, colour graded dark to light, restraint, tied into its ground with a path, planting and
custom trees), with Keralis's modern skill (one white mass, a wood support material, much glass).
Sources: IGN LiDAR HD (Etalab Open Licence 2.0); IGN aerial photos (IGN-F / Geoportail, Etalab);
OpenStreetMap outline (ODbL).
"""
from __future__ import annotations

import json
import math
import random
import struct
import subprocess
from pathlib import Path

APP = Path(__file__).resolve().parents[4]
SCAN = APP / "out/circuit/monaco05/landmarks/yacht_club_scan.json"
PHOTO = APP / "out/circuit/monaco05/landmarks/yacht_club_photo"
OUT = APP / "out"
BEFORE = OUT / "yacht_club_before.grid.json"
KITCACHE = OUT / "yacht_club_kit_cols.json"      # raceday.py's columns in this box (none when made)

XMIN, XMAX, YMIN, YMAX, ZMIN, ZMAX = 3176, 3520, -16, 63, -222, -98
AT = ((XMIN + XMAX) // 2, YMIN, ZMIN)
STRIP = {tuple(map(int, k.split(","))) for k in
         json.loads((APP / "out/circuit/monaco05/strip_mask.json").read_text())}
STRIP_PAD = 1

# the building's frame: U along the quay (west to east), V across it towards the harbour
U = (310 / 322.8, -90 / 322.8)
V = (-U[1], U[0])
ORIGIN = (3195, -115)

FLOORS = [-11, -4, 2, 10, 18, 26, 34, 41]   # deck floors; 41 is the bridge deck's roof
TOPS = [(38, 41), (30, 34), (22, 26), (14, 18), (6, 10), (-99, 2)]   # scan surface -> roof level
HARBOUR_STEP = [0, 0, 1, 2, 3, 4, 6]        # each deck's step back from the harbour edge
ROUND = [2, 4, 5, 6, 7, 8, 9]               # each deck's corner radius (the prow ends)
GL = 4                                      # glass line: this far in from the band (3 of terrace)
MULLION = 12                                # a mullion every this many blocks along a face
LIGHT_GRID = 8

BAND = ["smooth_stone", "white_terracotta", "calcite", "calcite", "smooth_quartz", "smooth_quartz",
        "quartz_block", "quartz_block"]     # dark at the quay to light at the top
SLAB = "smooth_quartz"
TEAK = "jungle_planks"
GLASS = "gray_stained_glass_pane"
RAIL = "white_stained_glass_pane"
POST = "smooth_quartz"
LAMP = "sea_lantern"
QUAY_PAVE = "polished_diorite"


def pip(x, z, poly) -> bool:
    ins = False
    for i in range(len(poly)):
        (ax, az), (bx, bz) = poly[i], poly[i - 1]
        if (az > z) != (bz > z) and x < (bx - ax) * (z - az) / (bz - az) + ax:
            ins = not ins
    return ins


def chamfer(src: set, w: int, h: int) -> list:
    """Distance (3-4 chamfer, in blocks) from every box cell to the nearest cell of src."""
    INF = 1e9
    d = [[0.0 if (i, j) in src else INF for i in range(w)] for j in range(h)]
    a, b = 1.0, 1.4142
    for j in range(h):
        r = d[j]
        for i in range(w):
            v = r[i]
            if i and r[i - 1] + a < v: v = r[i - 1] + a
            if j:
                p = d[j - 1]
                if p[i] + a < v: v = p[i] + a
                if i and p[i - 1] + b < v: v = p[i - 1] + b
                if i < w - 1 and p[i + 1] + b < v: v = p[i + 1] + b
            r[i] = v
    for j in range(h - 1, -1, -1):
        r = d[j]
        for i in range(w - 1, -1, -1):
            v = r[i]
            if i < w - 1 and r[i + 1] + a < v: v = r[i + 1] + a
            if j < h - 1:
                n = d[j + 1]
                if n[i] + a < v: v = n[i] + a
                if i < w - 1 and n[i + 1] + b < v: v = n[i + 1] + b
                if i and n[i - 1] + b < v: v = n[i - 1] + b
            r[i] = v
    return d


def read_grid(path: Path) -> dict:
    """(x, z) -> {y: block} for every non-air cell of a south-facing grid at AT."""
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
                if b in ("air", "cave_air", "void_air"):
                    continue
                out.setdefault((x0 - i, ZMIN + f), {})[YMIN + l] = b
    return out


class Club:
    def __init__(self):
        sc = json.loads(SCAN.read_text())
        self.sc = sc
        self.x1, self.z1 = sc["x1"], sc["z1"]
        self.W, self.H = XMAX - XMIN + 1, ZMAX - ZMIN + 1
        self.before = read_grid(BEFORE)
        kit = {tuple(c) for c in json.loads(KITCACHE.read_text())} if KITCACHE.exists() else set()
        near = set()
        for (x, z) in STRIP:
            if XMIN - 2 <= x <= XMAX + 2 and ZMIN - 2 <= z <= ZMAX + 2:
                for dx in range(-STRIP_PAD, STRIP_PAD + 1):
                    for dz in range(-STRIP_PAD, STRIP_PAD + 1):
                        near.add((x + dx, z + dz))
        self.banned = near | kit
        self.fp = set()
        for x in range(XMIN, XMAX + 1):
            for z in range(ZMIN, ZMAX + 1):
                if self.get("footprint", x, z) == 1 and not self.get("track", x, z) and (x, z) not in self.banned:
                    self.fp.add((x, z))
        # the OSM outline's inner ring is the club's pool court: its water stays, decks wrap round it
        self.court = set()
        for ring in sc["outline_blocks"][1:]:
            for x in range(XMIN, XMAX + 1):
                for z in range(ZMIN, ZMAX + 1):
                    if pip(x + 0.5, z + 0.5, ring) and (x, z) not in self.banned:
                        self.court.add((x, z))
        self.fp -= self.court
        self.rgb = self.photo()
        self.tops()
        self.decks()
        self.cells: dict = {}

    # ---- data ------------------------------------------------------------------------------------
    def get(self, key, x, z):
        zi, xi = z - self.z1, x - self.x1
        a = self.sc[key]
        if 0 <= zi < len(a) and 0 <= xi < len(a[0]):
            return a[zi][xi]
        return None

    def surf(self, x, z):
        v = self.get("surface_y", x, z)
        return -11 if v is None else v

    def photo(self) -> dict:
        """(x, z) -> mean photo RGB, from the scan's IGN tiles (decoded once with sips)."""
        PHOTO.mkdir(parents=True, exist_ok=True)
        tiles = []
        for t in self.sc["photo_tiles"]:
            src = APP / t["file"]
            bmp = PHOTO / (src.stem + ".bmp")
            if not bmp.exists():
                subprocess.run(["sips", "-s", "format", "bmp", str(src), "--out", str(bmp)],
                               capture_output=True, check=True)
            b = bmp.read_bytes()
            off = struct.unpack("<I", b[10:14])[0]
            w, h = struct.unpack("<ii", b[18:26])
            tiles.append((t["blocks_x"], t["blocks_z"], b, off, w, abs(h), h < 0))

        def px(fx, fz):
            for bx, bz, b, off, w, h, topdown in tiles:
                if bx[0] <= fx < bx[1] and bz[0] <= fz < bz[1]:
                    X = min(w - 1, int((fx - bx[0]) / (bx[1] - bx[0]) * w))
                    Y = min(h - 1, int((fz - bz[0]) / (bz[1] - bz[0]) * h))
                    if not topdown:
                        Y = h - 1 - Y
                    i = off + Y * ((w * 3 + 3) // 4 * 4) + X * 3
                    return b[i + 2], b[i + 1], b[i]
            return None

        out = {}
        for (x, z) in self.fp:
            acc, n = [0, 0, 0], 0
            for ox in (0.25, 0.75):
                for oz in (0.25, 0.75):
                    p = px(x + ox, z + oz)
                    if p:
                        acc = [a + q for a, q in zip(acc, p)]
                        n += 1
            if n:
                out[(x, z)] = tuple(a / n for a in acc)
        return out

    def kind(self, c) -> str:
        p = self.rgb.get(c)
        if not p:
            return "?"
        r, g, b = p
        if b > r + 25 and b > 110 and g > 90:
            return "pool"
        if min(r, g, b) > 175:
            return "white"
        if r > g > b and r - b >= 18 and r < 200:
            return "teak"
        return "?"

    def uv(self, x, z):
        dx, dz = x + 0.5 - ORIGIN[0], z + 0.5 - ORIGIN[1]
        return dx * U[0] + dz * U[1], dx * V[0] + dz * V[1]

    def mode(self, val: dict, r: int) -> dict:
        out = {}
        for (x, z), v in val.items():
            cnt = {}
            for dx in range(-r, r + 1):
                for dz in range(-r, r + 1):
                    w = val.get((x + dx, z + dz))
                    if w is not None:
                        cnt[w] = cnt.get(w, 0) + 1
            out[(x, z)] = max(cnt.items(), key=lambda kv: (kv[1], kv[0] == v))[0]
        return out

    # ---- plan --------------------------------------------------------------------------------------
    def tops(self):
        sm = {}
        for (x, z) in self.fp:
            vals = sorted(self.surf(x + dx, z + dz) for dx in range(-2, 3) for dz in range(-2, 3)
                          if (x + dx, z + dz) in self.fp)
            s = vals[len(vals) // 2]
            sm[(x, z)] = next(t for lim, t in TOPS if s >= lim)
        self.top = self.mode(sm, 3)
        for c in self.court:
            self.top[c] = 2
        k = {c: self.kind(c) for c in self.fp}
        self.roofkind = self.mode(k, 2)

    def dist_inside(self, region: set) -> dict:
        """Distance from each cell of region to the nearest cell outside it."""
        outside = {(i, j) for i in range(self.W) for j in range(self.H)
                   if (XMIN + i, ZMIN + j) not in region}
        d = chamfer(outside, self.W, self.H)
        return {(x, z): d[z - ZMIN][x - XMIN] for (x, z) in region}

    def opening(self, region: set, r: float) -> set:
        if r <= 0 or not region:
            return set(region)
        din = self.dist_inside(region)
        core = {(x - XMIN, z - ZMIN) for c, v in din.items() for (x, z) in [c] if v > r}
        if not core:
            return set()
        d = chamfer(core, self.W, self.H)
        return {c for c in region if d[c[1] - ZMIN][c[0] - XMIN] <= r}

    def decks(self):
        """R[k]: the plan of deck k (floor FLOORS[k] to FLOORS[k+1])."""
        self.R = []
        prev = self.fp | self.court
        for k in range(len(FLOORS) - 1):
            ceil = FLOORS[k + 1]
            D = {c for c in prev if self.top[c] >= ceil}
            D = self.opening(D, ROUND[k])
            s = HARBOUR_STEP[k]
            if s:
                D = {(x, z) for (x, z) in D
                     if (round(x + s * V[0]), round(z + s * V[1])) in D}
                D = self.opening(D, 2)
            D &= prev
            self.R.append(D)
            prev = D
        self.Rd = [self.dist_inside(r) for r in self.R]
        # the slab at FLOORS[k] covers deck k and the roof of deck k-1
        self.Q = [self.fp | self.court] + [self.R[k - 1] | (self.R[k] if k < len(self.R) else set())
                                   for k in range(1, len(FLOORS))]
        self.Qd = [self.dist_inside(q) for q in self.Q]

    def edge(self, region: set, c) -> bool:
        x, z = c
        return any((x + dx, z + dz) not in region for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)))

    def glass_ring(self, k):
        R, d = self.R[k], self.Rd[k]
        out = set()
        for c in R:
            if d[c] < GL:
                continue
            x, z = c
            if any(d.get((x + dx, z + dz), 0) < GL for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1))):
                out.add(c)
        return out

    def is_mullion(self, c, k) -> bool:
        x, z = c
        d = self.Rd[k]
        gx = d.get((x + 1, z), 0) - d.get((x - 1, z), 0)
        gz = d.get((x, z + 1), 0) - d.get((x, z - 1), 0)
        u, v = self.uv(x, z)
        along_u = abs(gx * V[0] + gz * V[1]) >= abs(gx * U[0] + gz * U[1])   # face looks along V
        t = u if along_u else v
        return round(t) % MULLION == 0

    # ---- writing ---------------------------------------------------------------------------------
    def set(self, x, y, z, b):
        if (x, z) in self.court:
            return                                  # the pool court: its water and basin stay as they are
        if (x, z) in self.banned or self.get("track", x, z):
            return
        if XMIN <= x <= XMAX and ZMIN <= z <= ZMAX and YMIN <= y <= YMAX:
            self.cells[(x, y, z)] = b

    # ---- 1 decks ---------------------------------------------------------------------------------
    def p_decks(self):
        for k, y in enumerate(FLOORS):
            Q = self.Q[k]
            for c in Q:
                self.set(c[0], y, c[1], SLAB)
        for k in range(len(self.R)):
            y0, y1 = FLOORS[k], FLOORS[k + 1]
            for c in self.glass_ring(k):
                if self.is_mullion(c, k):
                    for y in range(y0 + 1, y1):
                        self.set(c[0], y, c[1], POST)
        # a court cell the old shell held (a pillar) becomes basin: floor, then still water to the brim
        for (x, z) in self.court:
            if self.before.get((x, z), {}).get(1) != "water":
                for y in range(FLOORS[0] + 1, -2):
                    self.cells[(x, y, z)] = SLAB
                for y in range(-2, 2):
                    self.cells[(x, y, z)] = "water"
        # the pool's basin walls, in this first pass so its water never meets the cleared space
        for (x, z) in self.fp:
            if any((x + dx, z + dz) in self.court for dx in (-1, 0, 1) for dz in (-1, 0, 1)):
                for y in range(FLOORS[1], FLOORS[2]):
                    self.set(x, y, z, SLAB)

    # ---- 2 terraces ------------------------------------------------------------------------------
    def p_terraces(self):
        for k, y in enumerate(FLOORS):
            Q, d = self.Q[k], self.Qd[k]
            Rin = self.R[k] if k < len(self.R) else set()
            Rd = self.Rd[k] if k < len(self.R) else {}
            for c in Q:
                x, z = c
                if self.edge(Q, c):
                    if k > 0:
                        self.set(x, y, z, BAND[k])
                        self.set(x, y - 1, z, BAND[k])
                    else:
                        self.set(x, y, z, BAND[0])
                elif c not in Rin or Rd[c] < GL:
                    if k == len(FLOORS) - 1:
                        continue                    # the bridge roof is the lid (pass 4)
                    self.set(x, y, z, TEAK)

    # ---- 3 glass ---------------------------------------------------------------------------------
    def p_glass(self):
        for k in range(len(self.R)):
            y0, y1 = FLOORS[k], FLOORS[k + 1]
            for c in self.glass_ring(k):
                if not self.is_mullion(c, k):
                    for y in range(y0 + 1, y1):
                        self.set(c[0], y, c[1], GLASS)
            for c, dv in self.Rd[k].items():
                if dv >= GL + 2:
                    u, v = self.uv(*c)
                    if round(u) % LIGHT_GRID == 0 and round(v) % LIGHT_GRID == 0:
                        self.set(c[0], y1, c[1], LAMP)
        for k in range(1, len(FLOORS) - 1):
            Q = self.Q[k]
            for c in Q:
                if self.edge(Q, c):
                    self.set(c[0], FLOORS[k] + 1, c[1], RAIL)

    # ---- 4 roof ----------------------------------------------------------------------------------
    def p_roof(self):
        rng = random.Random(2014)
        top = len(FLOORS) - 1
        lid = self.R[top - 1]
        y = FLOORS[top]
        if lid:
            dl = chamfer({(x - XMIN, z - ZMIN) for (x, z) in lid}, self.W, self.H)
            for i in range(self.W):
                for j in range(self.H):
                    v = dl[j][i]
                    c = (XMIN + i, ZMIN + j)
                    if v == 0:
                        self.set(c[0], y, c[1], "quartz_block" if self.edge(lid, c) else SLAB)
                    elif v <= 2.5 and c in self.fp:
                        self.set(c[0], y, c[1], "smooth_quartz_slab[type=top]")
                        self.set(c[0], y - 1, c[1], "air")
        # open roof terraces: each slab's cells with no deck over them
        canopy, parasols = set(), []
        for k in range(1, top):
            Q, d = self.Q[k], self.Qd[k]
            over = self.R[k] if k < len(self.R) else set()
            for c in Q:
                if c in over or d[c] < 3:
                    continue
                kd = self.roofkind.get(c)
                if kd == "white" and FLOORS[k] >= 26 and d[c] >= 3:
                    canopy.add((c, FLOORS[k]))
                elif kd == "teak":
                    u, v = self.uv(*c)
                    if round(u) % 9 == 4 and round(v) % 9 == 4 and d[c] >= 4:
                        parasols.append((c, FLOORS[k]))
        # the faceted white canopy: triangles of two whites, ridge lines a half block up, on posts
        for (c, y0) in canopy:
            x, z = c
            u, v = self.uv(x, z)
            fu, fv = u % 10, v % 10
            ridge = abs(fu - fv) < 0.8 or fu < 0.8 or fv < 0.8
            self.set(x, y0 + 5, z, "quartz_block" if fu > fv else "calcite")
            if ridge:
                self.set(x, y0 + 6, z, "smooth_quartz_slab[type=bottom]")
            if round(u) % 10 == 5 and round(v) % 10 == 5:
                for yy in range(y0 + 1, y0 + 5):
                    self.set(x, yy, z, "quartz_pillar[axis=y]")
        # parasols on the teak terraces
        for (c, y0) in parasols:
            x, z = c
            if any((x + dx, y0 + 1, z + dz) in self.cells for dx in (-1, 0, 1) for dz in (-1, 0, 1)):
                continue
            self.set(x, y0 + 1, z, "birch_fence")
            self.set(x, y0 + 2, z, "birch_fence")
            self.set(x, y0 + 3, z, "white_wool")
            for dx, dz, f in ((1, 0, "east"), (-1, 0, "west"), (0, 1, "south"), (0, -1, "north")):
                self.set(x + dx, y0 + 3, z + dz, f"birch_trapdoor[half=top,facing={f}]")
            for dx, dz in ((2, 0), (-2, 0)):
                if (x + dx, z + dz) in self.fp and rng.random() < 0.7:
                    self.set(x + dx, y0 + 1, z + dz, "smooth_quartz_slab[type=bottom]")   # a lounger
        # loungers round the pool court, two out from its edge, on the open terrace
        dc = chamfer({(x - XMIN, z - ZMIN) for (x, z) in self.court}, self.W, self.H) if self.court else None
        if dc:
            for (x, z) in self.fp:
                v = dc[z - ZMIN][x - XMIN]
                if 2 <= v < 3 and (x, z) not in self.R[2] and round(self.uv(x, z)[0]) % 3 == 0:
                    self.set(x, FLOORS[2] + 1, z, "smooth_quartz_slab[type=bottom]")
        self.pool = self.court
        # the mast: on the bridge deck's lid, a yard two thirds up, the Monaco flag at the head
        base = lid if lid else self.R[top - 2]
        mx = round(sum(c[0] for c in base) / len(base))
        mz = round(sum(c[1] for c in base) / len(base))
        mb = max(y for (x, y, z) in self.cells if (x, z) == (mx, mz)) + 1
        for yy in range(mb, YMAX - 4):
            self.set(mx, yy, mz, "quartz_pillar[axis=y]")
        for yy in range(YMAX - 4, YMAX + 1):
            self.set(mx, yy, mz, "end_rod[facing=up]")
        yard = mb + (YMAX - mb) * 2 // 3
        for dx in range(1, 6):
            self.set(mx + dx, yard, mz, "end_rod[facing=east]")
            self.set(mx - dx, yard, mz, "end_rod[facing=west]")
        for dx in range(1, 5):
            self.set(mx + dx, YMAX - 1, mz, "red_wool")
            self.set(mx + dx, YMAX - 2, mz, "white_wool")
        for dx, col in ((-5, "blue_wool"), (5, "yellow_wool"), (-3, "red_wool"), (3, "white_wool")):
            self.set(mx + dx, yard - 1, mz, col)
        self.mast = (mx, mb, mz)

    # ---- 5 quay ----------------------------------------------------------------------------------
    def p_quay(self):
        rng = random.Random(1953)
        dfp = chamfer({(x - XMIN, z - ZMIN) for (x, z) in self.fp}, self.W, self.H)
        quay = set()
        for i in range(self.W):
            for j in range(self.H):
                x, z = XMIN + i, ZMIN + j
                if (x, z) in self.fp or (x, z) in self.banned or self.get("track", x, z):
                    continue
                s = self.surf(x, z)
                if not (-12 <= s <= -9) or dfp[j][i] > 16:
                    continue
                u, v = self.uv(x, z)
                col = self.before.get((x, z), {})
                if any(y > -11 for y in col):
                    continue                        # something stands here already (a boat, a stand)
                if col.get(-11) in (None, "water") or str(col.get(-11, "")).startswith("water"):
                    continue
                quay.add((x, z))
        water = lambda c: self.surf(*c) <= -14 or self.before.get(c, {}).get(-11) == "water"
        edge = {c for c in quay if any(water((c[0] + dx, c[1] + dz))
                                       for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)))}
        # a light paved band, three wide, along the building's harbour face
        for (x, z) in quay:
            if dfp[z - ZMIN][x - XMIN] <= 3 and (x, z) not in edge:
                self.set(x, -11, z, QUAY_PAVE)
        # bollards on the edge, lamps two back from it
        for (x, z) in edge:
            u, _ = self.uv(x, z)
            if round(u) % 8 == 0:
                self.set(x, -10, z, "polished_blackstone_wall")
        for (x, z) in quay:
            u, _ = self.uv(x, z)
            de = min((abs(x - a) + abs(z - b) for a, b in edge), default=99) if round(u) % 24 == 12 else 99
            if de == 2 and not any((x + dx, -10, z + dz) in self.cells for dx in (-1, 0, 1) for dz in (-1, 0, 1)):
                for y in range(-10, -6):
                    self.set(x, y, z, "diorite_wall")
                self.set(x, -6, z, "lantern")
        # planters with olive trees at the prows (both ends of the harbour face) and one mid-quay
        us = sorted(quay, key=lambda c: self.uv(*c)[0])
        if not us:
            self.nquay = 0
            return
        spots = []
        for target in (0.06, 0.5, 0.94):
            want = us[int(target * (len(us) - 1))]
            best = min((c for c in quay if c not in edge and 4 <= dfp[c[1] - ZMIN][c[0] - XMIN] <= 7),
                       key=lambda c: abs(self.uv(*c)[0] - self.uv(*want)[0]), default=None)
            if best:
                spots.append(best)
        for (x, z) in spots:
            ok = all((x + dx, z + dz) in quay for dx in range(-2, 3) for dz in range(-2, 3))
            if not ok:
                continue
            for dx in range(-2, 3):
                for dz in range(-2, 3):
                    ring = max(abs(dx), abs(dz)) == 2
                    self.set(x + dx, -10, z + dz, "smooth_quartz" if ring else "grass_block")
                    if not ring and (dx, dz) != (0, 0) and rng.random() < 0.4:
                        self.set(x + dx, -9, z + dz, rng.choice(["fern", "allium", "short_grass"]))
            self.olive(x, -9, z, rng)
        self.nquay = len(quay)

    def olive(self, x, y, z, rng):
        """A small olive: a leaning grey trunk, branches first, two leaf greens."""
        trunk = "stripped_dark_oak_wood"
        h = rng.randint(5, 7)
        lx, lz = rng.choice([(1, 0), (0, 1), (-1, 0), (0, -1)])
        tips = []
        cx, cz = x, z
        for i in range(h):
            if i == h // 2:
                cx, cz = cx + lx, cz + lz
            self.set(cx, y + i, cz, trunk)
        top = (cx, y + h - 1, cz)
        for ang in range(0, 360, 72):
            a = math.radians(ang + rng.randint(-20, 20))
            L = rng.randint(2, 3)
            px, py, pz = top
            for s in range(1, L + 1):
                bx, bz = round(top[0] + math.cos(a) * s), round(top[2] + math.sin(a) * s)
                by = top[1] + (s + 1) // 2
                self.set(bx, by, bz, "dark_oak_wood")
                px, py, pz = bx, by, bz
            tips.append((px, py, pz))
        tips.append((top[0], top[1] + 2, top[2]))
        for (tx, ty, tz) in tips:
            for dx in (-1, 0, 1):
                for dy in (0, 1):
                    for dz in (-1, 0, 1):
                        if abs(dx) + abs(dz) + dy > 2:
                            continue
                        c = (tx + dx, ty + dy, tz + dz)
                        if self.cells.get(c, "air") in ("dark_oak_wood", trunk):
                            continue
                        leaf = "azalea_leaves" if rng.random() > 0.15 else "oak_leaves"
                        self.set(*c, f"{leaf}[persistent=true]")

    # ---- clearing --------------------------------------------------------------------------------
    def clearing(self, final: dict) -> dict:
        out = {}
        for (x, z) in self.fp:
            for y, b in self.before.get((x, z), {}).items():
                if y > FLOORS[0] and (x, y, z) not in final:
                    out[(x, y, z)] = "air"
        return out

    def run(self):
        steps = [("decks", self.p_decks), ("terraces", self.p_terraces), ("glass", self.p_glass),
                 ("roof", self.p_roof), ("quay", self.p_quay)]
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
        return passes, len(clear)


def write_grid(name: str, cells: dict, title: str) -> Path:
    W, H, D = XMAX - XMIN + 1, YMAX - YMIN + 1, ZMAX - ZMIN + 1
    kinds = sorted(set(cells.values()))
    chars = list("abcefhijklmnopqrtuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789*+=-_/|<>^%&@$?;,'`()[]{}")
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
    c = Club()
    passes, cleared = c.run()
    prev, lines = {}, []
    for n, (name, snap) in enumerate(passes, 1):
        diff = {k: v for k, v in snap.items() if prev.get(k) != v}
        p = write_grid(f"yacht_club_{n}_{name}", diff, f"Yacht Club de Monaco: {name}")
        lines.append(f"{p.name} {len(diff)}")
        prev = snap
    allp = write_grid("yacht_club_all", prev, "Yacht Club de Monaco")
    decks = "/".join(str(len(r)) for r in c.R)
    print(f"yacht_club: footprint {len(c.fp)}, deck plans {decks}, pool {len(c.pool)}, mast {c.mast}, "
          f"quay {c.nquay}, cleared {cleared}; " + ", ".join(lines) + f", {allp.name} {len(prev)}; "
          f"put --at {AT[0]} {AT[1]} {AT[2]} --facing south")


if __name__ == "__main__":
    main()
