"""The frozen review views (docs/review-loop-plan.md step 1): every critic sees the same shots, the
render set names its baseline by hash, and the review figures read a slab as half a block."""
import json
from pathlib import Path

from bridge import render
from generators.circuit.review_figures import surface, top_height

SET = Path(__file__).resolve().parents[1] / "generators" / "circuits" / "monaco05" / "review_cameras.json"


def test_monaco_review_set_is_whole():
    shots = json.loads(SET.read_text())["shots"]
    assert 8 <= len(shots) <= 12
    names = [s["name"] for s in shots]
    assert len(set(names)) == len(names)
    for s in shots:
        for key in ("x", "y", "z", "yaw", "pitch", "fov", "sun_azimuth_deg", "sun_altitude_deg"):
            assert isinstance(s[key], (int, float)), (s["name"], key)
    # one light for the whole set, so a change between rounds is the world's, not the sun's
    assert len({(s["sun_azimuth_deg"], s["sun_altitude_deg"]) for s in shots}) == 1


def test_set_manifest_names_the_baseline(tmp_path):
    cam = tmp_path / "set.json"
    cam.write_text(json.dumps({"shots": [{"name": "a"}]}))
    one = render.set_manifest(cam, [{"name": "a"}], (480, 270), 16, {})
    cam.write_text(json.dumps({"shots": [{"name": "a", "x": 1}]}))
    two = render.set_manifest(cam, [{"name": "a"}], (480, 270), 16, {})
    assert one["sha256"] != two["sha256"]   # a moved shot is a new baseline
    assert one["shots"] == ["a"] and one["size"] == "480x270"


class FakeWorld:
    def __init__(self, blocks):
        self.blocks = blocks

    def block(self, x, y, z):
        return self.blocks.get((x, y, z), "air")


def test_surface_counts_a_bottom_slab_as_half():
    assert top_height("polished_blackstone_slab[type=bottom,waterlogged=false]", 4) == 4.5
    assert top_height("polished_blackstone_slab[type=top,waterlogged=false]", 4) == 5.0
    assert top_height("polished_blackstone_slab", 4) == 4.5    # saved bare: the default, bottom
    assert top_height("smooth_stone_slab[type=double]", 4) == 5.0
    assert top_height("stone", 4) == 5.0
    w = FakeWorld({(0, -9, 0): "stone", (1, -9, 0): "stone", (1, -8, 0): "smooth_stone_slab[type=bottom]",
                   (0, -7, 0): "light", (2, -8, 0): "water[level=0]", (2, -10, 0): "sand"})
    assert surface(w, 0, 0, -8) == (-8.0, "stone")              # a light block is seen through
    assert surface(w, 1, 0, -8)[0] == -7.5                       # half a block up: not a step
    assert surface(w, 2, 0, -8) == (-9.0, "sand")                # water is not a surface
    assert surface(w, 3, 0, -8) is None
