"""Stage 11: the race-day kit, from a config, at any scale.

    PYTHONPATH=app python3 app/generators/circuit/raceday.py <slug> plan --osm <map>
    PYTHONPATH=app python3 app/generators/circuit/raceday.py <slug> write --osm <map> --server-stopped

Reads `circuits/<slug>/raceday.json` (the reviewers' designs: grandstands, garages, pit boxes' booms,
pit wall stands, the start gantry, pit exit lights, marshal posts, footbridges) and places them by
station along the lap (`track.json`) and along the pit lane (`out/circuit/<slug>/pit.json`, written by
`strip.py plan`). A grandstand marked `convert` replaces the scanned structures it stands on (the scan
was flown with the race-time stands up, and the buildings pass raised them as houses); garages
replace the scanned race tents along the lane. Nothing goes into the strip's columns below the top
of its planned air, into another building, the sea, or a `keep` box. Every size is in metres.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

APP = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(APP), str(APP / "generators")]
from generators.circuit.common import GEO, Raster, circuit_dir, out_dir, say, write_pass  # noqa: E402
from generators.circuit.rasterize import features, fill, ring_xz, rings_of  # noqa: E402
from generators.circuit.strip import Track, at, in_range, interp, interp_c, load_mask  # noqa: E402

SEATS = ["red_concrete", "smooth_quartz"]   # Monaco's red and white, a colour a section
STEEL = "light_gray_concrete"
STAIRS = "andesite_stairs"
CONVERT_SHARE = 0.3   # a scanned structure this much inside a stand's or garages' footprint is replaced


class Kit:
    open_cols: set = frozenset()

    def __init__(self, slug: str, osm: str):
        self.slug, self.osm = slug, osm
        self.tr = tr = Track(slug)
        self.f = f = tr.f
        self.cfg = json.loads((circuit_dir(slug) / "raceday.json").read_text())
        self.pit = json.loads((out_dir(slug) / "pit.json").read_text())
        self.mask = load_mask(slug)
        self.G = Raster.load(f, "ground")
        self.Y = tr.t["y_m"]
        self.keep = [tuple(k) for k in self.cfg.get("keep", [])]
        # columns inside a keep box that the box's builder left to the kit (the pool's generator never
        # touches a column the race-day kit held: app/out/pool_kit_cols.json), so the garages may stand there
        oc = self.cfg.get("keep_open_columns")
        self.open_cols = {tuple(c) for c in json.loads((APP / "out" / oc).read_text())} if oc and (APP / "out" / oc).exists() else set()
        from generators.circuit.buildings import Buildings
        self.town = Buildings(slug, osm, paddock=False)   # the town as it stands in the world
        self.items = self.town.items
        self.cell_item = {}
        for n, (_, _, cells, _) in enumerate(self.items):
            for c in cells:
                self.cell_item[c] = n
        self.shells = set()
        for ft in features(GEO / osm):
            t = ft.get("tags", {})
            if rings_of(ft) and ("building" in t or "building:part" in t):
                self.shells |= fill([ring_xz(f, r) for r in rings_of(ft)], clip=f.box)
        self.out: dict = {}
        self.cleared: set = set()
        self.log: dict = {}

    # ---- where things are -------------------------------------------------------------------
    def kept(self, x, z) -> bool:
        return (x, z) not in self.open_cols and any(x1 <= x <= x2 and z1 <= z <= z2 for x1, z1, x2, z2 in self.keep)

    def road_y(self, s: float) -> int:
        return self.f.y(interp(self.Y, s % self.tr.n))

    def ground_y(self, x, z) -> int:
        g = self.G.at(x, z)
        return self.f.y(g) if g == g else self.f.sea_y

    def at_lat(self, s: float, d: float) -> tuple[int, int]:
        """The block at station s, d metres left (+) or right (-) of the centre line."""
        p = interp_c(self.tr.P, s % self.tr.n)
        n = interp_c(self.tr.N, s % self.tr.n)
        q = p + n / abs(n) * self.f.blocks(d)
        return math.floor(q.real), math.floor(q.imag)

    def barrier_d(self, s: float, side: str) -> float:
        """Metres from the centre line to the barrier on a side."""
        tr = self.tr
        l, r = tr.widths(s)
        half = l if side == "left" else r
        kerb = at(tr.cfg.get("kerbs"), s, tr.n, side)
        ro = at(tr.cfg.get("runoff"), s, tr.n, side)
        bar = at(tr.cfg.get("barriers"), s, tr.n, side) or tr.cfg.get("default_barrier", {"gap": 0.5})
        return half + (kerb["width"] if kerb else 0) + (ro["width"] if ro else 0) + bar.get("gap", 0.5)

    def clear_of_strip(self, s: float, side: str, d: float, limit: float = 8.0) -> float:
        """The first distance from d outward (metres from the centre line) whose column the strip
        does not own: where a post or a tower can stand on the ground."""
        sign = 1 if side == "left" else -1
        k = 0.0
        while k <= limit and self.at_lat(s, sign * (d + k)) in self.mask:
            k += self.f.scale / 2
        return d + k + self.f.scale

    def free(self, x, z, *, buildings=True) -> bool:
        if (x, z) in self.mask or self.kept(x, z):
            return False
        g = self.G.at(x, z)
        if g != g or g <= 0.3:
            return False
        if buildings and ((x, z) in self.shells or (x, z) in self.cell_item) and (x, z) not in self.cleared:
            return False
        return True

    def put(self, x, y, z, block, span: bool = False) -> None:
        """Place a cell. Over the strip only what is made to span the road (a deck, a beam, a boom,
        a stand on the pit wall) goes in, and only above the strip's air; anything else is refused
        whole rather than cut off at the bottom and left floating."""
        m = self.mask.get((x, z))
        if m and (y <= m[1] or not span):
            return
        if self.kept(x, z):
            return
        self.out[(x, y, z)] = block

    # ---- clearing scanned structures ----------------------------------------------------------
    def clear_items(self, footprint: set, why: str) -> int:
        """Replace the scanned structures (buildings found in the scan alone) that stand mostly in a
        footprint: the race-time stands and tents."""
        hits: dict[int, int] = {}
        for c in footprint:
            n = self.cell_item.get(c)
            if n is not None:
                hits[n] = hits.get(n, 0) + 1
        done = 0
        for n, k in hits.items():
            bid, district, cells, tags = self.items[n]
            if not str(bid).startswith("scan-") or k < CONVERT_SHARE * len(cells):
                continue
            for (x, y, z) in self.town.building(bid, district, cells, tags):
                if self.kept(x, z):
                    continue
                gy = self.ground_y(x, z)
                self.out[(x, y, z)] = "air" if y > gy else ("polished_andesite" if y == gy else "stone")
            self.cleared |= cells
            done += 1
        self.log.setdefault("cleared", {})[why] = done
        return done

    # ---- grandstands --------------------------------------------------------------------------
    def grandstand(self, g: dict) -> None:
        f, tr = self.f, self.tr
        sign = 1 if g["side"] == "left" else -1
        cells: dict = {}   # (x, z) -> (s, t): t metres back from the front row
        span = (g["to"] - g["from"]) % tr.n
        u = 0.0
        while u <= span:
            s = (g["from"] + u) % tr.n
            l, r = tr.widths(s)
            edge = (l if sign > 0 else r) + g["setback_m"]
            t = 0.0
            while t <= g["depth_m"]:
                key = self.at_lat(s, sign * (edge + t))
                if key not in cells:
                    cells[key] = (u, t, s)
                t += f.scale / 2
            u += f.scale / 2
        if g.get("convert"):
            self.clear_items(set(cells), g["name"])
        placed = 0
        depth, rows = g["depth_m"], g["rows"]
        row_d = depth / rows
        aisle = max(8.0, span / 6)
        for (x, z), (u, t, s) in cells.items():
            if not self.free(x, z):
                continue
            base = self.road_y(s)
            gy = self.ground_y(x, z)
            row = min(rows - 1, int(t / row_d))
            h = g["front_h_m"] + (g["back_h_m"] - g["front_h_m"]) * row / max(1, rows - 1)
            tread = base + round(h / f.vscale)
            in_row = (t - row * row_d) / row_d
            end = u < 1.0 or u > span - 1.0
            back = t > depth - 1.0
            front = t < f.scale
            post = (int(u / 3.0) != int((u - f.scale) / 3.0)) or (int(t / 3.0) != int((t - f.scale) / 3.0))
            # what stands under the seating: the frame, open, with posts every 3 m; ends and back closed
            # (or, with "open_back", the back and ends a steel frame too, so the view through stays open)
            closed = (end or back) and not g.get("open_back")
            for y in range(gy + 1, tread):
                self.put(x, y, z, "white_terracotta" if closed else (STEEL if post else "air"))
            self.put(x, gy, z, "polished_andesite")
            if front:
                for k in range(1, 3):
                    self.put(x, tread + k, z, "white_terracotta" if k == 1 else "iron_bars")
                self.put(x, tread, z, STEEL)
                continue
            if back:
                for k in range(0, round(1.2 / f.vscale) + 1):
                    self.put(x, tread + k, z, "white_terracotta")
                continue
            if end:
                self.put(x, tread, z, STEEL)
                self.put(x, tread + 1, z, "air")   # an exit: the treads at each end are the stair down
                continue
            self.put(x, tread, z, STEEL)
            on_aisle = (u % aisle) < 1.2
            if not on_aisle and in_row < 0.55:
                section = int(u / 10.0) % len(SEATS)
                self.put(x, tread + 1, z, SEATS[section])
            placed += 1
            if g.get("roof") and t > depth * 2 / 3:
                top = base + round((g["back_h_m"] + 3.5) / f.vscale)
                self.put(x, top, z, "smooth_quartz" if int(u) % 6 else "red_concrete")
                if t > depth - 1.5 and int(u) % 6 == 0:
                    for y in range(tread + 1, top):
                        self.put(x, y, z, STEEL)
        self.log.setdefault("grandstands", {})[g["name"]] = placed

    # ---- the pit lane: garages, booms, pit wall stands, exit lights ----------------------------
    def lane(self):
        P = self.pit
        sign = 1 if P["side"] == "left" else -1
        C = [complex(*c) for c in P["centre"]]
        return P, sign, C

    def lane_at(self, s: float):
        """(centre, normal away from the track, y) on the pit lane at station s, or None."""
        P, sign, C = self.lane()
        n = self.tr.n
        u = (s - P["from"]) % n
        if u > len(C) - 2:
            return None
        i = int(u)
        t = u - i
        c = C[i] * (1 - t) + C[i + 1] * t
        dirn = C[min(len(C) - 1, i + 2)] - C[max(0, i - 1)]
        dirn = dirn / abs(dirn)
        nl = dirn * -1j if sign > 0 else dirn * 1j
        y = self.f.y(P["y_m"][i] * (1 - t) + P["y_m"][i + 1] * t)
        return c, nl, y

    def garages(self) -> None:
        g, f = self.cfg["garages"], self.f
        pw = self.pit["half_width_m"]
        L = (g["to"] - g["from"]) / g["count"]
        cols = self.cfg["team_colours"]
        foot: dict = {}
        s = g["from"]
        while s <= g["to"]:
            got = self.lane_at(s)
            if got:
                c, nl, y = got
                # as deep as the room behind the lane allows: up to 1 m short of the track's own strip
                room, t = g["depth_m"], 0.0
                while t <= g["depth_m"] + 1.0:
                    q = c + nl * f.blocks(pw + 0.5 + t)
                    if (math.floor(q.real), math.floor(q.imag)) in self.mask and t > 1.0:
                        room = max(0.0, t - 1.0)
                        break
                    t += f.scale / 2
                t = 0.0
                while t <= room:
                    q = c + nl * f.blocks(pw + 0.5 + t)
                    key = (math.floor(q.real), math.floor(q.imag))
                    foot.setdefault(key, (s, t, y, room))
                    t += f.scale / 2
            s += f.scale / 2
        self.clear_items(set(foot), "garages")
        H = round(g["height_m"] / f.vscale)
        door = round(g["door_h_m"] / f.vscale)
        built = 0
        for (x, z), (s, t, y, room) in foot.items():
            if not self.free(x, z) or room < 4.0:
                continue
            i = min(g["count"] - 1, int((s - g["from"]) / L))
            a = (s - g["from"]) - i * L
            team = g["teams"][i]
            main, second = cols.get(team, [STEEL, "smooth_quartz"])
            front, back = t < f.scale, t > room - f.scale
            side = a < f.scale or a > L - f.scale
            pier = a < 1.0 or a > L - 1.0 or abs(a - L / 2) < 0.5
            gy = self.ground_y(x, z)
            for yy in range(min(gy, y) - 1, y):
                self.put(x, yy, z, "stone")
            self.put(x, y, z, "smooth_stone")   # the pale floor
            for k in range(1, H):
                yy = y + k
                if side or back:
                    b = main if (back and k <= door and not side) else "smooth_quartz"
                elif front:
                    if k <= door and not pier:
                        b = "air"           # the doors, open onto the inner lane
                    elif k <= door + 2:
                        b = main            # the team's fascia
                    elif k == door + 3:
                        b = second
                    elif k < H - 1:
                        b = "black_stained_glass"   # hospitality windows over the garage
                    else:
                        b = "smooth_quartz"
                elif t < 1.0 and k > door + 2:
                    b = "air"
                else:
                    b = "air"
                self.put(x, yy, z, b)
            self.put(x, y + H, z, STEEL if not front else second)
            built += 1
        # a boom over each box, from the garage front out over the inner lane, above the lane's air
        bx = self.cfg["pit_boxes"]
        for i in range(g["count"]):
            s = g["from"] + (i + 0.5) * L
            got = self.lane_at(s)
            if not got:
                continue
            c, nl, y = got
            team = g["teams"][i]
            main = cols.get(team, [STEEL])[0]
            t = pw + 0.5
            while t > -0.5:
                q = c + nl * f.blocks(t)
                self.put(math.floor(q.real), y + 12, math.floor(q.imag), main if t > 0.5 else "redstone_lamp", span=True)
                t -= f.scale / 2
        self.log["garages"] = built

    def paddock(self) -> None:
        """The pit tents' site (adamsapple round 2): the scan-only buildings the style config's `paddock`
        names are taken down (the town no longer builds them) and a low white paddock structure stands on
        each footprint instead: walls 5 m high on the track side and the ends, open on the lane side
        with a post every 3 m, a flat white roof, no windows."""
        ids = set((self.town.cfg.get("paddock") or {}).get("scan_ids", []))
        cfg, f = self.cfg.get("paddock", {}), self.f
        H = round(cfg.get("height_m", 5.0) / f.vscale)
        P, sign, C = self.lane()
        stats = {}
        for bid, district, cells, tags in self.items:
            if bid not in ids:
                continue
            for (x, y, z) in self.town.building(bid, district, cells, tags):
                if self.kept(x, z):
                    continue
                gy = self.ground_y(x, z)
                self.out[(x, y, z)] = "air" if y > gy else ("polished_andesite" if y == gy else "stone")
            self.cleared |= cells
            fp = {c for c in cells if c not in self.mask and not self.kept(*c)
                  and self.G.at(*c) == self.G.at(*c) and self.G.at(*c) > 0.3}
            if not fp:
                continue
            gys = sorted(self.ground_y(x, z) for x, z in fp)
            # one flat roof a bucket of 24 x 24 blocks (12 m), its height the bucket's median ground + 5 m,
            # so a long tent on a sloping quay steps a block now and then instead of towering at one end
            buckets: dict = {}
            for (x, z) in fp:
                buckets.setdefault((x // 24, z // 24), []).append(self.ground_y(x, z))
            level = {k: sorted(v)[len(v) // 2] + H for k, v in buckets.items()}
            built = 0
            for (x, z) in fp:
                q = complex(x + 0.5, z + 0.5)
                i = min(range(len(C)), key=lambda i: abs(C[i] - q))
                dirn = C[min(len(C) - 1, i + 2)] - C[max(0, i - 1)]
                dirn = dirn / abs(dirn)
                nl = dirn * -1j if sign > 0 else dirn * 1j
                sx = (1 if nl.real > 0 else -1) if abs(nl.real) >= abs(nl.imag) else 0
                sz = (1 if nl.imag > 0 else -1) if abs(nl.imag) > abs(nl.real) else 0
                lane_open = (x + sx, z + sz) not in fp
                edge = any(n not in fp for n in ((x + 1, z), (x - 1, z), (x, z + 1), (x, z - 1)))
                gy = self.ground_y(x, z)
                roof = level[(x // 24, z // 24)]
                for y in range(gy + 1, roof):
                    if edge and not lane_open:
                        b = "white_terracotta"
                    elif lane_open and edge and (x + z) % 6 == 0:
                        b = "smooth_quartz"      # a post on the open side
                    elif x % 8 == 0 and z % 8 == 0:
                        b = "smooth_quartz"      # a roof post inside
                    else:
                        b = "air"
                    self.put(x, y, z, b)
                self.put(x, roof, z, "smooth_quartz")
                built += 1
            stats[bid] = {"cells": built, "roofs": sorted(set(level.values())), "ground_spread": gys[-1] - gys[0]}
        self.log["paddock"] = stats

    def pit_wall_stands(self) -> None:
        g, f, st = self.cfg["garages"], self.f, self.cfg["pit_wall_stands"]
        pw = self.pit["half_width_m"]
        L = (g["to"] - g["from"]) / g["count"]
        made = 0
        for i in range(g["count"]):
            mid = g["from"] + (i + 0.5) * L
            main, second = self.cfg["team_colours"].get(g["teams"][i], [STEEL, "smooth_quartz"])
            s = mid - st["len_m"] / 2
            while s <= mid + st["len_m"] / 2:
                got = self.lane_at(s)
                if got:
                    c, nl, y = got
                    wall_top = y + 7
                    end = abs(s - mid) > st["len_m"] / 2 - f.scale
                    for t in (pw + 0.25, pw + 0.75, pw + 1.25):     # on the wall and toward the track
                        q = c - nl * f.blocks(t)
                        x, z = math.floor(q.real), math.floor(q.imag)
                        if (x, z) in self.mask and t > pw + 0.5:
                            continue
                        floor = wall_top + 1
                        top = floor + round(st["h_m"] / f.vscale)
                        if not (x, z) in self.mask:
                            for yy in range(self.ground_y(x, z) + 1, floor):
                                if end:
                                    self.put(x, yy, z, STEEL)
                        m = self.mask.get((x, z))
                        lift = max(0, m[1] + 1 - floor) if m else 0   # stand on the strip's top, never in it
                        self.put(x, floor + lift, z, STEEL, span=True)
                        for yy in range(floor + 1, top):
                            self.put(x, yy + lift, z, STEEL if end else ("black_stained_glass" if t > pw + 1.0 and yy < floor + 4 else "air"), span=True)
                        self.put(x, top + lift, z, main, span=True)
                    made += 1
                s += f.scale / 2
        self.log["pit_wall_stands"] = g["count"]

    def exit_lights(self) -> None:
        """The pit exit's red and green lights on a pole just outside the lane's edge, where the ground
        is open (f1 round 2: at the exit line the lane is cut into a 6 m face and the lights were
        built inside it), and, where the config has `blue_s`, the flashing blue light farther on at
        the exit road (B1.6.3)."""
        e, f = self.cfg["pit_exit_lights"], self.f
        pw = self.pit["half_width_m"]
        spots = []
        for s, kind in ((e["s"], "red_green"), (e.get("blue_s"), "blue")):
            if s is None:
                continue
            got = self.lane_at(s)
            if not got:
                continue
            c, nl, y = got
            off = e.get("off_m", 1.0)
            for extra in (0.0, 0.5, 1.0, 1.5, 2.0):
                q = c + nl * f.blocks(pw + off + extra)
                x, z = math.floor(q.real), math.floor(q.imag)
                if (x, z) not in self.mask and self.ground_y(x, z) <= y + 2:
                    break
            else:
                continue
            gy = self.ground_y(x, z)
            pole = round(e["pole_m"] / f.vscale)
            for yy in range(min(gy, y) + 1, y + pole + 1):
                self.put(x, yy, z, "polished_andesite")
            if kind == "red_green":
                self.put(x, y + pole + 1, z, "green_terracotta")   # green, off
                self.put(x, y + pole + 2, z, "redstone_lamp[lit=true]")   # red, lit: the lane is closed
            else:
                self.put(x, y + pole + 1, z, "blue_concrete")
                self.put(x, y + pole + 2, z, "sea_lantern")   # the blue light, lit
            self.put(x, y + pole + 3, z, "black_concrete")
            spots.append({"light": kind, "at": [x, y, z]})
        self.log["exit_lights"] = spots

    # ---- the start gantry ----------------------------------------------------------------------
    def gantry(self) -> None:
        gc, f = self.cfg["gantry"], self.f
        s = gc["s"]
        y = self.road_y(s)
        under = y + round(gc["underside_m"] / f.vscale)
        dl = self.clear_of_strip(s, "left", self.barrier_d(s, "left"))
        dr = self.clear_of_strip(s, "right", self.barrier_d(s, "right"))
        l, r = self.tr.widths(s)
        mid = (l - r) / 2
        # the block columns across the gantry, in order from the right: lamp or black is chosen per whole
        # column (a column is visited by two quarter-metre steps: choosing per step let the second
        # overwrite the first and the five lights ran into one bar)
        cols: dict = {}
        d = -dr
        while d <= dl:
            cols.setdefault(self.at_lat(s, d), d)
            d += f.scale / 2
        keys = list(cols)
        centre = min(range(len(keys)), key=lambda i: abs(cols[keys[i]] - mid))
        lamp_w, gap_w, n = gc.get("lamp_w", 2), gc.get("gap_w", 1), gc.get("lights", 5)
        total = n * lamp_w + (n - 1) * gap_w
        first = centre - total // 2          # the first column of the first lamp
        lit = 0
        for i, (x, z) in enumerate(keys):
            d = cols[(x, z)]
            post = d < -dr + 1.0 or d > dl - 1.0
            if post:
                for yy in range(self.ground_y(x, z) + 1, under + 7):
                    self.put(x, yy, z, "black_concrete")
            self.put(x, under + 5, z, "black_concrete", span=True)
            self.put(x, under + 6, z, "black_concrete", span=True)
            j = i - first                    # 0 .. total-1 inside the bar; the rest of the gantry's face is black
            lamp = 0 <= j < total and (j % (lamp_w + gap_w)) < lamp_w
            lit += lamp
            for row in range(0, 5):
                if row in (0, 4) or not lamp:
                    b = "black_concrete"
                else:
                    b = "redstone_lamp" if row >= 2 else "green_stained_glass"
                self.put(x, under + row, z, b, span=True)
        self.log["gantry"] = {"s": s, "underside_blocks": under - y, "lamp_columns": lit, "lights": n}

    # ---- marshal posts -------------------------------------------------------------------------
    GLYPHS = {
        "0": ["XXX", "X.X", "X.X", "X.X", "XXX"], "1": [".X.", "XX.", ".X.", ".X.", "XXX"],
        "2": ["XXX", "..X", "XXX", "X..", "XXX"], "3": ["XXX", "..X", "XXX", "..X", "XXX"],
        "4": ["X.X", "X.X", "XXX", "..X", "..X"], "5": ["XXX", "X..", "XXX", "..X", "XXX"],
        "6": ["XXX", "X..", "XXX", "X.X", "XXX"], "7": ["XXX", "..X", "..X", "..X", "..X"],
        "8": ["XXX", "X.X", "XXX", "X.X", "XXX"], "9": ["XXX", "X.X", "XXX", "..X", "XXX"],
        "A": [".X.", "X.X", "XXX", "X.X", "X.X"], "B": ["XX.", "X.X", "XX.", "X.X", "XX."],
        "C": ["XXX", "X..", "X..", "X..", "XXX"], "D": ["XX.", "X.X", "X.X", "X.X", "XX."],
        "S": ["XXX", "X..", "XXX", "..X", "XXX"],
    }
    HUTS = [(4, 3), (3, 2), (2, 2)]   # blocks along the track, blocks back from it

    def _post_spot(self, p: dict):
        """(cells, front cells, side sign, extra) of the first hut that fits: the post's own side and
        station first, then its other side, then up to `search_m` metres either way along the lap; the
        full 2 x 1.5 m hut first, then smaller ones; up to 8 m behind the barrier."""
        s0, side0 = p["s"], p["side"]
        far = p.get("search_m", 40)
        shifts = [0.0] + [sg * k for k in range(6, int(far) + 1, 6) for sg in (1, -1)]
        for na, nb in self.HUTS:
            for ds in shifts:
                for side in (side0, "right" if side0 == "left" else "left"):
                    sign = 1 if side == "left" else -1
                    s = p["s"] + ds
                    base_d = self.barrier_d(s, side) + 1.0
                    for extra in [0.5 * k for k in range(0, 17)]:
                        cells = {self.at_lat(s + 0.5 * a, sign * (base_d + extra + 0.5 * b)) for a in range(na) for b in range(nb)}
                        if all(self.free(x, z) for x, z in cells):
                            return s, side, sign, base_d + extra, na, nb, cells
        return None

    def _sign_board(self, s: float, sign: int, d: float, na: int, gy: int, label: str) -> None:
        """A white board on the hut's roof facing the track, the post's number in 3 x 5 block digits
        (black on white), read left to right from the track. `label` is the digits (and the letter) of
        the post: lettering made of blocks is the world's way (no sign text)."""
        f = self.f
        text = [self.GLYPHS[c] for c in label if c in self.GLYPHS]
        width = sum(len(g[0]) for g in text) + max(0, len(text) - 1)
        mid = 0.5 * (na - 1) / 2
        a_of = lambda col: (mid + (width - 1) / 2 * 0.5 - col * 0.5) if sign < 0 else (mid - (width - 1) / 2 * 0.5 + col * 0.5)
        cols = [(self.at_lat(s + a_of(c), sign * d)) for c in range(width)]
        if not all(self.free(x, z) or any(self.at_lat(s + 0.5 * a, sign * (d + 0.5 * b)) == (x, z) for a in range(na) for b in range(3))
                   for x, z in cols):
            return   # the overhang has no room: the post stays without its board
        col = 0
        for gi, g in enumerate(text):
            for gc in range(len(g[0])):
                x, z = cols[col]
                for row in range(5):
                    self.put(x, gy + 6 + (4 - row), z, "black_concrete" if g[row][gc] == "X" else "smooth_quartz")
                col += 1
            if gi < len(text) - 1:
                x, z = cols[col]
                for row in range(5):
                    self.put(x, gy + 6 + (4 - row), z, "smooth_quartz")
                col += 1

    def marshal_posts(self) -> None:
        f = self.f
        made, missed = [], []
        for p in self.cfg["marshal_posts"]:
            if p.get("tunnel"):
                continue
            spot = self._post_spot(p)
            if not spot:
                missed.append(p["post"])
                continue
            s, side, sign, d, na, nb, cells = spot
            gy = max(self.ground_y(x, z) for x, z in cells)
            front = {self.at_lat(s + 0.5 * a, sign * d) for a in range(na)}
            for (x, z) in cells:
                for k in range(1, 5):
                    b = "orange_terracotta"
                    if (x, z) in front and k in (2, 3):
                        b = "black_stained_glass"
                    self.put(x, gy + k, z, b)
                self.put(x, gy + 5, z, "smooth_quartz")
                for yy in range(self.ground_y(x, z), gy + 1):
                    self.put(x, yy, z, "stone")
            # the light panel on a pole at the upstream front corner, facing oncoming cars, dark
            x, z = self.at_lat(s - 0.5, sign * d)
            if self.free(x, z):
                for k in range(1, 5):
                    self.put(x, gy + k, z, "polished_andesite")
                self.put(x, gy + 5, z, "black_concrete")
                self.put(x, gy + 6, z, "black_concrete")
            if p.get("label"):
                self._sign_board(s, sign, d, na, gy, str(p["label"]))
            made.append(p["post"] if (s, side) == (p["s"], p["side"]) else f"{p['post']}@{s:.0f}{side[0]}")
        self.log["marshal_posts"] = made
        if missed:
            self.log["marshal_posts_no_room"] = missed

    # ---- footbridges ---------------------------------------------------------------------------
    def footbridges(self) -> None:
        fb, f = self.cfg["footbridge"], self.f
        made = []
        for b in self.cfg["footbridges"]:
            best = None
            for off in [0] + [sg * k for k in range(2, 31, 2) for sg in (1, -1)]:
                snap = dict(self.out)
                got = self._bridge(b["s"] + off, fb)
                if got["stairs"] == 2:
                    best = None
                    break
                if best is None or got["stairs"] > best[1]["stairs"]:
                    best = (off, got)
                self.out = snap
            if best is not None:   # no station had both stairs: the best one, logged as such
                got = self._bridge(b["s"] + best[0], fb)
            made.append({**got, "asked": b["s"]})
        self.log["footbridges"] = made

    def _bridge(self, s0: float, fb: dict) -> dict:
        f = self.f
        y = self.road_y(s0)
        deck = y + round(fb["clear_m"] / f.vscale)
        dl = self.clear_of_strip(s0, "left", self.barrier_d(s0, "left")) + 1.5
        dr = self.clear_of_strip(s0, "right", self.barrier_d(s0, "right")) + 1.5
        w = fb["width_m"] / 2
        a = -w
        while a <= w:
            s = s0 + a
            edge = abs(a) > w - f.scale
            d = -dr
            while d <= dl:
                x, z = self.at_lat(s, d)
                tower = d < -dr + 2.0 or d > dl - 2.0
                if tower:
                    for yy in range(self.ground_y(x, z) + 1, deck):
                        self.put(x, yy, z, STEEL)
                self.put(x, deck, z, "red_concrete" if edge else "smooth_stone", span=True)
                if edge and tower:
                    pass   # a stair may come up here: no rail
                elif edge:
                    self.put(x, deck + 1, z, "smooth_quartz", span=True)
                    self.put(x, deck + 2, z, "iron_bars", span=True)
                self.put(x, deck - 1, z, "red_concrete" if edge else STEEL, span=True)
                d += f.scale / 2
            a += f.scale / 2
        stairs = 0
        for side, d_end in ((1, dl), (-1, -dr)):
            stairs += (self._stair(lambda k, a: [(s0 + u, d_end + side * (k - 0.5) * f.scale)
                                                  for u in self._span(-w, w)], deck, s0, side, "out")
                       or self._stair(lambda k, a: [(s0 + w + (k - 0.5) * f.scale, d)
                                                     for d in self._span(*sorted((d_end, d_end - side * 2.0)))],
                                      deck, s0, 1, "along")
                       or self._stair(lambda k, a: [(s0 - w - (k - 0.5) * f.scale, d)
                                                     for d in self._span(*sorted((d_end, d_end - side * 2.0)))],
                                      deck, s0, -1, "along"))
        return {"s": s0, "stairs": stairs}

    def _span(self, lo: float, hi: float):
        d = lo
        while d <= hi:
            yield d
            d += self.f.scale / 2

    def _stair(self, row_at, deck: int, s0: float, way: int, kind: str) -> int:
        """A flight from a bridge deck down to the ground: row_at(k, _) gives the (s, d) points of the
        k-th step, a block lower each; "out" runs on across the lap away from the track (way: which
        side), "along" beside it (way: up or down the lap). 1 if it reached the ground."""
        tr = self.tr
        i = int(s0) % tr.n
        v = tr.P[(i + 1) % tr.n] - tr.P[i]
        v = v / abs(v)
        nl = tr.N[i] / abs(tr.N[i])
        if kind == "out":
            n = nl * way
        else:
            n = v * way
        up = -n
        facing = (("east" if up.real > 0 else "west") if abs(up.real) > abs(up.imag)
                  else ("south" if up.imag > 0 else "north"))
        cells = {}
        k = 0
        while True:
            k += 1
            y = deck - k
            row = {self.at_lat(s, d) for s, d in row_at(k, None)}
            if any(not self.free(x, z) for x, z in row) or k > 60:
                return 0
            if all(self.ground_y(x, z) >= y for x, z in row):
                break
            for x, z in row:
                cells[(x, y, z)] = f"{STAIRS}[facing={facing}]"
                for yy in range(self.ground_y(x, z) + 1, y):
                    cells[(x, yy, z)] = STEEL
        for (x, y, z), b in cells.items():
            self.put(x, y, z, b)
        return 1

    # ---- the cars in their garages, and the timing tower ------------------------------------------
    # a car at 0.5 m a block, nose first (rows) and left to right (4 across), two layers over the floor:
    # W wing (second colour), N/M body (main), S sidepod (main), T tyre, D floor, K cockpit, A airbox
    CAR = (["WWWW", "TNNT", "TNNT", ".NN.", "SMMS", "SMMS", "SMMS", "SMMS", "TMMT", "TMMT", ".DD."],
           ["....", "....", "....", "....", ".KK.", ".AA.", ".MM.", ".MM.", "....", "....", "WWWW"])

    def cars(self) -> None:
        """Two cars in every garage, noses to the open door, in the team's colours (the scale and
        parts from docs/f1/f1-car.md, at 0.5 m a block: 5.5 m long, 2 m wide, 1 m high)."""
        g, f, c = self.cfg["garages"], self.f, self.cfg.get("cars", {})
        pw = self.pit["half_width_m"]
        L = (g["to"] - g["from"]) / g["count"]
        cols = self.cfg["team_colours"]
        placed = 0
        for i, team in enumerate(g["teams"]):
            main, second = cols.get(team, [STEEL, "smooth_quartz"])
            for share in c.get("at", [0.3, 0.7]):
                s0 = g["from"] + (i + share) * L
                got = self.lane_at(s0)
                if not got:
                    continue
                _, _, y = got
                for back in c.get("from_door_m", [1.0, 0.5, 0.0]):
                    cells = self._car(s0, y, pw + back, main, second)
                    if cells is not None:
                        break
                if cells is None:
                    continue
                # inside a garage the kit already owns the column, so a keep box doesn't bar a car
                self.out.update(cells)
                placed += 1
        self.log["cars"] = placed

    def _car(self, s0, y, out_m, main, second):
        """The car's cells with its nose `out_m` from the lane's centre, or None where any would be on
        the strip, over no ground, or outside the garage the kit built."""
        f = self.f
        cells = {}
        for layer, rows in enumerate(self.CAR):
                    for u, row in enumerate(rows):
                        for v, ch in enumerate(row):
                            if ch == ".":
                                continue
                            at = self.lane_at(s0 + (v - 1.5) * f.scale)
                            if not at:
                                continue
                            cc, nl, _ = at
                            q = cc + nl * f.blocks(out_m + u * f.scale)
                            block = {"W": second, "N": main, "M": main, "S": main, "T": "black_wool",
                                     "D": "black_terracotta", "K": "black_terracotta", "A": second}[ch]
                            cells[(math.floor(q.real), y + 1 + layer, math.floor(q.imag))] = block
        for x, yy, z in cells:
            g = self.G.at(x, z)
            if (x, z) in self.mask or g != g or g <= 0.3:
                return None
        return cells

    def tower(self) -> None:
        """The timing tower by the start: the qualifying order from OpenF1, a row a car, in team colours,
        on a dark pylon facing the track."""
        tw = self.cfg.get("timing_tower")
        if not tw:
            return
        for s in range(tw["s_range"][0], tw["s_range"][1] + 1, 5):
            for side in tw.get("sides", ["left", "right"]):
                if self._tower_at(tw, s, side):
                    return
        self.log["timing_tower"] = "no room in s_range on either side"

    def _tower_at(self, tw: dict, s: float, side: str) -> bool:
        f, tr = self.f, self.tr
        order = tw["order"]
        cols = self.cfg["team_colours"]
        p = interp_c(tr.P, s)
        nrm = interp_c(tr.N, s)
        nrm /= abs(nrm)
        h = nrm * -1j                           # along the lap (N is the left normal)
        sign = 1 if side == "left" else -1
        W, Dp = 7, 3                             # 3.5 m wide, 1.5 m deep
        base = round(2.0 / f.vscale)
        rows = len(order)
        d0 = self.clear_of_strip(s, side, self.barrier_d(s, side)) + tw.get("setback_m", 2.0)
        y0 = self.road_y(s)
        cells = {}
        for w in range(W):
            for k in range(Dp):
                q = p + nrm * f.blocks(sign * d0) + nrm * (sign * k) + h * (w - W // 2)
                x, z = math.floor(q.real), math.floor(q.imag)
                gy = self.ground_y(x, z)
                for y in range(min(gy, y0), y0 + base):
                    cells[(x, y, z)] = "polished_andesite"
                for r in range(rows):
                    team = order[r]
                    main, second = cols.get(team, [STEEL, "smooth_quartz"])
                    yb = y0 + base + 2 * (rows - 1 - r)
                    face = k in (0, Dp - 1)
                    if not face:
                        cells[(x, yb, z)] = cells[(x, yb + 1, z)] = "black_terracotta"
                        continue
                    cells[(x, yb, z)] = ("sea_lantern" if w == 0 else second if w == W - 1 else main)
                    cells[(x, yb + 1, z)] = "black_terracotta"
                top = y0 + base + 2 * rows
                for j in range(4):
                    cells[(x, top + j, z)] = "red_concrete" if j < 2 else "smooth_quartz"   # Monaco's colours
                cells[(x, top + 4, z)] = "black_terracotta"
        if not all(self.free(x, z, buildings=True) for x, _, z in cells):
            return False
        for (x, y, z), b in cells.items():
            self.put(x, y, z, b)
        self.log["timing_tower"] = {"s": s, "side": side, "cells": len(cells)}
        return True

    def build(self) -> dict:
        for g in self.cfg.get("grandstands", []):
            self.grandstand(g)
        self.paddock()
        self.garages()
        self.pit_wall_stands()
        self.exit_lights()
        self.gantry()
        self.marshal_posts()
        self.footbridges()
        self.cars()
        self.tower()
        return self.out


PARTS = {"pits": ["garages", "pit_wall_stands", "cars"], "footbridges": ["footbridges"],
         "grandstands": ["grandstands"], "marshal_posts": ["marshal_posts"],
         "paddock": ["paddock"], "gantry": ["gantry"], "exit_lights": ["exit_lights"],
         "fixes": ["paddock", "gantry", "exit_lights", "marshal_posts"]}


def stand_only(k: Kit, name: str, previous: str | None, previous_code: str | None = None) -> dict:
    """One grandstand's cells under the current config; with `previous`, plus air where the stand of
    that name under the old config had a cell the new one doesn't (a lowered or reshaped stand)."""
    if name in PARTS:
        def part(kit, cfg: dict) -> dict:
            kit.cfg, kit.out = cfg, {}
            for m in PARTS[name]:
                if m == "grandstands":
                    for g in cfg.get("grandstands", []):
                        kit.grandstand(g)
                else:
                    getattr(kit, m)()
            return dict(kit.out)
        cur = k.cfg
        old = {}
        if previous or previous_code:
            old_kit = k
            if previous_code:   # the part as the code at that revision built it
                REPO = APP.parent
                import importlib.util
                import subprocess
                src = subprocess.run(["git", "-C", str(REPO), "show",
                                      f"{previous_code}:app/generators/circuit/raceday.py"],
                                     capture_output=True, text=True, check=True).stdout
                pth = out_dir(k.slug) / "_old_raceday.py"
                pth.write_text(src)
                spec = importlib.util.spec_from_file_location("_old_raceday", pth)
                mod = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(mod)
                old_kit = mod.Kit(k.slug, k.osm)
            old = part(old_kit, json.loads(Path(previous).read_text()) if previous else cur)
        new = part(k, cur)
        for (x, y, z) in old:   # what only the old design had goes, down to the ground it stood on
            if (x, y, z) not in new and y > k.ground_y(x, z) and not k.kept(x, z) and (x, z) not in k.mask:
                new[(x, y, z)] = "air"
        return new
    if name in ("cars", "tower"):
        k.out = {}
        before = set()
        if name == "cars":
            k.garages()
            before = dict(k.out)
        getattr(k, name)()
        return {c: b for c, b in k.out.items() if c not in before or before[c] != b}

    def one(cfg: dict) -> dict:
        g = next((g for g in cfg.get("grandstands", []) if g["name"] == name), None)
        if g is None:
            raise SystemExit(f"no grandstand named {name!r}")
        k.out = {}
        k.grandstand(g)
        return dict(k.out)
    new = one(k.cfg)
    if previous:
        for c in one(json.loads(Path(previous).read_text())):
            new.setdefault(c, "air")
    return new


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("slug")
    ap.add_argument("what", choices=["plan", "write"])
    ap.add_argument("--osm", required=True)
    ap.add_argument("--server-stopped", action="store_true")
    ap.add_argument("--say")
    ap.add_argument("--clear-over-strip", type=float, default=0.0, metavar="M",
                    help="also clear this many metres over the strip's open columns of anything but the kit")
    ap.add_argument("--only", help="build just this part: a grandstand (by name), cars or tower")
    ap.add_argument("--previous", help="with --only: the raceday.json it was built from; cells it had and the "
                    "new design lacks are cleared")
    ap.add_argument("--previous-code", metavar="REV", help="with --only: the git revision whose raceday.py built "
                    "the part now standing (to clear what it built and the new code does not)")
    a = ap.parse_args()
    k = Kit(a.slug, a.osm)
    if a.only:
        cells = stand_only(k, a.only, a.previous, a.previous_code)
    else:
        cells = k.build()
    if a.what == "plan":
        say(f"race-day kit: {len(cells):,} cells; {json.dumps(k.log)[:400]}", a.slug, k.log, "raceday_plan")
        return

    over = {}
    if a.clear_over_strip:
        h = round(a.clear_over_strip / k.f.vscale)
        for (x, z), (lo, hi, tun) in k.mask.items():
            if tun or k.kept(x, z):
                continue
            for y in range(hi + 1, hi + 1 + h):
                over[(x, y, z)] = "air"

    def cells_for(box):
        x1, z1, x2, z2 = box
        out = {c: b for c, b in over.items() if x1 <= c[0] <= x2 and z1 <= c[2] <= z2}
        out.update({c: b for c, b in cells.items() if x1 <= c[0] <= x2 and z1 <= c[2] <= z2})
        return out

    fig = write_pass(a.slug, f"{a.slug}-raceday", a.say or f"{a.slug}: the race-day kit", "claude", cells_for, k.f.box,
                     skills=["f1-review", "f1-rules", "alpine1-critique", "adamsapple-review"],
                     sources=["the f1, alpine1 and adamsapple reviews (2026-12-17)", "FIA 2026 regulations as read by f1",
                              "IGN LiDAR HD (Etalab Open Licence 2.0)", "OpenStreetMap (ODbL)"],
                     server_stopped=a.server_stopped)
    say(f"race-day kit written: {fig['cells']:,} cells", a.slug, {**k.log, **fig}, "raceday_write")


if __name__ == "__main__":
    main()
