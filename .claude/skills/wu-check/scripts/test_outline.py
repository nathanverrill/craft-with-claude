"""Run with the GIS environment: <python with rasterio and shapely> .claude/skills/wu-check/scripts/test_outline.py"""
import contextlib, io, json, tempfile
from pathlib import Path
import numpy as np, rasterio
from rasterio.features import rasterize
from rasterio.transform import from_origin
from shapely import affinity
from shapely.geometry import LineString, Point, Polygon, box, shape
import outline as t

E, N, CRS = 500000.0, 5000000.0, "EPSG:32632"          # 9 degrees east, 45 north


def said(fn, *a, **k):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        r = fn(*a, **k)
    return r, out.getvalue()


def tif(d, name, a, cell=0.5):
    f = str(Path(d) / name); a = np.atleast_3d(a)
    with rasterio.open(f, "w", driver="GTiff", height=a.shape[0], width=a.shape[1], count=a.shape[2], dtype=a.dtype, crs=CRS, transform=from_origin(E, N, cell, cell)) as r:
        r.write(np.moveaxis(a, -1, 0))
    return f


def layer(d, name, shapes):
    f = str(Path(d) / name); said(t.write, f, [t.feature(g, {}, CRS) for g in shapes]); return f


def metres(f):
    go = t.mover(4326, CRS); return [go(g) for g in t.load(f)]


def test_pixels_land_in_place(d):
    im = tif(d, "i.tif", np.zeros((100, 100, 3), "uint8")); o = str(Path(d) / "o.geojson")
    tr = Path(d) / "t.json"; tr.write_text(json.dumps({"properties": {"source": "x"}, "features": [
        {"kind": "polygon", "pixels": [[10, 20], [30, 20], [30, 60], [10, 60]], "holes": [[[15, 30], [20, 30], [20, 40], [15, 40]]], "properties": {"class": "building"}},
        {"kind": "line", "pixels": [[0, 0], [100, 100]]}, {"kind": "point", "pixels": [[50, 50]]}]}))
    _, s = said(t.from_pixels, str(tr), o, t.Frame(im)); g = metres(o)
    want = Polygon([(E + 5, N - 10), (E + 15, N - 10), (E + 15, N - 30), (E + 5, N - 30)])
    assert "0.50 m" in s and "FAULT" not in s, s
    assert Polygon(g[0].exterior).symmetric_difference(want).area < 0.5 and len(g[0].interiors) == 1
    assert g[2].distance(Point(E + 25, N - 25)) < 0.02
    first = json.loads(Path(o).read_text())["features"][0]
    assert first["properties"] == {"source": "x", "class": "building"} and 8.9 < first["geometry"]["coordinates"][0][0][0] < 9.1

def test_screenshot_by_control_points(d):
    back = t.mover(CRS, 4326); pts = []
    for c, r in ((0, 0), (800, 0), (800, 600), (0, 600), (400, 300)):
        lon, lat = back(Point(E + c * 0.3, N - r * 0.3)).coords[0]; pts.append([c, r, lon, lat])
    f = Path(d) / "g.json"; f.write_text(json.dumps(pts)); fr = t.Frame(None, str(f))
    assert "RMS 0.00" in fr.note and abs(fr.pixel_size() - 0.3) < 1e-3
    pts[1][2] += 0.0005; f.write_text(json.dumps(pts)); assert "RMS 0.0" not in t.Frame(None, str(f)).note

def test_mask_cleaned_and_squared(d):
    house = affinity.rotate(Polygon([(0, 0), (20, 0), (20, 10), (12, 10), (12, 16), (0, 16)]), 25); house = affinity.translate(house, E + 20, N - 40)
    a = rasterize([(house, 1), (box(E + 60, N - 11, E + 61, N - 10), 1)], out_shape=(160, 160), transform=from_origin(E, N, .5, .5)).astype("uint8")
    m, o = tif(d, "m.tif", a), str(Path(d) / "o.geojson")
    _, s = said(t.from_mask, m, o, min_area=10, simplify=0.8, squared=True); g = metres(o)
    assert "1 too small" in s and "1 squared" in s and len(g) == 1, s
    assert len(g[0].exterior.coords) == 7, len(g[0].exterior.coords)
    p = np.array(g[0].exterior.coords); v = np.diff(p, axis=0); v /= np.hypot(*v.T)[:, None]
    assert max(abs((v * np.roll(v, 1, axis=0)).sum(1))) < 0.01
    assert g[0].intersection(house).area / g[0].union(house).area > 0.95

def test_threshold_and_holes(d):
    a = np.zeros((60, 60), "float32"); a[10:50, 10:50] = .9; a[20:22, 20:22] = .1; a[30:40, 30:40] = .1; a[0:5, 0:5] = .4
    o = str(Path(d) / "o.geojson"); said(t.from_mask, tif(d, "m.tif", a), o, threshold=.5, fill_holes=5); g = metres(o)
    assert len(g) == 1 and len(g[0].interiors) == 1 and abs(g[0].area - (400 - 25)) < 1, g

def test_round_things_stay_round(d):
    assert t.square(Point(E, N).buffer(10)) is None

def test_check_finds_each_fault(d):
    ring = [[9, 45], [9.1, 45], [9.1, 45.1], [9, 45.1], [9, 45]]
    fc = lambda *c, **k: {"type": "FeatureCollection", "features": [{"type": "Feature", "properties": {}, "geometry": {"type": "Polygon", "coordinates": x}} for x in c], **k}
    assert t.faults(fc([ring])) == []
    for bad, word in ((fc([ring[::-1]]), "direction"), (fc([ring[:-1]]), "not closed"), (fc([ring], crs={}), "'crs'"), (fc([ring], [ring]), "duplicate"),
                      (fc([[[E, N], [E + 9, N], [E + 9, N + 9], [E, N]]]), "metres"), (fc([[[9, 45], [9.1, 45.1], [9.1, 45], [9, 45.2], [9, 45]]]), "FAULT"),
                      (fc([[[179, 0], [-179, 0], [-179, 1], [179, 1], [179, 0]]]), "antimeridian")):
        assert any(word in x for x in t.faults(bad)), (word, t.faults(bad))

def test_score_polygons(d):
    truth = [box(E + 30 * i, N, E + 30 * i + 10, N + 10) for i in range(4)]
    made = [affinity.translate(truth[0], 1, 0), truth[1], box(E + 60, N, E + 65, N + 10), box(E + 65, N, E + 70, N + 10), box(E, N + 50, E + 5, N + 55)]
    r, s = said(t.score, layer(d, "a.geojson", made), layer(d, "b.geojson", truth), .6)
    assert (r["matched"], r["split"], r["merged"], r["missed"]) == (2, 1, 0, [2, 3]) and abs(r["precision"] - .4) < 1e-9, s
    assert abs(r["east_m"] - .5) < .05 and abs(r["mean_iou"] - (9 / 11 + 1) / 2) < .01, s

def test_score_lines(d):
    a, b = LineString([(E, N + 1), (E + 50, N + 1), (E + 50, N + 51)]), LineString([(E, N), (E + 100, N)])
    r, s = said(t.score, layer(d, "a.geojson", [a]), layer(d, "b.geojson", [b]), near=2)
    assert abs(r["complete"] - .517) < .02 and abs(r["correct"] - .51) < .02 and .9 < r["rms_m"] < 1.2, s

def test_pictures(d):
    im = tif(d, "i.tif", np.full((100, 100, 3), 90, "uint8")); lay = layer(d, "a.geojson", [box(E + 5, N - 30, E + 15, N - 10)])
    from PIL import Image
    o = str(Path(d) / "o.png"); said(t.draw, im, lay, o, t.Frame(im), None, 2)
    assert Image.open(o).getpixel((20, 80)) == (255, 0, 80)
    said(t.ruler, im, o, [40, 40, 50, 30], 4); assert Image.open(o).size == (200, 120) and Image.open(o).getpixel((80, 60)) == (255, 255, 0)


def test_overlaps_and_light(d):
    import json
    g = lambda *b: json.loads(Path(layer(d, "v.geojson", list(b))).read_text())
    assert t.overlaps(g(box(E, N, E + 10, N + 10), box(E + 10, N, E + 20, N + 10))) == []
    assert "0 and 1 by 20.0 m2" in t.overlaps(g(box(E, N, E + 10, N + 10), box(E + 8, N, E + 20, N + 10)))[0]
    from PIL import Image
    im = Image.new("RGB", (2, 2), (40, 40, 40))
    assert t.lighter(im, 1) is im and t.lighter(im, 2).getpixel((0, 0))[0] == 101


if __name__ == "__main__":
    for k, f in list(globals().items()):
        if k.startswith("test_"):
            with tempfile.TemporaryDirectory() as d:
                f(d); print("ok", k)
