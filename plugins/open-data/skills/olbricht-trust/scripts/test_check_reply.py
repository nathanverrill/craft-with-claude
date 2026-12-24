"""Made-up replies with one known fault each. Run: python -m pytest <this file>"""

import datetime
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from check_reply import check, line_stops, main  # noqa: E402

NOW = datetime.datetime(2026, 1, 2, tzinfo=datetime.timezone.utc)
A, B, C, D = ({"lat": 1.0, "lon": 1.0}, {"lat": 1.0, "lon": 2.0}, {"lat": 2.0, "lon": 2.0}, {"lat": 2.0, "lon": 1.0})


def way(i, geometry, nodes, **tags):
    return {"type": "way", "id": i, "nodes": nodes, "geometry": geometry, "tags": tags}


def rel(members, **tags):
    return {"type": "relation", "id": 9, "tags": {"type": "multipolygon", **tags}, "members": members}


def member(i, geometry, role="outer"):
    m = {"type": "way", "ref": i, "role": role}
    return {**m, "geometry": geometry} if geometry else m


def problems(*elements, stamp="2026-01-01T00:00:00Z", **more):
    return check({"osm3s": {"timestamp_osm_base": stamp}, "elements": list(elements), **more}, NOW)["problems"]


SQUARE = way(1, [A, B, C, D, A], [1, 2, 3, 4, 1], building="yes")


def test_whole():
    assert problems(SQUARE) == {}
    assert problems(rel([member(1, [A, B, C]), member(2, [C, D, A])], landuse="grass")) == {}


def test_remark_and_empty():
    got = problems(remark="runtime error: Query timed out")
    assert any("REMARK" in k for k in got) and any("empty" in k for k in got)


def test_age():
    assert any("older" in k for k in problems(SQUARE, stamp="2025-01-01T00:00:00Z"))


def test_cut_and_missing_nodes():
    assert problems(way(2, [A, None], [1, 2], highway="raceway")) == {"way cut at the output box": ["way/2"]}
    bare = {"type": "way", "id": 3, "nodes": [1, 2], "tags": {"highway": "raceway"}}
    assert problems(bare) == {"way without coordinates for all its nodes": ["way/3 (2 of 2)"]}
    assert problems(bare, {"type": "node", "id": 1, **A}, {"type": "node", "id": 2, **B}) == {}


def test_open_outlines():
    assert "area that does not close" in problems(way(4, [A, B, C], [1, 2, 3], building="yes"))
    assert ("outline looks closed, but its ends are two nodes"
            in problems(way(5, [A, B, C, A], [1, 2, 3, 7], building="yes")))
    assert problems(way(6, [A, B, C], [1, 2, 3], highway="raceway")) == {}


def test_relations():
    assert "outer ring does not close" in problems(rel([member(1, [A, B, C])], landuse="grass"))
    assert ("relation with members missing from the reply"
            in problems(rel([member(1, None)], landuse="grass")))
    assert "relation cut at the output box" in problems(rel([member(1, [A, None])], landuse="grass"))
    # equal coordinates, different nodes: closed to the eye, open in the data
    parts = [way(11, [A, B, C], [1, 2, 3]), way(12, [C, D, A], [3, 4, 8])]
    assert "outer ring does not close" in problems(
        *parts, rel([member(11, [A, B, C]), member(12, [C, D, A])], landuse="grass"))


def test_twice():
    again = {**SQUARE, "id": 20}
    assert problems(SQUARE, again) == {"same shape and kind drawn twice": ["way/1 = way/20"]}
    assert problems(SQUARE, SQUARE) == {"same object more than once": ["way/1"]}


def test_loose_ends():
    lap = [way(1, [A, B], [1, 2], highway="raceway"), way(2, [B, C], [2, 3], highway="raceway"),
           way(3, [C, D, A], [3, 4, 1], highway="raceway")]
    pit = way(4, [D, B], [4, 2], highway="raceway")  # joins the lap in the middle of way 3
    assert line_stops(lap + [pit], "highway=raceway") == []
    assert [n for n, _, _ in line_stops(lap[:2], "highway=raceway")] == [1, 3]
    assert line_stops(lap[:2], "highway=service") == []


def test_not_a_reply(tmp_path, capsys):
    page = tmp_path / "x.json"
    page.write_text("# 502 Gateway Timeout\nat capacity")
    assert main([str(page)]) == 2
    assert "502" in capsys.readouterr().out
