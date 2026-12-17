"""F1's coordinates onto a circuit's frame: one similarity (scale, rotation, shift; F1's y is flipped),
fitted from F1's own lap trace (MultiViewer) to OpenStreetMap's drivable roads by iterative closest
points. No positions from OpenF1 are used, so any OpenF1 lap stays an independent check.

    PYTHONPATH=app python3 app/generators/circuit/f1fit.py <slug> --multiviewer <file> --osm <file>

Writes `f1` into the circuit's frame.json: block = a * complex(x, -y) + b (a, b complex, in blocks),
with the residuals in metres. F1's z (height) becomes metres as z * |a| * scale, on F1's own datum:
compare heights after removing a median offset.
"""
from __future__ import annotations

import argparse
import cmath
import json
import math
import statistics as st
import sys
from collections import defaultdict
from pathlib import Path

APP = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(APP), str(APP / "generators")]
from generators.circuit.common import Frame, circuit_dir, say  # noqa: E402
from generators.circuit.matching import match, road_segments  # noqa: E402

UNITS_PER_M = 10.0      # F1's units are about a decimetre: the starting scale


def similarity(src: list[complex], dst: list[complex]) -> tuple[complex, complex]:
    """Least squares dst ~ a * src + b."""
    ms, md = sum(src) / len(src), sum(dst) / len(dst)
    num = sum((d - md) * (s - ms).conjugate() for s, d in zip(src, dst))
    den = sum(abs(s - ms) ** 2 for s in src) or 1.0
    a = num / den
    return a, md - a * ms


class Nearest:
    """Nearest point on a set of segments (metres), by grid."""

    def __init__(self, segs, cell: float = 25.0):
        self.cell, self.g, self.segs = cell, defaultdict(list), segs
        for k, (a, b) in enumerate(segs):
            for gx in range(int(min(a.real, b.real) // cell), int(max(a.real, b.real) // cell) + 1):
                for gz in range(int(min(a.imag, b.imag) // cell), int(max(a.imag, b.imag) // cell) + 1):
                    self.g[(gx, gz)].append(k)

    def __call__(self, p: complex, r: float):
        c, best = self.cell, None
        for gx in range(int((p.real - r) // c), int((p.real + r) // c) + 1):
            for gz in range(int((p.imag - r) // c), int((p.imag + r) // c) + 1):
                for k in self.g.get((gx, gz), ()):
                    a, b = self.segs[k]
                    d = b - a
                    u = max(0.0, min(1.0, ((p - a) * d.conjugate()).real / (abs(d) ** 2 or 1e-9)))
                    q = a + d * u
                    if best is None or abs(p - q) < abs(p - best):
                        best = q
        return best if best is not None and abs(p - best) <= r else None


def icp(trace: list[complex], near: Nearest, a: complex, b: complex, radii=(80, 50, 30, 20, 15, 12, 10), rounds=8):
    for r in radii:
        for _ in range(rounds):
            pairs = [(p, near(a * p + b, r)) for p in trace]
            pairs = [(p, q) for p, q in pairs if q is not None]
            if len(pairs) < len(trace) * 0.3:
                return a, b, math.inf
            res = sorted(abs(a * p + b - q) for p, q in pairs)
            cut = res[int(0.8 * (len(res) - 1))]
            keep = [(p, q) for p, q in pairs if abs(a * p + b - q) <= cut]
            a, b = similarity([p for p, _ in keep], [q for _, q in keep])
    # the score counts every point: one with no road within 30 m scores 30
    res = [abs(a * p + b - q) if q is not None else 30.0 for p, q in ((p, near(a * p + b, 30)) for p in trace)]
    return a, b, sum(res) / len(res)


def score(trace, near, a: complex, b: complex, r: float = 30.0) -> float:
    """Mean distance from each placed point to its nearest road, a point with none within r counting r."""
    total = 0.0
    for p in trace:
        q = near(a * p + b, r)
        total += abs(a * p + b - q) if q is not None else r
    return total / len(trace)


def polish(trace, near, a: complex, b: complex) -> tuple[complex, complex]:
    """Pattern search on rotation and scale (about the trace's centre) and shift, minimising `score`:
    iterative closest points can settle in a local minimum among a city's parallel streets."""
    c = sum(trace) / len(trace)
    rot, lsc, t = 0.0, 0.0, a * c + b   # a' = a * e^(i rot) * e^lsc, placed centre t

    def place(rot, lsc, t):
        a2 = a * cmath.exp(complex(lsc, rot))
        return a2, t - a2 * c

    cur = score(trace, near, *place(rot, lsc, t))
    steps = [math.radians(1.0), 0.01, 5.0]
    while steps[2] > 0.05:
        moved = False
        for dim in range(4):
            for sign in (1, -1):
                r2, l2, t2 = rot, lsc, t
                if dim == 0:
                    r2 += sign * steps[0]
                elif dim == 1:
                    l2 += sign * steps[1]
                elif dim == 2:
                    t2 += sign * steps[2]
                else:
                    t2 += sign * steps[2] * 1j
                v = score(trace, near, *place(r2, l2, t2))
                if v < cur - 1e-6:
                    cur, rot, lsc, t, moved = v, r2, l2, t2, True
        if not moved:
            steps = [x / 2 for x in steps]
    return place(rot, lsc, t)


def fit(frame: Frame, mv: dict, osm_path: Path) -> dict:
    """The registration, in metres internally, stored in blocks."""
    full = road_segments(frame, osm_path)
    segs = [(a, b) for _, a, b, _ in full]
    near = Nearest(segs)
    trace = [complex(x, -y) for x, y in zip(mv["x"], mv["y"])]
    # start: the trace's centre on the area's centre (the area is the lap plus a margin all round)
    x1, z1, x2, z2 = frame.box
    centre = complex((x1 + x2 + 1) / 2, (z1 + z2 + 1) / 2) * frame.scale
    mt = sum(trace) / len(trace)
    best = None
    coarse = trace[::4]
    for deg in range(0, 360, 5):
        a = cmath.rect(1 / UNITS_PER_M, math.radians(deg))
        b = centre - a * mt
        a2, b2, med = icp(coarse, near, a, b, radii=(150, 80, 40), rounds=4)
        if best is None or med < best[2]:
            best = (a2, b2, med)
    a, b, _ = icp(trace, near, best[0], best[1])
    a, b = polish(trace, near, a, b)
    m = match([a * p + b for p in trace], full)
    res = sorted(abs(a * p + b - q) for p, q in zip(trace, m) if q is not None)
    s = frame.scale
    return {"a": [a.real / s, a.imag / s], "b": [b.real / s, b.imag / s], "flip_y": True,
            "units_per_metre": round(1 / abs(a), 3), "rotation_deg": round(math.degrees(cmath.phase(a)), 3),
            "residual_m": {"median": round(st.median(res), 2), "p95": round(res[int(0.95 * (len(res) - 1))], 2),
                           "points": len(res), "of": len(trace)},
            "fitted_from": f"MultiViewer lap trace ({mv.get('year')} {mv.get('candidateLap', {}).get('session', '')}) "
                           "to OpenStreetMap drivable roads: iterative closest points, then a pattern search on the mean distance to the roads",
            "source": "F1 live-timing data via api.multiviewer.app; © OpenStreetMap contributors (ODbL)"}


def to_blocks(reg: dict, x: float, y: float) -> complex:
    p = complex(x, -y if reg.get("flip_y", True) else y)
    return complex(*reg["a"]) * p + complex(*reg["b"])


def height_m(reg: dict, frame: Frame, z: float) -> float:
    """F1's z in metres on F1's own datum (compare after removing a median offset)."""
    return z * abs(complex(*reg["a"])) * frame.scale


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("slug")
    ap.add_argument("--multiviewer", required=True)
    ap.add_argument("--osm", required=True)
    a = ap.parse_args()
    f = Frame.load(a.slug)
    reg = fit(f, json.loads(Path(a.multiviewer).read_text()), Path(a.osm))
    path = circuit_dir(a.slug) / "frame.json"
    d = json.loads(path.read_text())
    d["f1"] = reg
    path.write_text(json.dumps(d, indent=1) + "\n")
    r = reg["residual_m"]
    say(f"F1 registration: {reg['units_per_metre']} units a metre, rotation {reg['rotation_deg']} deg; trace to roads "
        f"median {r['median']} m, p95 {r['p95']} m ({r['points']} of {r['of']} points within 30 m)")


if __name__ == "__main__":
    main()
