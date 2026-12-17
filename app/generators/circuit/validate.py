"""Validation figures for a built circuit against independent data, printed as a few lines with the
detail in app/out/circuit/<slug>/validation.json.

    PYTHONPATH=app python3 app/generators/circuit/validate.py <slug> --guide <slug with f1_frame> \
        --lap app/data/openf1/pole_location_*.json --bacinger <geojson>

- lap length along the centre line, flat and in 3D (with the road's heights);
- the F1-to-map registration's own residuals, and which sessions it was fitted from;
- a lap's positions (OpenF1, not used in the registration): horizontal distance to the centre line,
  share inside the built edges and within 1 m of them, all and outside tunnels; vertical difference
  from the built road, raw and after removing the median offset;
- an independent outline (bacinger/f1-circuits): distance from the built centre line.
"""
from __future__ import annotations

import argparse
import glob
import json
import math
import statistics as st
import sys
from collections import defaultdict
from pathlib import Path

APP = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(APP), str(APP / "generators")]
from generators.circuit.centre import old_to_latlon  # noqa: E402
from generators.circuit.common import circuit_dir, say  # noqa: E402
from generators.circuit.strip import Track  # noqa: E402


def spread(v: list[float]) -> dict:
    v = sorted(v)
    if not v:
        return {}
    return {"n": len(v), "median": round(st.median(v), 2), "p95": round(v[int(0.95 * (len(v) - 1))], 2),
            "max": round(v[-1], 2)}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("slug")
    ap.add_argument("--guide", required=True)
    ap.add_argument("--lap", required=True)
    ap.add_argument("--bacinger")
    a = ap.parse_args()
    from bridge.f1frame import F1Frame
    tr = Track(a.slug)
    f, C, Y = tr.f, tr.C, tr.t["y_m"]
    out: dict = {}

    flat = sum(abs(C[i] - C[i - 1]) for i in range(tr.n)) * f.scale
    d3 = sum(math.hypot(abs(C[i] - C[i - 1]) * f.scale, Y[i] - Y[i - 1]) for i in range(tr.n))
    official = tr.t.get("official_m")
    out["length"] = {"flat_m": round(flat, 1), "3d_m": round(d3, 1), "official_m": official,
                     "flat_off_pct": round(100 * (flat / official - 1), 2), "3d_off_pct": round(100 * (d3 / official - 1), 2)}

    old = json.loads((circuit_dir(a.guide) / "frame.json").read_text())
    ff = F1Frame.from_dict(old["f1_frame"])
    reg = old["f1_frame"]
    lap = json.loads(Path(glob.glob(a.lap)[0]).read_text())
    session = lap[0]["session_key"]
    out["registration"] = {"fitted_from_sessions": reg.get("fitted_from_sessions"), "car_laps": reg.get("cars"),
                           "residual_m": reg.get("residual_m"),
                           "lap_session": session, "lap_used_in_fit": session in (reg.get("fitted_from_sessions") or [])}

    grid = defaultdict(list)
    for i, c in enumerate(C):
        grid[(int(c.real // 20), int(c.imag // 20))].append(i)
    horiz, horiz_open, vert = [], [], []
    inside = within1 = inside_open = within1_open = n_open = 0
    worst_open = (0.0, None)
    for r in lap:
        wx, wh, wz = ff.to_world(r["x"], r["y"], r["z"])
        p = complex(*f.xz(*old_to_latlon(old, wx, wz)))
        cand = [i for dx in (-2, -1, 0, 1, 2) for dz in (-2, -1, 0, 1, 2)
                for i in grid[(int(p.real // 20) + dx, int(p.imag // 20) + dz)]]
        if not cand:
            continue
        i = min(cand, key=lambda k: abs(C[k] - p))
        dist = abs(C[i] - p) * f.scale
        off = ((p - tr.P[i]) * tr.N[i].conjugate()).real * f.scale
        lw, rw = tr.widths(i)
        beyond = max(0.0, off - lw, -rw - off)
        tun = bool(tr.tunnel(i))
        horiz.append(dist)
        inside += beyond == 0
        within1 += beyond <= 1.0
        if not tun:
            n_open += 1
            horiz_open.append(dist)
            inside_open += beyond == 0
            if beyond > worst_open[0]:
                worst_open = (beyond, i)
            within1_open += beyond <= 1.0
            if wh is not None:
                vert.append((wh - old["y0"]) * old["scale"] - Y[i])
    n = len(horiz)
    med = st.median(vert) if vert else 0.0
    out["lap"] = {"samples": n, "outside_tunnels": n_open, "in_tunnels": n - n_open,
                  "inside_edges": inside, "within_1m": within1, "inside_edges_open": inside_open,
                  "within_1m_open": within1_open,
                  "worst_open_beyond_edge_m": round(worst_open[0], 3),
                  "worst_open_at_s": worst_open[1],
                  "worst_open_road": worst_open[1] is not None and tr.t["map"][worst_open[1]].get("name"),
                  "horizontal_to_centre_m": spread(horiz), "horizontal_to_centre_open_m": spread(horiz_open),
                  "inside_edges_pct": round(100 * inside / n, 1), "within_1m_pct": round(100 * within1 / n, 1),
                  "inside_edges_open_pct": round(100 * inside_open / n_open, 1),
                  "within_1m_open_pct": round(100 * within1_open / n_open, 1),
                  "vertical_raw_m": spread([abs(v) for v in vert]), "vertical_median_offset_m": round(med, 2),
                  "vertical_after_offset_m": spread([abs(v - med) for v in vert])}

    if a.bacinger:
        g = json.loads(Path(glob.glob(a.bacinger)[0]).read_text())
        geom = g["features"][0]["geometry"] if "features" in g else g["geometry"]
        pts = [complex(*f.xz(lat, lon)) for lon, lat in geom["coordinates"]]
        dense = []
        for p, q in zip(pts, pts[1:] + pts[:1]):
            k = max(1, int(abs(q - p) / 0.5))
            dense += [p + (q - p) * j / k for j in range(k)]
        bg = defaultdict(list)
        for p in dense:
            bg[(int(p.real // 20), int(p.imag // 20))].append(p)
        dd = []
        for c in C:
            cand = [p for dx in (-1, 0, 1) for dz in (-1, 0, 1) for p in bg[(int(c.real // 20) + dx, int(c.imag // 20) + dz)]]
            if cand:
                dd.append(min(abs(p - c) for p in cand) * f.scale)
        out["bacinger"] = spread(dd)

    say(f"length {out['length']['flat_m']} m flat ({out['length']['flat_off_pct']:+}%), {out['length']['3d_m']} m in 3D "
        f"({out['length']['3d_off_pct']:+}%)", a.slug)
    L = out["lap"]
    say(f"lap {session} ({'not ' if not out['registration']['lap_used_in_fit'] else ''}used in the registration): {L['samples']} samples; "
        f"centre distance median {L['horizontal_to_centre_m']['median']} m, p95 {L['horizontal_to_centre_m']['p95']} m, "
        f"max {L['horizontal_to_centre_m']['max']} m", a.slug)
    say(f"inside edges {L['inside_edges']}/{n} ({L['inside_edges_pct']}%), within 1 m {L['within_1m']}/{n} "
        f"({L['within_1m_pct']}%); outside tunnels ({n_open} samples, {n - n_open} in tunnels): inside "
        f"{L['inside_edges_open']}/{n_open} ({L['inside_edges_open_pct']}%), within 1 m {L['within_1m_open']}/{n_open} "
        f"({L['within_1m_open_pct']}%); furthest outside an edge {L['worst_open_beyond_edge_m']} m at s {L['worst_open_at_s']} "
        f"({L['worst_open_road']})", a.slug)
    say(f"vertical (outside tunnels): median offset {L['vertical_median_offset_m']} m, then median "
        f"{L['vertical_after_offset_m'].get('median')} m, p95 {L['vertical_after_offset_m'].get('p95')} m", a.slug)
    if "bacinger" in out:
        b = out["bacinger"]
        say(f"bacinger outline: median {b['median']} m, p95 {b['p95']} m, max {b['max']} m", a.slug, out, "validation")


if __name__ == "__main__":
    main()
