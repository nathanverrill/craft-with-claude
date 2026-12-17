"""Stage 11: the boats in the harbours, from the laser scan, at any scale.

    PYTHONPATH=app python3 app/generators/circuit/boats.py <slug> plan --osm <map>
    PYTHONPATH=app python3 app/generators/circuit/boats.py <slug> write --osm <map> --server-stopped

The scan sees the boats that were moored when it was flown: patches of the sea (with the decks its
bare-earth model kept as ground, `sea.py`) whose surface stands well over the water. Each patch is one boat: its outline is the hull, its low surface the deck, and
higher steps of its surface are the decks of its superstructure, each with a band of windows. Thin
spikes over a boat are masts. Piers, pools, buildings and the track strip are left alone.
"""
from __future__ import annotations

import argparse
import math
import sys
import zlib
from collections import Counter, deque
from pathlib import Path

APP = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(APP), str(APP / "generators")]
from generators.circuit.common import GEO, Frame, Raster, area_mask, say, write_pass  # noqa: E402
from generators.circuit.rasterize import features, fill, ring_xz, rings_of  # noqa: E402
from generators.circuit.sea import false_land  # noqa: E402
from generators.circuit.strip import load_mask  # noqa: E402

AREA_M = 300.0
SEA_M = 0.3            # the ground at or under this is sea (as ground.py has it)
BOAT_M = 1.0           # the surface this far over the sea is a boat
MIN_BOAT_M2 = 6.0
MAX_BOAT_M2 = 2500.0   # bigger is a quay or a floating structure, not a boat
DRAUGHT_M = 1.0
LEVEL_M = 2.5          # one deck of superstructure
MAST_M = 3.0           # a spike this far over its neighbours is a mast
HULLS = ["smooth_quartz"] * 7 + ["blue_terracotta", "black_concrete", "light_gray_concrete"]
DECK = "birch_planks"
SUPER = "quartz_block"   # white_concrete is kept for track paint (WORLD_CONFIG.md)
GLASS = ["black_stained_glass", "gray_stained_glass", "light_blue_stained_glass"]


def split(tall, cols: int) -> list[int]:
    """Label each tall cell with its boat. Boats moored side by side touch in the scan, so the patches
    are cut at their narrow joins: cores are the cells tall all round (shrunk by one cell), each
    connected core is a boat, and the rest of the patch goes to the nearest core. A patch with no core
    (thin) stays one boat. -1 for cells that are not tall."""
    n = len(tall)
    lab = [-1] * n
    core = bytearray(n)
    for j in range(n):
        if tall[j]:
            c = j % cols
            if 0 < c < cols - 1 and all(0 <= j + d < n and tall[j + d] for d in (-1, 1, -cols, cols)):
                core[j] = 1
    nxt = 0
    q = deque()

    def grow(seeds_ok, j0):
        stack = [j0]
        lab[j0] = nxt
        while stack:
            j = stack.pop()
            q.append(j)
            c = j % cols
            for d in ((-1 if c else 0), (1 if c < cols - 1 else 0), -cols, cols):
                k = j + d
                if d and 0 <= k < n and lab[k] < 0 and seeds_ok[k]:
                    lab[k] = nxt
                    stack.append(k)

    for j0 in range(n):
        if core[j0] and lab[j0] < 0:
            grow(core, j0)
            nxt += 1
    while q:  # the rims, to the nearest core
        j = q.popleft()
        c = j % cols
        for d in ((-1 if c else 0), (1 if c < cols - 1 else 0), -cols, cols):
            k = j + d
            if d and 0 <= k < n and tall[k] and lab[k] < 0:
                lab[k] = lab[j]
                q.append(k)
    for j0 in range(n):  # thin patches with no core at all
        if tall[j0] and lab[j0] < 0:
            grow(tall, j0)
            q.clear()
            nxt += 1
    return lab


class Boats:
    def __init__(self, slug: str, osm: str):
        self.f = f = Frame.load(slug)
        G, S = Raster.load(f, "ground").v, Raster.load(f, "surface").v
        area = area_mask(f, AREA_M)
        mask = load_mask(slug)
        cols, rows = f.cols, f.rows
        n = cols * rows
        keep_out = set(mask)
        for ft in features(GEO / osm):
            t = ft.get("tags", {})
            if rings_of(ft) and ("building" in t or t.get("man_made") in ("pier", "breakwater")
                                 or t.get("leisure") == "swimming_pool"):
                keep_out |= fill([ring_xz(f, r) for r in rings_of(ft)], clip=f.box)
        false = false_land(f, osm)
        tall = bytearray(n)
        for j in range(n):
            if not area[j]:
                continue
            g, s = G[j], S[j]
            if (g != g or g <= SEA_M or false[j]) and s == s and s > BOAT_M and (f.x0 + j % cols, f.z0 + j // cols) not in keep_out:
                tall[j] = 1
        self.S = S
        self.items = []
        lo, hi = MIN_BOAT_M2 / f.scale ** 2, MAX_BOAT_M2 / f.scale ** 2
        self.dropped = 0
        groups: dict[int, list[int]] = {}
        for j, lab in enumerate(split(tall, cols)):
            if lab >= 0:
                groups.setdefault(lab, []).append(j)
        for comp in groups.values():
            if lo <= len(comp) <= hi:
                self.items.append(comp)
            else:
                self.dropped += 1

    def boat(self, comp: list[int]) -> dict:
        f, S, cols = self.f, self.S, self.f.cols
        cells = {(f.x0 + j % cols, f.z0 + j // cols): S[j] for j in comp}
        # 3 x 3 median for the decks; what stands well over it is a mast
        med, mast = {}, set()
        for (x, z), s in cells.items():
            ring = sorted(cells.get((x + dx, z + dz), s) for dx in (-1, 0, 1) for dz in (-1, 0, 1))
            med[(x, z)] = ring[4]
            if s - ring[4] > MAST_M:
                mast.add((x, z))
        vals = sorted(med.values())
        hull_m = max(BOAT_M, vals[len(vals) // 4])
        hull_y = f.y(hull_m)
        bottom = f.y(-DRAUGHT_M)
        seed = zlib.crc32(str(min(cells)).encode())
        hull = HULLS[seed % len(HULLS)]
        glass = GLASS[(seed >> 8) % len(GLASS)]
        level = max(2, round(LEVEL_M / f.vscale))
        top = {c: max(hull_y, f.y(v)) for c, v in med.items()}
        out = {}
        for (x, z), t in top.items():
            nb4 = [(x + 1, z), (x - 1, z), (x, z + 1), (x, z - 1)]
            edge = any(c not in top for c in nb4)
            u = x + z
            if edge:
                for y in range(bottom, hull_y + 1):
                    out[(x, y, z)] = glass if (y == hull_y - 1 and u % 3 == 0 and hull_y - bottom > 3) else hull
                if t == hull_y:
                    continue
            out[(x, hull_y, z)] = DECK if t == hull_y else SUPER
            if t > hull_y + 1:
                lower = min(top.get(c, hull_y) for c in nb4)
                for y in range(min(lower, t - 1) + 1, t + 1):
                    if y == t:
                        out[(x, y, z)] = SUPER
                    elif y > lower:   # a face of the superstructure
                        h = (y - hull_y - 1) % level
                        out[(x, y, z)] = glass if 1 <= h <= level - 2 else SUPER
        for (x, z) in mast:
            for y in range(top[(x, z)] + 1, f.y(cells[(x, z)]) + 1):
                out[(x, y, z)] = "iron_bars"
        return out

    def cells_for(self, box) -> dict:
        x1, z1, x2, z2 = box
        out = {}
        for comp in self.items:
            j = min(comp)
            x, z = self.f.x0 + j % self.f.cols, self.f.z0 + j // self.f.cols
            if x1 <= x <= x2 and z1 <= z <= z2:
                out.update(self.boat(comp))
        return out

    def figures(self) -> dict:
        sizes = sorted(len(c) * self.f.scale ** 2 for c in self.items)
        return {"boats": len(self.items), "dropped": self.dropped, "m2": round(sum(sizes)),
                "largest_m2": round(sizes[-1]) if sizes else 0,
                "by_size_m2": dict(Counter(min(400, int(s // 50) * 50) for s in sizes))}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("slug")
    ap.add_argument("what", choices=["plan", "write"])
    ap.add_argument("--osm", required=True, help="the map file in app/out/geo")
    ap.add_argument("--server-stopped", action="store_true")
    ap.add_argument("--say", help="the request in the person's words, for the build list")
    a = ap.parse_args()
    b = Boats(a.slug, a.osm)
    fig = b.figures()
    if a.what == "plan":
        say(f"boats: {fig['boats']} ({fig['m2']:,} m2, largest {fig['largest_m2']} m2), {fig['dropped']} patches dropped",
            a.slug, fig, "boats_plan")
        return
    w = write_pass(a.slug, f"{a.slug}-boats", a.say or f"{a.slug}: boats in the harbours from the scan", "claude",
                   b.cells_for, b.f.box, skills=["osm-structures"],
                   sources=["IGN LiDAR HD (Etalab Open Licence 2.0)", "OpenStreetMap (ODbL)"],
                   server_stopped=a.server_stopped)
    say(f"boats written: {fig['boats']}, {w['cells']:,} cells in {w['seconds']}s", a.slug, {**fig, **w}, "boats_write")


if __name__ == "__main__":
    main()
