"""Stage 8: the ground and the sea, from the laser scan and the map, at any scale.

    PYTHONPATH=app python3 app/generators/circuit/ground.py <slug> plan
    PYTHONPATH=app python3 app/generators/circuit/ground.py <slug> write --server-stopped

Every column of the area gets the scan's bare ground as a shell: its top block, and filler down to
where its lowest neighbour's top is (so steps and cliffs have faces), at least two blocks: the
surface and what holds it up, never down to bedrock (WORLD_CONFIG.md). The sea is wherever the
scan's ground is at or under sea level (or missing), or moored boats it called ground (`sea.py`): a floor that deepens away from the shore, and
water up to sea level, held in by the land. Swimming pools are basins of water. The track strip's
columns are left to the strip (over a tunnel, the ground goes on above its roof).

Top blocks: roads `gray_concrete` (not a track block), footways and squares `polished_andesite`,
parks, gardens and vegetation the scan shows (surface well over ground, no building) `grass_block`
over dirt, steep faces `stone`, piers `smooth_stone`, everything else paved `polished_andesite`.
"""
from __future__ import annotations

import argparse
import json
import math
import zlib
import sys
from array import array
from collections import Counter, deque
from pathlib import Path

APP = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(APP), str(APP / "generators")]
from generators.circuit.common import GEO, Frame, Raster, area_mask, circuit_dir, say, write_pass  # noqa: E402
from generators.circuit.rasterize import band, features, fill, rings_of, ring_xz  # noqa: E402
from generators.circuit.sea import false_land  # noqa: E402
from generators.circuit.strip import load_mask  # noqa: E402

SEA_AT_M = 0.3          # scan ground at or under this is sea
SHORE_DEPTH_M = 1.5     # water depth at the shore
SLOPE = 0.5             # metres deeper for each metre from the shore: a short ramp, then the flat bed
MAX_DEPTH_M = 4.0       # then flat: a stepped floor deeper down shows through clear water as contour bands
DEEP_MIX = ["gravel", "mud", "gravel", "clay", "mud", "gravel", "tuff", "mud"]   # the deep floor, dark
POOL_DEPTH_M = 2.0
STEEP = 1.5             # metres of rise in one block: a face of rock

# surface kinds (one byte each)
PAVED, ROAD, FOOT, GREEN, STEEP_K, PIER, BUILT, SEA, POOL, FLAT = range(10)
TOPS = {PAVED: "polished_andesite", ROAD: "gray_concrete", FOOT: "polished_andesite", GREEN: "grass_block",
        STEEP_K: "stone", PIER: "smooth_stone", BUILT: "stone", SEA: "sand", POOL: "smooth_quartz", FLAT: "grass_block"}
FILLER = {GREEN: "dirt", FLAT: "dirt"}
# mixes, chosen by a hash so a rerun lays the same: paving by 4x4 patch, rock faces and the sea floor by cell
PAVE_MIX = ["polished_andesite", "polished_andesite", "polished_andesite", "stone_bricks", "smooth_stone",
            "polished_andesite", "andesite"]
ROCK_MIX = ["stone", "stone", "andesite", "cobblestone", "stone", "tuff", "mossy_cobblestone", "stone"]
SEABED_MIX = ["sand", "sand", "sand", "gravel", "sand", "clay", "sand", "gravel"]


def pick(mix: list, *key) -> str:
    return mix[zlib.crc32(repr(key).encode()) % len(mix)]
AREA_M = 300.0          # the circuit's area: the lap plus this much
GREEN_TAGS = {("leisure", "park"), ("leisure", "garden"), ("landuse", "grass"), ("natural", "wood"),
              ("landuse", "forest"), ("landuse", "meadow"), ("landuse", "orchard"), ("landuse", "flowerbed"),
              ("natural", "scrub"), ("leisure", "pitch"), ("natural", "grassland")}
ROAD_W = {"primary": 5.0, "secondary": 4.5, "tertiary": 4.0, "residential": 3.5, "unclassified": 3.5,
          "service": 2.5, "living_street": 3.0, "trunk": 5.5, "primary_link": 3.0, "secondary_link": 3.0,
          "tertiary_link": 3.0, "raceway": 5.0}  # half widths in metres
FOOT_W = {"footway": 1.0, "pedestrian": 3.0, "steps": 1.0, "path": 0.8, "cycleway": 1.0}


class Ground:
    def __init__(self, slug: str, osm: str, strip: bool = True):
        self.slug = slug
        self.f = f = Frame.load(slug)
        self.area = area_mask(f, AREA_M)
        self.chunks = {((f.x0 + j % f.cols) >> 4, (f.z0 + j // f.cols) >> 4) for j in range(0, f.cols * f.rows) if self.area[j]}
        self.G0 = Raster.load(f, "ground").v
        self.chunks |= {((f.x0 + j % f.cols) >> 4, (f.z0 + j // f.cols) >> 4) for j in range(0, f.cols * f.rows)
                        if not self.area[j] and (self.G0[j] != self.G0[j] or self.G0[j] <= SEA_AT_M)}
        self.G = Raster.load(f, "ground")
        self.S = Raster.load(f, "surface")
        self.cols, self.rows = f.cols, f.rows
        self.mask = load_mask(slug) if strip else {}   # no strip: the ground everywhere (the circuit is reserved apart)
        self.kind = array("b", [PAVED]) * (self.cols * self.rows)
        self.top = array("h", [0]) * (self.cols * self.rows)
        self.false = false_land(f, osm)
        from generators.circuit.vegetation import green_mask
        sp = circuit_dir(slug) / "styles.json"
        idx = json.loads(sp.read_text()).get("photos", "") if sp.exists() else ""
        self.green = green_mask(f, idx) if idx else bytearray([1]) * (f.cols * f.rows)
        self._classify(osm)

    def i(self, x: int, z: int) -> int:
        return (z - self.f.z0) * self.cols + (x - self.f.x0)

    def _paint(self, cells, k, only=None) -> None:
        x0, z0 = self.f.x0, self.f.z0
        for x, z in cells:
            c, r = x - x0, z - z0
            if 0 <= c < self.cols and 0 <= r < self.rows:
                j = r * self.cols + c
                if only is None or self.kind[j] in only:
                    self.kind[j] = k

    def _classify(self, osm: str) -> None:
        f, G, S = self.f, self.G.v, self.S.v
        feats = features(GEO / osm)
        built: set = set()
        for ft in feats:
            t = ft.get("tags", {})
            rings = rings_of(ft)
            if not rings:
                if ft["kind"] == "way" and t.get("highway") and t.get("area") != "yes":
                    hw = t["highway"]
                    half = ROAD_W.get(hw) or FOOT_W.get(hw)
                    if half and t.get("tunnel") not in ("yes", "building_passage"):
                        cells = band(ring_xz(f, ft["points"]), f.blocks(half))
                        self._paint(cells, ROAD if hw in ROAD_W else FOOT, only={PAVED, GREEN})
                continue
            xz = [ring_xz(f, r) for r in rings]
            if "building" in t or "building:part" in t:
                built |= fill(xz)
            elif any((k, t.get(k)) in GREEN_TAGS for k, _ in GREEN_TAGS):
                self._paint(fill(xz), GREEN, only={PAVED})
            elif t.get("man_made") == "pier":
                self._paint(fill(xz), PIER)
            elif t.get("leisure") == "swimming_pool":
                self._paint(fill(xz), POOL)
            elif t.get("highway") in ("pedestrian", "footway") or t.get("place") == "square":
                self._paint(fill(xz), FOOT, only={PAVED, GREEN})
        self._paint(built, BUILT)
        # the sea, vegetation the scan shows, steep faces
        n = self.cols * self.rows
        for j in range(n):
            g = G[j]
            k = self.kind[j]
            if math.isnan(g) or (g <= SEA_AT_M and k not in (PIER, BUILT)) or (self.false[j] and k not in (PIER, BUILT)):
                self.kind[j] = SEA
                continue
            if k == PAVED and S[j] - g > 2.5 and self.green[j] == 1:
                self.kind[j] = GREEN   # vegetation the scan shows, where the aerial photo is green too
        cols = self.cols
        for j in range(n):
            if self.kind[j] in (SEA, BUILT, POOL, PIER) or not self.area[j]:
                continue
            g = G[j]
            c = j % cols
            rise = 0.0
            for dj in ((-1 if c else 0), (1 if c < cols - 1 else 0), -cols, cols):
                q = j + dj
                if dj and 0 <= q < n and not math.isnan(G[q]):
                    rise = max(rise, abs(G[q] - g))
            if rise >= STEEP * f.scale:
                self.kind[j] = STEEP_K
        # outside the area: the sea goes on where the scan has sea (so the view out to sea has no edge);
        # elsewhere the flat world's own ground (grass at y 0), in the chunks the area touches
        for j in range(n):
            if not self.area[j]:
                g = G[j]
                self.kind[j] = SEA if (math.isnan(g) or g <= SEA_AT_M) else FLAT
        # tops: the scan's ground; the sea floor deepens with distance from the shore
        dist = self._shore_distance()
        for j in range(n):
            if self.kind[j] == SEA:
                depth = min(MAX_DEPTH_M, SHORE_DEPTH_M + SLOPE * dist[j] * f.scale)
                self.top[j] = f.sea_y - max(1, round(depth / f.vscale))
            elif self.kind[j] == FLAT:
                self.top[j] = 0
            elif self.kind[j] == POOL:
                self.top[j] = f.y(G[j]) - round(POOL_DEPTH_M / f.vscale) - 1
            else:
                self.top[j] = f.y(G[j])

    def _shore_distance(self) -> array:
        """Blocks from each sea cell to the nearest land (4-connected steps)."""
        n, cols = self.cols * self.rows, self.cols
        big = 30000
        dist = array("H", [big]) * n
        q = deque()
        for j in range(n):
            if self.kind[j] != SEA:
                dist[j] = 0
                q.append(j)
        while q:
            j = q.popleft()
            d = dist[j] + 1
            c = j % cols
            for dj in ((-1 if c else 0), (1 if c < cols - 1 else 0), -cols, cols):
                k = j + dj
                if dj and 0 <= k < n and dist[k] > d:
                    dist[k] = d
                    q.append(k)
        return dist

    def cells_for(self, box) -> dict:
        x1, z1, x2, z2 = box
        f, cols, rows = self.f, self.cols, self.rows
        out: dict = {}
        sea_y = f.sea_y
        for z in range(z1, z2 + 1):
            r = z - f.z0
            if not 0 <= r < rows:
                continue
            for x in range(x1, x2 + 1):
                c = x - f.x0
                if not 0 <= c < cols:
                    continue
                if (x >> 4, z >> 4) not in self.chunks:
                    continue
                j = r * cols + c
                k, top = self.kind[j], self.top[j]
                m = self.mask.get((x, z))
                if m and not m[2]:
                    continue  # the strip's own column
                low = top
                for dc, dr in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                    cc, rr = c + dc, r + dr
                    if 0 <= cc < cols and 0 <= rr < rows:
                        low = min(low, self.top[rr * cols + cc])
                bottom = min(top - 2, low - 1)
                if m:  # over a tunnel: ground only above its roof
                    if top <= m[1] + 1:
                        continue
                    bottom = max(bottom, m[1] + 1)
                if k == SEA:
                    deep = top <= sea_y - round(MAX_DEPTH_M / f.vscale)
                    if self.area[j] and sea_y - 2 > top and not deep \
                            and zlib.crc32(f"{x // 3},{z // 3}".encode()) % 4 == 0:
                        top -= 1   # the shallow floor's steps broken up: a patch a block deeper
                    out[(x, top, z)] = pick(DEEP_MIX if deep else SEABED_MIX, x // 2, z // 2)
                    out[(x, top - 1, z)] = "stone"
                    for y in range(top + 1, sea_y + 1):
                        out[(x, y, z)] = "water"
                    if self.false[j]:  # a boat the scan called ground: clear the island a first pass laid
                        for y in range(sea_y + 1, f.y(self.G.v[j]) + 2):
                            out[(x, y, z)] = "air"
                    if not self.area[j]:  # past the area: the flat world's land above the sea goes
                        for y in range(sea_y + 1, 1):
                            out[(x, y, z)] = "air"
                    continue
                if k == POOL:
                    rim = f.y(self.G.v[j])
                    out[(x, top, z)] = "smooth_quartz"
                    out[(x, top - 1, z)] = "stone"
                    for y in range(top + 1, rim):
                        out[(x, y, z)] = "water"
                    continue
                out[(x, top, z)] = (pick(PAVE_MIX, x // 4, z // 4) if k == PAVED
                                    else pick(ROCK_MIX, x, top, z) if k == STEEP_K else TOPS[k])
                fill_b = FILLER.get(k, "stone")
                for y in range(max(bottom, -63), top):
                    b = fill_b if y >= top - 2 else "stone"
                    if b == "stone" and y > low:   # a face that shows: patched rock, not one grey
                        b = pick(ROCK_MIX, x, y, z)
                    out[(x, y, z)] = b
        return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("slug")
    ap.add_argument("what", choices=["plan", "write"])
    ap.add_argument("--osm", required=True, help="the map file in app/out/geo")
    ap.add_argument("--server-stopped", action="store_true")
    ap.add_argument("--say", help="the request in the person's words, for the build list")
    ap.add_argument("--outside-sea", action="store_true",
                    help="rewrite only the sea past the circuit's area, out to the frame's edge")
    ap.add_argument("--harbour", action="store_true",
                    help="rewrite only the moored boats the scan called ground (sea.py), as sea")
    ap.add_argument("--no-strip", action="store_true",
                    help="lay the ground everywhere, the old track strip's columns too: for a world where the "
                         "circuit's space is reserved by its own pass (mvp/place/reservation.py)")
    a = ap.parse_args()
    g = Ground(a.slug, a.osm, strip=not a.no_strip)
    if a.outside_sea:
        f, cols = g.f, g.cols
        def only_outside(box):
            return {k: v for k, v in g.cells_for(box).items()
                    if not g.area[(k[2] - f.z0) * cols + (k[0] - f.x0)] and g.kind[(k[2] - f.z0) * cols + (k[0] - f.x0)] == SEA}
        fig = write_pass(a.slug, f"{a.slug}-outside-sea", a.say or f"{a.slug}: the sea out to the frame's edge", "claude",
                         only_outside, g.f.box, skills=["real-terrain"], sources=["IGN LiDAR HD (Etalab Open Licence 2.0)"],
                         server_stopped=a.server_stopped, dry_run=a.what == "plan")
        say(f"outside sea {'planned' if a.what == 'plan' else 'written'}: {fig['cells']:,} cells", a.slug, fig, f"outside_sea_{a.what}")
        return
    if a.harbour:
        f, cols = g.f, g.cols
        def only_false(box):
            return {k: v for k, v in g.cells_for(box).items() if g.false[(k[2] - f.z0) * cols + (k[0] - f.x0)]}
        fig = write_pass(a.slug, f"{a.slug}-harbour", a.say or f"{a.slug}: the harbours cleared of false islands", "claude",
                         only_false, g.f.box, skills=["real-terrain"],
                         sources=["IGN LiDAR HD (Etalab Open Licence 2.0)", "OpenStreetMap (ODbL)"],
                         server_stopped=a.server_stopped, dry_run=a.what == "plan")
        say(f"harbour {'planned' if a.what == 'plan' else 'written'}: {sum(g.false):,} columns back to sea, {fig['cells']:,} cells",
            a.slug, fig, f"harbour_{a.what}")
        return
    kinds = Counter(g.kind)
    names = {PAVED: "paved", ROAD: "road", FOOT: "footway", GREEN: "green", STEEP_K: "steep", PIER: "pier",
             BUILT: "under buildings", SEA: "sea", POOL: "pool", FLAT: "outside the area"}
    share = ", ".join(f"{names[k]} {100 * v / len(g.kind):.1f}%" for k, v in kinds.most_common())
    if a.what == "plan":
        sample = g.cells_for((g.f.x0 + 1000, g.f.z0 + 1000, g.f.x0 + 1255, g.f.z0 + 1255))
        say(f"ground: {share}; a 256 x 256 sample is {len(sample):,} cells", a.slug,
            {"share": {names[k]: v for k, v in kinds.items()}, "sample_cells": len(sample)}, "ground_plan")
        return
    def free_ground(box):
        """The ground, less the columns of the world's circuit reservation: terrain is laid around it, never in it."""
        from bridge import reserved
        cells = g.cells_for(box)
        m = reserved.mask()
        return cells if m is None else {k: v for k, v in cells.items() if not m.kind(k[0], k[2])}
    fig = write_pass(a.slug, f"{a.slug}-ground", a.say or f"{a.slug}: ground and sea", "claude", free_ground,
                     g.f.box, skills=["real-terrain", "scar-terraform"],
                     sources=["IGN LiDAR HD (Etalab Open Licence 2.0)", "OpenStreetMap (ODbL)"],
                     server_stopped=a.server_stopped)
    say(f"ground written: {fig['cells']:,} cells, {fig['chunks']} chunks in {fig['seconds']}s; {share}", a.slug, fig, "ground_write")


if __name__ == "__main__":
    main()
