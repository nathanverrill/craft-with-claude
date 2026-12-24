"""Made-up shapes with known answers."""
import json
import math
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
from check_outline import check, main  # noqa: E402

# One minute of latitude at the equator is 1842.9 m, of longitude 1855.3 m (WGS 84).
M = 1 / 60
BOX = [[0, 0], [M, 0], [M, M], [0, M], [0, 0]]  # anti-clockwise
ROUND = 2 * (1842.9 + 1855.3)


def test_length_and_direction_of_a_known_box():
    m, faults = check(BOX, stated=ROUND, direction="ccw")
    assert faults == [] and abs(m["length"] - ROUND) < 1 and m["direction"] == "ccw"


def test_length_far_north():
    # at 60 degrees a degree of longitude is 55 800 m, of latitude 111 412 m
    box = [[10, 59.995], [10.01, 59.995], [10.01, 60.005], [10, 60.005], [10, 59.995]]
    assert abs(check(box)[0]["length"] - 2 * (558.00 + 1114.12)) < 0.5


def test_backwards_is_seen():
    assert "turn the points round" in check(BOX[::-1], direction="ccw")[1][0]


def test_open_line_and_wrong_length_are_seen():
    _, faults = check(BOX[:-1], stated=ROUND * 0.96)
    assert faults[0].startswith("not closed: 1843 m") and "+4.2%" in faults[1]


def test_figure_of_eight_has_no_direction():
    eight = [[0, 0], [M, M], [M, 0], [0, M], [0, 0]]
    m, faults = check(eight, direction="cw")
    assert m["crossings"] == 1 and m["direction"] is None and "crosses itself" in faults[0]


def test_exchanged_axes_are_seen():
    assert "exchanged" in check([[1, 100], [1, 101], [2, 101], [1, 100]])[1][0]


def test_repeated_point_is_seen():
    assert check([BOX[0]] + BOX)[1] == ["1 repeated points"]


def test_file_is_read(tmp_path, capsys):
    f = tmp_path / "a.geojson"
    f.write_text(json.dumps({"type": "FeatureCollection", "features": [
        {"type": "Feature", "properties": {"id": "made-up", "length": round(ROUND)},
         "geometry": {"type": "LineString", "coordinates": BOX}}]}))
    assert main([str(f)]) == 0 and "made-up: 5 points" in capsys.readouterr().out
    assert math.isclose(M, 1 / 60)
