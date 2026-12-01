"""The example generator and the shared noise, on a small synthetic site
(no server, no survey file)."""

import pytest

from bridge.geometry import cell_commands, check_command
from bridge.noise import noise
from generators import example

WIDTH, DEPTH, HALF = 20, 10, 10


def synthetic_site(forward=(0, 1)) -> dict:
    flat = [[62] * WIDTH for _ in range(DEPTH)]
    return {
        "origin": [0, 62, 0], "forward": list(forward), "width": WIDTH, "depth": DEPTH,
        "half": HALF, "ground": flat, "top": [row[:] for row in flat],
        "ground_block": [["grass_block"] * WIDTH for _ in range(DEPTH)],
        "water": [[0] * WIDTH for _ in range(DEPTH)],
    }


def test_noise_is_in_range_and_deterministic():
    values = [noise(x, y, 3) for x in range(-20, 20) for y in range(-20, 20)]
    assert all(0 <= v <= 1 for v in values)
    assert values == [noise(x, y, 3) for x in range(-20, 20) for y in range(-20, 20)]
    assert len(set(values)) > 100


@pytest.mark.parametrize("forward", [(0, 1), (-1, 0), (0, -1), (1, 0)])
def test_example_commands_are_plain_and_repeatable(forward):
    site = synthetic_site(forward)
    cmds = cell_commands(example.build(site))
    assert cmds
    assert all(check_command(c) is None for c in cmds)
    assert cmds == cell_commands(example.build(site))


def test_example_leaves_a_gap_to_walk_through():
    cells = example.build(synthetic_site())
    assert not any(x == 0 for x, y, z in cells)
