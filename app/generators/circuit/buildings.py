"""Stage 9: every building footprint raised to the scan's own roof, in its district's style, at any
scale.

    PYTHONPATH=app python3 app/generators/circuit/buildings.py <slug> plan
    PYTHONPATH=app python3 app/generators/circuit/buildings.py <slug> write --server-stopped

Footprints are OpenStreetMap's buildings. Each cell's roof is the scan's surface there (capped at the
build limit); the roof's own shape (pitches, setbacks, penthouses) comes from the scan cell by cell.
Outer walls go from the ground to the roof; inside, only the roof and the faces between roof heights:
a building is a shell, as the world's rules ask. Landmarks named in the style config's `landmarks`
are left out: their builders make them.

The style config (`circuits/<slug>/styles.json`, the district designer's):

    {"districts": [{"name": "...", "polygon": [[lat, lon], ...]}, ...],   first match wins
     "default": "<district name>",
     "styles": {"<district name>": {
         "walls": ["white_terracotta", ...],      one per building, chosen by its id
         "trim": "smooth_quartz",                 floor bands and corners
         "window": "light_gray_stained_glass_pane" or a block, "shopfront": "glass" (ground floor),
         "roof_flat": "smooth_stone", "roof_pitched": "terracotta", "parapet": "smooth_quartz_slab",
         "floor_m": 3.0, "bay_m": 3.5, "window_w_m": 1.5, "window_h_m": 1.5, "sill_m": 0.9,
         "shutters": "green_terracotta" or null, "balcony": "iron_bars" or null}},
     "landmarks": [{"name": "...", "osm_ids": [..], "builder": "..."}]}
"""
from __future__ import annotations

import argparse
import json
import math
import sys
import zlib
from collections import Counter
from pathlib import Path

APP = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(APP), str(APP / "generators")]
from generators.circuit.common import GEO, TOP_Y, Frame, Raster, area_mask, circuit_dir, say, write_pass  # noqa: E402
from generators.circuit.rasterize import fill, features, rings_of, ring_xz  # noqa: E402
from generators.circuit.strip import load_mask  # noqa: E402

AREA_M = 300.0
MIN_HEIGHT_M = 2.0      # a footprint whose roof the scan puts lower than this over the ground is a shelter
SCAN_MIN_M2 = 40.0      # the smallest building found in the scan alone
PITCHED = 0.35          # roof rise per block across that reads as a pitched roof
PITCHED_SHARE = 0.4     # a building is pitched if this share of its roof slopes like one (one roof a building)
TOWER_M = 30.0          # a building this tall from its base takes the Tower style, where there is one
PLINTH_H = 2            # blocks of plinth at the foot of every wall
SEG_MIN, SEG_MAX = 24, 36   # a long facade's wall block changes every this many blocks, at a trim pier
ROOF_LEVELS, ROOF_STEP = 3, 7   # a roof: at most this many levels, this many blocks apart
SPIKE_R = 3             # roof spikes narrower than 7 cells (3.5 m) are smoothed away
OPEN_R = 2              # footprint parts this many cells wide or less are dropped (an opening)
PENCIL_W_M, PENCIL_RATIO = 6.0, 3.0   # a scan-only item narrower than this and this many times taller goes
LIFT_CELLS = 400        # a flat roof this big carries a lift housing
N4 = ((1, 0), (-1, 0), (0, 1), (0, -1))

DEFAULT_STYLE = {"walls": ["white_terracotta", "smooth_sandstone", "light_gray_terracotta"], "trim": "smooth_quartz",
                 "window": "light_gray_stained_glass_pane", "shopfront": "glass", "roof_flat": "smooth_stone",
                 "roof_pitched": "terracotta", "parapet": "smooth_quartz", "floor_m": 3.0, "bay_m": 3.5,
                 "window_w_m": 1.5, "window_h_m": 1.5, "sill_m": 0.9, "shutters": None, "balcony": None}


def inside(poly, lat, lon) -> bool:
    hit = False
    for (a1, o1), (a2, o2) in zip(poly, poly[1:] + poly[:1]):
        if (a1 > lat) != (a2 > lat) and lon < o1 + (lat - a1) * (o2 - o1) / (a2 - a1):
            hit = not hit
    return hit


def opened(cells: set, r: int) -> set:
    """The footprint with every part r cells wide or less taken off: eroded r times, grown back r times
    (never past the footprint)."""
    core = set(cells)
    for _ in range(r):
        core = {p for p in core if all((p[0] + dx, p[1] + dz) in core for dx, dz in N4)}
    for _ in range(r):
        core = {(p[0] + dx, p[1] + dz) for p in core for dx, dz in N4 + ((0, 0),)} & cells
    return core


class Buildings:
    def __init__(self, slug: str, osm: str, landmarks: list[str] | None = None, paddock: bool = True):
        """landmarks: None for the town; else only the landmarks whose names contain none of these
        words, raised as plain shells in their district's style until their builders make them.
        paddock: leave out the scan-only buildings the style config's `paddock.scan_ids` names (race
        structures the scan was flown over, such as the pit-lane tents: `raceday.py` builds those); they
        are kept in `self.paddock_items` and, with paddock=False, stay in `items` as the world was built."""
        self.slug = slug
        self.f = f = Frame.load(slug)
        self.G, self.S = Raster.load(f, "ground"), Raster.load(f, "surface")
        self.area = area_mask(f, AREA_M)
        self.mask = load_mask(slug)
        sp = circuit_dir(slug) / "styles.json"
        self.cfg = json.loads(sp.read_text()) if sp.exists() else {}
        lms = self.cfg.get("landmarks", [])
        skip = {i for lm in lms for i in lm.get("osm_ids", [])}
        only = None
        if landmarks is not None:
            only = {i for lm in lms if not any(w.lower() in lm["name"].lower() for w in landmarks) for i in lm.get("osm_ids", [])}
        self.items = []   # (id, district, cells)
        owned: set = set()
        feats = [ft for ft in features(GEO / osm) if ("building" in ft.get("tags", {}) or "building:part" in ft.get("tags", {}))
                 and rings_of(ft) and (ft["id"] in only if only is not None else ft["id"] not in skip)]
        # parts first (they carry their own heights), then whole buildings fill what parts leave
        feats.sort(key=lambda ft: 0 if "building:part" in ft["tags"] else 1)
        for ft in feats:
            cells = fill([ring_xz(f, r) for r in rings_of(ft)], clip=f.box) - owned
            cells = {c for c in cells if self._in_area(c)}
            if not cells:
                continue
            owned |= cells
            lat, lon = f.latlon(*next(iter(cells)))
            self.items.append((ft["id"], self.district(lat, lon), cells, ft["tags"]))
        self.skipped = len(skip)
        self.paddock_items = []
        self._paddock = paddock
        self.from_scan = self._scan_buildings(owned) if only is None else 0

    def _scan_buildings(self, owned: set) -> int:
        """Buildings the map lacks: connected patches of smooth roof standing well over the ground
        (trees are rough, the sea is left to the sea), at least SCAN_MIN_M2 in plan."""
        f, G, S, cols, rows = self.f, self.G.v, self.S.v, self.f.cols, self.f.rows
        from generators.circuit.vegetation import green_mask
        idx = self.cfg.get("photos", "")
        green = green_mask(f, idx) if idx else bytearray(cols * rows)   # a dense canopy can be smooth
        tall = bytearray(cols * rows)  # 1 tall, 2 tall and smooth
        for r in range(1, rows - 1):
            for c in range(1, cols - 1):
                j = r * cols + c
                if not self.area[j]:
                    continue
                g, s = G[j], S[j]
                if g != g or s != s or g <= 0.3 or s - g < 3.0:
                    continue
                if (f.x0 + c, f.z0 + r) in owned or green[j] == 1:
                    continue
                rough = max(abs(S[j + d] - s) for d in (-1, 1, -cols, cols, -cols - 1, -cols + 1, cols - 1, cols + 1))
                tall[j] = 2 if rough <= 0.6 else 1
        seen = bytearray(cols * rows)
        found = 0
        min_cells = SCAN_MIN_M2 / (f.scale * f.scale)
        for j0 in range(cols * rows):
            if tall[j0] != 2 or seen[j0]:
                continue
            comp, stack = [], [j0]
            seen[j0] = 1
            while stack:
                j = stack.pop()
                comp.append(j)
                for d in (-1, 1, -cols, cols):
                    k = j + d
                    if 0 <= k < cols * rows and not seen[k] and (tall[k] == 2 or (tall[k] == 1 and tall[j] == 2)):
                        seen[k] = 1
                        stack.append(k)
            if len(comp) < min_cells:
                continue
            cells = {(f.x0 + j % cols, f.z0 + j // cols) for j in comp}
            lat, lon = f.latlon(*min(cells))
            found += 1
            item = (f"scan-{found}", self.district(lat, lon), cells, {})
            if self._paddock and item[0] in (self.cfg.get("paddock") or {}).get("scan_ids", []):
                self.paddock_items.append(item)   # numbered all the same, so the others keep their ids
                continue
            self.items.append(item)
        return found

    def _in_area(self, c) -> bool:
        cc, rr = c[0] - self.f.x0, c[1] - self.f.z0
        return 0 <= cc < self.f.cols and 0 <= rr < self.f.rows and self.area[rr * self.f.cols + cc]

    def district(self, lat, lon) -> str:
        for d in self.cfg.get("districts", []):
            if inside(d["polygon"], lat, lon):
                return d["name"]
        return self.cfg.get("default", "default")

    def style(self, district: str) -> dict:
        return {**DEFAULT_STYLE, **self.cfg.get("styles", {}).get(district, {})}

    def building(self, bid, district, cells, tags) -> dict:
        f = self.f
        st = self.style(district)
        h32 = zlib.crc32(str(bid).encode())
        ground = {c: self.G.at(*c) for c in cells}
        gvals = sorted(v for v in ground.values() if not math.isnan(v))
        if not gvals:
            return {}
        # slivers: parts of a footprint OPEN_R cells wide or less are wall fragments or the scan's edge
        # halo, not rooms; a footprint with nothing left goes, and so does a scan-only pencil
        cells = opened(cells, OPEN_R)
        if not cells:
            return {}
        ground = {c: ground[c] for c in cells}
        if str(bid).startswith("scan-"):
            xs, zs = [c[0] for c in cells], [c[1] for c in cells]
            width_m = min(max(xs) - min(xs) + 1, max(zs) - min(zs) + 1) * f.scale
            hs = sorted(v for v in (self.S.at(*c) - self.G.at(*c) for c in cells) if v == v)
            if width_m < PENCIL_W_M and hs and hs[len(hs) // 2] > PENCIL_RATIO * width_m:
                return {}
        base_m = gvals[len(gvals) // 10]  # the low side of the plot: the building stands on it
        base = f.y(base_m)
        roof = {}
        for c in cells:
            s = self.S.at(*c)
            g = ground[c] if not math.isnan(ground[c]) else base_m
            if math.isnan(s) or s - g < MIN_HEIGHT_M:
                s = g + MIN_HEIGHT_M if math.isnan(s) else max(s, g + MIN_HEIGHT_M)
            roof[c] = min(TOP_Y - 1, f.y(s))
        # smooth spikes (antennas, cranes, trees overhanging, the scan's noise): a median of the
        # SPIKE_R-square around each cell, so no roof part narrower than 2 * SPIKE_R + 1 cells stands
        # up alone as a pillar
        sm = {}
        span = range(-SPIKE_R, SPIKE_R + 1)
        for (x, z), y in roof.items():
            ring = sorted(roof[q] for q in ((x + dx, z + dz) for dx in span for dz in span) if q in roof)
            sm[(x, z)] = ring[len(ring) // 2]
        roof = sm
        # at most ROOF_LEVELS roof levels, ROOF_STEP blocks apart: the scan's surface steps a block at a
        # time, which reads as contour lines; a real roof is a few flat levels
        counts = Counter(roof.values())
        levels = []
        for y, _ in counts.most_common():
            if all(abs(y - l) >= ROOF_STEP for l in levels):
                levels.append(y)
                if len(levels) == ROOF_LEVELS:
                    break
        roof = {c: min(levels, key=lambda l: (abs(l - y), -l)) for c, y in roof.items()}
        # a tower: over TOWER_M from its base to its highest roof takes the Tower style, if there is one
        if (max(roof.values()) - base) * f.vscale > TOWER_M and "Tower" in self.cfg.get("styles", {}):
            st = {**st, **self.cfg["styles"]["Tower"]}
        walls = st["walls"]
        floor = max(2, round(st["floor_m"] / f.vscale))
        bay = max(3, round(st["bay_m"] / f.scale))
        win_w = max(1, round(st["window_w_m"] / f.scale))
        win_h = max(1, min(round(st["window_h_m"] / f.vscale), floor - 1 - max(1, round(st["sill_m"] / f.vscale))))
        sill = max(1, round(st["sill_m"] / f.vscale))
        plinth = st.get("plinth", "polished_andesite")
        seg = SEG_MIN + h32 % (SEG_MAX - SEG_MIN + 1)   # a long facade changes wall every seg blocks
        # one roof per building: pitched if most of it slopes like a pitched roof
        def slope_of(x, z, top):
            return max(abs(top - roof.get((x + dx, z + dz), top)) for dx, dz in N4)
        sloped = sum(1 for (x, z), top in roof.items()
                     if 0 < slope_of(x, z, top) * f.vscale / f.scale <= PITCHED * 4 and slope_of(x, z, top) <= 2)
        pitched = sloped > PITCHED_SHARE * len(roof)
        roof_block = st["roof_pitched"] if pitched else st["roof_flat"]

        def facade(x, z, y, u, h, wall):
            """The block of an outer (or inner step) face at height h above the base, u along it."""
            if h < PLINTH_H:
                return plinth
            if h % floor == 0 and (h // floor) % st.get("trim_every", 1) == 0:
                return st["trim"]
            if u % seg == 0:
                return st["trim"]                       # a pier where the wall block changes
            if 1 <= h < floor - 1 and 1 <= (u % bay) < bay - 1:
                return st["shopfront"]                  # piers either side of each bay
            if (u % bay) < win_w and sill <= (h % floor) < sill + win_h:
                return st["window"]
            if st.get("balcony") and h >= 2 * floor and (u // bay) % 2 == 0 and (u % bay) < win_w \
                    and (h % floor) == sill - 1:
                return st["balcony"]                    # a rail under every second bay's window
            if st.get("shutters") and (u % bay) in (win_w, bay - 1) and sill <= (h % floor) < sill + win_h:
                return st["shutters"]
            return wall

        out = {}
        for (x, z), top in roof.items():
            m = self.mask.get((x, z))
            low_ground = f.y(ground[(x, z)]) if not math.isnan(ground[(x, z)]) else base
            start = min(base, low_ground)
            if m:
                if not m[2]:
                    continue
                start = max(start, m[1] + 1)  # over a tunnel: from its roof up
                if top <= start:
                    continue
            outside = [(dx, dz) for dx, dz in N4 if (x + dx, z + dz) not in roof]
            nb = [roof.get((x + dx, z + dz), top) for dx, dz in N4]
            out[(x, top, z)] = roof_block
            if outside:
                # an outer wall: ground to roof, windows in bays, trim bands at each floor
                u = z if outside[0][0] else x  # along the facade
                wall = walls[zlib.crc32(f"{bid}:{u // seg}".encode()) % len(walls)]
                corner = len(outside) > 1
                for y in range(start, top):
                    h = y - base
                    out[(x, y, z)] = st["trim"] if (corner and h >= PLINTH_H) else (plinth if h < 0 else facade(x, z, y, u, h, wall))
                if not pitched and st.get("parapet") and top + 1 <= TOP_Y:
                    out[(x, top + 1, z)] = st["parapet"]
            else:
                # inside: the roof, and a face down to the lowest neighbouring roof, with windows where
                # the step is a storey or more, its top edged in trim
                low = min(nb)
                lo_y = max(low, start) if m else low
                step = top - lo_y
                down = [(dx, dz) for dx, dz in N4 if roof.get((x + dx, z + dz), top) == low]
                u = z if down and down[0][0] else x
                wall = walls[zlib.crc32(f"{bid}:{u // seg}".encode()) % len(walls)]
                for y in range(lo_y, top):
                    h = y - base
                    out[(x, y, z)] = facade(x, z, y, u, h, wall) if step >= floor and h >= PLINTH_H else wall
                if step >= 2:
                    out[(x, top, z)] = st["trim"] if not pitched else roof_block
                if not m or top - 1 > start:
                    out.setdefault((x, top - 1, z), st["roof_flat"])
        if not pitched:
            self._roof_clutter(out, roof, bid, h32, st)
        return out

    def _roof_clutter(self, out, roof, bid, h32, st) -> None:
        """What a flat roof carries: a lift housing on the biggest roofs, AC units and planters, placed
        by the building's own hash so a rerun puts them in the same places."""
        top = max(roof.values())
        flat = [(x, z) for (x, z), y in roof.items() if y == top
                and all(roof.get((x + dx, z + dz)) == top for dx in (-2, -1, 0, 1, 2) for dz in (-2, -1, 0, 1, 2))]
        if not flat:
            return
        if len(roof) >= LIFT_CELLS:
            cx = sum(x for x, _ in flat) / len(flat)
            cz = sum(z for _, z in flat) / len(flat)
            lx, lz = min(flat, key=lambda c: (c[0] - cx) ** 2 + (c[1] - cz) ** 2)
            for dx in (-1, 0, 1):
                for dz in (-1, 0, 1):
                    for k in range(1, 4):
                        out[(lx + dx, top + k, lz + dz)] = st["walls"][h32 % len(st["walls"])]
                    out[(lx + dx, top + 4, lz + dz)] = st["trim"]
        for x, z in flat:
            hsh = zlib.crc32(f"{x},{z}".encode())
            if (x, top + 1, z) in out:
                continue
            if hsh % 61 == 0:
                out[(x, top + 1, z)] = "light_gray_terracotta"    # an AC unit
                out[(x, top + 2, z)] = "iron_trapdoor[half=bottom]"
            elif hsh % 89 == 0:
                out[(x, top + 1, z)] = "moss_block"               # a planter
                out[(x, top + 2, z)] = "flowering_azalea"

    def cells_for(self, box) -> dict:
        x1, z1, x2, z2 = box
        out = {}
        for bid, district, cells, tags in self.items:
            # a building belongs to the box holding its first cell, so each is written once, whole
            x, z = min(cells)
            if x1 <= x <= x2 and z1 <= z <= z2:
                out.update(self.building(bid, district, cells, tags))
        return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("slug")
    ap.add_argument("what", choices=["plan", "write"])
    ap.add_argument("--osm", required=True, help="the map file in app/out/geo")
    ap.add_argument("--server-stopped", action="store_true")
    ap.add_argument("--say", help="the request in the person's words, for the build list")
    ap.add_argument("--landmarks", nargs="*", metavar="EXCEPT",
                    help="only the landmarks, as plain shells, leaving out those whose names contain these words")
    a = ap.parse_args()
    b = Buildings(a.slug, a.osm, a.landmarks)
    by_d = Counter(d for _, d, _, _ in b.items)
    if a.what == "plan":
        sample = 0
        for item in b.items[:100]:
            sample += len(b.building(*item))
        est = sample * len(b.items) / max(1, min(100, len(b.items)))
        say(f"buildings: {len(b.items)} footprints, {b.from_scan} of them from the scan alone ({dict(by_d)}), "
            f"{b.skipped} landmarks left to their builders; "
            f"about {est / 1e6:.1f} M cells", a.slug, {"districts": dict(by_d), "estimate_cells": est}, "buildings_plan")
        return
    name = f"{a.slug}-landmark-shells" if a.landmarks is not None else f"{a.slug}-buildings"
    fig = write_pass(a.slug, name, a.say or f"{a.slug}: the town's buildings", "keralis",
                     b.cells_for, b.f.box, skills=["keralis-build", "keralis-modular", "osm-structures"],
                     sources=["OpenStreetMap (ODbL)", "IGN LiDAR HD (Etalab Open Licence 2.0)"],
                     server_stopped=a.server_stopped)
    say(f"buildings written: {len(b.items)} footprints, {fig['cells']:,} cells in {fig['seconds']}s", a.slug, fig, "buildings_write")


if __name__ == "__main__":
    main()
