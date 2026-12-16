"""Splicing a corrected stretch into a lap's centre line (bridge/reroute.py)."""
import json

import pytest

from bridge import reroute


def square():
    pts = [(float(x), 0.0) for x in range(0, 100)]
    pts += [(100.0, float(z)) for z in range(0, 100)]
    pts += [(float(x), 100.0) for x in range(100, 0, -1)]
    pts += [(0.0, float(z)) for z in range(100, 0, -1)]
    return pts


def test_the_stretch_replaces_the_run_between_its_ends():
    pts = square()
    detour = [(20.0, 0.0), (30.0, -20.0), (40.0, -20.0), (50.0, 0.0)]
    out = reroute.splice_one(pts, detour)
    assert out[:20] == pts[:20]
    assert out[20:24] == detour
    assert out[24:] == pts[51:]


def test_the_start_and_direction_stay():
    pts = square()
    out = reroute.splice_one(pts, [(150 / 2, 0.0), (80.0, -5.0), (85.0, 0.0)])
    assert out[0] == pts[0] and out[-1] == pts[-1]


def test_ends_far_from_the_lap_are_refused():
    with pytest.raises(ValueError):
        reroute.splice_one(square(), [(20.0, 30.0), (50.0, 0.0)])


def test_a_stretch_across_the_start_is_refused():
    with pytest.raises(ValueError):
        reroute.splice_one(square(), [(0.0, 50.0), (20.0, 0.0)])


def test_no_file_leaves_the_line(tmp_path):
    pts = square()
    assert reroute.splice(pts, "nowhere", app=tmp_path) == pts


def test_stretches_are_read_from_the_build_folder(tmp_path):
    (tmp_path / "builds" / "x").mkdir(parents=True)
    detour = [[20.0, 0.0], [35.0, -10.0], [50.0, 0.0]]
    (tmp_path / "builds" / "x" / "reroute.json").write_text(json.dumps({"stretches": [{"points": detour}]}))
    out = reroute.splice(square(), "x", app=tmp_path)
    assert (35.0, -10.0) in out and (30.0, 0.0) not in out


def test_densify_keeps_the_shape():
    pts = [(0.0, 0.0), (10.0, 0.0), (10.0, 5.0)]
    d = reroute.densify(pts, 1.0)
    assert d[0] == pts[0] and d[-1] == pts[-1] and (10.0, 0.0) in d
    assert len(d) == 16 and all(z == 0.0 for x, z in d if x < 10)


def test_ends_between_sparse_points_are_found(tmp_path):
    (tmp_path / "builds" / "x").mkdir(parents=True)
    sparse = [(0.0, 0.0), (100.0, 0.0), (100.0, 100.0), (0.0, 100.0)]
    detour = [[33.0, 0.0], [50.0, -10.0], [67.0, 0.0]]
    (tmp_path / "builds" / "x" / "reroute.json").write_text(json.dumps({"stretches": [{"points": detour}]}))
    out = reroute.splice(sparse, "x", app=tmp_path)
    assert (50.0, -10.0) in out and out[0] == (0.0, 0.0)
