"""The fly-through keeps the camera on the built track (generators/f1_flythrough.py).

F1's positions leave the built track in places: through Monaco's tunnel walls, across Casino
Square's island. These tests build a small world in memory with each of those and check that the
camera stays on the track and out of every block, frame by frame.
"""
import math
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "generators"))

import f1_flythrough as fly  # noqa: E402

ROAD_Y = 64  # the track's top block; standing height 65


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


def test_lap_times_are_given_as_spans():
    assert fly.spans([20, 21, 22, 40]) == "1.00-1.10 s, 2.00 s"


# A small world: a track running east (+x), 12 wide (z 0..11), barriers with catch-fences on both
# edges, and along the way an island, a tunnel off to one side, then the track again.

ISLAND = range(120, 200)   # x: an island (pavement) at z 12..17, a narrow service road at z 18..21
TUNNEL = range(260, 340)   # x: rock over the old line; the road runs in a tunnel at z 24..35
LENGTH = 420


def block(x: int, y: int, z: int) -> str:
    def track(z0, z1, fence=True):
        if z0 <= z <= z1:
            return "gray_concrete" if y == ROAD_Y else "stone" if y < ROAD_Y else "air"
        if fence and z in (z0 - 1, z1 + 1):
            return "stone" if y < ROAD_Y else "blue_wool" if y == ROAD_Y + 1 else "iron_bars" if y <= ROAD_Y + 4 else "air"
        return None

    if x in TUNNEL:
        if 24 <= z <= 35:
            return "gray_concrete" if y == ROAD_Y else "stone" if y < ROAD_Y or y > ROAD_Y + 7 else "air"
        return "stone" if y <= ROAD_Y + 12 else "air"
    if 230 <= x < 260 or 340 <= x < 370:  # where the track sweeps across to the tunnel and back: wide open
        b = track(0, 35, fence=False)
        if b:
            return b
    if x in ISLAND:
        b = track(0, 11) or track(18, 21)
        if b:
            return b
        if 12 <= z <= 17:
            return "smooth_stone" if y == ROAD_Y else "stone" if y < ROAD_Y else "air"
    b = track(0, 11)
    if b:
        return b
    return "grass_block" if y == ROAD_Y else "dirt" if y < ROAD_Y else "air"


def fake_columns(xz):
    out = {}
    for x, z in set(xz):
        runs, top = [], None
        for y in range(90, 40, -1):
            b = block(x, y, z)
            if runs and runs[-1][2] == b:
                runs[-1] = (runs[-1][0], y, b)
            else:
                runs.append((y, y, b))
        runs[0] = (330, runs[0][1], runs[0][2])
        out[(x, z)] = runs
    return out


def f1_line():
    """F1's line, 2.5 m a tick: down the middle, then over the island (z 14), through the rock
    where the tunnel is off to one side (z 6), and back."""
    pts = []
    for i in range(LENGTH * 2 // 5):
        x = i * 2.5
        z = 6.0
        if 140 <= x < 185:
            z = 14.0
        elif 125 <= x < 140:
            z = 6 + 8 * (x - 125) / 15
        elif 185 <= x < 195:
            z = 14 - 8 * (x - 185) / 10
        pts.append((x, ROAD_Y + 1.3, z))
    return pts


@pytest.fixture
def world(monkeypatch):
    monkeypatch.setattr(fly, "columns", fake_columns)


def cams(world_pts):
    return [(p[0], p[1] + 0.4, p[2]) for p in world_pts]


def test_the_camera_stays_on_the_track_through_the_island_and_the_tunnel(world):
    road = fly.on_road(f1_line())
    for i, (x, y, z) in enumerate(road):
        xi, zi = math.floor(x), math.floor(z)
        if 230 <= xi < 260 or 340 <= xi < 370:
            continue  # the sweep to the tunnel and back: wide open track
        assert block(xi, ROAD_Y, zi) == "gray_concrete", f"frame {i} at x {x:.1f} z {z:.1f} is off the track"
        if xi in ISLAND:
            assert z < 12, f"frame {i} at x {x:.1f}: on the island or the service road, z {z:.1f}"
        if xi in TUNNEL:
            assert 24 <= z < 36, f"frame {i} at x {x:.1f}: not in the tunnel, z {z:.1f}"
        assert abs(y - (ROAD_Y + 1)) < 0.6


def test_the_camera_is_never_in_a_block_nor_close_to_one(world):
    inside, near = fly.verify(cams(fly.on_road(f1_line())))
    assert inside == [] and near == []


def test_the_check_finds_a_camera_left_in_a_wall(world):
    inside, _ = fly.verify(cams([(x * 2.5, ROAD_Y + 1, 6.0) for x in range(100, 140)]))  # x 250-347: the rock
    assert inside


def test_a_chase_camera_is_drawn_in_where_it_would_clip_the_tunnel(world):
    road = fly.on_road(f1_line())
    onboard = cams(road)
    chase = [(road[max(0, i - 10)][0], road[max(0, i - 10)][1] + 5.5, road[max(0, i - 10)][2]) for i in range(len(road))]
    assert fly.verify(chase)[0]  # left where it is, it would go through the rock
    inside, near = fly.verify(fly.pull_in(chase, onboard))
    assert inside == [] and near == []
