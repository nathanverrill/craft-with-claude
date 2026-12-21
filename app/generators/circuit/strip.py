"""Stages 4-7: the road's heights, the racing line and the track strip, from track.json and the
designer's track config, at any scale.

    PYTHONPATH=app python3 app/generators/circuit/strip.py <slug> heights     # track.json: y_m
    PYTHONPATH=app python3 app/generators/circuit/strip.py <slug> racing      # track.json: racing
    PYTHONPATH=app python3 app/generators/circuit/strip.py <slug> plan        # the strip's cells, counted
    PYTHONPATH=app python3 app/generators/circuit/strip.py <slug> write --server-stopped

The track config (`circuits/<slug>/track_config.json`, the track designer's) gives, by distance
along the lap in metres (`s`, station 0 the finish line):

    width:     [{"from": s, "to": s, "left": m, "right": m}]    half widths from the centre line
    shift:     [{"from", "to", "m"}]                             move the centre line left (+) or right
    kerbs:     [{"from", "to", "side": "left|right", "width": m}]   outside the white line
    runoff:    [{"from", "to", "side", "width": m, "surface": "asphalt|gravel|grass"}]
    escape_roads: [{"from", "length": m, "left": m, "right": m, "barrier"}]  straight on, approach heading
    sausages:  [{"from", "to", "side", "width": m}]  a raised yellow kerb just beyond the kerb
    barriers:  [{"from", "to", "side", "kind": "<a key of barrier_kinds>", "gap": m}]  ("kind": "open": no barrier, the edge ends at the kerb)
    barrier_kinds: {"armco": {"stack": ["stone_brick_wall", ...], "fence": m}}
    default_barrier: {"kind": "armco", "gap": 0.5}
    tunnels:   [{"from", "to", "height": m}]                    road on a straight grade, walls and roof
    pit:       {"from", "to", "side", "offset": m, "width": m, "taper": m, "wall": "<kind>"}
    lines:     {"start": s, "grid": {"first": s, "slots": n, "spacing": m}, "timing": [s, ...],
                "braking": [{"s": corner s, "side", "at": [150, 100, 50]}], "drs": [{"from", "to"}]}
    racing_line: true | false

Ranges may wrap past the finish (from > to). Anything missing has a default.
"""
from __future__ import annotations

import argparse
import bisect
import json
import math
import sys
from pathlib import Path

APP = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(APP), str(APP / "generators")]
from generators.circuit.common import Frame, Raster, circuit_dir, out_dir, say, write_pass  # noqa: E402

BLOCKS = json.loads((APP / "generators" / "track_blocks.json").read_text())
CAR_HALF_M = 1.0
OPEN_AIR_M = 6.0        # air cleared over the open road
FILL_M = 1.5            # filler under the road surface
DEFAULT_KINDS = {
    # stacks bottom up, on the road's own level; "fence" metres of iron bars above (debris fence)
    "armco": {"stack": ["polished_andesite", "stone_brick_wall"], "fence": 0},
    "armco_fence": {"stack": ["polished_andesite", "stone_brick_wall"], "fence": 3.0},
    "concrete": {"stack": ["smooth_stone", "smooth_stone"], "fence": 0},
    "concrete_fence": {"stack": ["smooth_stone", "smooth_stone"], "fence": 3.0},
    "tyres": {"stack": ["black_wool", "black_wool"], "fence": 0},
    "pit_wall": {"stack": ["smooth_stone", "smooth_stone", "smooth_stone"], "fence": 2.0},
    "none": {"stack": [], "fence": 0},
}
SURFACES = {"asphalt": BLOCKS["asphalt"], "gravel": "gravel", "grass": "grass_block", "pavement": "stone_bricks"}
KERB_WHITE = BLOCKS["paint"]
SAUSAGE = "yellow_concrete"   # a raised kerb behind a chicane's apex, one block over the road
KERB_RED = BLOCKS["kerb"]


# ------------------------------------------------------------------ config by distance

def in_range(s: float, a: float, b: float, n: float) -> bool:
    return a <= s <= b if a <= b else (s >= a or s <= b)


def at(items, s: float, n: float, side: str | None = None):
    """The last item whose range holds s (and side, if given)."""
    hit = None
    for it in items or ():
        if side and it.get("side", side) != side:
            continue
        if in_range(s, it["from"], it["to"], n):
            hit = it
    return hit


class Track:
    def __init__(self, slug: str):
        self.slug = slug
        self.f = Frame.load(slug)
        self.path = circuit_dir(slug) / "track.json"
        self.t = json.loads(self.path.read_text())
        cp = circuit_dir(slug) / "track_config.json"
        self.cfg = json.loads(cp.read_text()) if cp.exists() else {}
        self.C = [complex(x, z) for x, z in self.t["centre"]]
        self.n = len(self.C)            # stations, one a metre
        self.L = float(self.n)          # lap in metres (station spacing 1 m)
        self.kinds = {**DEFAULT_KINDS, **self.cfg.get("barrier_kinds", {})}
        self._shifted()
        self.level_caps = []
        for lv in self.cfg.get("level_road", []):   # a flat stretch that rounds across a block step stays at its lowest height
            y = self.t.get("y_m")
            if y:
                cap = min(y[i % self.n] for i in range(lv["from"], lv["to"] + 1))
                self.level_caps.append((lv["from"], lv["to"], cap))
                for i in range(lv["from"], lv["to"] + 1):
                    y[i % self.n] = min(y[i % self.n], cap)

    def save(self) -> None:
        self.path.write_text(json.dumps(self.t, separators=(",", ":")) + "\n")

    def _shifted(self) -> None:
        """The centre with the config's shifts applied, smoothed where a shift starts and ends."""
        sh = [0.0] * self.n
        for i in range(self.n):
            it = at(self.cfg.get("shift"), i, self.n)
            sh[i] = it["m"] if it else 0.0
        sh = smooth(sh, 15)
        N = self.normals(self.C)
        self.P = [self.C[i] + N[i] * self.f.blocks(sh[i]) for i in range(self.n)]
        self.N = self.normals(self.P)

    def normals(self, P):
        n = len(P)
        out = []
        for i in range(n):
            d = P[(i + 2) % n] - P[i - 2]
            d = d / abs(d) if abs(d) else 1
            out.append(d * -1j)  # left of the direction of travel (x east, z south)
        return out

    def widths(self, i: float) -> tuple[float, float]:
        it = at(self.cfg.get("width"), i, self.n)
        if it:
            return it["left"], it["right"]
        m = self.t["map"][int(i) % self.n]
        w = None
        try:
            w = float(str(m.get("width") or "0").split()[0])
        except (ValueError, IndexError):
            pass
        if not w:
            lanes = int(m.get("lanes") or 3) if str(m.get("lanes") or "").isdigit() else 3
            w = max(9.0, min(16.0, lanes * 3.5))
        return w / 2, w / 2

    def tunnel(self, i: float):
        return at(self.cfg.get("tunnels"), i, self.n)


def smooth(v: list[float], k: int, closed: bool = True) -> list[float]:
    n = len(v)
    h = k // 2
    if closed:
        ext = v[-h:] + v + v[:h]
    else:
        ext = [v[0]] * h + v + [v[-1]] * h
    acc = [0.0]
    for x in ext:
        acc.append(acc[-1] + x)
    return [(acc[i + k] - acc[i]) / k for i in range(n)]


def median_filter(v: list[float], k: int) -> list[float]:
    n, h = len(v), k // 2
    return [sorted(v[(i + j) % n] for j in range(-h, h + 1))[h] for i in range(n)]


def interp(v: list[float], s: float) -> float:
    n = len(v)
    i = math.floor(s)
    u = s - i
    return v[i % n] * (1 - u) + v[(i + 1) % n] * u


def interp_c(v: list[complex], s: float) -> complex:
    n = len(v)
    i = math.floor(s)
    u = s - i
    return v[i % n] * (1 - u) + v[(i + 1) % n] * u


# ------------------------------------------------------------------ heights

def heights(tr: Track) -> dict:
    """The road's height every metre, in metres above sea: the scan's ground across the road at each
    station (median of five points), with tunnels on a straight grade between their ends, then
    smoothed along the lap."""
    g = Raster.load(tr.f, "ground")
    raw = []
    for i in range(tr.n):
        p, nrm = tr.P[i], tr.N[i]
        vals = [g.bilinear((p + nrm * tr.f.blocks(d)).real, (p + nrm * tr.f.blocks(d)).imag) for d in (-3, -1.5, 0, 1.5, 3)]
        vals = [v for v in vals if not math.isnan(v)]
        raw.append(sorted(vals)[len(vals) // 2] if vals else math.nan)
    inside = [bool(tr.tunnel(i)) or math.isnan(raw[i]) for i in range(tr.n)]
    y = list(raw)
    # straight grade across every run of tunnel (or missing) stations
    i = 0
    while i < tr.n:
        if not inside[i]:
            i += 1
            continue
        j = i
        while j < tr.n + i and inside[j % tr.n]:
            j += 1
        a, b = raw[(i - 1) % tr.n], raw[j % tr.n]
        span = j - i + 1
        for k in range(i, j):
            y[k % tr.n] = a + (b - a) * (k - i + 1) / span
        i = j
    y = smooth(median_filter(y, 9), 15)
    grades = [abs(y[(i + 4) % tr.n] - y[i]) / 4 for i in range(tr.n)]
    tr.t["y_m"] = [round(v, 2) for v in y]
    tr.t["heights_source"] = "IGN LiDAR HD ground (Etalab Open Licence 2.0), median across the road, tunnels graded"
    tr.save()
    climb = max(y) - min(y)
    dev = sorted(abs(y[i] - raw[i]) for i in range(tr.n) if not inside[i])
    p95 = dev[int(0.95 * len(dev))] if dev else 0
    return {"climb_m": round(climb, 1), "max_grade": round(max(grades), 3), "p95_off_scan_m": round(p95, 2),
            "tunnel_m": sum(inside), "low_m": round(min(y), 1), "high_m": round(max(y), 1)}


# ------------------------------------------------------------------ racing line

def racing(tr: Track) -> dict:
    from generators.circuit.racing import curvature, racing_line
    left, right = [], []
    for i in range(tr.n):
        l, r = tr.widths(i)
        left.append(tr.f.blocks(l))
        right.append(tr.f.blocks(r))
    a = racing_line(tr.P, tr.N, left, right, margin=tr.f.blocks(CAR_HALF_M) + 0.5, iters=200)
    tr.t["racing"] = [round(tr.f.scale * v, 2) for v in a]  # metres, + left of the shifted centre
    tr.save()
    P = [tr.P[i] + tr.N[i] * a[i] for i in range(tr.n)]
    k = curvature(P)
    return {"max_offset_m": round(max(abs(v) for v in tr.t["racing"]), 1),
            "min_radius_m": round(tr.f.scale / max(abs(x) for x in k), 1)}


# ------------------------------------------------------------------ the strip

def plan(tr: Track) -> dict:
    """Every cell of the strip: {(x, y, z): block}. Swept every quarter metre along and across; a
    cell takes the sample nearest the centre line."""
    f = tr.f
    if "y_m" not in tr.t:
        raise SystemExit("No heights yet: run `strip.py <slug> heights` first.")
    Y = tr.t["y_m"]
    A = tr.t.get("racing") if tr.cfg.get("racing_line", True) else None
    dflt = tr.cfg.get("default_barrier", {"kind": "armco_fence", "gap": 0.5})
    lines = tr.cfg.get("lines", {})
    pit = tr.cfg.get("pit")
    step = 0.25 if f.scale <= 0.5 else 0.5
    best: dict[tuple[int, int], tuple] = {}

    def offer(x, z, d, s, zone, side, extra=None):
        key = (math.floor(x), math.floor(z))
        prev = best.get(key)
        rank = 0 if zone in ("road", "paint", "kerb", "sausage") else 1 if zone in ("runoff", "pit") else 2
        cand = (rank, abs(d), s, d, zone, side, extra)
        if prev is None or cand[:2] < prev[:2]:
            best[key] = cand

    s = 0.0
    while s < tr.n:
        p = interp_c(tr.P, s)
        nrm = interp_c(tr.N, s)
        nrm = nrm / abs(nrm)
        l, r = tr.widths(s)
        for side, half, sign in (("left", l, 1), ("right", r, -1)):
            kerb = at(tr.cfg.get("kerbs"), s, tr.n, side)
            kw = kerb["width"] if kerb else 0.0
            ro = at(tr.cfg.get("runoff"), s, tr.n, side)
            rw = ro["width"] if ro else 0.0
            bar = at(tr.cfg.get("barriers"), s, tr.n, side) or dflt
            gap = bar.get("gap", 0.5)
            kind = tr.kinds.get(bar.get("kind", "armco"), tr.kinds["armco"])
            outer = half + kw + rw + gap
            if bar.get("kind") == "open":   # open edge: the strip ends at the kerb (or run-off)
                outer = half + kw + rw
            d = 0.0
            while d <= outer + f.scale + 1e-9:
                q = p + nrm * f.blocks(sign * d)
                if d <= half:
                    zone = "paint" if d > half - f.scale else "road"
                    offer(q.real, q.imag, sign * d, s, zone, side)
                elif d <= half + kw:
                    offer(q.real, q.imag, sign * d, s, "kerb", side, d - half)
                elif d <= half + kw + rw:
                    offer(q.real, q.imag, sign * d, s, "runoff", side, ro.get("surface", "asphalt"))
                elif d <= outer:
                    offer(q.real, q.imag, sign * d, s, "gap", side)
                elif bar.get("kind") != "open":
                    offer(q.real, q.imag, sign * d, s, "barrier", side, kind)
                d += step
        s += step

    for e in tr.cfg.get("escape_roads", []):
        escape_road(tr, e, offer, step)
    for sg in tr.cfg.get("sausages", []):
        s = float(sg["from"])
        while in_range(s, sg["from"], sg["to"], tr.n):
            side = sg["side"]
            sign = 1 if side == "left" else -1
            half = tr.widths(s)[0 if side == "left" else 1]
            kerb = at(tr.cfg.get("kerbs"), s, tr.n, side)
            d0 = half + (kerb["width"] if kerb else 0.0)
            d = d0
            while d < d0 + sg.get("width", 0.5):
                q = interp_c(tr.P, s) + interp_c(tr.N, s) * f.blocks(sign * d)
                offer(q.real, q.imag, sign * d, s % tr.n, "sausage", side)
                d += step
            s = (s + step) % tr.n

    pit_cells = pit_lane(tr, best) if pit else {}

    cells: dict[tuple[int, int, int], str] = {}
    tr.tunnel_cols = {k for k, v in best.items() if tr.tunnel(v[2])}
    open_air = round(OPEN_AIR_M / f.vscale)
    fill = max(1, round(FILL_M / f.vscale))
    lodestone_at = {}
    every = BLOCKS.get("centre_marker_every_m", 10)
    for i in range(0, tr.n, every):
        p = tr.P[i]
        lodestone_at[(math.floor(p.real), math.floor(p.imag))] = i
    start = lines.get("start", 0.0)
    timing = lines.get("timing", [])
    grid = lines.get("grid")
    overtake = lines.get("overtake", [])
    grid_marks = []
    if grid:
        for k in range(grid.get("slots", 20)):
            grid_marks.append(((grid["first"] - k * grid.get("spacing", 8)) % tr.n, "left" if k % 2 == 0 else "right"))
    braking = []
    for bk in lines.get("braking", []):
        for dist in bk.get("at", [150, 100, 50]):
            braking.append(((bk["s"] - dist) % tr.n, bk.get("side", "right")))

    box = (grid or {}).get("box")

    def grid_box(gs, gside, s, d):
        """A slot's paint at (s, d): a yellow front line across the box, white side lines running back
        `side_len` from it, the back open. Without a `box`, a white bar across the slot's half."""
        if not box:
            return BLOCKS["paint"] if gside == side and near(s, [gs], f.scale / 2) and abs(d) > 1.0 else None
        cd = box["centre"][gside] * (1 if gside == "left" else -1)
        hw = box["width"] / 2
        back = (gs - s) % tr.n
        if back > box.get("side_len", 6.0) + f.scale and back < tr.n - f.scale:
            return None
        if near(s, [gs], f.scale / 2) and abs(d - cd) <= hw + f.scale / 2:
            return box.get("front", "yellow_concrete")
        if back <= box.get("side_len", 6.0) and abs(abs(d - cd) - hw) < f.scale / 2:
            return BLOCKS["paint"]
        return None

    def near(s, targets, tol):
        return any(abs((s - t + tr.n / 2) % tr.n - tr.n / 2) <= tol for t in targets)

    for (x, z), (_, _, s, d, zone, side, extra) in best.items():
        y = f.y(interp(Y, s))
        tun = tr.tunnel(s)
        top = y + (round(tun["height"] / f.vscale) if tun else open_air)
        block = None
        if zone in ("road", "paint"):
            block = BLOCKS["asphalt"]
            if zone == "paint":
                block = BLOCKS["paint"]
            elif A and abs(d - interp(A, s)) < f.scale:
                block = BLOCKS["racing_line"] if BLOCKS["racing_line"] != "off" else BLOCKS["asphalt"]
            if near(s, [start] + timing, f.scale / 2):
                block = BLOCKS["paint"]
            for ov in overtake:   # 2026 overtake mode: a solid line across the track at the detection point
                if near(s, [ov["s"]], f.scale / 2):
                    block = ov.get("block", "yellow_concrete")
            for gs, gside in grid_marks:
                gb = grid_box(gs, gside, s, d)
                if gb:
                    block = gb
            for bs, bside in braking:
                if bside == side and near(s, [bs], 0.75) and zone == "paint":
                    block = "black_concrete"
        elif zone == "kerb":
            stripe = math.floor(s / 1.0) % 2  # 1 m stripes
            block = KERB_RED if stripe else KERB_WHITE
        elif zone == "runoff":
            block = SURFACES.get(extra, BLOCKS["asphalt"])
        elif zone == "sausage":
            block = BLOCKS["asphalt"]
        elif zone == "gap":
            block = "stone_bricks"  # the pavement strip between the last line and the barrier
        if block:
            cells[(x, y, z)] = block
            for k in range(1, fill + 1):
                cells[(x, y - k, z)] = "stone"
            for k in range(y + 1, top):
                cells[(x, k, z)] = "air"
            if zone == "sausage":
                cells[(x, y + 1, z)] = SAUSAGE
            if tun:
                cells[(x, top, z)] = "smooth_stone"
                if near(s, [v for v in range(0, tr.n, 6)], 0.3) and abs(d) < 1.0:
                    cells[(x, top, z)] = "sea_lantern"
        elif zone == "barrier":
            cells[(x, y, z)] = "stone"
            for k in range(1, fill + 1):
                cells[(x, y - k, z)] = "stone"
            stack = extra["stack"]
            for k, b in enumerate(stack):
                cells[(x, y + 1 + k, z)] = b
            fence = round(extra.get("fence", 0) / f.vscale)
            for k in range(fence):
                cells[(x, y + 1 + len(stack) + k, z)] = "iron_bars"
            if tun:  # the tunnel's walls rise from the barrier to its roof
                for k in range(y + 1 + len(stack), top + 1):
                    cells[(x, k, z)] = "smooth_stone"
        if (x, z) in lodestone_at and zone in ("road", "paint"):
            cells[(x, y - 1, z)] = BLOCKS["centre_marker"]

    for (x, z), (s, zone, edge, y) in pit_cells.items():
        if (x, z) in best and best[(x, z)][4] in ("road", "paint", "kerb"):
            continue
        if zone in ("pit", "pitpaint"):
            cells[(x, y, z)] = BLOCKS["paint"] if (edge or zone == "pitpaint") else BLOCKS["asphalt"]
            for k in range(1, fill + 1):
                cells[(x, y - k, z)] = "stone"
            cells[(x, y - 1, z)] = BLOCKS["pit_lane"]
            for k in range(y + 1, y + open_air):
                cells[(x, k, z)] = "air"  # the lane wins over a track barrier where it tapers in
        elif zone == "pitslab":
            cells[(x, y, z)] = BLOCKS["asphalt"]
            for k in range(1, fill + 1):
                cells[(x, y - k, z)] = "stone"
            cells[(x, y - 1, z)] = BLOCKS["pit_lane"]
            for k in range(y + 1, y + open_air):
                cells[(x, k, z)] = "air"
            cells[(x, y + 1, z)] = BLOCKS.get("pit_ramp", "polished_blackstone_slab")
        elif zone == "pitslabw":    # the same slab where the low-side cell is paint: white, so the line stays unbroken
            cells[(x, y, z)] = BLOCKS["paint"]
            for k in range(1, fill + 1):
                cells[(x, y - k, z)] = "stone"
            cells[(x, y - 1, z)] = BLOCKS["pit_lane"]
            for k in range(y + 1, y + open_air):
                cells[(x, k, z)] = "air"
            cells[(x, y + 1, z)] = BLOCKS.get("pit_ramp_paint", "smooth_quartz_slab")
        elif zone in ("pitwall", "pitwall_out", "pitwall_in") and pit:
            kind = tr.kinds.get(pit.get("wall", "pit_wall"))
            if zone == "pitwall_in":
                e = next(e for e in pit["edge_walls"] if in_range(s, e["from"], e["to"], tr.n))
                kind = tr.kinds.get(e.get("wall", "concrete"))
            cells[(x, y, z)] = "stone"
            for k in range(1, fill + 1):
                cells[(x, y - k, z)] = "stone"
            for k, b in enumerate(kind["stack"]):
                cells[(x, y + 1 + k, z)] = b
            for k in range(round(kind.get("fence", 0) / f.vscale)):
                cells[(x, y + 1 + len(kind["stack"]) + k, z)] = "iron_bars"
    return cells


def escape_road(tr: Track, e: dict, offer, step: float) -> None:
    """A straight escape road: from station `from` on the approach's heading for `length` m, from
    `left` to `right` metres across (+ right of the heading), its own height from the nearest station,
    leaving out what the scan shows as a building (surface over ground by more than 3 m); armco on its
    outer (right) edge. It is run-off: the road and kerbs win where they meet. With `"join": "right"`
    the island between the track's right edge and the escape road is run-off too (an open chicane)."""
    from generators.circuit.common import Raster
    f = tr.f
    G, S = Raster.load(f, "ground"), Raster.load(f, "surface")
    a = int(e["from"])
    h = tr.P[a] - tr.P[(a - 40) % tr.n]
    h /= abs(h)
    R = h * 1j                       # right of the heading (x east, z south)
    lo, hi = e.get("left", -5.0), e.get("right", 4.0)
    kind = tr.kinds.get(e.get("barrier", "armco"), tr.kinds["armco"])
    join = e.get("join") == "right"
    reach = e.get("join_reach", 30.0)
    k = a
    m = 0.0
    while m <= e["length"]:
        c = tr.P[a] + h * f.blocks(m)
        k = min(range(k - 5, k + 40), key=lambda i: abs(tr.P[i % tr.n] - c)) % tr.n
        lat = lo - reach if join else lo
        while lat <= hi + 0.5 + 1e-9:
            q = c + R * f.blocks(lat)
            x, z = math.floor(q.real), math.floor(q.imag)
            if lat < lo:   # the island: only right of the track's own right edge (kerb included)
                kq = min(range(k - 60, k + 60), key=lambda i: abs(tr.P[i % tr.n] - q)) % tr.n
                dq = ((q - tr.P[kq]) * tr.N[kq].conjugate()).real * f.scale
                kerb = at(tr.cfg.get("kerbs"), kq, tr.n, "right")
                if dq > -(tr.widths(kq)[1] + (kerb["width"] if kerb else 0.0)):
                    lat += step
                    continue
            if not (S.at(x, z) - G.at(x, z) > 3.0):
                d = ((q - tr.P[k]) * tr.N[k].conjugate()).real * f.scale
                if lat <= hi:
                    offer(q.real, q.imag, d, k, "runoff", "right", e.get("surface", "asphalt"))
                else:
                    offer(q.real, q.imag, d, k, "barrier", "right", kind)
            lat += step
        m += step


def osm_offsets(tr: Track, pit: dict) -> dict[int, float]:
    """Station -> metres from the centre line (positive on the pit's side) of the map's own pit lane,
    for the stations inside the config's `follow` ranges: the map's ways (by name) are walked every
    half metre and each point is put on its nearest station."""
    from generators.circuit.common import GEO
    from generators.circuit.rasterize import features, ring_xz
    o = pit.get("osm") or {}
    if not o:
        return {}
    f, sign = tr.f, (1 if pit.get("side", "right") == "left" else -1)
    rng = [(r[0], r[1]) for r in o.get("follow", [])]
    stations = [i for i in range(tr.n) if any(in_range(i, a, b, tr.n) for a, b in rng)]
    sums: dict[int, list[float]] = {}
    for ft in features(GEO / o["file"]):
        t = ft.get("tags", {})
        if ft["kind"] != "way" or t.get("name") not in o.get("names", []) or not ft.get("points"):
            continue
        pts = [complex(x, z) for x, z in ring_xz(f, ft["points"])]
        for a, b in zip(pts, pts[1:]):
            k = max(1, int(abs(b - a) / f.blocks(0.5)))
            for j in range(k + 1):
                q = a + (b - a) * j / k
                i = min(stations, key=lambda i: abs(tr.P[i] - q), default=None)
                if i is None or abs(tr.P[i] - q) * f.scale > 60:
                    continue
                d = ((q - tr.P[i]) * tr.N[i].conjugate()).real * sign * f.scale
                sums.setdefault(i, []).append(d)
    return {i: sum(v) / len(v) for i, v in sums.items()}


def osm_polyline(tr: Track, pit: dict, step_m: float = 0.25) -> list[complex]:
    """The map's pit-lane way(s), by name, in block coordinates and the lap's direction, resampled
    every `step_m` metres."""
    from generators.circuit.common import GEO
    from generators.circuit.rasterize import features, ring_xz
    o = pit.get("osm") or {}
    out: list[complex] = []
    for ft in features(GEO / o["file"]):
        t = ft.get("tags", {})
        if ft["kind"] != "way" or t.get("name") not in o.get("names", []) or not ft.get("points"):
            continue
        pts = [complex(x, z) for x, z in ring_xz(tr.f, ft["points"])]
        for a, b in zip(pts, pts[1:]):
            k = max(1, int(abs(b - a) / tr.f.blocks(step_m)))
            out.extend(a + (b - a) * j / k for j in range(k))
        out.append(pts[-1])
    return out


def direct_entry(tr: Track, pit: dict, C: list[complex], offs: list[float], base: list[float], a: int, span: int) -> None:
    """Where the config's `osm.direct` ranges [s0, s1] lie in the lane, put the lane's centre on the
    map's own way, swept by arc length from the way's point nearest the lane at s0 to the one nearest
    it at s1 (blended in over `direct_blend` metres at each end), instead of by track station. A lane
    that leaves the track where the track bends (Noghès) otherwise loops back on itself as a dead-end
    stub, because the stations it is swept from run round the bend. `offs` is set to the real distance
    off the track, at least the lane's half width and 3 m over the track's edge."""
    o = pit.get("osm") or {}
    ranges = o.get("direct", [])
    if not ranges:
        return
    poly = osm_polyline(tr, pit)
    if len(poly) < 2:
        return
    f, sign = tr.f, (1 if pit.get("side", "right") == "left" else -1)
    pw = pit["width"] / 2
    ramp = float(o.get("direct_blend", 8))

    def nearest(q: complex) -> int:
        return min(range(len(poly)), key=lambda i: abs(poly[i] - q))
    advance = float(o.get("direct_advance_m", 12.0)) / f.scale   # blocks along the way from its point nearest the lane
    for s0, s1 in ranges:
        u0, u1 = int((s0 - a) % tr.n), int((s1 - a) % tr.n)
        if not (0 <= u0 < u1 <= span):
            continue
        i1 = nearest(C[u1])
        # the lane's old end, heading on; a bend to the way, which it then follows to s1 (swept by arc length
        # at one speed, so the stations along it keep an even spacing and the joins stay smooth)
        P0, t0 = C[u0], C[u0] - C[max(0, u0 - 3)]
        t0 = t0 / abs(t0) if abs(t0) else 1
        ij = nearest(P0)
        step_i = f.blocks(0.25)
        while ij < i1 - 2 and abs(poly[ij] - P0) < advance and ij < len(poly) - 4:
            ij += 1
        if i1 <= ij + 2:
            continue
        J = poly[ij]
        tj = poly[min(len(poly) - 1, ij + 3)] - poly[max(0, ij - 3)]
        tj = tj / abs(tj)
        k = abs(J - P0) / 3
        B = lambda t: ((1 - t) ** 3 * P0 + 3 * (1 - t) ** 2 * t * (P0 + t0 * k)
                       + 3 * (1 - t) * t * t * (J - tj * k) + t ** 3 * J)
        bez = [B(n / 40) for n in range(41)]
        path = bez + poly[ij + 1:i1 + 1]
        cum = [0.0]
        for p1, p2 in zip(path, path[1:]):
            cum.append(cum[-1] + abs(p2 - p1))
        for u in range(u0, u1 + 1):
            want = cum[-1] * (u - u0) / (u1 - u0)
            n = min(len(path) - 2, max(0, bisect.bisect_right(cum, want) - 1))
            seg = cum[n + 1] - cum[n]
            q = path[n] + (path[n + 1] - path[n]) * ((want - cum[n]) / seg if seg else 0)
            C[u] = q
            s = (a + u) % tr.n
            lat = ((C[u] - tr.P[s]) * tr.N[s].conjugate()).real * sign * f.scale
            offs[u] = max(lat, base[u] + pw + 3.0)
        lo, hi = max(0, u0 - 3), min(span, u1 + 6)
        for _ in range(2):   # round off the joins a little more
            C[lo + 1:hi] = [(C[i - 1] + 2 * C[i] + C[i + 1]) / 4 for i in range(lo + 1, hi)]


def pit_lane(tr: Track, best: dict) -> dict:
    """The pit lane's cells: (x, z) -> (s, zone, edge, y). The lane's centre is `offset` metres
    outside the track's edge, tapering into it at both ends, or the map's own pit lane where the config
    says to follow it (`osm.follow`), blended in over `blend` metres. The lane is swept along its own
    centre line (not the track's), so it stays whole however far it strays from the track. Its height
    is the track's where it joins it and the scan's ground under it where it is clear. The wall stands
    right beside the lane on the track side once it is clear; a fence on the other side except where
    `outer_wall_off` opens it to the garages; `lanes` marks a fast lane by the wall with a dashed
    divider; `lines` paints lines across the lane at stations. The centre line is saved as pit.json."""
    f = tr.f
    pit = tr.cfg["pit"]
    Y = tr.t["y_m"]
    a, b = pit["from"], pit["to"]
    span = int((b - a) % tr.n)
    sign = 1 if pit.get("side", "right") == "left" else -1
    taper = pit.get("taper", 60)
    pw = pit["width"] / 2
    osm = osm_offsets(tr, pit)
    blend = (pit.get("osm") or {}).get("blend", 25)
    G = Raster.load(f, "ground")
    base, offs = [], []
    for u in range(span + 1):
        s = (a + u) % tr.n
        l, r = tr.widths(s)
        half = l if sign > 0 else r
        ramp = min(1.0, u / taper, (span - u) / taper)
        ramp = ramp * ramp * (3 - 2 * ramp)
        base.append(half)
        offs.append(half + ramp * pit["offset"])
    # follow the map: its offset where known, blended in from the parallel lane at each end
    have = [u for u in range(span + 1) if (a + u) % tr.n in osm]
    if have:
        target = list(offs)
        for u in range(span + 1):
            near = min(have, key=lambda h: abs(h - u))
            gap = abs(near - u)
            if gap < blend:
                w = 1 - gap / blend
                w = w * w * (3 - 2 * w)
                target[u] = offs[u] * (1 - w) + max(osm[(a + near) % tr.n], base[u] + pw) * w
        offs = smooth(target, 6, closed=False)
    # keep the lane clear of the track edge where `min_clear` says (a wall must fit between them)
    for mc in pit.get("min_clear", []):
        for u in range(span + 1):
            if in_range((a + u) % tr.n, mc["from"], mc["to"], tr.n):
                offs[u] = max(offs[u], base[u] + pw + mc["m"])
        offs = smooth(offs, 4, closed=False)
    # the lane's own centre line and heights
    C = [tr.P[(a + u) % tr.n] + tr.N[(a + u) % tr.n] * f.blocks(sign * offs[u]) for u in range(span + 1)]
    direct_entry(tr, pit, C, offs, base, a, span)
    ys = []
    for u in range(span + 1):
        s = (a + u) % tr.n
        clear = offs[u] - pw - base[u]
        w = max(0.0, min(1.0, (clear - 1.0) / 6.0))
        g = G.at(math.floor(C[u].real), math.floor(C[u].imag))
        ys.append(Y[s] if (w == 0 or math.isnan(g)) else (1 - w) * Y[s] + w * g)
    ys = smooth(ys, 8, closed=False)
    for u in range(span + 1):
        for lo, hi, cap in tr.level_caps:
            if in_range((a + u) % tr.n, lo, hi, tr.n):
                ys[u] = min(ys[u], cap)
    for lv in pit.get("level", []):    # the lane's own flat stretch: its heights hover on a rounding edge
        us = [u for u in range(span + 1) if in_range((a + u) % tr.n, lv["from"], lv["to"], tr.n)]
        if us:
            cap = min(ys[u] for u in us)
            for u in us:
                ys[u] = min(ys[u], cap)
    (out_dir(tr.slug) / "pit.json").write_text(json.dumps({
        "from": a, "to": b, "s": [(a + u) % tr.n for u in range(span + 1)], "offset_m": [round(v, 2) for v in offs],
        "centre": [[round(c.real, 2), round(c.imag, 2)] for c in C], "y_m": [round(v, 2) for v in ys],
        "half_width_m": pw, "side": pit.get("side", "right")}))
    lanes = pit.get("lanes") or {}
    fast = lanes.get("fast_m")
    open_out = pit.get("outer_wall_off", [])
    across = [ln["s"] if isinstance(ln, dict) else ln for ln in pit.get("lines", [])]
    bx = pit.get("boxes")   # a painted box in the inner lane in front of each garage

    def in_box(s, d):
        if not bx or not fast or not in_range(s, bx["from"], bx["to"], tr.n):
            return False
        bay = ((s - bx["from"]) % tr.n) / ((bx["to"] - bx["from"]) % tr.n / bx["count"])
        if math.floor(bay) in bx.get("skip", []):
            return False
        along = (bay - math.floor(bay) - 0.5) * ((bx["to"] - bx["from"]) % tr.n / bx["count"])
        across_c = (divider_d(s) - pw) / 2 if mirrored(s) else (divider_d(s) + pw) / 2   # the working lane's middle
        hw, hl = bx.get("w", 3.0) / 2, bx.get("l", 7.0) / 2
        dd = abs(d - across_c)
        if dd > hw or abs(along) > hl:
            return False
        return dd > hw - f.scale or abs(along) > hl - f.scale
    mir = pit.get("mirror")   # the garages stand between the track and the lane (FIA pit lane drawing):
    # the working lane with the boxes is the garage half, the fast lane and the pit wall the harbour half

    def mirrored(s):
        return bool(mir) and in_range(s, mir["from"], mir["to"], tr.n)

    def divider_d(s):
        """Where the fast/working lane divider runs across the lane: on the track half outside the mirrored
        run, on the harbour half inside it, crossing over `ramp` metres either side of each end."""
        if not fast:
            return 0.0
        w = 0.0
        if mir:
            r = mir.get("ramp", 10.0)

            def step(x):
                x = max(0.0, min(1.0, x))
                return x * x * (3 - 2 * x)
            d1 = (s - mir["from"] + tr.n / 2) % tr.n - tr.n / 2
            d2 = (mir["to"] - s + tr.n / 2) % tr.n - tr.n / 2
            w = step((d1 + r) / (2 * r)) * step((d2 + r) / (2 * r))
        return (-pw + fast) * (1 - w) + (pw - fast) * w
    edge_walls = pit.get("edge_walls", [])   # a low wall in the lane's own track-side edge column
    out: dict = {}
    step = 0.25 if f.scale <= 0.5 else 0.5
    u = 0.0
    while u <= span:
        i = min(span - 1, int(u))
        t = u - i
        c = C[i] * (1 - t) + C[i + 1] * t
        dirn = C[min(span, i + 2)] - C[max(0, i - 1)]
        dirn = dirn / abs(dirn) if abs(dirn) else 1
        nl = dirn * -1j if sign > 0 else dirn * 1j     # the lane's own normal, away from the track
        s = (a + u) % tr.n
        y = f.y(ys[i] * (1 - t) + ys[i + 1] * t)
        clear = offs[i] - pw - base[i]
        on_line = any(abs((s - L + tr.n / 2) % tr.n - tr.n / 2) <= f.scale / 2 for L in across)
        dashed = fast and (int(u) % 2 == 0)
        d = -pw - 1.0
        while d <= pw + 1.0:
            q = c + nl * f.blocks(d)
            key = (math.floor(q.real), math.floor(q.imag))
            if -pw <= d <= pw:
                zone = "pit"
                if d < -pw + 2 * f.scale and any(in_range(s, e["from"], e["to"], tr.n) for e in edge_walls):
                    out[key] = (s, "pitwall_in", False, y)
                    d += step
                    continue
                if on_line or (dashed and (clear > 1.0 or mirrored(s)) and abs(d - divider_d(s)) < f.scale / 2) or in_box(s, d):
                    zone = "pitpaint"
                cand = (s, zone, abs(d) > pw - f.scale, y)
                if key not in out or out[key][1] in ("pitwall", "pitwall_out") or (on_line and zone == "pitpaint" and out[key][1] == "pit"):
                    out[key] = cand
            elif d < -pw and clear > 1.0 and d >= -pw - f.scale and not mirrored(s):
                out.setdefault(key, (s, "pitwall", False, y))
            elif d > pw and d <= pw + f.scale and (mirrored(s) or (clear > 1.0 and not any(in_range(s, r["from"], r["to"], tr.n) for r in open_out))):
                out.setdefault(key, (s, "pitwall_out", False, y))
            d += step
        u += step
    # a one-block step across the lane is crossed on a row of slabs: the lane's cells on the low side that
    # touch the high side, corners too (where the lane's blocks differ by one, whichever way the lane runs)
    for rp in pit.get("ramp_slabs", []):
        for (x, z), (s, zone, edge, y) in list(out.items()):
            if zone not in ("pit", "pitpaint") or not in_range(s, rp["from"], rp["to"], tr.n):
                continue
            painted = edge or zone == "pitpaint"
            if any(out.get((x + dx, z + dz), (0, 0, 0, None))[3] == y + 1 and out[(x + dx, z + dz)][1] in ("pit", "pitpaint")
                   for dx in (-1, 0, 1) for dz in (-1, 0, 1)):
                out[(x, z)] = (s, "pitslabw" if painted else "pitslab", edge, y)
    return out


def save_mask(tr: Track, cells: dict) -> dict:
    """The columns the strip owns, "x,z" -> [lowest y, highest y, 1 if under a tunnel roof], saved
    for the other passes: they keep out of these columns (over a tunnel, out of them up to its roof)."""
    mask: dict[str, list[int]] = {}
    for (x, y, z) in cells:
        m = mask.setdefault(f"{x},{z}", [y, y, int((x, z) in tr.tunnel_cols)])
        m[0], m[1] = min(m[0], y), max(m[1], y)
    (out_dir(tr.slug) / "strip_mask.json").write_text(json.dumps(mask))
    return mask


def load_mask(slug: str) -> dict[tuple[int, int], tuple[int, int, int]]:
    p = out_dir(slug) / "strip_mask.json"
    if not p.exists():
        return {}
    return {tuple(map(int, k.split(","))): tuple(v) for k, v in json.loads(p.read_text()).items()}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("slug")
    ap.add_argument("what", choices=["heights", "racing", "plan", "write", "mask"])
    ap.add_argument("--server-stopped", action="store_true")
    ap.add_argument("--say", help="the request in the person's words, for the build list")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--box", type=int, nargs=4, metavar=("X1", "Z1", "X2", "Z2"),
                    help="with write: only the strip's cells inside this box (a small repair leaves the tunnel "
                         "dressing and the ads elsewhere alone)")
    a = ap.parse_args()
    tr = Track(a.slug)
    if a.what == "heights":
        h = heights(tr)
        ok = h["max_grade"] < 0.20
        say(f"{'PASS' if ok else 'FAIL'} heights: climb {h['climb_m']} m ({h['low_m']}..{h['high_m']} m), max grade "
            f"{100 * h['max_grade']:.1f}%, 95% within {h['p95_off_scan_m']} m of the scan, {h['tunnel_m']} m graded", a.slug, h, "heights")
    elif a.what == "racing":
        r = racing(tr)
        say(f"racing line: furthest {r['max_offset_m']} m from centre, tightest radius {r['min_radius_m']} m", a.slug, r, "racing")
    elif a.what in ("plan", "mask"):
        cells = plan(tr)
        from collections import Counter
        c = Counter(cells.values())
        mask = save_mask(tr, cells)
        say(f"strip: {len(cells):,} cells over {len(mask):,} columns", a.slug, dict(c.most_common()), "strip_plan")
    else:
        cells = plan(tr)
        save_mask(tr, cells)

        def cells_for(box):
            x1, z1, x2, z2 = box
            if a.box:
                x1, z1, x2, z2 = max(x1, a.box[0]), max(z1, a.box[1]), min(x2, a.box[2]), min(z2, a.box[3])
            return {k: v for k, v in cells.items() if x1 <= k[0] <= x2 and z1 <= k[2] <= z2}
        fig = write_pass(a.slug, f"{a.slug}-track-strip",
                         a.say or f"{a.slug}: the track strip", "adamsapple", cells_for, tr.f.box,
                         skills=["adamsapple-build", "adamsapple-convert"],
                         sources=["OpenStreetMap", "MultiViewer", "IGN LiDAR HD", "IGN aerial photos"],
                         server_stopped=a.server_stopped, dry_run=a.dry_run)
        say(f"strip written: {fig['cells']:,} cells, {fig['chunks']} chunks in {fig['seconds']}s", a.slug, fig, "strip_write")


if __name__ == "__main__":
    main()
