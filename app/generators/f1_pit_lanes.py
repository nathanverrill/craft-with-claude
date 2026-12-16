"""F1's pit lane path for each circuit, and how far our built pit lane sits from it.

openf1.py pit-passes caches a few cars' positions through the pit lane (around each out-lap's
start). The part of a pass more than OFF_M from our race centre line is the pit lane; the
median of the cars, by arc length between where they leave and rejoin, is F1's pit lane path.
Each circuit's track plan lists its pit lane centre (pit_pts); the distance from F1's path to
it says how well the pit lane is placed, and where the cars leave and rejoin the lap says
where the pit entry and exit are.

Run from the repo root: PYTHONPATH=app python3 app/generators/f1_pit_lanes.py [slug ...]
Writes app/out/openf1/reference/<slug>.pit.json (+ .pit.csv) and prints one line per circuit.
Position data: OpenF1 (openf1.org), CC BY-NC-SA 4.0.
"""
from __future__ import annotations

import json
import pickle
import statistics
import sys
from pathlib import Path

APP = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(APP), str(APP / "generators")]

from bridge.f1frame import F1Frame  # noqa: E402
from f1_timing_lines import built_line  # noqa: E402
from openf1_align import CIRCUITS, OUT as F1OUT, Grid, resample  # noqa: E402

REF = F1OUT / "reference"
OFF_M = 8.0
MIN_RUN = 40
EXTRA = {"monaco": [9979], "bahrain": [10014], "jeddah": [10022]}   # 2025 races: no 2026 data there


def passes(slug, ff):
    sessions = json.loads((APP / "out" / "sources" / "circuit_keys.json").read_text()).get(slug, {}).get("sessions", [])
    sessions = list(sessions) + EXTRA.get(slug, [])
    out = []
    for s in sessions:
        for fp in sorted(F1OUT.glob(f"pit_location_*session_key-{s}.json")):
            rows = json.loads(fp.read_text())
            if len(rows) > 20:
                out.append([complex(*ff.to_world(r["x"], r["y"])[::2]) for r in rows])
    return out


def off_line(path, g, line):
    """The longest run of the pass that stays more than OFF_M from our line, and where it leaves/rejoins."""
    far = [g.nearest(p)[0] > OFF_M for p in path]
    best, i = None, 0
    while i < len(path):
        if far[i]:
            j = i
            while j + 1 < len(path) and far[j + 1]:
                j += 1
            if best is None or j - i > best[1] - best[0]:
                best = (i, j)
            i = j + 1
        else:
            i += 1
    if not best:
        return None
    seg = path[best[0]:best[1] + 1]
    if sum(abs(seg[k + 1] - seg[k]) for k in range(len(seg) - 1)) < MIN_RUN:
        return None
    leave = g.nearest(path[max(0, best[0] - 1)])[1]
    rejoin = g.nearest(path[min(len(path) - 1, best[1] + 1)])[1]
    return seg, leave, rejoin


def our_pit(slug):
    plan = APP / "builds" / slug / "track" / "plan.pickle"
    if not plan.exists():
        return None
    sys.path.insert(0, str(plan.parent))
    for mod in ("plan", "line"):
        sys.modules.pop(mod, None)
    try:
        p = pickle.loads(plan.read_bytes())
        pts = getattr(p, "pit_pts", None)
        if not pts:
            return None
        return [complex(*q[1]) if isinstance(q[1], (tuple, list)) else complex(q[0], q[1]) for q in pts]
    except Exception:
        return None
    finally:
        sys.path.remove(str(plan.parent))


def main(slugs):
    lines = []
    for slug in slugs:
        f = json.loads((CIRCUITS / slug / "frame.json").read_text())
        if "f1_frame" not in f:
            continue
        ff = F1Frame.from_dict(f["f1_frame"])
        line = built_line(slug)
        g = Grid(line)
        segs = [r for r in (off_line(p, g, line) for p in passes(slug, ff)) if r]
        if len(segs) < 2:
            lines.append(f"{slug:14s} not enough pit passes ({len(segs)})")
            continue
        n = int(statistics.median(sum(abs(s[k + 1] - s[k]) for k in range(len(s) - 1)) for s, _, _ in segs))
        rs = [resample(s, n, closed=False) for s, _, _ in segs]
        path = [complex(statistics.median(r[k].real for r in rs), statistics.median(r[k].imag for r in rs))
                for k in range(n)]
        spread = statistics.median(max(abs(r[k] - path[k]) for r in rs) for k in range(n))
        leave = int(statistics.median(l for _, l, _ in segs))
        rejoin = int(statistics.median(r for _, _, r in segs))
        rec = {"length_m": n, "cars": len(segs), "spread_m": round(spread, 1),
               "leaves_lap_at_our_m": leave, "rejoins_lap_at_our_m": rejoin,
               "path_xz": [[round(p.real, 1), round(p.imag, 1)] for p in path]}
        ours = our_pit(slug)
        note = "our pit lane not in the plan"
        if ours:
            dense = resample(ours, max(50, int(sum(abs(ours[k + 1] - ours[k]) for k in range(len(ours) - 1)))), closed=False)
            gp = Grid(dense)
            d = [gp.nearest(p)[0] for p in path]
            mid = d[n // 6: n - n // 6] or d                       # the lane itself, not its ends
            rec["our_pit_offset_m"] = {"median": round(statistics.median(mid), 1),
                                       "p95": round(sorted(mid)[int(0.95 * (len(mid) - 1))], 1)}
            note = f"our pit lane {rec['our_pit_offset_m']['median']} m off (p95 {rec['our_pit_offset_m']['p95']})"
        (REF / f"{slug}.pit.json").write_text(json.dumps(rec, indent=1))
        with open(REF / f"{slug}.pit.csv", "w") as fh:
            fh.write("m,x,z\n" + "".join(f"{k},{p.real:.1f},{p.imag:.1f}\n" for k, p in enumerate(path)))
        lines.append(f"{slug:14s} pit path {n} m from {len(segs)} cars (spread {spread:.1f} m), leaves at our "
                     f"{leave} m, rejoins at {rejoin} m; {note}")
    (REF / "pit_summary.txt").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main(sys.argv[1:] or sorted(p.parent.name for p in CIRCUITS.glob("*/frame.json")))
