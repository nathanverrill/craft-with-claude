"""Stage 2: the lap's centre line every metre, in this circuit's blocks, with what the map says of
each metre (road name, tunnel, bridge, width, lanes) and F1's numbered corners on it.

    PYTHONPATH=app python3 app/generators/circuit/centre.py <slug> --guide <slug with f1_frame>

The lap is F1's own trace (MultiViewer) map-matched onto OpenStreetMap's drivable roads
(`track_model.skeleton`, the shared matcher, run in the guide circuit's metre frame), then carried
through latitude and longitude into this circuit's frame. Writes the `centre` part of track.json.
Check: length within 0.5% of the official length.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

APP = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(APP), str(APP / "generators")]
from generators.circuit.common import M_PER_DEG, Frame, circuit_dir, say  # noqa: E402

OFFICIAL_M = {"monaco": 3337.0}


def old_to_latlon(f: dict, x: float, z: float) -> tuple[float, float]:
    """A point of a metre-frame circuit (geo.Frame convention) to latitude and longitude."""
    east = M_PER_DEG * math.cos(math.radians(f["lat0"]))
    return f["lat0"] - (z - f["z0"]) * f["scale"] / M_PER_DEG, f["lon0"] + (x - f["x0"]) * f["scale"] / east


def resample(pts: list[complex], step: float) -> list[complex]:
    """A closed polyline resampled every `step` (in its own units), starting at its first point."""
    p = pts + [pts[0]]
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


def length(pts: list[complex]) -> float:
    return sum(abs(pts[i] - pts[i - 1]) for i in range(len(pts)))


def nearest_station(pts: list[complex], q: complex) -> int:
    return min(range(len(pts)), key=lambda i: abs(pts[i] - q))


def build(slug: str, guide: str) -> dict:
    import track_model as tm
    from bridge.f1frame import F1Frame
    fr = Frame.load(slug)
    old = json.loads((circuit_dir(guide) / "frame.json").read_text())
    sk = tm.skeleton(guide)
    metres = resample(sk["line"], 1.0)  # metre frame: 1 a metre
    # what the map says along it: the nearest drivable segment's tags
    segs = tm.segments(guide)
    idx = tm.SegIndex(segs)
    info = []
    for p in metres:
        best = None
        for k in idx.near(p, 15.0):
            _, a, b, t = segs[k]
            _, d = tm.project(p, a, b)
            if best is None or d < best[0]:
                best = (d, segs[k][0], t)
        t = best[2] if best else {}
        info.append({"way": best and best[1], "name": t.get("name"), "tunnel": t.get("tunnel"),
                     "bridge": t.get("bridge"), "layer": t.get("layer"), "width": t.get("width"),
                     "lanes": t.get("lanes"), "highway": t.get("highway"), "oneway": t.get("oneway")})
    blocks = []
    for p in metres:
        lat, lon = old_to_latlon(old, p.real, p.imag)
        x, z = fr.xz(lat, lon)
        blocks.append(complex(x, z))
    # F1's numbered corners, carried the same way
    mv = json.loads((APP / "out" / "sources" / "multiviewer" / f"{guide}.json").read_text())
    ff = F1Frame.from_dict(old["f1_frame"])
    corners = []
    for c in mv["corners"]:
        wx, _, wz = ff.to_world(c["trackPosition"]["x"], c["trackPosition"]["y"])
        i = nearest_station(metres, complex(wx, wz))
        corners.append({"number": c["number"], "s": i, "off_m": round(abs(metres[i] - complex(wx, wz)), 1)})
    lap_m = length(metres)
    official = OFFICIAL_M.get(guide)
    return {"centre": [[round(p.real, 3), round(p.imag, 3)] for p in blocks], "step_m": 1.0,
            "length_m": round(lap_m, 1), "official_m": official, "map": info, "corners": corners,
            "matched": sk["matched"], "start": "station 0: the start of F1's lap trace (the finish line)",
            "sources": {"centre": "OpenStreetMap roads (ODbL, © OpenStreetMap contributors), map-matched with "
                        + sk["guide"] + " (F1 live-timing data via api.multiviewer.app)",
                        "corners": "MultiViewer (F1 live-timing data via api.multiviewer.app)"}}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("slug")
    ap.add_argument("--guide", required=True)
    a = ap.parse_args()
    c = build(a.slug, a.guide)
    path = circuit_dir(a.slug) / "track.json"
    track = json.loads(path.read_text()) if path.exists() else {}
    track.update(c)
    path.write_text(json.dumps(track, separators=(",", ":")) + "\n")
    off = (c["length_m"] / c["official_m"] - 1) * 100 if c["official_m"] else 0
    ok = abs(off) <= 0.5
    worst = max(c["corners"], key=lambda k: k["off_m"])
    tunnel = sum(1 for m in c["map"] if m["tunnel"] in ("yes", "building_passage"))
    say(f"{'PASS' if ok else 'FAIL'} centre: {c['length_m']:.0f} m ({off:+.2f}% of {c['official_m']:.0f} m), "
        f"{len(c['centre'])} stations, {len(c['corners'])} corners (worst {worst['off_m']} m off, T{worst['number']}), "
        f"{tunnel} m in tunnel, matched {100 * c['matched']:.0f}%")


if __name__ == "__main__":
    main()
