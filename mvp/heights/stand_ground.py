"""Does the surveyed ground under each stand rise as much as its rows are said to? Terraces only: frames stand clear of the ground."""
import json, sys, os
import numpy as np, rasterio
from pyproj import Transformer
from shapely.geometry import shape, Point, LineString, MultiPoint
from shapely.ops import transform
sys.path.insert(0, os.path.dirname(__file__))
from ts_literals import Reader
R = Reader(open("data/heights/suzuka/noribento-suzuka-3d/data/suzuka-facilities-spec.ts").read())
g = json.load(open("data/circuits/suzuka/circuit.geojson"))["features"]
T = Transformer.from_crs(4326, 6674, always_xy=True).transform
dem = rasterio.open("data/geopackage/suzuka/derived/gsi_dem5a.tif")
D = Transformer.from_crs(6674, dem.crs, always_xy=True)
band = dem.read(1)
def z(x, y):
    r, c = dem.index(*D.transform(x, y)); return float(band[r, c])
st = [(f["properties"]["lap_m"], f["properties"]["height_m"], transform(T, shape(f["geometry"])).centroid) for f in g if f["properties"]["layer"] == "station"]
poly = {int(f["properties"]["osm"][4:]): (f["properties"]["id"], f["properties"]["name"], transform(T, shape(f["geometry"]))) for f in g if f["properties"]["layer"] == "stand"}
if __name__ == "__main__":
    print(f"{'stand':9}{'way':>10} {'structure':9} lap  track  ground lo/hi above track   rows' front/back above track")
    for s in R.const("STANDS"):
        for w in s["osmWays"]:
            if w not in poly: continue
            p = poly[w][2]
            near = sorted(st, key=lambda q: q[2].distance(p))[:12]
            x0, y0, x1, y1 = p.bounds
            zs = np.array([z(x, y) for x in np.arange(x0, x1, 2) for y in np.arange(y0, y1, 2) if p.contains(Point(x, y))])
            zs = zs[zs > -100]
            tr = np.mean([q[1] for q in near])
            t = s["tiers"]
            f = s["frontHeight"]; f = f if not isinstance(f, list) else np.mean([q[1] for q in f])
            rise = sum((q["rows"]) * q["riser"] for q in t if not q.get("sRange")) or max([q["rows"] * q["riser"] for q in t] or [0])
            print(f"{s['id']:9}{w:>10} {s['structure']:9}{near[0][0]:>5} {tr:5.1f}  {np.percentile(zs,3)-tr:5.1f} {np.percentile(zs,97)-tr:5.1f}  (rise {np.percentile(zs,97)-np.percentile(zs,3):4.1f})   {f:4.1f} -> {f+rise:4.1f} (rise {rise:4.1f})")
