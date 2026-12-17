"""A guide trace map-matched onto OpenStreetMap's drivable roads, in a circuit's own frame.

Points are complex numbers in metres (block coordinates times the frame's scale), so every
threshold here is in metres whatever the scale. A Viterbi walk over the nearby road segments
keeps the lap on real roads: near the guide, heading the guide's way, moving on by about the
guide's step, and paying to jump between roads that do not meet.
"""
from __future__ import annotations

import cmath
import json
import math
from collections import defaultdict
from pathlib import Path

from generators.circuit.common import Frame

DRIVABLE = {"raceway", "motorway", "trunk", "primary", "secondary", "tertiary", "unclassified", "residential",
            "service", "living_street", "motorway_link", "trunk_link", "primary_link", "secondary_link",
            "tertiary_link", "road", "pedestrian", "busway"}
MATCH_RADIUS = 30.0   # metres a road may be from the guide and still carry the lap
GUIDE_STEP = 4.0      # metres between guide points


def road_segments(frame: Frame, osm_path: Path) -> list[tuple[int, complex, complex, dict]]:
    """Every drivable road segment: (way id, start, end, tags), in metres."""
    data = json.loads(Path(osm_path).read_text())
    out = []
    for f in data["features"]:
        t = f.get("tags", {})
        if f.get("kind") != "way" or t.get("highway") not in DRIVABLE or t.get("area") == "yes":
            continue
        pts = [complex(*frame.xz(lat, lon)) * frame.scale for lat, lon in f["points"]]
        for a, b in zip(pts, pts[1:]):
            if abs(b - a) > 1e-6:
                out.append((f["id"], a, b, t))
    return out


def project(p: complex, a: complex, b: complex) -> tuple[complex, float]:
    d = b - a
    u = max(0.0, min(1.0, ((p - a) * d.conjugate()).real / abs(d) ** 2))
    q = a + d * u
    return q, abs(p - q)


class SegIndex:
    def __init__(self, segs, cell: float = 32.0):
        self.segs, self.cell, self.g = segs, cell, defaultdict(list)
        for k, (_, a, b, _) in enumerate(segs):
            for gx in range(int(min(a.real, b.real) // cell), int(max(a.real, b.real) // cell) + 1):
                for gz in range(int(min(a.imag, b.imag) // cell), int(max(a.imag, b.imag) // cell) + 1):
                    self.g[(gx, gz)].append(k)

    def near(self, p: complex, r: float) -> list[int]:
        c, ks = self.cell, set()
        for gx in range(int((p.real - r) // c), int((p.real + r) // c) + 1):
            for gz in range(int((p.imag - r) // c), int((p.imag + r) // c) + 1):
                ks.update(self.g.get((gx, gz), ()))
        return list(ks)


def resample(poly: list[complex], step: float) -> list[complex]:
    """A closed polyline every `step` metres, starting at its first point."""
    p = poly + [poly[0]]
    seg = [abs(p[i + 1] - p[i]) for i in range(len(p) - 1)]
    total = sum(seg)
    n = max(3, round(total / step))
    out, i, acc = [], 0, 0.0
    for k in range(n):
        t = total * k / n
        while i < len(seg) - 1 and acc + seg[i] < t:
            acc += seg[i]
            i += 1
        u = (t - acc) / seg[i] if seg[i] else 0
        out.append(p[i] + (p[i + 1] - p[i]) * u)
    return out


def match(gd: list[complex], segs) -> list[complex | None]:
    """For each guide point, its place on the road the lap most likely takes there (None where no
    road is near)."""
    idx = SegIndex(segs)
    n = len(gd)
    cands: list[list[tuple[int, complex, float]]] = []
    for i, p in enumerate(gd):
        d = gd[(i + 1) % n] - gd[i - 1]
        row = []
        for k in idx.near(p, MATCH_RADIUS):
            _, a, b, t = segs[k]
            q, dist = project(p, a, b)
            if dist > MATCH_RADIUS:
                continue
            turn = abs(math.degrees(cmath.phase((b - a) / d))) if d else 0
            turn = min(turn, 180 - turn)  # a two-way road may be drawn either way
            if turn > 50:
                continue
            cost = (dist / 6.0) ** 2 + (turn / 25.0) ** 2 - (1.5 if t.get("highway") == "raceway" else 0)
            row.append((k, q, cost))
        row.sort(key=lambda r: r[2])
        cands.append(row[:8])
    best: list = []
    prev_i = None
    for i, row in enumerate(cands):
        cur = {}
        for j, (k, q, c) in enumerate(row):
            if prev_i is None:
                cur[j] = (c, None)
                continue
            step = abs(gd[i] - gd[prev_i])
            options = []
            for pj, (pc, _) in best[-1][1].items():
                pk, pq, _ = cands[prev_i][pj]
                moved = abs(q - pq)
                jump = (moved - step) ** 2 / 16.0
                if segs[pk][0] != segs[k][0] and moved > step * 2 + 10:
                    jump += 25
                options.append((pc + c + jump, pj))
            cur[j] = min(options) if options else (c, None)
        if cur:
            best.append((i, cur))
            prev_i = i
    out: list[complex | None] = [None] * n
    if not best:
        return out
    j = min(best[-1][1], key=lambda j: best[-1][1][j][0])
    for i, cur in reversed(best):
        out[i] = cands[i][j][1]
        j = cur[j][1]
        if j is None:
            break
    return out


def skeleton(guide: list[complex], segs) -> dict:
    """The guide matched onto the roads, lightly smoothed, every metre, in race order."""
    length = sum(abs(guide[i] - guide[i - 1]) for i in range(len(guide)))
    gd = resample(guide, max(length / 2000, GUIDE_STEP))
    m = match(gd, segs)
    pts = [q if q is not None else p for q, p in zip(m, gd)]
    sm = [(pts[i - 1] + 2 * pts[i] + pts[(i + 1) % len(pts)]) / 4 for i in range(len(pts))]
    return {"line": resample(sm, 1.0), "matched": sum(q is not None for q in m) / len(m)}
