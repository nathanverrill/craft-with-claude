import pytest

from bridge import cube
from bridge.structure import structure_bytes

HUT = {"name": "hut", "size": [3, 2, 2], "layers": [["CoOpCo", "Co  Co"], ["......"]]}


def test_a_grid_reads_bottom_up_near_to_far_left_to_right_in_central_codes():
    size, cells = cube.read_grid(HUT)
    assert size == (3, 2, 2)
    assert cells[-1, 0, 0] == "cobblestone" and cells[0, 0, 0] == "oak_planks"   # middle is straight ahead
    assert (0, 0, 1) not in cells                                                  # two spaces leave a cell alone
    assert cells[1, 1, 0] == "air" and (0, 1, 1) not in cells                      # short layer: rest untouched


def test_grid_mistakes_are_explained():
    with pytest.raises(cube.CubeError, match="not a block code"):
        cube.read_grid({**HUT, "layers": [["Co@@Co"]]})
    with pytest.raises(cube.CubeError, match="wide"):
        cube.read_grid({**HUT, "layers": [["CoCoCoCo"]]})
    with pytest.raises(cube.CubeError, match="2 each"):
        cube.read_grid({**HUT, "layers": [["CoC"]]})


def test_the_central_list_has_every_shape_that_matters_and_nothing_twice():
    c = cube.codes()
    assert len(c) == len(set(c.values())) > 2000
    assert c["St"] == "stone" and c[".."] == "air" and c["~~"] == "water"
    assert cube.code_for("oak_leaves[distance=3,persistent=false,waterlogged=false]") == \
        cube.code_for("oak_leaves[persistent=true]")
    south = cube.code_for("oak_stairs[facing=south,half=bottom,shape=straight,waterlogged=false]")
    assert c[south] == "oak_stairs[facing=south,half=bottom]"
    assert c[cube.code_for("oak_stairs[facing=north,half=bottom,shape=straight]")] == "oak_stairs"


def test_what_is_there_now_round_trips_through_a_grid():
    cells = {(r, u, f): ("water" if u == 0 else "air") for r in range(-2, 3) for u in range(2) for f in range(3)}
    cells[0, 1, 1] = "oak_log[axis=x]"
    cells[1, 1, 1] = "made_up_block"
    grid = cube.to_grid((5, 2, 3), cells, origin=[0, 64, 0], facing="south")
    assert grid["extra"] == {"!a": "made_up_block"} and cube.read_grid(grid)[1] == cells


def test_structure_files_are_cubes_too():
    nbt = structure_bytes((3, 1, 2), ["stone", "glass"], [(0, 0, 0, 0), (2, 0, 1, 1)])
    size, cells = cube.read_nbt(nbt)
    assert size == (3, 1, 2) and cells == {(-1, 0, 0): "stone", (1, 0, 1): "glass"}


def test_older_one_character_grids_still_read():
    old = {"size": [2, 1, 1], "palette": {"#": "stone", ".": "air"}, "layers": [["#."]]}
    assert cube.read_grid(old)[1] == {(-1, 0, 0): "stone", (0, 0, 0): "air"}
