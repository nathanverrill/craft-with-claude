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
    from bridge import cube as bridge, ledger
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


def test_a_cube_can_hold_hundreds_of_kinds_of_block():
    import json
    cells = {(r, 0, f): f"block_{r}_{f}" for r in range(-15, 15) for f in range(20)}  # 600 kinds
    grid = json.loads(json.dumps(cube.to_grid((30, 1, 20), cells), ensure_ascii=False))
    assert len(grid["palette"]) == 600 and all(len(ch) == 1 for ch in grid["palette"])
    assert cube.read_grid(grid)[1] == cells


def test_a_block_is_the_same_when_every_named_state_matches():
    assert cube.difference("oak_stairs[facing=north]", "oak_stairs[facing=north,half=bottom,shape=straight]") is None
    assert cube.difference("air", "cave_air") is None                          # any air is air
    assert cube.difference("oak_leaves", "oak_leaves[distance=1,persistent=true]") is None
    assert cube.difference("chain", "iron_chain[axis=y]") is None              # old names, as put sends them
    assert cube.difference("oak_door[half=upper]", "oak_door[half=lower]") == "state half"
    assert cube.difference("stone", "air") == "missing"
    assert cube.difference("air", "dirt") == "in the way"
    assert cube.difference("stone", "dirt") == "wrong block"


def test_a_block_saved_without_states_has_every_state_at_its_default():
    assert cube.difference("dark_oak_log[axis=y]", "dark_oak_log") is None
    assert cube.difference("dark_oak_log[axis=x]", "dark_oak_log") == "state axis"
    assert cube.difference("stone_brick_stairs[facing=north,half=bottom]", "stone_brick_stairs") is None
    assert cube.difference("stone_brick_stairs[facing=east]", "stone_brick_stairs") == "state facing"
    assert cube.difference("oak_door[half=lower,facing=north]", "oak_door") is None
    assert cube.difference("oak_door[half=upper]", "oak_door") == "state half"
    assert cube.difference("lantern[hanging=true]", "lantern") == "state hanging"
    assert cube.difference("cobblestone_wall[north=none,up=true]", "cobblestone_wall") is None
    assert cube.difference("observer[facing=south]", "observer") is None


class FakeWorld:
    blocks: dict = {}

    def __init__(self, _region):
        pass

    def block(self, x, y, z):
        return self.blocks.get((x, y, z), "air")


def test_compare_lists_each_difference_and_writes_a_grid_to_fix_them(tmp_path, monkeypatch, capsys):
    import json
    import argparse
    from bridge import cube as bridge
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(bridge, "World", FakeWorld)
    grid = tmp_path / "hut.grid.json"
    grid.write_text(json.dumps({**HUT, "origin": [10, 64, 10], "facing": "north"}))
    # facing north: right is east (+x), forward is north (-z)
    FakeWorld.blocks = {(9, 64, 10): "cobblestone", (10, 64, 10): "oak_planks", (11, 64, 10): "dirt",
                        (9, 64, 9): "cobblestone", (11, 64, 9): "cobblestone", (10, 65, 10): "glass"}

    class Rcon:
        def command(self, cmd):
            return ""

    args = argparse.Namespace(file=str(grid), at=None, facing=None, on=None, name=None, show=12, flush=True)
    with pytest.raises(SystemExit) as stop:
        bridge.cmd_compare(Rcon(), args)
    assert stop.value.code == 1
    out = capsys.readouterr().out
    assert "6 of 8 cells as wanted" in out and "1 wrong block, 1 in the way" in out
    report = json.loads((tmp_path / "out" / "hut.compare.json").read_text())
    assert [(d["at"], d["want"], d["found"]) for d in report["differences"]] == [
        ([11, 64, 10], "cobblestone", "dirt"), ([10, 65, 10], "air", "glass")]
    fix = json.loads((tmp_path / "out" / "hut.fix.grid.json").read_text())
    assert cube.read_grid(fix)[1] == {(1, 0, 0): "cobblestone", (0, 1, 0): "air"}  # only the two cells
    assert fix["origin"] == [10, 64, 10] and fix["facing"] == "north"

    FakeWorld.blocks.update({(11, 64, 10): "cobblestone", (10, 65, 10): "air"})  # put right
    bridge.cmd_compare(Rcon(), args)                                           # no exit: all as wanted
    assert "8 of 8 cells as wanted" in capsys.readouterr().out
