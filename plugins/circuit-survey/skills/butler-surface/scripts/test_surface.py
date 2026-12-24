"""Run with a Python that has the libraries: <python> test_surface.py     Every answer here is known before measuring."""
import math, tempfile
from pathlib import Path
import numpy as np, geopandas as gpd, rasterio
from rasterio.transform import from_origin
from shapely.geometry import LineString, Polygon, box
import surface as s

R = 200.0
ARC = LineString([(R * math.cos(a), R * math.sin(a)) for a in np.linspace(0, 1.2, 400)])   # left-hand bend about 0,0


def bend_points(bank, grade=0.0, density=10, noise=0.03, seed=1, crown=0.0):
    """A banked, climbing left-hand bend, 12 m wide. bank: outside higher."""
    g = np.random.default_rng(seed); n = int(density * 12 * ARC.length)
    r = R + g.uniform(-6, 6, n); a = g.uniform(0, 1.2, n)
    z = 50 + bank * (r - R) + grade * a * R - crown * abs(r - R) + g.normal(0, noise, n)
    return np.c_[r * np.cos(a), r * np.sin(a), z]


def mid(rows): return [r for r in rows if 20 < r["distance_m"] < ARC.length - 20]


def test_banking_and_gradient():
    for bank, grade in ((.08, .05), (-.03, -.10), (.32, 0)):
        for r in mid(s.road(ARC, bend_points(bank, grade), 12)):
            assert r["bend"] == "left" and abs(r["radius_m"] - R) < 5, r
            assert abs(r["banking_pct"] - 100 * bank) < .4 and abs(r["gradient_pct"] - 100 * grade) < .4 and r["verdict"] == "good", r

def test_driving_the_other_way():
    for r in mid(s.road(ARC.reverse(), bend_points(.08, .05), 12)):
        assert r["bend"] == "right" and abs(r["banking_pct"] - 8) < .4 and abs(r["gradient_pct"] + 5) < .4, r

def test_doubt_covers_the_error():
    e = [(abs(r["banking_pct"] - 6), r["crossfall_pm"]) for q in range(8) for r in mid(s.road(ARC, bend_points(.06, seed=q, density=2, noise=.06), 12, swing=0))]
    inside = np.mean([a <= b for a, b in e]); assert .9 < inside, inside

def test_crown_is_seen():
    assert all(r["shape"] == "crown" for r in mid(s.road(ARC, bend_points(0, crown=.025), 12)))
    assert all(r["shape"] == "flat across" for r in mid(s.road(ARC, bend_points(.05), 12)))

def test_cars_are_dropped():
    p = bend_points(.05); a = np.arctan2(p[:, 1], p[:, 0]) * R; r = np.hypot(p[:, 0], p[:, 1]) - R
    p[(a % 20 < 4.5) & (abs(r - 3) < .9), 2] += 1.4
    assert all(abs(r["banking_pct"] - 5) < .5 for r in mid(s.road(ARC, p, 12)))

def test_half_seen_or_sparse_is_not_good():
    p = bend_points(.05); r = np.hypot(p[:, 0], p[:, 1])
    assert all(q["verdict"] != "good" and "not seen" in q["why"] for q in mid(s.road(ARC, p[r < R + 1], 12)))
    assert all(q["verdict"] == "none" for q in mid(s.road(ARC, bend_points(.05, density=.1), 12)))

def test_building_on_a_slope_with_a_mast():
    g = np.random.default_rng(3); q = np.c_[g.uniform(-30, 60, 60000), g.uniform(-30, 60, 60000)]
    ground = np.c_[q, 100 + .02 * q[:, 0]]; house, shed, gone = box(0, 0, 20, 12), box(40, 40, 41.5, 41.5), box(-25, 40, -15, 50)
    roof = np.c_[g.uniform(0, 20, 2000), g.uniform(0, 12, 2000), np.full(2000, 109.)]; roof[:3, 2] = 125
    a, b, c = s.buildings([house, shed, gone], np.r_[roof, ground], ground)
    assert abs(a["roof_p70"] - 109) < .01 and 9 < a["height_p70"] < 9.2 and "stands on the roof" in a["why"], a
    assert "too small" in b["why"] and "under 2 m" in c["why"], (b, c)

def test_files_and_refusals():
    with tempfile.TemporaryDirectory() as d:
        d = Path(d); y, x = np.mgrid[0:400, 0:400] * .5
        E, N = 600000., 6200000.
        with rasterio.open(d / "g.tif", "w", driver="GTiff", width=400, height=400, count=1, dtype="float32", crs=2154, nodata=-9999, transform=from_origin(E, N, .5, .5)) as f:
            f.write((10 + .04 * x - .02 * y).astype("float32"), 1)            # up 4% to the east, 2% to the north
        gpd.GeoSeries([LineString([(E + 20, N - 100), (E + 180, N - 100)])], crs=2154).to_crs(4326).to_file(d / "l.geojson")
        crs = s.crs_of(d / "g.tif"); line = s.vector(d / "l.geojson", None, crs).geometry.iloc[0]
        r = s.road(line, s.heights(d / "g.tif", line.buffer(12)), 10)[5]
        assert abs(r["gradient_pct"] - 4) < .1 and abs(r["rise_to_left_pct"] - 2) < .1 and r["bend"] == "straight" and "banking_pct" not in r, r
        with rasterio.open(d / "deg.tif", "w", driver="GTiff", width=9, height=9, count=1, dtype="float32", crs=4326, transform=from_origin(3, 43, .1, .1)) as f: f.write(np.zeros((9, 9), "float32"), 1)
        try: s.crs_of(d / "deg.tif"); assert False
        except SystemExit as e: assert "not in metres" in str(e)

def test_scan_is_read_and_dated():
    try: import laspy
    except ImportError: return print("   (no laspy: scan reading not tested)")
    import contextlib, io
    with tempfile.TemporaryDirectory() as d:
        h = laspy.LasHeader(point_format=6, version="1.4"); h.scales = [.001] * 3; h.offsets = [0, 0, 0]; las = laspy.LasData(h)
        p = bend_points(.05); las.x, las.y, las.z = p.T; las.classification = np.where(np.arange(len(p)) % 4, 2, 5)
        las.gps_time = np.full(len(p), (np.datetime64("2021-05-19T12:00") - np.datetime64("1980-01-06T00:00")).astype("timedelta64[s]").astype(float) - 1e9)
        f = str(Path(d) / "a.las"); las.write(f); out = io.StringIO()
        with contextlib.redirect_stdout(out): s.look(f)
        assert "2021-05-19 to 2021-05-19" in out.getvalue() and "NOT STATED" in out.getvalue() and "class 2" in out.getvalue(), out.getvalue()
        assert abs(len(s.heights(f, ARC.buffer(10), [2])) - len(p) * .75) < 2


if __name__ == "__main__":
    for name, f in list(globals().items()):
        if name.startswith("test_"): f(); print("ok", name)
