"""Run with: python3 -m pytest test_circuit_check.py"""
import math

import pytest

import circuit_check as cc


def stadium(straight=1000.0, radius=100.0, width=15.0, height=None):
    """Anti-clockwise: along the bottom from x=0, then two half circles."""
    pts = [(x, 0.0) for x in range(0, int(straight), 10)]
    turn = [math.pi * i / 60 for i in range(60)]
    pts += [(straight + radius * math.sin(a), radius - radius * math.cos(a)) for a in turn]
    pts += [(straight - x, 2 * radius) for x in range(0, int(straight), 10)]
    pts += [(-radius * math.sin(a), radius + radius * math.cos(a)) for a in turn]
    return [(x, y, None if height is None else height(x), width) for x, y in pts]


def result(r, name):
    return next(c["result"] for c in r["checks"] if c["check"] == name)


def test_length_corners_and_direction():
    r = cc.analyse(stadium())
    assert r["length_m"] == pytest.approx(2000 + 200 * math.pi, abs=5)
    assert (r["corners"], r["left"], r["direction"]) == (2, 2, "anti-clockwise")
    assert r["corner_table"][0]["min_radius_m"] == pytest.approx(100, abs=8)
    assert r["corner_table"][0]["turns_deg"] == pytest.approx(180, abs=8)
    assert r["longest_straight_m"] == pytest.approx(1000, abs=30)


def test_rule_figures_flag_short_lap_long_straight_and_narrow_track():
    r = cc.analyse(stadium())
    assert result(r, "lap length") == "LOOK"
    assert result(r, "least width") == "ok"
    r = cc.analyse(stadium(straight=2300, width=11))
    assert result(r, "lap length") == "ok"
    assert result(r, "longest straight") == "LOOK"
    assert result(r, "least width") == "LOOK"


def test_start_moves_the_first_corner():
    near = cc.analyse(stadium(), start=900)
    assert result(near, "start line to first corner") == "LOOK"
    assert result(cc.analyse(stadium()), "start line to first corner") == "ok"


def test_tighter_corner_is_slower_and_a_passing_candidate():
    tight = cc.analyse(stadium(radius=20))["corner_table"][0]
    open_ = cc.analyse(stadium(radius=200))["corner_table"][0]
    assert tight["to_kmh"] < open_["to_kmh"]
    assert tight["passing_candidate"] and not open_["passing_candidate"]


def test_height_gives_gradient_and_grid_check():
    r = cc.analyse(stadium(height=lambda x: 0.05 * x))
    assert r["steepest_up_pct"] == pytest.approx(5, abs=0.3)
    assert r["height_range_m"] == pytest.approx(60, abs=3)
    assert result(r, "grid gradient") == "LOOK"


def test_figure_of_eight_reports_its_crossing():
    pts = [(500 * math.sin(a), 250 * math.sin(2 * a), None, None)
           for a in (2 * math.pi * i / 400 + 0.003 for i in range(400))]
    r = cc.analyse(pts)
    assert len(r["crossings_m"]) == 1
    assert result(r, "crosses itself") == "LOOK"
    assert result(r, "widths") == "not measured"


def test_reads_both_header_styles_and_refuses_bad_files(tmp_path):
    f = tmp_path / "t.csv"
    rows = "\n".join(f"{x},{y},6,7" for x, y, _, _ in stadium())
    f.write_text("# x_m,y_m,w_tr_right_m,w_tr_left_m\n" + rows)
    assert cc.read(f)[0] == (0.0, 0.0, None, 13.0)
    assert cc.main([str(f)]) == 0
    f.write_text("lon,lat\n1,2\n")
    assert cc.main([str(f)]) == 2
    f.write_text("x,y\n1,nan\n")
    assert cc.main([str(f)]) == 2


def test_braking_is_measured_from_the_approach_not_a_ripple_in_the_corner():
    wobble = [(x + 0.4 * math.sin(i), y, z, w) for i, (x, y, z, w) in enumerate(stadium(radius=60))]
    for c in cc.analyse(wobble)["corner_table"]:
        assert c["from_kmh"] > 280 and c["braking_m"] > 50


def test_road_car_is_slower_and_close_parts_are_reported():
    f1, road = cc.analyse(stadium(radius=60)), cc.analyse(stadium(radius=60), car="road")
    assert road["rough_lap_s"] > f1["rough_lap_s"]
    assert road["rough_top_kmh"] < 290
    assert f1["least_gap_m"][0] == pytest.approx(120, abs=3)
