"""Street life: lamps, planters, awnings, café terraces and flags in the town, from the map and a config.

    PYTHONPATH=app python3 app/generators/circuit/streetlife.py <slug> plan|write --osm <map> [--server-stopped]

Config `circuits/<slug>/streetlife.json` (fwhip's review, docs/reviews/<slug>_fwhip.md, fix 3):
  lamps:     every `every_m` both sides of roads with these `highway` tags, `post` blocks tall, a lantern on top
  planters:  in pairs every `every_m` along the named streets
  awnings:   on one building in `one_in` (by id), a wool strip over the ground-floor bays of a facade that
             looks onto pavement, colours by district; a café terrace in front of one awning in `cafe_one_in`
  flags:     Monaco's red over white on a pole every `every_m` along the lap, clear of the strip
Everything stands on paved, footway or green ground the ground pass laid, never in the strip, a building,
a `keep` box (raceday.json) or a landmark's box (out/circuit/<slug>/landmarks/*_scan.json); and only where
the world is still air (read from the saved world), so nothing later passes made is overwritten.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import sys
import zlib
from pathlib import Path

APP = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(APP), str(APP / "generators")]
from generators.circuit.common import GEO, circuit_dir, out_dir, say, write_pass  # noqa: E402
from generators.circuit.ground import FOOT, GREEN, PAVED, ROAD_W, Ground  # noqa: E402
from generators.circuit.rasterize import features, ring_xz  # noqa: E402
from generators.circuit.strip import Track  # noqa: E402

N4 = ((1, 0), (-1, 0), (0, 1), (0, -1))
STANDABLE = {PAVED, FOOT, GREEN}


def h(*key) -> int:
    return zlib.crc32(repr(key).encode())


class Life:
    def __init__(self, slug: str, osm: str):
        self.slug = slug
        self.g = Ground(slug, osm)
        self.f = self.g.f
        self.cfg = json.loads((circuit_dir(slug) / "streetlife.json").read_text())
        rd = json.loads((circuit_dir(slug) / "raceday.json").read_text())
        self.keep = [tuple(k) for k in rd.get("keep", [])]
        for p in (out_dir(slug) / "landmarks").glob("*_scan.json"):
            d = json.loads(p.read_text())
            self.keep.append((d["x1"], d["z1"], d["x2"], d["z2"]))
        self.keep.append((3322, -739, 3570, -430))   # the Casino
        self.feats = features(GEO / osm)
        self.items: list = []   # (kind, {(x, y, z): block}) candidates; the world decides at write time
        self.fig: dict = {}

    # -- where things may stand -------------------------------------------------------------------
    def stand(self, x: int, z: int):
        """The ground top y if a prop may stand on this column, else None."""
        g = self.g
        c, r = x - self.f.x0, z - self.f.z0
        if not (0 <= c < g.cols and 0 <= r < g.rows):
            return None
        j = r * g.cols + c
        if g.kind[j] not in STANDABLE or (x, z) in g.mask or not g.area[j]:
            return None
        if any(a <= x <= b and cz <= z <= d for a, cz, b, d in self.keep):
            return None
        return g.top[j]

    def add(self, kind: str, cells: dict) -> None:
        if cells:
            self.items.append((kind, cells))

    # -- along roads ---------------------------------------------------------------------------------
    def walk(self, pts, every_b: float):
        """(point, unit direction) every `every_b` blocks along a polyline of block coordinates."""
        acc = every_b / 2
        for (xa, za), (xb, zb) in zip(pts, pts[1:]):
            a, b = complex(xa, za), complex(xb, zb)
            L = abs(b - a)
            if L == 0:
                continue
            d = (b - a) / L
            t = acc
            while t < L:
                yield a + d * t, d
                t += every_b
            acc = t - L

    def lamps(self) -> None:
        c = self.cfg["lamps"]
        f = self.f
        every, post = f.blocks(c["every_m"]), round(c["post_m"] / f.vscale)
        n = 0
        for ft in self.feats:
            t = ft.get("tags", {})
            if ft["kind"] != "way" or t.get("highway") not in c["highways"] or t.get("tunnel") == "yes":
                continue
            half = f.blocks(ROAD_W.get(t["highway"], 4.0) + c.get("out_m", 1.0))
            for i, (p, d) in enumerate(self.walk(ring_xz(f, ft["points"]), every)):
                for side in (1j, -1j):
                    q = p + d * side * half
                    x, z = math.floor(q.real), math.floor(q.imag)
                    y = self.stand(x, z)
                    if y is None:
                        continue
                    cells = {(x, y + k, z): "polished_blackstone_wall"
                             for k in range(1, post + 1)}
                    cells[(x, y + post + 1, z)] = "lantern"
                    self.add("lamps", cells)
                    n += 1
        self.fig["lamps"] = n

    def planters(self) -> None:
        c = self.cfg["planters"]
        f = self.f
        every = f.blocks(c["every_m"])
        n = 0
        for ft in self.feats:
            t = ft.get("tags", {})
            if ft["kind"] != "way" or t.get("name") not in c["streets"] or not t.get("highway"):
                continue
            half = f.blocks(ROAD_W.get(t["highway"], 4.0) + c.get("out_m", 2.0))
            for p, d in self.walk(ring_xz(f, ft["points"]), every):
                for side in (1j, -1j):
                    for along in (0.0, 2.0):   # a pair
                        q = p + d * side * half + d * along
                        x, z = math.floor(q.real), math.floor(q.imag)
                        y = self.stand(x, z)
                        if y is None:
                            continue
                        self.add("planters", {(x, y + 1, z): "smooth_sandstone",
                                              (x, y + 2, z): "potted_flowering_azalea_bush"})
                        n += 1
        self.fig["planters"] = n

    # -- on facades ----------------------------------------------------------------------------------
    def awnings(self) -> None:
        from generators.circuit.buildings import Buildings
        c = self.cfg["awnings"]
        b = Buildings(self.slug, self.cfg["osm"])
        f = self.f
        n = cafes = 0
        for bid, district, cells, tags in b.items:
            if h("awning", bid) % c["one_in"]:
                continue
            st = b.style(district)
            colours = c["colours"].get(district, c["colours"]["default"])
            floor = max(2, round(st["floor_m"] / f.vscale))
            bay = max(3, round(st["bay_m"] / f.scale))
            gv = sorted(v for v in (b.G.at(*q) for q in cells) if v == v)
            if not gv:
                continue
            base = f.y(gv[len(gv) // 10])
            colour = colours[h("colour", bid) % len(colours)]
            run = []
            for x, z in cells:
                for dx, dz in N4:
                    o = (x + dx, z + dz)
                    if o in cells:
                        continue
                    u = z if dx else x
                    if not 1 <= (u % bay) < bay - 1:
                        continue
                    y = self.stand(*o)
                    if y is None or abs(y - base) > 2:
                        continue
                    run.append((o, (dx, dz), u))
            if len(run) < 4:
                continue
            awn = {(o[0], base + floor - 1, o[1]): colour for o, _, _ in run}
            self.add("awnings", awn)
            n += 1
            if h("cafe", bid) % c["cafe_one_in"] == 0:
                # a terrace: 2 or 3 tables two blocks out in front of the middle of the run
                run.sort(key=lambda r: r[2])
                mid = run[len(run) // 2]
                (ox, oz), (dx, dz), _ = mid
                along = (dz, dx) if dx else (1, 0)
                for k in range(2 + h("tables", bid) % 2):
                    tx = ox + dx * 2 + along[0] * (k * 4 - 4)
                    tz = oz + dz * 2 + along[1] * (k * 4 - 4)
                    y = self.stand(tx, tz)
                    if y is None:
                        continue
                    t = {(tx, y + 1, tz): "spruce_fence", (tx, y + 2, tz): "spruce_pressure_plate"}
                    for sx, sz, facing in ((1, 0, "west"), (-1, 0, "east")) if dx == 0 else ((0, 1, "north"), (0, -1, "south")):
                        if self.stand(tx + sx, tz + sz) is not None:
                            t[(tx + sx, y + 1, tz + sz)] = f"spruce_stairs[facing={facing}]"
                    if k == 0:   # a parasol over the first table
                        for kk in range(3, 5):
                            t[(tx, y + kk, tz)] = "spruce_fence"
                        for ax in (-1, 0, 1):
                            for az in (-1, 0, 1):
                                t[(tx + ax, y + 5, tz + az)] = "white_wool"
                    self.add("cafes", t)
                cafes += 1
        self.fig["awnings"] = n
        self.fig["cafes"] = cafes

    # -- along the lap -----------------------------------------------------------------------------------
    def flags(self) -> None:
        c = self.cfg["flags"]
        tr = Track(self.slug)
        f = self.f
        n = 0
        s = c.get("from", 0)
        while s < tr.n:
            side = 1 if (s // c["every_m"]) % 2 else -1
            P, N = tr.P[int(s)], tr.N[int(s)]
            N = N / abs(N)
            h_ = N * -1j
            for k in range(12, 40):
                q = P + N * side * k
                x, z = math.floor(q.real), math.floor(q.imag)
                y = self.stand(x, z)
                if y is None:
                    continue
                pole = round(c["pole_m"] / f.vscale)
                cells = {(x, y + i, z): "polished_blackstone_wall" for i in range(1, pole + 1)}
                for along in (1, 2):
                    a = q + h_ * along
                    ax, az = math.floor(a.real), math.floor(a.imag)
                    cells[(ax, y + pole, az)] = "red_wool"
                    cells[(ax, y + pole - 1, az)] = "red_wool"
                    cells[(ax, y + pole - 2, az)] = "white_wool"
                    cells[(ax, y + pole - 3, az)] = "white_wool"
                self.add("flags", cells)
                n += 1
                break
            s += c["every_m"]
        self.fig["flags"] = n

    def plan(self) -> None:
        self.lamps()
        self.planters()
        self.awnings()
        self.flags()


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("slug")
    ap.add_argument("what", choices=["plan", "write"])
    ap.add_argument("--osm", required=True)
    ap.add_argument("--server-stopped", action="store_true")
    ap.add_argument("--say")
    a = ap.parse_args()
    life = Life(a.slug, a.osm)
    life.cfg["osm"] = a.osm
    life.plan()
    here = os.getcwd()
    os.chdir(APP)
    from bridge.common import load_env
    load_env()
    from bridge.offline import region_dir
    from bridge.region import World
    rdir = Path(region_dir()).resolve()
    os.chdir(here)
    placed = {"items": 0, "blocked": 0}

    def cells_for(box):
        x1, z1, x2, z2 = box
        w = World(rdir)
        out = {}
        for kind, cells in life.items:
            x, _, z = min(cells)
            if not (x1 <= x <= x2 and z1 <= z <= z2):
                continue
            if all(w.block(*c).removeprefix("minecraft:").split("[")[0] in ("air", "cave_air") for c in cells):
                out.update(cells)
                placed["items"] += 1
            else:
                placed["blocked"] += 1
        return out

    if a.what == "plan":
        from generators.circuit.common import regions
        n = sum(len(cells_for(b)) for b in regions(life.f.box))
        say(f"street life: {placed['items']:,} props ({n:,} cells; {placed['blocked']:,} where something already stands): "
            f"{json.dumps(life.fig)}", a.slug, {**life.fig, **placed}, "streetlife_plan")
        return
    got = write_pass(a.slug, f"{a.slug}-streetlife", a.say or f"{a.slug}: street life", "keralis", cells_for, life.f.box,
                     skills=["keralis-streetscape", "fwhip-critique"],
                     sources=["OpenStreetMap (ODbL)", "fwhip review docs/reviews/monaco05_fwhip.md"],
                     server_stopped=a.server_stopped)
    say(f"street life written: {placed['items']:,} props, {got['cells']:,} cells", a.slug, {**life.fig, **placed, **got},
        "streetlife_write")


if __name__ == "__main__":
    main()
