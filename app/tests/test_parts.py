import math

import pytest

from bridge.geometry import check_command
from generators.parts import rough
from generators.parts.canvas import Canvas
from generators.parts.terrain import grade, shores
from generators.parts.water import blobs, depth_by_distance, fill_water, painted_floor


def site(width=80, depth=64, base=70):
    """Rolling ground with a few trees, as the survey would give it."""
    g = [[base + round(2 * math.sin(f * .2) + math.sin(i * .15)) for i in range(width)] for f in range(depth)]
    top = [[y + (5 if (i * 7 + f * 3) % 23 == 0 else 0) for i, y in enumerate(row)] for f, row in enumerate(g)]
    return {"origin": [6, base, 13], "forward": [0, 1], "width": width, "depth": depth,
            "half": width // 2, "ground": g, "top": top,
            "ground_block": [["grass_block"] * width for _ in range(depth)]}


@pytest.mark.parametrize("full", [False, True])
def test_rough_and_full_pond_hold_their_water_and_are_valid_commands(full):
    cv, sweep = rough.pond(site(), full)
    assert cv.leaks() == []
    cmds = cv.commands() + sweep
    assert cmds and all(check_command(c) is None for c in cmds)
    blocks = set(cv.cells().values())
    assert "water" in blocks and any(b.endswith("[persistent=true]") for b in blocks)
    assert all(not b.endswith("leaves") for b in blocks)  # every leaf is persistent
    assert ("lily_pad" in blocks) == full


def test_rough_is_cheaper_than_full():
    assert len(rough.pond(site())[0].commands()) < len(rough.pond(site(), True)[0].commands())


def test_parts_compose_on_a_canvas_and_stay_in_the_box():
    s = site(40, 40)
    cv = Canvas(s)
    mask = blobs(cv.cols, [(0, 20, 10, 8, 0)])
    land, _, _, dl, dw = shores(mask, cv.cols)
    H = grade(cv, land, dl, 70)
    assert all(H[c] >= 70 for c in land if dl[c] <= 2.5)  # the shore never dips below the water
    depth = depth_by_distance(dw)
    painted_floor(cv, mask, 70, depth, 1)
    fill_water(cv, mask, 70, depth, 2)
    xs = {x for x, _, _ in cv.cells()}
    zs = {z for _, _, z in cv.cells()}
    assert min(xs) >= 6 - 20 and max(xs) <= 6 + 19 and min(zs) >= 13 and max(zs) <= 13 + 39


def test_beacon_columns_are_never_built_on():
    s = site(40, 40)
    s["ground_block"][20][20] = "iron_block"
    cv = Canvas(s)
    cv.put(1, 0, 75, 20, "stone")
    assert cv.cells() == {}
