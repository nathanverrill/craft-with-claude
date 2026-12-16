"""Splice corrected stretches into a circuit's lap centre line.

A circuit's track plan builds from one closed centre line (world x, z points in race order).
Where that line is known to be wrong for a stretch (the map follows a public road where the
race runs elsewhere), a corrected stretch is kept in the circuit's build folder,
app/builds/<slug>/reroute.json (gitignored: it may be derived from licensed data):

    {"stretches": [{"points": [[x, z], ...], "from_s": 1700.0, "to_s": 2000.0, ...}]}

`splice(pts, slug)` replaces, for each stretch, the run of lap points between the points
nearest its two ends with the stretch's own points (the lap is first given a point
every metre along its own segments, so the ends land where they belong). The lap's start and direction stay as
they were. With no reroute.json the line comes back unchanged.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

APP = Path(__file__).resolve().parents[1]


def path_for(slug: str, app: Path = APP) -> Path:
    return app / "builds" / slug / "reroute.json"


def load(slug: str, app: Path = APP) -> list[dict]:
    p = path_for(slug, app)
    if not p.exists():
        return []
    return json.loads(p.read_text()).get("stretches", [])


def _nearest(pts, q, lo=0):
    best, bd = lo, math.inf
    for i in range(lo, len(pts)):
        d = (pts[i][0] - q[0]) ** 2 + (pts[i][1] - q[1]) ** 2
        if d < bd:
            best, bd = i, d
    return best, math.sqrt(bd)


def splice_one(pts: list, stretch: list, tol: float = 6.0) -> list:
    """pts with the run between the points nearest stretch[0] and stretch[-1] replaced."""
    if len(stretch) < 2:
        return list(pts)
    ia, da = _nearest(pts, stretch[0])
    ib, db = _nearest(pts, stretch[-1])
    if da > tol or db > tol:
        raise ValueError(f"stretch ends are {da:.1f} and {db:.1f} m off the lap (limit {tol})")
    if ib <= ia:
        raise ValueError("a stretch that crosses the lap's start is not supported")
    return list(pts[:ia]) + [tuple(p) for p in stretch] + list(pts[ib + 1:])


def densify(pts: list, step: float = 1.0) -> list:
    """The same polyline with points added along each segment, at most `step` apart (shape unchanged)."""
    out = []
    for (x1, z1), (x2, z2) in zip(pts, pts[1:]):
        k = max(1, math.ceil(math.hypot(x2 - x1, z2 - z1) / step))
        out += [(x1 + (x2 - x1) * t / k, z1 + (z2 - z1) * t / k) for t in range(k)]
    return out + [tuple(pts[-1])] if pts else out


def splice(pts: list, slug: str, app: Path = APP) -> list:
    stretches = load(slug, app)
    if not stretches:
        return list(pts)
    out = densify([tuple(p) for p in pts])
    for st in stretches:
        out = splice_one(out, st["points"])
    return out
