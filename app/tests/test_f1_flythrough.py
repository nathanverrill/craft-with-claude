import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "generators"))

import f1_flythrough as fly  # noqa: E402


def test_the_road_under_open_sky_is_found_near_f1s_height():
    runs = [(330, 72, "air"), (71, 60, "stone")]
    assert fly.road_top(runs, 72.4) == 71
    assert fly.road_top(runs, 80.0) is None  # too far from F1's height


def test_a_tunnel_counts_as_road_but_a_tall_hollow_under_the_land_does_not():
    tunnel = [(330, 97, "air"), (96, 79, "stone"), (78, 72, "air"), (71, 60, "stone")]
    hollow = [(330, 97, "air"), (96, 96, "stone"), (95, 71, "air"), (70, 60, "stone")]
    assert fly.road_top(tunnel, 71.0) == 71
    assert fly.road_top(hollow, 71.0) is None


def test_a_road_needs_room_for_the_camera():
    low = [(330, 75, "air"), (74, 74, "stone"), (73, 72, "air"), (71, 60, "stone")]
    assert fly.road_top(low, 72.0) is None


def test_a_sideways_shift_holds_through_its_stretch_and_eases_out_at_the_ends():
    side = [0.0] * 40
    for i in range(15, 25):
        side[i] = 10.0
    out = fly.ease(side, set(range(15, 25)))
    assert all(v == 10.0 for v in out[15:25])  # not pulled back toward F1's line inside the stretch
    assert 0 < out[14] < 10 and 0 < out[25] < 10
    assert out[14 - fly.RAMP] == 0 and out[25 + fly.RAMP] == 0
    assert out[13] < out[14]
