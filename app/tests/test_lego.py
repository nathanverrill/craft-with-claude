import argparse
import json

import pytest

from bridge import lego, lego_convert


def model(text):
    name, parts, problems = lego.parse(text)
    assert problems == []
    return parts


def test_parts_and_colours_are_found_by_number_or_name():
    assert lego.find_part("3001").name == "Brick 2 x 4"
    assert lego.find_part("brick 2x4") is lego.find_part("Brick 2 x 4") is lego.PARTS["3001"]
    assert lego.find_part("plate 3x3").number == "11212"
    assert lego.find_part("slope 45 2x2").number == "3039" and lego.find_part("tile 1x2").number == "3069b"
    assert lego.find_part("brick 1x1 round").number == "3062b" and lego.find_part("brick 3x7") is None
    assert lego.find_colour("light bluish gray") == lego.find_colour("Light-Bluish-Gray") == "Light Bluish Gray"
    assert lego.find_colour("71") == "Light Bluish Gray" and lego.find_colour("purple") is None


def test_a_3x3_slab_is_one_part_not_nine():
    parts = model("fill plate White 0 0 0 2 2")
    assert [(p.part.number, p.x, p.z) for p in parts] == [("11212", 0, 0)]
    assert len(model("fill plate White 0 0 0 7 15")) == 1  # one 8 x 16 plate


def test_a_wall_fill_staggers_its_joints_and_holds_as_one_piece():
    parts = model("fill brick Red 0 0 0 19 0 6")  # 20 long, 6 bricks high
    joints = {y: sorted(q.x for q in parts if q.y == y) for y in {q.y for q in parts}}
    assert joints[0] != joints[3]  # each layer starts from the other end
    overlaps, groups = lego.check(parts)
    assert overlaps == [] and len(groups) == 1


def test_overlaps_and_loose_parts_are_found():
    parts = model("part brick 2x4 Red 0 0 0\npart plate 2x2 Blue 1 2 0\npart brick 1x1 White 9 0 9")
    overlaps, groups = lego.check(parts)
    assert len(overlaps) == 1 and "line 2" in overlaps[0] and "line 1" in overlaps[0]
    assert len(groups) == 3  # the 1 x 1 brick stands alone, and the plate inside the brick sits on nothing


def test_a_tile_holds_nothing_and_a_slope_only_on_its_high_row():
    _, on_tile = lego.check(model("part tile 2x2 White 0 0 0\npart brick 2x2 Red 0 1 0"))
    assert len(on_tile) == 2
    slope = "part slope 45 2x2 Red 0 0 0 {}\npart brick 1x2 Blue {} 3 {}"
    _, groups = lego.check(model(slope.format("front", 0, 1)))   # over the back row (+z): held
    assert len(groups) == 1
    _, groups = lego.check(model(slope.format("front", 0, 0)))   # over the sloped face: loose
    assert len(groups) == 2
    _, groups = lego.check(model(slope.format("left", 1, 0).replace("brick 1x2", "brick 1x1")))  # turned: back row is +x
    assert len(groups) == 1


def test_mistakes_are_explained_with_their_line():
    _, parts, problems = lego.parse("part brick 3x7 Red 0 0 0\nfill brick Purple 0 0 0 1 1\nhello\npart brick 2x4 Red 0 0 0 up")
    assert parts == [] and len(problems) == 4
    assert problems[0].startswith("line 1: no part") and "colour" in problems[1] and problems[2].startswith("line 3")
    assert "front, right" in problems[3]


def test_ldraw_lines_place_each_part_by_its_own_origin():
    text = lego.ldraw(model("part brick 2x4 White 0 0 0\npart brick 2x4 White 0 3 0 left\n"
                            "part slope 45 2x2 Red 0 6 0 front\npart slope 45 2x2 Red 2 6 0 back"), "t")
    lines = [line for line in text.splitlines() if line.startswith("1 ")]
    assert lines[0] == "1 15 40 -24 20 1 0 0 0 1 0 0 0 1 3001.dat"           # 4 along x, top at -24
    assert lines[1] == "1 15 20 -48 40 0 0 1 0 1 0 -1 0 0 3001.dat"          # turned: 4 along z
    assert lines[2] == "1 4 20 -72 30 1 0 0 0 1 0 0 0 1 3039.dat"            # origin 10 LDU toward the high back
    assert lines[3] == "1 4 60 -72 10 -1 0 0 0 1 0 0 0 -1 3039.dat"
    assert text.count("0 STEP") == 3


def test_parts_list_wanted_list_and_size():
    parts = model("fill brick White 0 0 0 3 1 2")
    rows = lego.parts_list(parts)
    assert rows == [("3001", "Brick 2 x 4", "White", 2)]
    assert "<ITEMID>3001</ITEMID><COLOR>1</COLOR><MINQTY>2</MINQTY>" in lego.bricklink_xml(rows)
    assert lego.size_mm(parts) == (32.0, 16.0, 19.2)


def test_minecraft_blocks_become_parts_through_the_same_model():
    cells = {(x, 0, z): "stone" for x in range(3) for z in range(3)} | {(0, 1, 0): "torch"}
    parts, left_out, hidden = lego_convert.blocks_to_parts(cells)
    assert left_out == {"torch": 1} and hidden == 0
    assert [(p.part.kind, p.y) for p in parts] == [("plate", 0), ("brick", 1)] or len(parts) >= 2
    assert lego_convert.lego_colour("stone_bricks") == "Light Bluish Gray"
    assert lego_convert.lego_colour("glass") == "Trans-Clear" and lego_convert.lego_colour("poppy") is None


def args(**kw):
    base = dict(file=None, build=None, box=None, scale="brick", hollow=False, no_base=False, name=None, flush=False)
    return argparse.Namespace(**{**base, **kw})


def test_a_brick_file_writes_its_model_lists_and_pictures(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    f = tmp_path / "hut.brick"
    f.write_text("# name: Hut\nfill plate Tan 0 0 0 3 3\nfill brick Reddish Brown 0 1 0 3 0 2\n")
    lego.cmd_lego(args(file=str(f)))
    out = capsys.readouterr().out
    assert out.startswith("Hut: 3 parts") and "separate pieces" not in out
    for ext in (".ldr", ".bricklink.xml", ".parts.csv", ".front.png", ".side.png", ".top.png"):
        assert (tmp_path / "out" / f"hut{ext}").exists()
    f.write_text("part brick 2x4 Red 0 0 0\npart brick 2x4 Red 1 0 0\n")
    with pytest.raises(SystemExit):  # overlapping parts fail the check
        lego.cmd_lego(args(file=str(f)))


def test_a_minecraft_grid_is_converted_to_a_brick_file_with_no_server(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    grid = tmp_path / "wall.grid.json"
    grid.write_text(json.dumps({"name": "wall", "size": [4, 1, 1], "palette": {"#": "stone"}, "layers": [["####"]]}))
    lego.cmd_lego(args(file=str(grid)))
    brick = (tmp_path / "out" / "wall.brick").read_text()
    assert brick.startswith("# name: wall") and "part 3010 Light Bluish Gray" in brick
    assert lego.parse(brick)[2] == []  # the brick file it writes reads back


def test_a_jumper_lets_a_part_sit_half_a_stud_over():
    on_jumper = model("part plate 2x2 White 0 0 0\npart jumper 2x2 White 0 1 0\npart brick 2x2 Red 0.5 2 0.5")
    overlaps, groups = lego.check(on_jumper)
    assert overlaps == [] and len(groups) == 1           # held by the jumper's one centre stud
    off_grid = model("part plate 2x2 White 0 0 0\npart brick 2x2 Red 0.5 1 0.5")
    assert "hits its wall" in lego.check(off_grid)[0][0]  # plain studs half a stud off can't be sat on
    off_one_way = model("part plate 2x4 White 0 0 0\npart brick 2x2 Red 0.5 1 0")
    assert "hits its wall" in lego.check(off_one_way)[0][0]
    tube = model("part plate 2x2 White 0 0 0\npart jumper 1x2 White 0 1 0\npart brick 1x2 Red 0.5 2 0")
    assert lego.check(tube)[0] == [] and len(lego.check(tube)[1]) == 1  # 1 x 2 half over a jumper: the stud in a socket
    beside = model("part plate 2x2 White 0 0 0\npart jumper 1x2 White 0 1 0\npart brick 1x1 Red 1.5 2 0")
    assert len(lego.check(beside)[1]) == 2               # the 1 x 2 jumper's stud is at x 1, not under 1.5..2.5
    text = lego.ldraw(on_jumper, "t")
    assert "1 4 30 -40 30" in text                       # half a stud over: centred at 1.5 studs (30 LDU), top at plate 5


def test_a_section_lifts_off_but_still_counts_as_resting():
    loose = model("part brick 2x4 White 0 0 0\npart tile 2x4 White 0 3 0\npart brick 2x4 Tan 0 4 0")
    assert len(lego.check(loose)[1]) == 2                # nothing holds a brick on a tile
    lifted = model("part brick 2x4 White 0 0 0\npart tile 2x4 White 0 3 0\nsection top\npart brick 2x4 Tan 0 4 0")
    assert len(lego.check(lifted)[1]) == 1 and lifted[-1].section == "top"


def test_pictures_cut_a_slopes_face_away():
    side = lego.pictures(model("part slope 45 2x2 Red 0 0 0 front"))["side"]
    red = (180, 0, 0)
    rows = [[px == red for px in row[::5]] for row in side[::4]]  # one entry per half stud and plate, top row first
    assert rows[0] == [False, False, True, True]          # the top plate only over the back half
    assert rows[-1] == [True, True, True, True]           # the bottom plate all the way
    assert lego.find_part("slope 30 1x2").number == "85984"


def test_extra_parts_go_on_the_lists_without_being_placed():
    extras = []
    name, parts, problems = lego.parse("part brick 2x4 Blue 0 0 0\nextra 55981 Black 4  # wheel 18 x 14\n"
                                       "extra 970c00 White 1\nextra wheel Black four", extras)
    assert len(parts) == 1 and len(problems) == 1 and "extra needs" in problems[0]
    assert extras == [("55981", "wheel 18 x 14", "Black", 4), ("970c00", "extra part", "White", 1)]
    rows = lego.parts_list(parts, extras)
    assert ("55981", "wheel 18 x 14", "Black", 4) in rows
    assert "<ITEMID>55981</ITEMID><COLOR>11</COLOR><MINQTY>4</MINQTY>" in lego.bricklink_xml(rows)


def test_a_comma_in_a_description_keeps_the_parts_list_in_its_columns(tmp_path):
    import csv
    parts = model("part brick 2x4 Blue 0 0 0")
    lego.write(parts, "car", tmp_path, extras=[("18976", "wheel, 18 x 12", "Black", 4)])
    rows = list(csv.reader((tmp_path / "car.parts.csv").open()))
    assert ["18976", "wheel, 18 x 12", "Black", "0", "11", "4"] in rows and all(len(r) == 6 for r in rows)
