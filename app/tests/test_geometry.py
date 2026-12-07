import re

import pytest

from bridge.builds import BUILDS
from bridge.geometry import (
    Box,
    facing_from_yaw,
    fill_commands,
    footprint,
    origin_in_front,
    to_world,
)


@pytest.mark.parametrize("yaw,name", [
    (0, "south"), (44, "south"), (90, "west"), (180, "north"),
    (-180, "north"), (-90, "east"), (270, "east"), (359, "south"),
])
def test_facing_from_yaw(yaw, name):
    assert facing_from_yaw(yaw)[0] == name


def test_origin_in_front_floors_negative_coords():
    assert origin_in_front((-0.5, 64.0, 10.9), (0, -1), 5) == (-1, 64, 5)


def test_right_is_players_right():
    # Facing south (+z), the player's right is west (-x).
    lo, hi = to_world(Box(1, 0, 0, 3, 0, 0, "stone"), (0, 64, 0), (0, 1))
    assert (lo, hi) == ((-3, 64, 0), (-1, 64, 0))
    # Facing east (+x), the player's right is south (+z).
    lo, hi = to_world(Box(1, 0, 2, 1, 0, 2, "stone"), (0, 64, 0), (1, 0))
    assert lo == hi == (2, 64, 1)


def test_large_fill_is_split_under_limit():
    cmds = fill_commands([Box(0, 0, 0, 63, 0, 63, "stone")], (0, 64, 0), (0, 1))
    assert len(cmds) == 4
    total = 0
    for cmd in cmds:
        x1, y1, z1, x2, y2, z2 = map(int, re.findall(r"-?\d+", cmd)[:6])
        volume = (x2 - x1 + 1) * (y2 - y1 + 1) * (z2 - z1 + 1)
        assert volume <= 32768
        total += volume
    assert total == 64 * 64


def test_fill_clipped_to_build_height():
    cmds = fill_commands([Box(0, 0, 0, 0, 500, 0, "stone")], (0, 300, 0), (0, 1))
    assert cmds == ["fill 0 300 0 0 319 0 stone"]


def test_footprint_outlines_bounding_box():
    edges = footprint([Box(-2, 0, 0, 2, 9, 4, "stone")])
    assert len(edges) == 4
    assert all(b.u1 == b.u2 == 0 for b in edges)


@pytest.mark.parametrize("name", BUILDS)
def test_builds_start_at_player_edge(name):
    boxes = BUILDS[name]()
    assert boxes
    assert min(min(b.f1, b.f2) for b in boxes) >= -1  # never behind the player
    assert fill_commands(boxes, (0, 64, 0), (0, 1))


def test_by_layer_splits_fills_bottom_up_and_keeps_the_rest():
    from bridge.geometry import by_layer

    assert by_layer(["fill 0 66 0 3 64 4 stone replace air", "setblock 1 70 1 glass",
                     "fill 0 64 0 3 66 4 stone hollow"]) == [
        "fill 0 64 0 3 64 4 stone replace air", "fill 0 65 0 3 65 4 stone replace air",
        "fill 0 66 0 3 66 4 stone replace air", "setblock 1 70 1 glass",
        "fill 0 64 0 3 66 4 stone hollow"]


def test_old_block_names_are_updated():
    from bridge.geometry import world_block
    assert world_block("chain[axis=y]") == "iron_chain[axis=y]" and world_block("chain") == "iron_chain"
    assert world_block("chainmail") == "chainmail"
