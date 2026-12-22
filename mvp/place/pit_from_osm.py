"""One-off: Monaco's pit lane as its own route, in the place's metres.

    python3 mvp/place/pit_from_osm.py

OpenStreetMap maps the entry lane ("Voie des stands", way 850261588) and the exit lane ("Sortie des
stands", way 1388331347). The 145 m between them, beside the main straight, is not mapped; there the
route follows the circuit at the median sideways offset of the 2025 race's pit passes (F1 positions),
and those points say so. Width is not in OpenStreetMap: 9 m is the track designer's value.
Writes data/place/monaco/pit_route.csv: d (metres along the pit route), east, north, up, width, source;
and pit.json: where it leaves and rejoins the circuit (route s).
"""
import csv, json, math
from array import array
from pathlib import Path

D = Path(__file__).resolve().parents[1] / "data" / "place" / "monaco"
OSM = Path(__file__).resolve().parents[2] / "app/data/circuits/monaco/osm.json"
O = json.loads((D / "origin.json").read_text())
M, K = 111_320.0, math.cos(math.radians(O["lat"]))
GAP_OFFSET = -3.3   # median sideways offset of pit passes, s 10..150 (right of the centre line is negative)


def en(lat, lon):
    return (lon - O["lon"]) * M * K, (lat - O["lat"]) * M


ways = {x["id"]: [en(*p) for p in x["points"]] for x in json.loads(OSM.read_text())["features"]
        if x.get("id") in (850261588, 1388331347)}
route = [(float(r["east"]), float(r["north"])) for r in csv.DictReader(open(D / "route.csv"))]
L = len(route)
g = json.loads((D / "grid.json").read_text())
ground = array("f")
ground.frombytes((D / "ground.f32").read_bytes())


def up(e, n):
    c = int((e - g["west"]) / g["cell_m"])
    r = int((g["north"] - n) / g["cell_m"])
    v = ground[r * g["cols"] + c] if 0 <= c < g["cols"] and 0 <= r < g["rows"] else float("nan")
    return round(v, 2) if v == v else ""


def nearest(p):
    return min(range(L), key=lambda j: math.dist(route[j], p))


pts = [(p, "OpenStreetMap way 850261588") for p in ways[850261588][:-1]]   # its last point sits on the circuit line
for s in range(10, 151, 10):                                                # the unmapped stretch
    a, b = route[s - 2], route[s + 2]
    dx, dy = b[0] - a[0], b[1] - a[1]
    n = math.hypot(dx, dy)
    pts.append(((route[s][0] - dy / n * GAP_OFFSET, route[s][1] + dx / n * GAP_OFFSET),
                "F1 pit-pass median offset (not mapped in OpenStreetMap)"))
pts += [(p, "OpenStreetMap way 1388331347") for p in ways[1388331347]]
d, rows = 0.0, []
for i, (p, src) in enumerate(pts):
    if i:
        d += math.dist(pts[i - 1][0], p)
    rows.append([round(d, 1), round(p[0], 2), round(p[1], 2), up(*p), 9.0, src])
with open(D / "pit_route.csv", "w", newline="") as fh:
    w = csv.writer(fh, lineterminator="\n")
    w.writerow(["d", "east", "north", "up", "width", "source"])
    w.writerows(rows)
(D / "pit.json").write_text(json.dumps({"leaves_route_s": nearest(pts[0][0]), "rejoins_route_s": nearest(pts[-1][0]),
                                        "length_m": round(d), "width": "9 m, track designer (not in OpenStreetMap)"}, indent=1))
print(f"pit route: {len(rows)} points, {d:.0f} m, leaves s {nearest(pts[0][0])}, rejoins s {nearest(pts[-1][0])}")
