import pytest

from bridge import cube
from bridge.structure import structure_bytes

HUT = {"name": "hut", "size": [3, 2, 2], "palette": {"#": "cobblestone", ".": "air", "o": "minecraft:oak_planks"},
       "layers": [["#o#", "# #"], ["..."]]}


def test_a_grid_reads_bottom_up_near_to_far_left_to_right():
    size, cells = cube.read_grid(HUT)
    assert size == (3, 2, 2)
    assert cells[-1, 0, 0] == "cobblestone" and cells[0, 0, 0] == "oak_planks"   # middle is straight ahead
    assert (0, 0, 1) not in cells                                                  # a space leaves the cell alone
    assert cells[1, 1, 0] == "air" and (0, 1, 1) not in cells                      # short layer: rest untouched


def test_grid_mistakes_are_explained():
    with pytest.raises(cube.CubeError, match="not in the palette"):
        cube.read_grid({**HUT, "layers": [["#x#"]]})
    with pytest.raises(cube.CubeError, match="wide"):
        cube.read_grid({**HUT, "layers": [["####"]]})


def test_what_is_there_now_round_trips_through_a_grid():
    cells = {(r, u, f): ("water" if u == 0 else "air") for r in range(-2, 3) for u in range(2) for f in range(3)}
    cells[0, 1, 1] = "oak_log[axis=y]"
    grid = cube.to_grid((5, 2, 3), cells, origin=[0, 64, 0], facing="south")
    assert grid["palette"]["~"] == "water" and cube.read_grid(grid)[1] == cells


def test_structure_files_are_cubes_too():
    nbt = structure_bytes((3, 1, 2), ["stone", "glass"], [(0, 0, 0, 0), (2, 0, 1, 1)])
    size, cells = cube.read_nbt(nbt)
    assert size == (3, 1, 2) and cells == {(-1, 0, 0): "stone", (1, 0, 1): "glass"}


def test_a_builds_saved_file_holds_every_pass(tmp_path, monkeypatch):
    from bridge import __main__ as bridge, ledger
    monkeypatch.chdir(tmp_path)
    index = tmp_path / "index.json"
    monkeypatch.setattr(ledger, "default_index", lambda: index)
    ledger.record(((0, 64, 0), (2, 66, 2)), {}, name="a hut", say="a hut", origin=(0, 64, 0), facing="south")
    bridge.save_build("hut", {(0, 0, 0): "stone", (-1, 0, 0): "stone"}, [0, 64, 0], "south", "a hut")
    path = bridge.save_build("hut", {(0, 1, 0): "oak_planks", (2, 0, 1): "glass"}, [0, 64, 0], "south", "a hut")
    _, cells = cube.read_nbt(path.read_bytes())
    assert cells == {(0, 0, 0): "stone", (-1, 0, 0): "stone", (0, 1, 0): "oak_planks", (2, 0, 1): "glass"}
    other = bridge.save_build("hut", {(0, 0, 0): "dirt"}, [0, 64, 0], "south", "another hut")
    assert cube.read_nbt(other.read_bytes())[1] == {(0, 0, 0): "dirt"}  # a different build starts afresh
