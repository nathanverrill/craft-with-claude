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
DECK = "birch_planks"          # the teak aft deck
FOREDECK = "smooth_quartz"     # white forward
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
        self.S, self.G = S, G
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
        """The patch drawn as yachts: its long axis and size from the scan (principal axes), split into
        hulls side by side where it is wider than one beam (yachts moor stern-to, abreast), each a
        clean hull with a pointed bow away from the land, a teak deck and stepped white decks over it,
        as many as the scan's height shows."""
        f, S, cols = self.f, self.S, self.f.cols
        pts = [complex(f.x0 + j % cols + 0.5, f.z0 + j // cols + 0.5) for j in comp]
        hs = sorted(S[j] for j in comp if S[j] == S[j])
        if not hs:
            return {}
        c0 = sum(pts) / len(pts)
        sxx = sum((p - c0).real ** 2 for p in pts)
        szz = sum((p - c0).imag ** 2 for p in pts)
        sxz = sum((p - c0).real * (p - c0).imag for p in pts)
        ang = 0.5 * math.atan2(2 * sxz, sxx - szz)
        u = complex(math.cos(ang), math.sin(ang))   # the long axis
        v = u * 1j
        us = [((p - c0) / u).real for p in pts]
        vs = [((p - c0) / u).imag for p in pts]
        u_lo, u_hi, v_lo, v_hi = min(us), max(us), min(vs), max(vs)
        length = u_hi - u_lo
        width = v_hi - v_lo
        if length < 4 / f.scale:
            return {}
        # the bow points away from the land: the end with more land near it is the stern
        G = self.G

        def landish(q):
            x, z = math.floor(q.real), math.floor(q.imag)
            c, r = x - f.x0, z - f.z0
            if not (0 <= c < cols and 0 <= r < f.rows):
                return 0
            g = G[r * cols + c]
            return 1 if g == g and g > SEA_M else 0
        reach = 6 / f.scale
        a_end = sum(landish(c0 + u * (u_lo - reach * k / 3) + v * dv) for k in range(1, 4) for dv in (v_lo, 0, v_hi))
        b_end = sum(landish(c0 + u * (u_hi + reach * k / 3) + v * dv) for k in range(1, 4) for dv in (v_lo, 0, v_hi))
        if a_end < b_end:   # land past u_hi: flip so the stern is at u_lo
            u, v = -u, -v
            u_lo, u_hi, v_lo, v_hi = -u_hi, -u_lo, -v_hi, -v_lo
        beam = max(3 / f.scale, min(12 / f.scale, length / 3.6))
        n = max(1, round(width / beam))
        beam = width / n
        hull_m = max(BOAT_M, hs[len(hs) // 4])
        hull_y = f.y(hull_m)
        bottom = f.y(-DRAUGHT_M)
        levels = max(0, min(3, round((hs[int(len(hs) * 0.9)] - hull_m) / LEVEL_M)))
        if length * f.scale > 12:
            levels = max(1, levels)   # a yacht this long has a deckhouse, whatever the scan caught
        level = max(2, round(LEVEL_M / f.vscale))
        out = {}
        corners = [c0 + u * a + v * b for a in (u_lo, u_hi) for b in (v_lo, v_hi)]
        x1, x2 = math.floor(min(c.real for c in corners)), math.ceil(max(c.real for c in corners))
        z1, z2 = math.floor(min(c.imag for c in corners)), math.ceil(max(c.imag for c in corners))
        for k in range(n):
            seed = zlib.crc32(f"{min(comp)}:{k}".encode())
            hull = HULLS[seed % len(HULLS)]
            glass = GLASS[(seed >> 8) % len(GLASS)]
            mid = v_lo + beam * (k + 0.5)
            half = beam / 2 - 0.5 / f.scale   # a gap between hulls moored abreast
            L = length * (0.85 + 0.15 * ((seed >> 4) % 4) / 3)   # not every yacht the same length
            top_of = {}

            def width_at(a):   # half-width a along the hull from the stern
                if a < 0 or a > L:
                    return -1
                if a < 0.62 * L:
                    return half * (0.9 + 0.1 * min(1, a / (0.1 * L)))
                return half * max(0.0, (L - a) / (0.38 * L)) ** 0.8
            for x in range(x1, x2 + 1):
                for z in range(z1, z2 + 1):
                    q = complex(x + 0.5, z + 0.5) - c0
                    a = (q / u).real - u_lo
                    b = (q / u).imag - mid
                    w = width_at(a)
                    if w < 0 or abs(b) > w:
                        continue
                    lv = 0   # how many decks of superstructure stand here
                    for i in range(levels):
                        lo_a, hi_a = (0.12 + 0.06 * i) * L, (0.62 - 0.07 * i) * L
                        if lo_a <= a <= hi_a and abs(b) <= w - (1 + i) / f.scale * 0.5 - 1:
                            lv = i + 1
                    top_of[(x, z)] = (a, abs(b), w, lv)
            for (x, z), (a, b, w, lv) in top_of.items():
                edge = any(c not in top_of for c in ((x + 1, z), (x - 1, z), (x, z + 1), (x, z - 1)))
                for y in range(bottom, hull_y):
                    out[(x, y, z)] = (glass if edge and y == hull_y - 2 and hull_y - bottom > 3
                                      and 0.15 * L < a < 0.6 * L else hull)
                out[(x, hull_y, z)] = hull if edge else (DECK if a < 0.12 * L else FOREDECK)
                if edge:
                    out[(x, hull_y + 1, z)] = "white_stained_glass_pane" if hull != "black_concrete" else "iron_bars"
                for i in range(lv):
                    base_y = hull_y + 1 + i * level
                    ring = any(top_of.get(c, (0, 0, 0, 0))[3] <= i for c in ((x + 1, z), (x - 1, z), (x, z + 1), (x, z - 1)))
                    for y in range(base_y, base_y + level):
                        if ring:
                            out[(x, y, z)] = glass if 0 < y - base_y < level - 0 else SUPER
                        else:
                            out[(x, y, z)] = "air" if y < base_y + level - 1 else SUPER
                    out[(x, base_y + level - 1, z)] = SUPER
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
