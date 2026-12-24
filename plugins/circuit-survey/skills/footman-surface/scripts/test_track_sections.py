"""Run with a Python that has GeoPandas and rasterio: <python> test_track_sections.py"""
import contextlib
import io
import tempfile
from pathlib import Path

import geopandas as gpd
import numpy as np
import rasterio
from rasterio.transform import from_origin
from shapely.geometry import LineString, Point

import track_sections as ts

PX = 0.1
near = lambda a, b, tol: abs(a - b) <= tol
T = from_origin(0, 40, PX, PX)
X, Y = np.meshgrid(np.arange(1000) * PX + PX / 2, 40 - np.arange(400) * PX - PX / 2)
LINE = LineString([(5, 20), (95, 20)])  # heading east, so left is north (+y)


def road(slope=0.0, grade=0.0, crown=0.0, half=6.0):
    v = Y - 20
    return 10 + grade * X + slope * v + crown * (1 - (v / half) ** 2)


def test_slope_grade_and_crown_come_back():
    rows, *_ = ts.survey(road(0.03, 0.05, 0.04), T, LINE, 12)
    for r in rows[2:-2]:
        assert near(r["cross_slope_pct"], 3, 0.02)
        assert near(r["grade_pct"], 5, 0.02)
        assert near(r["crown_m"], 0.04, 0.001)


def test_reversed_line_flips_the_signs():
    rows, *_ = ts.survey(road(0.03, 0.05), T, LineString(LINE.coords[::-1]), 12)
    assert near(rows[5]["cross_slope_pct"], -3, 0.02)
    assert near(rows[5]["grade_pct"], -5, 0.02)


def test_spike_is_found_and_does_not_tilt_the_road():
    z = road(0.02)
    z[(abs(X - 45) < 0.3) & (abs(Y - 24) < 0.3)] += 0.5
    r = ts.survey(z, T, LINE, 12)[0][8]
    assert r["distance"] == 40 and "+4.0" in r["spikes"].split()
    assert near(r["cross_slope_pct"], 2, 0.05)


def test_hole_is_counted_not_filled():
    z = road()
    z[(abs(X - 45) < 1) & (Y > 23)] = np.nan
    r = ts.survey(z, T, LINE, 12)[0][8]
    assert 20 < r["hole_pct"] < 30


def test_corner_lean_on_a_ring():
    # Anticlockwise ring, radius 15: the inside is on the left.
    ring = LineString(list(Point(50, 20).buffer(15, 64).exterior.coords)[::-1])
    rise = np.hypot(X - 50, Y - 20) * 0.05
    rows, *_ = ts.survey(rise, T, ring, 6)
    assert {r["corner"] for r in rows} == {"banked"}
    rows, *_ = ts.survey(-rise, T, ring, 6)
    assert {r["corner"] for r in rows} == {"off-camber"}


def test_short_wave_keeps_bumps_and_drops_hills():
    s = np.arange(0, 90, 0.1)
    assert np.nanmax(abs(ts.short_wave(5 + 0.05 * s + 0.001 * s ** 2, 0.1, 5))) < 1e-6
    b = ts.short_wave(0.01 * np.sin(2 * np.pi * s / 1.0), 0.1, 5)
    assert near(np.nanstd(b), 0.01 / 2 ** 0.5, 0.0008)


def said(*args):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        ts.main(list(args))
    return out.getvalue()


def write(tmp_path, z, crs="EPSG:32631"):
    tif, gpkg = tmp_path / "z.tif", tmp_path / "l.gpkg"
    with rasterio.open(tif, "w", driver="GTiff", height=400, width=1000, count=1,
                       dtype="float64", crs=crs, transform=T, nodata=-9999) as d:
        d.write(np.nan_to_num(z, nan=-9999), 1)
    gpd.GeoDataFrame(geometry=[LINE], crs="EPSG:32631").to_file(gpkg)
    return str(tif), str(gpkg)


def test_noise_is_not_called_bumps(tmp_path):
    z = road() + np.random.default_rng(1).normal(0, 0.02, X.shape)
    tif, gpkg = write(tmp_path, z)
    t = said(tif, gpkg, "--width", "12", "--noise", "0.02", "--csv", str(tmp_path / "o.csv"),
             "--png", str(tmp_path / "o.png"))
    assert "not bumps" in t, t
    assert (tmp_path / "o.png").stat().st_size > 5000
    assert (tmp_path / "o.csv").read_text().startswith("distance")
    wave = road() + 0.05 * np.sin(2 * np.pi * X / 2)
    tif, gpkg = write(tmp_path, wave)
    assert "above the data's noise" in said(tif, gpkg, "--width", "12", "--noise", "0.02")


def test_degrees_are_refused(tmp_path):
    tif, gpkg = write(tmp_path, road(), "EPSG:4326")
    try:
        said(tif, gpkg, "--width", "12")
    except SystemExit as e:
        assert "projected" in str(e)
    else:
        raise AssertionError("degrees were accepted")


if __name__ == "__main__":
    tests = [(k, v) for k, v in dict(globals()).items() if k.startswith("test_")]
    for name, test in tests:
        with tempfile.TemporaryDirectory() as d:
            test(Path(d)) if test.__code__.co_argcount else test()
        print("ok", name)
    print(len(tests), "passed")
