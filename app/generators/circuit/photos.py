"""Which aerial photo shows each part of the lap, for the track designer.

    PYTHONPATH=app python3 app/generators/circuit/photos.py <slug> <photo index in out/geo> [--every 10]

Writes app/out/circuit/<slug>/stations.csv: every `--every` metres, the station s, its block, latitude
and longitude, the direction of travel as a compass bearing (0 north, 90 east: on the photo, north is
up), the road's name, tunnel, the road's current half widths from the config, and the photo tile file
with the pixel the centre line passes through (tiles are 256 px, north up).
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import sys
from pathlib import Path

APP = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(APP), str(APP / "generators")]
from generators.circuit.common import GEO, out_dir, say  # noqa: E402
from generators.circuit.strip import Track  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("slug")
    ap.add_argument("index")
    ap.add_argument("--every", type=int, default=10)
    a = ap.parse_args()
    tr = Track(a.slug)
    idx = json.loads((GEO / a.index).read_text())
    tiles = idx["tiles"]
    rows = []
    for i in range(0, tr.n, a.every):
        p = tr.P[i]
        lat, lon = tr.f.latlon(p.real - 0.5, p.imag - 0.5)
        d = tr.P[(i + 2) % tr.n] - tr.P[i - 2]
        bearing = (math.degrees(math.atan2(d.real, -d.imag)) + 360) % 360
        tile = next((t for t in tiles if t["bbox"][0] <= lat <= t["bbox"][2] and t["bbox"][1] <= lon <= t["bbox"][3]), None)
        px = py = ""
        if tile:
            s_, w_, n_, e_ = tile["bbox"]
            px = round((lon - w_) / (e_ - w_) * 256)
            # web mercator rows: interpolate in mercator y
            def my(la):
                return math.log(math.tan(math.pi / 4 + math.radians(la) / 2))
            py = round((my(n_) - my(lat)) / (my(n_) - my(s_)) * 256)
        m = tr.t["map"][i]
        l, r = tr.widths(i)
        corner = next((c["number"] for c in tr.t["corners"] if abs(c["s"] - i) < a.every / 2), "")
        rows.append({"s": i, "x": round(p.real), "z": round(p.imag), "lat": round(lat, 7), "lon": round(lon, 7),
                     "bearing": round(bearing), "corner": corner, "road": m.get("name") or "", "tunnel": m.get("tunnel") or "",
                     "left_m": l, "right_m": r, "tile": tile and Path(tile["file"]).name or "", "px": px, "py": py})
    out = out_dir(a.slug) / "stations.csv"
    with open(out, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    say(f"{len(rows)} stations, {sum(1 for r in rows if r['tile'])} on a photo ({idx['metres_per_pixel']} m a pixel): "
        f"{out.relative_to(APP)}; tiles in {Path(tiles[0]['file']).parent}")


if __name__ == "__main__":
    main()
