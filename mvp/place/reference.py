"""The "valid car location" reference for a circuit, as one GeoJSON (WGS84).

    python reference.py <circuit> <existing centreline geojson> <out.geojson>

Keeps every feature of the given GeoJSON, and adds from the place files: the measured racing
corridor with its left and right boundaries, the pit lane (centre line and area), and their union,
the area a car may validly be in. Run with a Python that has shapely.
"""
import csv, json, math, sys
from pathlib import Path
from shapely.geometry import LineString, Polygon, mapping
from shapely.ops import unary_union

MVP = Path(__file__).resolve().parents[1]
name, src, out = sys.argv[1], Path(sys.argv[2]), Path(sys.argv[3])
place = MVP / "data" / "place" / name
o = json.loads((place / "origin.json").read_text())
srcs = json.loads((place / "sources.json").read_text())
M, k = 111_320.0, math.cos(math.radians(o["lat"]))
ll = lambda e, n: (round(o["lon"] + e / (M * k), 8), round(o["lat"] + n / M, 8))

R = list(csv.DictReader(open(place / "route.csv")))
P = [(float(r["east"]), float(r["north"])) for r in R]
n = len(P)
def normal(i):
    (ax, ay), (bx, by) = P[i - 2], P[(i + 2) % n]
    d = math.hypot(bx - ax, by - ay)
    return -(by - ay) / d, (bx - ax) / d
N = [normal(i) for i in range(n)]
left = [(P[i][0] + N[i][0] * float(R[i]["left"]), P[i][1] + N[i][1] * float(R[i]["left"])) for i in range(n)]
right = [(P[i][0] - N[i][0] * float(R[i]["right"]), P[i][1] - N[i][1] * float(R[i]["right"])) for i in range(n)]
a, b = Polygon(left).buffer(0), Polygon(right).buffer(0)
track = (a.difference(b) if a.area > b.area else b.difference(a)).buffer(0)

pit_rows = list(csv.DictReader(open(place / "pit_route.csv")))
pit_line = LineString([(float(r["east"]), float(r["north"])) for r in pit_rows])
pit_w = float(pit_rows[0]["width"])
pit = pit_line.buffer(pit_w / 2, cap_style="flat")
valid = unary_union([track, pit]).buffer(0)

def geo(g):
    m = mapping(g)
    def conv(c):
        return [conv(x) for x in c] if isinstance(c[0], (list, tuple)) else list(ll(c[0], c[1]))
    return {"type": m["type"], "coordinates": conv(m["coordinates"])}

gj = json.loads(src.read_text())
year = gj["features"][0]["properties"].get("layout_year")
base = {"layout_year": year, "metric_frame": gj["features"][0]["properties"].get("metric_frame")}
ring = lambda pts: LineString(pts + pts[:1])
W = [float(r["left"]) + float(r["right"]) for r in R]
add = [
    (track, {"name": "Racing corridor", "feature_type": "track_corridor", "source": srcs.get("boundaries"), "evidence": "measured where stated in the source, otherwise carried across; smoothed",
             "width_min_m": round(min(W), 1), "width_median_m": round(sorted(W)[n // 2], 1), "width_max_m": round(max(W), 1),
             "note": "between the first lines of protection as set up for a race; not the white lines"}),
    (ring(left), {"name": "Left boundary", "feature_type": "track_boundary", "side": "left", "source": srcs.get("boundaries")}),
    (ring(right), {"name": "Right boundary", "feature_type": "track_boundary", "side": "right", "source": srcs.get("boundaries")}),
    (pit_line, {"name": "Pit lane centre line", "feature_type": "pit_centreline", "source": srcs.get("pit lane"), "length_m": round(pit_line.length)}),
    (pit, {"name": "Pit lane", "feature_type": "pit_lane", "source": srcs.get("pit lane"), "width_m": pit_w, "width_source": srcs.get("pit width"),
           "evidence": "centre line mapped; width assumed, not measured"}),
    (valid, {"name": "Valid car area", "feature_type": "valid_car_area", "source": "union of the racing corridor and the pit lane",
             "note": "a car position outside this area is off the circuit: garage, run-off, or an error"}),
]
for g, props in add:
    gj["features"].append({"type": "Feature", "properties": base | props, "geometry": geo(g)})
gj["name"] = out.stem
out.write_text(json.dumps(gj, separators=(",", ":"), ensure_ascii=False))

# how the recorded cars sit in it (nothing is changed by this)
from shapely import contains_xy
import glob
tot = {}
for f in glob.glob(str(MVP / "data" / "event" / "*" / "event.json")):
    if json.loads(Path(f).read_text()).get("place") != name: continue
    for t in glob.glob(str(Path(f).parent / "tracks" / "*.csv")):
        for r in csv.DictReader(open(t)):
            if r["quality"] != "measured": continue
            key = r["status"]
            ins = bool(contains_xy(valid, float(r["east"]), float(r["north"])))
            c = tot.setdefault(key, [0, 0]); c[0] += ins; c[1] += 1
print(f"wrote {out} ({len(gj['features'])} features, {out.stat().st_size // 1024} KB)")
for key, (i, t) in sorted(tot.items()):
    print(f"  measured positions while {key}: {100 * i / t:.1f}% inside the valid area ({t})")
