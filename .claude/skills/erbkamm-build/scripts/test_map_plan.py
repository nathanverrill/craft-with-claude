"""Run: app/.venv/bin/python -m pytest -q .claude/skills/erbkamm-build/scripts/test_map_plan.py"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import map_plan as m  # noqa: E402

F = m.Frame(50.0, 6.0)


def at(x, z):  # the point of the map that lands on world position (x, z)
    return [50.0 - z / m.M_PER_DEG, 6.0 + x / F.east]


def square(x, z, side, **tags):
    pts = [at(x, z), at(x + side, z), at(x + side, z + side), at(x, z + side), at(x, z)]
    return {"kind": "way", "id": x * 1000 + z, "tags": {k.replace("__", ":"): v for k, v in tags.items()}, "points": pts}


def test_square_covers_its_cells():
    got = m.cells(F, square(10, 20, 5))
    assert got == {(x, z) for x in range(10, 15) for z in range(20, 25)}


def test_agrees_with_the_bridge_footprint():
    tri = {"kind": "way", "id": 1, "tags": {}, "points": [at(0.3, 0.2), at(30.7, 8.1), at(11.2, 25.6), at(0.3, 0.2)]}
    from bridge.geo import footprint
    assert m.cells(F, tri) == footprint(F, tri["points"])


def test_split_boundary_joins_whatever_way_round_and_keeps_its_hole():
    a, b, c, d = at(0, 0), at(20, 0), at(20, 20), at(0, 20)
    hole = square(5, 5, 4)["points"]
    rel = {"kind": "relation", "id": 7, "tags": {}, "rings": [[a, b, c], [a, d, c], hole], "roles": ["outer", "outer", "inner"]}
    assert not m.rings_of(rel)[2]
    assert len(m.cells(F, rel)) == 400 - 16
    rel["roles"] = ["", "", ""]  # roles left blank on the map
    assert len(m.cells(F, rel)) == 400 - 16


def test_open_boundary_is_reported_not_filled():
    rel = {"kind": "relation", "id": 7, "tags": {"natural": "wood"}, "rings": [[at(0, 0), at(20, 0), at(20, 20)]], "roles": ["outer"]}
    assert m.cells(F, rel) == set() and len(m.rings_of(rel)[2]) == 1
    assert "does not close" in "\n".join(m.audit({"bbox": [50, 6, 50.01, 6.01], "features": [rel]}))


def test_first_claim_wins_and_small_areas_beat_large():
    road = {"kind": "way", "id": 3, "tags": {"highway": "residential", "width": "4"}, "points": [at(0, 50), at(100, 50)]}
    bridge = {"kind": "way", "id": 4, "tags": {"highway": "primary", "bridge": "yes"}, "points": [at(50, 0), at(50, 100)]}
    house, meadow = square(20, 45, 10, building="house"), square(0, 0, 100, landuse="meadow")
    lawn = square(60, 60, 10, leisure="garden")
    for order in ([road, house, meadow, lawn, bridge], [lawn, meadow, bridge, house, road]):
        got = m.claims(order, F, (0, 0, 99, 99))
        assert got[25, 50] == ("building", house["id"])
        assert got[5, 50] == ("highway", 3)
        assert got[65, 65] == ("ground", lawn["id"])
        assert got[50, 20] == ("ground", meadow["id"])  # the bridge claims no ground


def test_two_tiles_agree_with_one():
    fs = [square(3, 3, 50, landuse="grass"), square(30, 10, 12, building="yes")]
    left, right = m.claims(fs, F, (0, 0, 31, 63)), m.claims(fs, F, (32, 0, 63, 63))
    assert {**left, **right} == m.claims(fs, F, (0, 0, 63, 63))


def test_road_width_sources():
    assert m.road_width({"highway": "primary", "width": "9.5"}) == (9.5, "mapped")
    assert m.road_width({"highway": "primary", "lanes": "4"}) == (13.0, "lanes")
    assert m.road_width({"highway": "service"}) == (5, "class")


def test_storeys_mapped_then_around_then_the_same_guess():
    plain = square(0, 0, 10, building="house")
    near = [square(15 * i, 20, 10, building="house", building__levels=n) for i, n in enumerate(["4", "5", "4"])]
    assert m.storeys(near[1], near) == (5, "mapped")
    assert m.storeys(plain, [plain] + near) == (4, "around")
    assert m.storeys(plain, []) == m.storeys(plain, []) and m.storeys(plain, [])[1] == "guess"
    assert m.storeys(square(0, 0, 10, building="yes", height="12"), near) == (None, "height")


def test_parts_cover_the_outline():
    part = {**square(0, 0, 10), "tags": {"building:part": "yes"}}
    assert m.parts_cover(square(0, 0, 20, building="church"), [part], F) == 0.25


def test_levels():
    assert m.level_of({"layer": "-1"}) == "below" and m.level_of({"bridge": "yes"}) == "above"
    assert m.level_of({"tunnel": "building_passage"}) == "ground" and m.level_of({"layer": "0"}) == "ground"
