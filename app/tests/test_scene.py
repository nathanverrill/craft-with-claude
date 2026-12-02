import pytest

from generators import scene
from tests.test_parts import site

POND = {"name": "pond", "passes": [
    {"steps": [{"op": "mask", "name": "pond", "auto": "pond"}, {"op": "grade", "around": "pond"},
               {"op": "water", "mask": "pond", "zones": [{"near": "trees", "palette": ["green_concrete"]}]}]},
    {"steps": [{"op": "bridge", "across": "pond"}, {"op": "willows", "near": "pond", "count": 3}]},
    {"steps": [{"op": "lily_pads", "mask": "pond"}, {"op": "reeds", "along": "pond"},
               {"op": "flowers", "near": "pond"}, {"op": "ground_cover", "near": "pond"}]}]}


def test_a_pond_scene_becomes_checked_commands_with_its_water_held():
    s = scene.Scene(POND, site()).run()
    blocks = set(s.cv.cells().values())
    assert {"water", "lily_pad", "green_concrete"} <= blocks
    assert s.cv.leaks() == [] and len(s.trees) == 3 and s.bridges
    assert len(s.commands(1)) < len(s.commands())


def test_mistakes_are_explained():
    with pytest.raises(scene.SceneError, match="unknown op 'lake'"):
        scene.render({"passes": [{"steps": [{"op": "lake"}]}]}, site())
    with pytest.raises(scene.SceneError, match="no mask named 'pond'"):
        scene.render({"passes": [{"steps": [{"op": "grade", "around": "pond"}]}]}, site())
    with pytest.raises(scene.SceneError, match="settings"):
        scene.render({"passes": [{"steps": [{"op": "mask", "name": "a", "box": [0, 0, 1]}]}]}, site())


def test_surface_repaints_in_place_and_boxes_stand_on_the_ground():
    sc = {"passes": [{"steps": [
        {"op": "mask", "name": "all", "box": [-5, 5, 5, 15]},
        {"op": "surface", "where": "all", "palette": ["sand", "end_stone"]},
        {"op": "boxes", "on": [0, 20], "lines": ["0 0 0 2 2 2 white_wool hollow"]}]}]}
    s = scene.Scene(sc, site(40, 40)).run()
    cells = s.cv.cells()
    g = s.cv.ground[(0, 10)]
    assert cells[s.cv.world(0, g, 10)] in ("sand", "end_stone")
    base = s.cv.ground[(0, 20)]
    assert cells[s.cv.world(1, base + 2, 21)] == "air"          # hollow inside
    assert cells[s.cv.world(0, base + 1, 20)] == "white_wool"   # walls stand on the ground
