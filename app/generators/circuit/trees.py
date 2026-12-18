"""Stage 11: trees from the laser scan, at any scale.

    PYTHONPATH=app python3 app/generators/circuit/trees.py <slug> plan --osm <map>
    PYTHONPATH=app python3 app/generators/circuit/trees.py <slug> write --osm <map> --server-stopped

The scan's surface minus its ground is the canopy height wherever no building stands. Every canopy
cell becomes leaves from the crown's underside up to the scan's own canopy top, so each tree's crown
has its real outline and height. Trunks stand at the canopy's local peaks. A tall peak with a small
crown is a palm: it gets a palm's trunk and fronds instead of the scan's blob. Species are spread
over the crowns from their trunks. Nothing goes into the track strip's columns, the sea, buildings
or the landmark footprints.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
import zlib
from array import array
from collections import Counter, deque
from pathlib import Path

APP = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(APP), str(APP / "generators")]
from generators.circuit.common import GEO, TOP_Y, Frame, Raster, area_mask, circuit_dir, say, write_pass  # noqa: E402
from generators.circuit.rasterize import features, fill, ring_xz, rings_of  # noqa: E402
from generators.circuit.sea import false_land  # noqa: E402
from generators.circuit.strip import load_mask  # noqa: E402

AREA_M = 300.0
SEA_M = 0.3
MIN_CANOPY_M = 2.0     # lower than this over the ground is a hedge, a car or a wall top: left out
MAX_CANOPY_M = 25.0    # higher is a mast, a crane or a building edge
BUSH_M = 3.5           # canopies under this are bushes: leaves from the ground up
MIN_PATCH_M2 = 2.0     # smaller canopy patches are lamp posts and signs
PEAK_R_M = 2.0         # a trunk stands at the highest canopy cell within this radius
MIN_TRUNK_M = 4.0
PALM_MIN_M = 6.0       # a palm: at least this tall ...
PALM_MAX_M = 22.0
PALM_CROWN_M2 = 20.0   # ... with at most this much crown near its top
GAP_BLOCKS = 2         # no canopy this close to a building
NEAR_ROOF_M = 4.0      # within this of a building, a canopy ...
ROOF_TOL_M = 2.0       # ... this near the building's roof height is the building's own
CORE_M = 1.0           # a crown keeps a core when shrunk by this; a thinner strip is not a tree
LEAVES = ["oak_leaves", "oak_leaves", "dark_oak_leaves", "jungle_leaves", "azalea_leaves", "spruce_leaves"]
LOG = {"oak_leaves": "oak_log", "dark_oak_leaves": "dark_oak_log", "jungle_leaves": "jungle_log",
       "azalea_leaves": "oak_log", "spruce_leaves": "spruce_log"}
PALM_TRUNK, PALM_FROND = "stripped_jungle_log", "jungle_leaves"


def leaf(b: str) -> str:
    return f"{b}[persistent=true]"


class Trees:
    def __init__(self, slug: str, osm: str):
        self.f = f = Frame.load(slug)
        self.G, self.S = Raster.load(f, "ground").v, Raster.load(f, "surface").v
        self.area = area_mask(f, AREA_M)
        self.mask = load_mask(slug)
        cols, rows = f.cols, f.rows
        n = cols * rows
        blocked = bytearray(n)
        # buildings: the map's footprints, the scan's own (as buildings.py finds them) and landmarks
        from generators.circuit.buildings import Buildings
        b = Buildings(slug, osm)
        built = set()
        for _, _, cells, _ in b.items:
            built |= cells
        for ft in features(GEO / osm):
            t = ft.get("tags", {})
            if rings_of(ft) and ("building" in t or "building:part" in t or t.get("leisure") == "swimming_pool"
                                 or t.get("man_made") == "pier"):
                built |= fill([ring_xz(f, r) for r in rings_of(ft)], clip=f.box)
        # the roof height near each building, carried out a few metres: a "canopy" that high beside a
        # building is its eaves, a tower or a terrace the footprint missed
        near = array("f", [math.nan]) * n
        q = deque()
        reach = round(NEAR_ROOF_M / f.scale)
        dist = bytearray(n)
        for x, z in built:
            c, r = x - f.x0, z - f.z0
            if 0 <= c < cols and 0 <= r < rows:
                j = r * cols + c
                blocked[j] = 1
                near[j] = self.S[j]
                q.append(j)
        while q:
            j = q.popleft()
            if dist[j] >= reach:
                continue
            c = j % cols
            for d in ((-1 if c else 0), (1 if c < cols - 1 else 0), -cols, cols):
                k = j + d
                if d and 0 <= k < n and near[k] != near[k]:
                    near[k], dist[k] = near[j], dist[j] + 1
                    if dist[k] <= GAP_BLOCKS:
                        blocked[k] = 1
                    q.append(k)
        self.near = near
        self.built = built
        for x, z in self.mask:
            c, r = x - f.x0, z - f.z0
            if 0 <= c < cols and 0 <= r < rows:
                blocked[r * cols + c] = 1
        false = false_land(f, osm)
        # the aerial photos: where they plainly show something other than vegetation (a roof, a wall,
        # paving), the scan's tall surface is a building edge, not a tree (fwhip: "box trees")
        from generators.circuit.vegetation import green_mask
        photos = json.loads((circuit_dir(slug) / "styles.json").read_text()).get("photos")
        not_green = green_mask(f, photos) if photos else bytearray(n)
        # canopy height where trees may stand
        H = array("f", bytes(4 * n))
        for j in range(n):
            if blocked[j] or not self.area[j]:
                continue
            g, s = self.G[j], self.S[j]
            if g != g or s != s or g <= SEA_M or false[j] or not_green[j] == 2:
                continue
            h = s - g
            if near[j] == near[j] and abs(s - near[j]) < ROOF_TOL_M:
                continue
            if MIN_CANOPY_M <= h <= MAX_CANOPY_M:
                H[j] = h
        self._drop_small(H)
        self.H = H
        self.peaks = self._peaks()
        self.label = self._labels()

    def _drop_small(self, H) -> None:
        f, cols, n = self.f, self.f.cols, len(H)
        min_cells = MIN_PATCH_M2 / (f.scale * f.scale)
        seen = bytearray(n)
        for j0 in range(n):
            if not H[j0] or seen[j0]:
                continue
            comp, stack = [], [j0]
            seen[j0] = 1
            while stack:
                j = stack.pop()
                comp.append(j)
                c = j % cols
                for d in ((-1 if c else 0), (1 if c < cols - 1 else 0), -cols, cols):
                    k = j + d
                    if d and 0 <= k < n and H[k] and not seen[k]:
                        seen[k] = 1
                        stack.append(k)
            if len(comp) < min_cells or not self._core(H, comp):
                for j in comp:
                    H[j] = 0.0

    def _core(self, H, comp) -> bool:
        """Whether some cell of the patch has canopy all round it to CORE_M."""
        cols, k = self.f.cols, max(1, round(CORE_M / self.f.scale))
        n = len(H)
        for j in comp:
            if all(0 <= j + dr * cols + dc < n and H[j + dr * cols + dc]
                   for dr in (-k, 0, k) for dc in (-k, 0, k)):
                return True
        return False

    def _peaks(self) -> list[tuple[int, float, bool]]:
        """(cell, height, palm) at each local canopy peak."""
        f, H, cols, rows = self.f, self.H, self.f.cols, self.f.rows
        r = max(1, round(PEAK_R_M / f.scale))
        win = round(3.0 / f.scale)
        out = []
        for j in range(len(H)):
            h = H[j]
            if h < MIN_TRUNK_M:
                continue
            c0, r0 = j % cols, j // cols
            if c0 < win or r0 < win or c0 >= cols - win or r0 >= rows - win:
                continue
            top = True
            for dr in range(-r, r + 1):
                base = j + dr * cols
                for dc in range(-r, r + 1):
                    k = base + dc
                    if H[k] > h or (H[k] == h and k < j):
                        top = False
                        break
                if not top:
                    break
            if not top:
                continue
            crown = sum(1 for dr in range(-win, win + 1) for dc in range(-win, win + 1)
                        if H[j + dr * cols + dc] >= 0.6 * h) * f.scale * f.scale
            ring = [H[j + round(win * math.sin(a / 8 * math.pi)) * cols + round(win * math.cos(a / 8 * math.pi))]
                    for a in range(16)]
            open_round = sum(1 for v in ring if v < 0.4 * h) >= 10   # a palm stands apart
            out.append((j, h, PALM_MIN_M <= h <= PALM_MAX_M and crown <= PALM_CROWN_M2 and open_round))
        return out

    def _labels(self) -> array:
        """Each canopy cell's nearest trunk (by steps through the canopy), as an index into peaks; -1 none."""
        H, cols, n = self.H, self.f.cols, len(self.H)
        lab = array("i", [-1]) * n
        q = deque()
        for i, (j, _, _) in enumerate(self.peaks):
            lab[j] = i
            q.append(j)
        while q:
            j = q.popleft()
            c = j % cols
            for d in ((-1 if c else 0), (1 if c < cols - 1 else 0), -cols, cols):
                k = j + d
                if d and 0 <= k < n and H[k] and lab[k] < 0:
                    lab[k] = lab[j]
                    q.append(k)
        return lab

    def species(self, i: int) -> str:
        return LEAVES[zlib.crc32(str(self.peaks[i][0]).encode()) % len(LEAVES)]

    def cells_for(self, box) -> dict:
        f, H, G, S, cols = self.f, self.H, self.G, self.S, self.f.cols
        x1, z1, x2, z2 = box
        out: dict = {}
        palm = {i for i, p in enumerate(self.peaks) if p[2]}
        for z in range(z1, z2 + 1):
            r = z - f.z0
            if not 0 <= r < f.rows:
                continue
            for x in range(x1, x2 + 1):
                c = x - f.x0
                if not 0 <= c < cols:
                    continue
                j = r * cols + c
                h = H[j]
                if not h:
                    continue
                i = self.label[j]
                if i in palm:
                    continue
                g = G[j]
                kind = self.species(i) if i >= 0 else "oak_leaves"
                gy = f.y(g)
                top = min(TOP_Y, f.y(S[j]))
                under = gy + 1 if h < BUSH_M else f.y(g + max(2.0, 0.45 * h))
                for y in range(max(gy + 1, under), top + 1):
                    out[(x, y, z)] = leaf(kind)
        for i, (j, h, is_palm) in enumerate(self.peaks):
            x, z = f.x0 + j % cols, f.z0 + j // cols
            if not (x1 <= x <= x2 and z1 <= z <= z2):
                continue
            gy = f.y(G[j])
            top = min(TOP_Y - 2, f.y(S[j]))
            if is_palm:
                palm: dict = {}
                self._palm(palm, x, gy, z, top, i)
                keep = {k: v for k, v in palm.items() if (k[0], k[2]) not in self.mask and (k[0], k[2]) not in self.built}
                if all(k in keep for k, v in palm.items() if v == PALM_TRUNK):
                    out.update(keep)   # fronds over the track or a roof are trimmed; a trunk leaning there, no palm
                continue
            log = LOG[self.species(i)]
            trunk_top = f.y(G[j] + 0.7 * h)
            thick = h >= 14.0
            for y in range(gy + 1, trunk_top + 1):
                for dx, dz in ((0, 0), (1, 0), (0, 1), (1, 1)) if thick else ((0, 0),):
                    out[(x + dx, y, z + dz)] = log
        return out

    def _palm(self, out: dict, x: int, gy: int, z: int, top: int, i: int) -> None:
        """A slim trunk with a slight lean, a head of fronds arching out and down."""
        f = self.f
        rot = zlib.crc32(str(i).encode()) % 8
        lean = ((1, 0), (0, 1), (-1, 0), (0, -1))[rot % 4]
        head = top - 1
        hgt = head - gy
        for y in range(gy + 1, head + 1):
            k = (y - gy) / max(1, hgt)
            out[(x + round(lean[0] * k * k * 2), y, z + round(lean[1] * k * k * 2))] = PALM_TRUNK
        hx, hz = x + lean[0] * 2, z + lean[1] * 2
        out[(hx, head + 1, hz)] = leaf(PALM_FROND)
        reach = max(4, round(3.5 / f.scale))
        for a in range(8):
            ang = (a + rot / 8) * math.pi / 4
            ux, uz = math.cos(ang), math.sin(ang)
            for s in range(1, reach + 1):
                t = s / reach
                dy = round(1.5 * t - 4.0 * t * t)   # up a little, then down
                out[(hx + round(ux * s), head + 1 + dy, hz + round(uz * s))] = leaf(PALM_FROND)
        for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            out[(hx + dx, head + 1, hz + dz)] = leaf(PALM_FROND)

    def figures(self) -> dict:
        canopy = sum(1 for h in self.H if h)
        palms = sum(1 for p in self.peaks if p[2])
        return {"canopy_m2": round(canopy * self.f.scale ** 2), "trees": len(self.peaks), "palms": palms,
                "species": dict(Counter(self.species(i) for i, p in enumerate(self.peaks) if not p[2]))}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("slug")
    ap.add_argument("what", choices=["plan", "write"])
    ap.add_argument("--osm", required=True, help="the map file in app/out/geo")
    ap.add_argument("--server-stopped", action="store_true")
    ap.add_argument("--say", help="the request in the person's words, for the build list")
    a = ap.parse_args()
    t = Trees(a.slug, a.osm)
    fig = t.figures()
    if a.what == "plan":
        say(f"trees: {fig['trees']} trunks ({fig['palms']} palms), {fig['canopy_m2']:,} m2 of canopy", a.slug, fig, "trees_plan")
        return
    w = write_pass(a.slug, f"{a.slug}-trees", a.say or f"{a.slug}: trees from the scan", "claude", t.cells_for, t.f.box,
                   skills=["synn0-nature", "real-terrain"],
                   sources=["IGN LiDAR HD (Etalab Open Licence 2.0)", "OpenStreetMap (ODbL)"],
                   server_stopped=a.server_stopped)
    say(f"trees written: {fig['trees']} trunks ({fig['palms']} palms), {w['cells']:,} cells in {w['seconds']}s", a.slug,
        {**fig, **w}, "trees_write")


if __name__ == "__main__":
    main()
