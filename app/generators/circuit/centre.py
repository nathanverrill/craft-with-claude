"""Stage 2: the lap's centre line every metre, in this circuit's blocks, with what the map says of
each metre (road name, tunnel, bridge, width, lanes) and F1's numbered corners on it.

    PYTHONPATH=app python3 app/generators/circuit/centre.py <slug> --multiviewer <file> --osm <file> \
        [--official-m 3337] [--compare]

F1's lap trace (MultiViewer), placed by the circuit's own F1 registration (`f1fit.py`, in
frame.json), is map-matched onto OpenStreetMap's drivable roads (`matching.py`). F1 decides the
route, its direction and its start (station 0 is where F1's trace starts, the finish line);
OpenStreetMap provides the georeferenced road geometry. Writes the `centre` part of track.json, or
with --compare only measures a fresh line against the one in track.json and writes nothing.
Check: length within 0.5% of the official length.
"""
from __future__ import annotations

import argparse
import json
import statistics as st
import sys
from pathlib import Path

APP = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(APP), str(APP / "generators")]
from generators.circuit.common import Frame, circuit_dir, say  # noqa: E402
from generators.circuit.f1fit import to_blocks  # noqa: E402
from generators.circuit.matching import SegIndex, project, road_segments, skeleton  # noqa: E402


def length(pts: list[complex]) -> float:
    return sum(abs(pts[i] - pts[i - 1]) for i in range(len(pts)))


def nearest_station(pts: list[complex], q: complex) -> int:
    return min(range(len(pts)), key=lambda i: abs(pts[i] - q))


def build(slug: str, mv_path: Path, osm_path: Path, official: float | None) -> dict:
    fr = Frame.load(slug)
    reg = fr.d.get("f1")
    if not reg:
        raise SystemExit("No F1 registration in frame.json: run f1fit.py first.")
    mv = json.loads(Path(mv_path).read_text())
    s = fr.scale
    guide = [to_blocks(reg, x, y) * s for x, y in zip(mv["x"], mv["y"])]   # metres
    segs = road_segments(fr, osm_path)
    sk = skeleton(guide, segs)
    metres = sk["line"]
    idx = SegIndex(segs)
    info = []
    for p in metres:
        best = None
        for k in idx.near(p, 15.0):
            _, a, b, t = segs[k]
            _, d = project(p, a, b)
            if best is None or d < best[0]:
                best = (d, segs[k][0], t)
        t = best[2] if best else {}
        info.append({"way": best and best[1], "name": t.get("name"), "tunnel": t.get("tunnel"),
                     "bridge": t.get("bridge"), "layer": t.get("layer"), "width": t.get("width"),
                     "lanes": t.get("lanes"), "highway": t.get("highway"), "oneway": t.get("oneway")})
    corners = []
    for c in mv["corners"]:
        q = to_blocks(reg, c["trackPosition"]["x"], c["trackPosition"]["y"]) * s
        i = nearest_station(metres, q)
        corners.append({"number": c["number"], "s": i, "off_m": round(abs(metres[i] - q), 1)})
    return {"centre": [[round(p.real / s, 3), round(p.imag / s, 3)] for p in metres], "step_m": 1.0,
            "length_m": round(length(metres), 1), "official_m": official, "map": info, "corners": corners,
            "matched": sk["matched"], "start": "station 0: the start of F1's lap trace (the finish line)",
            "sources": {"centre": "OpenStreetMap roads (ODbL, © OpenStreetMap contributors), map-matched with "
                        "MultiViewer's lap trace (F1 live-timing data via api.multiviewer.app) placed by the "
                        "circuit's own F1 registration",
                        "corners": "MultiViewer (F1 live-timing data via api.multiviewer.app)"}}


def compare(old: dict, new: dict, scale: float) -> dict:
    """How far the fresh line is from the line in track.json, both ways, in metres."""
    A = [complex(*p) for p in old["centre"]]
    B = [complex(*p) for p in new["centre"]]
    from collections import defaultdict
    g = defaultdict(list)
    for p in B:
        g[(int(p.real // 10), int(p.imag // 10))].append(p)
    d = []
    for p in A:
        cand = [q for dx in (-1, 0, 1) for dz in (-1, 0, 1) for q in g[(int(p.real // 10) + dx, int(p.imag // 10) + dz)]]
        d.append(min((abs(p - q) for q in cand), default=99) * scale)
    d.sort()
    corner_shift = [abs(a["s"] - b["s"]) for a, b in zip(old["corners"], new["corners"])]
    return {"median_m": round(st.median(d), 3), "p95_m": round(d[int(0.95 * (len(d) - 1))], 3), "max_m": round(d[-1], 3),
            "length_old_m": old["length_m"], "length_new_m": new["length_m"],
            "start_shift_m": round(abs(A[0] - B[0]) * scale, 2), "corner_shift_max_m": max(corner_shift)}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("slug")
    ap.add_argument("--multiviewer", required=True)
    ap.add_argument("--osm", required=True)
    ap.add_argument("--official-m", type=float)
    ap.add_argument("--compare", action="store_true")
    a = ap.parse_args()
    path = circuit_dir(a.slug) / "track.json"
    track = json.loads(path.read_text()) if path.exists() else {}
    c = build(a.slug, Path(a.multiviewer), Path(a.osm), a.official_m or track.get("official_m"))
    if a.compare:
        r = compare(track, c, Frame.load(a.slug).scale)
        say(f"fresh line vs track.json: median {r['median_m']} m, p95 {r['p95_m']} m, max {r['max_m']} m; length "
            f"{r['length_new_m']} vs {r['length_old_m']} m; start {r['start_shift_m']} m apart; corners up to "
            f"{r['corner_shift_max_m']} m apart (nothing written)")
        return
    track.update(c)
    path.write_text(json.dumps(track, separators=(",", ":")) + "\n")
    off = (c["length_m"] / c["official_m"] - 1) * 100 if c["official_m"] else 0
    worst = max(c["corners"], key=lambda k: k["off_m"])
    tunnel = sum(1 for m in c["map"] if m["tunnel"] in ("yes", "building_passage"))
    say(f"{'PASS' if abs(off) <= 0.5 else 'FAIL'} centre: {c['length_m']:.0f} m ({off:+.2f}% of {c['official_m']:.0f} m), "
        f"{len(c['centre'])} stations, {len(c['corners'])} corners (worst {worst['off_m']} m off, T{worst['number']}), "
        f"{tunnel} m in tunnel, matched {100 * c['matched']:.0f}%")


if __name__ == "__main__":
    main()
