"""One-off: Monaco as a place, taken from the half-metre build's own decisions (track.json, the
track designer's widths and shifts, the LiDAR rasters), with every position in metres.

    PYTHONPATH=app python3 mvp/place/from_monaco05.py

Writes mvp/data/place/monaco/: origin.json, route.csv (s, east, north, up, left, right; metres,
s from the finish line, one a metre), ground.f32 and surface.f32 (metres above sea, NaN no data,
row 0 north) with grid.json, and track_config.json as the designer wrote it.
"""
import csv, json, math, shutil
from pathlib import Path
from generators.circuit.strip import Track

M = 111_320.0
OUT = Path(__file__).resolve().parents[1] / "data" / "place" / "monaco"
OUT.mkdir(parents=True, exist_ok=True)
tr = Track("monaco05")
f = tr.f
lat0, lon0 = (f.s + f.n) / 2, (f.w + f.e) / 2
k = math.cos(math.radians(lat0))


def en(lat, lon):
    return (lon - lon0) * M * k, (lat - lat0) * M


(OUT / "origin.json").write_text(json.dumps({
    "name": "Circuit de Monaco", "lat": lat0, "lon": lon0,
    "axes": "east, north in metres from the origin (equirectangular); up in metres above sea",
    "sources": ["OpenStreetMap (ODbL)", "F1 live-timing data via api.multiviewer.app",
                "IGN LiDAR HD (Etalab Open Licence 2.0)", "track design: adamsapple agent"]}, indent=1))

with open(OUT / "route.csv", "w", newline="") as fh:
    w = csv.writer(fh)
    w.writerow(["s", "east", "north", "up", "left", "right"])
    for i, p in enumerate(tr.P):
        e, n = en(*f.latlon(p.real - 0.5, p.imag - 0.5))
        l, r = tr.widths(i)
        w.writerow([i, round(e, 2), round(n, 2), round(tr.t["y_m"][i], 2), l, r])

g = {"cell_m": f.scale, "cols": f.cols, "rows": f.rows, "dtype": "float32 little-endian",
     "order": "row 0 north, column 0 west", "value": "metres above sea, NaN no data"}
g["west"], g["north"] = en(f.n, f.w)
(OUT / "grid.json").write_text(json.dumps(g, indent=1))
for kind in ("ground", "surface"):
    shutil.copy(Path("app/out/circuit/monaco05") / f"{kind}.f32", OUT / f"{kind}.f32")
shutil.copy("app/generators/circuits/monaco05/track_config.json", OUT / "track_config.json")
print(f"place monaco: {tr.n} m route, {f.cols}x{f.rows} grid, in {OUT}")
