import io

import pytest

from bridge.__main__ import spec_boxes
from bridge.geometry import Box, fill_commands


def read(monkeypatch, text):
    monkeypatch.setattr("sys.stdin", io.StringIO(text))
    name, _, boxes = spec_boxes("-")
    return name, boxes


def test_lines_from_stdin(monkeypatch):
    name, boxes = read(monkeypatch, "# Hut\n0 0 0 4 3 4 oak_planks hollow\n\n2 1 0 2 2 0 air\n")
    assert name == "Hut"
    assert boxes == [Box(0, 0, 0, 4, 3, 4, "oak_planks hollow"), Box(2, 1, 0, 2, 2, 0, "air")]
    cmds = fill_commands(boxes, (10, 64, 10), (0, 1))
    assert cmds[0] == "fill 6 64 10 10 67 14 oak_planks hollow"


def test_replace_mode_and_block_states(monkeypatch):
    _, boxes = read(monkeypatch, "0 0 0 1 1 1 oak_stairs[facing=north] replace minecraft:stone")
    assert boxes[0].block == "oak_stairs[facing=north] replace minecraft:stone"


def test_json_still_works_and_takes_a_mode(tmp_path):
    path = tmp_path / "hat.json"
    path.write_text('{"name": "Hat", "boxes": [{"from": [0, 0, 0], "to": [1, 1, 1], '
                    '"m": "minecraft:stone", "mode": "outline"}]}')
    name, _, boxes = spec_boxes(str(path))
    assert (name, boxes) == ("Hat", [Box(0, 0, 0, 1, 1, 1, "stone outline")])


@pytest.mark.parametrize("text", [
    "0 0 0 4 3 4",                        # no block
    "0 0 0 4 3 x stone",                  # not a number
    "0 0 0 4 3 4 stone; stop",            # not a mode
    "0 0 0 4 3 4 stone hollow\nsay hi",   # not a box
    "0 0 0 40 3 4 stone hollow",          # too big to stay one hollow fill
    "",
])
def test_bad_lines_are_refused(monkeypatch, text):
    with pytest.raises(SystemExit):
        read(monkeypatch, text)


def cells_of(boxes):
    return {(r, u, f) for b in boxes for r in range(b.r1, b.r2 + 1)
            for u in range(b.u1, b.u2 + 1) for f in range(b.f1, b.f2 + 1)}


def test_shapes_take_one_line_each(monkeypatch):
    _, tower = read(monkeypatch, "cyl 0 0 5 3 10 stone_bricks hollow")
    cells = cells_of(tower)
    assert (3, 0, 5) in cells and (0, 9, 8) in cells  # the wall, bottom and top
    assert (0, 0, 5) not in cells                     # nothing inside, no caps
    assert {u for _, u, _ in cells} == set(range(10))

    _, dome = read(monkeypatch, "dome 0 4 0 4 glass hollow")
    cells = cells_of(dome)
    assert (0, 8, 0) in cells and (4, 4, 0) in cells and (0, 4, 0) not in cells
    assert min(u for _, u, _ in cells) == 4           # only the upper half

    _, ball = read(monkeypatch, "sphere 0 10 0 2 glowstone")
    assert (0, 10, 0) in cells_of(ball) and len(cells_of(ball)) > 30

    _, roof = read(monkeypatch, "pyramid -2 5 0 2 4 oak_planks")
    cells = cells_of(roof)
    assert (0, 7, 2) in cells and (-2, 5, 0) in cells and (-2, 6, 0) not in cells

    _, rope = read(monkeypatch, "line 0 0 0 4 4 0 chain")
    assert cells_of(rope) == {(i, i, 0) for i in range(5)}


@pytest.mark.parametrize("text", ["cyl 0 0 0 3 stone", "sphere 0 0 0 2 stone; stop",
                                  "blob 0 0 0 2 stone", "cyl 0 0 0 200 200 stone"])
def test_bad_shapes_are_refused(monkeypatch, text):
    with pytest.raises(SystemExit):
        read(monkeypatch, text)
