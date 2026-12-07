import argparse
import json
import random

from bridge import lego


def test_blocks_take_the_nearest_lego_colour_and_thin_things_are_left_out():
    assert lego.lego_colour("white_concrete") == "White"
    assert lego.lego_colour("black_wool") == "Black"
    assert lego.lego_colour("stone_bricks") == "Light Bluish Gray"
    assert lego.lego_colour("oak_log[axis=y]") == "Reddish Brown"
    assert lego.lego_colour("stone_brick_stairs[facing=east]") == lego.lego_colour("stone_bricks")  # a whole block
    assert lego.lego_colour("glass") == "Trans-Clear" and lego.lego_colour("red_stained_glass") == "Trans-Red"
    assert lego.lego_colour("water") == "Trans-Light Blue"
    for thin in ("torch", "poppy", "oak_door[half=lower]", "white_carpet", "glass_pane", "air", "cave_air"):
        assert lego.lego_colour(thin) is None


def test_a_layer_becomes_the_largest_parts_that_fit():
    two_by_four = {(x, z): "Red" for x in range(4) for z in range(2)}
    assert lego.merge(two_by_four, "brick", cross=False) == [("3001", "Red", 0, 0, 4, 2)]
    along_z = {(x, z): "Red" for x in range(2) for z in range(4)}
    assert lego.merge(along_z, "plate", cross=True) == [("3020", "Red", 0, 0, 2, 4)]
    mixed = {(0, 0): "Red", (1, 0): "Blue"}
    assert sorted(p[0] for p in lego.merge(mixed, "brick", cross=False)) == ["3005", "3005"]  # colours never mix


def test_every_stud_is_covered_once_in_its_own_colour():
    rnd = random.Random(7)
    studs = {(x, z): rnd.choice(["Red", "Blue", "White"]) for x in range(13) for z in range(9) if rnd.random() < .8}
    covered = {}
    for part, col, x, z, dx, dz in lego.merge(studs, "brick", cross=True):
        assert (min(dx, dz), max(dx, dz)) in lego.BRICKS and lego.BRICKS[(min(dx, dz), max(dx, dz))] == part
        for i in range(dx):
            for j in range(dz):
                assert (x + i, z + j) not in covered
                covered[(x + i, z + j)] = col
    assert covered == studs


def test_scales_and_the_base():
    cells = {(0, 0, 0): "stone", (1, 0, 0): "stone", (0, 1, 0): "stone"}
    m = lego.model(cells, "brick")
    assert [k for k, _ in m["layers"]] == ["plate", "brick", "brick"] and m["size"] == (2, 1, 2)
    cube = lego.model(cells, "cube", base=False)
    assert [k for k, _ in cube["layers"]] == ["brick", "plate", "plate"] * 2 and cube["size"] == (4, 2, 2)
    assert lego.size_mm(cube) == (32.0, 16.0, 32.0)  # a block is 16 mm each way


def test_hollow_leaves_out_hidden_cells_and_thin_things_are_counted():
    cells = {(x, y, z): "stone" for x in range(3) for y in range(3) for z in range(3)}
    cells[(0, 3, 0)] = "torch"
    assert lego.model(cells, hollow=True)["hidden"] == 1 and lego.model(cells)["hidden"] == 0
    assert lego.model(cells)["left_out"] == {"torch": 1}


def test_separate_pieces_are_counted():
    side_by_side = {(0, 0, 0): "stone", (5, 0, 0): "stone"}
    assert lego.pieces(lego.model(side_by_side, base=False)["layers"]) == 2
    stacked = {(0, 0, 0): "stone", (0, 1, 0): "white_concrete"}
    assert lego.pieces(lego.model(stacked, base=False)["layers"]) == 1
    neighbours = {(0, 0, 0): "stone", (1, 0, 0): "white_concrete"}  # different colours, touching sideways
    assert lego.pieces(lego.model(neighbours, base=False)["layers"]) == 2
    assert lego.pieces(lego.model(neighbours)["layers"]) == 1  # the base plate holds them


def test_ldraw_lines_and_the_wanted_list():
    m = lego.model({(x, 0, z): "white_concrete" for x in range(2) for z in range(4)}, base=False)
    text = lego.ldraw(m, "hut", "test")
    part_lines = [line for line in text.splitlines() if line.startswith("1 ")]
    assert part_lines == ["1 15 20 -24 40 0 0 1 0 1 0 -1 0 0 3001.dat"]  # long side along z: turned a quarter
    assert text.count("0 STEP") == 1
    rows = lego.parts_list(m)
    assert rows == [("3001", "Brick 2 x 4", "White", 1)]
    assert "<ITEMID>3001</ITEMID><COLOR>1</COLOR><MINQTY>1</MINQTY>" in lego.bricklink_xml(rows)


def test_the_command_writes_the_model_and_its_parts_lists(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    grid = tmp_path / "wall.grid.json"
    grid.write_text(json.dumps({"name": "wall", "size": [4, 2, 1], "palette": {"#": "stone", "t": "torch"},
                                "layers": [["####"], ["##t#"]]}))
    lego.cmd_lego(argparse.Namespace(file=str(grid), build=None, box=None, scale="brick", hollow=False,
                                     no_base=False, name=None, flush=False))
    out = capsys.readouterr().out
    assert "1 torch" in out and "separate pieces" not in out
    assert (tmp_path / "out" / "wall.ldr").read_text().startswith("0 wall")
    assert "Light Bluish Gray" in (tmp_path / "out" / "wall.parts.csv").read_text()
    assert "<INVENTORY>" in (tmp_path / "out" / "wall.bricklink.xml").read_text()
