#!/usr/bin/env python3
"""Musée océanographique de Monaco (Paul Delefortrie, 1899-1910) at 1 block = 0.5 m, from the IGN LiDAR scan.

    PYTHONPATH=app python3 app/generators/circuits/monaco05/landmarks/oceanographic.py

Reads app/out/circuit/monaco05/landmarks/oceanographic_scan.json (ground and surface per column, OSM
outline) and what the box held before the first pass (app/out/oceanographic_before.grid.json and
_before_low, written by `bridge cube` before the build: --at 2960 16 1262 --size 205 152 185 and
--at 2960 -14 1262 --size 205 30 185, facing south; keep them, they say what was the old shell), and
writes four grids, one per pass, plus oceanographic_all (every cell's final block, for `bridge compare`
and a put of its .fix grid after a change), for

    python3 -m bridge put app/out/oceanographic_<n>_<pass>.grid.json --at 2960 -14 1262 --facing south \
        --say "Oceanographic Museum: <pass>" --by bdubs

1 massing   the old extruded shell cleared inside the museum's ground; the volumes squared up in the
            building's own frame (u along the sea front, south-west to north-east; v across it, towards
            the sea): the long main range, its two corner pavilions and the central sea pavilion
            (roof terrace y 140 = 78 m above the sea), the raised central attic (147) and the town-side
            entrance pavilion (151), all as the scan's roof levels give them; floors inside
2 sea face  the sea facade and the two ends, painted by value: a battered, rusticated substructure
            going down the cliff to the rock with piers and two tiers of small arched openings, the
            main-floor string course, the colossal order of paired columns between giant arched
            windows, the entablature with its frieze, the attic storey and the main cornice; the
            central pavilion's great arch; weathering with a cause (salt and damp dark at the foot,
            ragged drip streaks under every ledge, sea-wind streaks down the face, one repaired patch);
            the rock built up to carry the building (angular buttress pieces at the foot) and the bare
            scan cliff re-painted in the Rock's grey limestone with strata and dark cracks
3 roofs     the roof terrace paved pale (as the aerial photo shows it) with grime at the drains, the
            balustrades on pedestals, the central attic, the town pavilion's hipped terracotta roof with
            streaks, and the central cupola on its drum with ribs and a lantern
4 town      the Avenue Saint-Martin front: the entrance pavilion with its arched portal, colossal
            pilasters, attic and pediment, the town-side range windows, the forecourt paved with a
            border, steps, lamps and planting

Grid columns run east to west (x = 3062 - column), rows north to south (z = 1262 + row), layers up from
y -14. Nothing is written outside x 2858..3062, z 1262..1446; the sea (water) is never touched.
Technique: BdoubleO100's (blocks as paint, shading by value, weathering that always has a cause,
contrast scaled to the distance the face is seen from - across the harbour and from the sea - and the
building set into its rock rather than dropped on it).
Sources: IGN LiDAR HD (Etalab Open Licence 2.0), IGN aerial photos (IGN-F / Geoportail, Etalab),
OpenStreetMap outline and tags (way 23715051, ODbL).
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

APP = Path(__file__).resolve().parents[4]
SCAN = APP / "out/circuit/monaco05/landmarks/oceanographic_scan.json"
OUT = APP / "out"
BEFORE = [(OUT / "oceanographic_before.grid.json", 16), (OUT / "oceanographic_before_low.grid.json", -14)]

XMIN, XMAX, YMIN, YMAX, ZMIN, ZMAX = 2858, 3062, -14, 183, 1262, 1446
AT = ((XMIN + XMAX) // 2, YMIN, ZMIN)
SEA_Y = -16

# The building's frame: O is the middle of the south-west end, U runs along the sea front to the
# north-east, V points out to sea (south-east). From the OSM outline's long sides.
O = (2879.3, 1417.15)
U = (0.7806, -0.6251)
V = (0.6251, 0.7806)

# Volumes (u0, u1, v0, v1, top y of the roof deck), from the scan's roof levels.
MAIN = (10, 205, -17, 24, 140)
CP_L = (10, 27, -18, 26, 141)          # corner pavilions
CP_R = (188, 205, -18, 26, 141)
SP = (88, 127, -17, 27, 140)           # central sea pavilion (the great arch)
ATTIC = (78, 137, -17, 19, 147)        # the raised centre, set back from the sea face
TP = (78, 137, -45, -13, 151)          # town-side entrance pavilion (overlaps the range behind)
REGIONS = {"main": MAIN, "cpl": CP_L, "cpr": CP_R, "sp": SP, "attic": ATTIC, "tp": TP}
AXIS = 107.5                           # the composition's centre line
DOME = (107.5, -25.0, 9.0)             # cupola centre (u, v) and radius
DRUM_TOP, DOME_BASE = 166, 166         # a tall drum, so the dome clears the attic seen from the sea

PLATEAU = 91                           # the Rock's plateau: the main floor
FC = 92                                # the avenue's paving, and the forecourt's
SKIN, INNER, PROJ = 1.3, 2.6, -1.4     # wall layers by depth from the face
CONTRAST = 1.0                         # value spread: the sea face is seen from 300 m and more
NEAR = 6                               # blocks from the forecourt within which wool/terracotta are swapped

# ---------------------------------------------------------------- palettes (dark to light)
# One warm sandstone family (DrDonut rounds 3-4: no grey): the dark end is white terracotta, a warm
# pinkish buff, for drip runs, grime and the shadow course under each cornice; the light end smooth sandstone.
ASHLAR = ["white_terracotta", "white_terracotta", "sandstone", "cut_sandstone", "smooth_sandstone",
          "smooth_sandstone"]
RUSTIC = ["tuff", "stone_bricks", "andesite", "mushroom_stem", "diorite", "smooth_sandstone"]
DAMP = {"stone_bricks": "mossy_stone_bricks", "tuff": "mossy_cobblestone", "andesite": "mossy_stone_bricks"}
REPAIR = ["polished_andesite", "stone_bricks", "cracked_stone_bricks"]
COLUMN = ["cut_sandstone", "smooth_sandstone", "quartz_pillar[axis=y]", "quartz_pillar[axis=y]"]
LIGHT = "smooth_quartz"                 # window heads and sills: a lighter stone than the sandstone wall
ROCK = ["calcite", "diorite", "andesite", "stone", "tuff", "cobblestone", "mossy_cobblestone"]   # light to dark
ROCK_BLOB = ["white_terracotta", "light_gray_terracotta"]
CRACK = ["polished_basalt", "blackstone"]
TILE = ["brown_terracotta", "terracotta", "granite", "orange_terracotta"]
DECK = ["light_gray_concrete", "smooth_stone", "polished_diorite", "calcite"]   # (before round 7)
# DrDonut round 6: the roof read as a patchy white and grey sheet. One even deck, a darker gutter course
# inside the parapet so the parapet line reads clearly against it.
ROOF_DECK, ROOF_GUTTER = "smooth_stone", "polished_andesite"
# DrDonut round 6: the town front's pilasters stood side by side and read as corrugation. The entrance
# pavilion keeps one projecting pilaster at each edge of its three bays (corners and the portal bay);
# the wings keep one flat, unfluted pilaster at each bay edge, in the wall plane.
TP_PILASTERS = (78, 99.5, 115.5, 137)
GLASS = "gray_stained_glass"
GLASS_DEEP = "black_stained_glass"


def h3(a: int, b: int, c: int, seed: int = 0) -> float:
    n = (a * 374761393 + b * 668265263 + c * 2147483647 + seed * 1442695041) & 0xFFFFFFFF
    n = ((n ^ (n >> 13)) * 1274126177) & 0xFFFFFFFF
    return ((n ^ (n >> 16)) & 0xFFFF) / 65536


def noise(x: float, y: float, seed: int, sx: float, sy: float | None = None) -> float:
    """Smooth value noise in [0, 1): scale sx along x, sy along y (anisotropic for streaks)."""
    sy = sx if sy is None else sy
    fx, fy = x / sx, y / sy
    ix, iy = math.floor(fx), math.floor(fy)
    tx, ty = fx - ix, fy - iy
    tx, ty = tx * tx * (3 - 2 * tx), ty * ty * (3 - 2 * ty)
    a, b = h3(ix, iy, 0, seed), h3(ix + 1, iy, 0, seed)
    c, d = h3(ix, iy + 1, 0, seed), h3(ix + 1, iy + 1, 0, seed)
    return a + (b - a) * tx + (c - a) * ty + (a - b - c + d) * tx * ty


def pick(pal: list, val: float) -> str:
    val = 0.5 + (val - 0.5) * CONTRAST
    return pal[max(0, min(len(pal) - 1, int(val * len(pal))))]


def uv(x: float, z: float) -> tuple[float, float]:
    dx, dz = x - O[0], z - O[1]
    return dx * U[0] + dz * U[1], dx * V[0] + dz * V[1]


# ---------------------------------------------------------------- data

class Scan:
    def __init__(self):
        d = json.loads(SCAN.read_text())
        self.x1, self.z1 = d["x1"], d["z1"]
        self.G, self.S = d["ground_y"], d["surface_y"]

    def g(self, x, z):
        r, c = z - self.z1, x - self.x1
        if 0 <= r < len(self.G) and 0 <= c < len(self.G[0]) and self.G[r][c] is not None:
            return self.G[r][c]
        return PLATEAU


def load_before() -> dict:
    """(x, y, z) -> block name for every non-air cell the box holds now."""
    cells = {}
    for path, y0 in BEFORE:
        g = json.loads(path.read_text())
        pal = g["palette"]
        for l, layer in enumerate(g["layers"]):
            for r, row in enumerate(layer):
                for i, ch in enumerate(row):
                    if ch not in " .":
                        cells[(XMAX - i, y0 + l, ZMIN + r)] = pal[ch]
    return cells


TERRAIN = {"stone", "dirt", "grass_block", "water", "sand", "gravel", "coarse_dirt", "rooted_dirt"}
TREE = ("leaves", "_log", "_wood")


# ---------------------------------------------------------------- the volumes

def depth(u: float, v: float, y: int):
    """Depth inside the building at (u, v, y) (negative outside), with the region and the face it is
    nearest: 'sea', 'town', 'end'. None when no region reaches that height."""
    best = None
    for name, (u0, u1, v0, v1, top) in REGIONS.items():
        if y > top + (2 if name in ("cpl", "cpr") else 1):
            continue
        sides = (("end0", u - u0), ("end1", u1 - u), ("town", v - v0), ("sea", v1 - v))
        side, d = min(sides, key=lambda t: t[1])
        if best is None or d > best[0]:
            best = (d, name, side)
    return best


def top_at(u: float, v: float) -> int | None:
    t = None
    for name, (u0, u1, v0, v1, top) in REGIONS.items():
        if u0 <= u <= u1 and v0 <= v <= v1:
            t = top if t is None else max(t, top)
    return t


# ---------------------------------------------------------------- elevations

def bays(name: str, side: str):
    """Bay boundaries along a face (in s), for the region and side."""
    if side in ("sea", "town"):
        if name == "main":
            return [27 + k * 61 / 6 for k in range(7)] + [127 + k * 61 / 6 for k in range(7)]
        if name in ("cpl", "cpr"):
            u0, u1 = REGIONS[name][:2]
            return [u0, u1]
        if name in ("sp",):
            return [88, 97, 118, 127]
        if name == "attic":
            return [78 + k * 59 / 6 for k in range(7)]
        if name == "tp":
            return [78, 86, 94, 99.5, 115.5, 121, 129, 137]
    u0, u1, v0, v1, _ = REGIONS[name]
    n = max(1, round((v1 - v0) / 10))
    return [v0 + k * (v1 - v0) / n for k in range(n + 1)]


def bay_of(s: float, bs: list):
    """(distance to the nearest boundary, centre of the bay s is in, half width of that bay)."""
    near = min(abs(s - b) for b in bs)
    for a, b in zip(bs, bs[1:]):
        if a <= s <= b and b - a < 30:
            return near, (a + b) / 2, (b - a) / 2
    return near, None, 0


def in_arch(s: float, y: int, c: float, half: float, y0: int, spring: int) -> bool:
    a = abs(s - c)
    if a > half or y < y0:
        return False
    if y <= spring:
        return True
    return (y - spring) <= math.sqrt(max(0.0, (half + 0.4) ** 2 - a * a)) - 0.3


def element(name: str, side: str, s: float, y: int, ground: int, kxz: int = 0) -> str:
    """What the face is at (s, y): wall, rustic, glass, column, pilaster, band, sill, cornice, frieze,
    shadow, ledge, quoin, door, none."""
    top = REGIONS[name][4]
    bs = bays(name, side)
    near, c, half = bay_of(s, bs)
    face_end = side.startswith("end")
    town = side == "town"
    if town and name == "tp":
        near = min(abs(s - b) for b in TP_PILASTERS)       # pilasters only at the bay edges
    # roof parapet
    if y > top:
        return "parapet"
    # the central pavilion's great arch
    if name == "sp" and side == "sea":
        if in_arch(s, y, AXIS, 7.2, 92, 123):
            if y in (106, 118) or abs(s - AXIS) < 0.6 and y > 96:
                return "mullion"
            return "glass"
        if 91 <= y <= 131 and (abs(abs(s - AXIS) - 9.0) < 0.9 or abs(abs(s - AXIS) - 11.2) < 0.9):
            return "capital" if y >= 128 else ("base" if y <= 92 else "column")
        if y in (132, 137):
            return "shadow" if y == 132 else "cornice"
        if 133 <= y <= 136:
            if abs(s - AXIS) < 3.5 and 133 <= y <= 136:
                return "cartouche"
            return "frieze"
    if name == "tp" and side == "town":
        lt = lettering(kxz - KC, y)
        if lt:
            return lt
        if in_arch(s, y, AXIS, 4.5, PLATEAU + 2, 102):
            return "door" if y <= 99 else "glass"
        if in_arch(s, y, AXIS, 5.6, PLATEAU + 2, 102):
            return "arch_ring"
        if 92 <= y <= 136 and near < 1.15 and abs(s - AXIS) < 25:
            return "capital" if y >= 134 else ("base" if y <= 93 else "column")
    if name == "attic" and y > 140:
        if y in (145,):
            return "shadow"
        if y == 146:
            return "cornice"
        if near < 0.8:
            return "pilaster"
        if c is not None and abs(s - c) < 1.6 and 141 <= y <= 143:
            return "glass"
        return "wall"
    # substructure below the main floor
    if y < PLATEAU - 3:
        if near < 1.1 and not town:
            return "pier"
        if c is not None and not town and abs(s - c) < 1.2:
            for y0, sp_ in ((60, 64), (74, 78)):
                if in_arch(s, y, c, 1.1, y0, sp_) and y > ground + 3:
                    return "glass_small"
        return "rustic"
    if y == PLATEAU - 3:
        return "shadow"
    if y == PLATEAU - 2:
        return "ledge"
    if y == PLATEAU - 1:
        return "band"
    # main storey: colossal order between giant arched windows
    if y <= 120:
        if name in ("cpl", "cpr"):
            if abs(s - bs[0]) < 2 or abs(s - bs[-1]) < 2:
                return "quoin"
            if in_arch(s, y, (bs[0] + bs[-1]) / 2, 2.6, 95, 112):
                return "glass"
            if y == 94 and abs(s - (bs[0] + bs[-1]) / 2) < 3.6:
                return "sill"
            return "wall"
        if near < 1.15 and not face_end:
            return "capital" if y >= 118 else ("base" if y <= 92 else "column")
        if c is not None and half > 2.5:
            hw = min(2.4, half - 2.0)
            if town:
                return paired(name, y, kxz, c, half, 96, 107) or "wall"
            else:
                if in_arch(s, y, c, hw, 95, 112):
                    return "glass"
                if abs(s - c) <= hw + 0.6 and y == 94:
                    return "sill"
                if in_arch(s, y, c, hw + 0.9, 95, 112) and y > 110:
                    return "arch_ring"
        return "wall"
    if y == 121:
        return "architrave"
    if 122 <= y <= 124:
        if near < 1.15 and not face_end:
            return "frieze_block"
        return "frieze"
    if y == 125:
        return "shadow"
    if y == 126:
        return "ledge"
    # attic storey
    if y <= top - 4:
        if near < (1.15 if town else 0.9):
            return "pilaster"
        if town and name == "tp":
            return upper_arch(kxz, y) or "wall"
        if town and c is not None:
            return attic_pair(name, y, kxz, c, half) or "wall"
        if c is not None and half > 2.0 and abs(s - c) < 1.2 and 129 <= y <= 133:
            return "glass"
        if c is not None and half > 2.0 and abs(s - c) < 1.8 and y == 128:
            return "sill"
        return "wall"
    if y == top - 3:
        return "shadow"
    if y in (top - 2, top - 1):
        return "cornice"
    return "wall"


K0 = O[0] - O[1]                                   # x - z = K0 + u * KU + v * KV on any cell
KU, KV = U[0] - U[1], V[0] - V[1]


def paired(name: str, y: int, kxz: int, c: float, half: float, y0: int, spring: int):
    """Two narrow round-arched windows side by side in a bay of the town front, drawn cell by cell
    along the face (k = x - z, one cell for each step of the 39-degree staircase, as the lettering is):
    each window three cells wide with glass from y0 to the spring and a one-cell crown above it; a light
    sill under each; a light arch head over the shoulders and the crown with a keystone at the top; a
    pier between the two. The glass is set back by the painter. None for plain wall; a bay too narrow
    for a pair (the ones flanking the portal) stays plain wall."""
    if half < 3.8:
        return None
    off = 3 if half >= 5 else 2
    kc = round(K0 + c * KU + REGIONS[name][2] * KV)
    for side in (-1, 1):
        dk = kxz - (kc + side * off)
        a = abs(dk)
        if a <= 1 and y0 <= y <= spring or a == 0 and y == spring + 1:
            return "glass"
        if y == y0 - 1 and a <= 2:
            return "wsill"
        if y == spring + 1 and a == 1:
            return "arch_head"
        if y == spring + 2 and a <= 1:
            return "keystone" if a == 0 else "arch_head"
    return None


def attic_pair(name: str, y: int, kxz: int, c: float, half: float):
    """DrDonut round 6: the wing's small attic windows read as a dotted strip. Each bay's two windows
    now stand straight over the pair below (same k offsets), sit on the string course (glass from the
    course up), and share one flat lintel, so the two read as one pair."""
    if half < 3.8:
        return None
    off = 3 if half >= 5 else 2
    kc = round(K0 + c * KU + REGIONS[name][2] * KV)
    dk = kxz - kc
    if 127 <= y <= 130 and any(abs(dk - sd * off) <= 1 for sd in (-1, 1)):
        return "glass"
    if y == 131 and abs(dk) <= off + 2:
        return "lintel"
    return None


# The entrance pavilion's upper storey (DrDonut round 5: the inscription and the small paired windows
# read as a checkerboard): three round-arched openings, evenly spaced over the three middle bays
# (u 90, 107.5, 125: 17.5 apart), the centre one wider over the portal. (u centre, half width in cells)
UPPER = [(90.0, 2), (AXIS, 3), (125.0, 2)]
UPPER_SILL, UPPER_SPRING = 128, 140
HEAD = {2: [1, 0], 3: [2, 1]}          # half widths of the rows above the spring: a round head


def upper_arch(kxz: int, y: int):
    """'glass', 'arch_head' (the light surround: jambs and head), 'keystone', 'wsill' or None, in k
    (x - z) cells along the town face as paired() draws them, so the arches stay crisp on the 39-degree
    staircase."""
    for c, hw in UPPER:
        kc = round(K0 + c * KU + TP[2] * KV)
        a = abs(kxz - kc)
        if a > hw + 1:
            continue
        if y == UPPER_SILL:
            return "wsill"
        if UPPER_SILL < y <= UPPER_SPRING:
            return "glass" if a <= hw else "arch_head"
        rows = HEAD[hw]
        i = y - UPPER_SPRING - 1
        if 0 <= i < len(rows):
            if a <= rows[i]:
                return "glass"
            if a <= (rows[i - 1] if i else hw) + 1 or a <= rows[i] + 1:
                return "arch_head"
            return None
        if i == len(rows):
            return "keystone" if a == 0 else ("arch_head" if a <= rows[-1] + 1 else None)
    return None


def fluted(s: float) -> str:
    """Town-front shafts in warm sandstone, fluted: grooves of cut sandstone between sandstone ribs."""
    return "cut_sandstone" if int(math.floor(s * 2)) % 2 else "sandstone"


# The inscription on the entrance front, in a 3x5 block font: "MUSÉE" on the attic over
# "OCÉANOGRAPHIQUE" along the frieze (accents left off: they would be one block over a 5-block letter).
FONT = {
    "M": ["X.X", "XXX", "XXX", "X.X", "X.X"], "U": ["X.X", "X.X", "X.X", "X.X", "XXX"],
    "S": ["XXX", "X..", "XXX", "..X", "XXX"], "E": ["XXX", "X..", "XX.", "X..", "XXX"],
    "O": ["XXX", "X.X", "X.X", "X.X", "XXX"], "C": ["XXX", "X..", "X..", "X..", "XXX"],
    "A": [".X.", "X.X", "XXX", "X.X", "X.X"], "N": ["XX.", "X.X", "X.X", "X.X", "X.X"],
    "G": ["XXX", "X..", "X.X", "X.X", "XXX"], "R": ["XX.", "X.X", "XX.", "X.X", "X.X"],
    "P": ["XXX", "X.X", "XXX", "X..", "X.."], "H": ["X.X", "X.X", "XXX", "X.X", "X.X"],
    "I": ["XXX", ".X.", ".X.", ".X.", "XXX"], "Q": ["XXX", "X.X", "X.X", "XXX", "..X"],
}
INSCRIPTION = [("MUSEE", 130), ("OCEANOGRAPHIQUE", 121)]   # (words, bottom y)
PITCH = 4                                                   # a letter and its gap, in cells along the face
KC = round(O[0] + AXIS * U[0] + TP[2] * V[0]) - round(O[1] + AXIS * U[1] + TP[2] * V[1])   # x - z at the axis


LETTERING = False   # DrDonut round 5: at half-metre blocks on the 39-degree face it read as noise


def lettering(k: int, y: int):
    """'letter', 'field' (the plain panel round the words) or None, on the town front at (k, y), k being
    x - z from the axis: every cell along the 39-degree face adds one to x - z, so one letter pixel is
    one cell and the letters stay square. The viewer faces south-east, their left is the high-k end."""
    if not LETTERING:
        return None
    for words, y0 in INSCRIPTION:
        if not (y0 - 1 <= y <= y0 + 5):
            continue
        width = len(words) * PITCH - (PITCH - 3)
        kk = width // 2 - k
        if not (-2 <= kk <= width + 1):
            continue
        if y in (y0 - 1, y0 + 5) or kk < 0 or kk >= width:
            return "field"
        i = kk // PITCH
        col = kk - i * PITCH
        if i >= len(words) or col > 2:
            return "field"
        row = FONT.get(words[i], ["..."] * 5)[4 - (y - y0)]
        return "letter" if row[col] == "X" else "field"
    return None


# ---------------------------------------------------------------- painting

def wall_value(name, side, s, y, ground, x, z) -> float:
    """Darkness causes on a face, as a value 0 (dark) to 1 (light)."""
    sea = side == "sea" or side.startswith("end")
    val = 0.62
    # light from the south: the sea face is sunlit, the town face in its own shade
    if side == "town":
        val -= 0.08
    # grime and salt at the foot
    foot = y - max(ground, SEA_Y)
    if foot < 8:
        val -= 0.28 * (1 - foot / 8)
    # drip streaks under ledges, ragged per column
    for ly in (PLATEAU - 2, 126, REGIONS[name][4] - 2, 94, 128):
        dy = ly - y
        if 0 < dy:
            ln = 2 + int(h3(int(s * 2), ly, 7) * 7)
            if dy <= ln:
                val -= 0.22 * (1 - dy / (ln + 1))
    # sea-wind streaks running down the face
    if sea:
        val += (noise(s, y, 11, 3.5, 40) - 0.5) * 0.35
    # blobs of age
    val += (noise(s + x * 0.01, y, 23, 7) - 0.5) * 0.22
    if side == "town" or name == "tp":
        val = 0.68 + (val - 0.62) * 0.5           # seen from the avenue, close: narrow the spread
    return val


def paint(el: str, name, side, s, y, ground, x, z, layer: str) -> str | None:
    """Block for a facade element at a layer ('skin', 'inner', 'proj'); None for air."""
    v = wall_value(name, side, s, y, ground, x, z)
    damp = (y - max(ground, SEA_Y)) < 4 and side != "town"
    if layer == "proj":
        if el in ("column", "base", "capital"):
            if side == "town" and name == "main":
                return None                       # the wings' pilasters lie flat in the wall plane
            if el == "column" and (side == "town" or name == "tp"):
                return "cut_sandstone"
            if el == "column":
                return pick(COLUMN, v + 0.15)
            if el == "capital":
                return "chiseled_sandstone" if side == "town" else "chiseled_quartz_block"
            return "smooth_sandstone"
        if el == "pier":
            return pick(RUSTIC, v - 0.05)
        if el in ("ledge", "sill", "cornice"):
            return "smooth_sandstone_slab[type=top]" if el != "ledge" else "smooth_sandstone_slab[type=bottom]"
        if el == "pediment":
            return "smooth_sandstone_slab[type=bottom]"
        if el == "wsill":
            return "smooth_quartz_slab[type=top]"
        if el == "cartouche":
            return "chiseled_quartz_block"
        return None
    if el == "parapet":
        return None
    if el in ("letter", "field"):            # the letters themselves are cut by inscribe()
        return LIGHT if layer == "skin" else "smooth_sandstone"
    if el in ("glass", "glass_small", "door"):
        if layer == "skin":
            return None
        if el == "door":
            return "dark_oak_planks" if y <= PLATEAU + 8 else GLASS_DEEP
        return GLASS_DEEP if el == "glass_small" else GLASS
    if el == "mullion":
        return "smooth_sandstone" if layer == "skin" else GLASS
    if layer == "inner" and (el == "rustic" or not (side == "town" or name == "tp")):   # the town front's staircase shows its inner cells
        return pick(ASHLAR, v - 0.15) if el != "rustic" else pick(RUSTIC, v - 0.1)
    if el in ("wsill", "arch_head"):
        return LIGHT
    if el == "keystone":
        return "chiseled_quartz_block"
    if el in ("rustic", "pier"):
        # courses every 3 with offset runs; joints one step darker; one repaired patch
        course = (y - SEA_Y) // 3
        run = int((s + (course % 2) * 1.5) // 2.5)
        vv = v + 0.14 - (0.12 if (y - SEA_Y) % 3 == 0 else 0) + (h3(run, course, 3) - 0.5) * 0.3
        if noise(s, y, 41, 9, 7) > 0.78 and name == "main":
            return REPAIR[int(h3(run, course, 5) * 3)]
        b = pick(RUSTIC, vv)
        return DAMP.get(b, b) if damp and h3(int(s), y, 9) < 0.6 else b
    if el == "lintel":
        return "cut_sandstone"
    if (side == "town" or name == "tp") and el in ("column", "base", "frieze_block", "pilaster",
                                                   "architrave"):
        return "cut_sandstone"                    # no quartz on the town orders: no pale patches
    if el in ("column", "base", "capital", "frieze_block", "pilaster", "quoin", "arch_ring", "architrave"):
        if el == "quoin":
            return pick(ASHLAR, v + (0.15 if (y // 2) % 2 else -0.05))
        if el == "capital":
            return "chiseled_sandstone" if side == "town" else "chiseled_quartz_block"
        if el == "column" and side == "town":
            return fluted(s)
        if el == "capital" and side == "town":
            return "chiseled_sandstone"
        if el == "column":
            return pick(COLUMN, v - 0.1)              # the shaft's flank, in the wall plane
        return pick(COLUMN, v + 0.1)
    if el == "shadow" and not (side == "town" or name == "tp"):
        return pick(ASHLAR, v - 0.4)
    if el in ("ledge", "band", "cornice", "sill", "pediment"):
        return "smooth_sandstone"
    if side == "town" or name == "tp":
        # DrDonut round 5: the town front is one calm plane of smooth sandstone, read from the avenue
        # and across the harbour alike; the relief is left to the orders, courses, cornice and surrounds
        if el == "shadow":
            return "cut_sandstone"
        return "smooth_sandstone"
    if el in ("frieze", "cartouche"):
        return pick(ASHLAR, v + 0.18)
    return pick(ASHLAR, v)


# ---------------------------------------------------------------- the build

def build(scan: Scan, before: dict):
    """(x, y, z) -> (block, pass, massing block or None)."""
    cells: dict = {}

    def put(x, y, z, b, p, mass=None):
        if XMIN <= x <= XMAX and ZMIN <= z <= ZMAX and YMIN <= y <= YMAX:
            if before.get((x, y, z)) == "water":
                return
            cells[(x, y, z)] = (b, p, mass)

    building_cols = set()
    for x in range(XMIN, XMAX + 1):
        for z in range(ZMIN, ZMAX + 1):
            u, v = uv(x, z)
            if not (-2 <= u <= 216 and -50 <= v <= 31):
                continue
            if max(min(u - r[0], r[1] - u, r[3] - v, v - r[2]) for r in REGIONS.values()) < PROJ - 0.2:
                continue
            ground = scan.g(x, z)
            top = top_at(u, v)
            inside_any = top is not None
            if inside_any:
                building_cols.add((x, z))
            lo = max(ground - 1, SEA_Y + 1)
            for y in range(lo, 162):
                dd = depth(u, v, y)
                if dd is None:
                    continue
                d, name, side = dd
                s = v if side.startswith("end") else u
                facepass = 4 if (side == "town" or name == "tp") else (3 if (name == "attic" and y > 140) else 2)
                if d >= INNER:
                    t = top
                    if t is None or y >= t:
                        continue                       # roof deck: pass 3
                    if y in (PLATEAU + 1, 122):
                        put(x, y, z, "spruce_planks", 1, "spruce_planks")
                    elif y == t - 1:
                        put(x, y, z, "smooth_stone", 1, "smooth_stone")
                    else:
                        put(x, y, z, "air", 1, "air")
                    continue
                if d >= 0:
                    el = element(name, side, s, y, ground, x - z)
                    lay = "skin" if d < SKIN else "inner"
                    if el == "parapet":
                        continue
                    b = paint(el, name, side, s, y, ground, x, z, lay) or "air"
                    put(x, y, z, b, facepass, "smooth_sandstone" if b != "air" else "air")
                    continue
                if d >= PROJ and (not inside_any or y > top):
                    el = element(name, side, s, y, ground, x - z)
                    b = paint(el, name, side, s, y, ground, x, z, "proj")
                    if b and y >= ground:
                        put(x, y, z, b, facepass, None)
    # roof decks, parapets and balustrades
    for x in range(XMIN, XMAX + 1):
        for z in range(ZMIN, ZMAX + 1):
            u, v = uv(x, z)
            t = top_at(u, v)
            if t is None:
                continue
            dd = depth(u, v, t)
            d, name, side = dd
            edge = d < SKIN
            if not edge:
                # one even deck, with a gutter course just inside the parapet
                put(x, t, z, ROOF_GUTTER if d < SKIN + 1.0 else ROOF_DECK, 3, "smooth_stone")
                continue
            # parapet wall course on the deck edge, balustrade above
            s = v if side.startswith("end") else u
            near = min(abs(s - b) for b in bays(name, side))
            put(x, t, z, "smooth_sandstone", 3, "smooth_sandstone")
            if name in ("cpl", "cpr"):
                put(x, t + 1, z, "cut_sandstone", 3)
                put(x, t + 2, z, "smooth_sandstone_slab[type=bottom]" if near > 1.2 else "chiseled_sandstone", 3)
                if near <= 1.2:
                    put(x, t + 3, z, "smooth_sandstone_slab[type=bottom]", 3)
            elif near < 1.0:
                put(x, t + 1, z, "chiseled_sandstone", 3)
                put(x, t + 2, z, "smooth_sandstone_slab[type=bottom]", 3)
            else:
                put(x, t + 1, z, "sandstone_wall", 3)
                put(x, t + 2, z, "smooth_sandstone_slab[type=bottom]", 3)
    return cells, building_cols


def roofs(cells, put):
    """The town pavilion's hipped terracotta roof over its front range, and the cupola."""
    u0, u1, v0, v1, top = TP
    fr = (u0 + 3, u1 - 3, v0 + 2, v0 + 11)                 # front range: the roof behind the pediment
    for x in range(XMIN, XMAX + 1):
        for z in range(ZMIN, ZMAX + 1):
            u, v = uv(x, z)
            # hipped roof
            if fr[0] <= u <= fr[1] and fr[2] <= v <= fr[3]:
                e = min(u - fr[0], fr[1] - u, v - fr[2], fr[3] - v)
                h = top + 1 + int(e * 0.9)
                streak = noise(u, h, 61, 2.0, 30)
                val = 0.35 + (streak - 0.5) * 0.6 + (0.25 if e < 1 else 0)
                b = pick(TILE, val)
                if e < 1:
                    b = "brown_terracotta"
                for y in range(top + 1, h + 1):
                    put(x, y, z, b if y == h else "terracotta", 3)
                if h - top >= 4 and noise(u, v, 67, 3) > 0.82:
                    put(x, h, z, "moss_block", 3)
            # cupola: drum, ribbed dome, lantern
            du, dv = u - DOME[0], v - DOME[1]
            r = math.hypot(du, dv)
            R = DOME[2]
            if r <= R + 0.5:
                ang = math.degrees(math.atan2(dv, du)) % 360
                rib = min(ang % 30, 30 - ang % 30) < 3.2
                for y in range(top, DRUM_TOP + 1):              # drum
                    if r > R - 1.3:
                        win = (not rib) and (155 <= y <= 158 or 161 <= y <= 164) and min(ang % 30, 30 - ang % 30) > 7
                        put(x, y, z, GLASS if win else ("chiseled_quartz_block" if y == DRUM_TOP else
                                                      ("smooth_sandstone" if rib else "cut_sandstone")), 3)
                    elif y < DRUM_TOP:
                        put(x, y, z, "air", 3)
                hd = math.sqrt(max(0.0, (R + 0.3) ** 2 - r * r)) * 1.12
                ytop = DOME_BASE + int(hd)
                for y in range(DOME_BASE + 1, ytop + 1):
                    if y >= ytop - 1.5 or r > R - 1.3:
                        val = 0.45 + (y - DOME_BASE) / 18 + (noise(ang, y, 71, 20, 6) - 0.5) * 0.3
                        b = "smooth_sandstone" if rib else pick(TILE, val)
                        put(x, y, z, b, 3)
                    else:
                        put(x, y, z, "air", 3)              # inside the dome (an earlier, lower one)
                if r < 1.6:                                     # lantern
                    for y in range(ytop + 1, ytop + 5):
                        put(x, y, z, "chiseled_quartz_block" if y in (ytop + 1, ytop + 4) else
                            (LIGHT if r > 0.9 else GLASS), 3)
                    if r < 0.8:
                        put(x, ytop + 5, z, "smooth_sandstone_slab[type=bottom]", 3)


def pediment(put):
    """The town front's pediment over the entrance: a triangle of cut stone with a moulded rake."""
    u0, u1, v0, v1, top = TP
    for x in range(XMIN, XMAX + 1):
        for z in range(ZMIN, ZMAX + 1):
            u, v = uv(x, z)
            if not (v0 - 0.6 <= v <= v0 + 1.6):
                continue
            a = abs(u - AXIS)
            if a > 16:
                continue
            h = top + int((16 - a) * 0.5)
            for y in range(top + 1, h + 1):
                b = "smooth_sandstone" if y >= h - 0 else ("cut_sandstone" if a > 2 or y < top + 3 else
                                                         "chiseled_quartz_block")
                put(x, y, z, b, 4)


def cliff(before, building_cols, scan, put):
    """Paint the bare rock in the box (stone that sees air) in the Rock's limestone; build angular
    buttress pieces at the sea face's foot so the rock carries the building."""
    def air(p):
        return before.get(p) in (None, "air")
    for (x, y, z), b in list(before.items()):
        if b != "stone" or (x, z) in building_cols or y > 88:
            continue
        u, v = uv(x, z)
        if not (v > 12 or ((u < 8 or u > 207) and v > -20)):
            continue
        if not (air((x, y + 1, z)) or air((x + 1, y, z)) or air((x - 1, y, z)) or air((x, y, z + 1))
                or air((x, y, z - 1))):
            continue
        hn = (y - SEA_Y) / 105
        sky = 1 if air((x, y + 1, z)) else 0
        conc = sum(0 if air(q) else 1 for q in ((x + 1, y + 1, z), (x - 1, y + 1, z), (x, y + 1, z + 1),
                                                (x, y + 1, z - 1)))
        val = 0.4 + 0.3 * hn + 0.12 * sky - 0.1 * conc - (0.15 if y < SEA_Y + 6 else 0) + (noise(x + z * 0.5, y, 81, 5, 24) - 0.5) * 0.5
        strata = noise(u, y, 83, 30, 3)
        if strata > 0.74:
            blk = ROCK_BLOB[int(h3(x, y, z, 2) * 2)]
        elif conc >= 3 and h3(x, y, z, 4) < 0.5:
            blk = CRACK[int(h3(x, y, z, 6) * 2)]
        else:
            blk = ROCK[max(0, min(len(ROCK) - 1, int((1 - val) * len(ROCK))))]
        if y < 0 and blk in ("calcite", "diorite"):
            blk = "andesite"
        put(x, y, z, blk, 2)
    # buttress pieces: angular rock stamped along the sea face foot
    for x in range(XMIN, XMAX + 1):
        for z in range(ZMIN, ZMAX + 1):
            if (x, z) in building_cols:
                continue
            u, v = uv(x, z)
            if not (12 <= u <= 203 and 24 <= v <= 34):
                continue
            g = scan.g(x, z)
            if g > 80 or g < SEA_Y + 3:
                continue
            # one angular piece every 7 blocks along the face: a sloping shoulder, stepped in 2s
            piece = h3(int(u // 7), 0, 0, 91)
            reach = 2 + piece * 5
            dv = v - 26
            hgt = 2 * int(((reach - dv) * 1.1 + noise(u, v, 93, 6) * 2) / 2)
            hgt = min(hgt, 10)
            for y in range(g + max(0, hgt) + 1, min(g + 22, 87)):
                if before.get((x, y, z), "air") == "air":
                    put(x, y, z, "air", 2)              # what an earlier, taller version left
            for y in range(g + 1, g + max(0, hgt) + 1):
                if y > 86:
                    break
                val = 0.4 + (y - g) / 20 + (noise(u, y, 95, 4, 10) - 0.5) * 0.4
                put(x, y, z, ROCK[max(0, min(6, int((1 - val) * 7)))], 2)


def forecourt(scan, before, put):
    """Avenue Saint-Martin side: the paved forecourt before the portal, steps, lamps and beds."""
    for x in range(XMIN, XMAX + 1):
        for z in range(ZMIN, ZMAX + 1):
            u, v = uv(x, z)
            if not (84 <= u <= 131 and -57 <= v <= -45.5):
                continue
            g = scan.g(x, z)
            if abs(g - PLATEAU) > 3:
                continue
            a = abs(u - AXIS)
            border = a > 22 or v < -56
            if border:
                b = "stone_bricks"
            elif a < 4.5:
                b = "polished_andesite" if int(v) % 2 else "smooth_stone"       # the carpet of the axis
            else:
                b = "smooth_stone" if (int(u) // 3 + int(v) // 3) % 2 else "polished_diorite"
                if noise(u, v, 101, 4) < 0.2:
                    b = "andesite"
            for y in range(g + 1, FC + 2):
                put(x, y, z, "air", 4)
            put(x, FC, z, b, 4)
            # a step up to the portal
            if a < 6 and v > -47.5:
                put(x, FC + 1, z, "smooth_sandstone_slab[type=bottom]", 4)
            # beds either side of the axis, with clipped box and flowers
            if 9 <= a <= 19 and -54 <= v <= -48:
                edge = a < 9.8 or a > 18.2 or v < -53.2 or v > -48.8
                put(x, FC, z, "grass_block" if not edge else "polished_andesite", 4)
                if not edge:
                    f = noise(u, v, 103, 2.5)
                    plant = ("azalea_leaves[persistent=true]" if f < 0.3 else
                             "red_tulip" if f < 0.55 else "white_tulip" if f < 0.75 else "short_grass")
                    put(x, FC + 1, z, plant, 4)
            # lamps at the corners of the beds
            for lu in (AXIS - 8, AXIS + 8):
                for lv in (-49, -54):
                    if abs(u - lu) < 0.5 and abs(v - lv) < 0.5:
                        for y in range(FC + 1, FC + 5):
                            put(x, y, z, "polished_blackstone_wall", 4)
                        put(x, FC + 5, z, "lantern", 4)


STAIRS = {"smooth_sandstone": "smooth_sandstone_stairs", "white_terracotta": "smooth_sandstone_stairs",
          "light_gray_terracotta": "smooth_sandstone_stairs", "mushroom_stem": "smooth_sandstone_stairs",
          "cut_sandstone": "smooth_sandstone_stairs",
          "sandstone": "sandstone_stairs", "chiseled_sandstone": "smooth_sandstone_stairs",
          "calcite": "smooth_quartz_stairs", "smooth_quartz": "smooth_quartz_stairs",
          "quartz_pillar[axis=y]": "smooth_quartz_stairs", "chiseled_quartz_block": "smooth_quartz_stairs",
          "stone_bricks": "stone_brick_stairs", "mossy_stone_bricks": "mossy_stone_brick_stairs",
          "cracked_stone_bricks": "stone_brick_stairs", "tuff": "tuff_stairs", "andesite": "andesite_stairs",
          "polished_andesite": "polished_andesite_stairs", "diorite": "diorite_stairs",
          "polished_deepslate": "polished_deepslate_stairs"}
SAME = ("_slab", "_wall")          # balustrades and cornice slabs fill their notch with the same block


def smooth_edges(cells: dict, before: dict) -> int:
    """The walls run at 39 degrees to the grid, so every face is a staircase of notches. Fill each
    outside notch (an empty cell with building on both its x and z sides) with a stair whose back is
    against the wall, or with the same slab or wall for cornices and balustrades."""
    def solid(p):
        c = cells.get(p)
        return c[0] if c and c[1] in (2, 3, 4) and c[0] != "air" else None
    added = {}
    for (x, y, z), (b, p, m) in cells.items():
        if p not in (2, 3, 4) or b == "air":
            continue
        for dx in (-1, 1):
            for dz in (-1, 1):
                n = (x + dx, y, z + dz)
                if n in added or (n in cells and cells[n][0] != "air") or before.get(n, "air") != "air":
                    continue
                bx, bz = solid((x + dx, y, z)), solid((x, y, z + dz))
                if not bx or not bz or bx != b and bz != b:
                    continue
                u, v = uv(n[0], n[2])
                dd = depth(u, v, y)
                if dd is None or not (-1.6 <= dd[0] < 0):
                    continue
                if dd[1] == "tp" and dd[2] == "town" and lettering(n[0] - n[2] - KC, y):
                    added[n] = ("air", p, None)             # keep the inscription crisp
                    continue
                if b.endswith(SAME) or "_slab[" in b:
                    if bx == bz == b:
                        added[n] = (b, p, None)
                    continue
                if dd[2] == "town" or dd[1] == "tp":
                    continue                                # the town front stays one flat plane
                st = STAIRS.get(bx)
                if st and STAIRS.get(bz):
                    facing = "west" if dx == 1 else "east"     # the notch's x neighbour is x - dx
                    added[n] = (f"{st}[facing={facing},half=bottom]", p, None)
    cells.update(added)
    return len(added)


def inscribe(cells: dict) -> None:
    """Cut the inscription into the frontmost cell of each step of the town front (one cell for each
    x - z), so a letter pixel is one square cell and the cells behind it stay plain field."""
    if not LETTERING:
        return
    front = {}
    for (x, y, z), (b, p, m) in cells.items():
        if b == "air" or not (INSCRIPTION[1][1] - 1 <= y <= INSCRIPTION[0][1] + 5):
            continue
        u, v = uv(x, z)
        dd = depth(u, v, y)
        if dd is None or dd[1] != "tp" or dd[2] != "town" or not (0 <= dd[0] < INNER):
            continue
        k = x - z
        if lettering(k - KC, y) and ((k, y) not in front or dd[0] < front[(k, y)][0]):
            front[(k, y)] = (dd[0], (x, y, z))
    for (k, y), (_, cell) in front.items():
        if lettering(k - KC, y) == "letter":
            b, p, m = cells[cell]
            cells[cell] = ("polished_deepslate", p, m)


# ---------------------------------------------------------------- grids

def write_grid(name: str, cells: dict, title: str) -> tuple[Path, int]:
    W, H, D = XMAX - XMIN + 1, YMAX - YMIN + 1, ZMAX - ZMIN + 1
    kinds = sorted(set(cells.values()))
    chars = list("abcefhijklmnopqrtuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789*+=-_/|<>^%&@$?;,'`()[]{}")
    pal, rev = {}, {}
    for k in kinds:
        ch = "." if k == "air" else chars.pop(0)
        pal[ch], rev[k] = k, ch
    by_y: dict = {}
    for (x, y, z), b in cells.items():
        by_y.setdefault(y, {}).setdefault(z, {})[XMAX - x] = rev[b]
    layers = []
    for l in range(H):
        rows = []
        ly = by_y.get(YMIN + l, {})
        if ly:
            for f in range(max(ly) - ZMIN + 1):
                rr = ly.get(ZMIN + f)
                if not rr:
                    rows.append("")
                    continue
                row = [" "] * (max(rr) + 1)
                for i, ch in rr.items():
                    row[i] = ch
                rows.append("".join(row))
        layers.append(rows)
    while layers and not layers[-1]:
        layers.pop()
    p = OUT / f"{name}.grid.json"
    p.write_text(json.dumps({"name": title, "size": [W, H, D], "palette": pal, "layers": layers},
                            separators=(",", ":")))
    return p, len(cells)


def audit(final: dict):
    """3x3 check: uniform 3x3 windows on the faces seen from the sea (south) and from the east."""
    out = {}
    for view, key in (("south", lambda x, y, z: (x, y, z)), ("east", lambda x, y, z: (z, y, x))):
        front = {}
        for (x, y, z), b in final.items():
            if b == "air":
                continue
            a, yy, depthk = key(x, y, z)
            if (a, yy) not in front or depthk > front[(a, yy)][0]:
                front[(a, yy)] = (depthk, b)
        n = 0
        for (a, yy), (_, b) in front.items():
            if all(front.get((a + i, yy + j), (0, None))[1] == b for i in range(3) for j in range(3)):
                if not b.startswith(("gray_stained", "black_stained")):
                    n += 1
        out[view] = n
    return out


def main():
    scan = Scan()
    before = load_before()
    cells, building_cols = build(scan, before)

    def put(x, y, z, b, p, mass=None):
        if XMIN <= x <= XMAX and ZMIN <= z <= ZMAX and YMIN <= y <= YMAX and before.get((x, y, z)) != "water":
            cells[(x, y, z)] = (b, p, mass)

    roofs(cells, put)
    pediment(put)
    cliff(before, building_cols, scan, put)
    forecourt(scan, before, put)
    print("edge stairs and fills:", smooth_edges(cells, before))
    inscribe(cells)

    # the old shell: anything built (not rock, earth or trees) above the ground in the museum's area
    clear = {}
    for (x, y, z), b in before.items():
        if b in TERRAIN or b.endswith(TREE) or (x, y, z) in cells:
            continue
        u, v = uv(x, z)
        if -4 <= u <= 214 and -50 <= v <= 32 and y > scan.g(x, z) - 1:
            clear[(x, y, z)] = "air"

    passes = {1: "massing", 2: "sea_facade", 3: "roofs", 4: "town_front"}
    grids = {p: {} for p in passes}
    grids[1].update(clear)
    for k, (b, p, mass) in cells.items():
        if p == 1:
            grids[1][k] = b
        else:
            if mass is not None:
                grids[1][k] = mass
            grids[p][k] = b
    for p, name in passes.items():
        # skip cells that already hold the block
        g = {k: b for k, b in grids[p].items() if before.get(k, "air") != b or p > 1}
        path, n = write_grid(f"oceanographic_{p}_{name}", g, f"Oceanographic Museum: {name.replace('_', ' ')}")
        print(f"{path.relative_to(APP.parent)}: {n} cells")
    final = dict(clear)
    final.update({k: b for k, (b, p, m) in cells.items()})
    write_grid("oceanographic_all", final, "Oceanographic Museum")
    print("3x3 audit (uniform 3x3 of one block, seen from south / east):", audit(final))


if __name__ == "__main__":
    main()
