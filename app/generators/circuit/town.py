"""The town as whole buildings: each one planned, checked and saved on its own before it is written.

    PYTHONPATH=app python3 app/generators/circuit/town.py <slug> plan  --osm <map> (--box X1 Z1 X2 Z2 | --stations S1 S2)
    PYTHONPATH=app python3 app/generators/circuit/town.py <slug> write --osm <map> (--box ... | --stations ...) --server-stopped

Replaces the old way (buildings.py written once, then cut into by later passes: the strip, the pit lane,
race-day clearing, regreen, landmarks, fixes), which left roofs with no wall under them, slots between
buildings and facades hanging over the ground. Here:

1. Each building is one whole object from its footprint (buildings.py's footprints, districts and
   facade design; the scan sets its heights only through buildings.py's roof levels).
2. Nothing is cut afterwards. Every conflict is settled in the plan, before any block is drawn: the
   footprint loses the strip's open columns, the race-day kit's columns and keep boxes, and the
   landmarks' footprints (with a margin); what is left is opened (slivers dropped) and split into its
   parts, and each part is a building with walls on every edge.
3. Every building is checked before it is written: inside its footprint, clear of the track, every
   outer wall closed from the ground to the roof, standing on the ground. A building that fails is
   left out and listed, never written half right.
4. The world is the output. `write` resets every building column in the box (old buildings, cut
   remnants) to the scan's ground, then writes the buildings that passed. Run it again and the result
   is the same.

Saved per area, not per building: one `app/builds/<slug>/town/<area>-<district>.nbt` for each district
in the rebuilt box (a vanilla structure; its min corner and the buildings it holds in `index.json`).
Landmarks keep their own files.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import sys
from collections import Counter
from pathlib import Path

APP = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(APP), str(APP / "generators")]
from generators.circuit.common import GEO, TOP_Y, Frame, circuit_dir, out_dir, say, write_pass  # noqa: E402
from generators.circuit.rasterize import features, fill, rings_of, ring_xz  # noqa: E402

N4 = ((1, 0), (-1, 0), (0, 1), (0, -1))
LANDMARK_MARGIN = 6     # blocks kept clear around a landmark's footprint (its builder's work may reach past it)
MIN_CELLS = 24          # a part smaller than this (6 m2 at 0.5 m) is not a building
OPEN_R = 2              # as buildings.py: parts this many cells wide or less are dropped
CLEAR_BELOW = 6         # a reset column is cleared from this far under the scan's ground


def components(cells: set) -> list[set]:
    left, out = set(cells), []
    while left:
        seed = left.pop()
        comp, stack = {seed}, [seed]
        while stack:
            x, z = stack.pop()
            for dx, dz in N4:
                q = (x + dx, z + dz)
                if q in left:
                    left.remove(q)
                    comp.add(q)
                    stack.append(q)
        out.append(comp)
    return out


def check(blocks: dict, footprint: set, mask: dict, ground_y) -> list[str]:
    """What is wrong with one planned building (empty: nothing)."""
    errs = []
    cols: dict = {}
    for (x, y, z), b in blocks.items():
        if b != "air":
            cols.setdefault((x, z), []).append(y)
    outside = [c for c in cols if c not in footprint]
    if outside:
        errs.append(f"{len(outside)} columns outside its footprint")
    on_track = [c for c in cols if (m := mask.get(c)) and not m[2]]
    if on_track:
        errs.append(f"{len(on_track)} columns on the track")
    open_walls = hanging = 0
    for (x, z) in footprint:
        if not any((x + dx, z + dz) not in footprint for dx, dz in N4):
            continue                       # an inner column: roof only
        ys = cols.get((x, z))
        if not ys:
            open_walls += 1
            continue
        lo, hi = min(ys), max(ys)
        if len(set(ys)) < hi - lo + 1:
            open_walls += 1                # a gap in the wall
        m = mask.get((x, z))
        g = ground_y(x, z)
        if g is not None and not m and lo > g + 1:
            hanging += 1                   # the wall stops short of the ground
    if open_walls:
        errs.append(f"{open_walls} outer wall columns open")
    if hanging:
        errs.append(f"{hanging} outer wall columns hanging over the ground")
    return errs


class Town:
    def __init__(self, slug: str, osm: str):
        from generators.circuit.buildings import Buildings, opened
        from generators.circuit.ground import Ground
        from generators.circuit.raceday import Kit
        self.slug, self.osm = slug, osm
        self.f = Frame.load(slug)
        self.B = Buildings(slug, osm)                 # footprints (map, then scan-only), districts, styles
        self.opened = opened
        self.mask = self.B.mask
        self.Gd = Ground(slug, osm)
        kit = Kit(slug, osm)
        self.kit_cols = {(x, z) for (x, _, z) in kit.build()}
        self.kit = kit
        self.landmark_cols = self._landmarks()

    def _landmarks(self) -> set:
        ids = {i for lm in self.B.cfg.get("landmarks", []) for i in lm.get("osm_ids", [])}
        cols = set()
        for ft in features(GEO / self.osm):
            if ft["id"] in ids and rings_of(ft):
                cols |= fill([ring_xz(self.f, r) for r in rings_of(ft)], clip=self.f.box)
        grown = set(cols)
        for _ in range(LANDMARK_MARGIN):
            grown |= {(x + dx, z + dz) for x, z in grown for dx, dz in N4}
        return grown

    def ground_y(self, x, z):
        c, r = x - self.f.x0, z - self.f.z0
        if not (0 <= c < self.f.cols and 0 <= r < self.f.rows):
            return None
        return self.Gd.top[r * self.f.cols + c]

    def grounded(self, blocks: dict, part: set) -> None:
        """Carry every outer wall down to the ground's top: on a slope the design's walls start at the
        plot's low side, so the high side can stop short of the ground the ground pass laid."""
        lows: dict = {}
        plinth = {}
        for (x, y, z), b in blocks.items():
            if (x, z) not in lows or y < lows[(x, z)]:
                lows[(x, z)] = y
                plinth[(x, z)] = b
        for (x, z), lo in lows.items():
            if not any((x + dx, z + dz) not in part for dx, dz in N4) or self.mask.get((x, z)):
                continue
            g = self.ground_y(x, z)
            if g is not None and lo > g + 1:
                for y in range(g + 1, lo):
                    blocks[(x, y, z)] = plinth[(x, z)]

    def clear_top(self, x, z) -> int:
        """The highest an old building could have reached here: the scan's surface nearby, plus roof
        clutter and parapets."""
        S, f = self.B.S, self.f
        tops = [S.at(x + dx, z + dz) for dx in (-3, 0, 3) for dz in (-3, 0, 3)]
        tops = [t for t in tops if t == t]
        return min(TOP_Y, (f.y(max(tops)) if tops else f.y(0)) + 10)

    def sea(self, c) -> bool:
        """Sea in the ground pass (or a moored boat the scan called ground): never a building's plot."""
        from generators.circuit.ground import SEA
        cc, rr = c[0] - self.f.x0, c[1] - self.f.z0
        if not (0 <= cc < self.f.cols and 0 <= rr < self.f.rows):
            return True
        j = rr * self.f.cols + cc
        return self.Gd.kind[j] == SEA or bool(self.Gd.false[j])

    def blocked(self, c) -> bool:
        if self.sea(c):
            return True
        m = self.mask.get(c)
        return bool((m and not m[2]) or c in self.kit_cols or self.kit.kept(*c) or c in self.landmark_cols)

    def plan(self, box) -> tuple[list[dict], set]:
        """The buildings whose first cell is in the box, each checked; and every column the old
        buildings held there (to reset)."""
        x1, z1, x2, z2 = box
        built, old_cols = [], set()
        for bid, district, cells, tags in self.B.items:
            x, z = min(cells)
            if not (x1 <= x <= x2 and z1 <= z <= z2):
                continue
            old_cols |= cells
            free = {c for c in cells if not self.blocked(c)}
            parts = [p for p in components(self.opened(free, OPEN_R)) if len(p) >= MIN_CELLS]
            for k, part in enumerate(parts):
                pid = f"{bid}" if len(parts) == 1 else f"{bid}.{k + 1}"
                blocks = self.B.building(pid, district, part, tags) if part else {}
                for _ in range(3):
                    # over a tunnel the roof can come down to the tunnel's own roof: those columns draw
                    # nothing, so they leave the footprint and the building is drawn again with walls there
                    drawn = {(x, z) for (x, _, z) in blocks}
                    empty = {c for c in part if c not in drawn and self.mask.get(c)}
                    if not empty:
                        break
                    part = max(components(self.opened(part - empty, OPEN_R)) or [set()], key=len)
                    blocks = self.B.building(pid, district, part, tags) if len(part) >= MIN_CELLS else {}
                self.grounded(blocks, part)
                errs = check(blocks, part, self.mask, self.ground_y) if blocks else ["nothing drawn"]
                built.append({"id": pid, "district": district, "footprint": part, "blocks": blocks, "errors": errs})
            if not parts:
                built.append({"id": str(bid), "district": district, "footprint": set(), "blocks": {},
                              "errors": [f"no room left ({len(cells)} cells, {len(free)} free)"]})
        # the old buildings' columns, less what others own (track, kit, landmarks), are reset
        reset = {c for c in old_cols if not self.blocked(c)}
        self.sea_reset = {c for c in old_cols if self.sea(c)}
        return built, reset

    def save(self, built: list[dict], area: str) -> Path:
        """One .nbt per district in this area (its passing buildings together; landmarks keep their
        own files), and an index of where each goes and which buildings it holds."""
        from bridge.structure import structure_bytes
        d = APP / "builds" / self.slug / "town"
        d.mkdir(parents=True, exist_ok=True)
        idx_p = d / "index.json"
        index = json.loads(idx_p.read_text()) if idx_p.exists() else {}
        groups: dict = {}
        for b in built:
            if not b["errors"]:
                groups.setdefault(b["district"], []).append(b)
        for district, bs in groups.items():
            name = f"{area}-{district}".lower().replace(" ", "-").replace("'", "")
            blocks = {k: v for b in bs for k, v in b["blocks"].items()}
            xs = [k[0] for k in blocks]; ys = [k[1] for k in blocks]; zs = [k[2] for k in blocks]
            lo = (min(xs), min(ys), min(zs))
            size = (max(xs) - lo[0] + 1, max(ys) - lo[1] + 1, max(zs) - lo[2] + 1)
            palette: dict = {}
            cells = [(x - lo[0], y - lo[1], z - lo[2], palette.setdefault(v, len(palette))) for (x, y, z), v in blocks.items()]
            (d / f"{name}.nbt").write_bytes(structure_bytes(size, list(palette), cells))
            index[name] = {"min": list(lo), "size": list(size), "district": district,
                           "buildings": sorted(str(b["id"]) for b in bs), "blocks": len(blocks)}
        idx_p.write_text(json.dumps(index, indent=1, sort_keys=True))
        return d

    def cells(self, built: list[dict], reset: set, rbox) -> dict:
        """One region's writes: reset columns to air from under the ground up, the ground laid again,
        then every passing building, whole."""
        x1, z1, x2, z2 = rbox
        out: dict = {}
        cols = {c for c in reset if x1 <= c[0] <= x2 and z1 <= c[1] <= z2}
        for b in built:
            if not b["errors"]:
                cols |= {c for c in b["footprint"] if x1 <= c[0] <= x2 and z1 <= c[1] <= z2}
        for (x, z) in cols:
            g = self.ground_y(x, z)
            if g is None:
                continue
            m = self.mask.get((x, z))
            lo = max(g - CLEAR_BELOW, m[1] + 1 if m else -64)
            for y in range(lo, self.clear_top(x, z) + 1):
                out[(x, y, z)] = "air"
        if cols:
            ground = self.Gd.cells_for(rbox)
            out.update({k: v for k, v in ground.items() if (k[0], k[2]) in cols and k[1] >= max(
                self.ground_y(k[0], k[2]) - CLEAR_BELOW, -64)})
        sea = {c for c in getattr(self, "sea_reset", ()) if x1 <= c[0] <= x2 and z1 <= c[1] <= z2}
        if sea:
            from generators.circuit.boats import Boats
            if not hasattr(self, "_boats"):
                self._boats = Boats(self.slug, self.osm)
            for (x, z) in sea:
                g = self.ground_y(x, z)
                for y in range(max(g - CLEAR_BELOW, -64), self.clear_top(x, z) + 1):
                    out[(x, y, z)] = "air"
            ground = self.Gd.cells_for(rbox)
            out.update({k: v for k, v in ground.items() if (k[0], k[2]) in sea})
            out.update({k: v for k, v in self._boats.cells_for(rbox).items() if (k[0], k[2]) in sea})
        for b in built:
            if b["errors"]:
                continue
            for k, v in b["blocks"].items():
                if x1 <= k[0] <= x2 and z1 <= k[2] <= z2:
                    out[k] = v
        return out


def stations_box(slug: str, s1: int, s2: int, margin: int) -> tuple[int, int, int, int]:
    C = json.loads((circuit_dir(slug) / "track.json").read_text())["centre"]
    pts = C[s1:s2 + 1]
    xs, zs = [p[0] for p in pts], [p[1] for p in pts]
    return (math.floor(min(xs)) - margin, math.floor(min(zs)) - margin, math.ceil(max(xs)) + margin, math.ceil(max(zs)) + margin)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("slug")
    ap.add_argument("what", choices=["plan", "write"])
    ap.add_argument("--osm", required=True)
    ap.add_argument("--box", type=int, nargs=4, metavar=("X1", "Z1", "X2", "Z2"))
    ap.add_argument("--stations", type=int, nargs=2, metavar=("S1", "S2"), help="the box around this stretch of the lap")
    ap.add_argument("--margin", type=int, default=120, help="with --stations: blocks either side of the lap")
    ap.add_argument("--server-stopped", action="store_true")
    ap.add_argument("--say")
    ap.add_argument("--area", help="name for the saved files (default: the stations, or 'all' for the whole frame)")
    a = ap.parse_args()
    if not (a.box or a.stations):
        raise SystemExit("give --box or --stations")
    box = tuple(a.box) if a.box else stations_box(a.slug, *a.stations, a.margin)
    t = Town(a.slug, a.osm)
    built, reset = t.plan(box)
    ok = [b for b in built if not b["errors"]]
    bad = [b for b in built if b["errors"]]
    why = Counter(e.split(" ", 1)[1] if e[0].isdigit() else e for b in bad for e in b["errors"])
    detail = {"box": box, "buildings": len(ok), "left_out": len(bad), "reset_columns": len(reset),
              "blocks": sum(len(b["blocks"]) for b in ok), "why_left_out": dict(why),
              "left_out_ids": {str(b["id"]): b["errors"] for b in bad}}
    say(f"town {a.what} {box}: {len(ok)} buildings pass, {len(bad)} left out ({dict(why)}), "
        f"{len(reset):,} old columns reset, {detail['blocks']:,} blocks", a.slug, detail, f"town_{a.what}")
    if a.what == "plan":
        return
    area = a.area or (f"s{a.stations[0]}-{a.stations[1]}" if a.stations
                      else "all" if box == t.f.box else "box-{}-{}-{}-{}".format(*box))
    d = t.save(built, area)
    fig = write_pass(a.slug, f"{a.slug}-town", a.say or f"{a.slug}: the town as whole buildings", "keralis",
                     lambda rb: t.cells(built, reset, rb), box, skills=["keralis-build", "keralis-modular"],
                     sources=["OpenStreetMap (ODbL)", "IGN LiDAR HD (Etalab Open Licence 2.0)"],
                     server_stopped=a.server_stopped)
    say(f"town written: {fig['cells']:,} cells in {fig['seconds']}s; buildings saved in {d.relative_to(APP)}", a.slug, fig, "town_write_fig")


if __name__ == "__main__":
    main()
