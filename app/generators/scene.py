"""Scenes: a build written as a definition, turned into blocks by tested code.

A builder agent writes what should be there, as JSON, and never Python. This
engine reads it, uses the parts in generators/parts to work out every block,
checks that all water is held in, and prints the commands, one pass at a time.

    python3 -m bridge scene app/builds/<name>/<name>.scene.json --site app/out/<site>.json
    python3 -m bridge scene --ops            # every step, with its settings

A scene:

    {"name": "Monet lily pond", "seed": 11,
     "passes": [
       {"name": "land and floor", "steps": [
         {"op": "mask", "name": "pond", "auto": "pond"},
         {"op": "grade", "around": "pond"},
         {"op": "water", "mask": "pond"}]},
       {"name": "willows and bridge", "steps": [
         {"op": "willows", "count": 7, "near": "pond"},
         {"op": "bridge", "across": "pond"}]},
       {"name": "planting", "steps": [
         {"op": "lily_pads", "mask": "pond"},
         {"op": "reeds", "along": "pond"},
         {"op": "flowers", "near": "pond"}]}]}

Positions are local to the surveyed site: [right, forward] from the near
edge's centre ("r" and "f"), heights are world y. Palettes are lists of block
ids from dark to light; touches mix two of them per stroke.
"""

import json
import random
import sys

from .parts import planting
from .parts.bridges import WARPED, arched_bridge
from .parts.canvas import Canvas
from .parts.terrain import grade as grade_land
from .parts.terrain import paint_ground, shores, varied_slope
from .parts.trees import WILLOW_LEAVES, willow
from .parts.water import (
    DEEP,
    SKY,
    blobs,
    depth_by_distance,
    fill_water,
    gravel_sweep,
    painted_floor,
    pond_shapes,
)

OPS = {
    "mask": "Name an area. {name, auto: 'pond' (a pond sized to the site) | shapes: [[r, f, radius_r, "
            "radius_f, wobble], ...] (wobbly ellipses that join) | box: [r1, f1, r2, f2] | "
            "ground: [block ids] (columns whose surveyed top is one of these) | water: true (columns under "
            "water)}",
    "grade": "Shape the land around a water mask up from a level shore. {around: mask, level: 'auto' "
             "(median ground under it) | y, slope: 'varied' | blocks per cell, edge_blend: 8, "
             "far_blend: 13, surface: [wet block, dry block]}",
    "water": "Dig, paint the floor in touches and fill with water. {mask, level: from grade | 'auto' | y, "
             "depth: [cells from the edge for depth 1, for depth 2] (deeper after), base: palette, deep: "
             "palette, zones: [{near: 'trees' | 'bridge', box: [r1, f1, r2, f2], palette, stroke: [w, h]}], "
             "weed_below_f: f (seagrass nearer than this)}",
    "surface": "Repaint the top of existing ground in touches, in place. {where: mask, palette, stroke: "
               "[w, h], faces: palette for exposed side faces, underwater: {max_depth: 4, palette, "
               "deep: palette}}",
    "willows": "Weeping willows on the banks, leaning to the water. {count: 7 | at: [[r, f], ...], near: "
               "mask, trunk: [min, max], radius: [min, max], leaves: palette dark->light, log, sun: [r, f]}",
    "bridge": "An arched footbridge across a water mask's narrowest far row, or from/to. {across: mask, "
              "row: f, from: r, to: r, rise: 4, width: 3, materials: {deck, half, curb, rail, pier}}",
    "lily_pads": "Pad groups near the edges with single-block blooms. {mask, groups: 26, blooms: [[block, "
                 "weight], ...], accent: [block, max], max_share: 0.33}",
    "reeds": "Sugar cane on level shore cells. {along: mask, share: 0.22}",
    "flowers": "Two-flower clumps on the banks. {near: mask, within: 4, clumps: 14, kinds: [[a, b], ...]}",
    "shrubs": "Shrubs and tall flowers mid-bank. {near: mask, from: 3, to: 9, most: 40, kinds: [[block, "
              "weight], ...]}",
    "ground_cover": "Short grass and fern splotches. {near: mask}",
    "boxes": "Plain boxes and shapes, as `bridge spec` lines, local (right, up from the ground at "
             "`on`, forward). {on: [r, f], lines: ['0 0 0 3 2 3 oak_planks hollow', 'cyl 0 0 0 3 6 stone', "
             "...]}",
}


class SceneError(ValueError):
    pass


class Scene:
    def __init__(self, scene: dict, site: dict):
        self.scene, self.site = scene, site
        self.seed = int(scene.get("seed", 11))
        passes = scene.get("passes")
        if not passes:
            raise SceneError("a scene needs passes: [{name, steps: [...]}]")
        self.cv = Canvas(site, passes=range(1, len(passes) + 1))
        self.masks: dict[str, set] = {}
        self.H = dict(self.cv.ground)  # current heights (graded land, else the survey)
        self.levels: dict[str, int] = {}
        self.dist: dict[str, tuple] = {}  # mask -> (land, shore_land, dl, dw)
        self.trees: list = []
        self.bridges: set = set()
        self.taken: set = set()
        self.sweeps: list[str] = []
        self.deferred: list = []  # water steps: painted last, once trees and bridges are known

    # -- helpers -----------------------------------------------------------
    def mask(self, name):
        if name not in self.masks:
            raise SceneError(f"no mask named {name!r}: make it with a mask step first")
        return self.masks[name]

    def shore(self, name):
        if name not in self.dist:
            land, shore_land, _, dl, dw = shores(self.mask(name), self.cv.cols)
            self.dist[name] = (land, shore_land, dl, dw)
        return self.dist[name]

    def level(self, name, value="auto"):
        if value not in (None, "auto"):
            return int(value)
        if name in self.levels:
            return self.levels[name]
        cells = self.mask(name)
        lv = sorted(self.cv.ground[c] for c in cells)[len(cells) // 2]
        self.levels[name] = lv
        return lv

    # -- steps -------------------------------------------------------------
    def op_mask(self, n, s):
        name = s.get("name") or "area"
        cols = self.cv.cols
        if s.get("auto") == "pond":
            cells = blobs(cols, pond_shapes(self.cv)) & cols
        elif "shapes" in s:
            cells = blobs(cols, [tuple(x) for x in s["shapes"]]) & cols
        elif "box" in s:
            r1, f1, r2, f2 = s["box"]
            cells = {(r, f) for r, f in cols if min(r1, r2) <= r <= max(r1, r2) and min(f1, f2) <= f <= max(f1, f2)}
        elif "ground" in s:
            want = set(s["ground"])
            cells = {c for c in cols if self.cv.ground_block.get(c, "").split("[")[0] in want}
        elif s.get("water"):
            cells = {(i - self.cv.half, f) for f, row in enumerate(self.site.get("water", []))
                     for i, w in enumerate(row) if w > 0}
        else:
            raise SceneError("mask needs auto, shapes, box, ground or water")
        if not cells:
            raise SceneError(f"mask {name!r} is empty")
        self.masks[name] = cells
        self.dist.pop(name, None)

    def op_grade(self, n, s):
        name = s["around"]
        land, _, dl, _ = self.shore(name)
        lv = self.level(name, s.get("level"))
        slope = s.get("slope", "varied")
        fn = varied_slope(self.cv.D * .4) if slope == "varied" else (lambda r, f, k=float(slope): k)
        H = grade_land(self.cv, land, dl, lv, slope=fn, edge_blend=int(s.get("edge_blend", 8)),
                       far_blend=int(s.get("far_blend", s.get("edge_blend", 8))), seed=self.seed)
        paint_ground(self.cv, land, H, dl, n, surface=tuple(s.get("surface", ("moss_block", "grass_block"))))
        self.H.update(H)

    def op_water(self, n, s):
        """Water is laid out now (so later steps know its level) and painted at
        the end of the scene, when the trees and bridges it reflects are known."""
        lv = self.level(s["mask"], s.get("level"))
        for c in self.mask(s["mask"]):
            self.H[c] = lv
        self.deferred.append((n, s))

    def paint_water(self, n, s):
        name = s["mask"]
        cells = self.mask(name)
        _, _, _, dw = self.shore(name)
        lv = self.level(name, s.get("level"))
        steps = tuple(s.get("depth", (2, 5)))
        depth = depth_by_distance(dw, steps)
        zones = []
        for z in s.get("zones", []):
            pal = z["palette"]
            sw, sh = z.get("stroke", [1, 3])
            key = (lambda r, f, a=sw, b=sh: (r // a, f // b))
            if z.get("near") == "trees":
                trees = self.trees

                def test(r, f, trees=trees):
                    return any(abs(r - tr) <= rad * .9 and tf - (h + rad + 2) <= f <= tf + 2
                               for tr, tf, h, rad in trees)
            elif z.get("near") == "bridge":
                cover = self.bridges

                def test(r, f, cover=cover):
                    return (r, f + 2) in cover or (r, f + 3) in cover
            elif "box" in z:
                r1, f1, r2, f2 = z["box"]
                bounds = (min(r1, r2), min(f1, f2), max(r1, r2), max(f1, f2))

                def test(r, f, b=bounds):
                    return b[0] <= r <= b[2] and b[1] <= f <= b[3]
            else:
                raise SceneError("a water zone needs near: trees | bridge, or box")
            zones.append((test, pal, key))
        painted_floor(self.cv, cells, lv, depth, n, zones=zones, base=s.get("base", SKY),
                      deep=s.get("deep", DEEP), seed=self.seed)
        weed = s.get("weed_below_f")
        fill_water(self.cv, cells, lv, depth, n, weed=(lambda c, w=weed: c[1] < w) if weed else None)
        self.sweeps += gravel_sweep(self.cv, cells, lv)

    def op_surface(self, n, s):
        cells = self.mask(s["where"]) if "where" in s else self.cv.cols
        pal = s["palette"]
        sw, sh = s.get("stroke", [2, 2])
        under = s.get("underwater")
        faces = s.get("faces")
        water = {(i - self.cv.half, f): w for f, row in enumerate(self.site.get("water", [])) for i, w in enumerate(row)}

        def touch(c, palette, salt):
            r, f = c
            t = random.Random(hash(((r // sw, f // sh), salt, self.seed)))
            a = palette[min(len(palette) - 1, int(t.random() ** 1.4 * len(palette)))]
            b = palette[min(len(palette) - 1, int(t.random() ** 1.1 * len(palette)))]
            return a if random.Random(hash((r, f, salt, self.seed))).random() < .62 else b
        for c in sorted(cells):
            if not self.cv.inside(c) or self.cv.edge(c) == 0:
                continue
            r, f = c
            y = self.H.get(c, self.cv.ground[c])
            w = water.get(c, 0)
            if w:
                if not under or w > under.get("max_depth", 4):
                    continue
                pal_u = under.get("deep", under["palette"]) if w > 2 else under["palette"]
                self.cv.put(n, r, y, f, touch(c, pal_u, "u"))
                continue
            self.cv.put(n, r, y, f, touch(c, pal, "s"))
            if faces:
                drop = max(y - self.H.get((r + a, f + b), y) for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1)))
                for k in range(1, min(drop, 4)):
                    self.cv.put(n, r, y - k, f, touch((r, f + k), faces, "f"))

    def op_willows(self, n, s):
        name = s.get("near")
        trunk, radius = s.get("trunk", [6, 9]), s.get("radius", [4, 6])
        rng = random.Random(self.seed + 5)
        if "at" in s:
            spots = [tuple(p) for p in s["at"]]
        else:
            if not name:
                raise SceneError("willows need at: [[r, f], ...] or near: mask")
            land, _, dl, _ = self.shore(name)
            pool = [c for c in sorted(land, key=lambda c: (c[0] * 7919 + c[1] * 104729) % 1009)
                    if 2.5 <= dl[c] <= 6 and c not in self.bridges and self.cv.edge(c) > 7]
            spots = []
            for c in pool:
                if all(abs(c[0] - p[0]) + abs(c[1] - p[1]) > 16 for p in spots):
                    spots.append(c)
                if len(spots) == int(s.get("count", 7)):
                    break
        cells = self.masks.get(name, set()) if name else set()
        mid = (0, sum(f for _, f in cells) / len(cells)) if cells else (0, self.cv.D / 2)
        lv = self.levels.get(name) if name else None

        def floor(c):
            return lv if (lv is not None and c in cells) else self.H.get(c, self.cv.ground.get(c, 0))
        for i, (r, f) in enumerate(spots):
            h, rad = rng.randint(*trunk), rng.randint(*radius)
            wood = willow(self.cv, n, r, f, self.H.get((r, f), self.cv.ground[(r, f)]), trunk=h, radius=rad,
                          toward=mid, floor=floor, seed=self.seed * 100 + i,
                          leaves=s.get("leaves", WILLOW_LEAVES), log=s.get("log", "dark_oak_log"),
                          sun=tuple(s.get("sun", (-0.8, -0.35))))
            self.trees.append((r, f, h, rad))
            self.taken |= {(x, z) for x, _, z in wood}
            self.taken.add((r, f))

    def op_bridge(self, n, s):
        if "from" in s and "row" in s:
            r0, r1, bf = int(s["from"]), int(s["to"]), int(s["row"])
            lv = int(s.get("level", self.levels.get(s.get("across"), self.cv.ground[(0, bf)])))
        else:
            name = s["across"]
            cells, lv = self.mask(name), self.level(name)
            rows = {}
            for r, f in cells:
                rows.setdefault(f, []).append(r)
            far = [f for f in rows if f >= self.cv.D // 2 and len(rows[f]) >= 6] or list(rows)
            bf = int(s.get("row", min(far, key=lambda f: (len(rows[f]), -f))))
            span = sorted(rows.get(bf, [0]))
            r0, r1 = span[0] - 3, span[-1] + 3
        mats = dict(WARPED, **s.get("materials", {}))
        covered = arched_bridge(self.cv, n, r0, r1, bf, lv, rise=int(s.get("rise", 4)),
                                width=int(s.get("width", 3)), ground=self.H, mats=mats)
        self.bridges |= covered
        self.taken |= covered

    def op_lily_pads(self, n, s):
        name = s["mask"]
        _, _, _, dw = self.shore(name)
        blooms = tuple(tuple(b) for b in s.get("blooms", (("white_wool", 60), ("pink_wool", 25),
                                                        ("yellow_wool", 15))))
        accent = tuple(s["accent"]) if "accent" in s else ("orange_wool", 3)
        planting.lily_pads(self.cv, n, self.mask(name), self.level(name), dw, groups=int(s.get("groups", 26)),
                           blooms=blooms, accent=accent, max_share=float(s.get("max_share", 1 / 3)),
                           avoid=lambda c: c in self.bridges, seed=self.seed)

    def op_reeds(self, n, s):
        name = s["along"]
        _, shore_land, _, _ = self.shore(name)
        planting.reeds(self.cv, n, shore_land, self.H, self.level(name), share=float(s.get("share", .22)),
                       taken=self.taken, seed=self.seed + 51)

    def op_flowers(self, n, s):
        land, _, dl, _ = self.shore(s["near"])
        kinds = [tuple(k) for k in s["kinds"]] if "kinds" in s else planting.IRISES
        planting.flower_clumps(self.cv, n, [c for c in land if dl[c] <= s.get("within", 4)], self.H,
                               clumps=int(s.get("clumps", 14)), kinds=kinds, taken=self.taken, seed=self.seed + 61)

    def op_shrubs(self, n, s):
        land, _, dl, _ = self.shore(s["near"])
        kinds = tuple(tuple(k) for k in s.get("kinds", (("flowering_azalea", 4), ("azalea", 2), ("lilac", 3),
                                                        ("peony", 2))))
        planting.shrubs(self.cv, n, [c for c in land if s.get("from", 3) <= dl[c] <= s.get("to", 9)], self.H,
                        most=int(s.get("most", 40)), kinds=kinds, taken=self.taken, seed=self.seed + 71)

    def op_ground_cover(self, n, s):
        land, _, dl, _ = self.shore(s["near"])
        planting.ground_cover(self.cv, n, [c for c in land if self.cv.edge(c) > 0], self.H, dl=dl,
                              taken=self.taken, seed=self.seed + 81)

    def op_boxes(self, n, s):
        from bridge.__main__ import parse_spec  # the same lines as `bridge spec`
        r0, f0 = s.get("on", [0, 0])
        base = self.H.get((r0, f0), self.cv.ground.get((r0, f0), self.cv.origin[1]))
        _, boxes = parse_spec("\n".join(s["lines"]), "boxes")
        for b in boxes:
            name, *mode = b.block.split()
            mode = mode[0] if mode else None
            if mode not in (None, "hollow", "outline", "keep", "destroy"):
                raise SceneError(f"boxes: mode {mode!r} is not supported in a scene")
            lo = (min(b.r1, b.r2), min(b.u1, b.u2), min(b.f1, b.f2))
            hi = (max(b.r1, b.r2), max(b.u1, b.u2), max(b.f1, b.f2))
            for r in range(lo[0], hi[0] + 1):
                for u in range(lo[1], hi[1] + 1):
                    for f in range(lo[2], hi[2] + 1):
                        shell = r in (lo[0], hi[0]) or u in (lo[1], hi[1]) or f in (lo[2], hi[2])
                        if mode in ("hollow", "outline") and not shell:
                            if mode == "hollow":
                                self.cv.put(n, r0 + r, base + 1 + u, f0 + f, "air")
                            continue
                        self.cv.put(n, r0 + r, base + 1 + u, f0 + f, name)
                        self.taken.add((r0 + r, f0 + f))

    # -- running -----------------------------------------------------------
    def check_step(self, step):
        op = step.get("op")
        if op not in OPS:
            raise SceneError(f"unknown op {op!r}; the ops are: {', '.join(OPS)}")

    def run(self):
        for n, p in enumerate(self.scene["passes"], 1):
            for step in p.get("steps", []):
                self.check_step(step)
                try:
                    getattr(self, f"op_{step['op']}")(n, step)
                except SceneError:
                    raise
                except (KeyError, TypeError, ValueError, IndexError) as e:
                    raise SceneError(f"pass {n} ({p.get('name', '')}), {step['op']}: {e!r}; "
                                     f"settings: {OPS[step['op']]}") from e
        for n, step in self.deferred:
            self.paint_water(n, step)
        leaks = self.cv.leaks()
        if leaks:
            raise SceneError(f"{len(leaks)} water cells would not be held in, e.g. {leaks[0]}")
        return self

    def commands(self, upto: int | None = None) -> list[str]:
        n = len(self.scene["passes"])
        upto = min(upto or n, n)
        return [c for k in range(1, upto + 1) for c in self.cv.commands(k)] + self.sweeps


def render(scene: dict, site: dict, upto: int | None = None) -> list[str]:
    return Scene(scene, site).run().commands(upto)


if __name__ == "__main__":
    scene_file, site_file = sys.argv[1], sys.argv[2]
    upto = int(sys.argv[3]) if len(sys.argv) > 3 else None
    with open(scene_file) as fh, open(site_file) as gh:
        print("\n".join(render(json.load(fh), json.load(gh), upto)))
