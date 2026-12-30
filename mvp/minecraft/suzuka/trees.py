"""Suzuka's trees in early April: mixed evergreen woods with cedar and bamboo, bare and budding keyaki, hedges, and the cherries
in full bloom. Run after land.py. Saves the layer `trees`.

A species is a set of designed trees (SHAPES: every trunk lean, limb and cloud of leaves is written down), each in several sizes,
turned and mirrored when planted. In the woods the hidden inside of the canopy is left out: skin, limbs and trunks stay.
"""
import json, os, sys
import numpy as np
from scipy import ndimage as nd
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from kit import CLS, DATA, OWN, SURROUND, Layer, Site, features
from land import ZONES as Z_, big, others

# ---- the designs. Lengths are shares of the tree's height; angles in degrees; a pad is (x, y, z, half width, half height), centre of a cloud of leaves
# limb: (from height on the trunk, direction, reach, height of its tip, pad half width, pad half height)
CHERRY = [  # Somei-yoshino: splits low, long limbs lifting outward, a wide flat-topped crown in layers with sky between them
    dict(lean=(.05, .02), fork=.22, limbs=[(.20, 15, .62, .74, .36, .13), (.24, 95, .55, .80, .33, .12), (.20, 170, .66, .68, .35, .12), (.26, 240, .52, .84, .32, .12), (.22, 310, .60, .72, .34, .13)], pads=[(0, .90, 0, .40, .11), (.30, .52, -.22, .20, .08)]),
    dict(lean=(-.10, .04), fork=.18, limbs=[(.18, 200, .75, .66, .36, .11), (.20, 140, .55, .78, .34, .12), (.22, 60, .50, .86, .36, .12), (.18, 330, .58, .76, .33, .12)], pads=[(-.12, .91, .02, .38, .10), (-.52, .46, -.20, .20, .07)]),
    dict(lean=(.02, -.10), fork=.28, limbs=[(.26, 270, .70, .72, .38, .12), (.24, 330, .60, .82, .32, .12), (.28, 30, .56, .70, .32, .11), (.22, 120, .50, .84, .36, .12), (.25, 210, .62, .60, .30, .10)], pads=[(.02, .92, -.12, .36, .09)]),
    dict(lean=(.12, .08), fork=.20, limbs=[(.18, 45, .80, .62, .35, .11), (.22, 0, .62, .80, .36, .12), (.20, 100, .60, .78, .34, .12), (.22, 190, .42, .88, .36, .11), (.18, 260, .54, .64, .30, .11)], pads=[(.20, .93, .10, .38, .09), (.55, .42, .48, .18, .07)]),
    dict(lean=(0, .06), fork=.16, limbs=[(.16, 80, .60, .84, .40, .12), (.16, 180, .58, .76, .36, .12), (.18, 250, .66, .66, .34, .11), (.16, 340, .68, .74, .38, .12)], pads=[(0, .92, .10, .42, .10), (.10, .60, -.46, .22, .08)]),
    dict(lean=(-.06, -.08), fork=.24, limbs=[(.22, 225, .72, .58, .32, .10), (.24, 160, .56, .80, .38, .12), (.26, 90, .48, .72, .30, .11), (.22, 20, .62, .82, .36, .12), (.24, 290, .60, .76, .34, .12)], pads=[(-.08, .91, -.06, .40, .10)]),
]
BROAD = [   # kusunoki and shii: a stout trunk, billows of different sizes, heavier on one side
    dict(lean=(.05, .0), limbs=[(.30, 20, .34, .62, .24, .18), (.36, 110, .32, .70, .24, .18), (.32, 200, .36, .56, .22, .16), (.40, 290, .30, .74, .24, .17)], pads=[(.02, .84, 0, .27, .16), (.16, .50, .22, .16, .11)]),
    dict(lean=(-.10, .05), limbs=[(.26, 170, .42, .54, .25, .17), (.34, 60, .28, .72, .25, .18), (.38, 300, .30, .64, .22, .17)], pads=[(-.10, .82, .04, .30, .18), (-.30, .40, -.08, .16, .10)]),
    dict(lean=(.0, -.08), limbs=[(.28, 260, .40, .60, .24, .18), (.32, 0, .30, .66, .23, .17), (.38, 90, .28, .58, .20, .15), (.42, 180, .28, .76, .23, .16)], pads=[(0, .86, -.10, .24, .14)]),
    dict(lean=(.09, .09), limbs=[(.24, 45, .40, .50, .22, .16), (.30, 130, .32, .66, .24, .17), (.34, 230, .30, .70, .26, .18), (.40, 330, .32, .62, .21, .15)], pads=[(.08, .84, .08, .25, .15), (-.05, .44, -.26, .14, .10)]),
    dict(lean=(-.04, -.03), limbs=[(.34, 80, .34, .60, .22, .16), (.30, 190, .30, .74, .25, .19), (.28, 320, .38, .56, .23, .16)], pads=[(-.04, .80, 0, .32, .20)]),
]
KEYAKI = [  # a vase: limbs rise steeply from one point and spread at the top
    dict(lean=(.02, 0), limbs=[(.30, 10, .30, .86, .20, .12), (.30, 80, .34, .78, .20, .12), (.32, 150, .28, .90, .20, .11), (.30, 220, .36, .74, .19, .11), (.33, 290, .30, .84, .21, .12)], pads=[(0, .93, 0, .20, .08)]),
    dict(lean=(-.06, .03), limbs=[(.26, 190, .40, .72, .19, .11), (.30, 120, .30, .86, .21, .12), (.32, 40, .28, .80, .19, .12), (.28, 320, .32, .88, .20, .11)], pads=[(-.06, .92, .04, .18, .08)]),
    dict(lean=(.05, -.05), limbs=[(.36, 300, .36, .80, .21, .12), (.32, 0, .30, .74, .18, .10), (.34, 60, .30, .88, .20, .12), (.36, 200, .26, .84, .19, .12)], pads=[(.05, .93, -.05, .19, .08)]),
    dict(lean=(.0, .07), limbs=[(.24, 90, .42, .70, .18, .10), (.28, 160, .30, .82, .20, .12), (.30, 240, .28, .90, .20, .11), (.28, 340, .34, .78, .20, .12), (.32, 30, .24, .92, .18, .09)], pads=[]),
    dict(lean=(-.03, -.04), limbs=[(.34, 250, .32, .84, .22, .12), (.30, 330, .34, .70, .18, .10), (.32, 100, .32, .82, .21, .12)], pads=[(-.02, .92, -.02, .22, .09)]),
]
PINE = [    # akamatsu: a bent red trunk, bare below, flat plates at different heights
    dict(lean=(.18, .05), limbs=[(.50, 200, .26, .56, .17, .06), (.62, 40, .28, .68, .19, .06), (.74, 290, .22, .80, .17, .06), (.80, 130, .20, .86, .16, .06)], pads=[(.18, .95, .05, .20, .07)]),
    dict(lean=(-.12, .14), limbs=[(.44, 20, .30, .52, .18, .06), (.58, 250, .28, .64, .18, .06), (.70, 120, .26, .74, .18, .06), (.82, 330, .18, .88, .15, .05)], pads=[(-.12, .95, .14, .19, .07)]),
    dict(lean=(.06, -.20), limbs=[(.56, 90, .30, .60, .18, .06), (.68, 280, .26, .72, .20, .06), (.78, 180, .22, .84, .16, .06)], pads=[(.06, .94, -.20, .22, .08)]),
    dict(lean=(-.22, -.04), limbs=[(.48, 330, .34, .54, .17, .05), (.60, 160, .22, .66, .18, .06), (.72, 60, .24, .76, .17, .06), (.80, 230, .20, .86, .17, .06)], pads=[(-.22, .95, -.04, .18, .06)]),
    dict(lean=(.04, .10), limbs=[(.40, 260, .26, .48, .14, .05), (.60, 10, .28, .66, .19, .06), (.74, 140, .26, .80, .19, .06)], pads=[(.04, .93, .10, .22, .08)]),
]
# cedar and cypress: (half width, height where leaves begin, how full below, layer height, lobes, lean, second top)
CONE = [(.15, .18, .75, 4.0, 5, (.02, 0), None), (.19, .10, .85, 5.0, 4, (0, .03), None), (.13, .30, .65, 3.5, 5, (-.03, .02), None), (.17, .22, .9, 4.5, 3, (.02, -.03), (.10, .82)), (.21, .06, .7, 5.5, 6, (-.02, -.02), None), (.12, .40, .8, 4.0, 4, (.05, .03), None)]
# bamboo: culms as (x, z, share of the height, bend x, bend z)
CULMS = [[(0, 0, 1, .16, .02), (3, 1, .88, .22, .10), (-2, 3, .94, -.10, .18), (1, -3, .80, .10, -.20), (-3, -1, .9, -.20, -.04)], [(0, 0, 1, -.15, .06), (2, 3, .85, .12, .16), (-3, 2, .92, -.22, .08), (3, -2, .9, .18, -.12)],
         [(0, 0, .95, .05, .18), (3, 3, 1, .16, .14), (-2, -3, .82, -.12, -.18), (-3, 1, .9, -.2, .05), (1, 4, .8, 0, .22), (4, -1, .86, .22, 0)], [(0, 0, 1, .1, -.16), (-3, 0, .9, -.18, -.08), (2, 2, .84, .2, .08)], [(0, 0, .9, 0, .15), (2, -3, 1, .12, -.18), (-2, -2, .86, -.16, -.12), (-3, 3, .95, -.12, .2)]]
BUSH = [[(0, .5, 0, .9, .6), (.8, .35, .3, .6, .45)], [(0, .55, 0, .8, .6), (-.7, .4, .6, .7, .45), (.7, .3, -.4, .5, .4)], [(0, .45, 0, 1.1, .55)], [(0, .6, 0, .7, .65), (.2, .35, .9, .7, .45)], [(0, .5, 0, .8, .55), (.9, .4, -.6, .6, .5), (-.8, .3, -.3, .5, .4)]]

# species: designs, heights in blocks, trunk block, thin branch, leaves dark / middle / light, share of the skin left open, trunk half width as a share of the height
SPECIES = dict(
    cherry=(CHERRY, (11, 14, 17), "cherry_wood", None, ("cherry_leaves",) * 3, .10, .040),
    young_cherry=(CHERRY, (8, 9, 11), "cherry_wood", None, ("cherry_leaves",) * 3, .10, .045),
    camphor=(BROAD, (17, 21, 26, 30), "oak_wood", None, ("dark_oak_leaves", "oak_leaves", "azalea_leaves"), .06, .050),
    small_oak=(BROAD, (10, 13, 16), "oak_wood", None, ("dark_oak_leaves", "oak_leaves", "mangrove_leaves"), .08, .045),
    budding=(KEYAKI, (13, 16, 20), "acacia_wood", None, ("birch_leaves", "birch_leaves", "azalea_leaves"), .28, .036),
    bare=(KEYAKI, (15, 20, 25), "acacia_wood", "dark_oak_fence", ("pale_oak_leaves",) * 3, .62, .034),
    pine=(PINE, (15, 20, 25), "spruce_wood", None, ("spruce_leaves", "spruce_leaves", "dark_oak_leaves"), .08, .034),
    cedar=(CONE, (18, 24, 30, 35), "spruce_wood", None, ("spruce_leaves", "spruce_leaves", "dark_oak_leaves"), .06, .030),
    cypress=(CONE, (16, 20, 25), "spruce_wood", None, ("spruce_leaves", "dark_oak_leaves", "oak_leaves"), .08, .030),
    bamboo=(CULMS, (16, 20, 24), "bamboo", None, ("jungle_leaves", "azalea_leaves", "birch_leaves"), .22, 0),
    shrub=(BUSH, (3, 4, 5), "oak_wood", None, ("dark_oak_leaves", "oak_leaves", "azalea_leaves"), .10, 0))
SUN = np.array([-.45, .75, -.48])                  # the morning side is lighter


def line(a, b):
    """Cells from a to b, each touching the next by a face."""
    a, b = np.asarray(a, float), np.asarray(b, float); n = int(np.abs(b - a).max() * 2) + 1; out = []; last = None
    for t in np.linspace(0, 1, n + 1):
        c = tuple(np.rint(a + (b - a) * t).astype(int))
        if last is not None and c != last:
            q = list(last)
            for ax in (1, 0, 2):
                while q[ax] != c[ax]: q[ax] += 1 if c[ax] > q[ax] else -1; out.append(tuple(q))
        elif last is None: out.append(c)
        last = c
    return out


def design(sp, k, H, seed):
    """One tree as arrays x, y, z (y 0 is the first block over the ground) and block names."""
    forms, _, wood, twig, leaf, gap, thick = SPECIES[sp]; f = forms[k]; r = np.random.default_rng(seed); W, V = {}, {}
    def cloud(cx, cy, cz, rx, ry, flat=.55):
        """Leaves: a rounded top, a flatter underside, a lumpy rim."""
        n, m = int(np.ceil(rx * 1.25)) + 1, int(np.ceil(ry)) + 1; ph = r.uniform(0, 6.28, 3)
        for dx in range(-n, n + 1):
            for dz in range(-n, n + 1):
                th = np.arctan2(dz, dx); rim = rx * (1 + .13 * np.sin(3 * th + ph[0]) + .09 * np.sin(5 * th + ph[1])); q = np.hypot(dx, dz) / rim
                if q > 1: continue
                hi, lo = ry * np.sqrt(1 - q * q) * (1 + .15 * np.sin(dx * .9 + ph[2]) * np.cos(dz * .8)), ry * flat * (1 - q ** 3)
                for dy in range(-int(round(lo)), int(round(hi)) + 1):
                    if q > .72 and r.random() < gap: continue
                    if gap > .4 and r.random() < gap: continue
                    V[int(round(cx)) + dx, int(round(cy)) + dy, int(round(cz)) + dz] = (dx / rx, dy / max(ry, 1), dz / rx)
    if forms is CONE:
        w, y0, full, lay, lobes, lean, twin = f; R = max(w * H, 2.5); ph = r.uniform(0, 6.28)
        tops = [(0, 0, H, 1)] + ([(twin[0] * H, 0, H * twin[1], .75)] if twin else [])
        for tx, tz, top, s in tops:
            for y in range(int(H * y0), int(top) + 1):
                t = (y - H * y0) / (top - H * y0); base = s * R * (1 - t) ** full * (.78 + .30 * (1 - (y / lay) % 1)) + .6; ox, oz = lean[0] * y + tx * min(1, 1.4 * y / H), lean[1] * y + tz; n = int(base * 1.3) + 1
                for dx in range(-n, n + 1):
                    for dz in range(-n, n + 1):
                        th = np.arctan2(dz, dx); q = np.hypot(dx, dz) / (base * (1 + .20 * np.sin(lobes * th + ph + y * .35)))
                        if q > 1 or (q > .7 and r.random() < gap * 2): continue
                        V[int(round(ox)) + dx, y, int(round(oz)) + dz] = (dx / R, .3 + (1 - q) * .3, dz / R)
        trunk = [(0, 0, 0), (lean[0] * H, H - 2, lean[1] * H)]
        for q in tops[1:]: W.update({c: wood for c in line((0, H * .3, 0), (q[0] + lean[0] * q[2], q[2] - 2, 0))})
        W.update({c: wood for c in line(*trunk)})
        if H >= 22: W.update({(c[0] + a, c[1], c[2] + b): wood for c in line(*trunk) if c[1] < H * .55 for a, b in ((1, 0), (0, 1), (1, 1))})
    elif forms is CULMS:
        for x, z, h, bx, bz in f:
            top = int(H * h); reach = .55 * top
            for c in line((x, 0, z), (x, int(top * .6), z)): W[c] = "bamboo"
            for c in line((x, int(top * .6), z), (x + bx * top * .8, top - 2, z + bz * top * .8)): W[c] = "V"          # the arching end is leaves
            for t, rx in ((.62, 2.2), (.78, 2.8), (.92, 2.3)): cloud(x + bx * top * .8 * max(0, (t - .6) / .4), top * t, z + bz * top * .8 * max(0, (t - .6) / .4), rx, 1.8, 1)
        V.update({c: (0, 0, 0) for c, b in W.items() if b == "V"}); W = {c: b for c, b in W.items() if b != "V"}
        W = {c: b for c, b in W.items() if c not in V or c[1] < H * .5}
    elif forms is BUSH:
        for x, y, z, rx, ry in f: cloud(x * H, max(y * H - 1, 0), z * H, rx * H, ry * H, 1)
        V = {c: v for c, v in V.items() if c[1] >= 0}; W[0, 0, 0] = wood
    else:
        lx, lz = f["lean"]; mid = (lx * H * .25 + r.uniform(-.4, .4), H * .5, lz * H * .25 + r.uniform(-.4, .4)); head = (lx * H, H * .88, lz * H); stem = line((0, 0, 0), mid) + line(mid, head)
        fork = f.get("fork"); at = lambda t: stem[min(int(np.searchsorted([c[1] for c in stem], t * H)), len(stem) - 1)]
        R = thick * H
        for c in stem:
            if fork and c[1] > fork * H * 1.9 and c[1] > H * .8: continue
            rad = R * (1 - .75 * c[1] / H) + (.6 if c[1] < 1 and R > .7 else 0); n = int(np.ceil(rad)); W[c] = wood
            for a in range(-n, n + 1):
                for b in range(-n, n + 1):
                    if np.hypot(a - .3, b - .3) <= rad: W[c[0] + a, c[1], c[2] + b] = wood
        for t, ang, reach, tip, pw, ph_ in f["limbs"]:
            a = np.radians(ang + r.uniform(-9, 9)); s = at(t); e = (s[0] * 0 + np.cos(a) * reach * H * .8 + lx * H * .5, tip * H, np.sin(a) * reach * H * .8 + lz * H * .5)
            knee = (s[0] + (e[0] - s[0]) * .55, s[1] + (e[1] - s[1]) * (.42 if fork else .6), s[2] + (e[2] - s[2]) * .55)
            path = line(s, knee) + line(knee, e)
            for i, c in enumerate(path): W[c] = twig if (twig and i > len(path) * .62) else wood
            if fork and H > 12:
                for c in path[:len(path) // 5]: W[c[0], c[1] - 1, c[2]] = wood
            cloud(*e, pw * H, max(ph_ * H, 1.6))
            if fork:                                                    # a second, lower cloud half way out, and sprays that hang from the rim
                m = path[int(len(path) * .70)]; cloud(m[0], m[1] + 1.5, m[2], pw * H * .62, max(ph_ * H * .7, 1.2))
                for q in range(3):
                    b = a + (q - 1) * .7; c = (int(e[0] + np.cos(b) * pw * H * .8), int(e[1]), int(e[2] + np.sin(b) * pw * H * .8))
                    for dy in range(int(r.integers(1, 3))): V[c[0], c[1] - dy, c[2]] = (np.cos(b), -.6, np.sin(b))
            if twig:                                                    # bare: a fan of fine branches carries the first haze of buds
                for q in range(6):
                    b = a + r.uniform(-1.3, 1.3); g = (e[0] + np.cos(b) * pw * H * .8, e[1] + r.uniform(0, .10) * H, e[2] + np.sin(b) * pw * H * .8)
                    for c in line(path[int(len(path) * r.uniform(.6, .98))], g): W.setdefault(c, twig)
        for x, y, z, rx, ry in f["pads"]: cloud(x * H, y * H, z * H, rx * H, max(ry * H, 1.6)); [W.setdefault(c, wood) for c in line(at(min(.7, max(.3, y - .15))), (x * H, y * H, z * H)) if (c in V)] if y > .7 else [W.setdefault(c, wood) for c in line(at(.35), (x * H, y * H, z * H))]
    V = {c: v for c, v in V.items() if c not in W}
    cells = [(c, b) for c, b in W.items() if c[1] >= 0]
    for c, v in V.items():
        lit = v[0] * SUN[0] + v[1] * SUN[1] + v[2] * SUN[2]; cells.append((c, leaf[2 if lit > .50 else 1 if lit > -.02 else 0]))
    pos = np.array([c for c, _ in cells]); blk = np.array([b for _, b in cells]); keep = joined(*pos.T, (pos[:, 1] == 0) & ~np.char.endswith(blk, "leaves"))
    return pos[keep], blk[keep]


def joined(x, y, z, root):
    """Which cells hang together, face to face, with a root."""
    x, y, z = (np.asarray(v).astype(np.int64) for v in (x, y, z)); key = ((x + 9000) << 34) | ((z + 9000) << 12) | (y + 900); o = np.argsort(key); k = key[o]; n = len(k); a, b = [], []
    for step in (1 << 34, 1 << 12, 1):
        i = np.searchsorted(k, k + step); ok = i < n; ok[ok] = k[i[ok]] == k[ok] + step; a.append(np.nonzero(ok)[0]); b.append(i[ok])
    a, b = np.concatenate(a), np.concatenate(b); _, lab = connected_components(coo_matrix((np.ones(len(a), bool), (a, b)), shape=(n, n)), directed=False)
    good = np.zeros(lab.max() + 1, bool); good[lab[root[o]]] = True; out = np.zeros(n, bool); out[o] = good[lab]; return out


class Planter:
    """Where trees stand. Every tree keeps clear of what others own; nothing is planted twice in one place."""

    def __init__(self, S):
        self.S = S; P = np.load(os.path.join(DATA, "land_plan.npz")); self.P = {k: P[k] for k in P.files}; own, cls = np.asarray(S.own), np.asarray(S.cls); self.top = self.P["top"].astype("int32")
        ext = self.P["ext"]; way = np.isin(cls, [CLS[n] for n in ("path", "kart", "road", "pit", "track", "kerb", "gravel", "runoff_asphalt", "runoff_green", "building", "stand")])
        taken = np.isin(own, [1, 2, 3, 4, 6, 7]) | (way & ~ext) | self.P["water"] | self.P["solar"] | self.P["side"]
        taken |= others(S, self.top)[0]                                  # what the others have really built
        if not all(os.path.exists(os.path.join(DATA, "layers", n + ".npz")) for n in ("roads", "buildings")): taken |= ext      # until they are there, keep off the park's ground
        taken |= self.trackway()
        # the highest solid thing in every column, for what can be seen over it; fences and rails do not count
        self.solid = self.top.copy()
        for f in sorted(os.listdir(os.path.join(DATA, "layers"))):
            if not f.endswith(".npz") or ".tmp" in f or f[:-4] in ("land", "trees"): continue
            d = np.load(os.path.join(DATA, "layers", f)); pal = [str(b).split("[")[0] for b in d["palette"]]; thin = np.array([b == "air" or b.endswith(("_bars", "_pane", "_fence", "chain", "_rod", "lantern", "_carpet")) for b in pal]); x, y, z, b = d["x"] - S.x0, d["y"], d["z"] - S.z0, d["b"]
            ok = (x >= 0) & (x < S.w) & (z >= 0) & (z < S.d) & ~thin[b]; np.maximum.at(self.solid, (z[ok], x[ok]), y[ok])
        self.taken = taken; self.yard = self.P["hard"] & ~taken; self.room = nd.distance_transform_edt(~taken).astype("float32"); self.view = self.sight(); self.trees = []; self.spots = {}

    def sight(self):
        """The greatest height a tree may have at each place without cutting a seat's view of the track (front row, eye 1.5 m up)."""
        S = self.S; lim = np.full((S.d, S.w), 999, "float32"); L = S.line; lx, lz, ly = L["x"][::40], L["z"][::40], L["y"][::40] + 2
        i, j = np.nonzero(np.asarray(S.own)[::10, ::10] == OWN["stand"]); i, j = i * 10, j * 10; ey = np.asarray(S.top)[i, j] + 4.0
        for a, b, e in zip(i, j, ey):
            d = np.hypot(lx - b - S.x0, lz - a - S.z0); near = d < min(d.min() + 90, 260)
            for x, z, y, n in zip(lx[near] - S.x0, lz[near] - S.z0, ly[near], d[near]):
                t = np.arange(0, n, 2) / n; c, r = np.rint(b + (x - b) * t).astype(int), np.rint(a + (z - a) * t).astype(int); np.minimum.at(lim, (r, c), (e + (y - e) * t).astype("float32"))
        lim = nd.minimum_filter(lim, 7); return lim - self.top

    def trackway(self):
        """Ground with no barrier between it and the lap: nothing is planted there, however wide the verge."""
        S = self.S; lap, lat = np.asarray(S.lap), np.asarray(S.lat); wall = np.zeros((S.d, S.w), bool); L = S.line
        for p, g in features():
            if p["layer"] == "barrier": x, z = S.cells(g.buffer(1.5)); wall[z - S.z0, x - S.x0] = True
        i, j = np.nonzero(np.abs(np.nan_to_num(lat, nan=99)) < 62); k = np.rint(lap[i, j] * 4).astype(int) % len(L["x"]); s = np.sign(lat[i, j]); far = 2 * np.abs(lat[i, j]); hit = np.zeros(len(i), bool)
        for t in range(0, 126):
            q = ~hit & (t < far); hit[q] = wall[np.rint(i[q] - s[q] * L["nz"][k[q]] * t).astype(int).clip(0, S.d - 1), np.rint(j[q] - s[q] * L["nx"][k[q]] * t).astype(int).clip(0, S.w - 1)]
        out = np.zeros((S.d, S.w), bool); out[i[~hit], j[~hit]] = True; self.touched = others(S, self.top)[1]; return out

    def window(self):
        """Keep the woods from growing up in front of the blossom."""
        lim = np.full(self.top.shape, 9999, "float32")
        for i, j, eyes in self.seen:
            for x, z, y in eyes:
                n = np.hypot(j - x, i - z); t = np.arange(0, max(n - 9, 1), 1) / n; np.minimum.at(lim, (np.rint(z + (i - z) * t).astype(int), np.rint(x + (j - x) * t).astype(int)), (y + (self.top[i, j] + 5 - y) * t).astype("float32"))
        self.view = np.minimum(self.view, nd.minimum_filter(lim, 7) - self.top)

    def add(self, sp, x, z, H=None, k=None, apart=3, yard=False, clear=None):
        S = self.S; j, i = int(round(x)) - S.x0, int(round(z)) - S.z0
        if not (0 < i < S.d and 0 < j < S.w) or self.top[i, j] <= 0 or self.taken[i, j] or (self.yard[i, j] and not yard): return False
        r = np.random.default_rng((abs(int(x)) * 7919 + abs(int(z)) * 104729 + len(sp)) % 2 ** 31); sizes = SPECIES[sp][1]; H = H or sizes[r.integers(len(sizes))]
        H = min(sizes, key=lambda s: abs(s - H)); need = clear if clear is not None else (2.5 if sp in ("shrub",) else 4)
        if self.room[i, j] < need: return False
        while H * 1.05 > self.view[i, j]:                                # a smaller tree, or none
            low = [s for s in sizes if s < H]
            if not low: return False
            H = max(low)
        for a in range(-1, 2):
            for b in range(-1, 2):
                for (u, v) in self.spots.get((i // 16 + a, j // 16 + b), ()):
                    if (u - i) ** 2 + (v - j) ** 2 < apart ** 2: return False
        self.spots.setdefault((i // 16, j // 16), []).append((i, j)); self.trees.append((sp, r.integers(len(SPECIES[sp][0])) if k is None else k, H, j, i, int(r.integers(8)))); return True

    def grow(self):
        S = self.S; lib = {}; X, Y, Z, B, N = [], [], [], [], {}; roots = []
        for sp, k, H, j, i, turn in self.trees:
            if (sp, k, H) not in lib:
                p, b = design(sp, k, H, seed=k * 100 + H + len(sp) * 10000); lib[sp, k, H] = p, np.array([N.setdefault(str(q), len(N)) for q in b], "uint8")
            p, b = lib[sp, k, H]; x, y, z = p.T; g = self.top[i, j]
            if turn & 1: x = -x
            if turn & 2: z = -z
            if turn & 4: x, z = z, x
            foot = (y == 0) & (b != N.get("bamboo", 255)) & np.isin(b, [v for n, v in N.items() if n.endswith("_wood")]); fx, fz = x[foot], z[foot]              # roots reach the ground on a slope
            for q in range(1, 4): X.append(j + fx); Y.append(np.full(len(fx), g + 1 - q)); Z.append(i + fz); B.append(b[foot])
            X.append(j + x); Y.append(g + 1 + y); Z.append(i + z); B.append(b)
        x, y, z, b = (np.concatenate(v).astype(t) for v, t in ((X, "int32"), (Y, "int32"), (Z, "int32"), (B, "uint8"))); print(f"{len(self.trees):,} trees, {len(lib)} designs, {len(x):,} cells before thinning")
        names = np.array(list(N)); leafy = np.char.endswith(names, "leaves")
        ok = (x >= 0) & (x < S.w) & (z >= 0) & (z < S.d); x, y, z, b = (v[ok] for v in (x, y, z, b)); ok = (y > self.top[z, x]) & ~self.taken[z, x] & ~(leafy[b] & (self.room[z, x] < 1.5)); x, y, z, b = (v[ok] for v in (x, y, z, b))
        o = np.lexsort((leafy[b], y, x, z)); x, y, z, b = (v[o] for v in (x, y, z, b)); new = np.r_[True, (np.diff(z) != 0) | (np.diff(x) != 0) | (np.diff(y) != 0)]; x, y, z, b = (v[new] for v in (x, y, z, b))          # wood before leaves
        # the canopy's skin: the top of each column of leaves, down to its lowest neighbour's top; the rims stay whole
        lf = leafy[b]; hi = np.zeros((S.d, S.w), "int16"); np.maximum.at(hi, (z[lf], x[lf]), y[lf].astype("int16")); cover = hi > 0
        inner = nd.distance_transform_edt(cover)[z, x] > 3; low = nd.minimum_filter(hi, footprint=nd.generate_binary_structure(2, 1))[z, x]
        keep = ~lf | ~inner | (y >= np.minimum(hi[z, x], low)); x, y, z, b = (v[keep] for v in (x, y, z, b))
        bam = N.get("bamboo", 255); root = ~leafy[b] & (y == self.top[z, x] + 1); keep = joined(x, y, z, root); x, y, z, b = (v[keep] for v in (x, y, z, b)); print(f"{int((~keep).sum()):,} loose cells dropped")
        return x, y, z, b, names


def woods(G):
    """The woods as the photograph shows them: species in stands of their own, tall trees inside, small ones and shrubs along the edge."""
    S, P = G.S, G.P; r = np.random.default_rng(11); wood = P["zone"] == Z_["woodland"]; ins = np.asarray(S.inside); inner = nd.distance_transform_edt(wood); can = np.asarray(S.canopy)
    a, b, c = P["n60"], P["n160"], P["n20"]; out = nd.distance_transform_edt(~ins)
    for step, first in ((10, True), (7, False)):
        ii, jj = np.meshgrid(np.arange(2, S.d - 2, step), np.arange(2, S.w - 2, step), indexing="ij"); ii = (ii + r.integers(-3, 4, ii.shape)).clip(0, S.d - 1).ravel(); jj = (jj + r.integers(-3, 4, jj.shape)).clip(0, S.w - 1).ravel()
        q = wood[ii, jj]; ii, jj = ii[q], jj[q]; o = r.permutation(len(ii))
        for i, j, u in zip(ii[o], jj[o], r.random(len(o))):
            e, n1, n2, n3 = inner[i, j], a[i, j], b[i, j], c[i, j]
            if not first:
                if e < 5 and u < .30: G.add("shrub", j + S.x0, i + S.z0, apart=5)
                elif e < 9 and u < .30: G.add("cherry" if u < .02 and n2 > .3 else "small_oak", j + S.x0, i + S.z0, H=10, apart=8)
                continue
            if e < 3 or (not ins[i, j] and u < .45 + .30 * min(out[i, j] / 285, 1)): continue
            H = 2.3 * can[i, j] if can[i, j] > 5 else 18 + 3.5 * n1 + 2 * n3
            v = r.random()
            if n1 > .95 and n2 > -.4: sp = "cedar" if v < .8 else "cypress"
            elif n1 < -1.35: sp = "bamboo"
            elif n2 < -.7: sp = "camphor" if v < .55 else "small_oak" if v < .8 else "pine"
            else: sp = ("camphor" if v < .36 else "small_oak" if v < .43 else "pine" if v < .64 else "bare" if v < .74 else "budding" if v < .86 else "cypress" if v < .985 or n2 < .1 else "cherry")
            if e < 7 and sp in ("cedar", "camphor", "pine") and v < .5: sp, H = "small_oak", 12
            if sp in ("cedar", "cypress"): H *= 1.25
            G.add(sp, j + S.x0, i + S.z0, H=H * (.9 + .25 * r.random()), apart=8 if sp in ("cedar", "cypress", "bamboo") else 9)


# ---- trees of the infield, from the noribento table (its s + 240 is our lap): species, lap, metres left, H
def infield(G):
    r = np.random.default_rng(12); S = G.S; at = lambda lap, left: [float(v) for v in S.on_lap(lap, left)]
    def scatter(sp, lap, left, rad, n, H=None, apart=6):
        x, z = at(lap, left)
        for _ in range(n * 8):
            if n <= 0: break
            t, q = r.uniform(0, 6.28), rad * 2 * np.sqrt(r.random()); n -= G.add(sp, x + q * np.cos(t), z + q * np.sin(t), H=H, apart=apart)
    def row(sp, laps, left, pitch, H=None):
        for s in np.arange(laps[0], laps[1], pitch): G.add(sp, *at(s + r.uniform(-1, 1), left + r.uniform(-1.2, 1.2)), H=H, apart=8)
    row("bare", (5580, 5672), -28, 8, 16); [G.add("camphor", *at(s, l), H=17) for s, l in ((5540, -27), (5560, -36), (5570, -36), (5580, -30), (5590, -34), (5600, -30))]
    scatter("bamboo", 2190, 98, 11, 9, apart=5); scatter("bamboo", 2330, 47, 7, 5, apart=5); [G.add("camphor", *at(s, l), H=22) for s in (2400, 2409, 2418) for l in (74, 82)]
    row("pine", (4390, 4478), -39, 10, 20); row("bare", (4395, 4458), -34, 20, 20)
    for t in np.arange(0, 360, 27): G.add("budding" if t % 2 else "bare", -962 + 52 * np.cos(np.radians(t)) + r.uniform(-3, 3), 1295 + 60 * np.sin(np.radians(t)) + r.uniform(-3, 3), H=16, apart=9)
    for p, g in features(SURROUND):                                    # the ring of trees round each pond
        if p["layer"] != "water" or p["area_m2"] < 3000: continue
        b = g.buffer(11); b = b if b.geom_type == "Polygon" else max(b.geoms, key=lambda q: q.area); ring = b.exterior
        for t in np.arange(0, ring.length, 26):
            q = ring.interpolate(t + r.uniform(-4, 4)); G.add(("bare", "budding", "pine", "small_oak")[int(r.integers(4))], q.x, q.y, H=16, apart=9)
    for t in np.arange(0, 360, 24): G.add("budding", 1366 + 70 * np.cos(np.radians(t)), 142 + 66 * np.sin(np.radians(t)), H=13, apart=9)


def singles(G):
    """Trees that stand alone in the photograph and in the tree heights: gardens of the park, hedgerows, field corners."""
    S, P = G.S, G.P; can = nd.gaussian_filter(np.asarray(S.canopy), 1.5); wood = P["zone"] == Z_["woodland"]; peak = (can == nd.maximum_filter(can, 13)) & (can > 2.6) & np.asarray(S.inside) & ~wood; i, j = np.nonzero(peak); r = np.random.default_rng(13)
    for a, b in zip(i, j): G.add(("small_oak", "budding", "bare", "pine", "cypress", "young_cherry")[r.choice(6, p=(.30, .20, .14, .14, .10, .12))], b + S.x0, a + S.z0, H=2.3 * can[a, b], apart=8)
    sc = np.isin(P["zone"], (Z_["scrub"], Z_["rough"])) & np.asarray(S.inside) & (P["n20"] > 1.1); i, j = np.nonzero(sc); q = r.permutation(len(i))[:len(i) // 260]
    for a, b in zip(i[q], j[q]): G.add("shrub", b + S.x0, a + S.z0, apart=9)


def park(G):
    """The ground round the park's hotel, bowling hall and east rides (its earth is in the roads layer): garden trees, in groups."""
    S, P = G.S, G.P; i, j = np.nonzero(P["ext"] & ~G.taken & (G.room > 6)); r = np.random.default_rng(16); q = r.permutation(len(i))[:len(i) // 60]
    for a, b in zip(i[q], j[q]):
        n = P["n60"][a, b] + .5 * P["n20"][a, b]
        if n < -.35: continue
        G.add(("small_oak", "camphor", "budding", "bare", "pine", "cherry", "shrub")[r.choice(7, p=(.30, .20, .16, .10, .10, .04, .10))], b + S.x0, a + S.z0, apart=11 if n > .5 else 17)


# Chosen, not sourced: blossom where the driver, a camera or a stand sees it. (from lap, to lap, metres left of the centre from, to, trees in each group)
BLOOM = dict(esses=(1150, 1800, 16, 58, (3,)), dunlop_out=(1850, 2160, 16, 58, (5, 2)), dunlop_in=(1900, 2250, -58, -16, (3,)), degner_right=(2280, 2560, -58, -16, (4,)), degner_left=(2280, 2600, 16, 58, (3, 2)),
             hairpin_in=(2690, 2900, -58, -16, (5,)), hairpin_left=(2690, 3060, 16, 58, (3,)), hairpin_out=(2960, 3180, -58, -16, (4,)), r200_right=(3180, 3600, -58, -16, (5, 2)), r200_left=(3180, 3650, 16, 58, (3,)),
             spoon_out=(3700, 4080, -60, -16, (5, 3)), back_right=(4150, 4850, -58, -14, (4, 2)), back_left=(4150, 4850, 14, 58, (3,)), r130_right=(4880, 5200, -58, -16, (4,)), r130_left=(4880, 5250, 16, 58, (3,)),
             chicane=(5300, 5520, 16, 60, (3,)), chicane_in=(5300, 5520, -60, -16, (2,)), last_corner=(5540, 5800, 16, 60, (4,)))


def trackside(G, got):
    """The groups of BLOOM: each stands where most of the lap before it can see the crowns over ground, walls, stands and buildings."""
    S, L = G.S, G.S.line; r = np.random.default_rng(17); lap, lat = np.asarray(S.lap), np.asarray(S.lat); total = 0; G.seen = []
    def sees(i, j, s0):
        eye = []; h = G.top[i, j] + 9
        for s in np.arange(s0 - 170, s0 + 41, 15):
            q = int(round((s % 5807) * 4)) % len(L["x"]); x, z, y = L["x"][q] - S.x0, L["z"][q] - S.z0, L["y"][q] + 3.2; n = np.hypot(j - x, i - z); t = np.arange(4, n - 5, 2) / n
            if n < 400 and (G.solid[np.rint(z + (i - z) * t).astype(int), np.rint(x + (j - x) * t).astype(int)] <= y + (h - y) * t).all(): eye.append((x, z, y))
        return eye
    for name, (a, b, lo, hi, groups) in BLOOM.items():
        sub = (lap[::3, ::3] >= a) & (lap[::3, ::3] <= b) & (lat[::3, ::3] >= lo) & (lat[::3, ::3] <= hi) & (G.room[::3, ::3] >= 4) & (G.view[::3, ::3] >= 11.6) & ~G.yard[::3, ::3] & (G.top[::3, ::3] > 0)
        i, j = np.nonzero(sub); i, j = i * 3, j * 3; q = r.permutation(len(i))[:350]; score = sorted(((len(sees(u, v, lap[u, v])) - .06 * abs(lat[u, v]), u, v) for u, v in zip(i[q], j[q])), reverse=True); mids = []; n = 0
        for want in groups:
            for sc, u, v in score:
                if sc < 1 or any(np.hypot(u - c, v - d) < 70 for c, d in mids): continue
                s0 = lap[u, v]; k = int(round(s0 * 4)) % len(L["x"]); tx, tz = -L["nz"][k], L["nx"][k]; m = 0                 # along the track
                for step in range(3 * want):
                    if m == want: break
                    e = ((step + 1) // 2) * (1 if step % 2 else -1); w = e * r.uniform(11, 16); f = r.uniform(-5, 5); x, z = v + tx * w + L["nx"][k] * f, u + tz * w + L["nz"][k] * f
                    if not (0 < x < S.w and 0 < z < S.d) or abs(np.nan_to_num(lat[int(z), int(x)], nan=99)) > 60: continue
                    size = (14, 17, 11, 17, 14)[int(r.integers(5))]
                    if G.add("cherry", x + S.x0, z + S.z0, H=size, apart=10, clear=3.5): m += 1; G.seen.append((int(z), int(x), sees(int(z), int(x), s0)))
                if m: mids.append((u, v)); n += m; break
        got["chosen: " + name] = n; total += n
    print("chosen trackside cherries:", total, "of them seen from the lap:", sum(bool(e) for *_, e in G.seen))


GATES = dict(main=(-446, -572), hotel=(-196, -823), south=(232, -376), parking=(-782, -1718))
def cherries(G):
    """The cherries. sourced: the five outside the hairpin and the six at Gyaku Bank. The rest are guesses at the places people walk and cameras look."""
    S = G.S; got = {}; r = np.random.default_rng(14); H = (17, 14, 17, 11, 14, 17)
    def group(name, pts, sizes=H, sp="cherry", apart=9, yard=False, clear=3):
        n = 0
        for k, (x, z) in enumerate(pts): n += G.add(sp, x, z, H=sizes[k % len(sizes)], k=k % len(CHERRY), apart=apart, yard=yard, clear=clear)
        got[name] = got.get(name, 0) + int(n)
    def seek(name, x, z, rad, n, apart, clear=5, sizes=H):
        """n trees as near (x, z) as there is room for."""
        g = [(a, b) for a in range(-rad, rad + 1, 2) for b in range(-rad, rad + 1, 2) if a * a + b * b <= rad * rad]; g.sort(key=lambda q: q[0] ** 2 + q[1] ** 2 + r.uniform(0, 60)); m = 0
        for a, b in g:
            if m == n: break
            m += G.add("cherry", x + a, z + b, H=sizes[m % len(sizes)], k=m % len(CHERRY), apart=apart, clear=clear)
        got[name] = m
    x, z = S.on_lap(2933, -53); seek("hairpin", float(x), float(z), 46, 5, 15)
    x, z = S.on_lap(1367, 47); seek("gyaku bank", float(x), float(z), 84, 6, 13, 4)
    kinds = ("primary", "secondary", "tertiary", "unclassified", "residential")
    for p, g in features(SURROUND):                                    # rows along the public roads within 350 m of a gate, 7 m apart, on both sides
        if p["layer"] != "road" or not any(f"highway={k}" in (p.get("tags") or "") for k in kinds): continue
        w = next(dict(primary=10, secondary=9, tertiary=7).get(k, 5.5) for k in kinds if f"highway={k}" in p["tags"])
        for gg in getattr(g, "geoms", [g]):
            for t in np.arange(6, gg.length, 15):
                a, b = gg.interpolate(t - 1), gg.interpolate(t + 1); dx, dz = b.x - a.x, b.y - a.y; n = np.hypot(dx, dz) or 1
                if min(np.hypot(a.x - q[0], a.y - q[1]) for q in GATES.values()) > 700: continue
                if not np.asarray(S.at("inside", int(a.x), int(a.y))): continue
                for s in (-1, 1): group("rows by the gates", [(a.x - s * dz / n * (w + 6), a.y + s * dx / n * (w + 6))], (9, 11), "young_cherry", 11)
    for n, (x, z) in GATES.items(): seek(n + " gate", x, z, 70, 5, 14, 4)
    seek("GP Square", -60, -320, 110, 6, 15, 4); seek("pond by the S curves", 830, 330, 70, 5, 15, 4); seek("behind turn 2", 1700, 300, 90, 6, 16, 5); seek("bank over Dunlop", 60, 520, 110, 6, 16, 5); seek("Spoon bank", -2500, 1590, 130, 5, 16, 5); seek("130R bank", -900, 1450, 110, 5, 16, 5)
    trackside(G, got); G.window()
    print("cherries:", json.dumps(got)); return got


def main():
    S = Site(); G = Planter(S); cherries(G); infield(G); singles(G); park(G); woods(G); x, y, z, b, names = G.grow(); L = Layer("trees", "scar"); wx, wz = x + S.x0, z + S.z0
    bam = names[b] == "bamboo"; full = names[b].astype("U40"); full[bam] = "bamboo[age=1,leaves=none,stage=1]"
    # petals: thick under each crown, drifting out to one side
    pink = np.zeros((S.d, S.w), "float32"); P = G.P
    for sp, k, H, j, i, t in G.trees:
        if "cherry" not in sp: continue
        R = int(H * 1.35); a, c = np.ogrid[-R:R + 1, -R:R + 1]; q = np.clip(1.15 - np.hypot(a - .12 * H, c + .18 * H) / R, 0, 1); i0, j0 = max(i - R, 0), max(j - R, 0); s = np.s_[i0:min(i + R + 1, S.d), j0:min(j + R + 1, S.w)]; pink[s] = np.maximum(pink[s], q[i0 - i + R:, j0 - j + R:][:pink[s].shape[0], :pink[s].shape[1]])
    r = np.random.default_rng(15); u = r.random((S.d, S.w)); stand = np.zeros((S.d, S.w), bool); m = y == G.top[z, x] + 1; stand[z[m], x[m]] = True
    soil = ~G.taken & ~stand & ~P["water"] & ~P["dress"] & ~G.touched & ~G.yard & (G.top > 0) & (np.asarray(S.own) == 0) & ~P["ext"]; f = pink + .16 * P["n20"] * (pink > 0)
    q = soil & (f > .30) & (u < 1.5 * f); i, j = np.nonzero(q); n = np.clip((f[i, j] * 5).astype(int), 1, 4); face = np.array(["north", "east", "south", "west"])[r.integers(0, 4, len(i))]
    need = soil & (f > .30); a, c = np.nonzero(need & ~P["ground"]); L.put(c + S.x0, G.top[a, c], a + S.z0, "grass_block")
    L.put(j + S.x0, G.top[i, j] + 1, i + S.z0, np.array([f"pink_petals[facing={d},flower_amount={k}]" for d, k in zip(face, n)]))
    L.put(wx, y, wz, full); L.save(); kinds = {}
    for t in G.trees: kinds[t[0]] = kinds.get(t[0], 0) + 1
    print(kinds)


if __name__ == "__main__":
    main()
