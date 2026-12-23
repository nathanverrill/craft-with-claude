"""Run with the GIS environment: <python with GeoPandas> .claude/skills/gis-check/scripts/test_gis_check.py"""
import contextlib, io, tempfile
from pathlib import Path
import geopandas as gpd, numpy as np, rasterio
from rasterio.transform import from_origin
from shapely.affinity import translate
from shapely.geometry import Polygon, box
import gis_check as c

E, N = 1771000.0, 3157100.0          # a place in the south of France, EPSG:3944


def said(fn, *a):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        bad = fn(*a)
    return bad, out.getvalue()


def boxes(k=4):
    return [box(E + 30 * i, N, E + 30 * i + 10, N + 10 + i) for i in range(k)]


def save(d, name, shapes, crs=3944, **kw):
    f = str(Path(d) / name); gpd.GeoDataFrame({"id": range(len(shapes))}, geometry=shapes, crs=crs).to_file(f, **kw); return f


def test_clean_layer_passes(d):
    bad, t = said(c.look, [save(d, "a.gpkg", boxes())]); assert not bad and "no fault" in t, t

def test_invalid_and_duplicate(d):
    b = boxes(); bow = Polygon([(E, N), (E + 9, N + 9), (E + 9, N), (E, N + 9)])
    bad, t = said(c.look, [save(d, "a.gpkg", b + [b[0], bow])]); assert bad and "1 invalid" in t and "1 exact duplicate" in t, t

def test_specks_and_repeats_are_noted(d):
    rep = Polygon([(E, N), (E, N), (E + 9, N), (E + 9, N + 9)])
    bad, t = said(c.look, [save(d, "a.gpkg", [rep, box(E + 50, N, E + 50.5, N + .5)])]); assert not bad and "1 repeated points" in t and "1 polygon pieces under" in t, t

def test_wrong_label(d):
    g = gpd.GeoSeries(boxes(), crs=3944).to_crs(2154)
    bad, t = said(c.look, [save(d, "a.gpkg", list(g), crs=3944)]); assert bad and "outside this CRS's area" in t, t

def test_metres_labelled_degrees(d):
    bad, t = said(c.look, [save(d, "a.gpkg", boxes(), crs=4326)]); assert bad and "not degrees" in t, t

def test_undeclared_nodata(d):
    a = np.full((50, 50), 12.0, "float32"); a[:5, :5] = -9999
    for nodata, want in ((None, True), (-9999, False)):
        f = str(Path(d) / f"{want}.tif")
        with rasterio.open(f, "w", driver="GTiff", width=50, height=50, count=1, dtype="float32", crs=3944, nodata=nodata, transform=from_origin(E, N, 1, 1)) as r:
            r.write(a, 1)
        bad, t = said(c.look, [f]); assert bad == want, t

def test_ballpark_height_is_refused(d):
    bad, t = said(c.convert, "EPSG:4979", "EPSG:2154", 3.88, 43.61); assert bad and "no height system" in t, t

def test_plain_conversion_is_fine(d):
    bad, t = said(c.convert, "EPSG:4326", "EPSG:3944", 3.88, 43.61); assert not bad, t

def test_shift(d):
    a, b = save(d, "a.gpkg", boxes()), save(d, "b.gpkg", [translate(x, 1.5, -.5) for x in boxes()])
    bad, t = said(c.shift, a, b, "id", "EPSG:3944"); assert "+1.500 m east and -0.500 m north" in t, t


if __name__ == "__main__":
    tests = [(k, v) for k, v in dict(globals()).items() if k.startswith("test_")]
    for k, v in tests:
        with tempfile.TemporaryDirectory() as d:
            v(d)
        print("ok", k)
    print(len(tests), "passed")
