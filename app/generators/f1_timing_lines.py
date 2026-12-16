"""Where F1's timing lines are on each circuit, from when the cars cross them.

A lap's date_start is the moment the car crosses the control (finish) line, and the sector
times say when it crosses the two sector lines. Each car's cached fastest lap (positions at
about 3.7 Hz, openf1.py) is interpolated, or extrapolated from its two nearest samples at a
window's edge, to those moments; the median over all cars is the line. Then each is placed
on our built centre line (lap metres from our lap's start) and, where the circuit's track
plan records its start gantry, compared with it.

Run from the repo root: PYTHONPATH=app python3 app/generators/f1_timing_lines.py [slug ...]
Writes app/out/openf1/reference/<slug>.timing.json and timing_summary.txt; prints one line each.
Position and lap data: OpenF1 (openf1.org), CC BY-NC-SA 4.0.
"""
from __future__ import annotations

import json
import pickle
import statistics
import sys
from datetime import datetime, timedelta
from pathlib import Path

APP = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(APP), str(APP / "generators")]

from bridge import reroute  # noqa: E402
from bridge.f1frame import F1Frame  # noqa: E402
from openf1_align import CIRCUITS, OUT as F1OUT, Grid, centre_line, resample  # noqa: E402

REF = F1OUT / "reference"


def ts(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00"))


def at_time(rows, t):
    """Position (x, y, z in F1 units) at time t, interpolated or extrapolated from the nearest two."""
    times = [ts(r["date"]) for r in rows]
    if t <= times[0]:
        i = 0
    elif t >= times[-1]:
        i = len(rows) - 2
    else:
        i = max(k for k in range(len(times) - 1) if times[k] <= t)
    a, b = rows[i], rows[i + 1]
    span = (times[i + 1] - times[i]).total_seconds() or 1e-9
    u = (t - times[i]).total_seconds() / span
    if not -1.5 <= u <= 2.5:
        return None
    return tuple(a[k] + (b[k] - a[k]) * u for k in ("x", "y", "z"))


def built_line(slug):
    pts = [(p.real, p.imag) for p in centre_line(slug)]
    line = [complex(*p) for p in reroute.splice(pts, slug)]
    n = int(sum(abs(line[i + 1] - line[i]) for i in range(len(line) - 1)) + abs(line[0] - line[-1]))
    return resample(line, n)


def lines_for(slug):
    f = json.loads((CIRCUITS / slug / "frame.json").read_text())
    if "f1_frame" not in f:
        return None
    ff = F1Frame.from_dict(f["f1_frame"])
    found = {"control": [], "sector1": [], "sector2": []}
    # the newest race with laps cached: sector lines can move between years
    for s in sorted(f["f1_frame"]["fitted_from_sessions"], reverse=True):
        if any(found.values()):
            break
        lp = F1OUT / f"laps_session_key-{s}.json"
        if not lp.exists():
            continue
        laps = {(l["driver_number"], l["date_start"][:19]): l for l in json.loads(lp.read_text()) if l.get("date_start")}
        for fp in F1OUT.glob(f"location_*session_key-{s}.json"):
            rows = json.loads(fp.read_text())
            if len(rows) < 50:
                continue
            t0 = ts(rows[0]["date"])
            lap = min((l for (d, _), l in laps.items() if d == rows[0]["driver_number"]),
                      key=lambda l: abs((ts(l["date_start"]) - t0).total_seconds()), default=None)
            if not lap or abs((ts(lap["date_start"]) - t0).total_seconds()) > 1.0 or not lap.get("lap_duration"):
                continue
            start = ts(lap["date_start"])
            moments = {"control": [start, start + timedelta(seconds=lap["lap_duration"])]}
            if lap.get("duration_sector_1"):
                moments["sector1"] = [start + timedelta(seconds=lap["duration_sector_1"])]
                if lap.get("duration_sector_2"):
                    moments["sector2"] = [start + timedelta(seconds=lap["duration_sector_1"] + lap["duration_sector_2"])]
            for name, tt in moments.items():
                for t in tt:
                    p = at_time(rows, t)
                    if p:
                        x, y, z = ff.to_world(*p)
                        found[name].append((complex(x, z), y))
    return found


def main(slugs):
    REF.mkdir(parents=True, exist_ok=True)
    out = []
    for slug in slugs:
        found = lines_for(slug)
        if not found or not found["control"]:
            continue
        line = built_line(slug)
        g = Grid(line)
        rec = {}
        for name, pts in found.items():
            if not pts:
                continue
            c = complex(statistics.median(p.real for p, _ in pts), statistics.median(p.imag for p, _ in pts))
            spread = statistics.median(abs(p - c) for p, _ in pts)
            d, i = g.nearest(c)
            rec[name] = {"world_xz": [round(c.real, 1), round(c.imag, 1)], "y": round(statistics.median(y for _, y in pts), 1),
                         "lap_m_on_ours": i, "off_our_line_m": round(d, 1), "cars": len(pts), "spread_m": round(spread, 1)}
        plan = APP / "builds" / slug / "track" / "plan.pickle"
        note = ""
        if plan.exists():
            try:
                sys.path.insert(0, str(plan.parent))
                for mod in ("plan", "line"):
                    sys.modules.pop(mod, None)
                p = pickle.loads(plan.read_bytes())
                g0 = getattr(p, "gantry", None)
                gx, _, gz = g0[:3] if isinstance(g0, (tuple, list)) and len(g0) >= 3 else (None, None, None)
                if gx is not None:
                    dg, ig = g.nearest(complex(gx, gz))
                    ds = (ig - rec["control"]["lap_m_on_ours"] + len(line) // 2) % len(line) - len(line) // 2
                    rec["our_gantry"] = {"world_xz": [round(gx, 1), round(gz, 1)], "lap_m_on_ours": ig,
                                         "metres_after_f1_line": ds}
                    note = f"our gantry {ds:+d} m from it"
            except Exception as e:  # a plan this script cannot read: say so, carry on
                note = f"plan not read ({type(e).__name__})"
            finally:
                sys.path.remove(str(plan.parent))
        (REF / f"{slug}.timing.json").write_text(json.dumps(rec, indent=1))
        c = rec["control"]
        out.append(f"{slug:14s} control line at our {c['lap_m_on_ours']:5d} m ({c['cars']} crossings, spread "
                   f"{c['spread_m']} m); " + " ".join(f"{k} {v['lap_m_on_ours']}" for k, v in rec.items()
                                                    if k.startswith("sector")) + (f"; {note}" if note else ""))
    (REF / "timing_summary.txt").write_text("\n".join(out) + "\n")
    print("\n".join(out))


if __name__ == "__main__":
    main(sys.argv[1:] or sorted(p.parent.name for p in CIRCUITS.glob("*/frame.json")))
