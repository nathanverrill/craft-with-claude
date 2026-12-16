"""Reading a circuit's simulation pack (bridge/simtrack.py)."""
import json
import math

import pytest

from bridge.simtrack import Track


@pytest.fixture
def pack(tmp_path):
    d = tmp_path / "ring"
    d.mkdir()
    n = 100                                   # a 100 m square-ish lap: a circle of radius 100/(2*pi)
    r = n / (2 * math.pi)
    lines = ["s,x,z,y,speed_kmh"]
    for s in range(n):
        a = 2 * math.pi * s / n
        speed = "" if s == 50 else str(100 + s)
        lines.append(f"{s},{r * math.cos(a):.4f},{r * math.sin(a):.4f},{63 + s / 10},{speed}")
    (d / "track.csv").write_text("\n".join(lines) + "\n")
    (d / "track.json").write_text(json.dumps({"corners": [{"number": 1, "s": 10}, {"number": 2, "s": 90}],
                                              "timing_lines": {"control": {"s": 0}}}))
    return Track.load("ring", root=tmp_path)


def test_length_and_interpolation(pack):
    assert pack.length == 100
    x, y, z = pack.at(10.5)
    a, b = pack.rows[10], pack.rows[11]
    assert x == pytest.approx((a["x"] + b["x"]) / 2) and y == pytest.approx(64.05)
    assert pack.value("speed_kmh", 20.25) == pytest.approx(120.25)


def test_distance_wraps_round_the_lap(pack):
    assert pack.at(105) == pack.at(5)


def test_unknown_values_are_not_invented(pack):
    assert pack.value("speed_kmh", 50.0) is None


def test_nearest_distance_of_a_point(pack):
    x, _, z = pack.at(37)
    s, off = pack.s_of(x + 0.1, z)
    assert s == 37 and off < 0.2


def test_facts_and_corners(pack):
    assert pack.timing_lines["control"]["s"] == 0
    assert pack.corner_at(97)["number"] == 2 and pack.corner_at(4)["number"] == 1


def test_a_missing_pack_says_how_to_make_it(tmp_path):
    with pytest.raises(FileNotFoundError, match="sim_pack.py"):
        Track.load("nowhere", root=tmp_path)
